import json
import urllib.request
import urllib.error
from typing import Any

import config
from agents.base import BaseAgent


class OllamaAgent(BaseAgent):
    """
    Agent that interacts with a local Ollama instance running the Granite model.
    """

    def __init__(self, model_name: str | None = None, host: str | None = None):
        self._model_name = model_name or config.OLLAMA_MODEL
        self.host = host or config.OLLAMA_HOST
        self.provider = config.LLM_PROVIDER
        self._url = f"{self.host}/api/generate"
        self._headers = {"Content-Type": "application/json"}

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def model_source(self) -> str:
        return self.provider

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _make_request(self, payload: dict) -> str:
        """
        POST a payload to the Ollama generate endpoint and return the response text.

        Uses stream=True and reads line-by-line so the socket never goes idle
        long enough to trigger a per-read timeout, even for large/slow models
        like llava that buffer the full response before sending with stream=False.
        """
        streaming_payload = {**payload, "stream": True}
        req = urllib.request.Request(
            self._url,
            data=json.dumps(streaming_payload).encode("utf-8"),
            headers=self._headers,
            method="POST",
        )
        tokens: list[str] = []
        with urllib.request.urlopen(req, timeout=120) as response:
            for raw_line in response:
                chunk = json.loads(raw_line.decode("utf-8"))
                tokens.append(chunk.get("response", ""))
                if chunk.get("done"):
                    break
        return "".join(tokens).strip()

    def _fallback_to_default(self, payload: dict) -> str:
        """
        Retry using the default OLLAMA_MODEL, dropping any images.
        Called when the originally requested model is unavailable or timed out.
        """
        fallback_payload = {k: v for k, v in payload.items() if k != "images"} | {"model": config.OLLAMA_MODEL}
        try:
            return self._make_request(fallback_payload)
        except urllib.error.URLError as err:
            raise RuntimeError(
                f"Failed to connect to local Ollama server during fallback: {err}"
            ) from err

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def generate(self, prompt: str, images: list[str] | None = None) -> str:
        """Send a prompt to local Ollama and return the generated text."""
        payload: dict = {
            "model": self._model_name,
            "prompt": prompt,
            "options": {"temperature": 0.7},
        }
        if images:
            payload["images"] = images

        try:
            return self._make_request(payload)
        except urllib.error.HTTPError as e:
            # 404 — requested model (e.g. `llava`) isn't pulled; fall back to default.
            if e.code == 404 and self._model_name != config.OLLAMA_MODEL:
                print(
                    f"Ollama returned 404 for model `{self._model_name}`. "
                    f"Falling back to default model `{config.OLLAMA_MODEL}`."
                )
                return self._fallback_to_default(payload)

            # 400 — model doesn't support vision; retry without images.
            if e.code == 400 and images:
                print(
                    f"Ollama returned 400 Bad Request. Retrying without images "
                    f"(model `{self._model_name}` is likely text-only)."
                )
                no_img_payload = {k: v for k, v in payload.items() if k != "images"}
                try:
                    return self._make_request(no_img_payload)
                except urllib.error.URLError as err:
                    raise RuntimeError(
                        f"Failed to connect to local Ollama server during fallback: {err}"
                    ) from err

            raise RuntimeError(
                f"Ollama server returned error {e.code}: {e.reason}. "
                f"Please verify model `{self._model_name}` status and options."
            ) from e
        except (urllib.error.URLError, TimeoutError) as e:
            # TimeoutError (or a URLError wrapping one) means the model is present but
            # still loading / generating — falling back to a text-only model would produce
            # garbage output. Raise immediately with an actionable message.
            is_timeout = isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError)
            if is_timeout:
                raise RuntimeError(
                    f"Ollama model `{self._model_name}` timed out. "
                    "The model may still be loading — wait a few seconds and retry."
                ) from e

            # Genuine connection failure (Ollama not running) — fall back to default
            # model only when a specialist was in use, so the request isn't lost entirely.
            if self._model_name != config.OLLAMA_MODEL:
                print(
                    f"Ollama connection error for model `{self._model_name}`: {e}. "
                    f"Falling back to default model `{config.OLLAMA_MODEL}`."
                )
                return self._fallback_to_default(payload)

            raise RuntimeError(
                f"Failed to connect to local Ollama server at {self.host}. "
                "Please verify that the Ollama service is running (`ollama serve`) "
                f"and that the model `{self._model_name}` has been pulled."
            ) from e


class GraniteAgent(BaseAgent):
    """
    Thin wrapper around IBM watsonx models via ibm-watsonx-ai.
    Uses dynamic imports to prevent installation dependencies when running Ollama.
    Uses the chat API (/ml/v1/text/chat) which is the current supported endpoint.
    """

    def __init__(self, model_id: str | None = None, params: dict | None = None):
        self._model_id = model_id or config.WATSONX_MODEL_ID
        # max_tokens is the chat-API key; max_new_tokens is the generate-API key.
        # We store both so whichever path is taken gets the right param name.
        default_params = {
            "max_tokens": 2048,
            "max_new_tokens": 2048,
            "temperature": 0.7,
            "repetition_penalty": 1.1,
        }
        self._params = {**default_params, **(params or {})}
        self._client = self._build_client()

        # Dynamic import — prevents hard dep when running Ollama provider.
        from ibm_watsonx_ai.foundation_models import ModelInference

        try:
            self._model = ModelInference(
                model_id=self._model_id,
                api_client=self._client,
                project_id=config.WATSONX_PROJECT_ID,
            )
        except Exception as e:
            raise RuntimeError(
                "Failed to initialize watsonx model "
                f"`{self._model_id}` for project `{config.WATSONX_PROJECT_ID}`. "
                "Use a model ID that is available in this watsonx project/region. "
                f"Original error: {e}"
            ) from e

    @property
    def model_name(self) -> str:
        return self._model_id

    @property
    def model_source(self) -> str:
        return "watsonx"

    def _build_client(self) -> Any:
        """Create and return an authenticated watsonx APIClient."""
        from ibm_watsonx_ai import APIClient, Credentials

        credentials = Credentials(
            url=config.WATSONX_URL,
            api_key=config.WATSONX_API_KEY,
        )
        return APIClient(credentials)

    def _build_chat_message(self, prompt: str, images: list[str] | None) -> dict:
        """
        Build a watsonx-compatible chat message.

        For text-only calls, `content` is a plain string.
        For multimodal calls, `content` is an array with text + image_url blocks.
        """
        if not images:
            return {"role": "user", "content": prompt}

        content: list[dict] = [{"type": "text", "text": prompt}]
        for image_b64 in images:
            # Most inbound images are raw base64 without MIME metadata.
            # JPEG is a safe default for camera/video frames.
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"},
                }
            )

        return {"role": "user", "content": content}

    def generate(self, prompt: str, images: list[str] | None = None) -> str:
        """
        Send prompt to watsonx and return the generated text.

        Tries the chat API first (current endpoint). Falls back to generate_text
        for models that don't support chat (e.g. llama-3-1-8b).
        """
        user_message = self._build_chat_message(prompt, images)
        try:
            response = self._model.chat(
                messages=[user_message],
                params={
                    "max_tokens": self._params["max_tokens"],
                    "temperature": self._params["temperature"],
                    "repetition_penalty": self._params["repetition_penalty"],
                },
            )
            return response["choices"][0]["message"]["content"].strip()
        except Exception as e:
            err = str(e)

            if images and (
                "image" in err.lower()
                or "multimodal" in err.lower()
                or "does not support" in err.lower()
            ):
                raise RuntimeError(
                    "Current watsonx model does not support image inputs. "
                    f"Model in use: `{self._model_id}`. "
                    "Set `WATSONX_VALIDATION_MODEL_ID` to a vision-capable model "
                    "(for example, a Llama vision instruct variant available in your watsonx region/project)."
                ) from e

            # Some older/smaller models (e.g. llama-3-1-8b) don't support the
            # chat endpoint — fall back to the generate API.
            if "function_text_chat" in err or "does not support function" in err:
                if images:
                    raise RuntimeError(
                        "Image input is not supported on the watsonx text generation fallback API. "
                        f"Model in use: `{self._model_id}`. "
                        "Use a vision-capable chat model for image validation."
                    ) from e
                return self._model.generate_text(
                    prompt=prompt,
                    params={
                        "max_new_tokens": self._params["max_new_tokens"],
                        "temperature": self._params["temperature"],
                        "repetition_penalty": self._params["repetition_penalty"],
                    },
                    guardrails=False,
                )
            raise


def get_llm_agent(purpose: str = "default") -> BaseAgent:
    """
    Factory function to retrieve the configured LLM agent.
    """
    if config.LLM_PROVIDER == "watsonx":
        if purpose == "generation":
            model_id = getattr(config, "WATSONX_GENERATION_MODEL_ID", config.WATSONX_MODEL_ID)
        elif purpose == "validation":
            model_id = getattr(config, "WATSONX_VALIDATION_MODEL_ID", config.WATSONX_MODEL_ID)
        else:
            model_id = config.WATSONX_MODEL_ID
        return GraniteAgent(model_id=model_id)
    else:
        if purpose == "generation":
            model_name = getattr(config, "OLLAMA_GENERATION_MODEL", config.OLLAMA_MODEL)
        elif purpose == "validation":
            model_name = getattr(config, "OLLAMA_VALIDATION_MODEL", config.OLLAMA_MODEL)
        else:
            model_name = config.OLLAMA_MODEL
        return OllamaAgent(model_name=model_name)

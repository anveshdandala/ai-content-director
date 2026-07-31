"""
agents/guiding_agent.py

GuidingAgent — orchestrates the POST /guide flow.

Prompt construction lives in agents/prompts/guide_prompts.py.
Model wiring lives in agents/llm_client.py.
This file is *only* orchestration: call prompt builder → call model → parse.
"""

import json

from agents.base import parse_json_response
from agents.llm_client import get_llm_agent
from agents.prompts.guide_prompts import build_guide_prompt


class GuidingAgent:
    """
    Orchestrates the content-guide generation flow.

    Args:
        model: Any BaseAgent subclass. Defaults to configured LLM.
               Swap here to use a different model without touching anything else.
    """

    def __init__(self, model=None):
        self._model = model or get_llm_agent("generation")

    def run(
        self,
        idea: str,
        content_type: str = "",
        platform: str = "",
        creator_context: dict | None = None,
    ) -> dict:
        """
        Generate a structured content guide.

        Returns a dict ready to be serialised as the API response.
        Raises ValueError if the model returns malformed JSON.
        """
        prompt = build_guide_prompt(idea, content_type, platform, creator_context=creator_context)
        raw_text = self._model.generate(prompt)

        try:
            guide = parse_json_response(raw_text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Model returned non-JSON output: {raw_text[:200]}") from exc

        return {
            "guide": guide,
            "model": self._model.model_name,
            "source": self._model.model_source,
        }

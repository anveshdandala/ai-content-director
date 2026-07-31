"""
agents/validation_agent.py

ValidationAgent — orchestrates the POST /validate flow.

All prompt strings live in agents/prompts/validate_prompts.py and
agents/prompts/video_prompts.py.
Video frame extraction lives in agents/video_analyzer.py.
This file is *only* orchestration: route to image/video path → call prompts
→ call model → parse → return.
"""

import json
import time

import config
from agents.base import parse_json_response
from agents.llm_client import OllamaAgent, get_llm_agent
from agents.video_analyzer import extract_key_frames
from agents.prompts.validate_prompts import build_critique_prompt, build_video_review_prompt
from agents.prompts.video_prompts import build_frame_prompt, build_summary_prompt


class ValidationAgent:
    """
    Orchestrates the draft validation flow.

    Two public entry points:
      run()       — image or text draft critique
      run_video() — frame-by-frame video analysis + holistic summary
    """

    def __init__(self, model=None):
        self._model = model or get_llm_agent("validation")
        self._vision_fallback = OllamaAgent(model_name=config.OLLAMA_VALIDATION_MODEL)

    # ------------------------------------------------------------------
    # Public entry points
    # ------------------------------------------------------------------

    def run(
        self,
        draft_description: str,
        image_base64: str | None = None,
        platform: str = "",
        content_type: str = "",
        creator_context: dict | None = None,
    ) -> dict:
        """Generate a structured critique for a text or image draft."""
        prompt = build_critique_prompt(
            draft_description,
            has_image=bool(image_base64),
            platform=platform,
            content_type=content_type,
            creator_context=creator_context,
        )
        images = [image_base64] if image_base64 else None
        raw = self._generate(prompt, images=images)

        try:
            review = parse_json_response(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Model returned non-JSON output: {raw[:200]}") from exc

        _sanitize_feedback(review)
        return review

    def run_video(
        self,
        video_path: str,
        draft_description: str = "",
        platform: str = "",
        content_type: str = "",
        creator_context: dict | None = None,
    ) -> dict:
        """
        Analyse a video file:
          1. Extract key frames (count scales with duration via video_analyzer).
          2. Sequential per-frame pass with rolling prior-frame context.
          3. Holistic summary call using first frame + all per-frame notes.
          4. Standard review call to produce scores/feedback/captions shape.

        Returns the standard validate dict plus videoAnalysis and frameAnalysis keys.
        """
        frames, duration = extract_key_frames(video_path)
        if not frames:
            raise ValueError("No frames could be extracted from the video.")

        n_frames = len(frames)
        frame_feedback: list[dict] = []

        # --- per-frame pass ---
        for i, frame_b64 in enumerate(frames):
            tf = time.time()
            prompt = build_frame_prompt(i, n_frames, platform, frame_feedback)
            print(f"[validate] frame {i + 1}/{n_frames} → model call start")
            raw = self._generate(prompt, images=[frame_b64])
            print(f"[validate] frame {i + 1}/{n_frames} → done  elapsed={time.time() - tf:.1f}s")
            try:
                frame_feedback.append(parse_json_response(raw))
            except json.JSONDecodeError:
                frame_feedback.append({"frame": i + 1, "raw": raw[:300]})

        # --- holistic summary pass ---
        summary_prompt = build_summary_prompt(platform, duration, n_frames, frame_feedback, creator_context)
        print("[validate] summary → model call start")
        ts = time.time()
        raw_summary = self._generate(summary_prompt, images=[frames[0]])
        print(f"[validate] summary → done  elapsed={time.time() - ts:.1f}s")

        try:
            video_analysis = parse_json_response(raw_summary)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Model returned non-JSON video summary: {raw_summary[:200]}") from exc

        # --- standard review shape ---
        review_prompt = build_video_review_prompt(
            draft_description, platform, content_type, video_analysis, creator_context
        )
        raw_review = self._model.generate(review_prompt)
        try:
            review = parse_json_response(raw_review)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Model returned non-JSON video review: {raw_review[:200]}") from exc

        _sanitize_feedback(review)
        review["videoAnalysis"] = video_analysis
        review["frameAnalysis"] = frame_feedback
        return review

    def _generate(self, prompt: str, images: list[str] | None = None) -> str:
        """Use watsonx for text-only validation and Ollama for any image-bearing request."""
        if images:
            print(
                "[validate] using Ollama vision model "
                f"`{config.OLLAMA_VALIDATION_MODEL}` for image validation"
            )
            return self._vision_fallback.generate(prompt, images=images)

        return self._model.generate(prompt, images=None)


# ---------------------------------------------------------------------------
# Module-level helpers (not agent-specific)
# ---------------------------------------------------------------------------

def _sanitize_feedback(review: dict) -> None:
    """Coerce any list-valued feedback fields to strings (model quirk guard)."""
    if isinstance(review, dict) and isinstance(review.get("feedback"), dict):
        for key in ("whatIsWorking", "areasToImprove", "directorNotes"):
            val = review["feedback"].get(key)
            if isinstance(val, list):
                review["feedback"][key] = " ".join(str(item) for item in val).strip()

"""
agents/prompts/video_prompts.py

Prompt builders for the per-frame and holistic-summary passes of the video
analysis pipeline inside ValidationAgent.
"""

import json

from agents.context_classifier import build_context_block


def build_frame_prompt(
    frame_index: int,
    total_frames: int,
    platform: str,
    previous_feedback: list[dict],
) -> str:
    """Single-frame analysis prompt with rolling context from prior frames."""
    if previous_feedback:
        previous_context = (
            f"What you've seen so far in previous frames:\n"
            f"{json.dumps(previous_feedback, indent=2)}\n\n"
            f"Now looking at frame {frame_index + 1} of {total_frames}, "
            f"continuing from where you left off."
        )
    else:
        previous_context = "This is the opening frame of the video."

    return f"""You are analyzing a {platform or 'social media'} video frame by frame.

{previous_context}

Analyze this frame in context of what came before:
- Does it maintain visual consistency with previous frames?
- Does the story/content progress logically?
- Composition, lighting, subject focus of this frame specifically

Return JSON only:
{{
  "frame": {frame_index + 1},
  "composition": "...",
  "lighting": "...",
  "story_progression": "...",
  "consistency_with_previous": "...",
  "issues": ["..."]
}}"""


def build_summary_prompt(
    platform: str,
    duration: float,
    n_frames: int,
    frame_feedback: list[dict],
    creator_context: dict | None = None,
) -> str:
    """Holistic video assessment prompt fed the full frame-by-frame analysis."""
    ctx = build_context_block(creator_context) if creator_context else ""

    return f"""You analyzed a {platform or 'social media'} video ({duration:.1f}s) \
across {n_frames} frames sequentially.
{ctx}
Here is the complete frame-by-frame analysis:
{json.dumps(frame_feedback, indent=2)}

Now give a holistic video assessment in JSON:
{{
  "hook_strength": "...",
  "story_arc": "does it have a clear beginning, middle, end?",
  "visual_consistency": "...",
  "pacing": "...",
  "top_issues": ["..."],
  "improvements": ["..."],
  "publish_ready": true
}}

Return ONLY the JSON object — no markdown fences, no explanation."""

"""
agents/prompts/validate_prompts.py

Prompt builders for the image/text critique path of ValidationAgent.
"""

from agents.context_classifier import build_context_block

try:
    from KB.retriever import get_relevant_context
    _RAG_ENABLED = True
except Exception:
    _RAG_ENABLED = False


def _rag_block(query: str) -> str:
    if not _RAG_ENABLED:
        return ""
    try:
        chunks = get_relevant_context(query, collection_name="report", n=4)
        if chunks:
            return f"""Relevant engagement trend data from our knowledge base \
(use this to ground your posting strategy and hashtag recommendations):
---
{chunks}
---
"""
    except Exception:
        pass
    return ""


def build_critique_prompt(
    draft_description: str,
    has_image: bool,
    platform: str = "",
    content_type: str = "",
    creator_context: dict | None = None,
) -> str:
    """Full prompt for the image/text critique call."""
    image_clause = (
        "The user has uploaded a screenshot/frame of their draft."
        if has_image
        else "No image was uploaded."
    )
    rag = _rag_block(f"{draft_description} {content_type or ''} {platform or ''}".strip())
    ctx = build_context_block(creator_context) if creator_context else ""

    return f"""You are an expert content creator and creative editor reviewing a social media draft.
{ctx}
Draft Description:
"{draft_description}"

Platform: {platform or "unspecified"}
Content Type: {content_type or "unspecified"}

{image_clause}
{rag}
Critique the draft and generate an evaluation report in valid JSON with this exact shape:
{{
  "scores": {{
    "composition": "<Grade e.g. A, B+, C>",
    "lighting": "<Grade e.g. A, B+, C>",
    "hook": "<Grade e.g. A, B+, C>",
    "pacing": "<Grade e.g. A, B+, C>"
  }},
  "feedback": {{
    "whatIsWorking": "<detailed critique of what is working well in the draft>",
    "areasToImprove": "<detailed high-priority revisions needed>",
    "directorNotes": "<an editorial note / tip from the creator's perspective>"
  }},
  "captions": [
    {{"text": "<option 1 caption>", "vibe": "<vibe e.g. Bold, Story-driven>"}},
    {{"text": "<option 2 caption>", "vibe": "<vibe e.g. Humorous, Analytical>"}}
  ],
  "hashtags": ["<tag1>", "<tag2>", "<tag3>", "<tag4>", "<tag5>"],
  "postingStrategy": {{
    "bestTime": "<best day and time to post, e.g. Sundays at 8:00 PM>",
    "rationale": "<brief explanation why this time is optimal for this content type>"
  }},
  "trendInsights": "<2-3 sentences summarising what the engagement data tells us — or null if no data was available>"
}}

Return ONLY the JSON object — no markdown fences, no explanation."""


def build_video_review_prompt(
    draft_description: str,
    platform: str,
    content_type: str,
    video_analysis: dict,
    creator_context: dict | None = None,
) -> str:
    """
    Given a completed video_analysis dict, ask the model to produce the
    standard scores/feedback/captions/hashtags/postingStrategy shape.
    """
    import json
    ctx = build_context_block(creator_context) if creator_context else ""

    return f"""You are an expert content creator reviewing a {platform or 'social media'} video draft.
{ctx}
Draft description: "{draft_description}"
Platform: {platform or 'unspecified'}
Content Type: {content_type or 'unspecified'}

Video analysis summary:
{json.dumps(video_analysis, indent=2)}

Based on the video analysis above, produce an evaluation report in valid JSON with this exact shape:
{{
  "scores": {{
    "composition": "<Grade e.g. A, B+, C>",
    "lighting": "<Grade e.g. A, B+, C>",
    "hook": "<Grade e.g. A, B+, C>",
    "pacing": "<Grade e.g. A, B+, C>"
  }},
  "feedback": {{
    "whatIsWorking": "<what is working well>",
    "areasToImprove": "<high-priority revisions>",
    "directorNotes": "<editorial tip>"
  }},
  "captions": [
    {{"text": "<option 1>", "vibe": "<vibe>"}},
    {{"text": "<option 2>", "vibe": "<vibe>"}}
  ],
  "hashtags": ["<tag1>", "<tag2>", "<tag3>", "<tag4>", "<tag5>"],
  "postingStrategy": {{
    "bestTime": "<best day and time>",
    "rationale": "<why>"
  }},
  "trendInsights": null
}}

Return ONLY the JSON object — no markdown fences, no explanation."""

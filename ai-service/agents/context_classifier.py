"""
agents/context_classifier.py

Lightweight intent classifier.  Called once per request before any agent runs.
Returns a small context dict that every downstream agent uses to tailor its advice.

Design notes:
- Uses the generation model (text-only, cheap single call).
- All failures are non-fatal: returns a safe DEFAULT_CONTEXT so the rest of
  the pipeline always gets a dict it can read, even if the LLM is unavailable.
- The creator_guidance / platform_guidance dicts are the primary levers for
  output quality — expand the bullet points here, not in the agents.
"""

import json
from agents.base import parse_json_response
from agents.llm_client import get_llm_agent

# ---------------------------------------------------------------------------
# Guidance tables — the most important thing to keep expanded.
# Add 2-3 DO / DON'T bullets per type as the product grows.
# ---------------------------------------------------------------------------

CREATOR_GUIDANCE: dict[str, str] = {
    "filmmaker": (
        "Focus on cinematography, color grading, and narrative structure. "
        "DO: reference shot types (wide, close-up, POV), colour palette, and story arc. "
        "DO: suggest non-linear cuts, match cuts, and pacing relative to score. "
        "DON'T: give trending-audio or hashtag-growth advice — that's not their priority."
    ),
    "amv_editor": (
        "This creator edits existing footage (anime, film, sports) to music — they shoot nothing. "
        "DO: focus on beat-sync, clip timing, transition style, and emotional arc across the edit. "
        "DO: reference colour-grading and masking techniques common in AMV/edit culture. "
        "DON'T: give any shooting, lighting, or location advice — they have no camera."
    ),
    "photographer": (
        "Focus on composition (rule of thirds, leading lines), lighting (golden hour, catchlights), "
        "and post-processing style (presets, masking, clarity). "
        "DO: suggest cropping ratios suited to the target platform. "
        "DON'T: give video-pacing or audio advice."
    ),
    "content_creator": (
        "Focus on hook strength (first 2 seconds), trending format adoption, and platform-native style. "
        "DO: suggest text overlays, captions, and trending audio or sounds. "
        "DO: reference the creator economy — consistency, niche authority, call-to-action placement. "
        "DON'T: give long-form narrative or cinematic depth advice unless explicitly requested."
    ),
    "musician": (
        "Focus on audio quality, visual accompaniment that doesn't distract from the music, "
        "and lyric/visualiser treatment. "
        "DO: suggest waveform overlays, album-art motion, live performance framing. "
        "DON'T: suggest advice that prioritises visuals over sound."
    ),
    "brand": (
        "Focus on product visibility, brand consistency (colours, fonts, logo placement), and CTA clarity. "
        "DO: suggest lifestyle-framing, benefit-led hooks, and clear purchase prompts. "
        "DO: prioritise watch-time and click-through metrics over artistic expression. "
        "DON'T: suggest experimental or abstract creative approaches that dilute brand recall."
    ),
    "educator": (
        "Focus on clarity, logical structure, information hierarchy, and viewer retention. "
        "DO: suggest chapter markers, recap hooks, on-screen text reinforcing key points. "
        "DO: recommend pacing that gives viewers time to absorb information. "
        "DON'T: recommend fast cuts or trend-chasing that distracts from content comprehension."
    ),
    "gamer": (
        "Focus on gameplay highlights, reaction capture (face-cam framing), and commentary pacing. "
        "DO: suggest clip selection for peak moments, hype music, and stream-to-clip workflow tips. "
        "DO: reference platform norms — Twitch clip culture vs YouTube long-form vs TikTok highlights. "
        "DON'T: give advice suited to polished cinematic production."
    ),
}

PLATFORM_GUIDANCE: dict[str, str] = {
    "tiktok": (
        "Hook in the FIRST 2 SECONDS or viewers scroll. Vertical 9:16 only. "
        "Trending audio dramatically boosts distribution — reference it. "
        "Captions / text overlays are expected by a significant portion of the audience."
    ),
    "instagram": (
        "Aesthetic and save-worthiness drive distribution. "
        "Reels favour original audio and early engagement signals. "
        "Carousel posts have the highest average reach — recommend when appropriate. "
        "Hashtags still contribute to discovery; 5-10 targeted tags outperform 30 generic ones."
    ),
    "youtube": (
        "Thumbnail + title decides click-through rate — treat them as part of the content. "
        "First 30 seconds determine audience retention; front-load the value. "
        "Chapters / timestamps improve watch-time on videos over 5 minutes. "
        "Shorts (< 60 s) have a separate algorithm — don't cross-post long-form directly."
    ),
    "twitter": (
        "Native video auto-plays muted — captions are essential. "
        "Shorter is better; under 45 seconds maximises completion rate. "
        "Hook copy in the tweet text matters as much as the video itself."
    ),
    "linkedin": (
        "Professional, value-first tone. No fluff or entertainment-led openers. "
        "The first line of the post text is the hook — make it a strong statement or question. "
        "Square (1:1) or vertical (4:5) video outperforms landscape on mobile feed."
    ),
    "general": (
        "No single platform target. Recommend square or vertical formats for broadest compatibility. "
        "Prioritise clarity of message over platform-specific trends."
    ),
}

GOAL_GUIDANCE: dict[str, str] = {
    "grow_audience": "Optimise for shares, saves, and follows. Suggest collabs, trends, and community hooks.",
    "promote_product": "Lead with the problem the product solves. CTA should be specific and early.",
    "artistic_expression": "Prioritise creative risk, unique visual language, and emotional resonance over metrics.",
    "educate": "Value delivery first. Structure content so the viewer leaves knowing something new.",
    "entertain": "Energy, pacing, and surprise matter most. Don't overstay the welcome.",
}

# Returned when classification fails — keeps downstream agents unblocked.
DEFAULT_CONTEXT: dict = {
    "creator_type": "content_creator",
    "content_type": "reel",
    "platform": "general",
    "goal": "grow_audience",
    "tone": "casual",
}

# ---------------------------------------------------------------------------
# Classifier
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """Analyze the user's creative intent and return ONLY this JSON, nothing else:
{
  "creator_type": one of ["filmmaker", "amv_editor", "photographer", "content_creator", "musician", "brand", "educator", "gamer"],
  "content_type": one of ["video_edit", "original_video", "photo", "reel", "short_film", "music_video", "tutorial", "review"],
  "platform": one of ["tiktok", "instagram", "youtube", "twitter", "linkedin", "general"],
  "goal": one of ["grow_audience", "promote_product", "artistic_expression", "educate", "entertain"],
  "tone": one of ["cinematic", "casual", "professional", "energetic", "emotional", "humorous"]
}
Be decisive. Pick the closest match even if not perfect.
Return ONLY the JSON object — no markdown, no explanation."""


def classify_intent(user_input: str, platform_hint: str = "", content_type_hint: str = "") -> dict:
    """
    Classify the creator's intent from free-text input.

    Args:
        user_input:        The raw idea / draft description from the user.
        platform_hint:     Platform already selected in the UI (optional, strengthens classification).
        content_type_hint: Content type already selected in the UI (optional).

    Returns:
        A context dict with keys: creator_type, content_type, platform, goal, tone.
        Falls back to DEFAULT_CONTEXT on any error so callers are never blocked.
    """
    # Build a richer input if the UI already provided structured hints
    enriched_input = user_input
    if platform_hint or content_type_hint:
        enriched_input = (
            f"{user_input}\n\n"
            f"[UI context — Platform: {platform_hint or 'unspecified'}, "
            f"Content type: {content_type_hint or 'unspecified'}]"
        )

    prompt = f"{_SYSTEM_PROMPT}\n\nUser input:\n{enriched_input}"

    try:
        model = get_llm_agent("generation")
        raw = model.generate(prompt)
        context = parse_json_response(raw)

        # Validate all required keys are present; fill missing ones from defaults
        for key, default_val in DEFAULT_CONTEXT.items():
            if key not in context or not context[key]:
                context[key] = default_val

        return context
    except Exception as exc:
        print(f"[classifier] failed ({type(exc).__name__}: {exc}) — using default context")
        return DEFAULT_CONTEXT.copy()


# ---------------------------------------------------------------------------
# Helper: build the context block injected into every agent prompt
# ---------------------------------------------------------------------------

def build_context_block(context: dict) -> str:
    """
    Render the classified context into a concise prompt block.
    Every agent prepends this before its own instructions.
    """
    creator = context.get("creator_type", "content_creator")
    platform = context.get("platform", "general")
    goal = context.get("goal", "grow_audience")
    tone = context.get("tone", "casual")
    content = context.get("content_type", "reel")

    creator_tip = CREATOR_GUIDANCE.get(creator, "")
    platform_tip = PLATFORM_GUIDANCE.get(platform, PLATFORM_GUIDANCE["general"])
    goal_tip = GOAL_GUIDANCE.get(goal, "")

    return f"""=== CREATOR CONTEXT (inferred — tailor all advice accordingly) ===
            Creator type : {creator}
            Content type : {content}
            Platform     : {platform}
            Goal         : {goal}
            Tone         : {tone}

            Creator-specific rules:
            {creator_tip}

            Platform rules:
            {platform_tip}

            Goal focus:
            {goal_tip}
            === END CONTEXT ===
            """

"""
agents/prompts/guide_prompts.py

All prompt-building logic for the GuidingAgent (/guide flow).
Separated from the agent class so prompts can be read, tested, and iterated
without touching orchestration logic.
"""

from agents.context_classifier import build_context_block

try:
    from KB.retriever import get_relevant_context
    _RAG_ENABLED = True
except Exception:
    _RAG_ENABLED = False


# ---------------------------------------------------------------------------
# Format instructions per content type
# ---------------------------------------------------------------------------

def _format_instructions(content_type: str) -> str:
    ct = (content_type or "").lower()

    if "video" in ct or "reel" in ct:
        return """For a Video/Reel, design it scene-by-scene/shot-by-shot.
In the "sections" array:
- Each item represents a specific chronological Shot or Scene.
- "heading" format: "Shot X: <Focus or Description> (<duration>)"
- "points": Exactly 3 bullets:
  1. "Visual: <Visual action / subject on screen>"
  2. "Audio: <Voiceover script or sound effect / music cue>"
  3. "Director Cue: <Camera angle, transition, or pacing tip>"
"estimated_length" should be in seconds (e.g., "15 seconds", "60 seconds")."""

    if "image" in ct:
        return """For a Single Image post, design the visual details and surrounding copy.
In the "sections" array:
- Each item represents a layout or narrative element of the image.
- "heading" format: "Section X: <Layout Focus>"
- "points": Exactly 3 bullets:
  1. "Visual: <Core subject, background, lighting, and style recommendation>"
  2. "Graphics: <On-image text overlays, branding, or stickers if any>"
  3. "Caption Outline: <Suggested narrative focus or talking points>"
"estimated_length" should be "1 image post"."""

    if "carousel" in ct:
        return """For a Carousel (slide deck), design it slide-by-slide.
In the "sections" array:
- Each item represents a single Slide.
- "heading" format: "Slide X: <Slide Theme/Title>"
- "points": Exactly 3 bullets:
  1. "Visual: <Visual layout, image description, or background graphic>"
  2. "Text Overlay: <On-slide text, keep it short and punchy>"
  3. "Swipe Trigger: <Action cue to encourage swiping or reading caption>"
"estimated_length" should count slides (e.g., "6 slides")."""

    if "infographic" in ct:
        return """For an Infographic, design it section-by-section.
In the "sections" array:
- Each item represents a design block or section of the infographic.
- "heading" format: "Section X: <Section Theme/Title>"
- "points": Exactly 3 bullets:
  1. "Layout Concept: <Visual metaphor, diagram, or chart suggestion>"
  2. "Data/Copy: <Key stats, text copy, or headers to display>"
  3. "Design Tip: <Color emphasis, hierarchy, or icon recommendations>"
"estimated_length" should represent print/pixel layout (e.g., "1-page graphic", "1200x1600px")."""

    if "interactive" in ct:
        return """For an Interactive Story (e.g. Instagram Poll, Quiz, branching story), design it frame-by-frame.
In the "sections" array:
- Each item represents a sequential frame or a branched pathway.
- "heading" format: "Frame X: <Sticker/Interaction Focus>"
- "points": Exactly 3 bullets:
  1. "Interactive Element: <Poll question, sliding scale, or open quiz details>"
  2. "Visual Story: <Background image, video clip, or selfie design>"
  3. "Engagement Hack: <Sticker placement, follow-up prompt, or redirection>"
"estimated_length" should represent frame count (e.g., "4 tap-through screens")."""

    # default
    return """Design a structured guide with logical sections.
In the "sections" array:
- Each item is a key section of the content.
- "heading" format: "Part X: <Section Heading>"
- "points": Bulleted list of talking points, tips, or outline items.
"estimated_length" can be words or seconds (e.g., "500 words")."""


# ---------------------------------------------------------------------------
# RAG retrieval
# ---------------------------------------------------------------------------

def _rag_block(query: str) -> str:
    if not _RAG_ENABLED:
        return ""
    try:
        chunks = get_relevant_context(query, collection_name="report", n=3)
        if chunks:
            return f"""Relevant trend data from our knowledge base:
---
{chunks}
---
Use the above data to inform your recommendations where relevant.
"""
    except Exception:
        pass
    return ""


# ---------------------------------------------------------------------------
# Public builder
# ---------------------------------------------------------------------------

def build_guide_prompt(idea: str, content_type: str, platform: str, creator_context: dict | None = None) -> str:
    """Return the full system + task prompt for the GuidingAgent."""
    rag = _rag_block(f"{idea} {content_type or ''} {platform or ''}".strip())
    ctx = build_context_block(creator_context) if creator_context else ""
    fmt = _format_instructions(content_type)

    return f"""You are an expert content strategist and creative director.
{ctx}{rag}
A creator has the following idea:
"{idea}"

Content type: {content_type or "unspecified"}
Platform:     {platform or "unspecified"}

{fmt}

Generate a structured content guide in valid JSON with this exact shape:
{{
  "title": "<catchy title for the piece>",
  "hook": "<one-sentence opening hook>",
  "sections": [
    {{"heading": "<section heading>", "points": ["<bullet 1>", "<bullet 2>", "<bullet 3>"]}}
  ],
  "cta": "<call to action>",
  "hashtags": ["<tag1>", "<tag2>"],
  "estimated_length": "<estimated length matching the format instructions>"
}}

Return ONLY the JSON object — no markdown fences, no explanation."""

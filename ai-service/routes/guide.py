"""
routes/guide.py  —  POST /guide

Thin HTTP layer: validate request → classify intent → delegate to GuidingAgent → respond.
No prompt strings, no model calls, no business logic here.
"""

import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from agents.guiding_agent import GuidingAgent
from agents.context_classifier import classify_intent

router = APIRouter()


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

class GuideRequest(BaseModel):
    idea: str
    content_type: str | None = Field(default="", alias="contentType")
    platform: str | None = Field(default="")

    model_config = {"populate_by_name": True}


class GuideResponse(BaseModel):
    guide: dict
    model: str
    source: str


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

@router.post("/guide", response_model=GuideResponse)
def generate(body: GuideRequest):
    t0 = time.time()

    creator_context = classify_intent(
        body.idea,
        platform_hint=body.platform or "",
        content_type_hint=body.content_type or "",
    )
    print(f"[guide] classified  type={creator_context['creator_type']}  elapsed={time.time()-t0:.1f}s")

    agent = GuidingAgent()
    try:
        result = agent.run(
            idea=body.idea,
            content_type=body.content_type,
            platform=body.platform,
            creator_context=creator_context,
        )
        return GuideResponse(
            guide=result["guide"],
            model=result["model"],
            source=result["source"],
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

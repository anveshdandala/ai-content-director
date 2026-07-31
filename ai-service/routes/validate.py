"""
routes/validate.py  —  POST /validate

Thin HTTP layer: validate request → classify intent → delegate to ValidationAgent → respond.
Handles two sub-paths transparently:
  - video_url present  → download temp file → run_video()
  - otherwise          → image or text     → run()
"""

import os
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from agents.validation_agent import ValidationAgent
from agents.context_classifier import classify_intent
from routes.media import get_image_base64, download_video

router = APIRouter()


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

class ValidateRequest(BaseModel):
    draft_description: str | None = Field(default="", alias="draftDescription")
    image_base64: str | None = Field(default=None, alias="imageBase64")
    mime_type: str | None = Field(default=None, alias="mimeType")
    video_url: str | None = Field(default=None, alias="videoUrl")
    platform: str | None = Field(default="")
    content_type: str | None = Field(default="", alias="contentType")

    model_config = {"populate_by_name": True}


class ValidateResponse(BaseModel):
    scores: dict
    feedback: dict
    captions: list
    hashtags: list
    postingStrategy: dict
    trendInsights: str | None = None
    videoAnalysis: dict | None = None
    frameAnalysis: list | None = None


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

@router.post("/validate", response_model=ValidateResponse)
def validate(body: ValidateRequest):
    t0 = time.time()

    platform = body.platform or ""
    content_type = body.content_type or ""
    draft_description = body.draft_description or ""

    if not draft_description and not body.image_base64 and not body.video_url:
        raise HTTPException(
            status_code=400,
            detail="draftDescription, imageBase64, or videoUrl is required",
        )

    creator_context = classify_intent(
        draft_description or body.video_url or "",
        platform_hint=platform,
        content_type_hint=content_type,
    )
    print(f"[validate] classified  type={creator_context['creator_type']}  elapsed={time.time()-t0:.1f}s")

    # ---- video path --------------------------------------------------------
    if body.video_url:
        tmp_path = None
        print(f"[validate] video start  url={body.video_url[:80]}")
        try:
            agent = ValidationAgent()
            t1 = time.time()
            tmp_path = download_video(body.video_url)
            print(f"[validate] video downloaded  elapsed={time.time()-t1:.1f}s  path={tmp_path}")

            t2 = time.time()
            result = agent.run_video(
                video_path=tmp_path,
                draft_description=draft_description,
                platform=platform,
                content_type=content_type,
                creator_context=creator_context,
            )
            print(f"[validate] run_video done  elapsed={time.time()-t2:.1f}s  total={time.time()-t0:.1f}s")
        except ValueError as e:
            print(f"[validate] ValueError after {time.time()-t0:.1f}s: {e}")
            raise HTTPException(status_code=422, detail=str(e))
        except Exception as e:
            print(f"[validate] Exception after {time.time()-t0:.1f}s: {type(e).__name__}: {e}")
            raise HTTPException(status_code=500, detail=str(e))
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)
        return ValidateResponse(
            scores=result["scores"],
            feedback=result["feedback"],
            captions=result["captions"],
            hashtags=result["hashtags"],
            postingStrategy=result["postingStrategy"],
            trendInsights=result.get("trendInsights"),
            videoAnalysis=result.get("videoAnalysis"),
            frameAnalysis=result.get("frameAnalysis"),
        )

    # ---- image / text path -------------------------------------------------
    print(f"[validate] {'image' if body.image_base64 else 'text'} start")
    image_base64 = get_image_base64(body.image_base64)
    if image_base64:
        print(f"[validate] image fetched/decoded  elapsed={time.time()-t0:.1f}s")
    try:
        agent = ValidationAgent()
        t1 = time.time()
        result = agent.run(
            draft_description=draft_description,
            image_base64=image_base64,
            platform=platform,
            content_type=content_type,
            creator_context=creator_context,
        )
        print(f"[validate] run done  elapsed={time.time()-t1:.1f}s  total={time.time()-t0:.1f}s")
        return ValidateResponse(
            scores=result["scores"],
            feedback=result["feedback"],
            captions=result["captions"],
            hashtags=result["hashtags"],
            postingStrategy=result["postingStrategy"],
            trendInsights=result.get("trendInsights"),
        )
    except ValueError as e:
        print(f"[validate] ValueError after {time.time()-t0:.1f}s: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    except RuntimeError as e:
        print(f"[validate] RuntimeError after {time.time()-t0:.1f}s: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        print(f"[validate] Exception after {time.time()-t0:.1f}s: {type(e).__name__}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

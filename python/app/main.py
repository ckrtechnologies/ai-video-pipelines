from __future__ import annotations

from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from app.config import settings
from app.services.beat_generator import generate_beats, generate_topic_ideas
from app.services.registry import list_pipelines, load_pipeline_adapter

app = FastAPI(title="AI Video Pipelines Internal Python API", version="1.0.0")


def verify_internal_key(x_internal_key: str = Header(default="")) -> None:
    if x_internal_key != settings.internal_api_key:
        raise HTTPException(status_code=401, detail="Invalid X-Internal-Key")


class GenerateBeatsRequest(BaseModel):
    topic: str
    pipeline: str = "canvas_evolution"
    provider: str = "gemini"
    target_duration_min: int = 10
    style_id: str | None = None


class ValidateBeatsRequest(BaseModel):
    pipeline: str
    beats_json: dict[str, Any]


class GenerateTopicsRequest(BaseModel):
    niche: str
    count: int = 30
    provider: str = "claude"


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "pipelines": [p["id"] for p in list_pipelines()],
        "llm_configured": {
            "gemini": bool(settings.gemini_api_key),
            "openai": bool(settings.openai_api_key),
            "claude": bool(settings.anthropic_api_key),
        },
    }


@app.get("/pipelines", dependencies=[Depends(verify_internal_key)])
def get_pipelines() -> dict[str, Any]:
    return {"pipelines": list_pipelines()}


@app.post("/beats/validate", dependencies=[Depends(verify_internal_key)])
def post_validate_beats(req: ValidateBeatsRequest) -> dict[str, Any]:
    try:
        _, adapter = load_pipeline_adapter(req.pipeline)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return adapter.validate(req.beats_json)


@app.post("/beats/generate", dependencies=[Depends(verify_internal_key)])
async def post_generate_beats(req: GenerateBeatsRequest) -> dict[str, Any]:
    try:
        load_pipeline_adapter(req.pipeline)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    try:
        beats_json, audit = await generate_beats(
            topic=req.topic,
            pipeline=req.pipeline,
            provider=req.provider,
            target_duration_min=req.target_duration_min,
            style_id=req.style_id,
        )
    except ValueError as exc:
        print(f"[beats/generate 400] pipeline={req.pipeline} provider={req.provider} err={exc}", flush=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        print(f"[beats/generate 502] pipeline={req.pipeline} provider={req.provider} err={exc}", flush=True)
        raise HTTPException(status_code=502, detail=f"Beat generation failed: {exc}") from exc
    return {"beats_json": beats_json, "audit_summary": audit}


@app.post("/topics/generate", dependencies=[Depends(verify_internal_key)])
async def post_generate_topics(req: GenerateTopicsRequest) -> dict[str, Any]:
    try:
        topics = await generate_topic_ideas(req.niche, count=req.count, provider=req.provider)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Topic generation failed: {exc}") from exc
    return {"topics": topics}

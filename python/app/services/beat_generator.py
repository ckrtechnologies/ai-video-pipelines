from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.config import REPO_ROOT, settings
from app.services.registry import load_pipeline_adapter


def _extract_json_block(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if m:
        cleaned = m.group(1)
    return json.loads(cleaned)


async def _call_gemini(prompt: str) -> str:
    if not settings.gemini_api_key:
        raise ValueError("GEMINI_API_KEY is not set in python/.env")
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={settings.gemini_api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
    }
    async with httpx.AsyncClient(timeout=120.0) as client:
        r = await client.post(url, json=payload)
        r.raise_for_status()
        data = r.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


async def _call_openai(prompt: str) -> str:
    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY is not set in python/.env")
    url = "https://api.openai.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    payload = {
        "model": "gpt-4o",
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Return valid JSON only matching the requested schema."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.4,
    }
    async with httpx.AsyncClient(timeout=120.0) as client:
        r = await client.post(url, headers=headers, json=payload)
        r.raise_for_status()
        data = r.json()
    return data["choices"][0]["message"]["content"]


async def _call_claude(prompt: str) -> str:
    if not settings.anthropic_api_key:
        raise ValueError("ANTHROPIC_API_KEY is not set in python/.env")
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": settings.anthropic_api_key,
        "anthropic-version": "2023-06-01",
    }
    payload = {
        "model": "claude-3-7-sonnet-latest",
        "max_tokens": 8192,
        "messages": [{"role": "user", "content": prompt}],
    }
    async with httpx.AsyncClient(timeout=120.0) as client:
        r = await client.post(url, headers=headers, json=payload)
        r.raise_for_status()
        data = r.json()
    return data["content"][0]["text"]


async def generate_beats(
    topic: str,
    pipeline: str,
    provider: str,
    target_duration_min: int = 10,
    style_id: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Generates beats.json via Gemini, OpenAI, or Claude and validates with pipeline adapter."""
    manifest, adapter = load_pipeline_adapter(pipeline)
    prompt_path = REPO_ROOT / manifest["prompt_file"]
    guide = prompt_path.read_text(encoding="utf-8") if prompt_path.exists() else ""

    target_words = max(250, target_duration_min * 155)
    user_prompt = (
        f"{guide}\n\n"
        f"---\n"
        f"TASK: Generate a complete, production-ready `beats.json` for:\n"
        f"- Topic: {topic}\n"
        f"- Target duration: {target_duration_min} minutes (~{target_words} spoken words)\n"
        f"- Default style_id: {style_id or manifest.get('default_style', 'd01_braun_swiss_orange')}\n"
        f"- Set \"music\": false and \"burn_captions\": true.\n"
        f"Return ONLY valid JSON (no markdown commentary)."
    )

    if provider == "gemini":
        raw = await _call_gemini(user_prompt)
    elif provider == "openai":
        raw = await _call_openai(user_prompt)
    elif provider == "claude":
        raw = await _call_claude(user_prompt)
    else:
        raise ValueError(f"Unsupported LLM provider '{provider}'")

    beats_json = _extract_json_block(raw)
    audit_summary = adapter.validate(beats_json)
    return beats_json, audit_summary

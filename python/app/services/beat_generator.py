from __future__ import annotations

import asyncio
import json
import re
import shutil
from pathlib import Path
from typing import Any

import httpx

from app.config import PY_ROOT, settings
from app.services.registry import load_pipeline_adapter


def _extract_json_block(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if m:
        cleaned = m.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        # Strip trailing commas before } or ] that LLMs occasionally emit
        fixed = re.sub(r",\s*([}\]])", r"\1", cleaned)
        try:
            return json.loads(fixed)
        except json.JSONDecodeError:
            raise ValueError(f"LLM did not return valid JSON ({exc}): {text[:260]!r}") from exc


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
    headers = {
        "x-api-key": settings.anthropic_api_key,
        "anthropic-version": "2023-06-01",
    }
    async with httpx.AsyncClient(timeout=180.0) as client:
        # Discover available Claude model for this API key (prefers newest Sonnet)
        model_id = "claude-sonnet-4-20250514"
        try:
            mr = await client.get("https://api.anthropic.com/v1/models", headers=headers, timeout=15.0)
            if mr.is_success:
                ids = [m["id"] for m in mr.json().get("data", []) if "id" in m]
                sonnets = [i for i in ids if "sonnet" in i]
                if sonnets:
                    model_id = sonnets[0]
                elif ids:
                    model_id = ids[0]
        except Exception:
            pass

        payload = {
            "model": model_id,
            "max_tokens": 16384,
            "messages": [{"role": "user", "content": prompt}],
        }
        r = await client.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload)
        if not r.is_success:
            raise RuntimeError(f"Anthropic {r.status_code} (model={model_id}): {r.text}")
        data = r.json()
    for block in data.get("content", []):
        if block.get("type") == "text" and "text" in block:
            return block["text"]
    raise RuntimeError(f"Unexpected Claude response format: {data}")


async def _call_agy(prompt: str) -> str:
    agy_bin = shutil.which("agy") or "/Users/chandanmallik/.local/bin/agy"
    if not Path(agy_bin).exists():
        raise ValueError("agy CLI is not installed or not found on PATH")
    strict_prompt = (
        "CRITICAL: Do NOT call any tools. Do NOT read or write any files. "
        "Reply ONLY with a single raw JSON object starting with '{' and ending with '}'.\n\n"
        + prompt
    )
    proc = await asyncio.create_subprocess_exec(
        agy_bin,
        "-p",
        strict_prompt,
        "--output-format",
        "text",
        "--disable-slash-commands",
        cwd="/tmp",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=240.0)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise RuntimeError("agy CLI timed out after 240s")
    out = stdout_b.decode("utf-8", errors="replace").strip()
    err = stderr_b.decode("utf-8", errors="replace").strip()
    if proc.returncode != 0:
        raise RuntimeError(f"agy CLI failed ({proc.returncode}): {err[-600:] or out[-600:]}")
    if not out:
        raise RuntimeError(f"agy CLI returned empty output (stderr: {err[-400:]})")
    return out


def _normalize_llm_beats(beats_json: dict[str, Any]) -> dict[str, Any]:
    """Normalizes common LLM schema variations (e.g., chart: {x:[], y:[]}, dict nodes/layers)."""
    for b in beats_json.get("beats", []):
        ch = b.get("chart")
        if isinstance(ch, dict) and isinstance(ch.get("x"), list) and isinstance(ch.get("y"), list):
            b["chart"] = [{"x": xv, "y": yv} for xv, yv in zip(ch["x"], ch["y"])]
        cut = b.get("cutaway")
        if isinstance(cut, list):
            if len(cut) == 1 and isinstance(cut[0], dict):
                b["cutaway"] = cut[0]
            elif len(cut) >= 2:
                b["cutaway"] = {"from": str(cut[0]), "to": str(cut[-1])}
        for key in ("nodes", "layers"):
            if isinstance(b.get(key), list):
                norm = []
                for item in b[key]:
                    if isinstance(item, dict):
                        p = str(item.get("label") or item.get("title") or item.get("name") or item.get("text") or "").strip()
                        s = str(item.get("detail") or item.get("sublabel") or item.get("value") or item.get("display") or "").strip()
                        norm.append(f"{p} — {s}" if (p and s) else (p or s or str(item)))
                    else:
                        norm.append(item)
                b[key] = norm
    return beats_json


async def generate_beats(
    topic: str,
    pipeline: str,
    provider: str,
    target_duration_min: int = 10,
    style_id: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Generates beats.json via Gemini, OpenAI, or Claude and validates with pipeline adapter."""
    manifest, adapter = load_pipeline_adapter(pipeline)
    prompt_path = PY_ROOT / manifest["prompt_file"]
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
    elif provider == "agy":
        raw = await _call_agy(user_prompt)
    else:
        raise ValueError(f"Unsupported LLM provider '{provider}'")

    beats_json = _normalize_llm_beats(_extract_json_block(raw))
    audit_summary = adapter.validate(beats_json)
    return beats_json, audit_summary


async def generate_topic_ideas(
    niche: str,
    count: int = 30,
    provider: str = "claude",
) -> list[str]:
    """Generates `count` high-CTR YouTube video topics for a 30-day calendar."""
    prompt = (
        f"You are a YouTube strategist for a faceless educational channel.\n"
        f"Niche / Theme: {niche}\n"
        f"Generate exactly {count} distinct, high-retention, curiosity-driven YouTube video titles "
        f"(no duplicates, concrete hooks/numbers).\n"
        f'Return ONLY valid JSON: {{"topics": ["Title 1", "Title 2", ...]}}'
    )
    if provider == "gemini":
        raw = await _call_gemini(prompt)
    elif provider == "openai":
        raw = await _call_openai(prompt)
    elif provider == "claude":
        raw = await _call_claude(prompt)
    elif provider == "agy":
        raw = await _call_agy(prompt)
    else:
        raise ValueError(f"Unsupported LLM provider '{provider}'")

    parsed = _extract_json_block(raw)
    topics = [str(t).strip() for t in parsed.get("topics", []) if str(t).strip()]
    return topics[:count]

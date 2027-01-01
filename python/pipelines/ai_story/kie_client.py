"""Kie.ai API client for Flux Kontext image generation and Wan 3.0 image-to-video animation."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx

PY_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PY_ROOT) not in sys.path:
    sys.path.insert(0, str(PY_ROOT))

from app.config import settings

KIE_BASE_URL = "https://api.kie.ai/api/v1"


def _get_api_key() -> str:
    key = settings.kie_api_key.strip()
    if not key:
        raise RuntimeError("KIE_API_KEY is not configured in python/.env")
    return key


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {_get_api_key()}",
        "Content-Type": "application/json",
    }


def create_task(model: str, input_payload: dict[str, Any]) -> str:
    """Submit a Kie.ai job to /jobs/createTask and return taskId."""
    body = {
        "model": model,
        "input": input_payload,
    }
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(f"{KIE_BASE_URL}/jobs/createTask", headers=_headers(), json=body)
        resp.raise_for_status()
        data = resp.json()

    if data.get("code") != 200:
        raise RuntimeError(f"Kie.ai createTask failed for {model}: {data}")

    task_id = (data.get("data") or {}).get("taskId")
    if not task_id:
        raise RuntimeError(f"Kie.ai createTask missing taskId for {model}: {data}")
    return str(task_id)


def poll_task(task_id: str, timeout_sec: int = 360, poll_interval: float = 4.0) -> list[str]:
    """Poll /jobs/recordInfo until success or failure, returning resultUrls."""
    deadline = time.monotonic() + timeout_sec
    with httpx.Client(timeout=30.0) as client:
        while time.monotonic() < deadline:
            resp = client.get(
                f"{KIE_BASE_URL}/jobs/recordInfo",
                headers=_headers(),
                params={"taskId": task_id},
            )
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("code") != 200:
                raise RuntimeError(f"Kie.ai recordInfo error ({task_id}): {payload}")

            info = payload.get("data") or {}
            state = str(info.get("state", "")).lower()
            if state == "success":
                raw_json = info.get("resultJson") or "{}"
                parsed = json.loads(raw_json) if isinstance(raw_json, str) else raw_json
                urls = parsed.get("resultUrls") or parsed.get("urls") or []
                if not urls and parsed.get("url"):
                    urls = [parsed["url"]]
                if not urls:
                    raise RuntimeError(f"Kie.ai task {task_id} succeeded without resultUrls: {info}")
                return [str(u) for u in urls]
            if state in {"fail", "failed", "error"}:
                raise RuntimeError(
                    f"Kie.ai task {task_id} failed: {info.get('failMsg') or info.get('failCode') or info}"
                )

            time.sleep(poll_interval)

    raise TimeoutError(f"Kie.ai task {task_id} timed out after {timeout_sec}s")


def download_file(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        with client.stream("GET", url) as resp:
            resp.raise_for_status()
            with dest.open("wb") as f:
                for chunk in resp.iter_bytes(chunk_size=65536):
                    if chunk:
                        f.write(chunk)
    return dest


def generate_image(
    prompt: str,
    dest: Path,
    *,
    model: str = "flux1-kontext",
    aspect_ratio: str = "16:9",
    source_image_url: str | None = None,
) -> tuple[Path, str]:
    """Generate (or edit) an image via Kie.ai and return (local_path, remote_url)."""
    if model == "flux1-kontext":
        input_payload: dict[str, Any] = {
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
            "model": "flux-kontext-pro",
            "enable_translation": True,
        }
        if source_image_url:
            input_payload["input_image"] = source_image_url
    else:
        input_payload = {
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
            "resolution": "1K",
            "nsfw_checker": False,
        }
        if source_image_url:
            input_payload["input_urls"] = [source_image_url]

    task_id = create_task(model, input_payload)
    urls = poll_task(task_id, timeout_sec=180, poll_interval=2.5)
    remote_url = urls[0]
    download_file(remote_url, dest)
    return dest, remote_url


def animate_image_to_video(
    image_url: str,
    motion_prompt: str,
    dest: Path,
    *,
    model: str = "wan/3-0-video",
    duration_sec: int = 5,
    resolution: str = "720P",
) -> tuple[Path, str]:
    """Animate an anchor image into an MP4 clip via Kie.ai Wan 3.0 (or other I2V model)."""
    input_payload: dict[str, Any] = {
        "prompt": motion_prompt,
        "first_frame_url": image_url,
        "duration": str(duration_sec) if "2-6" in model else duration_sec,
        "resolution": resolution,
    }
    task_id = create_task(model, input_payload)
    urls = poll_task(task_id, timeout_sec=420, poll_interval=5.0)
    remote_url = urls[0]
    download_file(remote_url, dest)
    return dest, remote_url

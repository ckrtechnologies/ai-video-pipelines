"""Free stock video fetcher (Pexels & Pixabay) with per-video deduplication."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import httpx

PY_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PY_ROOT) not in sys.path:
    sys.path.insert(0, str(PY_ROOT))

from app.config import settings


def has_stock_api_key() -> bool:
    return bool(settings.pexels_api_key.strip() or settings.pixabay_api_key.strip())


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        with client.stream("GET", url) as resp:
            resp.raise_for_status()
            with dest.open("wb") as f:
                for chunk in resp.iter_bytes(chunk_size=65536):
                    if chunk:
                        f.write(chunk)
    return dest


def _search_pexels(query: str, used_ids: set[str], orientation: str = "landscape") -> tuple[str, str] | None:
    key = settings.pexels_api_key.strip()
    if not key:
        return None
    with httpx.Client(timeout=20.0) as client:
        resp = client.get(
            "https://api.pexels.com/videos/search",
            headers={"Authorization": key},
            params={"query": query, "orientation": orientation, "per_page": 15, "size": "medium"},
        )
        resp.raise_for_status()
        videos = resp.json().get("videos", [])

    for v in videos:
        vid_id = f"pexels:{v.get('id')}"
        if vid_id in used_ids:
            continue
        files = v.get("video_files", [])
        mp4s = [f for f in files if f.get("file_type") == "video/mp4" and f.get("link")]
        if not mp4s:
            continue
        # Prefer 1280x720 or closest >= 720p
        mp4s.sort(key=lambda f: abs(int(f.get("width") or 0) - 1280))
        return vid_id, str(mp4s[0]["link"])
    return None


def _search_pixabay(query: str, used_ids: set[str]) -> tuple[str, str] | None:
    key = settings.pixabay_api_key.strip()
    if not key:
        return None
    with httpx.Client(timeout=20.0) as client:
        resp = client.get(
            "https://pixabay.com/api/videos/",
            params={"key": key, "q": query, "per_page": 15, "safesearch": "true"},
        )
        resp.raise_for_status()
        hits = resp.json().get("hits", [])

    for h in hits:
        vid_id = f"pixabay:{h.get('id')}"
        if vid_id in used_ids:
            continue
        vids = h.get("videos", {})
        chosen = vids.get("medium") or vids.get("large") or vids.get("small")
        if chosen and chosen.get("url"):
            return vid_id, str(chosen["url"])
    return None


def fetch_stock_video(
    query: str,
    cache_dir: Path,
    used_ids: set[str],
    *,
    aspect_ratio: str = "16:9",
) -> Path | None:
    """Fetch a unique stock MP4 for `query`, or return None if unavailable."""
    orientation = "portrait" if aspect_ratio == "9:16" else "landscape"
    result = _search_pexels(query, used_ids, orientation=orientation)
    if result is None:
        result = _search_pixabay(query, used_ids)
    if result is None:
        return None

    vid_id, url = result
    used_ids.add(vid_id)
    slug = hashlib.sha1(vid_id.encode("utf-8")).hexdigest()[:12]
    dest = cache_dir / f"{vid_id.replace(':', '_')}_{slug}.mp4"
    if not dest.exists():
        _download(url, dest)
    return dest

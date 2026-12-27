from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _fmt_ts(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    m, s = divmod(sec, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def build_youtube_pack(
    topic: str,
    beats_json: dict[str, Any],
    synced_beats_path: Path | None,
    video_path: Path,
    thumbnail_path: Path | None,
    qa_report_path: Path | None,
    sync_report_path: Path | None,
    out_dir: Path,
) -> dict[str, Any]:
    """Packages final MP4, thumbnail, chapters, description, and tags into yt_metadata.json."""
    title = beats_json.get("title") or topic
    chapters: list[dict[str, str]] = []
    duration_sec = 0.0

    if synced_beats_path and synced_beats_path.exists():
        synced = json.loads(synced_beats_path.read_text(encoding="utf-8"))
        duration_sec = float(synced.get("total_duration_sec", 0.0))
        seen_chapters: set[str] = set()
        for b in synced.get("beats", []):
            ch = b.get("chapter")
            if ch and ch not in seen_chapters:
                seen_chapters.add(ch)
                chapters.append({"time": _fmt_ts(float(b.get("start_sec", 0.0))), "title": ch})

    if not chapters:
        chapters.append({"time": "00:00", "title": title})

    chapter_lines = "\n".join(f"{c['time']} {c['title']}" for c in chapters)
    description = (
        f"{title}\n\n"
        f"Chapters:\n{chapter_lines}\n\n"
        f"#tech #engineering #explained"
    )
    tags = [w.strip(",.?!") for w in topic.split() if len(w) > 2][:10]
    tags.extend(["explained", "tutorial", "deep dive"])

    pack = {
        "video_path": str(video_path),
        "thumbnail_path": str(thumbnail_path) if thumbnail_path and thumbnail_path.exists() else None,
        "qa_report_path": str(qa_report_path) if qa_report_path and qa_report_path.exists() else None,
        "sync_report_path": str(sync_report_path) if sync_report_path and sync_report_path.exists() else None,
        "yt_title": title[:100],
        "yt_description": description,
        "yt_tags": tags[:15],
        "yt_chapters": chapters,
        "duration_sec": round(duration_sec, 2),
        "file_size_bytes": video_path.stat().st_size if video_path.exists() else 0,
    }
    (out_dir / "yt_metadata.json").write_text(json.dumps(pack, indent=2) + "\n", encoding="utf-8")
    return pack

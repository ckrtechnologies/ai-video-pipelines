from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def _fmt_ts(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    m, s = divmod(sec, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def _detect_hashtags(topic: str, narr_text: str) -> list[str]:
    low = f"{topic} {narr_text}".lower()
    if any(k in low for k in ("market", "stock", "invest", "money", "compounding", "wealth", "loan", "401k", "roth", "s&p", "return")):
        return ["#personalfinance", "#investing", "#wealthbuilding", "#stockmarket", "#financialeducation"]
    if any(k in low for k in ("vlan", "network", "switch", "router", "docker", "server", "system design", "ram", "ddr", "cpu")):
        return ["#tech", "#engineering", "#computerscience", "#networking", "#explained"]
    return ["#explained", "#education", "#deepdive"]


def _extract_chapters(title: str, synced_beats: list[dict[str, Any]]) -> list[dict[str, str]]:
    chapters: list[dict[str, str]] = []
    seen_titles: set[str] = set()

    # 1. Prefer explicit `chapter` field (canvas_evolution)
    for b in synced_beats:
        ch = str(b.get("chapter", "")).strip()
        if ch and ch not in seen_titles:
            seen_titles.add(ch)
            chapters.append({"time": _fmt_ts(float(b.get("start_sec", 0.0))), "title": ch})

    if len(chapters) >= 2:
        return chapters

    # 2. Otherwise derive clean chapters from story boundaries (`pause_after_sec >= 0.08`) or ~35s intervals
    chapters = [{"time": "00:00", "title": "Introduction"}]
    last_ts = 0.0
    for i, b in enumerate(synced_beats):
        t0 = float(b.get("start_sec", 0.0))
        hl = str(b.get("headline", "")).strip()
        if i == 0:
            if hl:
                chapters[0]["title"] = hl
            continue
        is_boundary = i > 0 and float(synced_beats[i - 1].get("pause_after_sec", 0.0)) >= 0.08
        if hl and hl not in seen_titles and ((is_boundary and t0 - last_ts >= 18.0) or (t0 - last_ts >= 35.0)):
            seen_titles.add(hl)
            chapters.append({"time": _fmt_ts(t0), "title": hl})
            last_ts = t0

    if len(chapters) == 1:
        chapters[0]["title"] = title
    return chapters


def build_youtube_pack(
    topic: str,
    beats_json: dict[str, Any],
    synced_beats_path: Path | None,
    video_path: Path,
    thumbnail_path: Path | None,
    qa_report_path: Path | None,
    sync_report_path: Path | None,
    out_dir: Path,
    shorts_manifest_path: Path | None = None,
) -> dict[str, Any]:
    """Packages final MP4, thumbnail, rich SEO description, chapters, and tags into yt_metadata.json."""
    title = beats_json.get("title") or topic
    chapters: list[dict[str, str]] = []
    duration_sec = 0.0
    synced_list: list[dict[str, Any]] = []

    if synced_beats_path and synced_beats_path.exists():
        synced = json.loads(synced_beats_path.read_text(encoding="utf-8"))
        duration_sec = float(synced.get("total_duration_sec", 0.0))
        synced_list = synced.get("beats", [])
        chapters = _extract_chapters(title, synced_list)
    else:
        chapters = [{"time": "00:00", "title": title}]

    # Opening hook + summary from the first 3 beats
    hook_lines = [str(b.get("narration", "")).strip() for b in synced_list[:3] if b.get("narration")]
    summary_para = " ".join(hook_lines).strip() or title

    # Key takeaways from headlines
    takeaways: list[str] = []
    for b in synced_list:
        hl = str(b.get("headline", "")).strip()
        if hl and hl not in takeaways and hl.lower() not in ("your turn", "subscribe", "recap"):
            takeaways.append(hl)
        if len(takeaways) >= 5:
            break

    chapter_lines = "\n".join(f"{c['time']} — {c['title']}" for c in chapters)
    takeaway_lines = "\n".join(f"• {t}" for t in takeaways)
    hashtags = _detect_hashtags(topic, summary_para)

    description_parts = [
        summary_para,
        "",
        "In this breakdown, we cover:",
        takeaway_lines if takeaway_lines else f"• {title}",
        "",
        "Chapters:",
        chapter_lines,
        "",
        "Subscribe for more visual data-driven breakdowns.",
        "",
        " ".join(hashtags),
    ]
    description = "\n".join(description_parts).strip()

    raw_words = [re.sub(r"[^a-zA-Z0-9]", "", w) for w in topic.split()]
    tags = [w for w in raw_words if len(w) > 2][:10]
    tags.extend([h.lstrip("#") for h in hashtags])

    shorts_list: list[dict[str, Any]] = []
    if shorts_manifest_path and shorts_manifest_path.exists():
        try:
            sm = json.loads(shorts_manifest_path.read_text(encoding="utf-8"))
            items = sm.get("shorts", sm if isinstance(sm, list) else [])
            for idx, sh in enumerate(items[:3], start=1):
                sp = Path(sh.get("file") or sh.get("path") or "")
                if not sp.is_absolute():
                    sp = shorts_manifest_path.parent / sp.name
                if sp.exists():
                    shorts_list.append({
                        "index": idx,
                        "path": str(sp),
                        "title": (sh.get("title") or sh.get("hook") or f"{title[:70]} — Part {idx} #Shorts")[:100],
                        "duration_sec": round(float(sh.get("duration_sec", 0.0)), 1),
                    })
        except Exception:
            pass

    pack = {
        "video_path": str(video_path),
        "thumbnail_path": str(thumbnail_path) if thumbnail_path and thumbnail_path.exists() else None,
        "shorts_paths": shorts_list,
        "qa_report_path": str(qa_report_path) if qa_report_path and qa_report_path.exists() else None,
        "sync_report_path": str(sync_report_path) if sync_report_path and sync_report_path.exists() else None,
        "yt_title": title[:100],
        "yt_description": description[:4900],
        "yt_tags": list(dict.fromkeys(tags))[:15],
        "yt_chapters": chapters,
        "duration_sec": round(duration_sec, 2),
        "file_size_bytes": video_path.stat().st_size if video_path.exists() else 0,
    }
    (out_dir / "yt_metadata.json").write_text(json.dumps(pack, indent=2) + "\n", encoding="utf-8")
    return pack

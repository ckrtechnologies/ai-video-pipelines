from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
CANVAS_DIR = REPO_ROOT / "canvas_evolution_pipeline"
FACELESS_DIR = REPO_ROOT / "faceless_pipeline"
PY_APP_DIR = Path(__file__).resolve().parent.parent.parent / "app"
for p in (CANVAS_DIR, FACELESS_DIR, PY_APP_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_canvas import build_canvas_video
from services.youtube_pack import build_youtube_pack
from state_engine import flatten_beats, validate_canvas_beats


def validate(beats_json: dict[str, Any]) -> dict[str, Any]:
    errors, warnings = validate_canvas_beats(beats_json)
    beats = flatten_beats(beats_json)
    words = sum(len(str(b.get("narration", "")).split()) for b in beats)
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "total_beats": len(beats),
        "total_words": words,
        "est_duration_min": round(words / 155.0, 1),
    }


def render(beats_json: dict[str, Any], work_dir: Path, fps: int = 30) -> dict[str, Any]:
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "beats.json").write_text(json.dumps(beats_json, indent=2) + "\n", encoding="utf-8")
    out_mp4 = build_canvas_video(work_dir, fps=fps)

    # Generate thumbnail using faceless_pipeline renderer if synced_beats exists
    thumb_png = work_dir / "output" / "thumbnail.png"
    synced_path = work_dir / "build" / "synced_beats.json"
    if synced_path.exists() and not thumb_png.exists():
        try:
            from scene_renderer import render_thumbnail
            synced = json.loads(synced_path.read_text(encoding="utf-8"))
            render_thumbnail(synced, thumb_png)
        except Exception:
            pass

    return build_youtube_pack(
        topic=beats_json.get("title", "Canvas Evolution Video"),
        beats_json=beats_json,
        synced_beats_path=synced_path,
        video_path=out_mp4,
        thumbnail_path=thumb_png,
        qa_report_path=None,
        sync_report_path=None,
        out_dir=work_dir / "output",
    )

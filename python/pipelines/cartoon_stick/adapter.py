from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
PY_APP_DIR = Path(__file__).resolve().parent.parent.parent / "app"
for p in (REPO_ROOT, PY_APP_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from cartoon_stick_pipeline.build_stick import build_stick_video, validate_stick_beats
from cartoon_stick_pipeline.stick_renderer import render_stick_frame
from services.youtube_pack import build_youtube_pack


def validate(beats_json: dict[str, Any]) -> dict[str, Any]:
    beats = beats_json.get("beats", [])
    if not beats:
        return {
            "valid": False,
            "errors": ["No beats found"],
            "warnings": [],
            "total_beats": 0,
            "total_words": 0,
            "est_duration_min": 0.0,
        }
    errors, warnings = validate_stick_beats(beats_json)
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

    video_path = build_stick_video(work_dir, fps=fps)
    out_dir = work_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    thumb_path = out_dir / "thumbnail.png"
    beats = beats_json.get("beats", [])
    if beats and not thumb_path.exists():
        thumb_img = render_stick_frame(beats[0], t_beat=1.2, beat_duration=4.0, cap_state=None)
        thumb_img.save(thumb_path, format="PNG")

    return build_youtube_pack(
        topic=beats_json.get("title", "Cartoon Stick Explainer"),
        beats_json=beats_json,
        synced_beats_path=work_dir / "build" / "synced_beats.json",
        video_path=video_path,
        thumbnail_path=thumb_path,
        qa_report_path=out_dir / "qa_audit_report.md",
        sync_report_path=out_dir / "sync_audit_report.md",
        out_dir=out_dir,
        shorts_manifest_path=None,
    )

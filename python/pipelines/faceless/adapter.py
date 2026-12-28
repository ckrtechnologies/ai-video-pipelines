from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
FACELESS_DIR = REPO_ROOT / "faceless_pipeline"
PY_APP_DIR = Path(__file__).resolve().parent.parent.parent / "app"
for p in (FACELESS_DIR, PY_APP_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from audit_beats import analyze_project
from services.youtube_pack import build_youtube_pack


def validate(beats_json: dict[str, Any]) -> dict[str, Any]:
    beats = beats_json.get("beats", [])
    if not beats:
        return {"valid": False, "errors": ["No beats found"], "warnings": [], "total_beats": 0, "total_words": 0}
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p / "beats.json").write_text(json.dumps(beats_json), encoding="utf-8")
        report = analyze_project(p)
    words = report.get("word_total", 0)
    return {
        "valid": True,
        "errors": [],
        "warnings": report.get("warnings", []),
        "total_beats": report.get("total_scenes", len(beats)),
        "total_words": words,
        "est_duration_min": round(words / 160.0, 1),
        "mix": report.get("mix_pct", {}),
    }


def render(beats_json: dict[str, Any], work_dir: Path, fps: int = 30) -> dict[str, Any]:
    work_dir.mkdir(parents=True, exist_ok=True)
    (work_dir / "beats.json").write_text(json.dumps(beats_json, indent=2) + "\n", encoding="utf-8")

    py_bin = FACELESS_DIR / ".venv" / "bin" / "python"
    if not py_bin.exists():
        py_bin = Path(sys.executable)

    subprocess.run(
        [str(py_bin), str(FACELESS_DIR / "build_video.py"), "--project", str(work_dir), "--fps", str(fps), "--shorts", "--auto-heal"],
        check=True,
    )

    out_dir = work_dir / "output"
    return build_youtube_pack(
        topic=beats_json.get("title", "Faceless Tech Video"),
        beats_json=beats_json,
        synced_beats_path=work_dir / "build" / "synced_beats.json",
        video_path=out_dir / "final_video_16x9.mp4",
        thumbnail_path=out_dir / "thumbnail.png",
        qa_report_path=out_dir / "qa_audit_report.md",
        sync_report_path=out_dir / "sync_audit_report.md",
        out_dir=out_dir,
        shorts_manifest_path=out_dir / "shorts" / "story_shorts" / "manifest.json",
    )

#!/usr/bin/env python3
"""
Cyclic Self-Healing Orchestrator (LangGraph-style state machine, zero extra deps):
  Audit/Eval -> [if FAIL scenes: Auto-Fix beats.json + patch_scenes.py -> Re-Audit] -> Done

Usage:
  python3 auto_heal.py --project types_of_ram [--max-iters 3] [--shorts]
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from eval_video import eval_beats_layout
from progress import ProgressTracker
from qa_audit import run_qa_audit


def _parse_qa_failures(report_path: Path) -> dict[int, str]:
    failures: dict[int, str] = {}
    if not report_path.exists():
        return failures
    for line in report_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\|\s*(\d+)\s*\|[^|]*\|[^|]*\|[^|]*\|[^|]*\|\s*\*\*FAIL\*\*\s*\|\s*(.+?)\s*\|$", line)
        if m:
            failures[int(m.group(1))] = m.group(2)
    return failures


def _detect_structural_conflicts(beats_data: dict) -> dict[int, str]:
    conflicts: dict[int, str] = {}
    for idx, b in enumerate(beats_data.get("beats", []), start=1):
        sc = b.get("scene", idx)
        if b.get("type") == "image_kenburns" and any(k in b for k in ("layers", "nodes", "bars")):
            conflicts[sc] = "image_kenburns combined with layers/nodes/bars"
    return conflicts


def _apply_auto_fix(beat: dict, reason: str) -> bool:
    """Mutates beat in-place to resolve the detected error. Returns True if modified."""
    r = reason.lower()
    if "combined with layers/nodes/bars" in r:
        for k in ("layers", "nodes", "bars"):
            beat.pop(k, None)
        return True

    if "wikipedia photo missing" in r:
        beat["type"] = "motion_card"
        beat.pop("image_query", None)
        if not beat.get("headline"):
            beat["headline"] = "Key Insight"
        return True

    if "overflow" in r:
        if "nodes" in beat:
            beat["layers"] = beat.pop("nodes")
            return True
        if "cutaway" in beat:
            c = beat.pop("cutaway")
            beat["bars"] = [
                {"label": "Before", "value": 100, "display": str(c.get("from", "Before"))},
                {"label": "After", "value": 40, "display": str(c.get("to", "After")), "highlight": True},
            ]
            return True

    if "blank/flat" in r or "no visual cut" in r:
        beat["type"] = "motion_card"
        beat.pop("broll_query", None)
        beat.pop("image_query", None)
        if not beat.get("headline"):
            beat["headline"] = "Overview"
        return True

    return False


def _agy_auto_fix(beat: dict, reason: str) -> dict | None:
    """Optional Antigravity CLI (agy) fallback for errors without a deterministic rule."""
    if not shutil.which("agy"):
        return None
    prompt = (
        "Fix this single beats.json scene object to resolve the QA/Eval error below.\n"
        f"Error: {reason}\n"
        "Return ONLY valid JSON for the fixed single beat object (no markdown fences).\n\n"
        f"{json.dumps(beat, indent=2)}"
    )
    res = subprocess.run(
        ["agy", "-p", prompt, "--dangerously-skip-permissions", "--output-format", "text"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return None
    m = re.search(r"\{.*\}", res.stdout, re.DOTALL)
    if not m:
        return None
    try:
        fixed = json.loads(m.group(0))
        return fixed if isinstance(fixed, dict) and "narration" in fixed else None
    except Exception:
        return None


def run_auto_heal(project_dir: Path, max_iters: int = 3, shorts: bool = False, use_agy: bool = False) -> int:
    beats_path = project_dir / "beats.json"
    out_dir = project_dir / "output"
    tracker = ProgressTracker("Auto-Heal Loop", max_iters, progress_file=project_dir / "build" / "heal_progress.json")

    for it in range(1, max_iters + 1):
        tracker.update(it - 1, f"Iteration {it}/{max_iters}: running QA & layout eval")
        report_path = run_qa_audit(project_dir)
        beats_data = json.loads(beats_path.read_text(encoding="utf-8"))

        qa_fails = _parse_qa_failures(report_path)
        struct_fails = _detect_structural_conflicts(beats_data)
        layout_msgs = eval_beats_layout(beats_data, 1920, 1080)
        if shorts:
            layout_msgs += eval_beats_layout(beats_data, 1080, 1920)

        layout_fails: dict[int, str] = {}
        for msg in layout_msgs:
            m = re.match(r"Scene\s+(\d+)\s+", msg)
            if m:
                layout_fails[int(m.group(1))] = msg

        all_fails: dict[int, str] = {}
        for sc, reason in {**qa_fails, **struct_fails, **layout_fails}.items():
            all_fails[sc] = reason

        if not all_fails:
            tracker.update(max_iters, "0 errors remaining (ALL PASS)")
            return 0

        print(f"[Auto-Heal] Iteration {it}: found {len(all_fails)} failing scene(s): {sorted(all_fails.keys())}")
        fixed_scenes: list[int] = []
        for idx, b in enumerate(beats_data["beats"], start=1):
            sc = b.get("scene", idx)
            if sc in all_fails:
                if _apply_auto_fix(b, all_fails[sc]):
                    fixed_scenes.append(sc)
                elif use_agy:
                    fixed = _agy_auto_fix(b, all_fails[sc])
                    if fixed is not None:
                        beats_data["beats"][idx - 1] = fixed
                        fixed_scenes.append(sc)

        if not fixed_scenes:
            print("[Auto-Heal] No deterministic auto-fix available for remaining issues.")
            return 1

        beats_path.write_text(json.dumps(beats_data, indent=2) + "\n", encoding="utf-8")
        scenes_arg = ",".join(str(s) for s in fixed_scenes)
        cmd = [
            sys.executable,
            str(Path(__file__).resolve().parent / "patch_scenes.py"),
            "--project", str(project_dir),
            "--scenes", scenes_arg,
        ]
        if shorts:
            cmd.append("--shorts")
        subprocess.run(cmd, check=True)
        tracker.update(it, f"Patched scenes {scenes_arg}")

    # Final check
    final_fails = _parse_qa_failures(out_dir / "qa_audit_report.md")
    return 0 if not final_fails else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Cyclic Eval -> Auto-Fix -> Patch loop.")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--max-iters", type=int, default=3)
    parser.add_argument("--shorts", action="store_true")
    parser.add_argument("--agy", action="store_true", help="Use agy CLI as fallback when deterministic fix cannot handle an error")
    args = parser.parse_args()
    return run_auto_heal(args.project.resolve(), max_iters=args.max_iters, shorts=args.shorts, use_agy=args.agy)


if __name__ == "__main__":
    sys.exit(main())

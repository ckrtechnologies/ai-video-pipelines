#!/usr/bin/env python3
"""
Beats Analyzer & Visual-Mix Quality Gate for faceless_pipeline.
Run standalone:
  python3 audit_beats.py --project types_of_ram
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def classify_visual_bucket(beat: dict) -> str:
    t = beat.get("type", "motion_card")
    if t == "image_kenburns":
        return "photo"
    if t in ("broll", "tactile_3d"):
        return "broll_3d"
    if t == "web_scroll":
        return "web_scroll"
    return "data_diagram"


def get_archetype(beat: dict) -> str:
    t = beat.get("type", "motion_card")
    if t != "motion_card":
        return t
    for k in ("diagram", "odometer", "chart", "cutaway", "terminal", "bars", "layers", "nodes"):
        if k in beat:
            return f"diagram:{beat[k]}" if k == "diagram" else k
    return "plain_card"


def analyze_project(project_dir: Path) -> dict:
    beats_path = project_dir / "beats.json"
    data = json.loads(beats_path.read_text(encoding="utf-8"))
    beats = data.get("beats", [])
    n = len(beats) or 1

    buckets = Counter(classify_visual_bucket(b) for b in beats)
    archetypes = Counter(get_archetype(b) for b in beats)
    styles = Counter(b.get("style_id", data.get("style_id", "default")) for b in beats)
    word_counts = [len(b.get("narration", "").split()) for b in beats]

    consec_dups = []
    prev = None
    for idx, b in enumerate(beats, start=1):
        a = get_archetype(b)
        if a == prev:
            consec_dups.append((b.get("scene", idx), a))
        prev = a

    pct = {k: round((buckets.get(k, 0) / n) * 100, 1) for k in ("data_diagram", "photo", "broll_3d", "web_scroll")}
    warnings: list[str] = []
    if pct["data_diagram"] > 55.0:
        warnings.append(
            f"motion_card share is {pct['data_diagram']}% (target <= 50%). "
            "Mix in more image_kenburns, broll, tactile_3d, and web_scroll."
        )
    if (pct["photo"] + pct["broll_3d"] + pct["web_scroll"]) < 35.0:
        warnings.append(
            f"Real footage/web share is only {round(pct['photo'] + pct['broll_3d'] + pct['web_scroll'], 1)}% "
            "(target >= 40%)."
        )
    if consec_dups:
        warnings.append(f"Consecutive identical archetypes at scenes: {consec_dups}")
    long_beats = [b.get("scene", i + 1) for i, b in enumerate(beats) if len(b.get("narration", "").split()) > 16]
    if long_beats:
        warnings.append(f"Scenes >16 words (risk of slow hold): {long_beats}")
    broll_queries = [
        (b.get("scene", i + 1), str(b.get("broll_query", "")).strip().lower())
        for i, b in enumerate(beats)
        if b.get("type") == "broll" and b.get("broll_query")
    ]
    seen_broll: dict[str, int] = {}
    dup_brolls = []
    for sc, q in broll_queries:
        if q in seen_broll:
            dup_brolls.append((seen_broll[q], sc, q))
        else:
            seen_broll[q] = sc
    if dup_brolls:
        warnings.append(f"Duplicate broll_query used in same video (never repeat B-roll): {dup_brolls}")

    return {
        "total_scenes": len(beats),
        "word_total": sum(word_counts),
        "word_avg": round(sum(word_counts) / n, 1),
        "mix_pct": pct,
        "buckets": dict(buckets),
        "archetypes": dict(archetypes),
        "styles": dict(styles),
        "warnings": warnings,
    }


def print_audit_report(project_dir: Path) -> dict:
    rep = analyze_project(project_dir)
    p = rep["mix_pct"]
    print(f"=== Beats Audit: {project_dir.name} ({rep['total_scenes']} scenes, {rep['word_total']} words, avg {rep['word_avg']} w/scene) ===")
    print(
        f"Visual Mix: Data/Diagrams {p['data_diagram']}% | Photos {p['photo']}% | "
        f"B-Roll/3D {p['broll_3d']}% | Web Scroll {p['web_scroll']}%"
    )
    print(f"Styles Used: {len(rep['styles'])} -> {rep['styles']}")
    for w in rep["warnings"]:
        print(f"  [WARN] {w}")
    if not rep["warnings"]:
        print("  [OK] Balanced visual mix and tight micro-beat pacing.")
    return rep


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit beats.json visual mix and pacing.")
    parser.add_argument("--project", type=Path, required=True)
    args = parser.parse_args()
    print_audit_report(args.project.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())

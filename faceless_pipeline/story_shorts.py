#!/usr/bin/env python3
"""
Story-Boundary Vertical Shorts Extractor.
Instead of slicing blindly at fixed 30s timestamps (which cuts mid-sentence),
groups contiguous scenes from synced_beats.json along natural story/chapter
boundaries (pause_after_sec >= 0.08 or explicit shorts_arcs) into complete
20-45s hook-to-payoff Shorts.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def _auto_select_story_arcs(
    beats: list[dict],
    min_sec: float = 20.0,
    max_sec: float = 45.0,
    max_shorts: int = 3,
) -> list[tuple[int, int]]:
    """
    Groups scenes into natural story arcs using chapter pauses (pause_after_sec >= 0.08)
    and targets hook (start), twist (middle), and payoff (buying/conclusion) arcs.
    Returns list of (start_beat_idx, end_beat_idx) 0-indexed inclusive.
    """
    n = len(beats)
    if n == 0:
        return []

    # Build natural chapter blocks split where pause_after_sec >= 0.08
    blocks: list[tuple[int, int]] = []
    b_start = 0
    for i, b in enumerate(beats):
        if float(b.get("pause_after_sec", 0.05)) >= 0.08 or i == n - 1:
            blocks.append((b_start, i))
            b_start = i + 1

    # Merge tiny blocks (< min_sec) with neighbors up to max_sec
    merged: list[tuple[int, int]] = []
    cur_s, cur_e = blocks[0]
    for nxt_s, nxt_e in blocks[1:]:
        cur_dur = float(beats[cur_e]["end_sec"]) - float(beats[cur_s]["start_sec"])
        combined_dur = float(beats[nxt_e]["end_sec"]) - float(beats[cur_s]["start_sec"])
        if cur_dur < min_sec and combined_dur <= max_sec:
            cur_e = nxt_e
        else:
            merged.append((cur_s, cur_e))
            cur_s, cur_e = nxt_s, nxt_e
    merged.append((cur_s, cur_e))

    # Filter out arcs shorter than 12s unless there's only 1
    valid = [
        (s, e) for (s, e) in merged
        if (float(beats[e]["end_sec"]) - float(beats[s]["start_sec"])) >= 12.0
    ] or merged

    if len(valid) <= max_shorts:
        return valid

    # Pick Hook (first), Mid-Video Twist (middle), and Actionable Payoff (near end)
    chosen_idxs = [0, len(valid) // 2, len(valid) - 1]
    seen = set()
    result = []
    for idx in chosen_idxs:
        if idx not in seen:
            seen.add(idx)
            result.append(valid[idx])
    return result[:max_shorts]


def extract_story_shorts(project_dir: Path, max_shorts: int = 3) -> Path:
    build_dir = project_dir / "build"
    out_dir = project_dir / "output"
    shorts_dir = out_dir / "shorts" / "story_shorts"
    shorts_dir.mkdir(parents=True, exist_ok=True)

    synced = json.loads((build_dir / "synced_beats.json").read_text(encoding="utf-8"))
    beats = synced["beats"]
    src_9x16 = out_dir / "shorts" / "instagram_reel_9x16_captioned.mp4"
    if not src_9x16.exists():
        raise FileNotFoundError(f"Missing 9:16 source reel: {src_9x16}")

    # Allow explicit shorts_arcs in beats.json: [[1, 4], [31, 35], [57, 64]] (1-indexed scenes)
    explicit = synced.get("shorts_arcs")
    if explicit:
        arcs = [(max(0, a[0] - 1), min(len(beats) - 1, a[1] - 1)) for a in explicit]
    else:
        arcs = _auto_select_story_arcs(beats, max_shorts=max_shorts)

    manifest_items = []
    for idx, (s_idx, e_idx) in enumerate(arcs, start=1):
        t0 = float(beats[s_idx]["start_sec"])
        t1 = float(beats[e_idx]["end_sec"])
        dur = round(t1 - t0, 3)
        sc_start = beats[s_idx].get("scene", s_idx + 1)
        sc_end = beats[e_idx].get("scene", e_idx + 1)
        hook_title = beats[s_idx].get("headline") or f"Story {idx}"

        out_mp4 = shorts_dir / f"story_short_{idx:02d}_scenes_{sc_start}_{sc_end}.mp4"
        fade_out_st = max(0.1, dur - 0.04)
        af = f"afade=t=in:st=0:d=0.02,afade=t=out:st={fade_out_st:.3f}:d=0.04"

        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{t0:.3f}", "-i", str(src_9x16),
                "-t", f"{dur:.3f}",
                "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
        )

        manifest_items.append({
            "index": idx,
            "file": str(out_mp4),
            "scenes": f"{sc_start}-{sc_end}",
            "hook": hook_title,
            "start_sec": round(t0, 2),
            "end_sec": round(t1, 2),
            "duration_sec": round(dur, 2),
            "opening_line": beats[s_idx]["narration"],
            "closing_line": beats[e_idx]["narration"],
        })
        print(f"  -> Story Short #{idx}: Scenes {sc_start}-{sc_end} ({t0:.1f}s-{t1:.1f}s, {dur:.1f}s) | Hook: {hook_title}")

    manifest_path = shorts_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps({"title": synced.get("title", ""), "story_shorts": manifest_items}, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract complete hook-to-payoff story Shorts.")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--max-shorts", type=int, default=3)
    args = parser.parse_args()
    mp = extract_story_shorts(args.project.resolve(), max_shorts=args.max_shorts)
    print(f"Saved story shorts manifest -> {mp}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
Targeted Single-Scene Re-Renderer & FFmpeg Concat Re-Stitcher.
Re-renders ONLY the specified failed scene numbers in beats.json and
re-stitches final_video_16x9.mp4 (and 9:16 Shorts if --shorts) in seconds.

Usage:
  python3 patch_scenes.py --project first_100k_compounding --scenes 19,33 [--shorts]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from build_video import concat_with_transitions_and_captions, join_scenes_with_transitions
from caption_renderer import render_caption_overlay_mov
from qa_audit import run_qa_audit
from scene_renderer import _fetch_wiki_image, _render_broll, _render_html_to_mp4, _render_web_scroll, load_recipe, _build_motion_html


def _render_single_scene(beat: dict, style_id: str, build_dir: Path, out_mp4: Path, fps: int, width: int, height: int) -> None:
    dur = float(beat["duration_sec"])
    scene_type = beat.get("type", "motion_card")
    if scene_type == "broll":
        _render_broll(beat.get("broll_query", ""), out_mp4, dur, fps=fps, width=width, height=height)
    elif scene_type == "web_scroll" and beat.get("url"):
        try:
            _render_web_scroll(beat["url"], out_mp4, dur, fps=fps, width=width, height=height)
        except Exception:
            html_str = _build_motion_html(beat, style_id, load_recipe(style_id), width=width, height=height)
            _render_html_to_mp4(html_str, out_mp4, dur, fps=fps, width=width, height=height)
    elif scene_type == "image_kenburns":
        img_p = _fetch_wiki_image(beat.get("image_query", beat.get("headline", "")), build_dir / "images")
        html_str = _build_motion_html(beat, style_id, load_recipe(style_id), width=width, height=height, image_path=img_p)
        _render_html_to_mp4(html_str, out_mp4, dur, fps=fps, width=width, height=height)
    else:
        html_str = _build_motion_html(beat, style_id, load_recipe(style_id), width=width, height=height)
        _render_html_to_mp4(html_str, out_mp4, dur, fps=fps, width=width, height=height)


def main() -> int:
    parser = argparse.ArgumentParser(description="Patch specific scenes and re-stitch with FFmpeg concat.")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--scenes", type=str, required=True, help="Comma-separated scene numbers, e.g. 19,33")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--shorts", action="store_true")
    args = parser.parse_args()

    proj = args.project.resolve()
    build_dir = proj / "build"
    out_dir = proj / "output"

    beats_raw = json.loads((proj / "beats.json").read_text(encoding="utf-8"))
    synced = json.loads((build_dir / "synced_beats.json").read_text(encoding="utf-8"))
    default_style = beats_raw.get("style_id", "d07_emerald_quant_telemetry")

    target_scenes = {int(s.strip()) for s in args.scenes.split(",") if s.strip()}

    for i, b_old in enumerate(synced["beats"]):
        sc = b_old.get("scene", i + 1)
        if sc not in target_scenes:
            continue
        b_new = dict(beats_raw["beats"][i])
        for k in ("index", "audio_file", "frames", "start_sec", "end_sec", "duration_sec", "words"):
            if k in b_old:
                b_new[k] = b_old[k]
        synced["beats"][i] = b_new

        sid = b_new.get("style_id", default_style)
        idx = b_new["index"]
        print(f"[Patch] Re-rendering 1920x1080 Scene {sc}...")
        _render_single_scene(b_new, sid, build_dir, build_dir / "scenes" / f"scene_{idx:03d}.mp4", args.fps, 1920, 1080)
        if args.shorts and (build_dir / "scenes_9x16").exists():
            print(f"[Patch] Re-rendering 1080x1920 Scene {sc}...")
            _render_single_scene(b_new, sid, build_dir, build_dir / "scenes_9x16" / f"scene_{idx:03d}.mp4", args.fps, 1080, 1920)

    (build_dir / "synced_beats.json").write_text(json.dumps(synced, indent=2) + "\n", encoding="utf-8")

    scenes_16 = [build_dir / "scenes" / f"scene_{b['index']:03d}.mp4" for b in synced["beats"]]
    final_mp4 = out_dir / "final_video_16x9.mp4"
    print("[Patch] Re-stitching 16:9 video via FFmpeg concat...")
    concat_with_transitions_and_captions(
        scenes_16, synced, build_dir / "audio_mastered.m4a", final_mp4, build_dir, transition_sec=0.0, burn_captions=True
    )

    if args.shorts and (build_dir / "scenes_9x16").exists():
        scenes_9 = [build_dir / "scenes_9x16" / f"scene_{b['index']:03d}.mp4" for b in synced["beats"]]
        joined_9 = build_dir / "video_joined_9x16.mp4"
        join_scenes_with_transitions(scenes_9, synced, joined_9, build_dir, transition_sec=0.0, tag="9x16")
        ig_short = out_dir / "shorts" / "instagram_reel_9x16_captioned.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(joined_9),
                "-i", str(build_dir / "captions_9x16.mov"),
                "-i", str(build_dir / "audio_mastered.m4a"),
                "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[vout]",
                "-map", "[vout]", "-map", "2:a",
                "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "copy", "-shortest", "-movflags", "+faststart",
                str(ig_short),
            ],
            check=True,
        )

    run_qa_audit(proj)
    return 0


if __name__ == "__main__":
    sys.exit(main())

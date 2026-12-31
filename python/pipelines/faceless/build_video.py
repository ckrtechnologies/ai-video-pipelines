#!/usr/bin/env python3
"""
End-to-End Free Faceless Tech Video Builder.
Supports:
- Neural voiceover + word-level Instagram-style burned captions (.ass)
- Smooth xfade video transitions
- Circular PiP B-roll overlays
- Ambient background music bed + SFX + -14 LUFS mastering
- 16:9 YouTube MP4 + 1280x720 thumbnail + 9:16 captioned Shorts
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from audio_master import mix_and_master_audio
from audit_beats import print_audit_report
from caption_renderer import render_caption_overlay_mov
from eval_video import eval_beats_layout, eval_rendered_mp4
from scene_renderer import render_all_scenes, render_thumbnail
from story_shorts import extract_story_shorts
from tts_generator import generate_synced_voiceover

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CUT_SHORTS = REPO_ROOT / "vps_folder" / "cut_shorts.py"


def _escape_ffmpeg_path(p: Path) -> str:
    return str(p.resolve()).replace("\\", "/").replace(":", "\\:")


def join_scenes_with_transitions(
    scene_paths: list[Path],
    synced: dict,
    out_joined_mp4: Path,
    build_dir: Path,
    transition_sec: float = 0.28,
    tag: str = "16x9",
) -> None:
    beats = synced["beats"]
    if len(scene_paths) == 1 or transition_sec <= 0:
        concat_file = build_dir / f"video_concat_{tag}.txt"
        concat_file.write_text(
            "\n".join(f"file '{p.resolve()}'" for p in scene_paths) + "\n",
            encoding="utf-8",
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0",
                "-i", str(concat_file),
                "-c", "copy",
                str(out_joined_mp4),
            ],
            check=True,
        )
        return

    inputs: list[str] = []
    for p in scene_paths:
        inputs += ["-i", str(p)]

    filter_parts: list[str] = []
    prev_lbl = "[0:v]"
    offset = 0.0
    for i in range(1, len(scene_paths)):
        offset += float(beats[i - 1]["duration_sec"])
        trans_name = beats[i].get("transition", "smoothleft")
        out_lbl = "[vout]" if i == len(scene_paths) - 1 else f"[vx{i}]"
        filter_parts.append(
            f"{prev_lbl}[{i}:v]xfade=transition={trans_name}:duration={transition_sec:.3f}:offset={offset:.3f}{out_lbl}"
        )
        prev_lbl = out_lbl

    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            *inputs,
            "-filter_complex", ";".join(filter_parts),
            "-map", "[vout]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
            str(out_joined_mp4),
        ],
        check=True,
    )


def concat_with_transitions_and_captions(
    scene_paths: list[Path],
    synced: dict,
    mastered_audio: Path,
    out_mp4: Path,
    build_dir: Path,
    transition_sec: float = 0.28,
    burn_captions: bool = True,
) -> None:
    video_joined = build_dir / "video_joined.mp4"
    join_scenes_with_transitions(scene_paths, synced, video_joined, build_dir, transition_sec=transition_sec, tag="16x9")

    if burn_captions:
        print("      Rendering Instagram-style caption overlay (16:9)...")
        cap_mov = render_caption_overlay_mov(synced, build_dir, width=1920, height=1080, font_size=44, bottom_px=56, tag="16x9")
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(video_joined),
                "-i", str(cap_mov),
                "-i", str(mastered_audio),
                "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[vout]",
                "-map", "[vout]",
                "-map", "2:a",
                "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "copy",
                "-shortest",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
        )
    else:
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(video_joined),
                "-i", str(mastered_audio),
                "-c:v", "copy",
                "-c:a", "copy",
                "-shortest",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
        )


def render_captioned_vertical_short(
    mastered_audio: Path,
    synced: dict,
    build_dir: Path,
    out_mp4: Path,
    fps: int = 30,
    transition_sec: float = 0.28,
    burn_captions: bool = True,
) -> None:
    """Renders a native 1080x1920 vertical Reels/Shorts video (zero side-cropping)."""
    scenes_9x16 = render_all_scenes(
        synced,
        build_dir,
        fps=fps,
        transition_sec=transition_sec,
        width=1080,
        height=1920,
        subdir="scenes_9x16",
    )
    joined_9x16 = build_dir / "video_joined_9x16.mp4"
    join_scenes_with_transitions(scenes_9x16, synced, joined_9x16, build_dir, transition_sec=transition_sec, tag="9x16")

    if burn_captions:
        cap_mov = render_caption_overlay_mov(synced, build_dir, width=1080, height=1920, font_size=50, bottom_px=210, tag="9x16")
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(joined_9x16),
                "-i", str(cap_mov),
                "-i", str(mastered_audio),
                "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1[vout]",
                "-map", "[vout]",
                "-map", "2:a",
                "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "copy",
                "-shortest",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
        )
    else:
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(joined_9x16),
                "-i", str(mastered_audio),
                "-c:v", "copy",
                "-c:a", "copy",
                "-shortest",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a faceless 16:9 tech video + thumbnail + Shorts from beats.json")
    parser.add_argument("--project", type=Path, required=True, help="Directory containing beats.json")
    parser.add_argument("--fps", type=int, default=30, help="Frame rate for rendered scenes (default: 30)")
    parser.add_argument("--transition-sec", type=float, default=0.0, help="Optional xfade duration (default 0.0 for frame-exact concat)")
    parser.add_argument("--no-captions", action="store_true", help="Disable burned Instagram-style captions")
    parser.add_argument("--shorts", action="store_true", help="Also generate 9:16 vertical Shorts")
    parser.add_argument("--auto-heal", action="store_true", help="Run cyclic auto_heal loop on any eval/QA failures")
    args = parser.parse_args()

    project_dir = args.project.resolve()
    beats_file = project_dir / "beats.json"
    if not beats_file.exists():
        print(f"Error: {beats_file} not found.", file=sys.stderr)
        return 1

    beats_data = json.loads(beats_file.read_text(encoding="utf-8"))
    build_dir = project_dir / "build"
    out_dir = project_dir / "output"
    build_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    burn_captions = not args.no_captions and beats_data.get("burn_captions", True)
    trans_sec = float(args.transition_sec)

    print_audit_report(project_dir)

    layout_issues = eval_beats_layout(beats_data, 1920, 1080)
    if args.shorts:
        layout_issues += eval_beats_layout(beats_data, 1080, 1920)
    if layout_issues:
        print("[EVAL WARN] Layout overflow detected:")
        for iss in layout_issues:
            print("  -", iss)
    else:
        print("[EVAL OK] Pre-render DOM layout check passed (0 overflows).")

    print("[1/5] Generating neural voiceover (edge-tts) + Instagram word-level captions...")
    synced = generate_synced_voiceover(beats_data, build_dir, fps=args.fps)
    print(f"      Total synced duration: {synced['total_duration_sec']:.2f}s across {len(synced['beats'])} beats.")

    print("[2/5] Rendering 16:9 scenes (motion cards, diagrams, B-roll)...")
    scene_paths = render_all_scenes(synced, build_dir, fps=args.fps, transition_sec=trans_sec)

    print("[3/5] Generating ambient music bed, mixing SFX & mastering to -14 LUFS...")
    mastered_audio = mix_and_master_audio(synced, build_dir)

    final_mp4 = out_dir / "final_video_16x9.mp4"
    print(f"[4/5] Applying transitions + overlays -> {final_mp4}")
    concat_with_transitions_and_captions(
        scene_paths,
        synced,
        mastered_audio,
        final_mp4,
        build_dir,
        transition_sec=trans_sec,
        burn_captions=burn_captions,
    )

    thumb_png = out_dir / "thumbnail.png"
    print(f"[5/5] Rendering 1280x720 thumbnail -> {thumb_png}")
    render_thumbnail(synced, thumb_png)

    if args.shorts:
        shorts_dir = out_dir / "shorts"
        shorts_dir.mkdir(parents=True, exist_ok=True)
        ig_short = shorts_dir / "instagram_reel_9x16_captioned.mp4"
        print(f"[Bonus] Rendering native 9:16 Instagram Reel / Short -> {ig_short}")
        render_captioned_vertical_short(
            mastered_audio,
            synced,
            build_dir,
            ig_short,
            fps=args.fps,
            transition_sec=trans_sec,
            burn_captions=burn_captions,
        )
        print("[Bonus] Extracting complete hook-to-payoff story Shorts at scene boundaries...")
        extract_story_shorts(project_dir, max_shorts=3)

    print("\n[Eval] Running full screen-by-screen A/V sync & loudness eval...")
    synced_json_path = build_dir / "synced_beats.json"
    report_path = out_dir / "sync_audit_report.md"
    av_issues = eval_rendered_mp4(final_mp4, synced_path=synced_json_path, fps=args.fps, report_path=report_path)
    if args.shorts:
        av_issues += eval_rendered_mp4(out_dir / "shorts" / "instagram_reel_9x16_captioned.mp4", synced_path=synced_json_path, fps=args.fps)
    if av_issues:
        for iss in av_issues:
            print("  [EVAL WARN]", iss)
    else:
        print("  [EVAL OK] Video/audio streams, 48kHz, A/V duration, and loudness verified.")

    if args.auto_heal:
        from auto_heal import run_auto_heal
        print("\n[Auto-Heal] Running cyclic QA + patch loop...")
        run_auto_heal(project_dir, max_iters=3, shorts=args.shorts)

    print("\nDone! Outputs in:", out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())

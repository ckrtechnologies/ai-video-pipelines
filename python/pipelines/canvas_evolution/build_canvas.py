#!/usr/bin/env python3
"""
canvas_evolution_pipeline: Pure-Python hybrid continuous-canvas video builder.

Supports:
- Stateful Home Canvas (`canvas`) + full-screen cutaways (`fullscreen`)
- Hybrid visual beats bridged from `faceless_pipeline`:
  `broll`, `motion_card`, `tactile_3d`, `image_kenburns`, `web_scroll`
- Auto-sized vector cards, inline chart/formula overlays, and chapter slates
- Automatic subtle tactile SFX on chapter starts, new nodes, and failure states
- Chunked chapter-by-chapter rendering & FFmpeg concat stitching

Usage:
  faceless_pipeline/.venv/bin/python canvas_evolution_pipeline/build_canvas.py \
    --project canvas_evolution_pipeline/vlan_explained --fps 30
"""

from __future__ import annotations

import argparse
import bisect
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
FACELESS_DIR = REPO_ROOT / "pipelines" / "faceless"
CANVAS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(CANVAS_DIR))
sys.path.insert(0, str(FACELESS_DIR))

from audio_master import mix_and_master_audio
from canvas_renderer import HEIGHT, WIDTH, _draw_caption, render_canvas_frame
from caption_renderer import _build_caption_states_per_beat
from scene_renderer import (
    _build_motion_html,
    _fetch_wiki_image,
    _render_broll,
    _render_html_to_mp4,
    _render_web_scroll,
    load_recipe,
)
from state_engine import BeatSnapshot, build_state_timeline, flatten_beats, validate_canvas_beats
from tts_generator import generate_synced_voiceover

SFX_CHAPTER = "c01_transitions__01_silk_air_whoosh_fast.wav"
SFX_ADD_NODE = "c03_ui_pops__01_soft_wooden_pop.wav"
SFX_FAIL = "c06_subtle_impacts__03_soft_analog_error_buzz.wav"
HYBRID_TYPES = {"broll", "motion_card", "tactile_3d", "image_kenburns", "web_scroll"}


def _progress_bar(done: int, total: int, elapsed: float, prefix: str = "Rendering") -> None:
    pct = (done / max(1, total)) * 100.0
    filled = int(26 * done / max(1, total))
    bar = "#" * filled + "-" * (26 - filled)
    fps_rate = done / max(0.1, elapsed)
    eta = (total - done) / max(0.1, fps_rate)
    sys.stdout.write(f"\r[{prefix}] [{bar}] {pct:5.1f}% ({done}/{total} | {fps_rate:.1f} fps | ETA {eta:.0f}s)")
    sys.stdout.flush()


def _find_caption_at(states: list[dict], starts: list[float], t: float) -> dict | None:
    if not states:
        return None
    idx = bisect.bisect_right(starts, t) - 1
    if 0 <= idx < len(states):
        s = states[idx]
        if s["start"] <= t < s["end"]:
            return s
    return None


def _attach_auto_sfx(beats: list[dict], snapshots: list[BeatSnapshot]) -> None:
    """Assigns subtle UI/transition/alert SFX to beats based on canvas state deltas."""
    sfx_dir = REPO_ROOT / "Styles folder used in the video" / "sound_effects"
    if not sfx_dir.exists():
        return
    for b, snap in zip(beats, snapshots):
        if b.get("sfx"):
            continue
        has_fail = any(n.get("status") == "failed" for n in snap.nodes.values()) and any(
            n.get("status") == "failed" for n in (b.get("update_nodes") or {}).values()
        )
        if snap.is_chapter_start and (sfx_dir / SFX_CHAPTER).exists():
            b["sfx"] = SFX_CHAPTER
        elif has_fail and (sfx_dir / SFX_FAIL).exists():
            b["sfx"] = SFX_FAIL
        elif snap.newly_added_nodes and (sfx_dir / SFX_ADD_NODE).exists():
            b["sfx"] = SFX_ADD_NODE


def _render_hybrid_beat_clip(
    beat: dict,
    snap: BeatSnapshot,
    default_style: str,
    build_dir: Path,
    fps: int,
) -> Path:
    """Renders a broll/motion_card/tactile_3d/image_kenburns/web_scroll beat via faceless_pipeline."""
    scenes_dir = build_dir / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = scenes_dir / f"hybrid_{snap.beat_index:03d}.mp4"
    dur = float(beat["duration_sec"])
    scene_type = snap.scene_type
    style_id = beat.get("style_id", default_style)

    if scene_type == "broll":
        _render_broll(beat.get("broll_query", ""), out_mp4, dur, fps=fps, width=WIDTH, height=HEIGHT)
    elif scene_type == "web_scroll" and beat.get("url"):
        try:
            _render_web_scroll(beat["url"], out_mp4, dur, fps=fps, width=WIDTH, height=HEIGHT)
        except Exception:
            recipe = load_recipe(style_id)
            html_str = _build_motion_html(beat, style_id, recipe, width=WIDTH, height=HEIGHT)
            _render_html_to_mp4(html_str, out_mp4, dur, fps=fps, width=WIDTH, height=HEIGHT)
    elif scene_type == "image_kenburns":
        img_p = _fetch_wiki_image(beat.get("image_query", beat.get("headline", "")), build_dir / "images")
        recipe = load_recipe(style_id)
        html_str = _build_motion_html(beat, style_id, recipe, width=WIDTH, height=HEIGHT, image_path=img_p)
        _render_html_to_mp4(html_str, out_mp4, dur, fps=fps, width=WIDTH, height=HEIGHT)
    else:
        recipe = load_recipe(style_id)
        html_str = _build_motion_html(beat, style_id, recipe, width=WIDTH, height=HEIGHT)
        _render_html_to_mp4(html_str, out_mp4, dur, fps=fps, width=WIDTH, height=HEIGHT)
    return out_mp4


def _stream_clip_frames(clip_mp4: Path, n_needed: int) -> list[bytes]:
    """Decodes an MP4 clip into exact 1920x1080 RGB24 frame byte buffers."""
    frame_bytes = WIDTH * HEIGHT * 3
    proc = subprocess.Popen(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-i", str(clip_mp4),
            "-vf", f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT}",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ],
        stdout=subprocess.PIPE,
    )
    assert proc.stdout is not None
    frames: list[bytes] = []
    while len(frames) < n_needed:
        buf = proc.stdout.read(frame_bytes)
        if len(buf) < frame_bytes:
            break
        frames.append(buf)
    proc.stdout.close()
    proc.wait()
    while frames and len(frames) < n_needed:
        frames.append(frames[-1])
    return frames


def _render_chapter_chunk(
    chapter_num: int,
    beat_indices: list[int],
    synced_beats: list[dict],
    snapshots: list[BeatSnapshot],
    cap_states: list[dict],
    cap_starts: list[float],
    burn_captions: bool,
    default_style: str,
    build_dir: Path,
    fps: int,
    chunk_mp4: Path,
    vcodec_args: list[str],
) -> None:
    first_b = synced_beats[beat_indices[0]]
    last_b = synced_beats[beat_indices[-1]]
    start_frame = int(round(float(first_b["start_sec"]) * fps))
    end_frame = int(round(float(last_b["end_sec"]) * fps))
    n_frames = max(1, end_frame - start_frame)

    # Pre-render any hybrid (broll/motion_card/tactile_3d/web_scroll) beats in this chapter
    hybrid_frames: dict[int, list[bytes]] = {}
    for idx in beat_indices:
        snap = snapshots[idx]
        if snap.scene_type in HYBRID_TYPES:
            b = synced_beats[idx]
            clip = _render_hybrid_beat_clip(b, snap, default_style, build_dir, fps)
            b_start_f = int(round(float(b["start_sec"]) * fps))
            b_end_f = int(round(float(b["end_sec"]) * fps))
            hybrid_frames[idx] = _stream_clip_frames(clip, max(1, b_end_f - b_start_f))

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{WIDTH}x{HEIGHT}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-",
        *vcodec_args, "-pix_fmt", "yuv420p", "-an",
        str(chunk_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    t0 = time.time()
    b_ptr = 0
    for local_i in range(n_frames):
        global_f = start_frame + local_i
        t_global = global_f / fps
        while b_ptr + 1 < len(beat_indices) and t_global >= float(synced_beats[beat_indices[b_ptr]]["end_sec"]):
            b_ptr += 1

        idx = beat_indices[b_ptr]
        b = synced_beats[idx]
        snap = snapshots[idx]
        cap = _find_caption_at(cap_states, cap_starts, t_global) if burn_captions else None

        if idx in hybrid_frames and hybrid_frames[idx]:
            b_f0 = int(round(float(b["start_sec"]) * fps))
            f_idx = min(max(0, global_f - b_f0), len(hybrid_frames[idx]) - 1)
            raw = hybrid_frames[idx][f_idx]
            if cap:
                im = Image.frombytes("RGB", (WIDTH, HEIGHT), raw).convert("RGBA")
                draw = ImageDraw.Draw(im, "RGBA")
                _draw_caption(draw, cap)
                proc.stdin.write(im.convert("RGB").tobytes())
            else:
                proc.stdin.write(raw)
        else:
            t_beat = max(0.0, t_global - float(b["start_sec"]))
            img = render_canvas_frame(snap, t_beat, float(b["duration_sec"]), cap_state=cap)
            proc.stdin.write(img.tobytes())

        if local_i % 20 == 0 or local_i == n_frames - 1:
            _progress_bar(local_i + 1, n_frames, time.time() - t0, prefix=f"Ch {chapter_num:02d}")

    proc.stdin.close()
    stderr_out = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
    ret = proc.wait()
    print()
    if ret != 0:
        raise RuntimeError(f"FFmpeg chunk encode failed (Ch {chapter_num}, code {ret}):\n{stderr_out[-800:]}")


def build_canvas_video(project_dir: Path, fps: int = 30, only_chapter: int | None = None) -> Path:
    project_dir = project_dir.resolve()
    beats_path = project_dir / "beats.json"
    if not beats_path.exists():
        raise FileNotFoundError(f"Missing {beats_path}")

    raw_data = json.loads(beats_path.read_text(encoding="utf-8"))
    errors, warnings = validate_canvas_beats(raw_data)
    for w in warnings:
        print(f"  [WARN] {w}")
    if errors:
        for e in errors:
            print(f"  [ERROR] {e}")
        raise ValueError(f"Canvas validation failed with {len(errors)} error(s).")
    print("[1/4] Canvas state & hybrid pacing validated (0 errors).")

    snapshots = build_state_timeline(raw_data)
    flat_data = dict(raw_data)
    flat_data["beats"] = flatten_beats(raw_data)
    _attach_auto_sfx(flat_data["beats"], snapshots)

    build_dir = project_dir / "build"
    chunks_dir = build_dir / "chapters"
    out_dir = project_dir / "output"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    print("[2/4] Generating Edge-TTS voiceover & mastering audio + subtle SFX...")
    synced = generate_synced_voiceover(flat_data, build_dir, fps=fps)
    mastered_audio = mix_and_master_audio(synced, build_dir)

    synced_beats = synced["beats"]
    total_dur = float(synced["total_duration_sec"])
    default_style = raw_data.get("style_id", "d06_cad_cyanotype_light")
    burn_captions = bool(raw_data.get("burn_captions", True))
    cap_states = _build_caption_states_per_beat(synced_beats, total_dur, chunk_size=3) if burn_captions else []
    cap_starts = [s["start"] for s in cap_states]

    chapter_groups: dict[int, list[int]] = {}
    for i, snap in enumerate(snapshots):
        chapter_groups.setdefault(snap.chapter_index, []).append(i)

    vcodec = "h264_videotoolbox" if platform.system() == "Darwin" else "libx264"
    vcodec_args = (
        ["-c:v", "h264_videotoolbox", "-b:v", "12M", "-allow_sw", "1"]
        if vcodec == "h264_videotoolbox"
        else ["-c:v", "libx264", "-preset", "medium", "-crf", "18"]
    )

    print(f"[3/4] Rendering {len(chapter_groups)} chapter chunk(s) ({total_dur:.1f}s @ {fps}fps, {vcodec})...")
    t_all = time.time()
    chunk_files: list[Path] = []
    for ch_num in sorted(chapter_groups):
        chunk_mp4 = chunks_dir / f"chapter_{ch_num:02d}.mp4"
        chunk_files.append(chunk_mp4)
        if only_chapter is not None and ch_num != only_chapter and chunk_mp4.exists():
            print(f"[Ch {ch_num:02d}] Reusing cached {chunk_mp4.name}")
            continue
        _render_chapter_chunk(
            ch_num, chapter_groups[ch_num], synced_beats, snapshots,
            cap_states, cap_starts, burn_captions, default_style, build_dir, fps, chunk_mp4, vcodec_args,
        )

    concat_txt = chunks_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in chunk_files) + "\n", encoding="utf-8")

    out_mp4 = out_dir / "canvas_evolution_16x9.mp4"
    print(f"[4/4] Stitching {len(chunk_files)} chapter(s) + mastered audio -> {out_mp4.name}...")
    stitch_cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-i", str(mastered_audio),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        str(out_mp4),
    ]
    res = subprocess.run(stitch_cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg stitch failed:\n{res.stderr[-800:]}")

    print(f"Done in {time.time() - t_all:.1f}s -> {out_mp4}")
    return out_mp4


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a hybrid continuous canvas evolution video.")
    parser.add_argument("--project", type=Path, required=True, help="Project folder containing beats.json")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--chapter", type=int, default=None, help="Re-render only chapter N and restitch")
    args = parser.parse_args()
    build_canvas_video(args.project, fps=args.fps, only_chapter=args.chapter)
    return 0


if __name__ == "__main__":
    sys.exit(main())

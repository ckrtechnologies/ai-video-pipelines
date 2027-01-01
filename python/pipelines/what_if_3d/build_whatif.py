#!/usr/bin/env python3
"""
what_if_3d_pipeline: Headless Blender bpy + edge-tts + FFmpeg Builder.
"""

from __future__ import annotations

import argparse
import bisect
import json
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

PY_ROOT = Path(__file__).resolve().parent.parent.parent
FACELESS_DIR = PY_ROOT / "pipelines" / "faceless"
WHATIF_DIR = Path(__file__).resolve().parent
for p in (WHATIF_DIR, FACELESS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def find_blender_bin() -> str:
    found = shutil.which("blender")
    if found:
        return found
    mac_bin = Path("/Applications/Blender.app/Contents/MacOS/Blender")
    if mac_bin.exists():
        return str(mac_bin)
    raise FileNotFoundError("Blender CLI not found. Install via `brew install --cask blender` (macOS) or `apt install blender` (Linux).")


def validate_whatif_beats(data: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    beats = data.get("beats", [])
    if not beats:
        return ["No beats found in beats.json"], warnings
    for i, b in enumerate(beats, start=1):
        words = len(str(b.get("narration", "")).split())
        if words == 0:
            errors.append(f"Beat {i}: empty narration")
        elif words > 24:
            warnings.append(f"Beat {i}: {words} words (recommend <=18 for brisk 3D cuts)")
    return errors, warnings


def _make_contact_sheet(preview_dir: Path, out_png: Path) -> None:
    imgs = sorted(preview_dir.glob("shot_*.png"))
    if not imgs:
        return
    opened = [Image.open(p).convert("RGB") for p in imgs]
    cols = min(3, len(opened))
    rows = (len(opened) + cols - 1) // cols
    w, h = opened[0].size
    sheet = Image.new("RGB", (cols * w, rows * h), (15, 17, 22))
    for i, im in enumerate(opened):
        r, c = divmod(i, cols)
        sheet.paste(im, (c * w, r * h))
    sheet.save(out_png)


def _load_caption_font(sample_text: str, size: int = 40) -> ImageFont.FreeTypeFont:
    has_devanagari = bool(re.search(r"[\u0900-\u097F]", sample_text))
    candidates = (
        [
            "/System/Library/Fonts/Kohinoor.ttc",
            "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        ]
        if has_devanagari
        else [
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    )
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _burn_captions_on_frames(frames_dir: Path, synced_beats: list[dict[str, Any]], total_dur: float, fps: int) -> None:
    """Burns word-highlighted captions (supports Hindi Devanagari & English) onto rendered PNG frames."""
    states: list[dict[str, Any]] = []
    all_text = " ".join(str(b.get("narration", "")) for b in synced_beats)
    font = _load_caption_font(all_text, size=42)
    chunk_size = 3
    for b in synced_beats:
        words = str(b.get("narration", "")).split()
        if not words:
            continue
        start = float(b.get("start_sec", 0.0))
        end = min(total_dur, float(b.get("end_sec", start + float(b.get("duration_sec", 3.0)))))
        dur = max(0.2, end - start)
        per_word = dur / len(words)
        for cs in range(0, len(words), chunk_size):
            chunk = words[cs : cs + chunk_size]
            for li in range(len(chunk)):
                wi = cs + li
                states.append({
                    "start": start + wi * per_word,
                    "end": min(end, start + (wi + 1) * per_word),
                    "words": chunk,
                    "active_idx": li,
                })
    if not states:
        return
    starts = [s["start"] for s in states]
    frames = sorted(frames_dir.glob("frame_*.png"))
    for fi, fpath in enumerate(frames):
        t = fi / fps
        idx = bisect.bisect_right(starts, t) - 1
        if not (0 <= idx < len(states) and states[idx]["start"] <= t < states[idx]["end"]):
            continue
        st = states[idx]
        im = Image.open(fpath).convert("RGBA")
        draw = ImageDraw.Draw(im, "RGBA")
        words = st["words"]
        active = st["active_idx"]
        gap = 16
        widths = [draw.textbbox((0, 0), w, font=font)[2] for w in words]
        pill_w = sum(widths) + gap * (len(words) - 1) + 56
        pill_h = 74
        px0 = (im.width - pill_w) * 0.5
        py0 = im.height - 46 - pill_h
        draw.rounded_rectangle([px0, py0, px0 + pill_w, py0 + pill_h], radius=16, fill=(18, 18, 22, 225))
        cx = px0 + 28
        for i, w in enumerate(words):
            col = (255, 230, 0, 255) if i == active else (255, 255, 255, 255)
            draw.text((cx, py0 + 13), w, font=font, fill=col)
            cx += widths[i] + gap
        im.convert("RGB").save(fpath)


def build_whatif_video(project_dir: Path, fps: int = 24, res: str = "1280x720") -> Path:
    project_dir = project_dir.resolve()
    raw_data = json.loads((project_dir / "beats.json").read_text(encoding="utf-8"))
    errors, _ = validate_whatif_beats(raw_data)
    if errors:
        raise ValueError(f"WhatIf 3D beats invalid: {errors}")

    blender_bin = find_blender_bin()
    build_dir = project_dir / "build"
    out_dir = project_dir / "output"
    build_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    from audio_master import mix_and_master_audio
    from tts_generator import generate_synced_voiceover

    synced = generate_synced_voiceover(raw_data, build_dir, fps=fps)
    mastered_audio = mix_and_master_audio(synced, build_dir)
    scene_script = WHATIF_DIR / "scene_builder.py"

    # Pass 1: Fast Contact-Sheet Preview
    t0 = time.time()
    subprocess.run(
        [blender_bin, "--background", "--python", str(scene_script), "--", "--project", str(project_dir), "--mode", "preview", "--fps", str(fps), "--res", res],
        check=True,
    )
    _make_contact_sheet(build_dir / "preview_shots", out_dir / "qa_contact_sheet.png")

    # Pass 2: Full 3D EEVEE Render
    subprocess.run(
        [blender_bin, "--background", "--python", str(scene_script), "--", "--project", str(project_dir), "--mode", "full", "--fps", str(fps), "--res", res],
        check=True,
    )

    if bool(raw_data.get("burn_captions", True)):
        _burn_captions_on_frames(build_dir / "frames", synced["beats"], float(synced["total_duration_sec"]), fps)

    out_mp4 = out_dir / "what_if_3d_16x9.mp4"
    vcodec = "h264_videotoolbox" if platform.system() == "Darwin" else "libx264"
    vcodec_args = (
        ["-c:v", "h264_videotoolbox", "-b:v", "10M", "-allow_sw", "1"]
        if vcodec == "h264_videotoolbox"
        else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19"]
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-framerate", str(fps),
            "-i", str(build_dir / "frames" / "frame_%04d.png"),
            "-i", str(mastered_audio),
            "-map", "0:v:0", "-map", "1:a:0",
            *vcodec_args, "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )

    first_frame = build_dir / "frames" / "frame_0001.png"
    if first_frame.exists():
        shutil.copy2(first_frame, out_dir / "thumbnail.png")

    print(f"[what_if_3d] Done in {time.time() - t0:.1f}s -> {out_mp4}")
    return out_mp4


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--res", default="1280x720")
    args = parser.parse_args()
    build_whatif_video(args.project, fps=args.fps, res=args.res)
    return 0


if __name__ == "__main__":
    sys.exit(main())

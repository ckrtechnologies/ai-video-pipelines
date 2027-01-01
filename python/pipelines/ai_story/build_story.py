#!/usr/bin/env python3
"""
ai_story: Kie.ai Flux Kontext + Wan 3.0 Animated Story Builder (1GB VM Ready).
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PY_ROOT = HERE.parent.parent
FACELESS_DIR = PY_ROOT / "pipelines" / "faceless"
for p in (HERE, PY_ROOT, FACELESS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from kie_client import animate_image_to_video, generate_image
from stock_client import fetch_stock_video, has_stock_api_key

WIDTH = 1280
HEIGHT = 720


def validate_story_beats(data: dict[str, Any]) -> tuple[list[str], list[str]]:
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
            warnings.append(f"Beat {i}: {words} words (recommend <=18 to fit 5s AI video clips)")
        mode = str(b.get("mode", "video")).lower()
        if mode == "stock":
            if not str(b.get("stock_query", "")).strip() and not str(b.get("image_prompt", "")).strip():
                errors.append(f"Beat {i}: stock beat missing stock_query or image_prompt")
        elif not str(b.get("image_prompt", "")).strip():
            errors.append(f"Beat {i}: missing image_prompt")
        if mode == "video" and not str(b.get("motion_prompt", "")).strip():
            warnings.append(f"Beat {i}: missing motion_prompt (will fallback to image_prompt)")
    return errors, warnings


def _ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return max(0.1, float(out))


def _load_caption_font(size: int = 34) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _build_caption_overlays(
    synced_beats: list[dict[str, Any]], total_dur: float, chunk_size: int = 4
) -> tuple[list[dict[str, Any]], list[float]]:
    font = _load_caption_font(34)
    states: list[dict[str, Any]] = []
    strip_h = 110
    for b in synced_beats:
        words = str(b.get("narration", "")).split()
        if not words:
            continue
        start = float(b.get("start_sec", 0.0))
        end = min(total_dur, float(b.get("end_sec", start + float(b.get("duration_sec", 4.0)))))
        dur = max(0.2, end - start)
        per_word = dur / len(words)
        for cs in range(0, len(words), chunk_size):
            chunk = words[cs : cs + chunk_size]
            for li in range(len(chunk)):
                w_start = start + (cs + li) * per_word
                w_end = min(end, start + (cs + li + 1) * per_word)
                strip = Image.new("RGBA", (WIDTH, strip_h), (0, 0, 0, 0))
                draw = ImageDraw.Draw(strip)
                widths = [draw.textlength(w + " ", font=font) for w in chunk]
                total_w = sum(widths) - draw.textlength(" ", font=font)
                pad_x, pad_y = 24, 12
                box_w = total_w + pad_x * 2
                box_h = 56
                bx0 = int((WIDTH - box_w) / 2)
                by0 = int((strip_h - box_h) / 2)
                draw.rounded_rectangle(
                    [bx0, by0, bx0 + box_w, by0 + box_h],
                    radius=18,
                    fill=(14, 16, 22, 195),
                )
                cx = bx0 + pad_x
                cy = by0 + pad_y - 2
                for idx, w in enumerate(chunk):
                    color = (255, 215, 0, 255) if idx == li else (255, 255, 255, 255)
                    draw.text((cx, cy), w, font=font, fill=color)
                    cx += widths[idx]
                states.append({"start": w_start, "end": w_end, "strip": strip})
    return states, [s["start"] for s in states]


def _assemble_with_captions(
    stitched_mp4: Path,
    mastered_audio: Path,
    out_mp4: Path,
    synced_beats: list[dict[str, Any]],
    total_dur: float,
    fps: int,
    burn_captions: bool,
    vcodec_args: list[str],
) -> None:
    if not burn_captions:
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(stitched_mp4),
                "-i", str(mastered_audio),
                "-map", "0:v:0", "-map", "1:a:0",
                *vcodec_args,
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        return

    states, starts = _build_caption_overlays(synced_beats, total_dur)
    strip_y = HEIGHT - 125
    frame_bytes = WIDTH * HEIGHT * 3

    dec = subprocess.Popen(
        [
            "ffmpeg", "-y", "-i", str(stitched_mp4),
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    enc = subprocess.Popen(
        [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{WIDTH}x{HEIGHT}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-",
            "-i", str(mastered_audio),
            "-map", "0:v:0", "-map", "1:a:0",
            *vcodec_args,
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    assert dec.stdout is not None and enc.stdin is not None
    frame_idx = 0
    while True:
        raw = dec.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            break
        t = frame_idx / float(fps)
        pos = bisect.bisect_right(starts, t) - 1
        if 0 <= pos < len(states) and states[pos]["start"] <= t < states[pos]["end"]:
            img = Image.frombytes("RGB", (WIDTH, HEIGHT), raw)
            strip = states[pos]["strip"]
            img.paste(strip, (0, strip_y), strip)
            enc.stdin.write(img.tobytes())
        else:
            enc.stdin.write(raw)
        frame_idx += 1

    enc.stdin.close()
    dec.wait()
    enc_err = enc.stderr.read().decode("utf-8", errors="ignore") if enc.stderr else ""
    if enc.wait() != 0:
        raise RuntimeError(f"FFmpeg encode failed: {enc_err[-500:]}")


def _fit_clip_to_duration(
    src_mp4: Path, out_mp4: Path, target_dur: float, fps: int, tone: str = ""
) -> Path:
    src_dur = _ffprobe_duration(src_mp4)
    tone_filter = ""
    if tone == "warm":
        tone_filter = ",colorbalance=rs=0.06:gs=0.02:bs=-0.06,eq=contrast=1.06:saturation=1.08"
    elif tone == "cool":
        tone_filter = ",colorbalance=rs=-0.06:gs=-0.01:bs=0.07,eq=contrast=1.06:saturation=0.92"

    # Adjust playback speed slightly (clamped between 0.7x and 1.35x) or trim/loop cleanly
    ratio = target_dur / src_dur
    if 0.72 <= ratio <= 1.35:
        vf = (
            f"setpts={ratio:.5f}*PTS,"
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},fps={fps}{tone_filter},format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y", "-i", str(src_mp4),
            "-vf", vf, "-t", f"{target_dur:.3f}",
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            str(out_mp4),
        ]
    else:
        vf = (
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},fps={fps}{tone_filter},format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(src_mp4),
            "-vf", vf, "-t", f"{target_dur:.3f}",
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            str(out_mp4),
        ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return out_mp4


def _kenburns_image_to_clip(img_path: Path, out_mp4: Path, target_dur: float, fps: int) -> Path:
    frames = max(1, int(round(target_dur * fps)))
    vf = (
        f"scale=1600:900:force_original_aspect_ratio=increase,crop=1600:900,"
        f"zoompan=z='min(zoom+0.0012,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s={WIDTH}x{HEIGHT}:fps={fps},format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", str(img_path),
        "-vf", vf, "-t", f"{target_dur:.3f}",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return out_mp4


def build_ai_story_video(project_dir: Path, fps: int = 24) -> Path:
    project_dir = project_dir.resolve()
    raw_data = json.loads((project_dir / "beats.json").read_text(encoding="utf-8"))
    errors, _ = validate_story_beats(raw_data)
    if errors:
        raise ValueError(f"AI Story beats invalid: {errors}")

    build_dir = project_dir / "build"
    cache_dir = build_dir / "kie_cache"
    stock_cache_dir = build_dir / "stock_cache"
    clips_dir = build_dir / "clips"
    out_dir = project_dir / "output"
    for d in (build_dir, cache_dir, stock_cache_dir, clips_dir, out_dir):
        d.mkdir(parents=True, exist_ok=True)

    from audio_master import mix_and_master_audio
    from tts_generator import generate_synced_voiceover

    synced = generate_synced_voiceover(raw_data, build_dir, fps=fps)
    mastered_audio = mix_and_master_audio(synced, build_dir)
    synced_beats = synced["beats"]
    total_dur = float(synced["total_duration_sec"])

    image_model = str(raw_data.get("image_model", "flux1-kontext"))
    video_model = str(raw_data.get("video_model", "wan/3-0-video"))
    aspect_ratio = str(raw_data.get("aspect_ratio", "16:9"))
    burn_captions = bool(raw_data.get("burn_captions", True))

    prev_image_url: str | None = None
    used_stock_ids: set[str] = set()
    stock_available = has_stock_api_key()
    fitted_clips: list[Path] = []
    t0 = time.monotonic()

    for idx, beat in enumerate(synced_beats, start=1):
        img_prompt = str(beat.get("image_prompt", "")).strip()
        motion_prompt = str(beat.get("motion_prompt") or img_prompt).strip()
        stock_query = str(beat.get("stock_query", "")).strip()
        tone = str(beat.get("tone", "")).strip().lower()
        mode = str(beat.get("mode", "video")).lower()
        edit_from_prev = bool(beat.get("edit_from_prev", False))
        target_dur = max(0.5, float(beat.get("duration_sec", 4.0)))
        fitted_path = clips_dir / f"fitted_{idx:03d}.mp4"

        if mode == "stock":
            if stock_available and stock_query:
                print(f"[ai_story] Beat {idx}/{len(synced_beats)}: fetching stock clip ({stock_query})...", flush=True)
                stock_mp4 = fetch_stock_video(
                    stock_query,
                    stock_cache_dir,
                    used_stock_ids,
                    aspect_ratio=aspect_ratio,
                )
                if stock_mp4 is not None:
                    _fit_clip_to_duration(stock_mp4, fitted_path, target_dur, fps=fps, tone=tone)
                    fitted_clips.append(fitted_path)
                    continue
            print(
                f"[ai_story] Beat {idx}/{len(synced_beats)}: stock unavailable/no match; falling back to keyframe.",
                flush=True,
            )
            mode = "image"

        sig = hashlib.sha1(
            f"{idx}|{image_model}|{video_model}|{mode}|{img_prompt}|{motion_prompt}".encode("utf-8")
        ).hexdigest()[:12]

        img_path = cache_dir / f"beat_{idx:03d}_{sig}.png"
        url_meta = cache_dir / f"beat_{idx:03d}_{sig}.json"
        if img_path.exists() and url_meta.exists():
            remote_img_url = json.loads(url_meta.read_text(encoding="utf-8"))["image_url"]
        else:
            src_url = prev_image_url if (edit_from_prev and prev_image_url) else None
            print(f"[ai_story] Beat {idx}/{len(synced_beats)}: generating keyframe ({image_model})...", flush=True)
            _, remote_img_url = generate_image(
                img_prompt,
                img_path,
                model=image_model,
                aspect_ratio=aspect_ratio,
                source_image_url=src_url,
            )
            url_meta.write_text(json.dumps({"image_url": remote_img_url}), encoding="utf-8")

        prev_image_url = remote_img_url
        if idx == 1:
            thumb_path = out_dir / "thumbnail.png"
            if not thumb_path.exists():
                thumb_path.write_bytes(img_path.read_bytes())

        if mode == "video":
            raw_mp4 = cache_dir / f"beat_{idx:03d}_{sig}.mp4"
            if not raw_mp4.exists():
                print(f"[ai_story] Beat {idx}/{len(synced_beats)}: animating with {video_model}...", flush=True)
                animate_image_to_video(
                    remote_img_url,
                    motion_prompt,
                    raw_mp4,
                    model=video_model,
                    duration_sec=5,
                    resolution="720P",
                )
            _fit_clip_to_duration(raw_mp4, fitted_path, target_dur, fps=fps)
        else:
            _kenburns_image_to_clip(img_path, fitted_path, target_dur, fps=fps)

        fitted_clips.append(fitted_path)

    concat_list = build_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in fitted_clips) + "\n",
        encoding="utf-8",
    )

    stitched_mp4 = build_dir / "stitched_video.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            str(stitched_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    out_mp4 = out_dir / "ai_story_16x9.mp4"
    vcodec = "h264_videotoolbox" if platform.system() == "Darwin" else "libx264"
    vcodec_args = (
        ["-c:v", "h264_videotoolbox", "-b:v", "8M", "-allow_sw", "1"]
        if vcodec == "h264_videotoolbox"
        else ["-c:v", "libx264", "-preset", "veryfast", "-threads", "1", "-crf", "19"]
    )

    _assemble_with_captions(
        stitched_mp4=stitched_mp4,
        mastered_audio=mastered_audio,
        out_mp4=out_mp4,
        synced_beats=synced_beats,
        total_dur=total_dur,
        fps=fps,
        burn_captions=burn_captions,
        vcodec_args=vcodec_args,
    )

    elapsed = time.monotonic() - t0
    print(f"[ai_story] Built {out_mp4} ({total_dur:.2f}s) in {elapsed:.1f}s", flush=True)
    return out_mp4


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Kie.ai animated story video")
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--fps", type=int, default=24)
    args = parser.parse_args()
    build_ai_story_video(args.project, fps=args.fps)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

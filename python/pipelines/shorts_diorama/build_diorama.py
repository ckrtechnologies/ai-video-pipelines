#!/usr/bin/env python3
"""
shorts_diorama_pipeline: Pure-Python 9:16 Dark Diorama Motion-Graphics Builder.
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
from typing import Any

from PIL import Image

PY_ROOT = Path(__file__).resolve().parent.parent.parent
FACELESS_DIR = PY_ROOT / "pipelines" / "faceless"
DIORAMA_DIR = Path(__file__).resolve().parent
for p in (DIORAMA_DIR, FACELESS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from diorama_renderer import HEIGHT, WIDTH, render_diorama_frame


def validate_diorama_beats(data: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    beats = data.get("beats", [])
    if not beats:
        return ["No beats found in beats.json"], warnings
    for i, b in enumerate(beats, start=1):
        words = len(str(b.get("narration", "")).split())
        if words == 0:
            errors.append(f"Beat {i}: empty narration")
        elif words > 22:
            warnings.append(f"Beat {i}: {words} words (recommend <=16 for punchy 9:16 pacing)")
    return errors, warnings


def _build_caption_states(
    synced_beats: list[dict[str, Any]],
    total_dur: float,
    chunk_size: int = 3,
) -> list[dict[str, Any]]:
    states: list[dict[str, Any]] = []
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
    return states


def _find_caption_at(states: list[dict[str, Any]], starts: list[float], t: float) -> dict[str, Any] | None:
    if not states:
        return None
    idx = bisect.bisect_right(starts, t) - 1
    if 0 <= idx < len(states) and states[idx]["start"] <= t < states[idx]["end"]:
        return states[idx]
    return None


def _try_fetch_photo(query: str, cache_dir: Path, idx: int) -> Image.Image | None:
    if not query.strip():
        return None
    try:
        from scene_renderer import _fetch_image_for_query
        cache_dir.mkdir(parents=True, exist_ok=True)
        out_img = cache_dir / f"photo_{idx:03d}.jpg"
        if not out_img.exists():
            _fetch_image_for_query(query, out_img)
        if out_img.exists():
            return Image.open(out_img).convert("RGB")
    except Exception:
        return None
    return None


def build_diorama_video(project_dir: Path, fps: int = 30) -> Path:
    project_dir = project_dir.resolve()
    raw_data = json.loads((project_dir / "beats.json").read_text(encoding="utf-8"))
    errors, _ = validate_diorama_beats(raw_data)
    if errors:
        raise ValueError(f"Diorama beats invalid: {errors}")

    build_dir = project_dir / "build"
    out_dir = project_dir / "output"
    build_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    from audio_master import mix_and_master_audio
    from tts_generator import generate_synced_voiceover

    synced = generate_synced_voiceover(raw_data, build_dir, fps=fps)
    mastered_audio = mix_and_master_audio(synced, build_dir)
    synced_beats = synced["beats"]
    total_dur = float(synced["total_duration_sec"])
    total_frames = int(round(total_dur * fps))

    burn_captions = bool(raw_data.get("burn_captions", True))
    cap_states = _build_caption_states(synced_beats, total_dur, chunk_size=3) if burn_captions else []
    cap_starts = [s["start"] for s in cap_states]

    # Pre-fetch any image_query photos once per beat
    photo_cache: dict[int, Image.Image | None] = {}
    img_dir = build_dir / "diorama_photos"
    for i, b in enumerate(synced_beats):
        q = str(b.get("image_query", "")).strip()
        photo_cache[i] = _try_fetch_photo(q, img_dir, i) if q else None

    out_mp4 = out_dir / "shorts_diorama_9x16.mp4"
    vcodec = "h264_videotoolbox" if platform.system() == "Darwin" else "libx264"
    vcodec_args = (
        ["-c:v", "h264_videotoolbox", "-b:v", "10M", "-allow_sw", "1"]
        if vcodec == "h264_videotoolbox"
        else ["-c:v", "libx264", "-preset", "veryfast", "-threads", "1", "-crf", "19"]
    )

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{WIDTH}x{HEIGHT}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-",
        "-i", str(mastered_audio),
        "-map", "0:v:0", "-map", "1:a:0",
        *vcodec_args, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    t0 = time.time()
    beat_idx = 0
    for frame_i in range(total_frames):
        t_global = frame_i / fps
        while beat_idx + 1 < len(synced_beats) and t_global >= float(synced_beats[beat_idx]["end_sec"]):
            beat_idx += 1
        b = synced_beats[beat_idx]
        t_beat = max(0.0, t_global - float(b["start_sec"]))
        cap = _find_caption_at(cap_states, cap_starts, t_global) if burn_captions else None
        img = render_diorama_frame(b, t_beat, float(b["duration_sec"]), cap_state=cap, photo_img=photo_cache.get(beat_idx))
        proc.stdin.write(img.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        err = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        raise RuntimeError(f"FFmpeg failed ({ret}): {err[-800:]}")
    print(f"[shorts_diorama] Done in {time.time() - t0:.1f}s -> {out_mp4}")
    return out_mp4


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()
    build_diorama_video(args.project, fps=args.fps)
    return 0


if __name__ == "__main__":
    sys.exit(main())

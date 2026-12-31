#!/usr/bin/env python3
"""
Background Music (Real Tracks Only), SFX Mixer & -14 LUFS Audio Mastering via FFmpeg.
Uses Styles folder used in the video/sound_effects/*.wav and optional real music
tracks placed in faceless_pipeline/music/ (no synthetic sine-wave drones).
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SFX_DIR = REPO_ROOT / "Styles folder used in the video" / "sound_effects"
MUSIC_DIR = Path(__file__).resolve().parent / "music"


def _resolve_sfx(sfx_name: str) -> Path | None:
    if not sfx_name:
        return None
    exact = SFX_DIR / sfx_name
    if exact.exists():
        return exact
    q = sfx_name.lower()
    for f in sorted(SFX_DIR.glob("*.wav")):
        if q in f.name.lower():
            return f
    return None


def _resolve_music_file(synced_beats: dict) -> Path | None:
    if not synced_beats.get("music", False):
        return None
    explicit = synced_beats.get("music_file")
    if explicit:
        p = Path(explicit)
        if not p.is_absolute():
            p = MUSIC_DIR / explicit
        if p.exists():
            return p
    if MUSIC_DIR.exists():
        for ext in ("*.mp3", "*.wav", "*.m4a"):
            tracks = sorted(MUSIC_DIR.glob(ext))
            if tracks:
                return tracks[0]
    return None


def mix_and_master_audio(synced_beats: dict, build_dir: Path) -> Path:
    voice_wav = Path(synced_beats["voiceover_wav"])
    total_dur = float(synced_beats["total_duration_sec"])
    music_db = float(synced_beats.get("music_db", -26.0))

    mixed_wav = build_dir / "audio_mixed.wav"
    mastered_m4a = build_dir / "audio_mastered.m4a"

    inputs = ["-i", str(voice_wav)]
    filter_parts = ["[0:a]volume=1.0[voice]"]
    mix_labels = ["[voice]"]
    next_idx = 1

    music_path = _resolve_music_file(synced_beats)
    if music_path:
        fade_out_start = max(0.5, total_dur - 1.5)
        inputs += ["-stream_loop", "-1", "-i", str(music_path)]
        filter_parts.append(
            f"[{next_idx}:a]aresample=48000,atrim=0:{total_dur:.3f},"
            f"afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_start:.3f}:d=1.5,"
            f"volume={music_db}dB[music]"
        )
        mix_labels.append("[music]")
        next_idx += 1

    for beat in synced_beats["beats"]:
        sfx_path = _resolve_sfx(beat.get("sfx", ""))
        if sfx_path:
            inputs += ["-i", str(sfx_path)]
            delay_ms = max(0, int(round(float(beat["start_sec"]) * 1000)))
            lbl = f"[sfx{next_idx}]"
            filter_parts.append(
                f"[{next_idx}:a]aresample=48000,volume=-15dB,adelay={delay_ms}|{delay_ms}{lbl}"
            )
            mix_labels.append(lbl)
            next_idx += 1

    if len(mix_labels) == 1:
        subprocess.run(["cp", str(voice_wav), str(mixed_wav)], check=True)
    else:
        filter_complex = (
            ";".join(filter_parts)
            + f";{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0[out]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                *inputs,
                "-filter_complex", filter_complex,
                "-map", "[out]",
                "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                str(mixed_wav),
            ],
            check=True,
        )

    # Pass 1: measure loudnorm stats
    p1 = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-i", str(mixed_wav),
            "-af", "loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.DOTALL)
    if match:
        stats = json.loads(match.group(0))
        af = (
            f"loudnorm=I=-14:TP=-1.0:LRA=11:"
            f"measured_I={stats['input_i']}:"
            f"measured_LRA={stats['input_lra']}:"
            f"measured_TP={stats['input_tp']}:"
            f"measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true"
        )
    else:
        af = "loudnorm=I=-14:TP=-1.0:LRA=11"

    # Pass 2: normalize to -14 LUFS and encode AAC 320k at standard 48kHz
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(mixed_wav),
            "-af", af,
            "-ar", "48000", "-ac", "2",
            "-c:a", "aac", "-b:a", "320k",
            str(mastered_m4a),
        ],
        check=True,
    )
    return mastered_m4a

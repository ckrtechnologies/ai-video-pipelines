#!/usr/bin/env python3
"""
Free AI Voiceover, Frame-Exact A/V Sync & Instagram-Style Caption Generator.
Pads every beat's audio to an exact integer number of video frames (N / fps)
so multi-minute, 60+ beat videos stay locked at 0.000s drift.
"""

from __future__ import annotations

import asyncio
import json
import math
import subprocess
from pathlib import Path

import edge_tts


def probe_duration(audio_path: Path) -> float:
    res = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    return float(res.stdout.strip())


async def _synth_with_words(
    text: str,
    voice: str,
    rate: str,
    out_mp3: Path,
    sem: asyncio.Semaphore,
) -> list[dict]:
    async with sem:
        for attempt in range(1, 4):
            try:
                communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, boundary="WordBoundary")
                words: list[dict] = []
                with open(out_mp3, "wb") as f:
                    async for chunk in communicate.stream():
                        if chunk["type"] == "audio":
                            f.write(chunk["data"])
                        elif chunk["type"] == "WordBoundary":
                            start_s = chunk["offset"] / 10_000_000.0
                            dur_s = chunk["duration"] / 10_000_000.0
                            words.append({
                                "word": chunk["text"],
                                "start_sec": round(start_s, 3),
                                "end_sec": round(start_s + dur_s, 3),
                            })
                return words
            except Exception:
                if attempt == 3:
                    raise
                await asyncio.sleep(1.5 * attempt)
    return []


def generate_synced_voiceover(
    beats_data: dict,
    build_dir: Path,
    fps: int = 30,
) -> dict:
    """Generate per-beat TTS audio snapped to exact video frame boundaries."""
    audio_dir = build_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    voice = beats_data.get("voice", "en-US-AndrewNeural")
    rate = beats_data.get("voice_rate", "+8%")
    beats = beats_data.get("beats", [])
    if not beats:
        raise ValueError("beats.json contains no 'beats' entries.")

    async def _run_all() -> list[list[dict]]:
        sem = asyncio.Semaphore(2)
        tasks = []
        for idx, beat in enumerate(beats, start=1):
            mp3_path = audio_dir / f"beat_{idx:03d}.mp3"
            tasks.append(_synth_with_words(beat["narration"], voice, rate, mp3_path, sem))
        return await asyncio.gather(*tasks)

    beat_words_list = asyncio.run(_run_all())

    concat_list = audio_dir / "concat.txt"
    concat_lines: list[str] = []
    cursor_frames = 0
    synced_beats = []

    for idx, (beat, raw_words) in enumerate(zip(beats, beat_words_list), start=1):
        mp3_path = audio_dir / f"beat_{idx:03d}.mp3"
        wav_path = audio_dir / f"beat_{idx:03d}.wav"
        pad_sec = float(beat.get("pause_after_sec", 0.05))
        # Add 300ms clean lead-in on Beat 1 so the very first spoken word is never clipped
        lead_in_sec = 0.30 if idx == 1 else float(beat.get("lead_in_sec", 0.0))

        raw_dur = lead_in_sec + probe_duration(mp3_path) + pad_sec
        exact_frames = max(1, int(math.ceil(raw_dur * fps)))
        exact_dur = exact_frames / float(fps)

        lead_ms = int(round(lead_in_sec * 1000))
        af_chain = (
            f"adelay={lead_ms}|{lead_ms},apad=whole_dur={exact_dur:.6f}"
            if lead_ms > 0
            else f"apad=whole_dur={exact_dur:.6f}"
        )

        # Pad audio to exact frame-aligned duration (0.000s drift across 100+ beats)
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(mp3_path),
                "-af", af_chain,
                "-t", f"{exact_dur:.6f}",
                "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                str(wav_path),
            ],
            check=True,
        )

        start_sec = round(cursor_frames / float(fps), 6)
        cursor_frames += exact_frames
        end_sec = round(cursor_frames / float(fps), 6)

        global_words = []
        for w in raw_words:
            global_words.append({
                "word": w["word"],
                "start_sec": round(start_sec + lead_in_sec + w["start_sec"], 3),
                "end_sec": round(start_sec + lead_in_sec + w["end_sec"], 3),
            })

        beat_copy = dict(beat)
        beat_copy["index"] = idx
        beat_copy["scene"] = beat.get("scene", idx)
        beat_copy["audio_file"] = str(wav_path)
        beat_copy["frames"] = exact_frames
        beat_copy["start_sec"] = start_sec
        beat_copy["end_sec"] = end_sec
        beat_copy["duration_sec"] = round(exact_dur, 6)
        beat_copy["words"] = global_words
        synced_beats.append(beat_copy)
        concat_lines.append(f"file '{wav_path.resolve()}'")

    concat_list.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
    voiceover_wav = build_dir / "voiceover.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c:a", "pcm_s16le",
            str(voiceover_wav),
        ],
        check=True,
    )

    synced = dict(beats_data)
    synced["voiceover_wav"] = str(voiceover_wav)
    synced["total_frames"] = cursor_frames
    synced["total_duration_sec"] = round(cursor_frames / float(fps), 6)
    synced["beats"] = synced_beats

    synced_path = build_dir / "synced_beats.json"
    synced_path.write_text(json.dumps(synced, indent=2) + "\n", encoding="utf-8")
    return synced

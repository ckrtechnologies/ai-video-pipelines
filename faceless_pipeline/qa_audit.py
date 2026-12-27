#!/usr/bin/env python3
"""
Zero-Token-Waste QA Frame Extractor, Contact-Sheet Builder & Scene-by-Scene Auditor.
Extracts 1 representative frame per scene from final_video_16x9.mp4, builds 4x4
contact sheets via FFmpeg, runs deterministic audio/visual/asset checks, and
writes output/qa_audit_report.md.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from eval_video import _frame_ssim, _window_mean_db


def _frame_luma_span(png_path: Path) -> tuple[float, float]:
    """Returns (YMIN, YMAX) luma range of a frame to catch blank/black/white frames."""
    res = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-i", str(png_path),
            "-vf", "signalstats,metadata=mode=print",
            "-f", "null", "-",
        ],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False,
    )
    m_min = re.search(r"lavfi\.signalstats\.YMIN=([0-9.]+)", res.stderr)
    m_max = re.search(r"lavfi\.signalstats\.YMAX=([0-9.]+)", res.stderr)
    ymin = float(m_min.group(1)) if m_min else 0.0
    ymax = float(m_max.group(1)) if m_max else 255.0
    return ymin, ymax


def _extract_scene_frames(mp4_path: Path, beats: list[dict], qa_dir: Path) -> list[Path]:
    qa_dir.mkdir(parents=True, exist_ok=True)
    frames: list[Path] = []
    for i, b in enumerate(beats):
        sc = b.get("scene", i + 1)
        t_mid = float(b["start_sec"]) + 0.65 * float(b["duration_sec"])
        out_png = qa_dir / f"scene_{sc:03d}.png"
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{t_mid:.3f}", "-i", str(mp4_path),
                "-frames:v", "1", "-vf", "scale=640:360",
                str(out_png),
            ],
            check=True,
        )
        frames.append(out_png)
    return frames


def _build_contact_sheets(frames: list[Path], sheets_dir: Path, cols: int = 4, rows: int = 4) -> list[Path]:
    sheets_dir.mkdir(parents=True, exist_ok=True)
    per_sheet = cols * rows
    sheets: list[Path] = []
    for s_idx in range(0, len(frames), per_sheet):
        batch = frames[s_idx : s_idx + per_sheet]
        sheet_num = (s_idx // per_sheet) + 1
        out_sheet = sheets_dir / f"sheet_{sheet_num:02d}.png"
        list_txt = sheets_dir / f"sheet_{sheet_num:02d}.txt"
        list_txt.write_text(
            "\n".join(f"file '{p.resolve()}'" for p in batch) + "\n",
            encoding="utf-8",
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(list_txt),
                "-vf", f"tile={cols}x{rows}:margin=6:padding=6:color=0x1E293B",
                "-frames:v", "1",
                str(out_sheet),
            ],
            check=True,
        )
        sheets.append(out_sheet)
    return sheets


def run_qa_audit(project_dir: Path) -> Path:
    build_dir = project_dir / "build"
    out_dir = project_dir / "output"
    mp4_path = out_dir / "final_video_16x9.mp4"
    synced_path = build_dir / "synced_beats.json"

    if not mp4_path.exists() or not synced_path.exists():
        raise FileNotFoundError("Missing final_video_16x9.mp4 or synced_beats.json")

    synced = json.loads(synced_path.read_text(encoding="utf-8"))
    beats = synced["beats"]
    total_dur = float(synced["total_duration_sec"])

    print(f"[QA 1/3] Extracting {len(beats)} mid-scene frames from {mp4_path.name}...")
    frames = _extract_scene_frames(mp4_path, beats, build_dir / "qa_frames")

    print("[QA 2/3] Building 4x4 contact sheets...")
    sheets = _build_contact_sheets(frames, build_dir / "qa_sheets", cols=4, rows=4)
    for sh in sheets:
        print(f"  -> {sh}")

    print("[QA 3/3] Running deterministic audio, cut-SSIM, luma & asset checks...")
    report_lines = [
        f"# QA Audit Report ({project_dir.name} / {mp4_path.name})",
        "",
        f"- **Total Scenes**: {len(beats)}",
        f"- **Total Duration**: `{total_dur:.2f}s` (`{synced.get('total_frames', 0)}` frames)",
        f"- **Contact Sheets**: {', '.join(s.name for s in sheets)}",
        "",
        "| Scene | Time | Type | Audio dB | Cut SSIM | Status | Details & Comments |",
        "|---|---|---|---|---|---|---|",
    ]

    fail_count = 0
    for i, (b, png_p) in enumerate(zip(beats, frames)):
        sc = b.get("scene", i + 1)
        t0 = float(b["start_sec"])
        t1 = float(b["end_sec"])
        dur = float(b["duration_sec"])
        vtype = b.get("type", "motion_card")

        mean_db = _window_mean_db(mp4_path, t0, dur)
        ymin, ymax = _frame_luma_span(png_p)
        ssim_str = "-"
        notes: list[str] = []
        status = "PASS"

        if mean_db < -36.0:
            status = "FAIL"
            notes.append(f"Audio dropout ({mean_db:.1f} dB)")
        if (ymax - ymin) < 12.0:
            status = "FAIL"
            notes.append(f"Blank/flat frame (luma {ymin:.0f}..{ymax:.0f})")

        if i > 0:
            ssim_val = _frame_ssim(mp4_path, max(0.05, t0 - 0.08), min(total_dur - 0.05, t0 + 0.10))
            ssim_str = f"{ssim_val:.3f}"
            if ssim_val > 0.995:
                status = "FAIL"
                notes.append(f"No visual cut at boundary (SSIM={ssim_val:.3f})")

        if vtype == "image_kenburns":
            q = b.get("image_query", b.get("headline", ""))
            slug = re.sub(r"[^a-z0-9]+", "_", q.lower()).strip("_")
            cached = list((build_dir / "images").glob(f"{slug}.*"))
            if not cached:
                status = "FAIL"
                notes.append(f"Wikipedia photo missing for '{q}' (fell back to plain card)")

        if status == "FAIL":
            fail_count += 1
        comment = "; ".join(notes) if notes else "Audio, cut, and frame contrast OK"
        report_lines.append(
            f"| {sc} | {t0:.2f}-{t1:.2f}s | `{vtype}` | {mean_db:.1f} dB | {ssim_str} | **{status}** | {comment} |"
        )

    report_path = out_dir / "qa_audit_report.md"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print(f"[QA Done] {len(beats) - fail_count}/{len(beats)} deterministic PASS, {fail_count} FAIL -> {report_path}")
    return report_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract scene frames, contact sheets, and run QA audit.")
    parser.add_argument("--project", type=Path, required=True)
    args = parser.parse_args()
    run_qa_audit(args.project.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())

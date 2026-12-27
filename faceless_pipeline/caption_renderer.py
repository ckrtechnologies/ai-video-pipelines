#!/usr/bin/env python3
"""
Instagram-Style Burned Caption Overlay Renderer (Zero libass required).
Uses Playwright (transparent PNGs with real Inter font, dark rounded pill,
and active-word #FFE600 pop) + FFmpeg concat demuxer -> RGBA overlay video.
"""

from __future__ import annotations

import html
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright


def _launch_browser(p):
    chrome_app = Path("/Applications/Google Chrome.app")
    if chrome_app.exists():
        return p.chromium.launch(channel="chrome", headless=True)
    return p.chromium.launch(headless=True)


def _build_caption_states_per_beat(beats: list[dict], total_duration: float, chunk_size: int = 3) -> list[dict]:
    """
    Builds contiguous timeline states [{start, end, words, active_idx}] covering [0, total_duration].
    Chunks words strictly within each beat so words from the next scene never bleed into the current scene.
    """
    states: list[dict] = []
    cursor = 0.0

    for beat in beats:
        beat_words = beat.get("words", [])
        beat_end = float(beat.get("end_sec", cursor))
        for i in range(0, len(beat_words), chunk_size):
            chunk = beat_words[i : i + chunk_size]
            if not chunk:
                continue
            for active_idx, w in enumerate(chunk):
                t0 = max(cursor, float(w["start_sec"]))
                if t0 > cursor + 0.02:
                    states.append({"start": cursor, "end": t0, "words": [], "active_idx": -1})

                if active_idx + 1 < len(chunk):
                    t1 = float(chunk[active_idx + 1]["start_sec"])
                elif i + chunk_size < len(beat_words):
                    t1 = min(float(w["end_sec"]) + 0.12, float(beat_words[i + chunk_size]["start_sec"]))
                else:
                    t1 = min(float(w["end_sec"]) + 0.12, beat_end)

                t1 = max(t0 + 0.06, t1)
                states.append({
                    "start": t0,
                    "end": t1,
                    "words": [cw["word"] for cw in chunk],
                    "active_idx": active_idx,
                })
                cursor = t1

    if cursor < total_duration:
        states.append({"start": cursor, "end": total_duration, "words": [], "active_idx": -1})
    return states


def render_caption_overlay_mov(
    synced_beats: dict,
    build_dir: Path,
    width: int = 1920,
    height: int = 1080,
    font_size: int = 44,
    bottom_px: int = 64,
    tag: str = "16x9",
) -> Path:
    """Renders a transparent RGBA .mov overlay of Instagram-style captions."""
    cap_dir = build_dir / f"captions_{tag}"
    cap_dir.mkdir(parents=True, exist_ok=True)

    total_dur = float(synced_beats["total_duration_sec"])
    states = _build_caption_states_per_beat(synced_beats["beats"], total_dur, chunk_size=3)

    # Blank transparent frame for pauses
    blank_png = cap_dir / "blank.png"

    shell_html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@800;900&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px; height: {height}px;
    background: transparent;
    overflow: hidden;
    font-family: 'Inter', -apple-system, sans-serif;
  }}
  .wrap {{
    position: absolute;
    left: 0; right: 0;
    bottom: {bottom_px}px;
    display: flex;
    justify-content: center;
    padding: 0 60px;
  }}
  .pill {{
    display: inline-flex;
    align-items: center;
    gap: 16px;
    background: rgba(17, 21, 28, 0.88);
    padding: 16px 32px;
    border-radius: 20px;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.28);
  }}
  .pill.empty {{ display: none; }}
  .word {{
    font-size: {font_size}px;
    font-weight: 800;
    color: #FFFFFF;
    letter-spacing: -0.02em;
    line-height: 1.1;
  }}
  .word.active {{
    color: #FFE600;
    transform: scale(1.08);
  }}
</style></head>
<body>
  <div class="wrap"><div id="pill" class="pill empty"></div></div>
  <script>
    window.__setCaption = function(words, activeIdx) {{
      const pill = document.getElementById('pill');
      if (!words || words.length === 0) {{
        pill.className = 'pill empty';
        pill.innerHTML = '';
        return;
      }}
      pill.className = 'pill';
      pill.innerHTML = words.map((w, i) =>
        `<span class="word ${{i === activeIdx ? 'active' : ''}}">${{w}}</span>`
      ).join('');
    }};
  </script>
</body></html>"""

    concat_lines: list[str] = []
    with sync_playwright() as p:
        browser = _launch_browser(p)
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.set_content(shell_html, wait_until="load")
        page.evaluate("() => document.fonts.ready")

        page.evaluate("() => window.__setCaption([], -1)")
        page.screenshot(path=str(blank_png), type="png", omit_background=True)

        for idx, st in enumerate(states):
            dur = max(0.033, st["end"] - st["start"])
            if not st["words"]:
                png_path = blank_png
            else:
                png_path = cap_dir / f"cap_{idx:04d}.png"
                escaped = [html.escape(w) for w in st["words"]]
                page.evaluate("([w, a]) => window.__setCaption(w, a)", [escaped, st["active_idx"]])
                page.screenshot(path=str(png_path), type="png", omit_background=True)
            concat_lines.append(f"file '{png_path.resolve()}'")
            concat_lines.append(f"duration {dur:.4f}")

        # Repeat last frame per ffmpeg concat demuxer requirement
        concat_lines.append(f"file '{blank_png.resolve()}'")
        browser.close()

    concat_txt = cap_dir / "concat.txt"
    concat_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    overlay_mov = build_dir / f"captions_{tag}.mov"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-vf", "fps=30,format=rgba",
            "-c:v", "png",
            "-t", f"{total_dur:.3f}",
            str(overlay_mov),
        ],
        check=True,
    )
    return overlay_mov

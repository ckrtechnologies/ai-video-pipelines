#!/usr/bin/env python3
"""
faceless-hyperframe: Converts any beats.json / synced_beats.json project into a
native HyperFrames v0.10.60 composition (index.html + compositions/*.html + assets/)
and runs `hyperframes check` + `hyperframes render` using parallel Chrome workers.

Usage:
  faceless_pipeline/.venv/bin/python faceless-hyperframe/build_hf.py \
    --project faceless_pipeline/first_100k_compounding
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PIPELINE_DIR = REPO_ROOT / "pipelines" / "faceless"
sys.path.insert(0, str(PIPELINE_DIR))

from audio_master import mix_and_master_audio
from caption_renderer import _build_caption_states_per_beat
from scene_renderer import (
    _build_motion_html,
    _fetch_wiki_image,
    _find_broll,
    _find_tactile_image,
    load_recipe,
)
from tts_generator import generate_synced_voiceover

HYPERFRAMES_BIN = Path.home() / "Library" / "Application Support" / "HyperFrames" / "agent-cli" / "bin" / "hyperframes"


def _extract_body_and_style(full_html: str) -> tuple[str, str, str]:
    """Extracts (<style>...</style>, body_inner, script_inner) from _build_motion_html."""
    m_style = re.search(r"<style>(.*?)</style>", full_html, re.DOTALL)
    style_css = m_style.group(1) if m_style else ""
    m_body = re.search(r"<body[^>]*>(.*?)<script>", full_html, re.DOTALL)
    body_inner = m_body.group(1).strip() if m_body else ""
    m_script = re.search(r"<script>(.*?)</script>", full_html, re.DOTALL)
    script_inner = m_script.group(1).strip() if m_script else ""
    return style_css, body_inner, script_inner


def _write_scene_composition(
    beat: dict,
    style_id: str,
    comp_id: str,
    out_html: Path,
    assets_dir: Path,
    images_cache: Path,
    width: int = 1920,
    height: int = 1080,
) -> None:
    dur = float(beat["duration_sec"])
    scene_type = beat.get("type", "motion_card")

    if scene_type == "broll":
        broll_src = _find_broll(beat.get("broll_query", ""))
        asset_name = broll_src.name
        dst = assets_dir / asset_name
        if not dst.exists():
            shutil.copy2(broll_src, dst)
        out_html.write_text(
            f"""<template id="{comp_id}-template">
  <div data-composition-id="{comp_id}" data-width="{width}" data-height="{height}" data-duration="{dur:.3f}">
    <video src="assets/{asset_name}" data-start="0" data-duration="{dur:.3f}" muted loop playsinline
      style="width:100%;height:100%;object-fit:cover;display:block;"></video>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <script>
      window.__timelines = window.__timelines || {{}};
      window.__timelines["{comp_id}"] = gsap.timeline({{ paused: true }}).to({{}}, {{ duration: {dur:.3f} }});
    </script>
  </div>
</template>
""",
            encoding="utf-8",
        )
        return

    img_p = None
    if scene_type == "image_kenburns":
        img_p = _fetch_wiki_image(beat.get("image_query", beat.get("headline", "")), images_cache)
    elif scene_type == "tactile_3d":
        img_p = _find_tactile_image(beat.get("tactile_query", ""), height > width)

    recipe = load_recipe(style_id)
    full_html = _build_motion_html(beat, style_id, recipe, width=width, height=height, image_path=img_p)
    style_css, body_inner, script_inner = _extract_body_and_style(full_html)

    # Scope body styles to [data-composition-id="comp_id"]
    scoped_css = style_css.replace("body {", f'[data-composition-id="{comp_id}"] {{')
    is_photo = scene_type == "image_kenburns" and img_p is not None
    extra_cls = "photo-mode" if is_photo else ""

    # Scope DOM queries & __setTime locally to this sub-composition root so 30+ scenes never collide
    local_script = (
        script_inner
        .replace("window.__setTime = function", "const __setTime = function")
        .replace("document.querySelectorAll(", "root.querySelectorAll(")
        .replace("document.querySelector(", "root.querySelector(")
        .replace("document.getElementById(", "root.querySelector('#' + ")
    )
    # Fix getElementById('odo-val') -> root.querySelector('#odo-val')
    local_script = re.sub(r"root\.querySelector\('#' \+ (['\"])([^'\"]+)\1\)", r"root.querySelector('#\2')", local_script)

    out_html.write_text(
        f"""<template id="{comp_id}-template">
  <div data-composition-id="{comp_id}" class="{extra_cls}" data-width="{width}" data-height="{height}" data-duration="{dur:.3f}">
    <style>{scoped_css}</style>
    {body_inner}
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <script>
      (function() {{
        const root = document.querySelector('[data-composition-id="{comp_id}"]');
        {local_script}
        const tl = gsap.timeline({{ paused: true }});
        tl.to({{ t: 0 }}, {{
          t: {dur:.3f},
          duration: {dur:.3f},
          ease: "none",
          onUpdate: function() {{
            if (typeof __setTime === "function") {{
              __setTime(this.targets()[0].t);
            }}
          }}
        }}, 0);
        window.__timelines = window.__timelines || {{}};
        window.__timelines["{comp_id}"] = tl;
      }})();
    </script>
  </div>
</template>
""",
        encoding="utf-8",
    )


def _write_captions_composition(synced: dict, out_html: Path, width: int = 1920, height: int = 1080) -> None:
    total_dur = float(synced["total_duration_sec"])
    states = _build_caption_states_per_beat(synced["beats"], total_dur, chunk_size=3)
    states_json = json.dumps(
        [
            {
                "t0": round(s["start"], 3),
                "t1": round(s["end"], 3),
                "words": [html.escape(w) for w in s["words"]],
                "active": s["active_idx"],
            }
            for s in states if s["words"]
        ]
    )
    font_size = 44 if width > height else 50
    bottom_px = 56 if width > height else 210

    out_html.write_text(
        f"""<template id="captions-template">
  <div data-composition-id="captions" data-width="{width}" data-height="{height}" data-duration="{total_dur:.3f}">
    <style>
      [data-composition-id="captions"] {{
        width: {width}px; height: {height}px; position: relative;
        overflow: hidden; font-family: 'Inter', -apple-system, sans-serif;
      }}
      [data-composition-id="captions"] .cap-wrap {{
        position: absolute; left: 0; right: 0; bottom: {bottom_px}px;
        display: flex; justify-content: center; padding: 0 60px;
      }}
      [data-composition-id="captions"] .cap-pill {{
        display: none; align-items: center; gap: 16px;
        background: rgba(17, 21, 28, 0.88); padding: 16px 32px;
        border-radius: 20px; box-shadow: 0 12px 32px rgba(0,0,0,0.28);
      }}
      [data-composition-id="captions"] .cap-word {{
        font-size: {font_size}px; font-weight: 800; color: #FFFFFF; letter-spacing: -0.02em;
      }}
      [data-composition-id="captions"] .cap-word.active {{
        color: #FFE600; transform: scale(1.08);
      }}
    </style>
    <div class="cap-wrap"><div id="cap-pill" class="cap-pill"></div></div>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <script>
      (function() {{
        const STATES = {states_json};
        const pill = document.getElementById("cap-pill");
        function renderAt(sec) {{
          let cur = null;
          for (let i = 0; i < STATES.length; i++) {{
            if (sec >= STATES[i].t0 && sec < STATES[i].t1) {{ cur = STATES[i]; break; }}
          }}
          if (!cur) {{ pill.style.display = "none"; pill.innerHTML = ""; return; }}
          pill.style.display = "inline-flex";
          pill.innerHTML = cur.words.map((w, i) =>
            `<span class="cap-word ${{i === cur.active ? 'active' : ''}}">${{w}}</span>`
          ).join("");
        }}
        const tl = gsap.timeline({{ paused: true }});
        tl.to({{ t: 0 }}, {{
          t: {total_dur:.3f}, duration: {total_dur:.3f}, ease: "none",
          onUpdate: function() {{ renderAt(this.targets()[0].t); }}
        }}, 0);
        window.__timelines = window.__timelines || {{}};
        window.__timelines["captions"] = tl;
      }})();
    </script>
  </div>
</template>
""",
        encoding="utf-8",
    )


def build_hyperframe_project(source_project: Path, fps: int = 30) -> Path:
    source_project = source_project.resolve()
    beats_data = json.loads((source_project / "beats.json").read_text(encoding="utf-8"))
    src_build = source_project / "build"
    src_build.mkdir(parents=True, exist_ok=True)

    synced_path = src_build / "synced_beats.json"
    if synced_path.exists():
        synced = json.loads(synced_path.read_text(encoding="utf-8"))
    else:
        synced = generate_synced_voiceover(beats_data, src_build, fps=fps)

    mastered_audio = src_build / "audio_mastered.m4a"
    if not mastered_audio.exists():
        mastered_audio = mix_and_master_audio(synced, src_build)

    hf_root = Path(__file__).resolve().parent / source_project.name
    hf_comp = hf_root / "compositions"
    hf_assets = hf_root / "assets"
    hf_out = hf_root / "output"
    hf_comp.mkdir(parents=True, exist_ok=True)
    hf_assets.mkdir(parents=True, exist_ok=True)
    hf_out.mkdir(parents=True, exist_ok=True)

    shutil.copy2(mastered_audio, hf_assets / "audio_mastered.m4a")
    (hf_root / "hyperframes.json").write_text(
        json.dumps(
            {
                "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
                "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
                "media": {"autoProxy": False},
            },
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )

    default_style = synced.get("style_id", "d01_braun_swiss_orange")
    total_dur = float(synced["total_duration_sec"])
    scene_divs: list[str] = []

    for i, b in enumerate(synced["beats"], start=1):
        comp_id = f"scene_{i:03d}"
        sid = b.get("style_id", default_style)
        _write_scene_composition(
            b, sid, comp_id, hf_comp / f"{comp_id}.html", hf_assets, src_build / "images", 1920, 1080
        )
        scene_divs.append(
            f'      <div class="scene-layer" data-composition-id="{comp_id}" '
            f'data-composition-src="compositions/{comp_id}.html" '
            f'data-start="{b["start_sec"]:.3f}" data-duration="{b["duration_sec"]:.3f}" data-track-index="1"></div>'
        )

    _write_captions_composition(synced, hf_comp / "captions.html", 1920, 1080)

    index_html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{html.escape(synced.get("title", "HyperFrames Video"))}</title>
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
  <style>
    html, body {{ margin: 0; padding: 0; width: 1920px; height: 1080px; overflow: hidden; background: #F3F4F7; }}
    #master-root {{ width: 1920px; height: 1080px; position: relative; }}
    .scene-layer, .overlay-layer {{ position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }}
    .overlay-layer {{ z-index: 10; }}
  </style>
</head>
<body>
  <div id="master-root" data-composition-id="master" data-width="1920" data-height="1080" data-start="0" data-duration="{total_dur:.3f}">
    <audio src="assets/audio_mastered.m4a" data-start="0" data-duration="{total_dur:.3f}"></audio>
{chr(10).join(scene_divs)}
    <div id="captions-comp" data-track-kind="captions" class="overlay-layer"
      data-composition-id="captions" data-composition-src="compositions/captions.html"
      data-start="0" data-duration="{total_dur:.3f}" data-track-index="4"></div>
    <script>
      window.__timelines = window.__timelines || {{}};
      window.__timelines["master"] = gsap.timeline({{ paused: true }}).to({{}}, {{ duration: {total_dur:.3f} }});
    </script>
  </div>
</body>
</html>
"""
    (hf_root / "index.html").write_text(index_html, encoding="utf-8")

    print(f"[HyperFrames] Running `hyperframes check` on {hf_root}...")
    subprocess.run([str(HYPERFRAMES_BIN), "check"], cwd=str(hf_root), check=False)

    out_mp4 = hf_out / "hyperframes_16x9.mp4"
    print(f"[HyperFrames] Rendering parallel MP4 -> {out_mp4}...")
    subprocess.run(
        [str(HYPERFRAMES_BIN), "render", "--fps", str(fps), "-o", str(out_mp4)],
        cwd=str(hf_root),
        check=True,
    )
    return out_mp4


def main() -> int:
    parser = argparse.ArgumentParser(description="Build & render a HyperFrames composition from beats.json.")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()
    out = build_hyperframe_project(args.project, fps=args.fps)
    print(f"Done! HyperFrames MP4 -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

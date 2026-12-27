# Free Automated Faceless Tech Video Pipeline

100% free, zero-recording pipeline built on top of this repository's curated assets (`_design_recipes.json`, `B rolls/`, `sound_effects/`, and `vps_folder/cut_shorts.py`).

## Components

| File | Purpose |
|---|---|
| `setup_env.sh` | Creates `.venv` and installs `edge-tts` + `playwright` |
| `audit_beats.py` | Pre-flight quality gate checking scene count, word pacing, consecutive duplicates, and visual mix (`45%` data/diagrams, `25%` photos, `20%` B-roll/3D, `10%` web scroll) |
| `tts_generator.py` | Generates per-beat neural TTS (`edge-tts`) with `WordBoundary` timestamps snapped to exact integer frames (`0.000s` drift) |
| `scene_renderer.py` | Renders `1920×1080` & `1080×1920` scenes: X/Y-axis charts, bespoke SVG diagrams, live terminal typing, odometers, auto-fetched Wikipedia photos (`image_kenburns`), `d10_tactile_3d`, `B rolls/`, `web_scroll`, and `1280×720` thumbnails |
| `caption_renderer.py` | Renders Instagram-style pill captions with active-word `#FFE600` pop via transparent RGBA overlay |
| `audio_master.py` | Synthesizes copyright-free ambient music bed, mixes `sound_effects/*.wav`, and masters to `-14 LUFS` at `48000 Hz` |
| `build_video.py` | End-to-end CLI orchestrator (`final_video_16x9.mp4`, `thumbnail.png`, native `9:16` Shorts) |
| `FACELESS_PROMPT.md` | Prompt to turn any topic/URL into a balanced, scene-numbered `beats.json` |

## Quick Start

```bash
# 1. Audit any beats.json before rendering
faceless_pipeline/.venv/bin/python faceless_pipeline/audit_beats.py \
  --project faceless_pipeline/types_of_ram

# 2. Build 16:9 video + thumbnail + native 9:16 Shorts
faceless_pipeline/.venv/bin/python faceless_pipeline/build_video.py \
  --project faceless_pipeline/types_of_ram \
  --fps 30 \
  --shorts
```

# Implementation Plan: `what_if_3d_pipeline` (Blender `bpy` + `edge-tts` + FFmpeg)

## Goal
Build an automated 3D "What If" storytelling pipeline (`what_if_3d`) modeled after *TOI / Miko / Saidox AI Flow*, using **`edge-tts`** for free local testing (swappable later to Sarvam Bulbul or ElevenLabs), **headless Blender (`bpy` + EEVEE)** for 3D rendering, and **FFmpeg** for audio/SFX muxing.

---

## Step 1: Prerequisites & Environment Check
- **Render Host Requirement:** Blender 4.2+ (not suitable for 1 GB RAM `pve-office` VM; run on Mac or an 8 GB+ RAM / GPU Proxmox VM).
  - macOS install: `brew install --cask blender`
  - Linux VM install: `sudo apt-get install -y blender` (or official Blender tarball).
- **Python Dependencies:** Existing `python/venv` (`edge-tts`, `pillow`, `fastapi`, `bullmq`).

---

## Step 2: Core Pipeline (`python/what_if_3d_pipeline/`)
1. **`__init__.py`** — Package marker.
2. **`WHAT_IF_PROMPT.md`** — Story + shot-list prompt enforcing the 4 viral rules:
   - Address the viewer as `"you"`
   - One simple rule/power
   - Escalate stakes on every beat
   - End on a twist
   - Emits `beats.json` with `narration`, `camera`, `pose`, `expression`, `hero_scale`, `prop_action`, `sfx`.
3. **`assets_builder.py` (Runs inside Blender `bpy`)**:
   - Procedurally generates & saves reusable `hero_base.blend` (stylized 3D character with articulated armature + facial shape keys: `neutral`, `curious`, `surprised`, `scared`, `proud`) and `bedroom_base.blend` (floor, walls, bookshelf, window light, desk).
4. **`scene_builder.py` (Runs inside Blender `bpy`)**:
   - Reads `synced_beats.json` (exact per-beat durations from `edge-tts`).
   - Keyframes hero position, scale (`hero_scale`), armature pose, facial expression, and camera angle (`medium_closeup`, `wide_low_angle`, `over_shoulder`) per beat.
   - **Pass 1 (Visual QA Contact Sheet):** Renders 1 low-res (`640×360`) preview frame per beat into `build/qa_contact_sheet.png` + checks bounding-box bounds (no floor/wall clipping).
   - **Pass 2 (Full EEVEE Render):** Renders `1920×1080` (or `1280×720` for fast tests) PNG sequence via `BLENDER_EEVEE_NEXT` / `BLENDER_EEVEE`.
5. **`build_whatif.py`**:
   - Validates `beats.json`.
   - Calls `faceless_pipeline/tts_generator.py` (`edge-tts`) + `audio_master.py` (voice + SFX + optional music).
   - Invokes `blender --background --python scene_builder.py -- --project <dir> --mode <preview|full>`.
   - Pipes/muxes rendered frames + mastered audio via FFmpeg into `output/what_if_3d_16x9.mp4`.

---

## Step 3: Pluggable Registry & Queue Isolation
1. **`python/pipelines/what_if_3d/manifest.json`**:
   - `"id": "what_if_3d"`, `"supports_1gb_vm": false`, `"queue": "py-render-3d"`.
2. **`python/pipelines/what_if_3d/adapter.py`**:
   - Implements `validate()` and `render()` + `build_youtube_pack(...)`.
3. **Express Queue Routing (`backend/src/config/redis.js` + `videos.service.js`)**:
   - Route pipelines with `supports_1gb_vm === false` (or `queue === "py-render-3d"`) to a dedicated `py-render-3d` BullMQ queue when configured, so heavy Blender jobs never OOM `pve-office`.

---

## Step 4: 10-Second Sample Smoke Test
1. Create a 3-beat (~10s, ~25 words) test `beats.json` (*"What if you grew taller every time you sneezed?"*).
2. Run Pass 1 (`--mode preview`) → inspect `qa_contact_sheet.png` to verify framing & scale contrast.
3. Run Pass 2 (`--mode full --res 1280x720`) → verify `output/what_if_3d_16x9.mp4` plays cleanly with synced `edge-tts` audio and SFX.

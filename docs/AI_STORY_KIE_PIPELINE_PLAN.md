# Implementation Plan: `ai_story` Pipeline (Kie.ai + Motion Compositor)

## Goal
Create a production-grade, AI-illustrated storytelling pipeline (`python/pipelines/ai_story/`) that works on both your Mac and your **1 GB RAM `pve-office` VPS**, using **Kie.ai** for consistent-character artwork and **FFmpeg + Pillow** for camera motion, SFX, voiceover, and burned-in captions.

---

## Architecture (`python/pipelines/ai_story/`)

```text
python/pipelines/ai_story/
├── manifest.json          # {"id": "ai_story", "supports_1gb_vm": true}
├── adapter.py             # validate() + render() -> build_youtube_pack()
├── STORY_PROMPT.md        # Beat & image-prompt schema (scene_prompt, camera_motion, fx)
├── kie_client.py          # Async Kie.ai client (createTask + poll status + download PNG)
└── build_story.py         # TTS -> Anchor Hero Image -> Beat Images -> Motion + Captions -> MP4
```

### Step-by-Step Execution Flow

1. **Config (`python/.env` + `python/app/config.py`)**
   - Add `kie_api_key: str = ""` (`KIE_API_KEY` in `python/.env`).
2. **Beat Generation (`STORY_PROMPT.md`)**
   - Each beat includes:
     - `narration`: 10–18 spoken words.
     - `image_prompt`: Rich scene & expression description (e.g., `"Pixar-style 3D cartoon boy in blue hoodie sneezing in sunlit bedroom, dust particles, expressive eyes, warm lighting"`).
     - `camera_motion`: `"zoom_in"` | `"zoom_out"` | `"pan_left"` | `"pan_right"` | `"shake_zoom"`.
     - `use_hero_ref`: `true` (default for scenes 2..N so the same character stays consistent).
3. **Consistent-Character Image Generation (`kie_client.py`)**
   - **Scene 1 (Anchor):** Calls `POST https://api.kie.ai/api/v1/jobs/createTask` (`model: "flux-kontext-pro"`, `aspect_ratio: "16:9"`), polls for completion, and keeps the hosted `hero_ref_url` + downloads `scene_001.png`.
   - **Scenes 2..N:** Passes `input_image: hero_ref_url` to `flux-kontext-pro` with each beat's `image_prompt` so the **same character, outfit, and art style** appear in every scene (bedroom → street → city → sky).
   - Caches downloaded PNGs in `build/images/` so re-renders don't re-spend Kie.ai credits.
4. **Audio & Frame-Exact Sync (`tts_generator.py` + `audio_master.py`)**
   - Synthesizes `edge-tts` narration (or Sarvam/ElevenLabs later) and mixes SFX + voiceover.
5. **Cinematic Motion Compositor (`build_story.py`)**
   - Applies smooth sub-pixel Ken Burns zoom/pan (`1.0x → 1.14x`) + impact screen shake (`shake_zoom`) + cross-dissolve cuts (`0.25s`) + burned-in word-highlighted captions via Pillow/FFmpeg.

---

## 10-Second Smoke Test Plan (3 Beats)
- **Topic:** *"What If You Grew Taller Every Time You Sneezed?"* (3 beats, ~10s, 3 Kie.ai images).
- **Estimated Time:** ~30–60s for 3 Kie.ai images + ~10s for FFmpeg encode.
- **Output:** `output/ai_story_16x9.mp4` + `output/thumbnail.png` + `build/images/scene_001..003.png`.

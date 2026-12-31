# Technical Feasibility & Architecture Study: 3D "What If" Pipeline (`fbTZ6a1TbUQ`)

**Reference Video:** *Make VIRAL 3D "What If" Videos With Claude (Like TOI & Miko)* (`https://www.youtube.com/watch?v=fbTZ6a1TbUQ`, `967s`, `1280×720 @ 60fps`)

---

## 1. Executive Summary & Feasibility Verdict

**Can we code a new automated pipeline to produce this style of video?**
**Yes — 100% possible.** The entire workflow in `fbTZ6a1TbUQ` is programmatic Python (`bpy` inside headless Blender + FFmpeg + TTS + LLM shot planning), which maps directly onto our existing pluggable `python/pipelines/<id>/` architecture.

**The Critical Constraint (Hardware vs. Engine Choice):**
- **True 3D (Blender `bpy`) will NOT fit on your `pve-office` 1 GB RAM / 1 vCPU VM.** In the reference video itself, rendering just a **15-second** full-quality 3D test clip took **~18 minutes** (~8s/frame on CPU), and Blender requires **4–8+ GB RAM** (plus GPU/multi-core CPU for practical 10–15 min videos).
- **Two Viable Paths:**
  1. **Path A — True 3D (`what_if_3d`) on a Dedicated Render Worker:** Keep Express, Admin Panel, and lightweight pipelines on `pve-office`, and run a second BullMQ worker (`py-render-3d`) on your Mac, an 8 GB+ RAM Proxmox VM, or a cloud GPU node connected to the same Redis/Supabase.
  2. **Path B — 2D Stylized "If Nation" Variant (`what_if_2d`) on `pve-office`:** As noted in the video, *If Nation* achieves millions of views using **2D** instead of 3D. A 2D/2.5D layered SVG/Pillow/Playwright character-and-room engine renders in **1–2 minutes** and runs on low-RAM VMs.

---

## 2. How the Reference Workflow Works (Observed in `fbTZ6a1TbUQ`)

1. **Pre-Built Reusable Hero & Environment (`Once per channel`):**
   - A stylized 3D protagonist (e.g., *Nico*) with articulated limbs (`armature`), bendable joints, and facial shape-keys (`happy`, `surprised`, `scared`, `proud`, `panicked`, `sneezing`).
   - Reusable base environments (bedroom with bookshelf/window, street with lanterns, etc.) saved as `.blend` templates so every episode reuses the same visual identity.
2. **Story & Shot-List Planning:**
   - Premise formula: address the viewer as **"you"**, introduce **one simple rule/power**, **escalate consequences on every beat**, and end on a **funny twist**.
   - Outputs a structured shot list (1 shot per 1–3 seconds in high-retention cuts) with camera framing, character pose/expression, and prop/scale transforms.
3. **Expressive Voiceover + Multi-Language Dubs:**
   - Uses ElevenLabs (`[curious]`, `[whispers]`, `[excited]`, `[panicked]`) or recorded narration.
   - **Growth Lever Highlighted in Video:** Translating title, thumbnail text, and dubbed audio track across 5–10 languages (`EN`, `ES`, `HI`, `AR`, `PT`) using the same consistent hero voice ID.
4. **Two-Pass Render + Automated Visual QA:**
   - **Pass 1 (Fast Preview / Contact Sheet):** Renders 1 low-res frame per shot into a contact sheet + low-res animatic (~3 min) and checks for clipping (`no limbs through walls`, `no floating`, `scale contrast visible`) before committing.
   - **Pass 2 (Full Render + Audio Mux):** Renders full `1920×1080` frames in Blender, then mixes voiceover + hit SFX + music via FFmpeg.

---

## 3. Proposed Technical Architecture (`what_if_3d_pipeline`)

### Folder Layout (Inside `python/`)
```text
python/
├── what_if_3d_pipeline/
│   ├── WHAT_IF_PROMPT.md          # Story + shot-list JSON schema
│   ├── assets/
│   │   ├── heroes/hero_base.blend # Rigged character + facial shape-keys
│   │   └── worlds/                # Reusable .blend environments (bedroom, street, office)
│   ├── blender_runner.py          # Invokes `blender --background --python scene_builder.py`
│   ├── scene_builder.py           # Runs inside Blender `bpy`: places hero, poses, camera, keyframes
│   ├── qa_checks.py               # Bounding-box collision/clipping + contact-sheet generator
│   └── build_whatif.py            # Orchestrator: TTS -> Pass 1 QA -> Pass 2 Render -> FFmpeg mux
└── pipelines/
    └── what_if_3d/
        ├── manifest.json          # {"id": "what_if_3d", "supports_1gb_vm": false, "queue": "py-render-3d"}
        └── adapter.py             # validate() + render() -> build_youtube_pack()
```

### Beat / Shot JSON Contract (`beats.json`)
```json
{
  "title": "What If You Grew Taller Every Time You Sneezed?",
  "hero": "nico_v1",
  "world": "bedroom_day",
  "burn_captions": true,
  "dub_languages": ["en", "hi", "es"],
  "beats": [
    {
      "scene": 1,
      "narration": "Your nose tickles.",
      "emotion_tag": "curious",
      "expression": "tickle",
      "pose": "hand_to_nose",
      "hero_scale": 1.0,
      "camera": "medium_closeup",
      "prop_action": "none",
      "sfx": "sniffle_subtle.wav"
    },
    {
      "scene": 2,
      "narration": "Achoo! Now you are taller than your bookshelf.",
      "emotion_tag": "excited",
      "expression": "surprised",
      "pose": "head_bump_ceiling",
      "hero_scale": 1.85,
      "camera": "wide_low_angle",
      "prop_action": "dust_burst",
      "sfx": "sneeze_boom.wav"
    }
  ]
}
```

### Rendering & Audio Pipeline Stages

1. **Stage 1 — Beat Gate & Validation (`adapter.validate`):**
   - Validates each beat has non-empty `narration`, valid `camera`, `pose`, `expression`, and `hero_scale` bounds.
2. **Stage 2 — Expressive Audio Generation (`tts_generator` / ElevenLabs):**
   - Supports `edge-tts` (free default) or `ELEVENLABS_API_KEY` (expressive voice tags + consistent voice ID across languages).
   - Measures exact duration per beat (`synced_beats.json`) so Blender keyframes match voice timing frame-for-frame.
3. **Stage 3 — Blender `bpy` Headless Scene Assembly (`scene_builder.py`):**
   - Loads `hero_base.blend` + `world.blend`.
   - Applies per-beat keyframed transforms (`location`, `scale`, `armature` pose library, facial `shape_keys`), camera cuts (`medium_closeup`, `wide_low_angle`, `over_shoulder`), and particle/prop effects.
   - Runs **automated bounding-box clipping checks** (ensuring hero bounding box doesn't intersect walls/furniture unintentionally) and outputs a **contact sheet** (`qa_contact_sheet.png`) before full rendering.
4. **Stage 4 — Render Engine (`EEVEE Next` vs `Cycles`):**
   - Use **Blender EEVEE** (`1920×1080`, `24` or `30 fps`, `16–32` samples) instead of Cycles — **10–20× faster** (~0.3–1.2s/frame on GPU, ~2–4s/frame on modern multi-core CPU) while keeping vibrant stylized 3D shading and bloom.
5. **Stage 5 — FFmpeg Mux & Multi-Language Dub Pack:**
   - Combines rendered frames + voiceover + hit SFX + background music (`audio_master.py`).
   - Optionally generates translated `yt_metadata_<lang>.json`, localized `thumbnail_<lang>.png`, and dubbed audio tracks for YouTube's multi-language audio feature.

---

## 4. Infrastructure & Queue Isolation (Protecting `pve-office`)

Because `pve-office` has **1 GB RAM / 1 vCPU**, Blender must **never** be queued onto the same `py-render` worker:
- Add a second BullMQ queue **`py-render-3d`** in `backend/src/config/redis.js` routed whenever `manifest.queue === "py-render-3d"` (or `supports_1gb_vm === false`).
- Run the 3D worker on a machine with **Blender 4.2+**, **8+ GB RAM**, and ideally a **GPU** (your Mac or a dedicated Proxmox VM/cloud worker) pointing to the same Redis & Supabase URLs.

---

## 5. Phased Implementation Plan

| Phase | Deliverable | Scope |
|---|---|---|
| **Phase 1** | Base Hero & World `.blend` Generator | Procedural/rigged Blender `bpy` script generating 1 stylized hero + 1 room + 6 facial shape keys + pose library |
| **Phase 2** | `what_if_3d_pipeline` Core | `WHAT_IF_PROMPT.md`, `scene_builder.py`, EEVEE renderer, contact-sheet QA, and `build_whatif.py` |
| **Phase 3** | Queue & Adapter Integration | `python/pipelines/what_if_3d/` (`manifest.json` + `adapter.py`) + `py-render-3d` queue routing in Express |
| **Phase 4** | ElevenLabs + Multi-Language Dubs | Expressive voice tags + automated EN/HI/ES audio, title, and thumbnail localization in `youtube_pack.py` |

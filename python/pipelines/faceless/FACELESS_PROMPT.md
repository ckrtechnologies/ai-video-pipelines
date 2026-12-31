# Free Faceless YouTube Tech Channel — Universal AI Script & `beats.json` Prompt

Use this prompt with any free AI (`agy`, Gemini, Claude, etc.) to turn **ANY topic or URL** into a high-retention, visually diverse `beats.json` for `faceless_pipeline/build_video.py`.

---

## Mandatory Pacing & Visual-Mix Rules (Enforced by `audit_beats.py`)

1. **Number Every Scene**:
   - Include `"total_scenes": N` at the root and `"scene": 1`, `"scene": 2`, ... on every beat.
2. **Micro-Beat Pacing (`3–5s` per scene)**:
   - Keep each scene's `narration` to **8–14 words max** (1 short punchy sentence or clause).
3. **Balanced Visual Mix (Never 85% `motion_card`s!)**:
   - **~45% Data & Diagrams (`motion_card`)**: Use only for real numbers, charts, terminal commands, or bespoke diagrams (`odometer`, `chart` with X/Y axes, `terminal`, `bars`, `cutaway`, `layers`, `nodes`, or `"diagram": "pyramid" | "dram_cell" | "clock_ddr" | "ram_notch" | "hbm_stack"`).
   - **~25% Real Photos (`image_kenburns`)**: Auto-fetched high-res Wikipedia/Wikimedia photos with Ken Burns motion (`{"type": "image_kenburns", "image_query": "Charlie Munger", "headline": "Charlie Munger"}`). **Never** combine `image_kenburns` with `layers`, `nodes`, or `bars`.
   - **~20% B-Roll & Tactile 3D (`broll` / `tactile_3d`)**: Full-screen clips from `Styles folder used in the video/B rolls/` (match topic domain—never put server racks on a finance line, and **NEVER use the same B-roll clip twice in the same video**) or `d10_tactile_3d` renders only when their baked-in text matches the topic.
   - **~10% Live Website/Docs Scrolls (`web_scroll`)**: Real Playwright scrolls (`{"type": "web_scroll", "url": "https://..."}`).
   - **Never** use the same archetype twice in a row.
4. **Rotate Design Styles Per Chapter**:
   - Override `"style_id"` per scene/chapter across `d01_braun_swiss_orange`, `d02_vercel_blueprint_cobalt`, `d06_cad_cyanotype_light`, `d07_emerald_quant_telemetry`, `d08_swiss_kinetic_limestone`, and `d09_macos_ide_indigo`.
5. **Story-Boundary Shorts (`story_shorts.py`)**:
   - Set `"pause_after_sec": 0.08` on the final scene of each `20–45s` self-contained story/chapter (or provide `"shorts_arcs": [[1, 6], ...]`) so `9:16` Shorts start with a hook and end cleanly on a payoff sentence.
6. **Audio & Anti-Bloat Rules** (`Styles folder used in the video/README_FOR_AI_EDITOR.md`):
   - Set `"music": false` unless you placed a real `.mp3`/`.wav` track in `faceless_pipeline/music/`.
   - **NO** top pill badges, **NO** HUD bars, **NO** `"//"` separators.

---

## JSON Schema

```json
{
  "title": "Any Topic Title",
  "total_scenes": 4,
  "style_id": "d01_braun_swiss_orange",
  "voice": "en-US-AndrewNeural",
  "voice_rate": "+8%",
  "music": false,
  "music_db": -26.0,
  "burn_captions": true,
  "thumbnail_metric": "23x Faster",
  "thumbnail_text": "Short 3-Word Hook",
  "beats": [
    {
      "scene": 1,
      "type": "motion_card",
      "style_id": "d01_braun_swiss_orange",
      "narration": "Short 10-word hook sentence with a concrete number.",
      "headline": "Boot Latency",
      "sublabel": "Cold Start Measurement",
      "odometer": { "target": 400, "suffix": "ms", "decimals": 0, "label": "400ms" },
      "sfx": "c04_data_ticks__01_precision_odometer_roll.wav",
      "pause_after_sec": 0.05
    },
    {
      "scene": 2,
      "type": "image_kenburns",
      "style_id": "d06_cad_cyanotype_light",
      "narration": "Real hardware looks nothing like a virtual machine.",
      "image_query": "DDR5 SDRAM",
      "headline": "DDR5 Module",
      "pause_after_sec": 0.05
    },
    {
      "scene": 3,
      "type": "broll",
      "narration": "Inside data centers, thousands of these run side by side.",
      "broll_query": "datacenter_server_racks",
      "pause_after_sec": 0.05
    },
    {
      "scene": 4,
      "type": "web_scroll",
      "url": "https://en.wikipedia.org/wiki/DDR5_SDRAM",
      "narration": "You can verify the exact specification in the public docs.",
      "pause_after_sec": 0.08
    }
  ]
}
```

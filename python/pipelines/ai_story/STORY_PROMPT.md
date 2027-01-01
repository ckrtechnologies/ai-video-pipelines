# AI Story Animation Pipeline (`ai_story`) — `beats.json` Contract

Generate emotional, story-driven videos using **Flux Kontext** keyframes + **Wan 3.0** Image-to-Video animation.

## JSON Schema
```json
{
  "title": "What If Every Scroll Cost You One Hour With Your Parents?",
  "aspect_ratio": "16:9",
  "voice": "en-US-AndrewNeural",
  "video_model": "wan/3-0-video",
  "image_model": "flux1-kontext",
  "burn_captions": true,
  "beats": [
    {
      "scene": 1,
      "narration": "Every time you unlock your phone at dinner, an hour with them quietly disappears.",
      "image_prompt": "Warm cinematic film still of a young Indian man at a cozy wooden dining table looking down at his glowing smartphone, while his aging mother and father sit across from him waiting quietly over warm home-cooked food, soft golden lamp light, shallow depth of field, emotional atmosphere",
      "motion_prompt": "Slow cinematic push-in toward the young man scrolling on his phone while his parents gently glance at him with quiet longing, subtle warm candlelight flicker",
      "mode": "video",
      "pause_after_sec": 0.15
    }
  ]
}
```

## Rules
- Keep each beat narration around **10–16 words** (~4–5 seconds) so it matches a 5-second AI video clip cleanly without awkward looping.
- `mode`:
  - `"video"` — Flux Kontext keyframe → Wan 3.0 Image-to-Video (hero character & emotional climax shots)
  - `"image"` — Flux Kontext keyframe with Ken Burns motion (custom UI/counters/details)
  - `"stock"` — Free Pexels/Pixabay HD video clip via `stock_query` (atmospheric/environment B-roll, `$0.00`), with optional `"tone": "warm" | "cool"` color grade and automatic fallback to `"image"` if no stock key is set.
- `edit_from_prev`: optional `true` to pass the previous beat's generated image URL to Flux Kontext for character/room continuity.

# 2D "What If" Storytelling (`what_if_2d`) — Beat & Shot-List Prompt

Generate a high-retention, visually varied 2D comic "What If" story (`beats.json`) in the style of *If Nation*.

## Rules for Maximum Visual Variety (Never Monotonous!)
1. **Rotate `scene_bg`** as the story escalates: `"bedroom"`, `"street"`, `"city_skyline"`, `"stratosphere"`, `"comic_burst"`.
2. **Rotate `camera`** every 1–2 beats: `"closeup_face"`, `"wide_action"`, `"low_angle"`, `"over_shoulder"`.
3. **Add `fx` & `comic_text`** on punchline/action beats (`"ACHOO!"`, `"SNAP!"`, `"WHOOSH!"`, `"WAIT WHAT?!"`).
4. **Add `prop`** for visual gags: `"bookshelf"`, `"dust_motes"`, `"neighbor"`, `"traffic"`, `"helicopter"`, `"airplane"`, `"parachute_pill"`, `"phone"`.

## Schema (JSON ONLY)
```json
{
  "title": "What If You Grew Taller Every Time You Sneezed?",
  "voice": "en-US-AndrewNeural",
  "burn_captions": true,
  "music": false,
  "beats": [
    {
      "scene": 1,
      "narration": "You wake up on an ordinary Tuesday with a strange tickle inside your nose.",
      "scene_bg": "bedroom",
      "camera": "closeup_face",
      "pose": "sneeze_prep",
      "expression": "curious",
      "hero_scale": 1.0,
      "prop": "dust_motes",
      "fx": "speed_lines",
      "comic_text": "TICKLE...",
      "pause_after_sec": 0.05
    }
  ]
}
```

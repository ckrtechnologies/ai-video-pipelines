# 3D "What If" Storytelling (`what_if_3d_pipeline`) — Beat & Shot-List Prompt

Generate a high-retention 3D "What If" story (`beats.json`) in the style of *TOI / Miko*.

## Storytelling Rules
1. Address the viewer as **"you"**.
2. Introduce **one simple rule/power**.
3. **Escalate** the consequences on every beat.
4. End on a **twist**.

## Output Schema (JSON ONLY)
```json
{
  "title": "What If You Grew Taller Every Time You Sneezed?",
  "world": "bedroom_day",
  "burn_captions": true,
  "music": false,
  "beats": [
    {
      "scene": 1,
      "narration": "Your nose tickles and you let out one tiny sneeze.",
      "pose": "sneeze_prep",
      "expression": "curious",
      "hero_scale": 1.0,
      "camera": "medium_closeup",
      "prop_action": "dust_puff",
      "pause_after_sec": 0.05
    },
    {
      "scene": 2,
      "narration": "Achoo! Suddenly your head is taller than the bookshelf.",
      "pose": "arms_wide",
      "expression": "surprised",
      "hero_scale": 1.55,
      "camera": "wide_low_angle",
      "prop_action": "sneeze_cloud",
      "pause_after_sec": 0.06
    },
    {
      "scene": 3,
      "narration": "One more sneeze and your entire bedroom fits like a shoebox.",
      "pose": "crouched_ceiling",
      "expression": "panicked",
      "hero_scale": 2.25,
      "camera": "wide_room",
      "prop_action": "sneeze_cloud",
      "pause_after_sec": 0.08
    }
  ]
}
```

## Valid Options
- `pose`: `"idle"`, `"sneeze_prep"`, `"arms_wide"`, `"crouched_ceiling"`, `"celebrating"`
- `expression`: `"neutral"`, `"curious"`, `"surprised"`, `"panicked"`, `"proud"`
- `camera`: `"medium_closeup"`, `"wide_low_angle"`, `"wide_room"`, `"over_shoulder"`
- `prop_action`: `"none"`, `"dust_puff"`, `"sneeze_cloud"`
- `hero_scale`: float between `0.3` and `3.5`

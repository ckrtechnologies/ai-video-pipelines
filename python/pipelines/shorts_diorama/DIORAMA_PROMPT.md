# Shorts Diorama (`shorts_diorama_pipeline`) — Beat Prompt (9:16 Vertical)

Generate a high-retention, faceless **9:16 YouTube Short** (`45s–90s`, ~110–220 words total) in dark tactile motion-graphics style (like `cCuWtTCnpsc` without the talking head).

## Output Schema (JSON ONLY)
```json
{
  "title": "Short Catchy Title #Shorts",
  "burn_captions": true,
  "music": false,
  "beats": [
    {
      "scene": 1,
      "visual_mode": "photo_card",
      "scene_bg": "shelf",
      "headline": "25K Desktop PC?",
      "callout_label": "TOO CHEAP?",
      "stamp": "CHECK FIRST",
      "tally_label": "Shop Price",
      "tally_value": "₹25,000",
      "image_query": "desktop pc gaming tower dark",
      "narration": "A brand new desktop PC for twenty-five thousand rupees sounds like a steal.",
      "pause_after_sec": 0.05
    },
    {
      "scene": 2,
      "visual_mode": "tally",
      "scene_bg": "desk",
      "headline": "Count The Parts",
      "items": [
        {"label": "CPU + Board", "value": "₹14,500"},
        {"label": "16 GB RAM", "value": "₹4,200"},
        {"label": "500 GB SSD", "value": "₹3,800"},
        {"label": "Real PSU + Case", "value": "₹7,500"}
      ],
      "tally_label": "Real Parts Total",
      "tally_value": "₹30,000+",
      "narration": "Add up a real processor, motherboard, sixteen gigs of RAM, SSD, and power supply.",
      "pause_after_sec": 0.06
    },
    {
      "scene": 3,
      "visual_mode": "callout",
      "scene_bg": "dark_grid",
      "headline": "Hidden Cost Cuts",
      "callout_label": "NO-NAME PSU",
      "stamp": "DANGER",
      "image_query": "computer power supply unit",
      "narration": "To hit that price, shops quietly swap in cheap unbranded power supplies.",
      "pause_after_sec": 0.05
    },
    {
      "scene": 4,
      "visual_mode": "checklist",
      "scene_bg": "desk",
      "headline": "Shop Check Guide",
      "items": [
        {"label": "Check PSU Brand", "status": "ok"},
        {"label": "Verify SSD In CrystalDisk", "status": "ok"},
        {"label": "Avoid Sealed 'New' Stickers", "status": "warn"}
      ],
      "tally_label": "3-Step Audit",
      "tally_value": "SAVES ₹10K+",
      "narration": "Always check the power supply label and test the SSD health before you pay.",
      "pause_after_sec": 0.08
    }
  ]
}
```

## Rules
1. **18–35 beats** total; each beat has **8–16 words** in `narration` for fast 2–3.5s visual cuts.
2. Rotate `visual_mode` across: `"photo_card"`, `"tally"`, `"callout"`, `"checklist"`, `"comparison"`.
3. Rotate `scene_bg` across: `"shelf"`, `"desk"`, `"dark_grid"`.
4. Use `"stamp"` sparingly for punch (`"SCAM?"`, `"FAKE"`, `"VERIFIED"`, `"DANGER"`).
5. For `"comparison"`, include `"left": {"title": "...", "value": "...", "bad": true}` and `"right": {"title": "...", "value": "...", "bad": false}`.
6. Return **valid JSON only** — no markdown commentary.

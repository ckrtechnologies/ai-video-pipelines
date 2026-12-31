# Cartoon Stick-Figure Explainer (`cartoon_stick_pipeline`) — Beat Prompt

Generate `beats.json` for expressive stick-figure / whiteboard sketch explainers (like *Casually Explained* / *Finance Sketched*).

## Rules
- Each beat: 10–16 spoken words, crisp `headline`, optional `metric` (e.g. `"$1.1M"` or `"24% APR"`), `bubble` (short 3–6 word speech bubble), `pose`, and `prop`.
- **Supported `pose`:** `presenting` | `thinking` | `stressed` | `celebrating` | `walking` | `pointing`
- **Supported `prop`:** `money_bag` | `chart_up` | `chart_down` | `credit_card` | `bank` | `lightbulb` | `board`

## Schema
```json
{
  "title": "Why Your First $100K Changes Everything",
  "voice": "en-US-AndrewNeural",
  "voice_rate": "+8%",
  "music": false,
  "burn_captions": true,
  "beats": [
    {
      "scene": 1,
      "narration": "Saving your first hundred thousand dollars feels painfully slow at the start.",
      "headline": "The First $100K",
      "sublabel": "Why Year 1-5 Feels Broken",
      "metric": "$100,000",
      "pose": "stressed",
      "prop": "chart_up",
      "bubble": "Why is it moving so slow?!"
    }
  ]
}
```

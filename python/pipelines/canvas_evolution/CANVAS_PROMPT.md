# Hybrid Canvas Evolution Pipeline (`canvas_evolution_pipeline`) — Script & Beat Prompt

Use this prompt to generate `beats.json` for **high-retention 10–15 minute explainers** that combine a **persistent Home Canvas** with **B-roll, motion graphics, charts, terminals, tactile 3D, and web docs**.

## Core Pacing Rules (Enforced by `state_engine.py`)
1. **Never Stare at the Home Canvas Too Long:**
   * **Max 2–3 consecutive `canvas` beats** before cutting to `broll`, `motion_card`, `tactile_3d`, `image_kenburns`, `web_scroll`, or `fullscreen`.
   * Only show `canvas` when the architecture actually changes (`add_nodes`, `add_edges`, `update_nodes`, packet flows, or camera zoom).
2. **Target Visual Mix (10–15 min = ~75–95 beats, ~1,550–1,900 words):**
   * **~30% `canvas`** (persistent evolving Home Canvas)
   * **~30% `motion_card` / `fullscreen`** (bars, X/Y charts, terminals, odometers, cutaways, checklists)
   * **~20% `broll` / `tactile_3d`** (real datacenter racks, fiber cables, coding desks — **NEVER use the same B-roll clip twice in the same video**)
   * **~20% `image_kenburns` / `web_scroll`** (hardware photos, live Wikipedia/RFC/spec scrolling)
3. **Break -> Fix Arc:** Show the failure/bottleneck (`status: "failed"`, `fail_at: 0.78`) before adding the fix.
4. **12–26 Words Per Beat** (`en-US-AndrewNeural`, `+6%` rate). Keep canvas nodes `>= 240px` apart horizontally and `>= 180px` vertically.

---

## Supported Beat Types

### 1. `canvas` (default — Home Canvas Delta)
```json
{
  "narration": "Instead, connect both switches with one 802.1Q Trunk link.",
  "add_edges": [{"id": "sw1->sw2", "from": "sw1", "to": "sw2", "label": "802.1Q Trunk", "style": "dashed"}],
  "packets": [{"edge": "sw1->sw2", "label": "TAG 10/20", "rate": 1.6, "count": 3, "color": "#2563EB"}],
  "camera": {"cx": 1140, "cy": 680, "zoom": 1.05},
  "telemetry": {"Trunk Cables": "1", "Carried VLANs": "ALL", "Standard": "802.1Q"},
  "callout": {"title": "IEEE 802.1Q Trunking", "subtitle": "Multiplexes dozens of VLANs over one cable", "tone": "success"}
}
```
* Node `kind` values: `client` | `lb` | `server` | `db` | `cache` | `queue` | `cdn` | `service` | `wallet` | `bank` | `chart`
* `status` values: `healthy` | `success` | `stressed` | `failed` | `disabled`

### 2. `broll` (Real Stock Video)
```json
{"type": "broll", "broll_query": "server rack ethernet network cables blinking leds", "narration": "In real data centers, one fiber trunk carries hundreds of virtual networks."}
```

### 3. `motion_card` (Full HTML/GSAP Motion Graphics — Terminal, Bars, Chart, Odometer, Cutaway, Layers)
```json
{"type": "motion_card", "narration": "Here are the exact four CLI commands.", "headline": "Switch CLI Config", "terminal": ["vlan 10", "  name CORP", "int Gi0/1", "  switchport access vlan 10"]}
```

### 4. `tactile_3d` / `image_kenburns` / `web_scroll`
```json
{"type": "web_scroll", "url": "https://en.wikipedia.org/wiki/IEEE_802.1Q", "narration": "The IEEE 802.1Q standard defines the four-byte VLAN tag."}
```

### 5. `fullscreen` (Pure-Python Cutaways: `big_bars`, `big_curve`, `big_odometer`, `big_cutaway`, `big_checklist`)
Preserves the Home Canvas state in memory and cuts back cleanly on the next `canvas` beat.

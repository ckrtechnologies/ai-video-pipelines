#!/usr/bin/env python3
"""
Style-Matched Scene, Diagram, Tactile-3D, Web-Scroll, B-Roll & Thumbnail Renderer.
Directly models the split-screen diagrams and anti-bloat minimalism from
Styles folder used in the video/ (_design_recipes.json + 16x9_widescreen/ + 9x16_vertical/).
"""

from __future__ import annotations

import base64
import html
import json
import re
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from progress import ProgressTracker

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
STYLES_DIR = REPO_ROOT / "Styles folder used in the video"
RECIPES_PATH = STYLES_DIR / "_design_recipes.json"
BROLL_DIR = STYLES_DIR / "B rolls"


def load_recipe(style_id: str) -> dict[str, Any]:
    data = json.loads(RECIPES_PATH.read_text(encoding="utf-8"))
    directions = data.get("directions", {})
    if style_id not in directions:
        style_id = "d06_cad_cyanotype_light"
    return directions[style_id]


def _launch_browser(p):
    chrome_app = Path("/Applications/Google Chrome.app")
    if chrome_app.exists():
        return p.chromium.launch(channel="chrome", headless=True)
    return p.chromium.launch(headless=True)


def _grid_css(style_id: str, palette: dict[str, str]) -> str:
    if style_id == "d01_braun_swiss_orange":
        maj = palette.get("grid_major", "rgba(17,21,28,0.065)")
        mnr = palette.get("grid_minor", "rgba(17,21,28,0.025)")
        return (
            f"background-color: {palette.get('canvas_bg', '#F3F4F7')};"
            f"background-image: linear-gradient(to right, {maj} 1px, transparent 1px), "
            f"linear-gradient(to bottom, {maj} 1px, transparent 1px), "
            f"linear-gradient(to right, {mnr} 1px, transparent 1px), "
            f"linear-gradient(to bottom, {mnr} 1px, transparent 1px);"
            "background-size: 96px 96px, 96px 96px, 24px 24px, 24px 24px;"
        )
    if style_id in ("d05_neo_brutalist_zine", "d09_macos_ide_indigo"):
        dot = palette.get("dot_matrix", "#BDBDB2")
        size = "32px" if style_id == "d09_macos_ide_indigo" else "36px"
        return (
            f"background-color: {palette.get('canvas_bg', '#F7F7F2')};"
            f"background-image: radial-gradient({dot} 1.5px, transparent 1.5px);"
            f"background-size: {size} {size};"
        )
    line = palette.get("grid_line") or palette.get("grid_major") or "rgba(2,132,199,0.11)"
    bg = palette.get("canvas_bg", "#F3F8FC")
    if bg.startswith("radial-gradient"):
        return f"background: {bg};"
    return (
        f"background-color: {bg};"
        f"background-image: linear-gradient(to right, {line} 1px, transparent 1px), "
        f"linear-gradient(to bottom, {line} 1px, transparent 1px);"
        "background-size: 72px 72px, 72px 72px;"
    )


def _find_tactile_image(query: str, is_vert: bool) -> Path | None:
    folder = STYLES_DIR / ("9x16_vertical" if is_vert else "16x9_widescreen")
    files = sorted(folder.glob("d10_tactile_3d__*"))
    if not files:
        return None
    q = query.lower().strip()
    for f in files:
        if q in f.name.lower():
            return f
    return files[0]


def _fetch_wiki_image(query: str, cache_dir: Path) -> Path | None:
    """Fetches a high-res photo from Wikipedia PageImages API and caches it locally."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower()).strip("_") or "img"
    for ext in (".jpg", ".png", ".jpeg", ".webp"):
        cached = cache_dir / f"{slug}{ext}"
        if cached.exists() and cached.stat().st_size > 5000:
            return cached

    headers = {"User-Agent": "FacelessTechPipeline/1.0 (https://github.com)"}
    try:
        search_url = (
            "https://en.wikipedia.org/w/api.php?action=query&list=search"
            f"&srsearch={urllib.parse.quote(query)}&srlimit=1&format=json"
        )
        req = urllib.request.Request(search_url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            sdata = json.loads(resp.read().decode("utf-8"))
        hits = sdata.get("query", {}).get("search", [])
        if not hits:
            return None
        title = hits[0]["title"]

        img_url = (
            "https://en.wikipedia.org/w/api.php?action=query&prop=pageimages"
            f"&titles={urllib.parse.quote(title)}&pithumbsize=1600&format=json"
        )
        req2 = urllib.request.Request(img_url, headers=headers)
        with urllib.request.urlopen(req2, timeout=10) as resp2:
            pdata = json.loads(resp2.read().decode("utf-8"))
        pages = pdata.get("query", {}).get("pages", {})
        thumb_src = None
        for p in pages.values():
            thumb_src = p.get("thumbnail", {}).get("source")
            if thumb_src:
                break
        if not thumb_src:
            return None

        ext = ".png" if thumb_src.lower().endswith(".png") else ".jpg"
        out_path = cache_dir / f"{slug}{ext}"
        req3 = urllib.request.Request(thumb_src, headers=headers)
        with urllib.request.urlopen(req3, timeout=15) as resp3:
            out_path.write_bytes(resp3.read())
        return out_path if out_path.stat().st_size > 5000 else None
    except Exception:
        return None


def _build_diagram_svg(diagram_name: str, accent: str, text_primary: str) -> str:
    if diagram_name == "pyramid":
        return f"""
        <svg viewBox="0 0 520 340" class="diag-svg">
          <polygon points="260,20 170,120 350,120" fill="{accent}" class="pyr-tier" data-tier="0" />
          <text x="260" y="96" text-anchor="middle" fill="#FFFFFF" font-size="17" font-weight="800" font-family="Inter,sans-serif">SRAM Cache</text>
          <polygon points="160,132 360,132 418,228 102,228" fill="#1E293B" class="pyr-tier" data-tier="1" />
          <text x="260" y="190" text-anchor="middle" fill="#FFFFFF" font-size="21" font-weight="800" font-family="Inter,sans-serif">DRAM (Main RAM)</text>
          <polygon points="92,240 428,240 484,324 36,324" fill="#CBD5E1" class="pyr-tier" data-tier="2" />
          <text x="260" y="292" text-anchor="middle" fill="{text_primary}" font-size="21" font-weight="800" font-family="Inter,sans-serif">NVMe SSD (Storage)</text>
        </svg>"""
    if diagram_name == "clock_ddr":
        return f"""
        <svg viewBox="0 0 560 280" class="diag-svg">
          <text x="16" y="40" fill="{text_primary}" font-size="18" font-weight="700" font-family="IBM Plex Mono,monospace">SDRAM (1x Rising Edge)</text>
          <path d="M 20 110 L 80 110 L 80 60 L 160 60 L 160 110 L 240 110 L 240 60 L 320 60 L 320 110 L 400 110 L 400 60 L 480 60 L 480 110" fill="none" stroke="#64748B" stroke-width="4" />
          <circle cx="80" cy="60" r="8" fill="{text_primary}" /><circle cx="240" cy="60" r="8" fill="{text_primary}" /><circle cx="400" cy="60" r="8" fill="{text_primary}" />
          <text x="16" y="170" fill="{accent}" font-size="18" font-weight="700" font-family="IBM Plex Mono,monospace">DDR (2x Both Edges)</text>
          <path d="M 20 245 L 80 245 L 80 195 L 160 195 L 160 245 L 240 245 L 240 195 L 320 195 L 320 245 L 400 245 L 400 195 L 480 195 L 480 245" fill="none" stroke="{accent}" stroke-width="4.5" class="chart-path" />
          <circle cx="80" cy="195" r="8" fill="{accent}" /><circle cx="160" cy="245" r="8" fill="{accent}" />
          <circle cx="240" cy="195" r="8" fill="{accent}" /><circle cx="320" cy="245" r="8" fill="{accent}" />
          <circle cx="400" cy="195" r="8" fill="{accent}" /><circle cx="480" cy="245" r="8" fill="{accent}" />
        </svg>"""
    if diagram_name == "dram_cell":
        return f"""
        <svg viewBox="0 0 520 300" class="diag-svg">
          <line x1="60" y1="90" x2="260" y2="90" stroke="{text_primary}" stroke-width="5" />
          <text x="60" y="72" fill="{text_primary}" font-size="18" font-weight="700" font-family="IBM Plex Mono,monospace">BIT LINE</text>
          <line x1="260" y1="30" x2="260" y2="90" stroke="{accent}" stroke-width="5" />
          <text x="276" y="48" fill="{accent}" font-size="18" font-weight="700" font-family="IBM Plex Mono,monospace">WORD LINE</text>
          <rect x="230" y="74" width="60" height="32" rx="8" fill="{accent}" />
          <text x="260" y="96" text-anchor="middle" fill="#FFF" font-size="16" font-weight="800">FET</text>
          <line x1="260" y1="106" x2="260" y2="164" stroke="{text_primary}" stroke-width="5" />
          <rect x="200" y="164" width="120" height="92" rx="14" fill="rgba(17,21,28,0.06)" stroke="{text_primary}" stroke-width="3" />
          <rect id="capCharge" x="208" y="172" width="104" height="76" rx="8" fill="{accent}" />
          <text x="260" y="284" text-anchor="middle" fill="{text_primary}" font-size="18" font-weight="700" font-family="IBM Plex Mono,monospace">LEAKY CAPACITOR (64ms)</text>
        </svg>"""
    if diagram_name == "ram_notch":
        return f"""
        <svg viewBox="0 0 560 280" class="diag-svg">
          <text x="24" y="44" fill="{text_primary}" font-size="18" font-weight="700" font-family="IBM Plex Mono,monospace">DDR4 (288-Pin)</text>
          <path d="M 24 64 H 520 V 118 H 310 V 104 H 294 V 118 H 24 Z" fill="#1E293B" />
          <rect x="294" y="102" width="16" height="22" fill="{accent}" />
          <text x="24" y="174" fill="{accent}" font-size="18" font-weight="700" font-family="IBM Plex Mono,monospace">DDR5 (Shifted Key Notch)</text>
          <path d="M 24 194 H 520 V 248 H 274 V 234 H 258 V 248 H 24 Z" fill="#0F172A" />
          <rect x="258" y="232" width="16" height="22" fill="{accent}" />
        </svg>"""
    if diagram_name == "hbm_stack":
        return f"""
        <svg viewBox="0 0 520 320" class="diag-svg">
          <rect x="90" y="250" width="340" height="40" rx="8" fill="#0F172A" />
          <text x="260" y="276" text-anchor="middle" fill="#FFF" font-size="17" font-weight="700" font-family="IBM Plex Mono,monospace">2,048-BIT BASE INTERPOSER</text>
          <rect x="130" y="206" width="260" height="32" rx="6" fill="#334155" class="pyr-tier" />
          <rect x="130" y="166" width="260" height="32" rx="6" fill="#475569" class="pyr-tier" />
          <rect x="130" y="126" width="260" height="32" rx="6" fill="#64748B" class="pyr-tier" />
          <rect x="130" y="86" width="260" height="32" rx="6" fill="{accent}" class="pyr-tier" />
          <text x="260" y="108" text-anchor="middle" fill="#FFF" font-size="16" font-weight="800">UP TO 16x DRAM DIES</text>
        </svg>"""
    return ""


def _build_motion_html(
    beat: dict[str, Any],
    style_id: str,
    recipe: dict[str, Any],
    width: int = 1920,
    height: int = 1080,
    image_path: Path | None = None,
) -> str:
    is_vert = height > width
    palette = recipe.get("palette", {})
    text_primary = palette.get("text_primary", "#0C2338")
    text_secondary = palette.get("text_secondary", "#64748B")
    accent = palette.get("accent_primary") or palette.get("accent_yellow") or "#0284C7"
    accent_sec = palette.get("accent_secondary") or "#059669"
    card_bg = palette.get("card_surface") or palette.get("surface_contrast") or "#FFFFFF"
    if "backdrop-filter" in card_bg:
        card_bg = "rgba(255, 255, 255, 0.88)"
    shadow = recipe.get("card_shadow_css", "0 24px 60px rgba(12, 35, 56, 0.08)")
    border = "3.5px solid #111111" if style_id == "d05_neo_brutalist_zine" else "1.5px solid rgba(12,35,56,0.08)"
    if style_id == "d05_neo_brutalist_zine":
        shadow = "10px 10px 0px #111111"

    scene_type = beat.get("type", "motion_card")
    headline = html.escape(beat.get("headline", ""))
    metric = html.escape(beat.get("metric", ""))
    sublabel = html.escape(beat.get("sublabel", ""))
    code_lines = beat.get("code", [])
    bars = beat.get("bars", [])
    nodes = beat.get("nodes", [])
    layers = beat.get("layers", [])
    cutaway = beat.get("cutaway", {})
    raw_chart = beat.get("chart", [])
    if isinstance(raw_chart, dict) and isinstance(raw_chart.get("x"), list) and isinstance(raw_chart.get("y"), list):
        chart_points = [{"x": xv, "y": yv} for xv, yv in zip(raw_chart["x"], raw_chart["y"])]
    elif isinstance(raw_chart, dict) and isinstance(raw_chart.get("points"), list):
        chart_points = [pt for pt in raw_chart["points"] if isinstance(pt, dict)]
    elif isinstance(raw_chart, list):
        chart_points = [pt for pt in raw_chart if isinstance(pt, dict)]
    else:
        chart_points = []
    odometer = beat.get("odometer", {})
    terminal_lines = beat.get("terminal", [])
    diagram_name = beat.get("diagram", "")
    duration = float(beat.get("duration_sec", 4.0))
    # Compute per-beat relative word timestamps for word-synced graphics selection
    beat_start = float(beat.get("start_sec", 0.0))
    rel_words = [
        {
            "w": re.sub(r"[^a-z0-9]", "", w["word"].lower()),
            "t0": round(max(0.0, float(w["start_sec"]) - beat_start), 3),
            "t1": round(max(0.0, float(w["end_sec"]) - beat_start), 3),
        }
        for w in beat.get("words", [])
    ]
    words_json = json.dumps(rel_words)

    grid_style = _grid_css(style_id, palette)

    # Background image for tactile_3d or image_kenburns
    bg_img_html = ""
    if scene_type == "image_kenburns" and image_path and image_path.exists():
        b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
        bg_img_html = (
            f'<div class="tactile-bg"><img src="data:{mime};base64,{b64}" />'
            f'<div class="photo-scrim"></div></div>'
        )
    elif scene_type == "tactile_3d":
        img_path = _find_tactile_image(beat.get("tactile_query", ""), is_vert)
        if img_path and img_path.exists():
            b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
            mime = "image/jpeg" if img_path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
            bg_img_html = f'<div class="tactile-bg"><img src="data:{mime};base64,{b64}" /></div>'
            # d10_tactile_3d images already contain baked-in focal typography; omit overlapping text
            headline = ""
            metric = ""
            sublabel = ""

    # Determine if this is a split-screen graphical layout (matching d06__02 / d02__02 / d01__02)
    has_right_diagram = bool(cutaway or nodes or layers or bars or chart_points or odometer or diagram_name)
    is_split = has_right_diagram and not is_vert

    left_title = metric or headline
    if odometer and not metric:
        left_title = f'<span id="odo-val">0</span>{html.escape(str(odometer.get("suffix", "")))}'
    left_sub = sublabel or (headline if (metric or odometer) else "")
    left_html = (
        f'<div class="left-col">'
        f'  <div class="hero-left">{left_title}</div>'
        f'  {"<div class=sublabel>" + left_sub + "</div>" if left_sub else ""}'
        f'</div>'
    )

    right_html = ""
    if diagram_name:
        right_html = f'<div class="card diag-card">{_build_diagram_svg(diagram_name, accent, text_primary)}</div>'
    elif odometer:
        target_num = float(odometer.get("target", 100))
        decimals = int(odometer.get("decimals", 0))
        unit_lbl = html.escape(str(odometer.get("label", "MEASURED")))
        right_html = (
            f'<div class="card odo-card" data-target="{target_num}" data-decimals="{decimals}">'
            f'  <div class="odo-scale">'
            f'    <div class="odo-track"></div>'
            f'    <div class="odo-needle"></div>'
            f'  </div>'
            f'  <div class="odo-ticks"><span>0</span><span>50%</span><span>{unit_lbl}</span></div>'
            f'</div>'
        )
    elif chart_points:
        # Full SVG Line Chart with Y-axis, X-axis, horizontal gridlines, and point value callouts
        vals = [float(pt.get("y", 0)) for pt in chart_points]
        min_v = 0.0
        max_v = max(vals) * 1.15 if max(vals) > 0 else 1.0
        w_svg, h_svg = 620, 320
        pad_l, pad_r, pad_t, pad_b = 76, 36, 36, 48
        plot_w = w_svg - pad_l - pad_r
        plot_h = h_svg - pad_t - pad_b

        grid_lines = []
        for step_i in range(5):
            frac = step_i / 4.0
            gy = round(pad_t + plot_h * (1.0 - frac), 1)
            tick_val = max_v * frac
            tick_txt = f"{tick_val:.1f}" if max_v < 10 else f"{int(round(tick_val)):,}"
            grid_lines.append(
                f'<line x1="{pad_l}" y1="{gy}" x2="{w_svg - pad_r}" y2="{gy}" stroke="rgba(12,35,56,0.10)" stroke-dasharray="4 4" />'
                f'<text x="{pad_l - 12}" y="{gy + 5}" text-anchor="end" fill="{text_secondary}" font-size="14" font-weight="600" font-family="IBM Plex Mono,monospace">{tick_txt}</text>'
            )

        pts_coords = []
        inner_l = pad_l + 32
        inner_w = max(10, plot_w - 48)
        for idx, pt in enumerate(chart_points):
            x = inner_l + (idx / max(1, len(chart_points) - 1)) * inner_w
            y = pad_t + plot_h - ((float(pt.get("y", 0)) - min_v) / max_v) * plot_h
            val_disp = pt.get("y")
            val_str = f"{val_disp:,}" if isinstance(val_disp, int) else str(val_disp)
            pts_coords.append((round(x, 1), round(y, 1), html.escape(str(pt.get("x", ""))), html.escape(val_str)))

        path_d = " ".join(f"{'M' if i == 0 else 'L'} {x} {y}" for i, (x, y, _, _) in enumerate(pts_coords))
        x_ticks = "".join(
            f'<text x="{x}" y="{h_svg - 14}" text-anchor="middle" fill="{text_secondary}" font-size="15" font-weight="700" font-family="IBM Plex Mono,monospace">{lbl}</text>'
            for x, _, lbl, _ in pts_coords
        )
        dots_and_vals = "".join(
            f'<circle cx="{x}" cy="{y}" r="7" fill="{accent}" class="chart-dot" />'
            f'<text x="{x}" y="{y - 16}" text-anchor="middle" fill="{text_primary}" font-size="15" font-weight="800" font-family="JetBrains Mono,monospace" class="chart-val" style="paint-order:stroke;stroke:#FFFFFF;stroke-width:5px;stroke-linejoin:round;">{v}</text>'
            for x, y, _, v in pts_coords
        )
        axes_svg = (
            f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{h_svg - pad_b}" stroke="{text_primary}" stroke-width="2" opacity="0.35" />'
            f'<line x1="{pad_l}" y1="{h_svg - pad_b}" x2="{w_svg - pad_r}" y2="{h_svg - pad_b}" stroke="{text_primary}" stroke-width="2" opacity="0.35" />'
        )
        right_html = (
            f'<div class="card chart-card">'
            f'  <svg viewBox="0 0 {w_svg} {h_svg}" class="chart-svg">'
            f'    {"".join(grid_lines)}{axes_svg}'
            f'    <path d="{path_d}" fill="none" stroke="{accent}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" class="chart-path" />'
            f'    {dots_and_vals}{x_ticks}'
            f'  </svg>'
            f'</div>'
        )
    elif cutaway:
        if isinstance(cutaway, list):
            if len(cutaway) == 1 and isinstance(cutaway[0], dict):
                cutaway = cutaway[0]
            elif len(cutaway) >= 2:
                def _cut_txt(v: Any) -> str:
                    if isinstance(v, dict):
                        return str(v.get("label") or v.get("value") or v.get("title") or v)
                    return str(v)
                cutaway = {"from": _cut_txt(cutaway[0]), "to": _cut_txt(cutaway[-1])}
            else:
                cutaway = {"from": str(cutaway[0]) if cutaway else "Before", "to": "After"}
        elif not isinstance(cutaway, dict):
            cutaway = {"from": str(cutaway), "to": "After"}
        from_lbl = html.escape(str(cutaway.get("from", "1.2 GB")))
        to_lbl = html.escape(str(cutaway.get("to", "18 MB")))
        right_html = (
            f'<div class="cutaway-wrap">'
            f'  <div class="cut-from">{from_lbl}</div>'
            f'  <div class="cut-arrow">→</div>'
            f'  <div class="cut-to">{to_lbl}</div>'
            f'</div>'
        )
    elif nodes:
        def _fmt_node(item: Any) -> str:
            if isinstance(item, dict):
                p = str(item.get("label") or item.get("title") or item.get("name") or item.get("text") or "").strip()
                s = str(item.get("detail") or item.get("sublabel") or item.get("value") or item.get("display") or "").strip()
                if p and s:
                    return f"{p} — {s}"
                return p or s or ", ".join(f"{k}: {v}" for k, v in item.items())
            return str(item)

        node_els = []
        for idx, n in enumerate(nodes):
            lbl = html.escape(_fmt_node(n))
            node_els.append(f'<div class="node-box" data-idx="{idx}" data-label="{lbl}">{lbl}</div>')
            if idx < len(nodes) - 1:
                node_els.append(
                    f'<div class="node-link" data-idx="{idx}">'
                    f'  <div class="link-line"></div>'
                    f'  <div class="packet-dot"></div>'
                    f'</div>'
                )
        right_html = f'<div class="nodes-wrap">{"".join(node_els)}</div>'
    elif layers:
        def _fmt_layer(item: Any) -> str:
            if isinstance(item, dict):
                p = str(item.get("label") or item.get("title") or item.get("name") or item.get("text") or "").strip()
                s = str(item.get("detail") or item.get("sublabel") or item.get("value") or item.get("display") or "").strip()
                if p and s:
                    return f"{p} — {s}"
                return p or s or ", ".join(f"{k}: {v}" for k, v in item.items())
            return str(item)

        layer_els = []
        for idx, lyr in enumerate(layers):
            lbl = html.escape(_fmt_layer(lyr))
            layer_els.append(f'<div class="layer-plate" data-idx="{idx}" data-label="{lbl}">{lbl}</div>')
        right_html = f'<div class="layers-wrap">{"".join(layer_els)}</div>'
    elif bars:
        bar_items = []
        max_val = max((float(b.get("value", 1)) for b in bars), default=1.0) or 1.0
        for idx, b in enumerate(bars):
            pct = round((float(b.get("value", 0)) / max_val) * 100, 1)
            lbl = html.escape(str(b.get("label", "")))
            val_txt = html.escape(str(b.get("display", b.get("value", ""))))
            hl_cls = "bar-fill highlight" if b.get("highlight") else "bar-fill"
            bar_items.append(
                f'<div class="bar-row">'
                f'  <div class="bar-label">{lbl}</div>'
                f'  <div class="bar-track"><div class="{hl_cls}" data-pct="{pct}" data-idx="{idx}"></div></div>'
                f'  <div class="bar-val">{val_txt}</div>'
                f'</div>'
            )
        right_html = f'<div class="card bars-card">{"".join(bar_items)}</div>'

    code_html = ""
    if terminal_lines:
        rendered_term = [
            f'<div class="term-line" data-text="{html.escape(line)}"></div>'
            for line in terminal_lines
        ]
        code_html = f'<div class="card term-card">{"".join(rendered_term)}</div>'
    elif code_lines:
        rendered_lines = [
            f'<div class="code-line" data-idx="{idx}">{html.escape(line)}</div>'
            for idx, line in enumerate(code_lines)
        ]
        code_html = f'<div class="card code-card">{"".join(rendered_lines)}</div>'

    if has_right_diagram:
        stage_inner = f'{left_html}<div class="right-col">{right_html}</div>'
    else:
        metric_blk = f'<div class="hero-metric">{metric}</div>' if metric else ""
        head_blk = f'<h1 class="headline">{headline}</h1>' if headline else ""
        sub_blk = f'<div class="sublabel">{sublabel}</div>' if sublabel else ""
        stage_inner = f'{head_blk}{metric_blk}{code_html}{sub_blk}'

    body_pad = "160px 64px 310px 64px" if is_vert else "100px 140px"
    stage_cls = "stage split" if is_split else ("stage vert-split" if (has_right_diagram and is_vert) else "stage center")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600&family=Inter:wght@600;800;900&family=JetBrains+Mono:wght@500;600;700&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: {width}px; height: {height}px; overflow: hidden;
    position: relative;
    {grid_style}
    font-family: 'Inter', -apple-system, sans-serif;
    color: {text_primary};
    display: flex; align-items: center; justify-content: center;
    padding: {body_pad};
  }}
  .tactile-bg {{
    position: absolute; inset: 0; z-index: 0; overflow: hidden;
  }}
  .tactile-bg img {{
    width: 100%; height: 100%; object-fit: cover;
    object-position: center 20%;
    transform-origin: center center;
  }}
  .tactile-scrim {{
    position: absolute; inset: 0;
    background: linear-gradient(180deg, rgba(255,255,255,0.18) 0%, rgba(255,255,255,0.72) 100%);
  }}
  .stage {{
    position: relative; z-index: 2;
    width: 100%; max-width: {952 if is_vert else 1560}px;
    transform-origin: center center;
  }}
  .stage.center {{
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    gap: {26 if is_vert else 34}px; text-align: center;
  }}
  .stage.split {{
    display: grid; grid-template-columns: 0.9fr 1.1fr; align-items: center; gap: 72px;
  }}
  .stage.vert-split {{
    display: flex; flex-direction: column; align-items: center; gap: 44px; text-align: center;
  }}
  .left-col {{
    display: flex; flex-direction: column; gap: 18px;
    align-items: {"center" if is_vert else "flex-start"};
    text-align: {"center" if is_vert else "left"};
  }}
  .right-col {{
    display: flex; align-items: center; justify-content: center; width: 100%;
  }}
  .hero-left {{
    font-size: {76 if is_vert else 92}px; font-weight: 900;
    letter-spacing: -0.055em; line-height: 1.02;
    opacity: 0; transform: translateY(24px);
  }}
  .headline {{
    font-size: {64 if is_vert else (92 if not code_lines else 66)}px;
    font-weight: 800; letter-spacing: -0.05em; line-height: 1.05;
    opacity: 0; transform: translateY(26px);
  }}
  .hero-metric {{
    font-size: {92 if is_vert else 132}px; font-weight: 900;
    letter-spacing: -0.055em; color: {accent}; line-height: 1;
    opacity: 0; transform: scale(0.92);
  }}
  .sublabel {{
    font-family: 'IBM Plex Mono', monospace;
    font-size: {20 if is_vert else 22}px; font-weight: 600;
    letter-spacing: 0.16em; text-transform: uppercase; color: {text_secondary};
    opacity: 0;
  }}
  .card {{
    width: 100%; max-width: {952 if is_vert else 1080}px;
    background: {card_bg}; border: {border}; box-shadow: {shadow};
    border-radius: {"0px" if style_id == "d05_neo_brutalist_zine" else "22px"};
    padding: {28 if is_vert else 42}px {32 if is_vert else 48}px;
    text-align: left; opacity: 0; transform: translateY(28px);
  }}
  .code-card {{
    font-family: 'JetBrains Mono', monospace;
    font-size: {21 if is_vert else 28}px; line-height: 1.65; font-weight: 600;
    white-space: pre-wrap; word-break: break-word;
  }}
  .code-line {{
    opacity: 0.2; transform: translateX(-10px); padding: 4px 12px; border-radius: 8px;
  }}
  .code-line.active {{
    opacity: 1; background: rgba(2, 132, 199, 0.08); border-left: 4px solid {accent};
  }}
  .photo-scrim {{
    position: absolute; inset: 0;
    background: linear-gradient(180deg, rgba(15,23,42,0.22) 0%, rgba(15,23,42,0.72) 100%);
  }}
  .photo-mode .headline, .photo-mode .hero-metric {{ color: #FFFFFF; text-shadow: 0 6px 24px rgba(0,0,0,0.45); }}
  .photo-mode .sublabel {{ color: #E2E8F0; }}
  .diag-card {{ display: flex; align-items: center; justify-content: center; padding: 32px; }}
  .diag-svg {{ width: 100%; height: auto; max-height: 360px; }}
  /* Cutaway Diagram (d06__02) - auto-sized so text never clips */
  .cutaway-wrap {{
    display: flex; align-items: center; justify-content: center;
    gap: {20 if is_vert else 30}px; width: 100%;
  }}
  .cut-from {{
    min-width: {200 if is_vert else 240}px; min-height: {140 if is_vert else 170}px;
    padding: 24px 32px;
    border: 2.5px dashed rgba(2, 132, 199, 0.45); border-radius: 24px;
    background: rgba(255,255,255,0.78);
    display: flex; align-items: center; justify-content: center; text-align: center;
    font-family: 'JetBrains Mono', monospace; font-size: {22 if is_vert else 28}px;
    font-weight: 600; color: {text_secondary}; white-space: nowrap;
    opacity: 0; transform: scale(0.92);
  }}
  .cut-arrow {{
    font-size: 40px; font-weight: 800; color: {accent}; opacity: 0; flex-shrink: 0;
  }}
  .cut-to {{
    min-width: {160 if is_vert else 190}px; min-height: {120 if is_vert else 145}px;
    padding: 24px 32px;
    border-radius: 22px; background: {accent}; color: #FFFFFF;
    box-shadow: 0 24px 48px rgba(2, 132, 199, 0.28);
    display: flex; align-items: center; justify-content: center; text-align: center;
    font-family: 'JetBrains Mono', monospace; font-size: {22 if is_vert else 28}px;
    font-weight: 700; white-space: nowrap;
    opacity: 0; transform: scale(0.8);
  }}
  /* Node Flow Graph (d02__02) - auto-scales for 4-5 nodes so nothing clips off-screen */
  .nodes-wrap {{
    display: flex; align-items: center; justify-content: center;
    flex-direction: {"column" if is_vert else "row"};
    flex-wrap: {"nowrap" if is_vert else "wrap"};
    width: 100%; gap: {10 if is_vert else (14 if len(nodes) >= 4 else 0)}px;
  }}
  .node-box {{
    min-width: {200 if is_vert else (130 if len(nodes) >= 4 else 185)}px;
    height: {84 if is_vert else (92 if len(nodes) >= 4 else 116)}px;
    padding: 0 {18 if len(nodes) >= 4 else 24}px; border-radius: 18px; background: #FFFFFF;
    border: 1.5px solid rgba(12,35,56,0.08); box-shadow: {shadow};
    display: flex; align-items: center; justify-content: center; text-align: center;
    font-size: {22 if is_vert else (20 if len(nodes) >= 4 else 25)}px; font-weight: 800;
    opacity: 0; transform: translateY(18px);
  }}
  .node-box.active {{
    background: {accent}; color: #FFFFFF;
    box-shadow: 0 24px 54px rgba(2, 132, 199, 0.28);
    transform: scale(1.05);
  }}
  .node-link {{
    position: relative;
    width: {4 if is_vert else (36 if len(nodes) >= 4 else 88)}px;
    height: {36 if is_vert else 4}px;
    display: flex; align-items: center; justify-content: center;
  }}
  .link-line {{
    width: 100%; height: 100%;
    border-top: {"none" if is_vert else f"3px dashed {accent}"};
    border-left: {f"3px dashed {accent}" if is_vert else "none"};
    opacity: 0.6;
  }}
  .packet-dot {{
    position: absolute; width: 12px; height: 12px; border-radius: 50%;
    background: {accent_sec};
  }}
  /* OverlayFS Layer Stack */
  .layers-wrap {{
    display: flex; flex-direction: column; gap: 18px; width: 100%; max-width: 720px;
  }}
  .layer-plate {{
    padding: {22 if is_vert else 26}px 34px; border-radius: 16px;
    background: #FFFFFF; border: 1.5px solid rgba(12,35,56,0.1);
    box-shadow: 0 16px 36px rgba(12,35,56,0.06);
    font-family: 'JetBrains Mono', monospace; font-size: {22 if is_vert else 25}px;
    font-weight: 700; text-align: left;
    opacity: 0; transform: translateY(24px);
  }}
  .layer-plate.active {{
    background: {accent}; color: #FFFFFF; border-color: {accent};
    transform: translateX(8px);
  }}
  /* Pipeline Bars (d01__02) */
  .bars-card {{ display: flex; flex-direction: column; gap: 24px; }}
  .bar-row {{
    display: grid; grid-template-columns: {150 if is_vert else 210}px 1fr {95 if is_vert else 120}px;
    align-items: center; gap: 18px;
  }}
  .bar-label {{ font-size: {20 if is_vert else 24}px; font-weight: 700; }}
  .bar-track {{
    height: 30px; background: rgba(12, 35, 56, 0.07); border-radius: 999px; overflow: hidden;
  }}
  .bar-fill {{
    height: 100%; width: 0%; background: rgba(12, 35, 56, 0.25); border-radius: 999px;
  }}
  .bar-fill.highlight {{ background: {accent}; }}
  .bar-val {{
    font-family: 'JetBrains Mono', monospace; font-size: {20 if is_vert else 24}px;
    font-weight: 700; text-align: right;
  }}
  /* Live Terminal Typing */
  .term-card {{
    background: #0F172A; color: #E2E8F0; border: 1.5px solid rgba(255,255,255,0.12);
    font-family: 'JetBrains Mono', monospace; font-size: {21 if is_vert else 27}px;
    line-height: 1.7; font-weight: 600;
  }}
  .term-line {{ min-height: 1.7em; white-space: pre-wrap; word-break: break-word; }}
  .term-line.typing::after {{ content: "▋"; color: {accent}; margin-left: 2px; }}
  /* Odometer Caliper (m01) */
  .odo-card {{ display: flex; flex-direction: column; gap: 22px; }}
  .odo-scale {{
    position: relative; height: 56px; background: rgba(12,35,56,0.05);
    border-radius: 12px; overflow: hidden;
  }}
  .odo-track {{
    position: absolute; inset: 0;
    background-image: repeating-linear-gradient(to right, rgba(12,35,56,0.18) 0 2px, transparent 2px 24px);
  }}
  .odo-needle {{
    position: absolute; top: 0; bottom: 0; left: 0%; width: 5px;
    background: {accent}; box-shadow: 0 0 14px {accent};
  }}
  .odo-ticks {{
    display: flex; justify-content: space-between;
    font-family: 'IBM Plex Mono', monospace; font-size: 18px; color: {text_secondary}; font-weight: 600;
  }}
  /* Animated SVG Line Chart (d07) */
  .chart-card {{ display: flex; flex-direction: column; gap: 12px; }}
  .chart-svg {{ width: 100%; height: auto; overflow: visible; }}
  .chart-x {{
    display: flex; justify-content: space-between; padding: 0 16px;
    font-family: 'IBM Plex Mono', monospace; font-size: 18px; color: {text_secondary}; font-weight: 600;
  }}
  .chart-dot {{ opacity: 0; }}
</style>
</head>
<body class="{"photo-mode" if (scene_type == "image_kenburns" and image_path) else ""}">
  {bg_img_html}
  <div class="{stage_cls}">
    {stage_inner}
  </div>
<script>
  const DURATION = {duration};
  const IS_VERT = {"true" if is_vert else "false"};
  const WORDS = {words_json};
  const easeOutCubic = t => 1 - Math.pow(1 - Math.min(1, Math.max(0, t)), 3);
  const easeOutExpo = t => t >= 1 ? 1 : 1 - Math.pow(2, -10 * Math.max(0, t));

  function computeItemTimes(elements) {{
    // Only highlight items whose label tokens are actually spoken in this beat's narration.
    // Returns null for items not mentioned so we never highlight an unrelated box.
    return Array.from(elements).map(el => {{
      const raw = (el.dataset.label || el.textContent || '').toLowerCase();
      const tokens = raw.split(/[^a-z0-9]+/).filter(t => t.length >= 2);
      for (const tok of tokens) {{
        const hit = WORDS.find(w => w.w === tok || (tok.length >= 3 && w.w.includes(tok)));
        if (hit) return hit.t0;
      }}
      return null;
    }});
  }}

  window.__setTime = function(sec) {{
    // Continuous subtle camera push-in across the entire beat so frame is never static
    const stage = document.querySelector('.stage');
    if (stage) {{
      const drift = 1.0 + 0.042 * Math.min(1, sec / Math.max(0.5, DURATION));
      stage.style.transform = `scale(${{drift}})`;
    }}

    const tImg = document.querySelector('.tactile-bg img');
    if (tImg) {{
      const scale = 1.0 + 0.06 * Math.min(1, sec / Math.max(1, DURATION));
      tImg.style.transform = `scale(${{scale}})`;
    }}

    const pLeft = easeOutCubic(sec / 0.45);
    const hl = document.querySelector('.hero-left');
    if (hl) {{ hl.style.opacity = pLeft; hl.style.transform = `translateY(${{(1 - pLeft) * 24}}px)`; }}

    const h = document.querySelector('.headline');
    if (h) {{ h.style.opacity = pLeft; h.style.transform = `translateY(${{(1 - pLeft) * 26}}px)`; }}

    const pMet = easeOutExpo((sec - 0.15) / 0.55);
    const m = document.querySelector('.hero-metric');
    if (m) {{ m.style.opacity = pMet; m.style.transform = `scale(${{0.92 + 0.08 * pMet}})`; }}

    const pSub = easeOutCubic((sec - 0.3) / 0.45);
    const s = document.querySelector('.sublabel');
    if (s) s.style.opacity = pSub;

    const pCard = easeOutCubic((sec - 0.2) / 0.5);
    const c = document.querySelector('.card');
    if (c) {{ c.style.opacity = pCard; c.style.transform = `translateY(${{(1 - pCard) * 28}}px)`; }}

    // Cutaway animation
    const cf = document.querySelector('.cut-from');
    const ca = document.querySelector('.cut-arrow');
    const ct = document.querySelector('.cut-to');
    if (cf && ca && ct) {{
      const p1 = easeOutCubic((sec - 0.25) / 0.45);
      const p2 = easeOutCubic((sec - 0.65) / 0.35);
      const p3 = easeOutExpo((sec - 0.9) / 0.55);
      cf.style.opacity = p1; cf.style.transform = `scale(${{0.92 + 0.08 * p1}})`;
      ca.style.opacity = p2;
      ct.style.opacity = p3; ct.style.transform = `scale(${{0.8 + 0.2 * p3}})`;
    }}

    // Nodes + moving packet dots + word-synced active selection
    const nodeEls = document.querySelectorAll('.node-box');
    const nodeTimes = computeItemTimes(nodeEls);
    let activeNodeIdx = -1;
    let bestNodeT = -1;
    nodeTimes.forEach((tHit, idx) => {{
      if (tHit !== null && sec >= tHit && tHit >= bestNodeT) {{ bestNodeT = tHit; activeNodeIdx = idx; }}
    }});
    nodeEls.forEach((el, idx) => {{
      const pN = easeOutCubic((sec - 0.15 - idx * 0.14) / 0.35);
      el.style.opacity = pN;
      if (idx === activeNodeIdx) {{
        el.classList.add('active');
        el.style.transform = `translateY(${{(1 - pN) * 18}}px) scale(1.05)`;
      }} else {{
        el.classList.remove('active');
        el.style.transform = `translateY(${{(1 - pN) * 18}}px)`;
      }}
    }});
    document.querySelectorAll('.packet-dot').forEach((dot, idx) => {{
      const cycle = ((sec * 1.1 - idx * 0.3) % 1 + 1) % 1;
      if (IS_VERT) {{
        dot.style.top = `${{cycle * 40}}px`;
      }} else {{
        dot.style.left = `${{cycle * 84}}px`;
      }}
    }});

    // Layer Stack animation + word-synced active selection
    const layerEls = document.querySelectorAll('.layer-plate');
    const layerTimes = computeItemTimes(layerEls);
    let activeLayerIdx = -1;
    let bestLayerT = -1;
    layerTimes.forEach((tHit, idx) => {{
      if (tHit !== null && sec >= tHit && tHit >= bestLayerT) {{ bestLayerT = tHit; activeLayerIdx = idx; }}
    }});
    layerEls.forEach((el, idx, arr) => {{
      const revIdx = arr.length - 1 - idx;
      const pL = easeOutExpo((sec - 0.15 - revIdx * 0.16) / 0.45);
      el.style.opacity = pL;
      if (idx === activeLayerIdx) {{
        el.classList.add('active');
        el.style.transform = `translateY(${{(1 - pL) * 24}}px) translateX(8px)`;
      }} else {{
        el.classList.remove('active');
        el.style.transform = `translateY(${{(1 - pL) * 24}}px)`;
      }}
    }});

    // Code lines highlight synced to spoken words (with sequential fallback)
    const lines = document.querySelectorAll('.code-line');
    if (lines.length > 0) {{
      const lineTimes = computeItemTimes(lines);
      const speakStart = WORDS.length ? WORDS[0].t0 : 0.25;
      const speakEnd = WORDS.length ? WORDS[WORDS.length - 1].t1 : Math.max(0.6, DURATION - 0.5);
      const resolvedTimes = lineTimes.map((tHit, idx) =>
        tHit !== null ? tHit : speakStart + (idx / Math.max(1, lines.length)) * Math.max(0.4, speakEnd - speakStart)
      );
      let activeIdx = 0;
      let bestT = -1;
      resolvedTimes.forEach((tHit, idx) => {{
        if (sec >= tHit && tHit >= bestT) {{ bestT = tHit; activeIdx = idx; }}
      }});
      lines.forEach((el, idx) => {{
        const tLine = easeOutCubic((sec - 0.2 - idx * 0.14) / 0.3);
        el.style.transform = `translateX(${{(1 - tLine) * -10}}px)`;
        if (idx <= activeIdx) {{
          el.classList.add('active'); el.style.opacity = 1;
        }} else {{
          el.classList.remove('active'); el.style.opacity = 0.24 * tLine;
        }}
      }});
    }}

    // Pipeline bars
    document.querySelectorAll('.bar-fill').forEach((el, idx) => {{
      const target = parseFloat(el.dataset.pct || '0');
      const pBar = easeOutExpo((sec - 0.35 - idx * 0.15) / 0.75);
      el.style.width = `${{target * pBar}}%`;
    }});

    // Odometer rolling counter + vernier caliper needle across full beat
    const odoCard = document.querySelector('.odo-card');
    if (odoCard) {{
      const target = parseFloat(odoCard.dataset.target || '100');
      const dec = parseInt(odoCard.dataset.decimals || '0', 10);
      const pOdo = easeOutExpo(sec / Math.max(0.8, DURATION * 0.78));
      const odoVal = document.getElementById('odo-val');
      if (odoVal) odoVal.textContent = (target * pOdo).toFixed(dec);
      const needle = document.querySelector('.odo-needle');
      if (needle) needle.style.left = `${{Math.min(98, pOdo * 96)}}%`;
    }}

    // Animated SVG line chart draw + data labels across beat
    const cPath = document.querySelector('.chart-path');
    if (cPath) {{
      const len = cPath.getTotalLength();
      cPath.style.strokeDasharray = len;
      const pChart = easeOutCubic(sec / Math.max(0.7, DURATION * 0.75));
      cPath.style.strokeDashoffset = len * (1 - pChart);
      document.querySelectorAll('.chart-dot, .chart-val').forEach((el, idx, arr) => {{
        const thresh = (idx / Math.max(1, arr.length)) * 0.85;
        el.style.opacity = pChart >= thresh ? 1 : 0;
      }});
    }}

    // DRAM Capacitor leak/refresh animation
    const cap = document.getElementById('capCharge');
    if (cap) {{
      const pulse = 1.0 - 0.55 * ((sec * 1.4) % 1);
      cap.setAttribute('height', (76 * pulse).toFixed(1));
      cap.setAttribute('y', (172 + 76 * (1 - pulse)).toFixed(1));
    }}

    // Live character-by-character terminal typing across full beat
    const termLines = document.querySelectorAll('.term-line');
    if (termLines.length > 0) {{
      const fullTexts = Array.from(termLines).map(el => el.dataset.text || '');
      const totalChars = fullTexts.reduce((a, b) => a + b.length, 0) || 1;
      const pType = Math.min(1, Math.max(0, (sec - 0.15) / Math.max(0.6, DURATION * 0.82)));
      let remaining = Math.floor(totalChars * pType);
      let activeSet = false;
      termLines.forEach((el, idx) => {{
        const full = fullTexts[idx];
        el.classList.remove('typing');
        if (remaining >= full.length) {{
          el.textContent = full;
          remaining -= full.length;
        }} else if (remaining > 0 || !activeSet) {{
          el.textContent = full.slice(0, Math.max(0, remaining));
          el.classList.add('typing');
          activeSet = true;
          remaining = 0;
        }} else {{
          el.textContent = '';
        }}
      }});
    }}
  }};
</script>
</body>
</html>"""


def _render_html_to_mp4(
    html_str: str,
    out_mp4: Path,
    duration_sec: float,
    fps: int = 30,
    width: int = 1920,
    height: int = 1080,
) -> None:
    total_frames = max(1, int(round(duration_sec * fps)))
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps),
        "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-t", f"{duration_sec:.3f}",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    with sync_playwright() as p:
        browser = _launch_browser(p)
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.set_content(html_str, wait_until="load")
        page.evaluate("() => document.fonts.ready")
        for f_idx in range(total_frames):
            t_sec = f_idx / fps
            page.evaluate("(t) => window.__setTime(t)", t_sec)
            jpg_bytes = page.screenshot(type="jpeg", quality=93)
            proc.stdin.write(jpg_bytes)
        browser.close()

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg failed rendering {out_mp4.name}")


def _render_web_scroll(
    url: str,
    out_mp4: Path,
    duration_sec: float,
    fps: int = 30,
    px_per_sec: int = 160,
    width: int = 1920,
    height: int = 1080,
) -> None:
    total_frames = max(1, int(round(duration_sec * fps)))
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps),
        "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-t", f"{duration_sec:.3f}",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    with sync_playwright() as p:
        browser = _launch_browser(p)
        context = browser.new_context(
            viewport={"width": width, "height": height},
            device_scale_factor=1,
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        )
        page = context.new_page()
        resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
        if resp is not None and resp.status >= 400:
            browser.close()
            raise RuntimeError(f"HTTP {resp.status} loading {url}")
        body_txt = (page.inner_text("body") or "").lower()[:1200]
        if any(err in body_txt for err in ("permission denied", "access denied", "403 forbidden", "too many requests", "wikimedia foundation error")):
            browser.close()
            raise RuntimeError(f"Blocked/error page detected on {url}")
        for f_idx in range(total_frames):
            y = int((f_idx / fps) * px_per_sec)
            page.evaluate("(y) => window.scrollTo(0, y)", y)
            jpg_bytes = page.screenshot(type="jpeg", quality=92)
            proc.stdin.write(jpg_bytes)
        browser.close()

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg failed rendering web scroll {out_mp4.name}")


def _find_broll(query: str, used_files: set[Path] | None = None) -> Path:
    files = sorted(BROLL_DIR.glob("*.mp4"))
    if not files:
        raise FileNotFoundError(f"No B-roll mp4 files found in {BROLL_DIR}")
    used = used_files or set()
    pool = [f for f in files if f not in used] or files
    tokens = [t for t in re.split(r"[\s_\-]+", query.lower().strip()) if len(t) > 1]
    if tokens:
        scored = sorted(
            pool,
            key=lambda f: sum(1 for t in tokens if t in f.name.lower()),
            reverse=True,
        )
        if sum(1 for t in tokens if t in scored[0].name.lower()) > 0:
            return scored[0]
    return pool[0]


def _render_broll(
    query: str,
    out_mp4: Path,
    duration_sec: float,
    fps: int = 30,
    width: int = 1920,
    height: int = 1080,
    used_files: set[Path] | None = None,
) -> None:
    src = _find_broll(query, used_files=used_files)
    if used_files is not None:
        used_files.add(src)
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},fps={fps},setsar=1"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-stream_loop", "-1",
            "-i", str(src),
            "-t", f"{duration_sec:.3f}",
            "-vf", vf,
            "-an",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        check=True,
    )


def render_all_scenes(
    synced_beats: dict,
    build_dir: Path,
    fps: int = 30,
    transition_sec: float = 0.0,
    width: int = 1920,
    height: int = 1080,
    subdir: str = "scenes",
) -> list[Path]:
    scenes_dir = build_dir / subdir
    scenes_dir.mkdir(parents=True, exist_ok=True)
    default_style = synced_beats.get("style_id", "d06_cad_cyanotype_light")
    beats = synced_beats["beats"]

    rendered: list[Path] = []
    used_brolls: set[Path] = set()
    stage_label = f"Render {width}x{height}"
    tracker = ProgressTracker(stage_label, len(beats), progress_file=build_dir / "progress.json")
    for i, beat in enumerate(beats):
        idx = beat["index"]
        extra = transition_sec if (transition_sec > 0 and i < len(beats) - 1) else 0.0
        dur = float(beat["duration_sec"]) + extra
        out_mp4 = scenes_dir / f"scene_{idx:03d}.mp4"
        scene_type = beat.get("type", "motion_card")
        style_id = beat.get("style_id", default_style)

        tracker.update(i, f"Scene {idx:03d} ({scene_type}, {dur:.2f}s)")
        if scene_type == "broll":
            _render_broll(beat.get("broll_query", ""), out_mp4, dur, fps=fps, width=width, height=height, used_files=used_brolls)
        elif scene_type == "web_scroll" and beat.get("url"):
            try:
                _render_web_scroll(beat["url"], out_mp4, dur, fps=fps, width=width, height=height)
            except Exception as exc:
                print(f"     [WARN] web_scroll failed ({exc}); falling back to motion_card...")
                recipe = load_recipe(style_id)
                html_str = _build_motion_html(beat, style_id, recipe, width=width, height=height)
                _render_html_to_mp4(html_str, out_mp4, dur, fps=fps, width=width, height=height)
        elif scene_type == "image_kenburns":
            img_p = _fetch_wiki_image(beat.get("image_query", beat.get("headline", "")), build_dir / "images")
            recipe = load_recipe(style_id)
            html_str = _build_motion_html(beat, style_id, recipe, width=width, height=height, image_path=img_p)
            _render_html_to_mp4(html_str, out_mp4, dur, fps=fps, width=width, height=height)
        else:
            recipe = load_recipe(style_id)
            html_str = _build_motion_html(beat, style_id, recipe, width=width, height=height)
            _render_html_to_mp4(html_str, out_mp4, dur, fps=fps, width=width, height=height)

        # Also write a playable per-scene A/V clip if beat audio exists
        audio_file = beat.get("audio_file")
        if audio_file and Path(audio_file).exists() and transition_sec == 0.0:
            av_mp4 = scenes_dir / f"scene_{idx:03d}_av.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(out_mp4), "-i", str(audio_file),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-shortest", str(av_mp4),
                ],
                check=True,
            )

        rendered.append(out_mp4)
        tracker.update(i + 1, f"Scene {idx:03d} done")
    return rendered


def render_thumbnail(synced_beats: dict, out_png: Path) -> None:
    style_id = synced_beats.get("style_id", "d06_cad_cyanotype_light")
    recipe = load_recipe(style_id)
    palette = recipe.get("palette", {})
    text_primary = palette.get("text_primary", "#0C2338")
    accent = palette.get("accent_primary") or palette.get("accent_yellow") or "#0284C7"
    grid_style = _grid_css(style_id, palette)

    thumb_title = html.escape(synced_beats.get("thumbnail_text") or synced_beats.get("title", "Tech Deep Dive"))
    thumb_metric = html.escape(synced_beats.get("thumbnail_metric", ""))
    metric_block = f'<div class="metric">{thumb_metric}</div>' if thumb_metric else ""

    html_str = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@800;900&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1280px; height: 720px; overflow: hidden;
    {grid_style}
    font-family: 'Inter', sans-serif;
    color: {text_primary};
    display: flex; align-items: center; justify-content: center;
    padding: 72px 96px;
  }}
  .wrap {{ text-align: center; display: flex; flex-direction: column; gap: 24px; align-items: center; }}
  .title {{ font-size: 92px; font-weight: 900; letter-spacing: -0.05em; line-height: 1.02; }}
  .metric {{ font-size: 112px; font-weight: 900; letter-spacing: -0.055em; color: {accent}; line-height: 1; }}
</style></head>
<body><div class="wrap">{metric_block}<div class="title">{thumb_title}</div></div></body></html>"""

    with sync_playwright() as p:
        browser = _launch_browser(p)
        page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
        page.set_content(html_str, wait_until="load")
        page.evaluate("() => document.fonts.ready")
        page.screenshot(path=str(out_png), type="png")
        browser.close()

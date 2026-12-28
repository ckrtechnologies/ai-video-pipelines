"""
Pure-Python Pillow vector renderer for continuous canvas evolution videos.

Renders 1920x1080 frames at 30fps with:
- Smooth cubic-eased camera pan & zoom across world space
- Engineering grid that moves & scales with the camera
- Vector architecture nodes (client, lb, server, db, cache, queue, cdn, service)
- Animated directional edges & live moving traffic packets (with failure sparks)
- Pop-in animations for newly introduced nodes/edges
- Top-left chapter/callout HUD + Top-right animated telemetry readout
- Word-level highlighted captions synced to TTS word timestamps
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from state_engine import BeatSnapshot

WIDTH = 1920
HEIGHT = 1080

# Palette (Clean engineering white + high-contrast slate + Swiss orange / cobalt / emerald / crimson)
BG_COLOR = (246, 248, 252)
GRID_MINOR = (232, 236, 244)
GRID_MAJOR = (218, 224, 235)
TEXT_PRIMARY = (17, 24, 39)
TEXT_MUTED = (100, 116, 139)
CARD_BG = (255, 255, 255)
SHADOW_COLOR = (216, 223, 235, 255)

STATUS_COLORS = {
    "healthy": (37, 99, 235),     # Cobalt blue
    "success": (16, 185, 129),    # Emerald
    "stressed": (245, 158, 11),   # Amber
    "failed": (239, 68, 68),      # Crimson
    "disabled": (148, 163, 184),  # Slate
}

CALLOUT_TONES = {
    "info": ((239, 246, 255), (37, 99, 235), (30, 58, 138)),
    "success": ((236, 253, 245), (16, 185, 129), (6, 95, 70)),
    "warning": ((255, 251, 235), (245, 158, 11), (146, 64, 14)),
    "danger": ((254, 242, 242), (239, 68, 68), (153, 27, 27)),
}


def _load_font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    candidates: list[str]
    if mono:
        candidates = [
            "/System/Library/Fonts/Menlo.ttc",
            "/System/Library/Fonts/SFNSMono.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        ]
    elif bold:
        candidates = [
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/System/Library/Fonts/Avenir Next.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    else:
        candidates = [
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/System/Library/Fonts/Avenir Next.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for path in candidates:
        if Path(path).exists():
            try:
                # HelveticaNeue.ttc index 1 is Bold, 0 is Regular
                idx = 1 if (bold and path.endswith(".ttc")) else 0
                return ImageFont.truetype(path, size=size, index=idx)
            except Exception:
                try:
                    return ImageFont.truetype(path, size=size)
                except Exception:
                    continue
    return ImageFont.load_default()


class FontCache:
    def __init__(self) -> None:
        self._cache: dict[tuple[int, bool, bool], ImageFont.FreeTypeFont] = {}

    def get(self, size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
        key = (max(8, int(size)), bold, mono)
        if key not in self._cache:
            self._cache[key] = _load_font(*key)
        return self._cache[key]


FONTS = FontCache()


def ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def _world_to_screen(wx: float, wy: float, cam: dict[str, float]) -> tuple[float, float]:
    sx = (wx - cam["cx"]) * cam["zoom"] + WIDTH * 0.5
    sy = (wy - cam["cy"]) * cam["zoom"] + HEIGHT * 0.52
    return sx, sy


def _draw_grid(draw: ImageDraw.ImageDraw, cam: dict[str, float]) -> None:
    step = 80.0 * cam["zoom"]
    if step < 20:
        step *= 2
    ox = (WIDTH * 0.5 - cam["cx"] * cam["zoom"]) % step
    oy = (HEIGHT * 0.52 - cam["cy"] * cam["zoom"]) % step

    x = ox
    idx = 0
    while x < WIDTH:
        col = GRID_MAJOR if idx % 4 == 0 else GRID_MINOR
        draw.line([(x, 0), (x, HEIGHT)], fill=col, width=1)
        x += step
        idx += 1

    y = oy
    idx = 0
    while y < HEIGHT:
        col = GRID_MAJOR if idx % 4 == 0 else GRID_MINOR
        draw.line([(0, y), (WIDTH, y)], fill=col, width=1)
        y += step
        idx += 1


def _draw_node_icon(draw: ImageDraw.ImageDraw, kind: str, cx: float, cy: float, r: float, color: tuple[int, int, int]) -> None:
    w = max(2, int(r * 0.14))
    if kind == "client":
        # Browser / user monitor
        draw.rounded_rectangle([cx - r, cy - r * 0.75, cx + r, cy + r * 0.55], radius=max(3, int(r * 0.2)), outline=color, width=w)
        draw.line([cx - r * 0.45, cy + r * 0.85, cx + r * 0.45, cy + r * 0.85], fill=color, width=w)
        draw.line([cx, cy + r * 0.55, cx, cy + r * 0.85], fill=color, width=w)
    elif kind == "lb":
        # Load balancer split arrows
        draw.ellipse([cx - r * 0.85, cy - r * 0.85, cx + r * 0.85, cy + r * 0.85], outline=color, width=w)
        draw.line([cx - r * 0.45, cy, cx + r * 0.45, cy - r * 0.35], fill=color, width=w)
        draw.line([cx - r * 0.45, cy, cx + r * 0.45, cy + r * 0.35], fill=color, width=w)
        draw.ellipse([cx - r * 0.55, cy - r * 0.16, cx - r * 0.23, cy + r * 0.16], fill=color)
    elif kind == "db":
        # Database cylinder
        rx, ry = r * 0.8, r * 0.32
        draw.ellipse([cx - rx, cy - r * 0.85, cx + rx, cy - r * 0.85 + ry * 2], outline=color, width=w)
        draw.line([cx - rx, cy - r * 0.85 + ry, cx - rx, cy + r * 0.55], fill=color, width=w)
        draw.line([cx + rx, cy - r * 0.85 + ry, cx + rx, cy + r * 0.55], fill=color, width=w)
        draw.arc([cx - rx, cy + r * 0.55 - ry, cx + rx, cy + r * 0.55 + ry], start=0, end=180, fill=color, width=w)
        draw.arc([cx - rx, cy - r * 0.12 - ry, cx + rx, cy - r * 0.12 + ry], start=0, end=180, fill=color, width=w)
    elif kind == "cache":
        # Lightning bolt
        pts = [
            (cx + r * 0.1, cy - r * 0.9),
            (cx - r * 0.55, cy + r * 0.05),
            (cx - r * 0.05, cy + r * 0.05),
            (cx - r * 0.15, cy + r * 0.9),
            (cx + r * 0.55, cy - r * 0.08),
            (cx + r * 0.05, cy - r * 0.08),
        ]
        draw.polygon(pts, outline=color, fill=color)
    elif kind == "queue":
        # Horizontal buffer bars
        for idx, dy in enumerate([-0.55, 0.0, 0.55]):
            y0 = cy + dy * r - r * 0.16
            y1 = cy + dy * r + r * 0.16
            draw.rounded_rectangle([cx - r * 0.85, y0, cx + r * 0.85, y1], radius=max(2, int(r * 0.1)), outline=color, width=w)
    elif kind == "cdn":
        # Edge globe
        draw.ellipse([cx - r * 0.85, cy - r * 0.85, cx + r * 0.85, cy + r * 0.85], outline=color, width=w)
        draw.ellipse([cx - r * 0.4, cy - r * 0.85, cx + r * 0.4, cy + r * 0.85], outline=color, width=max(1, w - 1))
        draw.line([cx - r * 0.85, cy, cx + r * 0.85, cy], fill=color, width=max(1, w - 1))
    elif kind == "wallet":
        # Wallet / paycheck card
        draw.rounded_rectangle([cx - r * 0.9, cy - r * 0.65, cx + r * 0.9, cy + r * 0.65], radius=max(3, int(r * 0.2)), outline=color, width=w)
        draw.rounded_rectangle([cx + r * 0.15, cy - r * 0.2, cx + r * 0.9, cy + r * 0.2], radius=max(2, int(r * 0.1)), outline=color, width=w)
        draw.ellipse([cx + r * 0.35, cy - r * 0.08, cx + r * 0.51, cy + r * 0.08], fill=color)
    elif kind == "bank":
        # Classical bank pillars + roof
        draw.polygon([(cx, cy - r * 0.9), (cx - r * 0.9, cy - r * 0.35), (cx + r * 0.9, cy - r * 0.35)], outline=color, width=w)
        for px in [-0.55, 0.0, 0.55]:
            draw.line([cx + px * r, cy - r * 0.35, cx + px * r, cy + r * 0.65], fill=color, width=w)
        draw.line([cx - r * 0.9, cy + r * 0.72, cx + r * 0.9, cy + r * 0.72], fill=color, width=w)
    elif kind == "chart":
        # Rising growth trendline
        draw.line([cx - r * 0.85, cy + r * 0.75, cx + r * 0.85, cy + r * 0.75], fill=color, width=w)
        draw.line([cx - r * 0.85, cy - r * 0.75, cx - r * 0.85, cy + r * 0.75], fill=color, width=w)
        pts = [(cx - r * 0.65, cy + r * 0.4), (cx - r * 0.15, cy + r * 0.05), (cx + r * 0.2, cy + r * 0.2), (cx + r * 0.75, cy - r * 0.55)]
        draw.line(pts, fill=color, width=w)
        draw.ellipse([cx + r * 0.62, cy - r * 0.68, cx + r * 0.88, cy - r * 0.42], fill=color)
    else:
        # Server / microservice rack
        for dy in [-0.52, 0.0, 0.52]:
            y0 = cy + dy * r - r * 0.18
            y1 = cy + dy * r + r * 0.18
            draw.rounded_rectangle([cx - r * 0.85, y0, cx + r * 0.85, y1], radius=max(2, int(r * 0.1)), outline=color, width=w)
            draw.ellipse([cx + r * 0.45, cy + dy * r - r * 0.07, cx + r * 0.6, cy + dy * r + r * 0.07], fill=color)


def _draw_edge(
    draw: ImageDraw.ImageDraw,
    n1: dict[str, Any],
    n2: dict[str, Any],
    edge: dict[str, Any],
    cam: dict[str, float],
    t_beat: float,
    pop_progress: float,
    highlighted: bool,
) -> tuple[tuple[float, float], tuple[float, float]]:
    sx1, sy1 = _world_to_screen(float(n1["x"]), float(n1["y"]), cam)
    sx2, sy2 = _world_to_screen(float(n2["x"]), float(n2["y"]), cam)

    dx, dy = sx2 - sx1, sy2 - sy1
    length = math.hypot(dx, dy)
    if length < 1e-3:
        return (sx1, sy1), (sx2, sy2)

    ux, uy = dx / length, dy / length
    pad = 112.0 * cam["zoom"]
    p1 = (sx1 + ux * min(pad, length * 0.3), sy1 + uy * min(pad, length * 0.3))
    p2_full = (sx2 - ux * min(pad, length * 0.3), sy2 - uy * min(pad, length * 0.3))
    p2 = (
        p1[0] + (p2_full[0] - p1[0]) * pop_progress,
        p1[1] + (p2_full[1] - p1[1]) * pop_progress,
    )

    status = edge.get("status", "healthy")
    col = STATUS_COLORS.get(status, STATUS_COLORS["healthy"])
    if highlighted:
        col = (249, 115, 22)  # Swiss orange highlight
    width = max(2, int((5 if highlighted else 3.5) * cam["zoom"]))

    if edge.get("style") == "dashed":
        # Animated dashed line
        dash_len = 14.0 * cam["zoom"]
        gap_len = 10.0 * cam["zoom"]
        total = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        offset = (t_beat * 55.0 * cam["zoom"]) % (dash_len + gap_len)
        d = -offset
        while d < total:
            s = max(0.0, d)
            e = min(total, d + dash_len)
            if e > s:
                draw.line(
                    [(p1[0] + ux * s, p1[1] + uy * s), (p1[0] + ux * e, p1[1] + uy * e)],
                    fill=col,
                    width=width,
                )
            d += dash_len + gap_len
    else:
        draw.line([p1, p2], fill=col, width=width)

    # Arrowhead at p2
    if pop_progress > 0.75:
        ah = 14.0 * cam["zoom"]
        px, py = -uy, ux
        tip = p2
        left = (p2[0] - ux * ah + px * ah * 0.55, p2[1] - uy * ah + py * ah * 0.55)
        right = (p2[0] - ux * ah - px * ah * 0.55, p2[1] - uy * ah - py * ah * 0.55)
        draw.polygon([tip, left, right], fill=col)

    # Edge label pill
    label = edge.get("label", "")
    if label and pop_progress > 0.85:
        mx = (p1[0] + p2[0]) * 0.5
        my = (p1[1] + p2[1]) * 0.5 - 16.0 * cam["zoom"]
        font = FONTS.get(16 * cam["zoom"], bold=True, mono=True)
        bbox = draw.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        px_pad = 10 * cam["zoom"]
        py_pad = 4 * cam["zoom"]
        draw.rounded_rectangle(
            [mx - tw * 0.5 - px_pad, my - th * 0.5 - py_pad, mx + tw * 0.5 + px_pad, my + th * 0.5 + py_pad],
            radius=max(4, int(8 * cam["zoom"])),
            fill=(255, 255, 255),
            outline=col,
            width=max(1, int(1.5 * cam["zoom"])),
        )
        draw.text((mx - tw * 0.5, my - th * 0.5 - 2 * cam["zoom"]), label, font=font, fill=TEXT_PRIMARY)

    return p1, p2_full


def _draw_packets(
    draw: ImageDraw.ImageDraw,
    snap: BeatSnapshot,
    edge_endpoints: dict[str, tuple[tuple[float, float], tuple[float, float]]],
    cam: dict[str, float],
    t_beat: float,
) -> None:
    for pkt in snap.packets:
        eid = pkt.get("edge", "")
        if eid not in edge_endpoints:
            continue
        p1, p2 = edge_endpoints[eid]
        rate = float(pkt.get("rate", 1.2))
        count = max(1, int(pkt.get("count", 2)))
        fail_at = pkt.get("fail_at")  # float 0..1 where packet fails
        color_hex = pkt.get("color", "#2563EB").lstrip("#")
        base_col = tuple(int(color_hex[i : i + 2], 16) for i in (0, 2, 4)) if len(color_hex) == 6 else (37, 99, 235)
        pkt_label = pkt.get("label", "")

        for k in range(count):
            phase = (t_beat * rate + k / count) % 1.0
            failed_here = fail_at is not None and phase >= float(fail_at)
            draw_phase = min(phase, float(fail_at)) if fail_at is not None else phase

            x = p1[0] + (p2[0] - p1[0]) * draw_phase
            y = p1[1] + (p2[1] - p1[1]) * draw_phase
            r = max(5.0, 9.0 * cam["zoom"])

            if failed_here:
                col = (239, 68, 68)
                # Draw red X spark
                s = r * 1.15
                w = max(2, int(3 * cam["zoom"]))
                draw.line([(x - s, y - s), (x + s, y + s)], fill=col, width=w)
                draw.line([(x - s, y + s), (x + s, y - s)], fill=col, width=w)
            else:
                draw.ellipse([x - r * 1.4, y - r * 1.4, x + r * 1.4, y + r * 1.4], fill=(base_col[0], base_col[1], base_col[2], 60))
                draw.ellipse([x - r, y - r, x + r, y + r], fill=base_col, outline=(255, 255, 255), width=max(1, int(2 * cam["zoom"])))
                if pkt_label and k == 0:
                    f = FONTS.get(13 * cam["zoom"], bold=True, mono=True)
                    bb = draw.textbbox((0, 0), pkt_label, font=f)
                    tw = bb[2] - bb[0]
                    draw.text((x - tw * 0.5, y - r - 18 * cam["zoom"]), pkt_label, font=f, fill=base_col)


def _draw_node(
    draw: ImageDraw.ImageDraw,
    node: dict[str, Any],
    cam: dict[str, float],
    t_beat: float,
    pop_scale: float,
    highlighted: bool,
) -> None:
    sx, sy = _world_to_screen(float(node["x"]), float(node["y"]), cam)
    label_text = node.get("label", node["id"])
    sub = node.get("sublabel", "")
    label_font = FONTS.get(22 * cam["zoom"] * pop_scale, bold=True)
    sub_font = FONTS.get(15 * cam["zoom"] * pop_scale, bold=False, mono=True)
    lw = draw.textbbox((0, 0), label_text, font=label_font)[2]
    sw = draw.textbbox((0, 0), sub, font=sub_font)[2] if sub else 0

    min_w = 216.0 * cam["zoom"] * pop_scale
    w = max(min_w, max(lw, sw) + 94.0 * cam["zoom"] * pop_scale)
    h = 112.0 * cam["zoom"] * pop_scale
    if w < 10 or h < 10:
        return

    status = node.get("status", "healthy")
    accent = STATUS_COLORS.get(status, STATUS_COLORS["healthy"])
    if highlighted:
        accent = (249, 115, 22)

    x0, y0 = sx - w * 0.5, sy - h * 0.5
    x1, y1 = sx + w * 0.5, sy + h * 0.5
    rad = max(6, int(18 * cam["zoom"] * pop_scale))

    # Pulse ring for failed / stressed / highlighted nodes
    if status in ("failed", "stressed") or highlighted:
        pulse = 0.5 + 0.5 * math.sin(t_beat * 7.0)
        pad = (6.0 + 7.0 * pulse) * cam["zoom"]
        draw.rounded_rectangle(
            [x0 - pad, y0 - pad, x1 + pad, y1 + pad],
            radius=rad + int(pad * 0.5),
            outline=(accent[0], accent[1], accent[2], int(140 * (1.0 - 0.5 * pulse))),
            width=max(2, int(3 * cam["zoom"])),
        )

    # Soft shadow
    sh = 6 * cam["zoom"]
    draw.rounded_rectangle([x0, y0 + sh, x1, y1 + sh], radius=rad, fill=SHADOW_COLOR)

    # Card surface
    bg = (254, 242, 242) if status == "failed" else ((255, 251, 235) if status == "stressed" else CARD_BG)
    border_w = max(2, int((3.5 if (highlighted or status != "healthy") else 2.0) * cam["zoom"]))
    draw.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=bg, outline=accent, width=border_w)

    # Icon badge on left
    icon_r = 18.0 * cam["zoom"] * pop_scale
    icon_cx = x0 + 36.0 * cam["zoom"] * pop_scale
    icon_cy = sy
    _draw_node_icon(draw, node.get("kind", "server"), icon_cx, icon_cy, icon_r, accent)

    # Title + sublabel
    tx = x0 + 66.0 * cam["zoom"] * pop_scale
    draw.text((tx, sy - 22.0 * cam["zoom"] * pop_scale), label_text, font=label_font, fill=TEXT_PRIMARY)
    if sub:
        draw.text((tx, sy + 6.0 * cam["zoom"] * pop_scale), sub, font=sub_font, fill=TEXT_MUTED)

    # Optional status badge on top-right corner of node
    badge = node.get("badge")
    if not badge and status == "failed":
        badge = "503 DOWN"
    elif not badge and status == "stressed":
        badge = "HIGH LOAD"
    if badge:
        bf = FONTS.get(13 * cam["zoom"] * pop_scale, bold=True, mono=True)
        bb = draw.textbbox((0, 0), badge, font=bf)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        bx1 = x1 - 8 * cam["zoom"]
        bx0 = bx1 - bw - 14 * cam["zoom"]
        by0 = y0 - 12 * cam["zoom"]
        by1 = by0 + bh + 8 * cam["zoom"]
        draw.rounded_rectangle([bx0, by0, bx1, by1], radius=max(4, int(6 * cam["zoom"])), fill=accent)
        draw.text((bx0 + 7 * cam["zoom"], by0 + 3 * cam["zoom"]), badge, font=bf, fill=(255, 255, 255))


def _draw_hud(
    draw: ImageDraw.ImageDraw,
    snap: BeatSnapshot,
    beat_progress: float,
) -> None:
    # Top-left: Chapter pill + Callout card
    x, y = 48, 38
    if snap.chapter:
        cf = FONTS.get(18, bold=True, mono=True)
        bb = draw.textbbox((0, 0), snap.chapter.upper(), font=cf)
        cw = bb[2] - bb[0]
        draw.rounded_rectangle([x, y, x + cw + 28, y + 36], radius=10, fill=(17, 24, 39))
        draw.text((x + 14, y + 8), snap.chapter.upper(), font=cf, fill=(255, 255, 255))
        y += 48

    if snap.callout:
        tone = snap.callout.get("tone", "info")
        bg, border, fg = CALLOUT_TONES.get(tone, CALLOUT_TONES["info"])
        title = snap.callout.get("title", "")
        sub = snap.callout.get("subtitle", "")
        tf = FONTS.get(28, bold=True)
        sf = FONTS.get(19, bold=False)
        tw = draw.textbbox((0, 0), title, font=tf)[2] if title else 0
        sw = draw.textbbox((0, 0), sub, font=sf)[2] if sub else 0
        box_w = max(tw, sw, 260) + 44
        box_h = 54 + (32 if sub else 0)
        draw.rounded_rectangle([x, y, x + box_w, y + box_h], radius=14, fill=bg, outline=border, width=2)
        if title:
            draw.text((x + 22, y + 14), title, font=tf, fill=fg)
        if sub:
            draw.text((x + 22, y + 50), sub, font=sf, fill=TEXT_PRIMARY)

    # Top-right: Live Telemetry pill (auto-sized columns)
    if snap.telemetry:
        keys = list(snap.telemetry.keys())[:3]
        lf = FONTS.get(14, bold=True, mono=True)
        vf = FONTS.get(25, bold=True, mono=True)
        eased = ease_in_out_cubic(beat_progress)
        rendered_cols: list[tuple[str, str, int]] = []
        for k in keys:
            cur = snap.telemetry[k]
            prev = snap.prev_telemetry.get(k, cur)
            if isinstance(cur, (int, float)) and isinstance(prev, (int, float)):
                val = prev + (cur - prev) * eased
                val_str = f"{val:,.0f}" if isinstance(cur, int) and abs(cur - prev) >= 1 else f"{val:,.1f}"
            else:
                val_str = str(cur)
            kw = draw.textbbox((0, 0), k.upper(), font=lf)[2]
            vw = draw.textbbox((0, 0), val_str, font=vf)[2]
            rendered_cols.append((k, val_str, max(160, kw + 36, vw + 38)))

        box_w = sum(c[2] for c in rendered_cols) + 24
        tx0 = WIDTH - 48 - box_w
        ty0 = 38
        draw.rounded_rectangle([tx0, ty0, tx0 + box_w, ty0 + 82], radius=14, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
        cx = tx0 + 22
        for k, val_str, col_w in rendered_cols:
            draw.text((cx, ty0 + 14), k.upper(), font=lf, fill=TEXT_MUTED)
            val_col = (239, 68, 68) if ("err" in k.lower() and val_str not in ("0", "0.0", "0%")) else TEXT_PRIMARY
            draw.text((cx, ty0 + 38), val_str, font=vf, fill=val_col)
            cx += col_w


def _draw_overlay(draw: ImageDraw.ImageDraw, overlay: dict[str, Any] | None, t_beat: float) -> None:
    """Draws an inline deep-dive chart, bar comparison, or formula card in the bottom-left."""
    if not overlay:
        return
    anim = ease_in_out_cubic(min(1.0, t_beat / 0.55))
    otype = overlay.get("type", "formula")
    title = overlay.get("title", "")
    box_w = 460
    tf = FONTS.get(20, bold=True)
    lf = FONTS.get(16, bold=False, mono=True)
    vf = FONTS.get(16, bold=True, mono=True)

    if otype == "bars":
        items = overlay.get("items", [])[:4]
        box_h = 74 + len(items) * 48
        x0, y0 = 48, HEIGHT - 164 - box_h
        draw.rounded_rectangle([x0, y0 + 6, x0 + box_w, y0 + box_h + 6], radius=16, fill=SHADOW_COLOR)
        draw.rounded_rectangle([x0, y0, x0 + box_w, y0 + box_h], radius=16, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
        draw.text((x0 + 22, y0 + 18), title, font=tf, fill=TEXT_PRIMARY)
        max_val = max((float(it.get("value", 1)) for it in items), default=1.0) or 1.0
        for idx, it in enumerate(items):
            ry = y0 + 58 + idx * 48
            draw.text((x0 + 22, ry), str(it.get("label", "")), font=lf, fill=TEXT_MUTED)
            disp = str(it.get("display", it.get("value", "")))
            dw = draw.textbbox((0, 0), disp, font=vf)[2]
            draw.text((x0 + box_w - 22 - dw, ry), disp, font=vf, fill=TEXT_PRIMARY)
            bar_w = box_w - 44
            fill_w = max(8, int(bar_w * (float(it.get("value", 0)) / max_val) * anim))
            col = (249, 115, 22) if it.get("highlight") else ((239, 68, 68) if it.get("danger") else (37, 99, 235))
            draw.rounded_rectangle([x0 + 22, ry + 22, x0 + 22 + bar_w, ry + 34], radius=6, fill=(241, 245, 249))
            draw.rounded_rectangle([x0 + 22, ry + 22, x0 + 22 + fill_w, ry + 34], radius=6, fill=col)

    elif otype == "curve":
        pts = overlay.get("points", [])
        box_h = 240
        x0, y0 = 48, HEIGHT - 164 - box_h
        draw.rounded_rectangle([x0, y0 + 6, x0 + box_w, y0 + box_h + 6], radius=16, fill=SHADOW_COLOR)
        draw.rounded_rectangle([x0, y0, x0 + box_w, y0 + box_h], radius=16, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
        draw.text((x0 + 22, y0 + 16), title, font=tf, fill=TEXT_PRIMARY)
        if len(pts) >= 2:
            gx0, gy0, gx1, gy1 = x0 + 36, y0 + 58, x0 + box_w - 36, y0 + box_h - 44
            draw.line([(gx0, gy1), (gx1, gy1)], fill=(148, 163, 184), width=2)
            draw.line([(gx0, gy0), (gx0, gy1)], fill=(148, 163, 184), width=2)
            max_y = max((float(p["y"]) for p in pts), default=1.0) or 1.0
            coords = []
            for i, p in enumerate(pts):
                px = gx0 + (gx1 - gx0) * (i / (len(pts) - 1))
                py = gy1 - (gy1 - gy0) * (float(p["y"]) / max_y) * anim
                coords.append((px, py))
                xf = FONTS.get(13, bold=True, mono=True)
                lbl = str(p["x"])
                lw = draw.textbbox((0, 0), lbl, font=xf)[2]
                draw.text((px - lw * 0.5, gy1 + 8), lbl, font=xf, fill=TEXT_MUTED)
            draw.line(coords, fill=(16, 185, 129), width=4)
            for (px, py), p in zip(coords, pts):
                draw.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(16, 185, 129), outline=(255, 255, 255), width=2)
                if p.get("label"):
                    pf = FONTS.get(13, bold=True, mono=True)
                    lw = draw.textbbox((0, 0), str(p["label"]), font=pf)[2]
                    draw.text((px - lw * 0.5, py - 20), str(p["label"]), font=pf, fill=TEXT_PRIMARY)

    else:
        lines = overlay.get("lines", [])[:5]
        box_h = 72 + len(lines) * 32
        x0, y0 = 48, HEIGHT - 164 - box_h
        draw.rounded_rectangle([x0, y0 + 6, x0 + box_w, y0 + box_h + 6], radius=16, fill=SHADOW_COLOR)
        draw.rounded_rectangle([x0, y0, x0 + box_w, y0 + box_h], radius=16, fill=(17, 24, 39), outline=(51, 65, 85), width=2)
        draw.text((x0 + 22, y0 + 18), title, font=tf, fill=(255, 255, 255))
        for idx, line in enumerate(lines):
            draw.text((x0 + 22, y0 + 56 + idx * 32), str(line), font=lf, fill=(110, 231, 183))


def _draw_chapter_slate(draw: ImageDraw.ImageDraw, chapter: str, t_beat: float) -> None:
    """Renders a sleek animated chapter title slate during the first 1.05s of a new chapter."""
    slate_dur = 1.05
    if not chapter or t_beat >= slate_dur:
        return
    if t_beat < 0.2:
        alpha = ease_in_out_cubic(t_beat / 0.2)
    elif t_beat > slate_dur - 0.25:
        alpha = ease_in_out_cubic((slate_dur - t_beat) / 0.25)
    else:
        alpha = 1.0

    a_bg = int(235 * alpha)
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=(15, 23, 42, a_bg))
    tf = FONTS.get(54, bold=True)
    sf = FONTS.get(20, bold=True, mono=True)
    tag = "CHAPTER"
    tw = draw.textbbox((0, 0), chapter, font=tf)[2]
    sw = draw.textbbox((0, 0), tag, font=sf)[2]
    a_fg = int(255 * alpha)
    draw.text(((WIDTH - sw) * 0.5, HEIGHT * 0.5 - 64), tag, font=sf, fill=(249, 115, 22, a_fg))
    draw.text(((WIDTH - tw) * 0.5, HEIGHT * 0.5 - 24), chapter, font=tf, fill=(255, 255, 255, a_fg))


def _draw_caption(draw: ImageDraw.ImageDraw, cap_state: dict[str, Any] | None) -> None:
    if not cap_state or not cap_state.get("words"):
        return
    words = cap_state["words"]
    active = cap_state["active_idx"]
    font = FONTS.get(42, bold=True)
    gap = 16
    widths = [draw.textbbox((0, 0), w, font=font)[2] for w in words]
    total_w = sum(widths) + gap * (len(words) - 1)
    pill_w = total_w + 64
    pill_h = 74
    px0 = (WIDTH - pill_w) * 0.5
    py0 = HEIGHT - 54 - pill_h
    draw.rounded_rectangle([px0, py0, px0 + pill_w, py0 + pill_h], radius=18, fill=(17, 24, 39, 232))

    cx = px0 + 32
    cy = py0 + 13
    for i, w in enumerate(words):
        col = (255, 230, 0) if i == active else (255, 255, 255)
        draw.text((cx, cy), w, font=font, fill=col)
        cx += widths[i] + gap


def _draw_fullscreen_cutaway(draw: ImageDraw.ImageDraw, fs: dict[str, Any], t_beat: float) -> None:
    """Renders a bold full-screen 1920x1080 cutaway scene (preserving Home Canvas in state)."""
    ftype = fs.get("type", "big_bars")
    eyebrow = fs.get("eyebrow", "DEEP DIVE").upper()
    headline = fs.get("headline", "")
    sublabel = fs.get("sublabel", "")
    anim = ease_in_out_cubic(min(1.0, t_beat / 0.65))

    is_dark = ftype == "big_checklist"
    bg = (15, 23, 42) if is_dark else (248, 250, 252)
    grid_col = (30, 41, 59) if is_dark else (232, 237, 245)
    fg = (255, 255, 255) if is_dark else TEXT_PRIMARY
    muted = (148, 163, 184) if is_dark else TEXT_MUTED

    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=bg)
    for gx in range(0, WIDTH, 80):
        draw.line([(gx, 0), (gx, HEIGHT)], fill=grid_col, width=1)
    for gy in range(0, HEIGHT, 80):
        draw.line([(0, gy), (WIDTH, gy)], fill=grid_col, width=1)

    # Left column: Eyebrow + Big Headline + Sublabel
    lx, ly = 110, 250
    ef = FONTS.get(20, bold=True, mono=True)
    ew = draw.textbbox((0, 0), eyebrow, font=ef)[2]
    draw.rounded_rectangle([lx, ly, lx + ew + 28, ly + 40], radius=10, fill=(249, 115, 22))
    draw.text((lx + 14, ly + 9), eyebrow, font=ef, fill=(255, 255, 255))

    hf = FONTS.get(64, bold=True)
    words = headline.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textbbox((0, 0), test, font=hf)[2] <= 620:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    hy = ly + 68
    for ln in lines[:3]:
        draw.text((lx, hy), ln, font=hf, fill=fg)
        hy += 76

    if sublabel:
        sf = FONTS.get(24, bold=False, mono=True)
        draw.text((lx, hy + 18), sublabel, font=sf, fill=muted)

    # Right column card area
    rx0, ry0, rx1, ry1 = 800, 170, 1810, 860
    card_bg = (30, 41, 59) if is_dark else (255, 255, 255)
    card_border = (51, 65, 85) if is_dark else (203, 213, 225)
    if not is_dark:
        draw.rounded_rectangle([rx0, ry0 + 10, rx1, ry1 + 10], radius=28, fill=SHADOW_COLOR)
    draw.rounded_rectangle([rx0, ry0, rx1, ry1], radius=28, fill=card_bg, outline=card_border, width=2)

    if ftype == "big_bars":
        items = fs.get("items", [])[:4]
        max_v = max((float(it.get("value", 1)) for it in items), default=1.0) or 1.0
        lf = FONTS.get(26, bold=True)
        vf = FONTS.get(28, bold=True, mono=True)
        row_h = 135
        start_y = ry0 + 72
        for idx, it in enumerate(items):
            y = start_y + idx * row_h
            draw.text((rx0 + 54, y), str(it.get("label", "")), font=lf, fill=fg)
            disp = str(it.get("display", it.get("value", "")))
            dw = draw.textbbox((0, 0), disp, font=vf)[2]
            draw.text((rx1 - 54 - dw, y), disp, font=vf, fill=fg)
            bw = (rx1 - rx0) - 108
            fw = max(14, int(bw * (float(it.get("value", 0)) / max_v) * anim))
            col = (249, 115, 22) if it.get("highlight") else ((239, 68, 68) if it.get("danger") else (37, 99, 235))
            draw.rounded_rectangle([rx0 + 54, y + 44, rx0 + 54 + bw, y + 74], radius=15, fill=(241, 245, 249))
            draw.rounded_rectangle([rx0 + 54, y + 44, rx0 + 54 + fw, y + 74], radius=15, fill=col)

    elif ftype == "big_curve":
        pts = fs.get("points", [])
        if len(pts) >= 2:
            gx0, gy0, gx1, gy1 = rx0 + 110, ry0 + 90, rx1 - 80, ry1 - 100
            # Y-axis gridlines & labels
            max_y = max((float(p["y"]) for p in pts), default=1.0) or 1.0
            yf = FONTS.get(18, bold=True, mono=True)
            for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
                gy = gy1 - (gy1 - gy0) * frac
                draw.line([(gx0, gy), (gx1, gy)], fill=(226, 232, 240), width=1)
                yv = max_y * frac
                ylbl = f"${yv:,.0f}K" if yv < 1000 else f"${yv/1000:.1f}M"
                if frac == 0:
                    ylbl = "$0"
                yw = draw.textbbox((0, 0), ylbl, font=yf)[2]
                draw.text((gx0 - 16 - yw, gy - 10), ylbl, font=yf, fill=muted)
            draw.line([(gx0, gy1), (gx1, gy1)], fill=(100, 116, 139), width=3)
            draw.line([(gx0, gy0), (gx0, gy1)], fill=(100, 116, 139), width=3)
            coords = []
            for i, p in enumerate(pts):
                px = gx0 + (gx1 - gx0) * (i / (len(pts) - 1))
                py = gy1 - (gy1 - gy0) * (float(p["y"]) / max_y) * anim
                coords.append((px, py))
                xlbl = str(p["x"])
                xw = draw.textbbox((0, 0), xlbl, font=yf)[2]
                draw.text((px - xw * 0.5, gy1 + 18), xlbl, font=yf, fill=fg)
            draw.line(coords, fill=(16, 185, 129), width=7)
            for (px, py), p in zip(coords, pts):
                draw.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(16, 185, 129), outline=(255, 255, 255), width=3)
                if p.get("label"):
                    pf = FONTS.get(22, bold=True, mono=True)
                    lw = draw.textbbox((0, 0), str(p["label"]), font=pf)[2]
                    draw.text((px - lw * 0.5, py - 38), str(p["label"]), font=pf, fill=fg)

    elif ftype == "big_odometer":
        target = float(fs.get("target", 100))
        val = target * anim
        prefix = fs.get("prefix", "")
        suffix = fs.get("suffix", "")
        decimals = int(fs.get("decimals", 0))
        val_str = f"{prefix}{val:,.{decimals}f}{suffix}"
        metric_lbl = fs.get("metric_label", "KEY METRIC").upper()
        of = FONTS.get(112, bold=True, mono=True)
        mf = FONTS.get(22, bold=True, mono=True)
        ow = draw.textbbox((0, 0), val_str, font=of)[2]
        mw = draw.textbbox((0, 0), metric_lbl, font=mf)[2]
        cx = (rx0 + rx1) * 0.5
        cy = (ry0 + ry1) * 0.5
        draw.text((cx - mw * 0.5, cy - 95), metric_lbl, font=mf, fill=(249, 115, 22))
        draw.text((cx - ow * 0.5, cy - 45), val_str, font=of, fill=fg)

    elif ftype == "big_cutaway":
        left_title = fs.get("from_title", "BEFORE")
        left_val = fs.get("from_val", "")
        right_title = fs.get("to_title", "AFTER")
        right_val = fs.get("to_val", "")
        mid_x = (rx0 + rx1) * 0.5
        cy = (ry0 + ry1) * 0.5
        # Left box (muted/danger)
        draw.rounded_rectangle([rx0 + 48, cy - 150, mid_x - 36, cy + 150], radius=22, fill=(254, 242, 242), outline=(239, 68, 68), width=3)
        # Right box (emerald/success)
        draw.rounded_rectangle([mid_x + 36, cy - 150, rx1 - 48, cy + 150], radius=22, fill=(236, 253, 245), outline=(16, 185, 129), width=3)
        tf = FONTS.get(22, bold=True, mono=True)
        vf = FONTS.get(46, bold=True)
        draw.text((rx0 + 82, cy - 95), left_title.upper(), font=tf, fill=(185, 28, 28))
        draw.text((rx0 + 82, cy - 20), left_val, font=vf, fill=TEXT_PRIMARY)
        draw.text((mid_x + 70, cy - 95), right_title.upper(), font=tf, fill=(4, 120, 87))
        draw.text((mid_x + 70, cy - 20), right_val, font=vf, fill=TEXT_PRIMARY)
        # Arrow
        draw.line([(mid_x - 24, cy), (mid_x + 24, cy)], fill=(249, 115, 22), width=6)
        draw.polygon([(mid_x + 28, cy), (mid_x + 8, cy - 14), (mid_x + 8, cy + 14)], fill=(249, 115, 22))

    elif ftype == "big_checklist":
        items = fs.get("items", [])[:5]
        cf = FONTS.get(30, bold=True)
        start_y = ry0 + 84
        for idx, item in enumerate(items):
            y = start_y + idx * 116
            active = anim >= (idx / max(1, len(items)))
            col = (16, 185, 129) if active else (71, 85, 105)
            draw.ellipse([rx0 + 56, y, rx0 + 104, y + 48], fill=col)
            nf = FONTS.get(24, bold=True, mono=True)
            draw.text((rx0 + 73, y + 10), str(idx + 1), font=nf, fill=(255, 255, 255))
            draw.text((rx0 + 132, y + 6), str(item), font=cf, fill=(255, 255, 255) if active else (148, 163, 184))


def render_canvas_frame(
    snap: BeatSnapshot,
    t_beat: float,
    beat_duration: float,
    cap_state: dict[str, Any] | None = None,
) -> Image.Image:
    """Renders a single 1920x1080 RGB frame for the given beat & local timestamp."""
    beat_progress = max(0.0, min(1.0, t_beat / max(0.01, beat_duration)))
    cam_t = ease_in_out_cubic(min(1.0, t_beat / min(1.1, max(0.35, beat_duration * 0.55))))
    cam = {
        "cx": snap.prev_camera["cx"] + (snap.camera["cx"] - snap.prev_camera["cx"]) * cam_t,
        "cy": snap.prev_camera["cy"] + (snap.camera["cy"] - snap.prev_camera["cy"]) * cam_t,
        "zoom": snap.prev_camera["zoom"] + (snap.camera["zoom"] - snap.prev_camera["zoom"]) * cam_t,
    }

    img = Image.new("RGBA", (WIDTH, HEIGHT), BG_COLOR + (255,))
    draw = ImageDraw.Draw(img, "RGBA")

    if snap.fullscreen:
        _draw_fullscreen_cutaway(draw, snap.fullscreen, t_beat)
    else:
        _draw_grid(draw, cam)

        # Edges first
        edge_endpoints: dict[str, tuple[tuple[float, float], tuple[float, float]]] = {}
        for eid, edge in snap.edges.items():
            n1 = snap.nodes.get(edge["from"])
            n2 = snap.nodes.get(edge["to"])
            if not n1 or not n2:
                continue
            is_new = eid in snap.newly_added_edges
            pop = ease_in_out_cubic(min(1.0, t_beat / 0.45)) if is_new else 1.0
            p1, p2 = _draw_edge(
                draw,
                n1,
                n2,
                edge,
                cam,
                t_beat,
                pop_progress=pop,
                highlighted=(eid in snap.highlight_edges),
            )
            edge_endpoints[eid] = (p1, p2)

        # Animated traffic packets (drawn before edge labels/nodes for clean legibility)
        _draw_packets(draw, snap, edge_endpoints, cam, t_beat)

        # Edge labels on top of packets
        for eid, edge in snap.edges.items():
            if eid not in edge_endpoints:
                continue
            label = edge.get("label", "")
            if not label:
                continue
            is_new = eid in snap.newly_added_edges
            pop = ease_in_out_cubic(min(1.0, t_beat / 0.45)) if is_new else 1.0
            if pop <= 0.85:
                continue
            p1, p2 = edge_endpoints[eid]
            col = (249, 115, 22) if (eid in snap.highlight_edges) else STATUS_COLORS.get(edge.get("status", "healthy"), STATUS_COLORS["healthy"])
            mx = (p1[0] + p2[0]) * 0.5
            my = (p1[1] + p2[1]) * 0.5 - 16.0 * cam["zoom"]
            font = FONTS.get(16 * cam["zoom"], bold=True, mono=True)
            bbox = draw.textbbox((0, 0), label, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            px_pad, py_pad = 10 * cam["zoom"], 4 * cam["zoom"]
            draw.rounded_rectangle(
                [mx - tw * 0.5 - px_pad, my - th * 0.5 - py_pad, mx + tw * 0.5 + px_pad, my + th * 0.5 + py_pad],
                radius=max(4, int(8 * cam["zoom"])),
                fill=(255, 255, 255),
                outline=col,
                width=max(1, int(1.5 * cam["zoom"])),
            )
            draw.text((mx - tw * 0.5, my - th * 0.5 - 2 * cam["zoom"]), label, font=font, fill=TEXT_PRIMARY)

        # Nodes on top of edges & packets
        for nid, node in snap.nodes.items():
            is_new = nid in snap.newly_added_nodes
            pop_scale = ease_out_back(min(1.0, t_beat / 0.45)) if is_new else 1.0
            _draw_node(
                draw,
                node,
                cam,
                t_beat,
                pop_scale=max(0.05, pop_scale),
                highlighted=(nid in snap.highlight_nodes),
            )

        _draw_hud(draw, snap, beat_progress)
        _draw_overlay(draw, snap.overlay, t_beat)

    if snap.is_chapter_start:
        _draw_chapter_slate(draw, snap.chapter, t_beat)
    _draw_caption(draw, cap_state)

    return img.convert("RGB")

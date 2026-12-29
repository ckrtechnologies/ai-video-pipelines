"""
Pure-Python Pillow 9:16 Dark Diorama Motion-Graphics Renderer (1080x1920).

3-Zone Vertical Layout (no talking head):
- Top (~18%): Centered yellow/gold kinetic word-highlighted captions on dark stage
- Middle (~62%): Tactile dark diorama stage (shelf / desk / dark_grid) with
  photo_card, callout, checklist, tally, and comparison motion-graphics cards
- Bottom (~20%): Animated metric/price tally pill + beat progress indicator
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

WIDTH = 1080
HEIGHT = 1920

BG_DARK = (12, 13, 18)
BG_CARD = (24, 27, 36)
BG_CARD_ALT = (32, 36, 48)
BORDER_SUBTLE = (56, 62, 82)
GOLD = (250, 204, 21)
AMBER = (245, 158, 11)
WHITE = (248, 250, 252)
MUTED = (148, 163, 184)
PURPLE = (168, 85, 247)
GREEN = (34, 197, 94)
RED = (239, 68, 68)
BLUE = (59, 130, 246)


def _load_font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    if mono:
        candidates = [
            "/System/Library/Fonts/Menlo.ttc",
            "/System/Library/Fonts/SFNSMono.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        ]
    else:
        candidates = [
            "/System/Library/Fonts/HelveticaNeue.ttc",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for p in candidates:
        if Path(p).exists():
            try:
                idx = 1 if (bold and p.endswith(".ttc") and "Helvetica" in p) else 0
                return ImageFont.truetype(p, size=max(12, int(size)), index=idx)
            except Exception:
                try:
                    return ImageFont.truetype(p, size=max(12, int(size)))
                except Exception:
                    continue
    return ImageFont.load_default()


class _FontBox:
    def __init__(self) -> None:
        self._c: dict[tuple[int, bool, bool], ImageFont.FreeTypeFont] = {}

    def get(self, size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
        k = (max(12, int(size)), bold, mono)
        if k not in self._c:
            self._c[k] = _load_font(*k)
        return self._c[k]


FONTS = _FontBox()


def _clamp01(t: float) -> float:
    return max(0.0, min(1.0, t))


def _ease_out(t: float) -> float:
    t = _clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def _ease_out_back(t: float) -> float:
    t = _clamp01(t)
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def _draw_stage_bg(draw: ImageDraw.ImageDraw, scene_bg: str, t_beat: float) -> None:
    """Draws dark shelf / desk / grid diorama backdrop."""
    # Subtle studio glow behind middle stage
    pulse = int(8 * math.sin(t_beat * 2.5))
    draw.ellipse([140 - pulse, 480 - pulse, WIDTH - 140 + pulse, 1340 + pulse], fill=(22, 26, 38))

    if scene_bg == "shelf":
        # Dark warehouse shelves in background
        for sy in (520, 790, 1060):
            draw.rectangle([60, sy, WIDTH - 60, sy + 14], fill=(30, 34, 46))
            for bx in range(110, WIDTH - 190, 210):
                bh = 115 + ((bx * 7) % 45)
                draw.rounded_rectangle([bx, sy - bh, bx + 150, sy], radius=8, fill=(24, 28, 38), outline=(42, 48, 64), width=2)
        # Foreground desk surface
        draw.rectangle([0, 1380, WIDTH, 1460], fill=(34, 38, 50))
        draw.line([(0, 1380), (WIDTH, 1380)], fill=(71, 85, 105), width=4)
    elif scene_bg == "desk":
        # Warm dark desk + subtle string lights
        for lx in range(90, WIDTH - 60, 130):
            ly = 1390 + int(math.sin(lx * 0.03) * 14)
            draw.ellipse([lx - 10, ly - 10, lx + 10, ly + 10], fill=(250, 204, 21, 90))
        draw.rectangle([40, 1320, WIDTH - 40, 1370], fill=(38, 33, 30), outline=(82, 72, 64), width=3)
    else:  # dark_grid
        dx = int(t_beat * 18) % 60
        for gx in range(dx, WIDTH, 60):
            draw.line([(gx, 360), (gx, 1480)], fill=(26, 30, 42), width=2)
        for gy in range(360, 1480, 60):
            draw.line([(0, gy), (WIDTH, gy)], fill=(26, 30, 42), width=2)


def _draw_top_captions(draw: ImageDraw.ImageDraw, cap_state: dict[str, Any] | None, headline: str) -> None:
    """Top zone (y=70..330): Yellow monospace kinetic captions (cCuWtTCnpsc style)."""
    if cap_state and cap_state.get("words"):
        words = [w.upper() for w in cap_state["words"]]
        active = cap_state["active_idx"]
    elif headline:
        words = headline.upper().split()[:4]
        active = 0
    else:
        return

    font = FONTS.get(64, bold=True, mono=True)
    gap = 24
    widths = [draw.textbbox((0, 0), w, font=font)[2] for w in words]
    total_w = sum(widths) + gap * (len(words) - 1)
    # Wrap to 2 lines if wider than 940px
    if total_w > 940 and len(words) > 2:
        mid = len(words) // 2
        lines = [(words[:mid], range(0, mid)), (words[mid:], range(mid, len(words)))]
    else:
        lines = [(words, range(0, len(words)))]

    y_start = 145 if len(lines) == 1 else 115
    for row_i, (row_words, idxs) in enumerate(lines):
        rw = [draw.textbbox((0, 0), w, font=font)[2] for w in row_words]
        cx = (WIDTH - (sum(rw) + gap * (len(row_words) - 1))) * 0.5
        cy = y_start + row_i * 86
        for j, (w, g_idx) in enumerate(zip(row_words, idxs)):
            col = GOLD if g_idx == active else WHITE
            if g_idx == active:
                draw.rounded_rectangle([cx - 14, cy - 8, cx + rw[j] + 14, cy + 74], radius=14, fill=(48, 38, 12), outline=GOLD, width=3)
            draw.text((cx, cy), w, font=font, fill=col)
            cx += rw[j] + gap


def _draw_stamp(draw: ImageDraw.ImageDraw, text: str, cx: float, cy: float, t_beat: float) -> None:
    if not text:
        return
    pop = _ease_out_back((t_beat - 0.25) / 0.35)
    if pop <= 0.05:
        return
    f = FONTS.get(38, bold=True, mono=True)
    tw = draw.textbbox((0, 0), text.upper(), font=f)[2]
    bw, bh = tw + 44, 62
    is_warn = any(k in text.upper() for k in ("SCAM", "FAKE", "DANGER", "OLD", "TRAP", "BAD"))
    col = RED if is_warn else GREEN
    y = cy - (1.0 - pop) * 40
    draw.rounded_rectangle([cx - bw * 0.5, y - bh * 0.5, cx + bw * 0.5, y + bh * 0.5], radius=12, fill=(18, 20, 28), outline=col, width=5)
    draw.text((cx - tw * 0.5, y - 22), text.upper(), font=f, fill=col)


def _draw_middle_diorama(
    img: Image.Image,
    draw: ImageDraw.ImageDraw,
    beat: dict[str, Any],
    t_beat: float,
    photo_img: Image.Image | None = None,
) -> None:
    mode = str(beat.get("visual_mode", "photo_card")).lower()
    headline = str(beat.get("headline", ""))
    callout = str(beat.get("callout_label", ""))
    stamp = str(beat.get("stamp", ""))
    enter = _ease_out_back(t_beat / 0.45)
    float_y = math.sin(t_beat * 2.8) * 8.0

    # Stage title pill
    if headline:
        hf = FONTS.get(46, bold=True)
        hw = draw.textbbox((0, 0), headline, font=hf)[2]
        hy = 395 + (1.0 - _ease_out(t_beat / 0.35)) * 22
        draw.text(((WIDTH - hw) * 0.5, hy), headline, font=hf, fill=WHITE)

    card_x0, card_y0, card_x1, card_y1 = 95, 500 + float_y + (1.0 - enter) * 60, WIDTH - 95, 1310 + float_y + (1.0 - enter) * 60

    if mode == "checklist":
        # Telegram / App dark checklist card (like frame_32.jpg)
        draw.rounded_rectangle([card_x0, card_y0, card_x1, card_y1], radius=32, fill=BG_CARD, outline=BORDER_SUBTLE, width=4)
        # Header bar
        draw.rounded_rectangle([card_x0, card_y0, card_x1, card_y0 + 96], radius=32, fill=BG_CARD_ALT)
        tf = FONTS.get(36, bold=True)
        draw.text((card_x0 + 44, card_y0 + 28), headline or "Checklist", font=tf, fill=WHITE)

        raw_items = beat.get("items")
        if not raw_items:
            parts = [p.strip() for p in str(beat.get("narration", "")).replace(",", ".").split(".") if p.strip()]
            raw_items = [{"label": p[:34], "status": "ok"} for p in parts[:3]] or [{"label": headline or str(beat.get("sublabel", "")), "status": "ok"}]
        items = raw_items
        rf = FONTS.get(34, bold=True)
        for idx, it in enumerate(items[:5]):
            prog = _ease_out((t_beat - idx * 0.16) / 0.35)
            if prog <= 0.02:
                continue
            ry = card_y0 + 135 + idx * 128
            rx_off = (1.0 - prog) * 60
            lbl = str(it.get("label", it) if isinstance(it, dict) else it)
            st = str(it.get("status", "ok") if isinstance(it, dict) else "ok")
            is_ok = st != "warn"
            badge_col = GREEN if is_ok else RED
            draw.rounded_rectangle([card_x0 + 36 + rx_off, ry, card_x1 - 36 + rx_off, ry + 102], radius=20, fill=(18, 20, 28), outline=BORDER_SUBTLE, width=3)
            bx0, by0 = card_x0 + 58 + rx_off, ry + 23
            draw.rounded_rectangle([bx0, by0, bx0 + 56, by0 + 56], radius=14, fill=badge_col)
            if is_ok:
                draw.line([(bx0 + 13, by0 + 29), (bx0 + 24, by0 + 41), (bx0 + 44, by0 + 16)], fill=BG_DARK, width=6, joint="curve")
            else:
                draw.text((bx0 + 20, by0 + 6), "!", font=FONTS.get(38, bold=True), fill=BG_DARK)
            draw.text((card_x0 + 140 + rx_off, ry + 32), lbl[:34], font=rf, fill=WHITE)

    elif mode == "tally":
        # Itemized breakdown rows + running total bar
        draw.rounded_rectangle([card_x0, card_y0, card_x1, card_y1], radius=32, fill=BG_CARD, outline=BORDER_SUBTLE, width=4)
        raw_items = beat.get("items")
        if not raw_items:
            parts = [p.strip() for p in str(beat.get("narration", "")).replace(",", ".").split(".") if p.strip()]
            raw_items = [{"label": p[:24], "value": ""} for p in parts[:4]] or [{"label": headline or "", "value": str(beat.get("tally_value", ""))}]
        items = raw_items
        lf = FONTS.get(34, bold=True)
        vf = FONTS.get(36, bold=True, mono=True)
        for idx, it in enumerate(items[:5]):
            prog = _ease_out((t_beat - idx * 0.14) / 0.35)
            if prog <= 0.02:
                continue
            ry = card_y0 + 48 + idx * 136
            lbl = str(it.get("label", it) if isinstance(it, dict) else it)
            val = str(it.get("value", "") if isinstance(it, dict) else "")
            draw.rounded_rectangle([card_x0 + 36, ry, card_x1 - 36, ry + 110], radius=20, fill=BG_CARD_ALT, outline=BORDER_SUBTLE, width=2)
            draw.text((card_x0 + 64, ry + 34), lbl[:24], font=lf, fill=WHITE)
            vw = draw.textbbox((0, 0), val, font=vf)[2]
            draw.text((card_x1 - 64 - vw, ry + 32), val, font=vf, fill=GOLD)

    elif mode == "comparison":
        raw_items = beat.get("items") or []
        left = beat.get("left") or (
            {"title": str(raw_items[0].get("label", "")) if isinstance(raw_items[0], dict) else str(raw_items[0]),
             "value": str(raw_items[0].get("value", "")) if isinstance(raw_items[0], dict) else "", "bad": True}
            if len(raw_items) >= 1
            else {"title": headline, "value": str(beat.get("sublabel", "")), "bad": True}
        )
        right = beat.get("right") or (
            {"title": str(raw_items[1].get("label", "")) if isinstance(raw_items[1], dict) else str(raw_items[1]),
             "value": str(raw_items[1].get("value", "")) if isinstance(raw_items[1], dict) else "", "bad": False}
            if len(raw_items) >= 2
            else {"title": str(beat.get("tally_label", "")), "value": str(beat.get("tally_value", "")), "bad": False}
        )
        mid_x = WIDTH // 2
        for side_i, (x0, x1, data) in enumerate([(85, mid_x - 18, left), (mid_x + 18, WIDTH - 85, right)]):
            prog = _ease_out((t_beat - side_i * 0.15) / 0.40)
            col = RED if data.get("bad") else GREEN
            y_off = (1.0 - prog) * 50
            draw.rounded_rectangle([x0, card_y0 + 40 + y_off, x1, card_y1 - 40 + y_off], radius=28, fill=BG_CARD, outline=col, width=5)
            tf = FONTS.get(36, bold=True)
            vf = FONTS.get(58, bold=True, mono=True)
            t_str = str(data.get("title", ""))[:18]
            v_str = str(data.get("value", ""))[:14]
            tw = draw.textbbox((0, 0), t_str, font=tf)[2]
            vw = draw.textbbox((0, 0), v_str, font=vf)[2]
            cx_card = (x0 + x1) * 0.5
            draw.text((cx_card - tw * 0.5, card_y0 + 180 + y_off), t_str, font=tf, fill=MUTED)
            draw.text((cx_card - vw * 0.5, card_y0 + 300 + y_off), v_str, font=vf, fill=col)

    else:
        # "photo_card" or "callout": Framed dark visual card + optional photo + purple callout box
        draw.rounded_rectangle([card_x0, card_y0, card_x1, card_y1], radius=32, fill=BG_CARD, outline=BLUE if mode == "photo_card" else PURPLE, width=6)
        inner_x0, inner_y0, inner_x1, inner_y1 = int(card_x0 + 26), int(card_y0 + 26), int(card_x1 - 26), int(card_y1 - 26)
        iw, ih = inner_x1 - inner_x0, inner_y1 - inner_y0
        if photo_img is not None:
            # Smooth slow Ken-Burns zoom inside frame
            zoom = 1.0 + 0.08 * _ease_out(t_beat / 3.0)
            zw, zh = int(iw * zoom), int(ih * zoom)
            resized = photo_img.resize((zw, zh), Image.Resampling.LANCZOS)
            cx_c, cy_c = (zw - iw) // 2, (zh - ih) // 2
            cropped = resized.crop((cx_c, cy_c, cx_c + iw, cy_c + ih))
            img.paste(cropped, (inner_x0, inner_y0))
        else:
            # Clean hardware/blueprint circuit placeholder graphic
            draw.rounded_rectangle([inner_x0, inner_y0, inner_x1, inner_y1], radius=22, fill=(18, 22, 32))
            for k in range(6):
                ly = inner_y0 + 90 + k * 105
                draw.line([(inner_x0 + 60, ly), (inner_x1 - 60, ly)], fill=(38, 46, 68), width=4)
                draw.ellipse([inner_x0 + 100 + (k * 90) % 520, ly - 12, inner_x0 + 124 + (k * 90) % 520, ly + 12], fill=PURPLE)

        if mode == "callout" or callout:
            # Glowing purple callout box + pointer label (like frame_20.jpg)
            bx0, by0, bx1, by1 = inner_x0 + 120, inner_y0 + 160, inner_x1 - 120, inner_y1 - 140
            pulse = int(4 * math.sin(t_beat * 5))
            draw.rounded_rectangle([bx0 - pulse, by0 - pulse, bx1 + pulse, by1 + pulse], radius=18, outline=PURPLE, width=6)
            if callout:
                cf = FONTS.get(40, bold=True, mono=True)
                cw = draw.textbbox((0, 0), callout.upper(), font=cf)[2]
                draw.rounded_rectangle([bx0, by0 - 84, bx0 + cw + 48, by0 - 16], radius=14, fill=PURPLE)
                draw.text((bx0 + 24, by0 - 72), callout.upper(), font=cf, fill=WHITE)

    if stamp:
        _draw_stamp(draw, stamp, WIDTH - 230, card_y0 + 40, t_beat)


def _draw_bottom_tally(draw: ImageDraw.ImageDraw, beat: dict[str, Any], t_beat: float, beat_duration: float) -> None:
    """Bottom zone (y=1520..1850): Animated metric/tally pill & progress bar."""
    lbl = str(beat.get("tally_label", "") or beat.get("sublabel", "")).strip()
    val = str(beat.get("tally_value", "") or beat.get("metric", "")).strip()
    if lbl or val:
        pop = _ease_out_back(t_beat / 0.45)
        y0 = 1560 + (1.0 - pop) * 35
        draw.rounded_rectangle([120, y0, WIDTH - 120, y0 + 165], radius=28, fill=BG_CARD, outline=AMBER, width=4)
        if lbl:
            lf = FONTS.get(30, bold=True)
            lw = draw.textbbox((0, 0), lbl.upper(), font=lf)[2]
            draw.text(((WIDTH - lw) * 0.5, y0 + 24), lbl.upper(), font=lf, fill=MUTED)
        if val:
            vf = FONTS.get(64, bold=True, mono=True)
            vw = draw.textbbox((0, 0), val, font=vf)[2]
            draw.text(((WIDTH - vw) * 0.5, y0 + 70), val, font=vf, fill=GOLD)

    # Bottom beat progress bar
    prog = _clamp01(t_beat / max(0.5, beat_duration))
    draw.rounded_rectangle([120, 1810, WIDTH - 120, 1824], radius=7, fill=(30, 34, 46))
    pw = max(14, int((WIDTH - 240) * prog))
    draw.rounded_rectangle([120, 1810, 120 + pw, 1824], radius=7, fill=GOLD)


def render_diorama_frame(
    beat: dict[str, Any],
    t_beat: float,
    beat_duration: float,
    cap_state: dict[str, Any] | None = None,
    photo_img: Image.Image | None = None,
) -> Image.Image:
    """Renders one 1080x1920 faceless dark diorama motion-graphics frame."""
    img = Image.new("RGBA", (WIDTH, HEIGHT), BG_DARK + (255,))
    draw = ImageDraw.Draw(img, "RGBA")

    _draw_stage_bg(draw, str(beat.get("scene_bg", "shelf")), t_beat)
    _draw_top_captions(draw, cap_state, str(beat.get("headline", "")))
    _draw_middle_diorama(img, draw, beat, t_beat, photo_img=photo_img)
    _draw_bottom_tally(draw, beat, t_beat, beat_duration)

    return img.convert("RGB")

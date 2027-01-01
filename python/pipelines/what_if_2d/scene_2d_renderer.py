"""
Pure-Python Pillow 2D Cel-Shaded 'What If' Renderer (If Nation Style, 1280x720).

Anti-monotony engine:
- 5 distinct worlds: bedroom, street, city_skyline, stratosphere, comic_burst
- 4 camera framings: closeup_face, wide_action, low_angle, over_shoulder
- Screen shake + shockwave rings + comic starburst popups ("ACHOO!", "WHOOSH!")
- Secondary world props: bookshelf, cars, neighbor, helicopters, airliner, parachute pill
- Cel-shaded comic hero with expressive eyes, brows, hair & articulated limbs
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

WIDTH = 1280
HEIGHT = 720
INK = (18, 20, 26)
SKIN = (252, 208, 174)
SKIN_SHAD = (232, 176, 140)
HOODIE = (37, 99, 235)
HOODIE_HI = (96, 165, 250)
PANTS = (30, 41, 59)
GOLD = (250, 204, 21)
ORANGE = (249, 115, 22)
RED = (239, 68, 68)
GREEN = (34, 197, 94)


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        "/System/Library/Fonts/HelveticaNeue.ttc",
        "/System/Library/Fonts/MarkerFelt.ttc",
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
        self._c: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}

    def get(self, size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
        k = (max(12, int(size)), bold)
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
    return 1.0 + (c1 + 1.0) * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def _infer_visuals(beat: dict[str, Any]) -> dict[str, str]:
    """Automatically enriches beats with world, prop, fx & comic_text if not explicitly set."""
    narr = str(beat.get("narration", "")).lower()
    bg = str(beat.get("scene_bg", "")).strip().lower()
    if not bg:
        if any(k in narr for k in ("airliner", "pilot", "ten thousand", "freezing", "parachute", "pill", "fifty stories")):
            bg = "stratosphere"
        elif any(k in narr for k in ("helicopter", "skyscraper", "downtown", "television", "scientists")):
            bg = "city_skyline"
        elif any(k in narr for k in ("lawn", "neighbor", "street", "cars", "traffic", "april", "pollen", "roofline")):
            bg = "street"
        elif "achoo" in narr:
            bg = "comic_burst"
        else:
            bg = "bedroom"

    prop = str(beat.get("prop", "")).strip().lower()
    if not prop:
        if "helicopter" in narr or "pigeon" in narr:
            prop = "helicopter"
        elif "airliner" in narr or "pilot" in narr:
            prop = "airplane"
        elif "parachute" in narr or "pill" in narr:
            prop = "parachute_pill"
        elif "car" in narr or "traffic" in narr or "streetlamp" in narr:
            prop = "traffic"
        elif "neighbor" in narr:
            prop = "neighbor"
        elif "bookshelf" in narr or "monitor" in narr or "bed" in narr:
            prop = "bookshelf"

    fx = str(beat.get("fx", "")).strip().lower()
    if not fx:
        if "achoo" in narr or beat.get("prop_action") == "sneeze_cloud":
            fx = "shockwave"
        elif beat.get("camera") in ("medium_closeup", "closeup_face") or "tickle" in narr:
            fx = "speed_lines"

    comic_text = str(beat.get("comic_text", "")).strip()
    if not comic_text:
        if "achoo" in narr:
            comic_text = "ACHOO!"
        elif "rip" in narr:
            comic_text = "RIP!"
        elif "tickle" in narr:
            comic_text = "TICKLE..."
        elif "buzz" in narr:
            comic_text = "BUZZ!"

    return {"scene_bg": bg, "prop": prop, "fx": fx, "comic_text": comic_text}


def _draw_world_bg(draw: ImageDraw.ImageDraw, bg: str, hero_scale: float, t_beat: float, sx: float, sy: float) -> None:
    world_shrink = max(0.32, 1.0 / max(1.0, hero_scale * 0.72))

    if bg == "comic_burst":
        draw.rectangle([0, 0, WIDTH, HEIGHT], fill=(254, 240, 138))
        cx, cy = WIDTH * 0.5 + sx, HEIGHT * 0.5 + sy
        rot = t_beat * 0.35
        for i in range(18):
            a0 = rot + i * (2 * math.pi / 18)
            a1 = a0 + (math.pi / 18)
            col = (253, 224, 71) if i % 2 == 0 else (251, 146, 60)
            draw.polygon([(cx, cy), (cx + math.cos(a0) * 1000, cy + math.sin(a0) * 1000), (cx + math.cos(a1) * 1000, cy + math.sin(a1) * 1000)], fill=col)
        return

    if bg == "stratosphere":
        # High-altitude gradient sky
        for y in range(0, HEIGHT, 12):
            u = y / HEIGHT
            r = int(15 + u * 55)
            g = int(23 + u * 115)
            b = int(68 + u * 165)
            draw.rectangle([0, y, WIDTH, y + 12], fill=(r, g, b))
        # Twinkling stars at top
        for i in range(18):
            stx = (i * 173 + 50) % WIDTH
            sty = (i * 89 + 20) % 240
            sr = 2 + (1 if int(t_beat * 4 + i) % 2 == 0 else 0)
            draw.ellipse([stx - sr, sty - sr, stx + sr, sty + sr], fill=(255, 255, 255))
        # Cloud deck at bottom
        drift = (t_beat * 35) % 220
        for cx in range(-100, WIDTH + 200, 170):
            draw.ellipse([cx - drift - 110, 540 + sy, cx - drift + 110, 760 + sy], fill=(241, 245, 249))
        return

    if bg == "city_skyline":
        draw.rectangle([0, 0, WIDTH, HEIGHT], fill=(125, 211, 252))
        # Sun
        draw.ellipse([980 + sx, 60 + sy, 1110 + sx, 190 + sy], fill=(254, 240, 138))
        # Skyscrapers scaled inversely with hero_scale!
        b_h_scale = world_shrink * 1.15
        for i, bx in enumerate(range(40, WIDTH, 135)):
            bh = (210 + (i * 67) % 220) * b_h_scale
            by0 = HEIGHT - 90 - bh + sy
            col = (51, 65, 85) if i % 2 == 0 else (71, 85, 105)
            draw.rectangle([bx + sx, by0, bx + 115 + sx, HEIGHT - 90 + sy], fill=col, outline=INK, width=3)
            for wy in range(int(by0 + 20), HEIGHT - 120, 32):
                for wx in (bx + 20, bx + 65):
                    draw.rectangle([wx + sx, wy, wx + 22 + sx, wy + 18], fill=(253, 224, 71))
        draw.rectangle([0, HEIGHT - 90 + sy, WIDTH, HEIGHT], fill=(51, 65, 85))
        return

    if bg == "street":
        draw.rectangle([0, 0, WIDTH, HEIGHT], fill=(147, 197, 253))
        # Drifting clouds
        cd = (t_beat * 28) % (WIDTH + 200)
        for cx in (220, 680, 1050):
            px = (cx + cd) % (WIDTH + 200) - 100
            draw.ellipse([px - 75, 70, px + 75, 135], fill=(255, 255, 255))
        # Suburban houses scaled down as hero grows!
        h_s = world_shrink
        for hx in (120, 920):
            bw, bh = 210 * h_s, 170 * h_s
            hy1 = 560 + sy
            draw.rectangle([hx + sx, hy1 - bh, hx + bw + sx, hy1], fill=(254, 243, 199), outline=INK, width=4)
            draw.polygon([(hx - 18 * h_s + sx, hy1 - bh), (hx + bw * 0.5 + sx, hy1 - bh - 95 * h_s), (hx + bw + 18 * h_s + sx, hy1 - bh)], fill=(239, 68, 68), outline=INK, width=4)
        # Green lawn & asphalt street
        draw.rectangle([0, 560 + sy, WIDTH, 615 + sy], fill=(74, 222, 128), outline=INK, width=3)
        draw.rectangle([0, 615 + sy, WIDTH, HEIGHT], fill=(55, 65, 81))
        for rx in range(20, WIDTH, 140):
            draw.rectangle([rx, 662 + sy, rx + 75, 676 + sy], fill=(250, 204, 21))
        return

    # Default: "bedroom"
    draw.rectangle([0, 0, WIDTH, 560 + sy], fill=(245, 238, 226))
    # Window + diagonal sunbeam
    draw.rectangle([860 + sx, 95 + sy, 1120 + sx, 340 + sy], fill=(186, 230, 253), outline=INK, width=5)
    draw.line([(990 + sx, 95 + sy), (990 + sx, 340 + sy)], fill=INK, width=4)
    draw.line([(860 + sx, 215 + sy), (1120 + sx, 215 + sy)], fill=INK, width=4)
    # Wood floor + blue rug
    draw.rectangle([0, 560 + sy, WIDTH, HEIGHT], fill=(180, 120, 72), outline=INK, width=4)
    draw.ellipse([260 + sx, 595 + sy, 1020 + sx, 695 + sy], fill=(59, 130, 246), outline=INK, width=4)
    # Bookshelf scaled by world_shrink so hero clearly outgrows it!
    bs_w, bs_h = 185 * world_shrink, 340 * world_shrink
    bx0, by1 = 110 + sx, 560 + sy
    draw.rectangle([bx0, by1 - bs_h, bx0 + bs_w, by1], fill=(120, 72, 36), outline=INK, width=4)
    book_cols = [(239, 68, 68), (20, 184, 166), (250, 204, 21), (168, 85, 247)]
    for row in range(3):
        ry = by1 - bs_h + (row + 1) * (bs_h * 0.28)
        draw.line([(bx0, ry), (bx0 + bs_w, ry)], fill=INK, width=4)
        for bi in range(4):
            bw = bs_w * 0.17
            bh = bs_h * 0.18
            draw.rectangle([bx0 + 12 * world_shrink + bi * (bw + 6 * world_shrink), ry - bh, bx0 + 12 * world_shrink + bi * (bw + 6 * world_shrink) + bw, ry], fill=book_cols[(row + bi) % 4], outline=INK, width=2)


def _draw_props(draw: ImageDraw.ImageDraw, prop: str, t_beat: float, sx: float, sy: float) -> None:
    if prop == "helicopter":
        for i, (hx, hy) in enumerate([(220, 160), (1020, 190)]):
            px = hx + math.sin(t_beat * 4 + i) * 35 + sx
            py = hy + math.cos(t_beat * 5 + i) * 14 + sy
            draw.ellipse([px - 42, py - 20, px + 42, py + 20], fill=(239, 68, 68), outline=INK, width=3)
            draw.ellipse([px - 18, py - 12, px + 22, py + 8], fill=(186, 230, 253), outline=INK, width=2)
            rw = 55 if int(t_beat * 24) % 2 == 0 else 20
            draw.line([(px - rw, py - 26), (px + rw, py - 26)], fill=INK, width=4)
    elif prop == "airplane":
        ax = (1380 - ((t_beat * 240) % 1600)) + sx
        ay = 220 + sy
        draw.ellipse([ax - 110, ay - 24, ax + 110, ay + 24], fill=(248, 250, 252), outline=INK, width=4)
        draw.polygon([(ax + 50, ay - 15), (ax + 95, ay - 58), (ax + 105, ay - 10)], fill=(59, 130, 246), outline=INK, width=3)
        for wx in range(-60, 60, 24):
            draw.ellipse([ax + wx, ay - 8, ax + wx + 10, ay + 2], fill=(56, 189, 248))
    elif prop == "traffic":
        for i, cx in enumerate((190, 980)):
            px = (cx + t_beat * 90 * (1 if i == 0 else -1)) % WIDTH
            draw.rounded_rectangle([px - 55, 625 + sy, px + 55, 665 + sy], radius=10, fill=(239, 68, 68) if i == 0 else (250, 204, 21), outline=INK, width=3)
            draw.ellipse([px - 40, 655 + sy, px - 18, 677 + sy], fill=INK)
            draw.ellipse([px + 18, 655 + sy, px + 40, 677 + sy], fill=INK)
    elif prop == "parachute_pill":
        py = 90 + _ease_out(t_beat / 1.5) * 260 + sy
        px = 960 + math.sin(t_beat * 4) * 25 + sx
        draw.chord([px - 60, py - 50, px + 60, py + 25], start=180, end=360, fill=(239, 68, 68), outline=INK, width=4)
        draw.line([(px - 52, py - 10), (px, py + 70)], fill=INK, width=2)
        draw.line([(px + 52, py - 10), (px, py + 70)], fill=INK, width=2)
        draw.rounded_rectangle([px - 22, py + 70, px + 22, py + 94], radius=10, fill=(255, 255, 255), outline=INK, width=3)
    elif prop == "dust_motes":
        for i in range(10):
            dx = (320 + i * 75 + math.sin(t_beat * 3 + i) * 35) + sx
            dy = (180 + (i * 47) % 260 + math.cos(t_beat * 2.5 + i) * 20) + sy
            draw.ellipse([dx - 5, dy - 5, dx + 5, dy + 5], fill=(253, 224, 71))


def _draw_comic_hero(
    draw: ImageDraw.ImageDraw,
    beat: dict[str, Any],
    t_beat: float,
    sx: float,
    sy: float,
) -> None:
    camera = str(beat.get("camera", "wide_action"))
    pose = str(beat.get("pose", "idle"))
    expr = str(beat.get("expression", "neutral"))
    raw_scale = float(beat.get("hero_scale", 1.0))

    # Dramatic closeup vs full body
    is_closeup = camera in ("medium_closeup", "closeup_face")
    s = 2.15 if is_closeup else max(0.85, min(1.55, 0.85 + (raw_scale - 1.0) * 0.28))
    enter = _ease_out_back(t_beat / 0.28)
    bob = math.sin(t_beat * 6.5) * 6.0 * s
    cx = WIDTH * 0.5 + sx
    base_y = (860 if is_closeup else 625) + sy - (1.0 - enter) * 24

    lw = max(3, int(4.5 * s))
    if not is_closeup:
        # Ground shadow
        draw.ellipse([cx - 65 * s, base_y - 12 * s, cx + 65 * s, base_y + 14 * s], fill=(0, 0, 0, 55))
        # Legs + Sneakers
        for side in (-1, 1):
            lx = cx + side * 24 * s
            draw.rounded_rectangle([lx - 13 * s, base_y - 125 * s, lx + 13 * s, base_y - 18 * s], radius=10, fill=PANTS, outline=INK, width=lw)
            draw.rounded_rectangle([lx - 18 * s, base_y - 24 * s, lx + 22 * s, base_y], radius=8, fill=(248, 250, 252), outline=INK, width=lw)

    # Torso (cel-shaded hoodie)
    torso_y0 = base_y - 245 * s + bob
    torso_y1 = base_y - 110 * s + bob
    draw.rounded_rectangle([cx - 52 * s, torso_y0, cx + 52 * s, torso_y1], radius=28, fill=HOODIE, outline=INK, width=lw)
    draw.arc([cx - 38 * s, torso_y0 + 10 * s, cx + 25 * s, torso_y1 - 20 * s], start=110, end=240, fill=HOODIE_HI, width=max(3, int(6 * s)))

    # Arms
    arm_wave = math.sin(t_beat * 8.0) * 14 * s
    sh_y = torso_y0 + 24 * s
    for side in (-1, 1):
        sx0 = cx + side * 48 * s
        if pose in ("arms_wide", "celebrating"):
            hx, hy = cx + side * 110 * s, sh_y - 68 * s + side * arm_wave * 0.5
        elif pose == "sneeze_prep":
            hx, hy = cx + side * 28 * s, torso_y0 - 22 * s
        elif pose == "crouched_ceiling":
            hx, hy = cx + side * 62 * s, torso_y0 - 78 * s
        else:
            hx, hy = cx + side * 74 * s, sh_y + 72 * s + side * arm_wave * 0.4
        ex, ey = (sx0 + hx) * 0.5 + side * 16 * s, (sh_y + hy) * 0.5 + 10 * s
        draw.line([(sx0, sh_y), (ex, ey), (hx, hy)], fill=INK, width=int(18 * s), joint="curve")
        draw.line([(sx0, sh_y), (ex, ey), (hx, hy)], fill=HOODIE, width=int(11 * s), joint="curve")
        draw.ellipse([hx - 13 * s, hy - 13 * s, hx + 13 * s, hy + 13 * s], fill=SKIN, outline=INK, width=lw)

    # Head + Cel shadow + Hair
    hy_c = torso_y0 - 58 * s
    hr = 62 * s
    draw.ellipse([cx - hr, hy_c - hr, cx + hr, hy_c + hr], fill=SKIN, outline=INK, width=lw)
    # Hair swoop
    draw.chord([cx - hr - 4 * s, hy_c - hr - 8 * s, cx + hr + 4 * s, hy_c + 10 * s], start=180, end=360, fill=(58, 42, 32), outline=INK, width=lw)

    # Eyes (blink every 2.6s)
    blink = (t_beat % 2.6) > 2.48
    ey = hy_c - 6 * s
    for side in (-1, 1):
        ex_c = cx + side * 22 * s
        if blink:
            draw.line([(ex_c - 12 * s, ey), (ex_c + 12 * s, ey)], fill=INK, width=lw)
        else:
            er = 13 * s if expr in ("surprised", "panicked") else 10 * s
            draw.ellipse([ex_c - er, ey - er, ex_c + er, ey + er], fill=(255, 255, 255), outline=INK, width=max(2, lw - 1))
            pr = 5.5 * s
            draw.ellipse([ex_c - pr, ey - pr, ex_c + pr, ey + pr], fill=INK)
            draw.ellipse([ex_c - 2 * s, ey - 3 * s, ex_c + 1 * s, ey], fill=(255, 255, 255))
        # Eyebrows
        by = ey - 19 * s
        tilt = (8 * side if expr == "panicked" else -6 * side) * s
        draw.line([(ex_c - 13 * s, by - tilt), (ex_c + 13 * s, by + tilt)], fill=INK, width=max(3, lw))

    # Mouth
    my = hy_c + 26 * s
    if expr in ("surprised", "panicked"):
        draw.ellipse([cx - 14 * s, my - 12 * s, cx + 14 * s, my + 14 * s], fill=(153, 27, 27), outline=INK, width=max(2, lw - 1))
    elif expr == "proud":
        draw.arc([cx - 18 * s, my - 10 * s, cx + 18 * s, my + 12 * s], start=10, end=170, fill=INK, width=lw)
    else:
        draw.line([(cx - 12 * s, my), (cx + 12 * s, my)], fill=INK, width=lw)


def _draw_fx_and_comic_pop(draw: ImageDraw.ImageDraw, fx: str, comic_text: str, t_beat: float) -> None:
    if fx == "speed_lines":
        cx, cy = WIDTH * 0.5, HEIGHT * 0.5
        for i in range(20):
            ang = i * (2 * math.pi / 20) + (t_beat * 0.8)
            r0 = 430 + (i % 3) * 45
            draw.line([(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0), (cx + math.cos(ang) * 820, cy + math.sin(ang) * 820)], fill=(255, 255, 255, 160), width=4)
    elif fx == "shockwave" and t_beat < 0.75:
        r = _ease_out(t_beat / 0.6) * 520
        draw.ellipse([WIDTH * 0.5 - r, HEIGHT * 0.45 - r, WIDTH * 0.5 + r, HEIGHT * 0.45 + r], outline=(255, 255, 255, 190), width=8)

    if comic_text and t_beat < 1.35:
        pop = _ease_out_back(t_beat / 0.25)
        f = FONTS.get(int(52 * min(1.0, pop)), bold=True)
        tw = draw.textbbox((0, 0), comic_text, font=f)[2]
        bx, by = WIDTH - 220, 125 - (1.0 - pop) * 30
        draw.rounded_rectangle([bx - tw * 0.5 - 24, by - 34, bx + tw * 0.5 + 24, by + 34], radius=18, fill=GOLD, outline=INK, width=5)
        draw.text((bx - tw * 0.5, by - 26), comic_text, font=f, fill=INK)


def _draw_caption(draw: ImageDraw.ImageDraw, cap_state: dict[str, Any] | None) -> None:
    if not cap_state or not cap_state.get("words"):
        return
    words = cap_state["words"]
    active = cap_state["active_idx"]
    font = FONTS.get(38, bold=True)
    gap = 14
    widths = [draw.textbbox((0, 0), w, font=font)[2] for w in words]
    pill_w = sum(widths) + gap * (len(words) - 1) + 52
    pill_h = 66
    px0 = (WIDTH - pill_w) * 0.5
    py0 = HEIGHT - 34 - pill_h
    draw.rounded_rectangle([px0, py0, px0 + pill_w, py0 + pill_h], radius=16, fill=(18, 18, 22, 232), outline=(255, 255, 255, 45), width=2)
    cx = px0 + 26
    for i, w in enumerate(words):
        col = (255, 230, 0) if i == active else (255, 255, 255)
        draw.text((cx, py0 + 11), w, font=font, fill=col)
        cx += widths[i] + gap


def render_2d_frame(
    beat: dict[str, Any],
    t_beat: float,
    beat_duration: float,
    cap_state: dict[str, Any] | None = None,
) -> Image.Image:
    vis = _infer_visuals(beat)
    hero_scale = float(beat.get("hero_scale", 1.0))

    # Impact screen shake on shockwave beats
    shake = max(0.0, 1.0 - t_beat / 0.35) * 10.0 if vis["fx"] == "shockwave" else 0.0
    sx = math.sin(t_beat * 55.0) * shake
    sy = math.cos(t_beat * 48.0) * shake

    img = Image.new("RGBA", (WIDTH, HEIGHT), (18, 20, 26, 255))
    draw = ImageDraw.Draw(img, "RGBA")

    _draw_world_bg(draw, vis["scene_bg"], hero_scale, t_beat, sx, sy)
    _draw_props(draw, vis["prop"], t_beat, sx, sy)
    _draw_comic_hero(draw, beat, t_beat, sx, sy)
    _draw_fx_and_comic_pop(draw, vis["fx"], vis["comic_text"], t_beat)
    _draw_caption(draw, cap_state)

    return img.convert("RGB")

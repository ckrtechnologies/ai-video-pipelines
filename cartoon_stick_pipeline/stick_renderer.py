"""
Pure-Python Pillow Articulated Cartoon Stick-Figure & Interactive Motion-Graphics Renderer (1920x1080).

Features:
- Articulated 2-segment arms (shoulder -> elbow -> hand) and legs (hip -> knee -> foot)
- Real character movement across the stage (walk-in, lean, jump, recoil)
- Physical character-to-prop & two-character interactions:
  * bank: Character hands animated coins to a Banker character at the bank counter
  * money_bag: Character walks up and tosses arcing coins into the bag
  * chart_up / chart_down: Character holds a pointer stick touching the live animated curve
  * credit_card: Character swipes/recoils as red -$ bills fly out of the card
  * lightbulb: Character thinks, then jumps up as the bulb ignites overhead
  * board: Character draws/checks off live filling progress bars with a marker
- Kinetic typography, count-up metric pill, spring-pop speech bubbles, and synced captions
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

WIDTH = 1920
HEIGHT = 1080

PAPER_BG = (252, 249, 242)
PAPER_DOT = (224, 218, 206)
SHADOW_COL = (224, 218, 206)
INK = (24, 24, 27)
MUTED = (100, 116, 139)
ACCENT_BLUE = (37, 99, 235)
ACCENT_ORANGE = (249, 115, 22)
ACCENT_GREEN = (16, 185, 129)
ACCENT_RED = (239, 68, 68)
ACCENT_GOLD = (245, 158, 11)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        "/System/Library/Fonts/MarkerFelt.ttc",
        "/System/Library/Fonts/HelveticaNeue.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            try:
                idx = 1 if (bold and p.endswith(".ttc") and "Helvetica" in p) else 0
                return ImageFont.truetype(p, size=max(10, int(size)), index=idx)
            except Exception:
                try:
                    return ImageFont.truetype(p, size=max(10, int(size)))
                except Exception:
                    continue
    return ImageFont.load_default()


class _FontBox:
    def __init__(self) -> None:
        self._c: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}

    def get(self, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
        k = (max(10, int(size)), bold)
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


def _animate_metric_text(raw: str, t_beat: float) -> str:
    p = _ease_out(t_beat / 0.70)
    if p >= 0.995:
        return raw
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)", raw)
    if not m:
        return raw
    num_str = m.group(1)
    clean = num_str.replace(",", "")
    try:
        val = float(clean)
    except ValueError:
        return raw
    cur = val * p
    if "." in clean:
        decimals = len(clean.split(".")[1])
        formatted = f"{cur:,.{decimals}f}" if "," in num_str else f"{cur:.{decimals}f}"
    else:
        formatted = f"{int(round(cur)):,}" if "," in num_str else f"{int(round(cur))}"
    return raw[: m.start(1)] + formatted + raw[m.end(1) :]


def _limb(
    draw: ImageDraw.ImageDraw,
    p0: tuple[float, float],
    p1: tuple[float, float],
    p2: tuple[float, float],
    lw: int,
    col: tuple[int, int, int] = INK,
) -> None:
    """Draws a 2-segment articulated limb with smooth joint."""
    draw.line([p0, p1, p2], fill=col, width=lw, joint="curve")
    r = max(2, lw // 2 - 1)
    draw.ellipse([p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], fill=col)


def _draw_coin(draw: ImageDraw.ImageDraw, x: float, y: float, r: float = 20.0, col: tuple[int, int, int] = (253, 224, 71), label: str = "$") -> None:
    draw.ellipse([x - r, y - r, x + r, y + r], fill=col, outline=INK, width=4)
    f = FONTS.get(int(r * 1.25), bold=True)
    tw = draw.textbbox((0, 0), label, font=f)[2]
    draw.text((x - tw * 0.5, y - r * 0.65), label, font=f, fill=INK)


def _draw_stick_person(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    pose: str,
    t_beat: float,
    scale: float = 1.2,
    facing: int = 1,
    walking_amount: float = 0.0,
    jump_y: float = 0.0,
    reach_xy: tuple[float, float] | None = None,
    accessory: str = "none",
) -> tuple[float, float]:
    """
    Draws an articulated stick person and returns their active front hand (hx, hy).
    facing: +1 (right) or -1 (left)
    walking_amount: 0..1 blend for leg stride
    """
    lw = max(4, int(9 * scale))
    bob = math.sin(t_beat * 9.0) * 8.0 * scale * max(0.35, walking_amount)
    lean = facing * (10.0 * scale + math.sin(t_beat * 3.5) * 6.0 * scale)

    # Ground shadow scales inversely with jump height
    sh_scale = max(0.45, 1.0 - abs(jump_y) / 180.0)
    sh_rx = 68 * scale * sh_scale
    draw.ellipse([cx - sh_rx, cy + 160 * scale, cx + sh_rx, cy + 186 * scale], fill=SHADOW_COL)

    body_cy = cy - jump_y + bob
    head_r = 50 * scale
    hx = cx + lean * 0.7
    hy = body_cy - 135 * scale
    neck_y = hy + head_r
    hip_x = cx
    hip_y = body_cy + 22 * scale

    # Legs (hip -> knee -> foot)
    stride = math.sin(t_beat * 11.0) * (0.25 + 0.75 * walking_amount)
    for side in (-1, 1):
        phase = stride * side
        foot_x = hip_x + phase * 62 * scale + side * 26 * scale * (1.0 - walking_amount * 0.5)
        foot_y = body_cy + 166 * scale - max(0.0, phase * facing) * 28 * scale
        knee_x = (hip_x + foot_x) * 0.5 + facing * 16 * scale
        knee_y = (hip_y + foot_y) * 0.5 - 6 * scale
        _limb(draw, (hip_x, hip_y), (knee_x, knee_y), (foot_x, foot_y), lw)

    # Torso
    draw.line([(hx, neck_y), (hip_x, hip_y)], fill=INK, width=lw)

    # Optional Banker / Expert tie
    if accessory == "tie":
        tx = (hx + hip_x) * 0.5 + facing * 6 * scale
        draw.polygon(
            [(tx, neck_y + 4), (tx - 10 * scale, neck_y + 58 * scale), (tx, neck_y + 72 * scale), (tx + 10 * scale, neck_y + 58 * scale)],
            fill=ACCENT_BLUE,
            outline=INK,
            width=3,
        )

    # Head
    draw.ellipse([hx - head_r, hy - head_r, hx + head_r, hy + head_r], fill=(255, 255, 255), outline=INK, width=lw)
    if accessory == "hat":
        draw.rectangle([hx - 58 * scale, hy - head_r - 6 * scale, hx + 58 * scale, hy - head_r + 6 * scale], fill=INK)
        draw.rectangle([hx - 36 * scale, hy - head_r - 38 * scale, hx + 36 * scale, hy - head_r - 4 * scale], fill=ACCENT_BLUE, outline=INK, width=4)

    # Eyes (blink every 2.8s, shifted toward facing direction)
    ex_off = facing * 8 * scale
    eye_y = hy - 8 * scale
    if (t_beat % 2.8) > 2.68:
        draw.line([(hx + ex_off - 22 * scale, eye_y), (hx + ex_off - 8 * scale, eye_y)], fill=INK, width=max(3, lw // 2))
        draw.line([(hx + ex_off + 8 * scale, eye_y), (hx + ex_off + 22 * scale, eye_y)], fill=INK, width=max(3, lw // 2))
    else:
        if pose == "stressed":
            draw.line([(hx + ex_off - 24 * scale, eye_y - 14 * scale), (hx + ex_off - 8 * scale, eye_y - 5 * scale)], fill=INK, width=max(3, lw // 2))
            draw.line([(hx + ex_off + 24 * scale, eye_y - 14 * scale), (hx + ex_off + 8 * scale, eye_y - 5 * scale)], fill=INK, width=max(3, lw // 2))
        draw.ellipse([hx + ex_off - 20 * scale, eye_y - 5 * scale, hx + ex_off - 10 * scale, eye_y + 5 * scale], fill=INK)
        draw.ellipse([hx + ex_off + 10 * scale, eye_y - 5 * scale, hx + ex_off + 20 * scale, eye_y + 5 * scale], fill=INK)

    # Mouth + pose accents
    if pose == "stressed":
        draw.arc([hx + ex_off - 18 * scale, hy + 16 * scale, hx + ex_off + 18 * scale, hy + 36 * scale], start=190, end=350, fill=ACCENT_RED, width=max(3, lw // 2))
        drop_y = hy - 22 * scale + ((t_beat * 65) % 38) * scale
        draw.ellipse([hx - facing * 58 * scale, drop_y, hx - facing * 58 * scale + 14 * scale, drop_y + 18 * scale], fill=ACCENT_BLUE)
    elif pose == "celebrating":
        draw.arc([hx + ex_off - 22 * scale, hy + 4 * scale, hx + ex_off + 22 * scale, hy + 32 * scale], start=10, end=170, fill=ACCENT_GREEN, width=max(4, lw // 2))
    elif pose == "thinking":
        draw.line([(hx + ex_off - 12 * scale, hy + 22 * scale), (hx + ex_off + 14 * scale, hy + 18 * scale)], fill=INK, width=max(3, lw // 2))
    else:
        draw.arc([hx + ex_off - 18 * scale, hy + 6 * scale, hx + ex_off + 18 * scale, hy + 28 * scale], start=15, end=165, fill=INK, width=max(3, lw // 2))

    # Arms (shoulder -> elbow -> hand)
    sh_x = hx * 0.85 + hip_x * 0.15
    sh_y = neck_y + 24 * scale
    arm_swing = math.sin(t_beat * 8.0) * 26 * scale

    # Back arm
    back_hand = (sh_x - facing * 64 * scale, sh_y + 54 * scale - arm_swing * 0.5)
    back_elbow = ((sh_x + back_hand[0]) * 0.5 - facing * 18 * scale, (sh_y + back_hand[1]) * 0.5 + 14 * scale)
    if pose == "celebrating":
        back_hand = (sh_x - facing * 74 * scale, sh_y - 84 * scale + arm_swing * 0.4)
        back_elbow = ((sh_x + back_hand[0]) * 0.5 - facing * 22 * scale, sh_y - 25 * scale)
    elif pose == "stressed":
        shake = math.sin(t_beat * 20.0) * 7 * scale
        back_hand = (hx - 54 * scale + shake, hy - 8 * scale)
        back_elbow = (sh_x - 76 * scale, sh_y + 10 * scale)
    _limb(draw, (sh_x, sh_y), back_elbow, back_hand, lw)

    # Front arm (can reach toward a target prop/character!)
    if reach_xy is not None:
        # Clamp reach distance so arm stretches naturally
        dx = reach_xy[0] - sh_x
        dy = reach_xy[1] - sh_y
        dist = math.hypot(dx, dy)
        max_len = 155 * scale
        if dist > max_len and dist > 1:
            fx = sh_x + dx / dist * max_len
            fy = sh_y + dy / dist * max_len
        else:
            fx, fy = reach_xy
        front_hand = (fx, fy)
        front_elbow = ((sh_x + fx) * 0.5 + facing * 10 * scale, (sh_y + fy) * 0.5 + 20 * scale)
    elif pose == "celebrating":
        front_hand = (sh_x + facing * 78 * scale, sh_y - 88 * scale - arm_swing * 0.4)
        front_elbow = ((sh_x + front_hand[0]) * 0.5 + facing * 22 * scale, sh_y - 25 * scale)
    elif pose == "stressed":
        shake = math.sin(t_beat * 20.0) * 7 * scale
        front_hand = (hx + 54 * scale + shake, hy - 8 * scale)
        front_elbow = (sh_x + 76 * scale, sh_y + 10 * scale)
    elif pose == "thinking":
        front_hand = (hx + facing * 28 * scale, hy + 38 * scale)
        front_elbow = (sh_x + facing * 54 * scale, sh_y + 26 * scale)
    else:
        front_hand = (sh_x + facing * 96 * scale, sh_y - 24 * scale + arm_swing * 0.5)
        front_elbow = ((sh_x + front_hand[0]) * 0.5, sh_y + 16 * scale)

    _limb(draw, (sh_x, sh_y), front_elbow, front_hand, lw)
    return front_hand


def _stage_layout(scene_idx: int, t_beat: float) -> tuple[float, float, int, float, float]:
    """
    Returns (char_x, prop_x, facing, walking_amount, drop_y) varied by scene number:
      0 -> Walk in from Left, prop on Right
      1 -> Walk in from Right, prop on Left
      2 -> Drop-in from Above on Left, prop on Right
      3 -> Already standing on Right, prop on Left (instant action)
    """
    mode = abs(scene_idx) % 4
    walk_in = _ease_out(t_beat / 0.70)
    is_walking = max(0.0, 1.0 - t_beat / 0.70)

    if mode == 1:  # Walk from Right
        return 1620.0 - walk_in * 350.0, 660.0, -1, is_walking, 0.0
    if mode == 2:  # Drop-in from Top (Left stage)
        drop_y = (1.0 - _ease_out_back(t_beat / 0.45)) * 280.0
        return 650.0, 1250.0, 1, 0.0, drop_y
    if mode == 3:  # Instant Stage on Right (facing Left)
        return 1270.0, 660.0, -1, 0.0, 0.0
    # mode == 0: Walk from Left
    return 300.0 + walk_in * 350.0, 1250.0, 1, is_walking, 0.0


def _resolve_prop(beat: dict[str, Any]) -> str:
    """Resolves explicit prop or infers a topic-appropriate cartoon prop from beat text."""
    explicit = str(beat.get("prop", "")).strip().lower()
    known = {
        "bank", "money_bag", "chart_up", "chart_down", "credit_card", "lightbulb",
        "cricket_bat", "cricket", "stumps", "wicket", "scoreboard", "trophy", "laptop", "board",
    }
    if explicit in known and explicit != "board":
        return explicit
    blob = " ".join([
        explicit,
        str(beat.get("headline", "")),
        str(beat.get("sublabel", "")),
        str(beat.get("narration", "")),
    ]).lower()
    if any(k in blob for k in ("trophy", "cup", "champion", "winner", "title", "victory", "world cup", "ipl")):
        return "trophy"
    if any(k in blob for k in ("score", "scoreboard", "innings", "overs", "target", "run rate", "runs")):
        return "scoreboard"
    if any(k in blob for k in ("cricket", "bat", "batsman", "bowler", "wicket", "stump", "pitch", "sixer", "boundary", "yorker", "ball")):
        return "cricket_bat"
    if any(k in blob for k in ("code", "software", "laptop", "app", "server", "api", "algorithm", "ai", "computer")):
        return "laptop"
    if any(k in blob for k in ("bank", "deposit", "loan", "reserve", "fed")):
        return "bank"
    if any(k in blob for k in ("debt", "card", "apr", "interest", "fee", "bill")):
        return "credit_card"
    if any(k in blob for k in ("crash", "drop", "loss", "down", "decline")):
        return "chart_down"
    if any(k in blob for k in ("growth", "compound", "chart", "percent", "graph", "rise")):
        return "chart_up"
    if any(k in blob for k in ("money", "cash", "salary", "save", "wealth", "profit", "income")):
        return "money_bag"
    if any(k in blob for k in ("idea", "secret", "tip", "truth", "insight", "think")):
        return "lightbulb"
    return explicit or "board"


def _draw_prop_and_interact(
    draw: ImageDraw.ImageDraw,
    prop: str,
    pose: str,
    t_beat: float,
    beat: dict[str, Any],
) -> tuple[float, float]:
    """
    Renders both the character(s) AND the prop interacting together in a unified scene.
    Returns (bubble_anchor_x, bubble_anchor_y).
    """
    prop = _resolve_prop(beat)
    scene_idx = int(beat.get("scene", 1) or 1)
    char_x, prop_x, facing, is_walking, drop_y = _stage_layout(scene_idx, t_beat)
    bubble_x = char_x + 40 if facing == 1 else max(80.0, char_x - 380)

    if prop == "bank":
        # Two-character interaction: Customer hands coins to Banker at Bank Counter!
        bank_cx, bank_cy = prop_x, 565
        teller_x = bank_cx - facing * 280

        lw = 7
        draw.ellipse([bank_cx - 200, bank_cy + 160, bank_cx + 200, bank_cy + 195], fill=SHADOW_COL)
        draw.polygon([(bank_cx, bank_cy - 150), (bank_cx - 175, bank_cy - 55), (bank_cx + 175, bank_cy - 55)], fill=(219, 234, 254), outline=INK, width=lw)
        for idx, ox in enumerate((-110, -37, 37, 110)):
            p_grow = _ease_out((t_beat - idx * 0.06) / 0.35)
            draw.rectangle([bank_cx + ox - 16, bank_cy + 95 - 150 * p_grow, bank_cx + ox + 16, bank_cy + 95], fill=(255, 255, 255), outline=INK, width=5)
        draw.rectangle([bank_cx - 185, bank_cy + 95, bank_cx + 185, bank_cy + 135], fill=(219, 234, 254), outline=INK, width=lw)

        hand_a = _draw_stick_person(draw, char_x, 635, pose=pose, t_beat=t_beat, scale=1.18, facing=facing, walking_amount=is_walking, jump_y=drop_y, reach_xy=(char_x + facing * 150, 550))
        hand_b = _draw_stick_person(draw, teller_x, 635, pose="presenting", t_beat=t_beat + 0.4, scale=1.18, facing=-facing, walking_amount=0.0, reach_xy=(teller_x - facing * 140, 550), accessory="tie")

        cycle = (t_beat * 0.95) % 1.0
        if cycle < 0.55:
            u = cycle / 0.55
            cx = hand_a[0] + (hand_b[0] - hand_a[0]) * u
            cy = hand_a[1] + (hand_b[1] - hand_a[1]) * u - math.sin(u * math.pi) * 65
        else:
            u = (cycle - 0.55) / 0.45
            cx = hand_b[0] + (bank_cx - hand_b[0]) * u
            cy = hand_b[1] + (bank_cy + 15 - hand_b[1]) * u - math.sin(u * math.pi) * 70
        _draw_coin(draw, cx, cy, r=22)
        return bubble_x, 260

    if prop == "money_bag":
        bag_x, bag_y = prop_x, 585
        enter_bag = _ease_out_back(t_beat / 0.50)
        bx = bag_x + facing * (1.0 - enter_bag) * 180
        by = bag_y + math.sin(t_beat * 3.5) * 8

        draw.ellipse([bx - 145, bag_y + 155, bx + 145, bag_y + 188], fill=SHADOW_COL)
        draw.ellipse([bx - 115, by - 55, bx + 115, by + 150], fill=(254, 243, 199), outline=INK, width=7)
        draw.polygon([(bx - 48, by - 50), (bx + 48, by - 50), (bx + 68, by - 115), (bx - 68, by - 115)], fill=(254, 243, 199), outline=INK, width=7)
        df = FONTS.get(110, bold=True)
        draw.text((bx - 32, by - 5), "$", font=df, fill=ACCENT_GREEN)

        toss_wave = math.sin(t_beat * 5.5) * 45
        hand = _draw_stick_person(draw, char_x, 635, pose=pose, t_beat=t_beat, scale=1.2, facing=facing, walking_amount=is_walking, jump_y=drop_y, reach_xy=(char_x + facing * 145, 520 + toss_wave))

        for i in range(2):
            u = (t_beat * 0.9 + i * 0.5) % 1.0
            cx = hand[0] + (bx - hand[0]) * u
            cy = hand[1] + ((by - 105) - hand[1]) * u - math.sin(u * math.pi) * 180
            _draw_coin(draw, cx, cy, r=21)
        return bubble_x, 255

    if prop in ("chart_up", "chart_down"):
        cx, cy = prop_x, 565
        draw.ellipse([cx - 230, cy + 165, cx + 230, cy + 195], fill=SHADOW_COL)
        draw.rounded_rectangle([cx - 250, cy - 165, cx + 250, cy + 165], radius=24, fill=(255, 255, 255), outline=INK, width=7)
        gx0, gy0, gx1, gy1 = cx - 190, cy - 105, cx + 190, cy + 110

        bar_heights = [0.25, 0.45, 0.68, 0.92] if prop == "chart_up" else [0.90, 0.65, 0.40, 0.22]
        bar_prog = _ease_out(t_beat / 0.75)
        bar_fill = (209, 250, 229) if prop == "chart_up" else (254, 226, 226)
        for bi, bh in enumerate(bar_heights):
            bx0 = gx0 + 26 + bi * 88
            draw.rounded_rectangle([bx0, gy1 - bh * 185 * bar_prog, bx0 + 52, gy1], radius=8, fill=bar_fill)
        draw.line([(gx0, gy1), (gx1, gy1)], fill=INK, width=5)
        draw.line([(gx0, gy0), (gx0, gy1)], fill=INK, width=5)

        col = ACCENT_GREEN if prop == "chart_up" else ACCENT_RED
        line_prog = _ease_out(t_beat / 0.90)
        pts = (
            [(gx0 + 15, gy1 - 20), (gx0 + 130, gy1 - 52 * line_prog - 12), (gx0 + 245, gy1 - 110 * line_prog - 15), (gx1 - 15, gy1 - 185 * line_prog - 15)]
            if prop == "chart_up"
            else [(gx0 + 15, gy0 + 15), (gx0 + 130, gy0 + 58 * line_prog + 10), (gx0 + 245, gy0 + 120 * line_prog + 15), (gx1 - 15, gy0 + 178 * line_prog + 10)]
        )
        draw.line(pts, fill=col, width=10)
        ex, ey = pts[-1]
        pulse_r = 15 + math.sin(t_beat * 6.0) * 5
        draw.ellipse([ex - pulse_r - 6, ey - pulse_r - 6, ex + pulse_r + 6, ey + pulse_r + 6], outline=col, width=3)
        draw.ellipse([ex - 12, ey - 12, ex + 12, ey + 12], fill=col, outline=INK, width=4)

        hand = _draw_stick_person(draw, char_x, 635, pose=pose, t_beat=t_beat, scale=1.2, facing=facing, walking_amount=is_walking, jump_y=drop_y, reach_xy=(char_x + facing * 155, 530), accessory="tie")
        draw.line([hand, (ex - facing * 18, ey + 6)], fill=ACCENT_ORANGE, width=6)
        draw.ellipse([ex - facing * 18 - 6, ey, ex - facing * 18 + 6, ey + 12], fill=ACCENT_ORANGE)
        return bubble_x, 255

    if prop == "credit_card":
        recoil = math.sin(t_beat * 4.5) * 18.0
        cx_char = char_x - facing * max(0.0, recoil * 0.5)
        cx, cy = prop_x, 565
        tilt = math.sin(t_beat * 3.5) * 10.0

        draw.ellipse([cx - 190, cy + 165, cx + 190, cy + 195], fill=SHADOW_COL)
        draw.rounded_rectangle([cx - 210, cy - 120 + tilt, cx + 210, cy + 120 + tilt], radius=24, fill=(254, 226, 226), outline=INK, width=7)
        draw.rectangle([cx - 210, cy - 60 + tilt, cx + 210, cy - 18 + tilt], fill=INK)
        draw.rounded_rectangle([cx - 155, cy - 5 + tilt, cx - 100, cy + 35 + tilt], radius=8, fill=(253, 224, 71), outline=INK, width=3)
        cf = FONTS.get(46, bold=True)
        draw.text((cx - 70, cy + 18 + tilt), "24% APR", font=cf, fill=ACCENT_RED)

        hand = _draw_stick_person(draw, cx_char, 635, pose="stressed" if pose == "presenting" else pose, t_beat=t_beat, scale=1.2, facing=facing, walking_amount=is_walking, jump_y=drop_y, reach_xy=(cx_char + facing * 140, 540))
        for i in range(3):
            u = (t_beat * 1.1 + i * 0.33) % 1.0
            bx = hand[0] + (cx - facing * 150 - hand[0]) * u
            by = hand[1] + (cy - 20 - hand[1]) * u - math.sin(u * math.pi) * 70
            _draw_coin(draw, bx, by, r=20, col=(254, 202, 202), label="-$")
        return bubble_x, 255

    if prop == "lightbulb":
        jump_phase = max(0.0, math.sin(max(0.0, t_beat - 0.45) * 4.5))
        jump_y = (jump_phase * 58.0 if t_beat > 0.45 else 0.0) + drop_y
        _draw_stick_person(draw, char_x, 635, pose="celebrating" if t_beat > 0.7 else "thinking", t_beat=t_beat, scale=1.2, facing=facing, walking_amount=is_walking, jump_y=jump_y)

        bx, by = prop_x, 520 + math.sin(t_beat * 3.0) * 10
        glow_r = 125 + math.sin(t_beat * 5.0) * 16
        draw.ellipse([bx - glow_r, by - 35 - glow_r, bx + glow_r, by - 35 + glow_r], fill=(254, 249, 195, 175))
        draw.ellipse([bx - 90, by - 125, bx + 90, by + 55], fill=(254, 240, 138), outline=INK, width=7)
        draw.rounded_rectangle([bx - 45, by + 50, bx + 45, by + 115], radius=12, fill=(203, 213, 225), outline=INK, width=7)
        for ang in range(-60, 241, 45):
            rad = math.radians(ang) + t_beat * 0.7
            r1, r2 = 110, 148 + 14 * math.sin(t_beat * 6 + ang)
            draw.line([(bx + math.cos(rad) * r1, by - 35 + math.sin(rad) * r1), (bx + math.cos(rad) * r2, by - 35 + math.sin(rad) * r2)], fill=ACCENT_GOLD, width=6)
        return bubble_x, 230

    if prop in ("cricket_bat", "cricket", "stumps", "wicket"):
        # Interactive Cricket Scene: Batsman swings wooden bat, hits spinning red leather ball toward 3 stumps with flying bails!
        stump_x, stump_y = prop_x + facing * 80, 610
        pitch_x0 = min(char_x, stump_x) - 100
        pitch_x1 = max(char_x, stump_x) + 140
        draw.rounded_rectangle([pitch_x0, 775, pitch_x1, 820], radius=16, fill=(187, 247, 208), outline=(22, 163, 74), width=4)

        # 3 Wooden Stumps + Animated Bails
        hit_phase = (t_beat * 0.85) % 1.0
        bails_flying = hit_phase > 0.72
        for sx_off in (-32, 0, 32):
            sx = stump_x + sx_off
            tilt = (sx_off * 0.35) if bails_flying else 0.0
            draw.line([(sx, 790), (sx + tilt, stump_y - 40)], fill=(180, 83, 9), width=11)
        if bails_flying:
            fly = (hit_phase - 0.72) / 0.28
            draw.line([(stump_x - 36 - fly * 40, stump_y - 46 - fly * 70), (stump_x - 4 - fly * 35, stump_y - 54 - fly * 65)], fill=(217, 119, 6), width=8)
            draw.line([(stump_x + 4 + fly * 35, stump_y - 46 - fly * 85), (stump_x + 36 + fly * 45, stump_y - 54 - fly * 75)], fill=(217, 119, 6), width=8)
        else:
            draw.line([(stump_x - 36, stump_y - 42), (stump_x - 2, stump_y - 42)], fill=(217, 119, 6), width=8)
            draw.line([(stump_x + 2, stump_y - 42), (stump_x + 36, stump_y - 42)], fill=(217, 119, 6), width=8)

        # Batsman character swinging bat
        swing = math.sin(hit_phase * math.pi * 2.0) * 55
        hand = _draw_stick_person(draw, char_x, 635, pose=pose, t_beat=t_beat, scale=1.2, facing=facing, walking_amount=is_walking, jump_y=drop_y, reach_xy=(char_x + facing * 115, 585 + swing * 0.4))
        # Wooden Cricket Bat held in hand
        bat_tip_x = hand[0] + facing * (55 + swing * 0.5)
        bat_tip_y = hand[1] + 135 - abs(swing) * 0.4
        draw.line([hand, (hand[0] + facing * 18, hand[1] + 35)], fill=INK, width=8)  # handle
        draw.line([(hand[0] + facing * 18, hand[1] + 35), (bat_tip_x, bat_tip_y)], fill=(217, 119, 6), width=22)  # blade
        draw.line([(hand[0] + facing * 18, hand[1] + 35), (bat_tip_x, bat_tip_y)], fill=INK, width=3)

        # Spinning Red Cricket Ball flying from bat toward stumps!
        ball_u = min(1.0, hit_phase / 0.72)
        bx = bat_tip_x + (stump_x - bat_tip_x) * ball_u
        by = bat_tip_y - 25 + (stump_y - 10 - (bat_tip_y - 25)) * ball_u - math.sin(ball_u * math.pi) * 145
        draw.ellipse([bx - 18, by - 18, bx + 18, by + 18], fill=(220, 38, 38), outline=INK, width=4)
        draw.arc([bx - 12, by - 12, bx + 12, by + 12], start=20, end=160, fill=(255, 255, 255), width=3)
        return bubble_x, 250

    if prop == "trophy":
        tx, ty = prop_x, 575 + math.sin(t_beat * 3.0) * 8
        draw.ellipse([tx - 150, 755, tx + 150, 790], fill=SHADOW_COL)
        # Golden Trophy Cup
        draw.polygon([(tx - 95, ty - 110), (tx + 95, ty - 110), (tx + 60, ty + 25), (tx - 60, ty + 25)], fill=(250, 204, 21), outline=INK, width=7)
        draw.arc([tx - 135, ty - 95, tx - 65, ty - 10], start=90, end=270, fill=INK, width=6)
        draw.arc([tx + 65, ty - 95, tx + 135, ty - 10], start=270, end=90, fill=INK, width=6)
        draw.rectangle([tx - 18, ty + 25, tx + 18, ty + 95], fill=(234, 179, 8), outline=INK, width=6)
        draw.rounded_rectangle([tx - 75, ty + 95, tx + 75, ty + 145], radius=10, fill=(180, 83, 9), outline=INK, width=6)
        # Confetti sparkles
        for i, col in enumerate((ACCENT_GOLD, ACCENT_GREEN, ACCENT_BLUE, ACCENT_ORANGE)):
            cx_s = tx + math.sin(t_beat * 3.5 + i * 1.7) * 140
            cy_s = ty - 125 - ((t_beat * 70 + i * 30) % 90)
            draw.ellipse([cx_s - 8, cy_s - 8, cx_s + 8, cy_s + 8], fill=col)
        _draw_stick_person(draw, char_x, 635, pose="celebrating", t_beat=t_beat, scale=1.2, facing=facing, walking_amount=is_walking, jump_y=drop_y)
        return bubble_x, 245

    if prop == "scoreboard":
        bx, by = prop_x, 565
        draw.ellipse([bx - 220, by + 165, bx + 220, by + 195], fill=SHADOW_COL)
        draw.rounded_rectangle([bx - 245, by - 155, bx + 245, by + 155], radius=24, fill=(20, 83, 45), outline=INK, width=7)
        sf_top = FONTS.get(32, bold=True)
        sf_big = FONTS.get(74, bold=True)
        lbl = str(beat.get("headline", "SCOREBOARD"))[:22]
        val = _animate_metric_text(str(beat.get("metric") or "186 / 4"), t_beat)
        draw.text((bx - 205, by - 115), lbl, font=sf_top, fill=(187, 247, 208))
        draw.line([(bx - 205, by - 62), (bx + 205, by - 62)], fill=(74, 222, 128), width=4)
        draw.text((bx - 190, by - 35), val, font=sf_big, fill=(253, 224, 71))
        # Animated live ticker bar
        prog = _ease_out(t_beat / 0.85)
        draw.rounded_rectangle([bx - 205, by + 85, bx + 205, by + 112], radius=10, fill=(22, 101, 52))
        draw.rounded_rectangle([bx - 205, by + 85, bx - 205 + max(24, int(410 * prog)), by + 112], radius=10, fill=(74, 222, 128))
        hand = _draw_stick_person(draw, char_x, 635, pose=pose, t_beat=t_beat, scale=1.2, facing=facing, walking_amount=is_walking, jump_y=drop_y, reach_xy=(char_x + facing * 165, by - 10))
        draw.line([hand, (bx - facing * 195, by - 5)], fill=ACCENT_ORANGE, width=6)
        return bubble_x, 255

    if prop == "laptop":
        lx, ly = prop_x, 575
        draw.ellipse([lx - 200, ly + 150, lx + 200, ly + 182], fill=SHADOW_COL)
        draw.rounded_rectangle([lx - 185, ly - 135, lx + 185, ly + 75], radius=18, fill=(30, 41, 59), outline=INK, width=7)
        draw.polygon([(lx - 220, ly + 75), (lx + 220, ly + 75), (lx + 245, ly + 120), (lx - 245, ly + 120)], fill=(203, 213, 225), outline=INK, width=6)
        for li in range(4):
            w_line = int(260 * _clamp01((t_beat - li * 0.2) / 0.4) * (0.5 + 0.4 * ((li + 1) % 2)))
            col_l = ACCENT_GREEN if li % 2 == 0 else ACCENT_BLUE
            if w_line > 8:
                draw.line([(lx - 145, ly - 90 + li * 36), (lx - 145 + w_line, ly - 90 + li * 36)], fill=col_l, width=10)
        hand = _draw_stick_person(draw, char_x, 635, pose=pose, t_beat=t_beat, scale=1.2, facing=facing, walking_amount=is_walking, jump_y=drop_y, reach_xy=(char_x + facing * 155, ly + 60))
        return bubble_x, 255

    # Default 'board': Character draws live filling bars on labeled whiteboard!
    bx, by = prop_x, 565
    draw.ellipse([bx - 220, by + 165, bx + 220, by + 195], fill=SHADOW_COL)
    draw.rounded_rectangle([bx - 245, by - 155, bx + 245, by + 155], radius=24, fill=(255, 255, 255), outline=INK, width=7)
    bf = FONTS.get(28, bold=True)
    b_title = str(beat.get("headline", "Key Breakdown"))[:26]
    draw.text((bx - 205, by - 130), b_title, font=bf, fill=INK)
    bars = [(0.86, ACCENT_ORANGE), (0.62, ACCENT_BLUE), (0.94, ACCENT_GREEN)]
    active_bar_tip = (bx - 165, by - 40)
    for bi, (target, col) in enumerate(bars):
        row_y = by - 65 + bi * 65
        draw.rounded_rectangle([bx - 180, row_y, bx + 180, row_y + 28], radius=12, fill=(241, 245, 249))
        prog = _clamp01((t_beat - bi * 0.35) / 0.55)
        w_fill = max(20, int(360 * target * _ease_out(prog)))
        draw.rounded_rectangle([bx - 180, row_y, bx - 180 + w_fill, row_y + 28], radius=12, fill=col)
        if 0.01 < prog < 0.99:
            active_bar_tip = (bx - 180 + w_fill, row_y + 14)
        elif prog >= 0.99 and bi == len(bars) - 1:
            active_bar_tip = (bx - 180 + w_fill, row_y + 14)

    hand = _draw_stick_person(draw, char_x, 635, pose=pose, t_beat=t_beat, scale=1.2, facing=facing, walking_amount=is_walking, jump_y=drop_y, reach_xy=(char_x + facing * 165, active_bar_tip[1]))
    draw.line([hand, active_bar_tip], fill=INK, width=7)
    draw.ellipse([active_bar_tip[0] - 8, active_bar_tip[1] - 8, active_bar_tip[0] + 8, active_bar_tip[1] + 8], fill=ACCENT_ORANGE)
    return bubble_x, 255


def _draw_speech_bubble(draw: ImageDraw.ImageDraw, text: str, x: float, y: float, t_beat: float) -> None:
    if not text:
        return
    pop = _ease_out_back((t_beat - 0.15) / 0.40)
    if pop <= 0.05:
        return
    bob_y = y + math.sin(t_beat * 3.8) * 5.0 - (1.0 - pop) * 30.0
    f = FONTS.get(28, bold=True)
    words = text.split()
    reveal_n = max(1, int(math.ceil(len(words) * _clamp01((t_beat - 0.15) / 0.65))))
    shown_words = words[:reveal_n]
    lines, cur = [], ""
    for w in shown_words:
        t = (cur + " " + w).strip()
        if draw.textbbox((0, 0), t, font=f)[2] <= 420:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    lines = lines[:3]
    bw = max((draw.textbbox((0, 0), ln, font=f)[2] for ln in lines), default=120) + 56
    bh = len(lines) * 38 + 38
    draw.rounded_rectangle([x, bob_y, x + bw, bob_y + bh], radius=22, fill=(255, 255, 255), outline=INK, width=5)
    draw.polygon([(x + 36, bob_y + bh), (x + 12, bob_y + bh + 34), (x + 68, bob_y + bh)], fill=(255, 255, 255), outline=INK, width=4)
    draw.line([(x + 34, bob_y + bh), (x + 70, bob_y + bh)], fill=(255, 255, 255), width=7)
    for i, ln in enumerate(lines):
        draw.text((x + 28, bob_y + 18 + i * 38), ln, font=f, fill=INK)


def _draw_caption(draw: ImageDraw.ImageDraw, cap_state: dict[str, Any] | None) -> None:
    if not cap_state or not cap_state.get("words"):
        return
    words = cap_state["words"]
    active = cap_state["active_idx"]
    font = FONTS.get(42, bold=True)
    gap = 16
    widths = [draw.textbbox((0, 0), w, font=font)[2] for w in words]
    pill_w = sum(widths) + gap * (len(words) - 1) + 64
    pill_h = 74
    px0 = (WIDTH - pill_w) * 0.5
    py0 = HEIGHT - 54 - pill_h
    draw.rounded_rectangle([px0, py0, px0 + pill_w, py0 + pill_h], radius=18, fill=(24, 24, 27, 236))
    cx = px0 + 32
    for i, w in enumerate(words):
        col = (255, 230, 0) if i == active else (255, 255, 255)
        draw.text((cx, py0 + 14), w, font=font, fill=col)
        cx += widths[i] + gap


def render_stick_frame(
    beat: dict[str, Any],
    t_beat: float,
    beat_duration: float,
    cap_state: dict[str, Any] | None = None,
) -> Image.Image:
    """Renders one 1920x1080 interactive cartoon stick-figure motion-graphics frame."""
    img = Image.new("RGBA", (WIDTH, HEIGHT), PAPER_BG + (255,))
    draw = ImageDraw.Draw(img, "RGBA")

    # Drifting dot-paper texture
    dx = int(t_beat * 18) % 60
    dy = int(t_beat * 10) % 60
    for gx in range(dx, WIDTH, 60):
        for gy in range(dy, HEIGHT, 60):
            draw.ellipse([gx - 2, gy - 2, gx + 2, gy + 2], fill=PAPER_DOT)

    # Top beat progress bar
    prog_w = int(WIDTH * _clamp01(t_beat / max(0.5, beat_duration)))
    draw.rectangle([0, 0, WIDTH, 7], fill=(235, 229, 218))
    if prog_w > 0:
        draw.rectangle([0, 0, prog_w, 7], fill=ACCENT_ORANGE)

    # Top kinetic headline + wiping underline + count-up metric
    headline = str(beat.get("headline", ""))
    sublabel = str(beat.get("sublabel", ""))
    big_num = str(beat.get("metric", ""))

    if headline:
        h_enter = _ease_out(t_beat / 0.35)
        hy_off = (1.0 - h_enter) * 28.0
        hf = FONTS.get(54, bold=True)
        draw.text((96, 68 + hy_off), headline, font=hf, fill=INK)
        hw = min(760, draw.textbbox((0, 0), headline, font=hf)[2])
        wipe_w = int(hw * _ease_out(t_beat / 0.45))
        if wipe_w > 0:
            draw.line([(96, 136 + hy_off), (96 + wipe_w, 136 + hy_off)], fill=ACCENT_ORANGE, width=8)
    if sublabel:
        s_enter = _ease_out((t_beat - 0.1) / 0.35)
        sf = FONTS.get(24, bold=False)
        draw.text((96 + (1.0 - s_enter) * 24.0, 154), sublabel, font=sf, fill=MUTED)
    if big_num:
        m_pop = _ease_out_back(t_beat / 0.45)
        shown_metric = _animate_metric_text(big_num, t_beat)
        mf = FONTS.get(70, bold=True)
        mw = draw.textbbox((0, 0), shown_metric, font=mf)[2]
        my_off = (1.0 - m_pop) * 24.0
        draw.rounded_rectangle([WIDTH - 120 - mw, 54 + my_off, WIDTH - 72, 148 + my_off], radius=18, fill=(239, 246, 255), outline=ACCENT_BLUE, width=3)
        draw.text((WIDTH - 96 - mw, 64 + my_off), shown_metric, font=mf, fill=ACCENT_BLUE)

    # Unified interactive scene (articulated character(s) + prop)
    pose = str(beat.get("pose", "presenting"))
    prop = str(beat.get("prop", "board"))
    bx, by = _draw_prop_and_interact(draw, prop, pose, t_beat, beat)

    bubble = str(beat.get("bubble") or beat.get("speech") or "")
    if bubble:
        _draw_speech_bubble(draw, bubble, bx, by, t_beat=t_beat)

    _draw_caption(draw, cap_state)
    return img.convert("RGB")

#!/usr/bin/env python3
"""
render_friend.py — the daily 20-second Tamil story Short made FOR A FRIEND.

Same code-drawn flat-vector look as the channel's story_scene.py (PIL shapes
only, Tamil type over the picture, one local indic-tiny-tts clip per beat),
but this one is never published on @bossbaby449 — it is mailed to the friend.

Story today (2026-12-28): தொப்பி வியாபாரியும் குரங்குகளும்
(the cap seller and the monkeys) — a bright DAY palette: a village path, one
big shade tree, a sleeping cap seller, his basket of caps, and three monkeys
in the branches wearing his caps.

    python3 render_friend.py still 0.0 4.5 10.0 14.5
    python3 render_friend.py frames
    python3 render_friend.py audio
    python3 render_friend.py encode
"""
import json, math, random, subprocess, sys, wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_story as base

W, H, FPS, DUR = base.W, base.H, base.FPS, base.DUR
NF = base.NF
OUT = Path("out")
SS = 2

# the end card is base.frame()'s, and base's end card starts at 17.00 s — so
# beat 4 ends there too (no stray frame of the channel story's own line).
BEAT_T = [(0.0, 3.20), (3.20, 8.10), (8.10, 12.90), (12.90, 17.00), (17.00, 20.00)]
VO_AT = [0.00, 3.20, 8.10, 12.90, 17.00]

# ----------------------------------------------------------------- palette
SKY_TOP = (96, 168, 232)
SKY_BOT = (236, 240, 208)
SUN = (255, 214, 96)
HILL1 = (158, 196, 156)
HILL2 = (132, 176, 132)
GRASS = (124, 176, 98)
GRASS_D = (96, 148, 78)
GRASS_L = (150, 198, 112)
DIRT = (206, 172, 122)
DIRT_L = (220, 190, 142)
TRUNK = (126, 88, 58)
TRUNK_D = (94, 64, 42)
TRUNK_L = (160, 116, 78)
LEAF = (74, 142, 80)
LEAF_D = (54, 112, 66)
LEAF_L = (112, 176, 98)
FUR = (156, 110, 66)
FUR_D = (120, 82, 50)
FACE = (236, 202, 158)
SKIN = (198, 136, 92)
KURTA = (240, 232, 206)
KURTA_D = (206, 194, 164)
DHOTI = (248, 242, 220)
DHOTI_D = (208, 190, 132)
HAIR = (44, 34, 30)
INK = (34, 24, 30)
CREAM = (255, 246, 222)
DARK = (38, 28, 24)
CAP_RED = (226, 62, 62)
CAPS = [(226, 62, 62), (250, 196, 64), (66, 132, 226), (74, 176, 110), (150, 96, 200), (244, 140, 60)]
MONKEY_CAPS = [CAPS[1], CAPS[2], CAPS[3]]      # yellow, blue, green - the seller's own is red

HORIZON = 1180
TEXT_AT = 190

# where the three monkeys sit in the tree (centre of the sprite)
TREE_M = [(280, 650), (560, 606), (840, 676)]
M_SCALE = 0.66
BASKET_AT = (838, 1512)
SELLER_AT = (300, 1500)
SLEEP_AT = (330, 1570)


def S(*v):
    return tuple(int(x * SS) for x in v)


def dk(c, k=0.78):
    return tuple(int(v * k) for v in c)


def paste_center(img, spr, cx, cy, alpha=1.0):
    if alpha < 0.99:
        spr = spr.copy()
        spr.putalpha(spr.getchannel("A").point(lambda v: int(v * alpha)))
    x = int(cx - spr.width / 2)
    y = int(cy - spr.height / 2)
    x = max(0, min(img.width - spr.width, x))
    y = max(0, min(img.height - spr.height, y))
    img.alpha_composite(spr, (x, y))


# --------------------------------------------------------------- static art
def bg_sky():
    h, w = H * SS, W * SS
    t = np.clip(np.arange(h, dtype=np.float32) / (HORIZON * SS), 0.0, 1.0)[:, None]
    top = np.array(SKY_TOP, np.float32)
    bot = np.array(SKY_BOT, np.float32)
    col = (top * (1 - t) + bot * t).astype(np.uint8)
    arr = np.repeat(col[:, None, :], w, axis=1)
    im = Image.fromarray(arr, "RGB")
    d = ImageDraw.Draw(im, "RGBA")
    # the sun, high on the right
    sx, sy, sr = 934, 148, 60
    for k, a in ((2.35, 36), (1.75, 62)):
        d.ellipse(S(sx - sr * k, sy - sr * k, sx + sr * k, sy + sr * k), fill=SUN + (a,))
    d.ellipse(S(sx - sr, sy - sr, sx + sr, sy + sr), fill=SUN)
    for k in range(10):
        a = k * math.pi / 5 + 0.22
        d.line(S(sx + math.cos(a) * sr * 1.28, sy + math.sin(a) * sr * 1.28,
                 sx + math.cos(a) * sr * 1.62, sy + math.sin(a) * sr * 1.62),
               fill=SUN + (150,), width=int(11 * SS))
    # far hills
    d.ellipse(S(-300, 1010, 600, 1440), fill=HILL1)
    d.ellipse(S(520, 1040, 1420, 1480), fill=HILL1)
    d.ellipse(S(160, 1090, 880, 1440), fill=HILL2)
    d.ellipse(S(700, 1110, 1520, 1440), fill=HILL2)
    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


CANOPY = [
    (240, 820, 200, 150, LEAF_D),
    (840, 830, 210, 160, LEAF_D),
    (540, 760, 320, 230, LEAF_D),
    (320, 780, 220, 170, LEAF),
    (770, 790, 230, 175, LEAF),
    (540, 720, 300, 205, LEAF),
    (390, 680, 180, 125, LEAF_L),
    (700, 690, 180, 125, LEAF_L),
    (540, 650, 200, 125, LEAF_L),
]


def bg_fg():
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rnd = random.Random(20261228)
    # ground
    d.rectangle(S(0, HORIZON, W, H), fill=GRASS + (255,))
    d.rectangle(S(0, HORIZON, W, HORIZON + 24), fill=GRASS_D + (255,))
    # the dirt patch where the seller rests and the basket sits
    d.ellipse(S(40, 1330, 1040, 1770), fill=DIRT + (255,))
    d.ellipse(S(140, 1380, 900, 1710), fill=DIRT_L + (255,))
    # grass tufts + flowers across the field (outside the dirt patch)
    for _ in range(260):
        x = rnd.uniform(0, W)
        y = rnd.uniform(HORIZON + 20, H)
        if ((x - 540) / 500.0) ** 2 + ((y - 1550) / 225.0) ** 2 < 1.0:
            continue
        hgt = rnd.uniform(18, 36)
        col = rnd.choice([GRASS_D, GRASS_L, GRASS_D])
        d.line(S(x, y, x - 8, y - hgt), fill=col + (255,), width=int(4 * SS))
        d.line(S(x, y, x + 9, y - hgt * 0.9), fill=col + (255,), width=int(4 * SS))
    for _ in range(30):
        x = rnd.uniform(24, W - 24)
        y = rnd.uniform(HORIZON + 40, H - 24)
        if ((x - 540) / 500.0) ** 2 + ((y - 1550) / 225.0) ** 2 < 1.0:
            continue
        c = rnd.choice([(252, 232, 130), (250, 164, 176), (252, 252, 252)])
        d.ellipse(S(x - 9, y - 9, x + 9, y + 9), fill=c + (255,))
        d.ellipse(S(x - 3, y - 3, x + 3, y + 3), fill=(240, 190, 70, 255))
    # ---- the tree
    d.polygon([S(556, 1626), S(628, 1500), S(650, 1600), S(560, 1640)], fill=TRUNK_D + (255,))
    d.polygon([S(928, 1626), S(852, 1500), S(830, 1600), S(920, 1640)], fill=TRUNK_D + (255,))
    d.polygon([S(612, 1570), S(662, 1180), S(696, 1010), S(766, 1010), S(800, 1180), S(866, 1570)],
              fill=TRUNK + (255,))
    for k in range(6):
        x = 648 + k * 34
        d.line(S(x, 1540 - k * 12, x + 18, 1100), fill=TRUNK_D + (140,), width=int(8 * SS))
    d.line(S(700, 1130, 468, 950), fill=TRUNK + (255,), width=int(46 * SS))
    d.line(S(766, 1130, 952, 972), fill=TRUNK + (255,), width=int(40 * SS))
    # canopy
    for (cx, cy, rx, ry, col) in CANOPY:
        d.ellipse(S(cx - rx, cy - ry, cx + rx, cy + ry), fill=col + (255,))
    # leaf texture
    for _ in range(180):
        cx = rnd.uniform(120, 960)
        cy = rnd.uniform(560, 960)
        if ((cx - 540) / 430.0) ** 2 + ((cy - 760) / 250.0) ** 2 > 1.0:
            continue
        r = rnd.uniform(9, 20)
        d.ellipse(S(cx - r, cy - r * 0.7, cx + r, cy + r * 0.7),
                  fill=rnd.choice([LEAF_L, LEAF_D]) + (170,))
    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


BG_SKY = bg_sky()
BG_FG = bg_fg()


# ----------------------------------------------------------------- sprites
def cap_sprite(col, scale=1.0):
    s = 3
    w, h = int(180 * scale * s), int(130 * scale * s)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.pieslice((w * 0.14, h * 0.02, w * 0.86, h * 1.30), 180, 360, fill=col + (255,))
    d.rounded_rectangle((w * 0.14, h * 0.50, w * 0.86, h * 0.70), radius=int(h * 0.09),
                        fill=dk(col, 0.70) + (255,))
    d.rounded_rectangle((w * 0.03, h * 0.64, w * 0.97, h * 0.90), radius=int(h * 0.12),
                        fill=dk(col, 0.88) + (255,))
    return im.resize((max(1, w // s), max(1, h // s)), Image.LANCZOS)


def monkey_sprite(cap=None, arms=0, eyes=1.0, scale=1.0):
    s = 3
    w, h = 300 * s, 360 * s
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # tail
    d.arc((w * 0.56, h * 0.40, w * 1.04, h * 0.94), 300, 110, fill=FUR + (255,), width=int(15 * s))
    # legs
    d.ellipse((w * 0.24, h * 0.78, w * 0.46, h * 0.97), fill=FUR_D + (255,))
    d.ellipse((w * 0.52, h * 0.78, w * 0.74, h * 0.97), fill=FUR_D + (255,))
    # body
    d.ellipse((w * 0.22, h * 0.38, w * 0.76, h * 0.88), fill=FUR + (255,))
    d.ellipse((w * 0.36, h * 0.50, w * 0.64, h * 0.84), fill=FACE + (255,))
    # arms
    ay = h * (0.26 if arms else 0.46)
    d.ellipse((w * 0.03, ay, w * 0.26, ay + h * 0.22), fill=FUR + (255,))
    d.ellipse((w * 0.72, ay, w * 0.95, ay + h * 0.22), fill=FUR + (255,))
    # ears
    d.ellipse((w * 0.11, h * 0.14, w * 0.34, h * 0.36), fill=FUR + (255,))
    d.ellipse((w * 0.66, h * 0.14, w * 0.89, h * 0.36), fill=FUR + (255,))
    # head
    d.ellipse((w * 0.22, h * 0.04, w * 0.78, h * 0.46), fill=FUR + (255,))
    d.ellipse((w * 0.31, h * 0.13, w * 0.69, h * 0.42), fill=FACE + (255,))
    # eyes
    for ex in (0.41, 0.59):
        if eyes > 0.5:
            d.ellipse((w * (ex - 0.035), h * 0.23, w * (ex + 0.035), h * 0.30), fill=DARK + (255,))
            d.ellipse((w * (ex - 0.016), h * 0.243, w * (ex + 0.004), h * 0.263),
                      fill=(255, 255, 255, 255))
        else:
            d.line((w * (ex - 0.045), h * 0.265, w * (ex + 0.045), h * 0.265),
                   fill=DARK + (255,), width=int(4 * s))
    # mouth
    d.arc((w * 0.41, h * 0.29, w * 0.59, h * 0.41), 20, 160, fill=DARK + (255,), width=int(4 * s))
    # a cap on its head
    if cap is not None:
        d.pieslice((w * 0.18, h * 0.00, w * 0.82, h * 0.30), 180, 360, fill=cap + (255,))
        d.rounded_rectangle((w * 0.12, h * 0.135, w * 0.88, h * 0.215), radius=int(h * 0.04),
                            fill=dk(cap, 0.76) + (255,))
    im = im.resize((w // s, h // s), Image.LANCZOS)
    if scale != 1.0:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    return im


def sleeper_sprite():
    """the cap seller, asleep on the ground, his red cap on his head"""
    s = 3
    w, h = 470 * s, 260 * s
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # feet
    d.ellipse((w * 0.88, h * 0.40, w * 1.0, h * 0.66), fill=SKIN + (255,))
    # body — a kurta lying on its side
    d.rounded_rectangle((w * 0.26, h * 0.30, w * 0.96, h * 0.88), radius=int(h * 0.24),
                        fill=KURTA + (255,))
    d.rounded_rectangle((w * 0.26, h * 0.68, w * 0.96, h * 0.88), radius=int(h * 0.10),
                        fill=KURTA_D + (255,))
    # arm resting on the belly
    d.ellipse((w * 0.44, h * 0.50, w * 0.76, h * 0.72), fill=KURTA + (255,))
    d.ellipse((w * 0.72, h * 0.53, w * 0.84, h * 0.68), fill=SKIN + (255,))
    # head
    hx, hy, hr = w * 0.17, h * 0.46, h * 0.29
    d.ellipse((hx - hr, hy - hr, hx + hr, hy + hr), fill=SKIN + (255,))
    # hair at the back of the head
    d.pieslice((hx - hr, hy - hr, hx + hr, hy + hr), 120, 250, fill=HAIR + (255,))
    # the red cap on his head
    d.pieslice((hx - hr * 1.12, hy - hr * 1.72, hx + hr * 1.12, hy - hr * 0.02), 180, 360,
               fill=CAP_RED + (255,))
    d.rounded_rectangle((hx - hr * 1.45, hy - hr * 0.58, hx + hr * 1.30, hy - hr * 0.22),
                        radius=int(h * 0.05), fill=dk(CAP_RED, 0.76) + (255,))
    # closed eyes
    d.arc((hx - hr * 0.50, hy - hr * 0.10, hx - hr * 0.02, hy + hr * 0.30), 20, 160,
          fill=DARK + (255,), width=int(5 * s))
    d.arc((hx + hr * 0.02, hy - hr * 0.10, hx + hr * 0.50, hy + hr * 0.30), 20, 160,
          fill=DARK + (255,), width=int(5 * s))
    # moustache + mouth
    d.arc((hx - hr * 0.34, hy + hr * 0.26, hx + hr * 0.34, hy + hr * 0.62), 200, 340,
          fill=HAIR + (255,), width=int(7 * s))
    d.arc((hx - hr * 0.24, hy + hr * 0.44, hx + hr * 0.24, hy + hr * 0.78), 20, 160,
          fill=DARK + (255,), width=int(4 * s))
    return im.resize((w // s, h // s), Image.LANCZOS)


def seller_sit(cap=True, eyes=1.0, smile=1.0, arm=0.0):
    """the cap seller sitting up, awake"""
    s = 3
    w, h = 300 * s, 460 * s
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # crossed legs / dhoti
    d.ellipse((w * 0.04, h * 0.66, w * 0.96, h * 1.00), fill=DHOTI + (255,))
    d.ellipse((w * 0.04, h * 0.90, w * 0.96, h * 1.00), fill=DHOTI_D + (255,))
    # torso
    d.rounded_rectangle((w * 0.24, h * 0.40, w * 0.76, h * 0.78), radius=int(w * 0.10),
                        fill=KURTA + (255,))
    d.rounded_rectangle((w * 0.24, h * 0.67, w * 0.76, h * 0.78), radius=int(w * 0.08),
                        fill=KURTA_D + (255,))
    # arms
    ay = h * (0.26 if arm > 0.5 else 0.46)
    d.ellipse((w * 0.00, ay, w * 0.26, ay + h * 0.21), fill=KURTA + (255,))
    d.ellipse((w * 0.74, ay, w * 1.00, ay + h * 0.21), fill=KURTA + (255,))
    d.ellipse((w * 0.00, ay + h * 0.16, w * 0.16, ay + h * 0.24), fill=SKIN + (255,))
    d.ellipse((w * 0.84, ay + h * 0.16, w * 1.00, ay + h * 0.24), fill=SKIN + (255,))
    # neck
    d.rectangle((w * 0.42, h * 0.33, w * 0.58, h * 0.45), fill=SKIN + (255,))
    # head
    d.ellipse((w * 0.26, h * 0.10, w * 0.74, h * 0.42), fill=SKIN + (255,))
    d.pieslice((w * 0.26, h * 0.09, w * 0.74, h * 0.39), 188, 352, fill=HAIR + (255,))
    # eyes
    for ex in (0.40, 0.60):
        if eyes > 0.5:
            d.ellipse((w * (ex - 0.036), h * 0.240, w * (ex + 0.036), h * 0.282),
                      fill=DARK + (255,))
        else:
            d.line((w * (ex - 0.045), h * 0.260, w * (ex + 0.045), h * 0.260),
                   fill=DARK + (255,), width=int(4 * s))
    # moustache and mouth
    d.arc((w * 0.38, h * 0.30, w * 0.62, h * 0.37), 200, 340, fill=HAIR + (255,), width=int(7 * s))
    if smile > 0.5:
        d.arc((w * 0.40, h * 0.29, w * 0.60, h * 0.41), 15, 165, fill=DARK + (255,), width=int(5 * s))
    else:
        d.line((w * 0.44, h * 0.35, w * 0.56, h * 0.35), fill=DARK + (255,), width=int(5 * s))
    # the red cap — dome inside the canvas, brim above the eyes
    if cap:
        d.pieslice((w * 0.20, h * 0.00, w * 0.80, h * 0.30), 180, 360, fill=CAP_RED + (255,))
        d.rounded_rectangle((w * 0.13, h * 0.135, w * 0.87, h * 0.205), radius=int(h * 0.028),
                            fill=dk(CAP_RED, 0.76) + (255,))
    return im.resize((w // s, h // s), Image.LANCZOS)


def basket_sprite(caps=0):
    s = 3
    w, h = 300 * s, 220 * s
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(w * 0.08, h * 0.34), (w * 0.92, h * 0.34), (w * 0.78, h * 0.98), (w * 0.22, h * 0.98)],
              fill=(196, 154, 96, 255))
    for k in range(4):
        y = h * (0.46 + k * 0.13)
        d.line((w * (0.13 + 0.02 * k), y, w * (0.87 - 0.02 * k), y), fill=(166, 124, 72, 255),
               width=int(5 * s))
    for k in range(5):
        x = w * (0.22 + 0.14 * k)
        d.line((x, h * 0.40, x, h * 0.96), fill=(170, 128, 76, 200), width=int(4 * s))
    d.rounded_rectangle((w * 0.04, h * 0.24, w * 0.96, h * 0.40), radius=int(h * 0.08),
                        fill=(214, 172, 110, 255))
    # caps peeking over the rim
    for k in range(caps):
        cx = w * (0.28 + 0.22 * k)
        cy = h * 0.24
        col = CAPS[k % len(CAPS)]
        d.pieslice((cx - 44 * s, cy - 40 * s, cx + 44 * s, cy + 30 * s), 180, 360, fill=col + (255,))
        d.rounded_rectangle((cx - 54 * s, cy - 6 * s, cx + 54 * s, cy + 14 * s), radius=int(10 * s),
                            fill=dk(col, 0.78) + (255,))
    return im.resize((w // s, h // s), Image.LANCZOS)


SLEEPER = sleeper_sprite()
SIT_CAP = seller_sit(cap=True, eyes=1.0, smile=1.0)
SIT_NOCAP = seller_sit(cap=False, eyes=1.0, smile=1.0)
SIT_SMILE = seller_sit(cap=False, eyes=1.0, smile=1.0)
BASKET_EMPTY = basket_sprite(0)
BASKET_FULL = basket_sprite(4)
MONKEY_CAP = [monkey_sprite(cap=MONKEY_CAPS[k], arms=0, scale=M_SCALE) for k in range(3)]
MONKEY_BARE = monkey_sprite(cap=None, arms=0, scale=M_SCALE)
MONKEY_CLIMB = monkey_sprite(cap=None, arms=1, scale=M_SCALE)
FALL_CAPS = [cap_sprite(c, 0.62) for c in CAPS]


# ------------------------------------------------------------------- text
def ink_layer(lines, size=72):
    s = base.fit_size(lines, base.TAM_B, size, 800)
    return base.layer_from_lines(lines, base.TAM_B, s, INK, stroke=9, stroke_fill=CREAM)


def hook_layer(lines, size=94):
    s = base.fit_size(lines, base.DISP, size, 820)
    return base.layer_from_lines(lines, base.DISP, s, INK, stroke=10, stroke_fill=CREAM)


TEXT = {
    "b1": ["தொப்பி எல்லாம்", "குரங்கு தலையில!"],
    "b2": ["மரத்தடியில் தூங்கினான்", "குரங்குகள் தொப்பி எடுத்தன"],
    "b3": ["தன் தொப்பியை வீசினான்", "குரங்குகளும் வீசின!"],
    "b4": ["யோசித்தால்", "வழி பிறக்கும்!"],
}
END_CREAM = (255, 246, 222)
END_STROKE = (16, 24, 44)
END_ACCENT = (255, 226, 140)


def end_layer(lines, size, fill, path=None):
    path = path or base.LAT_B
    s = base.fit_size(lines, path, size, 760)
    return base.layer_from_lines(lines, path, s, fill, stroke=6, stroke_fill=END_STROKE)


E1 = end_layer(["New Shorts daily on YouTube"], 62, END_CREAM)
E2 = end_layer(["@bossbaby449"], 62, END_ACCENT)
E3 = end_layer(["Follow on Instagram"], 52, END_CREAM)
E4 = end_layer(["@bossbaby25567"], 58, END_ACCENT)
E5 = end_layer(["தினமும் புதிய கதைகள்"], 54, (232, 236, 255), path=base.TAM_B)

L1 = hook_layer(TEXT["b1"], 92)
L2 = ink_layer(TEXT["b2"], 72)
L3 = ink_layer(TEXT["b3"], 72)
L4 = ink_layer(TEXT["b4"], 92)


# ------------------------------------------------------------ moving bits
CLOUDS = [(90, 300, 1.0), (520, 150, 0.85), (880, 268, 0.9)]


def draw_clouds(img, t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for (x0, y, sc) in CLOUDS:
        x = (x0 + t * 15) % (W + 420) - 210
        for (dx, dy, rx, ry) in [(0, 0, 110, 44), (-84, 16, 80, 34), (86, 14, 76, 32), (16, -30, 66, 36)]:
            d.ellipse((x + dx * sc - rx * sc, y + dy * sc - ry * sc,
                       x + dx * sc + rx * sc, y + dy * sc + ry * sc),
                      fill=(255, 255, 255, 140))
    img.alpha_composite(lay)


def leaves(img, t, n=6):
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(n):
        ph = (t * 0.20 + k * 0.171) % 1.0
        x = 130 + (k * 149) % 820 + math.sin(t * 1.5 + k * 1.7) * 42
        y = 430 + ph * 1250
        a = int(200 * min(1.0, (1 - ph) * 5))
        if a <= 0:
            continue
        d.ellipse((x - 15, y - 8, x + 15, y + 8), fill=LEAF_L + (a,))


def zzz(img, x, y, t):
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(3):
        ph = ((t * 0.5) + k * 0.34) % 1.0
        size = int(34 + 44 * ph)
        a = int(235 * (1 - ph) ** 1.2)
        if a <= 6:
            continue
        f = base.F(base.LAT_B, size)
        d.text((x + 46 * ph + 14 * math.sin(t * 1.6 + k), y - 150 * ph), "z",
               font=f, fill=(52, 60, 110, a))


VEIL = Image.new("RGBA", (W, H), (6, 16, 12, 214))


def camera(img, t):
    p = max(0.0, min(1.0, t / DUR))
    z = 1.0 + 0.065 * p
    for bt in [b[0] for b in BEAT_T[1:4]]:
        dd = t - bt
        if 0 <= dd < 0.35:
            z += 0.018 * (1 - dd / 0.35)
    cw, ch = W / z, H / z
    cx = W / 2 + math.sin(t * 0.30) * 22
    cy = H / 2 + (p - 0.5) * 40
    x0 = max(0.0, min(W - cw, cx - cw / 2))
    y0 = max(0.0, min(H - ch, cy - ch / 2))
    return img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.LANCZOS)


def falling_cap(img, col, x0, y0, x1, y1, p):
    if p >= 1.0:
        return
    x = x0 + (x1 - x0) * p
    y = y0 + (y1 - y0) * (p ** 1.5)
    paste_center(img, FALL_CAPS[CAPS.index(col)], x, y)


# ------------------------------------------------------------------ frame
def frame(i):
    t = i / FPS
    img = BG_SKY.copy()
    draw_clouds(img, t)
    img.alpha_composite(BG_FG)
    leaves(img, t)

    if t < BEAT_T[1][0]:                       # ---------- 1 hook
        paste_center(img, SLEEPER, SLEEP_AT[0], SLEEP_AT[1])
        zzz(img, 470, 1500, t)
        paste_center(img, BASKET_EMPTY, BASKET_AT[0], BASKET_AT[1])
        for k, (mx, my) in enumerate(TREE_M):
            paste_center(img, MONKEY_CAP[k], mx, my + 8 * math.sin(t * 2.6 + k * 1.4))
        img = camera(img, t)
        base.centered(img, L1, TEXT_AT)        # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                     # ---------- 2 setup
        tl = t - BEAT_T[1][0]
        paste_center(img, SLEEPER, SLEEP_AT[0], SLEEP_AT[1])
        zzz(img, 470, 1500, t)
        paste_center(img, BASKET_EMPTY, BASKET_AT[0], BASKET_AT[1])
        # the other two monkeys keep their caps and sway
        for k in (0, 2):
            mx, my = TREE_M[k]
            paste_center(img, MONKEY_CAP[k], mx, my + 8 * math.sin(t * 2.6 + k * 1.4))
        # the middle monkey climbs down to the basket, takes a cap and climbs back
        if tl < 2.2:
            q = tl / 2.2
            x = 560 + (830 - 560) * q
            y = 606 + (1420 - 606) * (q ** 1.25)
            carry = None
        elif tl < 2.5:
            x, y = 830, 1420
            carry = CAPS[1]
        else:
            q = min(1.0, (tl - 2.5) / 2.1)
            x = 830 + (560 - 830) * q
            y = 1420 + (606 - 1420) * (q ** 0.8)
            carry = CAPS[1]
        paste_center(img, MONKEY_CLIMB, x, y + 6 * math.sin(t * 4.0))
        if carry is not None:
            paste_center(img, FALL_CAPS[CAPS.index(carry)], x + 92, y - 96)
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L2, TEXT_AT + 10, tl)

    elif t < BEAT_T[3][0]:                     # ---------- 3 turn
        tl = t - BEAT_T[2][0]
        paste_center(img, BASKET_EMPTY, BASKET_AT[0], BASKET_AT[1])
        # the seller wakes, sits up and throws his own red cap down
        if tl < 0.75:
            paste_center(img, SIT_CAP, SELLER_AT[0], SELLER_AT[1])
        else:
            paste_center(img, SIT_NOCAP, SELLER_AT[0], SELLER_AT[1])
            q = (tl - 0.75) / 1.0
            if q < 1.0:
                falling_cap(img, CAP_RED, 400, 1300, 600, 1620, q)
            else:
                paste_center(img, FALL_CAPS[0], 600, 1620)
        # the monkeys throw theirs down too
        for k, (mx, my) in enumerate(TREE_M):
            st = 1.5 + 0.22 * k
            if tl < st:
                paste_center(img, MONKEY_CAP[k], mx, my + 8 * math.sin(t * 2.6 + k * 1.4))
            else:
                paste_center(img, MONKEY_BARE, mx, my + 6 * math.sin(t * 2.2 + k))
                falling_cap(img, MONKEY_CAPS[k], mx, my - 70, 838 + (k - 1) * 74, 1450,
                            min(1.0, (tl - st) / 1.0))
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L3, TEXT_AT + 10, tl)

    elif t < BEAT_T[4][0]:                     # ---------- 4 moral
        tl = t - BEAT_T[3][0]
        paste_center(img, SIT_SMILE, SELLER_AT[0], SELLER_AT[1])
        paste_center(img, FALL_CAPS[0], 600, 1620)          # his own red cap, on the ground
        paste_center(img, BASKET_FULL, BASKET_AT[0], BASKET_AT[1])
        for k, (mx, my) in enumerate(TREE_M):
            paste_center(img, MONKEY_BARE, mx, my + 6 * math.sin(t * 2.0 + k * 1.2))
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L4, TEXT_AT + 20, tl)

    else:                                      # ---------- 5 end card
        tl = t - BEAT_T[4][0]
        paste_center(img, SIT_SMILE, SELLER_AT[0], SELLER_AT[1])
        paste_center(img, FALL_CAPS[0], 600, 1620)
        paste_center(img, BASKET_FULL, BASKET_AT[0], BASKET_AT[1])
        for k, (mx, my) in enumerate(TREE_M):
            paste_center(img, MONKEY_BARE, mx, my + 5 * math.sin(t * 1.8 + k * 1.2))
        img = camera(img, t)
        img.alpha_composite(VEIL)              # the day scene stays, veiled, behind the card
        e = base.ease_out(tl / 0.35)
        base.centered(img, E1, 205, dy=int(30 * (1 - e)), alpha=e)
        e2 = base.ease_out((tl - 0.25) / 0.30)
        if e2 > 0:
            k = 0.9 + 0.1 * e2 + 0.02 * math.sin(tl * 5.0) * e2
            base.pill(img, 540, 365, 560, 132, "SUBSCRIBE", size=54, k=k)
        e3 = base.ease_out((tl - 0.55) / 0.30)
        if e3 > 0:
            base.centered(img, E2, 465, dy=int(24 * (1 - e3)), alpha=e3)
        e4 = base.ease_out((tl - 0.80) / 0.30)
        if e4 > 0:
            base.centered(img, E3, 585, dy=int(24 * (1 - e4)), alpha=e4)
            base.centered(img, E4, 661, dy=int(24 * (1 - e4)), alpha=e4)
        e5 = base.ease_out((tl - 1.05) / 0.30)
        if e5 > 0:
            base.centered(img, E5, 772, dy=int(24 * (1 - e5)), alpha=e5)

    return img.convert("RGB")


def render_frames(a=0, b=NF):
    OUT.joinpath("frames").mkdir(parents=True, exist_ok=True)
    for i in range(a, b):
        frame(i).save(OUT / "frames" / f"{i:04d}.png")
        if i % 60 == 0:
            print("frame", i, flush=True)


def build_audio():
    names = ["f1", "f2", "f3", "f4", "f5"]
    track = None
    sr = None
    for name, at in zip(names, VO_AT):
        w = wave.open(str(OUT / f"{name}.wav"))
        sr = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
        if track is None:
            track = np.zeros(int(sr * DUR), np.float32)
        st = int(at * sr)
        en = min(len(track), st + len(data))
        track[st:en] += data[: en - st]
        print(f"  voice {name}: {len(data)/sr:.2f}s at {at:.2f}s -> {at + len(data)/sr:.2f}s")
    fade = int(sr * 0.005)
    for at in VO_AT:
        st = int(at * sr)
        track[st:st + fade] *= np.linspace(0, 1, fade)
    peak = np.max(np.abs(track)) or 1.0
    vrms = float(np.sqrt((track ** 2).mean())) or 1.0
    track = track / peak * 0.89 * 32767.0
    bed = base.music_bed(len(track), sr)                 # a quiet warm bed under the voice
    track = track + bed * (vrms / peak) * 0.89 * 32767.0 * base.MUSIC_GAIN
    track = np.clip(track, -32767, 32767)
    w = wave.open(str(OUT / "vo.wav"), "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(track.astype(np.int16).tobytes()); w.close()
    print("vo.wav", len(track) / sr, "s")


def encode():
    vo, norm = OUT / "vo.wav", OUT / "vo_norm.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vo),
                    "-af", "loudnorm=I=-11.5:TP=-1.5:LRA=11", "-ar", "44100", "-ac", "2", str(norm)],
                   check=True)
    mp4 = OUT / "friend_short.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                    "-framerate", str(FPS), "-i", str(OUT / "frames" / "%04d.png"), "-i", str(norm),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-profile:v", "high",
                    "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "160k",
                    "-ar", "44100", "-t", str(DUR), "-movflags", "+faststart", str(mp4)], check=True)
    print("wrote", mp4)


# --------------------------------------------------------------- the voice
# The 5 spoken Tamil lines (one per beat). The daily run rewrites this list
# together with TEXT above. `python3 render_friend.py voice` synthesises
# out/f1..f5.wav with the local indic-tiny-tts model (CC-BY 4.0, CPU).
VO = [
    "தொப்பி எல்லாம் குரங்கு தலையில!",
    "வியாபாரி மரத்தடியில் தூங்கினான். குரங்குகள் தொப்பி எடுத்தன.",
    "அவன் தன் தொப்பியை வீசினான். குரங்குகளும் வீசின!",
    "யோசித்தால் வழி பிறக்கும்!",
    "தினமும் கதை. சப்ஸ்கிரைப் பண்ணுங்க!",
]


def voice():
    import os
    d = os.environ.get("HF_TTS_DIR", "hf-tts")
    if d not in sys.path:
        sys.path.insert(0, d)
    from indic_tiny_tts import TinyTTSOnnx
    tts = TinyTTSOnnx.from_pretrained(d, threads=4)
    OUT.mkdir(parents=True, exist_ok=True)
    for k, txt in enumerate(VO, 1):
        wav = tts.synthesize(txt, voice="male", speed=1.0)
        tts.save_wav(wav, str(OUT / f"f{k}.wav"))
        print("f%d %.2f s  %s" % (k, len(wav) / tts.sample_rate, txt[:40]), flush=True)
    print("voice done")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "frames"
    if cmd == "still":
        OUT.joinpath("still").mkdir(parents=True, exist_ok=True)
        for tt in [float(x) for x in sys.argv[2:]]:
            frame(int(round(tt * FPS))).save(OUT / "still" / f"t{tt:05.2f}.png")
            print("still", tt)
    elif cmd == "frames":
        render_frames()
    elif cmd == "voice":
        voice()
    elif cmd == "audio":
        build_audio()
    elif cmd == "encode":
        encode()

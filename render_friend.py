#!/usr/bin/env python3
"""
render_friend.py — the daily 20-second Tamil story Short made FOR A FRIEND.

Same code-drawn flat-vector look as the channel's story_scene.py (PIL shapes
only, Tamil type over the picture, one local indic-tiny-tts clip per beat),
but this one is never published on @bossbaby449 — it is mailed to the friend.

Story today (2026-12-30): சிங்கமும் தந்திரமான முயலும் (the lion and the clever
rabbit — Panchatantra).  A NIGHT palette: a moonlit village well under a big
moon and a sky full of stars; a lion leans over the rim and sees its own
reflection in the water, leaps in, and the little rabbit hops home.

    python3 render_friend.py still 0.0 4.5 10.0 14.5
    python3 render_friend.py frames
    python3 render_friend.py audio
    python3 render_friend.py encode
"""
import json, math, random, subprocess, sys, wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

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
# NIGHT — deep indigo sky with a big moon and a field of stars, cool blue
# hills, blue-grey moonlit grass, a stone well with dark water.  Every colour
# in the scene comes from this block.
SKY_TOP = (10, 16, 46)
SKY_BOT = (40, 56, 112)
MOON = (250, 244, 206)
MOON_D = (226, 214, 168)
MOON_X, MOON_Y, MOON_R = 858, 622, 84
HILL1 = (22, 32, 68)
HILL2 = (16, 24, 54)
GRASS = (26, 38, 66)
GRASS_L = (44, 60, 96)
GRASS_D = (15, 22, 42)
STONE = (74, 82, 112)
STONE_L = (110, 120, 152)
STONE_D = (42, 48, 74)
WATER = (18, 32, 68)
WATER_HI = (128, 160, 216)
MOON_REF = (248, 240, 198)
TREE = (14, 20, 42)
TREE_L = (24, 32, 60)
LION = (208, 154, 76)
LION_D = (166, 114, 50)
LION_L = (236, 190, 116)
LION_BELLY = (240, 216, 166)
MANE = (122, 78, 38)
MANE_L = (158, 106, 54)
MANE_D = (86, 54, 26)
RABBIT = (190, 180, 168)
RABBIT_L = (216, 206, 192)
RABBIT_D = (140, 130, 122)
RABBIT_BELLY = (234, 228, 216)
DARK = (18, 16, 28)
WHITE = (255, 255, 255)
CREAM = (255, 246, 224)
STROKE = (10, 14, 36)

HORIZON = 1150
TEXT_AT = 196

# the stone well (centre of the rim ellipse)
RIM_CX, RIM_CY = 700, 1300
RIM_RX, RIM_RY = 250, 80
WATER_BOX = (512, 1262, 888, 1350)        # the water ellipse inside the rim
WATER_W = WATER_BOX[2] - WATER_BOX[0]
WATER_H = WATER_BOX[3] - WATER_BOX[1]

LION_X = 272
LION_FOOT = 1700
LION_SCALE = 1.0
RABBIT_X = 862
RABBIT_FOOT = 1752
RABBIT_SCALE = 0.92


def S(*v):
    return tuple(int(x * SS) for x in v)


def dk(c, k=0.78):
    return tuple(int(v * k) for v in c)


def mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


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

    # the moon and its halo
    for k, a in ((3.4, 16), (2.5, 26), (1.8, 40), (1.35, 58)):
        d.ellipse(S(MOON_X - MOON_R * k, MOON_Y - MOON_R * k,
                    MOON_X + MOON_R * k, MOON_Y + MOON_R * k), fill=MOON + (a,))
    d.ellipse(S(MOON_X - MOON_R, MOON_Y - MOON_R, MOON_X + MOON_R, MOON_Y + MOON_R), fill=MOON)
    for (dx, dy, rr) in [(-28, -16, 22), (24, 14, 26), (-6, 34, 15), (30, -32, 12)]:
        d.ellipse(S(MOON_X + dx - rr, MOON_Y + dy - rr,
                    MOON_X + dx + rr, MOON_Y + dy + rr), fill=MOON_D)

    # a field of baked stars
    random.seed(77)
    for k in range(190):
        sx = random.randint(0, W)
        sy = random.randint(0, 1110)
        if (sx - MOON_X) ** 2 + (sy - MOON_Y) ** 2 < (MOON_R * 2.2) ** 2:
            continue
        rr = random.choice([2, 2, 2, 3, 3, 4])
        a = random.randint(120, 240)
        d.ellipse(S(sx - rr, sy - rr, sx + rr, sy + rr), fill=(226, 232, 255, a))
    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


def bg_fg():
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")

    # two blue hills behind the village
    d.ellipse(S(-220, HORIZON - 250, 620, HORIZON + 300), fill=HILL1)
    d.ellipse(S(430, HORIZON - 190, 1340, HORIZON + 300), fill=HILL2)

    # the ground: a soft gradient from the far grass to the near grass
    steps = 96
    for k in range(steps):
        q = k / (steps - 1.0)
        y0 = HORIZON + (H - HORIZON) * k / steps
        y1 = HORIZON + (H - HORIZON) * (k + 1) / steps + 1
        c = tuple(int(GRASS_L[i] * (1 - q) + GRASS_D[i] * q) for i in range(3))
        d.rectangle(S(0, y0, W, y1), fill=c)
    random.seed(23)
    for k in range(30):
        px = random.randint(-60, W + 60)
        py = random.randint(HORIZON + 30, H + 40)
        rx = random.uniform(70, 190)
        ry = rx * random.uniform(0.30, 0.52)
        q = (py - HORIZON) / float(H - HORIZON)
        base_c = mix(GRASS_L, GRASS_D, q)
        d.ellipse(S(px - rx, py - ry, px + rx, py + ry),
                  fill=mix(base_c, GRASS_L if k % 2 else GRASS_D, 0.17))

    # the moonlit dirt path curving past the well, coming toward the viewer
    d.polygon([S(120, HORIZON), S(560, HORIZON), S(700, H), S(-40, H)], fill=(48, 58, 92))
    d.polygon([S(200, HORIZON), S(500, HORIZON), S(540, H), S(60, H)], fill=(60, 72, 110))
    for (px, py, pr) in [(250, 1300, 12), (430, 1360, 9), (330, 1440, 14), (500, 1520, 11),
                         (200, 1580, 13), (420, 1700, 12), (260, 1800, 15), (470, 1860, 13)]:
        d.ellipse(S(px - pr, py - pr * 0.6, px + pr, py + pr * 0.6), fill=(34, 42, 70))

    # grass tufts and stones so the bottom third is never flat
    random.seed(11)
    for k in range(74):
        gx = random.randint(-10, W + 10)
        gy = random.randint(HORIZON + 6, H - 10)
        if 520 < gx < 900 and gy > 1200:      # keep the well clear
            continue
        s = random.uniform(0.7, 1.5)
        c = GRASS_D if k % 3 else GRASS_L
        for j in (-1, 0, 1):
            d.line(S(gx + j * 9 * s, gy, gx + j * 13 * s, gy - 34 * s), fill=c,
                   width=int(7 * SS))
    for k in range(28):
        px = random.randint(20, W - 20)
        py = random.randint(HORIZON + 20, H - 30)
        pr = random.uniform(4, 9)
        d.ellipse(S(px - pr, py - pr * 0.7, px + pr, py + pr * 0.7), fill=STONE_D)

    # a low stone wall along the horizon
    d.rectangle(S(0, HORIZON - 46, W, HORIZON + 6), fill=(40, 48, 78))
    d.rectangle(S(0, HORIZON - 46, W, HORIZON - 32), fill=(66, 78, 114))
    for k in range(0, W, 96):
        d.line(S(k, HORIZON - 44, k, HORIZON + 4), fill=(30, 36, 62), width=int(5 * SS))

    # two night trees behind the wall, left and right
    for (tx, th, tw) in ((96, 300, 118), (986, 250, 96)):
        d.rectangle(S(tx - 16, HORIZON - th, tx + 16, HORIZON - 30), fill=TREE)
        for (dx, dy, rr) in [(0, -th - 10, tw), (-tw * 0.75, -th + 30, tw * 0.72),
                             (tw * 0.72, -th + 26, tw * 0.66), (0, -th - 86, tw * 0.74)]:
            d.ellipse(S(tx + dx - rr, HORIZON + dy - rr * 0.82,
                        tx + dx + rr, HORIZON + dy + rr * 0.82), fill=TREE)
        for (dx, dy, rr) in [(-tw * 0.5, -th - 40, tw * 0.34), (tw * 0.36, -th - 20, tw * 0.3)]:
            d.ellipse(S(tx + dx - rr, HORIZON + dy - rr * 0.8,
                        tx + dx + rr, HORIZON + dy + rr * 0.8), fill=TREE_L)

    # ---- the stone well ------------------------------------------------
    def wl(y):        # left edge of the well body at height y
        return 452 + (y - RIM_CY) * 62.0 / 406.0

    def wr(y):        # right edge
        return 948 - (y - RIM_CY) * 62.0 / 406.0

    # shadow on the grass
    d.ellipse(S(400, 1660, 1000, 1780), fill=(12, 18, 36, 120))
    # the body
    d.polygon([S(wl(RIM_CY), RIM_CY), S(wr(RIM_CY), RIM_CY),
               S(wr(1706), 1706), S(wl(1706), 1706)], fill=STONE)
    # left in shade, right in moonlight
    d.polygon([S(wl(RIM_CY), RIM_CY), S(wl(RIM_CY) + 120, RIM_CY),
               S(wl(1706) + 120, 1706), S(wl(1706), 1706)], fill=STONE_D)
    d.polygon([S(wr(RIM_CY) - 90, RIM_CY), S(wr(RIM_CY), RIM_CY),
               S(wr(1706), 1706), S(wr(1706) - 90, 1706)], fill=STONE_L)
    # stone courses
    for y in range(RIM_CY + 52, 1700, 78):
        d.line(S(wl(y), y, wr(y), y), fill=STONE_D, width=int(6 * SS))
    for row, y in enumerate(range(RIM_CY + 52, 1700, 78)):
        for j, gx in enumerate(range(0, 8)):
            x = wl(y) + (j + (0.5 if row % 2 else 0.0)) * 62.0
            if x < wr(y) - 10:
                d.line(S(x, y, x + 4, y + 78), fill=STONE_D, width=int(5 * SS))
    # the rim: a stone ring seen from above
    d.ellipse(S(RIM_CX - RIM_RX, RIM_CY - RIM_RY, RIM_CX + RIM_RX, RIM_CY + RIM_RY), fill=STONE_L)
    d.ellipse(S(RIM_CX - RIM_RX + 24, RIM_CY - RIM_RY + 18,
                RIM_CX + RIM_RX - 24, RIM_CY + RIM_RY - 18), fill=STONE)
    for j in range(16):                     # radial joints on the rim
        a = j * math.pi / 8.0 + 0.12
        d.line(S(RIM_CX + math.cos(a) * (RIM_RX - 26), RIM_CY + math.sin(a) * (RIM_RY - 19),
                 RIM_CX + math.cos(a) * (RIM_RX - 2), RIM_CY + math.sin(a) * (RIM_RY - 2)),
               fill=STONE_D, width=int(6 * SS))
    # the dark hole and the water
    d.ellipse(S(RIM_CX - RIM_RX + 50, RIM_CY - RIM_RY + 24,
                RIM_CX + RIM_RX - 50, RIM_CY + RIM_RY - 24), fill=(8, 12, 26))
    d.ellipse(S(WATER_BOX[0], WATER_BOX[1], WATER_BOX[2], WATER_BOX[3]), fill=WATER)

    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


BG_SKY = bg_sky()
BG_FG = bg_fg()


# ----------------------------------------------------------------- sprites
def _lion_parts(scale, look, mouth, stride, tail):
    """The lion, side view facing right.  Local box 620 x 480 at scale 1,
    feet on the bottom edge."""
    w, h = int(620 * scale), int(480 * scale)
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    k = SS * scale

    def E(box, c):
        d.ellipse([v * k for v in box], fill=c)

    def P(pts, c):
        d.polygon([(x * k, y * k) for (x, y) in pts], fill=c)

    # ---- tail with its tuft ----
    for j in range(10):
        p = j / 9.0
        tx = 180 - 98 * p + 12 * tail * math.sin(p * 3.0)
        ty = 306 - 88 * p - 20 * tail * p
        rr = 24 - 8 * p
        E((tx - rr, ty - rr, tx + rr, ty + rr), LION if p < 0.82 else MANE_D)

    # ---- back legs ----
    for (lx, ph) in ((232, 0.0), (282, math.pi)):
        sw = 14 * math.sin(stride + ph)
        E((lx - 30 + sw, 348, lx + 30 + sw, 464), LION_D)
        E((lx - 34 + sw, 436, lx + 40 + sw, 480), LION_D)
    # ---- front legs ----
    for (lx, ph) in ((392, math.pi), (444, 0.0)):
        sw = 14 * math.sin(stride + ph)
        E((lx - 30 + sw, 346, lx + 30 + sw, 462), LION)
        E((lx - 34 + sw, 434, lx + 40 + sw, 478), LION_D)

    # ---- body ----
    E((150, 198, 456, 402), LION)
    E((206, 300, 452, 404), LION_BELLY)
    E((190, 208, 366, 268), LION_L)

    # ---- head ----
    hy = -26 * look
    hcx, hcy = 452, 158 + hy
    for j in range(16):
        a = j * math.pi / 8.0 + 0.20
        mx = hcx + math.cos(a) * 68
        my = hcy + math.sin(a) * 68
        E((mx - 50, my - 50, mx + 50, my + 50), MANE if j % 2 else MANE_L)
    E((hcx - 58, hcy - 58, hcx + 58, hcy + 58), LION)
    # ears
    for ex in (-30, 34):
        E((hcx + ex - 22, hcy - 100, hcx + ex + 22, hcy - 56), LION)
        E((hcx + ex - 11, hcy - 90, hcx + ex + 11, hcy - 68), (232, 168, 140))
    # muzzle
    E((hcx + 18, hcy + 6, hcx + 118, hcy + 78), LION_BELLY)
    E((hcx + 92, hcy + 18, hcx + 120, hcy + 46), DARK)          # nose
    if mouth > 0.02:                                            # open, roaring
        P([(hcx + 26, hcy + 56), (hcx + 112, hcy + 50),
           (hcx + 34, hcy + 62 + 56 * mouth)], (150, 44, 56))
        P([(hcx + 44, hcy + 60), (hcx + 98, hcy + 55),
           (hcx + 48, hcy + 66 + 26 * mouth)], (206, 92, 96))
    # eye
    E((hcx + 36, hcy - 22, hcx + 68, hcy + 8), DARK)
    E((hcx + 42, hcy - 16, hcx + 54, hcy - 4), WHITE)
    # a couple of whiskers
    for (dy0, dy1) in ((38, 26), (46, 50)):
        d.line(S(hcx + 104, hcy + dy0, hcx + 152, hcy + dy1), fill=LION_D, width=int(4 * SS))

    return im.resize((w, h), Image.LANCZOS)


def _rabbit_parts(scale, ear=0.0, mouth=0.0):
    """The little rabbit, side view facing right.  Local box 220 x 210."""
    w, h = int(220 * scale), int(210 * scale)
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    k = SS * scale

    def E(box, c):
        d.ellipse([v * k for v in box], fill=c)

    ex = 12 * ear
    # ears
    E((94 - ex, 6, 124 - ex, 96), RABBIT_D)
    E((120 + ex, 4, 152 + ex, 98), RABBIT_D)
    E((100 - ex, 14, 118 - ex, 88), RABBIT_L)
    E((126 + ex, 12, 146 + ex, 90), RABBIT_L)
    # tail
    E((30, 132, 80, 182), RABBIT_BELLY)
    # body
    E((52, 96, 168, 206), RABBIT)
    E((70, 152, 162, 206), RABBIT_BELLY)
    # legs
    E((58, 176, 116, 210), RABBIT_D)
    E((120, 176, 178, 210), RABBIT_D)
    # head
    E((104, 68, 190, 152), RABBIT)
    # eye
    E((150, 100, 172, 122), DARK)
    E((154, 104, 162, 112), WHITE)
    # nose
    E((176, 116, 192, 132), (230, 148, 154))
    if mouth > 0.02:
        E((156, 134, 178, 134 + 16 * mouth), (150, 60, 70))
    return im.resize((w, h), Image.LANCZOS)


def water_mask():
    m = Image.new("L", (WATER_W, WATER_H), 0)
    ImageDraw.Draw(m).ellipse((0, 0, WATER_W - 1, WATER_H - 1), fill=255)
    return m


WMASK = water_mask()


def reflection_layer(alpha):
    """the lion's face, flipped, as it looks up from the water"""
    lay = Image.new("RGBA", (WATER_W, WATER_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    cx, cy = WATER_W // 2, WATER_H // 2
    # mane
    d.ellipse((cx - 118, cy - 34, cx + 118, cy + 34), fill=mix(WATER, MANE_L, 0.80))
    for k in range(12):
        a = k * math.pi / 6.0
        bx, by = cx + math.cos(a) * 108, cy + math.sin(a) * 28
        d.ellipse((bx - 22, by - 16, bx + 22, by + 16), fill=mix(WATER, MANE, 0.80))
    # face
    d.ellipse((cx - 66, cy - 24, cx + 66, cy + 24), fill=mix(WATER, LION, 0.78))
    # muzzle and nose
    d.ellipse((cx + 6, cy - 14, cx + 84, cy + 18), fill=mix(WATER, LION_BELLY, 0.74))
    d.ellipse((cx + 54, cy - 6, cx + 76, cy + 8), fill=mix(WATER, DARK, 0.60))
    # eyes
    for ex in (-34, 2):
        d.ellipse((cx + ex - 11, cy - 16, cx + ex + 11, cy + 2), fill=mix(WATER, DARK, 0.62))
    a = lay.getchannel("A").point(lambda v: int(v * alpha))
    lay.putalpha(ImageChops.multiply(a, WMASK))
    return lay


# ------------------------------------------------------------------- text
def hook_layer(lines, size=94):
    s = base.fit_size(lines, base.DISP, size, 820)
    return base.layer_from_lines(lines, base.DISP, s, CREAM, stroke=12, stroke_fill=STROKE)


def line_layer(lines, size=72):
    s = base.fit_size(lines, base.TAM_B, size, 800)
    return base.layer_from_lines(lines, base.TAM_B, s, CREAM, stroke=9, stroke_fill=STROKE)


TEXT = {
    "b1": ["சிங்கத்தை வென்றது", "ஒரு சின்ன முயலா?!"],
    "b2": ["தினமும் ஒரு விலங்கு", "சிங்கத்துக்கு இரை"],
    "b3": ["கிணற்றில் இருப்பது", "உன் நிழல்தான்!"],
    "b4": ["உடல் பலத்தை விட", "அறிவே பலம்!"],
}
END_CREAM = (255, 246, 224)
END_STROKE = (8, 12, 34)
END_ACCENT = (255, 226, 140)


def end_layer(lines, size, fill, path=None):
    path = path or base.LAT_B
    s = base.fit_size(lines, path, size, 760)
    return base.layer_from_lines(lines, path, s, fill, stroke=6, stroke_fill=END_STROKE)


E1 = end_layer(["New Shorts daily on YouTube"], 62, END_CREAM)
E2 = end_layer(["@bossbaby449"], 62, END_ACCENT)
E3 = end_layer(["Follow on Instagram"], 52, END_CREAM)
E4 = end_layer(["@bossbaby25567"], 58, END_ACCENT)
E5 = end_layer(["தினமும் புதிய கதைகள்"], 54, (226, 232, 255), path=base.TAM_B)

L1 = hook_layer(TEXT["b1"], 92)
L2 = line_layer(TEXT["b2"], 72)
L3 = line_layer(TEXT["b3"], 72)
L4 = line_layer(TEXT["b4"], 88)


# ------------------------------------------------------------ moving bits
STARS = []
random.seed(91)
for _ in range(34):
    STARS.append((random.randint(20, W - 20), random.randint(30, 1060),
                  random.choice([3, 4, 5, 6]), random.uniform(0, 6.28)))

CLOUDS = [(70, 330, 1.0), (540, 210, 0.86), (900, 470, 0.92)]


def twinkle(img, t):
    d = ImageDraw.Draw(img, "RGBA")
    for (sx, sy, rr, ph) in STARS:
        a = int(110 + 120 * (0.5 + 0.5 * math.sin(t * 2.4 + ph)))
        d.ellipse((sx - rr, sy - rr, sx + rr, sy + rr), fill=(232, 238, 255, a))


def draw_clouds(img, t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for (x0, y, sc) in CLOUDS:
        x = (x0 + t * 11) % (W + 460) - 230
        for (dx, dy, rx, ry) in [(0, 0, 120, 30), (-90, 12, 84, 22), (94, 10, 80, 20),
                                 (18, -22, 70, 24)]:
            d.ellipse((x + dx * sc - rx * sc, y + dy * sc - ry * sc,
                       x + dx * sc + rx * sc, y + dy * sc + ry * sc),
                      fill=(96, 116, 178, 46))
    img.alpha_composite(lay)


FIREFLIES = [(140, 1620, 0.0), (330, 1500, 1.3), (900, 1600, 2.2), (980, 1420, 3.1),
             (180, 1380, 4.0), (610, 1780, 5.2), (430, 1820, 0.7), (860, 1840, 2.7)]


def fireflies(img, t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for (fx, fy, ph) in FIREFLIES:
        x = fx + 46 * math.sin(t * 0.9 + ph)
        y = fy + 30 * math.sin(t * 1.3 + ph * 1.7)
        a = int(70 + 130 * (0.5 + 0.5 * math.sin(t * 3.0 + ph)))
        d.ellipse((x - 14, y - 14, x + 14, y + 14), fill=(255, 232, 140, a // 3))
        d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(255, 240, 170, a))
    img.alpha_composite(lay)


def water_shimmer(img, t):
    """moving moon glints on the water"""
    lay = Image.new("RGBA", (WATER_W, WATER_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    for k in range(4):
        p = (t * 0.55 + k * 0.27) % 1.0
        x = 40 + p * (WATER_W - 80)
        y = 26 + k * 10 + 4 * math.sin(t * 2.0 + k)
        a = int(120 * math.sin(math.pi * p))
        if a > 0:
            d.rounded_rectangle((x - 26, y - 3, x + 26, y + 3), radius=3,
                                fill=MOON_REF + (a,))
    lay.putalpha(ImageChops.multiply(lay.getchannel("A"), WMASK))
    img.alpha_composite(lay, (WATER_BOX[0], WATER_BOX[1]))


def ripples(img, tl, dur=1.6, strength=1.0):
    """expanding rings on the well water, starting at tl = 0"""
    if tl < 0 or tl > dur:
        return
    lay = Image.new("RGBA", (WATER_W, WATER_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    for k in range(3):
        p = (tl / dur + k * 0.33) % 1.0
        rx = 26 + p * 150
        ry = rx * 0.30
        a = int(190 * (1 - p) * strength)
        if a > 0:
            d.ellipse((WATER_W / 2 - rx, WATER_H / 2 - ry,
                       WATER_W / 2 + rx, WATER_H / 2 + ry),
                      outline=(210, 226, 255, a), width=4)
    lay.putalpha(ImageChops.multiply(lay.getchannel("A"), WMASK))
    img.alpha_composite(lay, (WATER_BOX[0], WATER_BOX[1]))


def splash(img, tl):
    """a crown of water and droplets over the well when the lion goes in"""
    if tl < 0 or tl > 1.2:
        return
    p = tl / 1.2
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = RIM_CX, RIM_CY + 8
    # a crown of water: spikes rising out of the well
    a = int(225 * (1 - p * 0.55))
    if a > 0:
        d.ellipse((cx - 130, cy - 14, cx + 130, cy + 20), fill=(140, 172, 228, int(a * 0.8)))
        for k in range(7):
            t_ = k / 6.0
            x = cx + (t_ - 0.5) * 244
            hgt = (56 + 130 * math.sin(math.pi * t_)) * math.sin(math.pi * min(1.0, p * 1.5))
            wd = 13 + 7 * math.sin(math.pi * t_)
            if hgt > 6:
                d.polygon([(x - wd, cy + 8), (x - 4, cy - hgt), (x + 4, cy - hgt),
                           (x + wd, cy + 8)], fill=(198, 222, 252, a))
                d.polygon([(x - wd * 0.4, cy + 8), (x - 2, cy - hgt), (x + 2, cy - hgt),
                           (x + wd * 0.4, cy + 8)], fill=(236, 245, 255, a))
    # droplets
    for k in range(11):
        ang = -math.pi * (0.10 + 0.80 * (k / 10.0))
        sp = 170 + 60 * ((k * 37) % 5) / 4.0
        x = cx + math.cos(ang) * sp * p * 1.4
        y = cy + math.sin(ang) * sp * p * 1.25 + 340 * p * p
        r = 13 * (1 - p * 0.55)
        a = int(235 * (1 - p))
        if a > 0:
            d.ellipse((x - r, y - r, x + r, y + r), fill=(214, 232, 255, a))


VEIL = Image.new("RGBA", (W, H), (8, 12, 34, 206))


def camera(img, t):
    p = max(0.0, min(1.0, t / DUR))
    z = 1.0 + 0.062 * p
    for bt in [b[0] for b in BEAT_T[1:4]]:
        dd = t - bt
        if 0 <= dd < 0.35:
            z += 0.018 * (1 - dd / 0.35)
    cw, ch = W / z, H / z
    cx = W / 2 + math.sin(t * 0.30) * 20
    cy = H / 2 + (p - 0.5) * 36
    x0 = max(0.0, min(W - cw, cx - cw / 2))
    y0 = max(0.0, min(H - ch, cy - ch / 2))
    return img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.LANCZOS)


# ------------------------------------------------------------------ frame
def draw_lion(img, x, foot, look=0.0, mouth=0.0, stride=0.0, tail=0.0, dy=0.0,
              scale=LION_SCALE, alpha=1.0):
    spr = _lion_parts(scale, look, mouth, stride, tail)
    if alpha < 0.99:
        spr.putalpha(spr.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(spr, (int(x - spr.width / 2), int(foot - spr.height + dy)))
    return spr


def draw_rabbit(img, x, foot, ear=0.0, mouth=0.0, dy=0.0, scale=RABBIT_SCALE):
    spr = _rabbit_parts(scale, ear, mouth)
    img.alpha_composite(spr, (int(x - spr.width / 2), int(foot - spr.height + dy)))
    return spr


def frame(i):
    t = i / FPS
    img = BG_SKY.copy()
    twinkle(img, t)
    draw_clouds(img, t)
    img.alpha_composite(BG_FG)
    water_shimmer(img, t)
    fireflies(img, t)

    if t < BEAT_T[1][0]:                       # ---------- 1 hook
        draw_lion(img, LION_X, LION_FOOT, look=0.55, mouth=0.75 + 0.25 * math.sin(t * 9.0),
                  tail=math.sin(t * 2.6))
        draw_rabbit(img, RABBIT_X, RABBIT_FOOT, ear=math.sin(t * 3.0),
                    dy=-6 * abs(math.sin(t * 3.4)))
        img = camera(img, t)
        base.centered(img, L1, TEXT_AT)        # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                     # ---------- 2 setup
        tl = t - BEAT_T[1][0]
        # the rabbit hops over toward the well
        hop = 0.0
        for k in range(3):
            st = 0.35 + 1.30 * k
            p = (tl - st) / 0.85
            if 0 <= p < 1:
                hop = -70 * math.sin(math.pi * p)
        q = max(0.0, min(1.0, (tl - 0.2) / 3.6))
        rx = RABBIT_X + (772 - RABBIT_X) * q
        draw_rabbit(img, rx, RABBIT_FOOT, ear=0.6 * math.sin(tl * 7.0), dy=hop)
        draw_lion(img, LION_X, LION_FOOT, look=0.35, mouth=0.30,
                  tail=math.sin(t * 2.2))
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L2, TEXT_AT + 10, tl)

    elif t < BEAT_T[3][0]:                     # ---------- 3 turn
        tl = t - BEAT_T[2][0]
        # the lion leans over the rim and sees its own face in the water
        if tl < 2.75:
            draw_lion(img, LION_X, LION_FOOT, look=1.0, mouth=0.25,
                      tail=math.sin(t * 2.0))
            e = base.ease_out(min(1.0, tl / 0.9))
            img.alpha_composite(reflection_layer(e), (WATER_BOX[0], WATER_BOX[1]))
            ripples(img, tl - 0.2, 1.6, 0.8)
            draw_rabbit(img, 772, RABBIT_FOOT, ear=0.5 * math.sin(tl * 6.0),
                        mouth=0.5)
        elif tl < 3.45:                        # he roars and leaps into the well
            p = (tl - 2.75) / 0.70
            if p < 0.5:                        # up and over the rim
                q = p / 0.5
                draw_lion(img, LION_X + 330 * q, LION_FOOT, look=0.2, mouth=1.0,
                          dy=-250 * math.sin(math.pi * q * 0.5))
            else:                              # down the hole he goes
                q = (p - 0.5) / 0.5
                draw_lion(img, LION_X + 330 + 100 * q, LION_FOOT, look=0.1, mouth=0.8,
                          dy=-250 - 60 * q, scale=LION_SCALE * (1.0 - 0.62 * q),
                          alpha=1.0 - 0.5 * q)
            draw_rabbit(img, 772, RABBIT_FOOT, ear=0.8)
        else:                                  # gone — a splash and a quiet well
            splash(img, tl - 3.45)
            ripples(img, tl - 3.45, 1.2, 1.0)
            draw_rabbit(img, 772, RABBIT_FOOT, ear=0.5 * math.sin(tl * 6.0),
                        mouth=0.4)
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L3, TEXT_AT + 10, tl)

    elif t < BEAT_T[4][0]:                     # ---------- 4 moral
        tl = t - BEAT_T[3][0]
        # the rabbit hops up onto the rim, happy, under the moon
        hop = -52 * abs(math.sin(tl * 5.2)) if tl < 1.6 else 0.0
        draw_rabbit(img, 772, RABBIT_FOOT, ear=0.7 * math.sin(tl * 8.0),
                    mouth=0.35, dy=hop)
        ripples(img, (tl % 2.4) + 0.4, 1.6, 0.45)
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L4, TEXT_AT + 20, tl)

    else:                                      # ---------- 5 end card
        tl = t - BEAT_T[4][0]
        draw_rabbit(img, 772, RABBIT_FOOT, ear=0.4 * math.sin(t * 3.0),
                    mouth=0.3, dy=-8 * abs(math.sin(tl * 4.0)))
        img = camera(img, t)
        img.alpha_composite(VEIL)              # the night scene stays, veiled, behind the card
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
    "சிங்கத்தை வென்றது ஒரு சின்ன முயலா?",
    "தினமும் ஒரு விலங்கு சிங்கத்துக்கு இரையாக வேண்டும்.",
    "கிணற்றுக்குள் இருப்பது உன் நிழல்தான்!",
    "உடல் பலத்தை விட அறிவே பெரிய பலம்.",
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

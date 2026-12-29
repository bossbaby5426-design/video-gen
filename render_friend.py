#!/usr/bin/env python3
"""
render_friend.py — the daily 20-second Tamil story Short made FOR A FRIEND.

Same code-drawn flat-vector look as the channel's story_scene.py (PIL shapes
only, Tamil type over the picture, one local indic-tiny-tts clip per beat),
but this one is never published on @bossbaby449 — it is mailed to the friend.

Story today (2026-12-29): நரியும் திராட்சையும் (the fox and the grapes).
A DAWN palette: a village grape arbour (pandal) on two wooden posts, bunches
of purple grapes hanging high, and a hungry fox jumping for them under the
low morning sun until it gives up and calls them sour.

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
# DAWN — violet-blue sky at the top melting into peach at the horizon, a low
# sun on the right, cool lilac hills, warm grass.  Every colour in the scene
# comes from this block.
SKY_TOP = (104, 132, 194)
SKY_BOT = (255, 198, 148)
SUN = (255, 242, 198)
SUN_X, SUN_Y, SUN_R = 872, 918, 92
HILL1 = (150, 122, 148)
HILL2 = (122, 100, 130)
GRASS = (122, 142, 92)
GRASS_D = (96, 116, 74)
GRASS_L = (156, 176, 112)
DIRT = (182, 146, 114)
DIRT_L = (202, 168, 136)
DIRT_D = (150, 116, 88)
WOOD = (146, 104, 70)
WOOD_D = (106, 74, 50)
WOOD_L = (178, 134, 92)
LEAF = (78, 138, 84)
LEAF_D = (52, 104, 64)
LEAF_L = (120, 178, 104)
GRAPE = (112, 68, 154)
GRAPE_D = (78, 44, 112)
GRAPE_L = (156, 110, 202)
FOX = (234, 134, 58)
FOX_D = (198, 102, 40)
FOX_L = (250, 174, 98)
FOX_WHITE = (252, 246, 232)
DARK = (34, 24, 26)
INK = (34, 24, 30)
CREAM = (255, 246, 222)
BUBBLE = (255, 252, 240)

HORIZON = 1180
TEXT_AT = 196

# where the three grape bunches hang (centre of the bunch sprite)
GRAPE_AT = [(286, 792), (516, 744), (712, 806)]
# the arbour: two posts and a top beam
POST_L = (168, 246)          # x0, x1
POST_R = (860, 938)
POST_TOP, POST_BOT = 606, 1268
BEAM_Y0, BEAM_Y1 = 548, 622

FOX_X = 508
FOX_FOOT = 1692
FOX_SCALE = 1.12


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
    # the low dawn sun, right of centre
    for k, a in ((2.55, 30), (1.95, 52), (1.45, 78)):
        d.ellipse(S(SUN_X - SUN_R * k, SUN_Y - SUN_R * k,
                    SUN_X + SUN_R * k, SUN_Y + SUN_R * k), fill=SUN + (a,))
    d.ellipse(S(SUN_X - SUN_R, SUN_Y - SUN_R, SUN_X + SUN_R, SUN_Y + SUN_R), fill=SUN)
    for k in range(14):
        a = k * math.pi / 7 + 0.18
        d.line(S(SUN_X + math.cos(a) * SUN_R * 1.28, SUN_Y + math.sin(a) * SUN_R * 1.28,
                 SUN_X + math.cos(a) * SUN_R * 1.72, SUN_Y + math.sin(a) * SUN_R * 1.72),
               fill=SUN + (120,), width=int(9 * SS))
    # long dawn cloud streaks
    for (cx, cy, rw, rh, al) in [(250, 470, 300, 26, 70), (760, 388, 250, 22, 60),
                                 (430, 700, 340, 30, 58), (930, 760, 210, 20, 52),
                                 (120, 880, 220, 22, 46)]:
        d.ellipse(S(cx - rw, cy - rh, cx + rw, cy + rh), fill=(255, 226, 210, al))
        d.ellipse(S(cx - rw * 0.55, cy - rh * 1.7, cx + rw * 0.35, cy + rh * 0.6),
                  fill=(255, 236, 224, al))
    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


def bg_fg():
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")

    # two lilac hills behind the village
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
    # soft patches so the grass is not one flat tone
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

    # the dirt path the fox walks on, coming toward the viewer
    d.polygon([S(250, HORIZON), S(760, HORIZON), S(1010, H), S(-10, H)], fill=DIRT)
    d.polygon([S(330, HORIZON), S(690, HORIZON), S(830, H), S(170, H)], fill=DIRT_L)
    for (px, py, pr) in [(360, 1300, 12), (600, 1340, 9), (470, 1420, 14), (700, 1500, 11),
                         (250, 1560, 13), (820, 1680, 12), (330, 1740, 15), (640, 1820, 13)]:
        d.ellipse(S(px - pr, py - pr * 0.6, px + pr, py + pr * 0.6), fill=DIRT_D)

    # grass tufts and pebbles so the bottom third is never flat
    random.seed(11)
    for k in range(70):
        gx = random.randint(-10, W + 10)
        gy = random.randint(HORIZON + 6, H - 10)
        # keep the middle of the path clear
        if 220 < gx < 800 and gy > 1300:
            continue
        s = random.uniform(0.7, 1.5)
        c = GRASS_D if k % 3 else GRASS_L
        for j in (-1, 0, 1):
            d.line(S(gx + j * 9 * s, gy, gx + j * 13 * s, gy - 34 * s), fill=c,
                   width=int(7 * SS))
    for k in range(26):
        px = random.randint(20, W - 20)
        py = random.randint(HORIZON + 20, H - 30)
        pr = random.uniform(4, 9)
        d.ellipse(S(px - pr, py - pr * 0.7, px + pr, py + pr * 0.7), fill=DIRT_D)

    # a low garden wall along the horizon
    d.rectangle(S(0, HORIZON - 44, W, HORIZON + 6), fill=(176, 140, 116))
    d.rectangle(S(0, HORIZON - 44, W, HORIZON - 30), fill=(206, 172, 144))
    for k in range(0, W, 96):
        d.line(S(k, HORIZON - 42, k, HORIZON + 4), fill=(150, 118, 96), width=int(5 * SS))

    # ---- the grape arbour: two wooden posts and a beam
    for (x0, x1) in (POST_L, POST_R):
        d.rectangle(S(x0, POST_TOP, x1, POST_BOT), fill=WOOD)
        d.rectangle(S(x0, POST_TOP, x0 + 16, POST_BOT), fill=WOOD_L)
        d.rectangle(S(x1 - 16, POST_TOP, x1, POST_BOT), fill=WOOD_D)
        # a small cross brace
        d.line(S(x0 - 26, POST_BOT - 8, x1 + 26, POST_BOT - 60), fill=WOOD_D, width=int(12 * SS))
    d.rounded_rectangle(S(112, BEAM_Y0, 994, BEAM_Y1), radius=int(24 * SS), fill=WOOD)
    d.rounded_rectangle(S(112, BEAM_Y0, 994, BEAM_Y0 + 20), radius=int(10 * SS), fill=WOOD_L)
    d.rounded_rectangle(S(112, BEAM_Y1 - 20, 994, BEAM_Y1), radius=int(10 * SS), fill=WOOD_D)
    for bx in range(150, 980, 118):          # little bamboo ends poking up
        d.rectangle(S(bx - 9, BEAM_Y0 - 34, bx + 9, BEAM_Y0 + 10), fill=WOOD_L)
        d.rectangle(S(bx - 9, BEAM_Y0 - 34, bx - 2, BEAM_Y0 + 10), fill=WOOD)

    # the vine: a leafy mass along the beam
    random.seed(5)
    for k in range(46):
        lx = 120 + k * 19 + random.randint(-10, 10)
        ly = BEAM_Y0 + random.randint(-34, 26)
        rr = random.uniform(30, 52)
        c = LEAF if k % 2 else LEAF_D
        d.ellipse(S(lx - rr, ly - rr * 0.8, lx + rr, ly + rr * 0.8), fill=c)
        if k % 3 == 0:
            d.ellipse(S(lx - rr * 0.6, ly - rr * 0.9, lx + rr * 0.3, ly - rr * 0.1),
                      fill=LEAF_L)
    # a few short shoots with a leaf hanging under the beam
    for tx in (214, 404, 626, 842, 944):
        d.line(S(tx, BEAM_Y1 - 6, tx + 8, BEAM_Y1 + 46), fill=WOOD_D, width=int(7 * SS))
        d.ellipse(S(tx - 26, BEAM_Y1 + 34, tx + 40, BEAM_Y1 + 96), fill=LEAF_D)
        d.ellipse(S(tx - 16, BEAM_Y1 + 44, tx + 24, BEAM_Y1 + 78), fill=LEAF)

    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


# ----------------------------------------------------------------- sprites
def grape_sprite(scale=1.0):
    """one bunch of grapes hanging from a short stem"""
    w, h = int(200 * scale), int(300 * scale)
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")

    def E(x, y, r, c):
        d.ellipse(S((x - r) * scale, (y - r * 0.94) * scale,
                    (x + r) * scale, (y + r * 0.94) * scale), fill=c)

    # stem
    d.line(S(100 * scale, 4 * scale, 100 * scale, 74 * scale), fill=WOOD_D, width=int(12 * SS * scale))
    # leaf on the stem
    d.ellipse(S(70 * scale, 26 * scale, 150 * scale, 74 * scale), fill=LEAF)
    d.ellipse(S(86 * scale, 34 * scale, 138 * scale, 60 * scale), fill=LEAF_L)
    # berries: 4 rows narrowing to a point
    rows = [(96, 4, 30), (132, 5, 32), (172, 4, 30), (210, 3, 28), (242, 2, 25), (268, 1, 22)]
    for ri, (y, n, r) in enumerate(rows):
        span = n * 52
        for k in range(n):
            x = 100 - span / 2 + 26 + k * 52
            c = GRAPE if (k + ri) % 2 else GRAPE_D
            E(x, y, r + 1.5, dk(GRAPE_D, 0.72))
            E(x, y - 2, r, c)
            E(x - r * 0.30, y - r * 0.36, r * 0.30, GRAPE_L)
    return im.resize((w, h), Image.LANCZOS)


def _fox_parts(scale, look, mouth, stride, tail, ears):
    """Draw the fox on a transparent layer.  Local box is 500 x 420 at scale 1,
    feet on the bottom edge, facing right."""
    w, h = int(500 * scale), int(420 * scale)
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    k = SS * scale

    def E(box, c):
        d.ellipse([v * k for v in box], fill=c)

    def P(pts, c):
        d.polygon([(x * k, y * k) for (x, y) in pts], fill=c)

    # ---- tail (bushy, made of overlapping circles) ----
    for j in range(9):
        p = j / 8.0
        tx = 150 - 118 * p + 16 * tail * math.sin(p * 3.0)
        ty = 262 - 96 * p - 26 * tail * p
        rr = 52 - 20 * p
        E((tx - rr, ty - rr, tx + rr, ty + rr), FOX if p < 0.84 else FOX_WHITE)
    E((150 - 60, 262 - 60, 150 + 60, 262 + 60), FOX)

    # ---- back legs ----
    for (lx, ph) in ((196, 0.0), (240, math.pi)):
        sw = 16 * math.sin(stride + ph)
        E((lx - 24 + sw, 300, lx + 26 + sw, 396), FOX_D)
        E((lx - 20 + sw, 366, lx + 30 + sw, 412), FOX_D)
    # ---- front legs ----
    for (lx, ph) in ((300, math.pi), (346, 0.0)):
        sw = 16 * math.sin(stride + ph)
        E((lx - 24 + sw, 296, lx + 26 + sw, 392), FOX)
        E((lx - 20 + sw, 362, lx + 30 + sw, 410), FOX_D)

    # ---- body ----
    E((140, 186, 372, 332), FOX)
    E((236, 232, 372, 332), FOX_WHITE)
    E((176, 196, 320, 250), FOX_L)

    # ---- head (shifted up when the fox looks up) ----
    hy = -34 * look
    E((286, 92 + hy, 438, 238 + hy), FOX)
    E((352, 176 + hy, 444, 234 + hy), FOX_WHITE)        # cheek / chin
    # snout
    P([(398, 150 + hy), (486, 180 + hy), (398, 214 + hy)], FOX)
    E((462, 168 + hy, 492, 198 + hy), DARK)             # nose
    if mouth > 0.02:
        P([(392, 208 + hy), (470, 196 + hy), (392, 240 + hy + 22 * mouth)], FOX_D)
        P([(402, 214 + hy), (452, 204 + hy), (402, 232 + hy + 14 * mouth)], (188, 70, 74))
    # ears
    ear = 10 * ears
    P([(316, 108 + hy), (330 - ear, 30 + hy - ear), (372, 96 + hy)], FOX)
    P([(370, 96 + hy), (404, 26 + hy - ear), (430, 104 + hy)], FOX)
    P([(332, 96 + hy), (340 - ear, 52 + hy), (362, 92 + hy)], (232, 168, 150))
    P([(392, 92 + hy), (406, 50 + hy), (420, 100 + hy)], (232, 168, 150))
    # eye
    E((372, 128 + hy, 402, 158 + hy), DARK)
    E((378, 132 + hy, 388, 142 + hy), (255, 255, 255))

    return im.resize((w, h), Image.LANCZOS)


def bubble_sprite(lines, scale=1.0):
    """a speech bubble with Tamil type"""
    size = 66
    lay = base.layer_from_lines(lines, base.TAM_B, size, (146, 40, 46), stroke=0, gap=6)
    bw = lay.width + 96
    bh = lay.height + 60
    im = Image.new("RGBA", (bw * SS, (bh + 46) * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle(S(0, 0, bw, bh), radius=int(38 * SS), fill=BUBBLE,
                        outline=dk(BUBBLE, 0.72), width=int(7 * SS))
    d.polygon([S(bw * 0.34, bh - 4), S(bw * 0.26, bh + 44), S(bw * 0.52, bh - 4)], fill=BUBBLE)
    im.alpha_composite(lay, (int(48 * SS), int(30 * SS)))
    return im.resize((bw, bh + 46), Image.LANCZOS)


GRAPE_SPR = [grape_sprite(1.0) for _ in range(1)]
BUBBLE = bubble_sprite(["புளிக்கும்!"])

BG_SKY = bg_sky()
BG_FG = bg_fg()


# ------------------------------------------------------------------- text
def ink_layer(lines, size=72):
    s = base.fit_size(lines, base.TAM_B, size, 800)
    return base.layer_from_lines(lines, base.TAM_B, s, INK, stroke=9, stroke_fill=CREAM)


def hook_layer(lines, size=94):
    s = base.fit_size(lines, base.DISP, size, 820)
    return base.layer_from_lines(lines, base.DISP, s, INK, stroke=10, stroke_fill=CREAM)


TEXT = {
    "b1": ["எட்டாத திராட்சை", "புளிக்குமா?"],
    "b2": ["உயரமான பந்தலில்", "திராட்சைத் தொங்கியது"],
    "b3": ["தாவித் தாவியும்", "எட்டவே இல்லை!"],
    "b4": ["கிடைக்காததை", "இகழ்வது அறியாமை!"],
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
L4 = ink_layer(TEXT["b4"], 88)


# ------------------------------------------------------------ moving bits
CLOUDS = [(70, 300, 1.0), (520, 176, 0.86), (900, 430, 0.92)]


def draw_clouds(img, t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for (x0, y, sc) in CLOUDS:
        x = (x0 + t * 13) % (W + 460) - 230
        for (dx, dy, rx, ry) in [(0, 0, 120, 40), (-90, 14, 84, 30), (94, 12, 80, 28),
                                 (18, -26, 70, 32)]:
            d.ellipse((x + dx * sc - rx * sc, y + dy * sc - ry * sc,
                       x + dx * sc + rx * sc, y + dy * sc + ry * sc),
                      fill=(255, 232, 218, 128))
    img.alpha_composite(lay)


BIRDS = [(0.0, 760, 0.86), (1.9, 860, 0.72), (3.4, 700, 0.62)]


def birds(img, t):
    d = ImageDraw.Draw(img, "RGBA")
    for (ph, y0, sc) in BIRDS:
        p = ((t + ph) * 0.055) % 1.0
        x = -160 + p * (W + 340)
        y = y0 - 60 * p
        fl = 8 * sc + math.sin((t + ph) * 6.0) * 10 * sc
        for sgn in (-1, 1):
            box = (x + (sgn * 40 - 40) * sc, y - 34 * sc - fl,
                   x + (sgn * 40 + 40) * sc, y + 30 * sc)
            d.arc(box, 200 if sgn < 0 else 340, 340 if sgn < 0 else 480,
                  fill=(78, 62, 96, 200), width=int(7 * sc))
    return img


def leaves_fall(img, t, n=5):
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(n):
        ph = (t * 0.16 + k * 0.213) % 1.0
        x = 150 + (k * 173) % 780 + math.sin(t * 1.4 + k * 1.9) * 46
        y = 560 + ph * 1150
        a = int(190 * min(1.0, (1 - ph) * 5))
        if a <= 0:
            continue
        d.ellipse((x - 16, y - 9, x + 16, y + 9), fill=LEAF_L + (a,))


VEIL = Image.new("RGBA", (W, H), (14, 20, 42, 208))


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
def draw_grapes(img, t):
    for k, (gx, gy) in enumerate(GRAPE_AT):
        sw = 7 * math.sin(t * 1.5 + k * 1.3)
        bob = 4 * math.sin(t * 1.5 + k * 1.3 + 1.2)
        paste_center(img, GRAPE_SPR[0], gx + sw, gy + bob)


def draw_fox(img, x, foot, look=0.0, mouth=0.0, stride=0.0, tail=0.0, ears=0.0, dy=0.0,
             scale=FOX_SCALE):
    spr = _fox_parts(scale, look, mouth, stride, tail, ears)
    img.alpha_composite(spr, (int(x - spr.width / 2), int(foot - spr.height + dy)))
    return spr


def frame(i):
    t = i / FPS
    img = BG_SKY.copy()
    draw_clouds(img, t)
    birds(img, t)
    img.alpha_composite(BG_FG)
    leaves_fall(img, t)
    draw_grapes(img, t)

    if t < BEAT_T[1][0]:                       # ---------- 1 hook
        draw_fox(img, FOX_X, FOX_FOOT, look=1.0, mouth=0.5,
                 tail=math.sin(t * 2.4), ears=0.6 + 0.4 * math.sin(t * 5.0))
        img = camera(img, t)
        base.centered(img, L1, TEXT_AT)        # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                     # ---------- 2 setup
        tl = t - BEAT_T[1][0]
        if tl < 2.6:
            q = tl / 2.6
            fx = 96 + (FOX_X - 96) * q
            draw_fox(img, fx, FOX_FOOT, look=0.4, stride=tl * 9.0,
                     tail=0.8 * math.sin(tl * 5.0), ears=0.5)
        else:
            draw_fox(img, FOX_X, FOX_FOOT, look=1.0, mouth=0.4,
                     tail=math.sin(t * 2.4), ears=0.8)
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L2, TEXT_AT + 10, tl)

    elif t < BEAT_T[3][0]:                     # ---------- 3 turn
        tl = t - BEAT_T[2][0]
        jy = 0.0
        mo = 0.0
        lk = 1.0
        for k in range(3):
            st = 0.10 + 1.20 * k
            p = (tl - st) / 1.00
            if 0 <= p < 1:
                jy = -190 * math.sin(math.pi * p)
                mo = 1.0
        if tl >= 3.55:                         # gave up — turns away, calls them sour
            lk = 0.0
            mo = 0.35
            ears = 0.2
        else:
            ears = 0.9
        draw_fox(img, FOX_X, FOX_FOOT, look=lk, mouth=mo, tail=math.sin(t * 3.2),
                 ears=ears, dy=jy)
        if tl >= 3.55:
            e = base.ease_out((tl - 3.55) / 0.25)
            bub = BUBBLE.copy()
            if e < 0.99:
                bub.putalpha(bub.getchannel("A").point(lambda v: int(v * e)))
            bx = int(FOX_X - 40)
            by = int(FOX_FOOT - 720 - 14 * (1 - e))
            img.alpha_composite(bub, (min(bx, W - bub.width - 70), by))
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L3, TEXT_AT + 10, tl)

    elif t < BEAT_T[4][0]:                     # ---------- 4 moral
        tl = t - BEAT_T[3][0]
        if tl < 2.5:
            q = tl / 2.5
            fx = FOX_X + (300 - FOX_X) * q
            draw_fox(img, fx, FOX_FOOT, look=0.2, stride=tl * 9.0,
                     tail=0.6 * math.sin(tl * 5.0), ears=0.3)
        else:
            draw_fox(img, 300, FOX_FOOT, look=0.0, tail=math.sin(t * 2.0), ears=0.2)
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L4, TEXT_AT + 20, tl)

    else:                                      # ---------- 5 end card
        tl = t - BEAT_T[4][0]
        draw_fox(img, 300, FOX_FOOT, look=0.0, tail=math.sin(t * 1.8), ears=0.2)
        img = camera(img, t)
        img.alpha_composite(VEIL)              # the dawn scene stays, veiled, behind the card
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
    "எட்டாத திராட்சை புளிக்குமா?",
    "திராட்சைத் தோட்டத்தில் ஒரு நரி. உயரத்தில் கொத்து தொங்கியது.",
    "தாவித் தாவியும் எட்டவில்லை. புளிக்கும் என்றது!",
    "கிடைக்காததை இகழ்வது அறியாமை.",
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

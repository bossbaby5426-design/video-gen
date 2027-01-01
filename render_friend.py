#!/usr/bin/env python3
"""
render_friend.py — the daily 20-second Tamil story Short made FOR A FRIEND.

Same code-drawn flat-vector look as the channel's story_scene.py (PIL shapes
only, Tamil type over the picture, one local indic-tiny-tts clip per beat),
but this one is never published on @bossbaby449 — it is mailed to the friend.

Story today (2027-01-01): ஆப்பு பிடுங்கிய குரங்கு (the monkey and the wedge —
Panchatantra).  A warm late-morning carpenter's yard: a big log split half
way with a wedge holding it open, the carpenter goes off to eat, a monkey
sits on the log and pulls the wedge out, the split snaps shut on its tail.
Moral: தேவையில்லாத வேலையில் தலை வைக்காதே.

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

BEAT_T = [(0.0, 3.20), (3.20, 8.10), (8.10, 12.90), (12.90, 17.00), (17.00, 20.00)]
VO_AT = [0.00, 3.20, 8.10, 12.90, 17.00]

# ----------------------------------------------------------------- palette
# WARM LATE MORNING in a carpenter's yard — teal-blue sky warming to cream,
# a high sun on the right, sunlit packed earth, brown bark, grey-green trees.
# (yesterday's friend Short was a violet dawn pond — this one is a bright yard)
SKY_TOP = (52, 112, 148)
SKY_BOT = (252, 226, 176)
SUN = (255, 248, 214)
SUN_D = (255, 226, 158)
SUN_X, SUN_Y, SUN_R = 812, 352, 92
HILL1 = (126, 152, 134)
HILL2 = (98, 126, 112)
GROUND = (208, 170, 112)
GROUND_HI = (236, 204, 150)
GROUND_D = (176, 138, 88)
BARK = (172, 122, 70)
BARK_D = (128, 86, 50)
BARK_L = (212, 166, 104)
CUT = (240, 212, 158)
CUT_D = (206, 172, 118)
WEDGE = (232, 196, 132)
WEDGE_D = (176, 132, 78)
LEAF = (74, 128, 84)
LEAF_D = (52, 100, 68)
TRUNK = (104, 76, 52)
MONKEY = (152, 102, 62)
MONKEY_D = (110, 72, 44)
MONKEY_L = (232, 198, 158)
SHIRT = (86, 118, 168)
SHIRT_D = (62, 88, 132)
DHOTI = (250, 244, 228)
TURBAN = (232, 148, 66)
SKIN = (176, 122, 84)
SAW = (198, 204, 212)
SAW_D = (140, 148, 158)
POT = (186, 106, 74)
POT_D = (146, 78, 56)
DARK = (32, 24, 18)
WHITE = (255, 255, 255)
CREAM = (255, 248, 226)
STROKE = (38, 26, 20)
GLINT = (255, 246, 214)

HORIZON = 1120
TEXT_AT = 190

# the log
LOG_X0, LOG_X1 = 128, 952
CY = 1330            # the split line
HALF = 98            # height of each half
GAP_OPEN = 52
WEDGE_X = 700
TAIL_X = 556
GROUND_Y = 1562      # where the trestle legs stand


def S(*v):
    return tuple(int(x * SS) for x in v)


def dk(c, k=0.78):
    return tuple(int(v * k) for v in c)


def mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def ease_in(x):
    x = max(0.0, min(1.0, x))
    return x * x


def blit(img, spr, cx, cy):
    """alpha-composite a sprite centred at (cx, cy), cropping it at the frame edge"""
    x = int(cx - spr.width / 2)
    y = int(cy - spr.height / 2)
    x0 = max(0, -x)
    y0 = max(0, -y)
    x1 = min(spr.width, W - x)
    y1 = min(spr.height, H - y)
    if x1 <= x0 or y1 <= y0:
        return
    img.alpha_composite(spr.crop((x0, y0, x1, y1)), (max(0, x), max(0, y)))


def blit_tl(img, spr, x, y):
    """alpha-composite a sprite with its top-left corner at (x, y)"""
    x, y = int(x), int(y)
    x0 = max(0, -x)
    y0 = max(0, -y)
    x1 = min(spr.width, W - x)
    y1 = min(spr.height, H - y)
    if x1 <= x0 or y1 <= y0:
        return
    img.alpha_composite(spr.crop((x0, y0, x1, y1)), (max(0, x), max(0, y)))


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

    # the high sun, top right, with a soft halo
    for k, a in ((4.0, 16), (2.9, 26), (2.0, 40), (1.4, 58)):
        d.ellipse(S(SUN_X - SUN_R * k, SUN_Y - SUN_R * k,
                    SUN_X + SUN_R * k, SUN_Y + SUN_R * k), fill=SUN + (a,))
    d.ellipse(S(SUN_X - SUN_R, SUN_Y - SUN_R, SUN_X + SUN_R, SUN_Y + SUN_R), fill=SUN)
    d.ellipse(S(SUN_X - SUN_R * 0.6, SUN_Y - SUN_R * 0.6,
                SUN_X + SUN_R * 0.6, SUN_Y + SUN_R * 0.6), fill=SUN_D)

    # warm cream clouds
    random.seed(41)
    for (cx, cy, sc) in ((560, 300, 1.0), (200, 560, 0.82), (900, 640, 0.9), (300, 200, 0.66)):
        for (dx, dy, rx, ry) in ((0, 0, 130, 30), (-92, 12, 88, 22), (98, 10, 82, 20),
                                 (18, -22, 74, 26)):
            d.ellipse(S(cx + dx * sc - rx * sc, cy + dy * sc - ry * sc,
                        cx + dx * sc + rx * sc, cy + dy * sc + ry * sc),
                      fill=(255, 240, 214, 130))
    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


def bg_fg():
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")

    # far tree line
    d.ellipse(S(-320, HORIZON - 250, 520, HORIZON + 240), fill=HILL1)
    d.ellipse(S(380, HORIZON - 210, 1420, HORIZON + 240), fill=HILL2)
    d.ellipse(S(700, HORIZON - 150, 1160, HORIZON + 200), fill=HILL1)

    # the yard floor: a lit band at the horizon darkening toward the viewer
    steps = 90
    for k in range(steps):
        q = k / (steps - 1.0)
        y0 = HORIZON + (H - HORIZON) * k / steps
        y1 = HORIZON + (H - HORIZON) * (k + 1) / steps + 1
        if q < 0.42:
            c = mix(GROUND_HI, GROUND, q / 0.42)
        else:
            c = mix(GROUND, GROUND_D, (q - 0.42) / 0.58)
        d.rectangle(S(0, y0, W, y1), fill=c)
    d.rectangle(S(0, HORIZON - 10, W, HORIZON + 6), fill=(244, 218, 168))

    # the big tamarind tree on the left
    d.polygon(S(74, HORIZON + 20, 150, HORIZON + 20, 132, 620, 100, 620), fill=TRUNK)
    d.polygon(S(74, HORIZON + 20, 104, HORIZON + 20, 112, 640, 100, 640), fill=dk(TRUNK, 0.78))
    random.seed(7)
    for (cx, cy, rx, ry) in ((150, 560, 250, 150), (30, 640, 190, 120), (300, 640, 170, 110),
                             (110, 470, 200, 120), (240, 500, 150, 96)):
        d.ellipse(S(cx - rx, cy - ry, cx + rx, cy + ry), fill=LEAF_D)
    for (cx, cy, rx, ry) in ((140, 520, 210, 120), (30, 600, 160, 100), (280, 600, 150, 92),
                             (100, 440, 170, 100)):
        d.ellipse(S(cx - rx, cy - ry, cx + rx, cy + ry), fill=LEAF)

    # the thatched work shed on the right, behind the yard line
    d.polygon(S(742, HORIZON + 6, 760, 880, 1080, 840, 1080, HORIZON + 6), fill=(214, 178, 126))
    d.polygon(S(722, 890, 1080, 846, 1080, 772, 780, 812), fill=(196, 158, 104))
    d.polygon(S(722, 890, 1080, 846, 1080, 826, 726, 872), fill=(166, 132, 86))
    for x in (790, 930, 1050):
        d.rectangle(S(x, 880, x + 16, HORIZON + 8), fill=(150, 110, 70))
    d.rectangle(S(860, 960, 1000, HORIZON + 6), fill=(122, 88, 56))   # the dark doorway

    # a clay water pot by the shed
    d.ellipse(S(672, HORIZON - 66, 792, HORIZON + 62), fill=POT)
    d.ellipse(S(690, HORIZON - 66, 774, HORIZON - 12), fill=POT_D)
    d.ellipse(S(700, HORIZON - 78, 764, HORIZON - 44), fill=(150, 84, 60))

    # stacked planks on the right of the yard
    for k in range(4):
        y = 1060 + k * 30
        d.rounded_rectangle(S(820, y, 1046, y + 24), radius=6, fill=mix(BARK, BARK_L, 0.3 + 0.15 * k))
        d.rectangle(S(820, y + 18, 1046, y + 24), fill=BARK_D)

    # sawdust, wood chips, pebbles and grass on the yard floor
    random.seed(19)
    for k in range(150):
        x = random.randint(0, W)
        y = random.randint(HORIZON + 20, H)
        if y < HORIZON + 120:
            continue
        r = random.uniform(2, 7)
        d.ellipse(S(x - r, y - r * 0.6, x + r, y + r * 0.6),
                  fill=(250, 236, 196) if k % 3 else (162, 126, 80))
    random.seed(23)
    for k in range(46):                       # wood chips
        x = random.randint(60, W - 60)
        y = random.randint(1180, H - 60)
        a = random.uniform(-0.7, 0.7)
        L = random.uniform(16, 40)
        d.line(S(x, y, x + math.cos(a) * L, y + math.sin(a) * L * 0.5),
               fill=(236, 200, 140) if k % 2 else (188, 146, 92), width=int(7 * SS))
    for k in range(60):                       # grass tufts along the very bottom and the sides
        gx = random.choice([random.randint(0, 120), random.randint(W - 130, W),
                            random.randint(0, W)])
        gy = random.randint(H - 90, H)
        s = random.uniform(0.6, 1.2)
        for j in (-1, 0, 1):
            d.line(S(gx + j * 8 * s, gy, gx + j * 13 * s, gy - 34 * s),
                   fill=(126, 156, 92) if k % 3 else (98, 128, 74), width=int(6 * SS))
    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


BG_SKY = bg_sky()
BG_FG = bg_fg()


# ----------------------------------------------------------------- sprites
_HALF_CACHE = {}


def half_sprite(w, h, top=True):
    """one half of the split log; the inner edge is fresh pale cut wood"""
    key = (w, h, top)
    if key in _HALF_CACHE:
        return _HALF_CACHE[key]
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), radius=26 * SS, fill=BARK)
    if top:
        d.rounded_rectangle((16 * SS, 8 * SS, w * SS - 16 * SS, 34 * SS), radius=14 * SS, fill=BARK_L)
        d.rectangle((0, h * SS - 20 * SS, w * SS, h * SS), fill=CUT)        # the cut face
        d.rectangle((0, h * SS - 20 * SS, w * SS, h * SS - 14 * SS), fill=CUT_D)
    else:
        d.rounded_rectangle((16 * SS, h * SS - 34 * SS, w * SS - 16 * SS, h * SS - 8 * SS),
                            radius=14 * SS, fill=BARK_D)
        d.rectangle((0, 0, w * SS, 20 * SS), fill=CUT)
        d.rectangle((0, 14 * SS, w * SS, 20 * SS), fill=CUT_D)
    random.seed(11 if top else 29)
    for k in range(30):                        # bark strokes
        x = random.randint(0, w - 90)
        y = random.randint(26, h - 30)
        d.line(S(x, y, x + random.randint(30, 90), y + random.randint(-5, 5)),
               fill=BARK_D, width=int(5 * SS))
    spr = im.resize((w, h), Image.LANCZOS)
    _HALF_CACHE[key] = spr
    return spr


_WEDGE = None


def wedge_sprite():
    """a wooden wedge, 74 x 130 at scale 1"""
    global _WEDGE
    if _WEDGE is None:
        w, h = 74, 130
        im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im, "RGBA")
        d.polygon(S(0, 0, 74, 0, 56, 130, 20, 130), fill=WEDGE)
        d.polygon(S(0, 0, 20, 0, 30, 130, 20, 130), fill=WEDGE_D)
        d.polygon(S(26, 8, 68, 8, 54, 124, 32, 124), fill=mix(WEDGE, (255, 240, 200), 0.5))
        d.line(S(28, 34, 62, 34), fill=WEDGE_D, width=int(4 * SS))
        d.line(S(0, 2, 74, 2), fill=WEDGE_D, width=int(6 * SS))
        _WEDGE = im.resize((w, h), Image.LANCZOS)
    return _WEDGE


def _monkey_parts(scale, arm=0.0, arm2=None, mouth=0.0, happy=False):
    """A sitting monkey, three-quarter view, facing right.  Box 300 x 360."""
    w, h = int(300 * scale), int(360 * scale)
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    k = SS * scale

    def E(box, c, out=None, wd=0):
        d.ellipse([v * k for v in box], fill=c, outline=out, width=int(wd * k))

    def P(pts, c):
        d.polygon([(x * k, y * k) for (x, y) in pts], fill=c)

    # feet
    E((84, 300, 168, 358), MONKEY_D)
    E((166, 300, 250, 358), MONKEY_D)
    # body + belly
    E((78, 138, 240, 314), MONKEY)
    E((116, 186, 210, 300), MONKEY_L)
    # ears, head, face
    E((58, 76, 112, 132), MONKEY)
    E((208, 76, 262, 132), MONKEY)
    E((98, 38, 224, 164), MONKEY)
    E((130, 74, 200, 150), MONKEY_L)
    P([(146, 30), (160, 2), (176, 32)], MONKEY_D)          # tuft
    # eyes
    if happy:
        d.arc([128 * k, 88 * k, 158 * k, 118 * k], 200, 340, fill=DARK, width=int(7 * k))
        d.arc([172 * k, 88 * k, 202 * k, 118 * k], 200, 340, fill=DARK, width=int(7 * k))
    else:
        E((134, 90, 152, 110), DARK)
        E((176, 90, 194, 110), DARK)
        E((138, 93, 145, 100), WHITE)
        E((180, 93, 187, 100), WHITE)
    # mouth
    if mouth > 0.05:
        E((146, 110, 190, 110 + 34 * mouth), (118, 40, 44))
    else:
        d.arc([146 * k, 110 * k, 190 * k, 140 * k], 20, 160, fill=MONKEY_D, width=int(6 * k))

    # arms: the LEFT arm hangs (a small swing), the RIGHT arm reaches out to the right
    a2 = arm if arm2 is None else arm2
    for (sh, hx, hy) in (((104, 176), 104 - 30 * arm, 176 + 78 - 20 * arm),
                         ((214, 176), 214 + 132 * a2, 176 + 76 - 126 * a2)):
        d.line([sh[0] * k, sh[1] * k, hx * k, hy * k], fill=MONKEY, width=int(30 * k))
        E((hx - 17, hy - 17, hx + 17, hy + 17), MONKEY_L)
    return im.resize((w, h), Image.LANCZOS)


def draw_monkey(img, cx, bottom, scale=0.62, arm=0.0, arm2=None, mouth=0.0,
                happy=False, flip=False):
    spr = _monkey_parts(scale, arm, arm2, mouth, happy)
    if flip:
        spr = spr.transpose(Image.FLIP_LEFT_RIGHT)
    blit(img, spr, cx, bottom - spr.height / 2)
    return spr


def draw_tail(img, p0, p1, p2, w=30, col=MONKEY):
    """a tail as a tapered chain of discs along a quadratic bezier"""
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(26):
        u = i / 25.0
        x = (1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0]
        y = (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1]
        r = w / 2 * (1.0 - 0.45 * u)
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)


def _carpenter_parts(scale, arm=0.0, walk=0.0, saw=0.0):
    """A village carpenter with a hand saw.  Box 240 x 420, feet on the bottom."""
    w, h = int(240 * scale), int(420 * scale)
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    k = SS * scale

    def E(box, c):
        d.ellipse([v * k for v in box], fill=c)

    def P(pts, c):
        d.polygon([(x * k, y * k) for (x, y) in pts], fill=c)

    sw = 16 * walk
    # legs + dhoti
    P([(78 + sw, 300), (112 + sw, 300), (110 + sw, 418), (74 + sw, 418)], SKIN)
    P([(126 - sw, 300), (160 - sw, 300), (164 - sw, 418), (128 - sw, 418)], SKIN)
    P([(70, 236), (170, 236), (176, 330), (64, 330)], DHOTI)
    P([(70, 236), (170, 236), (168, 252), (72, 252)], dk(DHOTI, 0.86))
    # torso
    P([(72, 118), (170, 118), (178, 244), (64, 244)], SHIRT)
    P([(64, 232), (178, 232), (178, 246), (64, 246)], SHIRT_D)
    # head + turban
    E((88, 40, 152, 108), SKIN)
    P([(78, 56), (120, 12), (164, 56), (156, 66), (88, 66)], TURBAN)
    P([(150, 30), (186, 16), (188, 40), (154, 48)], TURBAN)
    E((112, 68, 124, 80), DARK)
    E((134, 68, 146, 80), DARK)
    d.line([100 * k, 92 * k, 140 * k, 92 * k], fill=dk(SKIN, 0.6), width=int(5 * k))
    # the arm and the saw
    ax = 150 + 60 * arm
    ay = 170 + 40 * arm
    d.line([140 * k, 140 * k, ax * k, ay * k], fill=SHIRT, width=int(26 * k))
    E((ax - 15, ay - 15, ax + 15, ay + 15), SKIN)
    sx = ax + 74 + 48 * saw
    sy = ay + 46
    P([(ax + 6, ay - 22), (sx + 96, sy - 34), (sx + 104, sy + 18), (ax + 6, ay + 22)], SAW)
    P([(ax + 6, ay + 8), (sx + 100, sy + 4), (sx + 104, sy + 20), (ax + 6, ay + 24)], SAW_D)
    for j in range(6):                       # the saw teeth
        P([(sx + 8 + j * 15, sy + 16), (sx + 16 + j * 15, sy + 16), (sx + 12 + j * 15, sy + 30)], SAW_D)
    E((ax - 8, ay - 26, ax + 26, ay + 2), (150, 96, 56))
    return im.resize((w, h), Image.LANCZOS)


def draw_carpenter(img, cx, foot, scale=0.78, arm=0.0, walk=0.0, saw=0.0):
    spr = _carpenter_parts(scale, arm, walk, saw)
    blit(img, spr, cx, foot - spr.height / 2)
    return spr


# ------------------------------------------------------------ moving bits
CLOUDS = [(70, 300, 1.0), (560, 210, 0.84), (940, 470, 0.9)]


def draw_clouds(img, t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for (x0, y, sc) in CLOUDS:
        x = (x0 + t * 12) % (W + 460) - 230
        for (dx, dy, rx, ry) in [(0, 0, 120, 30), (-90, 12, 84, 22), (94, 10, 80, 20),
                                 (18, -22, 70, 24)]:
            d.ellipse((x + dx * sc - rx * sc, y + dy * sc - ry * sc,
                       x + dx * sc + rx * sc, y + dy * sc + ry * sc),
                      fill=(255, 244, 220, 78))
    img.alpha_composite(lay)


def birds(img, t):
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(3):
        x = (160 + k * 150 + t * 26) % (W + 300) - 150
        y = 500 + k * 46 + 10 * math.sin(t * 1.4 + k)
        s = 15 + k * 3
        d.line((x - s, y, x, y - s * 0.7), fill=(70, 76, 90, 160), width=4)
        d.line((x, y - s * 0.7, x + s, y), fill=(70, 76, 90, 160), width=4)


def sun_glow(img, t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    a = int(24 + 14 * (0.5 + 0.5 * math.sin(t * 1.1)))
    d.ellipse((SUN_X - SUN_R * 2.2, SUN_Y - SUN_R * 2.2,
               SUN_X + SUN_R * 2.2, SUN_Y + SUN_R * 2.2), fill=SUN + (a,))
    img.alpha_composite(lay)


def motes(img, t):
    """sawdust drifting in the sunlight"""
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(26):
        p = (t * 0.12 + k * 0.137) % 1.0
        x = (k * 191 + p * 180) % (W + 120) - 60
        y = 980 + ((k * 83) % 620) - 90 * p
        r = 3 + (k % 3)
        a = int(110 * math.sin(math.pi * p))
        if a > 6:
            d.ellipse((x - r, y - r, x + r, y + r), fill=GLINT + (a,))


def leaf_fall(img, t):
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(3):
        p = (t * 0.11 + k * 0.33) % 1.0
        x = 220 + k * 210 + 60 * math.sin(p * 9.0 + k)
        y = 640 + p * 620
        a = int(190 * math.sin(math.pi * p))
        if a > 8:
            ang = p * 7.0 + k
            dx, dy = 16 * math.cos(ang), 16 * math.sin(ang)
            d.polygon([(x - dx, y - dy), (x + 6, y - 14), (x + dx, y + dy), (x - 6, y + 14)],
                      fill=(120, 164, 96, a))


def log_shake(t):
    """a tiny shake after the split snaps shut"""
    for bt in (BEAT_T[2][0] + 1.70, BEAT_T[2][0] + 2.60):
        dd = t - bt
        if 0 <= dd < 0.30:
            return math.sin(dd * 60.0) * 7 * (1 - dd / 0.30)
    return 0.0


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


# ------------------------------------------------------------------- text
def hook_layer(lines, size=94):
    s = base.fit_size(lines, base.DISP, size, 820)
    return base.layer_from_lines(lines, base.DISP, s, CREAM, stroke=12, stroke_fill=STROKE)


def line_layer(lines, size=72):
    s = base.fit_size(lines, base.TAM_B, size, 800)
    return base.layer_from_lines(lines, base.TAM_B, s, CREAM, stroke=9, stroke_fill=STROKE)


TEXT = {
    "b1": ["ஆப்பை இழுத்த குரங்கு!", "என்ன ஆச்சு தெரியுமா?"],
    "b2": ["தச்சன் மரத்தை பாதி அறுத்தான்", "ஆப்பு வைத்து சாப்பிடப் போனான்"],
    "b3": ["ஆப்பு வெளியே — பிளவு மூடியது!", "குரங்கின் வால் சிக்கியது"],
    "b4": ["தேவையில்லாத வேலையில்", "தலை வைக்காதே!"],
}
END_CREAM = (255, 248, 226)
END_STROKE = (26, 18, 12)
END_ACCENT = (255, 226, 140)


def end_layer(lines, size, fill, path=None):
    path = path or base.LAT_B
    s = base.fit_size(lines, path, size, 760)
    return base.layer_from_lines(lines, path, s, fill, stroke=6, stroke_fill=END_STROKE)


E1 = end_layer(["New Shorts daily on YouTube"], 62, END_CREAM)
E2 = end_layer(["@bossbaby449"], 62, END_ACCENT)
E3 = end_layer(["Follow on Instagram"], 52, END_CREAM)
E4 = end_layer(["@bossbaby25567"], 58, END_ACCENT)
E5 = end_layer(["தினமும் புதிய கதைகள்"], 54, (238, 226, 200), path=base.TAM_B)

L1 = hook_layer(TEXT["b1"], 92)
L2 = line_layer(TEXT["b2"], 72)
L3 = line_layer(TEXT["b3"], 70)
L4 = line_layer(TEXT["b4"], 92)

POP = base.layer_from_lines(["கீ கீ!"], base.TAM_B, 84, (255, 236, 150),
                            stroke=11, stroke_fill=STROKE)

VEIL = Image.new("RGBA", (W, H), (34, 24, 16, 196))


def draw_log(img, gap, shake=0.0, wedge_lift=None, wedge_rot=0.0, wedge_alpha=1.0,
             wedge_dx=0.0):
    """the two halves of the log (gap px apart) and the wedge in the gap"""
    w = LOG_X1 - LOG_X0
    up = half_sprite(w, HALF, True)
    lo = half_sprite(w, HALF, False)
    y_up = CY - HALF - gap / 2.0 + shake
    y_lo = CY + gap / 2.0 + shake
    blit_tl(img, up, LOG_X0, y_up)
    blit_tl(img, lo, LOG_X0, y_lo)
    if wedge_lift is not None:
        ws = wedge_sprite()
        if wedge_rot:
            ws = ws.rotate(wedge_rot, resample=Image.BICUBIC, expand=True)
        if wedge_alpha < 0.99:
            ws = ws.copy()
            ws.putalpha(ws.getchannel("A").point(lambda v: int(v * wedge_alpha)))
        blit(img, ws, WEDGE_X + wedge_dx, CY - wedge_lift + shake)
    return y_up


def trestles(img, shake=0.0):
    d = ImageDraw.Draw(img, "RGBA")
    for cx in (300, 800):
        for sgn in (-1, 1):
            d.line((cx, CY + HALF + 26 + shake, cx + sgn * 74, GROUND_Y), fill=BARK_D,
                   width=22)
        d.line((cx - 60, GROUND_Y - 46, cx + 60, GROUND_Y - 46), fill=BARK, width=18)
        d.line((cx - 90, GROUND_Y + 4, cx + 90, GROUND_Y + 4), fill=dk(BARK_D, 0.85), width=12)


def frame(i):
    t = i / FPS
    img = BG_SKY.copy()
    draw_clouds(img, t)
    birds(img, t)
    sun_glow(img, t)
    img.alpha_composite(BG_FG)
    motes(img, t)
    leaf_fall(img, t)

    sh = log_shake(t)

    if t < BEAT_T[1][0]:                       # ---------- 1 hook
        gap = GAP_OPEN
        m_top = CY - HALF - gap / 2.0
        trestles(img, sh)
        draw_log(img, gap, sh, wedge_lift=0.0)
        # the tail hangs down the face of the log and lies in the open split
        draw_tail(img, (TAIL_X - 15, m_top - 64), (TAIL_X + 92, CY - 140),
                  (TAIL_X, CY + 6), w=32)
        draw_monkey(img, TAIL_X - 46, m_top + 10, 0.62,
                    arm=0.10, arm2=0.28 + 0.06 * math.sin(t * 3.0), mouth=0.30)
        img = camera(img, t)
        base.centered(img, L1, TEXT_AT)        # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                     # ---------- 2 setup
        tl = t - BEAT_T[1][0]
        gap = GAP_OPEN
        m_top = CY - HALF - gap / 2.0
        trestles(img, sh)
        draw_log(img, gap, sh, wedge_lift=0.0)
        draw_tail(img, (TAIL_X - 15, m_top - 64), (TAIL_X + 92, CY - 140),
                  (TAIL_X, CY + 6), w=32)
        # the monkey watches, leaning to peek at the wedge
        draw_monkey(img, TAIL_X - 46 + 8 * math.sin(tl * 1.2), m_top + 10, 0.62,
                    arm=0.08, arm2=0.42 + 0.10 * math.sin(tl * 2.0), mouth=0.16)

        # the carpenter saws at the right end, then walks off to the right
        if tl < 2.70:
            saw = math.sin(tl * 9.0)
            draw_carpenter(img, 900, GROUND_Y - 4, 0.80,
                           arm=0.30 + 0.16 * saw, walk=0.0, saw=saw)
        else:
            q = base.ease_out(min(1.0, (tl - 2.70) / 1.9))
            draw_carpenter(img, 900 + 440 * q, GROUND_Y - 4, 0.80,
                           arm=0.05, walk=math.sin(tl * 13.0) * (1 - q), saw=0.0)
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L2, TEXT_AT + 10, tl)

    elif t < BEAT_T[3][0]:                     # ---------- 3 turn
        tl = t - BEAT_T[2][0]
        # the split snaps shut at 1.70 s
        if tl < 1.70:
            gap = GAP_OPEN
        elif tl < 1.86:
            gap = GAP_OPEN * (1 - base.ease_out((tl - 1.70) / 0.16))
        else:
            gap = 0.0
        m_top = CY - HALF - gap / 2.0

        trestles(img, sh)

        # the wedge: lifted out from 0.60 s, flies away at 1.60 s
        if tl < 0.60:
            wl, wr, wa, wdx = 0.0, 0.0, 1.0, 0.0
        elif tl < 1.60:
            q = base.ease_out((tl - 0.60) / 1.0)
            wl, wr, wa, wdx = 96 * q, 0.0, 1.0, 0.0
        elif tl < 2.05:
            q = (tl - 1.60) / 0.45
            wl, wr, wa, wdx = 96 + 260 * q, 160 * q, max(0.0, 1 - q * 1.15), 300 * q
        else:
            wl, wr, wa, wdx = None, 0.0, 0.0, 0.0
        draw_log(img, gap, sh, wedge_lift=wl, wedge_rot=wr, wedge_alpha=wa, wedge_dx=wdx)

        # the monkey: reaches (0-0.6), pulls (0.6-1.6), then is caught and jumps
        if tl < 1.70:
            arm = 0.26 + 0.72 * base.ease_out(min(1.0, tl / 0.60))
            my = m_top + 10
            mouth = 0.20 + 0.35 * min(1.0, tl / 1.4)
        else:
            u = tl - 1.70
            hop = math.sin(min(1.0, u / 0.55) * math.pi)
            my = m_top + 10 - 130 * hop
            arm = 0.95
            mouth = 1.0 if u < 1.6 else 0.45
        # the tail: still in the split until it snaps, then pinched at the seam
        draw_tail(img, (TAIL_X - 15, my - 64), (TAIL_X + 92, CY - 140),
                  (TAIL_X, CY + 6), w=32)
        draw_monkey(img, TAIL_X - 46, my, 0.62, arm=0.10, arm2=arm, mouth=mouth)

        if tl > 1.80:                          # the cry, popping in and wobbling
            e = base.ease_out(min(1.0, (tl - 1.80) / 0.18))
            wob = 1.0 + 0.06 * math.sin((tl - 1.80) * 16.0)
            lay = POP
            if e < 0.99 or abs(wob - 1.0) > 0.01:
                lay = POP.resize((max(2, int(POP.width * (0.6 + 0.4 * e) * wob)),
                                  max(2, int(POP.height * (0.6 + 0.4 * e) * wob))),
                                 Image.LANCZOS)
            img.alpha_composite(lay, (int(806 - lay.width / 2), int(1110 - lay.height / 2)))
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L3, TEXT_AT + 10, tl)

    elif t < BEAT_T[4][0]:                     # ---------- 4 moral
        tl = t - BEAT_T[3][0]
        gap = 0.0
        m_top = CY - HALF
        trestles(img, sh)
        draw_log(img, gap, sh, wedge_lift=None)
        mx = 392
        draw_tail(img, (mx + 44, m_top - 74), (mx + 236, m_top - 214),
                  (mx + 128, m_top - 366), w=32)
        draw_monkey(img, mx, m_top + 10, 0.62, arm=0.10, arm2=0.22,
                    mouth=0.0, happy=True)
        # the carpenter, back, standing at the end of the log
        draw_carpenter(img, 898, GROUND_Y - 4, 0.76, arm=0.06, walk=0.0, saw=0.0)
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L4, TEXT_AT + 20, tl)

    else:                                      # ---------- 5 end card
        tl = t - BEAT_T[4][0]
        gap = 0.0
        m_top = CY - HALF
        trestles(img, 0.0)
        draw_log(img, gap, 0.0, wedge_lift=None)
        mx = 392 + 10 * math.sin(tl * 1.4)
        draw_tail(img, (mx + 44, m_top - 74), (mx + 236, m_top - 214),
                  (mx + 128, m_top - 366), w=32)
        draw_monkey(img, mx, m_top + 10, 0.60, arm=0.10, arm2=0.18,
                    mouth=0.0, happy=True)
        img = base.fade_in(camera(img, t), tl)
        img.alpha_composite(VEIL)              # the yard stays, veiled, behind the card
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
    "ஆப்பை இழுத்த குரங்கு! என்ன ஆச்சு தெரியுமா?",
    "தச்சன் ஒரு மரத்தை பாதி அறுத்து, ஆப்பு வைத்து, சாப்பிடப் போனான்.",
    "குரங்கு வந்து ஆப்பை இழுத்தது. பிளவு பட் என்று மூடி, வால் சிக்கியது!",
    "தேவையில்லாத வேலையில் தலை வைக்காதே.",
    "தினமும் கதை. சப்ஸ்கிரைப் பண்ணுங்கள்!",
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

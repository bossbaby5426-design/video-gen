#!/usr/bin/env python3
"""
render_friend.py — the daily 20-second Tamil story Short made FOR A FRIEND.

Same code-drawn flat-vector look as the channel's story_scene.py (PIL shapes
only, Tamil type over the picture, one local indic-tiny-tts clip per beat),
but this one is never published on @bossbaby449 — it is mailed to the friend.

Story today (2026-12-31): மூன்று மீன்கள் (the three fish — Panchatantra).
A DAWN palette: a village pond at sunrise.  Three fish — முன்யோசனை,
சமயோசிதம், பார்ப்போம் — hear two fishermen say they will cast a net at
dawn.  One leaves tonight, one plays dead in the net, one waits and is
caught.  Moral: வருமுன் காப்பதே அறிவு.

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
# DAWN — a violet-blue sky warming to peach at the horizon, a low sun on the
# left, lilac hills, a brown bank, and a pond that mirrors the sky (peach at
# the far edge, blue-violet in the near water).  Every colour comes from here.
SKY_TOP = (74, 100, 164)
SKY_BOT = (255, 192, 140)
SUN = (255, 240, 196)
SUN_D = (255, 214, 150)
SUN_X, SUN_Y, SUN_R = 268, 872, 100
HILL1 = (128, 104, 146)
HILL2 = (106, 88, 128)
BANK = (118, 92, 76)
BANK_HI = (168, 130, 102)
BANK_D = (92, 70, 60)
WATER_FAR = (242, 178, 146)
WATER_MID = (150, 152, 182)
WATER_DEEP = (70, 100, 148)
GLINT = (255, 236, 206)
REED = (96, 78, 60)
REED_L = (132, 110, 78)
PAD = (86, 140, 110)
PAD_L = (124, 178, 130)
LOTUS = (255, 196, 214)
LOTUS_C = (255, 226, 120)
ROPE = (232, 214, 184)
NET_C = (52, 40, 58)
FISHER_COL = (58, 42, 60)
FISHER_L = (92, 68, 86)
DARK = (18, 16, 28)
WHITE = (255, 255, 255)
CREAM = (255, 246, 224)
STROKE = (22, 16, 40)

# the three fish — gold, teal, rose: (body, back, belly, fin)
FISH_A = ((255, 176, 76), (214, 118, 40), (255, 222, 150), (255, 128, 72))   # முன்யோசனை
FISH_B = ((92, 194, 214), (40, 126, 156), (170, 234, 240), (64, 150, 196))   # சமயோசிதம்
FISH_C = ((246, 138, 168), (188, 84, 120), (255, 194, 212), (214, 100, 150))  # பார்ப்போம்

HORIZON = 1080
WATER_TOP = 1150
TEXT_AT = 196

FISH_W, FISH_H = 470, 270
FISH_SCALE = 0.86

# where the three fish sit in the pond
AX, AY = 330, 1280
BX, BY = 600, 1510
CX, CY = 400, 1740

FISHER_FOOT = 1160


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

    # the low sun and its halo
    for k, a in ((4.2, 14), (3.0, 24), (2.1, 38), (1.45, 56)):
        d.ellipse(S(SUN_X - SUN_R * k, SUN_Y - SUN_R * k,
                    SUN_X + SUN_R * k, SUN_Y + SUN_R * k), fill=SUN + (a,))
    d.ellipse(S(SUN_X - SUN_R, SUN_Y - SUN_R, SUN_X + SUN_R, SUN_Y + SUN_R), fill=SUN)
    d.ellipse(S(SUN_X - SUN_R * 0.62, SUN_Y - SUN_R * 0.62,
                SUN_X + SUN_R * 0.62, SUN_Y + SUN_R * 0.62), fill=SUN_D)

    # soft pink dawn clouds
    random.seed(41)
    for (cx, cy, sc) in ((700, 300, 1.0), (250, 520, 0.8), (860, 640, 0.9), (150, 200, 0.7)):
        for (dx, dy, rx, ry) in ((0, 0, 130, 30), (-92, 12, 88, 22), (98, 10, 82, 20),
                                 (18, -22, 74, 26)):
            d.ellipse(S(cx + dx * sc - rx * sc, cy + dy * sc - ry * sc,
                        cx + dx * sc + rx * sc, cy + dy * sc + ry * sc),
                      fill=(255, 214, 198, 120))
    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


def bg_fg():
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")

    # lilac hills behind the far bank
    d.ellipse(S(-280, HORIZON - 230, 620, HORIZON + 260), fill=HILL1)
    d.ellipse(S(430, HORIZON - 180, 1400, HORIZON + 260), fill=HILL2)

    # the far bank: a brown strip with a lit top edge
    d.rectangle(S(0, HORIZON - 24, W, WATER_TOP + 8), fill=BANK)
    d.rectangle(S(0, HORIZON - 24, W, HORIZON - 6), fill=BANK_HI)
    d.rectangle(S(0, WATER_TOP - 12, W, WATER_TOP + 8), fill=BANK_D)
    random.seed(17)
    for k in range(60):                      # grass tufts on the bank
        gx = random.randint(0, W)
        gy = random.randint(HORIZON - 4, WATER_TOP - 12)
        s = random.uniform(0.6, 1.2)
        c = BANK_D if k % 3 else BANK_HI
        for j in (-1, 0, 1):
            d.line(S(gx + j * 8 * s, gy, gx + j * 12 * s, gy - 30 * s), fill=c,
                   width=int(6 * SS))

    # the pond — a gradient that mirrors the dawn sky
    steps = 120
    for k in range(steps):
        q = k / (steps - 1.0)
        y0 = WATER_TOP + (H - WATER_TOP) * k / steps
        y1 = WATER_TOP + (H - WATER_TOP) * (k + 1) / steps + 1
        if q < 0.45:
            c = mix(WATER_FAR, WATER_MID, q / 0.45)
        else:
            c = mix(WATER_MID, WATER_DEEP, (q - 0.45) / 0.55)
        d.rectangle(S(0, y0, W, y1), fill=c)

    # the sun's reflection: broken glints down the pond, wider and fainter with depth
    gl = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl, "RGBA")
    random.seed(3)
    for k in range(150):
        q = k / 149.0
        yy = WATER_TOP + 10 + q * 740
        cxx = SUN_X + random.uniform(-30, 30) * (0.6 + q)
        rx = (26 + 110 * q) * random.uniform(0.65, 1.0)
        a = int((60 - 34 * q) * random.uniform(0.6, 1.0))
        gd.rounded_rectangle(S(cxx - rx, yy, cxx + rx, yy + random.uniform(6, 13)),
                             radius=4, fill=(255, 246, 224, a))
    im.alpha_composite(gl)

    # lily pads
    for (px, py, pr) in ((150, 1268, 62), (232, 1310, 46), (944, 1300, 56),
                         (1010, 1352, 44), (92, 1600, 54), (980, 1760, 66),
                         (120, 1830, 50), (900, 1860, 44)):
        d.ellipse(S(px - pr, py - pr * 0.42, px + pr, py + pr * 0.42), fill=PAD)
        d.ellipse(S(px - pr * 0.9, py - pr * 0.38, px + pr * 0.9, py + pr * 0.38),
                  fill=PAD_L)
        d.pieslice(S(px - pr, py - pr * 0.42, px + pr, py + pr * 0.42),
                   300, 350, fill=(0, 0, 0, 0))

    # two lotus flowers
    for (lx, ly, ls) in ((150, 1258, 1.0), (944, 1290, 0.86)):
        for j in range(5):
            a = math.pi * (0.18 + 0.16 * j)
            ex = lx + math.cos(a) * 34 * ls
            ey = ly - math.sin(a) * 40 * ls
            d.ellipse(S(ex - 20 * ls, ey - 26 * ls, ex + 20 * ls, ey + 22 * ls),
                      fill=LOTUS)
        d.ellipse(S(lx - 16 * ls, ly - 30 * ls, lx + 16 * ls, ly - 4 * ls), fill=LOTUS_C)

    # reeds along the far bank
    random.seed(9)
    for k in range(46):
        rx = random.randint(-20, W + 20)
        rh = random.uniform(70, 190)
        c = REED if k % 3 else REED_L
        d.line(S(rx, WATER_TOP + 6, rx + random.uniform(-26, 26), WATER_TOP - rh),
               fill=c, width=int(8 * SS))
        if k % 5 == 0:
            d.ellipse(S(rx - 12, WATER_TOP - rh - 40, rx + 12, WATER_TOP - rh - 6),
                      fill=REED_L)

    # tall foreground reeds in the two bottom corners
    random.seed(5)
    for (rx0, side) in ((0, 1), (W, -1)):
        for k in range(7):
            rx = rx0 + side * random.uniform(10, 150)
            rh = random.uniform(260, 470)
            d.line(S(rx, H + 20, rx + side * random.uniform(10, 70), H - rh),
                   fill=REED, width=int(11 * SS))
            d.ellipse(S(rx + side * 30 - 14, H - rh - 46, rx + side * 30 + 14, H - rh - 4),
                      fill=REED_L)

    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


BG_SKY = bg_sky()
BG_FG = bg_fg()


# ----------------------------------------------------------------- sprites
def _fish_parts(scale, col, col_d, col_l, fin, wag=0.0, mouth=0.0, dead=False):
    """One fish, side view facing right.  Local box 470 x 270 at scale 1."""
    w, h = int(FISH_W * scale), int(FISH_H * scale)
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    k = SS * scale

    def E(box, c, out=None, wd=0):
        d.ellipse([v * k for v in box], fill=c, outline=out, width=int(wd * k))

    def P(pts, c):
        d.polygon([(x * k, y * k) for (x, y) in pts], fill=c)

    def K(*v):
        return tuple(x * k for x in v)

    # ---- tail (swings with wag) ----
    ty = 140 + 54 * wag
    P([(160, 92), (16, ty - 106), (68, ty), (16, ty + 106), (160, 188)], fin)
    P([(152, 114), (44, ty - 62), (88, ty), (44, ty + 62), (152, 166)], col_d)

    # ---- fins ----
    P([(196, 44), (262, 4 - 12 * wag), (332, 46)], fin)
    P([(250, 228), (302, 258 + 10 * wag), (340, 226)], fin)

    # ---- body ----
    E((112, 18, 462, 258), col, out=col_d, wd=4)
    E((150, 44, 430, 132), col_d)          # back band
    E((166, 150, 430, 254), col_l)         # belly
    # ---- gill ----
    d.arc(K(340, 52, 430, 228), 300, 52, fill=col_d, width=int(6 * k))
    # ---- eye ----
    if dead:
        d.line(K(380, 82, 412, 114), fill=DARK, width=int(8 * k))
        d.line(K(412, 82, 380, 114), fill=DARK, width=int(8 * k))
    else:
        E((378, 80, 414, 116), WHITE)
        E((390, 92, 408, 110), DARK)
        E((394, 95, 401, 102), WHITE)
    # ---- mouth ----
    if mouth > 0.05:
        P([(462, 130), (462, 132 + 46 * mouth), (414, 132 + 23 * mouth)], (86, 38, 50))
    else:
        d.line(K(462, 148, 436, 152), fill=col_d, width=int(5 * k))
    return im.resize((w, h), Image.LANCZOS)


def draw_fish(img, x, y, pal, scale=FISH_SCALE, wag=0.0, mouth=0.0, dead=False,
              alpha=1.0, rot=0.0):
    spr = _fish_parts(scale, *pal, wag=wag, mouth=mouth, dead=dead)
    if rot:
        spr = spr.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 0.99:
        spr.putalpha(spr.getchannel("A").point(lambda v: int(v * alpha)))
    blit(img, spr, x, y)
    return spr


def _fisher_parts(scale, arm=0.0, walk=0.0):
    """A village fisherman silhouette.  Box 200 x 320, feet on the bottom edge."""
    w, h = int(200 * scale), int(320 * scale)
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    k = SS * scale

    def E(box, c):
        d.ellipse([v * k for v in box], fill=c)

    def P(pts, c):
        d.polygon([(x * k, y * k) for (x, y) in pts], fill=c)

    sw = 9 * walk
    P([(72 + sw, 206), (100 + sw, 206), (98 + sw, 320), (70 + sw, 320)], FISHER_COL)
    P([(102 - sw, 206), (130 - sw, 206), (132 - sw, 320), (104 - sw, 320)], FISHER_COL)
    P([(64, 108), (136, 108), (146, 216), (54, 216)], FISHER_COL)
    P([(64, 108), (136, 108), (132, 126), (68, 126)], FISHER_L)
    # the arm — arm=0 hangs down, arm=1 points out to the right
    ax = 126 + 86 * arm
    ay = 150 - 44 * arm
    d.line(S(122, 130, ax, ay), fill=FISHER_COL, width=int(18 * SS))
    E((ax - 14, ay - 14, ax + 14, ay + 14), FISHER_COL)
    # head and head-cloth
    E((70, 34, 130, 100), FISHER_COL)
    P([(66, 56), (100, 20), (134, 56), (128, 64), (72, 64)], FISHER_L)
    return im.resize((w, h), Image.LANCZOS)


def draw_fisher(img, x, foot, scale=0.84, arm=0.0, walk=0.0, alpha=1.0):
    spr = _fisher_parts(scale, arm, walk)
    if alpha < 0.99:
        spr.putalpha(spr.getchannel("A").point(lambda v: int(v * alpha)))
    blit(img, spr, x, foot - spr.height / 2)
    return spr


NET_RX, NET_RY = 330, 300


def net_sprite(alpha=255):
    """a fishing net: a mesh inside an oval, with a rope rim"""
    w, h = NET_RX * 2, NET_RY * 2
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    step = 44
    for i in range(-h, w + h, step):
        d.line((i, 0, i + h, h), fill=NET_C + (alpha,), width=5)
        d.line((i, 0, i - h, h), fill=NET_C + (alpha,), width=5)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).ellipse((0, 0, w - 1, h - 1), fill=255)
    lay.putalpha(ImageChops.multiply(lay.getchannel("A"), m))
    d2 = ImageDraw.Draw(lay, "RGBA")
    d2.ellipse((0, 0, w - 1, h - 1), outline=ROPE + (alpha,), width=13)
    return lay


NET = net_sprite()


# ------------------------------------------------------------ moving bits
CLOUDS = [(60, 380, 1.0), (560, 250, 0.86), (900, 500, 0.92)]


def draw_clouds(img, t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for (x0, y, sc) in CLOUDS:
        x = (x0 + t * 11) % (W + 460) - 230
        for (dx, dy, rx, ry) in [(0, 0, 120, 30), (-90, 12, 84, 22), (94, 10, 80, 20),
                                 (18, -22, 70, 24)]:
            d.ellipse((x + dx * sc - rx * sc, y + dy * sc - ry * sc,
                       x + dx * sc + rx * sc, y + dy * sc + ry * sc),
                      fill=(255, 226, 214, 70))
    img.alpha_composite(lay)


def birds(img, t):
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(3):
        x = (140 + k * 150 + t * 30) % (W + 300) - 150
        y = 560 + k * 52 + 10 * math.sin(t * 1.4 + k)
        s = 15 + k * 3
        d.line((x - s, y, x, y - s * 0.7), fill=(74, 66, 110, 170), width=4)
        d.line((x, y - s * 0.7, x + s, y), fill=(74, 66, 110, 170), width=4)


def sun_glow(img, t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    a = int(26 + 16 * (0.5 + 0.5 * math.sin(t * 1.1)))
    d.ellipse((SUN_X - SUN_R * 2.2, SUN_Y - SUN_R * 2.2,
               SUN_X + SUN_R * 2.2, SUN_Y + SUN_R * 2.2), fill=SUN + (a,))
    img.alpha_composite(lay)


def shimmer(img, t):
    """short light glints drifting across the pond"""
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(22):
        p = (t * 0.16 + k * 0.137) % 1.0
        y = WATER_TOP + 60 + ((k * 71) % 640)
        x = (k * 173 + p * 260) % (W + 200) - 100
        ww = 26 + (k % 5) * 10
        a = int(90 * math.sin(math.pi * p))
        if a > 4:
            d.rounded_rectangle((x - ww, y - 4, x + ww, y + 4), radius=4,
                                fill=GLINT + (a,))


def ripples(img, t):
    """two slow sets of expanding rings on the pond"""
    d = ImageDraw.Draw(img, "RGBA")
    for (cx, cy, per, ph) in ((250, 1500, 3.4, 0.0), (860, 1680, 4.0, 1.6)):
        p = ((t + ph) % per) / per
        rx = 30 + p * 190
        ry = rx * 0.30
        a = int(150 * (1 - p))
        if a > 6:
            d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry),
                      outline=(255, 242, 224, a), width=5)


def bubbles(img, sources, t, live=True):
    if not live:
        return
    d = ImageDraw.Draw(img, "RGBA")
    for (sx, sy, ph) in sources:
        for k in range(3):
            p = (t * 0.62 + ph + k * 0.34) % 1.0
            x = sx + 20 * math.sin(p * 6.0 + ph)
            y = sy - p * 150
            r = 5 + 7 * p
            a = int(165 * (1 - p))
            if a > 8:
                d.ellipse((x - r, y - r, x + r, y + r),
                          outline=(244, 250, 255, a), width=3)


VEIL = Image.new("RGBA", (W, H), (44, 30, 58, 200))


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
    "b1": ["நாளை மீனவன் வருவான்!", "யார் தப்பிப்பார்?"],
    "b2": ["நாளை காலை", "வலை வீசுவோம் என்றனர்"],
    "b3": ["இன்றே போனவன் தப்பினான்", "தயங்கியவன் வலையில் சிக்கினான்"],
    "b4": ["வருமுன் காப்பதே", "அறிவு!"],
}
END_CREAM = (255, 246, 224)
END_STROKE = (20, 12, 32)
END_ACCENT = (255, 226, 140)


def end_layer(lines, size, fill, path=None):
    path = path or base.LAT_B
    s = base.fit_size(lines, path, size, 760)
    return base.layer_from_lines(lines, path, s, fill, stroke=6, stroke_fill=END_STROKE)


E1 = end_layer(["New Shorts daily on YouTube"], 62, END_CREAM)
E2 = end_layer(["@bossbaby449"], 62, END_ACCENT)
E3 = end_layer(["Follow on Instagram"], 52, END_CREAM)
E4 = end_layer(["@bossbaby25567"], 58, END_ACCENT)
E5 = end_layer(["தினமும் புதிய கதைகள்"], 54, (232, 220, 255), path=base.TAM_B)

L1 = hook_layer(TEXT["b1"], 92)
L2 = line_layer(TEXT["b2"], 72)
L3 = line_layer(TEXT["b3"], 70)
L4 = line_layer(TEXT["b4"], 92)

BUB_A = [(AX + 130, AY - 40, 0.0)]
BUB_B = [(BX + 130, BY - 40, 1.4)]
BUB_C = [(CX + 130, CY - 40, 2.6)]


def frame(i):
    t = i / FPS
    img = BG_SKY.copy()
    draw_clouds(img, t)
    birds(img, t)
    sun_glow(img, t)
    img.alpha_composite(BG_FG)
    shimmer(img, t)
    ripples(img, t)

    if t < BEAT_T[1][0]:                       # ---------- 1 hook
        p = t / BEAT_T[1][0]
        for (bx, by, pal, ph) in ((AX, AY, FISH_A, 0.0), (BX, BY, FISH_B, 1.7),
                                  (CX, CY, FISH_C, 3.1)):
            x = bx + 96 * p + 16 * math.sin(t * 1.6 + ph)
            y = by + 12 * math.sin(t * 2.2 + ph)
            draw_fish(img, x, y, pal, wag=math.sin(t * 7.0 + ph), mouth=0.45)
            bubbles(img, [(x + 130, y - 40, ph)], t)
        img = camera(img, t)
        base.centered(img, L1, TEXT_AT)        # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                     # ---------- 2 setup
        tl = t - BEAT_T[1][0]
        q = base.ease_out(min(1.0, tl / 1.3))
        walk = (1 - q) * math.sin(tl * 13.0)
        draw_fisher(img, 1200 + (770 - 1200) * q, FISHER_FOOT, scale=0.86,
                    arm=0.0, walk=walk)
        draw_fisher(img, 1330 + (910 - 1330) * q, FISHER_FOOT + 10, scale=0.82,
                    arm=0.9 if tl > 1.6 else 0.0, walk=-walk)
        # the three fish bob up, listening
        for (bx, by, pal, ph) in ((AX, AY, FISH_A, 0.0), (BX, BY, FISH_B, 1.7),
                                  (CX, CY, FISH_C, 3.1)):
            x = bx + 40 + 14 * math.sin(tl * 1.8 + ph)
            y = by - 22 * base.ease_out(min(1.0, tl / 1.2)) + 10 * math.sin(tl * 2.4 + ph)
            draw_fish(img, x, y, pal, wag=0.55 * math.sin(tl * 5.0 + ph), mouth=0.6)
            bubbles(img, [(x + 130, y - 40, ph)], t)
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L2, TEXT_AT + 10, tl)

    elif t < BEAT_T[3][0]:                     # ---------- 3 turn
        tl = t - BEAT_T[2][0]
        # the fishermen haul the net in from the bank
        draw_fisher(img, 770, FISHER_FOOT, scale=0.86, arm=0.55)
        draw_fisher(img, 910, FISHER_FOOT + 10, scale=0.82, arm=0.75)

        # --- fish A (முன்யோசனை) has already gone: darts off to the left
        if tl < 1.05:
            qa = ease_in(tl / 1.05)
            draw_fish(img, AX - 700 * qa, AY, FISH_A, wag=math.sin(tl * 16.0),
                      mouth=0.3)

        # --- the net drops in, then lifts away with fish C in it
        if tl < 0.55:
            net_y = None
        elif tl < 1.90:
            e = base.ease_out((tl - 0.55) / 1.35)
            net_y = 880 + (1620 - 880) * e
        elif tl < 3.05:
            net_y = 1620 + 12 * math.sin(tl * 3.0)
        else:
            e = base.ease_out(min(1.0, (tl - 3.05) / 1.4))
            net_y = 1620 - 300 * e

        # --- fish B (சமயோசிதம்) plays dead, then slips out and darts off
        if tl < 1.50:
            b_rot = 0.0
        elif tl < 2.00:
            b_rot = 180 * base.ease_out((tl - 1.50) / 0.50)
        elif tl < 3.05:
            b_rot = 180.0
        elif tl < 3.45:
            b_rot = 180 * (1 - base.ease_out((tl - 3.05) / 0.40))
        else:
            b_rot = 0.0
        b_dead = 1.50 <= tl < 3.05
        if tl < 3.05:
            bx_ = BX + 12 * math.sin(tl * 1.4)
            by_ = BY - 30 * base.ease_out(min(1.0, max(0.0, (tl - 1.5) / 0.6))) \
                  + 8 * math.sin(tl * 2.0)
        else:
            qb = ease_in((tl - 3.05) / 1.25)
            bx_ = BX - 900 * qb
            by_ = BY + 20 * qb
        if tl < 4.30:
            draw_fish(img, bx_, by_, FISH_B, wag=0.0 if b_dead else math.sin(tl * 12.0),
                      mouth=0.0 if b_dead else 0.4, dead=b_dead, rot=b_rot)
            if not b_dead:
                bubbles(img, [(bx_ + 130, by_ - 40, 1.4)], t)

        # --- fish C (பார்ப்போம்) is caught in the net and wriggles
        if net_y is not None:
            cx_ = CX + 26 * math.sin(tl * 2.4)
            cy_ = CY - max(0.0, 1620 - net_y)        # it rises only with the net
            draw_fish(img, cx_, cy_, FISH_C, wag=math.sin(tl * 15.0), mouth=0.75)
            # the net lies over the fish
            blit(img, NET, 520, net_y)

        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L3, TEXT_AT + 10, tl)

    elif t < BEAT_T[4][0]:                     # ---------- 4 moral
        tl = t - BEAT_T[3][0]
        xa = -80 + 460 * base.ease_out(min(1.0, tl / 1.5))
        xb = -260 + 900 * base.ease_out(min(1.0, max(0.0, tl - 0.25) / 1.6))
        ya = AY + 14 * math.sin(tl * 2.2)
        yb = BY + 14 * math.sin(tl * 2.0 + 1.4)
        draw_fish(img, xa, ya, FISH_A, wag=math.sin(tl * 8.0), mouth=0.4)
        bubbles(img, [(xa + 130, ya - 40, 0.0)], t)
        draw_fish(img, xb, yb, FISH_B, wag=math.sin(tl * 8.0 + 1.4), mouth=0.4)
        bubbles(img, [(xb + 130, yb - 40, 1.4)], t)
        img = base.fade_in(camera(img, t), tl)
        base.beat_text(img, L4, TEXT_AT + 20, tl)

    else:                                      # ---------- 5 end card
        tl = t - BEAT_T[4][0]
        draw_fish(img, 340 + 26 * math.sin(tl * 1.4), AY + 16 * math.sin(tl * 1.8),
                  FISH_A, wag=0.5 * math.sin(tl * 5.0), mouth=0.3)
        draw_fish(img, 640 + 26 * math.sin(tl * 1.2 + 1.0),
                  BY + 16 * math.sin(tl * 1.6 + 1.2), FISH_B,
                  wag=0.5 * math.sin(tl * 5.0 + 1.0), mouth=0.3)
        img = base.fade_in(camera(img, t), tl)
        img.alpha_composite(VEIL)              # the pond stays, veiled, behind the card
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
    "நாளை மீனவன் வருவான்! யார் தப்பிப்பார்?",
    "மீனவர்கள் நாளை காலை வலை வீசுவோம் என்றார்கள்.",
    "இன்றே போன மீன் தப்பியது. நடித்ததும் தப்பியது. தயங்கியதோ சிக்கியது.",
    "வருமுன் காப்பதே அறிவு.",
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

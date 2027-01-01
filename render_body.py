#!/usr/bin/env python3
"""
render_body.py - a 40-second Tamil pixel-art body-explainer Short.

Drawn on a 270x480 low-res canvas with PIL and blown up 4x with NEAREST, so
the anatomy, the HUD and the Tamil type are all chunky pixel art.  Today's
topic: why do we shiver in the cold?

    cold skin -> signal to the brain -> the brain tells the muscles to
    shiver -> fast small contractions make heat -> the body warms up.

    python3 render_body.py still 0 1.5 8 15 22 30 37
    python3 render_body.py frames
    python3 render_body.py audio
    python3 render_body.py encode
"""
import json, math, os, random, subprocess, sys, wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 40.0
NF = int(FPS * DUR)
OUT = Path("out")
S = 4
LW, LH = W // S, H // S                       # 270 x 480 low-res canvas

TAM_B = "/usr/share/fonts/truetype/noto/NotoSansTamil-Bold.ttf"
LAT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# ------------------------------------------------------------------ palette
# 2027-01-01: a FROST-BLUE cold palette (31/12 plum night, 30/12 teal-navy,
# 29/12 violet-navy, 28/12 indigo) with a warm HEATER glow that grows behind
# the body as the muscles make heat.
BG_PAL = [(8, 14, 30), (12, 22, 44), (18, 34, 62), (26, 50, 86),
          (38, 70, 110), (54, 94, 134)]
BG_SCAN = (20, 34, 58)
BG_DOT = (5, 9, 20)
BG_STAR = (150, 205, 236)
OUTL = (8, 8, 20)
SKIN = (232, 196, 156)
SKIN_D = (198, 156, 120)
HAIR = (46, 32, 44)
MUSC = (206, 62, 66)
MUSC_D = (128, 30, 44)
MUSC_HI = (255, 146, 124)
BRAIN = (238, 152, 172)
BRAIN_D = (186, 92, 124)
NERVE = (255, 226, 96)
COLD = (150, 216, 246)
COLD_HI = (226, 246, 255)
HEAT = (255, 150, 64)
HEAT_HI = (255, 222, 150)
YELLOW = (255, 226, 96)
WHITE = (246, 246, 240)
RED = (226, 44, 38)
MERCOLD = (120, 200, 255)

# ------------------------------------------------------------------ timeline
B = [0.0, 5.2, 13.2, 20.4, 27.6, 35.4, 40.0]      # 6 beats
VO_AT = [0.15, 5.40, 13.40, 20.60, 27.80, 35.60]   # voice clip start per beat
# every shiver burst: the muscles squeeze hard, the body jolts, the counter ticks
SHIVER = [0.8, 2.6, 4.2, 6.0, 7.8, 9.6, 11.4, 13.8, 15.6, 17.6, 19.4,
          21.2, 23.2, 25.2, 27.0, 29.2, 31.4, 33.6]

# ------------------------------------------------------------------ text
TEXT = {
    "b1": ["குளிரில் ஏன் நடுங்குறோம்?", "உடம்பே தானா சூடு பண்ணுது!"],
    "b2": ["சருமம் குளிரை உணரும்", "மூளைக்கு சிக்னல் போகும்"],
    "b3": ["மூளை: தசைகளே, வேகமா", "சுருங்கி விரியுங்க!"],
    "b4": ["அந்த அதிர்வே சூடு!", "நடுங்குறது உடம்பின் ஹீட்டர்"],
    "b5": ["கம்பளி போர்த்தா சூடு தங்கும்", "நடுங்குறது நல்ல அறிகுறி"],
    "tags": ["ஏன்?", "சிக்னல்", "தசை", "சூடு", "போர்வை"],
    "count": "நடுக்கம்",
    "label_brain": "மூளை",
    "label_musc": "தசை",
    "gauge": "சூடு",
    "pop": "விறு!",
    "end1": "New Shorts daily on YouTube",
    "end2": "@bossbaby449",
    "end3": "Follow on Instagram",
    "end4": "@bossbaby25567",
    "end5": "தினமும் புதிய தகவல்",
}

_fc = {}


def F(path, size):
    k = (path, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, size)
    return _fc[k]


def text_w(s, f):
    bb = f.getbbox(s)
    return bb[2] - bb[0]


def hard(img):
    a = img.getchannel("A").point(lambda v: 255 if v >= 120 else 0)
    img.putalpha(a)
    return img


def text_layer(lines, size, fill, stroke=2, stroke_fill=OUTL,
               font=TAM_B, max_w=244, gap=2):
    s = size
    while s > 8:
        f = F(font, s)
        if max(text_w(l, f) for l in lines) <= max_w:
            break
        s -= 1
    f = F(font, s)
    asc, desc = f.getmetrics()
    lh = asc + desc + gap
    w = max(text_w(l, f) for l in lines) + 2 * stroke + 4
    h = lh * len(lines) + 2 * stroke
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, l in enumerate(lines):
        lw = text_w(l, f)
        x = (w - lw) // 2 - f.getbbox(l)[0]
        d.text((x, i * lh + stroke), l, font=f, fill=fill + (255,),
               stroke_width=stroke, stroke_fill=stroke_fill + (255,))
    return hard(img)


# ------------------------------------------------------------------ geometry
# a full standing figure: head (with the brain inside), neck, shoulders,
# torso, two arms, two legs.  The MUSCLES are the hero: chest, upper arms,
# thighs and calves are red muscle bands that contract fast on every shiver.
CX = 135

HEAD_B = (115, 132, 155, 174)
HAIR_B = (114, 128, 156, 151)
NECK = (127, 168, 143, 192)
TORSO = [(102, 190), (118, 180), (152, 180), (168, 190), (172, 212),
         (168, 252), (163, 300), (107, 300), (102, 252), (98, 212)]
ARM_L = ((100, 196), (89, 296))
ARM_R = ((170, 196), (181, 296))
HAND_L = (82, 292, 99, 312)
HAND_R = (171, 292, 188, 312)
LEG_L = [(108, 298), (132, 298), (129, 452), (111, 452)]
LEG_R = [(138, 298), (162, 298), (159, 452), (141, 452)]
FOOT_L = (105, 446, 134, 461)
FOOT_R = (136, 446, 165, 461)

MUSCLES = [
    # (p0, p1, r0, phase)  - chest, arms, thighs, calves
    ((110, 216), (132, 216), 11.0, 0.0),
    ((138, 216), (160, 216), 11.0, 0.4),
    ((98, 204), (90, 284), 8.0, 0.9),
    ((172, 204), (180, 284), 8.0, 1.3),
    ((119, 316), (119, 412), 11.5, 0.2),
    ((151, 316), (151, 412), 11.5, 0.6),
    ((120, 418), (120, 448), 8.0, 1.0),
    ((150, 418), (150, 448), 8.0, 1.4),
    ((120, 250), (130, 250), 9.0, 0.3),
    ((150, 250), (140, 250), 9.0, 0.7),
    ((120, 276), (130, 276), 8.0, 0.5),
    ((150, 276), (140, 276), 8.0, 0.9),
]

BRAIN_B = (124, 139, 146, 159)
SPINE = [(135, 168), (135, 300)]
NERVE_BRANCH = [((135, 196), (99, 204)), ((135, 196), (171, 204)),
                ((135, 300), (119, 316)), ((135, 300), (151, 316))]

GAUGE = (26, 190, 46, 330)          # thermometer tube
BULB_C = (36, 342)
BULB_R = 11

SAFE_L, SAFE_R, SAFE_T, SAFE_B = 11, 259, 14, 466   # camera-safe canvas box

BASE = None
L = None
TEXT_Y = 66
POP_X, POP_Y = 12, 372


def dithered_bg():
    """Frost-blue gradient with a warm heater glow behind the body, Bayer 4x4
    ordered dither via the MIT `dithering` package; falls back to the flat
    blue if the package is missing."""
    try:
        import dithering
        top = np.array([46, 84, 122], np.float32)
        bot = np.array([8, 14, 30], np.float32)
        g = np.linspace(0, 1, LH, dtype=np.float32)[:, None, None]
        arr = top * (1 - g) + bot * g
        yy, xx = np.mgrid[0:LH, 0:LW].astype(np.float32)
        d2 = ((xx - 135) / 92.0) ** 2 + ((yy - 330) / 150.0) ** 2
        glow = np.exp(-d2 * 1.7)[:, :, None]
        arr = arr + glow * np.array([54, 22, 4], np.float32)
        arr = np.clip(arr, 0, 255).astype(np.uint8)
        out = dithering.dither(arr, "bayer4", palette=BG_PAL)
        im = Image.fromarray(out, "RGB")
        d = ImageDraw.Draw(im)
        for y in range(0, LH, 3):
            d.line((0, y, LW, y), fill=BG_SCAN)
        return im
    except Exception:
        im = Image.new("RGB", (LW, LH), BG_PAL[1])
        d = ImageDraw.Draw(im)
        for y in range(0, LH, 3):
            d.line((0, y, LW, y), fill=BG_SCAN)
        return im


def build_base():
    im = dithered_bg()
    d = ImageDraw.Draw(im)
    rnd = random.Random(11)
    for _ in range(260):
        x = rnd.randrange(0, LW - 1)
        y = rnd.randrange(0, LH - 1)
        d.rectangle((x, y, x + 1, y + 1), fill=BG_DOT)
    for (sx, sy) in [(22, 170), (248, 140), (18, 340), (248, 320), (30, 440)]:
        d.rectangle((sx, sy, sx + 1, sy + 1), fill=BG_STAR)
    return im


def build_layers():
    global TEXT_Y
    d = {}
    d["b1"] = text_layer(TEXT["b1"], 26, YELLOW, stroke=3, max_w=238)
    d["b2"] = text_layer(TEXT["b2"], 19, WHITE, stroke=2, max_w=238)
    d["b3"] = text_layer(TEXT["b3"], 19, WHITE, stroke=2, max_w=238)
    d["b4"] = text_layer(TEXT["b4"], 20, YELLOW, stroke=3, max_w=238)
    d["b5"] = text_layer(TEXT["b5"], 19, WHITE, stroke=2, max_w=238)
    d["tag"] = [text_layer([t], 11, YELLOW, stroke=1, max_w=200) for t in TEXT["tags"]]
    d["count"] = text_layer([TEXT["count"]], 11, WHITE, stroke=1, max_w=120)
    d["label_brain"] = text_layer([TEXT["label_brain"]], 11, YELLOW, stroke=1, max_w=120)
    d["label_musc"] = text_layer([TEXT["label_musc"]], 11, YELLOW, stroke=1, max_w=120)
    d["gauge"] = text_layer([TEXT["gauge"]], 14, COLD_HI, stroke=2, max_w=120)
    d["pop"] = text_layer([TEXT["pop"]], 20, YELLOW, stroke=3, max_w=150)
    d["end1"] = text_layer([TEXT["end1"]], 13, WHITE, stroke=2, font=LAT_B, max_w=230)
    d["end2"] = text_layer([TEXT["end2"]], 15, YELLOW, stroke=2, font=LAT_B, max_w=230)
    d["end3"] = text_layer([TEXT["end3"]], 12, WHITE, stroke=2, font=LAT_B, max_w=230)
    d["end4"] = text_layer([TEXT["end4"]], 15, YELLOW, stroke=2, font=LAT_B, max_w=230)
    d["end5"] = text_layer([TEXT["end5"]], 13, WHITE, stroke=2, max_w=230)
    # the beat text sits below the HUD counter box (never under it)
    TEXT_Y = max(58, counter_box(d["count"])[3] + 8)
    return d


def counter_box(lab=None):
    """the top-right counter box is measured from its own content, so there
    is no dead space and the number never spills out of the box"""
    if lab is None:
        lab = L["count"]
    numh = 24
    bx0, by0, bx1 = 188, 8, 264
    by1 = by0 + 4 + lab.height + 2 + numh + 5
    return bx0, by0, bx1, by1


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def put(img, layer, y, dx=0, dy=0, alpha=1.0):
    lay = layer
    if alpha < 0.99:
        lay = layer.copy()
        lay.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(lay, (int((LW - lay.width) / 2) + dx, int(y + dy)))


def beat_text(img, layer, y, tl, dur=0.28, rise=14):
    e = ease_out(tl / dur)
    if e <= 0:
        return
    put(img, layer, y, dy=int(rise * (1 - e)), alpha=e)


def label_box(img, layer, x, y, alpha=1.0):
    """a small dark plate with the yellow word on it, then the word"""
    d = ImageDraw.Draw(img, "RGBA")
    a = int(235 * alpha)
    d.rounded_rectangle((x - 3, y - 2, x + layer.width + 3, y + layer.height + 1),
                        radius=3, fill=(10, 14, 28, a),
                        outline=YELLOW + (int(255 * alpha),), width=1)
    lay = layer
    if alpha < 0.99:
        lay = layer.copy()
        lay.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(lay, (x, y))


def arrow_label(img, x0, y0, x1, y1, alpha=1.0):
    """small pixel arrow from a label box to a body part (starts clear of
    the plate so it never draws over the text)"""
    d = ImageDraw.Draw(img, "RGBA")
    a = int(255 * alpha)
    d.line((x0, y0, x1, y1), fill=YELLOW + (a,), width=2)
    ang = math.atan2(y1 - y0, x1 - x0)
    for s in (-0.6, 0.6):
        d.line((x1, y1, x1 - 9 * math.cos(ang + s), y1 - 9 * math.sin(ang + s)),
               fill=YELLOW + (a,), width=2)


# ------------------------------------------------------------------ helpers
def path2(p0, p1, step=3.0):
    x0, y0 = p0
    x1, y1 = p1
    L_ = math.hypot(x1 - x0, y1 - y0)
    n = max(2, int(round(L_ / step)))
    return [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n, k / n)
            for k in range(n + 1)]


def draw_muscle(d, p0, p1, r0, sq, fill, hi, outl):
    """a muscle band drawn as a tapering capsule; sq squeezes its radius"""
    pts = path2(p0, p1)
    for (x, y, u) in pts:
        r = max(1.2, r0 * sq * (0.55 + 0.45 * math.sin(math.pi * u)))
        d.ellipse((x - r - 2, y - r - 2, x + r + 2, y + r + 2), fill=outl)
    for (x, y, u) in pts:
        r = max(1.2, r0 * sq * (0.55 + 0.45 * math.sin(math.pi * u)))
        d.ellipse((x - r, y - r, x + r, y + r), fill=fill)
    for (x, y, u) in pts:
        r = max(1.2, r0 * sq * (0.55 + 0.45 * math.sin(math.pi * u)))
        if r < 3.0:
            continue
        hx = x - r * 0.26
        hy = y - r * 0.30
        hr = r * 0.36
        d.ellipse((hx - hr, hy - hr, hx + hr, hy + hr), fill=hi)


def shiver_env(t):
    e = 0.0
    for g in SHIVER:
        dt = t - g
        if -0.05 <= dt < 0.62:
            if dt < 0.09:
                v = smooth((dt + 0.05) / 0.14)
            else:
                v = max(0.0, 1 - (dt - 0.09) / 0.53)
            e = max(e, v)
    return e


def shiver_count(t):
    return sum(1 for g in SHIVER if g <= t)


def warmth(t):
    """the heater gauge climbs through the Short"""
    return max(0.0, min(1.0, 0.14 + 0.66 * (t / 34.0)))


# ------------------------------------------------------------------ drawing
def body_shapes(d, jx, jy, outline):
    """the whole figure; outline=True draws the dark rim pass, then the
    colour pass covers every inner seam"""
    col = OUTL if outline else None
    g = 2 if outline else 0

    def ell(b, fill):
        d.ellipse((b[0] - g + jx, b[1] - g + jy, b[2] + g + jx, b[3] + g + jy),
                  fill=fill)

    def poly(pts, fill):
        p = [(x + jx, y + jy) for (x, y) in pts]
        if g:
            d.line(p + [p[0]], fill=fill, width=2 * g + 2, joint="curve")
        d.polygon(p, fill=fill)

    def seg(p0, p1, w, fill):
        d.line((p0[0] + jx, p0[1] + jy, p1[0] + jx, p1[1] + jy),
               fill=fill, width=w + 2 * g)
        if g:
            for q in (p0, p1):
                d.ellipse((q[0] + jx - (w // 2 + g), q[1] + jy - (w // 2 + g),
                           q[0] + jx + (w // 2 + g), q[1] + jy + (w // 2 + g)),
                          fill=fill)

    legs = LEG_L + LEG_R
    # legs
    poly(LEG_L, col or SKIN)
    poly(LEG_R, col or SKIN)
    ell(FOOT_L, col or SKIN_D)
    ell(FOOT_R, col or SKIN_D)
    # torso
    poly(TORSO, col or SKIN)
    if not outline:
        inner = [(CX + (x - CX) * 0.86, 296 + (y - 296) * 0.92) for (x, y) in TORSO]
        d.polygon([(x + jx, y + jy) for (x, y) in inner], fill=SKIN_D)
    # arms + hands
    seg(ARM_L[0], ARM_L[1], 15, col or SKIN)
    seg(ARM_R[0], ARM_R[1], 15, col or SKIN)
    ell(HAND_L, col or SKIN)
    ell(HAND_R, col or SKIN)
    # neck
    d.rectangle((NECK[0] + jx, NECK[1] + jy, NECK[2] + jx, NECK[3] + jy),
                fill=col or SKIN_D)
    if g:
        d.rectangle((NECK[0] + jx - g, NECK[1] + jy - g,
                     NECK[2] + jx + g, NECK[3] + jy + g), fill=col)
    # head + hair
    ell(HAIR_B, col or HAIR)
    ell(HEAD_B, col or SKIN)


def draw_brain(d, t, env):
    """the brain inside the head: a bumpy blob that flashes on every burst"""
    cx, cy = 135, 148
    bumps = [(-8, -3, 7), (0, -6, 8), (8, -3, 7), (-9, 4, 7), (0, 6, 8), (9, 4, 7)]
    k = min(1.0, env * 1.2) * 0.45
    fill = mix(BRAIN, (255, 226, 214), k)
    for (dx, dy, r) in bumps:
        d.ellipse((cx + dx - r - 2, cy + dy - r - 2,
                   cx + dx + r + 2, cy + dy + r + 2), fill=OUTL)
    for (dx, dy, r) in bumps:
        d.ellipse((cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r), fill=fill)
    # the two halves and a squiggle fold
    d.line((cx, cy - 9, cx, cy + 9), fill=BRAIN_D, width=1)
    d.arc((cx - 10, cy - 5, cx - 2, cy + 3), 200, 340, fill=BRAIN_D, width=1)
    d.arc((cx + 2, cy - 5, cx + 10, cy + 3), 200, 340, fill=BRAIN_D, width=1)
    d.arc((cx - 6, cy + 1, cx + 4, cy + 8), 20, 150, fill=BRAIN_D, width=1)


def draw_nerve(d, t, beat, env):
    """the signal line: brain -> spine -> arms and thighs, with pulses
    travelling down it"""
    bright = 0.35 if beat == 0 else (1.0 if beat in (1, 2) else 0.45)
    a = int(255 * bright)
    for (p0, p1) in NERVE_BRANCH:
        d.line((p0[0], p0[1], p1[0], p1[1]), fill=NERVE + (a // 2,), width=1)
    d.line((SPINE[0][0], SPINE[0][1], SPINE[1][0], SPINE[1][1]),
           fill=NERVE + (a,), width=1)
    # pulses running down the spine, then out along the branches
    for k in range(3):
        u = (t * 1.35 + k / 3.0) % 1.0
        y = SPINE[0][1] + (SPINE[1][1] - SPINE[0][1]) * u
        x = SPINE[0][0]
        d.rectangle((x - 2, y - 2, x + 2, y + 2), fill=YELLOW + (a,))
    if beat in (1, 2):
        for k in range(2):
            u = (t * 1.1 + k * 0.5) % 1.0
            for (p0, p1) in NERVE_BRANCH:
                x = p0[0] + (p1[0] - p0[0]) * u
                y = p0[1] + (p1[1] - p0[1]) * u
                d.rectangle((x - 1, y - 1, x + 1, y + 1), fill=COLD_HI + (a,))


def draw_heat(d, t, beat):
    """warm heat dots lifting off the sides of the body once the muscles
    make heat"""
    heat = max(0.0, min(1.0, 0.15 + 0.70 * (t / 34.0)))
    n = 14
    for k in range(n):
        u = ((t * 0.34 + k / n) % 1.0)
        side = k % 2
        x = (58 + (k * 13) % 26) if side == 0 else (188 + (k * 17) % 28)
        y = 452 - u * 300
        x += 5 * math.sin(2 * math.pi * (u * 1.6 + k * 0.31))
        r = 1 + (k % 2)
        a = int(255 * (0.30 + 0.70 * heat) * math.sin(math.pi * u))
        if a > 12:
            d.ellipse((x - r - 1, y - r - 1, x + r + 1, y + r + 1),
                      fill=HEAT + (a // 2,))
            d.ellipse((x - r, y - r, x + r, y + r), fill=HEAT + (a,))
            if a > 130:
                d.ellipse((x - 1, y - 1, x + 1, y + 1), fill=HEAT_HI + (a,))


def draw_cold(img, t):
    """cold wind streaks and snowflakes, behind the body"""
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(14):
        seed = k * 37.7
        x = (t * 78 + seed * 3) % (LW + 80) - 40
        y = 126 + int((seed * 7) % 330)
        ln = 10 + (k % 3) * 9
        a = 80 + 70 * (k % 2)
        d.line((x, y, x + ln, y - 2), fill=COLD + (a,), width=1)
    for k in range(34):
        x = (k * 53) % LW
        y = (t * 20 + k * 67) % (LH + 24) - 12
        x += 4 * math.sin(2 * math.pi * (t * 0.25 + k * 0.17))
        r = 1 + (k % 2)
        d.rectangle((x, y, x + r, y + r), fill=COLD_HI + (150 + 60 * (k % 2),))


def draw_gauge(img, t, env):
    """the thermometer on the left: the mercury climbs as the body warms"""
    d = ImageDraw.Draw(img, "RGBA")
    x0, y0, x1, y1 = GAUGE
    d.rounded_rectangle((x0 - 3, y0 - 3, x1 + 3, y1 + 3), radius=6,
                        fill=(10, 14, 28, 235), outline=COLD + (255,), width=1)
    d.rectangle((x0, y0, x1, y1), fill=(22, 30, 50, 255))
    w = warmth(t)
    h = int((y1 - y0 - 4) * w)
    colr = mix(mix(MERCOLD, (250, 248, 232), min(1.0, w * 2.1)),
                HEAT, max(0.0, (w - 0.48) / 0.52))
    d.rectangle((x0 + 2, y1 - 2 - h, x1 - 2, y1 - 2), fill=colr + (255,))
    for ty in range(y0 + 8, y1 - 4, 18):
        d.line((x1 - 7, ty, x1 - 2, ty), fill=COLD_HI + (150,), width=1)
    bx, by = BULB_C
    d.ellipse((bx - BULB_R - 2, by - BULB_R - 2, bx + BULB_R + 2, by + BULB_R + 2),
              fill=(10, 14, 28, 235), outline=COLD + (255,), width=1)
    d.ellipse((bx - BULB_R, by - BULB_R, bx + BULB_R, by + BULB_R),
              fill=colr + (255,))
    d.ellipse((bx - 4, by - 5, bx + 1, by), fill=WHITE + (150,))
    lab = L["gauge"]
    img.alpha_composite(lab, (x0 + (x1 - x0 - lab.width) // 2,
                              y0 - lab.height - 6))


def hud(img, beat, tl, t, cnt, flash):
    d = ImageDraw.Draw(img, "RGBA")
    tag = L["tag"][min(beat, 4)]
    d.rounded_rectangle((8, 8, 8 + tag.width + 8, 8 + tag.height + 4), radius=4,
                        fill=(10, 14, 28, 235), outline=YELLOW + (255,), width=1)
    img.alpha_composite(tag, (12, 10))

    bx0, by0, bx1, by1 = counter_box()
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=4,
                        fill=(10, 14, 28, 235),
                        outline=(YELLOW if flash else (110, 140, 180)) + (255,),
                        width=1)
    lab = L["count"]
    img.alpha_composite(lab, (bx0 + (bx1 - bx0 - lab.width) // 2, by0 + 4))
    f = F(LAT_B, 24 if flash else 21)
    s = str(cnt)
    tw = text_w(s, f)
    ny = by0 + 4 + lab.height + 2
    d.text((bx0 + (bx1 - bx0 - tw) // 2 - f.getbbox(s)[0], ny), s, font=f,
           fill=(YELLOW if flash else WHITE) + (255,))


def pop_text(img, t):
    """the 'விறு!' that pops on every shiver burst, in the free bottom-left"""
    for g in SHIVER:
        dt = t - g
        if 0.04 <= dt < 0.60:
            k = 1.25 if dt < 0.16 else 1.0
            lay = L["pop"]
            if k != 1.0:
                lay = lay.resize((int(lay.width * k), int(lay.height * k)),
                                 Image.NEAREST)
            a = 1.0 if dt < 0.36 else max(0.0, 1 - (dt - 0.36) / 0.24)
            if a < 0.99:
                lay = lay.copy()
                lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
            px = max(SAFE_L + 2, min(SAFE_R - lay.width - 2, POP_X))
            py = max(SAFE_T + 2, min(SAFE_B - lay.height - 2, POP_Y))
            img.alpha_composite(lay, (int(px), int(py)))


def camera(im, t):
    z = 1.0 + 0.05 * (t / DUR)
    w = int(round(LW / z))
    h = int(round(LH / z))
    x0 = (LW - w) // 2 + int(round(3 * (t / DUR)))
    y0 = (LH - h) // 2
    x0 = max(0, min(LW - w, x0))
    y0 = max(0, min(LH - h, y0))
    return im.crop((x0, y0, x0 + w, y0 + h)).resize((W, H), Image.NEAREST)


# ------------------------------------------------------------------ frames
def frame(i):
    global BASE, L
    if BASE is None:
        BASE = build_base()
    if L is None:
        L = build_layers()

    t = i / FPS
    beat = 0
    for k in range(6):
        if t >= B[k]:
            beat = k
    tl = t - B[beat]

    env = shiver_env(t)

    img = BASE.convert("RGBA")
    draw_cold(img, t)

    # the heater glow grows behind the body as the muscles make heat
    wm = warmth(t)
    glow = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for (rr, al) in ((150, 16), (108, 20), (72, 24)):
        gd.ellipse((CX - rr, 300 - rr * 1.5, CX + rr, 300 + rr * 1.5),
                   fill=HEAT + (int(al * wm),))
    img.alpha_composite(glow)

    # ---- the figure, shaking: fast tremor, bigger on a shiver burst --------
    amp = 0.7 + 2.6 * env
    jx = int(round(amp * math.sin(2 * math.pi * 9.0 * t)))
    jy = int(round(amp * 0.6 * math.sin(2 * math.pi * 9.0 * t + 1.1)))
    if env > 0.45:                       # a sharp jolt on the burst itself
        jx += 1 if int(t * 60) % 2 else -1
        jy += 1

    anat = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    d = ImageDraw.Draw(anat, "RGBA")

    body_shapes(d, jx, jy, outline=True)
    body_shapes(d, jx, jy, outline=False)

    # ---- the muscles: the organ that really moves -------------------------
    for (p0, p1, r0, ph) in MUSCLES:
        c = 0.5 + 0.5 * math.sin(2 * math.pi * 9.0 * t + ph)     # contraction
        sq = 1.0 - 0.17 * c - 0.11 * env
        fill = mix(MUSC, MUSC_HI, 0.22 * env)
        draw_muscle(d, (p0[0] + jx, p0[1] + jy), (p1[0] + jx, p1[1] + jy),
                    r0, sq, fill, MUSC_HI, OUTL)
        # a fibre line down the middle of the band
        d.line((p0[0] + jx, p0[1] + jy + 2, p1[0] + jx, p1[1] + jy - 2),
               fill=MUSC_D, width=1)

    # shake marks beside the arms while the burst is strong
    if env > 0.25:
        a = int(220 * min(1.0, env * 1.3))
        for (mx, s) in ((70, 1), (200, -1)):
            for k in range(3):
                yy = 210 + k * 26 + int(4 * math.sin(t * 22 + k))
                d.line((mx, yy, mx + 8 * s, yy - 4), fill=COLD_HI + (a,), width=1)

    draw_brain(d, t, env)
    draw_nerve(d, t, beat, env)
    draw_heat(d, t, beat)

    img.alpha_composite(anat)

    # ---- scene-space labels (they follow the anatomy) ----------------------
    if beat == 1:
        a = ease_out((tl - 0.30) / 0.40)
        if a > 0:
            lay = L["label_brain"]
            lx = 12 - int(10 * (1 - a))
            label_box(img, lay, lx, 136, a)
            arrow_label(img, lx + lay.width + 7, 145, 124, 150, a)
    elif beat == 2:
        a = ease_out((tl - 0.30) / 0.40)
        if a > 0:
            lay = L["label_musc"]
            lx = SAFE_R - lay.width - 4
            label_box(img, lay, lx + int(10 * (1 - a)), 232, a)
            arrow_label(img, lx - 7, 240, 186, 250, a)

    draw_gauge(img, t, env)
    pop_text(img, t)

    # ---------------- camera on the scene only -----------------------------
    scene = camera(img.convert("RGB"), t).convert("RGBA")

    # ---------------- screen-space overlay: HUD, beat text, end card -------
    ov = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    cnt = shiver_count(t)
    flash = any(0 <= t - g < 0.30 for g in SHIVER)
    hud(ov, beat, tl, t, cnt, flash)

    if beat == 0:
        put(ov, L["b1"], TEXT_Y)                     # hook on screen at frame 0
    elif beat == 1:
        beat_text(ov, L["b2"], TEXT_Y, tl)
    elif beat == 2:
        beat_text(ov, L["b3"], TEXT_Y, tl)
    elif beat == 3:
        beat_text(ov, L["b4"], TEXT_Y, tl)
    elif beat == 4:
        beat_text(ov, L["b5"], TEXT_Y, tl)
    else:
        d2 = ImageDraw.Draw(ov, "RGBA")
        d2.rectangle((0, 0, LW, LH), fill=(8, 12, 26, 214))
        e1 = ease_out(tl / 0.35)
        put(ov, L["end1"], 150, dy=int(20 * (1 - e1)), alpha=e1)
        e2 = ease_out((tl - 0.25) / 0.30)
        if e2 > 0:
            kk2 = 0.9 + 0.1 * e2 + 0.02 * math.sin(tl * 5.0) * e2
            pw, ph = int(128 * kk2), int(30 * kk2)
            lay = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
            dl = ImageDraw.Draw(lay)
            cx, cy = LW // 2, 224
            dl.rounded_rectangle((cx - pw // 2, cy - ph // 2, cx + pw // 2, cy + ph // 2),
                                 radius=ph // 2, fill=RED + (255,))
            f = F(LAT_B, int(14 * kk2))
            tw = text_w("SUBSCRIBE", f)
            dl.text((cx - tw // 2 - f.getbbox("SUBSCRIBE")[0], cy - 9), "SUBSCRIBE",
                    font=f, fill=WHITE + (255,))
            ov.alpha_composite(lay)
        e3 = ease_out((tl - 0.55) / 0.30)
        if e3 > 0:
            put(ov, L["end2"], 262, dy=int(16 * (1 - e3)), alpha=e3)
        e4 = ease_out((tl - 0.80) / 0.30)
        if e4 > 0:
            put(ov, L["end3"], 312, dy=int(16 * (1 - e4)), alpha=e4)
            put(ov, L["end4"], 342, dy=int(16 * (1 - e4)), alpha=e4)
        e5 = ease_out((tl - 1.05) / 0.30)
        if e5 > 0:
            put(ov, L["end5"], 392, dy=int(16 * (1 - e5)), alpha=e5)

    scene.alpha_composite(ov.resize((W, H), Image.NEAREST))
    return scene.convert("RGB")


def render_frames(a=0, b=NF):
    OUT.joinpath("frames").mkdir(parents=True, exist_ok=True)
    for i in range(a, b):
        frame(i).save(OUT / "frames" / f"{i:04d}.png")
        if i % 120 == 0:
            print("frame", i, flush=True)


# ------------------------------------------------------------------ audio
MUSIC_GAIN = 0.32


def music_bed(n, sr):
    t = np.arange(n, dtype=np.float32) / sr
    sa = 146.83
    pad = (0.50 * np.sin(2 * np.pi * sa * t)
           + 0.32 * np.sin(2 * np.pi * sa * 1.5 * t)
           + 0.18 * np.sin(2 * np.pi * sa * 2.0 * t))
    pad *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t)
    y = pad.astype(np.float32) * 0.5
    for k, tt in enumerate(np.arange(0.6, DUR - 1.0, 2.6)):
        i0 = int(tt * sr)
        seg = t[i0:] - tt
        f = sa * (2.0 if k % 2 else 1.5)
        bell = (np.sin(2 * np.pi * f * seg) + 0.4 * np.sin(2 * np.pi * f * 2 * seg)) * np.exp(-seg / 1.4)
        y[i0:] += 0.35 * bell.astype(np.float32)
    y /= (np.sqrt((y ** 2).mean()) or 1.0)
    y = np.clip(y, -2.5, 2.5)
    fi, fo = int(0.9 * sr), int(2.2 * sr)
    y[:fi] *= np.linspace(0, 1, fi)
    y[-fo:] *= np.linspace(1, 0, fo)
    return y


def shiver_sfx(n, sr):
    """a chattering 'brrr' on every shiver burst: a short buzz tremolo at
    about 11 Hz, and two cold wind gusts"""
    rng = np.random.default_rng(7)
    y = np.zeros(n, np.float32)
    dur = int(0.40 * sr)
    seg = np.arange(dur, dtype=np.float32) / sr
    env = np.sin(np.pi * np.clip(seg / 0.40, 0, 1)) ** 0.9
    noise = rng.standard_normal(dur).astype(np.float32)
    noise = np.convolve(noise, np.ones(48) / 48.0, mode="same")
    trem = 0.45 + 0.55 * np.sign(np.sin(2 * np.pi * 11.0 * seg))
    tone = 0.5 * np.sin(2 * np.pi * 96 * seg) + 0.25 * np.sin(2 * np.pi * 192 * seg)
    swell = (noise * 1.9 + tone * 0.35) * env * trem
    for g in SHIVER:
        i0 = int(g * sr)
        if i0 + dur <= n:
            y[i0:i0 + dur] += swell.astype(np.float32) * 0.55
    # cold wind gusts: at the top of the hook and at the signal beat
    gd = int(1.1 * sr)
    gs = np.arange(gd, dtype=np.float32) / sr
    ge = np.sin(np.pi * np.clip(gs / 1.1, 0, 1)) ** 1.4
    wn = rng.standard_normal(gd).astype(np.float32)
    wn = np.convolve(wn, np.ones(180) / 180.0, mode="same")
    gust = wn * ge * 3.2
    for g0 in (0.10, 13.20):
        i0 = int(g0 * sr)
        if i0 + gd <= n:
            y[i0:i0 + gd] += gust.astype(np.float32) * 0.55
    return y


def build_audio():
    names = ["h1", "h2", "h3", "h4", "h5", "h6"]
    sr = None
    track = None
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
    for name, at in zip(names, VO_AT):
        st = int(at * sr)
        track[st:st + fade] *= np.linspace(0, 1, fade)
    peak = np.max(np.abs(track)) or 1.0
    vrms = float(np.sqrt((track ** 2).mean())) or 1.0
    track = track / peak * 0.75 * 32767.0
    bed = music_bed(len(track), sr)
    track = track + bed * (vrms / peak) * 0.75 * 32767.0 * MUSIC_GAIN
    track = track + shiver_sfx(len(track), sr) * 0.75 * 32767.0 * 0.30
    track = np.clip(track, -32767, 32767)
    w = wave.open(str(OUT / "vo.wav"), "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(track.astype(np.int16).tobytes()); w.close()
    print("vo.wav", len(track) / sr, "s")


def encode():
    vo = OUT / "vo.wav"
    norm = OUT / "vo_norm.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vo),
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
                    "-ac", "2", str(norm)], check=True)
    mp4 = OUT / "body_short.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                    "-framerate", str(FPS), "-i", str(OUT / "frames" / "%04d.png"),
                    "-i", str(norm),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "19",
                    "-profile:v", "high", "-pix_fmt", "yuv420p",
                    "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
                    "-t", str(DUR), "-movflags", "+faststart", str(mp4)], check=True)
    print("wrote", mp4)


# --------------------------------------------------------------- the voice
# The 6 spoken Tamil lines (one per beat).
VO = [
    "குளிரில் ஏன் நடுங்குறோம்? அதுக்கு பின்னாடி ஒரு காரணம் இருக்கு!",
    "சருமம் குளிரை உணர்ந்ததும், மூளைக்கு சிக்னல் போகும். மூளை உடனே திட்டம் போடும்.",
    "மூளை சொல்றது: தசைகளே, வேகமா சுருங்கி விரியுங்க! அப்படின்னு உத்தரவு போகும்.",
    "அந்த வேக அதிர்வே சூடு. அதனால தான் நடுங்குறது உடம்போட ஹீட்டர்!",
    "கம்பளி போர்த்தா அந்த சூடு தங்கும். நடுங்குறது நல்ல அறிகுறி தான்!",
    "தினமும் புதிய தகவல். சப்ஸ்கிரைப் பண்ணுங்க!",
]


def voice():
    d = os.environ.get("HF_TTS_DIR", "hf-tts")
    if d not in sys.path:
        sys.path.insert(0, d)
    from indic_tiny_tts import TinyTTSOnnx
    tts = TinyTTSOnnx.from_pretrained(d, threads=4)
    OUT.mkdir(parents=True, exist_ok=True)
    for k, txt in enumerate(VO, 1):
        wav = tts.synthesize(txt, voice="male", speed=1.15)
        tts.save_wav(wav, str(OUT / f"h{k}.wav"))
        print("h%d %.2f s  %s" % (k, len(wav) / tts.sample_rate, txt[:40]), flush=True)
    print("voice done")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "frames"
    if cmd == "still":
        OUT.joinpath("still").mkdir(parents=True, exist_ok=True)
        for tt in [float(x) for x in sys.argv[2:]]:
            frame(int(round(tt * FPS))).save(OUT / "still" / f"t{tt:05.2f}.png")
            print("still", tt)
    elif cmd == "frames":
        a = int(sys.argv[2]) if len(sys.argv) > 2 else 0
        b = int(sys.argv[3]) if len(sys.argv) > 3 else NF
        render_frames(a, b)
    elif cmd == "voice":
        voice()
    elif cmd == "audio":
        build_audio()
    elif cmd == "encode":
        encode()

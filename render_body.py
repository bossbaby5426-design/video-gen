#!/usr/bin/env python3
"""
render_body.py - a 40-second Tamil pixel-art body-explainer Short.

Drawn on a 270x480 low-res canvas with PIL and blown up 4x with NEAREST, so
the anatomy, the HUD and the Tamil type are all chunky pixel art.  Today's
topic: why do we yawn?  A tired brain warms up -> the brain sends a signal ->
the jaw swings wide open and a deep breath pulls cool air in -> the cool air
reaches the brain and cools it -> and a yawn is catching: see one, yawn too.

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
# 2026-12-30: a teal-navy night (29/12 violet-navy, 28/12 indigo-navy)
BG = (14, 42, 72)
BG_LN = (20, 54, 88)
BG_DOT = (8, 24, 46)
OUTL = (6, 10, 22)
SKIN = (214, 158, 96)
FLESH = (140, 34, 50)
FLESH_D = (100, 20, 36)
LUNG = (240, 150, 160)
LUNG_D = (176, 84, 104)
LUNG_HI = (255, 200, 204)
TUBE = (232, 232, 220)
TUBE_D = (150, 152, 150)
MOUTH_D = (54, 12, 24)
TONGUE = (226, 108, 116)
TONGUE_D = (160, 60, 74)
BRAIN_COOL = (128, 214, 250)
BRAIN_WARM = (252, 232, 150)
BRAIN_HOT = (255, 140, 56)
DIA = (206, 70, 78)
DIA_D = (136, 30, 46)
DIA_HI = (248, 128, 118)
AIR = (120, 232, 255)
AIR_HI = (238, 252, 255)
YELLOW = (255, 226, 96)
WHITE = (246, 246, 240)
RED = (226, 44, 38)

# ------------------------------------------------------------------ timeline
B = [0.0, 5.2, 13.2, 20.4, 27.6, 35.4, 40.0]     # 6 beats
VO_AT = [0.15, 5.40, 13.40, 20.60, 27.80, 35.60]  # voice clip start per beat
YAWN = [0.7, 3.0, 6.6, 9.3, 11.5, 14.8, 17.3, 19.4,
        21.8, 24.3, 26.2, 28.5, 31.4, 33.5]

# ------------------------------------------------------------------ text
TEXT = {
    "b1": ["கொட்டாவி ஏன் வருது?", "மூளைக்கு என்ன ஆகும்?"],
    "b2": ["சோர்வா இருக்கும்போது", "மூளை கொஞ்சம் சூடாகும்"],
    "b3": ["மூளை சிக்னல் அனுப்பும்", "வாய் அகலமா திறக்கும்"],
    "b4": ["குளிர்ந்த காற்று உள்ளே", "மூளை குளிரும்!"],
    "b5": ["கொட்டாவி தொற்றும்!", "ஒருத்தர் விட்டா நமக்கும் வரும்"],
    "tags": ["ஏன்?", "சூடு", "சிக்னல்", "குளிர்", "தொற்று"],
    "count": "கொட்டாவி",
    "label_brain": "மூளை",
    "label_jaw": "தாடை",
    "label_lung": "நுரையீரல்",
    "pop": "ஆஆ...",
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
# the head is a right-facing cutaway: a fixed upper head + a jaw that swings
# on a hinge, so the mouth really opens.
HINGE = (150, 208)
UPHEAD = [(92, 138), (98, 120), (122, 106), (152, 104), (176, 114), (190, 130),
          (196, 148), (192, 162), (202, 174), (212, 186), (206, 198), (192, 200),
          (160, 204), (150, 208),
          (146, 210), (134, 218), (126, 236), (124, 252), (110, 254), (96, 244),
          (88, 214), (88, 172)]
JAW = [(150, 208), (190, 204), (200, 212), (196, 226), (180, 238), (158, 244),
       (144, 240), (140, 224)]
HBX, HBY, HBW, HBH = 64, 82, 176, 212            # head layer box
HDY = 28                                         # head sits this much lower
HINGE_L = (HINGE[0] - HBX, HINGE[1] - HBY)        # hinge inside the box

NECK = [(116, 264), (162, 264), (170, 300), (108, 300)]
TORSO = [(112, 298), (166, 298), (182, 312), (200, 334), (206, 388), (200, 428),
         (192, 458), (88, 458), (80, 428), (74, 388), (70, 334), (76, 312),
         (96, 298)]
CX = 138
TR_X0, TR_X1 = 131, 145
TR_TOP, TR_BOT = 264, 306
LUNG_L = (78, 314, 128, 404)
LUNG_R = (150, 314, 200, 404)
DIA_BASE = 422
DIA_X0, DIA_X1 = 74, 202
DIA_CX = (DIA_X0 + DIA_X1) / 2

SAFE_L, SAFE_R, SAFE_T, SAFE_B = 11, 259, 14, 466   # camera-safe canvas box

BASE = None
L = None
TEXT_Y = 66


def dithered_bg():
    """Teal-navy gradient in three shades, Bayer 4x4 ordered dither.
    Dithering comes from the MIT-licensed `dithering` package
    (github.com/tensorhead/dithering, pip install dithering).  If it is not
    installed the plain flat background is used instead."""
    try:
        import dithering
        top = np.array([22, 56, 88], np.float32)
        bot = np.array([6, 18, 36], np.float32)
        g = np.linspace(0, 1, LH, dtype=np.float32)[:, None, None]
        arr = np.repeat((top * (1 - g) + bot * g).astype(np.uint8), LW, axis=1)
        out = dithering.dither(arr, "bayer4",
                               palette=[(6, 18, 36), (14, 42, 72), (22, 56, 88)])
        im = Image.fromarray(out, "RGB")
        d = ImageDraw.Draw(im)
        for y in range(0, LH, 3):
            d.line((0, y, LW, y), fill=(18, 48, 78))
        return im
    except Exception:
        im = Image.new("RGB", (LW, LH), BG)
        d = ImageDraw.Draw(im)
        for y in range(0, LH, 3):
            d.line((0, y, LW, y), fill=BG_LN)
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
        d.rectangle((sx, sy, sx + 1, sy + 1), fill=(70, 120, 150))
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
    d["label_jaw"] = text_layer([TEXT["label_jaw"]], 11, YELLOW, stroke=1, max_w=120)
    d["label_lung"] = text_layer([TEXT["label_lung"]], 11, YELLOW, stroke=1, max_w=120)
    d["pop"] = text_layer([TEXT["pop"]], 22, YELLOW, stroke=3, max_w=150)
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
                        radius=3, fill=(10, 14, 36, a),
                        outline=YELLOW + (int(255 * alpha),), width=1)
    img.alpha_composite(layer, (x, y))


# ------------------------------------------------------------------ the body
def yawn_env(t):
    """0..1 how far the mouth is open at time t"""
    o = 0.0
    for t0 in YAWN:
        dt = t - t0
        if -0.55 <= dt < 0.0:
            o = max(o, smooth((dt + 0.55) / 0.55))
        elif 0.0 <= dt < 0.30:
            o = max(o, 1.0)
        elif 0.30 <= dt < 0.80:
            o = max(o, 1.0 - (dt - 0.30) / 0.50)
    return o


def yawn_count(t):
    return sum(1 for t0 in YAWN if t0 <= t)


def brain_heat(t):
    """the brain warms up when tired, and cools again on the deep cool breath"""
    if t < B[1]:
        h = 0.22
    elif t < B[2]:
        h = 0.22 + 0.78 * (t - B[1]) / (B[2] - B[1])
    elif t < B[3]:
        h = 1.0
    elif t < B[4]:
        h = 1.0 - (t - B[3]) / (B[4] - B[3])
    else:
        h = 0.12
    h += 0.06 * math.sin(t * 7.0)
    return max(0.0, min(1.0, h))


def _rot(p, ang, c=HINGE):
    cs, sn = math.cos(ang), math.sin(ang)
    dx, dy = p[0] - c[0], p[1] - c[1]
    return (c[0] + dx * cs - dy * sn, c[1] + dx * sn + dy * cs)


def brain_col(heat):
    """cyan (cool) -> warm yellow -> orange (hot); no muddy mid-tone"""
    if heat <= 0.5:
        return mix(BRAIN_COOL, BRAIN_WARM, heat / 0.5)
    return mix(BRAIN_WARM, BRAIN_HOT, (heat - 0.5) / 0.5)


def brain_glow(lay, P, ox, oy, heat):
    """soft heat halo, clipped to the head so it never spills on the sky"""
    gcol = mix((110, 200, 240), (255, 170, 60), heat)
    g = Image.new("RGBA", (HBW, HBH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g, "RGBA")
    for k, a in ((1.42, 44), (1.24, 62), (1.10, 82)):
        gd.ellipse((132 - 34 * k - ox, 146 - 27 * k - oy,
                    132 + 34 * k - ox, 146 + 27 * k - oy), fill=gcol + (a,))
    mask = Image.new("L", (HBW, HBH), 0)
    ImageDraw.Draw(mask).polygon(P(UPHEAD), fill=255)
    g.putalpha(ImageChops.multiply(g.getchannel("A"), mask))
    lay.alpha_composite(g)


def draw_brain(d, ox, oy, heat, t):
    """brain; colour slides cyan -> orange as the brain warms up"""
    col = brain_col(heat)
    d.ellipse((100 - ox, 121 - oy, 164 - ox, 171 - oy),
              fill=col + (255,), outline=OUTL + (255,), width=2)
    gd = mix((40, 96, 136), (168, 62, 30), heat)
    d.arc((108 - ox, 128 - oy, 132 - ox, 154 - oy), 200, 340, fill=gd + (255,), width=2)
    d.arc((128 - ox, 126 - oy, 152 - ox, 156 - oy), 20, 160, fill=gd + (255,), width=2)
    d.arc((112 - ox, 148 - oy, 136 - ox, 168 - oy), 200, 340, fill=gd + (255,), width=2)
    d.arc((136 - ox, 144 - oy, 158 - ox, 168 - oy), 30, 170, fill=gd + (255,), width=2)
    # a little heat shimmer rising off the brain when it is hot
    if heat > 0.55:
        a = int(200 * (heat - 0.55) / 0.45)
        for j in range(3):
            ph = (t * 1.6 + j / 3.0) % 1.0
            xx = 112 + j * 16 - ox
            yy = 118 - oy - ph * 20
            d.line((xx, yy, xx, yy - 5), fill=(255, 190, 90, int(a * (1 - ph))), width=2)


def head_layer(t, openv, heat, blink, beat):
    """the head cutaway as its own RGBA box layer: skull, brain, eye, a
    mouth cavity that opens, and a jaw that really swings on its hinge"""
    lay = Image.new("RGBA", (HBW, HBH), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    ox, oy = HBX, HBY

    def P(pts):
        return [(x - ox, y - oy) for (x, y) in pts]

    # upper head
    d.polygon(P(UPHEAD), fill=FLESH)
    d.line(P(UPHEAD + [UPHEAD[0]]), fill=SKIN, width=3)

    brain_glow(lay, P, ox, oy, heat)
    draw_brain(d, ox, oy, heat, t)

    # eye — big enough to read; shuts while the yawn is under way
    ex0, ey0, ex1, ey1 = 158, 146, 184, 172
    if blink:
        d.arc((ex0 - 2 - ox, ey0 + 6 - oy, ex1 + 2 - ox, ey1 + 10 - oy), 200, 340,
              fill=WHITE + (255,), width=4)
    else:
        d.ellipse((ex0 - ox, ey0 - oy, ex1 - ox, ey1 - oy), fill=WHITE + (255,),
                  outline=OUTL + (255,), width=2)
        d.ellipse((ex0 + 9 - ox, ey0 + 8 - oy, ex0 + 19 - ox, ey0 + 18 - oy),
                  fill=OUTL + (255,))

    # the jaw swings down about the hinge
    ang = 0.75 * openv
    jaw = [_rot(p, ang) for p in JAW]

    # mouth cavity between the upper lip line and the jaw
    cav = [(150, 208), (170, 203), (192, 200)] + [_rot(p, ang) for p in
                                                    ((200, 212), (196, 226),
                                                     (180, 238), (158, 244),
                                                     (144, 240), (140, 224))]
    d.polygon(P(cav), fill=MOUTH_D)
    # a glint of teeth on the upper lip
    d.line(P([(184, 202), (190, 200)]), fill=(250, 250, 240), width=2)

    # jaw over the cavity: only its outer edge is stroked, so it reads as one
    # piece of face and not as a lump stuck under the mouth
    d.polygon(P(jaw), fill=FLESH)
    d.line(P(jaw[1:] + [jaw[0]]), fill=SKIN, width=3)
    if openv < 0.30:                       # shut mouth: a dark lip line
        d.line(P([(150, 208), (172, 203), (191, 200)]), fill=MOUTH_D + (255,), width=2)

    # the tongue sits on the floor of the mouth, so it rides the jaw
    if openv > 0.12:
        tc = _rot((172, 226), ang)
        d.ellipse((tc[0] - 14 - ox, tc[1] - 6 - oy, tc[0] + 14 - ox, tc[1] + 6 - oy),
                  fill=TONGUE + (255,), outline=TONGUE_D + (255,), width=2)

    # the nerve signal: brain -> jaw hinge (beat 3)
    if B[2] <= t < B[3]:
        for j in range(3):
            p = ((t * 2.0 + j / 3.0) % 1.0)
            xx = 132 + (152 - 132) * p
            yy = 172 + (206 - 172) * p
            d.rectangle((int(xx) - 3 - ox, int(yy) - 3 - oy,
                         int(xx) + 3 - ox, int(yy) + 3 - oy), fill=AIR + (255,))
            d.rectangle((int(xx) - 1 - ox, int(yy) - 1 - oy,
                         int(xx) + 1 - ox, int(yy) + 1 - oy), fill=AIR_HI + (255,))
    return lay


def draw_lungs(anat, inf, sx):
    """inf 0..1 lung inflation; the lungs swell sideways and up"""
    d = ImageDraw.Draw(anat, "RGBA")
    kw = 1.0 + 0.42 * inf
    kh = 1.0 + 0.10 * inf
    for (x0, y0, x1, y1) in (LUNG_L, LUNG_R):
        cx = CX + ((x0 + x1) / 2 - CX) * sx
        w = (x1 - x0) * kw * sx
        h = (y1 - y0) * kh
        ax0, ax1 = cx - w / 2, cx + w / 2
        ay1 = y1
        ay0 = y1 - h
        d.rounded_rectangle((ax0, ay0, ax1, ay1), radius=int(w / 2),
                            fill=LUNG + (255,), outline=LUNG_D + (255,), width=2)
        d.rounded_rectangle((ax0 + 5, ay0 + 12, ax0 + 15, ay0 + h * 0.60),
                            radius=5, fill=LUNG_HI + (255,))
        d.arc((ax0 + 6, ay1 - 40, ax1 - 6, ay1 - 6), 200, 340,
              fill=LUNG_D + (255,), width=2)
    d.line((CX, TR_BOT, CX - 32, 322), fill=TUBE_D + (255,), width=5)
    d.line((CX, TR_BOT, CX + 32, 322), fill=TUBE_D + (255,), width=5)
    d.line((CX - 32, 322, CX - 40, 356), fill=TUBE_D + (255,), width=3)
    d.line((CX + 32, 322, CX + 40, 356), fill=TUBE_D + (255,), width=3)


def draw_diaphragm(anat, h, drop):
    """dome muscle under the lungs: h = dome height, drop = how far it sank"""
    d = ImageDraw.Draw(anat, "RGBA")
    base = DIA_BASE + drop
    pts = []
    for x in range(DIA_X0, DIA_X1 + 1, 4):
        u = (x - DIA_CX) / ((DIA_X1 - DIA_X0) / 2)
        pts.append((x, base - h * (1 - u * u)))
    poly = pts + [(DIA_X1, base + 12), (DIA_X0, base + 12)]
    d.polygon(poly, fill=DIA + (255,))
    d.line(pts, fill=DIA_HI + (255,), width=3)
    d.line([(DIA_X0, base + 12), (DIA_X1, base + 12)], fill=DIA_D + (255,), width=3)


def _resample(pts, n=160):
    out = []
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        seg = max(2, int(math.hypot(x1 - x0, y1 - y0)))
        for k in range(seg):
            u = k / seg
            out.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))
    out.append(pts[-1])
    # resample to n even points
    idx = [int(i * (len(out) - 1) / (n - 1)) for i in range(n)]
    return [out[i] for i in idx]


AIR_PATH = _resample([(208, 250), (188, 252), (166, 258), (150, 268),
                      (139, 278), (139, 292), (139, 302)], 180)


def draw_air(anat, t, openv):
    """cool air rushes in through the open mouth and down to the lungs"""
    if openv <= 0.25:
        return
    d = ImageDraw.Draw(anat, "RGBA")
    a = int(255 * min(1.0, (openv - 0.25) / 0.45))
    for k in range(5):
        ph = ((t * 2.4 + k / 5.0) % 1.0)
        i = int(ph * (len(AIR_PATH) - 2))
        x, y = AIR_PATH[i]
        x2, y2 = AIR_PATH[i + 1]
        ang = math.atan2(y2 - y, x2 - x)
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy, dx
        tipx, tipy = x + dx * 4, y + dy * 4
        d.polygon([(tipx, tipy),
                   (x - dx * 4 + px * 5, y - dy * 4 + py * 5),
                   (x - dx * 4 - px * 5, y - dy * 4 - py * 5)],
                  fill=AIR + (a,))
        d.rectangle((x - 1, y - 1, x + 1, y + 1), fill=AIR_HI + (a,))


def ripples(img, t, mx, my):
    """beat 5: the yawn spreads out — a yawn is catching"""
    d = ImageDraw.Draw(img, "RGBA")
    for j in range(3):
        ph = ((t * 0.85 + j / 3.0) % 1.0)
        r = 8 + 36 * ph
        a = int(210 * (1 - ph))
        if a <= 0:
            continue
        d.arc((mx - r, my - r, mx + r, my + r), -46, 46, fill=AIR + (a,), width=2)


def arrow_label(img, x0, y0, x1, y1, alpha=1.0):
    """small pixel arrow from a label box to a body part"""
    d = ImageDraw.Draw(img, "RGBA")
    a = int(255 * alpha)
    d.line((x0, y0, x1, y1), fill=YELLOW + (a,), width=2)
    ang = math.atan2(y1 - y0, x1 - x0)
    for s in (-0.6, 0.6):
        d.line((x1, y1, x1 - 9 * math.cos(ang + s), y1 - 9 * math.sin(ang + s)),
               fill=YELLOW + (a,), width=2)


def hud(img, beat, tl, t, cnt, flash):
    d = ImageDraw.Draw(img, "RGBA")
    tag = L["tag"][min(beat, 4)]
    d.rounded_rectangle((8, 8, 8 + tag.width + 8, 8 + tag.height + 4), radius=4,
                        fill=(10, 14, 36, 235), outline=YELLOW + (255,), width=1)
    img.alpha_composite(tag, (12, 10))

    bx0, by0, bx1, by1 = counter_box()
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=4,
                        fill=(10, 14, 36, 235),
                        outline=(YELLOW if flash else (120, 140, 200)) + (255,),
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
    """the 'ஆஆ...' that pops on every yawn, kept inside the camera-safe area"""
    for t0 in YAWN:
        dt = t - t0
        if 0.05 <= dt < 0.70:
            k = 1.25 if dt < 0.18 else 1.0
            lay = L["pop"]
            if k != 1.0:
                lay = lay.resize((int(lay.width * k), int(lay.height * k)),
                                 Image.NEAREST)
            a = 1.0 if dt < 0.45 else max(0.0, 1 - (dt - 0.45) / 0.25)
            if a < 0.99:
                lay = lay.copy()
                lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
            px = max(SAFE_L + 2, min(SAFE_R - lay.width - 2, 52 - lay.width // 2))
            py = max(SAFE_T + 2, min(SAFE_B - lay.height - 2, 232 - lay.height // 2))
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

    openv = yawn_env(t)
    breath = 0.5 + 0.5 * math.sin(2 * math.pi * t / 4.0)
    heat = brain_heat(t)
    sx = 1.0 + 0.022 * breath + 0.055 * openv
    blink = openv > 0.45

    img = BASE.convert("RGBA")
    anat = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    d = ImageDraw.Draw(anat, "RGBA")

    # torso, lifting with the deep breath
    tp = [(CX + (x - CX) * sx, y) for (x, y) in TORSO]
    d.polygon(tp, fill=FLESH)
    d.line(tp + [tp[0]], fill=SKIN, width=3)
    d.line([(CX + 62 * sx, 320), (CX + 60 * sx, 410)], fill=FLESH_D, width=4)
    d.line([(CX - 62 * sx, 320), (CX - 60 * sx, 410)], fill=FLESH_D, width=4)

    # neck
    np_ = [(CX + (x - CX) * sx, y) for (x, y) in NECK]
    d.polygon(np_, fill=FLESH)
    d.line(np_ + [np_[0]], fill=SKIN, width=3)

    # trachea
    d.rectangle((TR_X0, TR_TOP, TR_X1, TR_BOT), fill=TUBE, outline=TUBE_D, width=2)
    for ry in range(TR_TOP + 8, TR_BOT, 12):
        d.line((TR_X0 + 1, ry, TR_X1 - 1, ry), fill=TUBE_D, width=1)

    draw_lungs(anat, openv, sx)
    draw_diaphragm(anat, 26 - 7 * breath - 10 * openv, 14 * openv)
    draw_air(anat, t, openv)

    # the head cutaway, on its own box layer so it can jolt and tilt
    hl = head_layer(t, openv, heat, blink, beat)
    if openv > 0.01:                        # the head tips back as the jaw drops
        hl = hl.rotate(6.0 * openv, resample=Image.NEAREST, center=HINGE_L)
    anat.alpha_composite(hl, (HBX, HBY + HDY))

    # beat-5 ripples: a yawn spreads
    if beat == 4:
        ripples(anat, t, 208, 250)

    # the whole body jolts on the peak of the yawn
    jolt_x = 3 if openv > 0.9 else 0
    img.alpha_composite(anat, (jolt_x, 0))

    # ---------------- scene-space labels (they follow the anatomy) --------
    if beat == 1:
        a = ease_out((tl - 0.30) / 0.40)
        if a > 0:
            lay = L["label_brain"]
            label_box(img, lay, 12 - int(10 * (1 - a)), 150, a)
            arrow_label(img, 12 + lay.width + 5, 156, 104, 172, a)
    elif beat == 2:
        a = ease_out((tl - 0.30) / 0.40)
        if a > 0:
            lay = L["label_jaw"]
            lx = SAFE_R - lay.width - 3
            label_box(img, lay, lx - int(10 * (1 - a)), 300, a)
            arrow_label(img, lx - 4, 306, 192, 258, a)
    elif beat == 3:
        a = ease_out((tl - 0.40) / 0.40)
        if a > 0:
            lay = L["label_lung"]
            label_box(img, lay, 12 - int(10 * (1 - a)), 336, a)
            arrow_label(img, 12 + lay.width + 5, 342, 92, 348, a)

    pop_text(img, t)

    # ---------------- camera on the scene only -----------------------------
    scene = camera(img.convert("RGB"), t).convert("RGBA")

    # ---------------- screen-space overlay: HUD, beat text, end card -------
    ov = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    cnt = yawn_count(t)
    flash = any(0 <= t - t0 < 0.35 for t0 in YAWN)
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
        d = ImageDraw.Draw(ov, "RGBA")
        d.rectangle((0, 0, LW, LH), fill=(6, 14, 30, 214))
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


def yawn_sfx(n, sr):
    """a soft open-mouth 'aaah' swell on every yawn, so the yawn is heard too"""
    rng = np.random.default_rng(11)
    y = np.zeros(n, np.float32)
    dur = int(0.85 * sr)
    seg = np.arange(dur, dtype=np.float32) / sr
    env = np.sin(np.pi * np.clip(seg / 0.85, 0, 1)) ** 1.4
    noise = rng.standard_normal(dur).astype(np.float32)
    noise = np.convolve(noise, np.ones(26) / 26.0, mode="same")
    f = 190 + 130 * np.clip(seg / 0.45, 0, 1) - 90 * np.clip((seg - 0.45) / 0.4, 0, 1)
    ph = 2 * np.pi * np.cumsum(f) / sr
    tone = 0.55 * np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)
    swell = (noise * 0.55 + tone * 0.9) * env
    for t0 in YAWN:
        i0 = int(t0 * sr)
        if i0 + dur <= n:
            y[i0:i0 + dur] += swell.astype(np.float32)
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
    track = track + yawn_sfx(len(track), sr) * 0.75 * 32767.0 * 0.26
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
    "கொட்டாவி ஏன் வருது? அதுக்கு பின்னாடி ஒரு காரணம் இருக்கு!",
    "நமக்கு தூக்கம் வரும் போது, மூளை கொஞ்சம் சூடாகும்.",
    "அப்போ மூளை ஒரு சிக்னல் அனுப்பும். வாய் அகலமா திறக்கும், நிறைய காற்று உள்ளே போகும்.",
    "குளிர்ந்த காற்று மூளைக்கு போய், அதை குளிர்விக்கும். அதான் கொட்டாவி!",
    "கொட்டாவி தொற்றிக்கொள்ளும். ஒருத்தர் கொட்டாவி விட்டா, நமக்கும் வரும்!",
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

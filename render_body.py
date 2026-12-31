#!/usr/bin/env python3
"""
render_body.py - a 40-second Tamil pixel-art body-explainer Short.

Drawn on a 270x480 low-res canvas with PIL and blown up 4x with NEAREST, so
the anatomy, the HUD and the Tamil type are all chunky pixel art.  Today's
topic: why does the stomach growl?  The stomach and gut squeeze and relax
(peristalsis) to push food, liquid and gas along -> that moving squeeze makes
the rumbling sound -> an empty stomach is hollow, so the same sound echoes
louder -> after eating it quiets down.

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
# 2026-12-31: a warm plum night (30/12 teal-navy, 29/12 violet-navy, 28/12 indigo)
# plus a warm lamp-glow pool of light behind the gut.
BG_PAL = [(18, 8, 26), (26, 12, 36), (38, 18, 46), (52, 26, 56),
          (68, 36, 60), (86, 48, 62)]
BG_SCAN = (50, 24, 56)
BG_DOT = (10, 4, 16)
BG_STAR = (126, 100, 134)
OUTL = (8, 6, 18)
FLESH = (132, 40, 56)
FLESH_D = (96, 24, 40)
SKIN = (214, 158, 100)
STOM = (252, 190, 132)
STOM_D = (188, 112, 66)
STOM_HI = (255, 228, 184)
GUT = (246, 172, 166)
GUT_D = (182, 92, 108)
GUT_HI = (255, 220, 212)
COL = (228, 150, 176)
COL_D = (154, 80, 112)
COL_HI = (255, 208, 226)
CHUNK = (128, 92, 48)
CHUNK_D = (74, 50, 22)
GAS = (176, 240, 255)
GAS_HI = (240, 254, 255)
YELLOW = (255, 226, 96)
WHITE = (246, 246, 240)
RED = (226, 44, 38)
AIR = (120, 232, 255)
AIR_HI = (238, 252, 255)

# ------------------------------------------------------------------ timeline
B = [0.0, 5.2, 13.2, 20.4, 27.6, 35.4, 40.0]     # 6 beats
VO_AT = [0.15, 5.40, 13.40, 20.60, 27.80, 35.60]  # voice clip start per beat
# every growl: the gut squeezes hard, the body jolts, the counter ticks
GROWL = [0.8, 2.4, 4.0, 5.8, 7.4, 9.0, 10.6, 12.2, 13.8, 15.6, 17.4, 19.0,
         21.0, 22.6, 24.2, 26.0, 28.6, 31.4, 33.8]

# ------------------------------------------------------------------ text
TEXT = {
    "b1": ["வயிறு ஏன் சத்தம் போடுது?", "கும்முன்னு கேக்குதே!"],
    "b2": ["வயிறும் குடலும் சுருங்கி", "விரியும் — உணவை தள்ளும்"],
    "b3": ["உணவு, நீர், காற்று உள்ளே", "நகர்ந்தா சத்தம் வரும்!"],
    "b4": ["வயிறு காலியா இருந்தா", "அதே சத்தம் அதிகமா கேக்கும்!"],
    "b5": ["சாப்பிட்டா கொஞ்சம் அமைதி", "வயிறு பேசுவது இயல்பு தான்"],
    "tags": ["ஏன்?", "அசைவு", "சத்தம்", "எதிரொலி", "இயல்பு"],
    "count": "கும்மும்",
    "label_sto": "வயிறு",
    "label_gut": "குடல்",
    "pop": "கும்மும்!",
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
# a front-view torso cutaway: esophagus -> stomach (top right) -> small
# intestine coil (centre) -> colon framing it.  The gut tube itself pinches
# and swells as a peristaltic wave travels along it.
TORSO = [(92, 148), (178, 148), (192, 166), (202, 210), (204, 270),
         (200, 330), (194, 390), (188, 440), (178, 452), (82, 452),
         (72, 440), (66, 390), (60, 330), (56, 270), (58, 210), (68, 166)]
CX = 131

ESO = [(136, 146), (136, 176), (137, 200), (141, 208)]
ESO_R = 7.0

STO = [(146, 206), (160, 214), (170, 232), (172, 250), (165, 266),
       (152, 274), (138, 274)]
STO_ANCH = [(0.0, 12), (0.14, 17), (0.32, 21), (0.52, 21), (0.72, 18),
            (0.88, 14), (1.0, 10)]

SI = [(138, 274), (128, 290), (112, 304), (108, 322), (166, 322),
      (166, 344), (108, 344), (108, 366), (166, 366), (166, 388),
      (108, 388), (108, 410), (156, 410), (166, 420)]
SI_R = 7.0

COLON = [(88, 440), (88, 316), (94, 304), (104, 302), (176, 302),
         (186, 306), (186, 318), (186, 440)]
COL_R = 8.5

SAFE_L, SAFE_R, SAFE_T, SAFE_B = 11, 259, 14, 466   # camera-safe canvas box

BASE = None
L = None
TEXT_Y = 66


def dithered_bg():
    """Warm plum gradient with a lamp-glow pool of light behind the gut,
    Bayer 4x4 ordered dither via the MIT `dithering` package; falls back to
    the flat plum if the package is missing."""
    try:
        import dithering
        top = np.array([64, 32, 70], np.float32)
        bot = np.array([18, 8, 26], np.float32)
        g = np.linspace(0, 1, LH, dtype=np.float32)[:, None, None]
        arr = top * (1 - g) + bot * g
        yy, xx = np.mgrid[0:LH, 0:LW].astype(np.float32)
        d2 = ((xx - 135) / 96.0) ** 2 + ((yy - 322) / 150.0) ** 2
        glow = np.exp(-d2 * 1.6)[:, :, None]
        arr = arr + glow * np.array([46, 20, 6], np.float32)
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
    d["label_sto"] = text_layer([TEXT["label_sto"]], 11, YELLOW, stroke=1, max_w=120)
    d["label_gut"] = text_layer([TEXT["label_gut"]], 11, YELLOW, stroke=1, max_w=120)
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
                        radius=3, fill=(18, 8, 28, a),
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


# ------------------------------------------------------------------ paths
def build_path(pts, step=2.0):
    out = []
    s = 0.0
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        L_ = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(round(L_ / step)))
        for k in range(n):
            u = k / n
            out.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, s + L_ * u))
        s += L_
    out.append((pts[-1][0], pts[-1][1], s))
    return out, s


def radius_curve(total, anchors):
    def f(s):
        u = max(0.0, min(1.0, s / total))
        for i in range(len(anchors) - 1):
            a0, r0 = anchors[i]
            a1, r1 = anchors[i + 1]
            if u <= a1:
                k = (u - a0) / (a1 - a0) if a1 > a0 else 0.0
                return r0 + (r1 - r0) * max(0.0, min(1.0, k))
        return anchors[-1][1]
    return f


ESO_PATH, ESO_TOT = build_path(ESO, 2.0)
STO_PATH, STO_TOT = build_path(STO, 2.0)
SI_PATH, SI_TOT = build_path(SI, 2.0)
COL_PATH, COL_TOT = build_path(COLON, 2.0)
STO_R = radius_curve(STO_TOT, STO_ANCH)


def pinch(s, phase, period, width):
    dd = ((s - phase + period / 2.0) % period) - period / 2.0
    return math.exp(-(dd / width) ** 2)


def draw_tube(d, path, rfun, phase, period, width, amp, fill, hi, outl,
              sq=1.0):
    """draw a tube along path: outline, fill, then a highlight stripe.
    rfun(s) is the base radius; the travelling pinch squeezes it."""
    for (x, y, s) in path:
        r = rfun(s) * sq * (1.0 - amp * pinch(s, phase, period, width))
        if r < 1.2:
            r = 1.2
        d.ellipse((x - r - 2, y - r - 2, x + r + 2, y + r + 2), fill=outl)
    for (x, y, s) in path:
        r = rfun(s) * sq * (1.0 - amp * pinch(s, phase, period, width))
        if r < 1.2:
            r = 1.2
        d.ellipse((x - r, y - r, x + r, y + r), fill=fill)
    for (x, y, s) in path:
        r = rfun(s) * sq * (1.0 - amp * pinch(s, phase, period, width))
        if r < 3.0:
            continue
        hx = x - r * 0.30
        hy = y - r * 0.34
        hr = r * 0.42
        d.ellipse((hx - hr, hy - hr, hx + hr, hy + hr), fill=hi)


def growl_env(t):
    e = 0.0
    for g in GROWL:
        dt = t - g
        if -0.05 <= dt < 0.75:
            if dt < 0.10:
                v = smooth((dt + 0.05) / 0.15)
            else:
                v = max(0.0, 1 - (dt - 0.10) / 0.65)
            e = max(e, v)
    return e


def growl_count(t):
    return sum(1 for g in GROWL if g <= t)


def growl_strength(g):
    """after eating (beat 5) the growl is quieter"""
    return 1.0 if g < B[4] else 0.55


# ------------------------------------------------------------------ drawing
def draw_organs(anat, t, env, empty):
    d = ImageDraw.Draw(anat, "RGBA")
    breath = 0.5 + 0.5 * math.sin(2 * math.pi * t / 4.2)
    sq_all = 1.0 - 0.055 * env - 0.012 * breath

    # esophagus — food slips down into the stomach
    draw_tube(d, ESO_PATH, lambda s: ESO_R, 0.0, 1e9, 1.0, 0.0,
              GUT, GUT_HI, OUTL)
    if not empty:
        for k in range(2):
            u = ((t * 0.55 + k * 0.5) % 1.0)
            i = int(u * (len(ESO_PATH) - 1))
            x, y, _ = ESO_PATH[i]
            d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=CHUNK,
                      outline=CHUNK_D)

    # colon (frames the coil) — a slow pinch wave
    draw_tube(d, COL_PATH, lambda s: COL_R, (t * 38.0) % 130.0, 130.0, 16.0,
              0.34, COL, COL_HI, OUTL, sq=sq_all)

    # small intestine coil — the fast peristaltic pinch that really travels
    draw_tube(d, SI_PATH, lambda s: SI_R, (t * 64.0) % 98.0, 98.0, 10.0,
              0.52, GUT, GUT_HI, OUTL, sq=sq_all)

    # stomach — a J-shaped sac that squeezes on every growl
    draw_tube(d, STO_PATH, STO_R, (t * 46.0) % 76.0, 76.0, 13.0, 0.20,
              STOM, STOM_HI, OUTL, sq=sq_all - 0.14 * env)

    # food chunks travelling along the small intestine
    if not empty:
        n = 7
        for i in range(n):
            s = (t * 44.0 + i * SI_TOT / n) % SI_TOT
            idx = min(len(SI_PATH) - 1, int(s / 2.0))
            x, y, _ = SI_PATH[idx]
            d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=CHUNK,
                      outline=CHUNK_D)

    # gas bubbles rising inside the stomach (more of them when it is empty)
    nb = 9 if empty else 5
    for i in range(nb):
        u = ((t * 0.42 + i / nb) % 1.0)
        by = 280 - u * 66
        bx = 160 + 12 * math.sin(2 * math.pi * (u * 1.3 + i * 0.37))
        rr = 2 + (i % 2)
        d.ellipse((bx - rr, by - rr, bx + rr, by + rr),
                  outline=GAS + (255,), width=1, fill=GAS_HI + (60,))

    # sound arcs from the gut on every growl (bigger when the gut is empty)
    if env > 0.05:
        a = int(230 * min(1.0, env * 1.4))
        k = 1.35 if empty else 1.0
        for j in range(3):
            r = (54 + 15 * j) * k + 4 * env
            for (a0, a1) in ((150, 210), (-30, 30)):
                d.arc((CX - r, 356 - r, CX + r, 356 + r), a0, a1,
                      fill=AIR + (a,), width=2)


def hud(img, beat, tl, t, cnt, flash):
    d = ImageDraw.Draw(img, "RGBA")
    tag = L["tag"][min(beat, 4)]
    d.rounded_rectangle((8, 8, 8 + tag.width + 8, 8 + tag.height + 4), radius=4,
                        fill=(18, 8, 28, 235), outline=YELLOW + (255,), width=1)
    img.alpha_composite(tag, (12, 10))

    bx0, by0, bx1, by1 = counter_box()
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=4,
                        fill=(18, 8, 28, 235),
                        outline=(YELLOW if flash else (130, 120, 180)) + (255,),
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
    """the 'கும்மும்!' that pops on every growl, kept inside the safe area"""
    for g in GROWL:
        dt = t - g
        if 0.04 <= dt < 0.66:
            k = 1.25 if dt < 0.18 else 1.0
            lay = L["pop"]
            if k != 1.0:
                lay = lay.resize((int(lay.width * k), int(lay.height * k)),
                                 Image.NEAREST)
            a = 1.0 if dt < 0.40 else max(0.0, 1 - (dt - 0.40) / 0.26)
            if a < 0.99:
                lay = lay.copy()
                lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
            px = max(SAFE_L + 2, min(SAFE_R - lay.width - 2, 14))
            py = max(SAFE_T + 2, min(SAFE_B - lay.height - 2, 196))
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

    env = growl_env(t)
    empty = B[3] <= t < B[4]

    img = BASE.convert("RGBA")
    anat = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    d = ImageDraw.Draw(anat, "RGBA")

    # torso, breathing slightly
    sx = 1.0 + 0.012 * (0.5 + 0.5 * math.sin(2 * math.pi * t / 4.2)) + 0.02 * env
    tp = [(CX + (x - CX) * sx, y) for (x, y) in TORSO]
    d.polygon(tp, fill=FLESH)
    d.line(tp + [tp[0]], fill=SKIN, width=3)
    inner = [(CX + (x - CX) * 0.90 * sx, 300 + (y - 300) * 0.94) for (x, y) in TORSO]
    d.polygon(inner, fill=FLESH_D)

    draw_organs(anat, t, env, empty)

    # the whole body jolts on every growl
    jolt = int(round(3 * env)) if env > 0.35 else 0
    jolt_y = -int(round(2 * env)) if env > 0.5 else 0
    img.alpha_composite(anat, (jolt, jolt_y))

    # ---------------- scene-space labels (they follow the anatomy) --------
    if beat == 1:
        a = ease_out((tl - 0.30) / 0.40)
        if a > 0:
            lay = L["label_sto"]
            lx = SAFE_R - lay.width - 4
            label_box(img, lay, lx + int(10 * (1 - a)), 196, a)
            arrow_label(img, lx - 7, 204, 176, 226, a)
    elif beat == 2:
        a = ease_out((tl - 0.30) / 0.40)
        if a > 0:
            lay = L["label_gut"]
            label_box(img, lay, 12 - int(10 * (1 - a)), 356, a)
            arrow_label(img, 12 + lay.width + 7, 364, 100, 366, a)

    pop_text(img, t)

    # ---------------- camera on the scene only -----------------------------
    scene = camera(img.convert("RGB"), t).convert("RGBA")

    # ---------------- screen-space overlay: HUD, beat text, end card -------
    ov = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    cnt = growl_count(t)
    flash = any(0 <= t - g < 0.32 for g in GROWL)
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
        d2.rectangle((0, 0, LW, LH), fill=(14, 6, 22, 214))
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


def growl_sfx(n, sr):
    """a low stomach rumble on every growl: filtered noise + a wobbling
    low tone, plus a little bubble blip"""
    rng = np.random.default_rng(7)
    y = np.zeros(n, np.float32)
    dur = int(0.62 * sr)
    seg = np.arange(dur, dtype=np.float32) / sr
    env = np.sin(np.pi * np.clip(seg / 0.62, 0, 1)) ** 1.1
    noise = rng.standard_normal(dur).astype(np.float32)
    noise = np.convolve(noise, np.ones(70) / 70.0, mode="same")
    f = 62 + 26 * np.sin(2 * np.pi * 3.1 * seg + 0.4) + 10 * np.sin(2 * np.pi * 7.3 * seg)
    ph = 2 * np.pi * np.cumsum(f) / sr
    tone = 0.70 * np.sin(ph) + 0.30 * np.sin(2 * ph) + 0.14 * np.sin(3 * ph)
    swell = (noise * 2.4 + tone * 0.55) * env
    for g in GROWL:
        i0 = int(g * sr)
        if i0 + dur <= n:
            y[i0:i0 + dur] += swell.astype(np.float32) * growl_strength(g)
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
    track = track + growl_sfx(len(track), sr) * 0.75 * 32767.0 * 0.30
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
    "வயிறு ஏன் சத்தம் போடுது? அதுக்கு பின்னாடி ஒரு காரணம் இருக்கு!",
    "வயிறும் குடலும் சுருங்கி விரியும். அது உணவை முன்னால தள்ளும்.",
    "உள்ளே உணவு, நீர், காற்று இருக்கும். அவை நகர்ந்தா தான் சத்தம் வரும்!",
    "வயிறு காலியா இருந்தா, அதே சத்தம் அதிகமா எதிரொலிக்கும்!",
    "சாப்பிட்டதும் கொஞ்சம் அமைதியாகும். வயிறு பேசுவது இயல்பு தான்!",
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

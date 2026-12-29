#!/usr/bin/env python3
"""
render_body.py - a 40-second Tamil pixel-art body-explainer Short.

Drawn on a 270x480 low-res canvas with PIL and blown up 4x with NEAREST, so
the anatomy, the HUD and the Tamil type are all chunky pixel art.  Today's
topic: why do we sneeze?  Dust tickles the nose lining -> the brain fires a
signal -> a deep breath in, the diaphragm pushes up, the chest squeezes and
air blasts out of the nose and mouth - "அச்சூ!".

    python3 render_body.py still 0 1.5 8 15 22 30 37
    python3 render_body.py frames
    python3 render_body.py audio
    python3 render_body.py encode
"""
import json, math, os, random, subprocess, sys, wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 40.0
NF = int(FPS * DUR)
OUT = Path("out")
S = 4
LW, LH = W // S, H // S                       # 270 x 480 low-res canvas

TAM_B = "/usr/share/fonts/truetype/noto/NotoSansTamil-Bold.ttf"
LAT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# ------------------------------------------------------------------ palette
# 2026-12-29: a violet-navy night (yesterday's hiccup Short was indigo-navy)
BG = (18, 20, 58)
BG_LN = (28, 30, 80)
BG_DOT = (12, 14, 44)
OUTL = (8, 10, 24)
SKIN = (196, 140, 86)
FLESH = (132, 26, 42)
FLESH_D = (98, 16, 30)
LUNG = (238, 146, 158)
LUNG_D = (176, 84, 104)
LUNG_HI = (255, 190, 196)
TUBE = (232, 232, 220)
TUBE_D = (150, 152, 150)
NASAL = (236, 168, 178)
NASAL_D = (176, 96, 116)
NASAL_R = (255, 96, 86)
BRAIN = (226, 190, 200)
BRAIN_D = (150, 110, 130)
BRAIN_HOT = (255, 226, 96)
DIA = (206, 70, 78)
DIA_D = (136, 30, 46)
DIA_HI = (248, 128, 118)
STOM = (206, 132, 84)
STOM_D = (140, 78, 44)
AIR = (120, 232, 255)
AIR_HI = (238, 252, 255)
YELLOW = (255, 226, 96)
WHITE = (246, 246, 240)
RED = (226, 44, 38)
GREEN = (92, 214, 126)
CLOTH = (232, 236, 244)
CLOTH_D = (168, 176, 196)

# ------------------------------------------------------------------ timeline
B = [0.0, 5.2, 13.2, 20.4, 27.6, 35.4, 40.0]     # 6 beats
VO_AT = [0.15, 5.40, 13.40, 20.60, 27.80, 35.60]  # voice clip start per beat
SNEEZE = [0.7, 2.5, 4.1, 10.6, 12.2, 17.3, 19.1, 21.9, 24.0, 26.2, 30.4, 32.4]

# ------------------------------------------------------------------ text
TEXT = {
    "b1": ["தும்மல் ஏன் வருது?", "அச்சூ!"],
    "b2": ["மூக்குக்குள்ள தூசி பட்டா", "ஒரு சின்ன கூச்சம்"],
    "b3": ["மூளைக்கு சிக்னல் போகும்", "உடனே ஆர்டர் வரும்"],
    "b4": ["மூச்சை இழுத்து", "விசையா வெளியே பாயும்!"],
    "b5": ["தும்மலை அடக்காதீங்க", "மூக்கையும் வாயையும் மூடுங்க"],
    "tags": ["ஏன்?", "சவ்வு", "சிக்னல்", "பாயும்", "மூடுங்க"],
    "count": "தும்மல்",
    "label_nose": "மூக்கு",
    "label_brain": "மூளை",
    "label_lung": "நுரையீரல்",
    "label_dia": "உதரவிதானம்",
    "pop": "அச்சூ!",
    "check": "\u2713",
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
TORSO = [(114, 250), (158, 250), (166, 272), (198, 288), (208, 330), (204, 398),
         (196, 440), (190, 478), (86, 478), (80, 440), (72, 398), (68, 330),
         (74, 288), (106, 272)]
HEAD = [(100, 118), (132, 112), (160, 118), (176, 132), (182, 148), (178, 160),
        (188, 168), (212, 182), (206, 196), (190, 198), (196, 204), (184, 208),
        (192, 214), (186, 224), (178, 236), (166, 250), (140, 256), (108, 252),
        (88, 240), (80, 212), (82, 180), (88, 146)]
CX = 138
TR_X0, TR_X1 = 131, 145
TR_TOP, TR_BOT = 196, 304
LUNG_RECT_L = (76, 306, 130, 400)
LUNG_RECT_R = (146, 306, 200, 400)
DIA_BASE = 424
DIA_X0, DIA_X1 = 72, 204
DIA_CX = (DIA_X0 + DIA_X1) / 2

BASE = None
L = None


def dithered_bg():
    """Navy-violet gradient in three shades, Bayer 4x4 ordered dither.
    Dithering comes from the MIT-licensed `dithering` package
    (github.com/tensorhead/dithering, pip install dithering).  If it is not
    installed the plain flat background is used instead."""
    try:
        import dithering
        top = np.array([30, 30, 84], np.float32)
        bot = np.array([10, 12, 36], np.float32)
        g = np.linspace(0, 1, LH, dtype=np.float32)[:, None, None]
        arr = np.repeat((top * (1 - g) + bot * g).astype(np.uint8), LW, axis=1)
        out = dithering.dither(arr, "bayer4",
                               palette=[(10, 12, 36), (18, 20, 58), (30, 30, 84)])
        im = Image.fromarray(out, "RGB")
        d = ImageDraw.Draw(im)
        for y in range(0, LH, 3):
            d.line((0, y, LW, y), fill=(24, 26, 70))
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
        d.rectangle((sx, sy, sx + 1, sy + 1), fill=(60, 78, 150))
    return im


def build_layers():
    d = {}
    d["b1"] = text_layer(TEXT["b1"], 26, YELLOW, stroke=3, max_w=238)
    d["b2"] = text_layer(TEXT["b2"], 19, WHITE, stroke=2, max_w=238)
    d["b3"] = text_layer(TEXT["b3"], 19, WHITE, stroke=2, max_w=238)
    d["b4"] = text_layer(TEXT["b4"], 20, YELLOW, stroke=3, max_w=238)
    d["b5"] = text_layer(TEXT["b5"], 19, WHITE, stroke=2, max_w=238)
    d["tag"] = [text_layer([t], 11, YELLOW, stroke=1, max_w=200) for t in TEXT["tags"]]
    d["count"] = text_layer([TEXT["count"]], 11, WHITE, stroke=1, max_w=120)
    d["label_nose"] = text_layer([TEXT["label_nose"]], 11, YELLOW, stroke=1, max_w=120)
    d["label_brain"] = text_layer([TEXT["label_brain"]], 11, YELLOW, stroke=1, max_w=120)
    d["label_lung"] = text_layer([TEXT["label_lung"]], 11, YELLOW, stroke=1, max_w=120)
    d["label_dia"] = text_layer([TEXT["label_dia"]], 11, YELLOW, stroke=1, max_w=120)
    d["pop"] = text_layer([TEXT["pop"]], 22, YELLOW, stroke=3, max_w=150)
    d["end1"] = text_layer([TEXT["end1"]], 13, WHITE, stroke=2, font=LAT_B, max_w=230)
    d["end2"] = text_layer([TEXT["end2"]], 15, YELLOW, stroke=2, font=LAT_B, max_w=230)
    d["end3"] = text_layer([TEXT["end3"]], 12, WHITE, stroke=2, font=LAT_B, max_w=230)
    d["end4"] = text_layer([TEXT["end4"]], 15, YELLOW, stroke=2, font=LAT_B, max_w=230)
    d["end5"] = text_layer([TEXT["end5"]], 13, WHITE, stroke=2, max_w=230)
    return d


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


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
def sneeze_env(t):
    """(anticipation 0..1, blast 0..1) around every sneeze time"""
    a = b = 0.0
    for t0 in SNEEZE:
        dt = t - t0
        if -0.30 <= dt < 0.0:
            a = max(a, (dt + 0.30) / 0.30)
        elif 0.0 <= dt < 0.14:
            b = max(b, 1.0)
        elif 0.14 <= dt < 0.70:
            b = max(b, 1.0 - (dt - 0.14) / 0.56)
    return a, b


def sneeze_count(t):
    return sum(1 for t0 in SNEEZE if t0 <= t)


def tickle_level(t):
    lvl = 0.0
    for t0 in SNEEZE:
        dt = t - t0
        if -0.9 <= dt < 0.0:
            lvl = max(lvl, (dt + 0.9) / 0.9)
        elif 0.0 <= dt < 0.5:
            lvl = max(lvl, 1.0 - dt / 0.5)
    return lvl


def brain_heat(t):
    h = 0.0
    for t0 in SNEEZE:
        dt = t - t0
        if 0.0 <= dt < 0.55:
            h = max(h, 1.0 - dt / 0.55)
        elif -0.45 <= dt < 0.0:
            h = max(h, 0.45 + 0.45 * math.sin((dt + 0.45) * 18.0))
    if B[2] <= t < B[3]:
        h = max(h, 0.35 + 0.35 * math.sin(t * 9.0))
    return max(0.0, min(1.0, h))


def draw_lungs(anat, k, sx):
    """k: lung inflation (1.0 rest, >1 inhaled, <1 squeezed), sx chest scale"""
    d = ImageDraw.Draw(anat, "RGBA")
    for (x0, y0, x1, y1) in (LUNG_RECT_L, LUNG_RECT_R):
        cx = CX + ((x0 + x1) / 2 - CX) * sx
        w = (x1 - x0) * k * sx
        h = (y1 - y0) * k
        ax0, ax1 = cx - w / 2, cx + w / 2
        ay1 = y1
        ay0 = y1 - h
        d.rounded_rectangle((ax0, ay0, ax1, ay1), radius=int(w / 2),
                            fill=LUNG + (255,), outline=LUNG_D + (255,), width=2)
        d.rounded_rectangle((ax0 + 6, ay0 + 12, ax0 + 16, ay0 + h * 0.62), radius=5,
                            fill=LUNG_HI + (255,))
    # bronchi inside the lungs
    d.line((CX, TR_BOT, CX - 32, 322), fill=TUBE_D + (255,), width=5)
    d.line((CX, TR_BOT, CX + 32, 322), fill=TUBE_D + (255,), width=5)
    d.line((CX - 32, 322, CX - 40, 356), fill=TUBE_D + (255,), width=3)
    d.line((CX + 32, 322, CX + 40, 356), fill=TUBE_D + (255,), width=3)


def draw_diaphragm(anat, h, drop, hot=0.0):
    """dome muscle under the lungs: h = dome height, drop = how far it sank"""
    d = ImageDraw.Draw(anat, "RGBA")
    base = DIA_BASE + drop
    pts = []
    for x in range(DIA_X0, DIA_X1 + 1, 4):
        u = (x - DIA_CX) / ((DIA_X1 - DIA_X0) / 2)
        pts.append((x, base - h * (1 - u * u)))
    poly = pts + [(DIA_X1, base + 12), (DIA_X0, base + 12)]
    col = DIA if hot < 0.5 else (255, 150, 120)
    d.polygon(poly, fill=col + (255,))
    d.line(pts, fill=DIA_HI + (255,), width=3)
    d.line([(DIA_X0, base + 12), (DIA_X1, base + 12)], fill=DIA_D + (255,), width=3)


def draw_air(anat, t, beat):
    """inhale arrows down the trachea, then the blast up the trachea and out"""
    d = ImageDraw.Draw(anat, "RGBA")
    for t0 in SNEEZE:
        dt = t - t0
        if -0.30 <= dt < 0.0:                       # breathing in, air goes down
            p = (dt + 0.30) / 0.30
            for k in range(3):
                y = TR_TOP + 8 + ((p * 300 + k * 30) % 96)
                if y > TR_BOT - 6:
                    continue
                d.polygon([(CX - 5, y - 6), (CX + 5, y - 6), (CX, y + 3)],
                          fill=AIR + (255,))
                d.rectangle((CX - 1, y - 15, CX + 1, y - 5), fill=AIR_HI + (255,))
        elif 0.0 <= dt < 0.42:                      # the blast, air goes up
            p = dt / 0.42
            for k in range(4):
                y = TR_BOT - 4 - ((p * 320 + k * 26) % 104)
                if y < TR_TOP + 4:
                    continue
                d.polygon([(CX - 5, y + 6), (CX + 5, y + 6), (CX, y - 3)],
                          fill=AIR + (255,))
                d.rectangle((CX - 1, y + 5, CX + 1, y + 15), fill=AIR_HI + (255,))
            # jets out of the nose
            a = int(255 * (1 - p))
            for j in range(3):
                xx = 206 + ((p * 90 + j * 16) % 56)
                yy = 180 + j * 8
                if xx < LW - 6:
                    d.polygon([(xx, yy - 4), (xx, yy + 4), (xx + 6, yy)],
                              fill=AIR + (a,))
                    d.rectangle((xx - 8, yy - 1, xx, yy + 1), fill=AIR_HI + (a,))
            # and out of the mouth
            for j in range(2):
                xx = 198 + ((p * 70 + j * 18) % 48)
                yy = 210 + j * 4 + int(p * 10)
                if xx < LW - 6:
                    d.polygon([(xx, yy - 3), (xx, yy + 3), (xx + 5, yy)],
                              fill=AIR + (a,))
            # droplets flying out
            for j in range(8):
                ang = 0.22 * (j - 3.5)
                spd = 70 + (j % 3) * 18
                xx = 208 + int(p * spd * math.cos(ang))
                yy = 188 + int(p * spd * math.sin(ang) * 0.7 + p * p * 26)
                if xx < LW - 3 and yy < LH - 3:
                    d.rectangle((xx, yy, xx + 1, yy + 1), fill=AIR_HI + (a,))


def draw_head(t, hx, hy, hot, tickle, eye_closed):
    """the head cutaway on its own layer so it can tilt and jolt"""
    lay = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    d.polygon(HEAD, fill=FLESH)
    d.line(HEAD + [HEAD[0]], fill=SKIN, width=3)

    # brain
    col = mix(BRAIN, BRAIN_HOT, hot)
    d.ellipse((94, 124, 154, 164), fill=col + (255,), outline=BRAIN_D + (255,), width=2)
    d.arc((104, 132, 128, 156), 200, 340, fill=BRAIN_D + (255,), width=2)
    d.arc((122, 130, 146, 158), 20, 160, fill=BRAIN_D + (255,), width=2)

    # eye
    ex0, ey0, ex1, ey1 = 158, 144, 178, 164
    if eye_closed:
        d.line((ex0 + 2, (ey0 + ey1) // 2, ex1 - 2, (ey0 + ey1) // 2),
               fill=WHITE + (255,), width=3)
    else:
        d.ellipse((ex0, ey0, ex1, ey1), fill=WHITE + (255,), outline=OUTL + (255,), width=1)
        d.ellipse((ex0 + 7, ey0 + 7, ex0 + 13, ey0 + 13), fill=OUTL + (255,))

    # nasal passage: nostril back to the throat
    lin = mix(NASAL_D, NASAL_R, tickle)
    d.line((196, 189, 134, 184), fill=NASAL + (255,), width=15)
    d.ellipse((186, 180, 206, 198), fill=NASAL + (255,))
    d.ellipse((126, 176, 146, 196), fill=NASAL + (255,))
    # the wavy lining, redder as it tickles
    for sgn, yy in ((1, 180), (-1, 193)):
        pts = []
        for x in range(190, 134, -4):
            pts.append((x, yy + sgn * int(2 * math.sin(x * 0.55 + t * 12.0))))
        d.line(pts, fill=lin + (255,), width=2)
    # tiny hairs on the lining
    for x in range(184, 138, -11):
        d.line((x, 181, x, 186), fill=NASAL_D + (255,), width=1)
        d.line((x, 196, x, 192), fill=NASAL_D + (255,), width=1)

    # the tickle spark
    if tickle > 0.30:
        a = int(255 * min(1.0, (tickle - 0.30) / 0.4))
        bx = 160 + int(6 * math.sin(t * 20.0))
        d.line([(bx, 180), (bx + 4, 186), (bx - 3, 186), (bx + 2, 193)],
               fill=YELLOW + (a,), width=2)

    # the signal dots running from the nose up into the brain (beat 3)
    if B[2] <= t < B[3]:
        for j in range(3):
            p = ((t * 2.2 + j / 3.0) % 1.0)
            xx = 150 + (122 - 150) * p
            yy = 176 + (158 - 176) * p
            d.rectangle((int(xx) - 2, int(yy) - 2, int(xx) + 2, int(yy) + 2),
                        fill=AIR + (255,))
            d.rectangle((int(xx) - 1, int(yy) - 1, int(xx) + 1, int(yy) + 1),
                        fill=AIR_HI + (255,))

    out = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    out.alpha_composite(lay, (hx, hy))
    return out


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

    # sneeze counter, top right
    bx0, by0, bx1, by1 = 190, 8, 264, 58
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=4,
                        fill=(10, 14, 36, 235),
                        outline=(YELLOW if flash else (120, 140, 200)) + (255,), width=1)
    img.alpha_composite(L["count"], (bx0 + (bx1 - bx0 - L["count"].width) // 2, by0 + 3))
    f = F(LAT_B, 26 if flash else 22)
    s = str(cnt)
    tw = text_w(s, f)
    d.text((bx0 + (bx1 - bx0 - tw) // 2 - f.getbbox(s)[0], by0 + 24), s, font=f,
           fill=(YELLOW if flash else WHITE) + (255,))


def pop_text(img, t):
    """the 'அச்சூ!' that flashes on the blast"""
    for t0 in SNEEZE:
        dt = t - t0
        if 0.04 <= dt < 0.60:
            k = 1.25 if dt < 0.16 else 1.0
            lay = L["pop"]
            if k != 1.0:
                lay = lay.resize((int(lay.width * k), int(lay.height * k)), Image.NEAREST)
            a = 1.0 if dt < 0.40 else max(0.0, 1 - (dt - 0.40) / 0.20)
            if a < 0.99:
                lay = lay.copy()
                lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
            img.alpha_composite(lay, (int(68 - lay.width / 2), int(248 - lay.height / 2)))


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

    antic, blast = sneeze_env(t)
    breath = 0.5 + 0.5 * math.sin(2 * math.pi * t / 4.0)
    sx = 1.0 + 0.030 * breath + 0.055 * antic - 0.110 * blast
    kk = 1.0 + 0.035 * breath + 0.120 * antic - 0.300 * blast
    tick = tickle_level(t)
    hot = brain_heat(t)
    eye_closed = blast > 0.45 or antic > 0.85

    img = BASE.convert("RGBA")
    anat = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    d = ImageDraw.Draw(anat, "RGBA")

    # torso, squeezed by the chest muscles on the blast
    tp = [(CX + (x - CX) * sx, y) for (x, y) in TORSO]
    d.polygon(tp, fill=FLESH)
    d.line(tp + [tp[0]], fill=SKIN, width=3)
    d.line([(CX + 62 * sx, 300), (CX + 60 * sx, 400)], fill=FLESH_D, width=4)
    d.line([(CX - 62 * sx, 300), (CX - 60 * sx, 400)], fill=FLESH_D, width=4)

    # stomach under the diaphragm
    d.ellipse((100, 438, 176, 470), fill=STOM, outline=STOM_D, width=2)
    d.arc((108, 444, 168, 464), 200, 340, fill=(236, 176, 120), width=2)

    # trachea tube from the throat down to the bronchi
    d.rectangle((TR_X0, TR_TOP, TR_X1, TR_BOT), fill=TUBE, outline=TUBE_D, width=2)
    for ry in range(TR_TOP + 8, TR_BOT, 12):
        d.line((TR_X0 + 1, ry, TR_X1 - 1, ry), fill=TUBE_D, width=1)

    draw_lungs(anat, kk, sx)
    draw_diaphragm(anat, 26 - 7 * breath + 10 * blast, -14 * blast, hot=blast)
    draw_air(anat, t, beat)

    # the head: tilts back on the inhale, jolts forward on the blast
    hx = int(round(2 * blast - 1 * antic))
    hy = int(round(-3 * antic + 1 * blast))
    head = draw_head(t, hx, hy, hot, tick, eye_closed)
    anat.alpha_composite(head)

    # beat-5 kerchief over the nose and mouth
    if beat == 4:
        a = ease_out((tl - 0.35) / 0.40)
        if a > 0:
            dd = ImageDraw.Draw(anat, "RGBA")
            dd.rounded_rectangle((180, 168, 240, 230), radius=8,
                                 fill=CLOTH + (int(255 * a),),
                                 outline=CLOTH_D + (int(255 * a),), width=2)
            dd.line((186, 192, 234, 192), fill=CLOTH_D + (int(180 * a),), width=2)
            dd.line((186, 212, 234, 212), fill=CLOTH_D + (int(180 * a),), width=2)
            for sx0 in range(184, 240, 14):
                dd.arc((sx0, 224, sx0 + 12, 236), 0, 180,
                       fill=CLOTH_D + (int(200 * a),), width=2)
            dd.ellipse((236, 232, 260, 256), fill=(10, 14, 36, int(235 * a)),
                       outline=GREEN + (int(255 * a),), width=2)
            dd.line([(241, 245), (246, 251), (256, 238)],
                    fill=GREEN + (int(255 * a),), width=4)

    # the whole body jolts on the blast
    jolt_x = 3 if blast > 0.5 else 0
    img.alpha_composite(anat, (jolt_x, 0))

    # ---------------- scene-space labels (they follow the anatomy) --------
    if beat == 1:
        a = ease_out((tl - 0.30) / 0.40)
        if a > 0:
            lay = L["label_nose"]
            label_box(img, lay, 14 - int(10 * (1 - a)), 196, a)
            arrow_label(img, 14 + lay.width + 4, 202, 128, 190, a)
        a = ease_out((tl - 2.40) / 0.40)
        if a > 0:
            lay = L["label_lung"]
            label_box(img, lay, 14 - int(10 * (1 - a)), 330, a)
            arrow_label(img, 14 + lay.width + 4, 336, 96, 340, a)
    elif beat == 2:
        a = ease_out((tl - 0.30) / 0.40)
        if a > 0:
            lay = L["label_brain"]
            label_box(img, lay, 14 - int(10 * (1 - a)), 126, a)
            arrow_label(img, 14 + lay.width + 4, 132, 100, 142, a)
    elif beat == 3:
        a = ease_out((tl - 0.40) / 0.40)
        if a > 0:
            lay = L["label_dia"]
            label_box(img, lay, 14 - int(10 * (1 - a)), 452, a)
            arrow_label(img, 14 + lay.width + 4, 456, 118, 412, a)

    pop_text(img, t)

    # ---------------- camera on the scene only -----------------------------
    scene = camera(img.convert("RGB"), t).convert("RGBA")

    # ---------------- screen-space overlay: HUD, beat text, end card -------
    ov = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    cnt = sneeze_count(t)
    flash = any(0 <= t - t0 < 0.35 for t0 in SNEEZE)
    hud(ov, beat, tl, t, cnt, flash)

    if beat == 0:
        put(ov, L["b1"], 56)                        # hook on screen at frame 0
    elif beat == 1:
        beat_text(ov, L["b2"], 56, tl)
    elif beat == 2:
        beat_text(ov, L["b3"], 56, tl)
    elif beat == 3:
        beat_text(ov, L["b4"], 56, tl)
    elif beat == 4:
        beat_text(ov, L["b5"], 56, tl)
    else:
        d = ImageDraw.Draw(ov, "RGBA")
        d.rectangle((0, 0, LW, LH), fill=(8, 10, 26, 210))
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


def sneeze_sfx(n, sr):
    """a short airy 'choo' burst on every sneeze, so the blast is heard too"""
    rng = np.random.default_rng(7)
    y = np.zeros(n, np.float32)
    dur = int(0.45 * sr)
    seg = np.arange(dur, dtype=np.float32) / sr
    noise = rng.standard_normal(dur).astype(np.float32)
    noise = np.convolve(noise, np.ones(10) / 10.0, mode="same")
    env = (1 - np.exp(-seg / 0.015)) * np.exp(-seg / 0.11)
    f = 900 * np.exp(-seg / 0.12) + 180
    ph = 2 * np.pi * np.cumsum(f) / sr
    tone = 0.5 * np.sin(ph) * np.exp(-seg / 0.13)
    burst = noise * env * 1.1 + tone * 0.45
    for t0 in SNEEZE:
        i0 = int(t0 * sr)
        if i0 + dur <= n:
            y[i0:i0 + dur] += burst.astype(np.float32)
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
    track = track + sneeze_sfx(len(track), sr) * 0.75 * 32767.0 * 0.30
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
    "தும்மல் ஏன் வருது? அச்சூ! அதுக்கு பின்னாடி ஒரு காரணம் இருக்கு!",
    "மூக்குக்குள்ளே ஒரு மெல்லிய சவ்வு இருக்கு. அதுல தூசி இல்லைனா குளிர் காத்து பட்டா, ஒரு சின்ன கூச்சம் வரும்.",
    "அந்த கூச்சம் மூளைக்கு சிக்னல் போகும். உடனே மூளை, உடம்புக்கு ஒரு ஆர்டர் கொடுக்கும்.",
    "மூச்சை ஆழமா இழுத்து, உதரவிதானம் மேலே தள்ளும். காத்து மூக்கு வழியா விசையா வெளியே பாயும்!",
    "தும்மலை அடக்காதீங்க. மூக்கையும் வாயையும் மூடிக்கோங்க. அப்போ கிருமிகள் பரவாது.",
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

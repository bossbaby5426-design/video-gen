#!/usr/bin/env python3
"""
render_body.py - a 40-second Tamil pixel-art body-explainer Short.

Drawn on a 270x480 low-res canvas with PIL and blown up 4x with NEAREST, so
the anatomy, the HUD and the Tamil type are all chunky pixel art.  Today's
topic (2027-01-02): why does the hair stand up in the cold (goosebumps)?

    cold skin -> signal up to the brain -> the brain tells the TINY MUSCLE
    at each hair follicle to pull -> the follicle swings and the hair stands
    up -> in furry animals the raised fur traps a layer of air and keeps
    them warm; in humans it is a leftover reflex.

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
# 2027-01-02: an EMERALD-DUSK palette (never used in the five earlier body
# Shorts: 28/12 indigo, 29/12 violet-navy, 30/12 teal-navy, 31/12 plum night,
# 01/01 frost-blue) with a cold light cone from the top-left and a warm
# amber glow between the standing hairs when the fur traps air.
BG_PAL = [(5, 16, 14), (9, 26, 22), (14, 38, 30), (21, 52, 42), (30, 68, 54),
          (42, 86, 68), (58, 106, 84)]
BG_SCAN = (10, 24, 20)
BG_DOT = (3, 10, 9)
BG_STAR = (168, 226, 200)
OUTL = (10, 10, 22)
EPI = (246, 216, 178)          # epidermis (top skin layer)
SKIN_D = (206, 166, 128)       # boundary line
DERM = (198, 152, 114)         # dermis (below)
DERM_D = (168, 122, 88)        # dermis texture
FOLL = (152, 108, 78)          # hair follicle sheath
HAIR = (58, 44, 50)
HAIR_HI = (152, 124, 112)
MUSC = (214, 62, 70)           # the tiny arrector pili muscle
MUSC_D = (126, 28, 42)
MUSC_HI = (255, 152, 128)
BRAIN = (240, 156, 176)
BRAIN_D = (188, 96, 126)
NERVE = (255, 226, 96)
COLD = (156, 222, 248)
COLD_HI = (228, 246, 255)
WARM = (255, 168, 76)
WARM_HI = (255, 224, 152)
YELLOW = (255, 226, 96)
WHITE = (246, 246, 240)
RED = (226, 44, 38)

# ------------------------------------------------------------------ timeline
B = [0.0, 5.2, 13.2, 20.4, 27.6, 35.4, 40.0]      # 6 beats
VO_AT = [0.15, 5.40, 13.40, 20.60, 27.80, 35.60]   # voice clip start per beat
# every goosebump burst: the tiny muscles pull, the hairs snap up, the body
# jolts and the counter ticks
BURSTS = [0.9, 3.4, 6.2, 8.6, 11.0, 14.4, 17.0, 19.8,
          22.6, 25.4, 28.8, 32.0]

# ------------------------------------------------------------------ text
TEXT = {
    "b1": ["குளிரில் ரோமம்", "ஏன் நிக்குது?"],
    "b2": ["சருமம் குளிரை உணரும்", "மூளைக்கு சிக்னல் போகும்"],
    "b3": ["சின்ன தசை சுருங்கும்", "ரோமம் நிமிர்ந்து நிக்கும்!"],
    "b4": ["மிருகங்களுக்கு இது கம்பளி", "காற்றை தேக்கி சூடு தரும்"],
    "b5": ["மனிதனுக்கு இது பழைய எச்சம்", "குளிர் அடிச்சா நிக்கும்!"],
    "tags": ["ஏன்?", "சிக்னல்", "தசை", "கம்பளி", "எச்சம்"],
    "count": "நிக்கு",
    "label_brain": "மூளை",
    "label_musc": "தசை",
    "pop": "நிக்கு!",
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
# a SKIN CROSS-SECTION: the skin surface runs across the frame at y ~ 292;
# above it is cold air, below it the dermis.  Four hairs come out of four
# pores, each with its follicle going down to a bulb, and a small red
# ARRECTOR PILI MUSCLE from the follicle to the top of the dermis.  The
# muscle pulls -> the follicle swings -> the hair stands up.
SKIN_Y = 292
PORES = [60, 114, 168, 222]
HAIR_L = 56
FOLL_DX = 30
FOLL_DY = 104
HAIR_REST = 26.0
HAIR_UP = 86.0

SAFE_L, SAFE_R, SAFE_T, SAFE_B = 11, 259, 14, 466

BASE = None
L = None
TEXT_Y = 70
BRAIN_Y = 168
POP_X, POP_Y = 170, 196
LAB_MUSC_X, LAB_MUSC_Y = 12, 428


def surf_y(x, st):
    """the skin surface line at x; a small dome rises over each pore"""
    y = SKIN_Y + 2.6 * math.sin(x / 27.0)
    for k, px in enumerate(PORES):
        d = x - px
        if abs(d) < 15.0:
            w = 1.0 - (d / 15.0) ** 2
            y -= 5.5 * st[k] * w
    return y


def hair_geo(k, s, st):
    """pore, bulb, hair tip, muscle anchor and muscle end for hair k"""
    ox = PORES[k]
    oy = surf_y(ox, st)
    bx = ox + FOLL_DX * (1 - 0.86 * s)         # bulb swings under the pore
    by = oy + FOLL_DY + 8 * s
    th = math.radians(HAIR_REST + (HAIR_UP - HAIR_REST) * s)   # lying -> upright
    tx = ox - HAIR_L * math.cos(th)
    ty = oy - HAIR_L * math.sin(th)
    ax, ay = ox - 30, oy + 15                  # anchor in the top dermis
    fx = ox + (bx - ox) * 0.45                 # muscle end on the follicle
    fy = oy + (by - oy) * 0.45
    return ox, oy, bx, by, tx, ty, ax, ay, fx, fy


def dithered_bg():
    """emerald-dusk gradient, a cold light cone from the top-left, Bayer 4x4
    ordered dither via the MIT `dithering` package; flat fallback."""
    try:
        import dithering
        top = np.array([50, 112, 88], np.float32)
        bot = np.array([5, 16, 14], np.float32)
        g = np.linspace(0, 1, LH, dtype=np.float32)[:, None, None]
        arr = top * (1 - g) + bot * g
        yy, xx = np.mgrid[0:LH, 0:LW].astype(np.float32)
        d2 = ((xx - 18) / 150.0) ** 2 + ((yy - 84) / 200.0) ** 2
        cone = np.exp(-d2 * 1.5)[:, :, None]
        arr = arr + cone * np.array([26, 44, 42], np.float32)
        arr = np.clip(arr, 0, 255).astype(np.uint8)
        out = dithering.dither(arr, "bayer4", palette=BG_PAL)
        im = Image.fromarray(out, "RGB")
        d = ImageDraw.Draw(im)
        for y in range(0, LH, 3):
            d.line((0, y, LW, y), fill=BG_SCAN)
        return im
    except Exception:
        im = Image.new("RGB", (LW, LH), BG_PAL[2])
        d = ImageDraw.Draw(im)
        for y in range(0, LH, 3):
            d.line((0, y, LW, y), fill=BG_SCAN)
        return im


def build_base():
    im = dithered_bg()
    d = ImageDraw.Draw(im)
    rnd = random.Random(11)
    # a few bright specks only (no dirt)
    for _ in range(16):
        x = rnd.randrange(2, LW - 3)
        y = rnd.randrange(2, SKIN_Y - 40)
        d.rectangle((x, y, x + 1, y + 1), fill=BG_STAR)
    return im


TEX = None


def build_fat():
    rnd = random.Random(41)
    t = []
    for _ in range(16):
        x = rnd.randrange(10, LW - 10)
        y = rnd.randrange(456, LH - 4)
        t.append((x, y, rnd.choice((5, 6, 7))))
    return t


FAT = None


def build_tex():
    rnd = random.Random(23)
    t = []
    for _ in range(120):
        x = rnd.randrange(2, LW - 12)
        y = rnd.randrange(SKIN_Y + 26, LH - 4)
        t.append((x, y, rnd.choice((3, 4, 5))))
    return t


def build_layers():
    global TEXT_Y, BRAIN_Y
    d = {}
    d["b1"] = text_layer(TEXT["b1"], 28, YELLOW, stroke=3, max_w=238)
    d["b2"] = text_layer(TEXT["b2"], 20, WHITE, stroke=2, max_w=238)
    d["b3"] = text_layer(TEXT["b3"], 20, WHITE, stroke=2, max_w=238)
    d["b4"] = text_layer(TEXT["b4"], 20, YELLOW, stroke=3, max_w=238)
    d["b5"] = text_layer(TEXT["b5"], 20, WHITE, stroke=2, max_w=238)
    d["tag"] = [text_layer([t], 11, YELLOW, stroke=1, max_w=200) for t in TEXT["tags"]]
    d["count"] = text_layer([TEXT["count"]], 11, WHITE, stroke=1, max_w=120)
    d["label_brain"] = text_layer([TEXT["label_brain"]], 12, YELLOW, stroke=1, max_w=120)
    d["label_musc"] = text_layer([TEXT["label_musc"]], 12, YELLOW, stroke=1, max_w=120)
    d["pop"] = text_layer([TEXT["pop"]], 20, YELLOW, stroke=3, max_w=150)
    d["end1"] = text_layer([TEXT["end1"]], 13, WHITE, stroke=2, font=LAT_B, max_w=230)
    d["end2"] = text_layer([TEXT["end2"]], 15, YELLOW, stroke=2, font=LAT_B, max_w=230)
    d["end3"] = text_layer([TEXT["end3"]], 12, WHITE, stroke=2, font=LAT_B, max_w=230)
    d["end4"] = text_layer([TEXT["end4"]], 15, YELLOW, stroke=2, font=LAT_B, max_w=230)
    d["end5"] = text_layer([TEXT["end5"]], 13, WHITE, stroke=2, max_w=230)
    # the beat text sits below the HUD counter box (never under it)
    TEXT_Y = max(60, counter_box(d["count"])[3] + 9)
    bottom = TEXT_Y + max(d["b%d" % k].height for k in (1, 2, 3, 4, 5))
    BRAIN_Y = bottom + 34          # brain centre, clear of the text block
    return d


def counter_box(lab=None):
    """the top-right counter box is measured from its own content, so there
    is no dead space and the number never spills out of the box"""
    if lab is None:
        lab = L["count"]
    numw = text_w("12", F(LAT_B, 21))
    bw = max(lab.width, numw) + 16
    bx1, by0 = 262, 8
    bx0 = bx1 - bw
    by1 = by0 + 5 + lab.height + 1 + 26 + 5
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
    """small pixel arrow from a label box to a body part"""
    d = ImageDraw.Draw(img, "RGBA")
    a = int(255 * alpha)
    d.line((x0, y0, x1, y1), fill=YELLOW + (a,), width=2)
    ang = math.atan2(y1 - y0, x1 - x0)
    for s in (-0.6, 0.6):
        d.line((x1, y1, x1 - 9 * math.cos(ang + s), y1 - 9 * math.sin(ang + s)),
               fill=YELLOW + (a,), width=2)


# ------------------------------------------------------------------ envelopes
def stand_env(t):
    """how far the hairs are standing: a fast snap on each burst, a hold, a
    slow fall back; between bursts a small breathing wobble keeps it alive"""
    e = 0.0
    for g in BURSTS:
        dt = t - g
        if -0.06 <= dt < 0.88:
            if dt < 0.10:
                v = smooth((dt + 0.06) / 0.16)
            elif dt < 0.46:
                v = 1.0
            else:
                v = max(0.0, 1 - (dt - 0.46) / 0.42)
            e = max(e, v)
    return e


def burst_count(t):
    return sum(1 for g in BURSTS if g <= t)


def jolt(t):
    j = 0.0
    for g in BURSTS:
        dt = t - g
        if -0.02 <= dt < 0.65:
            j = max(j, math.exp(-max(dt, 0.0) * 7.0))
    return j


# ------------------------------------------------------------------ drawing
def band(d, p0, p1, r, fill):
    """a rounded pixel band from p0 to p1 with radius r"""
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln, dx / ln
    d.polygon([(x0 + nx * r, y0 + ny * r), (x1 + nx * r, y1 + ny * r),
               (x1 - nx * r, y1 - ny * r), (x0 - nx * r, y0 - ny * r)], fill=fill)
    d.ellipse((x0 - r, y0 - r, x0 + r, y0 + r), fill=fill)
    d.ellipse((x1 - r, y1 - r, x1 + r, y1 + r), fill=fill)


def taper(d, p0, p1, w0, w1, fill):
    """a tapering quad from p0 (width w0) to p1 (width w1)"""
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln, dx / ln
    d.polygon([(x0 + nx * w0 / 2, y0 + ny * w0 / 2),
               (x1 + nx * w1 / 2, y1 + ny * w1 / 2),
               (x1 - nx * w1 / 2, y1 - ny * w1 / 2),
               (x0 - nx * w0 / 2, y0 - ny * w0 / 2)], fill=fill)


def draw_brain(d, t, env):
    """the brain above the skin: a lumpy blob with folds that flashes on
    each burst (never a flat pink circle)"""
    cx, cy = 135, BRAIN_Y
    k = min(1.0, env * 1.2) * 0.42
    fill = mix(BRAIN, (255, 228, 214), k)
    lumps = [(-16, -5, 10), (-6, -11, 11), (6, -11, 11), (16, -5, 10),
             (-17, 5, 10), (-7, 9, 11), (7, 9, 11), (17, 5, 10)]
    for (dx, dy, r) in lumps:
        d.ellipse((cx + dx - r - 2, cy + dy - r - 2,
                   cx + dx + r + 2, cy + dy + r + 2), fill=OUTL)
    for (dx, dy, r) in lumps:
        d.ellipse((cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r), fill=fill)
    # the two halves, the folds, and the brain stem
    d.line((cx, cy - 16, cx, cy + 14), fill=BRAIN_D, width=1)
    d.arc((cx - 14, cy - 8, cx - 3, cy + 3), 200, 340, fill=BRAIN_D, width=1)
    d.arc((cx + 3, cy - 8, cx + 14, cy + 3), 200, 340, fill=BRAIN_D, width=1)
    d.arc((cx - 9, cy + 2, cx + 6, cy + 12), 20, 150, fill=BRAIN_D, width=1)
    d.rectangle((cx - 3, cy + 15, cx + 3, cy + 21), fill=OUTL)
    d.rectangle((cx - 1, cy + 15, cx + 1, cy + 20), fill=BRAIN_D)
    d.ellipse((cx - 13, cy - 12, cx - 5, cy - 6),
              fill=mix(fill, (255, 255, 255), 0.55))


def draw_skin(d, st, jx, jy):
    xs = list(range(-8, LW + 12, 2))
    top = [(x + jx, surf_y(x, st) + jy) for x in xs]
    d.polygon(top + [(LW + 12 + jx, LH + 12), (-8 + jx, LH + 12)], fill=DERM)
    # dermis fibre dashes
    for (x, y, w) in TEX:
        d.line((x + jx, y + jy, x + w + jx, y + jy), fill=DERM_D, width=1)
    # epidermis band
    bandp = top + [(x, y + 13) for (x, y) in reversed(top)]
    d.polygon(bandp, fill=EPI)
    d.line([(x, y + 13) for (x, y) in top], fill=SKIN_D, width=1)
    # the deeper fat layer at the bottom, so the foot of the frame is not flat
    fat = [(x + jx, 448 + 4 * math.sin(x / 26.0) + jy) for x in xs]
    d.polygon(fat + [(LW + 12 + jx, LH + 12), (-8 + jx, LH + 12)],
              fill=(176, 130, 96))
    d.line(fat, fill=SKIN_D, width=2)
    for (fx0, fy0, fr) in FAT:
        d.ellipse((fx0 - fr + jx, fy0 - fr + jy, fx0 + fr + jx, fy0 + fr + jy),
                  fill=(202, 158, 118), outline=(150, 108, 78))
    d.line(top, fill=OUTL, width=3)


def draw_nerve(d, t, beat, st, jx, jy):
    """signal line: skin -> brain (beat 1) then brain -> the tiny muscles"""
    a = 0.35 if beat == 0 else (1.0 if beat in (1, 2) else 0.5)
    ai = int(255 * a)
    y0 = BRAIN_Y + 21
    d.line((135, y0, 135, SKIN_Y + 22), fill=NERVE + (ai,), width=1)
    for px in PORES:
        d.line((135, SKIN_Y + 22, px, SKIN_Y + 22), fill=NERVE + (ai,), width=1)
        d.line((px, SKIN_Y + 22, px, SKIN_Y + 28), fill=NERVE + (ai,), width=1)
    up = (beat == 1)
    span = SKIN_Y + 22 - y0
    for k in range(3):
        u = (t * 0.95 + k / 3.0) % 1.0
        y = (SKIN_Y + 22 - span * u) if up else (y0 + span * u)
        d.rectangle((133, y - 2, 137, y + 2), fill=YELLOW + (ai,))
    if beat >= 2:
        for k in range(2):
            u = (t * 1.1 + k * 0.5) % 1.0
            for px in PORES:
                x = 135 + (px - 135) * u
                d.rectangle((x - 1, SKIN_Y + 19, x + 1, SKIN_Y + 21),
                            fill=COLD_HI + (ai,))


def draw_follicle(d, k, s, st, jx, jy):
    ox, oy, bx, by, tx, ty, ax, ay, fx, fy = hair_geo(k, s, st)
    ox += jx; oy += jy; bx += jx; by += jy
    ax += jx; ay += jy; fx += jx; fy += jy
    # the follicle sheath, from the pore down to the bulb
    taper(d, (ox, oy), (bx, by), 11, 15, OUTL)
    taper(d, (ox, oy), (bx, by), 7, 11, FOLL)
    d.ellipse((bx - 9, by - 9, bx + 9, by + 9), fill=OUTL)
    d.ellipse((bx - 6, by - 6, bx + 6, by + 6), fill=FOLL)
    d.ellipse((bx - 3, by - 3, bx + 3, by + 3), fill=DERM_D)
    # the tiny muscle: it shortens and bulges as it pulls
    r = 3.2 + 2.8 * s
    band(d, (ax, ay), (fx, fy), r + 1.6, OUTL)
    band(d, (ax, ay), (fx, fy), r, mix(MUSC, MUSC_HI, 0.30 * s))
    if r > 4.5:
        band(d, (ax - 1, ay - 1), ((ax + fx) / 2, (ay + fy) / 2), r * 0.34,
             MUSC_D)


def draw_hair(d, k, s, st, jx, jy):
    ox, oy, bx, by, tx, ty, ax, ay, fx, fy = hair_geo(k, s, st)
    ox += jx; oy += jy; tx += jx; ty += jy
    taper(d, (ox, oy - 2), (tx, ty), 9, 4, OUTL)
    taper(d, (ox, oy - 2), (tx, ty), 6, 2, HAIR)
    hx = ox + (tx - ox) * 0.55
    hy = oy + (ty - oy) * 0.55
    taper(d, (hx, hy), (tx, ty), 3, 1, HAIR_HI)


def draw_warm_air(d, t, beat, st):
    """warm air trapped between the standing hairs (beats 4-5: the fur)"""
    if beat < 3:
        return
    k = min(1.0, max(st)) * (1.0 if beat == 3 else 0.7)
    if k < 0.25:
        return
    for j, x0 in enumerate((95, 153, 211)):
        for m in range(3):
            u = (t * 0.42 + m / 3.0 + j * 0.21) % 1.0
            y = 286 - u * 54
            a = int(215 * k * math.sin(math.pi * u))
            if a < 14:
                continue
            d.ellipse((x0 - 4, y - 4, x0 + 4, y + 4), fill=WARM + (a // 2,))
            d.ellipse((x0 - 2, y - 2, x0 + 2, y + 2), fill=WARM + (a,))
            d.ellipse((x0 - 1, y - 1, x0 + 1, y + 1), fill=WARM_HI + (a,))


def draw_cold(img, t):
    """cold wind streaks and snowflakes in the air above the skin"""
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(12):
        seed = k * 37.7
        x = (t * 84 + seed * 3) % (LW + 80) - 40
        y = 196 + int((seed * 7) % 92)
        ln = 9 + (k % 3) * 8
        a = 70 + 60 * (k % 2)
        d.line((x, y, x + ln, y - 2), fill=COLD + (a,), width=1)
    for k in range(26):
        x = (k * 53) % LW
        y = (t * 22 + k * 67) % 96 + 186
        x += 4 * math.sin(2 * math.pi * (t * 0.25 + k * 0.17))
        r = 1 + (k % 2)
        d.rectangle((x, y, x + r, y + r), fill=COLD_HI + (140 + 60 * (k % 2),))


def pop_text(img, t):
    """the 'நிக்கு!' that pops on every burst, in the free air top-right"""
    for g in BURSTS:
        dt = t - g
        if 0.04 <= dt < 0.62:
            k = 1.25 if dt < 0.16 else 1.0
            lay = L["pop"]
            if k != 1.0:
                lay = lay.resize((int(lay.width * k), int(lay.height * k)),
                                 Image.NEAREST)
            a = 1.0 if dt < 0.36 else max(0.0, 1 - (dt - 0.36) / 0.26)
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


def hud(img, beat, tl, t, cnt, flash):
    d = ImageDraw.Draw(img, "RGBA")
    tag = L["tag"][min(beat, 4)]
    d.rounded_rectangle((8, 8, 8 + tag.width + 8, 8 + tag.height + 4), radius=4,
                        fill=(10, 14, 28, 235), outline=YELLOW + (255,), width=1)
    img.alpha_composite(tag, (12, 10))
    lab = L["count"]
    bx0, by0, bx1, by1 = counter_box(lab)
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=4,
                        fill=(10, 14, 28, 235),
                        outline=(YELLOW if flash else COLD) + (255,), width=1)
    img.alpha_composite(lab, (bx0 + (bx1 - bx0 - lab.width) // 2, by0 + 4))
    f = F(LAT_B, 24 if flash else 21)
    s = str(cnt)
    bb = f.getbbox(s)
    tw = bb[2] - bb[0]
    th = bb[3] - bb[1]
    ny = by0 + 5 + lab.height + 1 + (26 - th) // 2 - bb[1]
    d.text((bx0 + (bx1 - bx0 - tw) // 2 - bb[0], ny), s, font=f,
           fill=(YELLOW if flash else WHITE) + (255,))


# ------------------------------------------------------------------ frames
def frame(i):
    global BASE, L, TEX
    if BASE is None:
        BASE = build_base()
    if TEX is None:
        TEX = build_tex()
    global FAT
    if FAT is None:
        FAT = build_fat()
    if L is None:
        L = build_layers()

    t = i / FPS
    beat = 0
    for k in range(6):
        if t >= B[k]:
            beat = k
    tl = t - B[beat]

    env = stand_env(t)
    breathe = math.sin(2 * math.pi * t / 4.0)
    st = [min(1.0, env + 0.05 + 0.05 * math.sin(2 * math.pi * t / 4.2 + k * 0.9))
          for k in range(len(PORES))]

    jl = jolt(t)
    jy = int(round(2.6 * jl + 1.6 * breathe))
    jx = int(round(1.0 * jl * math.sin(t * 55.0)))

    img = BASE.convert("RGBA")
    draw_cold(img, t)

    anat = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    d = ImageDraw.Draw(anat, "RGBA")

    draw_brain(d, t, env)
    draw_skin(d, st, jx, jy)
    draw_nerve(d, t, beat, st, jx, jy)
    for k in range(len(PORES)):
        draw_follicle(d, k, st[k], st, jx, jy)
    for k in reversed(range(len(PORES))):
        draw_hair(d, k, st[k], st, jx, jy)
    draw_warm_air(d, t, beat, st)

    img.alpha_composite(anat)

    # ---- scene labels (beat 1 = brain, beat 2 = the tiny muscle) ----------
    if beat == 1:
        a = ease_out((tl - 0.30) / 0.40)
        if a > 0:
            lay = L["label_brain"]
            lx = 12 - int(10 * (1 - a))
            label_box(img, lay, lx, BRAIN_Y - 9, a)
            arrow_label(img, lx + lay.width + 7, BRAIN_Y, 118, BRAIN_Y, a)
    elif beat == 2:
        a = ease_out((tl - 0.30) / 0.40)
        if a > 0:
            lay = L["label_musc"]
            label_box(img, lay, LAB_MUSC_X, LAB_MUSC_Y, a)
            arrow_label(img, LAB_MUSC_X + lay.width // 2, LAB_MUSC_Y - 4,
                        34, SKIN_Y + 34, a)

    pop_text(img, t)

    # ---------------- camera on the scene only -----------------------------
    scene = camera(img.convert("RGB"), t).convert("RGBA")

    # ---------------- screen-space overlay: HUD, beat text, end card -------
    ov = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    cnt = burst_count(t)
    flash = any(0 <= t - g < 0.30 for g in BURSTS)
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
        d2.rectangle((0, 0, LW, LH), fill=(8, 14, 24, 236))
        # snow keeps falling on the end card, so it is never a frozen frame
        for k in range(30):
            sx = (k * 53) % LW
            sy = (tl * 46 + k * 67) % (LH + 24) - 12
            sx += 5 * math.sin(2 * math.pi * (tl * 0.25 + k * 0.17))
            sr = 1 + (k % 2)
            d2.rectangle((sx, sy, sx + sr, sy + sr),
                         fill=COLD_HI + (110 + 60 * (k % 2),))
        e1 = ease_out(tl / 0.35)
        put(ov, L["end1"], 150, dy=int(20 * (1 - e1)), alpha=e1)
        e2 = ease_out((tl - 0.25) / 0.30)
        if e2 > 0:
            kk2 = 0.9 + 0.1 * e2 + 0.05 * math.sin(tl * 4.5) * e2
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
MUSIC_GAIN = 0.30


def music_bed(n, sr):
    t = np.arange(n, dtype=np.float32) / sr
    sa = 130.81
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


def goose_sfx(n, sr):
    """a soft 'ting' tick on every burst (the counter) plus a cold wind bed
    that runs the whole Short, so no beat is silent"""
    rng = np.random.default_rng(11)
    y = np.zeros(n, np.float32)
    d = int(0.20 * sr)
    s = np.arange(d, dtype=np.float32) / sr
    tick = (0.55 * np.sin(2 * np.pi * 920 * s) * np.exp(-s * 34)
            + 0.30 * np.sin(2 * np.pi * 1380 * s) * np.exp(-s * 48))
    for g in BURSTS:
        i0 = int(g * sr)
        if i0 + d <= n:
            y[i0:i0 + d] += tick.astype(np.float32) * 0.5
    # cold wind bed
    wn = rng.standard_normal(n).astype(np.float32)
    wn = np.convolve(wn, np.ones(420) / 420.0, mode="same")
    tt = np.arange(n, dtype=np.float32) / sr
    y += wn * (0.45 + 0.55 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.16 * tt))) * 1.1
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
    track = track + goose_sfx(len(track), sr) * 0.75 * 32767.0 * 0.30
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
    "குளிரில் ரோமம் ஏன் நிக்குது? அதுக்கு பின்னாடி ஒரு சின்ன தசை இருக்கு!",
    "சருமம் குளிரை உணர்ந்ததும், மூளைக்கு சிக்னல் போகும். மூளை உடனே ஒரு உத்தரவு போடும்.",
    "ஒவ்வொரு ரோமத்துக்கும் ஒரு சின்ன தசை இருக்கு. அது சுருங்கினா, ரோமம் நிமிர்ந்து நிக்கும்!",
    "நிமிர்ந்த ரோமங்கள் நடுவுல காற்றை தேக்கி வைக்கும். அதனால மிருகங்களுக்கு இது கம்பளி! சூடா இருக்கும்.",
    "மனிதனுக்கு இது பழைய எச்சம் தான். ஆனா குளிர் அடிச்சா இப்பவும் நிக்கும்! கம்பளி போர்த்துக்கோங்க.",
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

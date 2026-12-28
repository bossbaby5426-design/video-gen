#!/usr/bin/env python3
"""
body_scene.py - a 40-second Tamil pixel-art body-explainer Short.

Drawn on a 270x480 low-res canvas with PIL and blown up 4x with NEAREST, so
the anatomy, the HUD and the Tamil type are all chunky pixel art.  The story:
why do we hiccup?  The diaphragm twitches down, air rushes in, the vocal
cords snap shut - "vik!".

    python3 body_scene.py still 0 1.5 8 15 22 30 37
    python3 body_scene.py frames
    python3 body_scene.py audio
    python3 body_scene.py encode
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
BG = (17, 24, 58)
BG_LN = (26, 35, 80)
BG_DOT = (12, 17, 44)
OUTL = (8, 10, 24)
SKIN = (188, 130, 68)
FLESH = (132, 26, 42)
FLESH_D = (98, 16, 30)
LUNG = (238, 146, 158)
LUNG_D = (176, 84, 104)
LUNG_HI = (255, 190, 196)
TUBE = (232, 232, 220)
TUBE_D = (150, 152, 150)
CORD = (255, 214, 214)
CORD_D = (176, 90, 110)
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
PANEL = (10, 14, 36)

# ------------------------------------------------------------------ timeline
B = [0.0, 5.2, 13.2, 20.4, 27.6, 35.4, 40.0]     # 6 beats
VO_AT = [0.15, 5.40, 13.40, 20.60, 27.80, 35.60]  # voice clip start per beat
HIC = [0.5, 2.2, 3.9, 11.9, 12.9, 16.9, 18.8, 24.3, 26.1, 32.6]  # hiccup times

# ------------------------------------------------------------------ text
TEXT = {
    "b1": ["விக்கல் வந்தா", "நிற்கவே மாட்டேங்குதா?"],
    "b2": ["நுரையீரலுக்கு கீழே", "ஒரு தசை — உதரவிதானம்"],
    "b3": ["திடீர்னு கீழ இறங்கும்", "காத்து உள்ளே பாயும்"],
    "b4": ["குரல் வளையம் மூடும்", "அதுதான் விக்கல்!"],
    "b5": ["தண்ணீர் குடிங்க", "மூச்சை பிடிச்சு வையுங்க"],
    "tags": ["விக்கல்", "உதரவிதானம்", "இறங்கும்", "குரல் வளையம்", "எளிய வழி"],
    "count": "விக்கல்",
    "label_dia": "உதரவிதானம்",
    "label_cord": "குரல் வளையம்",
    "pop": "விக்!",
    "end1": "New Shorts daily on YouTube",
    "end2": "@bossbaby449",
    "end3": "Follow on Instagram",
    "end4": "@bossbaby25567",
    "end5": "தினமும் புதிய தகவல்",
    "label_lung": "நுரையீரல்",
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
TORSO = [(118, 138), (152, 138), (154, 168), (196, 180), (212, 220), (208, 300),
         (198, 370), (192, 430), (188, 478), (82, 478), (78, 430), (72, 370),
         (62, 300), (58, 220), (74, 180), (116, 168)]

TR_X0, TR_X1 = 127, 143            # trachea tube
TR_TOP, TR_BOT = 138, 236
CORD_Y = 196                        # vocal cords sit here
LUNG_RECT_L = (72, 236, 126, 380)
LUNG_RECT_R = (144, 236, 198, 380)
DIA_BASE = 386                      # diaphragm base line
DIA_X0, DIA_X1 = 62, 208
DIA_CX = (DIA_X0 + DIA_X1) / 2

BASE = None
L = None


def dithered_bg():
    """Navy gradient in three shades, Bayer 4x4 ordered dither.
    Dithering comes from the MIT-licensed `dithering` package
    (github.com/tensorhead/dithering, pip install dithering).  If it is not
    installed the plain flat background is used instead."""
    try:
        import dithering
        top = np.array([26, 36, 86], np.float32)
        bot = np.array([10, 14, 38], np.float32)
        g = np.linspace(0, 1, LH, dtype=np.float32)[:, None, None]
        arr = np.repeat((top * (1 - g) + bot * g).astype(np.uint8), LW, axis=1)
        out = dithering.dither(arr, "bayer4",
                               palette=[(10, 14, 38), (17, 24, 58), (26, 36, 86)])
        im = Image.fromarray(out, "RGB")
        d = ImageDraw.Draw(im)
        for y in range(0, LH, 3):
            d.line((0, y, LW, y), fill=(22, 30, 72))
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

    # torso
    d.polygon(TORSO, fill=FLESH)
    d.line(TORSO + [TORSO[0]], fill=SKIN, width=3)
    # inner shadow at the sides
    d.line([(200, 200), (204, 300), (194, 380)], fill=FLESH_D, width=4)
    d.line([(70, 200), (68, 300), (76, 380)], fill=FLESH_D, width=4)

    # stomach under the diaphragm
    d.ellipse((96, 400, 178, 456), fill=STOM, outline=STOM_D, width=2)
    d.arc((104, 408, 170, 448), 200, 340, fill=(236, 176, 120), width=2)

    # trachea tube
    d.rectangle((TR_X0, TR_TOP, TR_X1, TR_BOT), fill=TUBE, outline=TUBE_D, width=2)
    for ry in range(TR_TOP + 8, TR_BOT, 12):
        d.line((TR_X0 + 1, ry, TR_X1 - 1, ry), fill=TUBE_D, width=1)
    # bronchi into the two lungs
    d.line((135, TR_BOT, 106, 252), fill=TUBE_D, width=6)
    d.line((135, TR_BOT, 164, 252), fill=TUBE_D, width=6)
    d.line((135, TR_BOT, 106, 252), fill=TUBE, width=3)
    d.line((135, TR_BOT, 164, 252), fill=TUBE, width=3)

    # background sparkle specks
    for (sx, sy) in [(22, 170), (248, 140), (18, 340), (248, 320), (30, 440)]:
        d.rectangle((sx, sy, sx + 1, sy + 1), fill=(60, 78, 150))
    return im


def build_layers():
    d = {}
    d["b1"] = text_layer(TEXT["b1"], 26, YELLOW, stroke=3, max_w=238)
    d["b2"] = text_layer(TEXT["b2"], 19, WHITE, stroke=2, max_w=238)
    d["b3"] = text_layer(TEXT["b3"], 19, WHITE, stroke=2, max_w=238)
    d["b4"] = text_layer(TEXT["b4"], 20, YELLOW, stroke=3, max_w=238)
    d["b5"] = text_layer(TEXT["b5"], 20, WHITE, stroke=2, max_w=238)
    d["tag"] = [text_layer([t], 11, YELLOW, stroke=1, max_w=200) for t in TEXT["tags"]]
    d["count"] = text_layer([TEXT["count"]], 11, WHITE, stroke=1, max_w=120)
    d["label_lung"] = text_layer([TEXT["label_lung"]], 12, YELLOW, stroke=2, max_w=150)
    d["label_dia"] = text_layer([TEXT["label_dia"]], 12, YELLOW, stroke=2, max_w=150)
    d["label_cord"] = text_layer([TEXT["label_cord"]], 12, YELLOW, stroke=2, max_w=150)
    d["pop"] = text_layer([TEXT["pop"]], 26, YELLOW, stroke=3, max_w=150)
    d["end1"] = text_layer([TEXT["end1"]], 13, WHITE, stroke=2, font=LAT_B, max_w=230)
    d["end2"] = text_layer([TEXT["end2"]], 15, YELLOW, stroke=2, font=LAT_B, max_w=230)
    d["end3"] = text_layer([TEXT["end3"]], 12, WHITE, stroke=2, font=LAT_B, max_w=230)
    d["end4"] = text_layer([TEXT["end4"]], 15, YELLOW, stroke=2, font=LAT_B, max_w=230)
    d["end5"] = text_layer([TEXT["end5"]], 13, WHITE, stroke=2, max_w=230)
    return d


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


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


# ------------------------------------------------------------------ the body
def hic_env(t):
    """0..1 envelope of the diaphragm twitch around each hiccup time"""
    e = 0.0
    for t0 in HIC:
        dt = t - t0
        if 0 <= dt < 0.10:
            e = max(e, dt / 0.10)
        elif 0.10 <= dt < 0.40:
            e = max(e, 1.0)
        elif 0.40 <= dt < 0.90:
            e = max(e, 1.0 - (dt - 0.40) / 0.50)
    return e


def cords_closed(t):
    for t0 in HIC:
        if 0.06 <= t - t0 < 0.42:
            return True
    return False


def hic_count(t):
    return sum(1 for t0 in HIC if t0 <= t)


def draw_lungs(anat, k):
    """k: 1.0 rest .. 1.08 on the inhale twitch"""
    d = ImageDraw.Draw(anat, "RGBA")
    for (x0, y0, x1, y1) in (LUNG_RECT_L, LUNG_RECT_R):
        w = x1 - x0
        h = (y1 - y0) * k
        d.rounded_rectangle((x0, y0, x1, y0 + h), radius=int(w / 2),
                            fill=LUNG + (255,), outline=LUNG_D + (255,), width=2)
        # highlight lobe
        d.rounded_rectangle((x0 + 6, y0 + 12, x0 + 16, y0 + h * 0.62), radius=5,
                            fill=LUNG_HI + (255,))
    # bronchi inside the lungs
    d.line((135, TR_BOT, 106, 252), fill=TUBE_D + (255,), width=5)
    d.line((135, TR_BOT, 164, 252), fill=TUBE_D + (255,), width=5)
    d.line((106, 252, 96, 290), fill=TUBE_D + (255,), width=3)
    d.line((164, 252, 174, 290), fill=TUBE_D + (255,), width=3)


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


def draw_cords(anat, closed):
    d = ImageDraw.Draw(anat, "RGBA")
    gap = 0.0 if closed else 4.0
    lx = 135 - gap
    rx = 135 + gap
    d.polygon([(TR_X0, CORD_Y - 7), (lx, CORD_Y), (lx, CORD_Y + 8), (TR_X0, CORD_Y + 6)],
              fill=CORD + (255,))
    d.polygon([(TR_X1, CORD_Y - 7), (rx, CORD_Y), (rx, CORD_Y + 8), (TR_X1, CORD_Y + 6)],
              fill=CORD + (255,))
    d.line([(TR_X0, CORD_Y - 7), (lx, CORD_Y), (lx, CORD_Y + 8), (TR_X0, CORD_Y + 6),
            (TR_X0, CORD_Y - 7)], fill=CORD_D + (255,), width=1)
    d.line([(TR_X1, CORD_Y - 7), (rx, CORD_Y), (rx, CORD_Y + 8), (TR_X1, CORD_Y + 6),
            (TR_X1, CORD_Y - 7)], fill=CORD_D + (255,), width=1)


def draw_air(anat, t):
    """cyan arrows rushing down the trachea while the diaphragm is down"""
    d = ImageDraw.Draw(anat, "RGBA")
    for t0 in HIC:
        dt = t - t0
        if 0 <= dt < 0.34:
            for k in range(4):
                y = TR_TOP + 6 + ((dt * 260 + k * 26) % 84)
                if y > TR_BOT - 8:
                    continue
                x = 135
                d.polygon([(x - 5, y - 6), (x + 5, y - 6), (x, y + 3)], fill=AIR + (255,))
                d.rectangle((x - 1, y - 14, x + 1, y - 5), fill=AIR_HI + (255,))


def diaphragm_pose(t):
    """(dome height, drop, hot) from the slow breath + the hiccup envelope"""
    breath = 0.5 + 0.5 * math.sin(2 * math.pi * t / 4.0)
    h = 26 - 7 * breath
    e = hic_env(t)
    h = h * (1 - 0.93 * e)
    drop = 12 * e
    return h, drop, e


# ------------------------------------------------------------------ HUD
def hud(img, beat, tl, t, cnt, flash):
    d = ImageDraw.Draw(img, "RGBA")
    tag = L["tag"][min(beat, 4)]
    d.rounded_rectangle((8, 8, 8 + tag.width + 8, 8 + tag.height + 4), radius=4,
                        fill=(10, 14, 36, 235), outline=YELLOW + (255,), width=1)
    img.alpha_composite(tag, (12, 10))

    # hiccup counter, top right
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
    """the 'விக்!' that flashes when the cords snap"""
    for t0 in HIC:
        dt = t - t0
        if 0.06 <= dt < 0.62:
            k = 1.25 if dt < 0.16 else 1.0
            lay = L["pop"]
            if k != 1.0:
                lay = lay.resize((int(lay.width * k), int(lay.height * k)), Image.NEAREST)
            a = 1.0 if dt < 0.40 else max(0.0, 1 - (dt - 0.40) / 0.22)
            if a < 0.99:
                lay = lay.copy()
                lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
            img.alpha_composite(lay, (int(202 - lay.width / 2), int(158 - lay.height / 2)))


def arrow_label(img, layer, x0, y0, x1, y1, alpha=1.0):
    """small pixel arrow from a label box to a body part"""
    d = ImageDraw.Draw(img, "RGBA")
    a = int(255 * alpha)
    d.line((x0, y0, x1, y1), fill=YELLOW + (a,), width=2)
    ang = math.atan2(y1 - y0, x1 - x0)
    for s in (-0.6, 0.6):
        d.line((x1, y1, x1 - 9 * math.cos(ang + s), y1 - 9 * math.sin(ang + s)),
               fill=YELLOW + (a,), width=2)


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

    img = BASE.convert("RGBA")
    anat = BASE.convert("RGBA")

    h, drop, e = diaphragm_pose(t)
    k = 1.0 + 0.06 * e + 0.02 * math.sin(2 * math.pi * t / 4.0)
    closed = cords_closed(t)

    draw_lungs(anat, k)
    draw_diaphragm(anat, h, drop, hot=e)
    draw_cords(anat, closed)
    draw_air(anat, t)

    # the whole body jolts up for a couple of frames on each hiccup
    jolt = 3 if e > 0.85 else 0
    img.alpha_composite(anat, (0, -jolt))

    # ---------------- scene-space labels: they follow the anatomy ----------
    if beat == 1:
        # "below the lungs ..." - name the lungs first
        a = ease_out((tl - 0.30) / 0.40)
        if a > 0:
            lay = L["label_lung"]
            lx = int(4 - 14 * (1 - a))
            img.alpha_composite(lay, (lx, 206))
            arrow_label(img, lay, lx + lay.width + 2, 216, 96, 248, a)
        # "... a muscle, the diaphragm"
        a = ease_out((tl - 1.90) / 0.40)
        if a > 0:
            lay = L["label_dia"]
            img.alpha_composite(lay, (int(20 - 16 * (1 - a)), int(404)))
            arrow_label(img, lay, 70 + lay.width, 404, 96, 392 - int(h), a)
    elif beat == 2:
        a = ease_out((tl - 0.4) / 0.4)
        if a > 0:
            lay = L["label_dia"]
            img.alpha_composite(lay, (int(20 - 16 * (1 - a)), int(404)))
            arrow_label(img, lay, 70 + lay.width, 404, 96, 392 - int(h), a)
    elif beat == 3:
        # ring the vocal cords
        d = ImageDraw.Draw(img, "RGBA")
        a = ease_out((tl - 0.3) / 0.4)
        if a > 0:
            d.rectangle((TR_X0 - 10, CORD_Y - 16, TR_X1 + 10, CORD_Y + 16),
                        outline=YELLOW + (int(220 * a),), width=2)
            lay = L["label_cord"]
            img.alpha_composite(lay, (int(14 - 8 * (1 - a)), int(CORD_Y - 52)))
            arrow_label(img, lay, int(14 - 8 * (1 - a)) + lay.width, CORD_Y - 44, TR_X0 - 13, CORD_Y - 12, a)
    elif beat == 4:
        # a glass of water on the left, a pause mark on the right
        a = ease_out((tl - 0.4) / 0.4)
        if a > 0:
            d = ImageDraw.Draw(img, "RGBA")
            gx0, gy0 = 18, 388
            d.rectangle((gx0, gy0, gx0 + 44, gy0 + 62), fill=(190, 220, 236, int(60 * a)),
                        outline=WHITE + (int(255 * a),), width=2)
            d.rectangle((gx0 + 3, gy0 + 24, gx0 + 41, gy0 + 59),
                        fill=AIR + (int(200 * a),))
            d.rectangle((gx0 + 3, gy0 + 24, gx0 + 41, gy0 + 27),
                        fill=AIR_HI + (int(230 * a),))
            px, py = 226, 396
            d.rectangle((px, py, px + 9, py + 46), fill=YELLOW + (int(255 * a),))
            d.rectangle((px + 17, py, px + 26, py + 46), fill=YELLOW + (int(255 * a),))

    pop_text(img, t)

    # ---------------- camera on the scene only -----------------------------
    scene = camera(img.convert("RGB"), t).convert("RGBA")

    # ---------------- screen-space overlay: HUD, beat text, end card -------
    # Drawn after the camera, so the push-in can never crop the HUD or the type.
    ov = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    cnt = hic_count(t)
    flash = any(0 <= t - t0 < 0.35 for t0 in HIC)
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
        # end card
        d = ImageDraw.Draw(ov, "RGBA")
        d.rectangle((0, 0, LW, LH), fill=(8, 10, 26, 210))
        e1 = ease_out(tl / 0.35)
        put(ov, L["end1"], 150, dy=int(20 * (1 - e1)), alpha=e1)
        e2 = ease_out((tl - 0.25) / 0.30)
        if e2 > 0:
            kk = 0.9 + 0.1 * e2 + 0.02 * math.sin(tl * 5.0) * e2
            pw, ph = int(128 * kk), int(30 * kk)
            lay = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
            dl = ImageDraw.Draw(lay)
            cx, cy = LW // 2, 224
            dl.rounded_rectangle((cx - pw // 2, cy - ph // 2, cx + pw // 2, cy + ph // 2),
                                 radius=ph // 2, fill=RED + (255,))
            f = F(LAT_B, int(14 * kk))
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


def hic_sfx(n, sr):
    """a short low thump on every hiccup, so the tick is heard as well as seen"""
    y = np.zeros(n, np.float32)
    dur = int(0.16 * sr)
    seg = np.arange(dur, dtype=np.float32) / sr
    f = 170.0 * np.exp(-seg / 0.05) + 70.0
    ph = 2 * np.pi * np.cumsum(f) / sr
    env = np.exp(-seg / 0.045)
    burst = (0.8 * np.sin(ph) + 0.3 * np.sin(2 * ph)) * env
    for t0 in HIC:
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
    track = track + hic_sfx(len(track), sr) * 0.75 * 32767.0 * 0.30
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
# The 6 spoken Tamil lines (one per beat). The daily run rewrites this list
# together with the beat texts. `python3 render_body.py voice` synthesises
# out/h1..h6.wav with the local indic-tiny-tts model (CC-BY 4.0, CPU).
VO = [
    "விக்கல் வந்தா நிற்கவே மாட்டேங்குதா? ஒண்ணு போனா இன்னொண்ணு!",
    "நுரையீரலுக்கு கீழே ஒரு தசை இருக்கு. அதன் பேரு உதரவிதானம். அது மூச்சு விடும்போது மெதுவா ஏறி இறங்கும்.",
    "திடீர்னு அது கீழ இறங்கும். அப்போ காத்து உள்ளே பாயும்.",
    "உடனே குரல் வளையம் படார்னு மூடும். அதுதான் அந்த விக் சத்தம்!",
    "கொஞ்சம் தண்ணீர் குடிங்க. இல்லைனா மூச்சை பிடிச்சு வையுங்க. அப்போ அது கொஞ்சம் அடங்கும்.",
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

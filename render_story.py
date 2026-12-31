#!/usr/bin/env python3
"""
story_scene.py - a 20-second Tamil paatti-kadhai Short drawn entirely in code.

Flat-vector illustration, PIL shapes only (no stock images, no footage), Tamil
type over the picture, one voice clip per beat from the local indic-tiny-tts
model (CC-BY 4.0).

    1080x1920, 30 fps, 600 frames = 20.0 s

    python3 story_scene.py frames   -> /scratch/work/short/frames/*.png
    python3 story_scene.py encode   -> /scratch/work/short/story_short.mp4

TIME OF DAY
-----------
Every Short is lit by one of five palettes: dawn, day, golden, dusk, night.
Pick the one that matches the story's own time of day. If the story has no
time of day, use the slot default:

    08:00 -> dawn    11:00 -> day    14:00 -> golden    17:00 -> dusk    20:00 -> night

Set it in the PALETTE line below (or STORY_PALETTE=<name> in the environment).
A day's five Shorts must never use the same palette twice, and night is the
palette of the 20:00 slot only - not the default.
"""
import json, math, os, random, subprocess, sys, wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 20.0
NF = int(FPS * DUR)
OUT = Path("out")

TAM_B = "/usr/share/fonts/truetype/noto/NotoSansTamil-Bold.ttf"
TAM_R = "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf"
LAT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
LAT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
DISP = os.environ.get("STORY_DISP", "/scratch/work/fonts/thimir-cut/ThimirCut-Bold.ttf")
if not os.path.exists(DISP):
    for _p in ("fonts/ThimirCut-Bold.ttf", "ThimirCut-Bold.ttf"):
        if os.path.exists(_p):
            DISP = _p
            break
    else:
        DISP = TAM_B

# ------------------------------------------------- time-of-day palettes
# One entry per light. Every colour the scene builders draw comes from here,
# so changing PALETTE relights the whole Short - sky, sun or moon, hills,
# ground, houses, temple, hut - in one line.
PALETTES = {
    "dawn": dict(
        sky_top=(74, 100, 164), sky_bot=(255, 192, 140),
        celestial="sun", celestial_col=(255, 236, 180), celestial_pos=(790, 860, 105),
        star=0.0, cloud=(255, 208, 192),
        hill1=(128, 104, 146), hill2=(106, 88, 128),
        ground=(118, 92, 76), ground_edge=(168, 130, 102), platform=(150, 118, 98),
        gop_dark=(92, 66, 100), gop_band=(124, 94, 120),
        house=(168, 122, 116), house_hi=(196, 148, 136), pillar=(214, 166, 148),
        win_lit=(255, 214, 130), win_dark=(98, 78, 100),
        door_lit=(255, 204, 120), door_dark=(98, 78, 100),
        hut_wall=(132, 96, 70), hut_roof=(178, 136, 78), hut_door=(60, 42, 34),
        text="ink",
    ),
    "day": dict(
        sky_top=(66, 140, 216), sky_bot=(182, 220, 242),
        celestial="sun", celestial_col=(255, 248, 206), celestial_pos=(820, 300, 64),
        star=0.0, cloud=(255, 255, 255),
        hill1=(124, 156, 150), hill2=(104, 138, 134),
        ground=(134, 110, 78), ground_edge=(180, 150, 104), platform=(170, 144, 106),
        gop_dark=(172, 128, 94), gop_band=(204, 160, 118),
        house=(190, 152, 122), house_hi=(212, 174, 142), pillar=(220, 184, 150),
        win_lit=(255, 228, 150), win_dark=(118, 94, 82),
        door_lit=(255, 216, 132), door_dark=(110, 84, 70),
        hut_wall=(158, 118, 80), hut_roof=(198, 154, 86), hut_door=(72, 50, 38),
        text="ink",
    ),
    "golden": dict(
        sky_top=(248, 172, 100), sky_bot=(255, 228, 170),
        celestial="sun", celestial_col=(255, 250, 224), celestial_pos=(300, 830, 105),
        star=0.0, cloud=(255, 226, 196),
        hill1=(176, 126, 96), hill2=(150, 104, 82),
        ground=(140, 104, 70), ground_edge=(190, 148, 96), platform=(180, 142, 96),
        gop_dark=(140, 92, 70), gop_band=(172, 118, 86),
        house=(206, 152, 108), house_hi=(228, 178, 130), pillar=(234, 190, 142),
        win_lit=(255, 232, 160), win_dark=(124, 88, 66),
        door_lit=(255, 220, 140), door_dark=(116, 80, 58),
        hut_wall=(166, 120, 76), hut_roof=(206, 158, 86), hut_door=(78, 52, 36),
        text="ink",
    ),
    "dusk": dict(
        sky_top=(52, 44, 96), sky_bot=(236, 128, 108),
        celestial="sun", celestial_col=(255, 200, 140), celestial_pos=(780, 880, 100),
        star=0.35, cloud=(226, 150, 150),
        hill1=(74, 56, 104), hill2=(60, 46, 88),
        ground=(62, 44, 62), ground_edge=(96, 68, 84), platform=(86, 60, 80),
        gop_dark=(42, 30, 62), gop_band=(62, 44, 82),
        house=(84, 62, 96), house_hi=(104, 78, 112), pillar=(118, 90, 122),
        win_lit=(255, 210, 130), win_dark=(56, 40, 70),
        door_lit=(255, 198, 120), door_dark=(56, 40, 70),
        hut_wall=(84, 58, 54), hut_roof=(130, 90, 60), hut_door=(32, 22, 26),
        text="light",
    ),
    "night": dict(
        sky_top=(15, 24, 58), sky_bot=(26, 40, 88),
        celestial="moon", celestial_col=(250, 240, 200), celestial_pos=(830, 250, 70),
        star=1.0, cloud=None,
        hill1=(18, 28, 62), hill2=(16, 26, 58),
        ground=(13, 18, 40), ground_edge=(26, 34, 66), platform=(26, 32, 62),
        gop_dark=(8, 12, 28), gop_band=(18, 26, 56),
        house=(30, 36, 72), house_hi=(40, 48, 92), pillar=(52, 60, 110),
        win_lit=(255, 206, 110), win_dark=(22, 28, 58),
        door_lit=(255, 200, 100), door_dark=(22, 28, 58),
        hut_wall=(92, 66, 44), hut_roof=(150, 112, 52), hut_door=(34, 24, 20),
        text="light",
    ),
}

PALETTE = os.environ.get("STORY_PALETTE", "golden")   # dawn | day | golden | dusk | night
if PALETTE not in PALETTES:
    raise SystemExit(f"unknown palette {PALETTE!r} - use one of {list(PALETTES)}")
P = PALETTES[PALETTE]

SKY_TOP, SKY_BOT = P["sky_top"], P["sky_bot"]
CELESTIAL, CELESTIAL_COL, CELESTIAL_POS = P["celestial"], P["celestial_col"], P["celestial_pos"]
STAR_A = P["star"]
CLOUD_COL = P["cloud"]
HILL1, HILL2 = P["hill1"], P["hill2"]
GROUND, GROUND_EDGE, PLATFORM = P["ground"], P["ground_edge"], P["platform"]
GOP_DARK, GOP_BAND = P["gop_dark"], P["gop_band"]
HOUSE, HOUSE_HI, PILLAR = P["house"], P["house_hi"], P["pillar"]
WIN_LIT, WIN_DARK = P["win_lit"], P["win_dark"]
DOOR_LIT, DOOR_DARK = P["door_lit"], P["door_dark"]
HUT_WALL, HUT_ROOF, HUT_DOOR = P["hut_wall"], P["hut_roof"], P["hut_door"]

# colours that do not change with the light
CREAM = (255, 244, 214)
GOLD = (240, 178, 60)
GOLD_D = (122, 88, 34)
GOLD_L = (255, 214, 120)
FLAME_O = (255, 138, 36)
FLAME_I = (255, 232, 150)
TERRA = (176, 92, 58)
TERRA_D = (120, 58, 40)
MAROON = (150, 36, 44)
MAROON_D = (104, 24, 34)
SKIN = (178, 108, 70)
HAIR = (24, 18, 22)
RED_PILL = (222, 30, 26)
WHITE = (255, 255, 255)
WARM = (255, 196, 96)
WINDOW = (255, 206, 110)
SCARF = (232, 120, 40)
DARK = (8, 12, 28)          # text stroke, eyes - stays dark in every light
INK = (34, 24, 30)

# text treatment follows the light: dark ink with a cream rim on a bright sky,
# cream with a dark rim on a dark one
TEXT_INK = P.get("text", "light") == "ink"
TEXT_FILL = INK if TEXT_INK else CREAM
TEXT_STROKE = CREAM if TEXT_INK else DARK
ACCENT = (122, 40, 40) if TEXT_INK else (255, 226, 140)
SOFT = (70, 64, 80) if TEXT_INK else (210, 214, 240)
TEXT_AT = 300               # the top of the text block; move it to vary the layout

BEAT_T = [(0.0, 2.95), (2.95, 8.35), (8.35, 13.55), (13.55, 17.00), (17.00, 20.00)]
VO_AT = [0.00, 2.95, 8.35, 13.55, 17.00]

# ------------------------------------------------------------------ fonts
_fc = {}


def F(path, size):
    k = (path, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, size)
    return _fc[k]


def text_w(s, f):
    return f.getbbox(s)[2] - f.getbbox(s)[0]


def fit_size(lines, path, start, max_w=760, min_size=40):
    s = start
    while s > min_size:
        f = F(path, s)
        if max(text_w(l, f) for l in lines) <= max_w:
            return s
        s -= 3
    return min_size


def layer_from_lines(lines, path, size, fill, stroke=6, stroke_fill=DARK, gap=10):
    """RGBA layer with the lines centred."""
    f = F(path, size)
    asc, desc = f.getmetrics()
    lh = asc + desc + gap
    w = max(text_w(l, f) for l in lines) + 2 * stroke + 8
    h = lh * len(lines) + 2 * stroke
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, l in enumerate(lines):
        lw = text_w(l, f)
        x = (w - lw) // 2 - f.getbbox(l)[0]
        y = i * lh + stroke
        d.text((x, y), l, font=f, fill=fill + (255,),
               stroke_width=stroke, stroke_fill=stroke_fill + (255,))
    return img


def scrim_layer(w, h, r=44, a=150, col=(8, 12, 30)):
    img = Image.new("RGBA", (w + 80, h + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((40, 30, 40 + w, 30 + h), radius=r, fill=col + (a,))
    return img


def glow_sprite(radius, colour, power=2.2):
    n = radius * 2
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    d = np.sqrt((x - radius) ** 2 + (y - radius) ** 2) / radius
    a = np.clip(1 - d, 0, 1) ** power
    arr = np.zeros((n, n, 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = colour
    arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


GLOW_S = glow_sprite(300, WARM, 2.4)
GLOW_L = glow_sprite(520, WARM, 2.8)


def add_glow(img, sprite, cx, cy, k):
    """alpha-composite a glow sprite scaled by k (0..1)"""
    if k <= 0.01:
        return
    sp = sprite
    if k < 0.99:
        sp = sprite.copy()
        al = sp.getchannel("A").point(lambda v: int(v * k))
        sp.putalpha(al)
    img.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))


def flame(img, cx, cy, w, h, t, seed=0.0, strength=1.0):
    """teardrop flame drawn on a small supersampled canvas."""
    if isinstance(img, ImageDraw.ImageDraw):
        img = img._image
    s = 3
    cw, ch = int(w * s * 1.6), int(h * s * 1.6)
    c = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    wob = 0.10 * math.sin(t * 9.0 + seed) + 0.05 * math.sin(t * 15.3 + seed * 2)
    fw = w * s * (1 + 0.06 * math.sin(t * 11 + seed))
    fh = h * s * (1 + 0.10 * math.sin(t * 13.7 + seed) * strength)
    bx, by = cw / 2, ch - 4
    tip = (bx + wob * fw, by - fh)
    pts = [(bx, by), (bx - fw * 0.52, by - fh * 0.34), tip,
           (bx + fw * 0.52, by - fh * 0.34)]
    d.polygon(pts, fill=FLAME_O + (255,))
    d.ellipse((bx - fw * 0.46, by - fh * 0.55, bx + fw * 0.46, by + 2), fill=FLAME_O + (255,))
    # inner core
    iw, ih = fw * 0.46, fh * 0.60
    d.polygon([(bx, by), (bx - iw * 0.5, by - ih * 0.3), (bx + wob * iw, by - ih),
               (bx + iw * 0.5, by - ih * 0.3)], fill=FLAME_I + (255,))
    d.ellipse((bx - iw * 0.5, by - ih * 0.45, bx + iw * 0.5, by + 1), fill=FLAME_I + (255,))
    c = c.resize((cw // s, ch // s), Image.LANCZOS)
    img.alpha_composite(c, (int(cx - c.width / 2), int(cy - c.height + 6)))


def smoke(img, cx, cy, t, n=5, h=170, spread=22, alpha=90):
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(n):
        p = ((t * 0.30) + i / n) % 1.0
        y = cy - p * h
        x = cx + math.sin(p * 7.0 + i) * spread * p
        r = 6 + p * 18
        a = int(alpha * (1 - p) * (0.5 + 0.5 * math.sin(t * 2 + i)))
        if a > 0:
            d.ellipse((x - r, y - r, x + r, y + r), fill=(190, 190, 200, a))


def stars(img, t, pts):
    if STAR_A <= 0.01:
        return
    d = ImageDraw.Draw(img, "RGBA")
    for i, (x, y, r) in enumerate(pts):
        tw = 0.55 + 0.45 * math.sin(t * (1.2 + (i % 5) * 0.37) + i * 1.7)
        a = int(150 * tw * STAR_A)
        if a > 0:
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 246, 220, a))


def star_field(seed=7, n=90, ymax=1180):
    rnd = random.Random(seed)
    return [(rnd.randint(20, W - 20), rnd.randint(30, ymax),
             rnd.choice([2, 2, 3, 3, 4])) for _ in range(n)]


STARS1 = [p for p in star_field(11, 90, 1100) if not (p[0] < 340 and p[1] > 740)]
STARS2 = star_field(23)
STARS4 = star_field(41, 120)

# --------------------------------------------------------------- drawing bits
SS = 2  # supersample factor for static art


HORIZON = 1220   # the sky gradient runs from the top of the frame to the ground line


def sky_col(y):
    """the sky gradient's colour at height y (1x coordinates)."""
    t = max(0.0, min(1.0, y / HORIZON))
    return tuple(int(SKY_TOP[i] * (1 - t) + SKY_BOT[i] * t) for i in range(3))


def new_art():
    h, w = H * SS, W * SS
    t = np.clip(np.arange(h, dtype=np.float32) / (HORIZON * SS), 0.0, 1.0)[:, None]
    top = np.array(SKY_TOP, np.float32)
    bot = np.array(SKY_BOT, np.float32)
    col = (top * (1 - t) + bot * t).astype(np.uint8)
    arr = np.repeat(col[:, None, :], w, axis=1)
    im = Image.fromarray(arr, "RGB")
    return im, ImageDraw.Draw(im, "RGBA")


def done(im):
    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


def S(*v):
    return tuple(int(x * SS) for x in v)


def celestial(d, cx=None, cy=None, r=None):
    """the sun or the moon, from the palette."""
    if cx is None:
        cx, cy, r = CELESTIAL_POS
    if CELESTIAL == "moon":
        d.ellipse(S(cx - r, cy - r, cx + r, cy + r), fill=CELESTIAL_COL)
        d.ellipse(S(cx + r * 0.36, cy - r * 1.08, cx + r * 1.95, cy + r * 0.72),
                  fill=sky_col(cy))
    else:
        for k, a in ((2.4, 44), (1.9, 66), (1.45, 96)):
            d.ellipse(S(cx - r * k, cy - r * k, cx + r * k, cy + r * k),
                      fill=CELESTIAL_COL + (a,))
        d.ellipse(S(cx - r, cy - r, cx + r, cy + r), fill=CELESTIAL_COL)
        for k in range(10):
            ang = k * math.pi / 5 + 0.16
            x0, y0 = cx + math.cos(ang) * r * 1.26, cy + math.sin(ang) * r * 1.26
            x1, y1 = cx + math.cos(ang) * r * 1.66, cy + math.sin(ang) * r * 1.66
            d.line(S(x0, y0, x1, y1), fill=CELESTIAL_COL + (130,), width=int(13 * SS))


def clouds(d, y0=50, seed=3, n=3):
    """soft clouds for the daylight palettes (CLOUD_COL is None at night)."""
    if CLOUD_COL is None:
        return
    rnd = random.Random(seed)
    for k in range(n):
        cx = rnd.randint(80, W - 80)
        cy = y0 + rnd.randint(0, 110)
        s = rnd.uniform(0.75, 1.25)
        for dx, dy, rr in ((-70, 14, 44), (0, 0, 60), (68, 14, 42), (26, 24, 38), (-30, 26, 38)):
            d.ellipse(S(cx + dx * s - rr * s, cy + dy * s - rr * s,
                        cx + dx * s + rr * s, cy + dy * s + rr * s), fill=CLOUD_COL)


# ------------------------------------------------------------ motion
# Everything below is drawn per frame on top of the static art, so the picture
# is never a still: the camera pushes in, the clouds drift, birds cross the sky,
# each beat arrives out of a short dip to black and its line slides up.

CAM_ZOOM = 0.07      # the camera pushes in by 7 % over the 20 s
CAM_DRIFT = 18       # px of sideways drift
CAM_RISE = 40        # px the frame rises over the Short

CLOUD_LAYER = None
CLOUD_W = W + 340


def build_cloud_layer():
    """one wide RGBA strip of clouds that drifts across the sky"""
    global CLOUD_LAYER
    if CLOUD_COL is None:
        CLOUD_LAYER = None
        return
    lay = Image.new("RGBA", (CLOUD_W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    rnd = random.Random(77)
    for k in range(8):
        cx = rnd.randint(60, CLOUD_W - 60)
        cy = rnd.randint(34, 196)
        s = rnd.uniform(0.62, 1.0)
        for dx, dy, rr in ((-70, 14, 44), (0, 0, 60), (68, 14, 42), (26, 24, 38), (-30, 26, 38)):
            d.ellipse((cx + dx * s - rr * s, cy + dy * s - rr * s,
                       cx + dx * s + rr * s, cy + dy * s + rr * s),
                      fill=CLOUD_COL + (235,))
    CLOUD_LAYER = lay


def draw_clouds(img, t, speed=17):
    if CLOUD_LAYER is None:
        return
    off = int(t * speed) % (CLOUD_W - W)
    img.alpha_composite(CLOUD_LAYER.crop((off, 0, off + W, H)))


def birds(img, t):
    """a few small birds crossing the sky in the daylight palettes"""
    if CLOUD_COL is None:
        return
    d = ImageDraw.Draw(img, "RGBA")
    col = shade(GROUND, 0.45)
    for k in range(2):
        x = ((t * (74 + k * 16) + k * 520) % (W + 260)) - 130
        y = 644 + k * 46 + math.sin(t * 1.7 + k) * 10
        w = 24 + k * 4
        flap = math.sin(t * 8.5 + k * 1.7)
        lift = 13 + 6 * flap
        d.line((x - w, y - lift, x, y), fill=col + (215,), width=5)
        d.line((x, y, x + w, y - lift), fill=col + (215,), width=5)


def fireflies(img, t, n=16):
    """slow glowing dots for the dusk and night palettes"""
    if STAR_A < 0.01:
        return
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(n):
        x = (k * 137 + math.sin(t * 0.6 + k * 1.3) * 40 + t * 9) % W
        y = 600 + (k * 61) % 620 + math.sin(t * 0.9 + k * 2.1) * 26
        a = 60 + 90 * (0.5 + 0.5 * math.sin(t * 2.2 + k * 1.7))
        r = 3 + (k % 3)
        d.ellipse((x - r * 2.4, y - r * 2.4, x + r * 2.4, y + r * 2.4),
                  fill=(255, 236, 150, int(a * 0.25)))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 246, 190, int(a)))


def leaves(img, t, n=5):
    """a few banyan leaves drifting down from the crown, below the caption"""
    if CLOUD_COL is None:
        return
    d = ImageDraw.Draw(img, "RGBA")
    col = shade(HILL2, 0.86)
    for k in range(n):
        p = (t * 0.10 + k * 0.21) % 1.0
        x = 90 + (k * 83) % 330 + math.sin(t * 1.3 + k) * 34 + p * 60
        y = 640 + p * 900
        w = 8 + (k % 3) * 2
        d.ellipse((x - w, y - w * 0.55, x + w, y + w * 0.55), fill=col + (175,))


def ambient(img, t):
    """the small moving things in the air - fireflies at night, leaves by day"""
    fireflies(img, t)
    leaves(img, t)


def camera(img, t):
    """slow push-in with a gentle sideways drift - the frame never sits still"""
    p = max(0.0, min(1.0, t / DUR))
    z = 1.0 + CAM_ZOOM * p
    for bt in [b[0] for b in BEAT_T[1:]]:        # a small zoom kick on every beat change
        dd = t - bt
        if 0 <= dd < 0.35:
            z += 0.02 * (1 - dd / 0.35)
    cw, ch = W / z, H / z
    cx = W / 2 + math.sin(t * 0.30) * CAM_DRIFT
    cy = H / 2 + (p - 0.5) * CAM_RISE
    x0 = max(0.0, min(W - cw, cx - cw / 2))
    y0 = max(0.0, min(H - ch, cy - ch / 2))
    return img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.LANCZOS)


def fade_in(img, tl, dur=0.16):
    """a beat arrives out of a short dip to black instead of popping in"""
    if tl >= dur:
        return img
    k = max(0.0, tl / dur)
    return Image.blend(Image.new("RGBA", img.size, (0, 0, 0, 255)), img, k)


def beat_text(img, layer, y, tl, dur=0.32):
    """the line slides up and fades in at the start of its beat"""
    e = ease_out(tl / dur)
    centered(img, layer, y, dy=int(26 * (1 - e)), alpha=e)



def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)

# ------------------------------------------------- the golden-hour path
# Story: "ஓட்டைப் பானை" - the cracked pot. A farmer walks home at golden hour
# with two clay pots hung from a bamboo pole on his shoulder. One pot is whole;
# the other has a crack and drips half its water along the way. The cracked pot
# is ashamed - but the farmer had sown flower seeds on its side of the path,
# and the water it dripped made them bloom. One story, one moral: your flaw
# can be your gift. Golden light: low sun on the left, warm path, birds.

SUN_POS = (300, 812, 104)
FARM_X, FARM_BOT, FARM_S = 398, 1810, 1.10
POLE_L, POLE_R = (118, 1492), (752, 1442)
POT_L, POT_R = (172, 1622), (712, 1572)
PATH = shade(GROUND, 1.24)
PATH_HI = GROUND_EDGE
WATER = (156, 212, 242)
WATER_D = (104, 172, 216)
BAMBOO = (214, 184, 100)
BAMBOO_D = (154, 126, 60)
LEAF = (98, 152, 80)
LEAF_D = (58, 108, 56)
FLOWER_COLS = [(228, 66, 80), (242, 132, 48), (232, 86, 152), (250, 198, 74)]
FLOWERS = [(614, 1318, 0.42), (650, 1378, 0.50), (680, 1446, 0.58),
           (792, 1524, 0.68), (826, 1610, 0.78), (864, 1710, 0.90),
           (906, 1822, 1.02), (958, 1932, 1.14)]
STAR_PTS = []


def path_x(y):
    """the path's left and right edge at height y (it narrows to the horizon)."""
    t = max(0.0, min(1.0, (y - HORIZON) / (H - HORIZON)))
    return 468 + (36 - 468) * t, 560 + (772 - 560) * t


def leaf_shape(d, cx, cy, rx, ry, ang, col):
    """an almond leaf, rotated by ang."""
    pts = []
    for k in range(20):
        a = k * math.tau / 20
        x = math.cos(a) * rx
        y = math.sin(a) * ry
        pts.append((cx + x * math.cos(ang) - y * math.sin(ang),
                    cy + x * math.sin(ang) + y * math.cos(ang)))
    d.polygon(pts, fill=col)


def grass_tuft(d, x, y, s, col):
    for dx, dy in ((-10, 0), (0, -6), (11, 0)):
        d.line(S(x + dx, y, x + dx * 1.5 + dx, y - (26 + dy) * s), fill=col,
               width=int(5 * SS))


def pebble(d, x, y, r, col):
    d.ellipse(S(x - r, y - r * 0.55, x + r, y + r * 0.55), fill=col)


def _puff(d, cx, cy, s):
    """one soft cloud puff at a fixed spot in the sky."""
    if CLOUD_COL is None:
        return
    for dx, dy, rr in ((-70, 14, 44), (0, 0, 60), (68, 14, 42), (26, 24, 38),
                       (-30, 26, 38)):
        d.ellipse(S(cx + dx * s - rr * s, cy + dy * s - rr * s,
                    cx + dx * s + rr * s, cy + dy * s + rr * s), fill=CLOUD_COL)


def _bush(d, x, base, s):
    """a low bush on the far skyline."""
    for dx, dy, r in ((0, 0, 30), (-24, 8, 22), (24, 8, 22)):
        d.ellipse(S(x + dx * s - r * s, base + dy * s - r * s,
                    x + dx * s + r * s, base + dy * s + r * s),
                  fill=shade(HILL2, 0.92))


def _hut(d, x, base, s):
    """a thatched village hut with a lit window."""
    w, h = 130 * s, 84 * s
    d.rectangle(S(x - w / 2, base - h, x + w / 2, base), fill=HUT_WALL)
    d.polygon(S(x - w / 2 - 16 * s, base - h, x + w / 2 + 16 * s, base - h,
                x, base - h - 78 * s), fill=HUT_ROOF)
    d.rectangle(S(x - 20 * s, base - 54 * s, x + 20 * s, base), fill=HUT_DOOR)
    d.rectangle(S(x + 30 * s, base - 62 * s, x + 54 * s, base - 38 * s), fill=WIN_LIT)


def golden_bg():
    """the static golden-hour art: low sun on the left, clouds, far hills, a
    bush line and a thatched hut on the skyline, a dusty path narrowing to the
    horizon, tufts and pebbles kept off the path."""
    im, d = new_art()
    celestial(d, SUN_POS[0], SUN_POS[1], SUN_POS[2])
    d.ellipse(S(SUN_POS[0] - SUN_POS[2], SUN_POS[1] - SUN_POS[2],
                SUN_POS[0] + SUN_POS[2], SUN_POS[1] + SUN_POS[2]),
              outline=(255, 246, 206, 150), width=int(9 * SS))
    clouds(d, 56, seed=9, n=4)
    _puff(d, 812, 686, 0.92)                 # two low clouds on the right of the sky
    _puff(d, 604, 764, 0.62)
    d.polygon(S(0, HORIZON + 6, 0, 1150, 200, 1094, 430, 1156, 660, 1092, 880, 1150,
                1080, 1100, 1080, HORIZON + 6), fill=HILL2)
    d.polygon(S(150, HORIZON + 6, 470, 1190, 760, 1214, 1080, 1172,
                1080, HORIZON + 6), fill=HILL1)
    rnd0 = random.Random(31)
    for k in range(9):
        _bush(d, 30 + k * 52 + rnd0.randint(-8, 8), HORIZON + 4, rnd0.uniform(0.5, 0.78))
    d.rectangle(S(0, HORIZON, W, H), fill=GROUND)
    for k in range(8):                       # haze: the ground is lighter at the horizon
        f = 1.0 - k / 8.0
        col = tuple(int(GROUND[i] + (GROUND_EDGE[i] - GROUND[i]) * 0.55 * f)
                    for i in range(3))
        d.rectangle(S(0, HORIZON + k * 22, W, HORIZON + (k + 1) * 22), fill=col)
    d.polygon(S(36, H, 772, H, 560, HORIZON, 468, HORIZON), fill=PATH)
    d.polygon(S(36, H, 180, H, 492, HORIZON, 468, HORIZON), fill=shade(PATH, 0.86))
    d.polygon(S(660, H, 772, H, 560, HORIZON, 548, HORIZON), fill=shade(PATH, 0.90))
    _hut(d, 918, HORIZON + 12, 0.62)
    rnd = random.Random(77)
    for _ in range(130):
        y = rnd.uniform(1246, H - 14)
        x = rnd.uniform(8, W - 8)
        xl, xr = path_x(y)
        if xl - 26 < x < xr + 26:
            continue
        grass_tuft(d, x, y, 0.30 + (y - 1246) / 1150, shade(GROUND, 1.62))
    for _ in range(24):
        y = rnd.uniform(1290, H - 16)
        x = rnd.uniform(20, W - 20)
        xl, xr = path_x(y)
        if xl - 20 < x < xr + 20:
            continue
        pebble(d, x, y, rnd.uniform(5, 11), shade(GROUND_EDGE, 1.05))
    for _ in range(18):
        y = rnd.uniform(1400, H - 22)
        xl, xr = path_x(y)
        pebble(d, rnd.uniform(xl + 24, xr - 24), y, rnd.uniform(3, 7),
               shade(PATH, 1.30))
    return done(im)


# ------------------------------------------------------------- the cast
def figure(s=1.0, shirt=(92, 110, 158), dhoti=(244, 232, 206), dhoti_b=(150, 62, 66),
           hair=(30, 22, 28), skin=SKIN, hand_l=(100, 300), hand_r=(260, 300),
           smile=0.0, eyes=1.0, moustache=0.0, head_dy=0.0):
    """a standing villager facing the viewer: head, hair, shirt, dhoti, arms."""
    k = 2
    w, h = int(360 * s), int(470 * s)
    c = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    K = s * k

    def B(a, b, cc, dd):
        return (a * K, b * K, cc * K, dd * K)

    def P2(a, b):
        return (a * K, b * K)

    d.ellipse(B(126, 442, 178, 466), fill=shade(skin, 0.92) + (255,))
    d.ellipse(B(182, 442, 234, 466), fill=shade(skin, 0.92) + (255,))
    d.polygon([P2(126, 258), P2(234, 258), P2(244, 452), P2(116, 452)],
              fill=dhoti + (255,))
    d.line([P2(180, 276), P2(170, 448)], fill=shade(dhoti, 0.86) + (255,),
           width=int(5 * K))
    d.line([P2(116, 448), P2(244, 448)], fill=dhoti_b + (255,), width=int(12 * K))
    d.rounded_rectangle(B(128, 140, 232, 272), radius=int(26 * K), fill=shirt + (255,))
    d.line([P2(180, 152), P2(180, 262)], fill=shade(shirt, 0.86) + (255,),
           width=int(4 * K))
    d.rectangle(B(166, 112, 194, 152), fill=shade(skin, 0.90) + (255,))
    for sh, hd in (((138, 162), hand_l), ((222, 162), hand_r)):
        ex = sh[0] + (hd[0] - sh[0]) * 0.55
        ey = sh[1] + (hd[1] - sh[1]) * 0.55
        d.line([P2(*sh), P2(ex, ey)], fill=shirt + (255,), width=int(24 * K))
        d.line([P2(ex, ey), P2(*hd)], fill=skin + (255,), width=int(19 * K))
        d.ellipse(B(hd[0] - 13, hd[1] - 13, hd[0] + 13, hd[1] + 13),
                  fill=skin + (255,))
    hy = head_dy
    d.ellipse(B(130, 20 + hy, 230, 116 + hy), fill=hair + (255,))
    d.ellipse(B(138, 50 + hy, 222, 148 + hy), fill=skin + (255,))
    d.ellipse(B(126, 88 + hy, 142, 110 + hy), fill=shade(skin, 0.92) + (255,))
    d.ellipse(B(218, 88 + hy, 234, 110 + hy), fill=shade(skin, 0.92) + (255,))
    if eyes > 0.5:
        d.ellipse(B(160, 88 + hy, 172, 100 + hy), fill=DARK + (255,))
        d.ellipse(B(188, 88 + hy, 200, 100 + hy), fill=DARK + (255,))
    else:
        d.line([P2(160, 95 + hy), P2(172, 95 + hy)], fill=DARK + (255,),
               width=int(5 * K))
        d.line([P2(188, 95 + hy), P2(200, 95 + hy)], fill=DARK + (255,),
               width=int(5 * K))
    by = -5 if smile > 0.5 else 0
    d.line([P2(156, 77 + hy + by), P2(176, 77 + hy + by)], fill=shade(hair, 0.85) + (255,),
           width=int(5 * K))
    d.line([P2(184, 77 + hy + by), P2(204, 77 + hy + by)], fill=shade(hair, 0.85) + (255,),
           width=int(5 * K))
    if moustache > 0.5:
        d.ellipse(B(150, 105 + hy, 180, 118 + hy), fill=(240, 236, 226, 255))
        d.ellipse(B(180, 105 + hy, 210, 118 + hy), fill=(240, 236, 226, 255))
    if smile > 0.35:
        d.arc(B(156, 110 + hy, 204, 150 + hy), 20, 160, fill=(96, 40, 36, 255),
              width=int(7 * K))
    else:
        d.line([P2(164, 132 + hy), P2(196, 132 + hy)], fill=(96, 40, 36, 255),
               width=int(6 * K))
    return c.resize((w, h), Image.LANCZOS)


def put(img, sp, cx, bottom):
    img.alpha_composite(sp, (int(cx - sp.width / 2), int(bottom - sp.height)))


# --------------------------------------------------------- the moving bits
def flower(d, x, y, s, bloom, sway, col):
    """one path-side flower: stem, two leaves, a six-petal blossom that opens
    with `bloom` (0 = closed bud)."""
    topx = x + sway * 7 * s
    topy = y - 170 * s
    d.line((x, y, topx, topy), fill=LEAF_D, width=max(3, int(7 * s)))
    leaf_shape(d, x + 26 * s, y - 66 * s, 30 * s, 12 * s, 0.95, LEAF)
    leaf_shape(d, x - 24 * s, y - 100 * s, 26 * s, 11 * s, -0.95, LEAF)
    if bloom <= 0.02:
        d.ellipse((topx - 8 * s, topy - 14 * s, topx + 8 * s, topy + 10 * s), fill=LEAF)
        return
    r = 36 * s * bloom
    for k in range(6):
        a = k * math.tau / 6 + 0.32
        cx = topx + math.cos(a) * r * 0.70
        cy = topy + math.sin(a) * r * 0.70
        d.ellipse((cx - r * 0.64, cy - r * 0.64, cx + r * 0.64, cy + r * 0.64), fill=col)
    d.ellipse((topx - r * 0.44, topy - r * 0.44, topx + r * 0.44, topy + r * 0.44),
              fill=(255, 236, 156))


def pot(d, cx, cy, s, anchor, cracked=False):
    """a clay water pot hanging on a rope; the cracked one carries a dark
    zig-zag crack and a leak hole at its foot."""
    d.line((anchor[0], anchor[1], cx, cy - 96 * s), fill=(122, 92, 58),
           width=max(2, int(5 * s)))
    d.ellipse((cx - 66 * s, cy - 72 * s, cx + 66 * s, cy + 74 * s), fill=TERRA)
    d.ellipse((cx - 66 * s, cy + 16 * s, cx + 66 * s, cy + 74 * s), fill=shade(TERRA, 0.80))
    d.rounded_rectangle((cx - 48 * s, cy - 98 * s, cx + 48 * s, cy - 62 * s),
                        radius=int(15 * s), fill=TERRA_D)
    d.rounded_rectangle((cx - 40 * s, cy - 94 * s, cx + 40 * s, cy - 76 * s),
                        radius=int(9 * s), fill=shade(TERRA, 1.18))
    d.arc((cx - 44 * s, cy - 44 * s, cx + 16 * s, cy + 44 * s), 100, 200,
          fill=shade(TERRA, 1.38), width=max(3, int(7 * s)))
    if cracked:
        pts = [(cx + 20 * s, cy - 58 * s), (cx + 4 * s, cy - 24 * s),
               (cx + 24 * s, cy + 4 * s), (cx + 6 * s, cy + 36 * s),
               (cx + 20 * s, cy + 62 * s)]
        d.line(pts, fill=shade(TERRA_D, 0.68), width=max(3, int(6 * s)), joint="curve")
        d.ellipse((cx + 4 * s, cy + 40 * s, cx + 24 * s, cy + 64 * s),
                  fill=shade(TERRA_D, 0.60))


def drips(img, t, x, y0, y1, n=4):
    """water falling from the crack down to the path, with a splash ring and
    the wet patch it leaves."""
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse((x - 66, y1 - 18, x + 66, y1 + 20), fill=WATER_D + (78,))
    for k in range(n):
        p = (t * 1.15 + k / n) % 1.0
        y = y0 + (y1 - y0) * (0.9 * p * p + 0.1 * p)
        al = int(235 * min(1.0, (1 - p) * 4))
        r = 6 - 2 * p
        d.ellipse((x - r, y - r * 1.9, x + r, y + r * 1.9), fill=WATER + (al,))
        d.ellipse((x - r * 0.4, y - r * 1.2, x + r * 0.4, y + r * 0.4),
                  fill=(240, 250, 255, al))
    p = (t * 1.15) % 1.0
    rr = 8 + 26 * p
    d.ellipse((x - rr, y1 - rr * 0.34, x + rr, y1 + rr * 0.34),
              outline=WATER + (int(170 * (1 - p)),), width=4)


def petals(img, t, n=5):
    """a few loose petals drifting down from the flower row (below the caption)."""
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(n):
        p = (t * 0.16 + k * 0.19) % 1.0
        x = 640 + (k * 63) % 360 + math.sin(t * 1.4 + k) * 40 - p * 90
        y = 1200 + p * 700
        col = FLOWER_COLS[k % len(FLOWER_COLS)]
        w = 11 + (k % 3) * 3
        leaf_shape(d, x, y, w, w * 0.42,
                   math.sin(t * 1.1 + k) * 0.9 + 0.4, col + (168,))


def butterflies(img, t, n=2):
    """two butterflies over the flowers, wings flapping."""
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(n):
        cx = 700 + k * 130 + math.sin(t * 1.1 + k * 2.0) * 70
        cy = 1300 + k * 150 + math.sin(t * 2.3 + k) * 46
        w = 13 + 3 * math.sin(t * 14 + k)
        col = FLOWER_COLS[(k + 1) % len(FLOWER_COLS)]
        d.ellipse((cx - 20, cy - w, cx - 2, cy + w), fill=col + (215,))
        d.ellipse((cx + 2, cy - w, cx + 20, cy + w), fill=col + (215,))
        d.line((cx, cy - 6, cx, cy + 8), fill=DARK + (200,), width=3)


def sky_birds(img, t, n=3):
    """filled bird silhouettes crossing the golden sky, kept below the caption."""
    d = ImageDraw.Draw(img, "RGBA")
    col = shade(HILL2, 0.62)
    for k in range(n):
        x = ((t * (58 + k * 13) + k * 360) % (W + 340)) - 170
        y = 636 + k * 52 + math.sin(t * 1.6 + k) * 9
        w = 30 + k * 5
        lift = 11 + 5 * math.sin(t * 8.0 + k * 1.7)
        d.polygon([(x - w, y - lift), (x - w * 0.34, y - lift * 0.30), (x, y + 3),
                   (x - w * 0.44, y - lift * 0.30 + 9)], fill=col + (225,))
        d.polygon([(x + w, y - lift), (x + w * 0.34, y - lift * 0.30), (x, y + 3),
                   (x + w * 0.44, y - lift * 0.30 + 9)], fill=col + (225,))


def sparkles(img, t, cx, cy, n=7, r0=44, r1=150):
    """warm specks rising round the flowers as they open."""
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(n):
        p = ((t * 0.42) + k / n) % 1.0
        a = math.radians(k * 51 + 12)
        rr = r0 + (r1 - r0) * p
        x = cx + math.cos(a) * rr
        y = cy - math.sin(a) * rr * 1.25 - p * 26
        al = int(210 * (1 - p) * min(1.0, p * 5))
        if al > 4:
            d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(255, 236, 170, al))
            d.line((x - 9, y, x + 9, y), fill=(255, 236, 170, al // 2), width=2)
            d.line((x, y - 9, x, y + 9), fill=(255, 236, 170, al // 2), width=2)


# ------------------------------------------------------------------ text
def hook_layer(lines, size=96):
    s = fit_size(lines, DISP, size, 800)
    return layer_from_lines(lines, DISP, s, TEXT_FILL, stroke=8, stroke_fill=TEXT_STROKE)


def line_layer(lines, size=72, fill=None):
    s = fit_size(lines, TAM_B, size, 780)
    return layer_from_lines(lines, TAM_B, s, fill or TEXT_FILL, stroke=7,
                            stroke_fill=TEXT_STROKE)


def latin_layer(lines, size=64, fill=None, path=LAT_B):
    s = fit_size(lines, path, size, 760)
    return layer_from_lines(lines, path, s, fill or TEXT_FILL, stroke=6,
                            stroke_fill=TEXT_STROKE)


def centered(img, layer, y, dy=0, alpha=1.0):
    if alpha < 0.99:
        layer = layer.copy()
        al = layer.getchannel("A").point(lambda v: int(v * alpha))
        layer.putalpha(al)
    img.alpha_composite(layer, (int((W - layer.width) / 2), int(y + dy)))


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3



# --------------------------------------------------------------- the Short
TEXT = {
    "b1": ["ஓட்டைப் பானை!", "அது என்ன சொல்லுது?"],
    "b2": ["தினமும் பாதி நீர்", "வழியில் சிந்திப் போகுது"],
    "b3": ["அந்த வழியெல்லாம்", "பூக்கள் பூத்திருக்கு!"],
    "b4": ["உன் குறையே", "உன் சிறப்பாகும்!"],
    "b5": ["New Shorts daily on YouTube"],
}

L = {
    "hook": hook_layer(TEXT["b1"], 88),
    "b2": line_layer(TEXT["b2"], 72),
    "b3": line_layer(TEXT["b3"], 72),
    "b4": line_layer(TEXT["b4"], 86, fill=ACCENT),
    "end1": latin_layer(["New Shorts daily on YouTube"], 62),
    "end2": latin_layer(["@bossbaby449"], 62, fill=ACCENT),
    "end3": latin_layer(["Follow on Instagram"], 52),
    "end4": latin_layer(["@bossbaby25567"], 58, fill=ACCENT),
    "end5": line_layer(["தினமும் புதிய கதைகள்"], 54, fill=SOFT),
}


def pill(img, cx, cy, w, h, txt, size=54, k=1.0, grow=0.0):
    """red SUBSCRIBE pill"""
    ww, hh = int(w * k), int(h * k)
    if ww < 10 or hh < 10:
        return
    lay = Image.new("RGBA", (ww + 20, hh + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((10, 10, 10 + ww, 10 + hh), radius=hh // 2, fill=RED_PILL + (255,))
    d.rounded_rectangle((10 + 6, 10 + 6, 10 + ww - 6, 10 + hh - 6), radius=hh // 2,
                        outline=(255, 120, 110, 255), width=4)
    f = F(LAT_B, int(size * k))
    tw = text_w(txt, f)
    d.text((10 + (ww - tw) // 2 - f.getbbox(txt)[0],
            10 + (hh - (f.getbbox(txt)[3] - f.getbbox(txt)[1])) // 2 - f.getbbox(txt)[1]),
           txt, font=f, fill=WHITE + (255,))
    img.alpha_composite(lay, (int(cx - lay.width / 2), int(cy - lay.height / 2)))


BG = {}
VEIL_END = (Image.new("RGBA", (W, H), (252, 236, 200, 208)) if TEXT_INK
            else Image.new("RGBA", (W, H), (6, 10, 28, 176)))


def build_bgs():
    BG["wide"] = golden_bg()
    build_cloud_layer()

# ------------------------------------------------------- the paper finish
# A fine paper tooth + a soft vignette over the finished frame (own numpy code,
# the grainy picture-book idea - cloveric/claude-drawing-skill, MIT). It takes
# the digital smoothness off the flat fills so the picture reads like a print.
_GRAIN = None
_VIG = None


def build_look():
    global _GRAIN, _VIG
    rnd = np.random.default_rng(20261231)
    n1 = rnd.normal(0, 1.0, (H, W)).astype(np.float32)
    small = rnd.normal(0, 1.0, (H // 3, W // 3)).astype(np.float32)
    n2 = np.asarray(Image.fromarray(small).resize((W, H), Image.BILINEAR), np.float32)
    g = 0.62 * n1 + 0.55 * n2
    g /= (g.std() or 1.0)
    _GRAIN = np.clip(g * 5.0, -12, 12).astype(np.int16)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    _VIG = np.clip(1.0 - 0.30 * np.clip(r - 0.55, 0, 1) ** 1.3, 0.82, 1.0).astype(np.float32)


def paper_finish(img):
    if _GRAIN is None:
        build_look()
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    arr = arr * _VIG[..., None] + _GRAIN[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


GRIP_X = int(FARM_X + 78 * FARM_S)
GRIP_Y = int(FARM_BOT - 470 * FARM_S + 150 * FARM_S)
DRIP_X = POT_R[0] + 20
DRIP_Y0 = POT_R[1] + 70
DRIP_Y1 = 1848


def draw_farmer(img, t, bob, smile):
    blink = 0.0 if (t % 2.7) < 0.10 else 1.0
    sp = figure(FARM_S, shirt=(198, 96, 68), dhoti=(244, 232, 206),
                dhoti_b=(150, 62, 66), hair=(30, 22, 28), moustache=1.0,
                smile=smile, eyes=blink, head_dy=3 * math.sin(t * 2.0),
                hand_l=(110, 306), hand_r=(258, 150))
    put(img, sp, FARM_X, FARM_BOT + bob)


def frame(i):
    t = i / FPS
    img = BG["wide"].copy()
    draw_clouds(img, t, 15)                    # golden-hour clouds drift
    sky_birds(img, t)                          # filled bird silhouettes
    add_glow(img, GLOW_S, SUN_POS[0], SUN_POS[1], 0.20 + 0.03 * math.sin(t * 1.1))

    # how far the flowers have opened (they bloom through beat 3)
    if t < BEAT_T[2][0]:
        bloom_t = -1.0
    elif t < BEAT_T[3][0]:
        bloom_t = t - BEAT_T[2][0]
    else:
        bloom_t = 9.0

    walk = 1.0 if BEAT_T[1][0] <= t < BEAT_T[2][0] else 0.0
    bob = 5.0 * math.sin(t * 5.4) * walk + 2.0 * math.sin(t * 1.9)
    smile = 0.15 if t < BEAT_T[3][0] else 1.0

    d = ImageDraw.Draw(img, "RGBA")
    for k, (fx, fy, fs) in enumerate(FLOWERS):
        if bloom_t < 0:
            b = 0.0
        else:
            b = ease_out(max(0.0, min(1.0, (bloom_t - 0.12 * k) / 0.9)))
        flower(d, fx, fy, fs, b, math.sin(t * 1.5 + k * 0.8),
               FLOWER_COLS[k % len(FLOWER_COLS)])

    petals(img, t)
    if bloom_t > 0.6:
        butterflies(img, t)

    draw_farmer(img, t, bob, smile)

    # the bamboo pole across his shoulder, the two clay pots hung from it
    d = ImageDraw.Draw(img, "RGBA")
    d.line((POLE_L[0], POLE_L[1] + bob, POLE_R[0], POLE_R[1] + bob), fill=BAMBOO, width=13)
    d.line((POLE_L[0], POLE_L[1] + bob + 6, POLE_R[0], POLE_R[1] + bob + 6),
           fill=BAMBOO_D, width=5)
    for k in range(1, 6):
        nx = POLE_L[0] + (POLE_R[0] - POLE_L[0]) * k / 6
        ny = POLE_L[1] + (POLE_R[1] - POLE_L[1]) * k / 6 + bob
        d.line((nx - 3, ny - 8, nx + 3, ny + 8), fill=BAMBOO_D, width=4)
    pot(d, POT_L[0], POT_L[1] + bob, 1.0, (POLE_L[0] + 16, POLE_L[1] + bob))
    pot(d, POT_R[0], POT_R[1] + bob, 1.0, (POLE_R[0] - 16, POLE_R[1] + bob), cracked=True)
    d.ellipse((GRIP_X - 15, GRIP_Y - 15 + bob, GRIP_X + 15, GRIP_Y + 15 + bob), fill=SKIN)
    drips(img, t, DRIP_X, DRIP_Y0 + bob, DRIP_Y1)

    if t < BEAT_T[1][0]:                       # 1 hook - the cracked pot drips
        img = camera(boil(img, i), t)
        centered(img, L["hook"], TEXT_AT)      # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                     # 2 setup - he walks home, water spills
        tl = t - BEAT_T[1][0]
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b2"], TEXT_AT + 10, tl)

    elif t < BEAT_T[3][0]:                     # 3 turn - the flowers along the path bloom
        tl = t - BEAT_T[2][0]
        sparkles(img, t, 760, 1560, n=7)
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b3"], TEXT_AT + 10, tl)

    elif t < BEAT_T[4][0]:                     # 4 moral - the farmer smiles
        tl = t - BEAT_T[3][0]
        add_glow(img, GLOW_L, 760, 1520, 0.10 + 0.03 * math.sin(t * 2.0))
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b4"], TEXT_AT + 30, tl)

    else:                                       # 5 end card
        tl = t - BEAT_T[4][0]
        img.alpha_composite(VEIL_END)           # the path stays, veiled, behind the card
        if TEXT_INK:
            img.alpha_composite(scrim_layer(820, 744, r=46, a=226, col=(250, 238, 212)), (90, 140))
        else:
            img.alpha_composite(scrim_layer(820, 744, r=46, a=96), (90, 140))
        img = fade_in(camera(boil(img, i), t), tl, dur=0.20)
        e = ease_out(tl / 0.35)
        centered(img, L["end1"], 205, dy=int(30 * (1 - e)), alpha=e)
        e2 = ease_out((tl - 0.25) / 0.30)
        if e2 > 0:
            k = 0.9 + 0.1 * e2 + 0.02 * math.sin(tl * 5.0) * e2
            pill(img, 540, 365, 560, 132, "SUBSCRIBE", size=54, k=k)
        e3 = ease_out((tl - 0.55) / 0.30)
        if e3 > 0:
            centered(img, L["end2"], 465, dy=int(24 * (1 - e3)), alpha=e3)
        e4 = ease_out((tl - 0.80) / 0.30)
        if e4 > 0:
            centered(img, L["end3"], 585, dy=int(24 * (1 - e4)), alpha=e4)
            centered(img, L["end4"], 661, dy=int(24 * (1 - e4)), alpha=e4)
        e5 = ease_out((tl - 1.05) / 0.30)
        if e5 > 0:
            centered(img, L["end5"], 772, dy=int(24 * (1 - e5)), alpha=e5)

    return paper_finish(img)



def render_frames(a=0, b=NF):
    OUT.joinpath("frames").mkdir(parents=True, exist_ok=True)
    for i in range(a, b):
        frame(i).save(OUT / "frames" / f"{i:04d}.png")
        if i % 60 == 0:
            print("frame", i, flush=True)


def boil_fields():
    """four low-frequency 1-px displacement fields, cycled every third frame:
    the hand-drawn 'line boil' that keeps the drawing alive between beats."""
    rnd = np.random.default_rng(4242)
    out = []
    for _ in range(4):
        fy = rnd.normal(0, 1.0, (20, 12))
        fx = rnd.normal(0, 1.0, (20, 12))
        ys = np.linspace(0, 19, H)
        xs = np.linspace(0, 11, W)
        y0 = np.floor(ys).astype(int)
        x0 = np.floor(xs).astype(int)
        y1 = np.minimum(y0 + 1, 19)
        x1 = np.minimum(x0 + 1, 11)
        wy = (ys - y0)[:, None]
        wx = (xs - x0)[None, :]
        dy = ((fy[y0][:, x0] * (1 - wx) + fy[y0][:, x1] * wx) * (1 - wy)
              + (fy[y1][:, x0] * (1 - wx) + fy[y1][:, x1] * wx) * wy)
        dx = ((fx[y0][:, x0] * (1 - wx) + fx[y0][:, x1] * wx) * (1 - wy)
              + (fx[y1][:, x0] * (1 - wx) + fx[y1][:, x1] * wx) * wy)
        yy = np.clip(np.arange(H)[:, None] + np.round(dy * 1.9).astype(np.int32), 0, H - 1)
        xx = np.clip(np.arange(W)[None, :] + np.round(dx * 1.9).astype(np.int32), 0, W - 1)
        out.append((yy * W + xx).astype(np.int32).ravel())
    return out


BOIL_IDX = None


def boil(img, i):
    global BOIL_IDX
    if BOIL_IDX is None:
        BOIL_IDX = boil_fields()
    arr = np.asarray(img.convert("RGBA"))
    flat = arr.reshape(-1, 4)[BOIL_IDX[(i // 3) % 4]]
    return Image.fromarray(flat.reshape(H, W, 4), "RGBA")



MUSIC_GAIN = 0.10       # the bed sits about -20 dB under the voice (by RMS)


def music_bed(n, sr):
    """a soft bed under the voice: a warm Sa-Pa pad and a quiet bell every few seconds"""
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
    y /= (np.sqrt((y ** 2).mean()) or 1.0)      # rms 1.0, so the mix gain is a real dB ratio
    y = np.clip(y, -2.5, 2.5)                   # keep the bell peaks from jumping out
    fi, fo = int(0.9 * sr), int(2.2 * sr)
    y[:fi] *= np.linspace(0, 1, fi)
    y[-fo:] *= np.linspace(1, 0, fo)
    return y


def build_audio():
    """one clip per beat, placed at its beat start, padded to exactly 20.0 s"""
    durs = json.load(open(OUT / "beat_durs.json"))
    sr = None
    track = None
    for k, (name, at) in enumerate(zip(["b1", "b2", "b3", "b4", "b5"], VO_AT)):
        w = wave.open(str(OUT / f"{name}.wav"))
        sr = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
        if track is None:
            track = np.zeros(int(sr * DUR), np.float32)
        st = int(at * sr)
        en = min(len(track), st + len(data))
        track[st:en] += data[: en - st]
        print(f"  voice {name}: {len(data)/sr:.2f}s at {at:.2f}s -> {at + len(data)/sr:.2f}s")
    # 5 ms fades to avoid clicks
    fade = int(sr * 0.005)
    for name, at in zip(["b1", "b2", "b3", "b4", "b5"], VO_AT):
        st = int(at * sr)
        track[st:st + fade] *= np.linspace(0, 1, fade)
    peak = np.max(np.abs(track)) or 1.0
    vrms = float(np.sqrt((track ** 2).mean())) or 1.0
    track = track / peak * 0.89 * 32767.0
    bed = music_bed(len(track), sr)                      # rms 1.0
    track = track + bed * (vrms / peak) * 0.89 * 32767.0 * MUSIC_GAIN
    track = np.clip(track, -32767, 32767)
    w = wave.open(str(OUT / "vo.wav"), "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(track.astype(np.int16).tobytes()); w.close()
    print("vo.wav", len(track) / sr, "s")


def encode():
    vo = OUT / "vo.wav"
    norm = OUT / "vo_norm.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vo),
                    "-af", "loudnorm=I=-13:TP=-1.5:LRA=11", "-ar", "44100",
                    "-ac", "2", str(norm)], check=True)
    mp4 = OUT / "story_short.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                    "-framerate", str(FPS), "-i", str(OUT / "frames" / "%04d.png"),
                    "-i", str(norm),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "19",
                    "-profile:v", "high", "-pix_fmt", "yuv420p",
                    "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
                    "-t", str(DUR), "-movflags", "+faststart", str(mp4)], check=True)
    print("wrote", mp4)



# --------------------------------------------------------------- the voice
# The 5 spoken Tamil lines (one per beat). The daily run rewrites this list
# together with TEXT above. `python3 render_story.py voice` synthesises
# out/b1..b5.wav with the local indic-tiny-tts model (CC-BY 4.0, CPU).
VO = [
    "ஓட்டைப் பானை! அது என்ன சொல்லுது?",
    "தினமும் பாதி நீர் வழியில் சிந்திப் போகுது.",
    "ஆனா அந்த வழியெல்லாம் பூக்கள் பூத்திருக்கு!",
    "உன் குறையே உன் சிறப்பாகும்.",
    "தினமும் புதிய கதை. சப்ஸ்கிரைப் பண்ணுங்கள்!",
]


def voice():
    d = os.environ.get("HF_TTS_DIR", "hf-tts")
    if d not in sys.path:
        sys.path.insert(0, d)
    from indic_tiny_tts import TinyTTSOnnx
    tts = TinyTTSOnnx.from_pretrained(d, threads=4)
    OUT.mkdir(parents=True, exist_ok=True)
    durs = {}
    for k, txt in enumerate(VO, 1):
        wav = tts.synthesize(txt, voice="male", speed=1.0)
        tts.save_wav(wav, str(OUT / f"b{k}.wav"))
        durs[f"b{k}"] = round(len(wav) / tts.sample_rate, 3)
        print("b%d %.2f s  %s" % (k, durs[f"b{k}"], txt[:40]), flush=True)
    json.dump(durs, open(OUT / "beat_durs.json", "w"))
    print("voice done")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "frames"
    if cmd == "frames":
        build_bgs()
        a = int(sys.argv[2]) if len(sys.argv) > 2 else 0
        b = int(sys.argv[3]) if len(sys.argv) > 3 else NF
        render_frames(a, b)
    elif cmd == "still":
        build_bgs()
        OUT.joinpath("still").mkdir(parents=True, exist_ok=True)
        for tt in [float(x) for x in sys.argv[2:]]:
            frame(int(round(tt * FPS))).save(OUT / "still" / f"t{tt:05.2f}.png")
            print("still", tt, "palette", PALETTE)
    elif cmd == "voice":
        voice()
    elif cmd == "audio":
        build_audio()
    elif cmd == "encode":
        encode()


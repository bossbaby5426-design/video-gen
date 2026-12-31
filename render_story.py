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

PALETTE = os.environ.get("STORY_PALETTE", "night")   # dawn | day | golden | dusk | night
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
    dusk_flies(img, t)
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


def grass_tuft(d, x, y, s, col):
    for dx, dy in ((-10, 0), (0, -6), (11, 0)):
        d.line(S(x + dx, y, x + dx * 1.5 + dx, y - (26 + dy) * s), fill=col,
               width=int(5 * SS))

# --------------------------------------------- the lighthouse on the night coast
# Story: "கலங்கரை விளக்கு" - the lighthouse keeper. One night three people came
# to his door asking for lamp oil - an old man, a traveller, an old woman. He
# gave from the lighthouse's own oil. The barrel ran dry, the lamp went out and
# a ship lost its way on the rocks. Moral: never forget your first duty.
#
# Night light: a small moon top-left, a star field, the sea filling the lower
# half with the moon's path on it, a stone cliff in the lower right with the
# keeper's hut and the tall banded lighthouse whose two beams sweep the sky.

SEA_Y = 1120
SEA_TOP = (30, 46, 92)
SEA_BOT = (9, 15, 40)
MOON_X, MOON_Y, MOON_R = 152, 208, 62
LAMP_X, LAMP_Y = 902, 766
CLIFF = [(430, 1920), (470, 1600), (520, 1500), (560, 1470), (760, 1452),
         (900, 1432), (1080, 1384), (1080, 1920)]
MOON_GLOW = glow_sprite(300, (206, 216, 255), 2.6)
CLIFF_FACE = (34, 38, 68)
CLIFF_LIT = (62, 66, 104)
CREAM_T = (206, 194, 170)
MAROON_T = (146, 50, 56)
HUT_X0, HUT_X1, HUT_BASE = 592, 726, 1466
DOOR_X = 664
BARREL_X, BARREL_BASE = 802, 1478
KEEPER_X, KEEPER_BASE = 748, 1496
ROCK = (402, 1460)

# the star field: kept off the caption block (y 270-600) and off the moon
STARS = [p for p in star_field(19, 84, 1090)
         if not (p[1] > 262 and p[1] < 610) and
         (p[0] - MOON_X) ** 2 + (p[1] - MOON_Y) ** 2 > (MOON_R + 26) ** 2]

# ------------------------------------------------------------------ the sea
RND = random.Random(4417)
WAVES = [(RND.uniform(0, W), RND.uniform(SEA_Y + 18, H - 40),
          RND.uniform(26, 92), RND.uniform(0.5, 1.6)) for _ in range(70)]
MOONPATH = [(RND.uniform(-1, 1), RND.uniform(SEA_Y + 12, 1520),
             RND.uniform(14, 46), RND.uniform(0, 6.28)) for _ in range(44)]


def sea_glitter(img, t, k=1.0):
    """the moon's path and the slow wave strokes on the water"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i, (x, y, w, sp) in enumerate(WAVES):
        xx = (x + t * 16 * sp) % (W + 120) - 60
        a = int(26 + 22 * math.sin(t * 1.3 * sp + i))
        d.line((xx, y, xx + w, y), fill=(120, 150, 214, max(0, a)), width=3)
    for i, (u, y, w, ph) in enumerate(MOONPATH):
        p = (y - SEA_Y) / (1520 - SEA_Y)
        cx = MOON_X + u * (30 + 190 * p)
        a = (0.35 + 0.65 * abs(math.sin(t * 1.9 + ph))) * (1 - 0.5 * p) * k
        ww = w * (0.5 + 0.9 * p)
        d.line((cx - ww, y, cx + ww, y), fill=(255, 240, 196, int(110 * a)), width=4)
    img.alpha_composite(lay)


# ------------------------------------------------------------- the lighthouse
def tower_poly(y0, y1):
    """the tower's half-width at a given height (tapered)"""
    p = (y1 - 830) / (1420 - 830)
    return 86 - 24 * p, 56 - 18 * p


def lighthouse(d):
    # plinth
    d.rounded_rectangle(S(806, 1392, 998, 1440), radius=10 * SS, fill=shade(CLIFF_LIT, 1.25))
    # the tower: three cream bands and two maroon ones, tapering upward
    ys = [1420, 1310, 1200, 1090, 980, 870, 830]
    for i in range(len(ys) - 1):
        ya, yb = ys[i], ys[i + 1]
        wb = 86 - (1420 - ya) * 30 / 590.0
        wt = 86 - (1420 - yb) * 30 / 590.0
        col = MAROON_T if i % 2 else CREAM_T
        d.polygon(S(902 - wb, ya, 902 + wb, ya, 902 + wt, yb, 902 - wt, yb), fill=col)
        # a soft shadow down the left flank so the tower reads round
        d.polygon(S(902 - wb, ya, 902 - wb * 0.35, ya, 902 - wt * 0.35, yb, 902 - wt, yb),
                  fill=shade(col, 0.72))
    # gallery deck
    d.rectangle(S(828, 812, 976, 836), fill=(74, 68, 74))
    d.rectangle(S(836, 806, 968, 814), fill=(120, 110, 108))
    for k in range(9):
        x = 840 + k * 16
        d.line(S(x, 786, x, 812), fill=(150, 140, 132), width=int(4 * SS))
    d.line(S(834, 786, 970, 786), fill=(150, 140, 132), width=int(4 * SS))
    # lantern room frame (the glass is lit per frame)
    d.rectangle(S(858, 700, 946, 812), fill=(34, 38, 62))
    for k in range(4):
        x = 858 + k * 22
        d.line(S(x, 700, x, 812), fill=(86, 82, 78), width=int(4 * SS))
    d.line(S(858, 700, 946, 700), fill=(86, 82, 78), width=int(4 * SS))
    # roof + finial
    d.polygon(S(850, 700, 902, 636, 954, 700), fill=(104, 40, 46))
    d.polygon(S(850, 700, 902, 636, 902, 700), fill=(140, 56, 62))
    d.ellipse(S(894, 618, 910, 634), fill=(190, 168, 110))
    d.line(S(902, 606, 902, 624), fill=(170, 160, 150), width=int(4 * SS))


def hut(d):
    # wall
    d.rectangle(S(HUT_X0, 1300, HUT_X1, HUT_BASE), fill=HUT_WALL)
    d.rectangle(S(HUT_X0, 1300, HUT_X0 + 14, HUT_BASE), fill=shade(HUT_WALL, 0.72))
    # roof: thatch
    d.polygon(S(HUT_X0 - 26, 1306, (HUT_X0 + HUT_X1) // 2, 1208, HUT_X1 + 26, 1306),
              fill=HUT_ROOF)
    d.polygon(S(HUT_X0 - 26, 1306, (HUT_X0 + HUT_X1) // 2, 1208,
                (HUT_X0 + HUT_X1) // 2, 1306), fill=shade(HUT_ROOF, 0.78))
    d.line(S(HUT_X0 - 26, 1306, HUT_X1 + 26, 1306), fill=shade(HUT_ROOF, 0.62),
           width=int(7 * SS))
    # door (lit)
    d.rounded_rectangle(S(DOOR_X - 34, 1356, DOOR_X + 34, HUT_BASE), radius=16 * SS,
                        fill=DOOR_LIT)
    d.rectangle(S(DOOR_X - 34, 1356, DOOR_X - 26, HUT_BASE), fill=shade(DOOR_LIT, 0.80))
    # window
    d.rounded_rectangle(S(HUT_X0 + 18, 1330, HUT_X0 + 74, 1384), radius=8 * SS,
                        fill=WIN_LIT)
    d.line(S(HUT_X0 + 46, 1330, HUT_X0 + 46, 1384), fill=shade(WIN_LIT, 0.6), width=int(5 * SS))
    d.line(S(HUT_X0 + 18, 1357, HUT_X0 + 74, 1357), fill=shade(WIN_LIT, 0.6), width=int(5 * SS))


def cliff_top_y(x):
    """the cliff's top edge: 1470 at x 560, rising to 1384 at x 1080"""
    if x <= 760:
        return 1470 - (x - 560) * 18 / 200.0
    if x <= 900:
        return 1452 - (x - 760) * 20 / 140.0
    return 1432 - (x - 900) * 48 / 180.0


def cliff(d):
    d.polygon(S(*[c for p in CLIFF for c in p]), fill=CLIFF_FACE)
    # the lit top lip
    top = CLIFF[3:7]
    d.polygon(S(*[c for p in top for c in p]) + S(1080, 1410, 760, 1476, 560, 1492),
              fill=CLIFF_LIT)
    # a few rock facets on the face - brighter on the moonlit side
    rnd = random.Random(31)
    for k in range(8):
        x = 470 + k * 74 + rnd.randint(-20, 20)
        y = 1530 + rnd.randint(0, 300)
        w = 70 + rnd.randint(0, 40)
        h = 90 + rnd.randint(0, 70)
        d.polygon(S(x, y, x + w, y + 26, x + w * 0.62, y + h, x + 10, y + h * 0.8),
                  fill=shade(CLIFF_FACE, 1.16))
        d.polygon(S(x, y, x + w, y + 26, x + w * 0.55, y + 34, x + 12, y + 16),
                  fill=shade(CLIFF_FACE, 1.30))
    # grass along the lip so the top edge is not a clean cut
    for k in range(22):
        x = 566 + k * 23
        grass_tuft(d, x, cliff_top_y(x) + 4, 0.55 + (k % 3) * 0.10, shade(CLIFF_LIT, 0.80))
    # a few pebbles
    for k in range(9):
        x = 590 + k * 53
        y = cliff_top_y(x) + 16 + (k % 3) * 9
        d.ellipse(S(x - 9, y - 5, x + 9, y + 5), fill=shade(CLIFF_LIT, 0.66))


def rocks(d):
    x, y = ROCK
    d.polygon(S(x - 62, y + 46, x - 30, y - 22, x + 6, y - 6, x + 34, y + 10, x + 62, y + 46),
              fill=(40, 46, 76))
    d.polygon(S(x - 30, y - 22, x + 6, y - 6, x - 4, y + 30, x - 40, y + 24),
              fill=(66, 74, 108))


def light_bg():
    im, d = new_art()
    celestial(d, MOON_X, MOON_Y, MOON_R)
    # a far dark headland on the left horizon
    d.polygon(S(0, SEA_Y, 0, 1046, 96, 1012, 214, 1044, 330, 1076, 400, SEA_Y),
              fill=shade(HILL2, 0.72))
    # sea
    for y in range(SEA_Y, H):
        p = (y - SEA_Y) / (H - SEA_Y)
        col = tuple(int(SEA_TOP[i] * (1 - p) ** 1.25 + SEA_BOT[i] * (1 - (1 - p) ** 1.25))
                    for i in range(3))
        d.rectangle((0, y * SS, W * SS, (y + 1) * SS + 1), fill=col)
    d.rectangle((0, SEA_Y * SS, W * SS, (SEA_Y + 5) * SS), fill=(58, 78, 128))
    rocks(d)
    cliff(d)
    hut(d)
    lighthouse(d)
    return done(im)


# ------------------------------------------------------------ per-frame pieces
BEAM_L = 980
BEAM_CV = 2000          # the square canvas the beam is rotated on
BEAM_SPRITE = None


def make_beam_sprite():
    L, half = BEAM_L, 0.085
    hb = int(2 * L * math.tan(half)) + 40
    yy, xx = np.mgrid[0:hb, 0:L].astype(np.float32)
    dx = xx
    dy = yy - hb / 2
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.abs(np.arctan2(dy, dx))
    a = np.clip(1 - ang / half, 0, 1) ** 1.7 * np.clip(1 - r / L, 0, 1) ** 1.4
    arr = np.zeros((hb, L, 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = 255, 230, 158
    arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def beam(img, t, k):
    """two opposite beams from the lantern, slowly sweeping; k = lamp strength"""
    global BEAM_SPRITE
    if k <= 0.03:
        return
    if BEAM_SPRITE is None:
        BEAM_SPRITE = make_beam_sprite()
    cv = Image.new("RGBA", (BEAM_CV, BEAM_CV), (0, 0, 0, 0))
    cv.alpha_composite(BEAM_SPRITE, (BEAM_CV // 2, BEAM_CV // 2 - BEAM_SPRITE.height // 2))
    for off in (0.0, 180.0):
        ang = 16.0 + t * 52.0 + off          # degrees, clockwise on screen
        rot = cv.rotate(-ang, resample=Image.BILINEAR, center=(BEAM_CV // 2, BEAM_CV // 2))
        if k < 0.99:
            rot.putalpha(rot.getchannel("A").point(lambda v: int(v * k)))
        img.alpha_composite(rot, (int(LAMP_X - BEAM_CV // 2), int(LAMP_Y - BEAM_CV // 2)))


def lantern(img, t, k):
    """the glass, the glow and the lit room"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if k > 0.05:
        c = tuple(int(40 + (255 - 40) * k) for _ in range(3))
        d.rectangle((862, 704, 942, 808), fill=(int(70 + 185 * k), int(76 + 150 * k),
                                                int(96 + 60 * k), 255))
        d.rectangle((880, 716, 924, 800), fill=(255, int(214 + 20 * k), int(120 + 60 * k), 255))
    else:
        d.rectangle((862, 704, 942, 808), fill=(30, 36, 62, 255))
    for kk in range(4):
        x = 858 + kk * 22
        d.line((x, 700, x, 812), fill=(30, 34, 54, 255), width=5)
    img.alpha_composite(lay)
    if k > 0.05:
        add_glow(img, GLOW_S, LAMP_X, LAMP_Y, 0.42 * k * (0.92 + 0.08 * math.sin(t * 3.1)))
        add_glow(img, GLOW_L, LAMP_X, LAMP_Y, 0.20 * k)
        # the flame itself
        flame(img, LAMP_X, 796, 20, 40, t, seed=1.3, strength=0.6 * k)


def door_light(img, t):
    """the warm spill from the hut door on the ground"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.polygon([(DOOR_X - 34, HUT_BASE), (DOOR_X + 34, HUT_BASE),
               (DOOR_X + 96, HUT_BASE + 62), (DOOR_X - 96, HUT_BASE + 62)],
              fill=(255, 198, 110, 30))
    img.alpha_composite(lay)
    add_glow(img, GLOW_S, DOOR_X, HUT_BASE - 40, 0.16 + 0.03 * math.sin(t * 2.3))


def ship_pos(t):
    """the little ship on the sea: it drifts off its course in beat 3"""
    if t < BEAT_T[2][0]:                     # beats 1-2: sailing on, steady
        p = t / BEAT_T[2][0]
        return 232 + 84 * p, 1296 + 18 * p, 0.0
    if t < BEAT_T[3][0]:                     # beat 3: it loses its way
        p = (t - BEAT_T[2][0]) / (BEAT_T[3][0] - BEAT_T[2][0])
        return 316 + 52 * p, 1314 + 96 * p, -16.0 * max(0.0, p - 0.45) / 0.55
    return 368, 1410, -16.0


def draw_ship(img, t):
    x, y, tilt = ship_pos(t)
    s = 1.0 + 0.55 * (y - 1300) / 100.0
    w, h = 104 * s, 26 * s
    lay = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    cx, cy = 120, 170
    d.polygon([(cx - w / 2, cy), (cx + w / 2, cy), (cx + w * 0.36, cy + h),
               (cx - w * 0.36, cy + h)], fill=(22, 26, 48))
    d.line((cx, cy, cx, cy - 78 * s), fill=(30, 34, 58), width=int(5 * s))
    d.polygon([(cx + 4, cy - 78 * s), (cx + 4, cy - 12 * s), (cx + 54 * s, cy - 12 * s)],
              fill=(52, 58, 92))
    d.polygon([(cx - 4, cy - 64 * s), (cx - 4, cy - 14 * s), (cx - 40 * s, cy - 14 * s)],
              fill=(40, 46, 78))
    d.ellipse((cx - 6, cy - 90 * s, cx + 6, cy - 78 * s), fill=(255, 220, 140))
    if tilt:
        lay = lay.rotate(tilt, resample=Image.BILINEAR, center=(cx, cy))
    img.alpha_composite(lay, (int(x - cx), int(y - cy)))


def splash(img, t):
    """the spray thrown up when the ship strikes the rocks (end of beat 3)"""
    t0 = BEAT_T[2][0] + 4.05
    if t < t0:
        return
    p = min(1.0, (t - t0) / 1.25)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x, y = 398, 1452
    # a foam ring spreading on the water
    rx = 24 + 88 * p
    d.ellipse((x - rx, y - rx * 0.30, x + rx, y + rx * 0.30),
              outline=(206, 224, 255, int(140 * (1 - p))), width=5)
    # droplets thrown up and falling back
    rnd = random.Random(77)
    for k in range(22):
        ang = -2.55 + rnd.random() * 1.70
        sp = 84 + rnd.random() * 150
        dx = math.cos(ang) * sp * p
        dy = math.sin(ang) * sp * p + 230 * p * p
        r = 3.0 + rnd.random() * 5.0 * (1 - 0.6 * p)
        a = int(235 * (1 - p) ** 0.7)
        if a > 8:
            d.ellipse((x + dx - r, y + dy - r, x + dx + r, y + dy + r),
                      fill=(232, 242, 255, a))
    # a low white foam wedge at the hull
    if p < 0.72:
        w = 18 + 62 * p
        d.polygon([(x - w, y - 6), (x, y - 30 - 14 * (1 - p)), (x + w, y - 6), (x, y + 8)],
                  fill=(228, 240, 255, int(205 * (1 - p / 0.72))))
    img.alpha_composite(lay)


def lamp_k(t):
    """how strongly the lighthouse burns at time t"""
    if t < BEAT_T[2][0]:
        return 1.0
    if t < BEAT_T[3][0]:                     # beat 3: the oil runs out
        p = (t - BEAT_T[2][0]) / 2.5
        return max(0.0, 1.0 - p) ** 1.6
    if t < BEAT_T[4][0]:                     # beat 4: the keeper lights it again
        p = (t - BEAT_T[3][0]) / 0.9
        return min(1.0, max(0.0, p)) ** 0.7
    return 1.0


def oil_level(t):
    """the barrel's oil level, 1.0 -> 0.0 across beats 2 and 3"""
    a = BEAT_T[1][0] + 0.5
    b = BEAT_T[2][0] + 1.6
    if t <= a:
        return 0.92
    if t >= b:
        return 0.03
    return 0.92 - 0.89 * (t - a) / (b - a)


def barrel(img, t):
    x, base = BARREL_X, BARREL_BASE
    w, h = 40, 58
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((x - w, base - h, x + w, base), radius=10, fill=(74, 52, 34))
    d.rounded_rectangle((x - w + 5, base - h + 6, x + w - 5, base - 5), radius=8,
                        fill=(40, 30, 22))
    lv = oil_level(t)
    if lv > 0.02:
        top = base - 8 - (h - 16) * lv
        d.rounded_rectangle((x - w + 8, top, x + w - 8, base - 6), radius=6,
                            fill=(196, 150, 52))
        d.rounded_rectangle((x - w + 12, top + 3, x + w - 16, top + 12), radius=4,
                            fill=(240, 206, 110))
    d.line((x - w, base - h + 12, x + w, base - h + 12), fill=(110, 84, 54), width=5)
    img.alpha_composite(lay)


def person(lay, x, base, s=1.0, coat=(46, 58, 96), lower=(198, 186, 162),
           skin=(190, 124, 82), hair=(24, 18, 22), cap=None, stick=False,
           bundle=False, hunch=0.0, arm_up=0.0):
    d = ImageDraw.Draw(lay)
    h = 150.0 * s
    hw = h * 0.17
    by = base - hunch * h * 0.06
    # lower garment
    d.rounded_rectangle((x - hw * 1.05, by - h * 0.34, x + hw * 1.05, by),
                        radius=int(h * 0.10), fill=lower)
    # torso
    d.rounded_rectangle((x - hw, by - h * 0.74, x + hw, by - h * 0.30),
                        radius=int(h * 0.12), fill=coat)
    # arms
    d.rounded_rectangle((x - hw * 1.34, by - h * 0.72, x - hw * 0.86, by - h * 0.36),
                        radius=int(h * 0.06), fill=shade(coat, 0.86))
    d.rounded_rectangle((x + hw * 0.86, by - h * 0.72 - arm_up * h * 0.2,
                         x + hw * 1.34, by - h * 0.36 - arm_up * h * 0.2),
                        radius=int(h * 0.06), fill=shade(coat, 0.86))
    # head
    r = h * 0.135
    hy = by - h * 0.80 - r * 0.7
    d.ellipse((x - r, hy - r, x + r, hy + r), fill=skin)
    if cap:
        d.rounded_rectangle((x - r * 1.12, hy - r * 1.24, x + r * 1.12, hy - r * 0.42),
                            radius=int(r * 0.5), fill=cap)
        d.rectangle((x - r * 1.34, hy - r * 0.58, x + r * 1.34, hy - r * 0.30), fill=cap)
    else:
        d.pieslice((x - r * 1.04, hy - r * 1.20, x + r * 1.04, hy + r * 0.72),
                   180, 360, fill=hair)
    if stick:
        d.line((x + hw * 1.3, by - h * 0.60, x + hw * 1.7, by), fill=(96, 68, 42), width=6)
    if bundle:
        d.ellipse((x - r * 1.5, hy - r * 2.7, x + r * 1.5, hy - r * 1.1), fill=(150, 116, 60))
    return lay


def people(img, t):
    """the keeper, and the three who come to his door in beat 2"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # the keeper: cap, dark coat; in beat 4 he lifts his arm to the lamp
    up = 0.0
    if BEAT_T[3][0] <= t < BEAT_T[4][0]:
        up = 0.5 + 0.5 * math.sin((t - BEAT_T[3][0]) * 6.0)
    person(lay, KEEPER_X, KEEPER_BASE, s=1.0, coat=(38, 52, 92), lower=(190, 178, 156),
           cap=(58, 74, 120), arm_up=up)
    # the three visitors fade in one after another during beat 2
    t2 = BEAT_T[1][0]
    visitors = [(592, 1506, 1.02, (104, 70, 46), (206, 198, 176), True, False, 0.75),   # old man
                (524, 1498, 0.96, (72, 96, 84), (60, 62, 84), False, True, 0.0),          # traveller
                (452, 1488, 0.92, (140, 62, 66), (212, 196, 164), False, False, 0.6)]     # old woman
    for i, (x, base, s, coat, low, stick, bundle, hunch) in enumerate(visitors):
        a = max(0.0, min(1.0, (t - (t2 + 0.35 + i * 0.95)) / 0.45))
        if a <= 0.0:
            continue
        sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        person(sl, x, base, s=s, coat=coat, lower=low, stick=stick, bundle=bundle,
               hunch=hunch)
        if a < 0.99:
            sl.putalpha(sl.getchannel("A").point(lambda v: int(v * a)))
        lay.alpha_composite(sl)
    img.alpha_composite(lay)


def night_flies(img, t, n=7):
    """a few slow sparks over the cliff grass, low in the frame only"""
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(n):
        x = 520 + (k * 97) % 520 + math.sin(t * 0.7 + k * 1.9) * 26
        y = 1520 + (k * 53) % 300 + math.sin(t * 1.1 + k * 2.3) * 16
        a = 50 + 80 * (0.5 + 0.5 * math.sin(t * 2.4 + k * 1.7))
        d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(255, 240, 170, int(a * 0.25)))
        d.ellipse((x - 2.5, y - 2.5, x + 2.5, y + 2.5), fill=(255, 248, 200, int(a)))


def dusk_flies(img, t, n=0):
    """(kept for the shared ambient() helper - the night scene uses night_flies)"""
    night_flies(img, t)


def sky_birds(img, t, n=0):
    """no birds in this night sky"""
    return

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
    "b1": ["கலங்கரை விளக்கு", "அணைந்த அந்த இரவு!"],
    "b2": ["எண்ணெய் கேட்டு", "மூன்று பேர் வந்தாங்க"],
    "b3": ["எண்ணெய் தீர்ந்து", "விளக்கு அணைந்தது"],
    "b4": ["முதன்மைக் கடமையை", "மறக்கக் கூடாது!"],
    "b5": ["New Shorts daily on YouTube"],
}

L = {
    "hook": hook_layer(TEXT["b1"], 82),
    "b2": line_layer(TEXT["b2"], 70),
    "b3": line_layer(TEXT["b3"], 70),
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
    BG["wide"] = light_bg()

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


def frame(i):
    t = i / FPS
    img = BG["wide"].copy()
    stars(img, t, STARS)
    add_glow(img, MOON_GLOW, MOON_X, MOON_Y, 0.30 + 0.04 * math.sin(t * 0.9))
    sea_glitter(img, t, 1.0)
    k = lamp_k(t)
    beam(img, t, k)
    lantern(img, t, k)
    door_light(img, t)
    barrel(img, t)
    draw_ship(img, t)
    splash(img, t)
    people(img, t)
    night_flies(img, t)

    if t < BEAT_T[1][0]:                     # 1 hook - the lamp is burning, no fade
        img = camera(boil(img, i), t)
        centered(img, L["hook"], TEXT_AT)

    elif t < BEAT_T[2][0]:                   # 2 setup - three people ask for lamp oil
        tl = t - BEAT_T[1][0]
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b2"], TEXT_AT + 10, tl)

    elif t < BEAT_T[3][0]:                   # 3 turn - the barrel is dry, the lamp dies
        tl = t - BEAT_T[2][0]
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b3"], TEXT_AT + 10, tl)

    elif t < BEAT_T[4][0]:                   # 4 moral - he lights it again
        tl = t - BEAT_T[3][0]
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b4"], TEXT_AT + 30, tl)

    else:                                    # 5 end card
        tl = t - BEAT_T[4][0]
        img.alpha_composite(VEIL_END)
        if TEXT_INK:
            img.alpha_composite(scrim_layer(820, 744, r=46, a=226, col=(250, 238, 212)), (90, 140))
        else:
            img.alpha_composite(scrim_layer(820, 744, r=46, a=96), (90, 140))
        img = fade_in(camera(boil(img, i), t), tl, dur=0.20)
        e = ease_out(tl / 0.35)
        centered(img, L["end1"], 205, dy=int(30 * (1 - e)), alpha=e)
        e2 = ease_out((tl - 0.25) / 0.30)
        if e2 > 0:
            kk = 0.9 + 0.1 * e2 + 0.02 * math.sin(tl * 5.0) * e2
            pill(img, 540, 365, 560, 132, "SUBSCRIBE", size=54, k=kk)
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
    "கலங்கரை விளக்கு அணைந்த அந்த இரவு!",
    "மூன்று பேர் வந்து எண்ணெய் கேட்டாங்க. காப்பாளன் எல்லாம் கொடுத்தான்.",
    "எண்ணெய் தீர்ந்து விளக்கு அணைந்தது. கப்பல் வழி தவறியது.",
    "முதன்மைக் கடமையை மறக்கக் கூடாது.",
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


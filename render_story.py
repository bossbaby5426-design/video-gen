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
        sky_top=(234, 140, 82), sky_bot=(255, 222, 166),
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
TEXT_AT = 250               # the top of the text block; move it to vary the layout

BEAT_T = [(0.0, 2.75), (2.75, 8.35), (8.35, 14.30), (14.30, 16.90), (16.90, 20.00)]
VO_AT = [0.00, 2.75, 8.35, 14.30, 16.90]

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
        cy = rnd.randint(74, 128)
        s = rnd.uniform(0.40, 0.62)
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
    """two small filled birds crossing the sky in the daylight palettes"""
    if CLOUD_COL is None:
        return
    d = ImageDraw.Draw(img, "RGBA")
    col = shade(GROUND, 0.42)
    for k in range(2):
        x = ((t * (74 + k * 16) + k * 520) % (W + 260)) - 130
        y = 664 + k * 46 + math.sin(t * 1.7 + k) * 10
        w = 26 + k * 4
        flap = math.sin(t * 8.5 + k * 1.7)
        lift = 12 + 7 * flap
        d.polygon([(x - w, y - lift), (x - w * 0.30, y - 4), (x, y + 2), (x - 3, y + 5)],
                  fill=col + (215,))
        d.polygon([(x + w, y - lift), (x + w * 0.30, y - 4), (x, y + 2), (x + 3, y + 5)],
                  fill=col + (215,))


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


# ------------------------------------------- the golden temple courtyard
# Story: "உழைக்கும் கையே கடவுளின் கை" - a Tamil temple courtyard at golden hour.
# The temple bell hangs from the mandapa beam on the right; the sweeper Velayi
# sweeps the courtyard under it every evening before the bell; the priest
# Rangasari stands at the rope with his grandson. The boy asks who God is, the
# priest says "the one who keeps everything clean" - and the bell rings.
# GOLDEN light: a low sun on the RIGHT behind the mandapa, warm hills, a
# gopuram on the LEFT, the compound wall with a lit doorway, a stone courtyard
# with slabs, a kolam and a brass pot, and sun shafts through the sweeping dust.

GROUND_Y = 1256
SUN_C = (846, 782, 76)
GOP_X0, GOP_X1 = 116, 424
WALL_Y = 1146
BEAM_Y = 838
BELL_X = 946

_RS = random.Random(20270102)
PEB = [(_RS.randint(16, W - 16), _RS.randint(GROUND_Y + 40, H - 18),
        _RS.randint(4, 9)) for _ in range(40)]
PETAL = [(_RS.randint(40, W - 40), _RS.randint(GROUND_Y + 30, H - 40),
          _RS.randint(7, 12), _RS.choice([0, 1])) for _ in range(22)]


def gopuram(d):
    """the temple gopuram on the LEFT, its kalasam catching the low sun"""
    x0, x1, base = GOP_X0, GOP_X1, GROUND_Y
    mid = (x0 + x1) // 2
    w0 = (x1 - x0) / 2
    y = base
    for k in range(5):
        ww = w0 * (1.0 - k * 0.15)
        d.rectangle(S(mid - ww, y - 62, mid + ww, y),
                    fill=GOP_BAND if k % 2 else GOP_DARK)
        d.rectangle(S(mid - ww, y - 62, mid + ww, y - 52), fill=shade(GOP_DARK, 0.70))
        y -= 62
    d.rectangle(S(mid - w0 * 0.24, y - 34, mid + w0 * 0.24, y), fill=GOP_DARK)
    d.line(S(mid, y - 58, mid, y - 92), fill=GOLD, width=int(6 * SS))
    d.ellipse(S(mid - 13, y - 78, mid + 13, y - 46), fill=GOLD)
    d.rounded_rectangle(S(mid - 46, base - 126, mid + 46, base), radius=12 * SS,
                        fill=shade(GOP_DARK, 0.86))


def comp_wall(d):
    """the temple compound wall with pilasters and a doorway lit from inside"""
    d.rectangle(S(GOP_X1 - 24, WALL_Y, W, GROUND_Y), fill=GOP_DARK)
    d.rectangle(S(GOP_X1 - 24, WALL_Y, W, WALL_Y + 20), fill=GOP_BAND)
    d.rectangle(S(GOP_X1 - 24, WALL_Y + 20, W, WALL_Y + 28), fill=shade(GOP_DARK, 0.76))
    for x in range(GOP_X1 + 46, W, 148):
        d.rectangle(S(x - 10, WALL_Y + 28, x + 10, GROUND_Y), fill=shade(GOP_BAND, 0.98))
    # the doorway, warm light inside
    d.rounded_rectangle(S(596, WALL_Y + 40, 744, GROUND_Y), radius=26 * SS, fill=DOOR_DARK)
    d.rounded_rectangle(S(596, WALL_Y + 40, 744, GROUND_Y), radius=26 * SS,
                        outline=GOP_BAND, width=int(7 * SS))
    d.rounded_rectangle(S(624, WALL_Y + 78, 716, GROUND_Y), radius=20 * SS, fill=DOOR_LIT)


def steps(d):
    """three worn stone steps in front of the doorway"""
    for k in range(3):
        y0 = GROUND_Y - 6 + k * 24
        d.rectangle(S(566 - k * 30, y0, 774 + k * 30, y0 + 26),
                    fill=shade(PLATFORM, 1.02 - 0.06 * k))
        d.rectangle(S(566 - k * 30, y0 + 20, 774 + k * 30, y0 + 26),
                    fill=shade(PLATFORM, 0.84))


def mandapa(d):
    """two pillars and a beam on the RIGHT - the bell hangs from the beam"""
    for x in (860, 1022):
        d.rectangle(S(x - 21, BEAM_Y, x + 21, GROUND_Y), fill=PILLAR)
        d.rectangle(S(x - 21, BEAM_Y, x - 6, GROUND_Y), fill=shade(PILLAR, 1.10))
        d.rectangle(S(x - 32, GROUND_Y - 30, x + 32, GROUND_Y), fill=shade(PILLAR, 0.84))
        d.rectangle(S(x - 32, BEAM_Y, x + 32, BEAM_Y + 26), fill=shade(PILLAR, 0.90))
    d.rectangle(S(824, BEAM_Y - 42, W, BEAM_Y), fill=shade(HUT_WALL, 0.90))
    d.rectangle(S(824, BEAM_Y - 42, W, BEAM_Y - 30), fill=shade(HUT_ROOF, 0.92))


def kolam(d, cx, cy, r):
    """a rice-flour kolam: three loops of dots in front of the temple steps"""
    for k in range(3):
        rr = r * (1.0 - k * 0.30)
        for i in range(30):
            a = i * 2 * math.pi / 30
            x = cx + math.cos(a) * rr
            y = cy + math.sin(a) * rr * 0.46
            d.ellipse(S(x - 4, y - 4, x + 4, y + 4), fill=(255, 250, 236))


def brass_pot(d, cx, base):
    """a brass kudam with a coconut at the far right of the courtyard"""
    d.ellipse(S(cx - 62, base - 14, cx + 62, base + 14), fill=(66, 42, 26, 90))
    d.ellipse(S(cx - 52, base - 96, cx + 52, base + 2), fill=BRASS)
    d.ellipse(S(cx - 52, base - 96, cx - 8, base + 2), fill=shade(BRASS, 1.14))
    d.rounded_rectangle(S(cx - 26, base - 128, cx + 26, base - 84), radius=10 * SS,
                        fill=BRASS_D)
    d.ellipse(S(cx - 34, base - 140, cx + 34, base - 116), fill=shade(BRASS, 1.06))
    d.ellipse(S(cx - 24, base - 168, cx + 24, base - 130), fill=(150, 104, 62))


def courtyard(d):
    """warm stone slabs: graded band, slab joints that widen toward the camera,
    a worn lighter strip to the steps, pebbles, marigold petals, tufts."""
    for y in range(GROUND_Y, H):
        p = (y - GROUND_Y) / (H - GROUND_Y)
        c = tuple(min(255, int(GROUND[i] * (0.94 + 0.18 * p)
                               + GROUND_EDGE[i] * (0.20 * (1 - p)))) for i in range(3))
        d.rectangle((0, y * SS, W * SS, (y + 1) * SS + 1), fill=c)
    d.polygon(S(520, GROUND_Y + 4, 820, GROUND_Y + 4, 980, H, 240, H),
              fill=shade(GROUND_EDGE, 1.02))
    d.polygon(S(600, GROUND_Y + 4, 760, GROUND_Y + 4, 830, H, 420, H),
              fill=shade(GROUND_EDGE, 1.14))
    ys = [GROUND_Y + 6]
    step = 30
    while ys[-1] < H:
        ys.append(min(H, ys[-1] + step))
        step *= 1.26
    for i in range(len(ys) - 1):
        y = ys[i]
        d.line(S(0, y, W, y), fill=shade(GROUND, 0.80), width=int(3 * SS))
        x = 30 + (i % 2) * 96
        while x < W:
            d.line(S(x, y, x, ys[i + 1]), fill=shade(GROUND, 0.86), width=int(3 * SS))
            x += 196
    for (x, y, r) in PEB:
        d.ellipse(S(x - r, y - r * 0.6, x + r, y + r * 0.6), fill=shade(GROUND_EDGE, 0.86))
    for (x, y, r, k) in PETAL:
        col = (240, 168, 48) if k else (228, 108, 44)
        d.ellipse(S(x - r, y - r * 0.55, x + r, y + r * 0.55), fill=col)
    for x in (60, 470, 700, 1058):
        grass_tuft(d, x, GROUND_Y + 22, 0.34, shade(GROUND, 0.62))


def corner_cloud(d, cx, cy, s):
    """one small cloud tucked in a top corner, clear of the caption block"""
    for dx, dy, rr in ((-70, 14, 44), (0, 0, 60), (68, 14, 42), (26, 24, 38), (-30, 26, 38)):
        d.ellipse(S(cx + dx * s - rr * s, cy + dy * s - rr * s,
                    cx + dx * s + rr * s, cy + dy * s + rr * s), fill=CLOUD_COL)


def flagpole(d):
    """the temple kodimaram: a tall gold-banded pole in front of the doorway"""
    x = 560
    d.rectangle(S(x - 9, 700, x + 9, GROUND_Y), fill=shade(HUT_WALL, 0.82))
    d.rectangle(S(x - 12, 700, x - 4, GROUND_Y), fill=shade(HUT_WALL, 1.04))
    for y in (760, 900, 1050, 1190):
        d.rectangle(S(x - 13, y, x + 13, y + 16), fill=GOLD)
    d.ellipse(S(x - 20, 676, x + 20, 712), fill=GOLD)
    d.rectangle(S(x - 24, GROUND_Y - 26, x + 24, GROUND_Y), fill=shade(PLATFORM, 0.92))


def courtyard_bg():
    im, d = new_art()
    celestial(d, *SUN_C)
    corner_cloud(d, 148, 62, 0.62)
    corner_cloud(d, 946, 54, 0.55)
    d.polygon(S(0, GROUND_Y, 0, 1128, 150, 1092, 330, 1134, 520, 1104, 700, 1138,
                880, 1106, 1080, 1132, 1080, GROUND_Y), fill=HILL1)
    d.polygon(S(0, GROUND_Y, 0, 1196, 190, 1168, 400, 1200, 620, 1176, 820, 1202,
                1080, 1180, 1080, GROUND_Y), fill=HILL2)
    gopuram(d)
    flagpole(d)
    comp_wall(d)
    mandapa(d)
    steps(d)
    courtyard(d)
    kolam(d, 524, 1806, 132)
    brass_pot(d, 1042, 1836)
    return done(im)


# ------------------------------------------------- the courtyard people
SAREE = (34, 118, 106)
SAREE_HI = (58, 150, 134)
BLOUSE = (152, 52, 60)
GREY_HAIR = (192, 188, 190)
VESHTI = (250, 246, 236)
ANGAV = (255, 252, 240)
ROPE = (188, 148, 86)
BRASS = (228, 178, 86)
BRASS_D = (146, 102, 38)
THATCH = (180, 142, 78)
BROOM = (136, 92, 48)

VCX, VBASE, VS = 322, 1792, 1.62      # Velayi the sweeper
RCX, RBASE, RS_ = 884, 1746, 1.58     # Rangasari the priest
BCX, BBASE, BS = 664, 1770, 0.92      # the grandson


def velayi(lay, cx, base, s, t, sw, look=0.0):
    """the sweeper: saree, grey bun, both hands on a thatch broom.
    sw is the broom sweep (-1..1), look tilts her head up to the bell."""
    d = ImageDraw.Draw(lay, "RGBA")
    u = s
    lean = 9 * u * sw
    d.ellipse((cx - 118 * u, base - 18 * u, cx + 118 * u, base + 22 * u),
              fill=(84, 50, 30, 84))
    # saree body
    d.polygon(S1(cx - 46 * u, base - 152 * u, cx + 46 * u, base - 152 * u,
                 cx + 68 * u, base, cx - 68 * u, base), fill=SAREE)
    d.polygon(S1(cx - 68 * u, base - 26 * u, cx + 68 * u, base - 26 * u,
                 cx + 68 * u, base, cx - 68 * u, base), fill=(214, 168, 74))
    d.polygon(S1(cx - 46 * u, base - 152 * u, cx - 16 * u, base - 152 * u,
                 cx - 26 * u, base, cx - 68 * u, base), fill=SAREE_HI)
    # blouse and pallu
    d.rounded_rectangle(S1(cx - 34 * u, base - 216 * u, cx + 34 * u, base - 148 * u),
                        radius=int(14 * u), fill=BLOUSE)
    d.polygon(S1(cx - 34 * u, base - 212 * u, cx - 6 * u, base - 212 * u,
                 cx + 40 * u, base - 146 * u, cx + 12 * u, base - 146 * u),
              fill=SAREE)
    d.line(S1(cx - 4 * u, base - 210 * u, cx + 40 * u, base - 148 * u),
           fill=(224, 180, 86), width=max(2, int(5 * u)))
    # neck and head
    d.rectangle(S1(cx - 12 * u, base - 234 * u, cx + 12 * u, base - 210 * u), fill=SKIN)
    hx, hy = cx + lean * 0.5, base - 258 * u - 4 * u * look
    d.ellipse(S1(hx - 33 * u, hy - 33 * u, hx + 33 * u, hy + 33 * u), fill=SKIN)
    d.ellipse(S1(hx - 40 * u, hy - 20 * u, hx - 16 * u, hy + 6 * u), fill=GREY_HAIR)
    d.pieslice(S1(hx - 34 * u, hy - 38 * u, hx + 34 * u, hy + 20 * u), 180, 360,
               fill=GREY_HAIR)
    for sgn in (-1, 1):
        d.ellipse(S1(hx + sgn * 13 * u - 4 * u, hy - 2 * u, hx + sgn * 13 * u + 4 * u,
                     hy + 5 * u), fill=DARK)
    d.arc(S1(hx - 12 * u, hy + 6 * u, hx + 12 * u, hy + 22 * u), 20, 160,
          fill=MAROON_D, width=max(2, int(3 * u)))
    d.ellipse(S1(hx - 3 * u, hy + 6 * u, hx + 3 * u, hy + 14 * u), fill=shade(SKIN, 0.86))
    # the broom: handle from the hands to the floor, a thatch fan at the tip
    hand = (cx + 26 * u + lean, base - 176 * u)
    tip = (cx + (66 + 104 * sw) * u, base + 2 * u)
    d.line((hand[0], hand[1], tip[0], tip[1]), fill=BROOM, width=max(3, int(10 * u)))
    for k in range(7):
        a = -0.60 + k * 0.20
        ex = tip[0] + math.sin(a) * 58 * u
        ey = tip[1] + math.cos(a) * 20 * u
        d.line((tip[0], tip[1], ex, ey), fill=THATCH, width=max(2, int(5 * u)))
    d.ellipse(S1(tip[0] - 10 * u, tip[1] - 8 * u, tip[0] + 10 * u, tip[1] + 8 * u),
              fill=THATCH)
    # arms to the broom
    d.line((cx - 30 * u, base - 200 * u, hand[0], hand[1]), fill=SKIN,
           width=max(3, int(15 * u)))
    d.line((cx + 30 * u, base - 200 * u, hand[0] + 4 * u, hand[1] + 16 * u), fill=SKIN,
           width=max(3, int(15 * u)))
    d.ellipse(S1(hand[0] - 11 * u, hand[1] - 11 * u, hand[0] + 11 * u, hand[1] + 11 * u),
              fill=SKIN)
    # bangles
    for k in range(2):
        d.line(S1(cx + 4 * u + k * 8 * u, base - 206 * u, cx + 10 * u + k * 8 * u,
                  base - 184 * u), fill=(236, 196, 96), width=max(2, int(4 * u)))
    return tip


def priest(lay, cx, base, s, t, pull, look=0.0):
    """the temple priest: white veshti, bare chest with an angavastram, kudumi,
    vibhuthi on the forehead, right arm up on the bell rope."""
    d = ImageDraw.Draw(lay, "RGBA")
    u = s
    d.ellipse((cx - 110 * u, base - 18 * u, cx + 110 * u, base + 22 * u),
              fill=(84, 50, 30, 84))
    # veshti with a fold
    d.polygon(S1(cx - 50 * u, base - 138 * u, cx + 50 * u, base - 138 * u,
                 cx + 62 * u, base, cx - 62 * u, base), fill=VESHTI)
    for k in (-18, 6, 30):
        d.line(S1(cx + k * u, base - 134 * u, cx + (k + 6) * u, base),
               fill=shade(VESHTI, 0.90), width=max(2, int(3 * u)))
    d.line(S1(cx - 50 * u, base - 24 * u, cx + 62 * u, base - 24 * u),
           fill=shade(VESHTI, 0.86), width=max(2, int(4 * u)))
    # torso
    d.rounded_rectangle(S1(cx - 40 * u, base - 246 * u, cx + 40 * u, base - 132 * u),
                        radius=int(16 * u), fill=SKIN)
    # angavastram over the left shoulder
    d.polygon(S1(cx - 40 * u, base - 244 * u, cx - 6 * u, base - 244 * u,
                 cx + 26 * u, base - 150 * u, cx - 12 * u, base - 150 * u), fill=ANGAV)
    d.line(S1(cx - 14 * u, base - 242 * u, cx + 30 * u, base - 154 * u),
           fill=(226, 190, 120), width=max(2, int(4 * u)))
    # neck and head
    d.rectangle(S1(cx - 12 * u, base - 262 * u, cx + 12 * u, base - 238 * u), fill=SKIN)
    hx, hy = cx + 2 * u, base - 288 * u - 3 * u * look
    d.ellipse(S1(hx - 32 * u, hy - 32 * u, hx + 32 * u, hy + 32 * u), fill=SKIN)
    d.pieslice(S1(hx - 33 * u, hy - 38 * u, hx + 33 * u, hy + 20 * u), 180, 360, fill=HAIR)
    d.ellipse(S1(hx - 12 * u, hy - 52 * u, hx + 12 * u, hy - 26 * u), fill=HAIR)
    for sgn in (-1, 1):
        d.ellipse(S1(hx + sgn * 13 * u - 4 * u, hy - 4 * u, hx + sgn * 13 * u + 4 * u,
                     hy + 3 * u), fill=DARK)
    for k in range(3):
        yy = hy - 16 * u + k * 7 * u
        d.line(S1(hx - 13 * u, yy, hx + 13 * u, yy), fill=(250, 248, 240),
               width=max(2, int(3 * u)))
    d.arc(S1(hx - 11 * u, hy + 6 * u, hx + 11 * u, hy + 22 * u), 20, 160,
          fill=MAROON_D, width=max(2, int(3 * u)))
    # left arm down, right arm up on the rope
    d.line(S1(cx - 40 * u, base - 232 * u, cx - 54 * u, base - 152 * u), fill=SKIN,
           width=max(3, int(15 * u)))
    d.ellipse(S1(cx - 65 * u, base - 158 * u, cx - 43 * u, base - 134 * u), fill=SKIN)
    ang = 0.52 + 0.34 * pull
    sx, sy = cx + 38 * u, base - 232 * u
    ex = sx + math.sin(ang) * 92 * u
    ey = sy - math.cos(ang) * 92 * u
    d.line((sx, sy, ex, ey), fill=SKIN, width=max(3, int(15 * u)))
    d.ellipse(S1(ex - 11 * u, ey - 11 * u, ex + 11 * u, ey + 11 * u), fill=SKIN)
    return ex, ey


def boy(lay, cx, base, s, t, ask=0.0):
    """the grandson: short veshti, a tuft, looking up at the priest"""
    d = ImageDraw.Draw(lay, "RGBA")
    u = s
    d.ellipse((cx - 62 * u, base - 12 * u, cx + 62 * u, base + 14 * u),
              fill=(84, 50, 30, 80))
    d.polygon(S1(cx - 30 * u, base - 80 * u, cx + 30 * u, base - 80 * u,
                 cx + 36 * u, base, cx - 36 * u, base), fill=VESHTI)
    d.line(S1(cx - 30 * u, base - 18 * u, cx + 36 * u, base - 18 * u),
           fill=shade(VESHTI, 0.86), width=max(2, int(4 * u)))
    d.rounded_rectangle(S1(cx - 26 * u, base - 138 * u, cx + 26 * u, base - 78 * u),
                        radius=int(10 * u), fill=SKIN)
    d.rectangle(S1(cx - 8 * u, base - 150 * u, cx + 8 * u, base - 134 * u), fill=SKIN)
    hx, hy = cx, base - 178 * u - 5 * u * ask
    d.ellipse(S1(hx - 28 * u, hy - 28 * u, hx + 28 * u, hy + 28 * u), fill=SKIN)
    d.pieslice(S1(hx - 29 * u, hy - 33 * u, hx + 29 * u, hy + 18 * u), 180, 360, fill=HAIR)
    d.ellipse(S1(hx - 9 * u, hy - 46 * u, hx + 9 * u, hy - 22 * u), fill=HAIR)
    for sgn in (-1, 1):
        d.ellipse(S1(hx + sgn * 11 * u - 4 * u, hy - 6 * u - 3 * u * ask,
                     hx + sgn * 11 * u + 4 * u, hy + 1 * u - 3 * u * ask), fill=DARK)
    d.arc(S1(hx - 9 * u, hy + 4 * u, hx + 9 * u, hy + 18 * u), 20, 160,
          fill=MAROON_D, width=max(2, int(3 * u)))
    # the arm that points up at the bell in the question beat
    a = 0.55 + 0.95 * ask
    sx, sy = cx + 24 * u, base - 128 * u
    ex = sx + math.sin(a) * 62 * u
    ey = sy - math.cos(a) * 62 * u
    d.line((sx, sy, ex, ey), fill=SKIN, width=max(2, int(12 * u)))
    d.ellipse(S1(ex - 9 * u, ey - 9 * u, ex + 9 * u, ey + 9 * u), fill=SKIN)
    d.line(S1(cx - 24 * u, base - 128 * u, cx - 34 * u, base - 84 * u), fill=SKIN,
           width=max(2, int(12 * u)))
    return ex, ey


def S1(*v):
    """plain 1x tuple for the per-frame character layers"""
    return tuple(int(x) for x in v)


# ------------------------------------------------- the bell
def bell(lay, px, py, ang, s=1.0):
    """the brass bell on its rope, swinging from the beam pivot (px, py)"""
    d = ImageDraw.Draw(lay, "RGBA")
    u = s
    bx = px + math.sin(ang) * 150 * u
    by = py + math.cos(ang) * 150 * u
    d.line((px, py, bx, by), fill=ROPE, width=max(3, int(8 * u)))
    d.ellipse(S1(bx - 13 * u, by - 16 * u, bx + 13 * u, by + 12 * u), fill=BRASS_D)
    d.polygon(S1(bx - 16 * u, by + 6 * u, bx + 16 * u, by + 6 * u,
                 bx + 44 * u, by + 116 * u, bx - 44 * u, by + 116 * u), fill=BRASS)
    d.polygon(S1(bx - 16 * u, by + 6 * u, bx - 2 * u, by + 6 * u,
                 bx - 12 * u, by + 116 * u, bx - 44 * u, by + 116 * u),
              fill=shade(BRASS, 1.14))
    d.rounded_rectangle(S1(bx - 52 * u, by + 104 * u, bx + 52 * u, by + 136 * u),
                        radius=int(14 * u), fill=shade(BRASS, 0.92))
    d.rectangle(S1(bx - 52 * u, by + 104 * u, bx + 52 * u, by + 112 * u),
                fill=shade(BRASS, 1.18))
    for k in range(3):
        d.line(S1(bx - 30 * u + k * 30 * u, by + 20 * u, bx - 36 * u + k * 34 * u,
                  by + 100 * u), fill=shade(BRASS, 0.86), width=max(2, int(3 * u)))
    d.ellipse(S1(bx - 14 * u, by + 132 * u, bx + 14 * u, by + 160 * u), fill=BRASS_D)
    return bx, by + 130 * u


def ring_waves(img, t, cx, cy, t0, period=1.15, s=1.0):
    """the sound of the bell: an expanding ring on every swing"""
    if t < t0:
        return
    age = (t - t0) % period
    if age > 0.62:
        return
    k = 1.0 - age / 0.62
    r0 = 40 * s + age * 320
    d = ImageDraw.Draw(img, "RGBA")
    for n, rr in enumerate((r0, r0 * 0.62)):
        a = int(150 * k * (1.0 - n * 0.35))
        d.ellipse((cx - rr, cy - rr * 0.9, cx + rr, cy + rr * 0.9),
                  outline=(255, 240, 190, a), width=max(3, int(10 * k)))
    add_glow(img, GLOW_S, cx, cy, 0.34 * k)


def dust_puff(img, t, cx, cy, k=1.0, s=1.0):
    """the dust Velayi lifts: puffs that rise and drift left in the sun"""
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(6):
        p = ((t * 0.55) + i / 6) % 1.0
        x = cx - p * 90 * s + math.sin(p * 6.0 + i) * 12 * s
        y = cy - p * 120 * s
        r = (6 + p * 18) * s
        a = int(74 * k * (1 - p) * (0.55 + 0.45 * math.sin(t * 3 + i * 1.4)))
        if a > 0:
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 232, 190, a))


def flag(img, t):
    """the small saffron pennant on the flagpole, rippling in the evening air"""
    d = ImageDraw.Draw(img, "RGBA")
    x, y = 560, 706
    pts = []
    for k in range(9):
        p = k / 8.0
        pts.append((x + 10 + p * 132, y + 6 + p * 16 + math.sin(t * 5.2 - p * 4.2) * 13 * p))
    for k in range(8, -1, -1):
        p = k / 8.0
        pts.append((x + 10 + p * 132, y + 70 + p * 8 + math.sin(t * 5.2 - p * 4.2) * 13 * p))
    d.polygon([(int(a), int(b)) for a, b in pts], fill=(226, 96, 44))
    d.line([(int(a), int(b)) for a, b in pts[:9]], fill=(246, 186, 84), width=6)


def motes(img, t, n=26):
    """golden dust motes drifting through the light"""
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(n):
        x = (k * 173 + t * (9 + (k % 5) * 3) + math.sin(t * 0.7 + k) * 26) % W
        y = 520 + (k * 97) % 1180 + math.sin(t * 0.9 + k * 1.9) * 22 - t * 4
        a = 40 + 80 * (0.5 + 0.5 * math.sin(t * 2.0 + k * 1.3))
        r = 2 + (k % 3)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 244, 210, int(a)))


def ambient(img, t):
    motes(img, t)


# ------------------------------------------------- the sun shafts (god rays)
# Technique: light_shafts() from github.com/nanayax3/lampblack (MIT) - march
# each pixel back toward the sun through an occlusion mask, so the beams are
# the gaps the temple leaves. Built once at quarter resolution, added per frame.
SHAFT = None
SHAFT_GAIN = 0.95


def _sample_toward(a, sx, sy, scale):
    h, w = a.shape[:2]
    yy = np.arange(h, dtype=np.float32)[:, None]
    xx = np.arange(w, dtype=np.float32)[None, :]
    px = sx + (xx - sx) * scale
    py = sy + (yy - sy) * scale
    x0 = np.clip(np.floor(px), 0, w - 1).astype(np.int32)
    y0 = np.clip(np.floor(py), 0, h - 1).astype(np.int32)
    x1 = np.clip(x0 + 1, 0, w - 1)
    y1 = np.clip(y0 + 1, 0, h - 1)
    fx = np.clip(px - x0, 0, 1)
    fy = np.clip(py - y0, 0, 1)
    top = a[y0, x0] * (1 - fx) + a[y0, x1] * fx
    bot = a[y1, x0] * (1 - fx) + a[y1, x1] * fx
    return top * (1 - fy) + bot * fy


def light_shafts(occlusion, source, density=0.70, decay=0.94, weight=0.30,
                 exposure=1.0, samples=40, tint=(1.0, 0.92, 0.72)):
    h, w = occlusion.shape[:2]
    sx, sy = source
    acc = np.zeros((h, w), np.float32)
    illum = np.clip(occlusion.astype(np.float32), 0.0, 1.0)
    step_scale = 1.0 - density / float(samples)
    scale, fade = 1.0, 1.0
    for _ in range(samples):
        acc += _sample_toward(illum, sx, sy, scale) * fade
        scale *= step_scale
        fade *= decay
    acc *= weight * exposure / float(samples)
    yy = (np.arange(h, dtype=np.float32)[:, None] - sy) / max(h, w)
    xx = (np.arange(w, dtype=np.float32)[None, :] - sx) / max(h, w)
    acc *= 1.0 / (1.0 + 2.2 * (xx * xx + yy * yy))
    return acc[..., None] * np.asarray(tint, np.float32)


def build_shafts():
    """sky = where the light gets through; the temple and the wall block it"""
    global SHAFT
    q = 4
    hh, ww = H // q, W // q
    small = np.asarray(BG["wide"].convert("RGB").resize((ww, hh), Image.BILINEAR)).astype(np.float32)
    rows = (np.arange(hh, dtype=np.float32) * q)[:, None]
    tt = np.clip(rows / HORIZON, 0.0, 1.0)
    top = np.array(SKY_TOP, np.float32)[None, None, :]
    bot = np.array(SKY_BOT, np.float32)[None, None, :]
    exp = top * (1 - tt[..., None]) + bot * tt[..., None]
    diff = np.abs(small - exp).mean(axis=2)
    occl = np.clip(1.0 - diff / 26.0, 0.0, 1.0)
    occl[int(GROUND_Y / q):] *= 0.0
    sh = light_shafts(occl, (SUN_C[0] / q, SUN_C[1] / q))
    sh = np.asarray(Image.fromarray((np.clip(sh, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR),
                    np.float32) / 255.0
    SHAFT = (sh * SHAFT_GAIN * 255.0).astype(np.float32)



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


def ease_io(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


# --------------------------------------------------------------- the Short
TEXT = {
    "b1": ["மணி அடிக்கும் முன்", "தெருவைப் பெருக்குறா!"],
    "b2": ["ரங்கசாரி கோயில் பூசாரி", "தினமும் மணி அடிப்பாரு"],
    "b3": ["பேரன்: கடவுள்னா யாரு?", "பூசாரி: சுத்தம் செய்றவன்"],
    "b4": ["உழைக்கும் கையே", "கடவுளின் கை"],
    "b5": ["New Shorts daily on YouTube"],
}

L = {
    "hook": hook_layer(TEXT["b1"], 80),
    "b2": line_layer(TEXT["b2"], 66),
    "b3": line_layer(TEXT["b3"], 64),
    "b4": line_layer(TEXT["b4"], 84, fill=ACCENT),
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
    BG["wide"] = courtyard_bg()
    build_cloud_layer()
    build_shafts()


# ------------------------------------------------------- the paper finish
# A fine paper tooth + a soft vignette over the finished frame (own numpy code).
_GRAIN = None
_VIG = None


def build_look():
    global _GRAIN, _VIG
    rnd = np.random.default_rng(20270101)
    n1 = rnd.normal(0, 1.0, (H, W)).astype(np.float32)
    small = rnd.normal(0, 1.0, (H // 3, W // 3)).astype(np.float32)
    n2 = np.asarray(Image.fromarray(small).resize((W, H), Image.BILINEAR), np.float32)
    g = 0.62 * n1 + 0.55 * n2
    g /= (g.std() or 1.0)
    _GRAIN = np.clip(g * 5.0, -12, 12).astype(np.int16)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    _VIG = np.clip(1.0 - 0.30 * np.clip(r - 0.55, 0, 1) ** 1.3, 0.82, 1.0).astype(np.float32)


def paper_finish(img, t=0.0):
    if _GRAIN is None:
        build_look()
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    arr = arr * _VIG[..., None] + _GRAIN[..., None]
    if SHAFT is not None:                      # the low sun's shafts, breathing slowly
        arr = arr + SHAFT * (0.86 + 0.14 * math.sin(t * 0.8))
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


RING_T = 13.30          # the bell starts to ring in the turn beat


def frame(i):
    t = i / FPS
    img = BG["wide"].copy()

    b2t, b3t, b4t, b5t = BEAT_T[1][0], BEAT_T[2][0], BEAT_T[3][0], BEAT_T[4][0]

    # the bell: a small idle sway, then the real swing from RING_T
    if t < RING_T:
        ang = 0.035 * math.sin(t * 2.1)
        pull = 0.0
    else:
        dt = t - RING_T
        ang = 0.30 * math.exp(-dt * 0.26) * math.sin(2 * math.pi * dt / 1.15)
        pull = max(0.0, math.sin(2 * math.pi * dt / 1.15)) * math.exp(-dt * 0.16)

    # Velayi sweeps all through, then slows and looks up in the moral beat
    if t < b4t:
        sw = math.sin(t * 2.55)
        look = 0.0
    else:
        k = min(1.0, (t - b4t) / 0.55)
        sw = math.sin(b4t * 2.55) * (1 - k)
        look = k
    ask = 0.0 if t < b3t else min(1.0, (t - b3t - 0.45) / 0.6)

    add_glow(img, GLOW_L, 670, 1226, 0.26 + 0.06 * math.sin(t * 7.3))

    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    tip = velayi(lay, VCX, VBASE, VS, t, sw, look)
    hx, hy = priest(lay, RCX, RBASE, RS_, t, pull, look)
    boy(lay, BCX, BBASE, BS, t, ask)
    img.alpha_composite(lay)

    d = ImageDraw.Draw(img, "RGBA")
    d.line((BELL_X, BEAM_Y, hx, hy), fill=ROPE, width=9)
    bx, by = bell(img, BELL_X, BEAM_Y, ang, 1.0)
    ring_waves(img, t, bx, by, RING_T)
    dust_puff(img, t, tip[0], tip[1], k=1.0 - 0.85 * look)
    flag(img, t)
    draw_clouds(img, t)
    ambient(img, t)

    if t < b2t:                              # 1 hook - the sweeper under the bell
        img = camera(boil(img, i), t)
        centered(img, L["hook"], TEXT_AT)

    elif t < b3t:                            # 2 setup - the priest and his rope
        tl = t - b2t
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b2"], TEXT_AT + 10, tl)

    elif t < b4t:                            # 3 turn - the boy asks, the bell rings
        tl = t - b3t
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b3"], TEXT_AT + 10, tl)

    elif t < b5t:                            # 4 moral - the sweeper looks up
        tl = t - b4t
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b4"], TEXT_AT + 30, tl)

    else:                                    # 5 end card
        tl = t - b5t
        img.alpha_composite(VEIL_END)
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

    return paper_finish(img, t)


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
    "மணி அடிக்கும் முன்னே, தெருவைப் பெருக்குறா!",
    "ரங்கசாரி கோயில் பூசாரி. தினமும் மணி அடிப்பாரு. வேலாயி வந்து கோயிலைச் சுத்தம் செய்வா.",
    "பேரன் கேட்டான்: கடவுள்னா யாரு? பூசாரி: எல்லாத்தையும் சுத்தம் செய்றவன். அப்ப நம்ம வேலாயி மாதிரியா?",
    "உழைக்கும் கையே கடவுளின் கை.",
    "தினமும் புதிய கதை. சப்ஸ்கிரைப் பண்ணுங்கள்!",
]
VO_SPEED = [1.12, 1.12, 1.10, 1.14, 1.05]


def voice():
    d = os.environ.get("HF_TTS_DIR", "hf-tts")
    if d not in sys.path:
        sys.path.insert(0, d)
    from indic_tiny_tts import TinyTTSOnnx
    tts = TinyTTSOnnx.from_pretrained(d, threads=4)
    OUT.mkdir(parents=True, exist_ok=True)
    durs = {}
    for k, txt in enumerate(VO, 1):
        wav = tts.synthesize(txt, voice="male", speed=VO_SPEED[k - 1])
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


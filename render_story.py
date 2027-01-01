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

PALETTE = os.environ.get("STORY_PALETTE", "dawn")   # dawn | day | golden | dusk | night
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

# --------------------------------------- the dawn courtyard of Karaikkal
# Story: "உள்ளத்தில் அன்பு இருந்தால், இறைவன் கை கொடுப்பான்" - Karaikkal
# Ammaiyar. Two mangoes in the house; she gave one to a hungry Shiva
# devotee; her husband asked for the other; she prayed, and Shiva put a
# fresh mango in her hand. DAWN light: the sun rises low on the LEFT, a
# mango tree on the RIGHT, a pillared house with a lit lamp on the left.
#
# Light: a screen-space crepuscular-ray fan from the sun (the radial-blur
# light-scattering idea, GPU Gems 3 ch.13 - re-written small in numpy
# here, no code copied from any repository) plus a soft divine shaft
# that comes down onto her palm in the turn beat.

SUN_C = (250, 872, 100)             # the low dawn sun, LEFT of centre
HORIZON_Y = 1220
HOUSE_X0, HOUSE_X1, HOUSE_BASE = 40, 440, 1234
TREE_X, TREE_BASE = 884, 1244
LEAF, LEAF_L, LEAF_D = (64, 118, 70), (96, 154, 86), (44, 86, 56)

RNDD = random.Random(20270101)
PEBBLES = [(RNDD.randint(16, W - 16), RNDD.randint(HORIZON_Y + 46, H - 20),
            RNDD.randint(4, 9)) for _ in range(44)]
TUFTS = [(58 + k * 76, HORIZON_Y + 28 + (k % 3) * 30, 0.38 + (k % 3) * 0.07)
         for k in range(14)]


def courtyard(d):
    """the swept-earth courtyard: a warm band from the horizon down, a
    pale path to the door, furrows, pebbles, tufts and a kolam."""
    for y in range(HORIZON_Y, H):
        p = (y - HORIZON_Y) / (H - HORIZON_Y)
        c = tuple(min(255, int(GROUND[i] * (0.90 + 0.16 * p)
                               + GROUND_EDGE[i] * (0.20 * (1 - p)))) for i in range(3))
        d.rectangle((0, y * SS, W * SS, (y + 1) * SS + 1), fill=c)
    for k in range(20):
        a = int(70 * (1 - k / 20))
        d.rectangle((0, (HORIZON_Y - 8 + k) * SS, W * SS, (HORIZON_Y - 7 + k) * SS),
                    fill=(255, 228, 190, a))
    rnd = random.Random(53)
    # the swept path from the door down into the courtyard
    d.polygon(S(200, HORIZON_Y + 6, 300, HORIZON_Y + 6, 640, H, 240, H),
              fill=shade(GROUND_EDGE, 0.96))
    for k in range(9):
        y = HORIZON_Y + 46 + k * 74
        d.line(S(90, y, 990, y + rnd.randint(-7, 7)), fill=shade(GROUND, 0.86),
               width=int(4 * SS))
    for (x, y, r) in PEBBLES:
        d.ellipse(S(x - r, y - r * 0.6, x + r, y + r * 0.6),
                  fill=shade(GROUND_EDGE, 0.84))
    for (x, y, s) in TUFTS:
        grass_tuft(d, x, y, s, shade(GROUND, 0.72))
    kolam(d)


def kolam(d):
    """a small white pulli kolam in the foreground"""
    cx, cy = 736, 1806
    col = (250, 246, 234)
    for i in range(4):
        for j in range(4):
            x, y = cx - 48 + i * 32, cy - 40 + j * 26
            d.ellipse(S(x - 4, y - 4, x + 4, y + 4), fill=col)
    for i in range(3):
        for j in range(3):
            x, y = cx - 32 + i * 32, cy - 27 + j * 26
            d.arc(S(x - 17, y - 15, x + 17, y + 15), 0, 360, fill=col,
                  width=int(4 * SS))
    d.rectangle(S(cx - 72, cy - 62, cx + 72, cy + 60), outline=col, width=int(3 * SS))


def house(d):
    """the pillared village house with a lit doorway and window"""
    x0, x1, base = HOUSE_X0, HOUSE_X1, HOUSE_BASE
    top = base - 214
    mid = (x0 + x1) // 2
    d.polygon(S(x0 - 28, top + 14, mid, top - 96, x1 + 28, top + 14), fill=TERRA)
    d.polygon(S(x0 - 28, top + 14, mid, top - 96, mid, top + 14), fill=shade(TERRA, 0.82))
    for k in range(4):
        yy = top + 6 - k * 22
        fr = max(0.0, (yy - (top - 96)) / 110.0)      # 0 at the ridge, 1 at the eaves
        half = 6 + fr * ((x1 - x0) / 2 + 22)
        d.line(S(mid - half, yy, mid + half, yy), fill=shade(TERRA, 0.70),
               width=int(4 * SS))
    d.rectangle(S(x0, top + 14, x1, base), fill=HOUSE)
    d.rectangle(S(x0, top + 14, x1, top + 32), fill=shade(HOUSE, 0.82))
    d.rectangle(S(x0, base - 18, x1, base), fill=shade(HOUSE, 0.78))
    for px in (x0 + 12, x1 - 44):
        d.rectangle(S(px, top + 16, px + 30, base), fill=PILLAR)
        d.rectangle(S(px, top + 16, px + 9, base), fill=shade(PILLAR, 0.86))
    d.rounded_rectangle(S(mid - 48, base - 160, mid + 48, base), radius=14 * SS,
                        fill=DOOR_LIT)
    d.rounded_rectangle(S(mid - 48, base - 160, mid + 48, base), radius=14 * SS,
                        outline=shade(DOOR_LIT, 0.66), width=int(5 * SS))
    d.line(S(mid, base - 158, mid, base), fill=shade(DOOR_LIT, 0.78),
           width=int(4 * SS))
    d.rectangle(S(x1 - 128, top + 62, x1 - 62, top + 130), fill=WIN_LIT)
    d.rectangle(S(x1 - 128, top + 62, x1 - 62, top + 130),
                outline=shade(WIN_LIT, 0.70), width=int(4 * SS))
    d.line(S(x1 - 95, top + 62, x1 - 95, top + 130), fill=shade(WIN_LIT, 0.70),
           width=int(4 * SS))
    d.rectangle(S(mid - 70, base - 14, mid + 70, base + 14), fill=PLATFORM)
    # the clay lamp on the step (the flame is drawn per frame)
    d.ellipse(S(mid + 96, base - 12, mid + 132, base + 6), fill=(150, 96, 66))


def mango_tree(d):
    """the mango tree on the right: a wide two-tone crown, six hanging mangoes"""
    cx, base = TREE_X, TREE_BASE
    trunk = shade(HUT_WALL, 0.78)
    d.polygon(S(cx - 36, base, cx - 22, base - 212, cx + 22, base - 212, cx + 36, base),
              fill=trunk)
    for k in range(4):
        x = cx - 18 + k * 12
        d.line(S(x, base - 14, x + (k - 1) * 9, base - 204), fill=shade(trunk, 0.86),
               width=int(3 * SS))
    d.line(S(cx - 6, base - 196, cx - 98, base - 292), fill=trunk, width=int(14 * SS))
    d.line(S(cx + 8, base - 200, cx + 106, base - 296), fill=trunk, width=int(14 * SS))
    for dx, dy, rr in ((-110, -302, 104), (0, -356, 120), (110, -308, 100),
                       (-54, -402, 88), (64, -408, 84), (0, -300, 96)):
        d.ellipse(S(cx + dx - rr, base + dy - rr, cx + dx + rr, base + dy + rr), fill=LEAF)
    for dx, dy, rr in ((-70, -352, 76), (30, -392, 80), (96, -332, 62), (-6, -302, 70)):
        d.ellipse(S(cx + dx - rr, base + dy - rr, cx + dx + rr, base + dy + rr), fill=LEAF_L)
    for dx, dy, rr in ((-42, -272, 54), (72, -278, 48)):
        d.ellipse(S(cx + dx - rr, base + dy - rr, cx + dx + rr, base + dy + rr), fill=LEAF_D)
    for (mx, my, mr) in ((-84, -238, 22), (-10, -260, 24), (66, -230, 21),
                         (118, -272, 20), (-52, -198, 19), (30, -188, 18)):
        d.ellipse(S(cx + mx - mr, base + my - mr * 1.18, cx + mx + mr,
                    base + my + mr * 1.18), fill=GOLD)
        d.ellipse(S(cx + mx - mr * 0.5, base + my - mr * 0.9, cx + mx + mr * 0.2,
                    base + my - mr * 0.1), fill=GOLD_L)
        d.line(S(cx + mx, base + my - mr * 1.2, cx + mx + 4, base + my - mr * 1.7),
               fill=LEAF_D, width=int(4 * SS))


def dawn_bg():
    im, d = new_art()
    celestial(d, *SUN_C)
    clouds(d, 44, seed=9, n=4)
    d.polygon(S(0, HORIZON_Y, 0, 1128, 130, 1090, 320, 1140, 500, 1104, 660, 1150,
                820, 1110, 980, 1146, 1080, 1122, 1080, HORIZON_Y), fill=HILL1)
    d.polygon(S(0, HORIZON_Y, 0, 1180, 170, 1146, 360, 1186, 540, 1158, 730, 1194,
                900, 1164, 1080, 1192, 1080, HORIZON_Y), fill=HILL2)
    house(d)
    mango_tree(d)
    courtyard(d)
    return done(im)


# ----------------------------------------------------- screen-space rays
_RAYS = {}


def build_rays():
    h, w = H // 4, W // 4
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xx = xx * 4.0 + 2.0
    yy = yy * 4.0 + 2.0
    dx = xx - SUN_C[0]
    dy = yy - SUN_C[1]
    dist = np.hypot(dx, dy)
    _RAYS["ang"] = np.arctan2(dy, dx).astype(np.float32)
    _RAYS["fall"] = (np.exp(-dist / (0.46 * H)) * np.clip(dist / 80.0, 0.0, 1.0)).astype(np.float32)


def sun_rays(img, t, k=1.0):
    """a slow fan of dawn rays leaving the sun, fading with distance"""
    if k <= 0.01:
        return img
    if not _RAYS:
        build_rays()
    ang = _RAYS["ang"]
    fan = (0.55 * (0.5 + 0.5 * np.cos(5.0 * ang + t * 0.22))
           + 0.30 * (0.5 + 0.5 * np.cos(9.0 * ang - t * 0.31 + 1.1))
           + 0.15 * (0.5 + 0.5 * np.cos(14.0 * ang + t * 0.44 + 2.2)))
    beam = np.clip(fan, 0.0, 1.0) ** 2.6
    a = beam * _RAYS["fall"] * (0.62 * k)
    small = Image.fromarray((np.clip(a, 0.0, 1.0) * 255).astype(np.uint8))
    al = np.asarray(small.resize((W, H), Image.BILINEAR), np.float32) / 255.0
    arr = np.asarray(img.convert("RGB"), np.float32)
    arr = arr + al[..., None] * np.array([255.0, 226.0, 176.0], np.float32)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def shaft(img, t, k, cx=430, top_w=180, bot_w=64, y_bot=1430):
    """a soft shaft of light coming down onto her palm (drawn at 1/4 res
    and upscaled, so its edges are soft)"""
    if k <= 0.01:
        return
    sw, sh = W // 4, H // 4
    lay = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, x1 = cx / 4.0, cx / 4.0
    d.polygon([(x0 - top_w / 4, 0), (x0 + top_w / 4, 0),
               (x1 + bot_w / 4, y_bot / 4), (x1 - bot_w / 4, y_bot / 4)],
              fill=(255, 238, 178, int(64 * k)))
    d.polygon([(x0 - top_w / 9, 0), (x0 + top_w / 9, 0),
               (x1 + bot_w / 9, y_bot / 4), (x1 - bot_w / 9, y_bot / 4)],
              fill=(255, 248, 208, int(70 * k)))
    img.alpha_composite(lay.resize((W, H), Image.BILINEAR))


# ---------------------------------------------------------- the people
WCX, WBASE, WS = 430, 1706, 1.50     # Karaikkal Ammaiyar
DCX, DBASE, DS = 812, 1716, 1.50     # the hungry Shiva devotee
HCX, HBASE, HS = 152, 1712, 1.42     # her husband, the merchant

SARI, SARI_D, BORDER, BLOUSE = (178, 46, 54), (126, 28, 40), (244, 190, 66), (44, 108, 92)
DHOTI_S, DHOTI_SD = (226, 132, 46), (186, 100, 34)
VESHTI, ANGAV, ANGAV_D = (244, 238, 218), (150, 44, 56), (232, 178, 68)
ASH = (242, 238, 224)


def Q(*v):
    """1x coordinates for the per-frame layers (the static art is 2x, these are not)"""
    return tuple(int(round(x)) for x in v)


def w_hand(arm):
    return {"hold": (50, -208), "give": (58, -162), "fold": (2, -142),
            "down": (28, -116)}[arm]


def d_hand(arm):
    return {"belly": (0, -126), "take": (-56, -158), "eat": (-4, -194),
            "bless": (0, -240), "fold": (0, -142)}[arm]


def h_hand(arm):
    return {"ask": (56, -150), "fold": (0, -140)}[arm]


def _arm(d, cx, base, s, side, hx, hy, col, wd=13, ex=None, ey=None):
    """a sleeve from the shoulder through an elbow to the hand point
    (offsets in s units). The elbow defaults to the midpoint pushed out."""
    sx, sy = cx + side * 18 * s, base - 164 * s
    px, py = cx + hx * s, base + hy * s
    if ex is None:
        ex = (18 + hx) / 2 + side * 16
    if ey is None:
        ey = (-164 + hy) / 2
    mx, my = cx + ex * s, base + ey * s
    d.line(Q(sx, sy, mx, my), fill=col, width=int(wd * s))
    d.line(Q(mx, my, px, py), fill=col, width=int(wd * s))
    d.ellipse(Q(mx - 7 * s, my - 7 * s, mx + 7 * s, my + 7 * s), fill=col)
    d.ellipse(Q(px - 11 * s, py - 11 * s, px + 11 * s, py + 11 * s), fill=SKIN)


def woman(lay, cx, base, s=1.5, t=0.0, arm="hold"):
    d = ImageDraw.Draw(lay, "RGBA")
    d.ellipse(Q(cx - 26 * s, base - 10 * s, cx - 2 * s, base + 6 * s), fill=SKIN)
    d.ellipse(Q(cx + 2 * s, base - 10 * s, cx + 26 * s, base + 6 * s), fill=SKIN)
    d.polygon(Q(cx - 34 * s, base - 2 * s, cx + 34 * s, base - 2 * s,
                cx + 26 * s, base - 96 * s, cx - 26 * s, base - 96 * s), fill=SARI)
    d.polygon(Q(cx - 34 * s, base - 2 * s, cx + 34 * s, base - 2 * s,
                cx + 31 * s, base - 24 * s, cx - 31 * s, base - 24 * s), fill=BORDER)
    for k in range(3):
        d.line(Q(cx - 16 * s + k * 12 * s, base - 92 * s,
                 cx - 20 * s + k * 14 * s, base - 12 * s), fill=SARI_D, width=int(3 * s))
    d.rounded_rectangle(Q(cx - 25 * s, base - 176 * s, cx + 25 * s, base - 92 * s),
                        radius=int(13 * s), fill=BLOUSE)
    d.polygon(Q(cx - 26 * s, base - 172 * s, cx - 2 * s, base - 178 * s,
                cx + 30 * s, base - 120 * s, cx + 30 * s, base - 94 * s,
                cx + 2 * s, base - 98 * s, cx - 26 * s, base - 142 * s), fill=SARI)
    d.line(Q(cx - 24 * s, base - 170 * s, cx + 29 * s, base - 98 * s), fill=BORDER,
           width=int(4 * s))
    d.rectangle(Q(cx - 8 * s, base - 190 * s, cx + 8 * s, base - 170 * s),
                fill=shade(SKIN, 0.90))
    d.ellipse(Q(cx - 22 * s, base - 232 * s, cx + 22 * s, base - 184 * s), fill=SKIN)
    d.pieslice(Q(cx - 24 * s, base - 240 * s, cx + 24 * s, base - 200 * s), 180, 360,
               fill=HAIR)
    d.ellipse(Q(cx - 36 * s, base - 226 * s, cx - 12 * s, base - 202 * s), fill=HAIR)
    for k in range(4):
        d.ellipse(Q(cx - 34 * s + k * 6 * s, base - 230 * s + (k % 2) * 4 * s,
                    cx - 27 * s + k * 6 * s, base - 222 * s + (k % 2) * 4 * s),
                  fill=(250, 246, 232))
    d.ellipse(Q(cx - 11 * s, base - 214 * s, cx - 3 * s, base - 206 * s), fill=INK)
    d.ellipse(Q(cx + 5 * s, base - 214 * s, cx + 13 * s, base - 206 * s), fill=INK)
    d.ellipse(Q(cx - 2 * s, base - 206 * s, cx + 4 * s, base - 200 * s), fill=(200, 40, 44))
    d.arc(Q(cx - 9 * s, base - 202 * s, cx + 11 * s, base - 190 * s), 20, 160,
          fill=(120, 60, 50), width=int(3 * s))
    if arm == "hold":
        _arm(d, cx, base, s, +1, *w_hand("hold"), shade(BLOUSE, 0.94), 13, 44, -186)
        _arm(d, cx, base, s, -1, -36, -114, shade(BLOUSE, 0.86), 12, -38, -146)
    elif arm == "give":
        _arm(d, cx, base, s, +1, *w_hand("give"), shade(BLOUSE, 0.94), 13, 44, -160)
        _arm(d, cx, base, s, -1, -36, -114, shade(BLOUSE, 0.86), 12, -38, -146)
    elif arm == "fold":
        _arm(d, cx, base, s, +1, 4, -142, shade(BLOUSE, 0.90), 12, 34, -144)
        _arm(d, cx, base, s, -1, -4, -142, shade(BLOUSE, 0.86), 12, -34, -144)
    else:
        _arm(d, cx, base, s, +1, 36, -114, shade(BLOUSE, 0.90), 12, 38, -146)
        _arm(d, cx, base, s, -1, -36, -114, shade(BLOUSE, 0.86), 12, -38, -146)


def devotee(lay, cx, base, s=1.5, t=0.0, arm="belly", chew=0.0):
    d = ImageDraw.Draw(lay, "RGBA")
    d.ellipse(Q(cx - 24 * s, base - 10 * s, cx, base + 6 * s), fill=SKIN)
    d.ellipse(Q(cx + 2 * s, base - 10 * s, cx + 26 * s, base + 6 * s), fill=SKIN)
    d.polygon(Q(cx - 30 * s, base - 4 * s, cx + 30 * s, base - 4 * s,
                cx + 24 * s, base - 96 * s, cx - 24 * s, base - 96 * s), fill=DHOTI_S)
    for k in range(2):
        d.line(Q(cx - 12 * s + k * 14 * s, base - 90 * s,
                 cx - 16 * s + k * 16 * s, base - 14 * s), fill=DHOTI_SD,
               width=int(3 * s))
    d.rounded_rectangle(Q(cx - 25 * s, base - 174 * s, cx + 25 * s, base - 92 * s),
                        radius=int(14 * s), fill=SKIN)
    for k in range(3):
        d.line(Q(cx - 18 * s, base - (160 - k * 16) * s, cx + 18 * s,
                 base - (154 - k * 16) * s), fill=ASH, width=int(5 * s))
    for k in range(5):
        d.ellipse(Q(cx - 12 * s + k * 6 * s, base - 176 * s + abs(k - 2) * 3 * s,
                    cx - 5 * s + k * 6 * s, base - 169 * s + abs(k - 2) * 3 * s),
                  fill=(122, 74, 40))
    d.rectangle(Q(cx - 8 * s, base - 190 * s, cx + 8 * s, base - 168 * s),
                fill=shade(SKIN, 0.90))
    d.ellipse(Q(cx - 22 * s, base - 230 * s, cx + 22 * s, base - 182 * s), fill=SKIN)
    d.pieslice(Q(cx - 24 * s, base - 238 * s, cx + 24 * s, base - 198 * s), 180, 360,
               fill=HAIR)
    d.ellipse(Q(cx - 14 * s, base - 264 * s, cx + 14 * s, base - 232 * s), fill=HAIR)
    d.line(Q(cx, base - 264 * s, cx, base - 278 * s), fill=HAIR, width=int(5 * s))
    d.line(Q(cx - 8 * s, base - 216 * s, cx + 8 * s, base - 216 * s), fill=ASH,
           width=int(5 * s))
    d.ellipse(Q(cx - 11 * s, base - 212 * s, cx - 3 * s, base - 204 * s), fill=INK)
    d.ellipse(Q(cx + 5 * s, base - 212 * s, cx + 13 * s, base - 204 * s), fill=INK)
    mo = 5 * s + 9 * s * chew
    d.ellipse(Q(cx - 8 * s, base - 200 * s, cx + 8 * s, base - 200 * s + mo),
              fill=(96, 44, 40))
    d.line(Q(cx - 46 * s, base - 252 * s, cx - 38 * s, base + 2 * s),
           fill=(128, 86, 46), width=int(9 * s))
    if arm == "belly":
        _arm(d, cx, base, s, -1, -12, -120, SKIN, 12, -36, -136)
        _arm(d, cx, base, s, +1, 12, -120, SKIN, 12, 36, -136)
    elif arm == "take":
        _arm(d, cx, base, s, -1, *d_hand("take"), SKIN, 12, -38, -150)
        _arm(d, cx, base, s, +1, 30, -118, SKIN, 12, 38, -138)
    elif arm == "eat":
        _arm(d, cx, base, s, -1, *d_hand("eat"), SKIN, 12, -32, -168)
        _arm(d, cx, base, s, +1, 30, -118, SKIN, 12, 38, -138)
    elif arm == "bless":
        _arm(d, cx, base, s, -1, -34, -240, SKIN, 12, -44, -204)
        _arm(d, cx, base, s, +1, 34, -240, SKIN, 12, 44, -204)
    else:
        _arm(d, cx, base, s, -1, -4, -142, SKIN, 12, -34, -140)
        _arm(d, cx, base, s, +1, 4, -142, SKIN, 12, 34, -140)


def husband(lay, cx, base, s=1.42, t=0.0, arm="ask"):
    d = ImageDraw.Draw(lay, "RGBA")
    d.ellipse(Q(cx - 24 * s, base - 10 * s, cx, base + 6 * s), fill=SKIN)
    d.ellipse(Q(cx + 2 * s, base - 10 * s, cx + 26 * s, base + 6 * s), fill=SKIN)
    d.polygon(Q(cx - 30 * s, base - 2 * s, cx + 30 * s, base - 2 * s,
                cx + 24 * s, base - 100 * s, cx - 24 * s, base - 100 * s), fill=VESHTI)
    d.polygon(Q(cx - 30 * s, base - 2 * s, cx + 30 * s, base - 2 * s,
                cx + 28 * s, base - 18 * s, cx - 28 * s, base - 18 * s), fill=ANGAV_D)
    for k in range(2):
        d.line(Q(cx - 12 * s + k * 14 * s, base - 94 * s,
                 cx - 16 * s + k * 16 * s, base - 16 * s), fill=shade(VESHTI, 0.88),
               width=int(3 * s))
    d.rounded_rectangle(Q(cx - 25 * s, base - 176 * s, cx + 25 * s, base - 96 * s),
                        radius=int(13 * s), fill=ANGAV)
    d.line(Q(cx - 25 * s, base - 128 * s, cx + 25 * s, base - 128 * s),
           fill=ANGAV_D, width=int(6 * s))
    d.line(Q(cx - 25 * s, base - 152 * s, cx + 25 * s, base - 152 * s),
           fill=ANGAV_D, width=int(4 * s))
    d.rectangle(Q(cx - 8 * s, base - 190 * s, cx + 8 * s, base - 172 * s),
                fill=shade(SKIN, 0.90))
    d.ellipse(Q(cx - 22 * s, base - 232 * s, cx + 22 * s, base - 184 * s), fill=SKIN)
    d.pieslice(Q(cx - 24 * s, base - 240 * s, cx + 24 * s, base - 200 * s), 180, 360,
               fill=HAIR)
    d.ellipse(Q(cx - 12 * s, base - 250 * s, cx + 12 * s, base - 228 * s), fill=HAIR)
    d.ellipse(Q(cx - 11 * s, base - 214 * s, cx - 3 * s, base - 206 * s), fill=INK)
    d.ellipse(Q(cx + 5 * s, base - 214 * s, cx + 13 * s, base - 206 * s), fill=INK)
    d.line(Q(cx - 10 * s, base - 196 * s, cx + 10 * s, base - 196 * s),
           fill=(60, 44, 40), width=int(5 * s))
    for k in range(3):
        d.ellipse(Q(cx - 4 * s + k * 5 * s, base - 178 * s, cx + k * 5 * s,
                    base - 168 * s), fill=(232, 190, 80))
    if arm == "ask":
        _arm(d, cx, base, s, +1, *h_hand("ask"), shade(ANGAV, 0.92), 13, 42, -148)
        _arm(d, cx, base, s, -1, -32, -118, shade(ANGAV, 0.86), 12, -36, -146)
    else:
        _arm(d, cx, base, s, +1, 4, -140, shade(ANGAV, 0.92), 12, 32, -142)
        _arm(d, cx, base, s, -1, -4, -140, shade(ANGAV, 0.86), 12, -32, -142)


def mango(lay, cx, cy, r, k=1.0):
    """a ripe mango: gold body, a light shoulder, a leaf"""
    if k <= 0.02:
        return
    d = ImageDraw.Draw(lay, "RGBA")
    rr = r * k
    d.ellipse(Q(cx - rr, cy - rr * 1.15, cx + rr, cy + rr * 1.15), fill=(238, 158, 40))
    d.ellipse(Q(cx - rr * 0.62, cy - rr * 0.86, cx + rr * 0.28, cy - rr * 0.02),
              fill=(255, 208, 96))
    d.ellipse(Q(cx - rr * 0.5, cy - rr * 0.7, cx - rr * 0.1, cy - rr * 0.3),
              fill=(255, 240, 186))
    d.line(Q(cx + rr * 0.1, cy - rr * 1.1, cx + rr * 0.42, cy - rr * 1.5),
           fill=LEAF_D, width=int(max(3, r * 0.12)))
    d.polygon(Q(cx + rr * 0.42, cy - rr * 1.5, cx + rr * 0.95, cy - rr * 1.62,
                cx + rr * 0.7, cy - rr * 1.22), fill=LEAF)


def plate(img, t, n=2):
    """the brass plate of mangoes on the courtyard floor (2 -> 1)"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    px, py = 560, 1836
    d.ellipse(Q(px - 96, py - 22, px + 96, py + 26), fill=(196, 150, 66))
    d.ellipse(Q(px - 80, py - 16, px + 80, py + 16), fill=(226, 184, 96))
    d.ellipse(Q(px - 62, py - 12, px + 62, py + 8), fill=(178, 132, 58))
    if n >= 1:
        mango(lay, px - 34, py - 14, 30)
    if n >= 2:
        mango(lay, px + 26, py - 10, 28)
    img.alpha_composite(lay)


def sparkles(img, cx, cy, t, k, n=10, rad=150):
    if k <= 0.02:
        return
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(n):
        p = (t * 0.55 + i / n) % 1.0
        ang = i * 2.399 + t * 0.45
        rr = rad * (0.30 + 0.70 * p)
        x = cx + math.cos(ang) * rr
        y = cy + math.sin(ang) * rr * 0.9 - p * 60
        a = int(230 * k * (1 - p) * (0.55 + 0.45 * math.sin(t * 9.0 + i * 2.1)))
        if a <= 0:
            continue
        s = 5 + 5 * (1 - p)
        d.line((x - s, y, x + s, y), fill=(255, 242, 194, a), width=3)
        d.line((x, y - s, x, y + s), fill=(255, 242, 194, a), width=3)


def lamp_flame(img, t):
    """the little clay lamp on the doorstep, flickering"""
    flame(img, HOUSE_X0 + (HOUSE_X1 - HOUSE_X0) // 2 + 114, HOUSE_BASE - 10, 22, 34, t, 1.7)
    add_glow(img, GLOW_S, HOUSE_X0 + (HOUSE_X1 - HOUSE_X0) // 2 + 114,
             HOUSE_BASE - 26, 0.16 + 0.03 * math.sin(t * 7.0))


def dusk_flies(img, t, n=0):
    """(kept for the shared ambient() helper - this is a dawn scene)"""
    return


def sky_birds(img, t, n=0):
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


def ease_io(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


# --------------------------------------------------------------- the Short
TEXT = {
    "b1": ["பசியோடு வந்தவருக்கு", "மாங்காய் கொடுத்தாள்!"],
    "b2": ["இரண்டு மாங்காயில் ஒன்றை", "அவருக்கே கொடுத்தாள்"],
    "b3": ["கணவன் மற்றொன்றை கேட்டான்", "இறைவன் மாங்காய் தந்தான்"],
    "b4": ["உள்ளத்தில் அன்பு இருந்தால்", "இறைவன் கை கொடுப்பான்"],
    "b5": ["New Shorts daily on YouTube"],
}

L = {
    "hook": hook_layer(TEXT["b1"], 80),
    "b2": line_layer(TEXT["b2"], 68),
    "b3": line_layer(TEXT["b3"], 68),
    "b4": line_layer(TEXT["b4"], 82, fill=ACCENT),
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
    BG["wide"] = dawn_bg()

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


def paper_finish(img):
    if _GRAIN is None:
        build_look()
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    arr = arr * _VIG[..., None] + _GRAIN[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def frame(i):
    t = i / FPS
    img = BG["wide"].copy()
    draw_clouds(img, t)
    birds(img, t)
    img = sun_rays(img, t, 1.0)
    lamp_flame(img, t)

    b2t, b3t, b4t, b5t = BEAT_T[1][0], BEAT_T[2][0], BEAT_T[3][0], BEAT_T[4][0]
    T_GIVE0 = b2t + 0.45          # her arm swings out to give
    T_FLY0 = b2t + 0.62           # the mango leaves her hand
    T_FLY1 = b2t + 1.60           # and lands in his
    T_EAT1 = b2t + 3.15           # he has eaten it
    T_HIN0 = b3t + 0.05           # her husband walks in from the left
    T_HIN1 = b3t + 0.62
    T_ASK1 = b3t + 1.95           # he has asked; the sky opens
    T_MANGO = b3t + 2.55          # the new mango is in her palm

    w_sway = math.sin(t * 1.5) * 2.0
    d_sway = math.sin(t * 1.3 + 0.7) * 1.6
    h_sway = math.sin(t * 1.4 + 1.4) * 1.6

    # ---- who is doing what
    if t < T_GIVE0:
        w_arm = "hold"
    elif t < T_FLY1:
        w_arm = "give"
    elif t < T_MANGO:
        w_arm = "down"
    else:
        w_arm = "hold"

    if t < T_FLY0:
        d_arm, chew = "belly", 0.0
    elif t < T_FLY1:
        d_arm, chew = "take", 0.0
    elif t < T_EAT1:
        d_arm, chew = "eat", 0.5 + 0.5 * math.sin((t - T_FLY1) * 9.0)
    elif t < T_MANGO:
        d_arm, chew = "bless", 0.0
    else:
        d_arm, chew = "fold", 0.0

    h_arm = "ask" if t < T_ASK1 else "fold"
    h_on = t >= T_HIN0
    h_x = HCX
    if h_on:
        h_x = -100 + (HCX + 100) * ease_out((t - T_HIN0) / (T_HIN1 - T_HIN0))

    # ---- the mango in the air / in a hand
    w_hx, w_hy = w_hand(w_arm)
    w_px = WCX + w_sway + w_hx * WS
    w_py = WBASE + w_hy * WS
    d_hx, d_hy = d_hand(d_arm)
    d_px = DCX + d_sway + d_hx * DS
    d_py = DBASE + d_hy * DS

    mx, my, mk = None, None, 0.0
    if t < T_FLY0:
        mx, my, mk = w_px, w_py, 1.0
    elif t < T_FLY1:
        p = (t - T_FLY0) / (T_FLY1 - T_FLY0)
        e = ease_io(p)
        mx = w_px + (d_px - w_px) * e
        my = w_py + (d_py - w_py) * e - math.sin(e * math.pi) * 96
        mk = 1.0
    elif t < T_EAT1:
        p = (t - T_FLY1) / (T_EAT1 - T_FLY1)
        mx, my, mk = d_px, d_py, max(0.15, 1.0 - 0.85 * p)
    elif t >= T_MANGO:
        p = min(1.0, (t - T_MANGO) / 0.34)
        pop = 1.0 + 0.28 * math.sin(p * math.pi) if p < 1.0 else 1.0
        mx, my, mk = w_px, w_py, min(1.0, p * 1.6) * pop

    shaft_k = 0.0 if t < T_ASK1 else min(1.0, (t - T_ASK1) / 0.9)
    glow_k = 0.0 if t < T_MANGO else min(1.0, (t - T_MANGO) / 0.5)
    spark_k = glow_k

    # ---- the light of the turn: the shaft comes down to her palm
    if shaft_k > 0.01:
        shaft(img, t, shaft_k, cx=WCX + w_sway)
        add_glow(img, GLOW_L, WCX + w_sway, WBASE - 200, 0.30 * glow_k)

    plate(img, t, 2 if t < T_FLY1 else 1)

    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if h_on:
        husband(lay, h_x + h_sway, HBASE, HS, t, h_arm)
    devotee(lay, DCX + d_sway, DBASE, DS, t, d_arm, chew)
    woman(lay, WCX + w_sway, WBASE, WS, t, w_arm)
    img.alpha_composite(lay)

    if mx is not None:
        lay2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        mango(lay2, mx, my, 34, mk)
        img.alpha_composite(lay2)
        if glow_k > 0.01:
            add_glow(img, GLOW_S, mx, my, 0.55 * glow_k)
            sparkles(img, mx, my, t, spark_k)
    ambient(img, t)

    if t < BEAT_T[1][0]:                     # 1 hook - the dawn courtyard, no fade
        img = camera(boil(img, i), t)
        centered(img, L["hook"], TEXT_AT)

    elif t < BEAT_T[2][0]:                   # 2 setup - the mango passes to the devotee
        tl = t - BEAT_T[1][0]
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b2"], TEXT_AT + 10, tl)

    elif t < BEAT_T[3][0]:                   # 3 turn - the husband asks, the mango comes
        tl = t - BEAT_T[2][0]
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b3"], TEXT_AT + 10, tl)

    elif t < BEAT_T[4][0]:                   # 4 moral - the light blooms on her palm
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
    "பசியோடு வந்தவருக்கு மாங்காய் கொடுத்தாள்!",
    "வீட்டில் இருந்த இரண்டு மாங்காயில் ஒன்றை, பசியோடு வந்த சிவனடியாருக்கு கொடுத்தாள்.",
    "கணவன் வந்து மற்றொன்றை கேட்டான். அப்போது இறைவன் அவள் கையில் புது மாங்காய் தந்தான்.",
    "உள்ளத்தில் அன்பு இருந்தால், இறைவன் கை கொடுப்பான்.",
    "தினமும் புதிய கதை. சப்ஸ்கிரைப் பண்ணுங்கள்!",
]
VO_SPEED = [1.05, 1.06, 1.06, 1.08, 1.05]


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


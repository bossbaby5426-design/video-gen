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

PALETTE = os.environ.get("STORY_PALETTE", "day")   # dawn | day | golden | dusk | night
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

# ------------------------------------ the dry field that waited for the rain
# Story: "முயற்சி நிற்காத போது வானமே திறக்கும்" - a Tamil village is told the
# rain will not come for fifty years. The whole village stops working; one
# farmer keeps ploughing every day. "If I stop now, how will I plough after
# fifty years?" he asks. In the moral beat the rain bank rolls in, the rain
# falls, puddles shine and green shoots come up all over the field.
#
# Day light: a hot sun top-left (clear of the caption block), white clouds
# drifting, two hill lines, a banyan on the left, three huts and a small
# temple gopuram on the horizon, and a dry cracked field filling the lower
# third with a farmer, two white bulls and a wooden plough creeping right.
# Rain beat: a dark cloud bank rolls in, the sky darkens, rain falls, puddles
# and sprouts appear.

FIELD_Y = 1220                      # horizon / the top of the dry field
SUN_C = (128, 150, 58)              # the hot sun, top-left, above the caption
TREE_X, TREE_BASE = 178, 1222
HUTS = [(372, 468, 1222), (498, 586, 1224), (610, 700, 1226)]
GOP_CX, GOP_BASE, GOP_W, GOP_H = 826, 1226, 88, 178
TEAM_Y = 1706                       # the ground line the plough team walks on
TEAM_SPEED = 8.0                    # px per second the team creeps to the right
VILL = [(806, 1448, 0.92, (86, 122, 172)), (912, 1472, 1.0, (168, 84, 96)),
        (992, 1430, 0.86, (196, 150, 70))]

RNDF = random.Random(20270101)
SPROUTS = [(RNDF.randint(30, W - 30), RNDF.randint(FIELD_Y + 44, H - 24),
            RNDF.uniform(0.72, 1.16)) for _ in range(74)]
PUDDLES = [(210, 1470, 120, 30), (720, 1540, 150, 34), (330, 1810, 170, 40),
           (860, 1850, 150, 34), (560, 1330, 96, 22)]


def dry_field(d):
    """the dry soil: a warm band from the horizon down, furrows, cracks, pebbles"""
    for y in range(FIELD_Y, H):
        p = (y - FIELD_Y) / (H - FIELD_Y)
        c = tuple(min(255, int(GROUND[i] * (0.90 + 0.12 * p) + GROUND_EDGE[i] * (0.18 * (1 - p))))
                  for i in range(3))
        d.rectangle((0, y * SS, W * SS, (y + 1) * SS + 1), fill=c)
    # a pale haze band under the horizon so the field does not start with a hard cut
    for k in range(22):
        a = int(70 * (1 - k / 22))
        d.rectangle((0, (FIELD_Y - 10 + k) * SS, W * SS, (FIELD_Y - 9 + k) * SS),
                    fill=(238, 228, 198, a))
    rnd = random.Random(77)
    # furrows: long shallow lines running across the field
    for k in range(13):
        y = FIELD_Y + 34 + k * 52 + rnd.randint(-8, 8)
        x0 = rnd.randint(-40, 110)
        x1 = W - rnd.randint(-20, 150)
        d.line(S(x0, y, x1, y + rnd.randint(-8, 8)), fill=shade(GROUND, 0.82), width=int(6 * SS))
    # cracks
    for k in range(64):
        x = rnd.randint(10, W - 10)
        y = rnd.randint(FIELD_Y + 40, H - 30)
        ln = rnd.randint(26, 96)
        ang = rnd.uniform(-0.5, 0.5) + (math.pi if rnd.random() < 0.5 else 0)
        pts = [(x, y)]
        for j in range(3):
            x += math.cos(ang) * ln / 3 + rnd.uniform(-8, 8)
            y += math.sin(ang) * ln / 3 + rnd.uniform(-6, 6)
            pts.append((x, y))
        d.line(S(*[c for p in pts for c in p]), fill=shade(GROUND, 0.68), width=int(4 * SS))
    # pebbles
    for k in range(46):
        x = rnd.randint(16, W - 16)
        y = rnd.randint(FIELD_Y + 50, H - 20)
        r = rnd.randint(4, 9)
        d.ellipse(S(x - r, y - r * 0.6, x + r, y + r * 0.6), fill=shade(GROUND_EDGE, 0.82))
    # a few dry tufts on the far edge
    for k in range(14):
        grass_tuft(d, 60 + k * 72, FIELD_Y + 26, 0.42, shade(GROUND, 0.70))


def tree(d):
    cx, base = TREE_X, TREE_BASE
    trunk = shade(HUT_WALL, 0.74)
    d.polygon(S(cx - 32, base, cx - 18, base - 150, cx + 18, base - 150, cx + 32, base), fill=trunk)
    for k in range(5):
        x = cx - 100 + k * 50
        d.line(S(x, base - 150, x + (k - 2) * 4, base - 44), fill=shade(trunk, 0.86), width=int(4 * SS))
    for dx, dy, rr in ((-92, -150, 96), (0, -206, 110), (96, -158, 92),
                       (-42, -258, 80), (56, -266, 76)):
        d.ellipse(S(cx + dx - rr, base + dy - rr, cx + dx + rr, base + dy + rr), fill=HILL2)
    for dx, dy, rr in ((-70, -194, 74), (20, -236, 78), (86, -188, 62)):
        d.ellipse(S(cx + dx - rr, base + dy - rr, cx + dx + rr, base + dy + rr),
                  fill=shade(HILL2, 1.20))


def hut(d, x0, x1, base, h=112):
    d.rectangle(S(x0, base - h, x1, base), fill=HUT_WALL)
    d.rectangle(S(x0, base - h, x0 + 10, base), fill=shade(HUT_WALL, 0.74))
    mid = (x0 + x1) // 2
    d.polygon(S(x0 - 16, base - h + 4, mid, base - h - 54, x1 + 16, base - h + 4), fill=HUT_ROOF)
    d.polygon(S(x0 - 16, base - h + 4, mid, base - h - 54, mid, base - h + 4),
              fill=shade(HUT_ROOF, 0.80))
    d.line(S(x0 - 16, base - h + 4, x1 + 16, base - h + 4), fill=shade(HUT_ROOF, 0.62),
           width=int(5 * SS))
    d.rounded_rectangle(S(mid - 14, base - 46, mid + 14, base), radius=8 * SS, fill=HUT_DOOR)
    d.rounded_rectangle(S(x0 + 12, base - h + 26, x0 + 44, base - h + 58), radius=5 * SS,
                        fill=WIN_DARK)


def gopuram(d, cx, base, w, h):
    steps = 4
    for k in range(steps):
        ww = w * (1 - k * 0.19)
        y0 = base - h * (k + 1) / steps
        y1 = base - h * k / steps
        d.rectangle(S(cx - ww / 2, y0, cx + ww / 2, y1), fill=GOP_BAND if k % 2 else GOP_DARK)
        d.rectangle(S(cx - ww / 2, y0, cx - ww / 2 + 8, y1), fill=shade(GOP_DARK, 0.82))
    d.polygon(S(cx - w * 0.16, base - h, cx, base - h - 30, cx + w * 0.16, base - h), fill=GOP_DARK)
    d.line(S(cx, base - h - 30, cx, base - h - 54), fill=GOLD, width=int(5 * SS))
    d.ellipse(S(cx - 9, base - h - 68, cx + 9, base - h - 50), fill=GOLD_L)


def day_bg():
    im, d = new_art()
    celestial(d, *SUN_C)
    clouds(d, 44, seed=5, n=4)
    # two far hill lines
    d.polygon(S(0, FIELD_Y, 0, 1132, 120, 1092, 300, 1138, 470, 1108, 640, 1152,
                800, 1112, 980, 1148, 1080, 1120, 1080, FIELD_Y), fill=HILL1)
    d.polygon(S(0, FIELD_Y, 0, 1182, 160, 1150, 340, 1188, 520, 1160, 720, 1196,
                900, 1166, 1080, 1194, 1080, FIELD_Y), fill=HILL2)
    tree(d)
    for (x0, x1, b) in HUTS:
        hut(d, x0, x1, b)
    gopuram(d, GOP_CX, GOP_BASE, GOP_W, GOP_H)
    dry_field(d)
    return done(im)


# ------------------------------------------------------------ the plough team
def Q(*v):
    """1x coordinates for the per-frame layers (the static art is 2x, these are not)"""
    return tuple(int(round(x)) for x in v)

def bull(lay, cx, base, s, t, ph):
    d = ImageDraw.Draw(lay, "RGBA")
    hide = (242, 238, 228)
    hide_d = shade(hide, 0.84)
    for dx, f in ((-64, 0.0), (-40, math.pi), (42, math.pi * 0.5), (66, math.pi * 1.5)):
        sw = math.sin(t * 4.4 + ph + f) * 16 * s
        d.line(Q(cx + dx * s + sw, base - 78 * s, cx + dx * s + sw * 0.4, base),
               fill=hide_d, width=int(15 * s * SS))
        d.ellipse(Q(cx + dx * s + sw * 0.4 - 10 * s, base - 7 * s,
                    cx + dx * s + sw * 0.4 + 12 * s, base + 6 * s), fill=shade(hide, 0.60))
    d.rounded_rectangle(Q(cx - 88 * s, base - 150 * s, cx + 66 * s, base - 52 * s),
                        radius=30 * SS, fill=hide)
    d.ellipse(Q(cx + 2 * s, base - 180 * s, cx + 64 * s, base - 112 * s), fill=hide)
    d.rounded_rectangle(Q(cx - 88 * s, base - 110 * s, cx + 66 * s, base - 52 * s),
                        radius=26 * SS, fill=hide_d)
    d.line(Q(cx - 88 * s, base - 122 * s, cx - 108 * s, base - 76 * s), fill=hide_d,
           width=int(8 * s * SS))
    d.ellipse(Q(cx - 116 * s, base - 84 * s, cx - 98 * s, base - 62 * s), fill=hide_d)
    # neck wedge + head, set lower than the hump so the yoke rests on the hump
    d.polygon(Q(cx + 44 * s, base - 150 * s, cx + 92 * s, base - 146 * s,
                cx + 86 * s, base - 96 * s, cx + 44 * s, base - 88 * s), fill=hide)
    d.ellipse(Q(cx + 62 * s, base - 146 * s, cx + 124 * s, base - 90 * s), fill=hide)
    d.polygon(Q(cx + 112 * s, base - 124 * s, cx + 142 * s, base - 108 * s,
                cx + 110 * s, base - 98 * s), fill=hide_d)
    d.line(Q(cx + 76 * s, base - 142 * s, cx + 62 * s, base - 168 * s),
           fill=(226, 212, 172), width=int(9 * s))
    d.line(Q(cx + 98 * s, base - 144 * s, cx + 114 * s, base - 164 * s),
           fill=(226, 212, 172), width=int(9 * s))
    d.ellipse(Q(cx + 68 * s, base - 132 * s, cx + 84 * s, base - 114 * s), fill=hide_d)
    d.ellipse(Q(cx + 92 * s, base - 128 * s, cx + 104 * s, base - 116 * s), fill=INK)


def plough(lay, cx, base, s, t):
    d = ImageDraw.Draw(lay, "RGBA")
    wood = (122, 84, 46)
    # the yoke beam resting across the two bulls' necks
    d.line(Q(cx + 10, base - 148, cx + 330, base - 158), fill=wood, width=int(13 * s))
    # the body post from the beam down into the soil
    d.line(Q(cx + 14, base - 148, cx + 2, base + 6), fill=shade(wood, 1.10),
           width=int(13 * s))
    # the share turning the soil
    d.polygon(Q(cx - 34, base + 4, cx + 20, base + 18, cx + 10, base + 40, cx - 44, base + 26),
              fill=shade(wood, 0.70))
    # the handle the farmer holds
    d.line(Q(cx + 2, base - 40 * s, cx - 30, base - 132 * s), fill=shade(wood, 1.18),
           width=int(11 * s))
    d.ellipse(Q(cx - 44, base - 12, cx + 4, base + 26), fill=shade(GROUND, 0.74))


def person(lay, cx, base, s=1.0, shirt=(196, 122, 62), dhoti=(240, 232, 208),
           arm="fold", t=0.0, ph=0.0, walk=0.0, turban=True):
    d = ImageDraw.Draw(lay, "RGBA")
    sw = math.sin(t * 4.2 + ph) * 10 * s * walk
    d.ellipse(Q(cx - 26 * s + sw, base - 10 * s, cx - 2 * s + sw, base + 6 * s), fill=SKIN)
    d.ellipse(Q(cx + 2 * s - sw, base - 10 * s, cx + 26 * s - sw, base + 6 * s), fill=SKIN)
    d.polygon(Q(cx - 30 * s, base - 8 * s, cx + 30 * s, base - 8 * s,
                cx + 24 * s, base - 96 * s, cx - 24 * s, base - 96 * s), fill=dhoti)
    d.line(Q(cx, base - 88 * s, cx + 4 * s, base - 14 * s), fill=shade(dhoti, 0.86),
           width=int(4 * s * SS))
    d.rounded_rectangle(Q(cx - 25 * s, base - 172 * s, cx + 25 * s, base - 92 * s),
                        radius=int(14 * s * SS), fill=shirt)
    sh_y = base - 158 * s
    if arm == "plough":
        d.line(Q(cx - 20 * s, sh_y, cx - 34 * s, base - 126 * s), fill=shirt,
               width=int(15 * s * SS))
        d.line(Q(cx + 18 * s, sh_y, cx - 26 * s, base - 132 * s), fill=shade(shirt, 0.88),
               width=int(14 * s * SS))
        d.ellipse(Q(cx - 42 * s, base - 138 * s, cx - 24 * s, base - 120 * s), fill=SKIN)
    elif arm == "up":
        d.line(Q(cx - 20 * s, sh_y, cx - 34 * s, base - 208 * s), fill=shirt,
               width=int(15 * s * SS))
        d.line(Q(cx + 20 * s, sh_y, cx + 34 * s, base - 208 * s), fill=shirt,
               width=int(15 * s * SS))
        d.ellipse(Q(cx - 44 * s, base - 224 * s, cx - 22 * s, base - 200 * s), fill=SKIN)
        d.ellipse(Q(cx + 22 * s, base - 224 * s, cx + 44 * s, base - 200 * s), fill=SKIN)
    else:
        d.line(Q(cx - 22 * s, sh_y, cx + 20 * s, base - 136 * s), fill=shade(shirt, 0.86),
               width=int(12 * s * SS))
        d.line(Q(cx + 22 * s, sh_y, cx - 20 * s, base - 136 * s), fill=shade(shirt, 0.86),
               width=int(12 * s * SS))
    d.rectangle(Q(cx - 8 * s, base - 186 * s, cx + 8 * s, base - 168 * s), fill=shade(SKIN, 0.88))
    d.ellipse(Q(cx - 22 * s, base - 226 * s, cx + 22 * s, base - 180 * s), fill=SKIN)
    d.pieslice(Q(cx - 23 * s, base - 234 * s, cx + 23 * s, base - 196 * s), 180, 360, fill=HAIR)
    if turban:
        d.rounded_rectangle(Q(cx - 25 * s, base - 238 * s, cx + 25 * s, base - 214 * s),
                            radius=int(12 * s * SS), fill=(246, 240, 220))
        d.line(Q(cx - 24 * s, base - 223 * s, cx + 24 * s, base - 223 * s),
               fill=(208, 192, 158), width=int(3 * s * SS))
    d.ellipse(Q(cx - 11 * s, base - 206 * s, cx - 4 * s, base - 199 * s), fill=INK)
    d.ellipse(Q(cx + 4 * s, base - 206 * s, cx + 11 * s, base - 199 * s), fill=INK)
    d.line(Q(cx - 10 * s, base - 192 * s, cx + 10 * s, base - 192 * s), fill=(60, 44, 40),
           width=int(5 * s * SS))


def team(img, t):
    """the farmer, the plough and the two white bulls, creeping slowly right"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    xoff = t * TEAM_SPEED
    base = TEAM_Y
    # the furrow the share has just turned
    d = ImageDraw.Draw(lay, "RGBA")
    fx = 400 + xoff
    for dy, wd, kk in ((0, 20, 0.72), (7, 13, 0.82), (-8, 12, 0.86)):
        d.line(Q(0, base + 16 + dy, fx, base + 16 + dy), fill=shade(GROUND, kk), width=wd)
    d.ellipse(Q(fx - 24, base + 2, fx + 28, base + 34), fill=shade(GROUND, 0.66))
    bull(lay, 424 + xoff, base, 1.0, t, 0.9)
    bull(lay, 700 + xoff, base, 1.0, t, 0.0)
    plough(lay, 396 + xoff, base, 1.0, t)
    person(lay, 296 + xoff, base, 1.0, shirt=(196, 122, 62), arm="plough", t=t, walk=1.0)
    # dust puffs behind the share
    for k in range(4):
        p = ((t * 0.55) + k / 4.0) % 1.0
        x = 380 + xoff - p * 96
        y = base - 8 - p * 30
        r = 8 + p * 22
        a = int(92 * (1 - p))
        if a > 0:
            d.ellipse((x - r, y - r * 0.7, x + r, y + r * 0.7), fill=(214, 190, 150, a))
    img.alpha_composite(lay)


def villagers(img, t):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for k, (x, base, s, shirt) in enumerate(VILL):
        bob = math.sin(t * 1.4 + k * 1.3) * 1.5
        person(lay, x, base + bob, s, shirt=shirt, dhoti=(238, 230, 206),
               arm="fold", t=t, ph=k, turban=(k != 1))
    img.alpha_composite(lay)


def storm(img, t, k):
    """the dark rain bank that rolls in from the right"""
    if k <= 0.01:
        return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    for i in range(15):
        cx = 40 + i * 74 + math.sin(t * 0.4 + i) * 10
        cy = 618 + 26 * math.sin(i * 1.7)
        r = 88 + (i % 3) * 26
        d.ellipse((cx - r, cy - r * 0.70, cx + r, cy + r * 0.70),
                  fill=(62, 70, 92, int(200 * k)))
    for i in range(13):
        cx = 30 + i * 82 + math.sin(t * 0.5 + i * 1.1) * 8
        cy = 586 + 18 * math.sin(i * 1.3)
        r = 62 + (i % 3) * 16
        d.ellipse((cx - r, cy - r * 0.62, cx + r, cy + r * 0.62),
                  fill=(104, 114, 140, int(120 * k)))
    for i in range(11):
        cx = 70 + i * 96
        cy = 700 + 16 * math.sin(i * 2.1)
        r = 90
        d.ellipse((cx - r, cy - r * 0.56, cx + r, cy + r * 0.56),
                  fill=(48, 54, 76, int(175 * k)))
    img.alpha_composite(lay)


def sky_veil(img, k):
    """the sky dims under the rain bank - only below the caption block"""
    if k <= 0.01:
        return
    lay = Image.new("RGBA", (W, HORIZON), (44, 56, 82, int(82 * k)))
    img.alpha_composite(lay, (0, 0))


def rain(img, t, k):
    if k <= 0.01:
        return
    d = ImageDraw.Draw(img, "RGBA")
    n = int(170 * k)
    for i in range(n):
        x = (i * 137.5 + t * (90 + (i % 3) * 26)) % (W + 80) - 40
        y = 560 + (i * 233.0 + t * (900 + (i % 5) * 120)) % 1340
        ln = 46 + (i % 4) * 16
        d.line((x, y, x - 12, y + ln), fill=(206, 228, 246, int(120 * k)), width=4)


def puddles(img, t, k):
    if k <= 0.01:
        return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    for i, (cx, cy, rx, ry) in enumerate(PUDDLES):
        g = min(1.0, max(0.0, k * 1.3 - i * 0.06))
        if g <= 0.02:
            continue
        d.ellipse((cx - rx * g, cy - ry * g, cx + rx * g, cy + ry * g),
                  fill=(126, 168, 200, int(150 * g)))
        d.ellipse((cx - rx * 0.7 * g, cy - ry * 0.55 * g, cx + rx * 0.5 * g, cy + ry * 0.2 * g),
                  fill=(168, 204, 228, int(120 * g)))
        rr = ((t * 0.9 + i * 0.37) % 1.0)
        d.ellipse((cx - rx * g * rr, cy - ry * g * rr * 0.4,
                   cx + rx * g * rr, cy + ry * g * rr * 0.4),
                  outline=(224, 240, 252, int(120 * (1 - rr) * g)), width=3)
    img.alpha_composite(lay)


def sprouts(img, t, k):
    if k <= 0.01:
        return
    d = ImageDraw.Draw(img, "RGBA")
    for i, (x, y, s) in enumerate(SPROUTS):
        g = min(1.0, max(0.0, k * 1.5 - (i % 7) * 0.05))
        if g <= 0.02:
            continue
        h = 44 * s * g
        sway = math.sin(t * 2.0 + i * 0.9) * 5 * s * g
        d.line((x, y, x + sway, y - h), fill=(72, 150, 74), width=int(5 * s))
        d.ellipse((x + sway - 15 * s * g, y - h - 16 * s * g, x + sway, y - h + 6 * s * g),
                  fill=(100, 180, 90))
        d.ellipse((x + sway, y - h - 16 * s * g, x + sway + 15 * s * g, y - h + 6 * s * g),
                  fill=(78, 160, 80))


def storm_k(t):
    if t < BEAT_T[2][0]:
        return 0.0
    if t < BEAT_T[3][0]:
        return 0.55 * min(1.0, (t - BEAT_T[2][0]) / 2.6)
    return 0.55 + 0.45 * min(1.0, (t - BEAT_T[3][0]) / 1.3)


def rain_k(t):
    return min(1.0, max(0.0, (t - BEAT_T[3][0]) / 1.1))


def dusk_flies(img, t, n=0):
    """(kept for the shared ambient() helper - this is a day scene)"""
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



# --------------------------------------------------------------- the Short
TEXT = {
    "b1": ["ஐம்பது வருஷம்", "மழை பெய்யாது!"],
    "b2": ["ஊரே வேலையை", "நிறுத்தியது"],
    "b3": ["நிறுத்தினா, நாளை", "எப்படி உழுவேன்?"],
    "b4": ["முயற்சி நிற்காத போது", "வானமே திறக்கும்"],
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
    BG["wide"] = day_bg()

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
    draw_clouds(img, t)
    birds(img, t)
    storm(img, t, storm_k(t))
    sky_veil(img, rain_k(t))
    puddles(img, t, rain_k(t))
    sprouts(img, t, rain_k(t))
    villagers(img, t)
    team(img, t)
    ambient(img, t)
    rain(img, t, rain_k(t))

    if t < BEAT_T[1][0]:                     # 1 hook - the dry field, no fade
        img = camera(boil(img, i), t)
        centered(img, L["hook"], TEXT_AT)

    elif t < BEAT_T[2][0]:                   # 2 setup - the village stops, he ploughs on
        tl = t - BEAT_T[1][0]
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b2"], TEXT_AT + 10, tl)

    elif t < BEAT_T[3][0]:                   # 3 turn - his answer, the rain bank gathers
        tl = t - BEAT_T[2][0]
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b3"], TEXT_AT + 10, tl)

    elif t < BEAT_T[4][0]:                   # 4 moral - the sky opens, rain and sprouts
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
    "ஐம்பது வருஷம் மழை பெய்யாது என்றார்கள்!",
    "ஊரே வேலையை நிறுத்தியது. ஒரே ஒருவன் மட்டும் தினமும் வந்து உழுதான்.",
    "நிறுத்தினா, ஐம்பது வருஷம் கழித்து எப்படி உழுவேன்? என்றான் அவன்.",
    "முயற்சி நிற்காத போது, வானமே திறக்கும்.",
    "தினமும் புதிய கதை. சப்ஸ்கிரைப் பண்ணுங்கள்!",
]
VO_SPEED = [1.0, 1.0, 1.0, 1.0, 1.0]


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


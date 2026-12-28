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
        celestial="sun", celestial_col=(255, 244, 196), celestial_pos=(300, 830, 105),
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


def scrim_layer(w, h, r=44, a=150):
    img = Image.new("RGBA", (w + 80, h + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((40, 30, 40 + w, 30 + h), radius=r, fill=(8, 12, 30, a))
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


STARS1 = star_field(11)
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

CAM_ZOOM = 0.06      # the camera pushes in by 6 % over the 20 s
CAM_DRIFT = 24       # px of sideways drift
CAM_RISE = 44        # px the frame rises over the Short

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
    for k in range(3):
        x = ((t * (70 + k * 18) + k * 460) % (W + 240)) - 120
        y = 560 + k * 52 + math.sin(t * 1.7 + k) * 10
        w = 16 + k * 4
        flap = math.sin(t * 9 + k * 1.7) * 0.55
        d.line((x - w, y - w * flap, x, y), fill=col + (200,), width=5)
        d.line((x, y, x + w, y - w * flap), fill=col + (200,), width=5)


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


def leaves(img, t, n=9):
    """a few leaves drifting down in the daylight palettes"""
    if CLOUD_COL is None:
        return
    d = ImageDraw.Draw(img, "RGBA")
    col = shade(HILL2, 0.9)
    for k in range(n):
        p = (t * 0.11 + k * 0.13) % 1.0
        x = (k * 167 + t * 26 + math.sin(t * 1.3 + k) * 30) % (W + 60) - 30
        y = -40 + p * 1250
        w = 10 + (k % 3) * 3
        d.ellipse((x - w, y - w * 0.55, x + w, y + w * 0.55), fill=col + (190,))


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



# ------------------------------------------------------ the night bedroom
# One room, one stage, lit three ways: the lamp dies (hook), the lamp burns
# warm (setup), the moon takes over (turn + moral). Everything the eye sees
# is drawn here - wall gradient, plank floor, rug, window with its own
# masked star field, curtains, bed, child, bedside table, lamp.

WALL_TOP = (14, 18, 44)
WALL_BOT = (32, 36, 78)
FLOOR_TOP = (56, 36, 48)
FLOOR_BOT = (28, 18, 28)
FLOOR_Y = 1400
WX0, WY0, WX1, WY1 = 652, 588, 1006, 1000
GLASS = (22, 32, 72)
WOOD, WOOD_D, WOOD_L = (116, 74, 48), (70, 44, 30), (156, 108, 72)
BLANKET, BLANKET_L = (162, 62, 66), (208, 108, 110)
SHEET = (238, 230, 218)
SKIN2 = (190, 120, 80)
LAMP_SHADE_OFF = (118, 96, 86)
LAMP_SHADE_ON = (255, 224, 148)

# the four glass panes (frame 26 px, mullion 14 px)
PANES = [(678, 614, 822, 787), (836, 614, 980, 787),
         (678, 801, 822, 974), (836, 801, 980, 974)]


def S2(*v):
    return tuple(int(x * SS) for x in v)


def _pane_stars(seed=5, per=7):
    rnd = random.Random(seed)
    pts = []
    for (x0, y0, x1, y1) in PANES:
        for _ in range(per):
            pts.append((rnd.randint(x0 + 10, x1 - 10), rnd.randint(y0 + 10, y1 - 10),
                        rnd.choice([2, 2, 3, 3, 4])))
    return pts


WIN_STARS = _pane_stars()
GLOW_COOL = glow_sprite(260, (150, 176, 255), 2.6)


def room_img():
    """wall gradient down to the floor line, then the floor gradient."""
    h, w = H * SS, W * SS
    ys = np.arange(h, dtype=np.float32) / SS
    t = np.clip(ys / FLOOR_Y, 0, 1)[:, None]
    top = np.array(WALL_TOP, np.float32)
    bot = np.array(WALL_BOT, np.float32)
    col = (top * (1 - t) + bot * t).astype(np.uint8)
    arr = np.zeros((h, w, 3), np.uint8)
    arr[:] = col[:, None, :]
    fy = int(FLOOR_Y * SS)
    ft = np.clip((ys[fy:] - FLOOR_Y) / (H - FLOOR_Y), 0, 1)[:, None]
    f0 = np.array(FLOOR_TOP, np.float32)
    f1 = np.array(FLOOR_BOT, np.float32)
    arr[fy:] = (f0 * (1 - ft) + f1 * ft).astype(np.uint8)[:, None, :]
    im = Image.fromarray(arr, "RGB")
    return im, ImageDraw.Draw(im, "RGBA")


def plank_floor(d):
    rnd = random.Random(5)
    d.rectangle(S2(0, FLOOR_Y - 26, W, FLOOR_Y), fill=(46, 50, 96, 255))
    d.line(S2(0, FLOOR_Y - 26, W, FLOOR_Y - 26), fill=(62, 68, 122, 255), width=int(4 * SS))
    y = FLOOR_Y
    while y < H:
        d.line(S2(0, y, W, y), fill=(24, 14, 22, 255), width=int(4 * SS))
        x = rnd.randint(80, 260)
        while x < W:
            d.line(S2(x, y, x, min(H, y + 92)), fill=(24, 14, 22, 200), width=int(3 * SS))
            x += rnd.randint(230, 400)
        for _ in range(4):
            gx = rnd.randint(0, W - 200)
            gy = y + rnd.randint(14, 76)
            d.line(S2(gx, gy, gx + rnd.randint(70, 180), gy),
                   fill=(70, 46, 58, 130), width=int(2 * SS))
        y += 92


def rug(d):
    cx, cy = 540, 1668
    d.ellipse(S2(cx - 430, cy - 118, cx + 430, cy + 118), fill=(88, 44, 56, 255))
    d.ellipse(S2(cx - 370, cy - 96, cx + 370, cy + 96), fill=(116, 60, 70, 255))
    d.ellipse(S2(cx - 290, cy - 72, cx + 290, cy + 72), fill=(88, 44, 56, 255))
    d.ellipse(S2(cx - 210, cy - 50, cx + 210, cy + 50), fill=(140, 78, 84, 255))
    d.ellipse(S2(cx - 120, cy - 26, cx + 120, cy + 26), fill=(96, 50, 60, 255))
    for k in range(-8, 9):                       # fringe
        fx = cx + k * 54
        d.line(S2(fx, cy - 122, fx, cy - 100), fill=(176, 132, 120, 200), width=int(4 * SS))


def window(d):
    # glass + the moon (the stars are drawn per frame, inside the panes only)
    d.rectangle(S2(WX0 + 20, WY0 + 20, WX1 - 20, WY1 - 20), fill=GLASS + (255,))
    mx, my, mr = 912, 700, 44
    d.ellipse(S2(mx - mr, my - mr, mx + mr, my + mr), fill=CELESTIAL_COL + (255,))
    d.ellipse(S2(mx - mr + 30, my - mr - 16, mx + mr + 30, my + mr - 16), fill=GLASS + (255,))
    # frame: outer border, mullions, sill
    d.rectangle(S2(WX0, WY0, WX1, WY0 + 26), fill=WOOD + (255,))
    d.rectangle(S2(WX0, WY1 - 26, WX1, WY1), fill=WOOD + (255,))
    d.rectangle(S2(WX0, WY0, WX0 + 26, WY1), fill=WOOD + (255,))
    d.rectangle(S2(WX1 - 26, WY0, WX1, WY1), fill=WOOD + (255,))
    cx, cy = (WX0 + WX1) // 2, (WY0 + WY1) // 2
    d.rectangle(S2(cx - 7, WY0, cx + 7, WY1), fill=WOOD + (255,))
    d.rectangle(S2(WX0, cy - 7, WX1, cy + 7), fill=WOOD + (255,))
    d.line(S2(WX0, WY0, WX1, WY0), fill=WOOD_L + (255,), width=int(4 * SS))
    d.line(S2(WX0, WY0, WX0, WY1), fill=WOOD_L + (255,), width=int(4 * SS))
    d.rectangle(S2(WX0 - 22, WY1, WX1 + 22, WY1 + 22), fill=WOOD_L + (255,))
    d.rectangle(S2(WX0 - 22, WY1 + 16, WX1 + 22, WY1 + 24), fill=WOOD_D + (255,))


def wall_picture(d):
    """a small framed picture on the left wall so it is not a blank slab"""
    x0, y0, x1, y1 = 96, 640, 268, 826
    d.rectangle(S2(x0 - 12, y0 - 12, x1 + 12, y1 + 12), fill=WOOD + (255,))
    d.rectangle(S2(x0, y0, x1, y1), fill=(40, 54, 104, 255))
    d.ellipse(S2(x0 + 52, y0 + 34, x0 + 104, y0 + 86), fill=(250, 236, 190, 255))  # moon
    d.polygon(S2(x0, y1, x0 + 62, y1 - 74, x1, y1), fill=(30, 44, 88, 255))        # hills
    d.polygon(S2(x0 + 96, y1, x0 + 140, y1 - 46, x1, y1), fill=(24, 36, 76, 255))
    d.rectangle(S2(x0 - 4, y0 - 4, x1 + 4, y0), fill=WOOD_L + (255,))


def curtains(img, t):
    """two drapes either side of the window, swaying a little"""
    d = ImageDraw.Draw(img, "RGBA")
    sw = math.sin(t * 1.1) * 9
    for side in (0, 1):
        if side == 0:
            xa, xb = WX0 - 58, WX0 + 8
        else:
            xa, xb = WX1 - 8, WX1 + 58
        top, bot = WY0 - 34, WY1 + 26
        d.rectangle(S2(xa, top, xb, bot), fill=(96, 34, 62, 255))
        for k in range(3):
            fx = xa + 12 + k * 14
            d.line(S2(fx, top, fx + sw * (0.4 + 0.3 * k), bot), fill=(72, 24, 46, 200),
                   width=int(5 * SS))
        d.rectangle(S2(min(xa, xb) - 6, top - 14, max(xa, xb) + 6, top), fill=WOOD_L + (255,))
        d.rectangle(S2(min(xa, xb), bot, max(xa, xb), bot + 10), fill=(72, 24, 46, 255))


def bed_static(d):
    # headboard
    d.rounded_rectangle(S2(46, 930, 172, 1400), radius=int(34 * SS), fill=WOOD + (255,))
    d.rounded_rectangle(S2(64, 960, 154, 1340), radius=int(22 * SS), fill=WOOD_D + (255,))
    d.rounded_rectangle(S2(46, 930, 172, 1000), radius=int(34 * SS), fill=WOOD_L + (255,))
    # legs + frame
    d.rectangle(S2(96, 1380, 140, 1470), fill=WOOD_D + (255,))
    d.rectangle(S2(700, 1380, 744, 1470), fill=WOOD_D + (255,))
    d.rounded_rectangle(S2(60, 1206, 790, 1404), radius=int(18 * SS), fill=(84, 50, 40, 255))
    d.rectangle(S2(74, 1230, 780, 1246), fill=WOOD_L + (255,))
    # mattress + pillow
    d.rounded_rectangle(S2(96, 1150, 776, 1236), radius=int(16 * SS), fill=SHEET + (255,))
    d.rounded_rectangle(S2(96, 1206, 776, 1236), radius=int(12 * SS), fill=(208, 200, 192, 255))
    d.rounded_rectangle(S2(168, 1052, 486, 1176), radius=int(34 * SS), fill=(244, 238, 230, 255))
    d.rounded_rectangle(S2(168, 1130, 486, 1176), radius=int(24 * SS), fill=(224, 216, 208, 255))


def table_lamp(d, lit):
    # bedside table
    d.rectangle(S2(806, 1250, 1000, 1284), fill=WOOD + (255,))
    d.rectangle(S2(806, 1250, 1000, 1258), fill=WOOD_L + (255,))
    d.rectangle(S2(822, 1284, 850, 1462), fill=WOOD_D + (255,))
    d.rectangle(S2(956, 1284, 984, 1462), fill=WOOD_D + (255,))
    d.rectangle(S2(850, 1300, 956, 1310), fill=(84, 50, 40, 255))
    # lamp
    d.ellipse(S2(842, 1226, 964, 1266), fill=WOOD_D + (255,))            # base
    d.rectangle(S2(880, 1140, 926, 1240), fill=(196, 156, 92, 255))      # stem
    shade = LAMP_SHADE_ON if lit else LAMP_SHADE_OFF
    d.polygon(S2(846, 1046, 962, 1046, 996, 1148, 812, 1148), fill=shade + (255,))
    d.line(S2(846, 1046, 962, 1046), fill=(255, 236, 190, 255) if lit else (150, 126, 112, 255),
           width=int(5 * SS))
    if lit:
        d.ellipse(S2(866, 1128, 940, 1166), fill=(255, 246, 208, 255))
    else:
        d.ellipse(S2(866, 1128, 940, 1166), fill=(92, 74, 68, 255))


def warm_overlay(im):
    """a soft warm pool of lamp light over the whole room"""
    w, h = im.size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = (xx - 900 * SS) / (1150 * SS)
    dy = (yy - 1150 * SS) / (1250 * SS)
    dd = np.clip(1 - np.sqrt(dx * dx + dy * dy), 0, 1) ** 1.9
    arr = np.zeros((h, w, 4), np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = 255, 178, 96
    arr[..., 3] = (dd * 120).astype(np.uint8)
    im.alpha_composite(Image.fromarray(arr, "RGBA"))


def room_base(lit=False):
    im0, d = room_img()
    im = im0.convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    plank_floor(d)
    rug(d)
    wall_picture(d)
    window(d)
    bed_static(d)
    table_lamp(d, lit)
    if lit:
        warm_overlay(im)
        sp = GLOW_L
        im.alpha_composite(sp, (int(900 * SS - sp.width / 2), int(1140 * SS - sp.height / 2)))
    return done(im)


# ------------------------------------------------------------ the child
def kid_head(r=96, eyes=0.0, smile=0.0, look=0.0):
    """the child's head, drawn at 2x then shrunk; eyes open or shut."""
    k = 2
    n = int(r * 3.2) * k
    c = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    cx = cy = n / 2
    R = r * k
    d.ellipse((cx - R, cy - R * 1.04, cx + R, cy + R * 0.98), fill=HAIR + (255,))
    d.ellipse((cx - R * 0.86, cy - R * 0.78, cx + R * 0.86, cy + R * 0.94), fill=SKIN2 + (255,))
    d.ellipse((cx - R * 0.92, cy - R * 1.04, cx + R * 0.92, cy - R * 0.20), fill=HAIR + (255,))
    ey = cy + R * 0.14
    for sx in (-1, 1):
        ex = cx + sx * R * 0.34
        if eyes > 0.5:
            d.ellipse((ex - R * 0.17, ey - R * 0.19, ex + R * 0.17, ey + R * 0.19),
                      fill=(250, 248, 244, 255))
            d.ellipse((ex - R * 0.09 + look * R * 0.06, ey - R * 0.11,
                       ex + R * 0.09 + look * R * 0.06, ey + R * 0.11), fill=DARK + (255,))
        else:
            d.arc((ex - R * 0.16, ey - R * 0.16, ex + R * 0.16, ey + R * 0.10),
                  12, 168, fill=DARK + (255,), width=int(R * 0.07))
    for sx in (-1, 1):
        d.ellipse((cx + sx * R * 0.60 - R * 0.17, cy + R * 0.36 - R * 0.11,
                   cx + sx * R * 0.60 + R * 0.17, cy + R * 0.36 + R * 0.11),
                  fill=(214, 128, 92, 130))
    my = cy + R * 0.52
    if smile > 0.5:
        d.arc((cx - R * 0.28, my - R * 0.24, cx + R * 0.28, my + R * 0.18),
              18, 162, fill=DARK + (255,), width=int(R * 0.08))
    else:
        d.line((cx - R * 0.13, my, cx + R * 0.13, my), fill=DARK + (255,), width=int(R * 0.07))
    return c.resize((n // k, n // k), Image.LANCZOS)


def kid(img, cx, cy, r=96, eyes=0.0, smile=0.0, tilt=0.0, look=0.0):
    sp = kid_head(r, eyes, smile, look)
    if abs(tilt) > 0.05:
        sp = sp.rotate(tilt, resample=Image.BICUBIC)
    img.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))


def blanket(img, top_y, rise=0.0):
    """the blanket: its top edge lifts and falls with the breath."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, x1 = 250, 800
    ty = top_y - rise
    d.rounded_rectangle((x0, ty, x1, 1410), radius=34, fill=BLANKET + (255,))
    d.rounded_rectangle((x0, ty, x1, ty + 40), radius=22, fill=BLANKET_L + (255,))
    d.line((x0 + 26, ty + 96, x1 - 26, ty + 96), fill=(128, 46, 52, 255), width=7)
    d.line((x0 + 26, ty + 132, x1 - 26, ty + 132), fill=(128, 46, 52, 255), width=5)
    img.alpha_composite(lay)


# ------------------------------------------------------------ the moonbeam
def beam_layer(k=1.0):
    """a soft, translucent shaft from the window down onto the bed and floor"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if k <= 0.01:
        return lay
    for i, (spread, a) in enumerate(((1.0, 24), (0.74, 28), (0.48, 34))):
        x0a, x0b = WX0 + 26, WX1 - 26
        xa = x0a - (x0a - 120) * spread
        xb = x0b + (760 - x0b) * spread
        pts = [(x0a, WY1 - 20), (x0b, WY1 - 20), (xb, 1560), (xa, 1560)]
        d.polygon(pts, fill=(176, 200, 255, int(a * k)))
    return lay


def beam_dust(img, t, k=1.0):
    if k <= 0.05:
        return
    d = ImageDraw.Draw(img, "RGBA")
    rnd = random.Random(9)
    for j in range(16):
        px = rnd.uniform(0.05, 0.95)
        py = rnd.uniform(0.0, 1.0)
        p = (py + t * 0.06) % 1.0
        x0 = WX0 + 26 + px * (WX1 - WX0 - 52)
        x1 = 120 + px * 640
        y0 = WY1 - 20
        x = x0 + (x1 - x0) * p
        y = y0 + (1560 - y0) * p
        a = int(150 * k * (0.5 + 0.5 * math.sin(t * 2.4 + j * 1.9)))
        r = 3 + (j % 3)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(214, 228, 255, a))


def win_stars(img, t, k=1.0):
    if k <= 0.01:
        return
    d = ImageDraw.Draw(img, "RGBA")
    for i, (x, y, r) in enumerate(WIN_STARS):
        tw = 0.45 + 0.55 * math.sin(t * (1.4 + (i % 5) * 0.4) + i * 1.7)
        a = int(210 * k * max(0.0, tw))
        if a > 4:
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 246, 220, a))


def moon_glow(img, t, k=1.0):
    if k <= 0.02:
        return
    add_glow(img, GLOW_COOL, 912, 700, 0.42 * k * (0.85 + 0.15 * math.sin(t * 2.1)))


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
    "b1": ["இரவு விளக்கு அணைந்தது!", "இருட்டில் பயம்"],
    "b2": ["தினமும் இரவு", "அந்த சின்ன விளக்கு"],
    "b3": ["ஜன்னல் வழியே", "நிலா தெரிந்தது!"],
    "b4": ["இருட்டில் பயமே இல்லை!", "பயம் மனதில் தான்"],
    "b5": ["New Shorts daily on YouTube"],
}

L = {
    "hook": hook_layer(TEXT["b1"], 92),
    "b2": line_layer(TEXT["b2"], 74),
    "b3": line_layer(TEXT["b3"], 74),
    "b4": line_layer(TEXT["b4"], 88, fill=ACCENT),
    "end1": latin_layer(["New Shorts daily on YouTube"], 62),
    "end2": latin_layer(["@bossbaby449"], 62, fill=ACCENT),
    "end3": latin_layer(["Follow on Instagram"], 52),
    "end4": latin_layer(["@bossbaby25567"], 58, fill=ACCENT),
    "end5": line_layer(["தினமும் புதிய கதைகள்"], 54, fill=(232, 236, 255)),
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
VEIL_DARK = Image.new("RGBA", (W, H), (6, 10, 28, 176))


def build_bgs():
    BG["dark"] = room_base(False)
    BG["lit"] = room_base(True)


def blink_at(t, times, w=0.10):
    return 1.0 if any(abs(t - bt) < w for bt in times) else 0.0


def frame(i):
    t = i / FPS
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))

    if t < BEAT_T[1][0]:                                   # ---------- 1 hook
        tl = t
        k = 0.0
        img.alpha_composite(BG["dark"])                    # the lamp is already out at frame 0
        win_stars(img, t, 1.0)
        moon_glow(img, t, 1.0)
        curtains(img, t)
        blanket(img, 1188, 8 * math.sin(t * 5.2))
        kid(img, 330, 1046 + 3 * math.sin(t * 5.2), 96, eyes=1.0, smile=0.0,
            tilt=-7 + 5 * math.sin(t * 2.6), look=1.0)
        img = camera(img, t)
        centered(img, L["hook"], TEXT_AT)                  # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                                 # ---------- 2 setup
        tl = t - BEAT_T[1][0]
        img.alpha_composite(BG["lit"])
        win_stars(img, t, 0.35)
        curtains(img, t)
        add_glow(img, GLOW_S, 900, 1120, 0.30 + 0.14 * math.sin(tl * 3.2))
        br = math.sin(tl * 2.1)
        blanket(img, 1188, 13 * br)
        kid(img, 330, 1054 + 5 * br, 96, eyes=0.0, smile=1.0, tilt=4 + 2.5 * br)
        img = fade_in(camera(img, t), tl)
        beat_text(img, L["b2"], TEXT_AT + 20, tl)

    elif t < BEAT_T[3][0]:                                 # ---------- 3 turn
        tl = t - BEAT_T[2][0]
        img.alpha_composite(BG["dark"])
        win_stars(img, t, 1.0)
        moon_glow(img, t, 1.0 + 0.15 * tl)
        curtains(img, t)
        kb = ease_out(tl / 0.9)
        img.alpha_composite(beam_layer(kb))
        beam_dust(img, t, kb)
        blanket(img, 1188, 3 + 9 * math.sin(tl * 2.0))
        blink = 0.0 if (tl % 1.7) < 0.10 else 1.0
        kid(img, 330, 1038 + 4 * math.sin(tl * 2.0), 96, eyes=blink, smile=0.0,
            tilt=-9 + 5 * math.sin(tl * 1.6), look=1.0)
        img = fade_in(camera(img, t), tl)
        beat_text(img, L["b3"], TEXT_AT + 20, tl)

    elif t < BEAT_T[4][0]:                                 # ---------- 4 moral
        tl = t - BEAT_T[3][0]
        img.alpha_composite(BG["dark"])
        win_stars(img, t, 1.0)
        moon_glow(img, t, 1.25)
        curtains(img, t)
        img.alpha_composite(beam_layer(1.0))
        beam_dust(img, t, 1.0)
        blanket(img, 1188, 4 + 11 * math.sin(tl * 2.2))
        blink = 0.0 if (tl % 1.5) < 0.09 else 1.0
        kid(img, 330, 1022 + 5 * math.sin(tl * 2.2), 100, eyes=blink, smile=1.0,
            tilt=-6 + 6 * math.sin(tl * 2.4), look=1.0)
        img = fade_in(camera(img, t), tl)
        beat_text(img, L["b4"], TEXT_AT + 40, tl)

    else:                                                  # ---------- 5 end card
        tl = t - BEAT_T[4][0]
        img.alpha_composite(BG["dark"])
        win_stars(img, t, 1.0)
        moon_glow(img, t, 1.2)
        curtains(img, t)
        img.alpha_composite(beam_layer(1.0))
        blanket(img, 1188, 3)
        kid(img, 330, 1022, 100, eyes=1.0, smile=1.0, tilt=-6, look=1.0)
        img.alpha_composite(VEIL_DARK)                     # the room stays, veiled, behind the card
        img = fade_in(camera(img, t), tl, dur=0.20)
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

    return img.convert("RGB")


def render_frames(a=0, b=NF):
    OUT.joinpath("frames").mkdir(parents=True, exist_ok=True)
    for i in range(a, b):
        frame(i).save(OUT / "frames" / f"{i:04d}.png")
        if i % 60 == 0:
            print("frame", i, flush=True)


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
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100",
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
    "இரவு விளக்கு திடீர்னு அணைந்தது!",
    "தினமும் இரவு அந்த சின்ன விளக்கு எரியும். அது இல்லாம தூக்கம் வராது.",
    "அன்று இரவு விளக்கு அணைந்தது. ஜன்னல் வழியே நிலா தெரிந்தது.",
    "இருட்டில் பயமே இல்லை. பயம் நம் மனதில் தான்.",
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

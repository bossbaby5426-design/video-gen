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

PALETTE = os.environ.get("STORY_PALETTE", "dusk")   # dawn | day | golden | dusk | night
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



# ------------------------------------------------- the naval tree at dusk
# A hot evening in a village clearing: one big naval (jamun) tree in leaf,
# an old poet resting in its shade, a cowherd boy up on the branch with a
# stick.  Every colour comes from the dusk palette.  The crown lives on its
# own transparent layer so the whole canopy sways in the wind.

NAVAL_D, NAVAL_M, NAVAL_L = (44, 66, 54), (66, 96, 72), (96, 130, 92)
BARK, BARK_D, BARK_L = (82, 56, 58), (56, 38, 44), (120, 88, 80)
FRUIT, FRUIT_D, FRUIT_L = (84, 44, 108), (48, 22, 70), (150, 100, 180)
STONE_C, STONE_D, STONE_L = (116, 94, 110), (76, 60, 80), (146, 124, 138)
AVV_SARI, AVV_BORDER = (242, 232, 212), (156, 58, 46)
AVV_HAIR = (250, 248, 240)
BOY_SHIRT, BOY_DHOTI = (236, 182, 74), (198, 86, 60)
BOY_HAIR = (44, 32, 44)
SKIN_A = (188, 126, 86)
WOOD_C = (128, 88, 54)
LEAF_C = (120, 150, 96)
TREE_CX, TREE_BASE = 400, 1534
BOY_X, BOY_FOOT = 704, 1010
FRUIT_X = [700, 744, 788, 832, 876, 722, 858]


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def grass_tuft(d, x, y, s, col):
    for dx, dy in ((-10, 0), (0, -6), (11, 0)):
        d.line(S(x + dx, y, x + dx * 1.5 + dx, y - (26 + dy) * s), fill=col, width=int(5 * SS))


def pebble(d, x, y, r, col):
    d.ellipse(S(x - r, y - r * 0.55, x + r, y + r * 0.55), fill=col)


def field_bg():
    """the static dusk art: sky, low sun, hills, dusty clearing, the tree."""
    im, d = new_art()
    celestial(d, 884, 1082, 92)
    clouds(d, y0=36, seed=5, n=3)
    # far hills
    d.polygon(S(0, HORIZON + 6, 0, 1150, 170, 1102, 400, 1146, 660, 1112, 860, 1150,
                1080, 1112, 1080, HORIZON + 6), fill=HILL2)
    d.polygon(S(240, HORIZON + 6, 520, 1164, 760, 1200, 1080, 1170, 1080, HORIZON + 6), fill=HILL1)
    # the ground, then a lighter dusty clearing round the tree
    d.rectangle(S(0, HORIZON, W, H), fill=GROUND)
    d.ellipse(S(-120, 1268, 900, 1800), fill=GROUND_EDGE)
    d.ellipse(S(120, 1330, 780, 1760), fill=shade(GROUND_EDGE, 1.12))
    # the far village: a thatched hut and a fence, small on the right
    d.rectangle(S(858, 1196, 966, 1268), fill=HUT_WALL)
    d.polygon(S(840, 1200, 984, 1200, 912, 1136), fill=HUT_ROOF)
    d.rectangle(S(894, 1226, 926, 1268), fill=HUT_DOOR)
    for k in range(4):
        d.rectangle(S(1000 + k * 22, 1216, 1010 + k * 22, 1268), fill=shade(WOOD_C, 0.9))
    d.line(S(994, 1232, 1080, 1232), fill=shade(WOOD_C, 0.9), width=int(6 * SS))
    # two goats grazing far off on the right
    for gx, gy, gs in ((800, 1330, 1.0), (866, 1358, 1.12)):
        body = (222, 210, 204)
        for lx in (-26, -6, 14, 30):
            d.line(S(gx + lx * gs, gy + 12 * gs, gx + lx * gs, gy + 56 * gs),
                   fill=(198, 186, 180), width=int(8 * gs * SS))
        d.ellipse(S(gx - 40 * gs, gy - 26 * gs, gx + 40 * gs, gy + 24 * gs), fill=body)
        d.line(S(gx + 24 * gs, gy - 8 * gs, gx + 50 * gs, gy - 40 * gs), fill=body, width=int(20 * gs * SS))
        d.ellipse(S(gx + 40 * gs, gy - 62 * gs, gx + 78 * gs, gy - 26 * gs), fill=shade(body, 1.04))
        d.polygon(S(gx + 66 * gs, gy - 60 * gs, gx + 82 * gs, gy - 84 * gs, gx + 78 * gs, gy - 54 * gs),
                  fill=(198, 186, 180))
        d.ellipse(S(gx + 70 * gs, gy - 48 * gs, gx + 78 * gs, gy - 40 * gs), fill=(60, 44, 50))
        d.line(S(gx - 40 * gs, gy - 12 * gs, gx - 56 * gs, gy - 34 * gs), fill=body, width=int(8 * gs * SS))
    # the shadow the crown throws on the ground
    d.ellipse(S(80, 1446, 690, 1626), fill=shade(GROUND, 0.80))
    # the tree: trunk with a root flare and bark lines, then the long branch
    d.polygon(S(352, TREE_BASE, 462, TREE_BASE, 432, 1010, 392, 1010), fill=BARK)
    d.polygon(S(352, TREE_BASE, 292, 1566, 392, 1522), fill=BARK)
    d.polygon(S(462, TREE_BASE, 526, 1556, 430, 1520), fill=BARK)
    for bx in (382, 408, 432):
        d.line(S(bx, 1500, bx + 4, 1050), fill=BARK_D, width=int(7 * SS))
    d.line(S(360, 1300, 400, 1278), fill=BARK_D, width=int(5 * SS))
    d.line(S(420, 1176, 452, 1198), fill=BARK_D, width=int(5 * SS))
    d.line(S(410, 1082, 742, 1006), fill=BARK, width=int(34 * SS))
    d.line(S(600, 1044, 690, 962), fill=BARK, width=int(20 * SS))
    d.ellipse(S(724, 986, 762, 1024), fill=BARK)
    # the stone slab the poet sits on
    d.rounded_rectangle(S(110, 1520, 410, 1604), radius=int(26 * SS), fill=STONE_C)
    d.rounded_rectangle(S(110, 1520, 410, 1548), radius=int(22 * SS), fill=STONE_L)
    d.rectangle(S(110, 1582, 410, 1604), fill=STONE_D)
    for sx in (176, 262, 340):
        d.line(S(sx, 1552, sx + 16, 1580), fill=STONE_D, width=int(4 * SS))
    # grass, pebbles and fallen leaves over the clearing
    rnd = random.Random(33)
    for _ in range(80):
        y = rnd.uniform(1280, H - 20)
        x = rnd.uniform(10, W - 10)
        if 300 < x < 520 and y < 1560:
            continue
        grass_tuft(d, x, y, 0.45 + (y - 1280) / 900, shade(GROUND_EDGE, 0.78))
    for _ in range(30):
        pebble(d, rnd.uniform(20, W - 20), rnd.uniform(1300, H - 16),
               rnd.uniform(5, 13), shade(STONE_D, 1.05))
    # the darker foot band
    d.rectangle(S(0, 1868, W, H), fill=shade(GROUND, 0.86))
    for _ in range(30):
        grass_tuft(d, rnd.uniform(0, W), rnd.uniform(1874, H - 6), 1.0, shade(GROUND, 0.62))
    return done(im)


CANOPY = None


def build_canopy():
    """the crown on its own transparent layer, so the whole tree sways."""
    global CANOPY
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    blobs = [(400, 838, 214), (250, 884, 148), (540, 820, 140), (146, 828, 104),
             (424, 690, 120), (292, 736, 112), (572, 736, 84), (196, 918, 100)]
    for cx, cy, r in blobs:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=NAVAL_D + (255,))
    rnd = random.Random(91)
    for cx, cy, r in blobs:                     # lighter leaf clumps on top
        for _ in range(16):
            a = rnd.uniform(0, math.tau)
            rr = rnd.uniform(0, r * 0.82)
            px, py = cx + math.cos(a) * rr, cy + math.sin(a) * rr - r * 0.12
            q = rnd.uniform(26, 52)
            col = NAVAL_M if rnd.random() < 0.62 else NAVAL_L
            d.ellipse((px - q, py - q * 0.78, px + q, py + q * 0.78), fill=col + (255,))
    for _ in range(120):                        # little leaf flecks
        cx, cy, r = rnd.choice(blobs)
        a = rnd.uniform(0, math.tau)
        rr = rnd.uniform(0, r * 0.95)
        px, py = cx + math.cos(a) * rr, cy + math.sin(a) * rr
        d.ellipse((px - 7, py - 5, px + 7, py + 5), fill=LEAF_C + (255,))
    for bx, by, n in ((268, 966, 4), (470, 984, 5), (600, 812, 4), (330, 742, 3), (540, 936, 4)):
        for k in range(n):                      # bunches of naval berries
            fx = bx + (k - n / 2) * 26 + rnd.uniform(-5, 5)
            fy = by + (k % 2) * 22 + rnd.uniform(-4, 4)
            d.ellipse((fx - 15, fy - 15, fx + 15, fy + 15), fill=FRUIT + (255,))
            d.ellipse((fx - 11, fy - 13, fx + 1, fy - 3), fill=FRUIT_L + (255,))
            d.line((fx, fy - 15, fx + 4, fy - 26), fill=NAVAL_D + (255,), width=4)
    CANOPY = lay


# ------------------------------------------------------------- sprites
def avvai_stand(s=1.0, blink=0.0, step=0.0):
    """the old poet walking, cream sari, white hair, a palm-leaf in her hand."""
    k = 2
    w, h = int(300 * s), int(470 * s)
    c = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    K = s * k

    def P(x, y):
        return (x * K, y * K)

    def B(x0, y0, x1, y1):
        return (x0 * K, y0 * K, x1 * K, y1 * K)

    # the staff
    d.line([P(238, 190), P(252, 452)], fill=WOOD_C + (255,), width=int(13 * K))
    d.ellipse(B(224, 174, 254, 204), fill=WOOD_C + (255,))
    # feet, one lifting with the step
    d.ellipse(B(110, 440 - 10 * step, 158, 468 - 10 * step), fill=SKIN_A + (255,))
    d.ellipse(B(152, 442, 200, 470), fill=SKIN_A + (255,))
    # sari
    d.polygon([P(96, 196), P(206, 196), P(238, 450), P(62, 450)], fill=AVV_SARI + (255,))
    d.ellipse(B(62, 418, 238, 470), fill=AVV_SARI + (255,))
    d.polygon([P(198, 196), P(218, 198), P(250, 450), P(226, 450)], fill=AVV_BORDER + (255,))
    d.rectangle(B(62, 422, 238, 450), fill=AVV_BORDER + (255,))
    d.line([P(70, 422), P(230, 422)], fill=shade(AVV_SARI, 0.84) + (255,), width=int(5 * K))
    # the left arm with a palm-leaf
    d.line([P(100, 216), P(60, 292)], fill=AVV_SARI + (255,), width=int(22 * K))
    d.ellipse(B(44, 280, 76, 312), fill=SKIN_A + (255,))
    d.rounded_rectangle(B(12, 300, 66, 336), radius=int(8 * K), fill=(226, 206, 148, 255))
    d.line([P(20, 314), P(60, 314)], fill=(150, 120, 70, 255), width=int(4 * K))
    # the right arm to the staff
    d.line([P(202, 216), P(240, 286)], fill=AVV_SARI + (255,), width=int(22 * K))
    d.ellipse(B(226, 274, 258, 306), fill=SKIN_A + (255,))
    # neck + head
    d.rectangle(B(136, 168, 164, 200), fill=SKIN_A + (255,))
    d.ellipse(B(100, 60, 200, 164), fill=AVV_HAIR + (255,))
    d.ellipse(B(104, 70, 196, 164), fill=SKIN_A + (255,))
    d.ellipse(B(100, 56, 200, 108), fill=AVV_HAIR + (255,))
    d.ellipse(B(180, 58, 228, 106), fill=AVV_HAIR + (255,))
    d.ellipse(B(188, 70, 220, 100), fill=shade(AVV_HAIR, 0.90) + (255,))
    for sx in (-19, 19):
        ex, ey = 150 + sx, 132
        if blink > 0.5:
            d.line([P(ex - 11, ey), P(ex + 11, ey)], fill=DARK + (255,), width=int(5 * K))
        else:
            d.ellipse(B(ex - 9, ey - 10, ex + 9, ey + 10), fill=DARK + (255,))
    d.ellipse(B(145, 110, 155, 120), fill=(178, 32, 32, 255))
    d.arc(B(126, 142, 174, 172), 18, 162, fill=DARK + (255,), width=int(5 * K))
    d.arc(B(104, 96, 132, 150), 120, 250, fill=shade(AVV_HAIR, 0.88) + (255,), width=int(4 * K))
    return c.resize((w, h), Image.LANCZOS)


def avvai_sit(s=1.0, blink=0.0, smile=1.0, hold=0.0, blow=0.0):
    """the old poet seated on the stone, the fruit lifted to her mouth to blow."""
    k = 2
    w, h = int(360 * s), int(420 * s)
    c = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    K = s * k

    def P(x, y):
        return (x * K, y * K)

    def B(x0, y0, x1, y1):
        return (x0 * K, y0 * K, x1 * K, y1 * K)

    # the sari mound, then the two knees
    d.polygon([P(118, 176), P(256, 176), P(332, 420), P(40, 420)], fill=AVV_SARI + (255,))
    d.polygon([P(196, 176), P(256, 176), P(332, 420), P(238, 420)], fill=shade(AVV_SARI, 0.90) + (255,))
    d.ellipse(B(112, 158, 264, 236), fill=AVV_SARI + (255,))
    d.ellipse(B(48, 300, 208, 424), fill=AVV_SARI + (255,))
    d.ellipse(B(164, 300, 320, 424), fill=AVV_SARI + (255,))
    d.arc(B(48, 300, 208, 424), 200, 340, fill=shade(AVV_SARI, 0.86) + (255,), width=int(5 * K))
    d.arc(B(164, 300, 320, 424), 200, 340, fill=shade(AVV_SARI, 0.86) + (255,), width=int(5 * K))
    d.rectangle(B(40, 392, 332, 420), fill=AVV_BORDER + (255,))
    d.polygon([P(236, 176), P(258, 180), P(332, 420), P(300, 420)], fill=AVV_BORDER + (255,))
    # the resting left arm
    d.line([P(122, 208), P(84, 296)], fill=AVV_SARI + (255,), width=int(24 * K))
    d.ellipse(B(68, 286, 102, 320), fill=SKIN_A + (255,))
    # neck + head
    d.rectangle(B(158, 146, 190, 182), fill=SKIN_A + (255,))
    d.ellipse(B(130, 34, 236, 146), fill=AVV_HAIR + (255,))
    d.ellipse(B(136, 44, 232, 144), fill=SKIN_A + (255,))
    d.ellipse(B(132, 28, 238, 84), fill=AVV_HAIR + (255,))
    d.ellipse(B(212, 34, 260, 82), fill=AVV_HAIR + (255,))
    d.ellipse(B(220, 46, 252, 76), fill=shade(AVV_HAIR, 0.90) + (255,))
    for sx in (-20, 20):
        ex, ey = 184 + sx, 102
        if blink > 0.5:
            d.line([P(ex - 11, ey), P(ex + 11, ey)], fill=DARK + (255,), width=int(5 * K))
        else:
            d.ellipse(B(ex - 9, ey - 10, ex + 9, ey + 10), fill=DARK + (255,))
    d.ellipse(B(179, 78, 189, 88), fill=(178, 32, 32, 255))
    if blow > 0.5:
        d.ellipse(B(166, 106, 202, 134), fill=(96, 34, 36, 255))
    elif smile > 0.5:
        d.arc(B(160, 104, 208, 140), 18, 162, fill=DARK + (255,), width=int(5 * K))
    else:
        d.arc(B(160, 110, 208, 138), 200, 340, fill=DARK + (255,), width=int(5 * K))
    # the right arm lifts the fruit up to her mouth
    hx = 272 - 34 * hold
    hy = 236 - 96 * hold
    d.line([P(250, 208), P(hx, hy + 16)], fill=AVV_SARI + (255,), width=int(24 * K))
    d.ellipse(B(hx - 22, hy - 22, hx + 22, hy + 22), fill=SKIN_A + (255,))
    if hold > 0.05:
        fr = naval_fruit(26 * hold + 4)
        c.alpha_composite(fr, (int(hx * K - fr.width / 2), int(hy * K - fr.height / 2)))
    return c.resize((w, h), Image.LANCZOS)


def boy_sprite(s=1.0, blink=0.0, smile=1.0, shake=0.0, laugh=0.0):
    """the cowherd boy sitting on the branch, legs dangling, a stick in his hand."""
    k = 2
    w, h = int(320 * s), int(350 * s)
    c = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    K = s * k

    def P(x, y):
        return (x * K, y * K)

    def B(x0, y0, x1, y1):
        return (x0 * K, y0 * K, x1 * K, y1 * K)

    # legs dangling over the branch
    d.line([P(146, 248), P(140, 320)], fill=SKIN_A + (255,), width=int(26 * K))
    d.line([P(196, 248), P(202, 320)], fill=SKIN_A + (255,), width=int(26 * K))
    d.ellipse(B(116, 310, 158, 340), fill=shade(SKIN_A, 0.84) + (255,))
    d.ellipse(B(182, 310, 224, 340), fill=shade(SKIN_A, 0.84) + (255,))
    # dhoti and shirt
    d.rounded_rectangle(B(120, 214, 228, 300), radius=int(24 * K), fill=BOY_DHOTI + (255,))
    d.rounded_rectangle(B(120, 138, 228, 250), radius=int(26 * K), fill=BOY_SHIRT + (255,))
    # the arm on the branch, then the raised arm with the stick
    d.line([P(124, 166), P(84, 216)], fill=BOY_SHIRT + (255,), width=int(24 * K))
    d.ellipse(B(64, 202, 98, 236), fill=SKIN_A + (255,))
    hx, hy = 262, 150 - 26 * shake
    d.line([P(224, 166), P(hx, hy)], fill=BOY_SHIRT + (255,), width=int(24 * K))
    d.ellipse(B(hx - 18, hy - 18, hx + 18, hy + 18), fill=SKIN_A + (255,))
    d.line([P(hx + 4, hy - 6), P(hx + 30, hy - 84)], fill=WOOD_C + (255,), width=int(11 * K))
    # neck + head
    d.rectangle(B(158, 116, 190, 150), fill=SKIN_A + (255,))
    d.ellipse(B(116, 28, 232, 140), fill=SKIN_A + (255,))
    d.ellipse(B(110, 12, 238, 78), fill=BOY_HAIR + (255,))
    d.ellipse(B(196, 4, 228, 40), fill=BOY_HAIR + (255,))
    for sx in (-24, 24):
        ex, ey = 174 + sx, 84
        if blink > 0.5:
            d.line([P(ex - 12, ey), P(ex + 12, ey)], fill=DARK + (255,), width=int(5 * K))
        else:
            d.ellipse(B(ex - 9, ey - 10, ex + 9, ey + 10), fill=DARK + (255,))
    d.ellipse(B(170, 102, 180, 112), fill=(178, 32, 32, 255))
    if laugh > 0.5:
        d.ellipse(B(150, 100, 198, 138), fill=(96, 34, 36, 255))
        d.ellipse(B(160, 120, 188, 134), fill=(228, 126, 120, 255))
    elif smile > 0.5:
        d.arc(B(146, 96, 202, 132), 18, 162, fill=DARK + (255,), width=int(5 * K))
    else:
        d.ellipse(B(162, 106, 186, 130), fill=(96, 34, 36, 255))
    return c.resize((w, h), Image.LANCZOS)


def naval_fruit(r=26, rot=0.0):
    """one jamun berry: purple, with a stem and a little leaf so the spin shows."""
    n = int(r * 2 + 44)
    c = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    cx = cy = n / 2
    d.ellipse((cx - r, cy - r * 1.08, cx + r, cy + r * 0.96), fill=FRUIT + (255,))
    d.ellipse((cx - r * 0.86, cy + r * 0.10, cx + r * 0.86, cy + r * 0.96), fill=FRUIT_D + (255,))
    d.ellipse((cx - r * 0.72, cy - r * 0.92, cx - r * 0.10, cy - r * 0.24), fill=FRUIT_L + (255,))
    d.line((cx, cy - r * 1.06, cx + 2, cy - r * 1.5), fill=NAVAL_D + (255,), width=6)
    d.ellipse((cx + 2, cy - r * 1.66, cx + r * 0.66, cy - r * 1.28), fill=LEAF_C + (255,))
    if rot:
        c = c.rotate(rot, resample=Image.BICUBIC)
    return c


def put(img, sp, cx, bottom):
    img.alpha_composite(sp, (int(cx - sp.width / 2), int(bottom - sp.height)))


def puff(img, cx, cy, p, k=1.0):
    """one small burst of dust as a fruit hits the ground (p runs 0..1)."""
    if p <= 0 or p >= 1:
        return
    d = ImageDraw.Draw(img, "RGBA")
    for j in range(5):
        a = math.radians(18 + j * 36)
        dist = 14 + p * 46
        x = cx + math.cos(a) * dist
        y = cy + math.sin(a) * dist * 0.55
        r = 9 + p * 17
        al = int(130 * k * (1 - p) ** 1.3)
        if al > 4:
            d.ellipse((x - r, y - r * 0.7, x + r, y + r * 0.7), fill=(222, 198, 180, al))


def voice_marks(img, cx, cy, t, k=1.0, face=1):
    """three small arcs from a mouth while someone talks"""
    if k <= 0.05:
        return
    d = ImageDraw.Draw(img, "RGBA")
    for j in range(3):
        ph = (t * 2.2 + j * 0.33) % 1.0
        rr = 26 + ph * 70
        a = int(190 * (1 - ph) * k)
        if a > 6:
            d.arc((cx - rr, cy - rr, cx + rr, cy + rr),
                  -32 if face > 0 else 148, 32 if face > 0 else 212,
                  fill=(255, 250, 232, a), width=8)


def blow_puffs(img, cx, cy, t, k=1.0):
    """three small puffs leaving her mouth as she blows the sand off the fruit"""
    if k <= 0.05:
        return
    d = ImageDraw.Draw(img, "RGBA")
    for j in range(4):
        p = (t * 2.1 + j / 4.0) % 1.0
        x = cx + 10 + p * 92
        y = cy + 16 - p * 26 + math.sin(p * 5.0 + j) * 6
        r = 6 + p * 15
        a = int(150 * k * (1 - p) ** 1.3)
        if a > 4:
            d.ellipse((x - r, y - r * 0.8, x + r, y + r * 0.8), fill=(238, 230, 216, a))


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
    "b1": ["நாவல் மர நிழலில்", "அவ்வையார்!"],
    "b2": ["சுட்ட பழம் வேண்டுமா?", "சுடாத பழம் வேண்டுமா?"],
    "b3": ["பழத்தை ஊதினார் —", "பழம் சுடுகிறதா?"],
    "b4": ["அறிந்தவரும்", "யோசித்துப் பேச வேண்டும்!"],
    "b5": ["New Shorts daily on YouTube"],
}

L = {
    "hook": hook_layer(TEXT["b1"], 92),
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
    BG["wide"] = field_bg()
    build_cloud_layer()
    build_canopy()


def blink(t, phase, period):
    """one character's blink: never lands on frame 0, each character out of step"""
    return 1.0 if ((t + phase) % period) < 0.10 else 0.0


def frame(i):
    t = i / FPS
    img = BG["wide"].copy()
    draw_clouds(img, t)
    birds(img, t)
    fireflies(img, t, 12)
    add_glow(img, GLOW_L, 884, 1082, 0.15 + 0.03 * math.sin(t * 1.3))

    # the crown sways: the whole canopy layer rides a slow sine
    img.alpha_composite(CANOPY, (int(7 * math.sin(t * 0.85)), int(4 * math.sin(t * 1.25 + 0.6))))
    boy_bob = 3 * math.sin(t * 1.5)

    if t < BEAT_T[1][0]:                                   # 1 hook - she walks into the shade
        w = ease_out(min(1.0, t / 2.2))
        ax = 186 + 80 * w
        step = abs(math.sin(t * 6.2))
        put(img, avvai_stand(0.92, blink=blink(t, 0.7, 2.1), step=step), ax, 1612 - 6 * step)
        put(img, boy_sprite(0.88, blink=blink(t, 0.4, 1.7), smile=1.0), BOY_X, BOY_FOOT + boy_bob)
        img = camera(boil(img, i), t)
        centered(img, L["hook"], TEXT_AT)                  # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                                 # 2 setup - the boy asks from the branch
        tl = t - BEAT_T[1][0]
        put(img, boy_sprite(0.88, blink=blink(t, 0.4, 1.7), smile=1.0,
                            shake=0.5 + 0.5 * math.sin(t * 2.6)), BOY_X, BOY_FOOT + boy_bob)
        voice_marks(img, BOY_X + 40, BOY_FOOT - 300 + 70, t, k=1.0, face=1)
        put(img, avvai_sit(0.94, blink=blink(t, 0.8, 1.9), smile=0.0), 262, 1560)
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b2"], TEXT_AT + 10, tl)

    elif t < BEAT_T[3][0]:                                 # 3 turn - the branch shakes, the fruit falls
        tl = t - BEAT_T[2][0]
        sh = math.sin(t * 17.0) if tl < 2.6 else 0.0
        put(img, boy_sprite(0.88, blink=blink(t, 0.4, 1.7), smile=1.0, shake=sh), BOY_X, BOY_FOOT + boy_bob)
        for j, fx in enumerate(FRUIT_X):
            st = 0.25 + j * 0.34
            if tl < st:
                continue
            p = min(1.0, (tl - st) / 0.80)
            fy = BOY_FOOT + 560 * (p ** 1.7)
            sp = naval_fruit(25, rot=t * 260 * (1 - p) if p < 1 else 0)
            img.alpha_composite(sp, (int(fx - sp.width / 2), int(fy - sp.height / 2)))
            if p >= 1.0:
                puff(img, fx, fy + 22, min(1.0, (tl - st - 0.80) / 0.45), k=0.9)
        hold = min(1.0, max(0.0, (tl - 2.45) / 0.70))
        blow = 1.0 if tl > 3.05 else 0.0
        put(img, avvai_sit(0.94, blink=blink(t, 0.8, 1.9), smile=0.0, hold=hold, blow=blow), 262, 1560)
        if blow:
            blow_puffs(img, 262 + 78, 1560 - 420 + 150, t, k=1.0)
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b3"], TEXT_AT + 10, tl)

    elif t < BEAT_T[4][0]:                                 # 4 moral - the boy laughs
        tl = t - BEAT_T[3][0]
        add_glow(img, GLOW_S, BOY_X, BOY_FOOT - 150, 0.22 + 0.10 * math.sin(tl * 3.0))
        put(img, boy_sprite(0.88, blink=blink(t, 0.4, 1.7), smile=1.0, laugh=1.0,
                            shake=0.5 + 0.5 * math.sin(t * 3.2)), BOY_X, BOY_FOOT + boy_bob)
        voice_marks(img, BOY_X + 40, BOY_FOOT - 300 + 70, t, k=1.0, face=1)
        put(img, avvai_sit(0.94, blink=blink(t, 0.8, 1.9), smile=1.0, hold=1.0), 262, 1560)
        for fx in FRUIT_X:
            sp = naval_fruit(25)
            img.alpha_composite(sp, (int(fx - sp.width / 2), int(BOY_FOOT + 560 - sp.height / 2)))
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b4"], TEXT_AT + 30, tl)

    else:                                                  # 5 end card
        tl = t - BEAT_T[4][0]
        put(img, boy_sprite(0.88, blink=blink(t, 0.4, 1.7), smile=1.0, laugh=1.0),
            BOY_X, BOY_FOOT + boy_bob)
        put(img, avvai_sit(0.94, blink=blink(t, 0.8, 1.9), smile=1.0, hold=1.0), 262, 1560)
        for fx in FRUIT_X:
            sp = naval_fruit(25)
            img.alpha_composite(sp, (int(fx - sp.width / 2), int(BOY_FOOT + 560 - sp.height / 2)))
        img.alpha_composite(VEIL_END)                      # the clearing stays, veiled, behind the card
        img.alpha_composite(scrim_layer(820, 660, r=46, a=96), (90, 140))   # a clean panel for the CTA text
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
    "நாவல் மர நிழலில் அவ்வையார் அமர்ந்தார்!",
    "மரத்தில் சிறுவன் ஒருவன். சுட்ட பழம் வேண்டுமா, சுடாத பழம் வேண்டுமா?",
    "அவ்வையார் சுடாத பழம் என்றாள். மணல் ஒட்டிய பழத்தை ஊதினார்!",
    "அறிந்தவரும் யோசித்துப் பேச வேண்டும்!",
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

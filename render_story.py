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


def gopuram(d, cx, base_y, w, h):
    """south-indian temple tower silhouette with a lit doorway."""
    tiers = 5
    y = base_y
    tw = w
    for i in range(tiers):
        th = h / tiers
        x0, x1 = cx - tw / 2, cx + tw / 2
        d.rectangle(S(x0, y - th, x1, y), fill=GOP_DARK)
        d.rectangle(S(x0 - 8, y - th, x1 + 8, y - th + 14), fill=GOP_BAND)
        y -= th
        tw *= 0.80
    # kalasam
    d.ellipse(S(cx - 18, y - 46, cx + 18, y - 6), fill=GOLD_D)
    d.polygon(S(cx - 8, y - 46, cx, y - 92, cx + 8, y - 46), fill=GOLD_D)
    # lit doorway
    dw, dh = w * 0.22, h * 0.34
    d.rectangle(S(cx - dw / 2, base_y - dh, cx + dw / 2, base_y), fill=DOOR_LIT)
    d.pieslice(S(cx - dw / 2, base_y - dh - dw / 2, cx + dw / 2, base_y - dh + dw / 2),
               180, 360, fill=DOOR_LIT)
    d.rectangle(S(cx - dw / 2 - 10, base_y - dh - 6, cx - dw / 2, base_y), fill=GOLD_D)
    d.rectangle(S(cx + dw / 2, base_y - dh - 6, cx + dw / 2 + 10, base_y), fill=GOLD_D)


def clay_lamp(d, cx, cy, s=1.0, lit=True, t=0.0, seed=0.0):
    """agal vilakku: terracotta bowl with a spout on the right."""
    w = 150 * s
    d.polygon(S(cx - w / 2, cy - 10 * s, cx + w / 2, cy - 10 * s,
                cx + w / 2 + 46 * s, cy - 40 * s, cx + w / 2 + 8 * s, cy + 18 * s),
              fill=TERRA_D)
    d.ellipse(S(cx - w / 2, cy - 34 * s, cx + w / 2, cy + 30 * s), fill=TERRA)
    d.ellipse(S(cx - w / 2 + 12 * s, cy - 26 * s, cx + w / 2 - 12 * s, cy - 4 * s),
              fill=(206, 122, 78))
    # wick
    d.line(S(cx - 8 * s, cy - 26 * s, cx - 2 * s, cy - 44 * s), fill=(40, 30, 26),
           width=int(5 * s))
    if lit:
        flame(d, cx - 4 * s, cy - 40 * s, 30 * s, 62 * s, t, seed)


def gold_lamp(d, cx, cy, s=1.0, lit=False):
    """tall brass kuthu vilakku."""
    d.ellipse(S(cx - 46 * s, cy - 16 * s, cx + 46 * s, cy + 16 * s), fill=GOLD_D)
    d.rectangle(S(cx - 9 * s, cy - 190 * s, cx + 9 * s, cy), fill=GOLD_D)
    d.ellipse(S(cx - 22 * s, cy - 120 * s, cx + 22 * s, cy - 86 * s), fill=GOLD)
    d.ellipse(S(cx - 52 * s, cy - 214 * s, cx + 52 * s, cy - 186 * s), fill=GOLD_D)
    d.ellipse(S(cx - 46 * s, cy - 224 * s, cx + 46 * s, cy - 196 * s), fill=GOLD)
    if lit:
        flame(d, cx, cy - 220 * s, 26 * s, 54 * s, 0.0)


def woman(d, cx, base_y, s=1.0, arm_up=True):
    """a woman in a saree with jewellery, flat vector."""
    # saree body (trapezoid) with gold border
    d.polygon(S(cx - 46 * s, base_y - 190 * s, cx + 46 * s, base_y - 190 * s,
                cx + 62 * s, base_y, cx - 62 * s, base_y), fill=MAROON)
    d.polygon(S(cx - 62 * s, base_y - 22 * s, cx + 62 * s, base_y - 22 * s,
                cx + 62 * s, base_y, cx - 62 * s, base_y), fill=GOLD)
    # pallu over the left shoulder
    d.polygon(S(cx + 10 * s, base_y - 196 * s, cx + 52 * s, base_y - 150 * s,
                cx + 62 * s, base_y - 20 * s, cx + 30 * s, base_y - 40 * s), fill=MAROON_D)
    d.line(S(cx + 12 * s, base_y - 196 * s, cx + 56 * s, base_y - 24 * s), fill=GOLD,
           width=int(5 * s))
    # neck + head
    d.rectangle(S(cx - 10 * s, base_y - 214 * s, cx + 10 * s, base_y - 186 * s), fill=SKIN)
    d.ellipse(S(cx - 34 * s, base_y - 274 * s, cx + 34 * s, base_y - 204 * s), fill=SKIN)
    # hair + bun
    d.pieslice(S(cx - 38 * s, base_y - 284 * s, cx + 38 * s, base_y - 208 * s),
               180, 360, fill=HAIR)
    d.ellipse(S(cx - 16 * s, base_y - 300 * s, cx + 16 * s, base_y - 268 * s), fill=HAIR)
    # face marks: bindi, eyes, smile
    d.ellipse(S(cx - 5 * s, base_y - 258 * s, cx + 5 * s, base_y - 248 * s), fill=RED_PILL)
    d.ellipse(S(cx - 20 * s, base_y - 244 * s, cx - 8 * s, base_y - 234 * s), fill=DARK)
    d.ellipse(S(cx + 8 * s, base_y - 244 * s, cx + 20 * s, base_y - 234 * s), fill=DARK)
    d.arc(S(cx - 12 * s, base_y - 232 * s, cx + 12 * s, base_y - 214 * s), 20, 160,
          fill=(120, 40, 30), width=int(4 * s))
    # earrings + necklace
    d.ellipse(S(cx - 38 * s, base_y - 234 * s, cx - 26 * s, base_y - 214 * s), fill=GOLD)
    d.ellipse(S(cx + 26 * s, base_y - 234 * s, cx + 38 * s, base_y - 214 * s), fill=GOLD)
    d.arc(S(cx - 22 * s, base_y - 208 * s, cx + 22 * s, base_y - 172 * s), 0, 180,
          fill=GOLD, width=int(6 * s))
    # arm
    if arm_up:
        d.line(S(cx + 40 * s, base_y - 170 * s, cx + 96 * s, base_y - 206 * s),
               fill=SKIN, width=int(16 * s))
    else:
        d.line(S(cx + 40 * s, base_y - 170 * s, cx + 70 * s, base_y - 96 * s),
               fill=SKIN, width=int(16 * s))


def rich_house(d, x0, x1, top, base, lamps_lit=True, windows_lit=True):
    d.rectangle(S(x0, top, x1, base), fill=HOUSE)
    # parapet
    d.rectangle(S(x0 - 14, top - 26, x1 + 14, top + 6), fill=HOUSE_HI)
    # pillars
    for px in (x0 + 18, x0 + (x1 - x0) // 2 - 12, x1 - 44):
        d.rectangle(S(px, top + 20, px + 28, base), fill=PILLAR)
    # doorway
    dw = (x1 - x0) * 0.30
    dx = (x0 + x1) / 2
    col = DOOR_LIT if windows_lit else DOOR_DARK
    d.rectangle(S(dx - dw / 2, base - 300, dx + dw / 2, base), fill=col)
    d.pieslice(S(dx - dw / 2, base - 300 - dw / 2, dx + dw / 2, base - 300 + dw / 2),
               180, 360, fill=col)
    # windows
    for wx in (x0 + 60, x1 - 130):
        d.rectangle(S(wx, top + 120, wx + 70, top + 200),
                    fill=WIN_LIT if windows_lit else WIN_DARK)
    # a row of small brass lamps along the parapet
    n = 5
    xs = [x0 + 40 + i * ((x1 - x0 - 80) / (n - 1)) for i in range(n)]
    for i, lx in enumerate(xs):
        gold_lamp(d, lx, top - 26, 0.42, lit=False)
    return xs, top - 26


def hut(d, x0, x1, top, base):
    # wall
    d.rectangle(S(x0, top, x1, base), fill=HUT_WALL)
    d.rectangle(S(x0, top, x1, top + 16), fill=HUT_DOOR)
    # thatched roof
    d.polygon(S(x0 - 46, top + 4, (x0 + x1) / 2, top - 150, x1 + 46, top + 4),
              fill=HUT_ROOF)
    for i in range(6):
        fx = x0 - 30 + i * ((x1 - x0 + 60) / 5)
        d.line(S(fx, top - 6, fx - 8, top - 96), fill=HUT_DOOR, width=5)
    # doorway
    dx = (x0 + x1) / 2 + 20
    d.rectangle(S(dx - 44, base - 150, dx + 44, base), fill=HUT_DOOR)
    d.rectangle(S(dx - 44, base - 150, dx - 34, base), fill=HUT_ROOF)
    d.rectangle(S(dx + 34, base - 150, dx + 44, base), fill=HUT_ROOF)


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def ground(d, y, detail=True):
    """the ground band, with grass and pebbles so the bottom third is not a flat colour"""
    d.rectangle(S(0, y, W, H), fill=GROUND)
    d.rectangle(S(0, y, W, y + 6), fill=GROUND_EDGE)
    if not detail:
        return
    rnd = random.Random(int(y))
    light = shade(GROUND_EDGE, 1.18)
    dark = shade(GROUND, 0.72)
    for k in range(20):
        gx = rnd.randint(24, W - 24)
        gy = y + rnd.randint(16, 110)
        gh = rnd.randint(14, 34)
        for j in (-1, 0, 1):
            d.line(S(gx, gy, gx + j * 9, gy - gh), fill=light, width=int(4 * SS))
    for k in range(16):
        px = rnd.randint(20, W - 20)
        py = rnd.randint(y + 140, min(H - 60, y + 520))
        r = rnd.randint(6, 15)
        d.ellipse(S(px - r, py - r * 0.6, px + r, py + r * 0.6), fill=dark)
    d.rectangle(S(0, H - 220, W, H), fill=dark)


# ------------------------------------------------------------ the cast
# The child (பிள்ளையார்), his father (சிவபாதர்) and Uma amma of this Short,
# drawn fresh for a dusk temple-tank story.
LEAF1 = (66, 144, 70)
LEAF2 = (48, 112, 56)
LEAF3 = (86, 164, 88)
BARK = (108, 74, 46)
BARK_D = (80, 54, 34)

WATER_T = (206, 132, 128)      # the tank at dusk, far edge (catches the sunset)
WATER_B = (44, 40, 86)         # the tank at dusk, near edge
STONE = (152, 120, 122)
STONE_D = (106, 82, 96)
STONE_L = (188, 154, 148)
CH_SKIN = (196, 132, 92)
CH_SKIN_D = (160, 102, 72)
DHOTI = (255, 246, 222)
DHOTI_D = (212, 188, 148)
MILK = (255, 250, 232)
CUP_G = (244, 190, 70)
CUP_D = (150, 104, 32)
CUP_L = (255, 226, 150)
NOTE_C = (255, 234, 152)


def R(k, *v):
    return tuple(int(x * k) for x in v)


def Q(*v):
    """1x pixel coordinates for the per-frame cast (the static art is drawn at SS=2)"""
    return tuple(int(round(x)) for x in v)


# ---------------------------------------------------------- the temple tank
def far_bank(d, y, h=52):
    """the far bank strip of the tank the gopuram stands on"""
    d.rectangle(S(0, y - h, W, y), fill=shade(GROUND, 0.60))
    d.rectangle(S(0, y - h, W, y - h + 9), fill=shade(GROUND_EDGE, 0.66))


def far_tree(d, tx, base, r):
    """a small dark tree on the far bank"""
    c = shade(GROUND, 0.42)
    d.line(S(tx, base, tx, base - r * 1.15), fill=shade(GROUND, 0.32), width=int(r * 0.17))
    for dx, dy, rr in ((-0.55, -1.30, 0.70), (0.50, -1.36, 0.74), (0.0, -1.80, 0.68),
                       (0.0, -1.18, 0.86)):
        d.ellipse(S(tx + dx * r - rr * r, base + dy * r - rr * r * 0.82,
                    tx + dx * r + rr * r, base + dy * r + rr * r * 0.82), fill=c)


def water(d, y0, y1, sun_x=None):
    """the tank: a dusk water band, wave dashes, and the sun's reflection column"""
    h = y1 - y0
    for i in range(h):
        k = i / max(1, h - 1)
        c = tuple(int(WATER_T[j] * (1 - k) + WATER_B[j] * k) for j in range(3))
        d.line(S(0, y0 + i, W, y0 + i), fill=c)
    rnd = random.Random(5)
    for k in range(54):
        wx = rnd.randint(-20, W - 60)
        wy = y0 + rnd.randint(8, h - 8)
        wl = rnd.randint(30, 120)
        a = 55 + int(70 * (1 - (wy - y0) / max(1, h)))
        d.line(S(wx, wy, wx + wl, wy), fill=(255, 226, 200, a), width=int(3 * SS))
    if sun_x is not None:
        for k in range(15):
            p = k / 14
            wy = y0 + 8 + p * (h - 24)
            ww = 120 * (0.45 + 1.0 * p)
            a = int(150 * (1 - 0.55 * p))
            d.line(S(sun_x - ww / 2, wy, sun_x + ww / 2, wy),
                   fill=CELESTIAL_COL + (a,), width=int(9 * SS))


def tank_steps(d, y):
    """the stone steps (படித்துறை) of the near bank - ledges, grass and pebbles"""
    d.rectangle(S(0, y, W, H), fill=STONE_D)
    d.rectangle(S(0, y, W, y + 12), fill=STONE_L)
    for sy in (y + 104, y + 208):
        d.rectangle(S(0, sy, W, sy + 12), fill=STONE_L)
        d.rectangle(S(0, sy + 12, W, sy + 32), fill=shade(STONE_D, 0.76))
    rnd = random.Random(int(y))
    for k in range(16):
        gx = rnd.randint(24, W - 24)
        gy = y + rnd.randint(26, 170)
        for j in (-1, 0, 1):
            d.line(S(gx, gy, gx + j * 9, gy - 26), fill=shade(STONE_L, 1.10),
                   width=int(4 * SS))
    for k in range(14):
        px = rnd.randint(20, W - 20)
        py = rnd.randint(y + 40, min(H - 50, y + 300))
        r = rnd.randint(6, 14)
        d.ellipse(S(px - r, py - r * 0.6, px + r, py + r * 0.6), fill=shade(STONE_D, 0.68))


def step_block(d, x0, x1, y):
    """a stone landing in the corner of the frame (the child sits on it)"""
    d.rectangle(S(x0, y, x1, H), fill=STONE_D)
    d.rectangle(S(x0, y, x1, y + 14), fill=STONE_L)
    d.rectangle(S(x0, y + 84, x1, y + 98), fill=shade(STONE_D, 0.74))


# --------------------------------------------------------------- the people
def child(d, cx, base_y, s=1.0, arms=0.0, mouth=0.0, tear=0.0, tilt=0.0, bob=0.0,
          blink=0.0, smile=0.0):
    """the three-year-old: bare chest, white dhoti, topknot. (cx, base_y) = his feet."""
    by = base_y + bob * 6 * s
    hx = cx + tilt * 9 * s
    # legs
    for lx in (-22, 22):
        d.line(Q(cx + lx * s, by - 84 * s, cx + lx * s, by), fill=CH_SKIN_D,
               width=int(20 * s))
    # dhoti with a gold hem
    d.polygon(Q(cx - 44 * s, by - 134 * s, cx + 44 * s, by - 134 * s,
                cx + 60 * s, by - 64 * s, cx - 60 * s, by - 64 * s), fill=DHOTI)
    d.polygon(Q(cx - 57 * s, by - 82 * s, cx + 57 * s, by - 82 * s,
                cx + 60 * s, by - 64 * s, cx - 60 * s, by - 64 * s), fill=DHOTI_D)
    # torso
    d.rounded_rectangle(Q(cx - 40 * s, by - 198 * s, cx + 40 * s, by - 120 * s),
                        radius=int(26 * s), fill=CH_SKIN)
    # arms
    for sg in (-1, 1):
        ax0, ay0 = cx + sg * 34 * s, by - 184 * s
        ax1 = cx + sg * (54 + 46 * arms) * s
        ay1 = by - (184 + 82 * arms) * s
        d.line(Q(ax0, ay0, ax1, ay1), fill=CH_SKIN, width=int(19 * s))
        d.ellipse(Q(ax1 - 13 * s, ay1 - 13 * s, ax1 + 13 * s, ay1 + 13 * s), fill=CH_SKIN)
    # head
    d.ellipse(Q(hx - 52 * s, by - 300 * s, hx + 52 * s, by - 196 * s), fill=CH_SKIN)
    # hair cap + topknot
    d.pieslice(Q(hx - 54 * s, by - 306 * s, hx + 54 * s, by - 214 * s), 180, 360, fill=HAIR)
    d.ellipse(Q(hx - 19 * s, by - 332 * s, hx + 19 * s, by - 292 * s), fill=HAIR)
    # eyes
    for sg in (-1, 1):
        ex = hx + sg * 22 * s
        if blink > 0.5:
            d.line(Q(ex - 10 * s, by - 246 * s, ex + 10 * s, by - 246 * s), fill=DARK,
                   width=int(5 * s))
        else:
            d.ellipse(Q(ex - 9 * s, by - 256 * s, ex + 9 * s, by - 238 * s), fill=DARK)
    # mouth
    m = max(0.0, mouth)
    if m > 0.06:
        d.ellipse(Q(hx - 18 * s, by - 234 * s, hx + 18 * s, by - 234 * s + 30 * s * m),
                  fill=(96, 30, 34))
    elif smile > 0.5:
        d.arc(Q(hx - 16 * s, by - 236 * s, hx + 16 * s, by - 210 * s), 20, 160,
              fill=(120, 44, 36), width=int(5 * s))
    else:
        d.line(Q(hx - 12 * s, by - 222 * s, hx + 12 * s, by - 222 * s),
               fill=(120, 44, 36), width=int(5 * s))
    # tears
    if tear > 0:
        for sg in (-1, 1):
            ty = by - 240 * s + tear * 46 * s
            d.ellipse(Q(hx + sg * 30 * s - 6 * s, ty - 10 * s, hx + sg * 30 * s + 6 * s,
                        ty + 10 * s), fill=(196, 236, 255))


def father(d, cx, wl, s=1.0, arm=0.0, bob=0.0, tilt=0.0):
    """a man bathing, chest-deep: (cx, wl) is the waterline under him."""
    y = wl + bob * 5 * s
    hx = cx + tilt * 8 * s
    # chest and shoulders above the water
    d.polygon(Q(cx - 68 * s, y, cx - 60 * s, y - 118 * s, cx + 60 * s, y - 118 * s,
                cx + 68 * s, y), fill=CH_SKIN)
    for sg in (-1, 1):
        d.ellipse(Q(cx + sg * 58 * s - 30 * s, y - 138 * s, cx + sg * 58 * s + 30 * s,
                    y - 88 * s), fill=CH_SKIN)
    d.rectangle(Q(cx - 22 * s, y - 148 * s, cx + 22 * s, y - 114 * s), fill=CH_SKIN_D)
    # head
    d.ellipse(Q(hx - 52 * s, y - 252 * s, hx + 52 * s, y - 128 * s), fill=CH_SKIN)
    # hair
    d.pieslice(Q(hx - 54 * s, y - 260 * s, hx + 54 * s, y - 172 * s), 180, 360, fill=HAIR)
    d.ellipse(Q(hx - 19 * s, y - 280 * s, hx + 19 * s, y - 248 * s), fill=HAIR)
    # closed eyes, brows, moustache (he is deep in prayer)
    for sg in (-1, 1):
        ex = hx + sg * 20 * s
        d.arc(Q(ex - 13 * s, y - 206 * s, ex + 13 * s, y - 184 * s), 10, 170,
              fill=DARK, width=int(5 * s))
        d.line(Q(ex - 14 * s, y - 218 * s, ex + 12 * s, y - 224 * s), fill=HAIR,
               width=int(5 * s))
    d.arc(Q(hx - 21 * s, y - 188 * s, hx + 21 * s, y - 158 * s), 20, 160, fill=HAIR,
          width=int(9 * s))
    # two-segment arms: elbows out, palms raised beside him, scooping the water up
    hands = []
    for sg in (-1, 1):
        ex, ey = cx + sg * 104 * s, y - 150 * s
        px, py = cx + sg * 116 * s, y - (196 + 74 * arm) * s
        d.line(Q(cx + sg * 58 * s, y - 112 * s, ex, ey), fill=CH_SKIN, width=int(21 * s))
        d.line(Q(ex, ey, px, py), fill=CH_SKIN, width=int(19 * s))
        d.ellipse(Q(px - 18 * s, py - 18 * s, px + 18 * s, py + 18 * s), fill=CH_SKIN_D)
        hands.append((px, py))
    return hands


def ripple(d, cx, cy, s, t, n=3):
    """rings spreading on the water round a body"""
    for k in range(n):
        p = (t * 0.42 + k / n) % 1.0
        rx = (96 + 150 * p) * s
        ry = rx * 0.22
        a = int(150 * (1 - p) ** 1.25)
        if a > 6:
            d.ellipse(Q(cx - rx, cy - ry, cx + rx, cy + ry),
                      outline=(255, 232, 208, a), width=int(4 * max(1, s)))


def splash(d, hands, t, s=1.0, n=8):
    """droplets thrown up from the two raised palms"""
    for hi, (hx, hy) in enumerate(hands):
        for k in range(n):
            p = ((t * 0.85) + k * 0.131 + hi * 0.07) % 1.0
            ang = -math.pi / 2 + (k - 3.5) * 0.26 + (0.18 if hi else -0.18)
            r = (30 + 130 * p) * s
            x = hx + math.cos(ang) * r
            y = hy - 18 * s + math.sin(ang) * r + 300 * p * p * s
            a = int(230 * (1 - p) ** 1.15)
            rr = (5 + 8 * (1 - p)) * s
            if a > 8:
                d.ellipse(Q(x - rr, y - rr, x + rr, y + rr), fill=(232, 242, 255, a))


def cup(d, cx, cy, s=1.0):
    """a golden cup (பொற்கிண்ணம்) of milk"""
    w = 88 * s
    d.polygon(Q(cx - w * 0.86, cy - 6 * s, cx + w * 0.86, cy - 6 * s,
                cx + w * 0.52, cy + 62 * s, cx - w * 0.52, cy + 62 * s), fill=CUP_G)
    d.ellipse(Q(cx - w * 0.52, cy + 44 * s, cx + w * 0.52, cy + 80 * s), fill=CUP_D)
    d.ellipse(Q(cx - w * 0.9, cy - 30 * s, cx + w * 0.9, cy + 16 * s), fill=CUP_L)
    d.ellipse(Q(cx - w * 0.72, cy - 24 * s, cx + w * 0.72, cy + 8 * s), fill=MILK)
    d.arc(Q(cx - w * 0.9, cy - 30 * s, cx + w * 0.9, cy + 16 * s), 0, 180,
          fill=CUP_D, width=int(5 * s))


def uma_amma(d, cx, base_y, s=1.0, sway=0.0, reach=1.0, cup_dy=0.0, alpha=1.0):
    """உமை அம்மை: maroon saree, gold crown, a golden cup held out to the child."""
    a = int(255 * alpha)
    if a < 8:
        return
    sw = sway * 6 * s
    # saree
    d.polygon(Q(cx - 74 * s, base_y - 340 * s, cx + 74 * s, base_y - 340 * s,
                cx + 104 * s + sw, base_y, cx - 104 * s + sw, base_y), fill=MAROON + (a,))
    d.polygon(Q(cx - 104 * s + sw, base_y - 34 * s, cx + 104 * s + sw, base_y - 34 * s,
                cx + 104 * s + sw, base_y, cx - 104 * s + sw, base_y), fill=GOLD + (a,))
    # pallu
    d.polygon(Q(cx + 14 * s, base_y - 346 * s, cx + 70 * s, base_y - 286 * s,
                cx + 92 * s + sw, base_y - 36 * s, cx + 40 * s + sw, base_y - 60 * s),
              fill=MAROON_D + (a,))
    d.line(Q(cx + 18 * s, base_y - 344 * s, cx + 80 * s + sw, base_y - 44 * s),
           fill=GOLD + (a,), width=int(6 * s))
    # torso + neck
    d.rounded_rectangle(Q(cx - 58 * s, base_y - 404 * s, cx + 58 * s, base_y - 326 * s),
                        radius=int(30 * s), fill=MAROON + (a,))
    d.rectangle(Q(cx - 20 * s, base_y - 436 * s, cx + 20 * s, base_y - 398 * s),
                fill=CH_SKIN + (a,))
    # head
    d.ellipse(Q(cx - 46 * s, base_y - 512 * s, cx + 46 * s, base_y - 386 * s),
              fill=CH_SKIN + (a,))
    # hair + bun
    d.pieslice(Q(cx - 49 * s, base_y - 520 * s, cx + 49 * s, base_y - 414 * s), 180, 360,
               fill=HAIR + (a,))
    d.ellipse(Q(cx - 22 * s, base_y - 542 * s, cx + 22 * s, base_y - 500 * s),
              fill=HAIR + (a,))
    # gold crown (kireedam): band, tier, finial
    d.rectangle(Q(cx - 36 * s, base_y - 528 * s, cx + 36 * s, base_y - 510 * s),
                fill=CUP_L + (a,))
    d.polygon(Q(cx - 30 * s, base_y - 528 * s, cx - 24 * s, base_y - 560 * s,
                cx + 24 * s, base_y - 560 * s, cx + 30 * s, base_y - 528 * s),
              fill=CUP_G + (a,))
    d.rectangle(Q(cx - 26 * s, base_y - 566 * s, cx + 26 * s, base_y - 556 * s),
                fill=CUP_L + (a,))
    d.polygon(Q(cx - 14 * s, base_y - 566 * s, cx, base_y - 600 * s,
                cx + 14 * s, base_y - 566 * s), fill=CUP_G + (a,))
    # face
    d.ellipse(Q(cx - 5 * s, base_y - 462 * s, cx + 5 * s, base_y - 452 * s),
              fill=RED_PILL + (a,))
    for sg in (-1, 1):
        d.ellipse(Q(cx + sg * 19 * s - 8 * s, base_y - 448 * s, cx + sg * 19 * s + 8 * s,
                    base_y - 432 * s), fill=DARK + (a,))
    d.arc(Q(cx - 14 * s, base_y - 436 * s, cx + 14 * s, base_y - 410 * s), 20, 160,
          fill=(120, 40, 30, a), width=int(4 * s))
    # earrings + necklace
    for sg in (-1, 1):
        d.ellipse(Q(cx + sg * 40 * s - 9 * s, base_y - 440 * s, cx + sg * 40 * s + 9 * s,
                    base_y - 414 * s), fill=GOLD + (a,))
    d.arc(Q(cx - 26 * s, base_y - 416 * s, cx + 26 * s, base_y - 372 * s), 0, 180,
          fill=GOLD + (a,), width=int(7 * s))
    # the arm that holds the cup out to the child (she reaches to the left)
    hx = cx - (86 + 92 * reach) * s
    hy = base_y - (300 - 20 * reach) * s + cup_dy * s
    d.line(Q(cx - 50 * s, base_y - 372 * s, hx, hy), fill=CH_SKIN + (a,),
           width=int(20 * s))
    # the other arm, down
    d.line(Q(cx + 50 * s, base_y - 372 * s, cx + 78 * s, base_y - 276 * s),
           fill=CH_SKIN + (a,), width=int(20 * s))
    cup(d, hx, hy - 16 * s, s * 0.92)
    return (hx, hy - 16 * s)


def trident(d, cx, base_y, h=400, s=1.0):
    """சூலம்: a tall trident standing on the water"""
    d.line(Q(cx, base_y, cx, base_y - h), fill=CUP_G, width=int(11 * s))
    d.ellipse(Q(cx - 26 * s, base_y - 14 * s, cx + 26 * s, base_y + 14 * s), fill=CUP_D)
    ty = base_y - h
    d.rectangle(Q(cx - 40 * s, ty - 16 * s, cx + 40 * s, ty + 4 * s), fill=CUP_D)
    d.polygon(Q(cx - 15 * s, ty - 8 * s, cx, ty - 96 * s, cx + 15 * s, ty - 8 * s),
              fill=CUP_L)
    for sg in (-1, 1):
        d.line(Q(cx + sg * 34 * s, ty - 6 * s, cx + sg * 34 * s, ty - 66 * s),
               fill=CUP_L, width=int(11 * s))
        d.polygon(Q(cx + sg * 34 * s - 13 * s, ty - 66 * s, cx + sg * 34 * s,
                    ty - 104 * s, cx + sg * 34 * s + 13 * s, ty - 66 * s), fill=CUP_L)


def music_note(d, cx, cy, s=1.0, a=255, col=NOTE_C):
    """a quaver: head, stem, flag"""
    r = 15 * s
    d.ellipse(Q(cx - r, cy - r * 0.82, cx + r, cy + r * 0.82), fill=col + (a,))
    d.line(Q(cx + r * 0.82, cy - r * 0.3, cx + r * 0.82, cy - r * 4.2), fill=col + (a,),
           width=int(6 * s))
    d.polygon(Q(cx + r * 0.82, cy - r * 4.2, cx + r * 3.0, cy - r * 3.1,
                cx + r * 3.0, cy - r * 1.9, cx + r * 0.82, cy - r * 2.9), fill=col + (a,))


def notes(d, cx, cy, t, n=5, s=1.0):
    """song notes rising from the child's mouth"""
    for k in range(n):
        p = ((t * 0.52) + k / n) % 1.0
        nx = cx + (k - (n - 1) / 2) * 52 + math.sin(p * 3.2 + k * 1.3) * (40 + 90 * p)
        ny = cy - p * 470
        a = int(255 * min(1.0, (1 - p) * 2.4) * min(1.0, p * 7))
        if a > 8:
            music_note(d, nx + 3, ny + 3, s, a // 3, (44, 26, 32))
            music_note(d, nx, ny, s * (0.78 + 0.45 * p), a)


def shimmer(img, t, y0, y1, n=20):
    """light sliding on the tank surface"""
    d = ImageDraw.Draw(img, "RGBA")
    span = max(1, y1 - y0)
    for k in range(n):
        yy = y0 + ((k * 61 + t * 30) % span)
        xx = ((k * 137 + t * 62) % (W + 200)) - 100
        ww = 60 + (k % 4) * 24
        a = 55 + int(55 * (0.5 + 0.5 * math.sin(t * 2.0 + k)))
        d.line((xx, yy, xx + ww, yy), fill=(255, 232, 206, a), width=4)


# ------------------------------------------------------------ scene builders
def scene1_base():
    """hook: the wide tank - gopuram left, the setting sun, the child on the steps"""
    im, d = new_art()
    celestial(d, 800, 900, 96)
    far_tree(d, 330, 1250, 74)
    far_tree(d, 1000, 1250, 62)
    far_bank(d, 1250)
    gopuram(d, 200, 1250, 205, 420)
    water(d, 1250, 1570, sun_x=800)
    tank_steps(d, 1570)
    return done(im)


def scene2_base():
    """setup: the father bathing in the tank, the child on the step at the right"""
    im, d = new_art()
    celestial(d, 770, 800, 90)
    far_tree(d, 120, 1240, 62)
    far_bank(d, 1240)
    gopuram(d, 900, 1240, 195, 395)
    water(d, 1240, 1920, sun_x=770)
    step_block(d, 720, 1080, 1650)
    return done(im)


def scene3_base():
    """turn: Uma amma appears on the tank with the golden cup"""
    im, d = new_art()
    celestial(d, 400, 880, 88)
    far_tree(d, 660, 1240, 70)
    far_bank(d, 1240)
    gopuram(d, 150, 1240, 170, 355)
    water(d, 1240, 1920, sun_x=400)
    step_block(d, 0, 430, 1700)          # the child stays on the bank, not on the water
    return done(im)


def scene4_base():
    """moral: the child sings, the notes rise"""
    im, d = new_art()
    celestial(d, 250, 860, 92)
    far_tree(d, 700, 1240, 66)
    far_bank(d, 1240)
    gopuram(d, 880, 1240, 200, 400)
    water(d, 1240, 1620, sun_x=250)
    tank_steps(d, 1620)
    return done(im)


def scene5_base():
    """end card: the tank pulled back - clean sky for the CTA block"""
    im, d = new_art()
    celestial(d, 860, 1300, 70)
    far_tree(d, 430, 1510, 60)
    far_tree(d, 660, 1510, 52)
    far_bank(d, 1510)
    gopuram(d, 190, 1510, 130, 250)
    water(d, 1510, 1790, sun_x=860)
    tank_steps(d, 1790)
    return done(im)


def scene_bg():
    return None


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
    "b1": ["குளக்கரையில் அழுகை", "'அப்பா! அப்பா!'"],
    "b2": ["அப்பா குளிக்கப் போனார்", "கரையில் அழுத குழந்தை"],
    "b3": ["உமை அம்மை வந்தாள்", "பொற்கிண்ணத்தில் பால்!"],
    "b4": ["தூய உள்ளத்துக்கு", "அருள் நெருக்கம்!"],
    "b5": ["New Shorts daily on YouTube"],
}

L = {
    "hook": hook_layer(TEXT["b1"], 94),
    "b2": line_layer(TEXT["b2"], 74),
    "b3": line_layer(TEXT["b3"], 74),
    "b4": line_layer(TEXT["b4"], 92, fill=ACCENT),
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
    d.text((10 + (ww - tw) // 2 - f.getbbox(txt)[0], 10 + (hh - (f.getbbox(txt)[3] - f.getbbox(txt)[1])) // 2 - f.getbbox(txt)[1]),
           txt, font=f, fill=WHITE + (255,))
    img.alpha_composite(lay, (int(cx - lay.width / 2), int(cy - lay.height / 2)))


BG = {}
VEIL = Image.new("RGBA", (W, H), (255, 247, 226, 176))


def build_bgs():
    build_cloud_layer()
    BG[1] = scene1_base()
    BG[2] = scene2_base()
    BG[3] = scene3_base()
    BG[4] = scene4_base()
    BG[5] = scene5_base()


def blink_at(t, times, w=0.10):
    return 1.0 if any(abs(t - bt) < w for bt in times) else 0.0


def frame(i):
    t = i / FPS
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))

    if t < BEAT_T[1][0]:                                   # ---------- 1 hook
        img.alpha_composite(BG[1])
        draw_clouds(img, t)
        birds(img, t)
        stars(img, t, STARS1)
        ambient(img, t)
        shimmer(img, t, 1250, 1560)
        d = ImageDraw.Draw(img, "RGBA")
        # the child on the temple steps: arms thrown up, crying for his father
        child(d, 520, 1660, 1.35, arms=0.74 + 0.26 * math.sin(t * 6.2),
              mouth=0.70 + 0.28 * math.sin(t * 9.0), tear=(t * 0.9) % 1.0,
              tilt=math.sin(t * 2.2) * 0.5, bob=math.sin(t * 3.1))
        img = camera(img, t)
        centered(img, L["hook"], TEXT_AT)          # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                                 # ---------- 2 setup
        img.alpha_composite(BG[2])
        draw_clouds(img, t)
        birds(img, t)
        stars(img, t, STARS2)
        ambient(img, t)
        tl = t - BEAT_T[1][0]
        shimmer(img, t, 1240, 1900)
        d = ImageDraw.Draw(img, "RGBA")
        # the father scoops the tank water over himself - arms rise, splash, rings
        arm = 0.5 + 0.5 * math.sin(tl * 2.9 - 0.5)
        ripple(d, 400, 1562, 1.5, tl)
        hands = father(d, 400, 1560, 1.5, arm=arm, bob=math.sin(tl * 1.5) * 0.6,
                       tilt=math.sin(tl * 1.1) * 0.4)
        splash(d, hands, tl, 1.5)
        # the child on the stone landing, still crying
        child(d, 890, 1650, 1.0, arms=0.80 + 0.20 * math.sin(tl * 5.2),
              mouth=0.62 + 0.30 * math.sin(tl * 7.0), tear=(tl * 0.9) % 1.0,
              tilt=math.sin(tl * 2.0) * 0.4, bob=math.sin(tl * 3.0))
        img = fade_in(camera(img, t), tl)
        beat_text(img, L["b2"], TEXT_AT + 20, tl)

    elif t < BEAT_T[3][0]:                                 # ---------- 3 turn
        img.alpha_composite(BG[3])
        draw_clouds(img, t)
        birds(img, t)
        stars(img, t, STARS2)
        ambient(img, t)
        tl = t - BEAT_T[2][0]
        shimmer(img, t, 1240, 1900)
        app = ease_out(tl / 0.50)                       # she comes out of the light
        add_glow(img, GLOW_L, 640, 1220, 0.52 * app * (0.85 + 0.15 * math.sin(tl * 2.4)))
        d = ImageDraw.Draw(img, "RGBA")
        trident(d, 940, 1760, 400, 1.0)
        reach = 0.55 + 0.45 * ease_out((tl - 0.45) / 1.05)
        cx_cup = uma_amma(d, 640, 1760, 1.15, sway=math.sin(tl * 1.7) * 0.5,
                          reach=reach,
                          cup_dy=-78 * (1 - ease_out((tl - 0.45) / 1.05)), alpha=app)
        if cx_cup:
            add_glow(img, GLOW_S, cx_cup[0], cx_cup[1],
                     0.72 * app * (0.78 + 0.22 * math.sin(tl * 3.2)))
        d = ImageDraw.Draw(img, "RGBA")
        child(d, 215, 1700, 0.95, arms=0.45 + 0.30 * math.sin(tl * 3.4),
              mouth=0.42 + 0.16 * math.sin(tl * 4.6), tear=0.35 + 0.4 * (1 - app),
              tilt=-0.35, bob=math.sin(tl * 2.4))
        img = fade_in(camera(img, t), tl)
        beat_text(img, L["b3"], TEXT_AT + 20, tl)

    elif t < BEAT_T[4][0]:                                 # ---------- 4 moral
        img.alpha_composite(BG[4])
        draw_clouds(img, t)
        birds(img, t)
        stars(img, t, STARS4)
        ambient(img, t)
        tl = t - BEAT_T[3][0]
        shimmer(img, t, 1240, 1610)
        d = ImageDraw.Draw(img, "RGBA")
        # the child sings: mouth opens, the notes rise
        sing = 0.42 + 0.50 * abs(math.sin(tl * 5.0))
        child(d, 470, 1700, 1.45, arms=0.30 + 0.22 * math.sin(tl * 3.0),
              mouth=sing, smile=1.0, tilt=math.sin(tl * 2.0) * 0.35,
              bob=math.sin(tl * 2.6) * 0.5)
        notes(d, 470, 1300, tl, 5, 1.0)
        img = fade_in(camera(img, t), tl)
        beat_text(img, L["b4"], TEXT_AT + 40, tl)

    else:                                                  # ---------- 5 end card
        img.alpha_composite(BG[5])
        tl = t - BEAT_T[4][0]
        draw_clouds(img, t)
        birds(img, t)
        stars(img, t, STARS1)
        ambient(img, t)
        shimmer(img, t, 1510, 1780)
        d = ImageDraw.Draw(img, "RGBA")
        child(d, 520, 1850, 0.85, arms=0.75 + 0.20 * math.sin(tl * 3.2),
              mouth=0.45 + 0.20 * math.sin(tl * 4.4), smile=1.0,
              bob=math.sin(tl * 2.4) * 0.5)
        img.alpha_composite(VEIL)                 # the scene stays, veiled, behind the card
        img = fade_in(camera(img, t), tl, dur=0.20)
        e = ease_out(tl / 0.35)
        centered(img, L["end1"], 380, dy=int(30 * (1 - e)), alpha=e)
        e2 = ease_out((tl - 0.25) / 0.30)
        if e2 > 0:
            k = 0.9 + 0.1 * e2 + 0.02 * math.sin(tl * 5.0) * e2
            pill(img, 540, 560, 560, 132, "SUBSCRIBE", size=54, k=k)
        e3 = ease_out((tl - 0.55) / 0.30)
        if e3 > 0:
            centered(img, L["end2"], 660, dy=int(24 * (1 - e3)), alpha=e3)
        e4 = ease_out((tl - 0.80) / 0.30)
        if e4 > 0:
            centered(img, L["end3"], 800, dy=int(24 * (1 - e4)), alpha=e4)
            centered(img, L["end4"], 880, dy=int(24 * (1 - e4)), alpha=e4)
        e5 = ease_out((tl - 1.05) / 0.30)
        if e5 > 0:
            centered(img, L["end5"], 1020, dy=int(24 * (1 - e5)), alpha=e5)

    return img.convert("RGB")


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
    d.text((10 + (ww - tw) // 2 - f.getbbox(txt)[0], 10 + (hh - (f.getbbox(txt)[3] - f.getbbox(txt)[1])) // 2 - f.getbbox(txt)[1]),
           txt, font=f, fill=WHITE + (255,))
    img.alpha_composite(lay, (int(cx - lay.width / 2), int(cy - lay.height / 2)))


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
    "மூன்று வயது குழந்தை குளக்கரையில் அழுதது.",
    "அப்பா குளிக்கப் போனார். கரையில் நின்ற குழந்தை அப்பா அப்பா என்று அழுதது.",
    "உமை அம்மை வந்தாள். பொற்கிண்ணத்தில் பால் ஊட்டி, அழுகையைத் துடைத்தாள்.",
    "தூய உள்ளத்துக்கு அருள் நெருக்கம். இதுவே ஞானப்பால்.",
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

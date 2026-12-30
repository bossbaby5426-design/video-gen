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



# ---------------------------------------------------- the dawn pond bank
# Thirunindravur at daybreak. Poosalar, too poor to build a temple of stone,
# sits under the banyan by the village tank and builds his temple in his mind.
# Far off in Kanchi, king Rajasimha's stone temple rises against the sunrise.
# Above the tree the mind-temple glows in the dawn sky. Every colour comes
# from the dawn palette.

def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


SLAB_X0, SLAB_X1, SLAB_TOP = 286, 556, 1476
POO_X, POO_FOOT = 420, 1484
SUN_POS = (896, 862, 84)
TEMPLE_X0, TEMPLE_X1 = 704, 1044
MIND_W, MIND_H = 380, 320
MIND_X0, MIND_Y0 = 350, 600
POND = (760, 1716, 390, 152)          # cx, cy, rx, ry
KING_X, KING_FOOT = 1002, 1222

WATER = (150, 148, 192)
WATER_HI = (255, 214, 186)
STONE_L = shade(PILLAR, 0.94)
STONE_M = shade(HOUSE, 0.95)
STONE_D = shade(GOP_DARK, 1.12)
DHOTI = (242, 236, 224)
DHOTI_D = (204, 196, 184)
HAIR_W = (212, 208, 202)
HAIR_WD = (170, 166, 162)
KING_SHAWL = (222, 126, 52)
CROWN = (244, 190, 62)
CROWN_D = (176, 124, 30)
TRUNK = (96, 68, 58)
TRUNK_D = (64, 44, 40)
LEAF_D = shade(HILL2, 0.80)
LEAF_M = shade(HILL2, 0.96)
LEAF_L = shade(HILL1, 1.10)


def grass_tuft(d, x, y, s, col):
    for dx, dy in ((-10, 0), (0, -6), (11, 0)):
        d.line(S(x + dx, y, x + dx * 1.5 + dx, y - (26 + dy) * s), fill=col, width=int(5 * SS))


def pebble(d, x, y, r, col):
    d.ellipse(S(x - r, y - r * 0.55, x + r, y + r * 0.55), fill=col)


def draw_stone_temple(d):
    """the Kailasanathar temple the king built in Kanchi, far on the right horizon."""
    x0, x1 = TEMPLE_X0, TEMPLE_X1
    cx = (x0 + x1) // 2
    base = HORIZON + 4
    # plinth, two steps
    d.rectangle(S(x0 - 26, base - 24, x1 + 26, base), fill=STONE_D)
    d.rectangle(S(x0 - 12, base - 40, x1 + 12, base - 24), fill=STONE_M)
    # the front mandapam on the left with its pillars
    d.rectangle(S(x0, base - 132, x0 + 120, base - 40), fill=STONE_M)
    d.polygon(S(x0 - 14, base - 132, x0 + 134, base - 132, x0 + 60, base - 180), fill=STONE_L)
    for px in (x0 + 16, x0 + 46, x0 + 76, x0 + 106):
        d.rectangle(S(px - 7, base - 126, px + 7, base - 40), fill=STONE_D)
    d.rectangle(S(x0 + 34, base - 98, x0 + 82, base - 40), fill=shade(STONE_D, 0.55))
    # the vimana: six stepped tiers narrowing upward
    widths = (250, 224, 198, 172, 146, 120)
    for i, w in enumerate(widths):
        y1 = base - 40 - i * 28
        y0 = y1 - 28
        d.rectangle(S(cx - w // 2, y0, cx + w // 2, y1), fill=STONE_M if i % 2 == 0 else STONE_L)
        d.line(S(cx - w // 2, y1, cx + w // 2, y1), fill=STONE_D, width=int(4 * SS))
    top_y = base - 40 - 6 * 28
    # the rounded crown and the kalasam
    d.ellipse(S(cx - 66, top_y - 52, cx + 66, top_y + 12), fill=STONE_L)
    d.rectangle(S(cx - 66, top_y - 6, cx + 66, top_y + 4), fill=STONE_D)
    d.ellipse(S(cx - 14, top_y - 76, cx + 14, top_y - 48), fill=CROWN_D)
    d.rectangle(S(cx - 4, top_y - 102, cx + 4, top_y - 72), fill=CROWN_D)
    # a small deep doorway in the sanctum
    d.rounded_rectangle(S(cx - 26, base - 96, cx + 26, base - 40), radius=int(22 * SS),
                        fill=shade(STONE_D, 0.45))
    # the shadow the temple throws on the ground
    d.ellipse(S(x0 - 60, base - 6, x1 + 80, base + 26), fill=shade(GROUND, 0.84))


def _draw_mind(d, k=1.0):
    """the mind-temple: a small cream temple with a tiered vimana, drawn at k x coords."""
    def Q(*v):
        return tuple(int(x * k) for x in v)

    fill = (255, 240, 206, 150)
    edge = (255, 214, 132, 255)
    door = (255, 206, 120, 215)
    d.rounded_rectangle(Q(10, 296, 370, 320), radius=int(8 * k), fill=fill, outline=edge, width=int(3 * k))
    d.rectangle(Q(44, 282, 336, 298), fill=fill, outline=edge, width=int(3 * k))
    d.rectangle(Q(74, 202, 306, 284), fill=fill, outline=edge, width=int(3 * k))
    d.rounded_rectangle(Q(166, 232, 214, 286), radius=int(24 * k), fill=door)
    widths = (236, 208, 180, 152, 124)
    for i, w in enumerate(widths):
        y1 = 202 - i * 26
        y0 = y1 - 26
        d.rectangle(Q(190 - w // 2, y0, 190 + w // 2, y1), fill=fill, outline=edge, width=int(3 * k))
    d.ellipse(Q(138, 30, 242, 86), fill=fill, outline=edge, width=int(3 * k))
    d.ellipse(Q(178, 12, 202, 36), fill=fill, outline=edge, width=int(3 * k))
    d.ellipse(Q(185, 1, 195, 13), fill=fill, outline=edge, width=int(2 * k))
    for sx in (-1, 1):
        d.line(Q(190 + sx * 66, 96, 190 + sx * 66, 60), fill=edge, width=int(4 * k))
        d.polygon(Q(190 + sx * 66, 60, 190 + sx * 66 + sx * 26, 71, 190 + sx * 66, 82), fill=door)


MIND_LAYER = None
MIND_SS = None
GLOW_M = glow_sprite(260, (255, 226, 156), 2.2)


def build_mind():
    global MIND_LAYER, MIND_SS
    ss = Image.new("RGBA", (MIND_W * SS, MIND_H * SS), (0, 0, 0, 0))
    _draw_mind(ImageDraw.Draw(ss), SS)
    MIND_SS = ss
    MIND_LAYER = ss.resize((MIND_W, MIND_H), Image.LANCZOS)


def draw_mind(img, t, k):
    if k <= 0.01:
        return
    lay = MIND_LAYER
    if k < 0.995:
        lay = lay.copy()
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * k)))
    img.alpha_composite(lay, (MIND_X0, MIND_Y0))
    add_glow(img, GLOW_M, MIND_X0 + MIND_W // 2, MIND_Y0 + 180, 0.50 * k)


def light_beam(img, t, k):
    """a soft shaft of dawn light coming down onto the mind-temple."""
    if k <= 0.01:
        return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    cx = MIND_X0 + MIND_W // 2
    wob = 10 * math.sin(t * 1.6)
    d.polygon([(cx - 150 + wob, 0), (cx + 150 + wob, 0),
               (cx + 126, MIND_Y0 + 168), (cx - 126, MIND_Y0 + 168)],
              fill=(255, 242, 206, int(34 * k)))
    d.polygon([(cx - 44 + wob, 0), (cx + 44 + wob, 0),
               (cx + 58, MIND_Y0 + 168), (cx - 58, MIND_Y0 + 168)],
              fill=(255, 247, 222, int(50 * k)))
    img.alpha_composite(lay)


def sparkles(img, t, tl, n=12):
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(n):
        a = 0.5 + 0.5 * math.sin(t * 3.0 + k * 1.9)
        if a < 0.30:
            continue
        x = MIND_X0 + 34 + (k * 97) % (MIND_W - 68)
        y = MIND_Y0 + 26 + (k * 61) % (MIND_H - 52)
        r = 3 + 3 * a
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 246, 214, int(200 * a)))


def field_bg():
    """the static dawn art: sun, clouds, hills, the Kanchi temple, the mind-temple
    in the sky, the tank, the banyan, the slab and the ground."""
    im, d = new_art()
    celestial(d, SUN_POS[0], SUN_POS[1], SUN_POS[2])
    clouds(d, 44, seed=9, n=3)
    # far hills, two layers
    d.polygon(S(0, HORIZON + 6, 0, 1164, 150, 1108, 360, 1150, 600, 1100, 870, 1144,
                1080, 1098, 1080, HORIZON + 6), fill=HILL2)
    d.polygon(S(140, HORIZON + 6, 430, 1186, 700, 1214, 1080, 1174, 1080, HORIZON + 6), fill=HILL1)
    # the mind-temple, faint, in the sky above the tree
    faint = MIND_SS.copy()
    faint.putalpha(faint.getchannel("A").point(lambda v: int(v * 0.45)))
    im.paste(faint, (MIND_X0 * SS, MIND_Y0 * SS), faint)
    # the ground, and a lighter sunlit clearing on the left
    d.rectangle(S(0, HORIZON, W, H), fill=GROUND)
    d.ellipse(S(-260, 1280, 660, 1790), fill=shade(GROUND, 1.28))
    # the Kanchi stone temple on the right horizon
    draw_stone_temple(d)
    # the village tank at the bottom right
    cx, cy, rx, ry = POND
    d.ellipse(S(cx - rx - 24, cy - ry - 18, cx + rx + 24, cy + ry + 18),
              fill=shade(GROUND_EDGE, 0.90))
    d.ellipse(S(cx - rx, cy - ry, cx + rx, cy + ry), fill=WATER)
    for yy in (cy - 84, cy - 36, cy + 14, cy + 62, cy + 104):
        hw = rx * math.sqrt(max(0.0, 1 - ((yy - cy) / ry) ** 2)) * 0.80
        if hw > 40:
            d.ellipse(S(cx - hw, yy - 7, cx + hw, yy + 7), fill=shade(WATER, 1.14))
    # the banyan on the left
    d.ellipse(S(60, 1560, 460, 1640), fill=shade(GROUND, 0.84))       # its shadow
    d.polygon(S(206, 1610, 300, 1610, 286, 1020, 224, 1020), fill=TRUNK)
    d.polygon(S(206, 1610, 168, 1632, 232, 1572), fill=TRUNK_D)
    d.polygon(S(300, 1610, 344, 1630, 282, 1570), fill=TRUNK_D)
    d.line(S(250, 1080, 130, 980), fill=TRUNK, width=int(24 * SS))
    d.line(S(258, 1100, 390, 1000), fill=TRUNK, width=int(20 * SS))
    for cx2, cy2, r in ((250, 838, 160), (134, 912, 104), (368, 902, 110), (304, 750, 98)):
        d.ellipse(S(cx2 - r, cy2 - r, cx2 + r, cy2 + r), fill=LEAF_D)
    for cx2, cy2, r in ((244, 820, 126), (128, 898, 78), (360, 886, 82), (300, 738, 72)):
        d.ellipse(S(cx2 - r, cy2 - r, cx2 + r, cy2 + r), fill=LEAF_M)
    rnd = random.Random(15)
    for _ in range(70):                              # leaf flecks on the lit crown
        cx2, cy2, r = rnd.choice([(244, 820, 126), (128, 898, 78), (360, 886, 82), (300, 738, 72)])
        a = rnd.uniform(0, math.tau)
        rr = rnd.uniform(0, r * 0.86)
        px, py = cx2 + math.cos(a) * rr, cy2 + math.sin(a) * rr
        d.ellipse(S(px - 9, py - 5, px + 9, py + 5), fill=LEAF_L)
    # the stone slab (பதும ஆசனம்) Poosalar sits on, and its shadow
    d.ellipse(S(SLAB_X0 - 30, 1500, SLAB_X1 + 40, 1552), fill=shade(GROUND, 0.80))
    d.rounded_rectangle(S(SLAB_X0, SLAB_TOP, SLAB_X1, 1522), radius=int(10 * SS), fill=STONE_M)
    d.rounded_rectangle(S(SLAB_X0 + 10, SLAB_TOP - 8, SLAB_X1 - 10, SLAB_TOP + 14),
                        radius=int(8 * SS), fill=STONE_L)
    # grass tufts and pebbles over the ground (kept off the pond and the slab)
    rnd = random.Random(77)
    for _ in range(96):
        y = rnd.uniform(1250, H - 20)
        x = rnd.uniform(10, W - 10)
        if (x - POND[0]) ** 2 / (POND[2] ** 2) + (y - POND[1]) ** 2 / (POND[3] ** 2) < 1.05:
            continue
        if SLAB_X0 - 30 < x < SLAB_X1 + 40 and 1450 < y < 1560:
            continue
        grass_tuft(d, x, y, 0.34 + (y - 1250) / 1200, shade(GROUND, 1.55))
    for _ in range(20):
        px, py = rnd.uniform(20, W - 20), rnd.uniform(1290, H - 16)
        if (px - POND[0]) ** 2 / ((POND[2] + 30) ** 2) + (py - POND[1]) ** 2 / ((POND[3] + 24) ** 2) < 1.0:
            continue
        pebble(d, px, py, rnd.uniform(5, 11), shade(GROUND_EDGE, 1.05))
    return done(im)


# ------------------------------------------------------------- sprites
def poosalar_sprite(s=1.0, smile=1.0):
    """Poosalar: old, grey topknot, vibhuti on the brow, white dhoti and a white
    angavastram, sacred thread, hands folded at the chest, eyes closed."""
    k = 2
    w, h = int(300 * s), int(360 * s)
    c = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    K = s * k

    def P(x, y):
        return (x * K, y * K)

    def B(x0, y0, x1, y1):
        return (x0 * K, y0 * K, x1 * K, y1 * K)

    # the white dhoti over the crossed legs
    d.rounded_rectangle(B(46, 262, 254, 348), radius=int(34 * K), fill=DHOTI + (255,))
    d.ellipse(B(30, 288, 122, 346), fill=DHOTI + (255,))
    d.ellipse(B(178, 288, 270, 346), fill=DHOTI + (255,))
    d.rounded_rectangle(B(46, 328, 254, 348), radius=int(14 * K), fill=DHOTI_D + (255,))
    d.line([P(118, 294), P(150, 332), P(182, 294)], fill=DHOTI_D + (255,), width=int(6 * K))
    # torso
    d.rounded_rectangle(B(96, 150, 204, 276), radius=int(30 * K), fill=SKIN + (255,))
    # the angavastram over his left shoulder
    d.polygon([P(98, 150), P(128, 148), P(114, 240), P(92, 262)], fill=DHOTI + (255,))
    # the sacred thread
    d.line([P(154, 156), P(192, 246)], fill=(250, 240, 220, 255), width=int(6 * K))
    # arms folded at the chest (anjali)
    d.line([P(102, 186), P(130, 232)], fill=SKIN + (255,), width=int(24 * K))
    d.line([P(198, 186), P(170, 232)], fill=SKIN + (255,), width=int(24 * K))
    d.ellipse(B(126, 214, 158, 252), fill=shade(SKIN, 0.94) + (255,))
    d.ellipse(B(144, 214, 176, 252), fill=shade(SKIN, 0.94) + (255,))
    # neck + head
    d.rectangle(B(132, 124, 168, 156), fill=SKIN + (255,))
    d.ellipse(B(100, 44, 200, 148), fill=SKIN + (255,))
    d.ellipse(B(92, 26, 208, 92), fill=HAIR_W + (255,))
    d.ellipse(B(176, 8, 212, 44), fill=HAIR_W + (255,))          # the kudumi
    d.ellipse(B(86, 76, 108, 112), fill=shade(SKIN, 0.9) + (255,))
    d.ellipse(B(192, 76, 214, 112), fill=shade(SKIN, 0.9) + (255,))
    # vibhuti on the forehead
    for i in range(3):
        d.line([P(136, 76 + i * 9), P(164, 76 + i * 9)], fill=(250, 248, 240, 255), width=int(5 * K))
    # closed eyes and white brows
    d.arc(B(116, 100, 148, 126), 20, 160, fill=DARK + (255,), width=int(5 * K))
    d.arc(B(152, 100, 184, 126), 20, 160, fill=DARK + (255,), width=int(5 * K))
    d.arc(B(114, 86, 148, 110), 200, 340, fill=HAIR_WD + (255,), width=int(4 * K))
    d.arc(B(152, 86, 186, 110), 200, 340, fill=HAIR_WD + (255,), width=int(4 * K))
    if smile > 0.5:
        d.arc(B(134, 118, 166, 144), 20, 160, fill=DARK + (255,), width=int(5 * K))
    else:
        d.line([P(138, 132), P(162, 132)], fill=DARK + (255,), width=int(5 * K))
    return c.resize((w, h), Image.LANCZOS)


def king_sprite(s=1.0, arm=0.0):
    """a small distant king: gold crown, orange shawl, white dhoti."""
    k = 2
    w, h = int(120 * s), int(220 * s)
    c = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    K = s * k

    def P(x, y):
        return (x * K, y * K)

    def B(x0, y0, x1, y1):
        return (x0 * K, y0 * K, x1 * K, y1 * K)

    d.line([P(48, 152), P(46, 204)], fill=SKIN + (255,), width=int(16 * K))
    d.line([P(72, 152), P(74, 204)], fill=SKIN + (255,), width=int(16 * K))
    d.ellipse(B(32, 198, 62, 214), fill=shade(SKIN, 0.86) + (255,))
    d.ellipse(B(60, 198, 90, 214), fill=shade(SKIN, 0.86) + (255,))
    d.rounded_rectangle(B(30, 116, 90, 166), radius=int(14 * K), fill=DHOTI + (255,))
    d.rounded_rectangle(B(32, 62, 88, 124), radius=int(20 * K), fill=SKIN + (255,))
    d.polygon([P(32, 64), P(88, 64), P(80, 122), P(40, 122)], fill=KING_SHAWL + (255,))
    d.line([P(34, 74), P(16, 112)], fill=SKIN + (255,), width=int(16 * K))
    hx, hy = 96 + 14 * arm, 106 - 58 * arm
    d.line([P(86, 74), P(hx, hy)], fill=SKIN + (255,), width=int(16 * K))
    d.rectangle(B(52, 40, 68, 64), fill=SKIN + (255,))
    d.ellipse(B(40, 20, 80, 62), fill=SKIN + (255,))
    d.ellipse(B(38, 12, 82, 34), fill=HAIR + (255,))
    d.polygon([P(36, 24), P(60, 2), P(84, 24)], fill=CROWN + (255,))
    d.polygon([P(36, 24), P(43, 6), P(52, 22)], fill=CROWN_D + (255,))
    d.polygon([P(84, 24), P(77, 6), P(68, 22)], fill=CROWN_D + (255,))
    for sx in (-1, 1):
        d.ellipse(B(60 + sx * 11 - 5, 40, 60 + sx * 11 + 5, 50), fill=DARK + (255,))
    d.arc(B(50, 46, 72, 62), 20, 160, fill=DARK + (255,), width=int(4 * K))
    return c.resize((w, h), Image.LANCZOS)


def put(img, sp, cx, bottom):
    img.alpha_composite(sp, (int(cx - sp.width / 2), int(bottom - sp.height)))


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
    "b1": ["மனதிலேயே கோயில்", "கட்டிய பூசலார்!"],
    "b2": ["காஞ்சியில் மன்னன்", "கல்லால் கோயில் கட்டினான்"],
    "b3": ["இறைவன் தேர்ந்தது", "பூசலாரின் மனக்கோயிலை!"],
    "b4": ["உள்ளத்தின் அன்பே", "பெரிய கோயில்!"],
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
    build_mind()
    BG["wide"] = field_bg()
    build_cloud_layer()


def blink(t, phase, period):
    """one character's blink: never lands on frame 0, each character out of step"""
    return 1.0 if ((t + phase) % period) < 0.10 else 0.0


# ------------------------------------------------------- the paper finish
# A fine paper tooth + a soft vignette over the finished frame (own numpy code,
# the grainy picture-book idea - cloveric/claude-drawing-skill, MIT). It takes
# the digital smoothness off the flat fills so the picture reads like a print.
_GRAIN = None
_VIG = None


def build_look():
    global _GRAIN, _VIG
    rnd = np.random.default_rng(20261230)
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


def birds_fill(img, t):
    """three filled bird silhouettes crossing the dawn sky, below the caption."""
    d = ImageDraw.Draw(img, "RGBA")
    col = shade(GROUND, 0.42)
    for k in range(3):
        x = ((t * (52 + k * 15) + k * 430) % (W + 320)) - 160
        y = 656 + k * 54 + math.sin(t * 1.6 + k) * 12
        w = 20 + k * 5
        lift = 10 + 8 * math.sin(t * 7.5 + k * 1.7)
        d.polygon([(x, y), (x - w, y - lift), (x - w * 0.30, y - lift * 0.25)], fill=col + (228,))
        d.polygon([(x, y), (x + w, y - lift), (x + w * 0.30, y - lift * 0.25)], fill=col + (228,))
        d.ellipse((x - 5, y - 4, x + 5, y + 4), fill=col + (228,))


def shimmer(img, t):
    """glints running across the village tank."""
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy, rx, ry = POND
    for k in range(7):
        yy = cy - 96 + k * 32
        hw = rx * math.sqrt(max(0.0, 1 - ((yy - cy) / ry) ** 2)) * 0.70
        if hw < 40:
            continue
        x = cx + math.sin(t * (0.6 + 0.1 * k) + k * 1.9) * (hw - 60)
        w = 56 + 28 * math.sin(t * 0.9 + k)
        a = int(70 + 50 * (0.5 + 0.5 * math.sin(t * 1.6 + k * 1.3)))
        d.rounded_rectangle((x - w, yy - 5, x + w, yy + 5), radius=5, fill=WATER_HI + (a,))


def draw_scaffold(img, t, tl):
    """bamboo scaffolding and a dust puff on the king's temple while it is built."""
    a = int(210 * max(0.0, 1.0 - tl / 4.2))
    if a <= 6:
        return
    d = ImageDraw.Draw(img, "RGBA")
    col = shade(GROUND, 0.70) + (a,)
    x0, x1 = TEMPLE_X0 + 16, TEMPLE_X1 - 16
    top, bot = 966, 1216
    for x in range(x0, x1 + 1, 62):
        d.line((x, top, x, bot), fill=col, width=6)
    for y in (992, 1070, 1146, 1212):
        d.line((x0, y, x1, y), fill=col, width=5)
    for k in range(4):
        p = (t * 0.5 + k * 0.25) % 1.0
        r = 6 + 14 * p
        cx = x0 + 50 + k * 62
        cy = bot - 10 - 40 * p
        d.ellipse((cx - r, cy - r, cx + r, cy + r),
                  fill=(228, 192, 162, int(a * 0.32 * (1 - p))))


def frame(i):
    t = i / FPS
    img = BG["wide"].copy()
    draw_clouds(img, t, 14)                              # drifting dawn clouds
    birds_fill(img, t)                                   # filled silhouettes, below the caption
    leaves(img, t)                                       # a few leaves, below the caption band
    shimmer(img, t)                                      # glints on the village tank
    add_glow(img, GLOW_S, SUN_POS[0], SUN_POS[1], 0.16 + 0.03 * math.sin(t * 1.1))
    poo_bob = 2 * math.sin(t * 1.5)                      # slow breathing

    if t < BEAT_T[1][0]:                                 # 1 hook - the mind-temple over him
        draw_mind(img, t, 0.42 + 0.05 * math.sin(t * 1.6))
        put(img, poosalar_sprite(0.95, smile=0.0), POO_X, POO_FOOT + poo_bob)
        img = camera(boil(img, i), t)
        centered(img, L["hook"], TEXT_AT)                # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                               # 2 setup - the king's stone temple
        tl = t - BEAT_T[1][0]
        draw_mind(img, t, 0.30 + 0.04 * math.sin(t * 1.4))
        draw_scaffold(img, t, tl)
        put(img, king_sprite(0.62, arm=0.5 + 0.4 * math.sin(t * 2.2)), KING_X, KING_FOOT)
        put(img, poosalar_sprite(0.95, smile=0.0), POO_X, POO_FOOT + poo_bob)
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b2"], TEXT_AT + 10, tl)

    elif t < BEAT_T[3][0]:                               # 3 turn - the lord picks the mind-temple
        tl = t - BEAT_T[2][0]
        k = 0.42 + 0.58 * ease_out(min(1.0, tl / 1.1))
        k = min(1.0, k) * (0.92 + 0.08 * math.sin(t * 2.4))
        light_beam(img, t, min(1.0, tl / 0.6))
        draw_mind(img, t, k)
        sparkles(img, t, tl, 14)
        put(img, king_sprite(0.62, arm=0.2), KING_X, KING_FOOT)
        put(img, poosalar_sprite(0.95, smile=1.0 if tl > 1.2 else 0.0), POO_X, POO_FOOT + poo_bob)
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b3"], TEXT_AT + 10, tl)

    elif t < BEAT_T[4][0]:                               # 4 moral - his folded hands
        tl = t - BEAT_T[3][0]
        light_beam(img, t, 0.45)
        draw_mind(img, t, 0.95 + 0.05 * math.sin(t * 2.2))
        sparkles(img, t, tl + 5.0, 10)
        put(img, king_sprite(0.62, arm=0.0), KING_X, KING_FOOT)
        put(img, poosalar_sprite(0.95, smile=1.0), POO_X, POO_FOOT + poo_bob)
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b4"], TEXT_AT + 30, tl)

    else:                                                # 5 end card
        tl = t - BEAT_T[4][0]
        draw_mind(img, t, 0.80 + 0.05 * math.sin(t * 2.0))
        put(img, poosalar_sprite(0.95, smile=1.0), POO_X, POO_FOOT + poo_bob)
        img.alpha_composite(VEIL_END)                      # the dawn bank stays, veiled, behind the card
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
    "மனதிலேயே கோயில் கட்டிய பூசலார்!",
    "காஞ்சியில் மன்னன் கல்லால் கோயில் கட்டினான்.",
    "இறைவன் தேர்ந்தது பூசலாரின் மனக்கோயிலை!",
    "உள்ளத்தின் அன்பே பெரிய கோயில்!",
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

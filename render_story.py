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
DISP = "/scratch/work/fonts/fawzar-thullal/fonts/ttf/FawzarThullal-Bold.ttf"
if not os.path.exists(DISP):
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

BEAT_T = [(0.0, 2.95), (2.95, 8.35), (8.35, 13.40), (13.40, 16.70), (16.70, 20.00)]
VO_AT = [0.00, 2.95, 8.35, 13.40, 16.70]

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
        for k, a in ((2.3, 55), (1.8, 80), (1.4, 110)):
            d.ellipse(S(cx - r * k, cy - r * k, cx + r * k, cy + r * k),
                      fill=CELESTIAL_COL + (a,))
        d.ellipse(S(cx - r, cy - r, cx + r, cy + r), fill=CELESTIAL_COL)
        for k in range(12):
            ang = k * math.pi / 6
            x0, y0 = cx + math.cos(ang) * r * 1.45, cy + math.sin(ang) * r * 1.45
            x1, y1 = cx + math.cos(ang) * r * 1.95, cy + math.sin(ang) * r * 1.95
            d.line(S(x0, y0, x1, y1), fill=CELESTIAL_COL + (150,), width=int(9 * SS))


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
        cy = rnd.randint(60, 360)
        s = rnd.uniform(0.7, 1.2)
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
# The crow (காக்கை) and the fox (நரி) of this Short, drawn fresh.
LEAF1 = (66, 144, 70)
LEAF2 = (48, 112, 56)
LEAF3 = (86, 164, 88)
BARK = (108, 74, 46)
BARK_D = (80, 54, 34)
CROW_DK = (30, 32, 50)
CROW_MD = (46, 48, 72)
CROW_LT = (64, 66, 96)
CROW_BK = (240, 180, 62)
CROW_BK_D = (208, 146, 42)
FOX = (228, 122, 40)
FOX_D = (192, 94, 28)
FOX_C = (255, 240, 214)
SNACK = (242, 198, 96)
SNACK_D = (196, 148, 54)


def R(k, *v):
    return tuple(int(x * k) for x in v)


def tree(d, k, tx, base, crown_cy, crown_r, trunk_top=None):
    """trunk plus a cluster of crown circles. crown_cy is the crown centre."""
    tt = trunk_top if trunk_top is not None else crown_cy
    d.polygon(R(k, tx - 30, tt, tx + 30, tt, tx + 54, base, tx - 54, base), fill=BARK)
    d.polygon(R(k, tx - 54, base - 34, tx + 54, base - 34, tx + 70, base, tx - 70, base),
              fill=BARK_D)
    d.rectangle(R(k, tx - 30, tt - 16, tx + 30, tt + 22), fill=BARK_D)
    # crown, darker behind, lighter in front
    d.ellipse(R(k, tx - crown_r * 0.95, crown_cy - crown_r * 0.35,
                tx + crown_r * 0.95, crown_cy + crown_r * 0.95), fill=LEAF2)
    d.ellipse(R(k, tx - crown_r * 1.20, crown_cy - crown_r * 0.20,
                tx + crown_r * 0.20, crown_cy + crown_r * 0.80), fill=LEAF1)
    d.ellipse(R(k, tx - crown_r * 0.30, crown_cy - crown_r * 1.00,
                tx + crown_r * 1.05, crown_cy + crown_r * 0.30), fill=LEAF1)
    d.ellipse(R(k, tx - crown_r * 0.80, crown_cy - crown_r * 0.95,
                tx + crown_r * 0.10, crown_cy - crown_r * 0.05), fill=LEAF3)


def branch(d, k, x0, x1, y, w=17):
    d.line(R(k, x0, y, x1, y), fill=BARK, width=int(w * k))
    d.line(R(k, x0, y + w * 0.55, x1, y + w * 0.55), fill=BARK_D, width=int(w * 0.35 * k))


def crow(d, k, cx, cy, s=1.0, beak=0.0, tilt=0.0, bob=0.0, blink=0.0, wing=0.0):
    """a crow facing right, perched: (cx, cy) is where its feet stand."""
    by = cy - 76 * s + bob * 6 * s
    # legs
    for lx in (-26, 20):
        d.line(R(k, cx + lx * s, by + 40 * s, cx + lx * s, cy), fill=(54, 42, 38),
               width=max(2, int(8 * s * k)))
    # tail
    d.polygon(R(k, cx - 50 * s, by - 34 * s, cx - 156 * s, by - 78 * s - wing * 14 * s,
                cx - 166 * s, by - 14 * s, cx - 44 * s, by + 26 * s), fill=CROW_DK)
    # body
    d.ellipse(R(k, cx - 80 * s, by - 66 * s, cx + 80 * s, by + 64 * s), fill=CROW_DK)
    # wing
    d.ellipse(R(k, cx - 56 * s, by - 40 * s, cx + 24 * s, by + 44 * s), fill=CROW_MD)
    d.arc(R(k, cx - 54 * s, by - 36 * s, cx + 20 * s, by + 30 * s), 100, 250,
          fill=CROW_LT, width=max(2, int(5 * s * k)))
    # neck + head
    hx = cx + 60 * s + tilt * 22 * s
    hy = by - 100 * s + bob * 8 * s + tilt * 8 * s
    d.polygon(R(k, cx + 6 * s, by - 24 * s, cx + 18 * s, by - 78 * s,
                cx + 78 * s, by - 62 * s, cx + 40 * s, by + 16 * s), fill=CROW_DK)
    d.ellipse(R(k, hx - 47 * s, hy - 47 * s, hx + 47 * s, hy + 47 * s), fill=CROW_DK)
    # crest feather
    d.polygon(R(k, hx - 30 * s, hy - 40 * s, hx - 54 * s, hy - 58 * s,
                hx - 16 * s, hy - 46 * s), fill=CROW_DK)
    # beak: two halves that open with `beak` (0..1)
    bx = hx + 30 * s
    op = 0.55 * beak
    d.polygon(R(k, bx, hy - 6 * s, bx + 70 * s, hy - 14 * s - 46 * s * op, bx, hy + 4 * s),
              fill=CROW_BK)
    d.polygon(R(k, bx, hy + 4 * s, bx + 70 * s, hy + 10 * s + 46 * s * op, bx, hy + 16 * s),
              fill=CROW_BK_D)
    # eye
    ex, ey = hx + 16 * s, hy - 12 * s
    if blink > 0.5:                      # a squint: a thin lid, not a bar
        d.ellipse(R(k, ex - 15 * s, ey - 6 * s, ex + 15 * s, ey + 6 * s), fill=(250, 250, 252))
        d.line(R(k, ex - 15 * s, ey, ex + 15 * s, ey), fill=(30, 32, 50),
               width=max(2, int(4 * s * k)))
    else:
        d.ellipse(R(k, ex - 15 * s, ey - 15 * s, ex + 15 * s, ey + 15 * s), fill=(250, 250, 252))
        d.ellipse(R(k, ex - 7 * s, ey - 7 * s, ex + 9 * s, ey + 9 * s), fill=(20, 20, 28))
    return (bx + 70 * s, hy - 6 * s)


def snack(d, k, cx, cy, s=1.0, sq=0.0):
    """the golden பலகாரம் held in the beak; `sq` > 0 squashes it on landing."""
    rx, ry = 34 * s * (1 + sq), 30 * s * (1 - 0.75 * sq)
    d.ellipse(R(k, cx - rx, cy - ry, cx + rx, cy + ry), fill=SNACK)
    d.ellipse(R(k, cx - rx * 0.88, cy + ry * 0.28, cx + rx * 0.88, cy + ry * 1.12), fill=SNACK_D)
    d.ellipse(R(k, cx - rx * 0.52, cy - ry * 0.72, cx - rx * 0.06, cy - ry * 0.26),
              fill=(255, 232, 170))


def fox(d, k, cx, cy, s=1.0, tail=0.0, ear=0.0, paw=0.0, mouth=0.0, look=0.0, blink=0.0):
    """a fox facing right, standing: (cx, cy) is the ground under its feet."""
    by = cy - 96 * s
    # tail (behind), swings with `tail`
    ty = by - 34 * s + tail * 22 * s
    d.ellipse(R(k, cx - 210 * s, ty - 52 * s, cx - 62 * s, ty + 54 * s), fill=FOX_D)
    d.ellipse(R(k, cx - 226 * s, ty - 46 * s, cx - 150 * s, ty + 22 * s), fill=FOX_C)
    # legs
    for lx in (-44, 40):
        d.rectangle(R(k, cx + lx * s - 17 * s, by + 30 * s, cx + lx * s + 17 * s, cy), fill=FOX_D)
    # body
    d.ellipse(R(k, cx - 96 * s, by - 76 * s, cx + 96 * s, by + 78 * s), fill=FOX)
    d.ellipse(R(k, cx - 20 * s, by - 4 * s, cx + 88 * s, by + 76 * s), fill=FOX_C)
    # raised front paw
    px0, py0 = cx + 60 * s, by - 10 * s
    px1 = cx + (86 + 26 * paw) * s
    py1 = by - (90 + 40 * paw) * s
    d.line(R(k, px0, py0, px1, py1), fill=FOX, width=max(3, int(26 * s * k)))
    d.ellipse(R(k, px1 - 22 * s, py1 - 22 * s, px1 + 22 * s, py1 + 22 * s), fill=FOX)
    d.ellipse(R(k, px1 - 10 * s, py1 - 10 * s, px1 + 12 * s, py1 + 12 * s), fill=FOX_D)
    # head
    hx = cx + 74 * s + look * 10 * s
    hy = by - 118 * s - look * 14 * s
    d.ellipse(R(k, hx - 58 * s, hy - 54 * s, hx + 58 * s, hy + 54 * s), fill=FOX)
    # ears
    d.polygon(R(k, hx - 44 * s, hy - 40 * s, hx - 30 * s, hy - 96 * s - ear * 12 * s,
                hx - 2 * s, hy - 44 * s), fill=FOX)
    d.polygon(R(k, hx + 6 * s, hy - 44 * s, hx + 36 * s, hy - 96 * s - ear * 12 * s,
                hx + 48 * s, hy - 34 * s), fill=FOX)
    d.polygon(R(k, hx - 34 * s, hy - 48 * s, hx - 28 * s, hy - 78 * s - ear * 8 * s,
                hx - 14 * s, hy - 50 * s), fill=(250, 206, 190))
    d.polygon(R(k, hx + 14 * s, hy - 50 * s, hx + 32 * s, hy - 78 * s - ear * 8 * s,
                hx + 38 * s, hy - 42 * s), fill=(250, 206, 190))
    # snout
    d.polygon(R(k, hx + 30 * s, hy - 6 * s, hx + 96 * s, hy + 6 * s + mouth * 10 * s,
                hx + 30 * s, hy + 30 * s), fill=FOX_C)
    d.ellipse(R(k, hx + 78 * s, hy - 4 * s, hx + 104 * s, hy + 22 * s), fill=(40, 30, 34))
    if mouth > 0.05:
        d.polygon(R(k, hx + 40 * s, hy + 20 * s, hx + 86 * s, hy + 30 * s + 22 * s * mouth,
                    hx + 40 * s, hy + 44 * s + 10 * s * mouth), fill=(150, 48, 48))
    # eye
    ex, ey = hx + 20 * s, hy - 12 * s
    if blink > 0.5:                      # a squint: a thin lid, not a bar
        d.ellipse(R(k, ex - 13 * s, ey - 5 * s, ex + 13 * s, ey + 5 * s), fill=(255, 252, 244))
        d.line(R(k, ex - 13 * s, ey, ex + 13 * s, ey), fill=(120, 58, 26),
               width=max(2, int(4 * s * k)))
    else:
        d.ellipse(R(k, ex - 13 * s, ey - 13 * s, ex + 13 * s, ey + 13 * s), fill=(255, 252, 244))
        d.ellipse(R(k, ex - 6 * s, ey - 5 * s, ex + 8 * s, ey + 9 * s), fill=(26, 18, 16))
    return (hx + 92 * s, hy + 14 * s)


def sound_arcs(d, k, cx, cy, t, n=3, r0=90, span=300, spread=1.0):
    """three curved waves leaving the fox's mouth toward the crow."""
    for j in range(n):
        p = ((t * 0.85 + j * 0.25) % 1.0)
        r = r0 + p * span * spread
        a = int(235 * (1 - p) ** 0.7)
        if a <= 6:
            continue
        d.arc(R(k, cx - r, cy - r, cx + r, cy + r), -62, -6,
              fill=(255, 250, 232, a), width=max(4, int(20 * (1 - 0.55 * p) * k)))


def crow_facing_left(img, cx, cy, s=1.0, **kw):
    """the same crow, mirrored so it looks down at the fox on its left."""
    w, h = int(460 * s), int(420 * s)
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    fxp, fyp = cx - w * 0.55, cy - h * 0.88
    tip = crow(d, 1, w * 0.55, h * 0.88, s, **kw)
    lay = lay.transpose(Image.FLIP_LEFT_RIGHT)
    img.alpha_composite(lay, (int(fxp), int(fyp)))
    return (fxp + (w - tip[0]), fyp + tip[1])


# ------------------------------------------------------------ scene builders
def scene1_base():
    """wide: tree left, branch, ground"""
    im, d = new_art()
    celestial(d)
    d.ellipse(S(-260, 940, 560, 1360), fill=HILL1)
    d.ellipse(S(520, 980, 1420, 1400), fill=HILL2)
    ground(d, 1220)
    tree(d, SS, 250, 1226, 800, 186)
    branch(d, SS, 250, 620, 880)
    return done(im)


def scene2_base():
    """close-up on the crow: branch across the frame, crown at the left edge"""
    im, d = new_art()
    celestial(d)
    d.ellipse(S(-260, 1010, 520, 1400), fill=HILL1)
    d.ellipse(S(560, 1040, 1420, 1420), fill=HILL2)
    ground(d, 1240)
    tree(d, SS, 120, 1246, 800, 214)
    branch(d, SS, 120, 830, 1010, 24)
    return done(im)


def scene3_base():
    """the fox below, the crow up on the right"""
    im, d = new_art()
    celestial(d)
    d.ellipse(S(-220, 980, 520, 1380), fill=HILL1)
    d.ellipse(S(560, 1000, 1400, 1400), fill=HILL2)
    ground(d, 1240)
    tree(d, SS, 1080, 1246, 700, 158)
    branch(d, SS, 1080, 690, 860, 20)
    return done(im)


def scene4_base():
    """the same wide as the hook - the snack falls"""
    return scene1_base()


def scene5_base():
    """end card: the wide scene, veiled"""
    return scene1_base()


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
    "b1": ["வாயில் பலகாரம்!", "நரி கேட்டது: பாடு!"],
    "b2": ["மரத்தில் காக்கை", "வாயில் சுவையான பலகாரம்"],
    "b3": ["'உன் குரல் இனிமை!'", "நரி புகழ்ந்து பேசியது"],
    "b4": ["புகழ்ச்சிக்கு மயங்காதே!"],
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
        d = ImageDraw.Draw(img, "RGBA")
        bob = math.sin(t * 2.6)
        tip = crow(d, 1, 470, 880, 1.0, beak=0.0, bob=bob,
                   tilt=math.sin(t * 1.7) * 0.30, blink=blink_at(t, [1.35]))
        snack(d, 1, tip[0] + 22, tip[1] + 4, 1.0 + 0.03 * math.sin(t * 6))
        fox(d, 1, 782, 1240, 1.0, tail=math.sin(t * 2.4), ear=abs(math.sin(t * 3.1)),
            paw=0.55 + 0.08 * math.sin(t * 2.2), look=0.6, blink=blink_at(t, [2.05]))
        img = camera(img, t)
        centered(img, L["hook"], TEXT_AT)          # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                                 # ---------- 2 setup
        img.alpha_composite(BG[2])
        draw_clouds(img, t)
        birds(img, t)
        stars(img, t, STARS2)
        ambient(img, t)
        tl = t - BEAT_T[1][0]
        d = ImageDraw.Draw(img, "RGBA")
        bob = math.sin(tl * 2.2) * 0.8
        tip = crow(d, 1, 520, 1010, 1.8, beak=0.0, bob=bob,
                   tilt=math.sin(tl * 1.3) * 0.28, blink=blink_at(t, [4.5, 6.9]))
        snack(d, 1, tip[0] + 34, tip[1] + 6, 1.7 + 0.05 * math.sin(tl * 5))
        fox(d, 1, 892, 1240, 0.78, tail=math.sin(tl * 2.3), ear=abs(math.sin(tl * 2.8)),
            paw=0.5, look=0.7, blink=blink_at(t, [5.9]))
        img = fade_in(camera(img, t), tl)
        beat_text(img, L["b2"], TEXT_AT + 20, tl)

    elif t < BEAT_T[3][0]:                                 # ---------- 3 turn
        img.alpha_composite(BG[3])
        draw_clouds(img, t)
        birds(img, t)
        stars(img, t, STARS2)
        ambient(img, t)
        tl = t - BEAT_T[2][0]
        d = ImageDraw.Draw(img, "RGBA")
        # the fox calls up to the crow: mouth opens, waves rise to the branch
        m = 0.5 + 0.5 * math.sin(tl * 7.4)
        mouth = fox(d, 1, 452, 1240, 1.58, tail=math.sin(tl * 2.6) * 0.9,
                    ear=abs(math.sin(tl * 3.4)), paw=0.9 + 0.12 * math.sin(tl * 5.0),
                    mouth=m, look=0.9, blink=blink_at(t, [10.6]))
        sound_arcs(d, 1, mouth[0] - 10, mouth[1] + 10, tl)
        crow_facing_left(img, 860, 860, 0.95, beak=0.0, bob=math.sin(tl * 2.0) * 0.9,
                         tilt=-0.35 + math.sin(tl * 1.6) * 0.25, blink=blink_at(t, [11.8]))
        img = fade_in(camera(img, t), tl)
        beat_text(img, L["b3"], TEXT_AT + 20, tl)

    elif t < BEAT_T[4][0]:                                 # ---------- 4 moral
        img.alpha_composite(BG[4])
        draw_clouds(img, t)
        birds(img, t)
        stars(img, t, STARS4)
        ambient(img, t)
        tl = t - BEAT_T[3][0]
        d = ImageDraw.Draw(img, "RGBA")
        # the crow opens its beak to sing - and the snack drops
        op = ease_out((tl - 0.25) / 0.35)
        tip = crow(d, 1, 470, 880, 1.0, beak=op, bob=math.sin(t * 2.2) * 0.6,
                   tilt=0.25 * op, blink=0.0)
        fox(d, 1, 782, 1240, 1.0, tail=math.sin(tl * 3.0) * 1.2, ear=abs(math.sin(tl * 4.0)),
            paw=0.9 + 0.1 * math.sin(tl * 6.0), mouth=0.8 if tl > 1.8 else 0.25, look=0.9)
        if tl < 0.55:
            snack(d, 1, tip[0] + 20, tip[1] + 4, 1.0)
        else:
            p = min(1.0, (tl - 0.55) / 1.25)
            sx = tip[0] + 20 + (858 - tip[0] - 20) * p
            sy = tip[1] + 4 + (1206 - tip[1] - 4) * (p ** 1.7)
            land = tl - 1.80
            sq = 0.34 * (1 - land / 0.45) if 0 <= land < 0.45 else 0.0
            snack(d, 1, sx, sy + 16 * sq, 1.0 + 0.06 * math.sin(p * 9.0) * (1 - p), sq=sq)
        img = fade_in(camera(img, t), tl)
        beat_text(img, L["b4"], TEXT_AT + 40, tl)

    else:                                                  # ---------- 5 end card
        img.alpha_composite(BG[5])
        tl = t - BEAT_T[4][0]
        draw_clouds(img, t)
        birds(img, t)
        stars(img, t, STARS1)
        ambient(img, t)
        d = ImageDraw.Draw(img, "RGBA")
        tip = crow(d, 1, 470, 880, 1.0, beak=0.5, bob=math.sin(t * 2.2) * 0.6,
                   tilt=0.15, blink=blink_at(t, [18.4]))
        fox(d, 1, 782, 1240, 1.0, tail=math.sin(t * 2.6) * 0.8, ear=abs(math.sin(t * 2.0)),
            paw=0.7, look=0.8)
        snack(d, 1, 858, 1206, 1.0)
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
    "காக்கை வாயில் ஒரு பலகாரம்! அதை நரி பார்த்தது.",
    "மரத்தில் ஒரு காக்கை. வாயில் சுவையான பலகாரம்.",
    "நரி கீழே நின்று, உன் குரல் ரொம்ப இனிமை, பாடு என்றது.",
    "புகழ்ச்சிக்கு மயங்காதே!",
    "தினமும் புதிய கதை. சப்ஸ்கிரைப் பண்ணுங்க!",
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

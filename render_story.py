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
        y = 660 + k * 46 + math.sin(t * 1.7 + k) * 10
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



# ------------------------------------------------------- the pumpkin path
# One golden-hour village path, four set-ups: the wolf and the tiger block
# paatti (hook), paatti promises to come back fat (setup), the daughter
# hands her the giant pumpkin (turn), the pumpkin rolls home while wolf and
# tiger squabble over who gets her (moral).


def shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


FIELD, FIELD_D = (178, 160, 84), (150, 130, 62)
PATH_C, PATH_E = (198, 158, 106), (162, 122, 80)
PATT_SARI, PATT_BORDER = (168, 60, 48), (240, 178, 60)
PATT_HAIR = (242, 240, 230)
DAU_SARI, DAU_BORDER = (56, 128, 96), (246, 198, 84)
WOLF_C, WOLF_D, WOLF_L = (128, 132, 148), (70, 74, 94), (184, 188, 202)
TIG_C, TIG_D, TIG_L = (226, 138, 46), (74, 40, 22), (252, 228, 178)
PUMP_C, PUMP_D, PUMP_L = (232, 120, 34), (186, 82, 22), (255, 178, 78)
PUMP_IN = (86, 40, 20)
STEM_C = (98, 132, 54)
WOOD_C = (116, 78, 44)
TREE_G, TREE_GL, TRUNK = (104, 118, 58), (132, 146, 74), (108, 74, 46)
PATH_TOP = 1252
SKIN_P = (186, 122, 82)


def path_x(y):
    """the left and right edge of the dirt path at height y."""
    p = max(0.0, min(1.0, (y - PATH_TOP) / (H - PATH_TOP)))
    return 512 + (262 - 512) * p, 566 + (826 - 566) * p


def grass_tuft(d, x, y, s, col):
    for dx, dy, w in ((-10, 0, 0), (0, -6, 0), (11, 0, 0)):
        d.line(S(x + dx, y, x + dx * 1.5 + dx, y - (26 + dy) * s), fill=col, width=int(5 * SS))


def field_bg():
    """the static golden-hour art: sky, sun, hills, fields, path, trees, hut."""
    im, d = new_art()
    celestial(d)
    clouds(d, y0=40, seed=9, n=4)
    # far hills behind the fields
    d.polygon(S(0, HORIZON + 6, 0, 1108, 150, 1044, 330, 1086, 520, 1124, 760, 1094,
                900, 1054, 1080, 1116, 1080, HORIZON + 6), fill=HILL2)
    d.polygon(S(360, HORIZON + 6, 560, 1098, 760, 1152, 940, 1122, 1080, 1160,
                1080, HORIZON + 6), fill=HILL1)
    # the ground
    d.rectangle(S(0, HORIZON, W, H), fill=GROUND)
    # the two crop fields either side of the path
    d.polygon(S(0, PATH_TOP, 512, PATH_TOP, 262, H, 0, H), fill=FIELD)
    d.polygon(S(566, PATH_TOP, W, PATH_TOP, W, H, 826, H), fill=FIELD)
    for i in range(10):
        p = (i / 9.0) ** 1.45
        y = PATH_TOP + 12 + (H - PATH_TOP) * p
        xl, xr = path_x(y)
        wdt = 4 + 12 * p
        d.line(S(0, y, xl - 6, y), fill=FIELD_D, width=int(wdt * SS))
        d.line(S(xr + 6, y, W, y), fill=FIELD_D, width=int(wdt * SS))
    rnd = random.Random(21)
    for _ in range(44):
        y = rnd.uniform(PATH_TOP + 40, H - 30)
        xl, xr = path_x(y)
        x = rnd.choice([rnd.uniform(8, xl - 24), rnd.uniform(xr + 24, W - 8)])
        grass_tuft(d, x, y, 0.5 + (y - PATH_TOP) / 900, shade(FIELD, 0.72))
    # the dirt path, with its two soft edges and a few pebbles
    d.polygon(S(512, PATH_TOP, 566, PATH_TOP, 826, H, 262, H), fill=PATH_C)
    d.line(S(512, PATH_TOP, 262, H), fill=PATH_E, width=int(16 * SS))
    d.line(S(566, PATH_TOP, 826, H), fill=PATH_E, width=int(16 * SS))
    for _ in range(26):
        y = rnd.uniform(PATH_TOP + 60, H - 20)
        xl, xr = path_x(y)
        x = rnd.uniform(xl + 20, xr - 20)
        r = 4 + 8 * (y - PATH_TOP) / (H - PATH_TOP)
        d.ellipse(S(x - r, y - r * 0.5, x + r, y + r * 0.5), fill=PATH_E)
    # the far hut with its thatched roof
    d.rectangle(S(646, 1186, 768, PATH_TOP + 4), fill=HUT_WALL)
    d.polygon(S(626, 1190, 788, 1190, 707, 1112), fill=HUT_ROOF)
    d.line(S(640, 1166, 776, 1166), fill=shade(HUT_ROOF, 0.8), width=int(6 * SS))
    d.line(S(658, 1142, 758, 1142), fill=shade(HUT_ROOF, 0.8), width=int(6 * SS))
    d.rectangle(S(692, 1214, 726, PATH_TOP + 4), fill=HUT_DOOR)
    # the big tamarind on the left, the palm on the right
    d.polygon(S(96, 1340, 150, 1340, 136, 1010, 104, 1010), fill=TRUNK)
    for cx, cy, r in ((120, 940, 150), (10, 1010, 104), (236, 1004, 112),
                      (120, 830, 108)):
        d.ellipse(S(cx - r, cy - r, cx + r, cy + r), fill=TREE_G)
    for cx, cy, r in ((90, 900, 62), (190, 950, 56), (120, 800, 46)):
        d.ellipse(S(cx - r, cy - r, cx + r, cy + r), fill=TREE_GL)
    d.polygon(S(962, 1344, 1002, 1344, 976, 1000, 946, 1004), fill=TRUNK)
    for ang in (-1.35, -0.95, -0.5, 0.05, 0.5, 0.95, 1.35):
        ex, ey = 960 + math.sin(ang) * 190, 990 - math.cos(ang) * 150
        d.line(S(960, 1000, ex, ey), fill=shade(TREE_G, 0.92), width=int(20 * SS))
        d.ellipse(S(ex - 46, ey - 34, ex + 46, ey + 34), fill=TREE_GL)
    d.ellipse(S(938, 962, 984, 1004), fill=shade(TRUNK, 0.8))
    # a small fence along the right edge of the path
    for k in range(5):
        y = 1400 + k * 104
        xl, xr = path_x(y)
        d.rectangle(S(xr + 26, y - 78, xr + 44, y + 10), fill=shade(WOOD_C, 1.05))
    # the darker foot band at the very bottom
    d.rectangle(S(0, 1868, W, H), fill=shade(GROUND, 0.86))
    for _ in range(26):
        grass_tuft(d, rnd.uniform(0, W), rnd.uniform(1872, H - 6), 1.0, shade(GROUND, 0.62))
    return done(im)


# ------------------------------------------------------------- sprites
def _k(c, k):
    return (int(round(c[0] * k)), int(round(c[1] * k)), int(round(c[2] * k)))


def paatti_sprite(s=1.0, blink=0.0, smile=1.0, arm=0.0):
    """the old woman, front view, walking stick in her right hand."""
    k = 2
    w, h = int(300 * s), int(470 * s)
    c = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    K = s * k
    def P(x, y):
        return (x * K, y * K)

    def B(x0, y0, x1, y1):
        return (x0 * K, y0 * K, x1 * K, y1 * K)

    # stick
    d.line([P(236, 196), P(250, 452)], fill=WOOD_C + (255,), width=int(13 * K))
    d.ellipse(B(222, 180, 252, 210), fill=WOOD_C + (255,))
    # feet
    d.ellipse(B(112, 444, 160, 470), fill=SKIN_P + (255,))
    d.ellipse(B(150, 444, 198, 470), fill=SKIN_P + (255,))
    # sari body
    d.polygon([P(96, 196), P(204, 196), P(238, 452), P(62, 452)], fill=PATT_SARI + (255,))
    d.ellipse(B(62, 420, 238, 470), fill=PATT_SARI + (255,))
    # pallu + border
    d.polygon([P(196, 196), P(216, 198), P(248, 452), P(224, 452)], fill=PATT_BORDER + (255,))
    d.rectangle(B(62, 424, 238, 452), fill=PATT_BORDER + (255,))
    d.line([P(70, 424), P(230, 424)], fill=shade(PATT_SARI, 0.8) + (255,), width=int(5 * K))
    # arms
    ax = 20 * arm
    d.line([P(100, 214), P(64, 300 - ax)], fill=PATT_SARI + (255,), width=int(22 * K))
    d.ellipse(B(48, 288 - ax, 80, 320 - ax), fill=SKIN_P + (255,))
    d.line([P(200, 214), P(236, 286)], fill=PATT_SARI + (255,), width=int(22 * K))
    d.ellipse(B(222, 276, 254, 308), fill=SKIN_P + (255,))
    # neck + head
    d.rectangle(B(136, 168, 164, 200), fill=SKIN_P + (255,))
    d.ellipse(B(100, 62, 200, 164), fill=PATT_HAIR + (255,))          # hair behind
    d.ellipse(B(104, 70, 196, 164), fill=SKIN_P + (255,))             # face
    d.ellipse(B(100, 58, 200, 108), fill=PATT_HAIR + (255,))          # hair cap
    d.ellipse(B(182, 62, 226, 106), fill=PATT_HAIR + (255,))          # bun
    # eyes
    for sx in (-19, 19):
        ex, ey = 150 + sx, 132
        if blink > 0.5:
            d.line([P(ex - 11, ey), P(ex + 11, ey)], fill=DARK + (255,), width=int(5 * K))
        else:
            d.ellipse(B(ex - 9, ey - 10, ex + 9, ey + 10), fill=DARK + (255,))
    d.ellipse(B(145, 110, 155, 120), fill=(178, 32, 32, 255))         # kumkum
    d.arc(B(138, 134, 162, 156), 200, 340, fill=shade(SKIN_P, 0.72) + (255,), width=int(4 * K))
    if smile > 0.5:
        d.arc(B(126, 142, 174, 174), 18, 162, fill=DARK + (255,), width=int(5 * K))
    else:
        d.ellipse(B(138, 148, 162, 176), fill=DARK + (255,))
    return c.resize((w, h), Image.LANCZOS)


def daughter_sprite(s=1.0, blink=0.0, smile=1.0, reach=0.0):
    """the daughter, green sari, holding the pumpkin out with both arms."""
    k = 2
    w, h = int(320 * s), int(510 * s)
    c = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    K = s * k
    def P(x, y):
        return (x * K, y * K)

    def B(x0, y0, x1, y1):
        return (x0 * K, y0 * K, x1 * K, y1 * K)

    d.ellipse(B(112, 484, 160, 510), fill=SKIN_P + (255,))
    d.ellipse(B(152, 484, 200, 510), fill=SKIN_P + (255,))
    d.polygon([P(96, 200), P(206, 200), P(244, 492), P(60, 492)], fill=DAU_SARI + (255,))
    d.ellipse(B(60, 458, 244, 512), fill=DAU_SARI + (255,))
    d.polygon([P(198, 200), P(218, 202), P(254, 492), P(230, 492)], fill=DAU_BORDER + (255,))
    d.rectangle(B(60, 462, 244, 492), fill=DAU_BORDER + (255,))
    # arms reaching out to her right (the pumpkin side)
    ry = -16 * reach
    d.line([P(196, 224), P(258, 300 + ry)], fill=DAU_SARI + (255,), width=int(24 * K))
    d.ellipse(B(244, 290 + ry, 280, 326 + ry), fill=SKIN_P + (255,))
    d.line([P(120, 224), P(190, 320 + ry)], fill=DAU_SARI + (255,), width=int(24 * K))
    d.ellipse(B(178, 310 + ry, 212, 344 + ry), fill=SKIN_P + (255,))
    # neck + head
    d.rectangle(B(140, 170, 168, 204), fill=SKIN_P + (255,))
    d.ellipse(B(96, 62, 212, 178), fill=HAIR + (255,))
    d.ellipse(B(106, 80, 202, 174), fill=SKIN_P + (255,))
    d.ellipse(B(98, 58, 210, 112), fill=HAIR + (255,))
    d.ellipse(B(188, 60, 234, 108), fill=HAIR + (255,))
    for jx, jy in ((202, 72), (218, 88), (196, 94)):                  # jasmine
        d.ellipse(B(jx - 9, jy - 9, jx + 9, jy + 9), fill=(250, 246, 232, 255))
    for sx in (-18, 18):
        ex, ey = 154 + sx, 128
        if blink > 0.5:
            d.line([P(ex - 11, ey), P(ex + 11, ey)], fill=DARK + (255,), width=int(5 * K))
        else:
            d.ellipse(B(ex - 8, ey - 9, ex + 8, ey + 9), fill=DARK + (255,))
    d.ellipse(B(148, 100, 160, 112), fill=(178, 32, 32, 255))
    if smile > 0.5:
        d.arc(B(128, 136, 180, 170), 18, 162, fill=DARK + (255,), width=int(5 * K))
    return c.resize((w, h), Image.LANCZOS)


def beast_sprite(s=1.0, kind="wolf", mouth=0.0, tail=0.0, blink=0.0, flip=False):
    """a side-on wolf or tiger, head on the left, legs to the ground."""
    k = 2
    w, h = int(620 * s), int(480 * s)
    c = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    K = s * k

    def P(x, y):
        return (x * K, y * K)

    def B(x0, y0, x1, y1):
        return (x0 * K, y0 * K, x1 * K, y1 * K)

    if kind == "tiger":
        body, dark, light = TIG_C, TIG_D, TIG_L
    else:
        body, dark, light = WOLF_C, WOLF_D, WOLF_L

    # tail behind the body
    tx = 520 + 26 * math.sin(tail)
    d.line([P(500, 250), P(tx, 132)], fill=body + (255,), width=int(46 * K))
    d.ellipse(B(tx - 26, 104, tx + 26, 158), fill=light + (255,) if kind == "wolf" else body + (255,))
    # legs
    for x0, x1 in ((150, 214), (238, 302), (368, 432), (452, 516)):
        d.rounded_rectangle(B(x0, 300, x1, 472), radius=int(26 * K), fill=body + (255,))
        d.ellipse(B(x0 - 4, 448, x1 + 4, 478), fill=dark + (255,))
    # body + belly
    d.ellipse(B(110, 178, 540, 402), fill=body + (255,))
    d.ellipse(B(180, 286, 500, 404), fill=light + (255,))
    if kind == "tiger":
        for x in (206, 268, 330, 392, 452):
            d.line([P(x, 196), P(x - 16, 292)], fill=dark + (255,), width=int(18 * K))
        for i in range(3):
            d.line([P(500 - i * 6, 214 + i * 26), P(528 - i * 6, 214 + i * 26)],
                   fill=dark + (255,), width=int(14 * K))
    # head
    d.ellipse(B(58, 118, 242, 302), fill=body + (255,))
    d.ellipse(B(26, 220, 140, 318), fill=body + (255,))               # snout
    d.ellipse(B(40, 254, 130, 314), fill=light + (255,))              # muzzle
    d.ellipse(B(24, 238, 66, 272), fill=DARK + (255,))                # nose
    for (ax, ay, bx, by, cxx, cyy) in ((84, 150, 128, 60, 160, 146),
                                       (168, 138, 224, 66, 236, 158)):
        d.polygon([P(ax, ay), P(bx, by), P(cxx, cyy)], fill=body + (255,))
        d.polygon([P((ax + cxx) / 2 - 10, ay - 4), P(bx, by + 26),
                   P((cxx + bx) / 2 + 6, cyy - 6)], fill=dark + (255,))
    if kind == "tiger":
        for yy in (150, 176, 202):
            d.line([P(196, yy), P(232, yy + 10)], fill=dark + (255,), width=int(12 * K))
    # eye + brow
    if blink > 0.5:
        d.line([P(112, 214), P(166, 214)], fill=DARK + (255,), width=int(8 * K))
    else:
        d.ellipse(B(112, 198, 166, 234), fill=(250, 248, 240, 255))
        d.ellipse(B(126, 204, 152, 230), fill=DARK + (255,))
    d.line([P(104, 186), P(172, 200)], fill=dark + (255,), width=int(11 * K))
    # mouth
    if mouth > 0.05:
        d.polygon([P(44, 296), P(132, 296), P(96, 296 + 62 * mouth)], fill=(112, 30, 34, 255))
        for tx0 in (56, 80, 104):
            d.polygon([P(tx0, 296), P(tx0 + 16, 296), P(tx0 + 8, 316)], fill=(252, 250, 244, 255))
    else:
        d.arc(B(56, 262, 120, 312), 20, 160, fill=dark + (255,), width=int(7 * K))
    out = c.resize((w, h), Image.LANCZOS)
    return out.transpose(Image.FLIP_LEFT_RIGHT) if flip else out


def pumpkin_sprite(r=210, rot=0.0, peek=1.0, bob=0.0):
    """the giant pumpkin paatti hides in: rolling ribs + her head peeking out."""
    k = 2
    w, h = int(2.7 * r), int(2.6 * r)
    c = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    K = k
    cx, cy = 1.35 * r * K, 1.40 * r * K

    def E(x0, y0, x1, y1, **kw):
        d.ellipse((cx + x0 * r * K, cy + y0 * r * K, cx + x1 * r * K, cy + y1 * r * K), **kw)

    E(-1.14, -0.92, 1.14, 0.94, fill=PUMP_C + (255,))
    # ribs + sheen, drawn on their own layer and masked to the pumpkin body
    rib = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rib)
    for i in range(6):
        ph = i * math.pi / 3 + rot
        sx = math.sin(ph)
        cw = abs(math.cos(ph))
        if cw < 0.20:
            continue
        x = 0.80 * sx
        ww = 0.30 * cw
        rd.ellipse((cx + (x - ww) * r * K, cy - 0.88 * r * K,
                    cx + (x + ww) * r * K, cy + 0.90 * r * K),
                   outline=PUMP_D + (255,), width=int(max(6, 11 * cw) * K))
    rd.ellipse((cx - 0.86 * r * K, cy - 0.80 * r * K,
                cx - 0.20 * r * K, cy - 0.24 * r * K), fill=PUMP_L + (70,))
    mask = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(mask).ellipse((cx - 1.14 * r * K, cy - 0.92 * r * K,
                                  cx + 1.14 * r * K, cy + 0.94 * r * K), fill=255)
    c.alpha_composite(Image.composite(rib, Image.new("RGBA", rib.size, (0, 0, 0, 0)), mask))
    # the cut hole on top and paatti peeking out
    E(-0.42, -1.02, 0.42, -0.70, fill=PUMP_IN + (255,))
    if peek > 0.05:
        hy = -1.02 - 0.34 * peek - bob
        d.ellipse((cx - 0.30 * r * K, cy + (hy - 0.22) * r * K,
                   cx + 0.30 * r * K, cy + (hy + 0.40) * r * K), fill=SKIN_P + (255,))
        d.ellipse((cx - 0.32 * r * K, cy + (hy - 0.30) * r * K,
                   cx + 0.32 * r * K, cy + (hy - 0.02) * r * K), fill=PATT_HAIR + (255,))
        for sx in (-0.15, 0.15):
            d.ellipse((cx + (sx - 0.055) * r * K, cy + (hy + 0.06) * r * K,
                       cx + (sx + 0.055) * r * K, cy + (hy + 0.19) * r * K), fill=DARK + (255,))
        d.arc((cx - 0.14 * r * K, cy + (hy + 0.16) * r * K,
               cx + 0.14 * r * K, cy + (hy + 0.32) * r * K),
              18, 162, fill=DARK + (255,), width=int(5 * K))
    # front lip of the hole over her chin
    d.arc((cx - 0.42 * r * K, cy - 1.02 * r * K, cx + 0.42 * r * K, cy - 0.70 * r * K),
          0, 180, fill=PUMP_C + (255,), width=int(13 * K))
    # the cut stem, lying on the rim
    d.line([(cx + 0.30 * r * K, cy - 0.94 * r * K), (cx + 0.52 * r * K, cy - 1.08 * r * K)],
           fill=STEM_C + (255,), width=int(16 * K))
    return c.resize((w, h), Image.LANCZOS)


def put(img, sp, cx, bottom):
    img.alpha_composite(sp, (int(cx - sp.width / 2), int(bottom - sp.height)))


def dust(img, cx, cy, t, k=1.0, back=1.0):
    """little puffs kicked up behind the rolling pumpkin"""
    d = ImageDraw.Draw(img, "RGBA")
    for j in range(5):
        p = ((t * 1.5) + j / 5.0) % 1.0
        x = cx - back * (250 + p * 190)
        y = cy + 70 - p * 34 - 12 * math.sin(p * 6 + j)
        r = 9 + p * 26
        a = int(120 * k * (1 - p) ** 1.4)
        if a > 4:
            d.ellipse((x - r, y - r * 0.7, x + r, y + r * 0.7), fill=(214, 178, 126, a))


def voice_marks(img, cx, cy, t, k=1.0, face=1):
    """three small arcs from paatti's mouth while she talks"""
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


def angry_marks(img, cx, cy, t, k=1.0):
    """the two little anger ticks over an arguing beast"""
    if k <= 0.05:
        return
    d = ImageDraw.Draw(img, "RGBA")
    j = 3 * math.sin(t * 14 + cx)
    for sx in (-1, 1):
        d.line((cx + sx * 20, cy - 34 + j, cx + sx * 6, cy - 6 + j),
               fill=(214, 44, 36, int(230 * k)), width=9)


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
    "b1": ["வழிமறித்தது", "ஓநாயும் புலியும்!"],
    "b2": ["பாட்டி சொன்னாள்:", "கொழுகொழுவென வருவேன்!"],
    "b3": ["மகள் கொடுத்தாள்", "பெரிய பூசணிக்காய்!"],
    "b4": ["அறிவு தான்", "ஆபத்தில் காக்கும்!"],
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


def blink(t, phase, period):
    """one character's blink: never lands on frame 0, each character out of step"""
    return 1.0 if ((t + phase) % period) < 0.10 else 0.0


def frame(i):
    t = i / FPS
    img = BG["wide"].copy()
    draw_clouds(img, t)
    birds(img, t)
    add_glow(img, GLOW_L, 300, 830, 0.26 + 0.05 * math.sin(t * 1.4))

    if t < BEAT_T[1][0]:                                   # ---------- 1 hook
        put(img, beast_sprite(0.72, "tiger", mouth=0.5 + 0.5 * math.sin(t * 5.0),
                              tail=t * 4.2, blink=blink(t, 0.9, 1.5), flip=True), 304, 1628)
        put(img, beast_sprite(0.72, "wolf", mouth=0.5 + 0.5 * math.sin(t * 4.4 + 1.0),
                              tail=t * 3.6, blink=blink(t, 0.4, 1.7)), 792, 1612)
        put(img, paatti_sprite(0.95, blink=blink(t, 1.1, 1.9), smile=0.0),
            540, 1592 + 5 * math.sin(t * 3.0))
        img = camera(boil(img, i), t)
        centered(img, L["hook"], TEXT_AT)                  # frame 0 is the thumbnail: no fade

    elif t < BEAT_T[2][0]:                                 # ---------- 2 setup
        tl = t - BEAT_T[1][0]
        put(img, beast_sprite(0.56, "tiger", tail=t * 2.6, blink=blink(t, 0.7, 1.6), flip=True),
            232, 1532)
        put(img, beast_sprite(0.56, "wolf", tail=t * 2.2, blink=blink(t, 0.3, 1.8)), 852, 1540)
        s = 1.05
        foot = 1650 + 6 * math.sin(t * 2.6)
        put(img, paatti_sprite(s, blink=blink(t, 1.2, 2.0), smile=1.0,
                               arm=1.0 + 0.6 * math.sin(t * 4.0)), 520, foot)
        voice_marks(img, 520 + 96, foot - 470 * s + 150 * s, t, k=1.0, face=1)
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b2"], TEXT_AT + 20, tl)

    elif t < BEAT_T[3][0]:                                 # ---------- 3 turn
        tl = t - BEAT_T[2][0]
        pk = 0.45 + 0.55 * min(1.0, tl / 1.1)
        dsp = daughter_sprite(1.0, blink=blink(t, 0.8, 1.7), smile=1.0,
                              reach=1.0 + 0.5 * math.sin(t * 3.2)).transpose(Image.FLIP_LEFT_RIGHT)
        put(img, dsp, 800, 1622)
        sp = pumpkin_sprite(214, rot=0.0, peek=pk, bob=0.05 * math.sin(t * 3.4))
        img.alpha_composite(sp, (int(382 - sp.width / 2),
                                 int(1424 - sp.height / 2 + 6 * math.sin(t * 2.4))))
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b3"], TEXT_AT + 20, tl)

    elif t < BEAT_T[4][0]:                                 # ---------- 4 moral
        tl = t - BEAT_T[3][0]
        hop = abs(math.sin(t * 6.5)) * 16
        put(img, beast_sprite(0.52, "tiger", mouth=0.7, tail=t * 6.0, flip=True), 232, 1306 - hop)
        put(img, beast_sprite(0.52, "wolf", mouth=0.7, tail=t * 5.0), 858, 1310 - hop)
        angry_marks(img, 232 + 83, 1024 - hop, t)
        angry_marks(img, 858 - 83, 1028 - hop, t)
        px = 512 + 60 * ease_out(tl / 3.4)
        py = 1528 - 12 * abs(math.sin(tl * 5.0))
        dust(img, px, py + 120, t, k=0.95)
        sp = pumpkin_sprite(215, rot=t * 5.0, peek=1.0, bob=0.04 * math.sin(t * 5.0))
        img.alpha_composite(sp, (int(px - sp.width / 2), int(py - sp.height / 2)))
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b4"], TEXT_AT + 40, tl)

    else:                                                  # ---------- 5 end card
        tl = t - BEAT_T[4][0]
        hop = abs(math.sin(t * 6.5)) * 12
        put(img, beast_sprite(0.52, "tiger", mouth=0.7, tail=t * 6.0, flip=True), 232, 1306 - hop)
        put(img, beast_sprite(0.52, "wolf", mouth=0.7, tail=t * 5.0), 858, 1310 - hop)
        angry_marks(img, 232 + 83, 1024 - hop, t)
        angry_marks(img, 858 - 83, 1028 - hop, t)
        px = 572 + 14 * (t - BEAT_T[4][0])
        py = 1528 - 10 * abs(math.sin(tl * 5.0))
        dust(img, px, py + 120, t, k=0.8)
        sp = pumpkin_sprite(215, rot=t * 5.0, peek=1.0, bob=0.04 * math.sin(t * 5.0))
        img.alpha_composite(sp, (int(px - sp.width / 2), int(py - sp.height / 2)))
        img.alpha_composite(VEIL_END)                      # the path stays, veiled, behind the card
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
    "ஓநாயும் புலியும் பாட்டியை வழியில் மறித்தன!",
    "பாட்டி சொன்னாள், என் மகள் வீட்டில் சாப்பிட்டு, கொழுகொழுவென திரும்பி வரேன்!",
    "மகள் கொடுத்த பெரிய பூசணிக்காயில் பாட்டி உட்கார்ந்து உருண்டார்!",
    "புலியும் ஓநாயும் சண்டை. அறிவு தான் ஆபத்தில் காக்கும்!",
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

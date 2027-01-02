#!/usr/bin/env python3
"""
render_story.py - a 20-second Tamil paatti-kadhai Short drawn entirely in code.

STORY (2027-01-02, 17:00 slot): "உப்பும் பஞ்சும்" - the salt seller and his
donkey.  The donkey slips into the stream, the salt dissolves and the load gets
light; it starts falling in on purpose every day; the seller loads cotton
instead and the wet cotton turns twice as heavy.  Moral: ஒரே தந்திரம்
எப்பவும் வேலைக்காது.

TIME OF DAY: dusk at a river ford - the seller is walking home from the market
with the setting sun behind the far bank.

    1080x1920, 30 fps, 600 frames = 20.0 s

    python3 render_story.py still 0.0 4.5 10.0
    python3 render_story.py frames
    python3 render_story.py voice
    python3 render_story.py audio
    python3 render_story.py encode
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
MAROON = (150, 36, 44)
MAROON_D = (104, 24, 34)
SKIN = (178, 108, 70)
HAIR = (24, 18, 22)
RED_PILL = (222, 30, 26)
WHITE = (255, 255, 255)
WARM = (255, 196, 96)
WINDOW = (255, 206, 110)
DARK = (8, 12, 28)          # text stroke, eyes - stays dark in every light
INK = (34, 24, 30)

# text treatment follows the light
TEXT_INK = P.get("text", "light") == "ink"
TEXT_FILL = INK if TEXT_INK else CREAM
TEXT_STROKE = CREAM if TEXT_INK else DARK
ACCENT = (122, 40, 40) if TEXT_INK else (255, 226, 140)
SOFT = (70, 64, 80) if TEXT_INK else (210, 214, 240)
TEXT_AT = 250               # the top of the text block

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


STARS1 = [p for p in star_field(11, 70, 1080) if not (p[0] < 480 and 230 < p[1] < 520)]

# --------------------------------------------------------------- drawing bits
SS = 2  # supersample factor for static art


HORIZON = 1150   # the sky gradient runs down to the far bank line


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


def S1(*v):
    """plain 1x tuple for the per-frame character layers"""
    return tuple(int(x) for x in v)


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
    """two small filled birds crossing the sky"""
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
        y = 640 + (k * 61) % 560 + math.sin(t * 0.9 + k * 2.1) * 26
        a = 60 + 90 * (0.5 + 0.5 * math.sin(t * 2.2 + k * 1.7))
        r = 3 + (k % 3)
        d.ellipse((x - r * 2.4, y - r * 2.4, x + r * 2.4, y + r * 2.4),
                  fill=(255, 236, 150, int(a * 0.25)))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 246, 190, int(a)))


def reeds_sway(img, t):
    """the tall reeds at the near left and right edges bend in the evening air"""
    d = ImageDraw.Draw(img, "RGBA")
    col = shade(HILL2, 0.72)
    col2 = shade(HILL2, 0.92)
    for side, x0 in ((0, 34), (1, W - 30)):
        for k in range(4):
            x = x0 + (k * 30 if side == 0 else -k * 30)
            h = 230 + (k % 3) * 46
            bend = math.sin(t * 1.35 + k * 0.8 + side) * 20
            pts = []
            for j in range(7):
                p = j / 6.0
                pts.append((x + bend * p * p, 1900 - h * p))
            for a, b in zip(pts, pts[1:]):
                d.line((a[0], a[1], b[0], b[1]), fill=col + (255,), width=7)
            tx, ty = pts[-1]
            d.ellipse((tx - 8, ty - 30, tx + 8, ty + 6), fill=col2 + (255,))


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


def mixc(a, b, k):
    return tuple(int(a[i] * (1 - k) + b[i] * k) for i in range(3))


def grass_tuft(d, x, y, s, col):
    for dx, dy in ((-10, 0), (0, -6), (11, 0)):
        d.line(S(x + dx, y, x + dx * 1.5 + dx, y - (26 + dy) * s), fill=col,
               width=int(5 * SS))


# =====================================================================
# THE SCENE - a river ford at dusk.  Story "உப்பும் பஞ்சும்".
#   far bank  y 1150  : hills, a village of three huts, coconut palms
#   the stream y 1150 -> 1700 : the donkey stands belly-deep at the ford
#   near bank y 1700 -> 1920 : sand, grass, pebbles, the seller's feet
# =====================================================================
FAR_BANK = 1150          # the far edge of the stream
BANK_NEAR = 1700         # the near edge of the stream
WL = 1470                # the waterline drawn across the donkey's belly
DFOOT = 1540             # where the donkey's hooves stand
DCX = 388                # the donkey's centre x
MCX, MFOOT = 812, 1812   # the seller, on the near bank

WATER_FAR = mixc(SKY_BOT, HILL2, 0.42)          # the stream catching the sunset
WATER_NEAR = mixc(HILL1, (26, 20, 52), 0.42)
WATER_MID = mixc(WATER_FAR, WATER_NEAR, 0.55)
WATER_HI = mixc(SKY_BOT, (255, 236, 190), 0.55)

DONKEY = (140, 116, 118)
DONKEY_D = (96, 78, 88)
DONKEY_L = (176, 150, 148)
MUZZLE = (222, 196, 178)
HOOF = (52, 38, 50)
MANE = (72, 54, 62)
SACK_CLOTH = (196, 168, 128)
SACK_DARK = (150, 122, 90)
SALT = (250, 248, 238)
COTTON = (252, 240, 216)
COTTON_WET = (104, 92, 120)
TURBAN = (232, 168, 90)
SHIRT = (250, 244, 230)
DHOTI = (252, 248, 236)
STICK = (150, 108, 66)

_RS = random.Random(20270102)
PEB = [(_RS.randint(16, W - 16), _RS.randint(BANK_NEAR + 40, H - 18),
        _RS.randint(5, 13), _RS.choice([0, 1])) for _ in range(70)]
TUFT = [(_RS.randint(10, W - 10), _RS.randint(BANK_NEAR + 26, H - 10),
         _RS.uniform(0.7, 1.5)) for _ in range(46)]
SHIM = [(_RS.randint(20, W - 20), _RS.randint(FAR_BANK + 26, BANK_NEAR - 30),
         _RS.randint(26, 84), _RS.random()) for _ in range(90)]


def palm(d, x, base, h, lean, col, col2):
    """a coconut palm silhouette on the far bank: a leaning trunk, a crown of
    drooping fronds (each a bent curve, not a straight spoke)"""
    pts = []
    for j in range(13):
        p = j / 12.0
        pts.append((x + lean * p * p, base - h * p))
    for j in range(len(pts) - 1):
        wdt = int((12 - j * 0.7) * SS)
        d.line(S(pts[j][0], pts[j][1], pts[j + 1][0], pts[j + 1][1]),
               fill=col, width=max(4, wdt))
    # rings on the trunk
    for j in range(2, 11, 2):
        px, py = pts[j]
        d.line(S(px - 7, py, px + 7, py - 2), fill=shade(col, 1.35), width=int(3 * SS))
    tx, ty = pts[-1]
    for k in range(8):
        a0 = -2.86 + k * 0.60
        cxp = tx + math.cos(a0) * 58
        cyp = ty + math.sin(a0) * 58 - 30
        ex = tx + math.cos(a0) * 122
        ey = ty + math.sin(a0) * 122 + 82          # the tip droops
        spine = []
        for j in range(9):
            p = j / 8.0
            spine.append(((1 - p) ** 2 * tx + 2 * (1 - p) * p * cxp + p * p * ex,
                          (1 - p) ** 2 * ty + 2 * (1 - p) * p * cyp + p * p * ey))
        left, right = [], []
        for j, (qx, qy) in enumerate(spine):
            p = j / 8.0
            px, py = spine[min(j + 1, 8)]
            dx, dy = px - qx, py - qy
            n = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / n, dx / n
            hw = 4 + 15 * math.sin(math.pi * min(1.0, 0.18 + p * 0.82)) ** 0.8
            left.append((qx + nx * hw, qy + ny * hw))
            right.append((qx - nx * hw, qy - ny * hw))
        poly = left + right[::-1]
        d.polygon(S(*[c for q in poly for c in q]), fill=col2)
    # the nut cluster
    for dx, dy in ((-15, 8), (6, 12), (16, -4)):
        d.ellipse(S(tx + dx - 12, ty + dy - 12, tx + dx + 12, ty + dy + 12), fill=col)


def hut(d, x, base, w, h, wall, roof, door, lit=False):
    d.rectangle(S(x, base - h, x + w, base), fill=wall)
    d.polygon(S(x - w * 0.14, base - h, x + w / 2, base - h - h * 0.72,
                x + w * 1.14, base - h), fill=roof)
    d.polygon(S(x - w * 0.14, base - h, x + w / 2, base - h - h * 0.72,
                x + w * 0.5, base - h), fill=shade(roof, 1.14))
    d.rectangle(S(x + w * 0.34, base - h * 0.60, x + w * 0.62, base),
                fill=door)
    if lit:
        d.rectangle(S(x + w * 0.14, base - h * 0.72, x + w * 0.28, base - h * 0.44),
                    fill=WIN_LIT)


def far_bank_art(d):
    """hills, a village of huts and coconut palms behind the stream"""
    # hills
    pts = [(0, FAR_BANK)]
    for k in range(0, 13):
        x = k * W / 12
        pts.append((x, FAR_BANK - 96 - 62 * math.sin(k * 0.62 + 0.7)
                    - 26 * math.sin(k * 1.7)))
    pts.append((W, FAR_BANK))
    d.polygon(S(*[c for p in pts for c in p]), fill=HILL2)
    pts = [(0, FAR_BANK)]
    for k in range(0, 13):
        x = k * W / 12
        pts.append((x, FAR_BANK - 44 - 34 * math.sin(k * 0.9 + 2.1)))
    pts.append((W, FAR_BANK))
    d.polygon(S(*[c for p in pts for c in p]), fill=HILL1)

    # a low far treeline
    for k in range(18):
        x = 20 + k * 62
        r = 26 + (k % 3) * 12
        d.ellipse(S(x - r, FAR_BANK - 30 - r, x + r, FAR_BANK - 20), fill=shade(HILL1, 0.86))

    # the village
    hut(d, 96, FAR_BANK + 2, 150, 104, HUT_WALL, HUT_ROOF, HUT_DOOR, lit=True)
    hut(d, 300, FAR_BANK + 2, 124, 88, HUT_WALL, HUT_ROOF, HUT_DOOR)
    hut(d, 470, FAR_BANK + 2, 168, 112, HUT_WALL, HUT_ROOF, HUT_DOOR, lit=True)
    hut(d, 700, FAR_BANK + 2, 132, 92, HUT_WALL, HUT_ROOF, HUT_DOOR)
    hut(d, 900, FAR_BANK + 2, 146, 100, HUT_WALL, HUT_ROOF, HUT_DOOR, lit=True)

    # coconut palms
    for x, h, ln in ((60, 250, -40), (250, 300, 34), (430, 232, -26),
                     (640, 286, 30), (830, 244, -32), (1010, 292, 26)):
        palm(d, x, FAR_BANK + 4, h, ln, shade(HILL2, 0.62), shade(HILL1, 0.80))

    # the far bank lip: a pale sand line
    d.rectangle(S(0, FAR_BANK - 8, W, FAR_BANK + 12), fill=mixc(GROUND_EDGE, SKY_BOT, 0.45))


def water_art(d):
    """the stream, far edge to near edge: a vertical gradient + streaks"""
    bands = 44
    for k in range(bands):
        y0 = FAR_BANK + 12 + k * (BANK_NEAR - FAR_BANK - 12) / bands
        y1 = FAR_BANK + 12 + (k + 1) * (BANK_NEAR - FAR_BANK - 12) / bands
        p = k / (bands - 1.0)
        col = mixc(mixc(WATER_FAR, WATER_MID, min(1.0, p * 2)),
                   WATER_NEAR, max(0.0, p * 2 - 1))
        d.rectangle(S(0, y0, W, y1 + 1), fill=col)
    # a soft darkening toward the near edge
    for k in range(26):
        y0 = BANK_NEAR - 130 + k * 5
        a = int(12 + k * 3.4)
        d.rectangle(S(0, y0, W, y0 + 6), fill=(18, 14, 44, a))
    # the sun's reflection path on the water, under the sun
    sx = CELESTIAL_POS[0]
    for k in range(34):
        p = k / 33.0
        y = FAR_BANK + 24 + p * (BANK_NEAR - FAR_BANK - 60)
        w = 26 + p * 120 + 16 * math.sin(k * 1.9)
        a = int(150 * (1 - p) ** 1.1)
        d.rounded_rectangle(S(sx - w, y, sx + w, y + 6 + p * 8), radius=int(6 * SS),
                            fill=WATER_HI + (a,))
    # the bank lip: reeds and stones where the water meets the near bank
    for k in range(40):
        x = 14 + k * 27 + (k % 3) * 7
        grass_tuft(d, x, BANK_NEAR + 8 + (k % 4) * 6, 0.7 + (k % 3) * 0.22,
                   shade(HILL2, 0.78))


def palm_leaf(d, cx, cy, w, h, rot):
    """a fallen palm leaf lying on the near bank (drawn as rotated polygons)"""
    ca, sa = math.cos(rot), math.sin(rot)
    col = shade(HILL2, 0.66)
    vein = shade(HILL2, 0.46)
    pts = []
    for k in range(24):
        a = k / 24.0 * 2 * math.pi
        px, py = math.cos(a) * w * 0.5, math.sin(a) * h * 0.5
        pts.append((cx + px * ca - py * sa, cy + px * sa + py * ca))
    d.polygon(S(*[c for p in pts for c in p]), fill=col)
    for k in range(9):
        t0 = -0.9 + k * 0.225
        x0, y0 = t0 * w * 0.5, 0
        x1, y1 = x0, h * 0.42
        d.line(S(cx + x0 * ca - y0 * sa, cy + x0 * sa + y0 * ca,
                 cx + x1 * ca - y1 * sa, cy + x1 * sa + y1 * ca),
               fill=vein, width=int(4 * SS))
    d.line(S(cx - w * 0.5 * ca, cy - w * 0.5 * sa,
             cx + w * 0.5 * ca, cy + w * 0.5 * sa), fill=vein, width=int(6 * SS))


def near_bank_art(d):
    """the near bank: sand, grass, pebbles, a footpath"""
    d.rectangle(S(0, BANK_NEAR, W, H), fill=GROUND)
    # a lighter sand band at the water's edge
    for k in range(24):
        y = BANK_NEAR + k * 4
        a = int(64 * (1 - k / 24.0))
        d.rectangle(S(0, y, W, y + 5), fill=GROUND_EDGE + (a,))
    # the footpath the seller walks on (a soft pale sweep, lower right)
    d.polygon(S(430, H, 1080, H, 1080, 1790, 700, 1800), fill=shade(GROUND_EDGE, 1.06))
    # pebbles
    for x, y, r, kind in PEB:
        col = shade(GROUND_EDGE, 1.24 if kind else 0.72)
        d.ellipse(S(x - r, y - r * 0.62, x + r, y + r * 0.62), fill=col)
        d.ellipse(S(x - r * 0.7, y - r * 0.55, x + r * 0.3, y - r * 0.05),
                  fill=shade(col, 1.18))
    # grass tufts
    for x, y, s in TUFT:
        grass_tuft(d, x, y, s, shade(HILL2, 0.88))
    # a couple of fallen palm leaves for depth
    for cx, cy, rot in ((190, 1868, 0.35), (930, 1856, -0.28)):
        palm_leaf(d, cx, cy, 290, 78, rot)


def bank_art():
    """the whole static picture, 2x supersampled"""
    im, d = new_art()
    celestial(d)
    clouds(d, y0=64, seed=5, n=4)
    far_bank_art(d)
    water_art(d)
    near_bank_art(d)
    return done(im)


# ----------------------------------------------------------- the water front
def water_veil(img, t, wob=1.0):
    """the water surface drawn IN FRONT of the donkey's legs: a wavy translucent
    strip from the waterline down to the near bank."""
    top = WL
    h = BANK_NEAR - top + 6
    lay = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    col = mixc(WATER_MID, WATER_NEAR, 0.45)
    for x in range(W):
        y = int(4 * wob * math.sin(x * 0.019 + t * 2.1) + 3 * wob * math.sin(x * 0.047 - t * 1.5))
        d.line((x, y, x, h), fill=col + (138,))
    # the bright lip of the water surface
    for x in range(0, W, 3):
        y = int(4 * wob * math.sin(x * 0.019 + t * 2.1) + 3 * wob * math.sin(x * 0.047 - t * 1.5))
        a = int(70 + 40 * math.sin(x * 0.05 + t * 2.6))
        d.line((x, y - 2, x + 2, y - 2), fill=WATER_HI + (max(0, a),))
    img.alpha_composite(lay, (0, top))


def shimmer(img, t):
    """the little dashes of light sliding across the stream"""
    d = ImageDraw.Draw(img, "RGBA")
    for i, (x, y, w, ph) in enumerate(SHIM):
        if y < WL:
            continue
        drift = (t * (8 + (i % 5) * 3) + ph * 200) % 60 - 30
        a = int(30 + 54 * (0.5 + 0.5 * math.sin(t * (1.5 + (i % 4) * 0.5) + i)))
        d.rounded_rectangle((x - w / 2 + drift, y, x + w / 2 + drift, y + 5),
                            radius=3, fill=WATER_HI + (a,))


def ripples(img, t, cx, cy, k=1.0):
    """rings around the donkey's legs in the water"""
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(2):
        p = ((t * 0.40) + i / 2.0) % 1.0
        r = 96 + p * 176
        a = int(70 * (1 - p) * k)
        if a > 0:
            d.ellipse((cx - r, cy - r * 0.20, cx + r, cy + r * 0.20),
                      outline=WATER_HI + (a,), width=4)


def splash(img, t, t0, cx, cy, k=1.0):
    """the splash when the donkey goes down: a spreading ring + droplets"""
    if t < t0 or t > t0 + 1.5:
        return
    age = t - t0
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(2):
        a2 = age - i * 0.14
        if a2 < 0 or a2 > 1.0:
            continue
        p = a2 / 1.0
        r = 80 + p * 250
        a = int(170 * (1 - p) * k)
        if a > 0:
            d.ellipse((cx - r, cy - r * 0.30, cx + r, cy + r * 0.30),
                      outline=(255, 248, 226, a), width=max(3, int(12 * (1 - p))))
    for i in range(22):
        ang = -math.pi * (0.12 + 0.76 * (i / 21.0))
        sp = 230 + (i % 4) * 58
        vx = math.cos(ang) * sp
        vy = math.sin(ang) * sp * 1.25
        x = cx + vx * age
        y = cy + vy * age + 520 * age * age
        r = max(1.0, 11 - age * 7)
        a = int(230 * max(0.0, 1 - age / 1.05) * k)
        if a > 0 and y < cy + 40:
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 234, a))


# ------------------------------------------------------------ the characters
def sack(lay, cx, base, w, h, kind, wet=0.0, tie=True, k=1.0):
    """one sack riding on the donkey's back.  A jute pillow with a gathered
    neck and a knot; salt sacks are pale and empty out, cotton sacks are
    fluffy and swell dark when they get wet."""
    d = ImageDraw.Draw(lay, "RGBA")
    w = w * k
    h = h * k
    if w < 6 or h < 8:
        return
    if kind == "cotton":
        body = mixc(COTTON, COTTON_WET, wet)
    else:
        body = mixc(SACK_CLOTH, SALT, 0.34)
    dark = shade(body, 0.80)
    hh = h * 0.84
    top = base - hh

    # the fluffy crown of a dry cotton sack (a wet one collapses flat)
    if kind == "cotton" and wet < 0.45:
        for dx, rr in ((-0.24, 0.26), (0.22, 0.26)):
            d.ellipse(S1(cx + dx * w - rr * w, top - rr * h * 0.9,
                         cx + dx * w + rr * w, top + rr * h * 0.6), fill=body)

    # the body of the sack
    d.rounded_rectangle(S1(cx - w / 2, top, cx + w / 2, base),
                        radius=int(w * 0.40), fill=body)
    # the shaded underside
    d.rounded_rectangle(S1(cx - w * 0.40, base - hh * 0.30, cx + w * 0.40, base),
                        radius=int(w * 0.28), fill=dark)
    # a narrow highlight band along the upper-left shoulder
    d.rounded_rectangle(S1(cx - w * 0.42, top + hh * 0.10, cx - w * 0.24, top + hh * 0.58),
                        radius=int(w * 0.10), fill=shade(body, 1.12))

    # the gathered neck + knot on top
    if kind == "salt":
        d.polygon(S1(cx - w * 0.24, top + 6, cx + w * 0.24, top + 6,
                     cx + w * 0.15, base - h, cx - w * 0.15, base - h), fill=body)
        d.ellipse(S1(cx - w * 0.20, base - h - 9, cx + w * 0.20, base - h + 11),
                  fill=shade(body, 0.88))
        # the white salt heaped in the open mouth
        d.ellipse(S1(cx - w * 0.19, base - h - 12, cx + w * 0.19, base - h + 12),
                  fill=SALT)
        d.ellipse(S1(cx - w * 0.11, base - h - 20, cx + w * 0.07, base - h - 2),
                  fill=WHITE)
    else:
        d.ellipse(S1(cx - w * 0.17, top - 12, cx + w * 0.17, top + 14),
                  fill=shade(body, 0.90))

    # two fold lines so it reads as cloth, not a box
    for fx in (-0.20, 0.16):
        d.arc(S1(cx + fx * w - w * 0.14, top + hh * 0.30,
                 cx + fx * w + w * 0.14, base - 6), 250, 60,
              fill=shade(body, 0.86), width=max(2, int(4 * k)))

    if kind == "cotton" and wet > 0.35:
        # a wet sack sags and drips
        for i in range(3):
            px = cx + (i - 1) * w * 0.28
            d.line(S1(px, base - 4, px, base + 16 + wet * 14),
                   fill=mixc(COTTON_WET, (220, 226, 240), 0.5), width=4)
        for i in range(2):
            px = cx + (i - 0.5) * w * 0.5
            d.ellipse(S1(px - 6, base + 18 + wet * 16, px + 6, base + 32 + wet * 16),
                      fill=mixc(COTTON_WET, (220, 226, 240), 0.6))


def donkey(lay, cx, foot, s, t, sink=0.0, head=0.0, ear=1.0, blink=0.0, tail=0.0):
    """the donkey, side-on, facing right, standing in the stream.
    sink : how far the body has dropped toward the water (0..240)
    head : 0 = up and proud, 1 = hanging low
    ear  : 0 = ears back, 1 = pricked up
    """
    d = ImageDraw.Draw(lay, "RGBA")
    u = s
    BY0 = 1288 + sink * u        # the line of the back
    BY1 = 1428 + sink * u        # the belly

    # --- legs
    for i, lx in enumerate((cx - 108 * u, cx - 58 * u, cx + 46 * u, cx + 96 * u)):
        top = BY1 - 30 * u
        if foot - top < 14:
            continue
        d.rounded_rectangle(S1(lx - 19 * u, top, lx + 19 * u, foot),
                            radius=int(16 * u), fill=DONKEY_D)
        d.rounded_rectangle(S1(lx - 19 * u, top, lx - 3 * u, foot),
                            radius=int(14 * u), fill=shade(DONKEY_D, 1.14))
        d.ellipse(S1(lx - 23 * u, foot - 26 * u, lx + 23 * u, foot + 6),
                  fill=HOOF)

    # --- tail with a tuft, swishing
    tw = math.sin(t * 3.1 + tail) * 26
    d.line(S1(cx - 148 * u, BY0 + 30 * u, cx - 196 * u - tw * 0.5, BY0 + 84 * u),
           fill=DONKEY_D, width=int(12 * u))
    d.line(S1(cx - 196 * u - tw * 0.5, BY0 + 84 * u, cx - 212 * u - tw, BY0 + 140 * u),
           fill=MANE, width=int(15 * u))
    d.ellipse(S1(cx - 232 * u - tw, BY0 + 128 * u, cx - 196 * u - tw, BY0 + 172 * u),
              fill=MANE)

    # --- the barrel of the body
    d.ellipse(S1(cx - 162 * u, BY0, cx + 128 * u, BY1), fill=DONKEY)
    d.ellipse(S1(cx - 140 * u, BY0 + 8 * u, cx + 60 * u, BY0 + 62 * u), fill=shade(DONKEY, 1.12))
    d.ellipse(S1(cx - 140 * u, BY1 - 52 * u, cx + 110 * u, BY1 + 4 * u), fill=DONKEY_D)
    # the shoulder / rump shading
    d.ellipse(S1(cx - 168 * u, BY0 + 40 * u, cx - 100 * u, BY1 - 10 * u),
              fill=shade(DONKEY, 0.88))

    # --- neck: a tapered column from the shoulder up to the head
    hx = cx + 214 * u
    hy = BY0 - 96 * u + head * 148 * u
    n0 = (cx + 60 * u, BY0 + 26 * u)      # where the neck meets the back
    n1 = (cx + 128 * u, BY0 + 46 * u)     # where it meets the chest
    d.polygon(S1(n0[0], n0[1], n1[0], n1[1], hx + 6 * u, hy + 64 * u,
                 hx - 62 * u, hy + 14 * u), fill=DONKEY)
    # the mane, a row of short tufts down the back of the neck
    for i in range(8):
        p = i / 7.0
        mx = n0[0] + (hx - 62 * u - n0[0]) * p
        my = n0[1] + (hy + 14 * u - n0[1]) * p
        d.polygon(S1(mx - 10 * u, my + 6 * u, mx + 10 * u, my + 6 * u,
                     mx - 2 * u, my - 13 * u), fill=MANE)

    # --- ears: two long upright leaves, the donkey's signature
    for k, (ox, lean) in enumerate(((-34, -30), (4, -10))):
        bx = hx + ox * u
        tx_ = bx + (lean - 40 * (1 - ear)) * u
        ty_ = hy - (104 * ear + 34) * u
        d.polygon(S1(bx - 17 * u, hy - 14 * u, bx + 17 * u, hy - 14 * u, tx_, ty_),
                  fill=DONKEY_D)
        d.polygon(S1(bx - 8 * u, hy - 18 * u, bx + 8 * u, hy - 18 * u,
                     tx_ + 5 * u, ty_ + 26 * u), fill=shade(MUZZLE, 0.88))

    # --- head: a long wedge from the poll to the muzzle
    d.polygon(S1(hx - 46 * u, hy - 26 * u, hx + 24 * u, hy - 16 * u,
                 hx + 76 * u, hy + 32 * u, hx + 16 * u, hy + 54 * u,
                 hx - 42 * u, hy + 36 * u), fill=DONKEY)
    d.ellipse(S1(hx - 50 * u, hy - 32 * u, hx + 20 * u, hy + 28 * u), fill=DONKEY)
    # the muzzle: paler, soft, with a nostril
    d.ellipse(S1(hx + 22 * u, hy + 6 * u, hx + 92 * u, hy + 64 * u),
              fill=mixc(MUZZLE, DONKEY_L, 0.42))
    d.ellipse(S1(hx + 58 * u, hy + 26 * u, hx + 74 * u, hy + 40 * u),
              fill=shade(MUZZLE, 0.62))
    d.line(S1(hx + 46 * u, hy + 50 * u, hx + 76 * u, hy + 46 * u),
           fill=shade(MUZZLE, 0.60), width=int(4 * u))
    # forelock
    d.ellipse(S1(hx - 56 * u, hy - 44 * u, hx + 2 * u, hy - 6 * u), fill=MANE)
    # eye
    ex, ey = hx + 2 * u, hy + 2 * u
    if blink > 0.5:
        d.line(S1(ex - 13 * u, ey, ex + 13 * u, ey), fill=DARK, width=int(6 * u))
    else:
        d.ellipse(S1(ex - 12 * u, ey - 12 * u, ex + 12 * u, ey + 12 * u), fill=DARK)
        d.ellipse(S1(ex - 8 * u, ey - 9 * u, ex + 0 * u, ey - 1 * u), fill=WHITE)
    return hx, hy


def seller(lay, cx, foot, s, t, arm=0.0, shake=0.0, point=0.0):
    """the salt seller on the near bank: ochre turban, cream shirt, white
    dhoti with a maroon border, a walking stick.  arm 0..1 lifts the arm;
    shake -1..1 turns the head (he shakes it when the donkey is caught)."""
    d = ImageDraw.Draw(lay, "RGBA")
    u = s
    top = foot - 320 * u

    # dhoti
    d.polygon(S1(cx - 66 * u, foot - 150 * u, cx + 66 * u, foot - 150 * u,
                 cx + 80 * u, foot, cx - 80 * u, foot), fill=DHOTI)
    d.rectangle(S1(cx - 68 * u, foot - 162 * u, cx + 68 * u, foot - 134 * u),
                fill=MAROON)
    for k in range(3):
        d.line(S1(cx - 36 * u + k * 30 * u, foot - 130 * u,
                  cx - 44 * u + k * 30 * u, foot - 10 * u),
               fill=shade(DHOTI, 0.84), width=int(5 * u))

    # torso
    d.rounded_rectangle(S1(cx - 58 * u, top + 104 * u, cx + 58 * u, foot - 142 * u),
                        radius=int(30 * u), fill=SHIRT)
    d.rounded_rectangle(S1(cx - 58 * u, top + 104 * u, cx - 16 * u, foot - 142 * u),
                        radius=int(26 * u), fill=shade(SHIRT, 0.88))
    # the angavastram folded over the left shoulder
    d.polygon(S1(cx - 58 * u, top + 108 * u, cx - 8 * u, top + 108 * u,
                 cx - 26 * u, foot - 160 * u, cx - 66 * u, foot - 160 * u),
              fill=mixc(SHIRT, MAROON, 0.30))

    # the right arm + the stick
    sx_, sy_ = cx + 54 * u, top + 124 * u
    ax = sx_ + (26 + 44 * arm) * u
    ay = sy_ + (84 - 52 * arm) * u
    d.line(S1(sx_, sy_, ax, ay), fill=SKIN, width=int(28 * u))
    d.ellipse(S1(ax - 18 * u, ay - 18 * u, ax + 18 * u, ay + 18 * u), fill=SKIN)
    d.line(S1(ax - 4 * u, ay - 30 * u, ax + 12 * u + point * 60 * u, foot - 4 * u),
           fill=STICK, width=int(11 * u))
    # the left arm, relaxed
    lx_ = cx - 54 * u
    d.line(S1(lx_, top + 124 * u, lx_ - 26 * u, top + 208 * u), fill=SKIN, width=int(26 * u))
    d.ellipse(S1(lx_ - 42 * u, top + 190 * u, lx_ - 10 * u, top + 222 * u), fill=SKIN)

    # head
    hcx = cx + shake * 12 * u
    hcy = top + 56 * u
    d.ellipse(S1(hcx - 44 * u, hcy - 44 * u, hcx + 44 * u, hcy + 46 * u), fill=SKIN)
    # side hair
    d.ellipse(S1(hcx - 48 * u, hcy - 24 * u, hcx - 24 * u, hcy + 22 * u), fill=HAIR)
    d.ellipse(S1(hcx + 24 * u, hcy - 24 * u, hcx + 48 * u, hcy + 22 * u), fill=HAIR)
    # eyes, brows, nose, moustache, mouth
    d.ellipse(S1(hcx - 18 * u, hcy - 2 * u, hcx - 7 * u, hcy + 9 * u), fill=DARK)
    d.ellipse(S1(hcx + 5 * u, hcy - 2 * u, hcx + 16 * u, hcy + 9 * u), fill=DARK)
    d.line(S1(hcx - 22 * u, hcy - 12 * u, hcx - 4 * u, hcy - 14 * u), fill=HAIR, width=int(5 * u))
    d.line(S1(hcx + 4 * u, hcy - 14 * u, hcx + 22 * u, hcy - 12 * u), fill=HAIR, width=int(5 * u))
    d.line(S1(hcx, hcy + 8 * u, hcx, hcy + 22 * u), fill=shade(SKIN, 0.78), width=int(6 * u))
    d.arc(S1(hcx - 26 * u, hcy + 20 * u, hcx + 26 * u, hcy + 52 * u), 200, 340,
          fill=HAIR, width=int(8 * u))
    d.line(S1(hcx - 14 * u, hcy + 34 * u, hcx + 14 * u, hcy + 34 * u),
           fill=shade(SKIN, 0.62), width=int(4 * u))
    # the turban: a wide band, a dome and a knot at the side
    d.rounded_rectangle(S1(hcx - 56 * u, hcy - 44 * u, hcx + 56 * u, hcy - 10 * u),
                        radius=int(16 * u), fill=shade(TURBAN, 0.86))
    d.ellipse(S1(hcx - 52 * u, hcy - 96 * u, hcx + 52 * u, hcy - 18 * u), fill=TURBAN)
    d.ellipse(S1(hcx - 34 * u, hcy - 92 * u, hcx + 16 * u, hcy - 52 * u),
              fill=shade(TURBAN, 1.16))
    d.ellipse(S1(hcx + 34 * u, hcy - 62 * u, hcx + 70 * u, hcy - 26 * u),
              fill=shade(TURBAN, 0.80))
    return ax, ay


# -------------------------------------------------------------- the beats
TEXT = {
    "b1": ["ஆற்றில் விழுந்தா", "சுமை குறையும்!"],
    "b2": ["உப்பு வியாபாரி", "கழுதை மேல் உப்பு மூட்டை"],
    "b3": ["உப்பு கரைந்து சுமை இலகு", "பஞ்சு நனைந்து சுமை கனம்"],
    "b4": ["ஒரே தந்திரம்", "எப்பவும் வேலைக்காது"],
    "b5": ["New Shorts daily on YouTube"],
}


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


def ramp(t, t0, t1):
    if t1 <= t0:
        return 1.0 if t >= t0 else 0.0
    return max(0.0, min(1.0, (t - t0) / (t1 - t0)))


def hook_layer(lines, size=96):
    s = fit_size(lines, DISP, size, 800)
    return layer_from_lines(lines, DISP, s, TEXT_FILL, stroke=8, stroke_fill=TEXT_STROKE)


L = {
    "hook": hook_layer(TEXT["b1"], 88),
    "b2": line_layer(TEXT["b2"], 62),
    "b3": line_layer(TEXT["b3"], 58),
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
    BG["wide"] = bank_art()
    build_cloud_layer()


# ------------------------------------------------------- the paper finish
_GRAIN = None
_VIG = None


def build_look():
    global _GRAIN, _VIG
    rnd = np.random.default_rng(20270102)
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
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


# ---- the story's key times
FALL1 = -0.30        # the first slip (before frame 0 - the hook IS the splash)
FALL2 = 11.70        # the second, deliberate slip
SWAP_T = 9.35        # the seller swaps the salt sacks for cotton


def frame(i):
    t = i / FPS
    img = BG["wide"].copy()
    b2t, b3t, b4t, b5t = BEAT_T[1][0], BEAT_T[2][0], BEAT_T[3][0], BEAT_T[4][0]

    # ---------------- the donkey's state
    # sink: 0 = standing proud, 1 = down in the water
    if t < b2t:
        sink = 186 - 26 * ease_io(ramp(t, 0.4, b2t))          # just slipped in
    elif t < b3t:
        sink = 160 * (1 - ease_io(ramp(t, b2t, b2t + 1.6)))   # gets back up, light
    elif t < FALL2:
        sink = 0.0
    elif t < b4t:
        sink = 192 * ease_io(ramp(t, FALL2, FALL2 + 0.5))
    else:
        sink = 192 + 14 * ease_io(ramp(t, b4t, b4t + 0.8))    # settles lower

    # salt: shrinks as it dissolves (beat 1-2), then fades out as the seller
    # lifts the empty sacks off at the swap
    salt_k = 1.0 - 0.56 * ease_io(ramp(t, 0.0, b3t + 0.4))
    salt_out = 1.0 - ease_io(ramp(t, SWAP_T, SWAP_T + 0.50))
    salt_k *= salt_out
    salt_on = t < SWAP_T + 0.52
    # cotton: dropped on at the swap (a cross-fade, not a cut), swells when wet
    cot_k = 0.26 + 0.74 * ease_out(ramp(t, SWAP_T, SWAP_T + 0.60))
    wet = ease_io(ramp(t, FALL2 + 0.25, FALL2 + 1.5))
    if wet > 0:
        cot_k += 0.12 * wet

    # head: proud -> drooping after the wet cotton
    head = 0.0
    if t >= b2t and t < b3t:
        head = -0.10 * math.sin(math.pi * ramp(t, b2t + 1.6, b2t + 3.2))  # a happy lift
    if t >= FALL2 + 0.9:
        head = 0.30 * ease_io(ramp(t, FALL2 + 0.9, FALL2 + 1.8))
    if t >= b4t:
        head = 0.30 + 0.16 * ease_io(ramp(t, b4t, b4t + 0.9))
    ear = 1.0 - 0.7 * ease_io(ramp(t, FALL2 + 0.8, FALL2 + 1.6))
    if t < b3t:
        ear = 1.0

    # a slow idle sway + a little tremble when the load is heavy
    sway = math.sin(t * 1.5) * 3.0
    trem = 0.0
    if t > FALL2 + 1.0:
        trem = math.sin(t * 26) * 2.2 * wet

    blink = 1.0 if (int(t * 3) % 7 == 3 and (t * 3) % 1 < 0.35) else 0.0

    # ---------------- draw the donkey, its load, the seller
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dx = DCX + sway + trem
    hx, hy = donkey(lay, dx, DFOOT, 1.0, t, sink=sink, head=head, ear=ear,
                    blink=blink, tail=t)

    # the sacks ride on the donkey's back
    back_top = 1296 + sink
    if t >= SWAP_T:
        sack(lay, dx - 96, back_top + 24, 120, 112 * cot_k, "cotton", wet=wet)
        sack(lay, dx + 62, back_top + 24, 120, 112 * cot_k, "cotton", wet=wet)
        sack(lay, dx - 18, back_top - 40 * cot_k, 116, 106 * cot_k, "cotton", wet=wet)
    if salt_on:
        sk = salt_k
        sack(lay, dx - 96, back_top + 22, 116, 112 * sk + 12, "salt")
        sack(lay, dx + 62, back_top + 22, 116, 112 * sk + 12, "salt")
        sack(lay, dx - 18, back_top - 46 * sk, 112, 100 * sk + 12, "salt")

    # the seller on the near bank: points at the water, then shakes his head
    arm = 0.0
    point = 0.0
    shake = 0.0
    if b2t <= t < b3t:
        arm = 0.55 * ease_io(ramp(t, b2t + 0.3, b2t + 1.0))
    if t >= b3t:
        arm = 0.30 + 0.35 * ease_io(ramp(t, SWAP_T - 0.5, SWAP_T))
    if t >= FALL2 + 0.8:
        arm = 0.20
        shake = math.sin((t - FALL2) * 7.0) * 0.9 * ease_io(ramp(t, FALL2 + 0.8, FALL2 + 1.4))
    if t >= b4t:
        shake *= max(0.0, 1 - ramp(t, b4t, b4t + 0.9))
    img.alpha_composite(lay)

    # ---------------- the water in front of the donkey, ripples, splashes
    water_veil(img, t)
    ripples(img, t, dx, WL + 20, k=1.0)
    splash(img, t, FALL1, dx, WL + 10, k=1.0)
    splash(img, t, FALL2, dx, WL + 10, k=1.0)
    shimmer(img, t)

    # the seller stands ON the near bank, so he is drawn after the water
    slay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    seller(slay, MCX, MFOOT, 1.0, t, arm=arm, shake=shake, point=point)
    img.alpha_composite(slay)

    stars(img, t, STARS1)
    draw_clouds(img, t)
    fireflies(img, t)
    reeds_sway(img, t)
    birds(img, t)

    # ---------------- the text, beat by beat
    if t < b2t:                              # 1 hook
        img = camera(boil(img, i), t)
        centered(img, L["hook"], TEXT_AT)

    elif t < b3t:                            # 2 setup
        tl = t - b2t
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b2"], TEXT_AT + 10, tl)

    elif t < b4t:                            # 3 turn
        tl = t - b3t
        img = camera(fade_in(boil(img, i), tl), t)
        beat_text(img, L["b3"], TEXT_AT + 10, tl)

    elif t < b5t:                            # 4 moral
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
# The 5 spoken Tamil lines (one per beat).
VO = [
    "ஆற்றில் விழுந்தா, சுமை குறையும்!",
    "ஒரு வியாபாரி கழுதை மேல உப்பு மூட்டை ஏத்தி ஆற்றைக் கடப்பான். ஒரு நாள் கழுதை விழுந்தது.",
    "உப்பு கரைந்து சுமை இலகு. கழுதை வேணும்னே விழுந்தது. வியாபாரி பஞ்சு ஏத்தினான். பஞ்சு நனைஞ்சு கனமாச்சு!",
    "ஒரே தந்திரம் எப்பவும் வேலைக்காது.",
    "தினமும் புதிய கதை. சப்ஸ்கிரைப் பண்ணுங்கள்!",
]
VO_SPEED = [1.12, 1.14, 1.18, 1.14, 1.05]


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

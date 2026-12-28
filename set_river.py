#!/usr/bin/env python3
"""
set_river.py - the "river" voxel set for render_voxel.py (v1).

A riverbank at midday: Kumaran the woodcutter chops at a big banyan tree, his
iron axe slips into the river, and a river goddess rises out of the water with
a golden axe, then a silver one - he says no to both and takes only his own.

2:1 isometric voxel diorama, 360x640 -> x3 NEAREST -> 1080x1920.

    render(t)  -> PIL.Image (1080x1920), t = reference seconds (0..40)

Timeline (reference seconds):
  0.0 -  5.2  hook      the iron axe drops into the river, splash
  5.2 - 13.5  setup     he chops, the axe slips, flies, splashes
 13.5 - 22.5  turn      the goddess rises with the GOLDEN axe
 22.5 - 29.5  climax    silver axe shown, he shakes his head; his IRON axe, he reaches
 29.5 - 35.0  payoff    all three axes are his; the goddess blesses him
 35.0 - 40.0  end card  camera pulls back to the sky
"""
import math

import numpy as np
from PIL import Image, ImageDraw

W_F, H_F, UP = 360, 640, 3
S = 9.0
FPS = 30
SEED = 7
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32)


# ---------------------------------------------------------------- helpers
def clamp(x, a=0.0, b=1.0):
    return a if x < a else (b if x > b else x)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0)) if e1 != e0 else (1.0 if x >= e1 else 0.0)
    return t * t * (3.0 - 2.0 * t)


def ease_out(t):
    return 1.0 - (1.0 - clamp(t)) ** 3


def proj(p):
    return (p[0] - p[1]), (p[0] + p[1]) * 0.5 - p[2]


def to_screen(uv, cam):
    u0, v0, zoom = cam
    k = S * zoom
    return ((uv[0] - u0) * k + W_F * 0.5, (uv[1] - v0) * k + H_F * 0.5)


def shade(col, f):
    return (int(min(255, col[0] * f)), int(min(255, col[1] * f)), int(min(255, col[2] * f)))


def hsh(x, y, z, k=0):
    """deterministic per-cube pseudo random in [0,1)"""
    v = math.sin(x * 127.1 + y * 311.7 + z * 74.7 + k * 53.3) * 43758.5453
    return v - math.floor(v)


# ---------------------------------------------------------------- palette
GRASS = (104, 172, 78)
GRASS_D = (78, 140, 60)
GRASS_L = (136, 200, 100)
SAND = (216, 196, 148)
SAND_D = (188, 166, 118)
STONE = (168, 170, 176)
STONE_D = (120, 124, 134)
WATER = (66, 150, 224)
WATER_D = (40, 108, 186)
WATER_L = (128, 200, 248)
FOAM = (236, 248, 255)
WOOD = (126, 86, 48)
WOOD_D = (90, 58, 32)
LEAF = (62, 148, 66)
LEAF_D = (42, 112, 52)
LEAF_L = (122, 194, 84)
SKIN = (226, 166, 120)
SKIN_D = (192, 132, 92)
HAIR = (52, 38, 30)
TURBAN = (240, 152, 44)
TURBAN_D = (198, 112, 26)
SHIRT = (152, 52, 62)
SHIRT_D = (112, 34, 44)
DHOTI = (244, 240, 226)
DHOTI_D = (208, 200, 180)
FOOT = (66, 46, 34)
AXE_WOOD = (158, 104, 54)
IRON = (182, 188, 200)
IRON_D = (118, 124, 140)
GOLD = (255, 206, 68)
GOLD_D = (206, 148, 30)
SILVER = (226, 232, 240)
SILVER_D = (156, 164, 180)
GOD_SARI = (232, 86, 146)
GOD_SARI_D = (176, 52, 106)
GOD_TRIM = (255, 214, 96)
GOD_HAIR = (34, 26, 44)
CROWN = (255, 214, 88)
EYE = (38, 30, 30)

# ---------------------------------------------------------------- world
N = 16
RIVER_0 = 20                       # tiles with x+y >= RIVER_0 are river
RIVER_1 = 27                       # last river row drawn
TREE = (7.0, 6.2)                  # trunk centre
WC = (5.9, 7.6)                    # woodcutter feet (x, y)
GOD = (11.3, 10.0)                 # where the goddess rises (x, y)
SPLASH = (9.2, 10.9)               # splash / ripple centre
WATER_Z = 0.34


def _world():
    rng = np.random.default_rng(SEED)
    land, water = [], []
    for x in range(N):
        for y in range(N):
            s = x + y
            if s > RIVER_1:
                continue
            if s >= RIVER_0:
                water.append((x, y))
            else:
                r = rng.random()
                c = GRASS_L if r > 0.92 else (GRASS_D if r < 0.12 else GRASS)
                land.append((x, y, 0.0, 1.0, c))
    # sandy bank + a low stone edge along the waterline
    for x in range(N):
        for y in range(N):
            if x + y == RIVER_0 - 1:
                land.append((x, y, 0.0, 1.0, SAND if (x + y) % 2 else SAND_D))
            if x + y == RIVER_0 - 2 and (x * 7 + y * 3) % 5 < 2:
                land.append((x + 0.25, y + 0.25, 1.0, 0.34, STONE))
    # grass tufts on the bank
    for i in range(34):
        tx = rng.random() * (N - 0.8)
        ty = rng.random() * (N - 0.8)
        if tx + ty > RIVER_0 - 3.0 or tx + ty < 3.0:
            continue
        if abs(tx - TREE[0]) < 1.3 and abs(ty - TREE[1]) < 1.3:
            continue
        if abs(tx - WC[0]) < 1.1 and abs(ty - WC[1]) < 1.1:
            continue
        land.append((tx, ty, 1.0, 0.14, GRASS_L))
    # reeds + small stones along the water edge
    for i, (rx, ry) in enumerate(((4.4, 15.4), (5.6, 14.4), (11.6, 8.2), (13.4, 6.2), (12.4, 7.2))):
        land.append((rx, ry, 1.0, 0.16, LEAF_D))
        land.append((rx + 0.05, ry, 1.55, 0.13, LEAF))
        land.append((rx + 0.10, ry, 2.05, 0.11, LEAF_L))
    # a few flowers on the bank
    for (fx, fy) in ((3.2, 8.6), (4.2, 10.4), (10.6, 4.4), (12.0, 3.2), (2.4, 5.6)):
        land.append((fx, fy, 1.0, 0.15, LEAF_D))
        land.append((fx - 0.05, fy - 0.05, 1.15, 0.26, (250, 220, 96)))
    return land, water


WORLD_LAND, WORLD_WATER = _world()


# ---------------------------------------------------------------- drawing
class Canvas:
    def __init__(self, cam, sky):
        self.cam = cam
        self.img = Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8), "RGB")
        self.d = ImageDraw.Draw(self.img)

    def quad(self, pts_world, col):
        pts = [to_screen(proj(p), self.cam) for p in pts_world]
        self.d.polygon(pts, fill=col, outline=col)

    def cube(self, x, y, z, s, col, f_top=1.0, f_left=0.76, f_right=0.52):
        X1, Y1, Z1 = x + s, y + s, z + s
        g = 1.0 + (hsh(x, y, z) - 0.5) * 0.10
        self.quad([(x, y, Z1), (X1, y, Z1), (X1, Y1, Z1), (x, Y1, Z1)], shade(col, f_top * g))
        self.quad([(x, Y1, Z1), (X1, Y1, Z1), (X1, Y1, z), (x, Y1, z)], shade(col, f_left * g))
        self.quad([(X1, y, Z1), (X1, Y1, Z1), (X1, Y1, z), (X1, y, z)], shade(col, f_right * g))
        hh = s * 0.16
        self.quad([(x, Y1 + 0.001, z + hh), (X1, Y1 + 0.001, z + hh), (X1, Y1 + 0.001, z), (x, Y1 + 0.001, z)],
                  shade(col, f_left * 0.72))
        self.quad([(X1 + 0.001, y, z + hh), (X1 + 0.001, Y1, z + hh), (X1 + 0.001, Y1, z), (X1 + 0.001, y, z)],
                  shade(col, f_right * 0.72))

    def voxel_shadow(self, x, y, r, strength=88, z=1.004, cell=0.5):
        lay = Image.new("RGBA", (W_F, H_F), (0, 0, 0, 0))
        dd = ImageDraw.Draw(lay)
        n = int(r / cell) + 1
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                cx = x + i * cell
                cy = y + j * cell
                if (cx - x) ** 2 + (cy - y) ** 2 <= r * r:
                    pts = [to_screen(proj(p), self.cam) for p in
                           ((cx, cy, z), (cx + cell, cy, z), (cx + cell, cy + cell, z), (cx, cy + cell, z))]
                    dd.polygon(pts, fill=(8, 28, 22, strength))
        self.img = Image.alpha_composite(self.img.convert("RGBA"), lay).convert("RGB")
        self.d = ImageDraw.Draw(self.img)


def sky_at(t):
    top = np.array([104, 166, 232], np.float32)
    bot = np.array([212, 238, 252], np.float32)
    if t < 5.0:
        u = smoothstep(0.0, 5.0, t)
        top = lerp(np.array([116, 132, 206], np.float32), top, u)
        bot = lerp(np.array([255, 206, 160], np.float32), bot, u)
    if t > 27.0:
        u = smoothstep(27.0, 36.0, t)
        top = lerp(top, np.array([242, 146, 84], np.float32), u)
        bot = lerp(bot, np.array([255, 206, 142], np.float32), u)
    yy = np.linspace(0, 1, H_F, dtype=np.float32)[:, None]
    col = top + (bot - top) * np.clip(yy / 0.80, 0, 1)[..., None]
    return np.repeat(col, W_F, axis=1)


def clouds(cv, t):
    d = cv.d
    for i in range(5):
        cx = ((i * 83 + t * 3.2) % (W_F + 140)) - 70
        cy = 26 + (i * 47) % 96
        w = 42 + (i % 3) * 18
        for j in range(4):
            d.ellipse([cx - w + j * 14, cy - 12 + (j % 2) * 6,
                       cx - w + j * 14 + 46, cy + 14 + (j % 2) * 6], fill=(255, 255, 255))


def birds(cv, t):
    for i in range(4):
        ph = (t * 0.16 + i * 0.27) % 1.0
        bx = -2.0 + ph * 18.0
        by = 1.0 + i * 1.8
        bz = 9.0 + 0.9 * math.sin(t * 0.8 + i)
        flap = 0.26 * math.sin(t * 8.0 + i * 1.3)
        cv.cube(bx, by, bz, 0.22, (62, 62, 78))
        cv.cube(bx + 0.22, by, bz + flap, 0.16, (92, 92, 112))
        cv.cube(bx - 0.18, by, bz + flap, 0.16, (92, 92, 112))


# ---------------------------------------------------------------- the tree
_LEAF_PTS = [(-2.4, -1.4, 0.0), (-1.4, -1.6, 0.0), (-0.4, -1.5, 0.0), (0.6, -1.4, 0.0), (1.6, -1.0, 0.0),
             (-2.3, -0.4, 0.0), (-1.2, -0.4, 0.0), (-0.1, -0.3, 0.0), (1.0, -0.4, 0.0), (2.1, -0.2, 0.0),
             (-2.2, 0.6, 0.0), (-1.1, 0.7, 0.0), (0.0, 0.6, 0.0), (1.1, 0.7, 0.0), (2.0, 0.6, 0.0),
             (-1.9, 1.5, 0.0), (-0.8, 1.6, 0.0), (0.3, 1.5, 0.0), (1.4, 1.4, 0.0),
             (-1.9, -0.9, 0.9), (-0.8, -1.1, 1.0), (0.3, -1.0, 0.95), (1.4, -0.8, 0.9),
             (-1.7, 0.3, 1.0), (-0.5, 0.4, 1.05), (0.7, 0.3, 1.0), (1.7, 0.4, 0.9),
             (-1.3, 1.2, 0.9), (-0.1, 1.3, 0.95), (1.0, 1.2, 0.85),
             (-1.2, -0.5, 1.9), (-0.1, -0.7, 2.0), (1.0, -0.5, 1.85),
             (-1.0, 0.6, 1.9), (0.2, 0.7, 1.95), (1.2, 0.6, 1.8),
             (-0.7, 0.0, 2.8), (0.4, 0.1, 2.6), (-0.2, -0.3, 3.4)]


def tree(cv, t):
    x, y = TREE
    z = 1.0
    # trunk: wide, banyan-like, a little sway
    for k in range(5):
        w = 0.46 - 0.03 * k
        cv.cube(x - w, y - w, z + k * 0.92, 2 * w, WOOD if k % 2 else WOOD_D)
    # two side roots
    cv.cube(x - 1.05, y + 0.30, z, 0.34, WOOD_D)
    cv.cube(x + 0.72, y - 0.95, z, 0.30, WOOD_D)
    top = z + 4.0
    for i, (lx, ly, lz) in enumerate(_LEAF_PTS):
        sway = 0.07 * math.sin(t * 1.1 + i * 0.7)
        col = LEAF if i % 3 else LEAF_L
        if lz > 1.5:
            col = LEAF_L if i % 4 else LEAF
        cv.cube(x + lx * 0.86 + sway, y + ly * 0.86 + sway * 0.6, top - 1.0 + lz * 0.80, 1.0, col)
    # a few hanging leaf strands
    for i in range(6):
        ph = (t * 0.5 + i * 0.37) % 1.0
        lx = x - 1.6 + (i * 0.62) % 2.9 + 0.2 * math.sin(t * 1.3 + i)
        ly = y - 1.2 + (i * 0.41) % 2.0
        cv.cube(lx, ly, top + 1.6 - ph * 2.2, 0.14, LEAF_L)


# ---------------------------------------------------------------- the woodcutter
def wc_state(t):
    """(head_shake, reach, shocked, axe_swing) for the woodcutter"""
    shake = 0.0
    if 23.9 <= t < 25.3:
        shake = 0.5 * math.sin((t - 23.9) * 13.0)
    if 26.8 <= t < 28.3:
        shake = 0.5 * math.sin((t - 26.8) * 13.0)
    reach = smoothstep(28.4, 29.4, t)
    shocked = 1.0 if (t < 5.2 or 11.2 <= t < 13.5) else 0.0
    chop = 1.0 if 5.4 <= t < 10.1 else 0.0
    return shake, reach, shocked, chop


def woodcutter(cv, t):
    x, y = WC
    shake, reach, shocked, chop = wc_state(t)
    bob = 0.05 * math.sin(t * 2.3)
    z = 1.0 + bob
    # feet
    cv.cube(x - 0.36, y - 0.30, z, 0.30, FOOT)
    cv.cube(x + 0.06, y - 0.30, z, 0.30, FOOT)
    # white veshti
    cv.cube(x - 0.44, y - 0.36, z + 0.30, 0.88, DHOTI)
    cv.cube(x - 0.40, y - 0.34, z + 0.86, 0.80, DHOTI_D)
    # maroon shirt
    cv.cube(x - 0.46, y - 0.36, z + 1.14, 0.92, SHIRT)
    cv.cube(x - 0.44, y - 0.34, z + 1.72, 0.88, SHIRT_D)
    cv.cube(x - 0.44, y - 0.34, z + 2.10, 0.88, SHIRT)
    # left arm (always down at his side)
    cv.cube(x - 0.76, y - 0.22, z + 1.30, 0.28, SKIN_D)
    cv.cube(x - 0.76, y - 0.22, z + 1.78, 0.28, SHIRT_D)
    # right arm: chop swing / shocked up at the head / reaching out
    if chop:
        sw = 0.5 + 0.5 * math.sin((t - 5.4) * 5.6)
        cv.cube(x + 0.46, y - 0.24, z + 1.20 + 0.70 * sw, 0.28, SHIRT_D)
        cv.cube(x + 0.50, y - 0.20, z + 1.60 + 0.70 * sw, 0.26, SKIN_D)
        hand = (x + 0.60, y - 0.10, z + 1.95 + 0.70 * sw)
    elif shocked:
        cv.cube(x + 0.46, y - 0.24, z + 2.20, 0.28, SHIRT_D)
        cv.cube(x + 0.50, y - 0.22, z + 2.55, 0.26, SKIN_D)
        hand = None
    elif reach > 0.02:
        cv.cube(x + 0.46 + 0.30 * reach, y - 0.24, z + 1.90, 0.28, SHIRT_D)
        cv.cube(x + 0.60 + 0.55 * reach, y - 0.20, z + 2.05, 0.26, SKIN_D)
        hand = (x + 0.72 + 0.55 * reach, y - 0.12, z + 2.18)
    else:
        cv.cube(x + 0.46, y - 0.24, z + 1.80, 0.28, SHIRT_D)
        cv.cube(x + 0.50, y - 0.22, z + 2.16, 0.26, SKIN_D)
        hand = (x + 0.62, y - 0.12, z + 2.30)
    # head
    hz = z + 2.34
    cv.cube(x - 0.36 + shake, y - 0.30, hz, 0.72, SKIN)
    # eyes
    ey = y + 0.40
    cv.quad([(x - 0.24 + shake, ey, hz + 0.46), (x - 0.10 + shake, ey, hz + 0.46),
             (x - 0.10 + shake, ey, hz + 0.30), (x - 0.24 + shake, ey, hz + 0.30)], EYE)
    cv.quad([(x + 0.10 + shake, ey, hz + 0.46), (x + 0.24 + shake, ey, hz + 0.46),
             (x + 0.24 + shake, ey, hz + 0.30), (x + 0.10 + shake, ey, hz + 0.30)], EYE)
    # moustache + mouth
    cv.quad([(x - 0.24 + shake, ey, hz + 0.22), (x + 0.24 + shake, ey, hz + 0.22),
             (x + 0.24 + shake, ey, hz + 0.12), (x - 0.24 + shake, ey, hz + 0.12)], HAIR)
    # hair + turban
    cv.cube(x - 0.38 + shake, y - 0.32, hz + 0.62, 0.76, HAIR)
    cv.cube(x - 0.44 + shake, y - 0.36, hz + 0.74, 0.88, TURBAN)
    cv.cube(x - 0.32 + shake, y - 0.28, hz + 1.06, 0.64, TURBAN_D)
    cv.cube(x + 0.10 + shake, y - 0.30, hz + 1.00, 0.30, TURBAN)
    return hand


# ---------------------------------------------------------------- the goddess
def goddess_z(t):
    if t < 13.5:
        return None
    if t < 16.4:
        return lerp(-3.4, 0.0, smoothstep(13.5, 16.4, t))
    return 0.0 + 0.05 * math.sin(t * 1.6)


def goddess(cv, t):
    rz = goddess_z(t)
    if rz is None:
        return None
    x, y = GOD
    z = 1.0 + rz
    floor = WATER_Z - 0.02            # nothing below the waterline is drawn

    def C(cx, cy, cz, s, col):
        if cz + s > floor:
            cv.cube(cx, cy, cz, s, col)

    # sari skirt
    C(x - 0.46, y - 0.40, z + 0.10, 0.92, GOD_SARI)
    C(x - 0.42, y - 0.38, z + 0.72, 0.84, GOD_SARI_D)
    C(x - 0.46, y - 0.40, z + 1.24, 0.92, GOD_SARI)
    C(x - 0.48, y - 0.42, z + 1.26, 0.96, GOD_TRIM)          # gold border band
    # torso
    C(x - 0.40, y - 0.34, z + 1.70, 0.80, GOD_SARI_D)
    C(x - 0.40, y - 0.34, z + 2.14, 0.80, GOD_SARI)
    # long hair down the back
    C(x - 0.44, y - 0.44, z + 1.90, 0.88, GOD_HAIR)
    # head
    hz = z + 2.50
    C(x - 0.34, y - 0.30, hz, 0.68, SKIN)
    C(x - 0.38, y - 0.34, hz + 0.52, 0.76, GOD_HAIR)
    C(x - 0.30, y - 0.26, hz + 0.66, 0.60, GOD_HAIR)
    # crown
    C(x - 0.32, y - 0.28, hz + 0.90, 0.64, CROWN)
    C(x - 0.14, y - 0.10, hz + 1.22, 0.28, CROWN)
    # face
    ey = y + 0.40
    cv.quad([(x - 0.22, ey, hz + 0.46), (x - 0.08, ey, hz + 0.46),
             (x - 0.08, ey, hz + 0.30), (x - 0.22, ey, hz + 0.30)], EYE)
    cv.quad([(x + 0.08, ey, hz + 0.46), (x + 0.22, ey, hz + 0.46),
             (x + 0.22, ey, hz + 0.30), (x + 0.08, ey, hz + 0.30)], EYE)
    cv.quad([(x - 0.10, ey, hz + 0.20), (x + 0.10, ey, hz + 0.20),
             (x + 0.10, ey, hz + 0.12), (x - 0.10, ey, hz + 0.12)], (196, 80, 96))
    # left arm down, right arm raised (holds the axe) then lowered to offer it
    C(x - 0.66, y - 0.22, z + 1.74, 0.26, SKIN)
    offer = smoothstep(22.0, 23.0, t) if t < 29.0 else 0.0
    up = 1.0 - offer
    C(x + 0.44, y - 0.24, z + 2.00 + 0.55 * up, 0.26, SKIN)
    C(x + 0.52, y - 0.20, z + 2.44 + 0.55 * up, 0.24, SKIN)
    return (x + 0.62, y - 0.10, z + 2.80 + 0.55 * up)       # hand position


# ---------------------------------------------------------------- the axes
def axe(cv, x, y, z, kind, tilt=0.0):
    """a small voxel axe: handle + head.  kind: 'iron' | 'gold' | 'silver'"""
    head, head_d = {"iron": (IRON, IRON_D), "gold": (GOLD, GOLD_D), "silver": (SILVER, SILVER_D)}[kind]
    cv.cube(x, y, z, 0.19, AXE_WOOD)                     # handle (vertical)
    cv.cube(x, y, z + 0.34, 0.19, AXE_WOOD)
    cv.cube(x, y, z + 0.68, 0.19, AXE_WOOD)
    cv.cube(x - 0.18, y - 0.08, z + 0.86, 0.56, head)    # head
    cv.cube(x - 0.18, y - 0.08, z + 0.70, 0.56, head_d)


def axes_state(t):
    """returns list of (kind, x, y, z) for every visible axe"""
    out = []
    wx, wy = WC
    gx, gy = GOD
    # --- the iron axe
    if t < 0.45:                                         # hook: falling into the river
        p = clamp(t / 0.45)
        ax = lerp(8.55, SPLASH[0], p)
        ay = lerp(10.25, SPLASH[1], p)
        az = lerp(1.95, WATER_Z, p)
        out.append(("iron", ax, ay, az))
    elif t < 5.2:
        pass                                             # sunk
    elif t < 10.1:                                       # chopping at the tree
        sw = 0.5 + 0.5 * math.sin((t - 5.4) * 5.6)
        out.append(("iron", wx + 0.62, wy - 0.10, 1.0 + 2.05 + 0.70 * sw))
    elif t < 11.3:                                       # flies out of his hand into the river
        p = smoothstep(10.1, 11.3, t)
        ax = lerp(wx + 0.62, SPLASH[0], p)
        ay = lerp(wy - 0.10, SPLASH[1], p)
        az = lerp(3.0, WATER_Z, p) + 1.5 * math.sin(p * math.pi)
        out.append(("iron", ax, ay, az))
    elif t < 28.2:
        pass                                             # in the water
    elif t < 29.6:
        hx, hy, hz = god_hand_pos(t)
        out.append(("iron", hx - 0.05, hy - 0.05, hz))
    else:
        hx, hy, hz = wc_hand_pos(t)
        out.append(("iron", hx - 0.06, hy - 0.06, hz))
    gz = 1.0 + (goddess_z(t) or 0.0)
    # --- the golden axe (goddess), from 15.6
    if 15.6 <= t < 25.4:
        hx, hy, hz = god_hand_pos(t)
        out.append(("gold", hx - 0.05, hy - 0.05, hz))
    elif 25.4 <= t < 29.6:
        out.append(("gold", gx - 0.86, gy - 0.30, gz + 1.05))      # lowered at her side
    elif t >= 29.6:
        hx, hy, hz = wc_hand_pos(t)
        out.append(("gold", hx - 0.82, hy - 0.44, hz + 0.34))
    # --- the silver axe: she shows it 25.4 - 28.2, then his
    if 25.4 <= t < 28.2:
        hx, hy, hz = god_hand_pos(t)
        out.append(("silver", hx - 0.05, hy - 0.05, hz))
    elif 28.2 <= t < 29.6:
        out.append(("silver", gx + 0.52, gy + 0.34, gz + 0.95))
    elif t >= 29.6:
        hx, hy, hz = wc_hand_pos(t)
        out.append(("silver", hx + 0.44, hy + 0.34, hz + 0.42))
    return out


def wc_hand_pos(t):
    x, y = WC
    shake, reach, shocked, chop = wc_state(t)
    z = 1.0
    if chop:
        sw = 0.5 + 0.5 * math.sin((t - 5.4) * 5.6)
        return (x + 0.60, y - 0.10, z + 1.95 + 0.70 * sw)
    if reach > 0.02:
        return (x + 0.72 + 0.55 * reach, y - 0.12, z + 2.18)
    return (x + 0.62, y - 0.12, z + 2.30)


def god_hand_pos(t):
    x, y = GOD
    z = 1.0 + (goddess_z(t) or 0.0)
    offer = smoothstep(22.0, 23.0, t) if t < 29.0 else 0.0
    up = 1.0 - offer
    return (x + 0.62, y - 0.10, z + 2.80 + 0.55 * up)


# ---------------------------------------------------------------- fx
def draw_water(cv, t):
    for (x, y) in WORLD_WATER:
        ph = math.sin(x * 0.85 + y * 0.55 + t * 1.9)
        c = WATER if ph > 0.35 else (WATER_D if ph < -0.35 else WATER)
        if ph > 0.35:
            c = tuple(int(lerp(WATER[i], WATER_L[i], 0.55)) for i in range(3))
        cv.quad([(x, y, WATER_Z), (x + 1, y, WATER_Z), (x + 1, y + 1, WATER_Z), (x, y + 1, WATER_Z)], c)
    # drifting foam strips
    for i in range(26):
        fx = (i * 3.7 + t * 0.55) % (N + 1) - 0.5
        fy = RIVER_0 + 0.6 - fx + ((i * 2.3) % 6.0)
        if fx + fy < RIVER_0 + 0.2 or fx + fy > RIVER_1 - 0.4:
            continue
        if fx < 0.4 or fy < 0.4 or fx > N - 0.8 or fy > N - 0.8:
            continue
        cv.quad([(fx, fy, WATER_Z + 0.02), (fx + 0.42, fy, WATER_Z + 0.02),
                 (fx + 0.42, fy + 0.10, WATER_Z + 0.02), (fx, fy + 0.10, WATER_Z + 0.02)],
                shade(FOAM, 0.92))


def ripples(cv, t):
    for (t0, cx, cy) in ((0.45, SPLASH[0], SPLASH[1]), (11.3, SPLASH[0], SPLASH[1])):
        dt = t - t0
        if not (0.0 <= dt < 2.6):
            continue
        for k in range(3):
            ph = dt - k * 0.5
            if ph < 0 or ph > 1.8:
                continue
            r = 0.35 + ph * 1.35
            a = max(0.0, 1.0 - ph / 1.8)
            col = tuple(int(lerp(WATER[i], FOAM[i], a)) for i in range(3))
            zz = WATER_Z + 0.03
            w = 0.13
            cv.quad([(cx - r, cy - r, zz), (cx + r, cy - r, zz), (cx + r, cy - r + w, zz), (cx - r, cy - r + w, zz)], col)
            cv.quad([(cx - r, cy + r - w, zz), (cx + r, cy + r - w, zz), (cx + r, cy + r, zz), (cx - r, cy + r, zz)], col)
            cv.quad([(cx - r, cy - r, zz), (cx - r + w, cy - r, zz), (cx - r + w, cy + r, zz), (cx - r, cy + r, zz)], col)
            cv.quad([(cx + r - w, cy - r, zz), (cx + r, cy - r, zz), (cx + r, cy + r, zz), (cx + r - w, cy + r, zz)], col)


def splash(cv, t):
    for (t0, cx, cy) in ((0.45, SPLASH[0], SPLASH[1]), (11.3, SPLASH[0], SPLASH[1])):
        dt = t - t0
        if not (0.0 <= dt < 1.0):
            continue
        for i in range(14):
            ang = i * 0.45
            rr = 0.18 + 0.55 * dt
            px = cx + math.cos(ang) * rr
            py = cy + math.sin(ang) * rr
            pz = WATER_Z + 0.2 + 1.5 * dt * (1 - dt) * (0.7 + 0.3 * math.sin(i * 1.7))
            cv.cube(px, py, pz, 0.13, FOAM)


def sparkles(cv, t, points):
    for i, (px, py, pz) in enumerate(points):
        for k in range(4):
            ph = (t * 0.8 + i * 0.31 + k * 0.25) % 1.0
            cv.cube(px + 0.5 * math.sin(t * 1.6 + i + k), py + 0.3 * math.cos(t * 1.2 + i),
                    pz + 0.5 + ph * 1.5, 0.11, (255, 246, 190))


def cam_at(t):
    """(u0, v0, zoom) - the action sits in the lower 2/3, the top band stays sky"""
    bx, by = proj((7.4, 8.2, 1.4))
    drop = 1.45
    keys = [
        (0.00, bx - 0.30, by + 0.30 - drop, 4.30),
        (5.20, bx - 0.25, by + 0.25 - drop, 4.40),
        (6.60, bx - 0.05, by - 0.05 - drop, 4.00),
        (13.40, bx - 0.05, by - 0.10 - drop, 4.05),
        (14.80, bx + 0.20, by + 0.10 - drop, 4.20),
        (22.40, bx + 0.20, by + 0.05 - drop, 4.25),
        (23.80, bx + 0.35, by - 0.30 - drop, 3.80),
        (29.40, bx + 0.35, by - 0.35 - drop, 3.75),
        (30.80, bx + 0.30, by - 0.60 - drop, 3.55),
        (35.00, bx + 0.25, by - 2.00 - drop, 2.90),
        (37.40, bx + 0.10, by - 8.00 - drop, 2.20),
        (40.00, bx + 0.10, by - 8.20 - drop, 2.18),
    ]
    if t <= keys[0][0]:
        return keys[0][1:]
    for i in range(len(keys) - 1):
        t0, u0, v0, z0 = keys[i]
        t1, u1, v1, z1 = keys[i + 1]
        if t <= t1:
            p = smoothstep(t0, t1, t)
            return (lerp(u0, u1, p), lerp(v0, v1, p), lerp(z0, z1, p))
    return keys[-1][1:]


def add_glow(arr, gx, gy, rad, col, strength):
    y0, y1 = max(0, int(gy - rad)), min(H_F, int(gy + rad))
    x0, x1 = max(0, int(gx - rad)), min(W_F, int(gx + rad))
    if y1 <= y0 or x1 <= x0:
        return
    yy = np.arange(y0, y1, dtype=np.float32)[:, None] - gy
    xx = np.arange(x0, x1, dtype=np.float32)[None, :] - gx
    d = np.sqrt(xx * xx + yy * yy) / rad
    w = np.clip(1.0 - d, 0, 1) ** 2
    for i in range(3):
        arr[y0:y1, x0:x1, i] += w * col[i] * strength


def render(t, seed=0):
    cam = cam_at(t)
    sky = sky_at(t)
    cv = Canvas(cam, sky)
    clouds(cv, t)

    # sun
    su = -3.0 + 12.0 * smoothstep(0.0, 30.0, t)
    sv = -9.5 - 3.2 * math.sin(smoothstep(0.0, 30.0, t) * math.pi)
    sx, sy = to_screen((su, sv), cam)
    for r, c in ((32, (255, 236, 170)), (21, (255, 250, 222)), (13, (255, 255, 245))):
        cv.d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=c)

    # ground
    for (x, y, z, s, c) in WORLD_LAND:
        cv.cube(x, y, z, s, c)
    # river
    draw_water(cv, t)
    ripples(cv, t)
    splash(cv, t)

    # water ring where the goddess breaks the surface
    if 13.5 <= t < 18.0:
        dt = t - 13.5
        a = max(0.0, 1.0 - dt / 4.5)
        col = tuple(int(lerp(WATER[i], FOAM[i], a)) for i in range(3))
        for k in range(2):
            r = 0.55 + 0.35 * k + dt * 0.35
            zz = WATER_Z + 0.04
            cv.quad([(GOD[0] - r, GOD[1] - r, zz), (GOD[0] + r, GOD[1] - r, zz),
                     (GOD[0] + r, GOD[1] - r + 0.13, zz), (GOD[0] - r, GOD[1] - r + 0.13, zz)], col)
            cv.quad([(GOD[0] - r, GOD[1] + r - 0.13, zz), (GOD[0] + r, GOD[1] + r - 0.13, zz),
                     (GOD[0] + r, GOD[1] + r, zz), (GOD[0] - r, GOD[1] + r, zz)], col)

    # contact shadows
    cv.voxel_shadow(TREE[0] + 0.2, TREE[1] + 0.3, 2.0, 70)
    cv.voxel_shadow(WC[0] + 0.1, WC[1] + 0.1, 0.85, 92)

    # tree + characters (painter order: far first)
    tree(cv, t)
    woodcutter(cv, t)
    if t >= 13.5:
        cv.voxel_shadow(GOD[0] + 0.1, GOD[1] + 0.1, 0.9, 60, z=WATER_Z + 0.02)
        goddess(cv, t)

    # axes
    for (kind, ax, ay, az) in axes_state(t):
        axe(cv, ax, ay, az, kind)

    # golden sparkles around the golden axe
    if 15.6 <= t < 29.6:
        hx, hy, hz = god_hand_pos(t)
        sparkles(cv, t, [(hx - 0.2, hy - 0.2, hz + 0.9), (hx + 0.4, hy + 0.1, hz + 0.5),
                         (hx - 0.5, hy + 0.3, hz + 0.4)])
    elif t >= 29.6:
        hx, hy, hz = wc_hand_pos(t)
        sparkles(cv, t, [(hx - 0.55, hy - 0.3, hz + 1.1), (hx + 0.45, hy + 0.2, hz + 0.8)])

    birds(cv, t)

    arr = np.asarray(cv.img, np.float32)

    # golden glow around the golden axe
    if 15.6 <= t < 29.6:
        hx, hy, hz = god_hand_pos(t)
        gx, gy = to_screen(proj((hx, hy, hz + 1.0)), cam)
        add_glow(arr, gx, gy, 46, (255, 196, 96), 0.55)
    elif t >= 29.6:
        hx, hy, hz = wc_hand_pos(t)
        gx, gy = to_screen(proj((hx, hy, hz + 1.0)), cam)
        add_glow(arr, gx, gy, 46, (255, 196, 96), 0.55)
    # a soft aura around the goddess while she rises
    if 13.5 <= t < 22.5:
        gx, gy = to_screen(proj((GOD[0] + 0.3, GOD[1] + 0.3, 3.4 + (goddess_z(t) or 0.0))), cam)
        add_glow(arr, gx, gy, 60, (150, 214, 255), 0.35)

    # fine grain + ordered dither (the voxel look)
    gr = np.random.default_rng(SEED + 7).normal(0, 1, (H_F, W_F)).astype(np.float32)
    arr = arr + gr[..., None] * 4.5
    thr = (BAYER4[(np.arange(H_F)[:, None] & 3), (np.arange(W_F)[None, :] & 3)] + 0.5) / 16.0
    step = 255.0 / 30.0
    arr = np.clip(np.floor(np.clip(arr, 0, 255) / step + thr[..., None]) * step, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), "RGB")
    out = out.resize((W_F * UP, H_F * UP), Image.NEAREST)
    return out

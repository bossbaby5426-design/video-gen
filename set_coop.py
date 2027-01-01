#!/usr/bin/env python3
"""
set_coop.py - the "coop" voxel set for render_voxel.py (v1).

A Tamil village home courtyard at golden sunrise: a thatched mud hut on the
left, a mango tree on the right, a straw nest in the front-right where a
golden goose lays one golden egg every morning, the farmer Sundaram and his
wife Kaveri.  The wife wants all the gold at once, the farmer grabs a stick
and chases the goose - and the goose flies away.

2:1 isometric voxel diorama, 360x640 -> x3 NEAREST -> 1080x1920.

    render(t) -> PIL.Image (1080x1920), t = reference seconds (0..40)

Timeline (reference seconds):
  0.0 -  5.2  hook      the golden egg glows in the nest; the farmer lifts it up
  5.2 - 13.5  setup     he shows the egg to his wife - one egg, every morning
 13.5 - 22.5  turn      the wife takes the egg: "how much gold is inside?" -
                         she points at the goose, the farmer lifts the stick
 22.5 - 29.5  climax    he runs at the goose, the goose flaps up and flies off;
                         the startled wife drops the egg
 29.5 - 35.0  payoff    an empty nest, the stick on the ground, the two look down
 35.0 - 40.0  end card  the camera pulls back and tilts up to open sky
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
    v = math.sin(x * 127.1 + y * 311.7 + z * 74.7 + k * 53.3) * 43758.5453
    return v - math.floor(v)


# ---------------------------------------------------------------- palette (golden sunrise, Tamil courtyard)
GRASS = (146, 176, 92)
GRASS_D = (118, 150, 74)
GRASS_L = (182, 206, 112)
MUD = (198, 156, 104)
MUD_D = (172, 130, 84)
MUD_L = (216, 178, 128)
SOIL = (128, 92, 62)
SOIL_D = (104, 72, 48)
STONE = (172, 168, 162)
STONE_D = (138, 134, 130)

THATCH = (214, 176, 98)
THATCH_D = (178, 138, 72)
THATCH_L = (238, 208, 132)
WALL = (196, 148, 100)
WALL_D = (166, 120, 80)
WALL_L = (216, 172, 122)
DOOR = (58, 38, 30)
DOOR_L = (86, 58, 44)
WOOD = (126, 84, 54)
WOOD_D = (98, 64, 42)

LEAF = (74, 138, 78)
LEAF_D = (50, 108, 62)
LEAF_L = (112, 170, 92)
TRUNK = (112, 78, 54)
TRUNK_D = (86, 58, 42)

STRAW = (226, 194, 112)
STRAW_D = (190, 156, 82)
STRAW_L = (244, 220, 150)

GOLD = (250, 196, 62)
GOLD_L = (255, 232, 132)
GOLD_D = (206, 146, 30)

POT = (196, 122, 84)
POT_D = (156, 90, 60)
POT_L = (222, 158, 116)

SACK = (206, 178, 126)
SACK_D = (170, 142, 96)

# the golden goose
GS_W = (252, 250, 242)
GS_C = (226, 226, 224)
GS_GOLD = (250, 208, 96)
GS_GOLD_D = (214, 166, 54)
GS_BEAK = (250, 166, 58)
GS_BEAK_D = (212, 128, 38)
GS_LEG = (236, 148, 70)
GS_EYE = (26, 26, 32)

# Sundaram the farmer
SKIN = (198, 138, 96)
SKIN_D = (166, 112, 76)
F_HAIR = (150, 150, 158)
F_MOUST = (78, 68, 66)
F_VESHTI = (246, 242, 228)
F_VESHTI_D = (214, 208, 190)
F_SHIRT = (92, 148, 178)
F_SHIRT_D = (68, 118, 148)
F_TALK = (86, 40, 40)

# Kaveri the wife
W_SKIN = (208, 152, 110)
W_SKIN_D = (176, 124, 86)
W_HAIR = (42, 36, 42)
W_SARI = (176, 54, 68)
W_SARI_D = (138, 36, 52)
W_SARI_L = (206, 84, 96)
W_BORDER = (62, 140, 96)
W_BLOSE = (52, 120, 86)
W_JAS = (250, 250, 244)
W_TALK = (92, 44, 44)

# ---------------------------------------------------------------- world
N = 10
TOP_Z = 1.0
HUM = 1.30          # villager scale
GOO = 1.25          # goose scale
COURT = [(x, y) for x in range(3, 8) for y in range(3, 8)]
COURT_SET = set(COURT)

NEST = (6.60, 6.05)          # the straw nest, front-right of the courtyard
GOOSE_HOME = (7.30, 5.30)    # where the goose stands beside the nest
GOOSE_STEP = (7.30, 5.30)    # a step away, watching the farmer
FARMER_0 = (4.40, 5.60)      # off to the left, walks in
FARMER_1 = (5.60, 6.40)      # beside the nest
FARMER_2 = (5.60, 6.40)      # leaning to the nest
WIFE_0 = (1.40, 7.70)        # walks in from the left
WIFE_1 = (3.70, 7.35)        # beside the farmer
WIFE_2 = (4.20, 7.00)        # takes the egg
STICK_WALL = (4.80, 6.90)    # the stick leaning on the hut wall
HUT_X0, HUT_Y0 = 1.00, 1.75
HUT_X1, HUT_Y1 = 3.30, 3.90
TREE = (3.40, 1.20)
POT_POS = (2.30, 4.60)
SACK_POS = (3.90, 4.60)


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

    def box(self, x, y, z, sx, sy, sz, col, **kw):
        """a rectangular block (not a cube)"""
        X1, Y1, Z1 = x + sx, y + sy, z + sz
        g = 1.0 + (hsh(x, y, z) - 0.5) * 0.10
        self.quad([(x, y, Z1), (X1, y, Z1), (X1, Y1, Z1), (x, Y1, Z1)], shade(col, 1.0 * g))
        self.quad([(x, Y1, Z1), (X1, Y1, Z1), (X1, Y1, z), (x, Y1, z)], shade(col, 0.76 * g))
        self.quad([(X1, y, Z1), (X1, Y1, Z1), (X1, Y1, z), (X1, y, z)], shade(col, 0.52 * g))

    def voxel_shadow(self, x, y, r, strength=78, z=TOP_Z + 0.004, cell=0.5, sx=1.0):
        lay = Image.new("RGBA", (W_F, H_F), (0, 0, 0, 0))
        dd = ImageDraw.Draw(lay)
        n = int(r / cell) + 1
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                cx = x + i * cell
                cy = y + j * cell
                if ((cx - x) / sx) ** 2 + (cy - y) ** 2 <= r * r:
                    pts = [to_screen(proj(p), self.cam) for p in
                           ((cx, cy, z), (cx + cell, cy, z), (cx + cell, cy + cell, z), (cx, cy + cell, z))]
                    dd.polygon(pts, fill=(52, 40, 44, strength))
        self.img = Image.alpha_composite(self.img.convert("RGBA"), lay).convert("RGB")
        self.d = ImageDraw.Draw(self.img)


def ground_line(cv, p1, p2, w, col, z=TOP_Z + 0.014):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * w, dx / L * w
    cv.quad([(p1[0] - nx, p1[1] - ny, z), (p1[0] + nx, p1[1] + ny, z),
             (p2[0] + nx, p2[1] + ny, z), (p2[0] - nx, p2[1] - ny, z)], col)


# ---------------------------------------------------------------- sky
def sky_at(t):
    top = np.array([96, 164, 236], np.float32)
    bot = np.array([226, 242, 250], np.float32)
    if t < 15.0:                                   # golden sunrise warming into morning
        u = smoothstep(0.0, 15.0, t)
        top = lerp(np.array([116, 150, 208], np.float32), top, u)
        bot = lerp(np.array([255, 204, 146], np.float32), bot, u)
    if t > 32.0:                                   # open sky for the end card
        u = smoothstep(32.0, 38.0, t)
        bot = lerp(bot, np.array([232, 246, 255], np.float32), u)
    yy = np.linspace(0, 1, H_F, dtype=np.float32)[:, None]
    col = top + (bot - top) * np.clip(yy / 0.85, 0, 1)[..., None]
    return np.repeat(col, W_F, axis=1)


def clouds(cv, t):
    d = cv.d
    warm = int(lerp(1.0, 0.0, smoothstep(0.0, 16.0, t)) * 255)
    ccol = (255, int(lerp(238, 255, 1 - warm / 255.0)), int(lerp(214, 255, 1 - warm / 255.0)))
    for i in range(4):
        cx = ((i * 101 + t * 2.4) % (W_F + 180)) - 90
        cy = 24 + (i * 29) % 56
        w = 32 + (i % 3) * 12
        for j in range(4):
            d.ellipse([cx - w + j * 13, cy - 11 + (j % 2) * 5,
                       cx - w + j * 13 + 44, cy + 13 + (j % 2) * 5], fill=ccol)


def birds(cv, t):
    if t < 28.0:
        return
    d = cv.d
    for i in range(3):
        bx = 30 + i * 44 + (t - 28.0) * 15
        by = 70 + i * 13 + 5 * math.sin(t * 2.0 + i)
        if bx > W_F + 20:
            continue
        for sgn in (-1, 1):
            d.line([bx, by, bx + sgn * 7, by - 5], fill=(96, 108, 128), width=2)


# ---------------------------------------------------------------- ground
def _world():
    rng = np.random.default_rng(SEED)
    tiles = []
    for x in range(N):
        for y in range(N):
            if (x, y) in COURT_SET:
                q = rng.random()
                c = MUD_L if q > 0.86 else (MUD_D if q < 0.22 else MUD)
            else:
                q = rng.random()
                c = GRASS_L if q > 0.80 else (GRASS_D if q < 0.28 else GRASS)
            tiles.append((x, y, c))
    return tiles


WORLD = _world()


def draw_ground(cv, t):
    for (x, y, c) in sorted(WORLD, key=lambda q: (q[0] + q[1], q[0])):
        cv.cube(x, y, -4.2, 4.2, SOIL_D if ((x + y) % 2) else SOIL)
        cv.cube(x, y, 0.0, 0.72, SOIL if ((x + y) % 2) else SOIL_D)
        cv.cube(x, y, 0.72, 0.28, c)
        if (x, y) not in COURT_SET and hsh(x, y, 0.5) > 0.78:      # a grass tuft
            cv.cube(x + 0.42, y + 0.38, TOP_Z, 0.16, GRASS_L)
            cv.cube(x + 0.58, y + 0.30, TOP_Z, 0.13, GRASS_D)


def kolam(cv, t):
    """a small white pulli kolam on the courtyard floor, aligned with the tiles"""
    cx, cy = 8.45, 8.05
    z = TOP_Z + 0.014
    w = (250, 250, 246)
    for d in (0.30, 0.62):
        for sgn in (-1, 1):
            cv.quad([(cx - d, cy + sgn * d - 0.025, z), (cx + d, cy + sgn * d - 0.025, z),
                     (cx + d, cy + sgn * d + 0.025, z), (cx - d, cy + sgn * d + 0.025, z)], w)
            cv.quad([(cx + sgn * d - 0.025, cy - d, z), (cx + sgn * d + 0.025, cy - d, z),
                     (cx + sgn * d + 0.025, cy + d, z), (cx + sgn * d - 0.025, cy + d, z)], w)
    for (i, j) in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
        px, py = cx + i * 0.31, cy + j * 0.31
        cv.quad([(px - 0.05, py - 0.05, z), (px + 0.05, py - 0.05, z),
                 (px + 0.05, py + 0.05, z), (px - 0.05, py + 0.05, z)], w)


# ---------------------------------------------------------------- the hut
def hut(cv, t):
    x0, y0, x1, y1 = HUT_X0, HUT_Y0, HUT_X1, HUT_Y1
    # mud walls
    cv.box(x0, y0, TOP_Z, x1 - x0, y1 - y0, 1.14, WALL)
    cv.box(x0 - 0.06, y0 - 0.06, TOP_Z + 1.08, x1 - x0 + 0.12, y1 - y0 + 0.12, 0.16, WALL_L)
    # the doorway on the front (+y) wall
    cv.quad([(x0 + 0.72, y1 + 0.002, TOP_Z + 0.98), (x0 + 1.32, y1 + 0.002, TOP_Z + 0.98),
             (x0 + 1.32, y1 + 0.002, TOP_Z + 0.02), (x0 + 0.72, y1 + 0.002, TOP_Z + 0.02)], DOOR)
    cv.quad([(x0 + 0.72, y1 + 0.004, TOP_Z + 0.98), (x0 + 1.32, y1 + 0.004, TOP_Z + 0.98),
             (x0 + 1.32, y1 + 0.004, TOP_Z + 0.88), (x0 + 0.72, y1 + 0.004, TOP_Z + 0.88)], DOOR_L)
    # a little window on the right (+x) wall
    cv.quad([(x1 + 0.002, y0 + 0.62, TOP_Z + 1.02), (x1 + 0.002, y0 + 1.20, TOP_Z + 1.02),
             (x1 + 0.002, y0 + 1.20, TOP_Z + 0.62), (x1 + 0.002, y0 + 0.62, TOP_Z + 0.62)], DOOR)
    # thatched roof: four stepped slabs, widest at the bottom
    zr = TOP_Z + 1.24
    for i, (grow, col) in enumerate(((0.34, THATCH_D), (0.20, THATCH), (0.04, THATCH_L), (-0.14, THATCH_D))):
        cv.box(x0 - grow, y0 - grow, zr + i * 0.26, (x1 - x0) + 2 * grow, (y1 - y0) + 2 * grow,
               0.28, col)
    # a ridge pole on top
    cv.box(x0 + 0.30, (y0 + y1) * 0.5 - 0.08, zr + 1.08, (x1 - x0) - 0.60, 0.16, 0.16, THATCH_D)
    # a clay pot standing on the ground in front of the wall
    cv.cube(x0 + 0.10, y1 + 0.18, TOP_Z, 0.42, POT_D)
    cv.cube(x0 + 0.04, y1 + 0.12, TOP_Z + 0.20, 0.54, POT)
    cv.cube(x0 + 0.10, y1 + 0.18, TOP_Z + 0.52, 0.42, POT_L)


# ---------------------------------------------------------------- the mango tree
def tree(cv, t):
    tx, ty = TREE
    sway = 0.035 * math.sin(t * 1.3)
    for i in range(4):
        cv.cube(tx + 0.02 * i, ty, TOP_Z + i * 0.34, 0.40 - 0.04 * i, TRUNK_D if i % 2 else TRUNK)
    for i in range(3):
        cv.cube(tx - 0.24 + i * 0.30, ty + 0.06, TOP_Z + 1.34, 0.26, TRUNK)
    # canopy: a cluster of leaf blocks
    blobs = [(-0.70, -0.40, 1.55, 0.80), (0.20, -0.55, 1.75, 0.90), (0.70, 0.10, 1.60, 0.78),
             (-0.30, 0.35, 1.90, 0.86), (0.30, 0.40, 2.25, 0.72), (-0.55, 0.10, 2.30, 0.62),
             (0.05, -0.10, 2.75, 0.56)]
    for i, (dx, dy, dz, s) in enumerate(blobs):
        col = LEAF_L if i % 3 == 0 else (LEAF_D if i % 3 == 1 else LEAF)
        cv.cube(tx + dx + sway * (0.4 + 0.2 * i), ty + dy, TOP_Z + dz, s, col)
    # mangoes
    for (dx, dy, dz) in ((-0.34, 0.30, 1.72), (0.52, -0.30, 1.92), (0.10, 0.44, 2.14)):
        cv.cube(tx + dx, ty + dy, TOP_Z + dz, 0.20, (246, 202, 72))


def fence(cv, t):
    """a palmyra-stick fence along the far-right edge of the courtyard"""
    for i in range(5):
        x = 7.55 + i * 0.36
        y = 4.05 - i * 0.36
        cv.cube(x, y, TOP_Z, 0.14, WOOD_D)
        cv.cube(x, y, TOP_Z + 0.34, 0.14, WOOD)
        cv.cube(x, y, TOP_Z + 0.68, 0.14, WOOD_D)
    for i in range(4):
        x = 7.55 + i * 0.36
        y = 4.05 - i * 0.36
        cv.box(x, y - 0.30, TOP_Z + 0.56, 0.36, 0.30, 0.11, WOOD)


def pot(cv, t, x, y):
    cv.cube(x, y, TOP_Z, 0.46, POT_D)
    cv.cube(x - 0.06, y - 0.06, TOP_Z + 0.22, 0.58, POT)
    cv.cube(x + 0.00, y + 0.00, TOP_Z + 0.56, 0.46, POT_L)
    cv.cube(x + 0.06, y + 0.06, TOP_Z + 0.84, 0.34, POT_D)


def sack(cv, t, x, y):
    cv.cube(x, y, TOP_Z, 0.58, SACK_D)
    cv.cube(x + 0.03, y + 0.03, TOP_Z + 0.30, 0.52, SACK)
    cv.cube(x + 0.16, y + 0.16, TOP_Z + 0.74, 0.26, SACK_D)


# ---------------------------------------------------------------- the nest + the golden egg
def nest(cv, t):
    nx, ny = NEST
    for i in range(12):
        a = i / 12.0 * math.tau
        cx = nx + 0.42 + 0.46 * math.cos(a)
        cy = ny + 0.42 + 0.46 * math.sin(a)
        cv.cube(cx - 0.09, cy - 0.09, TOP_Z, 0.18, STRAW if i % 2 else STRAW_D)
        cv.cube(cx - 0.09, cy - 0.09, TOP_Z + 0.18, 0.16, STRAW_L if i % 3 else STRAW)
    cv.box(nx + 0.14, ny + 0.14, TOP_Z, 0.56, 0.56, 0.16, STRAW_D)
    # a few stray straws
    for (dx, dy, dz) in ((0.02, 0.30, 0.30), (0.86, 0.52, 0.28), (0.44, 0.92, 0.26)):
        cv.cube(nx + dx, ny + dy, TOP_Z + dz, 0.14, STRAW_L)


def egg_pos(t):
    """the golden egg: in the nest -> the farmer's hand -> the wife's hand -> the ground"""
    nx, ny = NEST
    nest_p = (nx + 0.30, ny + 0.30, TOP_Z + 0.22)
    if t < 2.45:
        return nest_p
    fh = farmer_hand(t)
    if t < 3.10:
        k = smoothstep(2.45, 3.10, t)
        return (lerp(nest_p[0], fh[0], k), lerp(nest_p[1], fh[1], k), lerp(nest_p[2], fh[2], k))
    if t < 14.15:
        return fh
    wh = wife_hand(t)
    if t < 14.95:
        k = smoothstep(14.15, 14.95, t)
        return (lerp(fh[0], wh[0], k), lerp(fh[1], wh[1], k), lerp(fh[2], wh[2], k))
    if t < 26.25:
        return wh
    # the startled wife drops it
    drop = (4.55, 7.60, TOP_Z + 0.02)
    if t < 26.75:
        k = smoothstep(26.25, 26.75, t)
        return (lerp(wh[0], drop[0], k), lerp(wh[1], drop[1], k),
                lerp(wh[2], drop[2], k) + 0.30 * math.sin(k * math.pi))
    return drop


def egg(cv, t, x, y, z, glow=False):
    """a small golden egg: three stacked gold cubes"""
    cv.cube(x - 0.15, y - 0.15, z, 0.32, GOLD_D)
    cv.cube(x - 0.13, y - 0.13, z + 0.20, 0.30, GOLD)
    cv.cube(x - 0.10, y - 0.10, z + 0.42, 0.24, GOLD_L)
    cv.cube(x - 0.04, y - 0.04, z + 0.60, 0.12, GOLD_L)


# ---------------------------------------------------------------- the stick
def stick_state(t):
    """(x, y, z, angle) of the long wooden stick"""
    sx, sy = STICK_WALL
    if t < 18.55:
        return (sx, sy, TOP_Z, 0.0)                      # leaning on the hut wall
    hand = farmer_hand(t)
    if t < 19.15:
        k = smoothstep(18.55, 19.15, t)
        return (lerp(sx, hand[0] + 0.16, k), lerp(sy, hand[1] + 0.02, k),
                lerp(TOP_Z, hand[2] + 0.10, k), k)
    if t < 30.15:
        return (hand[0] + 0.16, hand[1] + 0.02, hand[2] + 0.10, 1.0)
    gx, gy = 5.85, 6.50
    if t < 30.75:
        k = smoothstep(30.15, 30.75, t)
        return (lerp(hand[0] + 0.16, gx, k), lerp(hand[1] + 0.02, gy, k),
                lerp(hand[2] + 0.10, TOP_Z, k), 1.0 - k)
    return (gx, gy, TOP_Z, 0.0)


def stick(cv, t):
    x, y, z, ang = stick_state(t)
    if ang > 0.02:                                       # held up: a diagonal staff
        for i in range(8):
            f = i / 7.0
            cv.cube(x - 0.07 + 0.40 * f, y - 0.07, z + 0.26 * f + 0.10, 0.17, WOOD if i % 2 else WOOD_D)
    else:                                                # leaning / lying down
        for i in range(8):
            f = i / 7.0
            cv.cube(x + 0.16 * f, y - 0.06 + 0.12 * f, z, 0.15, WOOD if i % 2 else WOOD_D)


# ---------------------------------------------------------------- the golden goose
def goose_state(t):
    hx, hy = GOOSE_HOME
    sx, sy = GOOSE_STEP
    s = dict(x=hx, y=hy, z=TOP_Z, flap=0.0, fly=0.0, head_up=0.0, wing=0.0, talk=0.0)
    if t < 1.35:
        s['wing'] = 0.10 + 0.06 * math.sin(t * 3.0)
    elif t < 2.20:
        k = smoothstep(1.35, 2.20, t)
        s['x'] = lerp(hx, sx, k)
        s['y'] = lerp(hy, sy, k)
        s['wing'] = 0.08
    elif t < 22.5:
        s['x'], s['y'] = sx, sy
        s['wing'] = 0.06 + 0.04 * math.sin(t * 1.8)
        if 13.5 <= t < 22.5:                             # the wife points at it - nervous
            s['wing'] = 0.22 + 0.12 * math.sin((t - 13.5) * 4.0)
            s['head_up'] = 0.5
    elif t < 23.4:                                       # startled: hops, wings out
        k = smoothstep(22.5, 23.4, t)
        s['wing'] = 0.30 + 0.55 * k
        s['z'] = TOP_Z + 0.14 * k
    elif t < 29.6:                                       # flaps up and flies away
        k = smoothstep(23.4, 28.9, t)
        s['x'] = lerp(sx, sx + 5.4, k)
        s['y'] = lerp(sy, sy - 4.4, k)
        s['z'] = TOP_Z + 4.9 * k
        s['fly'] = k
        s['flap'] = math.sin((t - 23.4) * 13.5)
        s['wing'] = 0.55
    else:
        s['x'], s['y'], s['z'] = sx + 5.4, sy - 4.4, TOP_Z + 4.9
        s['fly'] = 1.0
    return s


def goose(cv, t):
    st = goose_state(t)
    x, y, z0 = st['x'], st['y'], st['z']
    GS = GOO

    def cube(a, b, c, sz, col):
        cv.cube(x + (a - x) * GS, y + (b - y) * GS, z0 + (c - z0) * GS, sz * GS, col)

    def box(a, b, c, sx, sy, sz, col):
        cv.box(x + (a - x) * GS, y + (b - y) * GS, z0 + (c - z0) * GS,
               sx * GS, sy * GS, sz * GS, col)

    def quad(pts, col):
        cv.quad([(x + (q[0] - x) * GS, y + (q[1] - y) * GS, z0 + (q[2] - z0) * GS) for q in pts], col)

    bob = 0.03 * math.sin(t * 2.6) if st['fly'] < 0.05 else 0.0
    # two thin orange legs
    for lx in (-0.20, 0.08):
        cube(x + lx, y - 0.04, z0, 0.11, GS_LEG)
        cube(x + lx, y - 0.04, z0 + 0.20, 0.11, shade(GS_LEG, 0.86))
    bz = z0 + 0.38 + bob
    # plump body: a low wide block with a rounded back
    box(x - 0.46, y - 0.36, bz, 0.92, 0.70, 0.40, GS_W)
    box(x - 0.38, y - 0.28, bz + 0.40, 0.74, 0.54, 0.14, GS_C)
    cube(x - 0.74, y - 0.18, bz + 0.16, 0.30, GS_GOLD)             # gold tail
    cube(x - 0.86, y - 0.18, bz + 0.30, 0.22, GS_GOLD_D)
    # a folded gold wing on the near (+y) face
    yf = y + 0.352
    quad([(x - 0.36, yf, bz + 0.52), (x + 0.14, yf, bz + 0.52),
          (x + 0.14, yf, bz + 0.14), (x - 0.36, yf, bz + 0.14)], GS_GOLD)
    quad([(x - 0.36, yf, bz + 0.14), (x - 0.10, yf, bz + 0.14),
          (x - 0.10, yf, bz + 0.02), (x - 0.36, yf, bz + 0.02)], GS_GOLD_D)
    wg = st['wing']
    if wg > 0.12:                                                   # wings lifting, joined to the back
        cube(x - 0.34, y - 0.60, bz + 0.22 + 0.40 * wg, 0.46, GS_GOLD)
        cube(x + 0.06, y - 0.60, bz + 0.22 - 0.40 * wg, 0.46, GS_W)
    fl = 0.36 * st['flap']
    if st['fly'] > 0.05:
        cube(x - 0.34, y - 0.60, bz + 0.24 + fl, 0.46, GS_GOLD)
        cube(x + 0.06, y - 0.60, bz + 0.24 - fl, 0.46, GS_W)
    # neck: a slim forward-leaning stack from the front of the body
    nk = st['head_up']
    for i in range(3):
        cube(x + 0.16 + 0.05 * i + 0.05 * nk, y + 0.12 + 0.06 * i, bz + 0.42 + i * 0.20, 0.18,
             GS_W if i % 2 else GS_C)
    # head
    hx, hy, hz = x + 0.24 + 0.08 * nk, y + 0.20, bz + 1.00
    cube(hx, hy, hz, 0.30, GS_W)
    cube(hx - 0.06, hy - 0.06, hz + 0.06, 0.14, GS_GOLD)             # a gold patch at the back of the head
    # eye on the near face, orange beak in front
    quad([(hx + 0.17, hy + 0.302, hz + 0.20), (hx + 0.25, hy + 0.302, hz + 0.20),
          (hx + 0.25, hy + 0.302, hz + 0.11), (hx + 0.17, hy + 0.302, hz + 0.11)], GS_EYE)
    cube(hx + 0.06, hy + 0.30, hz + 0.04, 0.16, GS_BEAK)
    cube(hx + 0.08, hy + 0.44, hz + 0.06, 0.12, GS_BEAK)
    cube(hx + 0.09, hy + 0.56, hz + 0.08, 0.09, GS_BEAK_D)


# ---------------------------------------------------------------- the people
def human(cv, t, x, y, z0, pal, arm_l=0.0, arm_r=0.0, lean=0.0, talk=0.0, walk=0.0,
          head_down=0.0, female=False, sari=False):
    """a small voxel villager, facing +y (towards the camera)"""
    HS = HUM

    def cube(a, b, c, sz, col):
        cv.cube(x + (a - x) * HS, y + (b - y) * HS, z0 + (c - z0) * HS, sz * HS, col)

    def box(a, b, c, sx, sy, sz, col):
        cv.box(x + (a - x) * HS, y + (b - y) * HS, z0 + (c - z0) * HS,
               sx * HS, sy * HS, sz * HS, col)

    def quad(pts, col):
        cv.quad([(x + (q[0] - x) * HS, y + (q[1] - y) * HS, z0 + (q[2] - z0) * HS) for q in pts], col)
    bob = 0.035 * abs(math.sin(walk * 6.0)) if walk > 0 else 0.0
    z0 = z0 + bob
    skin = pal['skin']
    # legs
    cube(x - 0.19, y - 0.06, z0, 0.19, pal['leg'])
    cube(x + 0.01, y - 0.06, z0, 0.19, pal['leg'])
    # skirt: veshti (two cubes) or sari (wider, with a border)
    if sari:
        box(x - 0.30, y - 0.20, z0 + 0.16, 0.60, 0.40, 0.34, pal['cloth'])
        box(x - 0.31, y - 0.21, z0 + 0.48, 0.62, 0.42, 0.30, pal['cloth'])
        box(x - 0.31, y - 0.21, z0 + 0.16, 0.62, 0.42, 0.10, pal['border'])
        box(x - 0.31, y - 0.21, z0 + 0.76, 0.62, 0.42, 0.10, pal['border'])
    else:
        box(x - 0.26, y - 0.17, z0 + 0.14, 0.52, 0.34, 0.30, pal['cloth'])
        box(x - 0.26, y - 0.17, z0 + 0.42, 0.52, 0.34, 0.30, pal['cloth'])
    ty = y - 0.16 - 0.14 * lean
    tz = z0 + 0.74 - 0.16 * lean
    # torso
    box(x - 0.23, ty, tz, 0.46, 0.32, 0.44, pal['top'])
    box(x - 0.27, ty - 0.02, tz + 0.34, 0.54, 0.36, 0.14, pal['top'])
    if sari:
        # a sari pallu running across the chest
        quad([(x - 0.26, ty + 0.33, tz + 0.44), (x + 0.10, ty + 0.33, tz + 0.44),
                 (x + 0.10, ty + 0.33, tz + 0.06), (x - 0.26, ty + 0.33, tz + 0.06)], pal['cloth'])
        quad([(x - 0.26, ty + 0.332, tz + 0.14), (x + 0.10, ty + 0.332, tz + 0.14),
                 (x + 0.10, ty + 0.332, tz + 0.06), (x - 0.26, ty + 0.332, tz + 0.06)], pal['border'])
    # arms: shoulder -> elbow -> hand, swinging from down (0) to up (1)
    for sgn, ang in ((-1, arm_l), (1, arm_r)):
        sx = x + sgn * 0.30
        sz = tz + 0.40
        ex = sx + sgn * (0.05 + 0.05 * ang)
        ez = sz + lerp(-0.22, 0.24, ang)
        hx2 = ex + sgn * (0.04 + 0.05 * ang)
        hz2 = ez + lerp(-0.22, 0.24, ang)
        cube(sx - 0.09, ty + 0.04, sz - 0.10, 0.20, pal['top'])
        cube(ex - 0.09, ty + 0.04, ez - 0.09, 0.19, pal['top'])
        cube(hx2 - 0.08, ty + 0.04, hz2 - 0.08, 0.17, skin)
    # neck + head
    hy0 = tz + 0.50
    cube(x - 0.07, ty + 0.04, hy0, 0.16, skin)
    hz = hy0 + 0.08 - 0.14 * head_down
    hx3 = x - 0.20
    cube(hx3, ty - 0.02, hz, 0.40, skin)
    # hair
    box(hx3 - 0.02, ty - 0.06, hz + 0.32, 0.44, 0.44, 0.12, pal['hair'])
    box(hx3 - 0.02, ty - 0.12, hz + 0.10, 0.44, 0.10, 0.26, pal['hair'])
    if female:                                   # a bun with jasmine
        cube(x - 0.14, ty - 0.26, hz + 0.30, 0.30, pal['hair'])
        for i in range(3):
            cube(x - 0.22 + i * 0.16, ty - 0.34, hz + 0.26, 0.12, pal['flower'])
    # face (on the +y face of the head)
    yf = ty + 0.382
    for ex in (hx3 + 0.06, hx3 + 0.24):
        quad([(ex, yf, hz + 0.26), (ex + 0.09, yf, hz + 0.26),
                 (ex + 0.09, yf, hz + 0.18), (ex, yf, hz + 0.18)], (32, 28, 32))
    if pal.get('moust'):
        quad([(hx3 + 0.07, yf, hz + 0.13), (hx3 + 0.33, yf, hz + 0.13),
                 (hx3 + 0.33, yf, hz + 0.08), (hx3 + 0.07, yf, hz + 0.08)], pal['moust'])
    mo = 0.03 + 0.09 * talk
    quad([(hx3 + 0.13, yf, hz + 0.06), (hx3 + 0.27, yf, hz + 0.06),
             (hx3 + 0.27, yf, hz + 0.06 - mo), (hx3 + 0.13, yf, hz + 0.06 - mo)], pal['talk'])


FARMER_PAL = dict(skin=SKIN, leg=SKIN_D, cloth=F_VESHTI, top=F_SHIRT, hair=F_HAIR,
                  moust=F_MOUST, talk=F_TALK, flower=W_JAS)
WIFE_PAL = dict(skin=W_SKIN, leg=W_SKIN_D, cloth=W_SARI, border=W_BORDER, top=W_BLOSE,
                hair=W_HAIR, talk=W_TALK, flower=W_JAS)


def farmer_state(t):
    s = dict(x=FARMER_0[0], y=FARMER_0[1], arm_l=0.0, arm_r=0.0, lean=0.0, talk=0.0,
             walk=0.0, head_down=0.0)
    if t < 1.60:
        s['x'], s['y'] = FARMER_0[0], FARMER_0[1]
    elif t < 2.35:                                # steps over to the nest
        k = smoothstep(1.60, 2.35, t)
        s['x'] = lerp(FARMER_0[0], FARMER_2[0], k)
        s['y'] = lerp(FARMER_0[1], FARMER_2[1], k)
        s['walk'] = k
    elif t < 3.10:                                # bends and lifts the egg
        k = smoothstep(2.35, 2.62, t) * (1.0 - smoothstep(2.78, 3.05, t))
        s['x'], s['y'] = FARMER_2[0], FARMER_2[1]
        s['lean'] = k
        s['arm_r'] = 0.15 + 0.35 * k
    elif t < 13.5:                                # holds the egg up, talking to his wife
        s['x'], s['y'] = FARMER_2[0], FARMER_2[1]
        s['arm_r'] = 0.85 + 0.08 * math.sin(t * 3.0)
        s['arm_l'] = 0.12
        if 5.2 <= t < 13.5:
            s['talk'] = 0.5 + 0.5 * math.sin((t - 5.2) * 8.0)
    elif t < 18.55:                               # the wife takes it; he watches
        s['x'], s['y'] = FARMER_2[0], FARMER_2[1]
        s['arm_r'] = 0.55
        s['arm_l'] = 0.10
    elif t < 19.15:                               # reaches for the stick
        s['x'], s['y'] = FARMER_2[0], FARMER_2[1]
        s['arm_r'] = 0.30
        s['arm_l'] = 0.60
    elif t < 22.5:                                # stick up
        s['x'], s['y'] = FARMER_2[0], FARMER_2[1]
        s['arm_r'] = 0.95 + 0.06 * math.sin(t * 5.0)
        s['arm_l'] = 0.25
    elif t < 24.10:                               # runs at the goose
        k = smoothstep(22.5, 24.10, t)
        s['x'] = lerp(FARMER_2[0], 6.00, k)
        s['y'] = lerp(FARMER_2[1], 5.90, k)
        s['walk'] = k
        s['arm_r'] = 0.95
        s['arm_l'] = 0.30
        s['lean'] = 0.35
    elif t < 29.5:                                # watches it fly, stick still up
        s['x'], s['y'] = 6.00, 5.90
        s['arm_r'] = 0.80 - 0.30 * smoothstep(26.0, 29.0, t)
        s['head_down'] = 0.0
    else:                                         # the stick is on the ground, he looks down
        s['x'], s['y'] = 6.00, 5.90
        s['arm_r'] = 0.12
        s['arm_l'] = 0.08
        s['head_down'] = 0.9 * smoothstep(29.6, 31.2, t)
    return s


def farmer_hand(t):
    st = farmer_state(t)
    x, y = st['x'], st['y']
    ang = st['arm_r']
    z0 = TOP_Z
    sz = z0 + (0.74 - 0.16 * st['lean'] + 0.40) * HUM
    ez = sz + lerp(-0.22, 0.24, ang) * HUM
    hz = ez + lerp(-0.22, 0.24, ang) * HUM
    return (x + (0.34 + 0.09 * ang) * HUM, y + (-0.16 - 0.14 * st['lean'] + 0.04) * HUM, hz - 0.02)


def wife_state(t):
    s = dict(x=WIFE_0[0], y=WIFE_0[1], arm_l=0.0, arm_r=0.0, talk=0.0, walk=0.0,
             head_down=0.0, lean=0.0)
    if t < 5.6:
        s['x'], s['y'] = WIFE_0[0] - 0.6, WIFE_0[1]
    elif t < 7.4:                                 # walks in
        k = smoothstep(5.6, 7.4, t)
        s['x'] = lerp(WIFE_0[0] - 0.6, WIFE_1[0], k)
        s['y'] = lerp(WIFE_0[1], WIFE_1[1], k)
        s['walk'] = k
    elif t < 14.15:                               # stands beside him, listening
        s['x'], s['y'] = WIFE_1[0], WIFE_1[1]
        s['arm_l'] = 0.08
        s['arm_r'] = 0.10 + 0.05 * math.sin(t * 2.0)
    elif t < 14.95:                               # steps in and takes the egg
        k = smoothstep(14.15, 14.95, t)
        s['x'] = lerp(WIFE_1[0], WIFE_2[0], k)
        s['y'] = lerp(WIFE_1[1], WIFE_2[1], k)
        s['walk'] = k
        s['arm_r'] = 0.85
    elif t < 17.40:                               # holds the egg up, talking
        s['x'], s['y'] = WIFE_2[0], WIFE_2[1]
        s['arm_r'] = 0.90 + 0.08 * math.sin(t * 3.0)
        s['arm_l'] = 0.10
        s['talk'] = 0.5 + 0.5 * math.sin((t - 14.95) * 8.0)
    elif t < 22.5:                                # points at the goose, arm out
        s['x'], s['y'] = WIFE_2[0], WIFE_2[1]
        k = smoothstep(17.40, 17.9, t)
        s['arm_l'] = lerp(0.10, 0.80, k) + 0.05 * math.sin(t * 5.0)
        s['arm_r'] = 0.85
        s['talk'] = 0.4 + 0.4 * math.sin((t - 17.4) * 8.0) if t < 19.5 else 0.0
    elif t < 26.25:                               # watching the chase
        s['x'], s['y'] = WIFE_2[0], WIFE_2[1]
        s['arm_l'] = 0.55
        s['arm_r'] = 0.80
    elif t < 27.2:                                # startled, the egg slips
        s['x'], s['y'] = WIFE_2[0], WIFE_2[1]
        k = smoothstep(26.25, 26.75, t)
        s['arm_l'] = 0.80
        s['arm_r'] = lerp(0.80, 0.05, k)
        s['lean'] = 0.5 * k
    else:                                         # looking down at the egg on the ground
        s['x'], s['y'] = WIFE_2[0], WIFE_2[1]
        s['arm_l'] = 0.10
        s['arm_r'] = 0.08
        s['head_down'] = 0.9 * smoothstep(27.2, 29.6, t)
    return s


def wife_hand(t):
    st = wife_state(t)
    x, y = st['x'], st['y']
    ang = st['arm_r']
    sz = TOP_Z + (0.74 + 0.40) * HUM
    ez = sz + lerp(-0.22, 0.24, ang) * HUM
    hz = ez + lerp(-0.22, 0.24, ang) * HUM
    return (x + (0.34 + 0.09 * ang) * HUM, y + (-0.16 + 0.04) * HUM, hz - 0.02)


# ---------------------------------------------------------------- camera
def cam_at(t):
    """(u0, v0, zoom)"""
    keys = [
        (0.00, 0.10, 3.90, 5.60),
        (1.60, 0.10, 3.90, 5.75),
        (2.70, -0.85, 3.90, 5.00),
        (5.20, -0.85, 3.90, 5.00),
        (7.60, -0.85, 3.90, 4.80),
        (13.40, -0.85, 3.90, 4.80),
        (15.00, -0.55, 4.20, 4.50),
        (17.40, -0.55, 4.20, 4.50),
        (19.00, -0.60, 4.30, 4.50),
        (22.40, -0.60, 4.30, 4.50),
        (24.20, -0.45, 3.90, 4.70),
        (29.40, -0.90, 3.90, 4.75),
        (31.00, -1.20, 4.80, 5.20),
        (34.00, -1.20, 4.85, 5.10),
        (37.40, 0.00, -5.60, 1.92),
        (40.00, 0.05, -5.70, 1.90),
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


# ---------------------------------------------------------------- frame
def render(t, seed=0):
    cam = cam_at(t)
    cv = Canvas(cam, sky_at(t))
    clouds(cv, t)
    birds(cv, t)

    draw_ground(cv, t)
    kolam(cv, t)

    # contact shadows on the courtyard floor
    cv.voxel_shadow(NEST[0] + 0.45, NEST[1] + 0.45, 0.60, 60)
    cv.voxel_shadow(TREE[0] + 0.20, TREE[1] + 0.30, 1.10, 56)
    cv.voxel_shadow(SACK_POS[0] + 0.28, SACK_POS[1] + 0.28, 0.40, 56)

    fs = farmer_state(t)
    ws = wife_state(t)
    gs = goose_state(t)
    cv.voxel_shadow(fs['x'] + 0.14, fs['y'] + 0.14, 0.62, 58)
    cv.voxel_shadow(ws['x'] + 0.14, ws['y'] + 0.14, 0.66, 58)
    if gs['fly'] < 0.06:
        cv.voxel_shadow(gs['x'] + 0.14, gs['y'] + 0.14, 0.58, 56)

    items = []
    items.append((HUT_X0 + HUT_Y1, lambda: hut(cv, t)))
    items.append((TREE[0] + TREE[1] + 0.4, lambda: tree(cv, t)))
    items.append((SACK_POS[0] + SACK_POS[1], lambda: sack(cv, t, SACK_POS[0], SACK_POS[1])))
    items.append((NEST[0] + NEST[1] + 0.1, lambda: nest(cv, t)))
    items.append((fs['x'] + fs['y'], lambda: human(cv, t, fs['x'], fs['y'], TOP_Z, FARMER_PAL,
                                                   fs['arm_l'], fs['arm_r'], fs['lean'], fs['talk'],
                                                   fs['walk'], fs['head_down'])))
    items.append((ws['x'] + ws['y'], lambda: human(cv, t, ws['x'], ws['y'], TOP_Z, WIFE_PAL,
                                                   ws['arm_l'], ws['arm_r'], ws['lean'], ws['talk'],
                                                   ws['walk'], ws['head_down'], female=True, sari=True)))
    items.append((gs['x'] + gs['y'], lambda: goose(cv, t)))
    items.append((stick_state(t)[0] + stick_state(t)[1], lambda: stick(cv, t)))
    items.sort(key=lambda q: q[0])
    for _, fn in items:
        fn()

    # the golden egg on top of everything it sits on
    ex, ey, ez = egg_pos(t)
    egg(cv, t, ex, ey, ez)

    arr = np.asarray(cv.img, np.float32)

    # warm sunrise bloom in the sky band + the egg's glow
    warm = 1.0 - smoothstep(0.0, 18.0, t)
    add_glow(arr, 300, 46, 120, (255, 226, 176), 0.10 + 0.10 * warm)
    add_glow(arr, 60, 40, 110, (255, 210, 168), 0.06 + 0.10 * warm)
    gx, gy = to_screen(proj((ex + 0.16, ey + 0.16, ez + 0.34)), cam)
    add_glow(arr, gx, gy, 46, (255, 226, 150), 0.16)

    gr = np.random.default_rng(SEED + 7).normal(0, 1, (H_F, W_F)).astype(np.float32)
    arr = arr + gr[..., None] * 4.0
    thr = (BAYER4[(np.arange(H_F)[:, None] & 3), (np.arange(W_F)[None, :] & 3)] + 0.5) / 16.0
    step = 255.0 / 30.0
    arr = np.clip(np.floor(np.clip(arr, 0, 255) / step + thr[..., None]) * step, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), "RGB")
    return out.resize((W_F * UP, H_F * UP), Image.NEAREST)


if __name__ == "__main__":
    import sys
    ts = [float(a) for a in sys.argv[1:]] or [0.0, 2.6, 6.0, 10.0, 15.5, 20.0, 24.5, 27.0, 31.0, 37.0]
    for tt in ts:
        im = render(tt)
        p = "still_%05.2f.png" % tt
        im.save(p)
        print("wrote", p)

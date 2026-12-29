#!/usr/bin/env python3
"""
set_forest.py - the "forest" voxel set for render_voxel.py (v1).

A sunny forest clearing.  Two friends, Selvan and Meena, walk in together; a
bear pushes out of the bushes; Selvan scrambles up the mango tree, Meena drops
flat and holds her breath; the bear sniffs her ear and walks away.  What the
bear "said": the friend who runs off is no friend.

2:1 isometric voxel diorama, 360x640 -> x3 NEAREST -> 1080x1920.

    render(t)  -> PIL.Image (1080x1920), t = reference seconds (0..40)

Timeline (reference seconds):
  0.0 -  5.2  hook      the bear bursts out of the bush, both friends freeze
  5.2 - 13.5  setup     the two friends walk in, laughing
 13.5 - 22.5  turn      the bear comes again; Selvan runs and climbs the tree
 22.5 - 29.5  climax    Meena lies flat, holds her breath; the bear sniffs her
 29.5 - 35.0  payoff    the bear leaves, Selvan climbs down, the moral
 35.0 - 40.0  end card  camera tilts up to open sky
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
GRASS = (108, 176, 80)
GRASS_D = (80, 142, 62)
GRASS_L = (142, 206, 106)
DIRT = (198, 164, 112)
DIRT_D = (170, 136, 90)
SOIL = (150, 110, 70)
SOIL_D = (112, 80, 50)
STONE = (168, 170, 176)
STONE_D = (120, 124, 134)
TRUNK = (124, 84, 50)
TRUNK_D = (92, 60, 34)
LEAF = (58, 146, 64)
LEAF_D = (40, 110, 52)
LEAF_L = (118, 192, 86)
BUSH = (48, 124, 58)
BUSH_D = (34, 96, 46)
BUSH_L = (86, 166, 70)
BERRY = (214, 62, 78)
SKIN = (232, 176, 132)
SKIN_D = (198, 140, 100)
HAIR = (46, 34, 30)
EYE = (38, 30, 30)
MOUTH = (150, 60, 70)
# Selvan: mustard shirt, navy shorts
S_SHIRT = (240, 190, 60)
S_SHIRT_D = (200, 150, 36)
S_SHORTS = (52, 72, 124)
S_SHORTS_D = (36, 52, 96)
# Meena: pink pavadai, green blouse
M_PAVA = (236, 110, 160)
M_PAVA_D = (190, 70, 120)
M_BLOUSE = (66, 140, 110)
M_BLOUSE_D = (44, 106, 82)
RIBBON = (250, 214, 80)
# bear
BEAR = (118, 82, 54)
BEAR_D = (86, 58, 36)
BEAR_L = (154, 112, 78)
SNOUT = (206, 166, 124)
NOSE = (40, 30, 28)
BERRY_D = (150, 34, 50)

# ---------------------------------------------------------------- world
N = 14
TREE = (6.9, 5.4)
CLEAR = (8.3, 8.7)
MEENA = (8.4, 9.0)                 # where Meena stands and lies
SELV_END = (6.2, 9.2)              # where Selvan ends the walk
CLIMB = (TREE[0] + 0.05, TREE[1] + 0.95)
BUSHES = [(2.4, 4.0, 1.05), (10.6, 5.0, 1.05), (10.9, 3.1, 1.15), (4.4, 1.4, 0.95), (12.4, 6.6, 1.0),
          (1.4, 9.4, 0.9), (11.4, 11.2, 1.0), (3.8, 12.4, 1.0), (9.8, 12.8, 0.85),
          (0.4, 6.6, 0.8), (6.2, 1.0, 0.85)]


def _world():
    rng = np.random.default_rng(SEED)
    tiles, soil, deco = [], [], []
    for x in range(N):
        for y in range(N):
            dx = x + 0.5 - CLEAR[0]
            dy = y + 0.5 - CLEAR[1]
            r = math.hypot(dx, dy)
            if r < 2.6:
                c = DIRT if (x * 3 + y * 5) % 3 else DIRT_D
            else:
                q = rng.random()
                c = GRASS_L if q > 0.86 else (GRASS_D if q < 0.20 else GRASS)
            tiles.append((x, y, 0.0, 1.0, c))
            if x == N - 1 or y == N - 1:                 # the diorama's soil cross-section
                soil.append((x, y, -1.0, 1.0, SOIL))
                soil.append((x, y, -2.0, 1.0, SOIL_D))
    # grass tufts
    for i in range(46):
        tx = rng.random() * (N - 0.6)
        ty = rng.random() * (N - 0.6)
        if math.hypot(tx - CLEAR[0], ty - CLEAR[1]) < 2.9:
            continue
        if abs(tx - TREE[0]) < 1.0 and abs(ty - TREE[1]) < 1.0:
            continue
        deco.append((tx, ty, 1.0, 0.14, GRASS_L))
        deco.append((tx + 0.05, ty + 0.04, 1.12, 0.10, GRASS_L))
    # flowers, mushrooms, pebbles
    for (fx, fy) in ((3.4, 7.2), (4.4, 6.2), (9.8, 5.4), (11.6, 8.0), (6.0, 11.6), (10.4, 10.2),
                     (5.0, 4.6), (2.0, 11.0)):
        deco.append((fx, fy, 1.0, 0.13, LEAF_D))
        deco.append((fx - 0.04, fy - 0.04, 1.12, 0.20, (252, 226, 120)))
    for (mx, my) in ((5.2, 6.6), (5.5, 6.9), (10.2, 7.2)):
        deco.append((mx, my, 1.0, 0.16, (232, 226, 214)))
        deco.append((mx - 0.03, my - 0.03, 1.14, 0.24, (216, 72, 66)))
    for (px, py) in ((4.2, 8.6), (9.4, 10.0), (7.2, 11.4), (11.0, 4.6)):
        deco.append((px, py, 1.0, 0.22, STONE))
    return tiles, soil, deco


WORLD_TILES, WORLD_SOIL, WORLD_DECO = _world()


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

    def voxel_shadow(self, x, y, r, strength=88, z=1.004, cell=0.5, sx=1.0):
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
                    dd.polygon(pts, fill=(8, 30, 22, strength))
        self.img = Image.alpha_composite(self.img.convert("RGBA"), lay).convert("RGB")
        self.d = ImageDraw.Draw(self.img)


# ---------------------------------------------------------------- sky
def sky_at(t):
    top = np.array([96, 160, 232], np.float32)
    bot = np.array([208, 236, 250], np.float32)
    if t < 7.0:                                   # soft morning light warming into midday
        u = smoothstep(0.0, 7.0, t)
        top = lerp(np.array([110, 152, 214], np.float32), top, u)
        bot = lerp(np.array([255, 220, 186], np.float32), bot, u)
    if t > 30.0:                                  # bright afternoon for the end card
        u = smoothstep(30.0, 38.0, t)
        top = lerp(top, np.array([104, 172, 238], np.float32), u)
        bot = lerp(bot, np.array([222, 242, 255], np.float32), u)
    yy = np.linspace(0, 1, H_F, dtype=np.float32)[:, None]
    col = top + (bot - top) * np.clip(yy / 0.80, 0, 1)[..., None]
    return np.repeat(col, W_F, axis=1)


def clouds(cv, t):
    d = cv.d
    for i in range(5):
        cx = ((i * 79 + t * 3.0) % (W_F + 150)) - 75
        cy = 26 + (i * 43) % 84
        w = 40 + (i % 3) * 16
        for j in range(4):
            d.ellipse([cx - w + j * 14, cy - 12 + (j % 2) * 6,
                       cx - w + j * 14 + 46, cy + 14 + (j % 2) * 6], fill=(255, 255, 255))


def birds(cv, t):
    for i in range(4):
        ph = (t * 0.15 + i * 0.27) % 1.0
        bx = -3.0 + ph * 16.0
        by = 1.0 + i * 1.6
        bz = 9.6 + 0.8 * math.sin(t * 0.8 + i)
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


def tree(cv, t, x=None, y=None, k=1.0, height=3.1, leafscale=0.62):
    if x is None:
        x, y = TREE
    z = 1.0
    for i in range(4):
        w = (0.44 - 0.04 * i) * k
        cv.cube(x - w, y - w, z + i * 0.80 * height / 3.1, 2 * w, TRUNK if i % 2 else TRUNK_D)
    cv.cube(x - 0.95 * k, y + 0.28 * k, z, 0.30 * k, TRUNK_D)
    cv.cube(x + 0.66 * k, y - 0.86 * k, z, 0.26 * k, TRUNK_D)
    top = z + height
    for i, (lx, ly, lz) in enumerate(_LEAF_PTS):
        sway = 0.06 * math.sin(t * 1.1 + i * 0.7)
        col = LEAF if i % 3 else LEAF_L
        if lz > 1.5:
            col = LEAF_L if i % 4 else LEAF
        cv.cube(x + lx * leafscale + sway, y + ly * leafscale + sway * 0.6,
                top - 0.9 + lz * leafscale, 0.90, col)
    # a couple of mangoes hanging under the canopy
    for i, (mx, my) in enumerate(((0.9, 0.55), (0.2, 0.75), (-0.7, 0.45), (1.5, 0.15))):
        sw = 0.05 * math.sin(t * 1.4 + i)
        cv.cube(x + mx + sw, y + my + sw * 0.5, top - 0.5 - 0.12 * math.sin(t * 1.4 + i), 0.24, (250, 196, 62))
        cv.cube(x + mx + sw, y + my + sw * 0.5, top - 0.30 - 0.12 * math.sin(t * 1.4 + i), 0.20, (232, 160, 44))
    # hanging leaf strands
    for i in range(5):
        ph = (t * 0.5 + i * 0.37) % 1.0
        lx = x - 1.2 + (i * 0.55) % 2.3 + 0.16 * math.sin(t * 1.3 + i)
        ly = y - 0.9 + (i * 0.41) % 1.6
        cv.cube(lx, ly, top - 0.2 - ph * 1.1, 0.14, LEAF_L)


def bush(cv, x, y, s, t, seed=0):
    """a rounded voxel bush with a couple of berries"""
    for i, (bx, by, bz) in enumerate(((0.0, 0.0, 0.0), (0.45, 0.05, 0.0), (0.1, 0.45, 0.0),
                                      (0.25, 0.20, 0.45), (-0.25, 0.22, 0.0), (0.15, 0.30, 0.85))):
        sw = 0.03 * math.sin(t * 1.6 + i + seed)
        col = (BUSH if i % 2 else BUSH_D) if bz < 0.4 else BUSH_L
        cv.cube(x + bx * s + sw, y + by * s, 1.0 + bz * s, 0.5 * s, col)
    for i in range(3):
        cv.cube(x + (0.12 + 0.3 * i) * s, y + (0.30 - 0.12 * i) * s, 1.0 + (0.30 + 0.12 * i) * s,
                0.13 * s, BERRY if i % 2 else BERRY_D)


# ---------------------------------------------------------------- cast: Selvan
def selv_pos(t):
    """(x, y, z_extra, pose)"""
    if t < 5.2:
        return (SELV_END[0], SELV_END[1], 0.0, "shock")
    if t < 13.5:
        p = smoothstep(5.2, 13.2, t)
        return (lerp(5.0, SELV_END[0], p), lerp(9.4, SELV_END[1], p), 0.0, "walk")
    if t < 14.4:                                   # runs to the foot of the tree
        p = smoothstep(13.5, 14.4, t)
        return (lerp(SELV_END[0], CLIMB[0], p), lerp(SELV_END[1], CLIMB[1], p), 0.0, "run")
    if t < 19.0:                                   # climbs
        p = smoothstep(14.4, 19.0, t)
        return (CLIMB[0], CLIMB[1], lerp(0.0, 1.05, p), "climb")
    if t < 30.6:
        return (CLIMB[0], CLIMB[1], 1.05, "hold")
    if t < 33.2:                                   # climbs down
        p = smoothstep(30.6, 33.2, t)
        return (CLIMB[0], CLIMB[1], lerp(1.05, 0.0, p), "climb")
    return (CLIMB[0], CLIMB[1], 0.0, "talk")


def selvan(cv, t):
    x, y, dz, pose = selv_pos(t)
    z = 1.0 + dz + 0.05 * math.sin(t * 2.4)
    sw = 0.0
    if pose in ("walk", "run"):
        sw = math.sin(t * (7.5 if pose == "run" else 5.0))
    # legs
    cv.cube(x - 0.30, y - 0.26 + 0.10 * sw, z, 0.26, SKIN_D)
    cv.cube(x + 0.06, y - 0.26 - 0.10 * sw, z, 0.26, SKIN_D)
    # sandals
    cv.cube(x - 0.32, y - 0.28 + 0.10 * sw, z - 0.0, 0.30, (96, 70, 44))
    cv.cube(x + 0.04, y - 0.28 - 0.10 * sw, z - 0.0, 0.30, (96, 70, 44))
    # navy shorts
    cv.cube(x - 0.34, y - 0.30, z + 0.24, 0.72, S_SHORTS)
    cv.cube(x - 0.32, y - 0.28, z + 0.56, 0.68, S_SHORTS_D)
    # mustard shirt
    cv.cube(x - 0.36, y - 0.30, z + 0.88, 0.74, S_SHIRT)
    cv.cube(x - 0.34, y - 0.28, z + 1.24, 0.70, S_SHIRT_D)
    cv.cube(x - 0.34, y - 0.28, z + 1.56, 0.70, S_SHIRT)
    # left arm
    cv.cube(x - 0.62, y - 0.20, z + 0.95, 0.26, SKIN_D)
    cv.cube(x - 0.62, y - 0.20, z + 1.28, 0.26, S_SHIRT_D)
    # right arm: depends on the pose
    if pose in ("shock", "run"):
        up = 1.0 if pose == "shock" else 0.5
        cv.cube(x + 0.40, y - 0.22, z + 1.15 + 0.55 * up, 0.26, S_SHIRT_D)
        cv.cube(x + 0.44, y - 0.20, z + 1.52 + 0.55 * up, 0.24, SKIN_D)
    elif pose == "walk":
        cv.cube(x + 0.40, y - 0.22 - 0.12 * sw, z + 1.05, 0.26, S_SHIRT_D)
        cv.cube(x + 0.42, y - 0.22 - 0.20 * sw, z + 1.38, 0.24, SKIN_D)
    elif pose in ("climb", "hold"):
        # both arms up, gripping the trunk
        cv.cube(x - 0.60, y - 0.20, z + 1.45, 0.26, SKIN_D)
        cv.cube(x + 0.42, y - 0.20, z + 1.45, 0.26, SKIN_D)
    else:                                            # talk: right arm out, waving
        wv = 0.12 * math.sin(t * 5.2)
        cv.cube(x + 0.42 + 0.22, y - 0.22, z + 1.18 + wv, 0.26, S_SHIRT_D)
        cv.cube(x + 0.62 + 0.28, y - 0.20, z + 1.34 + wv * 1.6, 0.24, SKIN_D)
    # head
    hz = z + 1.80
    tilt = 0.0
    if pose == "hold":
        tilt = 0.10 * smoothstep(19.0, 21.0, t)
    cv.cube(x - 0.30 + tilt, y - 0.26, hz, 0.60, SKIN)
    # eyes
    ey = y + 0.36
    cv.quad([(x - 0.20 + tilt, ey, hz + 0.40), (x - 0.08 + tilt, ey, hz + 0.40),
             (x - 0.08 + tilt, ey, hz + 0.26), (x - 0.20 + tilt, ey, hz + 0.26)], EYE)
    cv.quad([(x + 0.08 + tilt, ey, hz + 0.40), (x + 0.20 + tilt, ey, hz + 0.40),
             (x + 0.20 + tilt, ey, hz + 0.26), (x + 0.08 + tilt, ey, hz + 0.26)], EYE)
    # mouth: an "O" when shocked or climbing
    if pose in ("shock", "run", "climb"):
        cv.quad([(x - 0.09 + tilt, ey, hz + 0.20), (x + 0.09 + tilt, ey, hz + 0.20),
                 (x + 0.09 + tilt, ey, hz + 0.06), (x - 0.09 + tilt, ey, hz + 0.06)], MOUTH)
    else:
        cv.quad([(x - 0.12 + tilt, ey, hz + 0.17), (x + 0.12 + tilt, ey, hz + 0.17),
                 (x + 0.12 + tilt, ey, hz + 0.09), (x - 0.12 + tilt, ey, hz + 0.09)], MOUTH)
    # hair
    cv.cube(x - 0.32 + tilt, y - 0.28, hz + 0.50, 0.64, HAIR)
    cv.cube(x - 0.26 + tilt, y - 0.22, hz + 0.78, 0.52, HAIR)
    cv.cube(x - 0.30 + tilt, y - 0.30, hz + 0.22, 0.16, HAIR)          # a fringe at the side
    return x, y, z, pose


# ---------------------------------------------------------------- cast: Meena
def meena_state(t):
    """(x, y, mode)  mode: shock / walk / stand / lie / sit / talk"""
    if t < 5.2:
        return (MEENA[0], MEENA[1], "shock")
    if t < 13.5:
        p = smoothstep(5.2, 13.2, t)
        return (lerp(7.2, MEENA[0], p), lerp(9.9, MEENA[1], p), "walk")
    if t < 22.5:
        return (MEENA[0], MEENA[1], "stand")
    if t < 23.4:                                   # drops flat
        return (MEENA[0], MEENA[1], "lie")
    if t < 30.4:
        return (MEENA[0], MEENA[1], "lie")
    return (MEENA[0], MEENA[1], "talk")


def meena(cv, t):
    x, y, mode = meena_state(t)
    if mode == "lie":
        # flat on the ground, head to the right (+x) where the bear sniffs
        tremble = 0.012 * math.sin(t * 13.0)
        cv.cube(x - 0.95, y - 0.28, 1.0, 0.46, M_PAVA_D)                # feet end of the pavadai
        cv.cube(x - 0.50, y - 0.30, 1.0, 0.52, M_PAVA)                  # skirt
        cv.cube(x - 0.10, y - 0.30, 1.0, 0.50, M_PAVA)                  # blouse
        cv.cube(x + 0.02, y - 0.26, 1.30, 0.34, M_BLOUSE)               # shoulder
        cv.cube(x + 0.30, y - 0.26, 1.0, 0.56, SKIN)                    # head on the ground
        cv.cube(x + 0.34, y - 0.30, 1.42, 0.50, HAIR)                   # hair
        cv.cube(x + 0.86, y - 0.16, 1.04, 0.20, HAIR)                   # a plait trailing on the grass
        cv.cube(x + 0.80, y - 0.20, 1.00, 0.18, RIBBON)
        cv.cube(x - 0.60, y - 0.34, 1.30, 0.26, SKIN_D)                 # arms tucked in
        # closed eyes: two thin lines on the +y face
        ey = y + 0.30
        cv.quad([(x + 0.38, ey, 1.24), (x + 0.52, ey, 1.24), (x + 0.52, ey, 1.19), (x + 0.38, ey, 1.19)], EYE)
        cv.quad([(x + 0.60, ey, 1.24), (x + 0.74, ey, 1.24), (x + 0.74, ey, 1.19), (x + 0.60, ey, 1.19)], EYE)
        return
    if mode == "sit":
        p = smoothstep(30.4, 31.4, t)
        z = 1.0 + 0.55 * p
        cv.cube(x - 0.44, y - 0.32, 1.0, 0.86, M_PAVA)
        cv.cube(x - 0.40, y - 0.30, z + 0.10, 0.78, M_PAVA_D)
        cv.cube(x - 0.34, y - 0.28, z + 0.62, 0.70, M_BLOUSE)
        cv.cube(x - 0.30, y - 0.26, z + 1.02, 0.62, SKIN)
        cv.cube(x - 0.32, y - 0.28, z + 1.56, 0.64, HAIR)
        return
    z = 1.0 + 0.05 * math.sin(t * 2.6)
    sw = math.sin(t * 5.0) if mode == "walk" else 0.0
    # legs
    cv.cube(x - 0.26, y - 0.24 + 0.09 * sw, z, 0.22, SKIN_D)
    cv.cube(x + 0.04, y - 0.24 - 0.09 * sw, z, 0.22, SKIN_D)
    # pink pavadai (flared skirt)
    cv.cube(x - 0.40, y - 0.34, z + 0.14, 0.80, M_PAVA)
    cv.cube(x - 0.34, y - 0.30, z + 0.52, 0.68, M_PAVA_D)
    cv.cube(x - 0.32, y - 0.28, z + 0.84, 0.64, M_PAVA)
    # green blouse
    cv.cube(x - 0.30, y - 0.26, z + 1.16, 0.60, M_BLOUSE)
    cv.cube(x - 0.28, y - 0.24, z + 1.44, 0.56, M_BLOUSE_D)
    # arms
    if mode == "shock":
        cv.cube(x - 0.56, y - 0.18, z + 1.25, 0.22, M_BLOUSE_D)
        cv.cube(x - 0.60, y - 0.18, z + 1.58, 0.22, SKIN)
        cv.cube(x + 0.36, y - 0.18, z + 1.25, 0.22, M_BLOUSE_D)
        cv.cube(x + 0.40, y - 0.18, z + 1.58, 0.22, SKIN)
    elif mode == "stand":
        cv.cube(x - 0.54, y - 0.18, z + 1.10, 0.22, SKIN)
        cv.cube(x - 0.54, y - 0.18, z + 1.42, 0.22, M_BLOUSE_D)
        cv.cube(x + 0.34, y - 0.18, z + 1.10, 0.22, SKIN)
        cv.cube(x + 0.34, y - 0.18, z + 1.42, 0.22, M_BLOUSE_D)
    elif mode == "talk":
        wv = 0.14 * math.sin(t * 5.4)
        cv.cube(x - 0.54, y - 0.18, z + 1.10, 0.22, SKIN)
        cv.cube(x + 0.34 + 0.20, y - 0.18, z + 1.22 + wv, 0.22, M_BLOUSE_D)
        cv.cube(x + 0.52 + 0.26, y - 0.16, z + 1.38 + wv * 1.5, 0.20, SKIN)
    else:                                            # walk
        cv.cube(x - 0.54, y - 0.18 - 0.12 * sw, z + 1.10, 0.22, SKIN)
        cv.cube(x + 0.34, y - 0.18 + 0.12 * sw, z + 1.10, 0.22, SKIN)
    # head
    hz = z + 1.70
    cv.cube(x - 0.28, y - 0.26, hz, 0.58, SKIN)
    ey = y + 0.32
    cv.quad([(x - 0.20, ey, hz + 0.38), (x - 0.08, ey, hz + 0.38),
             (x - 0.08, ey, hz + 0.24), (x - 0.20, ey, hz + 0.24)], EYE)
    cv.quad([(x + 0.08, ey, hz + 0.38), (x + 0.20, ey, hz + 0.38),
             (x + 0.20, ey, hz + 0.24), (x + 0.08, ey, hz + 0.24)], EYE)
    # bindi
    cv.quad([(x - 0.04, ey, hz + 0.50), (x + 0.04, ey, hz + 0.50),
             (x + 0.04, ey, hz + 0.42), (x - 0.04, ey, hz + 0.42)], (200, 40, 60))
    # mouth
    if mode in ("shock", "stand"):
        cv.quad([(x - 0.08, ey, hz + 0.18), (x + 0.08, ey, hz + 0.18),
                 (x + 0.08, ey, hz + 0.05), (x - 0.08, ey, hz + 0.05)], MOUTH)
    else:
        cv.quad([(x - 0.10, ey, hz + 0.16), (x + 0.10, ey, hz + 0.16),
                 (x + 0.10, ey, hz + 0.09), (x - 0.10, ey, hz + 0.09)], MOUTH)
    # hair + two plaits with yellow ribbons
    cv.cube(x - 0.30, y - 0.28, hz + 0.48, 0.62, HAIR)
    cv.cube(x - 0.24, y - 0.22, hz + 0.74, 0.50, HAIR)
    pl = 0.05 * math.sin(t * 3.0)
    cv.cube(x - 0.52, y - 0.16, hz + 0.18 + pl, 0.18, HAIR)
    cv.cube(x - 0.54, y - 0.16, hz + 0.02 + pl, 0.16, RIBBON)
    cv.cube(x + 0.34, y - 0.16, hz + 0.18 - pl, 0.18, HAIR)
    cv.cube(x + 0.36, y - 0.16, hz + 0.02 - pl, 0.16, RIBBON)


# ---------------------------------------------------------------- cast: the bear
def bear_state(t):
    """None (hidden) or (x, y, dirx, diry, mode)"""
    if t < 5.2:
        return (9.4, 5.4, -0.28, 1.0, "roar")
    if t < 13.5:
        return None
    if t < 22.5:
        p = smoothstep(13.5, 22.5, t)
        return (lerp(9.2, 10.75, p), lerp(6.3, 7.95, p), -0.10, 1.0, "walk")
    if t < 29.5:
        return (10.75, 7.95, -0.90, 0.43, "sniff")
    if t < 33.4:
        p = smoothstep(29.5, 33.4, t)
        return (lerp(10.75, 11.4, p), lerp(7.95, 3.4, p), 0.30, -1.0, "walk")
    return None


def bear(cv, t):
    st = bear_state(t)
    if st is None:
        return None
    x, y, dx, dy, mode = st
    n = math.hypot(dx, dy) or 1.0
    dx, dy = dx / n, dy / n
    bob = 0.05 * math.sin(t * 2.2)
    z = 1.0 + bob
    # legs: four, alternating when walking
    ph = math.sin(t * 6.5) if mode == "walk" else 0.0
    for (ox, oy, sgn) in ((-0.42, -0.42, 1), (0.42, -0.42, -1), (-0.42, 0.42, -1), (0.42, 0.42, 1)):
        cv.cube(x + ox - 0.14, y + oy - 0.14, z, 0.28, BEAR_D)
        if ph * sgn > 0:
            cv.cube(x + ox - 0.14, y + oy - 0.14, z + 0.18, 0.28, BEAR)
    # body
    cv.cube(x - 0.56, y - 0.56, z + 0.34, 1.12, BEAR)
    cv.cube(x - 0.50, y - 0.50, z + 0.86, 1.00, BEAR_L)
    cv.cube(x - 0.56, y - 0.56, z + 0.34, 1.12, BEAR)      # belly band again for the round shape
    # head, set forward along the facing direction
    hx = x + dx * 0.90
    hy = y + dy * 0.90
    hz = z + 0.92
    if mode == "roar":
        hz += 0.22 + 0.04 * math.sin(t * 22.0)
        hx += 0.05 * math.sin(t * 18.0)
    elif mode == "sniff":
        hz -= 0.30 + 0.10 * math.sin(t * 4.2)
    cv.cube(hx - 0.40, hy - 0.40, hz, 0.80, BEAR)
    cv.cube(hx - 0.34, hy - 0.34, hz + 0.70, 0.68, BEAR_L)      # forehead
    cv.cube(hx - 0.46, hy - 0.46, hz + 0.76, 0.30, BEAR_D)      # left ear
    cv.cube(hx + 0.22, hy - 0.46, hz + 0.76, 0.30, BEAR_D)      # right ear
    # snout on the facing side (mostly +y)
    sx = hx + dx * 0.62
    sy = hy + dy * 0.62
    cv.cube(sx - 0.26, sy - 0.26, hz + 0.02, 0.52, SNOUT)
    cv.cube(sx - 0.12, sy - 0.12, hz + 0.30, 0.24, NOSE)
    # eyes
    ey = hy + 0.42
    cv.quad([(hx - 0.24, ey, hz + 0.50), (hx - 0.10, ey, hz + 0.50),
             (hx - 0.10, ey, hz + 0.36), (hx - 0.24, ey, hz + 0.36)], EYE)
    cv.quad([(hx + 0.10, ey, hz + 0.50), (hx + 0.24, ey, hz + 0.50),
             (hx + 0.24, ey, hz + 0.36), (hx + 0.10, ey, hz + 0.36)], EYE)
    # mouth: open when roaring, closed otherwise
    my = sy + 0.26
    if mode == "roar":
        cv.quad([(sx - 0.22, my, hz + 0.20), (sx + 0.22, my, hz + 0.20),
                 (sx + 0.22, my, hz - 0.06), (sx - 0.22, my, hz - 0.06)], (120, 30, 34))
        cv.quad([(sx - 0.16, my, hz + 0.20), (sx - 0.08, my, hz + 0.20),
                 (sx - 0.08, my, hz + 0.12), (sx - 0.16, my, hz + 0.12)], (250, 250, 250))
        cv.quad([(sx + 0.08, my, hz + 0.20), (sx + 0.16, my, hz + 0.20),
                 (sx + 0.16, my, hz + 0.12), (sx + 0.08, my, hz + 0.12)], (250, 250, 250))
    else:
        cv.quad([(sx - 0.16, my, hz + 0.14), (sx + 0.16, my, hz + 0.14),
                 (sx + 0.16, my, hz + 0.06), (sx - 0.16, my, hz + 0.06)], (110, 40, 44))
    # tail
    cv.cube(x - dx * 0.70 - 0.12, y - dy * 0.70 - 0.12, z + 0.62, 0.24, BEAR_D)
    return x, y, dx, dy, mode, hz, sx, sy


def roar_arcs(cv, t, sx, sy, hz, dx, dy):
    """three curved sound-wave arcs standing up in front of the roaring mouth"""
    base_z = hz + 0.34
    for k in range(3):
        r = 0.46 + 0.36 * k
        col = (255, 250, 232) if k != 1 else (250, 234, 190)

        def pt(rr, ang):
            return (sx + rr * math.cos(ang) * dx + 0.22,
                    sy + rr * math.cos(ang) * dy + 0.22,
                    base_z + rr * math.sin(ang) * 0.62)

        for a in range(-4, 5):
            a0, a1 = a * 0.26 - 0.14, a * 0.26 + 0.14
            cv.quad([pt(r, a0), pt(r, a1), pt(r - 0.16, a1), pt(r - 0.16, a0)], col)


# ---------------------------------------------------------------- fx
def dust(cv, t):
    """dust puffs: when Meena drops (23.4) and when Selvan lands (33.2)"""
    for (t0, cx, cy, n) in ((23.4, MEENA[0] - 0.3, MEENA[1] - 0.2, 7),
                            (33.2, CLIMB[0] - 0.2, CLIMB[1] - 0.1, 5)):
        dt = t - t0
        if not (0.0 <= dt < 0.8):
            continue
        for i in range(n):
            ang = i * (2 * math.pi / n)
            rr = 0.25 + 0.75 * dt
            cv.cube(cx + math.cos(ang) * rr, cy + math.sin(ang) * rr,
                    1.04 + 0.35 * dt * (1 - dt), 0.13,
                    (214, 190, 146))


def leaves(t):
    """drifting leaf voxels: (x, y, z, col)"""
    out = []
    for i in range(9):
        ph = (t * 0.16 + i * 0.13) % 1.0
        lx = 3.0 + (i * 1.31) % 8.0 + 0.8 * math.sin(t * 0.9 + i * 1.7)
        ly = 4.0 + (i * 0.93) % 7.0 + 0.5 * math.cos(t * 0.7 + i)
        lz = 5.0 - ph * 3.9
        out.append((lx, ly, lz, LEAF_L if i % 2 else (250, 196, 72)))
    return out


def sniff_puffs(cv, t, sx, sy, hz):
    for i in range(2):
        ph = (t * 1.1 + i * 0.5) % 1.0
        cv.cube(sx + 0.34 + 0.22 * i, sy + 0.22 + 0.10 * i, hz - 0.20 + ph * 0.45, 0.09, (240, 244, 252))


# ---------------------------------------------------------------- camera
def cam_at(t):
    """(u0, v0, zoom)"""
    keys = [
        (0.00, 0.30, 5.35, 4.15),
        (5.20, 0.25, 5.30, 4.18),
        (6.60, -0.75, 5.55, 4.30),
        (13.40, -0.60, 5.55, 4.28),
        (14.80, 0.20, 5.10, 4.05),
        (19.20, 0.35, 4.95, 4.00),
        (22.40, 0.15, 5.20, 4.10),
        (23.80, -0.05, 5.35, 4.30),
        (29.40, -0.05, 5.35, 4.30),
        (30.80, -0.20, 5.30, 4.15),
        (33.60, -0.35, 5.20, 4.00),
        (35.00, -0.35, 5.10, 3.90),
        (37.40, -0.10, -2.30, 2.70),
        (40.00, -0.10, -2.40, 2.68),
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

    # sun: climbs from the left to high on the right
    su = 0.05 + 0.80 * smoothstep(0.0, 32.0, t)
    sx = 40 + su * 270
    sy = 250 - 70 * smoothstep(0.0, 26.0, t)
    sfade = 1.0 - smoothstep(34.0, 37.0, t)
    if sfade > 0.02:
        skyc = sky_at(t)[min(H_F - 1, max(0, int(sy))), min(W_F - 1, max(0, int(sx)))]
        for r, c in ((30, (255, 236, 170)), (20, (255, 250, 222)), (12, (255, 255, 245))):
            cc = tuple(int(lerp(skyc[i], c[i], sfade)) for i in range(3))
            cv.d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=cc)

    # ground + soil cross-section
    for (x, y, z, s, c) in WORLD_SOIL:
        cv.cube(x, y, z, s, c)
    for (x, y, z, s, c) in WORLD_TILES:
        cv.cube(x, y, z, s, c)
    for (x, y, z, s, c) in WORLD_DECO:
        cv.cube(x, y, z, s, c)

    # far bushes behind everything
    for i, (bx, by, bsz) in enumerate(BUSHES):
        if bx + by < 7.0:
            bush(cv, bx, by, bsz, t, seed=i)

    # contact shadows
    cv.voxel_shadow(TREE[0] + 0.1, TREE[1] + 0.15, 1.35, 66)
    me = meena_state(t)
    cv.voxel_shadow(me[0] + 0.05, me[1] + 0.05, 0.62 if me[2] != "lie" else 0.75, 84,
                    sx=1.9 if me[2] == "lie" else 1.0)
    se = selv_pos(t)
    cv.voxel_shadow(se[0] + 0.05, se[1] + 0.05, 0.58, 80)
    bs = bear_state(t)
    if bs is not None:
        cv.voxel_shadow(bs[0] + 0.05, bs[1] + 0.05, 1.05, 92, sx=1.25)

    # the tree (with Selvan on it drawn right after the trunk)
    tree(cv, t)

    # mid/back order: draw by depth (x + y)
    items = []
    for i, (bx, by, bsz) in enumerate(BUSHES):
        if bx + by >= 7.0:
            items.append((bx + by, "bush", (bx, by, bsz, i)))
    items.append((se[0] + se[1], "selvan", None))
    items.append((me[0] + me[1], "meena", None))
    if bs is not None:
        items.append((bs[0] + bs[1], "bear", None))
    for (key, kind, arg) in sorted(items, key=lambda q: q[0]):
        if kind == "bush":
            bush(cv, arg[0], arg[1], arg[2], t, seed=arg[3])
        elif kind == "selvan":
            selvan(cv, t)
        elif kind == "meena":
            meena(cv, t)
        elif kind == "bear":
            r = bear(cv, t)
            if r is not None and r[4] == "roar":
                roar_arcs(cv, t, r[6], r[7], r[5], r[2], r[3])
            if r is not None and r[4] == "sniff":
                sniff_puffs(cv, t, r[6], r[7], r[5])

    dust(cv, t)
    for (lx, ly, lz, col) in leaves(t):
        cv.cube(lx, ly, lz, 0.15, col)

    birds(cv, t)

    arr = np.asarray(cv.img, np.float32)

    # warm sun bloom
    add_glow(arr, sx, sy, 70, (255, 226, 150), 0.30 * sfade)

    gr = np.random.default_rng(SEED + 7).normal(0, 1, (H_F, W_F)).astype(np.float32)
    arr = arr + gr[..., None] * 4.0
    thr = (BAYER4[(np.arange(H_F)[:, None] & 3), (np.arange(W_F)[None, :] & 3)] + 0.5) / 16.0
    step = 255.0 / 30.0
    arr = np.clip(np.floor(np.clip(arr, 0, 255) / step + thr[..., None]) * step, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), "RGB")
    return out.resize((W_F * UP, H_F * UP), Image.NEAREST)

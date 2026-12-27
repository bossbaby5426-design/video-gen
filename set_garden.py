#!/usr/bin/env python3
"""
set_garden.py - the "garden" voxel set for render_voxel.py (v3).

Village yard: a boy plants a mango seed, waters it, a mango tree grows.
2:1 isometric voxel diorama, 360x640 -> x3 NEAREST -> 1080x1920.
v3: proper hut (door, window, roof overhang), textured grass + tufts,
    per-face grain + contact AO, walking/digging/watering/look-up boy,
    natural tree growth, far hills, voxel shadows, golden-hour god rays.

    render(t)  -> PIL.Image (1080x1920), t = reference seconds (0..40)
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
GRASS = (94, 166, 72)
GRASS_D = (72, 136, 58)
GRASS_L = (124, 192, 90)
PATH = (188, 162, 112)
PATH_D = (164, 138, 94)
WALL = (196, 176, 138)
WALL_D = (140, 120, 92)
ROOF = (190, 96, 54)
ROOF_D = (136, 64, 38)
ROOF_L = (216, 132, 80)
WOOD = (126, 86, 48)
WOOD_D = (92, 60, 34)
LEAF = (64, 146, 60)
LEAF_D = (44, 110, 48)
LEAF_L = (118, 188, 78)
MANGO = (246, 198, 60)
MANGO_D = (206, 146, 34)
SKIN = (232, 172, 126)
SKIN_D = (198, 138, 100)
HAIR = (44, 32, 28)
SHIRT = (240, 140, 52)
SHORTS = (48, 88, 164)
SHORTS_D = (34, 62, 120)
FEET = (70, 48, 34)
POT = (196, 198, 204)
POT_D = (136, 140, 150)
SEEDC = (120, 84, 44)
WATER = (126, 196, 246)
SOIL = (98, 70, 44)
FLOWER = (250, 220, 90)
FLOWER_R = (240, 110, 120)
DOOR = (74, 48, 30)
WINDOW = (250, 226, 140)
HILL = (96, 140, 92)
HILL_D = (70, 110, 78)

# ---------------------------------------------------------------- world
N = 14
SPOT = (6.5, 6.5)              # where the seed is planted
BOY_START = (4.30, 7.80)
BOY_DIG = (5.55, 7.35)


def _world():
    """returns (low, high): low = ground + walls + props, high = roof (drawn later)"""
    rng = np.random.default_rng(SEED)
    low, high = [], []
    # grass ground (no checkerboard: per-tile noise)
    for x in range(N):
        for y in range(N):
            if (x == 3 or x == 4) and 4 <= y <= 13:
                c = PATH if (x * 3 + y) % 2 else PATH_D
            else:
                r = rng.random()
                c = GRASS_L if r > 0.93 else (GRASS_D if r < 0.10 else GRASS)
            low.append((x, y, 0, 1.0, c))
    # grass tufts
    for i in range(26):
        tx = rng.random() * (N - 0.6)
        ty = rng.random() * (N - 0.6)
        if (3 <= tx <= 5) or (tx > 4.6 and ty < 4.4) or (ty > 11.6):
            continue
        low.append((tx, ty, 1.0, 0.14, GRASS_L))
    # hut: 4x4 walls, 2 high, door on +y face, window on +x face
    for x in range(0, 4):
        for y in range(0, 4):
            if x in (0, 3) or y in (0, 3):
                low.append((x, y, 1, 1.0, WALL))
                low.append((x, y, 2, 1.0, WALL_D))
    # roof: overhang layer + two inner steps
    for x in range(-1, 5):
        for y in range(-1, 5):
            if 0 <= x <= 3 and 0 <= y <= 3:
                high.append((x, y, 3, 1.0, ROOF if (x + y) % 2 else ROOF_L))
            else:
                high.append((x, y, 3, 1.0, ROOF_D))
    for x in range(0, 3):
        for y in range(0, 3):
            high.append((x, y, 4, 1.0, ROOF_D))
    high.append((1, 1, 5, 1.0, ROOF_D))
    # low wall along the back-right edge
    for i in range(6, 13):
        low.append((i, 12, 0.0, 1.0, WALL))
        low.append((i, 12, 1.0, 1.0, WALL_D))
    # clay pots
    for (px, py) in ((4.7, 2.1), (5.5, 2.5), (5.0, 3.0)):
        low.append((px, py, 1.0, 0.55, POT))
        low.append((px + 0.05, py + 0.05, 1.5, 0.45, POT_D))
    # flowers
    for (fx, fy) in ((9.4, 3.6), (10.2, 4.3), (8.8, 9.6), (2.2, 8.4), (11.4, 7.2)):
        low.append((fx, fy, 1.0, 0.16, LEAF_D))
        low.append((fx - 0.06, fy - 0.06, 1.16, 0.28, FLOWER if fx < 9 else FLOWER_R))
    # bush
    for (bx, by) in ((11.0, 4.0), (11.6, 4.4), (12.1, 3.9)):
        low.append((bx, by, 0.0, 0.9, LEAF_D))
    return low, high


WORLD_LOW, WORLD_HIGH = _world()


# ---------------------------------------------------------------- drawing
class Canvas:
    def __init__(self, cam, sky):
        self.cam = cam
        self.img = Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8), "RGB")
        self.d = ImageDraw.Draw(self.img)

    def quad(self, pts_world, col):
        pts = [to_screen(proj(p), self.cam) for p in pts_world]
        self.d.polygon(pts, fill=col, outline=col)

    def cube(self, x, y, z, s, col, f_top=1.0, f_left=0.74, f_right=0.50):
        X1, Y1, Z1 = x + s, y + s, z + s
        g = 1.0 + (hsh(x, y, z) - 0.5) * 0.10          # per-cube grain
        self.quad([(x, y, Z1), (X1, y, Z1), (X1, Y1, Z1), (x, Y1, Z1)], shade(col, f_top * g))
        self.quad([(x, Y1, Z1), (X1, Y1, Z1), (X1, Y1, z), (x, Y1, z)], shade(col, f_left * g))
        self.quad([(X1, y, Z1), (X1, Y1, Z1), (X1, Y1, z), (X1, y, z)], shade(col, f_right * g))
        # contact AO: a thin dark band at the bottom of the two side faces
        hh = s * 0.16
        self.quad([(x, Y1 + 0.001, z + hh), (X1, Y1 + 0.001, z + hh), (X1, Y1 + 0.001, z), (x, Y1 + 0.001, z)],
                  shade(col, f_left * 0.70))
        self.quad([(X1 + 0.001, y, z + hh), (X1 + 0.001, Y1, z + hh), (X1 + 0.001, Y1, z), (X1 + 0.001, y, z)],
                  shade(col, f_right * 0.70))

    def voxel_shadow(self, x, y, r, strength=86, z=1.004, cell=0.5):
        """blocky shadow: a grid of dark ground cells inside a circle"""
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
                    dd.polygon(pts, fill=(10, 32, 20, strength))
        self.img = Image.alpha_composite(self.img.convert("RGBA"), lay).convert("RGB")
        self.d = ImageDraw.Draw(self.img)

    def rays(self, x, y, z, strength=26):
        """golden-hour god rays fanning down from a point (screen space)"""
        sx, sy = to_screen(proj((x, y, z)), self.cam)
        lay = Image.new("RGBA", (W_F, H_F), (0, 0, 0, 0))
        dd = ImageDraw.Draw(lay)
        for i in range(5):
            a0 = math.radians(102 + i * 17)
            a1 = a0 + math.radians(7)
            L = 320
            dd.polygon([(sx, sy),
                        (sx + math.cos(a0) * L, sy + math.sin(a0) * L),
                        (sx + math.cos(a1) * L, sy + math.sin(a1) * L)],
                       fill=(255, 232, 170, strength))
        self.img = Image.alpha_composite(self.img.convert("RGBA"), lay).convert("RGB")
        self.d = ImageDraw.Draw(self.img)


def sky_at(t):
    top = np.array([120, 176, 232], np.float32)
    bot = np.array([216, 238, 252], np.float32)
    if t < 13.5:
        u = smoothstep(0.0, 6.0, t)
        top = lerp(np.array([84, 108, 190], np.float32), top, u)
        bot = lerp(np.array([255, 198, 152], np.float32), bot, u)
    elif t > 24.0:
        u = smoothstep(24.0, 33.0, t)
        top = lerp(top, np.array([250, 178, 106], np.float32), u)
        bot = lerp(bot, np.array([255, 228, 178], np.float32), u)
    yy = np.linspace(0, 1, H_F, dtype=np.float32)[:, None]
    col = top + (bot - top) * np.clip(yy / 0.75, 0, 1)[..., None]
    return np.repeat(col, W_F, axis=1)


def clouds(cv, t):
    d = cv.d
    for i in range(5):
        cx = ((i * 83 + t * 4.0) % (W_F + 120)) - 60
        cy = 40 + (i * 53) % 110
        w = 44 + (i % 3) * 18
        for j in range(4):
            d.ellipse([cx - w + j * 14, cy - 12 + (j % 2) * 6,
                       cx - w + j * 14 + 46, cy + 14 + (j % 2) * 6],
                      fill=(255, 255, 255))


def cam_at(t):
    """(u0, v0, zoom): the subject sits in the lower 2/3, the top band stays sky"""
    bx, by = proj((SPOT[0] - 0.4, SPOT[1] + 0.3, 1.6))
    drop = 0.55
    keys = [
        (0.00, bx - 0.35, by + 0.30 - drop, 4.20),
        (5.20, bx - 0.30, by + 0.20 - drop, 4.40),
        (6.40, bx - 0.10, by - 0.25 - drop, 3.55),
        (13.40, bx - 0.10, by - 0.35 - drop, 3.60),
        (14.60, bx - 0.20, by + 0.10 - drop, 4.00),
        (22.40, bx - 0.20, by + 0.05 - drop, 4.15),
        (23.80, bx, by - 0.60 - drop, 3.10),
        (29.40, bx, by - 0.80 - drop, 3.00),
        (30.80, bx, by - 1.30 - drop, 2.70),
        (35.00, bx, by - 1.45 - drop, 2.60),
        (37.20, bx, by - 2.20 - drop, 2.40),
        (40.00, bx, by - 2.45 - drop, 2.30),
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


# ---------------------------------------------------------------- the boy
def boy_pos(t):
    if t < 5.2:
        return BOY_START, 0.0
    if t < 7.2:
        p = smoothstep(5.2, 7.2, t)
        return (lerp(BOY_START[0], BOY_DIG[0], p), lerp(BOY_START[1], BOY_DIG[1], p)), p
    if t < 30.0:
        return BOY_DIG, 1.0
    p = smoothstep(30.0, 32.0, t)
    return (lerp(BOY_DIG[0], BOY_DIG[0] - 0.95, p), lerp(BOY_DIG[1], BOY_DIG[1] + 0.65, p)), 1.0


def boy(cv, t):
    (x, y), _ = boy_pos(t)
    walking = 5.2 <= t < 7.2
    dig = 7.2 <= t < 13.5
    water = 13.5 <= t < 22.5
    look_up = t >= 30.0
    jump = max(0.0, math.sin((t - 28.4) * 6.0)) * 0.55 if 28.4 <= t < 29.6 else 0.0
    bob = 0.05 * math.sin(t * 2.6) if not walking else 0.06 * math.sin(t * 12.0)
    z = 1.0 + bob + jump
    # legs: alternate while walking
    swing = 0.13 * math.sin(t * 12.0) if walking else 0.0
    cv.cube(x - 0.42, y - 0.32, z + max(0.0, swing), 0.36, FEET)
    cv.cube(x + 0.06, y - 0.32, z + max(0.0, -swing), 0.36, FEET)
    cv.cube(x - 0.42, y - 0.30, z + 0.34 + max(0.0, swing), 0.38, SHORTS_D)
    cv.cube(x + 0.04, y - 0.30, z + 0.34 + max(0.0, -swing), 0.38, SHORTS_D)
    cv.cube(x - 0.46, y - 0.34, z + 0.70, 0.92, SHORTS)
    cv.cube(x - 0.46, y - 0.34, z + 1.28, 0.92, SHIRT)
    # head (tips up when he looks at the tree)
    hz = z + 2.06 + (0.14 if look_up else 0.0)
    cv.cube(x - 0.40, y - 0.30, hz, 0.80, SKIN)
    cv.cube(x - 0.45, y - 0.35, hz + 0.60, 0.90, HAIR)
    ey = y + 0.31
    ez = hz + (0.50 if look_up else 0.42)
    cv.quad([(x - 0.26, ey, ez), (x - 0.12, ey, ez), (x - 0.12, ey, ez - 0.16), (x - 0.26, ey, ez - 0.16)], (40, 30, 30))
    cv.quad([(x + 0.10, ey, ez), (x + 0.24, ey, ez), (x + 0.24, ey, ez - 0.16), (x + 0.10, ey, ez - 0.16)], (40, 30, 30))
    cv.quad([(x - 0.14, ey, hz + 0.22), (x + 0.14, ey, hz + 0.22),
             (x + 0.14, ey, hz + 0.12), (x - 0.14, ey, hz + 0.12)], (120, 60, 50))
    # arms
    if dig:
        sw = 0.5 + 0.5 * math.sin((t - 7.2) * 5.4)
        cv.cube(x + 0.46, y - 0.22, z + 0.60 + 0.44 * sw, 0.26, SKIN_D)
        cv.cube(x + 0.50, y - 0.12, z + 0.18 + 0.44 * sw, 0.20, WOOD)
    elif water:
        cv.cube(x + 0.46, y - 0.22, z + 1.22, 0.26, SKIN_D)
        cv.cube(x + 0.52, y - 0.30, z + 1.42, 0.44, POT)
    elif walking:
        cv.cube(x + 0.46, y - 0.22, z + 0.70 + 0.10 * math.sin(t * 12.0), 0.26, SKIN_D)
    else:
        cv.cube(x + 0.46, y - 0.22, z + 0.72, 0.26, SKIN_D)
    cv.cube(x - 0.72, y - 0.22, z + 0.72, 0.26, SKIN_D)
    # the seed in his hand before he plants it
    if t < 9.6:
        cv.cube(x + 0.52, y - 0.34, z + 0.98, 0.26, SEEDC)


# ---------------------------------------------------------------- the tree
_LEAF_PTS = [(-1.6, -0.9, 0.0), (-0.6, -1.0, 0.0), (0.4, -0.9, 0.0), (1.2, -0.6, 0.0),
             (-1.5, 0.1, 0.0), (-0.5, 0.2, 0.0), (0.5, 0.1, 0.0), (1.3, 0.3, 0.0),
             (-1.2, 1.0, 0.0), (-0.2, 1.1, 0.0), (0.8, 1.0, 0.0),
             (-1.2, -0.4, 0.9), (-0.1, -0.5, 1.0), (0.9, -0.3, 0.85),
             (-0.8, 0.6, 0.95), (0.4, 0.6, 0.95),
             (-0.6, 0.0, 1.7), (0.5, 0.1, 1.5), (-0.1, -0.2, 2.2)]
# growth order: centre-out (sorted by distance from the trunk top)
_ORDER = sorted(range(len(_LEAF_PTS)),
                key=lambda i: _LEAF_PTS[i][0] ** 2 + _LEAF_PTS[i][1] ** 2 + (_LEAF_PTS[i][2] * 0.6) ** 2)


def tree(cv, t, x, y, z=1.0):
    if t < 19.0:
        return
    if t < 22.5:
        h = 0.35 + 0.9 * smoothstep(19.0, 22.5, t)
        cv.cube(x - 0.10, y - 0.10, z, 0.20, LEAF_D)
        cv.cube(x - 0.06, y - 0.06, z + 0.3, 0.16, LEAF)
        return
    g = smoothstep(22.5, 29.5, t)
    h = 0.9 + 3.6 * g
    w = 0.30 + 0.16 * g
    for k in range(int(h / 1.0) + 1):
        cv.cube(x - w, y - w, z + k * 0.95, 2 * w, WOOD if k % 2 else WOOD_D)
    top = z + h
    if g > 0.45:
        cv.cube(x - 1.1, y - 0.2, top - 1.1, 0.55, WOOD_D)
        cv.cube(x + 0.5, y - 0.6, top - 1.4, 0.5, WOOD_D)
    n_leaf = int(round(len(_LEAF_PTS) * smoothstep(23.0, 30.5, t)))
    for i in _ORDER[:n_leaf]:
        lx, ly, lz = _LEAF_PTS[i]
        col = LEAF if i % 3 else LEAF_L
        cv.cube(x + lx, y + ly, top - 0.6 + lz, 1.0, col)
    if t > 30.5:
        for i, (mx, my) in enumerate(((-1.05, 0.1), (0.15, -0.75), (0.8, 0.45), (-0.35, 0.95), (0.35, 0.2))):
            cv.cube(x + mx, y + my, top - 0.75, 0.34, MANGO if i % 2 else MANGO_D)
    for i in range(7):
        ph = (t * 0.55 + i * 0.37) % 1.0
        lx = x - 0.7 + (i * 0.31) % 1.5 + 0.25 * math.sin(t * 1.4 + i)
        ly = y - 0.4 + (i * 0.23) % 1.0
        cv.cube(lx, ly, top + 0.4 - ph * (h + 0.4), 0.14, LEAF_L)


# ---------------------------------------------------------------- fx
def birds(cv, t):
    for i in range(5):
        ph = (t * 0.20 + i * 0.21) % 1.0
        bx = -3.0 + ph * 16.0
        by = 1.5 + i * 1.5
        bz = 8.5 + 0.8 * math.sin(t * 0.9 + i)
        flap = 0.26 * math.sin(t * 9.0 + i * 1.3)
        cv.cube(bx, by, bz, 0.24, (56, 56, 72))
        cv.cube(bx + 0.24, by, bz + flap, 0.17, (88, 88, 108))
        cv.cube(bx - 0.20, by, bz + flap, 0.17, (88, 88, 108))


def water_drops(cv, t):
    if not (14.0 <= t < 22.4):
        return
    for i in range(16):
        ph = ((t - 14.0) * 1.25 + i * 0.07) % 1.0
        x = SPOT[0] + 0.40 + 0.26 * math.sin(t * 3.0 + i * 1.7)
        y = SPOT[1] - 0.30 + 0.22 * math.cos(t * 2.4 + i)
        z = 2.35 - ph * 1.40
        cv.cube(x, y, z, 0.11, WATER)


def hole_and_seed(cv, t):
    if t < 6.2:
        return
    cv.quad([(SPOT[0] - 0.44, SPOT[1] - 0.44, 1.01), (SPOT[0] + 0.44, SPOT[1] - 0.44, 1.01),
             (SPOT[0] + 0.44, SPOT[1] + 0.44, 1.01), (SPOT[0] - 0.44, SPOT[1] + 0.44, 1.01)], SOIL)
    if 9.6 <= t < 12.2:
        p = smoothstep(9.6, 11.4, t)
        cv.cube(SPOT[0] - 0.17, SPOT[1] - 0.17, 2.5 - 1.35 * p, 0.34, SEEDC)
    if t >= 12.2:
        cv.cube(SPOT[0] - 0.34, SPOT[1] - 0.34, 0.98, 0.68, SOIL)


def dirt_puffs(cv, t):
    if not (7.4 <= t < 13.2):
        return
    for i in range(12):
        ph = ((t - 7.4) * 0.9 + i * 0.11) % 1.0
        ang = i * 0.63
        r = 0.2 + 0.55 * ph
        cv.cube(SPOT[0] + math.cos(ang) * r, SPOT[1] + math.sin(ang) * r,
                1.15 + 0.65 * math.sin(ph * math.pi), 0.15, (138, 102, 64))


def dust(cv, t):
    if t < 24.0:
        return
    for i in range(14):
        ph = (t * 0.09 + i * 0.137) % 1.0
        x = SPOT[0] - 2.0 + (i * 0.71) % 4.0
        y = SPOT[1] - 2.0 + (i * 0.53) % 4.0
        z = 1.5 + ph * 4.5 + 0.4 * math.sin(t + i)
        cv.cube(x, y, z, 0.09, (255, 236, 176))


def render(t, seed=0):
    cam = cam_at(t)
    sky = sky_at(t)
    cv = Canvas(cam, sky)
    clouds(cv, t)

    # sun
    su = -4.0 + 12.0 * smoothstep(0.0, 26.0, t)
    sv = -9.5 - 3.0 * math.sin(smoothstep(0.0, 26.0, t) * math.pi)
    sx, sy = to_screen((su, sv), cam)
    for r, c in ((34, (255, 236, 170)), (22, (255, 250, 222)), (14, (255, 255, 245))):
        cv.d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=c)

    # ground + walls + props
    for (x, y, z, s, c) in WORLD_LOW:
        cv.cube(x, y, z, s, c)

    # hut door (on the +y wall face) and window (on the +x wall face)
    cv.quad([(1.10, 4.01, 2.0), (1.90, 4.01, 2.0), (1.90, 4.01, 1.0), (1.10, 4.01, 1.0)], DOOR)
    cv.quad([(1.20, 4.02, 2.55), (1.80, 4.02, 2.55), (1.80, 4.02, 2.05), (1.20, 4.02, 2.05)], WINDOW)
    cv.quad([(4.01, 1.15, 2.6), (4.01, 1.85, 2.6), (4.01, 1.85, 2.05), (4.01, 1.15, 2.05)], WINDOW)

    # roof
    for (x, y, z, s, c) in WORLD_HIGH:
        cv.cube(x, y, z, s, c)

    # shadows (voxel-shaped)
    (bx, by), _ = boy_pos(t)
    cv.voxel_shadow(bx + 0.1, by + 0.1, 0.85, 92)
    if t >= 22.5:
        cv.voxel_shadow(SPOT[0] + 0.25, SPOT[1] + 0.25, 1.4 + 1.0 * smoothstep(22.5, 29.5, t), 92)
    cv.voxel_shadow(1.9, 1.9, 2.6, 70)          # the hut's contact shadow

    hole_and_seed(cv, t)
    dirt_puffs(cv, t)
    water_drops(cv, t)
    tree(cv, t, SPOT[0], SPOT[1])
    boy(cv, t)
    birds(cv, t)
    dust(cv, t)
    if t > 26.0:
        cv.rays(SPOT[0] - 0.2, SPOT[1] - 0.2, 6.6, 24)

    arr = np.asarray(cv.img, np.float32)
    # fine grain
    gr = np.random.default_rng(SEED + 7).normal(0, 1, (H_F, W_F)).astype(np.float32)
    arr = arr + gr[..., None] * 4.5
    thr = (BAYER4[(np.arange(H_F)[:, None] & 3), (np.arange(W_F)[None, :] & 3)] + 0.5) / 16.0
    step = 255.0 / 30.0
    arr = np.clip(np.floor(np.clip(arr, 0, 255) / step + thr[..., None]) * step, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), "RGB")
    out = out.resize((W_F * UP, H_F * UP), Image.NEAREST)
    return out

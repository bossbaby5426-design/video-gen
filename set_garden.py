#!/usr/bin/env python3
"""
set_garden.py - the "garden" voxel set for render_voxel.py (v2).

A village yard in daylight: a boy plants a mango seed, waters it, and a mango
tree grows through the story. 2:1 isometric voxel diorama, 360x640 -> x3 NEAREST
-> 1080x1920. Sun shadows, clouds, birds, dust, day cycle.

    render(t)  -> PIL.Image (1080x1920), t = reference seconds (0..40 timeline)
"""
import math

import numpy as np
from PIL import Image, ImageDraw

W_F, H_F, UP = 360, 640, 3
S = 9.0
FPS = 30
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


# ---------------------------------------------------------------- palette
GRASS = (92, 164, 70)
GRASS_D = (70, 134, 56)
GRASS_L = (122, 190, 88)
DIRT = (138, 102, 64)
PATH = (186, 160, 110)
PATH_D = (160, 134, 92)
WALL = (176, 152, 116)
WALL_D = (124, 102, 78)
ROOF = (188, 96, 54)
ROOF_D = (134, 64, 38)
ROOF_L = (214, 130, 78)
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
SHIRT_D = (198, 104, 34)
SHORTS = (48, 88, 164)
SHORTS_D = (34, 62, 120)
FEET = (70, 48, 34)
POT = (196, 198, 204)
POT_D = (136, 140, 150)
SEED = (120, 84, 44)
WATER = (126, 196, 246)
SOIL = (98, 70, 44)
FLOWER = (250, 220, 90)
FLOWER_R = (240, 110, 120)
CLOUD = (255, 255, 255)

# ---------------------------------------------------------------- world
N = 14
SPOT = (6.5, 6.5)            # where the seed is planted
BOY = (4.25, 7.75)           # where the boy stands


def world_cubes():
    """static yard: grass ground, a path, a hut, a low wall, pots, flowers, bush"""
    out = []
    for x in range(N):
        for y in range(N):
            if (x == 3 or x == 4) and 4 <= y <= 13:
                c = PATH if (x + y) % 2 else PATH_D
            elif (x + y) % 5 == 0:
                c = GRASS_D
            else:
                c = GRASS
            out.append((x, y, 0, 1.0, c))
    # hut (back-left corner) with a doorway and a two-step roof
    for x in range(0, 4):
        for y in range(0, 4):
            if x in (0, 3) or y in (0, 3):
                if not (x == 1 and y == 0):
                    out.append((x, y, 1, 1.0, WALL))
                    out.append((x, y, 2, 1.0, WALL_D))
    for x in range(-1, 5):
        for y in range(-1, 5):
            if 0 <= x <= 3 and 0 <= y <= 3:
                out.append((x, y, 3, 1.0, ROOF if (x + y) % 2 else ROOF_L))
    for x in range(0, 3):
        for y in range(0, 3):
            out.append((x, y, 4, 1.0, ROOF_D))
    out.append((1, 1, 5, 1.0, ROOF_D))
    # low wall along the back-right edge
    for i in range(6, 13):
        out.append((i, 12, 0.0, 1.0, WALL))
        out.append((i, 12, 1.0, 1.0, WALL_D))
    # clay pots by the hut
    for (px, py) in ((4.6, 2.2), (5.4, 2.6), (4.9, 3.1)):
        out.append((px, py, 1.0, 0.55, POT))
        out.append((px + 0.05, py + 0.05, 1.5, 0.45, POT_D))
    # flowers
    for (fx, fy) in ((9.4, 3.6), (10.2, 4.3), (8.8, 9.6), (2.2, 8.4), (11.4, 7.2)):
        out.append((fx, fy, 1.0, 0.16, LEAF_D))
        out.append((fx - 0.06, fy - 0.06, 1.16, 0.28, FLOWER if fx < 9 else FLOWER_R))
    # a bush
    for (bx, by) in ((11.0, 4.0), (11.6, 4.4), (12.1, 3.9)):
        out.append((bx, by, 0.0, 0.9, LEAF_D))
    return out


WORLD = world_cubes()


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
        self.quad([(x, y, Z1), (X1, y, Z1), (X1, Y1, Z1), (x, Y1, Z1)], shade(col, f_top))
        self.quad([(x, Y1, Z1), (X1, Y1, Z1), (X1, Y1, z), (x, Y1, z)], shade(col, f_left))
        self.quad([(X1, y, Z1), (X1, Y1, Z1), (X1, Y1, z), (X1, y, z)], shade(col, f_right))

    def shadow(self, x, y, r, strength=105, z=1.0):
        """soft ground shadow ellipse (alpha overlay)"""
        pts = []
        for i in range(28):
            a = 2 * math.pi * i / 28
            pts.append(to_screen(proj((x + r * math.cos(a), y + r * math.sin(a), z)), self.cam))
        lay = Image.new("RGBA", (W_F, H_F), (0, 0, 0, 0))
        ImageDraw.Draw(lay).polygon(pts, fill=(12, 34, 22, strength))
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
    """soft voxel clouds drifting across the sky"""
    d = cv.d
    for i in range(5):
        cx = ((i * 83 + t * 4.0) % (W_F + 120)) - 60
        cy = 46 + (i * 53) % 120
        w = 46 + (i % 3) * 18
        for j in range(4):
            d.ellipse([cx - w + j * 14, cy - 12 + (j % 2) * 6,
                       cx - w + j * 14 + 46, cy + 14 + (j % 2) * 6],
                      fill=(255, 255, 255))


def cam_at(t):
    """(u0, v0, zoom) keyframes - the boy / tree fill the 9:16 frame"""
    bx, by = proj((SPOT[0] - 0.4, SPOT[1] + 0.3, 1.6))
    keys = [
        (0.00, bx - 0.35, by + 0.30, 4.30),
        (5.20, bx - 0.30, by + 0.20, 4.60),
        (6.40, bx - 0.10, by - 0.25, 3.60),
        (13.40, bx - 0.10, by - 0.35, 3.70),
        (14.60, bx - 0.20, by + 0.10, 4.10),
        (22.40, bx - 0.20, by + 0.05, 4.30),
        (23.80, bx, by - 0.60, 3.20),
        (29.40, bx, by - 0.80, 3.10),
        (30.80, bx, by - 1.30, 2.80),
        (35.00, bx, by - 1.45, 2.70),
        (37.20, bx, by - 2.30, 2.45),
        (40.00, bx, by - 2.55, 2.35),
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
def boy(cv, t, x, y, z=1.0):
    dig = 5.2 <= t < 13.5
    water = 13.5 <= t < 22.5
    bob = 0.05 * math.sin(t * 2.6)
    z = z + bob
    cv.cube(x - 0.42, y - 0.32, z, 0.36, FEET)
    cv.cube(x + 0.06, y - 0.32, z, 0.36, FEET)
    cv.cube(x - 0.42, y - 0.30, z + 0.34, 0.38, SHORTS_D)
    cv.cube(x + 0.04, y - 0.30, z + 0.34, 0.38, SHORTS_D)
    cv.cube(x - 0.46, y - 0.34, z + 0.70, 0.92, SHORTS)
    cv.cube(x - 0.46, y - 0.34, z + 1.28, 0.92, SHIRT)
    cv.cube(x - 0.40, y - 0.30, z + 2.06, 0.80, SKIN)
    cv.cube(x - 0.45, y - 0.35, z + 2.66, 0.90, HAIR)
    # face (left face = +y)
    cv.quad([(x - 0.26, y + 0.31, z + 2.54), (x - 0.12, y + 0.31, z + 2.54),
             (x - 0.12, y + 0.31, z + 2.38), (x - 0.26, y + 0.31, z + 2.38)], (40, 30, 30))
    cv.quad([(x + 0.10, y + 0.31, z + 2.54), (x + 0.24, y + 0.31, z + 2.54),
             (x + 0.24, y + 0.31, z + 2.38), (x + 0.10, y + 0.31, z + 2.38)], (40, 30, 30))
    cv.quad([(x - 0.14, y + 0.31, z + 2.26), (x + 0.14, y + 0.31, z + 2.26),
             (x + 0.14, y + 0.31, z + 2.16), (x - 0.14, y + 0.31, z + 2.16)], (120, 60, 50))
    # right arm
    if dig:
        sw = 0.5 + 0.5 * math.sin((t - 5.2) * 5.2)
        cv.cube(x + 0.46, y - 0.22, z + 0.60 + 0.42 * sw, 0.26, SKIN_D)
        cv.cube(x + 0.50, y - 0.12, z + 0.20 + 0.42 * sw, 0.20, WOOD)
    elif water:
        cv.cube(x + 0.46, y - 0.22, z + 1.22, 0.26, SKIN_D)
        cv.cube(x + 0.52, y - 0.30, z + 1.42, 0.44, POT)
    else:
        cv.cube(x + 0.46, y - 0.22, z + 0.72, 0.26, SKIN_D)
    cv.cube(x - 0.72, y - 0.22, z + 0.72, 0.26, SKIN_D)


# ---------------------------------------------------------------- the tree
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
    # a couple of branches
    if g > 0.45:
        cv.cube(x - 1.1, y - 0.2, top - 1.1, 0.55, WOOD_D)
        cv.cube(x + 0.5, y - 0.6, top - 1.4, 0.5, WOOD_D)
    leaf_pts = [(-1.6, -0.9, 0.0), (-0.6, -1.0, 0.0), (0.4, -0.9, 0.0), (1.2, -0.6, 0.0),
                (-1.5, 0.1, 0.0), (-0.5, 0.2, 0.0), (0.5, 0.1, 0.0), (1.3, 0.3, 0.0),
                (-1.2, 1.0, 0.0), (-0.2, 1.1, 0.0), (0.8, 1.0, 0.0),
                (-1.2, -0.4, 0.9), (-0.1, -0.5, 1.0), (0.9, -0.3, 0.85),
                (-0.8, 0.6, 0.95), (0.4, 0.6, 0.95),
                (-0.6, 0.0, 1.7), (0.5, 0.1, 1.5), (-0.1, -0.2, 2.2)]
    n_leaf = int(round(len(leaf_pts) * smoothstep(24.0, 30.5, t)))
    for i, (lx, ly, lz) in enumerate(leaf_pts[:n_leaf]):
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
    if not (13.8 <= t < 22.4):
        return
    for i in range(16):
        ph = ((t - 13.8) * 1.25 + i * 0.07) % 1.0
        x = SPOT[0] + 0.40 + 0.26 * math.sin(t * 3.0 + i * 1.7)
        y = SPOT[1] - 0.30 + 0.22 * math.cos(t * 2.4 + i)
        z = 2.35 - ph * 1.40
        cv.cube(x, y, z, 0.11, WATER)


def hole_and_seed(cv, t):
    if t < 6.0:
        return
    cv.quad([(SPOT[0] - 0.44, SPOT[1] - 0.44, 1.01), (SPOT[0] + 0.44, SPOT[1] - 0.44, 1.01),
             (SPOT[0] + 0.44, SPOT[1] + 0.44, 1.01), (SPOT[0] - 0.44, SPOT[1] + 0.44, 1.01)], SOIL)
    if 9.6 <= t < 12.2:
        p = smoothstep(9.6, 11.4, t)
        cv.cube(SPOT[0] - 0.17, SPOT[1] - 0.17, 2.5 - 1.35 * p, 0.34, SEED)
    if t >= 12.2:
        cv.cube(SPOT[0] - 0.34, SPOT[1] - 0.34, 0.98, 0.68, SOIL)


def dirt_puffs(cv, t):
    if not (6.2 <= t < 12.6):
        return
    for i in range(12):
        ph = ((t - 6.2) * 0.9 + i * 0.11) % 1.0
        ang = i * 0.63
        r = 0.2 + 0.55 * ph
        cv.cube(SPOT[0] + math.cos(ang) * r, SPOT[1] + math.sin(ang) * r,
                1.15 + 0.65 * math.sin(ph * math.pi), 0.15, DIRT)


def dust(cv, t):
    """little golden dust motes in the light"""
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

    # sun (fixed pixel size, glow)
    su = -4.0 + 12.0 * smoothstep(0.0, 26.0, t)
    sv = -9.5 - 3.0 * math.sin(smoothstep(0.0, 26.0, t) * math.pi)
    sx, sy = to_screen((su, sv), cam)
    for r, c in ((34, (255, 236, 170)), (22, (255, 250, 222)), (14, (255, 255, 245))):
        cv.d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=c)

    # ground + static world
    for (x, y, z, s, c) in WORLD:
        cv.cube(x, y, z, s, c)

    # ground shadows: the boy and (when big enough) the tree
    cv.shadow(BOY[0] + 0.15, BOY[1] + 0.15, 0.95, 105)
    if t >= 22.5:
        cv.shadow(SPOT[0] + 0.25, SPOT[1] + 0.25, 1.5 + 1.1 * smoothstep(22.5, 29.5, t), 78)

    hole_and_seed(cv, t)
    dirt_puffs(cv, t)
    water_drops(cv, t)
    tree(cv, t, SPOT[0], SPOT[1])
    boy(cv, t, BOY[0], BOY[1])
    birds(cv, t)
    dust(cv, t)

    arr = np.asarray(cv.img, np.float32)
    thr = (BAYER4[(np.arange(H_F)[:, None] & 3), (np.arange(W_F)[None, :] & 3)] + 0.5) / 16.0
    step = 255.0 / 30.0
    arr = np.clip(np.floor(arr / step + thr[..., None]) * step, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), "RGB")
    out = out.resize((W_F * UP, H_F * UP), Image.NEAREST)
    return out

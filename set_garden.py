#!/usr/bin/env python3
"""
set_garden.py - the "garden" voxel set for render_voxel.py.

A different scene from the well shaft: a village yard in daylight, a boy who
plants a seed, waters it, and a mango tree that grows through the story.
2:1 isometric voxel diorama, 360x640 drawn -> x3 NEAREST -> 1080x1920.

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
GRASS = (86, 156, 66)
GRASS_D = (64, 128, 52)
DIRT = (138, 102, 64)
PATH = (176, 152, 104)
WALL = (168, 146, 112)
WALL_D = (120, 100, 76)
ROOF = (176, 96, 58)
ROOF_D = (128, 66, 40)
WOOD = (122, 84, 48)
LEAF = (62, 140, 58)
LEAF_D = (44, 108, 46)
LEAF_L = (110, 178, 74)
MANGO = (244, 196, 60)
MANGO_D = (206, 146, 34)
SKIN = (228, 168, 124)
SKIN_D = (196, 136, 98)
HAIR = (44, 32, 28)
SHIRT = (240, 140, 52)
SHIRT_D = (196, 104, 34)
SHORTS = (48, 88, 164)
SHORTS_D = (34, 62, 120)
POT = (188, 190, 196)
POT_D = (130, 134, 144)
SEED = (120, 84, 44)
WATER = (120, 190, 240)
SOIL = (96, 70, 44)

# ---------------------------------------------------------------- world
N = 14
SPOT = (6.5, 6.5)          # where the seed is planted


def world_cubes():
    """static yard: grass ground, a path, a hut, a low wall, a bush"""
    out = []               # (x, y, z, size, colour, tone)
    for x in range(N):
        for y in range(N):
            if (x == 3 or x == 4) and 5 <= y <= 13:
                c = PATH
            elif (x + y) % 5 == 0:
                c = GRASS_D
            else:
                c = GRASS
            out.append((x, y, 0, 1.0, c, 0))
    # hut (back-left corner)
    for x in range(0, 4):
        for y in range(0, 4):
            if x in (0, 3) or y in (0, 3):
                out.append((x, y, 1, 1.0, WALL, 0))
                if not (x == 1 and y == 0):          # doorway gap
                    out.append((x, y, 2, 1.0, WALL_D, 0))
    for x in range(-1, 5):
        for y in range(-1, 5):
            if 0 <= x <= 3 and 0 <= y <= 3:
                out.append((x, y, 3, 1.0, ROOF, 0))
    for x in range(0, 3):
        for y in range(0, 3):
            out.append((x, y, 4, 1.0, ROOF_D, 0))
    out.append((1, 1, 5, 1.0, ROOF_D, 0))
    # low wall along the back-right edge
    for i in range(6, 13):
        out.append((i, 12, 0.0, 1.0, WALL, 0))
        out.append((i, 12, 1.0, 1.0, WALL_D, 0))
    # a small bush
    for (bx, by) in ((11, 4), (11.6, 4.4), (12.1, 3.9)):
        out.append((bx, by, 0.0, 0.9, LEAF_D, 0))
    return out


WORLD = world_cubes()


# ---------------------------------------------------------------- drawing
class Canvas:
    def __init__(self, cam, sky):
        self.cam = cam
        self.img = Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8), "RGB")
        self.d = ImageDraw.Draw(self.img)
        self.k = S * cam[2]
        self.u0, self.v0 = cam[0], cam[1]

    def quad(self, pts_world, col):
        pts = [to_screen(proj(p), self.cam) for p in pts_world]
        self.d.polygon(pts, fill=col, outline=col)

    def cube(self, x, y, z, s, col, f_top=1.0, f_left=0.72, f_right=0.46):
        X1, Y1, Z1 = x + s, y + s, z + s
        # top, left(+y), right(+x) faces of an isometric cube
        self.quad([(x, y, Z1), (X1, y, Z1), (X1, Y1, Z1), (x, Y1, Z1)], shade(col, f_top))
        self.quad([(x, Y1, Z1), (X1, Y1, Z1), (X1, Y1, z), (x, Y1, z)], shade(col, f_left))
        self.quad([(X1, y, Z1), (X1, Y1, Z1), (X1, Y1, z), (X1, y, z)], shade(col, f_right))


def sky_at(t):
    """dawn -> day -> golden -> dusk through the 40 s reference timeline"""
    top = np.array([120, 176, 232], np.float32)
    bot = np.array([214, 236, 250], np.float32)
    if t < 13.5:
        u = smoothstep(0.0, 6.0, t)
        top = lerp(np.array([86, 110, 190], np.float32), top, u)
        bot = lerp(np.array([255, 196, 150], np.float32), bot, u)
    elif t > 24.0:
        u = smoothstep(24.0, 33.0, t)
        top = lerp(top, np.array([250, 176, 104], np.float32), u)
        bot = lerp(bot, np.array([255, 226, 176], np.float32), u)
    yy = np.linspace(0, 1, H_F, dtype=np.float32)[:, None]
    col = top + (bot - top) * np.clip(yy / 0.75, 0, 1)[..., None]
    return np.repeat(col, W_F, axis=1)


def cam_at(t):
    """(u0, v0, zoom) keyframes; focus on the boy / the seed spot"""
    bx, by = proj((SPOT[0] - 0.7, SPOT[1] + 0.1, 1.4))
    keys = [
        (0.00, bx - 0.3, by - 0.1, 2.45),
        (5.20, bx - 0.3, by - 0.1, 2.75),
        (6.40, bx, by - 1.4, 1.55),
        (13.40, bx, by - 1.4, 1.60),
        (14.60, bx - 0.2, by - 0.1, 2.30),
        (22.40, bx - 0.2, by - 0.1, 2.50),
        (23.80, bx, by - 1.5, 1.75),
        (29.40, bx, by - 1.7, 1.70),
        (30.80, bx, by - 2.4, 1.55),
        (35.00, bx, by - 2.6, 1.50),
        (37.20, bx, by - 3.6, 1.35),
        (40.00, bx, by - 4.0, 1.28),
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
    """blocky boy: legs, shorts, shirt, head, hair; arm moves with the beat"""
    dig = 5.2 <= t < 13.5
    water = 13.5 <= t < 22.5
    bob = 0.04 * math.sin(t * 2.6)
    z = z + bob
    # legs
    cv.cube(x - 0.42, y - 0.30, z, 0.38, SHORTS_D)
    cv.cube(x + 0.04, y - 0.30, z, 0.38, SHORTS_D)
    # shorts / shirt / head
    cv.cube(x - 0.46, y - 0.34, z + 0.55, 0.92, SHORTS)
    cv.cube(x - 0.46, y - 0.34, z + 1.15, 0.92, SHIRT)
    cv.cube(x - 0.40, y - 0.30, z + 1.95, 0.80, SKIN)
    cv.cube(x - 0.44, y - 0.34, z + 2.55, 0.88, HAIR)
    # eyes on the left face (+y)
    cv.quad([(x - 0.24, y + 0.34, z + 2.42), (x - 0.10, y + 0.34, z + 2.42),
             (x - 0.10, y + 0.34, z + 2.28), (x - 0.24, y + 0.34, z + 2.28)], (40, 30, 30))
    cv.quad([(x + 0.10, y + 0.34, z + 2.42), (x + 0.24, y + 0.34, z + 2.42),
             (x + 0.24, y + 0.34, z + 2.28), (x + 0.10, y + 0.34, z + 2.28)], (40, 30, 30))
    # right arm (towards the viewer's right)
    if dig:
        sw = 0.5 + 0.5 * math.sin((t - 5.2) * 5.2)
        cv.cube(x + 0.46, y - 0.22, z + 0.55 + 0.35 * sw, 0.26, SKIN_D)
        cv.cube(x + 0.50, y - 0.10, z + 0.25 + 0.35 * sw, 0.20, WOOD)      # spade handle
    elif water:
        cv.cube(x + 0.46, y - 0.22, z + 1.15, 0.26, SKIN_D)
        cv.cube(x + 0.52, y - 0.30, z + 1.35, 0.42, POT)                    # watering pot
    else:
        cv.cube(x + 0.46, y - 0.22, z + 0.70, 0.26, SKIN_D)
    # left arm
    cv.cube(x - 0.72, y - 0.22, z + 0.70, 0.26, SKIN_D)


# ---------------------------------------------------------------- the tree
def tree(cv, t, x, y, z=1.0):
    """grows with time: nothing -> sprout -> sapling -> full mango tree"""
    if t < 19.0:
        return
    if t < 22.5:
        h = 0.35 + 0.9 * smoothstep(19.0, 22.5, t)
        cv.cube(x - 0.10, y - 0.10, z, 0.20, LEAF_D)
        cv.cube(x - 0.06, y - 0.06, z + 0.3, 0.16, LEAF)
        return
    g = smoothstep(22.5, 29.5, t)
    h = 0.8 + 3.4 * g
    w = 0.30 + 0.14 * g
    cv.cube(x - w, y - w, z, 2 * w, WOOD)                      # trunk
    if h > 1.4:
        cv.cube(x - w, y - w, z + 1.1, 2 * w, WOOD)
    if h > 2.2:
        cv.cube(x - w, y - w, z + 2.0, 2 * w, WOOD)
    if h > 2.8:
        cv.cube(x - w, y - w, z + 2.8, 2 * w, WOOD)
    if h > 3.4:
        cv.cube(x - w, y - w, z + 3.5, 2 * w, WOOD)
    # canopy: a cluster of leaf cubes that fills in as the tree grows
    top = z + h
    leaf_pts = [(-1.5, -0.8, 0.0), (-0.5, -0.9, 0.0), (0.5, -0.8, 0.0),
                (-1.4, 0.2, 0.0), (-0.4, 0.3, 0.0), (0.6, 0.2, 0.0),
                (-1.0, 1.0, 0.0), (0.1, 1.0, 0.0), (0.9, 0.9, 0.0),
                (-1.1, -0.3, 0.8), (0.0, -0.4, 0.9), (0.8, -0.2, 0.75),
                (-0.7, 0.5, 0.85), (0.3, 0.5, 0.85), (-0.4, 0.0, 1.5), (0.5, 0.1, 1.35)]
    n_leaf = int(round(len(leaf_pts) * smoothstep(24.0, 30.5, t)))
    for i, (lx, ly, lz) in enumerate(leaf_pts[:n_leaf]):
        col = LEAF if i % 3 else LEAF_L
        cv.cube(x + lx, y + ly, top - 0.5 + lz, 1.0, col)
    # mangoes
    if t > 30.5:
        for i, (mx, my) in enumerate(((-1.0, 0.1), (0.1, -0.7), (0.75, 0.5), (-0.4, 0.9))):
            cv.cube(x + mx, y + my, top - 0.55, 0.36, MANGO)
    # a few falling leaves
    for i in range(6):
        ph = (t * 0.55 + i * 0.37) % 1.0
        lx = x - 0.6 + (i * 0.31) % 1.4 + 0.25 * math.sin(t * 1.4 + i)
        ly = y - 0.4 + (i * 0.23) % 1.0
        cv.cube(lx, ly, top + 0.4 - ph * (h + 0.4), 0.14, LEAF_L)


# ---------------------------------------------------------------- fx
def birds(cv, t):
    """little voxel birds crossing the sky"""
    for i in range(4):
        ph = (t * 0.20 + i * 0.23) % 1.0
        bx = -3.0 + ph * 16.0
        by = 2.0 + i * 1.6
        bz = 8.5 + 0.8 * math.sin(t * 0.9 + i)
        flap = 0.25 * math.sin(t * 9.0 + i * 1.3)
        cv.cube(bx, by, bz, 0.22, (60, 60, 76))
        cv.cube(bx + 0.22, by, bz + flap, 0.16, (90, 90, 110))
        cv.cube(bx - 0.20, by, bz + flap, 0.16, (90, 90, 110))


def water_drops(cv, t):
    """drops falling from the pot onto the seed spot while he waters it"""
    if not (13.8 <= t < 22.4):
        return
    for i in range(14):
        ph = ((t - 13.8) * 1.25 + i * 0.07) % 1.0
        x = SPOT[0] + 0.45 + 0.25 * math.sin(t * 3.0 + i * 1.7)
        y = SPOT[1] - 0.30 + 0.20 * math.cos(t * 2.4 + i)
        z = 2.25 - ph * 1.35
        cv.cube(x, y, z, 0.10, WATER)


def hole_and_seed(cv, t):
    """dug hole + the seed going in"""
    if t < 6.0:
        return
    # dark soil hole on the ground
    cv.quad([(SPOT[0] - 0.42, SPOT[1] - 0.42, 1.01), (SPOT[0] + 0.42, SPOT[1] - 0.42, 1.01),
             (SPOT[0] + 0.42, SPOT[1] + 0.42, 1.01), (SPOT[0] - 0.42, SPOT[1] + 0.42, 1.01)], SOIL)
    if 9.6 <= t < 12.2:                      # the seed falls in
        p = smoothstep(9.6, 11.4, t)
        cv.cube(SPOT[0] - 0.16, SPOT[1] - 0.16, 2.4 - 1.3 * p, 0.32, SEED)
    if t >= 12.2:                            # soil covers it
        cv.cube(SPOT[0] - 0.40, SPOT[1] - 0.40, 0.98, 0.80, SOIL)


def dirt_puffs(cv, t):
    """little soil chips flying while he digs"""
    if not (6.2 <= t < 12.6):
        return
    for i in range(10):
        ph = ((t - 6.2) * 0.9 + i * 0.11) % 1.0
        ang = i * 0.63
        r = 0.2 + 0.5 * ph
        cv.cube(SPOT[0] + math.cos(ang) * r, SPOT[1] + math.sin(ang) * r,
                1.15 + 0.6 * math.sin(ph * math.pi), 0.14, DIRT)


def render(t, seed=0):
    cam = cam_at(t)
    sky = sky_at(t)
    cv = Canvas(cam, sky)

    # sun / glow
    su = -4.0 + 12.0 * smoothstep(0.0, 26.0, t)
    sv = -9.0 - 3.0 * math.sin(smoothstep(0.0, 26.0, t) * math.pi)
    sx, sy = to_screen((su, sv), cam)
    glow = Image.new("RGB", (W_F, H_F), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, c in ((26, (255, 232, 150)), (15, (255, 248, 210))):
        gd.ellipse([sx - r * cam[2] * 0.5, sy - r * cam[2] * 0.5,
                    sx + r * cam[2] * 0.5, sy + r * cam[2] * 0.5], fill=c)
    cv.img = Image.fromarray(np.clip(np.asarray(cv.img, np.float32) * 0.75 + np.asarray(glow, np.float32) * 0.75, 0, 255).astype(np.uint8), "RGB")
    cv.d = ImageDraw.Draw(cv.img)

    # ground + static world (painter: by x+y then z)
    for (x, y, z, s, c, _tone) in WORLD:
        cv.cube(x, y, z, s, c)

    hole_and_seed(cv, t)
    dirt_puffs(cv, t)
    water_drops(cv, t)

    # the boy (behind the tree when the tree is tall)
    tree(cv, t, SPOT[0], SPOT[1])
    boy(cv, t, SPOT[0] - 2.25, SPOT[1] + 1.25)
    birds(cv, t)

    arr = np.asarray(cv.img, np.float32)
    # dither + upscale (same look as the well set)
    thr = (BAYER4[(np.arange(H_F)[:, None] & 3), (np.arange(W_F)[None, :] & 3)] + 0.5) / 16.0
    step = 255.0 / 30.0
    arr = np.clip(np.floor(arr / step + thr[..., None]) * step, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), "RGB")
    out = out.resize((W_F * UP, H_F * UP), Image.NEAREST)
    return out

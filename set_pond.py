#!/usr/bin/env python3
"""
set_pond.py - the "pond" voxel set for render_voxel.py (v1).

A sunlit Tamil village pond diorama: a square pond cut into a grassy bank,
reeds and lotus pads on the water, a stone rock in the middle, a white crane
who promises the fish a bigger pond, and a crab on the bank who asks to come
along.  The crane eats the fish one by one on the rock - until the crab sees
the bones.

2:1 isometric voxel diorama, 360x640 -> x3 NEAREST -> 1080x1920.

    render(t) -> PIL.Image (1080x1920), t = reference seconds (0..40)

Timeline (reference seconds):
  0.0 -  5.2  hook      the fish vanish one by one; the crab points at the water
  5.2 - 13.5  setup     the crane promises a bigger pond; the fish gather
 13.5 - 22.5  turn      the crane lifts the fish out and eats them on the rock
 22.5 - 29.5  climax    the crab asks to come too; the crane bends its neck down
 29.5 - 35.0  payoff    the crab pinches the crane's neck; the crane flies off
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


# ---------------------------------------------------------------- palette (bright village daylight)
GRASS = (126, 178, 92)
GRASS_D = (104, 154, 74)
GRASS_L = (152, 200, 112)
SOIL = (128, 92, 62)
SOIL_D = (104, 72, 48)
SAND = (214, 196, 150)
SAND_D = (188, 168, 126)
WATER = (70, 152, 216)
WATER_D = (46, 116, 184)
WATER_L = (142, 208, 246)
FOAM = (228, 246, 255)
STONE = (168, 168, 176)
STONE_D = (130, 130, 140)
STONE_L = (200, 200, 208)
REED = (120, 162, 88)
REED_D = (92, 128, 66)
CATTAIL = (146, 96, 56)
PAD = (94, 168, 98)
PAD_D = (72, 140, 80)
LOTUS = (250, 152, 192)
LOTUS_D = (222, 110, 162)
LOTUS_Y = (252, 226, 130)

# the crane
CR_W = (250, 250, 246)
CR_G = (212, 220, 236)
CR_GD = (176, 186, 208)
CR_BEAK = (250, 168, 60)
CR_BEAK_D = (214, 130, 40)
CR_LEG = (238, 150, 72)
CR_BLACK = (52, 52, 64)
CR_EYE = (26, 26, 32)

# the crab
CB = (232, 86, 62)
CB_D = (188, 60, 44)
CB_L = (248, 132, 98)
CB_BELLY = (250, 204, 164)
CB_EYE = (26, 24, 28)

# the fish
FISH = (146, 206, 244)
FISH_D = (96, 164, 214)
FISH_BELLY = (226, 244, 255)

WHITE = (250, 250, 250)
BONE = (238, 238, 228)
BONE_D = (196, 196, 186)

# ---------------------------------------------------------------- world
N = 10
WATER_TILES = [(x, y) for x in range(2, 6) for y in range(2, 6)]
WATER_SET = set(WATER_TILES)
WATER_Z = 0.30
TOP_Z = 1.0

# characters / props, floor coords (x, y)
CRANE_HOME = (5.02, 4.42)      # standing in the water, right side of the pond
CRANE_EDGE = (4.30, 5.05)      # shallow water at the pond edge, next to the crab
ROCK = (4.86, 3.18)            # the stone rock in the pond
CRAB = (3.20, 6.35)            # on the bank, front-centre of the pond
CRAB_SLAB = (3.02, 6.18)       # the stone slab the crab stands on


def _world():
    rng = np.random.default_rng(SEED)
    land = []
    for x in range(N):
        for y in range(N):
            if (x, y) in WATER_SET:
                continue
            near = any((x + dx, y + dy) in WATER_SET for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if near:
                c = SAND if rng.random() > 0.35 else SAND_D
            else:
                q = rng.random()
                c = GRASS_L if q > 0.82 else (GRASS_D if q < 0.26 else GRASS)
            land.append((x, y, c))
    return land


WORLD_LAND = _world()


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
                    dd.polygon(pts, fill=(30, 44, 40, strength))
        self.img = Image.alpha_composite(self.img.convert("RGBA"), lay).convert("RGB")
        self.d = ImageDraw.Draw(self.img)


# ---------------------------------------------------------------- sky
def sky_at(t):
    top = np.array([96, 164, 236], np.float32)
    bot = np.array([218, 240, 252], np.float32)
    if t < 8.0:                                    # early morning, warming to full day
        u = smoothstep(0.0, 8.0, t)
        top = lerp(np.array([118, 156, 214], np.float32), top, u)
        bot = lerp(np.array([255, 228, 200], np.float32), bot, u)
    if t > 32.0:                                   # open sky for the end card
        u = smoothstep(32.0, 38.0, t)
        bot = lerp(bot, np.array([230, 246, 255], np.float32), u)
    yy = np.linspace(0, 1, H_F, dtype=np.float32)[:, None]
    col = top + (bot - top) * np.clip(yy / 0.85, 0, 1)[..., None]
    return np.repeat(col, W_F, axis=1)


def clouds(cv, t):
    d = cv.d
    for i in range(4):
        cx = ((i * 97 + t * 2.2) % (W_F + 170)) - 85
        cy = 22 + (i * 31) % 58
        w = 34 + (i % 3) * 12
        for j in range(4):
            d.ellipse([cx - w + j * 13, cy - 11 + (j % 2) * 5,
                       cx - w + j * 13 + 44, cy + 13 + (j % 2) * 5], fill=(255, 255, 255))


def birds(cv, t):
    if t < 30.0:
        return
    d = cv.d
    for i in range(3):
        bx = 40 + i * 46 + (t - 30.0) * 16
        by = 74 + i * 14 + 5 * math.sin(t * 2.0 + i)
        if bx > W_F + 20:
            continue
        for sgn in (-1, 1):
            d.line([bx, by, bx + sgn * 7, by - 5], fill=(90, 104, 128), width=2)


# ---------------------------------------------------------------- ground
def draw_ground(cv, t):
    items = []
    for (x, y, c) in WORLD_LAND:
        items.append((x + y, 0, 'land', x, y, c))
    for (x, y) in WATER_TILES:
        items.append((x + y, 1, 'water', x, y, None))
    items.sort(key=lambda q: (q[0], q[1]))
    for (_, _, kind, x, y, c) in items:
        if kind == 'land':
            cv.cube(x, y, -2.6, 2.6, SOIL_D if ((x + y) % 2) else SOIL)
            cv.cube(x, y, 0.0, 0.72, SOIL if ((x + y) % 2) else SOIL_D)
            cv.cube(x, y, 0.72, 0.28, c)
        else:
            draw_water_tile(cv, t, x, y)


def draw_water_tile(cv, t, x, y):
    ph = math.sin(x * 0.85 + y * 0.6 + t * 1.9)
    if ph > 0.35:
        c = tuple(int(lerp(WATER[i], WATER_L[i], 0.50)) for i in range(3))
    elif ph < -0.35:
        c = WATER_D
    else:
        c = WATER
    cv.quad([(x, y, WATER_Z), (x + 1, y, WATER_Z), (x + 1, y + 1, WATER_Z), (x, y + 1, WATER_Z)], c)
    # a small drifting sparkle strip on some tiles
    if (x * 3 + y * 5) % 4 == 0:
        off = (t * 0.7 + x * 0.4) % 1.0
        fx = x + 0.15 + 0.5 * off
        cv.quad([(fx, y + 0.42, WATER_Z + 0.01), (fx + 0.26, y + 0.42, WATER_Z + 0.01),
                 (fx + 0.26, y + 0.50, WATER_Z + 0.01), (fx, y + 0.50, WATER_Z + 0.01)],
                shade(FOAM, 0.94))


# ---------------------------------------------------------------- props
def reeds(cv, t, x, y, n=3, h=1.5, seed=0):
    for i in range(n):
        sx = x + i * 0.24
        sy = y + (i % 2) * 0.20
        sway = 0.12 * math.sin(t * 1.7 + i * 0.8 + seed)
        for k in range(5):
            cv.cube(sx + sway * k * 0.22, sy, TOP_Z + k * 0.17, 0.17, REED_D if k % 2 else REED)
        cv.cube(sx + sway * 1.1, sy - 0.01, TOP_Z + 0.85, 0.17, CATTAIL)


def lotus_pad(cv, t, x, y, s=0.62, flower=True):
    bob = 0.015 * math.sin(t * 1.5 + x * 2.0)
    cv.quad([(x, y, WATER_Z + 0.02 + bob), (x + s, y, WATER_Z + 0.02 + bob),
             (x + s, y + s, WATER_Z + 0.02 + bob), (x, y + s, WATER_Z + 0.02 + bob)], PAD)
    cv.quad([(x + s * 0.15, y + s * 0.15, WATER_Z + 0.03 + bob), (x + s * 0.85, y + s * 0.15, WATER_Z + 0.03 + bob),
             (x + s * 0.85, y + s * 0.85, WATER_Z + 0.03 + bob), (x + s * 0.15, y + s * 0.85, WATER_Z + 0.03 + bob)],
            PAD_D)
    if flower:
        cx, cy = x + s * 0.30, y + s * 0.26
        cv.cube(cx, cy, WATER_Z + 0.10 + bob, 0.20, LOTUS)
        cv.cube(cx + 0.05, cy + 0.05, WATER_Z + 0.28 + bob, 0.14, LOTUS_D)
        cv.cube(cx + 0.09, cy + 0.09, WATER_Z + 0.40 + bob, 0.09, LOTUS_Y)


def rock(cv, t, x, y):
    """the stone rock in the pond, where the crane eats"""
    cv.cube(x - 0.20, y - 0.18, WATER_Z - 0.10, 1.05, STONE_D)
    cv.cube(x - 0.10, y - 0.10, WATER_Z + 0.20, 0.85, STONE)
    cv.cube(x + 0.02, y + 0.00, WATER_Z + 0.55, 0.62, STONE_L)
    cv.cube(x + 0.16, y + 0.12, WATER_Z + 0.80, 0.36, STONE)
    cv.cube(x - 0.42, y - 0.40, WATER_Z + 0.05, 0.42, STONE)
    cv.cube(x + 0.62, y + 0.42, WATER_Z + 0.05, 0.40, STONE_D)


def fish_bones(cv, t, x, y, z, k=1):
    """little white fish bones on the rock"""
    for i in range(k):
        bx = x + 0.10 + i * 0.30
        by = y + 0.14 + i * 0.20
        bz = z + 0.02 + i * 0.06
        cv.cube(bx, by, bz, 0.10, BONE)                       # spine start
        cv.cube(bx + 0.14, by, bz, 0.10, BONE)
        cv.cube(bx + 0.28, by, bz, 0.10, BONE)
        for j in range(2):
            cv.cube(bx + 0.06 + j * 0.16, by - 0.10, bz, 0.07, BONE_D)   # ribs
            cv.cube(bx + 0.06 + j * 0.16, by + 0.13, bz, 0.07, BONE_D)
        cv.cube(bx - 0.14, by, bz + 0.02, 0.10, BONE)         # tail


def slab(cv, t, x, y):
    """flat stone slab on the bank where the crab sits"""
    cv.cube(x, y, TOP_Z, 0.16, STONE_L)
    cv.cube(x + 0.18, y + 0.18, TOP_Z + 0.16, 0.12, STONE)


def bank_stones(cv, t):
    for (x, y, s) in ((7.4, 4.6, 0.42), (8.1, 5.1, 0.30), (0.6, 3.4, 0.36), (1.0, 2.4, 0.28)):
        cv.cube(x, y, TOP_Z, s, STONE if (x + y) % 2 else STONE_D)


# ---------------------------------------------------------------- the fish
FISH_POS = [
    (3.05, 4.35, 0.0),
    (4.30, 5.05, 1.7),
    (3.55, 2.75, 3.1),
    (5.35, 2.85, 4.4),
]


def fish_count(t):
    """how many fish are still in the pond"""
    n = 4
    if t >= 16.6:
        n -= 1
    if t >= 20.8:
        n -= 1
    return max(0, n)


def fish_one(cv, t, x, y, ph, s=1.0, z=None):
    zz = WATER_Z + 0.06 if z is None else z
    bob = 0.05 * math.sin(t * 2.4 + ph)
    cv.cube(x, y, zz + bob, 0.34 * s, FISH)
    cv.cube(x + 0.24 * s, y + 0.03, zz + bob + 0.02, 0.20 * s, FISH_D)
    cv.cube(x + 0.42 * s, y + 0.06, zz + bob - 0.01, 0.16 * s, FISH_D)      # tail
    cv.quad([(x + 0.06, y + 0.24, zz + bob + 0.20 * s), (x + 0.22, y + 0.24, zz + bob + 0.20 * s),
             (x + 0.22, y + 0.24, zz + bob + 0.08 * s), (x + 0.06, y + 0.24, zz + bob + 0.08 * s)],
            FISH_BELLY)
    cv.quad([(x + 0.10, y + 0.20, zz + bob + 0.26 * s), (x + 0.17, y + 0.20, zz + bob + 0.26 * s),
             (x + 0.17, y + 0.20, zz + bob + 0.16 * s), (x + 0.10, y + 0.20, zz + bob + 0.16 * s)], CB_EYE)


def draw_fish(cv, t):
    n = fish_count(t)
    for i in range(n):
        x, y, ph = FISH_POS[i]
        dx = 0.16 * math.sin(t * 0.9 + ph)
        dy = 0.12 * math.cos(t * 0.7 + ph * 1.3)
        fish_one(cv, t, x + dx, y + dy, ph)


def water_ring(cv, t, x, y, t0, dur=1.5, r0=0.18, r1=0.95):
    dt = t - t0
    if not (0.0 <= dt < dur):
        return
    a = max(0.0, 1.0 - dt / dur)
    col = tuple(int(lerp(WATER[i], FOAM[i], a)) for i in range(3))
    r = lerp(r0, r1, dt / dur)
    zz = WATER_Z + 0.04
    w = 0.11
    cv.quad([(x - r, y - r, zz), (x + r, y - r, zz), (x + r, y - r + w, zz), (x - r, y - r + w, zz)], col)
    cv.quad([(x - r, y + r - w, zz), (x + r, y + r - w, zz), (x + r, y + r, zz), (x - r, y + r, zz)], col)
    cv.quad([(x - r, y - r, zz), (x - r + w, y - r, zz), (x - r + w, y + r, zz), (x - r, y + r, zz)], col)
    cv.quad([(x + r - w, y - r, zz), (x + r, y - r, zz), (x + r, y + r, zz), (x + r - w, y + r, zz)], col)


def draw_rings(cv, t):
    # a fish vanishes at 1.0 s (the hook), then two more are taken at the rock
    water_ring(cv, t, FISH_POS[0][0] + 0.2, FISH_POS[0][1] + 0.1, 0.95, 1.6, 0.16, 0.95)
    water_ring(cv, t, FISH_POS[1][0] + 0.2, FISH_POS[1][1] + 0.1, 14.6, 1.4, 0.14, 0.70)
    water_ring(cv, t, FISH_POS[2][0] + 0.2, FISH_POS[2][1] + 0.1, 18.9, 1.4, 0.14, 0.70)


# ---------------------------------------------------------------- the crane
def _bez(p0, p1, p2, s):
    a = (1 - s) ** 2
    b = 2 * (1 - s) * s
    c = s * s
    return (a * p0[0] + b * p1[0] + c * p2[0],
            a * p0[1] + b * p1[1] + c * p2[1],
            a * p0[2] + b * p1[2] + c * p2[2])


def crane_state(t):
    hx, hy = CRANE_HOME
    ex, ey = CRANE_EDGE
    z0 = WATER_Z
    s = dict(x=hx, y=hy, z=z0, open=0.0, flap=0.0, walk=0.0, fly=0.0,
             head=(hx + 0.05, hy + 0.08, z0 + 3.15))
    if t < 22.5:
        s['x'], s['y'] = hx, hy
        s['head'] = (hx + 0.05 + 0.06 * math.sin(t * 1.4), hy + 0.08,
                     z0 + 3.15 + 0.07 * math.sin(t * 2.0))
        if 5.2 <= t < 13.5:                      # talking: beak opens, head nods
            s['open'] = 0.5 + 0.5 * math.sin((t - 5.2) * 9.5)
            s['head'] = (hx + 0.05, hy + 0.08 + 0.05 * math.sin((t - 5.2) * 3.4),
                         z0 + 3.15 + 0.14 * math.sin((t - 5.2) * 3.4))
        if 13.5 <= t < 22.5:                     # dipping the beak to the water
            dip = max(smoothstep(13.9, 15.0, t) * (1.0 - smoothstep(16.0, 16.9, t)),
                      smoothstep(18.2, 19.3, t) * (1.0 - smoothstep(20.2, 21.1, t)))
            s['head'] = (hx + 0.05 + 0.05 * dip, hy + 0.08 + 0.80 * dip,
                         z0 + 3.15 - 2.55 * dip)
            s['open'] = 0.9 * dip
    elif t < 24.7:                               # walks to the pond edge
        p = smoothstep(22.5, 24.7, t)
        s['x'] = lerp(hx, ex, p)
        s['y'] = lerp(hy, ey, p)
        s['walk'] = p
        s['head'] = (s['x'] + 0.05, s['y'] + 0.08, z0 + 3.15 + 0.06 * math.sin(t * 9.0))
    else:
        s['x'], s['y'] = ex, ey
        if t < 29.5:                             # bends the neck down towards the crab
            d = smoothstep(24.9, 26.6, t)
            s['head'] = (lerp(ex + 0.05, ex + 0.02, d), lerp(ey + 0.08, ey + 0.85, d),
                         lerp(z0 + 3.15, z0 + 1.22, d))
            s['open'] = 0.30 * d
        elif t < 30.35:                          # the pinch: the neck jerks back
            k = smoothstep(29.55, 29.95, t)
            s['head'] = (ex + 0.02 - 0.42 * k, ey + 0.85 - 0.40 * k, z0 + 1.30 + 0.72 * k)
            s['open'] = 1.0
        elif t < 31.3:                           # rearing back, wings out
            k = smoothstep(30.35, 31.0, t)
            s['head'] = (ex - 0.40 - 0.14 * k, ey + 0.45 - 0.24 * k, z0 + 2.02 + 0.70 * k)
            s['open'] = 1.0
        else:                                    # flaps up and flies away
            k = smoothstep(31.3, 34.4, t)
            s['x'] = lerp(ex, ex + 6.6, k)
            s['y'] = lerp(ey, ey - 5.6, k)
            s['z'] = z0 + 5.6 * k
            s['fly'] = k
            s['head'] = (s['x'] + 0.05, s['y'] + 0.08, s['z'] + 2.95)
            s['flap'] = math.sin((t - 31.3) * 13.0)
            s['open'] = 1.0
    return s


def crane(cv, t):
    st = crane_state(t)
    x, y, z0 = st['x'], st['y'], st['z']
    bob = 0.04 * math.sin(t * 2.2) if st['fly'] == 0 else 0.0
    # ---- legs: two thin orange legs
    for lx in (-0.22, 0.06):
        cv.cube(x + lx, y - 0.02, z0, 0.13, CR_LEG)
        cv.cube(x + lx, y - 0.02, z0 + 0.36, 0.13, CR_LEG)
        cv.cube(x + lx, y - 0.02, z0 + 0.72, 0.13, shade(CR_LEG, 0.88))
    bz = z0 + 1.02 + bob
    # ---- body
    cv.cube(x - 0.42, y - 0.30, bz, 0.84, CR_W)
    cv.cube(x - 0.30, y - 0.22, bz + 0.62, 0.60, CR_W)
    cv.cube(x - 0.66, y - 0.26, bz + 0.06, 0.28, CR_G)             # tail
    cv.cube(x - 0.80, y - 0.26, bz + 0.18, 0.20, CR_BLACK)         # black tail tip
    yf = y + 0.542
    cv.quad([(x - 0.34, yf, bz + 0.72), (x + 0.18, yf, bz + 0.72),
             (x + 0.18, yf, bz + 0.28), (x - 0.34, yf, bz + 0.28)], CR_G)      # folded wing
    cv.quad([(x - 0.34, yf, bz + 0.28), (x - 0.06, yf, bz + 0.28),
             (x - 0.06, yf, bz + 0.04), (x - 0.34, yf, bz + 0.04)], CR_BLACK)
    if st['fly'] > 0.05:                                            # flapping wings
        fl = 0.55 * st['flap']
        cv.cube(x - 0.34, y - 0.82, bz + 0.38 + fl, 0.52, CR_G)
        cv.cube(x + 0.18, y - 0.82, bz + 0.38 - fl, 0.52, CR_W)
    # ---- neck: a bezier from the shoulders to the head
    base = (x + 0.05, y + 0.02, bz + 0.78)
    hd = st['head']
    ctrl = ((base[0] + hd[0]) * 0.5 + 0.04, (base[1] + hd[1]) * 0.5 - 0.03,
            max(base[2], hd[2]) + 0.30)
    for i in range(1, 9):
        p = _bez(base, ctrl, hd, i / 8.0)
        cv.cube(p[0] - 0.11, p[1] - 0.11, p[2] - 0.11, 0.22, CR_W if i % 2 else CR_G)
    # ---- head
    hx, hy, hz = hd[0] - 0.18, hd[1] - 0.18, hd[2] - 0.18
    cv.cube(hx, hy, hz, 0.36, CR_W)
    cv.cube(hx + 0.06, hy + 0.06, hz + 0.34, 0.14, CR_G)           # crown tuft
    ey = hy + 0.365
    cv.quad([(hx + 0.14, ey, hz + 0.26), (hx + 0.26, ey, hz + 0.26),
             (hx + 0.26, ey, hz + 0.14), (hx + 0.14, ey, hz + 0.14)], CR_EYE)
    bo = st['open']
    cv.cube(hx + 0.10, hy + 0.36, hz + 0.13 + 0.06 * bo, 0.15, CR_BEAK)
    cv.cube(hx + 0.11, hy + 0.50, hz + 0.14 + 0.06 * bo, 0.11, CR_BEAK)
    cv.cube(hx + 0.11, hy + 0.36, hz + 0.01 - 0.17 * bo, 0.13, CR_BEAK_D)
    cv.cube(hx + 0.12, hy + 0.50, hz + 0.02 - 0.17 * bo, 0.09, CR_BEAK_D)


def crane_beak_tip(t):
    st = crane_state(t)
    hd = st['head']
    return (hd[0] + 0.02, hd[1] + 0.62, hd[2] + 0.06)


# ---------------------------------------------------------------- the crab
def crab_state(t):
    s = dict(claw_l=0.0, claw_r=0.0, reach=0.0, jump=0.0, talk=0.0)
    if t < 5.2:                                   # hook: points at the water
        s['claw_r'] = 0.75 + 0.10 * math.sin(t * 6.0)
        s['claw_l'] = 0.25
    elif t < 13.5:                                # listening, small sway
        s['claw_l'] = 0.20 + 0.06 * math.sin(t * 2.2)
        s['claw_r'] = 0.18 + 0.06 * math.sin(t * 2.2 + 1.0)
    elif t < 22.5:                                # watching, worried
        s['claw_l'] = 0.30 + 0.08 * math.sin(t * 3.0)
        s['claw_r'] = 0.28 + 0.08 * math.sin(t * 3.0 + 0.8)
        s['talk'] = 0.4
    elif t < 29.5:                                # asking: both claws up, waving
        s['claw_l'] = 0.85 + 0.18 * math.sin((t - 22.5) * 5.5)
        s['claw_r'] = 0.85 + 0.18 * math.sin((t - 22.5) * 5.5 + 1.6)
        s['talk'] = 1.0
        s['jump'] = 0.10 * abs(math.sin((t - 22.5) * 4.2))
    elif t < 30.9:                                # the pinch
        k = smoothstep(29.35, 29.8, t)
        s['reach'] = k
        s['claw_r'] = lerp(0.85, 1.0, k)
        s['jump'] = 0.16 * k
    elif t < 35.0:                                # cheering, claws up
        s['claw_l'] = 0.90 + 0.15 * math.sin((t - 30.9) * 7.0)
        s['claw_r'] = 0.90 + 0.15 * math.sin((t - 30.9) * 7.0 + 1.4)
        s['jump'] = 0.12 * abs(math.sin((t - 30.9) * 5.0))
    return s


def crab(cv, t):
    x, y = CRAB
    z = TOP_Z + 0.16 + 0.03
    st = crab_state(t)
    z += st['jump']
    # legs
    for i in range(3):
        for sgn in (-1, 1):
            cv.cube(x + sgn * 0.52 - 0.06, y + 0.02 + i * 0.20, z - 0.14, 0.14, CB_D)
    # body
    cv.cube(x - 0.46, y - 0.30, z, 0.92, CB)
    cv.cube(x - 0.38, y - 0.24, z + 0.30, 0.76, CB_L)
    cv.quad([(x - 0.20, y + 0.46, z + 0.30), (x + 0.20, y + 0.46, z + 0.30),
             (x + 0.20, y + 0.46, z + 0.06), (x - 0.20, y + 0.46, z + 0.06)], CB_BELLY)
    # eyes on stalks
    for sgn in (-1, 1):
        ex = x + sgn * 0.20
        cv.cube(ex - 0.05, y + 0.10, z + 0.62, 0.12, CB_D)
        cv.cube(ex - 0.09, y + 0.12, z + 0.74, 0.20, CB)
        cv.cube(ex - 0.04, y + 0.26, z + 0.80, 0.10, CB_EYE)
    # claws: each a pair of pincer blocks
    for sgn, ang in ((-1, st['claw_l']), (1, st['claw_r'])):
        cxx = x + sgn * 0.72 - 0.16
        cyy = y - 0.18
        czz = z + 0.10 + 0.80 * ang
        if sgn == 1 and st['reach'] > 0.0:
            # the pinching claw reaches up and back to the crane's neck
            tx, ty, tz = CRANE_EDGE[0] + 0.02, CRANE_EDGE[1] + 0.58, 1.86
            k = st['reach']
            px = lerp(cxx, tx - 0.16, k)
            py = lerp(cyy, ty - 0.16, k)
            pz = lerp(czz, tz, k)
            cv.cube(x + 0.24, y - 0.14, z + 0.30, 0.16, CB_D)        # arm
            cv.cube(lerp(x + 0.44, px, k), lerp(y - 0.14, py, k), lerp(z + 0.44, pz, k), 0.16, CB_D)
            cv.cube(px, py, pz, 0.24, CB)
            cv.cube(px + 0.02, py + 0.20, pz + 0.02, 0.20, CB_L)
            cv.cube(px + 0.02, py + 0.20, pz + 0.22, 0.20, CB_L)
            continue
        cv.cube(x + sgn * 0.56 - 0.14, y - 0.16, z + 0.18, 0.16, CB_D)     # arm
        cv.cube(cxx, cyy, czz, 0.26, CB)
        cv.cube(cxx + 0.02, cyy + 0.22, czz + 0.02, 0.22, CB_L)
        cv.cube(cxx + 0.02, cyy + 0.22, czz + 0.24, 0.22, CB_L)


# ---------------------------------------------------------------- camera
def cam_at(t):
    """(u0, v0, zoom) - the pond sits in the lower 2/3, the top band stays sky"""
    keys = [
        (0.00, -0.62, 2.80, 5.05),
        (1.60, -0.62, 2.80, 5.10),
        (5.20, -0.30, 2.75, 5.00),
        (6.60, 0.05, 2.60, 4.95),
        (13.40, 0.05, 2.60, 4.95),
        (15.00, 0.30, 2.70, 5.05),
        (22.40, 0.30, 2.70, 5.00),
        (24.00, -0.80, 2.85, 5.15),
        (29.40, -0.80, 2.85, 5.10),
        (30.60, -0.85, 2.90, 5.10),
        (33.60, -0.40, 2.70, 4.60),
        (37.20, 0.00, -5.60, 1.92),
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

    # the sun
    su = -3.2 + 11.5 * smoothstep(0.0, 30.0, t)
    sv = -8.6 - 3.0 * math.sin(smoothstep(0.0, 30.0, t) * math.pi)
    sx, sy = to_screen((su, sv), cam)
    for r, c in ((30, (255, 238, 176)), (20, (255, 251, 224)), (12, (255, 255, 246))):
        cv.d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=c)

    draw_ground(cv, t)

    # lotus pads (on the water)
    lotus_pad(cv, t, 2.55, 2.65, 0.66, True)
    lotus_pad(cv, t, 4.55, 4.65, 0.58, False)
    lotus_pad(cv, t, 3.20, 4.95, 0.52, True)

    # reeds on the far bank
    reeds(cv, t, 0.55, 2.05, 3, 1.5, 1)
    reeds(cv, t, 6.05, 1.55, 3, 1.4, 2)
    reeds(cv, t, 1.15, 5.55, 2, 1.2, 3)

    bank_stones(cv, t)
    slab(cv, t, CRAB_SLAB[0], CRAB_SLAB[1])

    # contact shadows
    cv.voxel_shadow(CRAB[0] + 0.1, CRAB[1] + 0.1, 0.55, 70, z=TOP_Z + 0.17)
    cv.voxel_shadow(ROCK[0] + 0.5, ROCK[1] + 0.5, 0.85, 70, z=WATER_Z + 0.03)

    # the rock in the pond
    rock(cv, t, ROCK[0], ROCK[1])
    nb = 0
    if t >= 16.6:
        nb = 1
    if t >= 20.8:
        nb = 2
    if nb:
        fish_bones(cv, t, ROCK[0] + 0.05, ROCK[1] + 0.05, WATER_Z + 1.06, nb)

    # the fish still in the pond
    draw_fish(cv, t)
    draw_rings(cv, t)

    # the fish in the crane's beak, between the dip and the swallow
    if 15.0 <= t < 16.6 or 19.3 <= t < 20.8:
        bx, by, bz = crane_beak_tip(t)
        fish_one(cv, t, bx - 0.10, by - 0.20, 1.0, s=0.72, z=bz - 0.10)

    # characters, drawn back to front
    cs = crane_state(t)
    cast = []
    cast.append((cs['x'] + cs['y'], lambda: crane(cv, t)))
    cast.append((CRAB[0] + CRAB[1], lambda: crab(cv, t)))
    cast.sort(key=lambda q: q[0])
    for _, fn in cast:
        fn()

    arr = np.asarray(cv.img, np.float32)

    # soft sun bloom + a cool water shimmer
    add_glow(arr, 300, 60, 90, (255, 240, 190), 0.14)
    gx, gy = to_screen(proj((3.9, 3.9, WATER_Z)), cam)
    add_glow(arr, gx, gy, 70, (150, 220, 255), 0.10)

    gr = np.random.default_rng(SEED + 7).normal(0, 1, (H_F, W_F)).astype(np.float32)
    arr = arr + gr[..., None] * 4.0
    thr = (BAYER4[(np.arange(H_F)[:, None] & 3), (np.arange(W_F)[None, :] & 3)] + 0.5) / 16.0
    step = 255.0 / 30.0
    arr = np.clip(np.floor(np.clip(arr, 0, 255) / step + thr[..., None]) * step, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), "RGB")
    return out.resize((W_F * UP, H_F * UP), Image.NEAREST)


if __name__ == "__main__":
    import sys
    ts = [float(a) for a in sys.argv[1:]] or [0.0, 3.0, 8.0, 16.0, 19.5, 25.0, 30.0, 33.0, 37.0]
    for tt in ts:
        im = render(tt)
        p = "still_%05.2f.png" % tt
        im.save(p)
        print("wrote", p)

#!/usr/bin/env python3
"""
set_caps.py - the "caps" voxel set for render_voxel.py (v1).

A forest road at midday: a huge banyan tree on the right, a dusty road that
crosses the clearing, and Raman the travelling cap-seller who sits down in the
shade of the tree with his bundle of caps and falls asleep.  Three monkeys come
down the trunk, take the caps, climb back up wearing them.  Raman wakes, thinks,
and throws his own cap on the ground - the monkeys copy him and throw every cap
down.  He picks them up and walks on.

2:1 isometric voxel diorama, 360x640 -> x3 NEAREST -> 1080x1920.

    render(t) -> PIL.Image (1080x1920), t = reference seconds (0..40)

Timeline (reference seconds):
  0.0 -  5.2  hook      Raman asleep under the banyan, caps beside him, monkeys
                         peeking down from the branches
  5.2 - 13.5  setup     he walks in, sets the cap bundle down, sits and sleeps
 13.5 - 22.5  turn      the monkeys climb down, grab the caps, climb up wearing them
 22.5 - 29.5  climax    he wakes, sees the empty bundle, thinks, throws his own cap down
 29.5 - 35.0  payoff    the monkeys throw every cap down, he gathers them and walks off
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
    """deterministic per-cube pseudo random in [0,1)"""
    v = math.sin(x * 127.1 + y * 311.7 + z * 74.7 + k * 53.3) * 43758.5453
    return v - math.floor(v)


# ---------------------------------------------------------------- palette (midday forest road)
GRASS = (108, 172, 78)
GRASS_D = (86, 146, 62)
GRASS_L = (140, 200, 96)
ROAD = (206, 178, 128)
ROAD_D = (182, 154, 106)
STONE = (176, 172, 164)
STONE_D = (128, 124, 118)
BARK = (122, 86, 52)
BARK_D = (88, 60, 36)
LEAF = (72, 152, 62)
LEAF_D = (48, 116, 52)
LEAF_L = (128, 194, 84)
BUSH = (66, 136, 60)
CAP_RED = (222, 62, 58)
CAP_YEL = (250, 202, 62)
CAP_BLU = (72, 138, 220)
CAP_GRN = (86, 176, 104)
CAP_PUR = (150, 96, 200)
CAPS = (CAP_RED, CAP_YEL, CAP_BLU, CAP_GRN, CAP_PUR)
SKIN = (226, 168, 124)
SKIN_D = (192, 134, 96)
HAIR = (48, 34, 30)
TURBAN = (238, 148, 44)
TURBAN_D = (198, 112, 30)
KURTA = (244, 238, 214)
KURTA_D = (206, 198, 172)
SHAWL = (58, 132, 116)
SHAWL_D = (40, 100, 88)
FEET = (96, 68, 44)
MONKEY = (140, 96, 62)
MONKEY_D = (104, 68, 44)
MONKEY_F = (226, 190, 150)
MUZZLE = (248, 222, 186)
EYE = (34, 26, 24)
BEAD = (232, 60, 54)

# ---------------------------------------------------------------- world
N = 14
TREE = (6.20, 6.20)            # banyan trunk centre (far, behind Raman)
BUNDLE = (10.55, 8.65)         # where the cap bundle sits on the ground
HOME = (8.30, 10.30)           # where Raman sits, left of the trunk
MILE = (7.20, 11.20)           # milestone stone


def _world():
    rng = np.random.default_rng(SEED)
    tiles = []
    for x in range(N):
        for y in range(N):
            if 3 <= y <= 4:                      # the dusty road crossing the clearing
                c = ROAD if (x + y) % 2 else ROAD_D
            else:
                r = rng.random()
                c = GRASS_L if r > 0.93 else (GRASS_D if r < 0.12 else GRASS)
            tiles.append((x, y, 0, 1.0, c))
    # grass tufts
    for _ in range(30):
        tx = rng.random() * (N - 0.6)
        ty = rng.random() * (N - 0.6)
        if 2.6 <= ty <= 4.4:
            continue
        tiles.append((tx, ty, 1.0, 0.13, GRASS_L))
    # bushes along the far edge and left corner
    for (bx, by) in ((4.0, 9.2), (4.7, 9.7), (3.3, 8.4), (12.2, 5.0), (12.8, 5.6)):
        tiles.append((bx, by, 0.0, 0.85, BUSH))
        tiles.append((bx + 0.1, by + 0.1, 0.75, 0.55, LEAF_D))
    # a few stones on the road edge
    for (sx, sy) in ((4.6, 2.7), (5.3, 2.5), (11.6, 3.6)):
        tiles.append((sx, sy, 1.0, 0.24, STONE))
    # milestone stone
    tiles.append((MILE[0], MILE[1], 1.0, 0.62, STONE))
    tiles.append((MILE[0] + 0.08, MILE[1] + 0.08, 1.62, 0.46, STONE_D))
    return tiles


WORLD = _world()

# banyan trunk + branches (drawn before the characters)
TRUNK = []
for k in range(4):
    w = 0.42 - 0.04 * k
    TRUNK.append((TREE[0] - w, TREE[1] - w, 1.0 + k * 0.98, 2 * w, BARK if k % 2 else BARK_D))
# spreading roots
for (rx, ry, rz, rs, rc) in ((TREE[0] - 0.95, TREE[1] - 0.15, 1.0, 0.34, BARK_D),
                             (TREE[0] + 0.55, TREE[1] - 0.95, 1.0, 0.32, BARK),
                             (TREE[0] - 0.20, TREE[1] + 0.62, 1.0, 0.34, BARK_D),
                             (TREE[0] + 0.66, TREE[1] + 0.40, 1.0, 0.30, BARK)):
    TRUNK.append((rx, ry, rz, rs, rc))
# four big branches at z 4.9
BRANCHES = ((TREE[0] - 1.55, TREE[1] + 0.15, 4.88, 0.46, BARK),
            (TREE[0] - 0.70, TREE[1] + 1.10, 4.88, 0.46, BARK_D),
            (TREE[0] + 0.90, TREE[1] + 0.55, 4.88, 0.46, BARK),
            (TREE[0] + 0.30, TREE[1] - 1.25, 4.88, 0.46, BARK_D),
            (TREE[0] - 1.20, TREE[1] - 0.85, 4.88, 0.44, BARK))
TRUNK += BRANCHES

# canopy: a wide ring of leaf cubes above the branches
CANOPY = []
_LEAF_PTS = []
for i in range(-3, 4):
    for j in range(-3, 4):
        if abs(i) + abs(j) > 4:
            continue
        _LEAF_PTS.append((i * 0.72, j * 0.72, 0.0))
for (lx, ly, _) in _LEAF_PTS:
    for lz in (0.0, 0.42):
        if lz > 0.0 and (abs(lx) + abs(ly)) > 2.2:
            continue
        CANOPY.append((TREE[0] + lx - 0.36, TREE[1] + ly - 0.36, 5.40 + lz, 0.74,
                       LEAF if (int(abs(lx) * 10) + int(abs(ly) * 10)) % 3 else LEAF_L))
for (lx, ly) in ((-0.5, -0.4), (0.3, 0.5), (0.9, -0.6), (-1.1, 0.7), (0.1, 1.2)):
    CANOPY.append((TREE[0] + lx, TREE[1] + ly, 6.30, 0.68, LEAF_D))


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
        hh = s * 0.16
        self.quad([(x, Y1 + 0.001, z + hh), (X1, Y1 + 0.001, z + hh), (X1, Y1 + 0.001, z), (x, Y1 + 0.001, z)],
                  shade(col, f_left * 0.70))
        self.quad([(X1 + 0.001, y, z + hh), (X1 + 0.001, Y1, z + hh), (X1 + 0.001, Y1, z), (X1 + 0.001, y, z)],
                  shade(col, f_right * 0.70))

    def voxel_shadow(self, x, y, r, strength=86, z=1.004, cell=0.5):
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
                    dd.polygon(pts, fill=(16, 40, 24, strength))
        self.img = Image.alpha_composite(self.img.convert("RGBA"), lay).convert("RGB")
        self.d = ImageDraw.Draw(self.img)

    def rays(self, x, y, z, strength=22):
        sx, sy = to_screen(proj((x, y, z)), self.cam)
        lay = Image.new("RGBA", (W_F, H_F), (0, 0, 0, 0))
        dd = ImageDraw.Draw(lay)
        for i in range(5):
            a0 = math.radians(100 + i * 18)
            a1 = a0 + math.radians(7)
            L = 300
            dd.polygon([(sx, sy),
                        (sx + math.cos(a0) * L, sy + math.sin(a0) * L),
                        (sx + math.cos(a1) * L, sy + math.sin(a1) * L)],
                       fill=(255, 240, 180, strength))
        self.img = Image.alpha_composite(self.img.convert("RGBA"), lay).convert("RGB")
        self.d = ImageDraw.Draw(self.img)


def sky_at(t):
    """midday sky, warming to a late afternoon gold for the end card"""
    top = np.array([88, 158, 226], np.float32)
    bot = np.array([214, 236, 250], np.float32)
    if t > 33.0:
        u = smoothstep(33.0, 39.0, t)
        top = lerp(top, np.array([126, 158, 214], np.float32), u)
        bot = lerp(bot, np.array([255, 226, 176], np.float32), u)
    yy = np.linspace(0, 1, H_F, dtype=np.float32)[:, None]
    col = top + (bot - top) * np.clip(yy / 0.75, 0, 1)[..., None]
    return np.repeat(col, W_F, axis=1)


def clouds(cv, t):
    d = cv.d
    for i in range(4):
        cx = ((i * 96 + t * 3.2) % (W_F + 140)) - 70
        cy = 44 + (i * 47) % 80
        w = 40 + (i % 3) * 16
        for j in range(4):
            d.ellipse([cx - w + j * 13, cy - 11 + (j % 2) * 6,
                       cx - w + j * 13 + 44, cy + 13 + (j % 2) * 6],
                      fill=(255, 255, 255))


def cam_at(t):
    """(u0, v0, zoom) — the subject sits in the lower 2/3, the top band stays sky"""
    keys = [
        (0.00, -1.40, 3.55, 3.95),
        (5.20, -1.45, 3.45, 4.15),
        (7.00, -1.90, 3.90, 3.70),
        (9.60, -1.40, 3.50, 3.85),
        (13.40, -1.35, 3.60, 3.95),
        (15.20, -0.90, 3.30, 3.60),
        (22.40, -0.90, 3.40, 3.70),
        (23.80, -1.40, 3.55, 4.05),
        (29.40, -1.40, 3.60, 4.00),
        (31.00, -0.80, 3.30, 3.55),
        (35.00, -0.80, 3.35, 3.50),
        (37.60, -0.75, 2.75, 3.05),
        (40.00, -0.70, 2.05, 2.65),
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


# ---------------------------------------------------------------- props
def cap_shape(cv, x, y, z, col, s=0.52):
    """a small voxel cap: a dome cube over a flat brim"""
    cv.cube(x - s * 0.5, y - s * 0.5, z, s, col, f_top=1.0, f_left=0.80, f_right=0.56)
    cv.cube(x - s * 0.62, y - s * 0.62, z - 0.02, s * 1.24, shade(col, 0.82), f_top=0.92)
    cv.cube(x - s * 0.20, y - s * 0.20, z + s, s * 0.40, shade(col, 1.06))


def bundle(cv, t):
    """the cap bundle on the ground: 5 caps stacked, one by one removed by the monkeys"""
    if t >= 35.2:                      # he picks the stack up and carries it away
        return
    x, y = BUNDLE
    n = 5
    if t >= 15.9:
        n = 5 - int(clamp((t - 15.9) / 3.5) * 5)
    n = max(0, min(5, n))
    if t >= 32.9:                              # he re-stacks them at the end
        n = int(clamp((t - 32.9) / 1.7) * 5)
    for i in range(n):
        cap_shape(cv, x - 0.06 + 0.05 * (i % 2), y - 0.06 + 0.05 * (i % 2), 1.02 + i * 0.26, CAPS[i % 5])
    if n == 0:
        cv.quad([(x - 0.30, y - 0.30, 1.02), (x + 0.30, y - 0.30, 1.02),
                 (x + 0.30, y + 0.30, 1.02), (x - 0.30, y + 0.30, 1.02)], (170, 142, 98))


def flying_caps(cv, t):
    """caps the monkeys throw down (29.8 - 33.2)"""
    if not (29.8 <= t < 32.95):
        return
    src = ((5.30, 7.22, 5.60), (6.45, 4.92, 5.60), (7.02, 6.70, 5.60))
    for i in range(5):
        t0 = 29.8 + i * 0.45
        p = (t - t0) / 1.15
        if p < 0 or p > 1:
            continue
        sx, sy, sz = src[i % 3]
        tx = BUNDLE[0] - 0.16 + i * 0.08
        ty = BUNDLE[1] - 0.16 + i * 0.08
        e = ease_out(p)
        cx = lerp(sx, tx, e)
        cy = lerp(sy, ty, e)
        cz = sz - (sz - 1.05) * (p ** 1.7)
        cap_shape(cv, cx, cy, cz, CAPS[i % 5], s=0.48)


def raman_cap_throw(cv, t):
    """Raman's own turban-cap, thrown down at 27.4 s, landing at 28.4 s"""
    if t < 27.3:
        return
    p = clamp((t - 27.3) / 1.1)
    if t > 33.0:
        return
    if p >= 1.0:
        cap_shape(cv, HOME[0] + 1.05, HOME[1] + 0.05, 1.03, CAP_RED, s=0.50)
        return
    x = lerp(HOME[0] + 0.75, HOME[0] + 1.05, ease_out(p))
    y = lerp(HOME[1] + 0.10, HOME[1] + 0.05, ease_out(p))
    z = lerp(2.95, 1.03, p * p) + 0.55 * math.sin(p * math.pi)
    cap_shape(cv, x, y, z, CAP_RED, s=0.50)


def leaves(cv, t):
    for i in range(7):
        ph = (t * 0.42 + i * 0.37) % 1.0
        lx = TREE[0] - 1.9 + (i * 0.55) % 3.8 + 0.30 * math.sin(t * 1.3 + i)
        ly = TREE[1] - 1.4 + (i * 0.41) % 2.8
        lz = 6.3 - ph * 4.6
        cv.cube(lx, ly, lz, 0.15, LEAF_L if i % 2 else LEAF)


def birds(cv, t):
    for i in range(4):
        ph = (t * 0.18 + i * 0.26) % 1.0
        bx = -3.0 + ph * 17.0
        by = 1.0 + i * 1.7
        bz = 9.2 + 0.7 * math.sin(t * 0.9 + i)
        flap = 0.26 * math.sin(t * 9.0 + i * 1.3)
        cv.cube(bx, by, bz, 0.22, (60, 62, 78))
        cv.cube(bx + 0.22, by, bz + flap, 0.15, (96, 98, 118))
        cv.cube(bx - 0.18, by, bz + flap, 0.15, (96, 98, 118))


def zzz(cv, t):
    """sleep Zs above Raman while he sleeps"""
    if not (t < 5.2 or 10.2 <= t < 22.4):
        return
    base = 0.0 if t < 5.2 else 10.2
    for i in range(3):
        ph = ((t - base) * 0.42 + i * 0.33) % 1.0
        cv.cube(HOME[0] + 0.55 + 0.30 * ph + 0.10 * math.sin(ph * 6.0),
                HOME[1] - 0.35, 2.35 + ph * 1.25, 0.16, (250, 250, 255))


# ---------------------------------------------------------------- Raman, the cap seller
def raman_state(t):
    """returns (x, y, mode)"""
    if t < 5.2:
        return HOME, "sleep"
    if t < 9.4:
        p = smoothstep(5.2, 9.4, t)
        return (lerp(6.2, HOME[0], p), lerp(9.4, HOME[1], p)), "walk"
    if t < 13.5:
        return HOME, "settle"
    if t < 22.5:
        return HOME, "sleep"
    if t < 35.2:
        return HOME, "awake"
    if t < 37.6:
        p = smoothstep(35.2, 37.6, t)
        return (lerp(HOME[0], 10.80, p), lerp(HOME[1], 5.80, p)), "walk"
    return (10.80, 5.80), "awake"


def raman(cv, t):
    (x, y), mode = raman_state(t)
    walking = mode == "walk"
    sleep = mode == "sleep"
    awake = mode == "awake"
    settle = mode == "settle"
    bob = 0.05 * math.sin(t * 2.4) if not walking else 0.07 * math.sin(t * 12.0)
    jump = 0.0
    if 22.6 <= t < 23.6:
        jump = 0.55 * math.sin((t - 22.6) * math.pi)
    z = 1.0 + bob + jump
    # ---- legs
    swing = 0.13 * math.sin(t * 12.0) if walking else 0.0
    if sleep:
        # sitting, knees forward: two low blocks
        cv.cube(x - 0.46, y - 0.20, 1.0, 0.40, FEET)
        cv.cube(x + 0.06, y - 0.20, 1.0, 0.40, FEET)
        cv.cube(x - 0.48, y - 0.26, 1.34, 0.44, KURTA_D)
        cv.cube(x + 0.04, y - 0.26, 1.34, 0.44, KURTA_D)
    else:
        cv.cube(x - 0.44, y - 0.32, z + max(0.0, swing), 0.36, FEET)
        cv.cube(x + 0.06, y - 0.32, z + max(0.0, -swing), 0.36, FEET)
        cv.cube(x - 0.44, y - 0.30, z + 0.34 + max(0.0, swing), 0.38, KURTA_D)
        cv.cube(x + 0.04, y - 0.30, z + 0.34 + max(0.0, -swing), 0.38, KURTA_D)
    # ---- veshti + kurta body
    body_z = z + (0.30 if sleep else 0.70)
    cv.cube(x - 0.46, y - 0.34, body_z, 0.92, KURTA)
    cv.cube(x - 0.46, y - 0.34, body_z + 0.60, 0.92, KURTA)
    # green shawl across the chest
    cv.cube(x - 0.50, y - 0.38, body_z + 0.50, 0.34, SHAWL)
    cv.cube(x + 0.12, y - 0.38, body_z + 0.50, 0.34, SHAWL_D)
    # ---- head
    hz = body_z + 1.32 + (0.10 if sleep else 0.0)
    cv.cube(x - 0.40, y - 0.30, hz, 0.80, SKIN)
    # hair: a thin fringe across the forehead and a slab on the top of the head
    cv.quad([(x - 0.40, y + 0.31, hz + 0.80), (x + 0.40, y + 0.31, hz + 0.80),
             (x + 0.40, y + 0.31, hz + 0.58), (x - 0.40, y + 0.31, hz + 0.58)], HAIR)
    cv.quad([(x - 0.40, y - 0.30, hz + 0.80), (x + 0.40, y - 0.30, hz + 0.80),
             (x + 0.40, y + 0.30, hz + 0.80), (x - 0.40, y + 0.30, hz + 0.80)], HAIR)
    cv.quad([(x + 0.41, y - 0.30, hz + 0.80), (x + 0.41, y + 0.30, hz + 0.80),
             (x + 0.41, y + 0.30, hz + 0.56), (x + 0.41, y - 0.30, hz + 0.56)], shade(HAIR, 0.8))
    cv.quad([(x - 0.40, y + 0.31, hz + 0.80), (x - 0.40, y - 0.30, hz + 0.80),
             (x - 0.40, y - 0.30, hz + 0.56), (x - 0.40, y + 0.31, hz + 0.56)], shade(HAIR, 0.7))
    # turban (his own cap) — thrown away at 27.3 s
    if t < 27.3:
        cv.cube(x - 0.46, y - 0.36, hz + 0.72, 0.92, TURBAN)
        cv.cube(x - 0.20, y - 0.12, hz + 1.12, 0.40, TURBAN_D)
    # face on the +y side
    ey = y + 0.31
    if sleep:
        # closed eyes: thin lines
        cv.quad([(x - 0.28, ey, hz + 0.44), (x - 0.12, ey, hz + 0.44),
                 (x - 0.12, ey, hz + 0.38), (x - 0.28, ey, hz + 0.38)], EYE)
        cv.quad([(x + 0.10, ey, hz + 0.44), (x + 0.26, ey, hz + 0.44),
                 (x + 0.26, ey, hz + 0.38), (x + 0.10, ey, hz + 0.38)], EYE)
    else:
        wide = 0.20 if awake else 0.15
        cv.quad([(x - 0.28, ey, hz + 0.46), (x - 0.12, ey, hz + 0.46),
                 (x - 0.12, ey, hz + 0.46 - wide), (x - 0.28, ey, hz + 0.46 - wide)], EYE)
        cv.quad([(x + 0.10, ey, hz + 0.46), (x + 0.26, ey, hz + 0.46),
                 (x + 0.26, ey, hz + 0.46 - wide), (x + 0.10, ey, hz + 0.46 - wide)], EYE)
    # moustache + mouth
    cv.quad([(x - 0.20, ey, hz + 0.26), (x + 0.20, ey, hz + 0.26),
             (x + 0.20, ey, hz + 0.17), (x - 0.20, ey, hz + 0.17)], HAIR)
    cv.quad([(x - 0.13, ey, hz + 0.14), (x + 0.13, ey, hz + 0.14),
             (x + 0.13, ey, hz + 0.06), (x - 0.13, ey, hz + 0.06)], (120, 56, 48))
    # ---- arms
    if sleep:
        cv.cube(x + 0.48, y - 0.26, body_z + 0.30, 0.24, SKIN_D)
        cv.cube(x - 0.70, y - 0.26, body_z + 0.30, 0.24, SKIN_D)
    elif awake and 27.3 <= t < 28.6:
        # the throwing arm is up
        up = smoothstep(27.3, 27.9, t)
        cv.cube(x + 0.50, y - 0.24, body_z + 0.55 + 0.75 * up, 0.24, SKIN_D)
        cv.cube(x - 0.72, y - 0.24, body_z + 0.50, 0.24, SKIN_D)
    elif awake:
        cv.cube(x + 0.50, y - 0.24, body_z + 0.55, 0.24, SKIN_D)
        cv.cube(x - 0.72, y - 0.24, body_z + 0.50, 0.24, SKIN_D)
    elif walking:
        cv.cube(x + 0.48, y - 0.24, body_z + 0.30 + 0.10 * math.sin(t * 12.0), 0.24, SKIN_D)
        cv.cube(x - 0.70, y - 0.24, body_z + 0.30, 0.24, SKIN_D)
    else:                                   # settle: setting the bundle down
        cv.cube(x + 0.50, y - 0.24, body_z + 0.25, 0.24, SKIN_D)
        cv.cube(x - 0.70, y - 0.24, body_z + 0.30, 0.24, SKIN_D)
    # the cap bundle he carries in while walking in
    if walking and t < 9.4:
        cv.cube(x + 0.46, y - 0.42, body_z + 0.72, 0.30, CAP_RED)
        cv.cube(x + 0.44, y - 0.40, body_z + 1.02, 0.30, CAP_YEL)
        cv.cube(x + 0.42, y - 0.38, body_z + 1.32, 0.30, CAP_BLU)
    if t >= 35.2:
        # carrying the re-stacked caps away
        cv.cube(x + 0.46, y - 0.42, body_z + 0.72, 0.30, CAP_YEL)
        cv.cube(x + 0.44, y - 0.40, body_z + 1.02, 0.30, CAP_GRN)
        cv.cube(x + 0.42, y - 0.38, body_z + 1.32, 0.30, CAP_RED)


# ---------------------------------------------------------------- the monkeys
def monkey(cv, x, y, z, cap=None, s=1.0, arm=0.0, look=0.0, tail=0.0, wide=0.0):
    """a voxel monkey sitting on a branch; s scales it, arm raises one arm"""
    b = 0.56 * s
    cv.cube(x - b * 0.5, y - b * 0.5, z, b, MONKEY)                 # hips
    cv.cube(x - b * 0.52, y - b * 0.52, z + b * 0.72, b * 1.04, MONKEY)   # chest
    cv.cube(x - b * 0.30, y - b * 0.62, z + b * 0.30, b * 0.60, MONKEY_F)  # cream belly
    hz = z + b * 1.62
    cv.cube(x - b * 0.46, y - b * 0.42, hz, b * 0.92, MONKEY)       # head
    # ears
    cv.cube(x - b * 0.60, y - b * 0.30, hz + b * 0.20, b * 0.16, MONKEY_D)
    cv.cube(x + b * 0.46, y - b * 0.30, hz + b * 0.20, b * 0.16, MONKEY_D)
    # face on the +y side
    fy = y + b * 0.50
    cv.quad([(x - b * 0.34, fy, hz + b * 0.72), (x + b * 0.34, fy, hz + b * 0.72),
             (x + b * 0.34, fy, hz + b * 0.18), (x - b * 0.34, fy, hz + b * 0.18)], MUZZLE)
    ew = b * (0.16 + 0.06 * wide)
    cv.quad([(x - b * 0.26, fy + 0.001, hz + b * 0.66), (x - b * 0.26 + ew, fy + 0.001, hz + b * 0.66),
             (x - b * 0.26 + ew, fy + 0.001, hz + b * 0.66 - ew), (x - b * 0.26, fy + 0.001, hz + b * 0.66 - ew)], EYE)
    cv.quad([(x + b * 0.10, fy + 0.001, hz + b * 0.66), (x + b * 0.10 + ew, fy + 0.001, hz + b * 0.66),
             (x + b * 0.10 + ew, fy + 0.001, hz + b * 0.66 - ew), (x + b * 0.10, fy + 0.001, hz + b * 0.66 - ew)], EYE)
    cv.quad([(x - b * 0.10, fy + 0.001, hz + b * 0.30), (x + b * 0.10, fy + 0.001, hz + b * 0.30),
             (x + b * 0.10, fy + 0.001, hz + b * 0.20), (x - b * 0.10, fy + 0.001, hz + b * 0.20)], (150, 70, 62))
    # arms
    cv.cube(x - b * 0.70, y - b * 0.20, z + b * 0.85, b * 0.22, MONKEY_D)
    cv.cube(x + b * 0.50, y - b * 0.20, z + b * 0.85 + b * 0.90 * arm, b * 0.22, MONKEY_D)
    # tail: a chain of small cubes curling behind
    for k in range(4):
        cv.cube(x - b * 0.60 - k * b * 0.22, y - b * 0.30 + k * b * 0.10,
                z + b * 0.10 + k * b * 0.16 + 0.06 * math.sin(tail * 3.0 + k),
                b * 0.20, MONKEY_D)
    # the cap he stole
    if cap is not None:
        cap_shape(cv, x - b * 0.05, y - b * 0.05, hz + b * 0.90, cap, s=b * 0.92)


M_BRANCH = {"karuppi": (5.30, 7.22, 5.34), "chittu": (6.45, 4.92, 5.34), "muthu": (7.02, 6.70, 5.34)}
M_GROUND = {"karuppi": (9.70, 7.90), "chittu": (10.90, 7.25), "muthu": (11.50, 8.30)}
M_T = {"karuppi": (13.50, 15.90, 18.60, 21.90),
       "muthu":  (14.30, 16.70, 19.00, 22.20),
       "chittu": (15.10, 17.40, 19.40, 22.50)}
M_CAP = {"karuppi": CAP_RED, "chittu": CAP_BLU, "muthu": CAP_YEL}
M_SCALE = {"karuppi": 1.12, "chittu": 0.80, "muthu": 0.96}


def monkey_pos(who, t):
    """(x, y, z, arm, cap, wide) for one monkey at time t"""
    bx, by, bz = M_BRANCH[who]
    gx, gy = M_GROUND[who]
    arm, cap, wide = 0.0, None, 0.0
    d0, d1, g1, u1 = M_T[who]
    # --- climb down, grab a cap, climb back up wearing it
    if t < d0:
        x, y, z = bx, by, bz
        wide = 0.8 if t < 5.2 else 0.0
        arm = 0.25 * max(0.0, math.sin(t * 2.0)) if t < 5.2 else 0.0
    elif t < d1:
        p = smoothstep(d0, d1, t)
        x = lerp(bx, gx, p)
        y = lerp(by, gy, p)
        z = lerp(bz, 1.0, p ** 0.85) + 0.10 * math.sin(p * 12.0)
        arm = 0.45
    elif t < g1:
        x, y, z = gx, gy, 1.0
        arm = 0.75 + 0.25 * math.sin((t - d1) * 5.0)
        cap = None
    elif t < u1:
        p = smoothstep(g1, u1, t)
        x = lerp(gx, bx, p)
        y = lerp(gy, by, p)
        z = lerp(1.0, bz, p ** 0.85) + 0.10 * math.sin(p * 12.0)
        arm = 0.45
        cap = M_CAP[who]
    elif t < 29.8:
        x, y, z = bx, by, bz
        cap = M_CAP[who]
        wide = 0.7
        arm = 0.10 * math.sin(t * 3.0)
    elif t < 33.0:
        # throwing the caps down: arm swings up and down
        x, y, z = bx, by, bz
        cap = M_CAP[who] if t < 30.6 else None
        ph = (t - 29.8) * 3.4
        arm = 0.55 + 0.55 * math.sin(ph)
        wide = 0.6
    else:
        x, y, z = bx, by, bz
        wide = 0.3
        arm = 0.15 * math.sin(t * 1.6)
    return x, y, z, arm, cap, wide


def monkeys(cv, t):
    for who in ("karuppi", "chittu", "muthu"):
        x, y, z, arm, cap, wide = monkey_pos(who, t)
        monkey(cv, x, y, z, cap=cap, s=M_SCALE[who], arm=arm, wide=wide, tail=t + (0 if who == "karuppi" else 1.7))


# ---------------------------------------------------------------- render
def render(t, seed=0):
    cam = cam_at(t)
    sky = sky_at(t)
    cv = Canvas(cam, sky)
    clouds(cv, t)

    # midday sun, high and to the left
    su = -2.5 + 3.0 * smoothstep(0.0, 40.0, t)
    sv = -8.0 - 1.2 * math.sin(smoothstep(0.0, 40.0, t) * math.pi)
    sx, sy = to_screen((su, sv), cam)
    for r, c in ((30, (255, 240, 176)), (19, (255, 250, 224)), (12, (255, 255, 248))):
        cv.d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=c)

    # ground
    for (x, y, z, s, c) in WORLD:
        cv.cube(x, y, z, s, c)

    # banyan trunk + branches, then the canopy above
    for (x, y, z, s, c) in TRUNK:
        cv.cube(x, y, z, s, c)
    for (x, y, z, s, c) in CANOPY:
        cv.cube(x, y, z, s, c)

    # voxel shadows on the ground
    (rx, ry), mode = raman_state(t)
    cv.voxel_shadow(rx + 0.15, ry + 0.15, 0.95, 92)
    cv.voxel_shadow(BUNDLE[0] + 0.05, BUNDLE[1] + 0.05, 0.60, 84)
    cv.voxel_shadow(TREE[0] + 0.6, TREE[1] + 0.6, 2.9, 66)

    # cap bundle on the ground (only once he has set it down)
    if t >= 9.2 or t < 5.2:
        bundle(cv, t if t >= 9.2 else 9.4)

    raman(cv, t)
    monkeys(cv, t)
    raman_cap_throw(cv, t)
    flying_caps(cv, t)
    zzz(cv, t)
    leaves(cv, t)
    birds(cv, t)
    if t > 30.0:
        cv.rays(TREE[0] - 0.4, TREE[1] - 0.4, 6.9, 12)

    arr = np.asarray(cv.img, np.float32)
    gr = np.random.default_rng(SEED + 7).normal(0, 1, (H_F, W_F)).astype(np.float32)
    arr = arr + gr[..., None] * 4.5
    thr = (BAYER4[(np.arange(H_F)[:, None] & 3), (np.arange(W_F)[None, :] & 3)] + 0.5) / 16.0
    step = 255.0 / 30.0
    arr = np.clip(np.floor(np.clip(arr, 0, 255) / step + thr[..., None]) * step, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), "RGB")
    out = out.resize((W_F * UP, H_F * UP), Image.NEAREST)
    return out

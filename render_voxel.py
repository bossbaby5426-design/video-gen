#!/usr/bin/env python3
"""
render_voxel.py - the Minecraft-style isometric voxel Short (1080x1920, 30 fps, 45-50 s)
for @bossbaby449, drawn in code (PIL + numpy) with burned Tamil captions and the local
Tamil narration (indic-tiny-tts, CC-BY 4.0).

    python3 render_voxel.py --story-id velappan_well --duration 48 --seed 7 --out out/voxel_short.mp4

Story bank: voxel_stories.json (its own bank - no story shared with the other styles).
The 40 s reference timeline is scaled to --duration (45-50 s).
"""
import argparse
import math
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ------------------------------------------------------------------ config
W_F, H_F = 360, 640          # base render resolution (9:16)
UP = 3                        # nearest upscale -> 1080 x 1920
S = 9.0                       # pixels per world block at zoom 1.0
FPS = 30
SEED = 7                      # set by --seed
NF = 1200                     # frames -> 40.0 s
T_END = 40.0

GX, GY, GZ = 18, 18, 26       # voxel world footprint / wall height
IX0, IX1 = 4, 14              # shaft interior x range [IX0, IX1)
IY0, IY1 = 4, 14              # shaft interior y range
FLOOR_Z = 3                   # walking surface height (top of the floor voxels)
LIP_Z = 5                     # near walls are cut down to this height
SKY_Z = GZ                    # sky layer sits on top of the walls

T_BREAK = 22.50

# beat windows
B_HOOK = (0.00, 5.20)
B_WELL = (5.20, 13.50)
B_DIG = (13.50, 22.50)
B_SPR = (22.50, 29.50)
B_FILL = (29.50, 35.00)
B_UP = (35.00, 40.00)

# ------------------------------------------------------------------ palette
MAT_RGB = {
    'stone':      (92, 98, 124),
    'stone_dark': (60, 66, 90),
    'stone_blue': (74, 88, 124),
    'stone_warm': (104, 92, 86),
    'dirt':       (122, 86, 58),
    'dirt_dark':  (88, 60, 42),
    'gravel':     (136, 122, 100),
    'rock':       (152, 154, 162),
    'rock_dark':  (106, 110, 126),
    'rock_light': (188, 190, 198),
    'sky':        (196, 228, 250),
    'wood':       (122, 82, 48),
    'iron':       (176, 181, 192),
    'iron_dark':  (120, 126, 142),
}

# face tone multipliers (top, +y "left" face, +x "right" face)
F_TOP = np.array([1.00, 1.00, 1.00])
F_LEFT = np.array([0.70, 0.74, 0.86])
F_RIGHT = np.array([0.38, 0.42, 0.58])

AMBIENT = np.array([0.050, 0.060, 0.108])
SKY_COL = np.array([0.50, 0.72, 1.00])
SKY_I = 0.60
SKY_FALL = 9.0

# torches: (position, colour, radius, intensity)
TORCHES = [
    ((4.55, 10.2, 8.2), (1.22, 0.63, 0.23), 5.4, 1.00),   # back-left wall
    ((10.4, 4.55, 9.6), (1.22, 0.63, 0.23), 5.2, 0.92),   # back-right wall
    ((10.5, 10.4, 4.6), (1.28, 0.70, 0.26), 5.6, 1.05),   # standing torch on the floor
]
FLOOR_TORCH = (10.5, 10.4)

FARMER_XY = (7.5, 7.6)        # feet position (x, y)
ROCK_C = (7.5, 11.2, 4.95)    # boulder centre
ROCK_R = (2.90, 2.42, 2.28)   # boulder radii (x, y, z)

BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32)


# ------------------------------------------------------------------ helpers
def clamp(x, a=0.0, b=1.0):
    return a if x < a else (b if x > b else x)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0)) if e1 != e0 else (1.0 if x >= e1 else 0.0)
    return t * t * (3.0 - 2.0 * t)


def ease_out(t):
    return 1.0 - (1.0 - clamp(t)) ** 3


def ease_in(t):
    return clamp(t) ** 3


def proj(p):
    """2:1 isometric projection -> (u, v) in block units."""
    return (p[0] - p[1]), (p[0] + p[1]) * 0.5 - p[2]


# ------------------------------------------------------------------ layers
class Layer:
    """A batch of convex quads in world-projected (u, v) space with baked colours."""

    def __init__(self):
        self.pts = []      # list of [(u,v) x4]
        self.col = []      # baked colour (ambient+torch) per face, float32 x3
        self.sky = []      # sky-lit part per face, float32 x3
        self.kind = []     # 0 normal, 1 sky
        self._done = False

    def add(self, uv, col, sky, kind=0):
        self.pts.append(uv)
        self.col.append(col)
        self.sky.append(sky)
        self.kind.append(kind)

    def finalize(self):
        if self._done:
            return self
        self.pts = np.asarray(self.pts, np.float32).reshape(-1, 4, 2)
        self.col = np.asarray(self.col, np.float32).reshape(-1, 3)
        self.sky = np.asarray(self.sky, np.float32).reshape(-1, 3)
        self.kind = np.asarray(self.kind, np.int8)
        self._done = True
        return self

    def __len__(self):
        return len(self.pts)


def cube_face_uv(x, y, z, s, face):
    """Projected (u,v) quad of one face of the axis-aligned cube [x,x+s]^3."""
    X1, Y1, Z1 = x + s, y + s, z + s
    if face == 'top':
        p = [(x, y, Z1), (X1, y, Z1), (X1, Y1, Z1), (x, Y1, Z1)]
    elif face == 'right':   # +x
        p = [(X1, y, Z1), (X1, Y1, Z1), (X1, Y1, z), (X1, y, z)]
    else:                   # 'left' = +y
        p = [(x, Y1, Z1), (X1, Y1, Z1), (X1, Y1, z), (x, Y1, z)]
    return [proj(q) for q in p]


def light_face(p, base, face):
    """Returns (colour, skypart) for a face centred at world point p."""
    col = AMBIENT.copy()
    for tp, tc, trad, tint in TORCHES:
        d2 = (p[0] - tp[0]) ** 2 + (p[1] - tp[1]) ** 2 + (p[2] - tp[2]) ** 2
        f = tint / (1.0 + d2 / (trad * trad)) ** 1.6
        col = col + np.asarray(tc, np.float32) * f
    depth = max(0.0, GZ - p[2])
    inside = 1.0 if (IX0 - 0.5 <= p[0] <= IX1 + 0.5 and IY0 - 0.5 <= p[1] <= IY1 + 0.5) else 0.28
    s = SKY_I * math.exp(-depth / SKY_FALL) * inside
    sky = SKY_COL * s
    ff = F_TOP if face == 'top' else (F_LEFT if face == 'left' else F_RIGHT)
    b = np.asarray(base, np.float32) / 255.0
    return (b * (col + sky) * ff * 255.0), (b * sky * ff * 255.0)


# ------------------------------------------------------------------ scene
class Scene:
    pass


def build_scene():
    sc = Scene()
    rng = np.random.default_rng(SEED)
    vox = {}

    def put(x, y, z, m):
        vox[(x, y, z)] = m

    # ---- floor -----------------------------------------------------------
    for x in range(IX0, IX1):
        for y in range(IY0, IY1):
            for z in range(0, FLOOR_Z):
                r = rng.random()
                if z == FLOOR_Z - 1:
                    m = 'dirt' if r < 0.62 else ('gravel' if r < 0.82 else 'dirt_dark')
                else:
                    m = 'stone_dark' if r < 0.7 else 'stone'
                put(x, y, z, m)

    # ---- walls -----------------------------------------------------------
    for x in range(GX):
        for y in range(GY):
            if IX0 <= x < IX1 and IY0 <= y < IY1:
                continue
            far = (x < IX0) or (y < IY0)
            zmax = GZ if far else LIP_Z
            for z in range(zmax):
                r = rng.random()
                if z >= GZ - 2:
                    m = 'stone' if r < 0.62 else 'stone_blue'
                elif z <= 1:
                    m = 'stone_dark' if r < 0.75 else 'stone'
                else:
                    m = 'stone' if r < 0.44 else ('stone_dark' if r < 0.74 else ('stone_blue' if r < 0.93 else 'stone_warm'))
                put(x, y, z, m)

    # rough-hewn protrusions on the inner faces of the far walls
    for y in range(IY0, IY1):
        for z in range(FLOOR_Z, GZ - 1):
            if rng.random() < 0.16 and (y, z) not in ():
                put(IX0, y, z, 'stone_dark' if rng.random() < 0.6 else 'stone')
    for x in range(IX0, IX1):
        for z in range(FLOOR_Z, GZ - 1):
            if rng.random() < 0.16:
                put(x, IY0, z, 'stone_dark' if rng.random() < 0.6 else 'stone')
    # a few chunky rock outcrops higher up the shaft
    for (ox, oy, oz, n) in [(4, 6, 17, 3), (4, 11, 21, 2), (9, 4, 19, 3), (5, 4, 15, 2), (4, 8, 12, 2), (12, 4, 23, 2)]:
        for k in range(n):
            put(ox + (0 if ox == IX0 else k), oy + (k if ox == IX0 else 0), oz + (k % 2), 'stone_dark')
    # stalactite-ish drip from the ceiling edge of the shaft mouth
    for (sx, sy, sz) in [(5, 5, 24), (5, 5, 25), (6, 4, 25), (12, 4, 25), (4, 12, 25), (8, 4, 24)]:
        put(sx, sy, sz, 'stone_dark')

    # ---- sky layer ---------------------------------------------------------
    for x in range(IX0, IX1):
        for y in range(IY0, IY1):
            put(x, y, SKY_Z, 'sky')

    # ---- build static face layers -------------------------------------------
    back = Layer()
    front = Layer()

    keys = sorted(vox.keys(), key=lambda k: (k[0] + k[1] + k[2], k[0], k[1], k[2]))
    for (x, y, z) in keys:
        m = vox[(x, y, z)]
        base = MAT_RGB[m]
        is_sky = (m == 'sky')
        near_lip = (z < LIP_Z) and (x >= IX1 or y >= IY1)
        lay = front if near_lip else back
        # slight per-voxel tint jitter so the wall is not flat
        j = 1.0 + (rng.random() - 0.5) * 0.10
        basej = (base[0] * j, base[1] * j, base[2] * j)
        if is_sky:
            c, s = light_face((x + .5, y + .5, z + 1), (255, 255, 255), 'top')
            lay.add(cube_face_uv(x, y, z, 1.0, 'top'), c, s, 1)
            continue
        for face, nb in (('top', (x, y, z + 1)), ('right', (x + 1, y, z)), ('left', (x, y + 1, z))):
            if nb in vox:
                continue
            # face centre in world space
            if face == 'top':
                pc = (x + .5, y + .5, z + 1.0)
            elif face == 'right':
                pc = (x + 1.0, y + .5, z + .5)
            else:
                pc = (x + .5, y + 1.0, z + .5)
            c, s = light_face(pc, basej, face)
            lay.add(cube_face_uv(x, y, z, 1.0, face), c, s, 0)

    back.finalize()
    front.finalize()

    # ---- boulder -----------------------------------------------------------
    rvox = []
    cx, cy, cz = ROCK_C
    rx, ry, rz = ROCK_R
    for x in range(IX0, IX1):
        for y in range(IY0, IY1):
            for z in range(FLOOR_Z, GZ):
                d = (((x + .5 - cx) / rx) ** 2 + ((y + .5 - cy) / ry) ** 2 + ((z + .5 - cz) / rz) ** 2) ** 0.5
                n = 0.10 * math.sin(x * 1.7 + y * 2.3 + z * 1.1) + 0.07 * math.sin(x * 3.1 - z * 2.7)
                if d + n < 1.0:
                    r = rng.random()
                    m = 'rock' if r < 0.60 else ('rock_light' if r < 0.76 else 'rock_dark')
                    # crack lines running down the face of the boulder
                    cx_ = (x + 0.5 - cx) / rx
                    cz_ = (z + 0.5 - cz) / rz
                    if abs(cx_ - 0.15 - 0.35 * math.sin(cz_ * 2.6)) < 0.13 and (y + 0.5) > cy:
                        m = 'rock_dark'
                    if abs((z + 0.5 - cz) / rz - 0.30 + 0.18 * math.sin(cx_ * 4.0)) < 0.10:
                        m = 'rock_dark'
                    rvox.append((x, y, z, m))
    # crack pattern: darken voxels near a couple of lines
    sc.rock_vox = rvox
    sc.rock_seed = 4242 + SEED
    # damage order: closest to the impact point first
    imp = np.array([FARMER_XY[0], FARMER_XY[1] + 1.5, FLOOR_Z + 2.6])
    d = np.array([np.linalg.norm(np.array([v[0] + .5, v[1] + .5, v[2] + .5]) - imp) for v in rvox])
    sc.rock_order = np.argsort(d)
    sc.rock_rank = np.zeros(len(rvox), np.int32)
    sc.rock_rank[sc.rock_order] = np.arange(len(rvox))

    ROCK_N[0] = len(rvox)
    sc.vox = vox
    sc.back = back
    sc.front = front
    return sc


def rock_faces(sc, damage_k, t):
    """Rebuild the boulder's exposed faces for the remaining voxels (cheap)."""
    keep = set()
    vox = sc.vox
    for i, (x, y, z, m) in enumerate(sc.rock_vox):
        if sc.rock_rank[i] >= damage_k:
            keep.add((x, y, z))
    lay = Layer()
    for (x, y, z) in sorted(keep, key=lambda k: (k[0] + k[1] + k[2], k[0], k[1], k[2])):
        m = [v[3] for v in sc.rock_vox if (v[0], v[1], v[2]) == (x, y, z)][0]
        base = MAT_RGB[m]
        h = ((x * 73856093) ^ (y * 19349663) ^ (z * 83492791)) & 1023
        j = 0.94 + (h / 1023.0) * 0.12
        basej = (base[0] * j, base[1] * j, base[2] * j)
        for face, nb in (('top', (x, y, z + 1)), ('right', (x + 1, y, z)), ('left', (x, y + 1, z))):
            if nb in keep or (nb in vox and vox[nb] != 'sky' and nb[2] < FLOOR_Z):
                continue
            if face == 'top':
                pc = (x + .5, y + .5, z + 1.0)
            elif face == 'right':
                pc = (x + 1.0, y + .5, z + .5)
            else:
                pc = (x + .5, y + 1.0, z + .5)
            c, s = light_face(pc, basej, face)
            lay.add(cube_face_uv(x, y, z, 1.0, face), c, s, 0)
    return lay.finalize()


# ------------------------------------------------------------------ camera
# keyframes: (t, u0, v0, zoom) - (u0, v0) is the world point at the frame centre
def camera_keys():
    return [
        # hook 0-5.2: close on farmer + boulder, slow push-in, pickaxe raised
        (0.00, -0.60, -0.55, 2.70),
        (5.20, -0.60, -0.80, 2.95),
        # well 5.2-13.5: pull back to reveal the whole dry well
        (6.40, 0.00, -8.10, 1.12),
        (9.20, 0.00, -8.10, 1.15),
        # medium-wide: the shaft mouth is in frame so the day cycles read
        (10.30, 0.00, -9.80, 1.55),
        (12.60, 0.00, -9.80, 1.58),
        # dig 13.5-22.5: push in on the digging
        (13.50, -1.55, 0.50, 2.55),
        (22.50, -1.55, 0.42, 2.80),
        # spring 22.5-29.5
        (23.20, -0.80, -0.90, 2.20),
        (29.30, -0.80, -1.10, 2.30),
        # fill 29.5-35.0: pull back to show the pool rising
        (30.20, 0.00, -4.50, 1.60),
        (34.80, 0.00, -5.60, 1.52),
        # up 35.0-40.0: pull back then pan up the shaft to the daylight
        (35.60, 0.00, -6.00, 1.30),
        (37.80, 0.00, -13.90, 1.31),
        (40.00, 0.00, -14.30, 1.33),
    ]


CAMKEYS = camera_keys()


def cam_at(t):
    ks = CAMKEYS
    if t <= ks[0][0]:
        return ks[0][1:]
    for i in range(len(ks) - 1):
        t0, u0, v0, z0 = ks[i]
        t1, u1, v1, z1 = ks[i + 1]
        if t <= t1:
            p = smoothstep(t0, t1, t)
            return (lerp(u0, u1, p), lerp(v0, v1, p), lerp(z0, z1, p))
    return ks[-1][1:]


# ------------------------------------------------------------------ timeline
def daylight(t):
    """0 = deep night, 1 = full day (seen through the shaft mouth)."""
    if t < B_DIG[0]:
        return 0.58
    if t < B_DIG[1]:
        u = (t - B_DIG[0]) / 2.20
        return 0.55 + 0.45 * math.cos(2 * math.pi * u)
    if t < T_BREAK:
        return 0.70
    return lerp(0.85, 1.0, smoothstep(T_BREAK, T_BREAK + 4.0, t))


def build_impacts():
    """Swing schedule -> list of impact times."""
    imp = []
    t = 3.02
    while t < B_DIG[0] - 0.05:
        imp.append(t + 0.50)
        t += 0.78
    t = B_DIG[0] + 0.10
    while t < T_BREAK - 0.02:
        imp.append(t + 0.44)
        t += 0.66
    # the final blow that breaks the rock
    imp = [i for i in imp if i < T_BREAK - 0.25]
    imp.append(T_BREAK - 0.06)
    return imp


IMPACTS = build_impacts()
N_HITS = len(IMPACTS)
ROCK_N = [0]   # filled in build_scene


def swing_state(t):
    """Returns (psi_degrees, impact_pulse 0..1, is_swinging)."""
    if t < B_HOOK[1] - 0.05:
        # hook: pickaxe held high, small tremble + slow lift
        p = smoothstep(0.0, 0.55, t)
        psi = lerp(158.0, 170.0, p) + 2.0 * math.sin(t * 9.0) * (0.4 + 0.6 * p)
        return psi, 0.0, False
    if t < T_BREAK + 0.05:
        # find the cycle containing t
        cyc = None
        prev = None
        for i, ti in enumerate(IMPACTS):
            start = ti - (0.45 if ti < B_DIG[0] else 0.40)
            end = ti + (0.18 if ti < B_DIG[0] else 0.155)
            if start <= t <= end:
                cyc = (start, ti, end)
                break
        if cyc is None:
            # between cycles: resting low
            return 74.0 + 2.0 * math.sin(t * 5.0), 0.0, False
        start, ti, end = cyc
        if t <= ti:
            # raise then strike
            up_end = ti - 0.14
            if t <= up_end:
                p = smoothstep(start, up_end, t)
                psi = lerp(74.0, 168.0, ease_out(p))
            else:
                p = (t - up_end) / 0.14
                psi = lerp(168.0, 85.0, ease_in(p))
            return psi, 0.0, True
        else:
            p = (t - ti) / (end - ti)
            psi = lerp(85.0, 74.0, smoothstep(0, 1, p))
            return psi, max(0.0, 1.0 - p * 2.2), True
    # after the break
    p = smoothstep(T_BREAK, T_BREAK + 0.8, t)
    return lerp(85.0, 70.0, p), 0.0, False


def damage_at(t):
    """How many boulder voxels have been chipped away."""
    k = 0
    for ti in IMPACTS:
        if t >= ti and ti < T_BREAK - 0.01:
            k += 1
    # progressive: more voxels per hit later, capped so the boulder survives to the break
    n = len(IMPACTS) - 1
    if n <= 0:
        return 0
    frac = (k / n) ** 0.85 * 0.58
    return int(frac * len(ROCK_N))


# ------------------------------------------------------------------ drawing
def to_screen(uv, cam):
    u0, v0, zoom = cam
    k = S * zoom
    return ((uv[0] - u0) * k + W_F * 0.5, (uv[1] - v0) * k + H_F * 0.5)


def draw_layer(draw, layer, cam, dmult=1.0, t=0.0, mask=None, gain=1.0):
    pts = layer.pts
    col = layer.col
    sky = layer.sky
    if mask is not None:
        pts = pts[mask]
        col = col[mask]
        sky = sky[mask]
        kinds = layer.kind[mask]
    else:
        kinds = layer.kind
    if len(pts) == 0:
        return
    u0, v0, zoom = cam
    k = S * zoom
    xy = (pts - np.array([u0, v0], np.float32)) * k + np.array([W_F * 0.5, H_F * 0.5], np.float32)
    # cull faces fully outside the frame
    x0 = xy[:, :, 0].min(axis=1)
    x1 = xy[:, :, 0].max(axis=1)
    y0 = xy[:, :, 1].min(axis=1)
    y1 = xy[:, :, 1].max(axis=1)
    vis = (x1 >= -2) & (x0 <= W_F + 2) & (y1 >= -2) & (y0 <= H_F + 2)
    if not vis.all():
        xy = xy[vis]
        col = col[vis]
        sky = sky[vis]
        kinds = kinds[vis]
    if len(xy) == 0:
        return

    # per-face ordered dither keyed on screen position -> banded light falloff
    ix = ((xy[:, 0, 0] + xy[:, 2, 0]) * 0.25).astype(np.int32) & 3
    iy = ((xy[:, 0, 1] + xy[:, 2, 1]) * 0.25).astype(np.int32) & 3
    dth = (BAYER4[iy, ix] - 7.5) / 7.5          # -1 .. 1
    c = col * gain
    if kinds.any():
        skymask = kinds.astype(bool)
        c = c.copy()
        c[skymask] = col[skymask] * 0.0
        # sky faces get a per-face daylight colour
        n = int(skymask.sum())
        c[skymask] = sky[skymask] * 0.0
    c = c + sky * dmult
    c = c * (1.0 + 0.11 * dth)[:, None]
    c8 = np.clip(c, 0, 255).astype(np.uint8)

    xyr = np.rint(xy).astype(np.int32).reshape(-1).tolist()
    cf = c8.reshape(-1).tolist()
    n = len(xy)
    poly = draw.polygon
    for i in range(n):
        b = i * 8
        cc = (cf[i * 3], cf[i * 3 + 1], cf[i * 3 + 2])
        poly(xyr[b:b + 8], fill=cc, outline=cc)


def draw_sky_faces(draw, layer, cam, D):
    """Redraw the shaft-mouth sky faces with the current daylight value."""
    idx = np.nonzero(layer.kind == 1)[0]
    if len(idx) == 0:
        return
    pts = layer.pts[idx]
    u0, v0, zoom = cam
    k = S * zoom
    xy = (pts - np.array([u0, v0], np.float32)) * k + np.array([W_F * 0.5, H_F * 0.5], np.float32)
    # centre of the opening in screen space
    cx, cy = to_screen((0.0, (IX0 + IX1) * 0.5 - GZ), cam)
    night = np.array([16, 22, 46], np.float32)
    day = np.array([186, 222, 250], np.float32)
    c0 = night + (day - night) * D
    xyr = np.rint(xy).astype(np.int32).reshape(-1).tolist()
    mx = xy[:, :, 0].mean(axis=1)
    my = xy[:, :, 1].mean(axis=1)
    rad = max(8.0, 7.5 * k)
    for i in range(len(idx)):
        dd = math.hypot(mx[i] - cx, my[i] - cy) / rad
        f = clamp(1.18 - 0.55 * dd, 0.55, 1.12)
        c = np.clip(c0 * f, 0, 255).astype(np.uint8)
        cc = (int(c[0]), int(c[1]), int(c[2]))
        b = i * 8
        draw.polygon(xyr[b:b + 8], fill=cc, outline=cc)


# ---------------------------------------------------------------- character
FACES6 = [
    ((4, 5, 7, 6), (1, 0, 0), 'right'),
    ((0, 1, 3, 2), (-1, 0, 0), 'back'),
    ((2, 3, 7, 6), (0, 1, 0), 'left'),
    ((0, 1, 5, 4), (0, -1, 0), 'back'),
    ((1, 5, 7, 3), (0, 0, 1), 'top'),
    ((0, 4, 6, 2), (0, 0, -1), 'back'),
]


def box_corners(x0, y0, z0, x1, y1, z1):
    return [(x0 if (i & 4) == 0 else x1,
             y0 if (i & 2) == 0 else y1,
             z0 if (i & 1) == 0 else z1) for i in range(8)]


def rot_about_x(p, pivot, psi):
    """Swing rotation: +psi swings a hanging limb forward (+y)."""
    c, s = math.cos(psi), math.sin(psi)
    y = p[1] - pivot[1]
    z = p[2] - pivot[2]
    return (p[0], pivot[1] + y * c - z * s, pivot[2] + y * s + z * c)


def rot_n_x(n, psi):
    c, s = math.cos(psi), math.sin(psi)
    return (n[0], n[1] * c - n[2] * s, n[1] * s + n[2] * c)


def rot_about_y(p, pivot, a):
    """Tilt about the y axis: +a leans an upward limb outward (+x)."""
    c, s = math.cos(a), math.sin(a)
    x = p[0] - pivot[0]
    z = p[2] - pivot[2]
    return (pivot[0] + x * c + z * s, p[1], pivot[2] - x * s + z * c)


def rot_n_y(n, a):
    c, s = math.cos(a), math.sin(a)
    return (n[0] * c + n[2] * s, n[1], -n[0] * s + n[2] * c)


def draw_box(draw, corners, cols, cam, vis=None):
    """corners: 8 world points (order of box_corners). cols: dict face->rgb.
    vis: optional list of face indices to draw (for rotated boxes)."""
    u0, v0, zoom = cam
    k = S * zoom
    for fi, (idxs, n, key) in enumerate(FACES6):
        if key not in cols:
            continue
        if vis is not None:
            if fi not in vis:
                continue
        elif n[0] + n[1] + n[2] <= 0.001:
            continue
        poly = []
        for i in idxs:
            q = corners[i]
            poly.append((q[0] - q[1]) * k - u0 * k + W_F * 0.5)
            poly.append(((q[0] + q[1]) * 0.5 - q[2]) * k - v0 * k + H_F * 0.5)
        c = cols[key]
        cc = (int(c[0]), int(c[1]), int(c[2]))
        draw.polygon(poly, fill=cc, outline=cc)


def shade(rgb, f, warm=0.0):
    r, g, b = rgb
    return (min(255, r * f + warm * 40), min(255, g * f + warm * 18), min(255, b * f))


SKIN = (232, 172, 128)
SKIN_D = (196, 136, 98)
HAIR = (104, 64, 34)
SHIRT = (46, 132, 202)
SHIRT_D = (30, 96, 158)
DENIM = (58, 92, 156)
DENIM_D = (40, 66, 118)
BOOT = (74, 72, 80)
WOODC = (128, 84, 46)
WOODC_D = (96, 60, 32)
IRONC = (176, 182, 194)
IRONC_D = (118, 124, 140)
MOUTH = (60, 26, 30)
WHITE = (245, 245, 250)
PUPIL = (40, 78, 190)


def draw_character(draw, t, cam):
    """Voxel farmer built from oriented boxes, drawn in painter order."""
    fx, fy = FARMER_XY
    fz = FLOOR_Z
    psi_deg, pulse, swinging = swing_state(t)
    psi = math.radians(psi_deg)

    # subtle idle bob + impact squash
    bob = 0.03 * math.sin(t * 3.1)
    if not swinging and t > B_HOOK[1]:
        bob += 0.02 * math.sin(t * 6.0)
    squash = -0.10 * pulse
    lean = math.radians(-3.0 + 9.0 * pulse)
    hip = (fx, fy, fz + 2.0)

    sway = 0.045 * math.sin(t * 1.75) + 0.02 * math.sin(t * 4.3)

    def body_pt(p):
        q = rot_about_x(p, hip, lean)
        return (q[0] + sway, q[1], q[2])

    def lit(rgb, extra=1.0):
        d2 = (fx - 10.5) ** 2 + (fy - 10.4) ** 2
        f = 1.0 / (1.0 + d2 / 38.0)
        k = (0.62 + 0.50 * f) * extra
        r = rgb[0] * k * 1.05
        g = rgb[1] * k * 0.98
        b = rgb[2] * k * 0.90
        return (int(min(255, r)), int(min(255, g)), int(min(255, b)))

    def add(corners, rgb_top, rgb_left, rgb_right, rgb_back=None, xform=None):
        if xform is not None:
            corners = [xform(c) for c in corners]
        cols = {'top': rgb_top, 'left': rgb_left, 'right': rgb_right}
        if rgb_back is not None:
            cols['back'] = rgb_back
        draw_box(draw, corners, cols, cam)

    def body_box(x0, y0, z0, x1, y1, z1, rgb, f=1.0, back=0.42):
        add(box_corners(fx + x0, fy + y0, fz + z0, fx + x1, fy + y1, fz + z1),
            lit(rgb, f), lit(rgb, f * 0.76), lit(rgb, f * 0.48), lit(rgb, f * back), xform=body_pt)

    # ---- 1. legs ---------------------------------------------------------
    for sx in (-1, 1):
        x0 = 0.30 if sx > 0 else -1.52
        x1 = x0 + 1.22
        body_box(x0, -0.85, 0.44, x1, 0.85, 1.70, DENIM)
        body_box(x0 - 0.05, -0.90, 0.0, x1 + 0.05, 1.00, 0.46, BOOT, 1.05)

    # ---- 2. far (left) arm ------------------------------------------------
    body_box(-2.28, -0.52, 2.10, -1.66, 0.52, 4.00, SHIRT)
    body_box(-2.30, -0.55, 1.48, -1.64, 0.55, 2.14, SKIN, 1.02)

    # ---- 3. torso ---------------------------------------------------------
    body_box(-1.66, -0.90, 1.66, 1.66, 0.90, 4.05 + bob, SHIRT)
    body_box(-0.56, -0.56, 4.00 + bob, 0.56, 0.56, 4.32 + bob, SKIN_D, 0.95)

    # ---- 4. head ----------------------------------------------------------
    hz0 = fz + 4.25 + bob + squash
    hz1 = hz0 + 2.15
    hx0, hx1 = fx - 1.08, fx + 1.08
    hy0, hy1 = fy - 1.08, fy + 1.08
    ct, cl, cr = lit(SKIN, 1.04), lit(SKIN, 0.80), lit(SKIN, 0.50)
    add(box_corners(hx0, hy0, hz0, hx1, hy1, hz1), ct, cl, cr, lit(SKIN_D, 0.42), xform=body_pt)
    # hair: cap + fringe + back + sideburns
    ct, cl, cr = lit(HAIR, 1.05), lit(HAIR, 0.80), lit(HAIR, 0.50)
    add(box_corners(hx0 - 0.08, hy0 - 0.08, hz1 - 0.46, hx1 + 0.08, hy1 + 0.08, hz1 + 0.16),
        ct, cl, cr, lit(HAIR, 0.40), xform=body_pt)
    add(box_corners(hx0 - 0.06, hy1 - 0.30, hz1 - 0.78, hx1 + 0.06, hy1 + 0.10, hz1 - 0.44),
        ct, cl, cr, lit(HAIR, 0.40), xform=body_pt)
    add(box_corners(hx0 - 0.08, hy0 - 0.10, hz0 - 0.12, hx1 + 0.08, hy0 + 0.40, hz1 - 0.20),
        ct, cl, cr, lit(HAIR, 0.40), xform=body_pt)
    add(box_corners(hx0 - 0.08, hy0, hz0 + 0.70, hx0 + 0.05, hy0 + 0.62, hz1 - 0.20),
        ct, cl, cr, lit(HAIR, 0.40), xform=body_pt)
    add(box_corners(hx1 - 0.05, hy0, hz0 + 0.70, hx1 + 0.08, hy0 + 0.62, hz1 - 0.20),
        ct, cl, cr, lit(HAIR, 0.40), xform=body_pt)

    # ---- face details on the +y face --------------------------------------
    fy_face = hy1 + 0.012
    u0, v0, zoom = cam
    kk = S * zoom

    def quad_y(px0, px1, pz0, pz1, col):
        pts = [(px0, fy_face, pz0), (px1, fy_face, pz0), (px1, fy_face, pz1), (px0, fy_face, pz1)]
        flat = []
        for q in pts:
            u, v = proj(body_pt(q))
            flat += [int(round((u - u0) * kk + W_F * 0.5)), int(round((v - v0) * kk + H_F * 0.5))]
        draw.polygon(flat, fill=col, outline=col)

    blink = 1.0
    tb = t % 3.7
    if tb > 3.55:
        blink = 0.18
    eye_z0, eye_z1 = hz0 + 0.98, hz0 + 1.56
    eye_h = (eye_z1 - eye_z0) * blink
    ez = (eye_z0 + eye_z1) * 0.5 - eye_h * 0.5
    for (ex0, ex1, pup) in [(-0.84, -0.14, -0.62), (0.14, 0.84, 0.24)]:
        quad_y(fx + ex0, fx + ex1, ez, ez + eye_h, lit(WHITE, 1.02))
        quad_y(fx + pup, fx + pup + 0.30, ez + 0.03, ez + eye_h * 0.84, lit(PUPIL, 1.0))
    quad_y(fx - 0.88, fx - 0.12, hz0 + 1.60, hz0 + 1.74, lit(HAIR, 0.95))
    quad_y(fx + 0.12, fx + 0.88, hz0 + 1.60, hz0 + 1.74, lit(HAIR, 0.95))
    mo = 0.26 + 0.12 * pulse
    quad_y(fx - 0.42, fx + 0.42, hz0 + 0.30, hz0 + 0.30 + mo, lit(MOUTH, 1.0))

    # ---- 5. near (right) arm + pickaxe -------------------------------------
    piv = body_pt((fx + 2.20, fy, fz + 3.70 + bob))
    # the raised arm leans outward so the pickaxe clears the head
    _lift = clamp((psi_deg - 98.0) / 46.0)
    tilt = math.radians(22.0 * _lift)
    piv = (piv[0], piv[1], piv[2] + 0.66 * _lift)

    def arm_xform(p):
        return rot_about_y(rot_about_x(p, piv, psi), piv, tilt)

    def arm_norm(n):
        return rot_n_y(rot_n_x(n, psi), tilt)

    def arm_box(x0, y0, z0, x1, y1, z1, rgb, f_top=1.0, f_left=0.78, f_right=0.5):
        c8 = box_corners(piv[0] + x0, piv[1] + y0, piv[2] + z0, piv[0] + x1, piv[1] + y1, piv[2] + z1)
        c8 = [arm_xform(c) for c in c8]
        cols = {}
        vis = []
        for fi, (idxs, n, key) in enumerate(FACES6):
            rn = arm_norm(n)
            if rn[0] + rn[1] + rn[2] <= 0.001:
                continue
            f = {'top': f_top, 'left': f_left, 'right': f_right, 'back': 0.80}[key]
            cols[key] = lit(rgb, f)
            vis.append(fi)
        draw_box(draw, c8, cols, cam, vis=vis)

    arm_box(-0.34, -0.52, -1.12, 0.34, 0.52, 0.08, SHIRT)           # sleeve
    arm_box(-0.30, -0.47, -2.02, 0.30, 0.47, -1.10, SKIN)            # forearm
    arm_box(-0.38, -0.56, -2.34, 0.38, 0.56, -1.92, SKIN, 1.05, 0.82, 0.55)   # hand
    arm_box(-0.17, -0.17, -3.95, 0.17, 0.17, -2.05, WOODC, 1.05, 0.86, 0.56)  # handle
    arm_box(-1.26, -0.30, -4.32, 1.26, 0.30, -3.66, IRONC, 1.12, 0.90, 0.62)  # head bar
    arm_box(-1.72, -0.30, -4.74, -1.18, 0.30, -3.90, IRONC, 1.12, 0.88, 0.58)
    arm_box(1.18, -0.30, -4.74, 1.72, 0.30, -3.90, IRONC, 1.12, 0.88, 0.58)

    tip_local = (piv[0], piv[1], piv[2] - 4.72)
    tip = arm_xform(tip_local)
    return tip, psi_deg, pulse


# ------------------------------------------------------------------ particles
class Particles:
    def __init__(self):
        rng = np.random.default_rng(SEED + 1)
        self.chips = []     # dicts
        # rock chips for each impact before the break
        for i, ti in enumerate(IMPACTS):
            if ti >= T_BREAK - 0.01:
                continue
            for j in range(7):
                ang = rng.uniform(-0.2, 1.4)
                spd = rng.uniform(1.6, 4.2)
                self.chips.append(dict(
                    t0=ti, life=rng.uniform(0.45, 0.95),
                    x=ROCK_C[0] + rng.uniform(-0.9, 0.9),
                    y=FARMER_XY[1] + 2.0 + rng.uniform(-0.4, 0.5),
                    z=FLOOR_Z + 2.6 + rng.uniform(-0.5, 0.7),
                    vx=rng.uniform(-2.2, 2.2),
                    vy=rng.uniform(-3.2, -1.0),
                    vz=rng.uniform(1.5, 5.0),
                    size=rng.choice([0.16, 0.20, 0.26]),
                    col=rng.choice([0, 1, 2]),
                    kind='chip'))
        # the big break burst
        for j in range(44):
            th = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(0, 2.4)
            self.chips.append(dict(
                t0=T_BREAK + rng.uniform(0, 0.05),
                life=rng.uniform(0.8, 1.5),
                x=ROCK_C[0] + math.cos(th) * r,
                y=ROCK_C[1] + math.sin(th) * r * 0.8,
                z=ROCK_C[2] + rng.uniform(-1.2, 1.6),
                vx=math.cos(th) * rng.uniform(1.5, 5.5),
                vy=math.sin(th) * rng.uniform(1.5, 5.0),
                vz=rng.uniform(2.5, 9.5),
                size=rng.uniform(0.22, 0.5),
                col=rng.integers(0, 3),
                kind='chunk'))
        # water spray during the spring
        for j in range(260):
            t0 = rng.uniform(T_BREAK, B_SPR[1] + 0.3)
            self.chips.append(dict(
                t0=t0, life=rng.uniform(0.5, 1.1),
                x=ROCK_C[0] + rng.uniform(-0.5, 0.5),
                y=ROCK_C[1] + rng.uniform(-0.5, 0.5),
                z=FLOOR_Z + rng.uniform(0.2, 1.0),
                vx=rng.uniform(-1.6, 1.6),
                vy=rng.uniform(-1.6, 1.6),
                vz=rng.uniform(4.0, 10.5),
                size=rng.uniform(0.14, 0.30),
                col=3,
                kind='spray'))
        # dust motes drifting in the light beam
        for j in range(70):
            self.chips.append(dict(
                t0=-10.0, life=1e9,
                x=rng.uniform(IX0 + 0.4, IX1 - 0.4),
                y=rng.uniform(IY0 + 0.4, IY1 - 0.4),
                z=rng.uniform(FLOOR_Z + 1.0, GZ - 1.0),
                vx=rng.uniform(-0.15, 0.15),
                vy=rng.uniform(-0.15, 0.15),
                vz=rng.uniform(0.05, 0.30),
                size=rng.uniform(0.10, 0.18),
                col=4,
                kind='mote'))

    def draw(self, draw, t, cam, D):
        u0, v0, zoom = cam
        k = S * zoom
        g = 13.0
        out = []
        for p in self.chips:
            age = t - p['t0']
            if age < 0 or age > p['life']:
                continue
            if p['kind'] == 'mote':
                # slow drifting dust
                z = FLOOR_Z + 1 + ((p['z'] - FLOOR_Z - 1 + t * p['vz']) % (GZ - FLOOR_Z - 1.5))
                x = p['x'] + math.sin(t * 0.6 + p['x'] * 2.0) * 0.25
                y = p['y'] + math.cos(t * 0.5 + p['y'] * 2.0) * 0.25
                u, v = proj((x, y, z))
                sx = (u - u0) * k + W_F * 0.5
                sy = (v - v0) * k + H_F * 0.5
                a = 0.35 + 0.3 * math.sin(t * 2.0 + p['x'] * 5.0)
                c = np.array([220, 225, 235], np.float32) * (0.25 + 0.45 * D) * a
                out.append((sx, sy, max(1, int(round(p['size'] * k * 0.8))), c, 1))
                continue
            x = p['x'] + p['vx'] * age
            y = p['y'] + p['vy'] * age
            z = p['z'] + p['vz'] * age - 0.5 * g * age * age
            if z < FLOOR_Z + 0.05:
                continue
            u, v = proj((x, y, z))
            sx = (u - u0) * k + W_F * 0.5
            sy = (v - v0) * k + H_F * 0.5
            if sx < -20 or sx > W_F + 20 or sy < -20 or sy > H_F + 20:
                continue
            fade = 1.0 - (age / p['life']) ** 2.0
            if p['col'] == 3:
                c = np.array([110, 200, 255], np.float32) * (0.55 + 0.45 * fade)
            elif p['col'] == 0:
                c = np.array([168, 170, 180], np.float32) * (0.45 + 0.55 * fade)
            elif p['col'] == 1:
                c = np.array([128, 132, 148], np.float32) * (0.45 + 0.55 * fade)
            elif p['col'] == 2:
                c = np.array([198, 200, 208], np.float32) * (0.45 + 0.55 * fade)
            else:
                c = np.array([210, 214, 224], np.float32) * (0.3 + 0.4 * D)
            sz = max(1, int(round(p['size'] * k)))
            out.append((sx, sy, sz, c, 0))
        out.sort(key=lambda r: r[4])
        for sx, sy, sz, c, is_mote in out:
            cc = tuple(int(min(255, max(0, v))) for v in c)
            draw.rectangle([sx - sz * 0.5, sy - sz * 0.5, sx + sz * 0.5, sy + sz * 0.5], fill=cc)
            if sz >= 4 and not is_mote:
                hi = tuple(int(min(255, v * 1.35)) for v in cc)
                draw.rectangle([sx - sz * 0.5, sy - sz * 0.5, sx - sz * 0.5 + max(1, sz * 0.4), sy - sz * 0.5 + max(1, sz * 0.4)], fill=hi)


# ------------------------------------------------------------------ water
def water_level(t):
    """Height of the pool above the floor."""
    if t < T_BREAK:
        return 0.0
    return 1.05 * smoothstep(T_BREAK + 0.15, B_SPR[1] - 0.4, t)


def draw_water(draw, t, cam, D, front=False):
    h = water_level(t)
    if h <= 0.01:
        return
    u0, v0, zoom = cam
    k = S * zoom
    top_z = FLOOR_Z + h
    fx, fy = FARMER_XY
    for x in range(IX0, IX1):
        for y in range(IY0, IY1):
            if (x + y) > (fx + fy + 0.8) and not front:
                continue
            if (x + y) <= (fx + fy + 0.8) and front:
                continue
            wv = 0.5 + 0.5 * math.sin(x * 0.9 + y * 0.7 - t * 2.6) * math.sin(y * 1.3 - t * 1.9 + 1.0)
            # top face
            pts = [(x, y, top_z), (x + 1, y, top_z), (x + 1, y + 1, top_z), (x, y + 1, top_z)]
            flat = []
            for q in pts:
                u, v = proj(q)
                flat += [int(round((u - u0) * k + W_F * 0.5)), int(round((v - v0) * k + H_F * 0.5))]
            c = np.array([14, 62, 138], np.float32) + np.array([38, 84, 74], np.float32) * wv
            # darker at the pool edges (fake depth / shore shading)
            edge = min(x - IX0, IX1 - 1 - x, y - IY0, IY1 - 1 - y)
            back = (x - IX0 + y - IY0) / 18.0
            c = c * (0.52 + 0.48 * min(1.0, (edge + 0.4) / 2.6)) * (0.88 - 0.22 * back) * (0.85 + 0.25 * D)
            cc = tuple(int(min(255, v)) for v in c)
            draw.polygon(flat, fill=cc, outline=cc)
            # sparkle
            if wv > 0.93 and ((x * 7 + y * 13) % 5 == 0):
                cu, cv = proj((x + 0.5, y + 0.5, top_z))
                sx = (cu - u0) * k + W_F * 0.5
                sy = (cv - v0) * k + H_F * 0.5
                draw.rectangle([sx - k * 0.20, sy - k * 0.09, sx + k * 0.20, sy + k * 0.09],
                               fill=(150, 214, 255))
            # front faces (the +y side of the front-most row, and +x side)
            if y == IY1 - 1 or (x, y + 1) not in [(a, b) for a in range(IX0, IX1) for b in range(IY0, IY1)]:
                pass
    # visible side faces along the near edges of the pool (drawn only in 'front' pass)
    if front:
        for (x, y, face) in [(x, IY1 - 1, 'left') for x in range(IX0, IX1)] + [(IX1 - 1, y, 'right') for y in range(IY0, IY1)]:
            pts = cube_face_uv(x, y, FLOOR_Z, 1.0, face)
            # clamp the top of the face to top_z
            flat = []
            for (u, v) in pts:
                flat += [int(round((u - u0) * k + W_F * 0.5)), int(round((v - v0) * k + H_F * 0.5))]
            cc = (18, 60, 132)
            draw.polygon(flat, fill=cc, outline=cc)


def draw_spring(draw, t, cam, D):
    """Water jet bursting up where the rock was."""
    if t < T_BREAK:
        return
    age = t - T_BREAK
    hgt = 12.5 * ease_out(clamp(age / 0.5)) * (0.36 + 0.64 * (1.0 - smoothstep(0.6, 2.5, age)))
    hgt *= 1.0 + 0.05 * math.sin(t * 15.0)
    if hgt < 0.2:
        return
    cx, cy = ROCK_C[0], ROCK_C[1]
    n = int(hgt / 0.36)
    for i in range(n):
        f = i / max(1, n - 1)
        zz = FLOOR_Z + 0.05 + i * 0.36
        rad = 0.46 * (1.0 - 0.60 * f) + 0.08
        # three-ish cubes across the jet, wobbling
        for k in range(3):
            ang = k * 2.094 + i * 0.95 - t * 3.4
            ox = math.cos(ang) * rad * 0.75 + 0.12 * math.sin(t * 7.0 + i * 0.4)
            oy = math.sin(ang) * rad * 0.75 + 0.12 * math.cos(t * 6.3 + i * 0.5)
            sz = (0.52 - 0.34 * f) * (0.80 + 0.45 * math.sin(i * 2.3 + k * 3.1))
            x = cx + ox - sz * 0.5
            y = cy + oy - sz * 0.5
            col = np.array([46, 132, 232], np.float32) * (0.80 + 0.30 * (1 - f))
            if (i + k) % 4 == 0:
                col = col + np.array([120, 90, 20], np.float32)
            c8 = box_corners(x, y, zz, x + sz, y + sz, zz + sz * 1.15)
            cols = {'top': tuple(np.clip(col * 1.30, 0, 255)), 'left': tuple(np.clip(col * 0.92, 0, 255)),
                    'right': tuple(np.clip(col * 0.60, 0, 255)), 'back': tuple(np.clip(col * 0.38, 0, 255))}
            draw_box(draw, c8, cols, cam)
    # splash crown at the top of the jet
    top_z = FLOOR_Z + 0.05 + hgt
    for j in range(9):
        ang = j * 0.70 + t * 2.4
        rr = 0.42 + 0.34 * math.sin(t * 11.0 + j * 1.3)
        x = cx + math.cos(ang) * rr - 0.15
        y = cy + math.sin(ang) * rr - 0.15
        z = top_z + 0.34 * math.sin(t * 16.0 + j * 1.7) - 0.55
        c8 = box_corners(x, y, z, x + 0.26, y + 0.26, z + 0.26)
        col = np.array([150, 205, 252], np.float32)
        cols = {'top': tuple(col), 'left': tuple(col * 0.84), 'right': tuple(col * 0.62), 'back': tuple(col * 0.4)}
        draw_box(draw, c8, cols, cam)


# ------------------------------------------------------------------ torches
def draw_torches(draw, t, cam, glow_list):
    u0, v0, zoom = cam
    k = S * zoom
    for i, (tp, tc, trad, tint) in enumerate(TORCHES):
        x, y, z = tp
        fl = 0.86 + 0.14 * math.sin(t * 17.0 + i * 2.1) + 0.06 * math.sin(t * 29.0 + i)
        # stick
        if i < 2:
            # wall torch: short stubby stick
            bx, by, bz = x, y, z - 0.75
            c8 = box_corners(bx - 0.12, by - 0.12, bz, bx + 0.12, by + 0.12, bz + 0.8)
        else:
            # standing torch on the floor
            bx, by, bz = x - 0.1, y - 0.1, FLOOR_Z
            c8 = box_corners(bx, by, bz, bx + 0.2, by + 0.2, bz + 1.15)
        cols = {'top': (96, 60, 34), 'left': (120, 78, 44), 'right': (70, 42, 22), 'back': (50, 30, 18)}
        draw_box(draw, c8, cols, cam)
        # flame: 3 stacked cubes
        for j in range(3):
            s = 0.34 - 0.09 * j
            zz = z - 0.08 + j * 0.26
            jx = 0.05 * math.sin(t * 21 + j * 2.3 + i)
            c8 = box_corners(x - s * 0.5 + jx, y - s * 0.5 + jx * 0.6, zz, x + s * 0.5 + jx, y + s * 0.5 + jx * 0.6, zz + 0.30)
            if j == 0:
                col = (255, 170, 60)
            elif j == 1:
                col = (255, 216, 120)
            else:
                col = (255, 248, 206)
            cc = tuple(int(min(255, c * fl)) for c in col)
            draw_box(draw, c8, {'top': cc, 'left': cc, 'right': tuple(int(c * 0.72) for c in cc),
                                'back': tuple(int(c * 0.5) for c in cc)}, cam)
        # register glow (screen space) for the additive pass
        cu, cv = proj((x, y, z + 0.3))
        sx = (cu - u0) * k + W_F * 0.5
        sy = (cv - v0) * k + H_F * 0.5
        glow_list.append((sx, sy, trad * k * 0.55, fl * tint))


# ------------------------------------------------------------------ post fx
def make_bg():
    yy = np.linspace(0.0, 1.0, H_F, dtype=np.float32)[:, None, None]
    top = np.array([8, 9, 15], np.float32)
    bot = np.array([17, 16, 24], np.float32)
    bg = top + (bot - top) * yy
    bg = np.broadcast_to(bg, (H_F, W_F, 3)).copy()
    rng = np.random.default_rng(SEED + 2)
    n = rng.normal(0, 1.6, (H_F, W_F, 1)).astype(np.float32)
    bg += n
    return bg


BG = None
YY = np.arange(H_F, dtype=np.float32)[:, None]
XX = np.arange(W_F, dtype=np.float32)[None, :]
VIG = None


def make_vignette():
    cx, cy = W_F * 0.5, H_F * 0.52
    r = np.sqrt(((XX - cx) / (W_F * 0.62)) ** 2 + ((YY - cy) / (H_F * 0.62)) ** 2)
    v = np.clip(1.06 - 0.55 * np.clip(r - 0.35, 0, 2) ** 1.6, 0.30, 1.0)
    # top scrim: the top ~22% of the frame stays calm and dark (title-safe band)
    ramp = np.clip((YY - H_F * 0.015) / (H_F * 0.235), 0.0, 1.0)
    scrim = 0.10 + 0.90 * (ramp ** 1.35)
    v = v * scrim
    return v.astype(np.float32)


def add_glow(arr, gx, gy, rad, col, strength):
    """Additive radial glow with an ordered-dither falloff (pixel-art style)."""
    x0 = int(max(0, gx - rad * 2.2))
    x1 = int(min(W_F, gx + rad * 2.2 + 1))
    y0 = int(max(0, gy - rad * 2.2))
    y1 = int(min(H_F, gy + rad * 2.2 + 1))
    if x1 <= x0 or y1 <= y0:
        return
    xs = XX[:, x0:x1]
    ys = YY[y0:y1, :]
    d = np.sqrt((xs - gx) ** 2 + (ys - gy) ** 2) / max(1e-3, rad)
    f = np.clip(1.0 - d, 0, 1) ** 2.0
    # ordered dither threshold -> stepped, pixel-art falloff
    thr = (BAYER4[(np.arange(y0, y1)[:, None] & 3), (np.arange(x0, x1)[None, :] & 3)] + 0.5) / 16.0
    f = np.clip((f - thr * 0.55) * 1.9, 0, 1)
    arr[y0:y1, x0:x1] += f[..., None] * (np.asarray(col, np.float32) * strength)


def beam_map(cam, D, t):
    """Volumetric daylight shaft falling from the shaft mouth to the floor."""
    u0, v0, zoom = cam
    k = S * zoom
    cu, cv = to_screen((0.0, (IX0 + IX1) * 0.5 - GZ), cam)          # mouth centre
    fu, fv = to_screen((0.0, (IX0 + IX1) * 0.5 - FLOOR_Z), cam)     # where it lands
    v_mouth = (IX0 + IX1) * 0.5 - GZ
    v_floor = (IX0 + IX1) * 0.5 - FLOOR_Z
    v = (YY - H_F * 0.5) / k + v0
    u = (XX - W_F * 0.5) / k + u0
    # cone widening downward, wobbling slightly
    depth = np.clip(v - v_mouth, 0, None)
    half = 4.4 + 0.16 * depth + 0.5 * np.sin(t * 0.9)
    prof = np.exp(-(np.abs(u) / half) ** 3.2)
    fall = np.exp(-depth / 17.0)
    fall *= (v > v_mouth - 0.5) * (v < v_floor + 1.5)
    b = prof * fall * D
    # dither
    thr = (BAYER4[(np.arange(H_F)[:, None] & 3), (np.arange(W_F)[None, :] & 3)] + 0.5) / 16.0
    b = np.clip((b - thr * 0.30) * 1.45, 0, 1)
    return b.astype(np.float32)


def dither_quant(arr, levels=28.0):
    thr = (BAYER4[(np.arange(H_F)[:, None] & 3), (np.arange(W_F)[None, :] & 3)] + 0.5) / 16.0
    step = 255.0 / levels
    return np.clip(np.floor(arr / step + thr[..., None]) * step, 0, 255)


def shake_at(t):
    """Small screen-space jolt on each pickaxe impact (base-res pixels)."""
    dx = dy = 0.0
    for ti in IMPACTS:
        a = t - ti
        if 0.0 <= a < 0.17:
            f = (1.0 - a / 0.17) ** 1.5
            big = (ti >= T_BREAK - 0.01)
            amp = 2.2 if big else 1.0
            dx += amp * f * math.sin(a * 95.0)
            dy += amp * f * math.cos(a * 78.0)
    return dx, dy


# ------------------------------------------------------------------ frame
def render_frame(t, sc, parts, quality=1.0):
    global BG, VIG
    if BG is None:
        BG = make_bg()
        VIG = make_vignette()
    cam = cam_at(t)
    sx_, sy_ = shake_at(t)
    if sx_ or sy_:
        kk_ = S * cam[2]
        cam = (cam[0] - sx_ / kk_, cam[1] - sy_ / kk_, cam[2])
    D = daylight(t)
    img = Image.fromarray(np.clip(BG, 0, 255).astype(np.uint8), 'RGB')
    draw = ImageDraw.Draw(img)

    # --- static world (back walls, floor, walls) ---------------------------
    draw_layer(draw, sc.back, cam, dmult=D)
    draw_sky_faces(draw, sc.back, cam, D)

    # --- boulder -----------------------------------------------------------
    dk = damage_at(t)
    if t < T_BREAK + 0.02:
        rf = rock_faces(sc, dk, t)
        draw_layer(draw, rf, cam, dmult=D)

    # --- water / spring ----------------------------------------------------
    draw_water(draw, t, cam, D, front=False)
    draw_spring(draw, t, cam, D)

    # --- character ---------------------------------------------------------
    tip, psi_deg, pulse = draw_character(draw, t, cam)

    # --- particles ---------------------------------------------------------
    parts.draw(draw, t, cam, D)

    # --- water in front of the farmer + near rim ---------------------------
    draw_water(draw, t, cam, D, front=True)
    draw_layer(draw, sc.front, cam, dmult=D)

    # --- torches + glows ---------------------------------------------------
    glows = []
    draw_torches(draw, t, cam, glows)

    # --- post: numpy --------------------------------------------------------
    arr = np.asarray(img, np.float32).copy()
    # torch glows (additive, dithered)
    for (gx, gy, rad, st) in glows:
        add_glow(arr, gx, gy, rad, (255, 146, 56), 0.36 * st)
    # daylight shaft
    bm = beam_map(cam, D, t)
    arr += bm[..., None] * np.array([130, 175, 225], np.float32) * 0.32
    # impact flash near the tip
    if pulse > 0.01 and t < T_BREAK:
        u0, v0, zoom = cam
        k = S * zoom
        tu, tv = proj(tip)
        sx = (tu - u0) * k + W_F * 0.5
        sy = (tv - v0) * k + H_F * 0.5
        add_glow(arr, sx, sy, 22 * zoom, (255, 220, 160), 0.55 * pulse)
    # break flash
    if T_BREAK - 0.02 <= t < T_BREAK + 0.22:
        f = max(0.0, 1.0 - (t - T_BREAK) / 0.22)
        u0, v0, zoom = cam
        k = S * zoom
        bu, bv = proj((ROCK_C[0], ROCK_C[1], ROCK_C[2] + 1.0))
        add_glow(arr, (bu - u0) * k + W_F * 0.5, (bv - v0) * k + H_F * 0.5,
                 26 * zoom, (190, 228, 255), 0.58 * f * f)
    # grade
    arr *= VIG[..., None]
    arr = arr * (1.06 * (0.92 + 0.14 * D)) + 4.0
    arr = dither_quant(arr, 30.0)
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), 'RGB')
    if UP != 1:
        out = out.resize((W_F * UP, H_F * UP), Image.NEAREST)
    return out



# ================================================================== story bank
import json
import random
import subprocess
import wave
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
STORY_FILE = os.path.join(HERE, "voxel_stories.json")

W, H = W_F * UP, H_F * UP
CREAM = (255, 246, 220)
DARK = (10, 14, 34)
ACCENT = (255, 214, 120)
SOFT = (206, 214, 240)
RED_PILL = (222, 30, 26)
WHITE = (255, 255, 255)
TEXT_AT = 120

# beat start fractions, in the 40 s reference timeline (scaled by duration / 40)
BEAT_FRACTIONS = (0.0, 5.2, 13.5, 22.5, 29.5, 35.0)


def _find_font(cands, prefix):
    for p in cands:
        if os.path.exists(p):
            return p
    for dp, _, fs in os.walk("/usr/share/fonts"):
        for f in sorted(fs):
            if f.startswith(prefix) and f.endswith(".ttf"):
                return os.path.join(dp, f)
    raise SystemExit("font not found: %s (install fonts-noto-core / fonts-dejavu-core)" % prefix)


TAM_B = _find_font(["/usr/share/fonts/truetype/noto/NotoSansTamil-Bold.ttf"], "NotoSansTamil-Bold")
LAT_B = _find_font(["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"], "DejaVuSans-Bold")

_fc = {}


def F(path, size):
    k = (path, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, size)
    return _fc[k]


def text_w(s, f):
    return f.getbbox(s)[2] - f.getbbox(s)[0]


def fit_size(lines, path, start, max_w=860, min_size=40):
    s = start
    while s > min_size:
        f = F(path, s)
        if max(text_w(l, f) for l in lines) <= max_w:
            break
        s -= 2
    return s


def layer(lines, path, size, fill, stroke=8, stroke_fill=DARK, gap=8):
    f = F(path, size)
    asc, desc = f.getmetrics()
    lh = asc + desc + gap
    w = max(text_w(l, f) for l in lines) + 2 * stroke + 8
    h = lh * len(lines) + 2 * stroke
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(lay)
    for i, l in enumerate(lines):
        lw = text_w(l, f)
        x = (w - lw) // 2 - f.getbbox(l)[0]
        dd.text((x, i * lh + stroke), l, font=f, fill=fill + (255,),
                stroke_width=stroke, stroke_fill=stroke_fill + (255,))
    return lay


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def centered(img, lay, y, dy=0, alpha=1.0):
    if alpha < 0.99:
        lay = lay.copy()
        al = lay.getchannel("A").point(lambda v: int(v * alpha))
        lay.putalpha(al)
    img.alpha_composite(lay, (int((W - lay.width) / 2), int(y + dy)))


def pill(img, cx, cy, w, h, txt, size=54, k=1.0):
    ww, hh = int(w * k), int(h * k)
    if ww < 10 or hh < 10:
        return
    lay = Image.new("RGBA", (ww + 20, hh + 20), (0, 0, 0, 0))
    dd = ImageDraw.Draw(lay)
    dd.rounded_rectangle((10, 10, 10 + ww, 10 + hh), radius=hh // 2, fill=RED_PILL + (255,))
    dd.rounded_rectangle((10 + 6, 10 + 6, 10 + ww - 6, 10 + hh - 6), radius=hh // 2,
                         outline=(255, 120, 110, 255), width=4)
    f = F(LAT_B, int(size * k))
    bb = f.getbbox(txt)
    tw = bb[2] - bb[0]
    dd.text((10 + (ww - tw) // 2 - bb[0], 10 + (hh - (bb[3] - bb[1])) // 2 - bb[1]),
            txt, font=f, fill=WHITE + (255,))
    img.alpha_composite(lay, (int(cx - lay.width / 2), int(cy - lay.height / 2)))


class Captions:
    """burned Tamil beat captions + the channel end card"""

    def __init__(self, story, scale):
        self.scale = scale
        self.starts = [b * scale for b in BEAT_FRACTIONS]
        self.duration = 40.0 * scale
        self.layers = []
        for i, b in enumerate(story["beats"][:5]):
            lines = b["screen"]
            size = 104 if i == 0 else (84 if i == 3 else 78)
            fill = ACCENT if i in (3, 4) else CREAM
            self.layers.append(layer(lines, TAM_B, fit_size(lines, TAM_B, size, 860),
                                     fill, 10 if i == 0 else 9))
        self.end1 = layer(["New Shorts daily on YouTube"], LAT_B, 62, CREAM, 8)
        self.end2 = layer(["@bossbaby449"], LAT_B, 62, ACCENT, 8)
        self.end3 = layer(["Follow on Instagram"], LAT_B, 50, CREAM, 8)
        self.end4 = layer(["@bossbaby25567"], LAT_B, 56, ACCENT, 8)
        self.end5 = layer(["தினமும் புதிய கதைகள்"], TAM_B, 52, SOFT, 8)

    def draw(self, img, t):
        rgba = img.convert("RGBA")
        for i in range(5):
            a = self.starts[i]
            b = self.starts[i + 1]
            if a <= t < b:
                tl = t - a
                if i == 0:
                    centered(rgba, self.layers[0], TEXT_AT)
                else:
                    k = ease_out(tl / 0.32)
                    centered(rgba, self.layers[i], TEXT_AT + 16, dy=int(26 * (1 - k)), alpha=k)
                return rgba.convert("RGB")
        if t >= self.starts[5]:
            tl = t - self.starts[5]
            e = ease_out(tl / 0.35)
            centered(rgba, self.end1, 300, dy=int(30 * (1 - e)), alpha=e)
            e2 = ease_out((tl - 0.25) / 0.30)
            if e2 > 0:
                kk = 0.9 + 0.1 * e2 + 0.02 * math.sin(tl * 5.0) * e2
                pill(rgba, 540, 470, 560, 132, "SUBSCRIBE", size=54, k=kk)
            e3 = ease_out((tl - 0.55) / 0.30)
            if e3 > 0:
                centered(rgba, self.end2, 580, dy=int(24 * (1 - e3)), alpha=e3)
            e4 = ease_out((tl - 0.80) / 0.30)
            if e4 > 0:
                centered(rgba, self.end3, 730, dy=int(24 * (1 - e4)), alpha=e4)
                centered(rgba, self.end4, 812, dy=int(24 * (1 - e4)), alpha=e4)
            e5 = ease_out((tl - 1.05) / 0.30)
            if e5 > 0:
                centered(rgba, self.end5, 960, dy=int(24 * (1 - e5)), alpha=e5)
        return rgba.convert("RGB")


def load_story(story_id):
    with open(STORY_FILE, encoding="utf-8") as f:
        bank = json.load(f)
    for s in bank["stories"]:
        if s["id"] == story_id:
            return s
    raise SystemExit("unknown story id %r — have: %s" % (story_id, [s["id"] for s in bank["stories"]]))


# ================================================================== voice
HF_REPO = "sulabhkatiyar/indic-tiny-tts-tamil"


def ensure_tts():
    """the CC-BY 4.0 local Tamil voice model (onnx, CPU) — clone + fetch the LFS files once"""
    d = os.environ.get("HF_TTS_DIR") or os.path.join(HERE, "hf-tts")
    need = ["onnx/text_encoder.onnx", "onnx/flow_decoder.onnx", "onnx/vocoder.onnx", "config.json"]
    ok = all(os.path.exists(os.path.join(d, f)) and os.path.getsize(os.path.join(d, f)) > 1000 for f in need)
    if not ok:
        if not os.path.exists(os.path.join(d, ".git")):
            subprocess.run(["git", "clone", "--depth", "1", "https://huggingface.co/" + HF_REPO, d], check=True)
        for dp, _, fs in os.walk(d):
            if "/.git" in dp:
                continue
            for fn in fs:
                q = os.path.join(dp, fn)
                if os.path.getsize(q) < 200 and open(q, "rb").read(60).startswith(b"version https://git-lfs"):
                    rel = os.path.relpath(q, d)
                    if rel.endswith(".safetensors") or rel.startswith("assets/"):
                        continue
                    subprocess.run(["curl", "-sL", "-o", q,
                                    "https://huggingface.co/%s/resolve/main/%s" % (HF_REPO, rel)], check=True)
    if d not in sys.path:
        sys.path.insert(0, d)
    return d


def music_bed(n, sr, duration):
    t = np.arange(n, dtype=np.float32) / sr
    sa = 146.83
    pad = (0.50 * np.sin(2 * np.pi * sa * t) + 0.32 * np.sin(2 * np.pi * sa * 1.5 * t)
           + 0.18 * np.sin(2 * np.pi * sa * 2.0 * t))
    pad *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t)
    y = pad.astype(np.float32) * 0.5
    for k, tt in enumerate(np.arange(0.6, duration - 1.0, 2.6)):
        i0 = int(tt * sr)
        if i0 >= n:
            break
        seg = t[i0:] - tt
        f = sa * (2.0 if k % 2 else 1.5)
        bell = (np.sin(2 * np.pi * f * seg) + 0.4 * np.sin(2 * np.pi * f * 2 * seg)) * np.exp(-seg / 1.4)
        y[i0:] += 0.35 * bell.astype(np.float32)
    y /= (np.sqrt((y ** 2).mean()) or 1.0)
    y = np.clip(y, -2.5, 2.5)
    fi, fo = int(0.9 * sr), int(2.2 * sr)
    y[:fi] *= np.linspace(0, 1, fi)
    y[-fo:] *= np.linspace(1, 0, fo)
    return y


def _sfx(kind, sr):
    """tiny synthesized sound effect: dig / water / bird"""
    rng = np.random.default_rng(abs(hash(kind)) % 9999)
    if kind == "dig":
        n = int(0.18 * sr)
        y = rng.standard_normal(n).astype(np.float32) * np.exp(-np.linspace(0, 6, n))
        y += 0.5 * np.sin(2 * np.pi * 95 * np.arange(n) / sr) * np.exp(-np.linspace(0, 8, n))
    elif kind == "roar":
        n = int(0.85 * sr)
        t = np.arange(n) / sr
        f = 78 + 46 * np.exp(-t * 3.0)
        y = (np.sin(2 * np.pi * np.cumsum(f) / sr) * (0.55 + 0.45 * np.sin(2 * np.pi * 13 * t)) * np.exp(-t * 2.0))
        y += 0.45 * rng.standard_normal(n).astype(np.float32) * np.exp(-t * 3.5)
    elif kind == "rustle":
        n = int(0.42 * sr)
        t = np.arange(n) / sr
        y = rng.standard_normal(n).astype(np.float32) * (0.4 + 0.6 * np.abs(np.sin(2 * np.pi * 7 * t))) * np.exp(-t * 6)
    elif kind == "thud":
        n = int(0.26 * sr)
        t = np.arange(n) / sr
        y = np.sin(2 * np.pi * (70 + 60 * np.exp(-t * 25)) * t) * np.exp(-t * 16)
    elif kind == "sniff":
        n = int(0.30 * sr)
        t = np.arange(n) / sr
        y = (rng.standard_normal(n).astype(np.float32) * (0.5 + 0.5 * np.sin(2 * np.pi * 4 * t)) * np.exp(-t * 9))
    elif kind == "water":
        n = int(1.1 * sr)
        t = np.arange(n) / sr
        y = rng.standard_normal(n).astype(np.float32) * (0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 6.5 * t))) * np.exp(-t * 1.2)
    elif kind == "bell":
        n = int(0.95 * sr)
        t = np.arange(n) / sr
        y = np.zeros(n, np.float32)
        for f0, a, d in ((1568.0, 1.0, 2.6), (2349.0, 0.55, 3.6), (3136.0, 0.30, 5.0)):
            y += a * np.sin(2 * np.pi * f0 * t) * np.exp(-t * d)
        y *= 1.0 + 0.30 * np.sin(2 * np.pi * 7.0 * t)
    elif kind == "squeak":
        n = int(0.20 * sr)
        t = np.arange(n) / sr
        f = 1500 + 900 * np.sin(2 * np.pi * 16 * t)
        y = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 14)
    else:
        n = int(0.32 * sr)
        t = np.arange(n) / sr
        f = 2500 + 900 * np.sin(2 * np.pi * 9 * t)
        y = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 8)
    y = y.astype(np.float32)
    return (y / (float(np.max(np.abs(y))) or 1.0) * 0.14).astype(np.float32)


def build_audio(story, duration, scale, out_wav):
    """6 Tamil clips at the beat starts + the music bed -> 16-bit mono wav"""
    d = ensure_tts()
    from indic_tiny_tts import TinyTTSOnnx
    tts = TinyTTSOnnx.from_pretrained(d, threads=max(1, os.cpu_count() or 2))
    sr = int(tts.sample_rate)
    n = int(sr * duration)
    track = np.zeros(n, np.float32)
    starts = [b * scale for b in BEAT_FRACTIONS]
    cast = {c.get("id"): c for c in story.get("cast", [])}
    for i, b in enumerate(story["beats"]):
        who = cast.get(b.get("speaker") or "", {})
        voice = who.get("voice", "male")
        speed = float(who.get("speed", 1.0))
        wav = np.asarray(tts.synthesize(b["vo"], voice=voice, speed=speed), dtype=np.float32).reshape(-1)
        st = int(starts[i] * sr)
        en = min(n, st + len(wav))
        track[st:en] += wav[:en - st]
        print("voice %d [%s %s x%.2f]: %.2f s at %.2f s (beat ends %.2f s)" % (
            i + 1, b.get("speaker", "-"), voice, speed,
            len(wav) / sr, starts[i], starts[i + 1] if i < 5 else duration), flush=True)
        if len(wav) / sr > (starts[i + 1] if i < 5 else duration) - starts[i]:
            print("  WARNING: clip %d overruns its beat window" % (i + 1), flush=True)
    for s_ in story.get("sfx", []):
        clip = _sfx(s_["kind"], sr)
        st = int(float(s_["t"]) * scale * sr)
        en = min(n, st + len(clip))
        if en > st:
            track[st:en] += clip[:en - st]
    fade = int(sr * 0.005)
    for a in starts:
        st = int(a * sr)
        track[st:st + fade] *= np.linspace(0, 1, fade)
    peak = float(np.max(np.abs(track))) or 1.0
    vrms = float(np.sqrt((track ** 2).mean())) or 1.0
    track = track / peak * 0.89 * 32767.0
    bed = music_bed(n, sr, duration)
    track = track + bed * (vrms / peak) * 0.89 * 32767.0 * 0.10
    track = np.clip(track, -32767, 32767)
    w = wave.open(out_wav, "wb")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes(track.astype(np.int16).tobytes())
    w.close()
    print("wrote", out_wav, "%.1f s" % (n / sr), flush=True)


# ================================================================== render (multiprocessing)
_G = {}


def _init_worker(story, scale, outdir):
    _G["set"] = story.get("set", "well")
    if _G["set"] in ("garden", "river", "forest", "kitchen", "pond", "coop", "caps"):
        _G["mod"] = __import__("set_" + _G["set"])
        _G["sc"] = None
        _G["parts"] = None
    else:
        _G["sc"] = build_scene()
        _G["parts"] = Particles()
    _G["cap"] = Captions(story, scale)
    _G["scale"] = scale
    _G["outdir"] = outdir


def _render_chunk(rng):
    a, b = rng
    sc, parts, cap = _G["sc"], _G["parts"], _G["cap"]
    scale, outdir = _G["scale"], _G["outdir"]
    for i in range(a, b):
        t_new = i / FPS
        if _G.get("mod") is not None:
            img = _G["mod"].render(t_new / scale)
        else:
            img = render_frame(t_new / scale, sc, parts)
        img = cap.draw(img, t_new)
        img.save(os.path.join(outdir, "f_%05d.png" % i))
    return b - a


def encode(frames_dir, wav_path, out_path, duration):
    """H.264 High + AAC, faststart. Falls back to a lighter x264 preset if the box is short of RAM."""
    base = ["ffmpeg", "-y", "-loglevel", "error",
            "-framerate", str(FPS), "-i", os.path.join(frames_dir, "f_%05d.png"),
            "-i", wav_path,
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
            "-c:v", "libx264",
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-t", "%.3f" % duration, "-movflags", "+faststart"]
    last = None
    for preset in ("medium", "fast", "veryfast"):
        cmd = base + ["-preset", preset, out_path]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0:
            print("wrote", out_path, "(preset %s)" % preset, flush=True)
            return
        last = r.stderr[-400:]
        print("encode failed with preset %s: %s" % (preset, last.strip()[:200]), flush=True)
    raise SystemExit("ffmpeg encode failed: %s" % last)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--story-id", default="velappan_well")
    ap.add_argument("--duration", type=float, default=48.0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="out/voxel_short.mp4")
    ap.add_argument("--frames-dir", default="out/frames")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--stills", default="", help="comma separated seconds (new timeline) — writes stills only")
    ap.add_argument("--no-audio", action="store_true")
    args = ap.parse_args()

    if not (38.0 <= args.duration <= 50.0):
        raise SystemExit("duration must be 38-50 s (got %s)" % args.duration)

    global SEED
    SEED = int(args.seed)
    random.seed(SEED)
    np.random.seed(SEED % (2 ** 31))

    scale = args.duration / 40.0
    nframes = int(round(args.duration * FPS))
    story = load_story(args.story_id)
    print("story %s | %s | %.1f s | %d frames | scale %.3f | seed %d" % (
        story["id"], story["title"], args.duration, nframes, scale, SEED), flush=True)

    t0 = time.time()
    sc = build_scene()
    parts = Particles()
    cap = Captions(story, scale)
    print("scene built in %.2f s (faces %d)" % (time.time() - t0, len(sc.back) + len(sc.front)), flush=True)

    if args.stills:
        os.makedirs("out/stills", exist_ok=True)
        gset = None
        if story.get("set", "well") in ("garden", "river", "forest", "kitchen", "pond", "coop", "caps"):
            gset = __import__("set_" + story.get("set", "well"))
        for ts in args.stills.split(","):
            t_new = float(ts)
            frame = gset.render(t_new / scale) if gset is not None else render_frame(t_new / scale, sc, parts)
            img = cap.draw(frame, t_new)
            p = "out/stills/still_%05.2f.png" % t_new
            img.save(p)
            print("still", p, flush=True)
        return

    os.makedirs(args.frames_dir, exist_ok=True)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)

    # ---- frames (parallel across the 4 runner cores)
    workers = max(1, min(int(args.workers), 8))
    step = max(1, (nframes + workers * 4 - 1) // (workers * 4))
    chunks = [(a, min(nframes, a + step)) for a in range(0, nframes, step)]
    t0 = time.time()
    with Pool(workers, initializer=_init_worker, initargs=(story, scale, args.frames_dir)) as pool:
        done = 0
        for k in pool.imap_unordered(_render_chunk, chunks):
            done += k
            if done % (workers * 30) < k:
                print("frames %d / %d  (%.0f s)" % (done, nframes, time.time() - t0), flush=True)
    print("frames done in %.1f s" % (time.time() - t0), flush=True)

    # ---- audio
    wav = os.path.join(os.path.dirname(args.out) or ".", "vo.wav")
    if args.no_audio:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        "anullsrc=r=44100:cl=mono", "-t", "%.3f" % args.duration, wav], check=True)
    else:
        build_audio(story, args.duration, scale, wav)

    # ---- encode + verify
    encode(args.frames_dir, wav, args.out, args.duration)
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                              "format=duration,size:stream=codec_name,width,height,r_frame_rate",
                              "-of", "default=noprint_wrappers=1", args.out],
                             capture_output=True, text=True).stdout
        print(out, flush=True)
    except Exception as e:
        print("ffprobe failed:", e)


if __name__ == "__main__":
    main()

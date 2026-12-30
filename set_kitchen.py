#!/usr/bin/env python3
"""
set_kitchen.py - the "kitchen" voxel set for render_voxel.py (v1).

A sunlit Tamil village kitchen corner, cut open like a diorama: mud-plaster
walls, a red-oxide floor, a clay grain pot, a shelf of pots, firewood, a
grinding stone and a mouse hole in the left wall.  A cat dozes by the grain
pot; the mice hold a meeting and plan to tie a bell on her neck.  Who will
do it?

2:1 isometric voxel diorama, 360x640 -> x3 NEAREST -> 1080x1920.

    render(t) -> PIL.Image (1080x1920), t = reference seconds (0..40)

Timeline (reference seconds):
  0.0 -  5.2  hook      the cat pounces at the mouse hole; a mouse vanishes
  5.2 - 13.5  setup     the mice come out and hold a meeting
 13.5 - 22.5  turn      the elder mouse holds up the golden bell; all cheer
 22.5 - 29.5  climax    little Ponni asks: who will tie it?  silence
 29.5 - 35.0  payoff    the bell lies on the floor; the plan is no use
 35.0 - 40.0  end card  camera pulls back and tilts up to open sky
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


# ---------------------------------------------------------------- palette (warm daylight)
WALL = (228, 202, 162)
WALL_D = (204, 176, 136)
WALL_BASE = (188, 148, 112)
WALL_BASE_D = (164, 126, 94)
FLOOR = (206, 172, 128)
FLOOR_D = (186, 152, 108)
FLOOR_L = (224, 194, 152)
OXIDE = (178, 100, 80)
OXIDE_D = (156, 86, 68)
CLAY = (226, 136, 88)
CLAY_D = (192, 106, 68)
CLAY_L = (242, 164, 112)
WOOD = (140, 96, 58)
WOOD_D = (110, 74, 44)
WOOD_L = (176, 128, 82)
IRON = (92, 92, 100)
STRAW = (226, 198, 122)
STRAW_D = (196, 166, 96)
GOLD = (248, 206, 86)
GOLD_D = (206, 158, 44)
GOLD_L = (255, 236, 168)
ASH = (110, 104, 100)

# the cat
CAT = (236, 152, 66)
CAT_D = (196, 116, 44)
CAT_L = (250, 198, 128)
CAT_PINK = (236, 150, 146)
CAT_EYE = (86, 196, 124)
CAT_NOSE = (206, 110, 116)

# the mice
M_FUR = (156, 126, 104)
M_FUR_D = (122, 96, 78)
M_BELLY = (236, 214, 186)
M_PINK = (232, 160, 160)
M_EYE = (34, 28, 28)
# Ponni, the little mouse: lighter fur + a yellow ribbon
P_FUR = (196, 160, 128)
P_FUR_D = (162, 128, 100)
RIBBON = (250, 214, 80)
RIBBON_D = (216, 176, 52)

WHITE = (250, 250, 250)

# ---------------------------------------------------------------- world
N = 12                              # floor tiles per side


def uv(u, v):
    """(u, v) screen-plan coords -> floor (x, y)"""
    return (v + u * 0.5, v - u * 0.5)


HOLE_Y0, HOLE_Y1 = 1.1, 2.3         # the mouse hole on the left wall (x = 0 plane)
WIN_X0, WIN_X1 = -9.0, -9.0         # (no window: the top band is behind the caption)
POT = uv(3.95, 2.45)                # grain pot
SACK = uv(3.05, 1.15)
SHELF_X = (0.9, 3.5)                # shelf on the right wall
GRIND = uv(-3.2, 8.6)               # grinding stone
WOODP = uv(2.4, 9.0)                # firewood stack
LAMP = uv(3.55, 3.0)
BASKET = uv(-3.4, 6.2)
CAT_HOME = uv(2.8, 5.0)
CAT_LAND = uv(0.5, 2.55)            # where the pounce lands
HOLE_MOUTH = uv(-1.7, 0.85)
ELDER = uv(-0.4, 4.5)
PONNI = uv(0.45, 5.2)
EXTRAS = [uv(-1.7, 5.5), uv(-0.9, 6.4), uv(0.9, 6.3), uv(-2.0, 4.1), uv(1.3, 4.6)]
PONNI_RUN_FROM = uv(0.9, 4.9)
BELL_FLOOR = uv(0.55, 5.35)
PONNI_FWD = uv(0.0, 5.6)


def _world():
    rng = np.random.default_rng(SEED)
    tiles, walls, deco = [], [], []
    for x in range(N):
        for y in range(N):
            edge = (x < 2 or y < 2)
            if edge:
                c = OXIDE if (x * 3 + y * 5) % 3 else OXIDE_D
            else:
                q = rng.random()
                c = FLOOR_L if q > 0.88 else (FLOOR_D if q < 0.22 else FLOOR)
            # sun-lit patch coming in from the window (right wall)
            dx, dy = x + 0.5, y + 0.5
            if 0.6 <= dx <= 4.2 and 1.2 <= dy <= 4.4:
                c = shade(c, 1.13)
            tiles.append((x, y, 0.0, 1.0, c))
    # walls: right wall at y = -1 (x 0..N-1), left wall at x = -1 (y 0..N-1)
    for z in range(1, 5):
        for x in range(N):
            if z >= 3 and WIN_X0 <= x < WIN_X1:          # window opening
                continue
            c = WALL_BASE if z == 1 else (WALL if (x + z) % 3 else WALL_D)
            if z == 1:
                c = WALL_BASE if (x % 2) else WALL_BASE_D
            walls.append((x, -1, z, 1.0, c))
        for y in range(N):
            c = WALL_BASE_D if z == 1 else (WALL if (y + z) % 3 else WALL_D)
            walls.append((-1, y, z, 1.0, c))
        walls.append((-1, -1, z, 1.0, WALL_D))
    return tiles, walls, deco


WORLD_TILES, WORLD_WALLS, WORLD_DECO = _world()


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
                    dd.polygon(pts, fill=(40, 22, 16, strength))
        self.img = Image.alpha_composite(self.img.convert("RGBA"), lay).convert("RGB")
        self.d = ImageDraw.Draw(self.img)


# ---------------------------------------------------------------- sky
def sky_at(t):
    top = np.array([104, 168, 236], np.float32)
    bot = np.array([214, 238, 252], np.float32)
    if t < 8.0:                                    # morning light warming to midday
        u = smoothstep(0.0, 8.0, t)
        top = lerp(np.array([116, 158, 218], np.float32), top, u)
        bot = lerp(np.array([255, 226, 196], np.float32), bot, u)
    if t > 32.0:                                   # bright, open sky for the end card
        u = smoothstep(32.0, 38.0, t)
        bot = lerp(bot, np.array([228, 244, 255], np.float32), u)
    yy = np.linspace(0, 1, H_F, dtype=np.float32)[:, None]
    col = top + (bot - top) * np.clip(yy / 0.85, 0, 1)[..., None]
    return np.repeat(col, W_F, axis=1)


def clouds(cv, t):
    d = cv.d
    for i in range(4):
        cx = ((i * 89 + t * 2.4) % (W_F + 160)) - 80
        cy = 30 + (i * 37) % 70
        w = 38 + (i % 3) * 14
        for j in range(4):
            d.ellipse([cx - w + j * 14, cy - 12 + (j % 2) * 6,
                       cx - w + j * 14 + 46, cy + 14 + (j % 2) * 6], fill=(255, 255, 255))


# ---------------------------------------------------------------- the room
def draw_walls(cv, t):
    for (x, y, z, s, c) in WORLD_WALLS:
        cv.cube(x, y, z, s, c)
    # a string of dried chillies hanging low on the right wall (below the caption band)
    for i in range(4):
        cv.cube(4.6, 0.06, 2.30 - i * 0.22 + 0.03 * math.sin(t * 1.6 + i), 0.16, (206, 56, 44))
    cv.cube(4.58, 0.04, 2.46, 0.20, (150, 44, 34))
    # a small wooden peg rail low on the left wall
    for yy in (2.6, 3.4):
        cv.cube(0.02, yy, 2.10, 0.14, WOOD_D)
        cv.cube(0.10, yy + 0.05, 2.24, 0.20, WOOD)
    cv.cube(0.14, 2.70, 2.44, 0.20, (206, 150, 96))
    cv.cube(0.14, 3.50, 2.44, 0.20, (176, 120, 84))


def draw_floor(cv, t):
    for (x, y, z, s, c) in WORLD_TILES:
        cv.cube(x, y, z, s, c)


def draw_hole(cv, t):
    """the mouse hole at the foot of the left wall (x = 0 plane)"""
    cv.quad([(0.02, HOLE_Y0, 1.0), (0.02, HOLE_Y1, 1.0), (0.02, HOLE_Y1, 1.95), (0.02, HOLE_Y0, 1.95)],
            (52, 38, 32))
    cv.quad([(0.02, HOLE_Y0 + 0.22, 1.95), (0.02, HOLE_Y1 - 0.22, 1.95),
             (0.02, HOLE_Y1 - 0.34, 2.28), (0.02, HOLE_Y0 + 0.34, 2.28)], (52, 38, 32))
    cv.quad([(0.02, HOLE_Y0 - 0.10, 1.0), (0.02, HOLE_Y1 + 0.10, 1.0),
             (0.02, HOLE_Y1 + 0.10, 1.10), (0.02, HOLE_Y0 - 0.10, 1.10)], (132, 98, 68))


# ---------------------------------------------------------------- props
def pot(cv, x, y, t, k=0.78):
    """the big clay grain pot, brimming with rice"""
    z = 1.0
    cv.cube(x + 0.14 * k, y + 0.14 * k, z, 1.02 * k, CLAY_D)
    cv.cube(x, y, z + 0.24 * k, 1.30 * k, CLAY)
    cv.cube(x + 0.05 * k, y + 0.05 * k, z + 0.66 * k, 1.20 * k, CLAY)
    cv.cube(x + 0.10 * k, y + 0.10 * k, z + 1.04 * k, 1.10 * k, CLAY_L)
    cv.cube(x + 0.06 * k, y + 0.06 * k, z + 1.36 * k, 1.18 * k, CLAY_D)
    cv.cube(x + 0.16 * k, y + 0.16 * k, z + 1.40 * k, 0.98 * k, (236, 224, 196))
    cv.cube(x + 0.36 * k, y + 0.36 * k, z + 1.54 * k, 0.58 * k, (246, 238, 214))


def sack(cv, x, y, t):
    cv.cube(x, y, 1.0, 0.95, STRAW_D)
    cv.cube(x + 0.06, y + 0.06, 1.30, 0.83, STRAW)
    cv.cube(x + 0.20, y + 0.20, 1.90, 0.55, STRAW_D)
    cv.cube(x + 0.30, y + 0.30, 2.30, 0.34, (188, 158, 90))


def floor_pots(cv, t):
    """a few clay water pots standing by the right wall"""
    for (pu, pv, w, c) in ((-1.0, 1.15, 0.62, (206, 132, 92)),
                           (1.9, 0.85, 0.52, (176, 112, 78)),
                           (2.4, 1.25, 0.44, (198, 120, 84))):
        x, y = uv(pu, pv)
        cv.cube(x + 0.06, y + 0.06, 1.0, w * 0.86, shade(c, 0.86))
        cv.cube(x, y, 1.0 + w * 0.30, w, c)
        cv.cube(x + 0.05, y + 0.05, 1.0 + w * 0.78, w * 0.86, shade(c, 1.10))
        cv.cube(x + 0.10, y + 0.10, 1.0 + w * 1.10, w * 0.72, shade(c, 0.80))


def grind(cv, t):
    x, y = GRIND
    cv.cube(x, y, 1.0, 1.0, (150, 146, 148))
    cv.cube(x + 0.08, y + 0.08, 1.0, 0.84, (176, 172, 174))
    cv.cube(x + 0.26, y + 0.26, 1.20, 0.48, (128, 124, 126))
    # the rolling stone
    cv.cube(x + 0.30, y - 0.30, 1.34, 0.30, (96, 94, 98))
    cv.cube(x + 0.34, y - 0.34, 1.60, 0.22, (120, 118, 122))


def firewood(cv, t):
    x, y = WOODP
    for i in range(3):
        for j in range(2):
            cv.cube(x + i * 0.42, y + j * 0.30, 1.0 + (i % 2) * 0.10, 0.40, WOOD_D if (i + j) % 2 else WOOD)
    for i in range(2):
        cv.cube(x + 0.2 + i * 0.42, y + 0.14, 1.44, 0.38, WOOD_L if i else WOOD)
    # a couple of fallen sticks
    cv.cube(x + 1.30, y + 0.70, 1.0, 0.16, WOOD_D)
    cv.cube(x + 1.46, y + 0.80, 1.0, 0.16, WOOD)


def basket(cv, t):
    """a winnowing basket leaning on the left wall"""
    x, y = BASKET
    cv.cube(x, y, 1.0, 0.9, STRAW_D)
    cv.cube(x + 0.06, y + 0.06, 1.0, 0.78, STRAW)
    cv.cube(x + 0.20, y + 0.20, 1.0, 0.50, STRAW_D)


def lamp(cv, t):
    """a brass lamp on the floor near the pot, a small flame that flickers"""
    x, y = LAMP
    cv.cube(x, y, 1.0, 0.30, GOLD_D)
    cv.cube(x - 0.06, y - 0.06, 1.30, 0.42, GOLD)
    fl = 0.05 * math.sin(t * 9.0) + 0.03 * math.sin(t * 21.0)
    cv.cube(x + 0.10, y + 0.10, 1.74 + fl, 0.16, (255, 226, 130))
    cv.cube(x + 0.13, y + 0.13, 1.90 + fl, 0.10, (255, 248, 210))


# ---------------------------------------------------------------- the cat
def cat_state(t):
    """(x, y, pose)  pose: crouch / leap / sit / walk / sleep / wake"""
    hx, hy = CAT_HOME
    lx, ly = CAT_LAND
    if t < 0.55:                                    # crouched, about to spring
        return (hx, hy, "crouch")
    if t < 1.25:                                    # the pounce
        p = smoothstep(0.55, 1.25, t)
        return (lerp(hx, lx, p), lerp(hy, ly, p), "leap")
    if t < 2.4:
        return (lx, ly, "land")
    if t < 5.2:                                     # licks a paw, smug
        return (lx, ly, "lick")
    if t < 7.4:                                     # walks back to her spot
        p = smoothstep(5.4, 7.4, t)
        return (lerp(lx, hx, p), lerp(ly, hy, p), "walk")
    if t < 29.5:
        return (hx, hy, "sleep")
    if t < 33.0:                                    # wakes and stretches
        return (hx, hy, "wake")
    return (hx, hy, "sit")


def cat(cv, t):
    x, y, pose = cat_state(t)
    z = 1.0
    br = 0.02 * math.sin(t * 1.8)
    # ---- tail: a chain of cubes with a sway
    for i in range(5):
        ph = t * 1.7 + i * 0.55
        tx = x - 0.40 - i * 0.22
        ty = y - 0.02 + 0.06 * i
        tz = z + 0.14 + 0.21 * i + 0.10 * math.sin(ph)
        cv.cube(tx, ty, tz, 0.28, CAT_D if i % 2 else CAT)

    if pose in ("crouch", "leap"):
        # stretched out, belly low, front paws out
        cv.cube(x - 0.35, y - 0.25, z + 0.10, 1.05, CAT)
        cv.cube(x - 0.30, y - 0.20, z + 0.62, 0.95, CAT_D)
        hx = x + 0.62
        cv.cube(hx, y - 0.28, z + 0.42, 0.62, CAT)
        cv.cube(hx + 0.02, y - 0.26, z + 0.98, 0.16, CAT_D)          # ear
        cv.cube(hx + 0.40, y - 0.26, z + 0.98, 0.16, CAT_D)          # ear
        cv.cube(hx - 0.02, y + 0.28, z + 0.56, 0.14, CAT_NOSE)       # nose
        cv.quad([(hx + 0.08, y + 0.34, z + 0.80), (hx + 0.22, y + 0.34, z + 0.80),
                 (hx + 0.22, y + 0.34, z + 0.66), (hx + 0.08, y + 0.34, z + 0.66)], CAT_EYE)
        cv.quad([(hx + 0.34, y + 0.34, z + 0.80), (hx + 0.48, y + 0.34, z + 0.80),
                 (hx + 0.48, y + 0.34, z + 0.66), (hx + 0.34, y + 0.34, z + 0.66)], CAT_EYE)
        # front paws stretched forward
        cv.cube(x + 0.70, y - 0.20, z + 0.02, 0.30, CAT_L)
        cv.cube(x + 0.70, y + 0.16, z + 0.02, 0.30, CAT_L)
        return

    # ---- sitting / sleeping / waking
    dz = 0.0
    if pose == "sleep":
        dz = -0.10
    cv.cube(x - 0.52, y - 0.40, z + dz, 1.00, CAT)                  # haunch
    cv.cube(x - 0.44, y - 0.34, z + 0.66 + br, 0.88, CAT_D)         # chest
    cv.cube(x - 0.36, y - 0.28, z + 1.18 + br, 0.74, CAT)           # shoulders
    # front legs
    cv.cube(x + 0.10, y - 0.30, z, 0.26, CAT_L)
    cv.cube(x + 0.36, y - 0.30, z, 0.26, CAT_L)
    # stripes on the chest
    for i in range(2):
        cv.quad([(x - 0.36, y + 0.28, z + 0.86 + i * 0.20 + br), (x - 0.04, y + 0.28, z + 0.86 + i * 0.20 + br),
                 (x - 0.04, y + 0.28, z + 0.78 + i * 0.20 + br), (x - 0.36, y + 0.28, z + 0.78 + i * 0.20 + br)],
                CAT_D)
    # head
    hz = z + 1.72 + br + dz
    hx, hy = x - 0.30, y - 0.34
    cv.cube(hx, hy, hz, 0.66, CAT)
    cv.cube(hx + 0.04, hy + 0.04, hz - 0.14, 0.58, CAT_L)           # chin / muzzle
    cv.cube(hx + 0.02, hy - 0.02, hz + 0.62, 0.18, CAT_D)           # left ear
    cv.cube(hx + 0.44, hy - 0.02, hz + 0.62, 0.18, CAT_D)           # right ear
    cv.cube(hx + 0.06, hy + 0.02, hz + 0.64, 0.10, CAT_PINK)
    cv.cube(hx + 0.48, hy + 0.02, hz + 0.64, 0.10, CAT_PINK)
    cv.cube(hx + 0.24, hy + 0.32, hz - 0.04, 0.16, CAT_NOSE)        # nose
    ey = hy + 0.34
    if pose == "sleep":
        cv.quad([(hx + 0.06, ey, hz + 0.42), (hx + 0.26, ey, hz + 0.42),
                 (hx + 0.26, ey, hz + 0.34), (hx + 0.06, ey, hz + 0.34)], (86, 62, 46))
        cv.quad([(hx + 0.40, ey, hz + 0.42), (hx + 0.60, ey, hz + 0.42),
                 (hx + 0.60, ey, hz + 0.34), (hx + 0.40, ey, hz + 0.34)], (86, 62, 46))
    elif pose == "wake":
        # a big yawn: mouth open, eyes half shut
        cv.quad([(hx + 0.06, ey, hz + 0.40), (hx + 0.24, ey, hz + 0.40),
                 (hx + 0.24, ey, hz + 0.30), (hx + 0.06, ey, hz + 0.30)], CAT_EYE)
        cv.quad([(hx + 0.40, ey, hz + 0.40), (hx + 0.58, ey, hz + 0.40),
                 (hx + 0.58, ey, hz + 0.30), (hx + 0.40, ey, hz + 0.30)], CAT_EYE)
        yo = 0.16 * abs(math.sin((t - 29.5) * 2.2))
        cv.quad([(hx + 0.22, ey, hz + 0.14), (hx + 0.46, ey, hz + 0.14),
                 (hx + 0.46, ey, hz - 0.10 - yo), (hx + 0.22, ey, hz - 0.10 - yo)], (168, 62, 78))
    else:
        cv.quad([(hx + 0.06, ey, hz + 0.44), (hx + 0.24, ey, hz + 0.44),
                 (hx + 0.24, ey, hz + 0.28), (hx + 0.06, ey, hz + 0.28)], CAT_EYE)
        cv.quad([(hx + 0.40, ey, hz + 0.44), (hx + 0.58, ey, hz + 0.44),
                 (hx + 0.58, ey, hz + 0.28), (hx + 0.40, ey, hz + 0.28)], CAT_EYE)
        cv.quad([(hx + 0.13, ey + 0.01, hz + 0.42), (hx + 0.19, ey + 0.01, hz + 0.42),
                 (hx + 0.19, ey + 0.01, hz + 0.30), (hx + 0.13, ey + 0.01, hz + 0.30)], (24, 24, 30))
        cv.quad([(hx + 0.47, ey + 0.01, hz + 0.42), (hx + 0.53, ey + 0.01, hz + 0.42),
                 (hx + 0.53, ey + 0.01, hz + 0.30), (hx + 0.47, ey + 0.01, hz + 0.30)], (24, 24, 30))
    if pose == "lick":
        # a raised paw at the mouth
        ph = 0.10 * math.sin(t * 5.0)
        cv.cube(x + 0.30, y - 0.46, z + 0.90 + ph, 0.26, CAT_L)
        cv.cube(x + 0.30, y - 0.46, z + 1.16 + ph, 0.22, CAT_L)
    # whiskers
    for i in range(2):
        cv.quad([(hx + 0.00, hy + 0.36, hz + 0.02 + i * 0.07), (hx - 0.18, hy + 0.36, hz + 0.05 + i * 0.09),
                 (hx - 0.18, hy + 0.36, hz + 0.03 + i * 0.09), (hx + 0.00, hy + 0.36, hz - 0.01 + i * 0.07)],
                WHITE)
        cv.quad([(hx + 0.66, hy + 0.36, hz + 0.02 + i * 0.07), (hx + 0.84, hy + 0.36, hz + 0.05 + i * 0.09),
                 (hx + 0.84, hy + 0.36, hz + 0.03 + i * 0.09), (hx + 0.66, hy + 0.36, hz - 0.01 + i * 0.07)],
                WHITE)


# ---------------------------------------------------------------- the mice
def _mouse(cv, t, x, y, s, fur, fur_d, pose="stand", beard=False, ribbon=False, tail_ph=0.0):
    z = 1.0 + 0.03 * math.sin(t * 2.4 + x) + tail_ph
    jz = 0.0
    if pose == "jump":
        jz = 0.30 * abs(math.sin((t - 13.5) * 5.2))
    z += jz
    # tail: a chain of little cubes curling away behind
    for i in range(4):
        sw = 0.06 * math.sin(t * 3.0 + i * 0.7 + x)
        cv.cube(x - 0.14 - i * 0.15 * s, y + 0.12 + i * 0.10 * s + sw, z + 0.05 + 0.04 * i, 0.10 * s,
                fur if i < 2 else fur_d)
    # feet
    cv.cube(x - 0.16 * s, y - 0.14 * s, z, 0.16 * s, M_PINK)
    cv.cube(x + 0.06 * s, y - 0.14 * s, z, 0.16 * s, M_PINK)
    # body
    cv.cube(x - 0.20 * s, y - 0.18 * s, z + 0.10 * s, 0.44 * s, fur)
    cv.quad([(x - 0.12 * s, y + 0.20 * s, z + 0.46 * s), (x + 0.18 * s, y + 0.20 * s, z + 0.46 * s),
             (x + 0.18 * s, y + 0.20 * s, z + 0.16 * s), (x - 0.12 * s, y + 0.20 * s, z + 0.16 * s)],
            M_BELLY)
    # arms
    if pose == "shout":
        cv.cube(x - 0.34 * s, y - 0.10 * s, z + 0.52 * s, 0.14 * s, fur_d)
        cv.cube(x + 0.26 * s, y - 0.10 * s, z + 0.52 * s, 0.14 * s, fur_d)
    elif pose == "point":
        cv.cube(x - 0.34 * s, y - 0.10 * s, z + 0.30 * s, 0.14 * s, fur_d)
        cv.cube(x + 0.26 * s, y - 0.10 * s, z + 0.40 * s, 0.14 * s, fur_d)
        cv.cube(x + 0.40 * s, y - 0.12 * s, z + 0.50 * s, 0.13 * s, M_PINK)
    else:
        cv.cube(x - 0.34 * s, y - 0.10 * s, z + 0.30 * s, 0.14 * s, fur_d)
        cv.cube(x + 0.26 * s, y - 0.10 * s, z + 0.30 * s, 0.14 * s, fur_d)
    # head
    hz = z + 0.50 * s
    cv.cube(x - 0.20 * s, y - 0.18 * s, hz, 0.42 * s, fur)
    # ears: two big round ears
    cv.cube(x - 0.30 * s, y - 0.10 * s, hz + 0.30 * s, 0.22 * s, fur)
    cv.cube(x + 0.10 * s, y - 0.10 * s, hz + 0.30 * s, 0.22 * s, fur)
    cv.cube(x - 0.26 * s, y - 0.06 * s, hz + 0.36 * s, 0.14 * s, M_PINK)
    cv.cube(x + 0.14 * s, y - 0.06 * s, hz + 0.36 * s, 0.14 * s, M_PINK)
    # snout
    cv.cube(x - 0.02 * s, y + 0.16 * s, hz + 0.04 * s, 0.16 * s, fur_d)
    cv.cube(x + 0.01 * s, y + 0.30 * s, hz + 0.10 * s, 0.10 * s, M_PINK)
    # eyes
    ey = y + 0.25 * s
    cv.quad([(x - 0.16 * s, ey, hz + 0.26 * s), (x - 0.06 * s, ey, hz + 0.26 * s),
             (x - 0.06 * s, ey, hz + 0.16 * s), (x - 0.16 * s, ey, hz + 0.16 * s)], M_EYE)
    cv.quad([(x + 0.06 * s, ey, hz + 0.26 * s), (x + 0.16 * s, ey, hz + 0.26 * s),
             (x + 0.16 * s, ey, hz + 0.16 * s), (x + 0.06 * s, ey, hz + 0.16 * s)], M_EYE)
    # whiskers
    for i in range(2):
        cv.quad([(x + 0.14 * s, y + 0.34 * s, hz + 0.14 * s), (x + 0.44 * s, y + 0.34 * s, hz + 0.22 * s + i * 0.06),
                 (x + 0.44 * s, y + 0.34 * s, hz + 0.17 * s + i * 0.06), (x + 0.14 * s, y + 0.34 * s, hz + 0.09 * s)],
                WHITE)
    if beard:
        cv.cube(x - 0.06 * s, y + 0.16 * s, hz - 0.14 * s, 0.16 * s, (242, 238, 226))
    if ribbon:
        cv.cube(x + 0.06 * s, y - 0.12 * s, hz + 0.44 * s, 0.20 * s, RIBBON)
        cv.cube(x + 0.02 * s, y - 0.10 * s, hz + 0.52 * s, 0.12 * s, RIBBON_D)
    return x, y, hz


def elder_state(t):
    """(x, y, pose)"""
    ex, ey = ELDER
    if t < 5.2:
        return (HOLE_MOUTH[0], HOLE_MOUTH[1], "peek")   # peeping out of the hole
    if t < 6.6:                                      # steps out
        p = smoothstep(5.2, 6.6, t)
        return (lerp(HOLE_MOUTH[0], ex, p), lerp(HOLE_MOUTH[1], ey, p), "walk")
    if t < 13.5:
        return (ex, ey, "stand")
    if t < 15.0:
        return (ex, ey, "shout")                     # the idea!
    if t < 22.5:
        return (ex, ey, "bell")                      # holding the bell up
    if t < 26.0:
        return (ex, ey, "shout")
    if t < 29.5:
        return (ex, ey, "stuck")                     # freezes, looks away
    if t < 33.5:
        return (ex, ey, "scratch")                   # scratches his head
    return (ex, ey, "talk")


def elder(cv, t):
    x, y, pose = elder_state(t)
    if pose == "peek":
        # only the head and shoulders out of the hole
        y0 = HOLE_Y0 + 0.32
        hz = 1.0
        cv.cube(0.10, y0 - 0.04, hz + 0.06, 0.34, M_FUR)
        cv.cube(0.04, y0 - 0.10, hz + 0.34, 0.42, M_FUR)
        cv.cube(0.00, y0 - 0.04, hz + 0.72, 0.20, M_FUR)
        cv.cube(0.30, y0 - 0.04, hz + 0.72, 0.20, M_FUR)
        cv.cube(0.02, y0 - 0.02, hz + 0.76, 0.12, M_PINK)
        cv.cube(0.34, y0 - 0.02, hz + 0.76, 0.12, M_PINK)
        ey = y0 + 0.34
        cv.quad([(0.08, ey, hz + 0.62), (0.19, ey, hz + 0.62),
                 (0.19, ey, hz + 0.51), (0.08, ey, hz + 0.51)], M_EYE)
        cv.quad([(0.27, ey, hz + 0.62), (0.38, ey, hz + 0.62),
                 (0.38, ey, hz + 0.51), (0.27, ey, hz + 0.51)], M_EYE)
        cv.cube(0.14, y0 + 0.30, hz + 0.24, 0.14, M_PINK)
        return
    s = 1.32
    _mouse(cv, t, x, y, s, M_FUR, M_FUR_D, pose="stand" if pose in ("walk", "talk", "bell", "scratch") else pose,
           beard=True)
    if pose == "bell":
        # the golden bell held up in his raised paw
        bx, by, bz = x + 0.42, y - 0.34, 1.0 + 1.05 + 0.10 * math.sin(t * 5.0)
        cv.cube(bx - 0.30, by - 0.20, bz + 0.30, 0.24, M_FUR_D)
        cv.cube(bx, by, bz, 0.46, GOLD)
        cv.cube(bx + 0.04, by + 0.04, bz + 0.10, 0.38, GOLD_D)
        cv.cube(bx + 0.14, by + 0.14, bz + 0.44, 0.18, GOLD_L)
        cv.cube(bx + 0.18, by + 0.18, bz - 0.12, 0.10, GOLD_D)
        # sparkle
        sp = 0.5 + 0.5 * math.sin(t * 8.0)
        for (dx, dy, dz2) in ((0.62, 0.10, 0.50), (0.30, 0.40, 0.66), (0.52, 0.30, 0.16)):
            cv.cube(bx + dx, by + dy, bz + dz2, 0.08 + 0.05 * sp, GOLD_L)
    if pose == "scratch":
        ph = 0.08 * math.sin(t * 7.0)
        cv.cube(x + 0.30, y - 0.34, 1.0 + 1.20 + ph, 0.14, M_FUR_D)
        cv.cube(x + 0.22, y - 0.30, 1.0 + 1.36 + ph, 0.16, M_PINK)
    if pose == "talk":
        wv = 0.12 * math.sin(t * 5.6)
        cv.cube(x + 0.30, y - 0.30, 1.0 + 0.72 + wv, 0.14, M_FUR_D)
        cv.cube(x + 0.42, y - 0.30, 1.0 + 0.84 + wv, 0.14, M_PINK)
    # the walking stick leans on him when he is standing around
    if pose in ("stand", "shout", "bell", "stuck", "talk"):
        cv.cube(x - 0.52, y + 0.06, 1.0, 0.10, WOOD_D)
        cv.cube(x - 0.52, y + 0.06, 1.10, 0.10, WOOD)
        cv.cube(x - 0.52, y + 0.06, 1.20, 0.10, WOOD_D)
        cv.cube(x - 0.56, y + 0.02, 1.30, 0.18, WOOD)


def ponni_state(t):
    px, py = PONNI
    if t < 1.05:                                    # darts into the hole
        p = smoothstep(0.0, 1.05, t)
        return (lerp(PONNI_RUN_FROM[0], HOLE_MOUTH[0] + 0.2, p),
                lerp(PONNI_RUN_FROM[1], HOLE_MOUTH[1], p), "run")
    if t < 5.2:
        return (HOLE_MOUTH[0] + 0.2, HOLE_MOUTH[1], "hide")
    if t < 7.0:                                     # comes back out with the others
        p = smoothstep(5.2, 7.0, t)
        return (lerp(HOLE_MOUTH[0] + 0.2, px, p), lerp(HOLE_MOUTH[1], py, p), "walk")
    if t < 13.5:
        return (px, py, "stand")
    if t < 22.5:
        return (px, py, "jump")
    if t < 24.0:                                    # steps forward
        p = smoothstep(22.5, 24.0, t)
        return (lerp(px, PONNI_FWD[0], p), lerp(py, PONNI_FWD[1], p), "point")
    if t < 29.5:
        return (PONNI_FWD[0], PONNI_FWD[1], "point")
    if t < 33.0:
        return (PONNI_FWD[0], PONNI_FWD[1], "sad")
    return (PONNI_FWD[0], PONNI_FWD[1], "talk")


def ponni(cv, t):
    x, y, pose = ponni_state(t)
    if pose == "run":
        s = 1.02
        _mouse(cv, t, x, y, s, P_FUR, P_FUR_D, pose="point", ribbon=True,
               tail_ph=0.06 * math.sin(t * 16.0))
        return
    if pose == "hide":
        # only the head peeping out of the hole
        y0 = HOLE_Y0 + 0.38
        hz = 1.0
        cv.cube(0.10, y0 - 0.04, hz + 0.04, 0.28, P_FUR)
        cv.cube(0.06, y0 - 0.08, hz + 0.28, 0.32, P_FUR)
        cv.cube(0.02, y0 - 0.04, hz + 0.54, 0.15, P_FUR)
        cv.cube(0.26, y0 - 0.04, hz + 0.54, 0.15, P_FUR)
        cv.cube(0.16, y0 + 0.16, hz + 0.52, 0.16, RIBBON)
        ey = y0 + 0.28
        cv.quad([(0.10, ey, hz + 0.40), (0.18, ey, hz + 0.40),
                 (0.18, ey, hz + 0.32), (0.10, ey, hz + 0.32)], M_EYE)
        cv.quad([(0.24, ey, hz + 0.40), (0.32, ey, hz + 0.40),
                 (0.32, ey, hz + 0.32), (0.24, ey, hz + 0.32)], M_EYE)
        return
    _mouse(cv, t, x, y, 1.02, P_FUR, P_FUR_D, pose=pose, ribbon=True)


def extras(cv, t):
    """four small silent mice of the crowd"""
    for i, (ex, ey) in enumerate(EXTRAS):
        if t < 5.4:
            continue                                  # still inside the hole
        if t < 7.2:
            p = smoothstep(5.4 + i * 0.12, 7.2 + i * 0.12, t)
            ex = lerp(0.9, ex, p)
            ey = lerp(4.1 + i * 0.12, ey, p)
        pose = "stand"
        if 13.5 <= t < 22.5:
            pose = "jump"
        elif 22.5 <= t < 29.5:
            pose = "hide"
        elif 29.5 <= t < 33.5:
            pose = "hide"
        if pose == "hide":
            # duck down behind their own paws
            _mouse(cv, t, ex, ey, 0.62, M_FUR if i % 2 else P_FUR, M_FUR_D, pose="stand", tail_ph=-0.10)
        else:
            _mouse(cv, t, ex, ey, 0.62, M_FUR if i % 2 else P_FUR, M_FUR_D, pose=pose)


def bell_on_floor(cv, t):
    """at the question the elder sets the bell down - nobody lifts it again"""
    if t < 22.5:
        return
    x, y = BELL_FLOOR
    k = smoothstep(22.5, 23.05, t)
    zb = 1.0 + (1.0 - k) * 1.05
    if t > 23.05:
        zb += 0.07 * abs(math.sin((t - 23.05) * 9.0)) * max(0.0, 1.0 - (t - 23.05) / 0.7)
    zb += 0.02 * math.sin(t * 2.0)
    cv.cube(x, y, zb, 0.40, GOLD)
    cv.cube(x + 0.04, y + 0.04, zb + 0.10, 0.32, GOLD_D)
    cv.cube(x + 0.12, y + 0.12, zb + 0.40, 0.16, GOLD_L)
    cv.cube(x + 0.16, y + 0.16, zb - 0.06, 0.08, GOLD_D)


# ---------------------------------------------------------------- dust
def dust(cv, t):
    # the landing puff (t 1.1 - 2.2) and little scurry puffs
    if 1.05 <= t < 2.3:
        k = (t - 1.05) / 1.25
        for i in range(5):
            ang = i * 1.26
            r = 0.5 + 1.1 * k
            cx = CAT_LAND[0] + 0.2 + math.cos(ang) * r
            cy = CAT_LAND[1] + 0.2 + math.sin(ang) * r
            cv.cube(cx, cy, 1.0 + 0.25 * k, 0.16 * (1 - 0.5 * k), (232, 214, 184))
    if 0.0 <= t < 1.1:                                  # little paw puffs as Ponni runs
        for i in range(3):
            k = (t + i * 0.2) % 0.6 / 0.6
            cv.cube(lerp(PONNI_RUN_FROM[0], HOLE_MOUTH[0], k) + 0.25,
                    lerp(PONNI_RUN_FROM[1], HOLE_MOUTH[1], k) + 0.25, 1.02 + 0.1 * k, 0.12, (230, 212, 182))
    # dust motes drifting in the window light
    pass


def sparkles(cv, t):
    if 13.5 <= t < 22.5:
        for i in range(6):
            ph = (t * 0.9 + i * 0.21) % 1.0
            ang = i * 1.05
            r = 0.5 + 0.9 * ph
            cv.cube(ELDER[0] + 0.55 + math.cos(ang) * r, ELDER[1] - 0.45 + math.sin(ang) * r,
                    1.0 + 1.9 + 0.5 * math.sin(t * 3 + i), 0.09, GOLD_L)


# ---------------------------------------------------------------- camera
def cam_at(t):
    """(u0, v0, zoom)"""
    keys = [
        (0.00, 0.40, 4.15, 3.90),
        (1.30, 0.40, 4.15, 3.92),
        (5.20, 0.35, 4.30, 3.82),
        (6.60, 0.30, 4.45, 3.96),
        (13.40, 0.30, 4.50, 3.96),
        (15.00, 0.25, 4.30, 3.90),
        (22.40, 0.25, 4.30, 3.90),
        (24.00, 0.35, 4.50, 4.06),
        (29.40, 0.35, 4.50, 4.06),
        (30.80, 0.35, 4.35, 3.90),
        (34.00, 0.35, 4.20, 3.80),
        (37.20, 0.00, -6.30, 1.86),
        (40.00, 0.05, -6.40, 1.84),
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

    draw_walls(cv, t)
    draw_floor(cv, t)
    draw_hole(cv, t)

    cs = cat_state(t)
    es = elder_state(t)
    ps = ponni_state(t)

    # contact shadows on the floor
    cv.voxel_shadow(cs[0] + 0.15, cs[1] + 0.05, 0.78 if cs[2] not in ("crouch", "leap") else 1.0, 86)
    cv.voxel_shadow(es[0] + 0.05, es[1] + 0.02, 0.42, 74)
    cv.voxel_shadow(ps[0] + 0.02, ps[1] + 0.02, 0.34, 70)
    for (ex, ey) in EXTRAS:
        if t >= 5.4:
            cv.voxel_shadow(ex + 0.02, ey + 0.02, 0.28, 62)
    cv.voxel_shadow(POT[0] + 0.85, POT[1] + 0.85, 1.05, 78)

    # props, drawn back to front
    props = [
        (-1.0 + 1.15, lambda: floor_pots(cv, t)),
        (SACK[0] + SACK[1], lambda: sack(cv, SACK[0], SACK[1], t)),
        (GRIND[0] + GRIND[1], lambda: grind(cv, t)),
        (WOODP[0] + WOODP[1], lambda: firewood(cv, t)),
        (POT[0] + POT[1] - 1.0, lambda: pot(cv, POT[0], POT[1], t)),
        (1.6 + 5.6, lambda: basket(cv, t)),
        (7.6 + 3.4, lambda: lamp(cv, t)),
    ]
    props.sort(key=lambda q: q[0])
    for _, fn in props:
        fn()

    # characters, drawn back to front
    cast = []
    if t >= 5.4:
        for i, (ex, ey) in enumerate(EXTRAS):
            cast.append((ex + ey - 0.4 + i * 0.01, lambda i=i: extras_one(cv, t, i)))
    cast.append((es[0] + es[1], lambda: elder(cv, t)))
    cast.append((ps[0] + ps[1] + 0.05, lambda: ponni(cv, t)))
    cast.append((cs[0] + cs[1], lambda: cat(cv, t)))
    if t >= 22.5:
        cast.append((BELL_FLOOR[0] + BELL_FLOOR[1], lambda: bell_on_floor(cv, t)))
    cast.sort(key=lambda q: q[0])
    for _, fn in cast:
        fn()

    dust(cv, t)
    sparkles(cv, t)

    arr = np.asarray(cv.img, np.float32)

    # warm sun bloom from the window side + a small lamp glow
    add_glow(arr, 300, 120, 80, (255, 226, 160), 0.16)
    add_glow(arr, 250, 250, 46, (255, 210, 120), 0.14)

    gr = np.random.default_rng(SEED + 7).normal(0, 1, (H_F, W_F)).astype(np.float32)
    arr = arr + gr[..., None] * 4.0
    thr = (BAYER4[(np.arange(H_F)[:, None] & 3), (np.arange(W_F)[None, :] & 3)] + 0.5) / 16.0
    step = 255.0 / 30.0
    arr = np.clip(np.floor(np.clip(arr, 0, 255) / step + thr[..., None]) * step, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), "RGB")
    return out.resize((W_F * UP, H_F * UP), Image.NEAREST)


def extras_one(cv, t, i):
    ex, ey = EXTRAS[i]
    if t < 5.4:
        return
    if t < 7.2 + i * 0.12:
        p = smoothstep(5.4 + i * 0.12, 7.2 + i * 0.12, t)
        ex = lerp(0.9, ex, p)
        ey = lerp(4.1 + i * 0.12, ey, p)
    pose = "stand"
    if 13.5 <= t < 22.5:
        pose = "jump"
    elif 22.5 <= t < 33.5:
        pose = "hide"
    if pose == "hide":
        _mouse(cv, t, ex, ey, 0.74, M_FUR if i % 2 else P_FUR, M_FUR_D, pose="stand", tail_ph=-0.10)
    else:
        _mouse(cv, t, ex, ey, 0.74, M_FUR if i % 2 else P_FUR, M_FUR_D, pose=pose)


if __name__ == "__main__":
    import sys
    ts = [float(a) for a in sys.argv[1:]] or [0.0, 6.0, 16.0, 25.0, 32.0, 37.0]
    for tt in ts:
        im = render(tt)
        p = "still_%05.2f.png" % tt
        im.save(p)
        print("wrote", p)

#!/usr/bin/env python3
"""
render_reel.py — @bossbaby25567 Instagram Reel renderer (illustrated character scene).

Runs headless on a GitHub Actions runner (ubuntu-latest, CPU, 4 vCPU):
python 3.11 + Pillow + numpy + onnxruntime + ffmpeg. No GPU, no network at render time.

    python3 render_reel.py --script reel_script.json --template reel_template.json \
                           --out out/reel_2026-12-28_08.mp4 --workers 4
    python3 render_reel.py --script reel_script.json --template reel_template.json \
                           --out out/reel.mp4 --stills 0.5,4.0,12.0

reel_script.json   : {"date": "...", "slot": "08", "scenes": [ {...}, ... ]}
reel_template.json : the daily template dict (scene, style, font, align, camera, grade,
                     cast, ...) picked for this date+slot by daily_template.py

What it does: local Tamil voice-over (indic-tiny-tts ONNX in ./hf-tts, CC-BY 4.0, male)
-> frames (parallel over the scenes, one process per scene chunk) -> per-chunk H.264
-> concat -> mux the voice -> out/reel.mp4 (1080x1920, 30 fps, H.264 High + AAC, yuv420p,
faststart).
"""
import math, os, subprocess, sys, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

SS = 1.5
W, H = int(1080 * SS), int(1920 * SS)
FPS = 30
OW = int(5 * SS)          # outline width

def _first_font(*paths):
    for _p in paths:
        if os.path.exists(_p):
            return _p
    return paths[-1]


F_BOLD_FALLBACK = _first_font(
    "/usr/share/fonts/truetype/noto/NotoSansTamil-Bold.ttf",
    "/usr/share/fonts/truetype/lohit-tamil/Lohit-Tamil.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf")
HERE = os.path.dirname(os.path.abspath(__file__))
F_DISPLAY = os.path.join(HERE, "fonts", "Catamaran-Black.ttf")
F_DISPLAY_URL = ("https://raw.githubusercontent.com/thamizha/tamil-fonts/master/"
                 "open-sourced/Catamaran-Black.ttf")


def _pick_display_font():
    """Catamaran Black (SIL OFL 1.1, thamizha/tamil-fonts) for the big Tamil lines.
    Downloads it on first use; falls back to Noto Sans Tamil Bold if it cannot."""
    try:
        if not os.path.exists(F_DISPLAY) or os.path.getsize(F_DISPLAY) < 20000:
            os.makedirs(os.path.dirname(F_DISPLAY), exist_ok=True)
            subprocess.run(["curl", "-sL", "-m", "60", "-o", F_DISPLAY, F_DISPLAY_URL], check=True)
        if os.path.exists(F_DISPLAY) and os.path.getsize(F_DISPLAY) > 20000:
            return F_DISPLAY
    except Exception:
        pass
    return F_BOLD_FALLBACK


F_BOLD = _pick_display_font()
F_SLANT = _first_font(
    "/usr/share/fonts/truetype/noto/NotoSerifTamilSlanted-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSerifTamilSlanted-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSerifTamil-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansTamil-Bold.ttf")
F_LAT = _first_font(
    "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSansNarrow-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
F_LAT2 = _first_font(
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

# ------------------------------------------------ looks (grade bank, from looks.py)
LOOKS = [
    dict(name="plain", gain=(1.00, 1.00, 1.00), contrast=1.00, lift=0.0, sat=1.00,
         align="center", camera="push_in", vignette=0.00, grain=1.0, frame="none"),
    dict(name="dawn_warm", gain=(1.10, 1.00, 0.88), contrast=1.06, lift=0.0, sat=1.04,
         align="left", camera="push_in", vignette=0.18, grain=1.0, frame="none"),
    dict(name="cool_slate", gain=(0.92, 1.00, 1.10), contrast=1.04, lift=0.0, sat=1.00,
         align="center", camera="pull_out", vignette=0.20, grain=1.0, frame="none"),
    dict(name="teal_orange", gain=(0.98, 1.02, 1.06), contrast=1.12, lift=0.0, sat=1.12,
         align="right", camera="pan_up", vignette=0.22, grain=1.0, frame="none"),
    dict(name="film_fade", gain=(1.02, 1.00, 0.96), contrast=0.92, lift=14.0, sat=0.86,
         align="center", camera="push_in", vignette=0.12, grain=1.4, frame="none"),
    dict(name="noir", gain=(1.00, 1.00, 1.00), contrast=1.25, lift=0.0, sat=0.00,
         align="left", camera="static", vignette=0.30, grain=1.2, frame="none"),
    dict(name="poster", gain=(1.02, 0.99, 0.95), contrast=1.05, lift=0.0, sat=1.05,
         align="center", camera="push_in", vignette=0.10, grain=0.8, frame="border"),
    dict(name="mint", gain=(0.90, 1.08, 1.00), contrast=1.02, lift=0.0, sat=1.02,
         align="left", camera="pan_down", vignette=0.15, grain=1.0, frame="none"),
    dict(name="amber_gold", gain=(1.12, 1.02, 0.82), contrast=1.08, lift=0.0, sat=1.06,
         align="right", camera="push_in", vignette=0.18, grain=1.1, frame="none"),
    dict(name="violet_dusk", gain=(1.02, 0.92, 1.12), contrast=1.06, lift=0.0, sat=1.04,
         align="center", camera="pull_out", vignette=0.24, grain=1.0, frame="none"),
    dict(name="newsprint", gain=(1.00, 1.00, 1.00), contrast=1.15, lift=8.0, sat=0.25,
         align="left", camera="static", vignette=0.10, grain=1.8, frame="border"),
    dict(name="polaroid", gain=(1.05, 1.00, 0.94), contrast=1.00, lift=10.0, sat=1.08,
         align="center", camera="pull_out", vignette=0.08, grain=1.2, frame="border"),
    dict(name="ember_fade", gain=(1.14, 0.98, 0.86), contrast=1.10, lift=0.0, sat=1.10,
         align="center", camera="pan_up", vignette=0.26, grain=1.3, frame="none"),
    dict(name="sky_high", gain=(0.95, 1.05, 1.12), contrast=1.10, lift=0.0, sat=1.05,
         align="left", camera="push_in", vignette=0.14, grain=0.9, frame="none"),
]

BY_NAME = {L["name"]: L for L in LOOKS}

OUT = (32, 24, 20)          # cartoon outline
SKIN = (206, 141, 98)
SKIN_D = (178, 114, 78)
HAIR = (40, 28, 24)
SHIRT = (222, 168, 84)
SHIRT_D = (188, 138, 62)
PANTS = (58, 74, 102)
WHITE = (250, 246, 236)

# ---------------------------------------------------------------- daily look
# Owner's instruction, 25/12/2026: the WHOLE look changes every day — not only the
# scene and the text. looks.py owns the bank (14 looks); --look <name> applies one.
LOOK = dict(name="plain", gain=(1.0, 1.0, 1.0), contrast=1.0, lift=0.0, sat=1.0,
            align="center", camera="push_in", vignette=0.0, grain=1.0, frame="none")
FRAME_COL = (250, 246, 236)
_VIG = None


def set_look(name):
    """Apply a look from looks.py by name. Unknown name -> the plain look."""
    d = BY_NAME.get(name)
    LOOK.update(dict(name="plain", gain=(1.0, 1.0, 1.0), contrast=1.0, lift=0.0, sat=1.0,
                     align="center", camera="push_in", vignette=0.0, grain=1.0,
                     frame="none"))
    if d:
        LOOK.update(d)
    return LOOK["name"]


def _vignette_mask():
    global _VIG
    if _VIG is None:
        yy, xx = np.mgrid[0:1920, 0:1080].astype(np.float32)
        r = np.sqrt(((xx - 540) / 540) ** 2 + ((yy - 960) / 960) ** 2) / 1.414
        _VIG = np.clip((r - 0.35) / 0.65, 0, 1)[:, :, None] ** 1.6
    return _VIG


# ---------------------------------------------------------------- daily template
# daily_template.py builds one whole template per slot (scene, style, font, align, size,
# spacing, stroke, shadow, y_shift, accent style + colour, camera, grade, vignette,
# grain, frame, background hue/flip/tint and the generated cast). Everything the
# renderer draws reads from TPL — nothing visual is fixed any more.
TPL = {}


def set_template(tpl):
    """Apply a template dict from daily_template.py (or clear it with None)."""
    TPL.clear()
    if not tpl:
        return None
    TPL.update(tpl)
    names = BY_NAME
    set_look(tpl.get("grade", "plain") if tpl.get("grade") in names else "plain")
    LOOK["camera"] = tpl.get("camera", LOOK["camera"])
    LOOK["vignette"] = tpl.get("vignette", LOOK["vignette"])
    LOOK["grain"] = tpl.get("grain", LOOK["grain"])
    LOOK["frame"] = tpl.get("frame", LOOK["frame"])
    LOOK["align"] = tpl.get("align", LOOK["align"])
    LOOK["name"] = tpl.get("grade", LOOK["name"])
    BOIL["on"] = (tpl.get("style", "flat") == "sketch")   # the template owns flat/sketch too
    if tpl.get("cast"):
        use_cast_dict(tpl["cast"])
    return TPL


def _tpl_bg(img):
    """Background treatment from the template: hue rotation, mirror, colour wash."""
    if not TPL:
        return img
    im = img.convert("RGB")
    hue = int(TPL.get("bg_hue", 0) or 0)
    if hue:
        h, s, v = im.convert("HSV").split()
        h = h.point(lambda p: (p + int(hue * 255 / 360)) % 256)
        im = Image.merge("HSV", (h, s, v)).convert("RGB")
    if TPL.get("bg_flip"):
        im = ImageOps.mirror(im)
    tint = TPL.get("bg_tint")
    if tint:
        r, g, b, a = tint
        im = Image.blend(im, Image.new("RGB", im.size, (int(r), int(g), int(b))), float(a))
    return im

# ---------------------------------------------------------------- cast bank
# Every reel must look new - the character too, not only the scene (owner's
# instruction, 24/12/2026). use_cast(name) swaps the palette + face/hair flags.
CASTS = {
    "man_yellow": dict(skin=(206, 141, 98), skin_d=(178, 114, 78), hair=(40, 28, 24),
                       shirt=(222, 168, 84), shirt_d=(188, 138, 62), pants=(58, 74, 102),
                       moustache=True, long_hair=False),
    "woman_teal": dict(skin=(216, 154, 112), skin_d=(188, 126, 88), hair=(28, 22, 20),
                       shirt=(58, 150, 150), shirt_d=(40, 120, 120), pants=(70, 62, 92),
                       moustache=False, long_hair=True),
    "man_grey": dict(skin=(198, 136, 96), skin_d=(170, 110, 74), hair=(206, 206, 212),
                     shirt=(122, 86, 160), shirt_d=(98, 66, 132), pants=(52, 56, 74),
                     moustache=True, long_hair=False),
    "woman_maroon": dict(skin=(210, 146, 104), skin_d=(182, 118, 82), hair=(34, 24, 22),
                         shirt=(168, 64, 80), shirt_d=(136, 48, 62), pants=(80, 60, 70),
                         moustache=False, long_hair=True),
    "man_green": dict(skin=(200, 140, 100), skin_d=(172, 114, 80), hair=(30, 24, 22),
                      shirt=(72, 150, 96), shirt_d=(54, 120, 74), pants=(60, 60, 82),
                      moustache=False, long_hair=False),
}
MOUSTACHE = True
LONG_HAIR = False
HAIR_STYLE = "short"          # short | long | bun | cap  (set by the daily template)
GLASSES = False


def use_cast(name):
    global SKIN, SKIN_D, HAIR, SHIRT, SHIRT_D, PANTS, MOUSTACHE, LONG_HAIR, HAIR_STYLE, GLASSES
    c = CASTS.get(name, CASTS["man_yellow"])
    SKIN, SKIN_D, HAIR = c["skin"], c["skin_d"], c["hair"]
    SHIRT, SHIRT_D, PANTS = c["shirt"], c["shirt_d"], c["pants"]
    MOUSTACHE, LONG_HAIR = c["moustache"], c["long_hair"]
    HAIR_STYLE = "long" if c["long_hair"] else "short"
    GLASSES = False


def use_cast_dict(c):
    """Apply the cast generated by daily_template.py (skin, hair, shirt, style, glasses)."""
    global SKIN, SKIN_D, HAIR, SHIRT, SHIRT_D, PANTS, MOUSTACHE, LONG_HAIR, HAIR_STYLE, GLASSES
    SKIN = tuple(c.get("skin", SKIN))
    SKIN_D = tuple(c.get("skin_d", SKIN_D))
    HAIR = tuple(c.get("hair", HAIR))
    SHIRT = tuple(c.get("shirt", SHIRT))
    SHIRT_D = tuple(c.get("shirt_d", SHIRT_D))
    PANTS = tuple(c.get("pants", PANTS))
    MOUSTACHE = bool(c.get("moustache", MOUSTACHE))
    LONG_HAIR = bool(c.get("long_hair", LONG_HAIR))
    HAIR_STYLE = c.get("hair_style", "short")
    GLASSES = bool(c.get("glasses", False))


# ---------------------------------------------------------------- helpers
def vgrad(c1, c2, y0=0, y1=None):
    y1 = H if y1 is None else y1
    h = max(1, y1 - y0)
    t = np.linspace(0, 1, h)[:, None]
    arr = (np.array(c1, float)[None, :] * (1 - t) +
           np.array(c2, float)[None, :] * t).astype(np.uint8)
    arr = np.repeat(arr[:, None, :], W, axis=1)
    return Image.fromarray(arr, "RGB")


def poly(d, pts, col, ow=OW, oc=OUT):
    d.polygon(pts, fill=col)
    if ow:
        d.line(list(pts) + [pts[0]], fill=oc, width=int(ow), joint="curve")


def cap(d, p, r, col):
    d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)


def limb(d, pts, w, col, ow=OW):
    d.line(pts, fill=OUT, width=int(w + 2 * ow), joint="curve")
    cap(d, pts[0], w / 2 + ow, OUT)
    cap(d, pts[-1], w / 2 + ow, OUT)
    d.line(pts, fill=col, width=int(w), joint="curve")
    cap(d, pts[0], w / 2, col)
    cap(d, pts[-1], w / 2, col)


def two_bone(origin, l1, l2, a1, a2):
    """a1/a2 radians from straight-down."""
    k = (origin[0] + math.sin(a1) * l1, origin[1] + math.cos(a1) * l1)
    e = (k[0] + math.sin(a2) * l2, k[1] + math.cos(a2) * l2)
    return k, e


# ---------------------------------------------------------------- character
def draw_head(img, cx, cy, h, tilt=0.0, blink=0.0, look=(0.0, 0.0)):
    S = int(0.52 * h)
    lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    c = (S / 2, S / 2)
    rx, ry = 0.072 * h, 0.090 * h
    # ears
    for sx in (-1, 1):
        d.ellipse([c[0] + sx * rx - 0.014 * h, c[1] - 0.018 * h,
                   c[0] + sx * rx + 0.014 * h, c[1] + 0.018 * h],
                  fill=SKIN, outline=OUT, width=int(OW * 0.8))
    # long hair behind the face (woman casts)
    if LONG_HAIR:
        d.ellipse([c[0] - rx * 1.28, c[1] - ry * 1.06, c[0] + rx * 1.28, c[1] + ry * 1.45],
                  fill=HAIR, outline=OUT, width=OW)
    # face
    d.ellipse([c[0] - rx, c[1] - ry, c[0] + rx, c[1] + ry],
              fill=SKIN, outline=OUT, width=OW)
    # hair — messy crop over the top
    hx = 0.082 * h
    pts = []
    n = 22
    for i in range(n + 1):
        a = math.pi + i * math.pi / n
        r = 1.0 + (0.16 if i % 3 == 0 else 0.0)
        pts.append((c[0] + math.cos(a) * hx * r, c[1] - 0.012 * h + math.sin(a) * 0.098 * h * r))
    pts += [(c[0] + hx, c[1] - 0.004 * h), (c[0] + 0.030 * h, c[1] - 0.040 * h),
            (c[0] - 0.014 * h, c[1] - 0.028 * h), (c[0] - hx, c[1] - 0.004 * h)]
    poly(d, pts, HAIR, ow=OW * 0.9)
    # sideburns
    for sx in (-1, 1):
        d.polygon([(c[0] + sx * rx * 0.92, c[1] - 0.030 * h),
                   (c[0] + sx * rx * 1.04, c[1] - 0.030 * h),
                   (c[0] + sx * rx * 1.00, c[1] + 0.010 * h),
                   (c[0] + sx * rx * 0.90, c[1] + 0.010 * h)], fill=HAIR)
    ex, ey = look
    eye_dx, eye_y = 0.030 * h, 0.006 * h + ey * 0.008 * h
    for sx in (-1, 1):
        cx2 = c[0] + sx * eye_dx + ex * 0.010 * h
        if blink > 0.75:
            d.line([cx2 - 0.014 * h, c[1] - eye_y, cx2 + 0.014 * h, c[1] - eye_y],
                   fill=OUT, width=int(4 * SS))
        else:
            rr = 0.0125 * h
            d.ellipse([cx2 - rr, c[1] - eye_y - rr * (1 - blink * 0.75),
                       cx2 + rr, c[1] - eye_y + rr * (1 - blink * 0.75)],
                      fill=WHITE, outline=OUT, width=int(2 * SS))
            pr = 0.0055 * h
            d.ellipse([cx2 + ex * 0.006 * h - pr, c[1] - eye_y - pr,
                       cx2 + ex * 0.006 * h + pr, c[1] - eye_y + pr], fill=OUT)
        # brow
        d.line([cx2 - 0.016 * h, c[1] - eye_y - 0.026 * h,
                cx2 + 0.016 * h, c[1] - eye_y - 0.030 * h],
               fill=HAIR, width=int(5 * SS))
    # nose
    d.line([c[0] - 0.002 * h, c[1] + 0.010 * h, c[0] + 0.004 * h, c[1] + 0.022 * h],
           fill=SKIN_D, width=int(4 * SS))
    # moustache (only on the man casts)
    if MOUSTACHE:
        d.ellipse([c[0] - 0.024 * h, c[1] + 0.028 * h, c[0] + 0.024 * h, c[1] + 0.042 * h], fill=HAIR)
    # hair style from the daily template: bun or cap on top of the crop
    if HAIR_STYLE == "bun":
        d.ellipse([c[0] - 0.028 * h, c[1] - 0.118 * h, c[0] + 0.028 * h, c[1] - 0.066 * h],
                  fill=HAIR, outline=OUT, width=int(OW * 0.8))
    elif HAIR_STYLE == "cap":
        d.pieslice([c[0] - 0.082 * h, c[1] - 0.114 * h, c[0] + 0.082 * h, c[1] - 0.004 * h],
                   180, 360, fill=SHIRT, outline=OUT, width=OW)
        d.rounded_rectangle([c[0] - 0.020 * h, c[1] - 0.094 * h, c[0] + 0.122 * h, c[1] - 0.074 * h],
                            radius=0.010 * h, fill=SHIRT_D, outline=OUT, width=int(OW * 0.7))
    # glasses (daily template)
    if GLASSES:
        for sx in (-1, 1):
            cx2 = c[0] + sx * eye_dx + ex * 0.010 * h
            d.rounded_rectangle([cx2 - 0.024 * h, c[1] - eye_y - 0.018 * h,
                                 cx2 + 0.024 * h, c[1] - eye_y + 0.018 * h],
                                radius=0.006 * h, outline=OUT, width=int(3 * SS))
        d.line([c[0] - eye_dx + 0.024 * h, c[1] - eye_y,
                c[0] + eye_dx - 0.024 * h, c[1] - eye_y], fill=OUT, width=int(3 * SS))
    # mouth
    d.arc([c[0] - 0.016 * h, c[1] + 0.044 * h, c[0] + 0.016 * h, c[1] + 0.066 * h],
          start=15, end=165, fill=OUT, width=int(3 * SS))

    lay = lay.rotate(tilt, resample=Image.BICUBIC, center=(c[0], c[1]))
    img.alpha_composite(lay, (int(cx - S / 2), int(cy - S / 2)))


def draw_man(img, cx, feet, h, walk=0.0, blink=0.0, tilt=0.0, look=(0, 0),
             arms="down", phone=False, hip_hand=False):
    if TPL:
        # the daily template also picks the pose and the body size
        pose = TPL.get("pose")
        if pose == "hip":
            arms, hip_hand, phone = "down", True, False
        elif pose == "phone":
            arms, hip_hand, phone = "phone", False, True
        elif pose == "down":
            arms, hip_hand, phone = "down", False, False
        h = h * float(TPL.get("body_scale", 1.0))
    d = ImageDraw.Draw(img)
    bob = -abs(math.sin(walk)) * 0.012 * h if walk else 0.0
    top = feet + bob
    sho = top - 0.80 * h

    # ---- ground shadow
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - 0.20 * h, feet - 0.022 * h, cx + 0.20 * h, feet + 0.018 * h],
                               fill=(20, 14, 12, 70))
    img.alpha_composite(sh)

    # ---- legs
    for sx in (-1, 1):
        ph = walk + (0 if sx < 0 else math.pi)
        swing = math.sin(ph) * (0.22 if walk else 0.03)
        bend = max(0.0, -math.cos(ph)) * (0.42 if walk else 0.0)
        hipx = (cx + sx * 0.048 * h, top - 0.47 * h)
        knee, ankle = two_bone(hipx, 0.235 * h, 0.235 * h, swing, swing - bend)
        limb(d, [hipx, knee, ankle], 0.082 * h, PANTS)
        # sandal
        d.rounded_rectangle([ankle[0] - 0.038 * h, ankle[1] - 0.006 * h,
                             ankle[0] + 0.058 * h, ankle[1] + 0.022 * h],
                            radius=0.011 * h, fill=(96, 62, 44), outline=OUT, width=int(3 * SS))
    # pelvis block so no gap shows under the shirt
    d.rounded_rectangle([cx - 0.098 * h, top - 0.50 * h, cx + 0.098 * h, top - 0.40 * h],
                        radius=0.03 * h, fill=PANTS, outline=OUT, width=int(3 * SS))

    # ---- torso (shirt)
    pts = [(cx - 0.118 * h, sho), (cx + 0.118 * h, sho),
           (cx + 0.104 * h, top - 0.58 * h), (cx + 0.112 * h, top - 0.33 * h),
           (cx - 0.112 * h, top - 0.33 * h), (cx - 0.104 * h, top - 0.58 * h)]
    poly(d, pts, SHIRT)
    # collar
    d.polygon([(cx - 0.046 * h, sho), (cx, sho + 0.068 * h), (cx + 0.046 * h, sho)],
              fill=SHIRT_D, outline=OUT)
    # buttons + pocket
    for i in range(4):
        by = sho + 0.092 * h + i * 0.070 * h
        d.ellipse([cx - 0.006 * h, by, cx + 0.006 * h, by + 0.012 * h], fill=OUT)
    d.rectangle([cx + 0.026 * h, sho + 0.095 * h, cx + 0.086 * h, sho + 0.170 * h],
                fill=SHIRT_D, outline=OUT, width=int(3 * SS))

    # ---- arms (shirt sleeve to the elbow, skin forearm)
    hands = []
    for sx in (-1, 1):
        s = (cx + sx * 0.098 * h, sho + 0.030 * h)
        if arms == "walk":
            ph = walk + (math.pi if sx < 0 else 0)
            a1 = -math.sin(ph) * 0.40 * sx
            elbow, hand = two_bone(s, 0.150 * h, 0.150 * h, a1 + 0.08 * sx, a1 + 0.22 * sx)
        elif arms == "phone" and sx < 0:
            elbow = (s[0] - 0.045 * h, s[1] + 0.145 * h)
            hand = (cx - 0.020 * h, s[1] + 0.255 * h)
        elif hip_hand and sx > 0:
            elbow = (s[0] + 0.070 * h, s[1] + 0.125 * h)
            hand = (cx + 0.080 * h, top - 0.40 * h)
        else:
            elbow = (s[0] + 0.022 * h * sx, s[1] + 0.150 * h)
            hand = (s[0] + 0.030 * h * sx, s[1] + 0.285 * h)
        sl = (s[0] + (elbow[0] - s[0]) * 0.46, s[1] + (elbow[1] - s[1]) * 0.46)
        limb(d, [s, sl], 0.060 * h, SHIRT)
        limb(d, [sl, hand], 0.048 * h, SKIN)
        cap(d, hand, 0.024 * h, SKIN)
        hands.append(hand)

    # ---- neck + head
    d.rectangle([cx - 0.030 * h, sho - 0.060 * h, cx + 0.030 * h, sho + 0.024 * h],
                fill=SKIN_D, outline=OUT, width=int(3 * SS))
    draw_head(img, cx, top - 0.905 * h, h, tilt=tilt, blink=blink, look=look)

    # ---- phone
    if phone:
        px, py = hands[0][0] - 0.012 * h, hands[0][1] - 0.030 * h
        d.rounded_rectangle([px, py, px + 0.055 * h, py + 0.095 * h],
                            radius=0.008 * h, fill=(236, 240, 246), outline=OUT, width=int(3 * SS))
        d.rounded_rectangle([px + 0.008 * h, py + 0.010 * h, px + 0.047 * h, py + 0.070 * h],
                            radius=0.004 * h, fill=(150, 196, 220))


# ---------------------------------------------------------------- backgrounds
def bg_street_morning():
    img = vgrad((176, 206, 202), (232, 228, 208))
    d = ImageDraw.Draw(img)
    # sun
    d.ellipse([0.66 * W, 0.10 * H, 0.66 * W + 0.20 * W, 0.10 * H + 0.20 * W], fill=(250, 232, 190))
    # far buildings
    for i, (x, w, hh, c) in enumerate([(0.00, 0.22, 0.20, (166, 186, 184)),
                                       (0.20, 0.26, 0.26, (176, 196, 192)),
                                       (0.44, 0.20, 0.16, (158, 178, 178)),
                                       (0.62, 0.30, 0.24, (170, 190, 186)),
                                       (0.88, 0.14, 0.18, (162, 182, 180))]):
        top = 0.56 * H - hh * H
        d.rectangle([x * W, top, (x + w) * W, 0.56 * H], fill=c, outline=OUT, width=int(3 * SS))
        for r in range(int(hh * 5)):
            for cc in range(int(w * 12)):
                wx = x * W + 0.014 * W + cc * 0.055 * W
                wy = top + 0.016 * H + r * 0.030 * H
                if wx < (x + w) * W - 0.02 * W:
                    d.rectangle([wx, wy, wx + 0.022 * W, wy + 0.014 * H], fill=(226, 232, 226))
    # ground + road
    d.rectangle([0, 0.56 * H, W, H], fill=(200, 180, 152))
    d.rectangle([0, 0.755 * H, W, H], fill=(126, 124, 118))
    d.rectangle([0, 0.755 * H, W, 0.762 * H], fill=(150, 148, 142))
    for i in range(6):
        x = (i * 0.24 - 0.06) * W
        d.rectangle([x, 0.86 * H, x + 0.10 * W, 0.868 * H], fill=(226, 222, 208))
    # bus shelter pole + board
    d.rectangle([0.06 * W, 0.40 * H, 0.078 * W, 0.79 * H], fill=(120, 128, 130), outline=OUT, width=int(3 * SS))
    d.rounded_rectangle([0.03 * W, 0.36 * H, 0.24 * W, 0.42 * H], radius=0.012 * W,
                        fill=(232, 236, 226), outline=OUT, width=int(3 * SS))
    return img


def draw_auto(img, cx, base, s):
    """Flat-vector auto-rickshaw. s = overall width scale."""
    d = ImageDraw.Draw(img)
    body = (240, 192, 66)
    d.ellipse([cx - 0.60 * s, base - 0.04 * s, cx + 0.60 * s, base + 0.05 * s], fill=(104, 100, 94))
    # black lower tub
    d.rounded_rectangle([cx - 0.56 * s, base - 0.46 * s, cx + 0.56 * s, base - 0.12 * s],
                        radius=0.12 * s, fill=(44, 40, 38), outline=OUT, width=int(3 * SS))
    # yellow cabin
    d.rounded_rectangle([cx - 0.56 * s, base - 0.92 * s, cx + 0.50 * s, base - 0.40 * s],
                        radius=0.16 * s, fill=body, outline=OUT, width=int(3 * SS))
    # roof line + windshield
    d.rounded_rectangle([cx - 0.44 * s, base - 0.86 * s, cx + 0.34 * s, base - 0.56 * s],
                        radius=0.07 * s, fill=(198, 216, 214), outline=OUT, width=int(3 * SS))
    d.line([cx - 0.05 * s, base - 0.86 * s, cx - 0.05 * s, base - 0.56 * s],
           fill=OUT, width=int(3 * SS))
    # driver hint + headlight
    d.ellipse([cx - 0.40 * s, base - 0.72 * s, cx - 0.30 * s, base - 0.62 * s], fill=HAIR)
    d.ellipse([cx + 0.40 * s, base - 0.34 * s, cx + 0.50 * s, base - 0.24 * s],
              fill=(250, 240, 200), outline=OUT, width=int(2 * SS))
    # wheels sit on the tub
    for wx in (-0.34, 0.34):
        r = 0.15 * s
        cyw = base - 0.13 * s
        d.ellipse([cx + wx * s - r, cyw - r, cx + wx * s + r, cyw + r],
                  fill=(38, 34, 32), outline=OUT, width=int(3 * SS))
        d.ellipse([cx + wx * s - 0.055 * s, cyw - 0.055 * s, cx + wx * s + 0.055 * s, cyw + 0.055 * s],
                  fill=(150, 148, 142))


def bg_street_evening():
    img = vgrad((238, 156, 128), (250, 206, 158))
    d = ImageDraw.Draw(img)
    d.ellipse([0.10 * W, 0.30 * H, 0.10 * W + 0.30 * W, 0.30 * H + 0.30 * W], fill=(252, 226, 176))
    # shop wall
    d.rectangle([0, 0.50 * H, W, H], fill=(196, 150, 128))
    d.rectangle([0, 0.50 * H, W, 0.525 * H], fill=(168, 124, 106))
    # shutters
    for i, x in enumerate((0.04, 0.36, 0.68)):
        d.rectangle([x * W, 0.58 * H, (x + 0.28) * W, 0.86 * H], fill=(150, 106, 96), outline=OUT, width=int(3 * SS))
        for k in range(8):
            y = 0.585 * H + k * 0.034 * H
            d.line([x * W + 0.01 * W, y, (x + 0.27) * W, y], fill=(132, 92, 84), width=int(2 * SS))
    # footpath
    d.rectangle([0, 0.86 * H, W, H], fill=(170, 138, 118))
    d.line([0, 0.86 * H, W, 0.86 * H], fill=OUT, width=int(3 * SS))
    return img


def bg_rooftop_night():
    img = vgrad((24, 36, 66), (54, 76, 118))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(11)
    for _ in range(70):
        x, y = rng.uniform(0, W), rng.uniform(0, 0.55 * H)
        r = rng.uniform(0.0015, 0.0035) * W
        d.ellipse([x, y, x + r, y + r], fill=(238, 238, 226))
    # moon
    d.ellipse([0.70 * W, 0.10 * H, 0.70 * W + 0.18 * W, 0.10 * H + 0.18 * W], fill=(246, 240, 214))
    # skyline
    for x, w, hh in [(0.0, 0.14, 0.20), (0.12, 0.18, 0.30), (0.28, 0.12, 0.16),
                     (0.38, 0.22, 0.26), (0.58, 0.16, 0.18), (0.72, 0.20, 0.32), (0.90, 0.12, 0.22)]:
        top = 0.72 * H - hh * H
        d.rectangle([x * W, top, (x + w) * W, 0.80 * H], fill=(26, 32, 48), outline=(16, 20, 32), width=int(2 * SS))
        for r in range(int(hh * 6)):
            for cc in range(int(w * 10)):
                if (r + cc) % 3 == 0:
                    wx = x * W + 0.012 * W + cc * 0.055 * W
                    wy = top + 0.014 * H + r * 0.026 * H
                    if wx < (x + w) * W - 0.02 * W:
                        d.rectangle([wx, wy, wx + 0.016 * W, wy + 0.010 * H], fill=(240, 206, 138))
    # terrace
    d.rectangle([0, 0.80 * H, W, H], fill=(40, 46, 62))
    d.rectangle([0, 0.80 * H, W, 0.815 * H], fill=(60, 68, 88))
    return img



def bg_terrace_dawn():
    """New scene: a terrace at sunrise - water tank, clothesline, parapet, birds."""
    img = vgrad((255, 168, 120), (255, 224, 172))
    d = ImageDraw.Draw(img)
    sx, sy, sr = 0.72 * W, 0.30 * H, 0.085 * W
    d.ellipse([sx - sr * 2.6, sy - sr * 2.6, sx + sr * 2.6, sy + sr * 2.6], fill=(255, 206, 140))
    d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 248, 220))
    for x, w, hh in [(0.02, 0.12, 0.16), (0.16, 0.16, 0.24), (0.34, 0.10, 0.14),
                     (0.46, 0.20, 0.20), (0.68, 0.14, 0.12), (0.84, 0.16, 0.22)]:
        top = 0.62 * H - hh * H
        d.rectangle([x * W, top, (x + w) * W, 0.70 * H], fill=(222, 150, 132))
    d.rectangle([0, 0.70 * H, W, 0.76 * H], fill=(198, 130, 108), outline=OUT, width=int(3 * SS))
    d.rectangle([0, 0.76 * H, W, H], fill=(150, 96, 84))
    # water tank on the left
    d.rectangle([0.06 * W, 0.36 * H, 0.28 * W, 0.56 * H], fill=(58, 96, 112), outline=OUT, width=int(3 * SS))
    d.polygon([(0.04 * W, 0.36 * H), (0.17 * W, 0.29 * H), (0.30 * W, 0.36 * H)],
              fill=(74, 112, 128), outline=OUT)
    # clothesline + three clothes
    d.line([0, 0.44 * H, W, 0.40 * H], fill=OUT, width=int(2 * SS))
    for i, cx in enumerate((0.36, 0.50, 0.64)):
        top = 0.415 * H + i * 0.004 * H
        d.rectangle([cx * W, top, (cx + 0.09) * W, top + 0.10 * H],
                    fill=(250, 242, 222), outline=OUT, width=int(2 * SS))
    return img


def bg_room_night():
    """New scene: a room at night - window with moon, desk, lamp."""
    img = Image.new("RGB", (W, H), (34, 44, 62))
    d = ImageDraw.Draw(img)
    wx0, wy0, wx1, wy1 = 0.14 * W, 0.15 * H, 0.86 * W, 0.55 * H
    d.rectangle([wx0, wy0, wx1, wy1], fill=(16, 24, 44), outline=OUT, width=int(4 * SS))
    rng = np.random.default_rng(21)
    for _ in range(46):
        x = rng.uniform(wx0 + 12, wx1 - 12)
        y = rng.uniform(wy0 + 12, wy1 - 60)
        r = rng.uniform(0.0015, 0.0035) * W
        d.ellipse([x, y, x + r, y + r], fill=(238, 238, 226))
    d.ellipse([0.62 * W, 0.19 * H, 0.74 * W, 0.31 * H], fill=(246, 240, 214))
    d.line([W / 2, wy0, W / 2, wy1], fill=OUT, width=int(4 * SS))
    d.line([wx0, (wy0 + wy1) / 2, wx1, (wy0 + wy1) / 2], fill=OUT, width=int(4 * SS))
    d.rectangle([0, 0.80 * H, W, H], fill=(52, 44, 40))
    d.rectangle([0.05 * W, 0.70 * H, 0.45 * W, 0.73 * H], fill=(120, 84, 62), outline=OUT, width=int(3 * SS))
    d.rectangle([0.08 * W, 0.73 * H, 0.12 * W, 0.86 * H], fill=(100, 70, 52))
    d.rectangle([0.38 * W, 0.73 * H, 0.42 * W, 0.86 * H], fill=(100, 70, 52))
    d.line([0.36 * W, 0.70 * H, 0.36 * W, 0.60 * H], fill=OUT, width=int(3 * SS))
    d.polygon([(0.31 * W, 0.555 * H), (0.41 * W, 0.555 * H), (0.39 * W, 0.61 * H), (0.33 * W, 0.61 * H)],
              fill=(250, 214, 120), outline=OUT)
    return img


def bg_beach():
    """New scene: a beach at sunset - sea, sand, palm tree, sun on the horizon."""
    img = vgrad((255, 170, 120), (255, 228, 176))
    d = ImageDraw.Draw(img)
    sx, sy, sr = 0.68 * W, 0.30 * H, 0.10 * W
    d.ellipse([sx - sr * 2.2, sy - sr * 2.2, sx + sr * 2.2, sy + sr * 2.2], fill=(255, 210, 150))
    d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 246, 208))
    d.rectangle([0, 0.46 * H, W, 0.78 * H], fill=(40, 120, 150))
    d.rectangle([0, 0.78 * H, W, H], fill=(240, 214, 160))
    d.line([0, 0.78 * H, W, 0.78 * H], fill=(255, 240, 210), width=int(4 * SS))
    # palm tree on the left
    top = (0.12 * W, 0.50 * H)
    d.line([0.07 * W, 0.84 * H, top[0], top[1]], fill=(96, 64, 44), width=int(0.030 * W))
    for ang in (-2.9, -2.3, -1.7, -1.1, -0.5, 0.1):
        ex = top[0] + math.cos(ang) * 0.20 * W
        ey = top[1] + math.sin(ang) * 0.11 * H
        d.line([top[0], top[1], ex, ey], fill=(48, 110, 70), width=int(0.022 * W))
        d.ellipse([ex - 0.05 * W, ey - 0.03 * H, ex + 0.05 * W, ey + 0.03 * H], fill=(56, 130, 82))
    return img


def bg_village():
    """New scene: a Tamil village morning - hut, fields, tree, fence."""
    img = vgrad((168, 208, 214), (240, 232, 196))
    d = ImageDraw.Draw(img)
    sx, sy, sr = 0.74 * W, 0.22 * H, 0.085 * W
    d.ellipse([sx - sr * 2.4, sy - sr * 2.4, sx + sr * 2.4, sy + sr * 2.4], fill=(255, 226, 160))
    d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 248, 214))
    # far hills
    d.polygon([(0, 0.50 * H), (0.22 * W, 0.40 * H), (0.46 * W, 0.50 * H)], fill=(150, 186, 164))
    d.polygon([(0.40 * W, 0.50 * H), (0.70 * W, 0.38 * H), (1.0 * W, 0.50 * H)], fill=(138, 176, 156))
    # fields
    d.rectangle([0, 0.50 * H, W, 0.70 * H], fill=(124, 168, 86))
    for i in range(5):
        y = 0.50 * H + i * 0.045 * H
        d.line([0, y, W, y + 0.01 * H], fill=(96, 140, 66), width=int(3 * SS))
    d.rectangle([0, 0.70 * H, W, H], fill=(196, 168, 122))
    d.line([0, 0.70 * H, W, 0.70 * H], fill=OUT, width=int(3 * SS))
    # hut
    hx0, hx1 = 0.08 * W, 0.46 * W
    d.rectangle([hx0, 0.52 * H, hx1, 0.78 * H], fill=(226, 196, 148), outline=OUT, width=int(3 * SS))
    d.polygon([(0.04 * W, 0.52 * H), (0.27 * W, 0.38 * H), (0.50 * W, 0.52 * H)],
              fill=(196, 132, 78), outline=OUT)
    for k in range(7):
        x = 0.07 * W + k * 0.062 * W
        d.line([x, 0.52 * H, x + 0.03 * W, 0.40 * H], fill=(160, 100, 56), width=int(2 * SS))
    d.rectangle([0.22 * W, 0.60 * H, 0.32 * W, 0.78 * H], fill=(88, 54, 40), outline=OUT,
                width=int(3 * SS))
    d.rectangle([0.36 * W, 0.58 * H, 0.42 * W, 0.64 * H], fill=(90, 130, 160), outline=OUT,
                width=int(3 * SS))
    # tree
    tx, ty = 0.80 * W, 0.44 * H
    d.line([tx, 0.76 * H, tx, ty], fill=(96, 64, 44), width=int(0.030 * W))
    for ang in (-2.6, -2.0, -1.5, -1.0, -0.4):
        ex = tx + math.cos(ang) * 0.20 * W
        ey = ty + math.sin(ang) * 0.12 * H
        d.line([tx, ty, ex, ey], fill=(74, 56, 40), width=int(0.016 * W))
        d.ellipse([ex - 0.10 * W, ey - 0.06 * H, ex + 0.10 * W, ey + 0.06 * H],
                  fill=(62, 128, 76))
    d.ellipse([tx - 0.14 * W, ty - 0.12 * H, tx + 0.14 * W, ty + 0.06 * H], fill=(74, 142, 86))
    # fence
    for k in range(9):
        fx = 0.50 * W + k * 0.055 * W
        d.line([fx, 0.72 * H, fx, 0.80 * H], fill=(150, 110, 70), width=int(5 * SS))
    d.line([0.50 * W, 0.745 * H, 0.99 * W, 0.745 * H], fill=(150, 110, 70), width=int(4 * SS))
    return img


def bg_market():
    """New scene: a busy street market - stalls, awnings, baskets of vegetables."""
    img = vgrad((150, 196, 224), (226, 236, 226))
    d = ImageDraw.Draw(img)
    # shop row behind
    for i, (x, w, hh, c) in enumerate([(0.00, 0.30, 0.26, (196, 176, 150)),
                                       (0.30, 0.34, 0.32, (176, 160, 140)),
                                       (0.64, 0.36, 0.24, (186, 170, 148))]):
        top = 0.52 * H - hh * H
        d.rectangle([x * W, top, (x + w) * W, 0.62 * H], fill=c, outline=OUT, width=int(3 * SS))
        for r in range(3):
            for cc in range(4):
                wx = x * W + 0.03 * W + cc * 0.065 * W
                wy = top + 0.03 * H + r * 0.06 * H
                if wx < (x + w) * W - 0.04 * W:
                    d.rectangle([wx, wy, wx + 0.035 * W, wy + 0.03 * H], fill=(226, 236, 230),
                                outline=OUT, width=int(2 * SS))
    # ground
    d.rectangle([0, 0.62 * H, W, H], fill=(178, 150, 118))
    d.rectangle([0, 0.62 * H, W, 0.64 * H], fill=(150, 124, 96))
    # two stalls with striped awnings
    for sx, col in ((0.05 * W, (208, 70, 64)), (0.55 * W, (54, 130, 170))):
        d.rectangle([sx, 0.56 * H, sx + 0.40 * W, 0.80 * H], fill=(226, 200, 160),
                    outline=OUT, width=int(3 * SS))
        for k in range(5):
            d.rectangle([sx + k * 0.08 * W, 0.44 * H, sx + (k + 1) * 0.08 * W, 0.50 * H],
                        fill=col if k % 2 == 0 else (248, 240, 224), outline=OUT,
                        width=int(2 * SS))
        d.line([sx, 0.50 * H, sx, 0.56 * H], fill=OUT, width=int(3 * SS))
        d.line([sx + 0.40 * W, 0.50 * H, sx + 0.40 * W, 0.56 * H], fill=OUT, width=int(3 * SS))
        # baskets
        for bx, bc in ((sx + 0.06 * W, (220, 120, 60)), (sx + 0.17 * W, (110, 160, 80)),
                       (sx + 0.28 * W, (200, 70, 70))):
            d.ellipse([bx, 0.68 * H, bx + 0.09 * W, 0.74 * H], fill=(150, 110, 70),
                      outline=OUT, width=int(3 * SS))
            d.ellipse([bx + 0.012 * W, 0.672 * H, bx + 0.078 * W, 0.715 * H], fill=bc,
                      outline=OUT, width=int(2 * SS))
    return img


def bg_endcard():
    img = vgrad((14, 22, 40), (26, 38, 64))
    d = ImageDraw.Draw(img)
    for i in range(14):
        y = 0.08 * H + i * 0.062 * H
        d.line([0, y, W, y], fill=(24, 34, 56), width=int(2 * SS))
    return img


# ---------------------------------------------------------------- text
_font_cache = {}


def font(path, size):
    k = (path, int(size))
    if k not in _font_cache:
        _font_cache[k] = ImageFont.truetype(path, int(size))
    return _font_cache[k]


def text_block(img, lines, cy, fpath, size, fill=WHITE, alpha=1.0, slide=0.0,
               spacing=1.14, maxw=0.86 * W, stroke=0):
    size = float(size)
    is_accent = (fpath == F_SLANT)
    if TPL:
        cy += float(TPL.get("y_shift", 0.0)) * H
        if not is_accent:
            if any("\u0b80" <= ch <= "\u0bff" for ln in lines for ch in ln):
                fpath = TPL.get("font") or fpath   # Tamil lines take the template font
            size *= float(TPL.get("size_scale", 1.0))
            spacing = float(TPL.get("spacing", spacing))
            stroke = int(float(TPL.get("stroke", 0.0)) * H) if TPL.get("stroke") else 0
    f = font(fpath, size)
    widest = max(ImageDraw.Draw(img).textbbox((0, 0), ln, font=f)[2] for ln in lines)
    if widest > maxw:
        size *= maxw / widest
        f = font(fpath, size)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    lh = size * spacing
    y = cy - lh * (len(lines) - 1) / 2 + slide
    align = LOOK.get("align", "center")

    def _x(bb, wln):
        if align == "left":
            return 0.075 * W - bb[0]
        if align == "right":
            return 0.925 * W - wln - bb[0]
        return (W - wln) / 2 - bb[0]

    if is_accent and TPL and len(lines) == 1:
        # accent line dressed by the template: serif | chip | underline | bars
        ln = lines[0]
        bb = d.textbbox((0, 0), ln, font=f)
        wln = bb[2] - bb[0]
        x = _x(bb, wln)
        yy = y - (bb[3] + bb[1]) / 2
        style = TPL.get("accent_style", "serif")
        col = tuple(int(c) for c in TPL.get("accent_col", (250, 238, 220)))
        astroke = max(int(stroke), int(4 * SS))   # always legible over any background
        if style == "chip":
            pad = 0.016 * H
            d.rounded_rectangle([x + bb[0] - pad, yy + bb[1] - pad * 0.55,
                                 x + bb[0] + wln + pad, yy + bb[3] + pad * 0.55],
                                radius=pad, fill=col + (235,))
            d.text((x, yy), ln, font=f, fill=(26, 18, 14, 255))
        elif style == "underline":
            d.text((x, yy), ln, font=f, fill=col + (255,), stroke_width=astroke,
                   stroke_fill=(20, 14, 12, 235))
            d.line([x + bb[0], yy + bb[3] + 0.014 * H, x + bb[0] + wln, yy + bb[3] + 0.014 * H],
                   fill=col + (255,), width=int(7 * SS))
        elif style == "bars":
            d.text((x, yy), ln, font=f, fill=col + (255,), stroke_width=astroke,
                   stroke_fill=(20, 14, 12, 235))
            for bx in (x + bb[0] - 0.030 * H, x + bb[0] + wln + 0.022 * H):
                d.rounded_rectangle([bx, yy + bb[1], bx + 0.009 * H, yy + bb[3]],
                                    radius=0.004 * H, fill=col + (255,))
        else:  # serif
            d.text((x, yy), ln, font=f, fill=col + (255,), stroke_width=astroke,
                   stroke_fill=(20, 14, 12, 235))
        if alpha < 1.0:
            lay.putalpha(lay.getchannel("A").point(lambda v: int(v * max(0.0, alpha))))
        img.alpha_composite(lay)
        return

    shadow = float(TPL.get("shadow", 0.006)) if TPL else 0.006
    for ln in lines:
        bb = d.textbbox((0, 0), ln, font=f)
        wln = bb[2] - bb[0]
        x = _x(bb, wln)
        yy = y - (bb[3] + bb[1]) / 2
        if shadow > 0:
            d.text((x, yy + shadow * H), ln, font=f, fill=(18, 12, 10, 150))
        d.text((x, yy), ln, font=f, fill=fill + (255,),
               stroke_width=stroke, stroke_fill=(20, 14, 12, 220))
        y += lh
    if alpha < 1.0:
        a = lay.getchannel("A").point(lambda v: int(v * max(0.0, alpha)))
        lay.putalpha(a)
    img.alpha_composite(lay)


# ---------------------------------------------------------------- scenes
SCENES = [
    # 2026-12-24 13:00 IST — pillar: hard-fact — scene terrace, cast woman_teal, style sketch
    dict(kind="terrace", dur=4.0, cast="woman_teal", hook=True,
         main=["ஒரு பழக்கம்", "66 நாள்ல", "உருவாகும்."],
         accent="சராசரி எண் — உன்னோட நாள் வேற.",
         voice="ஒரு பழக்கம் உருவாக சராசரியா அறுபத்தாறு நாள் ஆகும். அது சராசரி எண் தான்."),
    dict(kind="terrace", dur=4.0, cast="woman_teal",
         main=["பத்தாம் நாள்", "விடலாம் போல", "இருக்கும்."],
         accent="அங்க தான் பெரும்பாலோர் நிற்கிறாங்க.",
         voice="பத்தாம் நாள் விடலாம் போல இருக்கும். அங்க தான் பெரும்பாலோர் நிற்கிறாங்க."),
    dict(kind="terrace", dur=4.0, cast="woman_teal", tilt=4.0, look=(0, -1), hip_hand=False,
         main=["66 நாள் ஒரே", "நாளா இல்ல.", "ஒவ்வொரு நாளும் ஒண்ணு."],
         accent="வேகம் இல்ல — ஒழுங்கு.",
         voice="அறுபத்தாறு நாள் ஒரே நாளா இல்ல. ஒவ்வொரு நாளும் ஒண்ணு செய்ற ஒழுங்கு."),
    dict(kind="terrace", dur=4.0, cast="woman_teal", tilt=-3.0, look=(0, 0), hip_hand=False,
         main=["நாளைக்கு காலையில", "அதே நேரத்துல", "2 நிமிஷம்."],
         accent="நாள் எண்ணாத — அதே நேரத்துல இரு.",
         voice="நாளைக்கு காலையில, அதே நேரத்துல இரண்டு நிமிஷம் செய். நாள் எண்ணாத."),
    dict(kind="endcard", dur=3.8),
]

BG = {}


def build_bg(kind):
    if kind in BG:
        return BG[kind]
    if kind == "morning":
        b = bg_street_morning().convert("RGBA")
    elif kind == "evening":
        b = bg_street_evening().convert("RGBA")
    elif kind == "night":
        b = bg_rooftop_night().convert("RGBA")
    elif kind == "terrace":
        b = bg_terrace_dawn().convert("RGBA")
    elif kind == "room":
        b = bg_room_night().convert("RGBA")
    elif kind == "beach":
        b = bg_beach().convert("RGBA")
    elif kind == "village":
        b = bg_village().convert("RGBA")
    elif kind == "market":
        b = bg_market().convert("RGBA")
    else:
        b = bg_endcard().convert("RGBA")
    b = _tpl_bg(b).convert("RGBA")
    BG[kind] = b
    return b


def _ease_out_back(p):
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (p - 1.0) ** 3 + c1 * (p - 1.0) ** 2


ACCENT_WARM = (255, 214, 120)


def text_block_words(img, lines, cy, fpath, size, t, start=0.20, stagger=0.11,
                     alpha=1.0, spacing=1.14, maxw=0.86 * W):
    """Word-by-word reveal: every word pops in on an ease-out-back rise, flashes a
    warm accent colour and cools to white.  Technique: 'highlight-settle' word reveal
    (github.com/mohdarhamasif/kinetic-text) + ease-out-back pop (kinetic typography
    rules, github.com/rohitg00/manim-video-generator)."""
    size = float(size)
    if TPL:
        fpath = TPL.get("font") or fpath
        size *= float(TPL.get("size_scale", 1.0))
        spacing = float(TPL.get("spacing", spacing))
        cy += float(TPL.get("y_shift", 0.0)) * H
    f = font(fpath, size)
    d = ImageDraw.Draw(img)
    widest = max(d.textbbox((0, 0), ln, font=f)[2] for ln in lines)
    if widest > maxw:
        size *= maxw / widest
        f = font(fpath, size)
    lh = size * spacing
    y0 = cy - lh * (len(lines) - 1) / 2
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lay)
    space = dl.textbbox((0, 0), " ", font=f)[2]
    idx = 0
    for li, ln in enumerate(lines):
        words = ln.split(" ")
        widths = []
        for wd in words:
            bb = dl.textbbox((0, 0), wd, font=f)
            widths.append(bb[2] - bb[0])
        total = sum(widths) + space * (len(words) - 1)
        if LOOK.get("align") == "left":
            x = 0.075 * W
        elif LOOK.get("align") == "right":
            x = 0.925 * W - total
        else:
            x = (W - total) / 2
        for wd, wln in zip(words, widths):
            t0 = t - (start + idx * stagger)
            idx += 1
            if t0 > 0:
                p = min(1.0, t0 / 0.34)
                e = _ease_out_back(p)
                a = min(1.0, t0 / 0.12)
                dy = (1.0 - e) * 0.045 * H
                cool = min(1.0, max(0.0, (t0 - 0.35) / 0.7))
                col = tuple(int(ACCENT_WARM[k] + (WHITE[k] - ACCENT_WARM[k]) * cool)
                            for k in range(3))
                bb = dl.textbbox((0, 0), wd, font=f)
                yy = y0 + li * lh - (bb[3] + bb[1]) / 2 + dy
                dl.text((x - bb[0], yy + 0.006 * H), wd, font=f,
                        fill=(18, 12, 10, int(150 * a)))
                dl.text((x - bb[0], yy), wd, font=f, fill=col + (int(255 * a),))
            x += wln + space
    if alpha < 1.0:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * max(0.0, alpha))))
    img.alpha_composite(lay)


def render_frame(sc, t):
    kind = sc["kind"]
    if TPL.get("scene") and kind != "endcard":
        kind = TPL["scene"]          # the daily template owns the scene choice
    dur = sc["dur"]
    bg = build_bg(kind)
    img = bg.copy()
    use_cast(sc.get("cast", "man_yellow"))
    if TPL.get("cast"):
        use_cast_dict(TPL["cast"])
    hook = bool(sc.get("hook"))

    if kind == "terrace":
        blink = 1.0 if (t % 3.0) > 2.85 else 0.0
        draw_man(img, 0.62 * W, 0.94 * H, 0.56 * H, walk=0.0, blink=blink,
                 tilt=sc.get("tilt", -5.0), look=sc.get("look", (1, -1)),
                 arms=sc.get("arms", "down"), hip_hand=sc.get("hip_hand", True))
        if hook:
            text_block(img, sc["main"], 0.175 * H, F_BOLD, 0.060 * H, alpha=1.0)
            text_block(img, [sc["accent"]], 0.305 * H, F_SLANT, 0.032 * H,
                       fill=(250, 238, 220), alpha=1.0, stroke=int(0.0035 * H))
        else:
            text_block_words(img, sc["main"], 0.175 * H, F_BOLD, 0.060 * H, t)
            a2 = min(1.0, max(0.0, (t - 1.0) / 0.5))
            text_block(img, [sc["accent"]], 0.305 * H, F_SLANT, 0.032 * H,
                       fill=(250, 238, 220), alpha=a2,
                       slide=(1 - a2) * 0.012 * H, stroke=int(0.0035 * H))

    elif kind == "morning":
        draw_auto(img, 0.76 * W, 0.865 * H, 0.29 * W)
        blink = 1.0 if (t % 3.1) > 2.95 else 0.0
        draw_man(img, 0.30 * W, 0.935 * H, 0.50 * H, walk=0.0, blink=blink,
                 tilt=7.0, look=(0, 1), arms="phone", phone=True)
        # text block sits between the top safe line (10% H at the far end of the
        # pan_down camera) and the top of the head (~0.35 H with body_scale 1.08)
        text_block(img, sc["main"], 0.216 * H, F_BOLD, 0.044 * H, alpha=1.0)
        text_block(img, [sc["accent"]], 0.303 * H, F_SLANT, 0.023 * H,
                   fill=(250, 238, 220), alpha=1.0 if hook else
                   min(1.0, max(0.0, (t - 0.9) / 0.5)))

    elif kind == "evening":
        walk = t * 7.0
        blink = 1.0 if (t % 2.7) > 2.55 else 0.0
        draw_man(img, 0.52 * W, 0.96 * H, 0.62 * H, walk=walk, blink=blink,
                 tilt=-4.0, look=(1, 0), arms="walk")
        d = ImageDraw.Draw(img)
        for i in range(3):
            y = 0.58 * H + i * 0.055 * H
            d.line([0.12 * W - (t * 40) % 60, y, 0.22 * W - (t * 40) % 60, y],
                   fill=(250, 236, 214), width=int(4 * SS))
        a1 = 1.0 if hook else min(1.0, t / 0.45)
        text_block(img, sc["main"], 0.195 * H, F_BOLD, 0.060 * H, alpha=a1,
                   slide=(1 - a1) * 0.02 * H)
        a2 = min(1.0, max(0.0, (t - 0.45) / 0.5))
        text_block(img, [sc["accent"]], 0.325 * H, F_SLANT, 0.030 * H,
                   fill=(250, 238, 220), alpha=a2, slide=(1 - a2) * 0.012 * H)

    elif kind == "night":
        blink = 1.0 if (t % 3.4) > 3.2 else 0.0
        draw_man(img, 0.56 * W, 0.965 * H, 0.58 * H, walk=0.0, blink=blink,
                 tilt=0.0, look=(0, -1), arms="down", hip_hand=True)
        a1 = 1.0 if hook else min(1.0, t / 0.45)
        text_block(img, sc["main"], 0.195 * H, F_BOLD, 0.060 * H, alpha=a1,
                   slide=(1 - a1) * 0.02 * H)
        a2 = min(1.0, max(0.0, (t - 0.45) / 0.5))
        text_block(img, [sc["accent"]], 0.325 * H, F_SLANT, 0.029 * H,
                   fill=(250, 238, 220), alpha=a2, slide=(1 - a2) * 0.012 * H)

    elif kind == "room":
        blink = 1.0 if (t % 3.6) > 3.42 else 0.0
        draw_man(img, 0.72 * W, 0.96 * H, 0.54 * H, walk=0.0, blink=blink,
                 tilt=3.0, look=(0, -1), arms="down")
        a1 = 1.0 if hook else min(1.0, t / 0.4)
        text_block(img, sc["main"], 0.60 * H, F_BOLD, 0.058 * H, alpha=a1,
                   slide=(1 - a1) * 0.02 * H)
        a2 = min(1.0, max(0.0, (t - 0.45) / 0.5))
        text_block(img, [sc["accent"]], 0.735 * H, F_SLANT, 0.029 * H,
                   fill=(250, 238, 220), alpha=a2, slide=(1 - a2) * 0.012 * H)

    elif kind == "beach":
        d = ImageDraw.Draw(img)
        for k in range(4):
            base = 0.50 * H + k * 0.065 * H
            pts = []
            for i in range(0, 41):
                x = W * i / 40
                y = base + 0.012 * H * math.sin(i * 0.55 + t * (1.6 + 0.3 * k) + k)
                pts.append((x, y))
            d.line(pts, fill=(210, 236, 240), width=int((5 - k) * SS), joint="curve")
        blink = 1.0 if (t % 3.3) > 3.15 else 0.0
        draw_man(img, 0.50 * W, 0.93 * H, 0.56 * H, walk=0.0, blink=blink,
                 tilt=0.0, look=(1, -1), arms="down")
        a1 = 1.0 if hook else min(1.0, t / 0.4)
        text_block(img, sc["main"], 0.17 * H, F_BOLD, 0.060 * H, alpha=a1,
                   slide=(1 - a1) * 0.02 * H)
        a2 = min(1.0, max(0.0, (t - 0.45) / 0.5))
        text_block(img, [sc["accent"]], 0.30 * H, F_SLANT, 0.030 * H,
                   fill=(250, 238, 220), alpha=a2, slide=(1 - a2) * 0.012 * H)

    elif kind == "village":
        blink = 1.0 if (t % 3.1) > 2.95 else 0.0
        draw_man(img, 0.62 * W, 0.95 * H, 0.56 * H, walk=0.0, blink=blink,
                 tilt=3.0, look=(-1, 0), arms="down")
        a1 = 1.0 if hook else min(1.0, t / 0.4)
        text_block(img, sc["main"], 0.175 * H, F_BOLD, 0.060 * H, alpha=a1,
                   slide=(1 - a1) * 0.02 * H)
        a2 = min(1.0, max(0.0, (t - 0.45) / 0.5))
        text_block(img, [sc["accent"]], 0.305 * H, F_SLANT, 0.030 * H,
                   fill=(250, 238, 220), alpha=a2, slide=(1 - a2) * 0.012 * H)

    elif kind == "market":
        blink = 1.0 if (t % 2.9) > 2.75 else 0.0
        draw_man(img, 0.30 * W, 0.95 * H, 0.56 * H, walk=0.0, blink=blink,
                 tilt=-3.0, look=(1, 0), arms="down", hip_hand=True)
        a1 = 1.0 if hook else min(1.0, t / 0.4)
        text_block(img, sc["main"], 0.165 * H, F_BOLD, 0.060 * H, alpha=a1,
                   slide=(1 - a1) * 0.02 * H)
        a2 = min(1.0, max(0.0, (t - 0.45) / 0.5))
        text_block(img, [sc["accent"]], 0.295 * H, F_SLANT, 0.030 * H,
                   fill=(250, 238, 220), alpha=a2, slide=(1 - a2) * 0.012 * H)

    else:  # end card
        d = ImageDraw.Draw(img)
        a = min(1.0, t / 0.4)
        text_block(img, ["New Shorts daily", "on YouTube"], 0.30 * H, F_LAT, 0.062 * H,
                   alpha=a, slide=(1 - a) * 0.02 * H, spacing=1.05)
        pulse = 1.0 + 0.045 * math.sin(t * 5.0)
        pw, ph = 0.46 * W * pulse, 0.075 * H * pulse
        px, py = (W - pw) / 2, 0.415 * H
        d.rounded_rectangle([px, py, px + pw, py + ph], radius=ph / 2,
                            fill=(226, 42, 42), outline=(250, 246, 236), width=int(4 * SS))
        f = font(F_LAT, 0.040 * H)
        bb = d.textbbox((0, 0), "SUBSCRIBE", font=f)
        d.text((px + (pw - (bb[2] - bb[0])) / 2 - bb[0], py + (ph - (bb[3] - bb[1])) / 2 - bb[1]),
               "SUBSCRIBE", font=f, fill=WHITE)
        text_block(img, ["@bossbaby449"], 0.535 * H, F_LAT2, 0.040 * H, alpha=a,
                   fill=(250, 232, 176))
        text_block(img, ["Follow on Instagram"], 0.635 * H, F_LAT, 0.030 * H, alpha=a,
                   fill=(206, 214, 230))
        text_block(img, ["@bossbaby25567"], 0.685 * H, F_LAT2, 0.036 * H, alpha=a)

    return img


GRAIN = (np.random.default_rng(5).normal(0, 1, (1920, 1080, 1)) * 5.0).astype(np.float32)

# ---------------------------------------------------------------- style: sketch (line boil)
# Hand-drawn "boiling line" look: the whole frame is nudged by a small smooth random
# displacement, re-seeded every 3rd frame (10 boils a second at 30 fps), with a cream
# paper grain multiplied over it. Technique: hand-drawn animation line boil (as in
# wigglypaint-studio / rough.js-style sketchy rendering). --style sketch turns it on;
# --style flat (default) is the clean look.
BOIL = {"on": False}
_FRAME = 0
_BOIL_MAPS = None
_PAPER = None


def _boil_maps(n=8, amp=2.3):
    global _BOIL_MAPS
    if _BOIL_MAPS is None:
        rng = np.random.default_rng(11)
        yy, xx = np.mgrid[0:1920, 0:1080]
        maps = []
        for _ in range(n):
            a = rng.normal(0, 1, (48, 27)).astype(np.float32)
            b = rng.normal(0, 1, (48, 27)).astype(np.float32)
            dx = np.asarray(Image.fromarray(a).resize((1080, 1920), Image.BICUBIC)) * amp
            dy = np.asarray(Image.fromarray(b).resize((1080, 1920), Image.BICUBIC)) * amp
            xs = np.clip(xx + dx.astype(np.int32), 0, 1079)
            ys = np.clip(yy + dy.astype(np.int32), 0, 1919)
            maps.append((ys * 1080 + xs).astype(np.int32))
        _BOIL_MAPS = maps
    return _BOIL_MAPS


def _paper():
    global _PAPER
    if _PAPER is None:
        rng = np.random.default_rng(7)
        n = rng.normal(0, 1, (480, 270)).astype(np.float32)
        up = np.asarray(Image.fromarray(n).resize((1080, 1920), Image.BILINEAR))
        _PAPER = (1.0 + 0.030 * up)[:, :, None].astype(np.float32)
    return _PAPER


def finish(img, zoom=1.0, dy=0.0):
    global _FRAME
    small = img.convert("RGB")
    if zoom > 1.001:  # camera move: crop before the resize, no extra cost
        w, h = small.size
        cw, ch = int(w / zoom), int(h / zoom)
        y0 = (h - ch) // 2 + int(dy * (h - ch) / 2)
        y0 = max(0, min(h - ch, y0))
        small = small.crop(((w - cw) // 2, y0, (w + cw) // 2, y0 + ch))
    small = small.resize((1080, 1920), Image.LANCZOS)
    arr = np.asarray(small).astype(np.float32)
    L = LOOK
    if L.get("contrast", 1.0) != 1.0 or L.get("lift", 0.0):
        arr = (arr - 128.0) * L["contrast"] + 128.0 + L["lift"]
    if L.get("sat", 1.0) != 1.0:
        lum = arr.mean(axis=2, keepdims=True)
        arr = lum + (arr - lum) * L["sat"]
    g = np.array(L.get("gain", (1.0, 1.0, 1.0)), np.float32)
    arr = arr * g + GRAIN * L.get("grain", 1.0)
    if L.get("vignette", 0.0) > 0:
        arr = arr * (1.0 - L["vignette"] * _vignette_mask())
    if BOIL["on"]:
        _FRAME += 1
        m = _boil_maps()[(_FRAME // 3) % 8]
        arr = arr.reshape(-1, 3)[m].reshape(1920, 1080, 3) * _paper()
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    if L.get("frame") == "border":
        im = Image.fromarray(arr)
        d = ImageDraw.Draw(im)
        bw = int(0.022 * 1080)
        d.rectangle([0, 0, 1079, 1919], outline=FRAME_COL, width=bw)
        arr = np.asarray(im)
    return arr


HF_TTS_DIR = os.environ.get("HF_TTS_DIR", "hf-tts")
VOICE = {"engine": "local", "voice": "male"}
_TTS = None


def _tts():
    """Local indic-tiny-tts ONNX model (CC-BY 4.0), loaded from HF_TTS_DIR (./hf-tts)."""
    global _TTS
    if _TTS is None:
        d = os.path.abspath(HF_TTS_DIR)
        if d not in sys.path:
            sys.path.insert(0, d)
        from indic_tiny_tts import TinyTTSOnnx
        _TTS = TinyTTSOnnx.from_pretrained(d, threads=4)
    return _TTS


def tts_wav(text, out_wav):
    """Synthesise one Tamil clip (24 kHz mono wav) with the local model."""
    t = _tts()
    wav = t.synthesize(text, voice=VOICE["voice"], speed=1.0)
    t.save_wav(wav, out_wav)
    return out_wav
ENDCARD_VOICE = "யூடியூப்-ல தினமும் புது ஷார்ட்ஸ். சப்ஸ்கிரைப் பண்ணுங்க."


def voice_text(sc):
    """What the voice-over says for this scene."""
    if sc.get("kind") == "endcard":
        return sc.get("voice") or ENDCARD_VOICE
    if sc.get("voice"):
        return sc["voice"]
    return (" ".join(sc.get("main", [])) + " " + sc.get("accent", "")).strip()


def build_voice_track(workdir, ff):
    """One Tamil TTS clip per scene (free local indic-tiny-tts, CC-BY 4.0) laid on a
    44.1 kHz stereo timeline that matches the scene durations."""
    import wave
    sr = 44100
    total = int(sum(sc["dur"] for sc in SCENES) * sr)
    buf = np.zeros(total * 2, dtype=np.int16)
    for i, sc in enumerate(SCENES):
        start = int(sum(x["dur"] for x in SCENES[:i]) * sr) * 2
        wav_path = os.path.join(workdir, "vo_%02d.wav" % i)
        tts_wav(voice_text(sc), wav_path)
        conv = os.path.join(workdir, "vo_%02d_44.wav" % i)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", wav_path,
                        "-ar", str(sr), "-ac", "2", conv], check=True)
        with wave.open(conv) as w:
            data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        n = min(len(data), total * 2 - start)
        buf[start:start + n] = data[:n]
    out_wav = os.path.join(workdir, "voice_track.wav")
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(buf.tobytes())
    return out_wav


def _camera(cam, prog):
    if cam == "pull_out":
        return 1.05 - 0.05 * prog, 0.0
    if cam == "pan_up":
        return 1.08, 0.5 - prog
    if cam == "pan_down":
        return 1.08, prog - 0.5
    if cam == "static":
        return 1.0, 0.0
    return 1.0 + 0.05 * prog, 0.0          # push_in


def _ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _render_chunk(task):
    """Render a run of scenes to one silent H.264 chunk (worker process)."""
    idx, scenes, out_path, tpl, frame0, ff = task
    global _FRAME
    _FRAME = frame0
    set_template(tpl)
    cam = LOOK.get("camera", "push_in")
    cmd = [ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", "1080x1920", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-crf", "20", "-preset", "veryfast", "-movflags", "+faststart", out_path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = 0
    for sc in scenes:
        frames = int(round(sc["dur"] * FPS))
        for i in range(frames):
            t = i / FPS
            prog = i / max(1, frames - 1)
            zoom, dy = _camera(cam, prog)
            p.stdin.write(finish(render_frame(sc, t), zoom, dy).tobytes())
            n += 1
    p.stdin.close()
    p.wait()
    return idx, out_path, n, p.returncode


def main():
    args = sys.argv[1:]

    def opt(name, default=None):
        if name in args:
            return args[args.index(name) + 1]
        for a in args:
            if a.startswith(name + "="):
                return a.split("=", 1)[1]
        return default

    out = opt("--out", "out/reel.mp4")
    script_path = opt("--script", "reel_script.json")
    tpl_path = opt("--template", "reel_template.json")
    stills = opt("--stills")
    workers = int(opt("--workers", "4"))
    opt("--seed")            # accepted for the workflow inputs; the render is deterministic

    with open(script_path, encoding="utf-8") as f:
        script = json.load(f)
    scenes = script["scenes"] if isinstance(script, dict) else script
    SCENES[:] = scenes
    print("scenes:", len(SCENES), "dur %.2fs" % sum(s["dur"] for s in SCENES), flush=True)

    tpl = None
    if tpl_path and os.path.exists(tpl_path):
        with open(tpl_path, encoding="utf-8") as f:
            tpl = json.load(f)
    set_template(tpl)
    if tpl:
        print("template:", " ".join("%s=%s" % (k, tpl.get(k)) for k in
              ("scene", "style", "align", "camera", "grade", "pose", "body_scale")), flush=True)

    outdir = os.path.dirname(os.path.abspath(out))
    os.makedirs(outdir, exist_ok=True)

    if stills:
        want = [float(x) for x in stills.split(",")]
        acc = 0.0
        for i, sc in enumerate(SCENES):
            for ts in want:
                if acc <= ts < acc + sc["dur"]:
                    arr = finish(render_frame(sc, ts - acc))
                    p = os.path.join(outdir, "still_%d_%s.png" % (i, ts))
                    Image.fromarray(arr).save(p)
                    print("still", p, flush=True)
            acc += sc["dur"]
        return

    ff = _ffmpeg_exe()
    work = os.path.join(outdir, "chunks")
    os.makedirs(work, exist_ok=True)

    # split the scenes into contiguous chunks, one worker process per chunk
    nch = max(1, min(workers, len(SCENES)))
    buckets = [[] for _ in range(nch)]
    for i, sc in enumerate(SCENES):
        buckets[i * nch // len(SCENES)].append(sc)
    tasks, frame0, k = [], 0, 0
    for bucket in buckets:
        if not bucket:
            continue
        tasks.append((k, bucket, os.path.join(work, "chunk_%02d.mp4" % k), tpl, frame0, ff))
        frame0 += sum(int(round(s["dur"] * FPS)) for s in bucket)
        k += 1

    import multiprocessing as mp
    if len(tasks) > 1:
        with mp.get_context("fork").Pool(len(tasks)) as pool:
            res = pool.map(_render_chunk, tasks)
    else:
        res = [_render_chunk(tasks[0])]
    res.sort()
    total = sum(r[2] for r in res)
    print("chunks:", [(r[0], r[2], r[3]) for r in res], flush=True)
    for r in res:
        if r[3] != 0:
            raise SystemExit("chunk %d ffmpeg exited %d" % (r[0], r[3]))

    lst = os.path.join(work, "list.txt")
    with open(lst, "w") as f:
        for _, path, _, _ in res:
            f.write("file '%s'\n" % os.path.abspath(path))
    silent = os.path.join(work, "silent.mp4")
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", lst, "-c", "copy", silent], check=True)

    # voice-over: one local TTS clip per scene, muxed over the silent track
    vdir = os.path.join(work, "voice")
    os.makedirs(vdir, exist_ok=True)
    try:
        voice_wav = build_voice_track(vdir, ff)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", silent, "-i", voice_wav,
                        "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest",
                        "-movflags", "+faststart", out], check=True)
        print("voice-over muxed (local indic-tiny-tts, CC-BY 4.0)", flush=True)
    except Exception as exc:      # never lose the video; the QA gate checks the audio
        print("VOICE FAILED, silent track kept:", exc, flush=True)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", silent,
                        "-c", "copy", "-movflags", "+faststart", out], check=True)
    print("wrote %s frames=%d dur=%.2fs" % (out, total, total / FPS), flush=True)


if __name__ == "__main__":
    main()

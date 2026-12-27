#!/usr/bin/env python3
"""
friend_scene.py — the daily 20-second Tamil story Short made FOR A FRIEND.

Same code-drawn flat-vector look as the channel's story_scene.py (PIL shapes
only, Tamil type over the picture, one local indic-tiny-tts clip per beat),
but this one is never published on @bossbaby449 — it is mailed to the friend.

Story today: the thirsty crow and the water pot (காக்கையும் தண்ணீரும்).

    python3 friend_scene.py still 0.0 4.5 10.0 14.5
    python3 friend_scene.py frames
    python3 friend_scene.py audio
    python3 friend_scene.py encode
"""
import json, math, subprocess, sys, wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_story as base

W, H, FPS, DUR = base.W, base.H, base.FPS, base.DUR
NF = base.NF
SS = base.SS
S = base.S
OUT = Path("out")

BEAT_T = [(0.0, 3.30), (3.30, 8.10), (8.10, 12.90), (12.90, 16.70), (16.70, 20.00)]
VO_AT = [0.00, 3.30, 8.10, 12.90, 16.70]

# ----------------------------------------------------------------- palette
SKY = (250, 226, 178)
SUN = (255, 184, 58)
EARTH = (188, 138, 86)
EARTH_D = (150, 104, 62)
WALL = (216, 172, 120)
POT = (178, 92, 58)
POT_D = (128, 62, 40)
POT_L = (206, 122, 78)
WATER = (72, 162, 216)
WATER_D = (44, 126, 178)
CROW = (32, 34, 46)
CROW_L = (54, 58, 76)
BEAK = (236, 180, 64)
PEB = (150, 148, 160)
PEB_D = (108, 106, 120)
INK = (34, 24, 30)
CREAM = (255, 246, 222)

POT_CX, POT_BASE, POT_W, POT_H = 540, 1300, 420, 440


# -------------------------------------------------------------- the pot mask
def build_pot_mask():
    """1x L mask of the pot body (water is pasted through this)."""
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    x0, x1 = POT_CX - POT_W / 2, POT_CX + POT_W / 2
    top = POT_BASE - POT_H
    d.ellipse((x0 + 18, top + POT_H * 0.26 + 18, x1 - 18, POT_BASE - 18), fill=255)   # belly, inset
    d.rectangle((POT_CX - POT_W * 0.30 + 18, top + 104, POT_CX + POT_W * 0.30 - 18, top + POT_H * 0.45), fill=255)
    return m


POT_MASK = build_pot_mask()


def garden_bg():
    im = Image.new("RGB", (W * SS, H * SS), SKY)
    d = ImageDraw.Draw(im)
    # sun
    sx, sy, sr = 880, 250, 86
    d.ellipse(S(sx - sr, sy - sr, sx + sr, sy + sr), fill=SUN)
    for k in range(12):
        a = k * math.pi / 6
        d.line(S(sx + math.cos(a) * (sr + 22), sy + math.sin(a) * (sr + 22),
                 sx + math.cos(a) * (sr + 58), sy + math.sin(a) * (sr + 58)),
               fill=SUN, width=14)
    # a far field band + a garden wall
    d.rectangle(S(0, 1150, W, 1260), fill=EARTH_D)
    d.rectangle(S(0, 1080, W, 1150), fill=WALL)
    d.rectangle(S(0, 1080, W, 1094), fill=(236, 196, 142))
    # ground
    d.rectangle(S(0, 1260, W, H), fill=EARTH)
    # pot
    x0, x1 = POT_CX - POT_W / 2, POT_CX + POT_W / 2
    top = POT_BASE - POT_H
    d.rectangle(S(POT_CX - POT_W * 0.34, top, POT_CX + POT_W * 0.34, top + 46), fill=POT_D)   # rim
    d.rectangle(S(POT_CX - POT_W * 0.30, top + 40, POT_CX + POT_W * 0.30, top + 120), fill=POT)  # neck
    d.ellipse(S(x0, top + POT_H * 0.26, x1, POT_BASE), fill=POT)                               # belly
    d.ellipse(S(x0 + 24, top + POT_H * 0.30, x1 - 24, POT_BASE - 26), fill=POT_L)              # sheen
    d.ellipse(S(POT_CX - POT_W * 0.30, top - 6, POT_CX + POT_W * 0.30, top + 40), fill=(60, 34, 24))  # mouth
    d.rectangle(S(POT_CX - POT_W * 0.34, top, POT_CX - POT_W * 0.34 + 16, top + 46), fill=POT_D)
    d.rectangle(S(POT_CX + POT_W * 0.34 - 16, top, POT_CX + POT_W * 0.34, top + 46), fill=POT_D)
    return im.resize((W, H), Image.LANCZOS).convert("RGBA")


BG = garden_bg()

# ------------------------------------------------------------------ crow
def crow_sprite(scale=1.0, wings=0):
    s = 3
    cw, ch = int(300 * scale * s), int(240 * scale * s)
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((cw * 0.28, ch * 0.38, cw * 0.80, ch * 0.80), fill=CROW + (255,))       # body
    d.ellipse((cw * 0.12, ch * 0.20, cw * 0.44, ch * 0.52), fill=CROW + (255,))       # head
    d.polygon([(cw * 0.14, ch * 0.32), (cw * 0.01, ch * 0.38), (cw * 0.14, ch * 0.44)], fill=BEAK + (255,))
    d.ellipse((cw * 0.21, ch * 0.29, cw * 0.28, ch * 0.36), fill=(255, 255, 255, 255))
    d.ellipse((cw * 0.232, ch * 0.312, cw * 0.266, ch * 0.346), fill=(12, 12, 16, 255))
    d.polygon([(cw * 0.74, ch * 0.50), (cw * 0.99, ch * 0.58), (cw * 0.78, ch * 0.70)], fill=CROW + (255,))
    if wings == 0:
        d.ellipse((cw * 0.38, ch * 0.44, cw * 0.72, ch * 0.72), fill=CROW_L + (255,))
    else:
        d.polygon([(cw * 0.44, ch * 0.52), (cw * 0.62, ch * 0.04), (cw * 0.78, ch * 0.54)], fill=CROW_L + (255,))
    d.line((cw * 0.44, ch * 0.78, cw * 0.44, ch * 0.93), fill=BEAK + (255,), width=int(6 * scale * s / 3))
    d.line((cw * 0.56, ch * 0.78, cw * 0.56, ch * 0.93), fill=BEAK + (255,), width=int(6 * scale * s / 3))
    return im.resize((cw // s, ch // s), Image.LANCZOS)


CROW_PERCH = crow_sprite(1.0, 0)
CROW_FLY0 = crow_sprite(0.95, 0)
CROW_FLY1 = crow_sprite(0.95, 1)


def paste_center(img, spr, cx, cy):
    img.alpha_composite(spr, (int(cx - spr.width / 2), int(cy - spr.height / 2)))


# ------------------------------------------------------------------ water
def draw_water(img, level, t):
    """water fills the pot belly up to `level` (0..1)"""
    top_y = POT_BASE - 20 - (POT_H * 0.62) * level
    mask = POT_MASK.crop((0, int(top_y), W, H))
    img.paste(Image.new("RGB", mask.size, WATER), (0, int(top_y)), mask)
    # wavy surface
    d = ImageDraw.Draw(img, "RGBA")
    x0 = POT_CX - POT_W * 0.26
    x1 = POT_CX + POT_W * 0.26
    d.ellipse((x0, top_y - 16, x1, top_y + 16), fill=WATER_D + (255,))
    d.ellipse((x0 + 10, top_y - 11, x1 - 10, top_y + 9), fill=(126, 196, 236, 255))


def pebbles(img, tl, n=6):
    """pebbles dropping from the crow's beak into the pot mouth"""
    d = ImageDraw.Draw(img, "RGBA")
    top = POT_BASE - POT_H
    for k in range(n):
        p = ((tl * 0.9) + k / n) % 1.0
        x = POT_CX - 40 + math.sin(k * 2.3) * 26
        y = top - 40 + p * 120
        r = 13 + (k % 3) * 3
        if p < 0.92:
            d.ellipse((x - r, y - r, x + r, y + r), fill=PEB + (255,))
            d.ellipse((x - r * 0.5, y - r * 0.5, x + r * 0.1, y + r * 0.1), fill=(196, 194, 204, 255))
    # ripples where they land
    pr = (tl * 0.9) % 1.0
    rr = 16 + pr * 46
    d.ellipse((POT_CX - rr, top - rr * 0.32, POT_CX + rr, top + rr * 0.32),
              outline=(220, 240, 250, int(150 * (1 - pr))), width=4)


# ------------------------------------------------------------------- text
def ink_layer(lines, size=72):
    s = base.fit_size(lines, base.TAM_B, size, 780)
    return base.layer_from_lines(lines, base.TAM_B, s, INK, stroke=9, stroke_fill=CREAM)


def hook_layer(lines, size=94):
    s = base.fit_size(lines, base.DISP, size, 800)
    return base.layer_from_lines(lines, base.DISP, s, INK, stroke=10, stroke_fill=CREAM)


TEXT = {
    "b1": ["தண்ணீர் குடத்துக்கு கீழே", "காக்கைக்கு எட்டவே இல்லை!"],
    "b2": ["வெயில் நாள்", "தாகத்தோட வந்தது காக்கை", "தோட்டத்தில் ஒரு குடம்"],
    "b3": ["கூழாங்கல் ஒவ்வொன்றாய்", "தண்ணீர் மேலே வந்தது!"],
    "b4": ["சின்ன முயற்சி சேர்ந்தால்", "வழி பிறக்கும்."],
}
L1 = hook_layer(TEXT["b1"], 94)
L2 = ink_layer(TEXT["b2"], 70)
L3 = ink_layer(TEXT["b3"], 72)
L4 = ink_layer(TEXT["b4"], 92)


def frame(i):
    t = i / FPS
    if t >= BEAT_T[4][0]:                      # ---- end card: the channel's own
        return base.frame(i)
    img = BG.copy()
    d = ImageDraw.Draw(img, "RGBA")
    top = POT_BASE - POT_H
    rim_y = top - 8

    if t < BEAT_T[1][0]:                       # ---------- 1 hook
        draw_water(img, 0.10, t)
        bob = 3 * math.sin(t * 3.2)
        paste_center(img, CROW_PERCH, POT_CX + 40, rim_y - 70 + bob)
        base.centered(img, L1, 330)
    elif t < BEAT_T[2][0]:                     # ---------- 2 setup
        tl = t - BEAT_T[1][0]
        draw_water(img, 0.10, t)
        cx = 100 + tl * 160
        cy = 770 + 26 * math.sin(tl * 3.0)
        paste_center(img, CROW_FLY0 if int(tl * 7) % 2 == 0 else CROW_FLY1, cx, cy)
        base.centered(img, L2, 320)
    elif t < BEAT_T[3][0]:                     # ---------- 3 turn
        tl = t - BEAT_T[2][0]
        level = 0.10 + 0.76 * min(1.0, tl / 4.2)
        draw_water(img, level, t)
        pebbles(img, tl)
        bob = 3 * math.sin(t * 3.2)
        paste_center(img, CROW_PERCH, POT_CX + 40, rim_y - 70 + bob)
        base.centered(img, L3, 330)
    else:                                      # ---------- 4 moral
        tl = t - BEAT_T[3][0]
        draw_water(img, 0.86, t)
        dip = 26 * max(0.0, math.sin(min(tl, 1.6) * 2.4))
        paste_center(img, CROW_PERCH, POT_CX + 40, rim_y - 70 + dip)
        base.centered(img, L4, 340)

    return img.convert("RGB")


def render_frames(a=0, b=NF):
    if 5 not in base.BG:
        base.build_bgs()          # the end-card beat reuses the channel's end card
    OUT.joinpath("frames").mkdir(parents=True, exist_ok=True)
    for i in range(a, b):
        frame(i).save(OUT / "frames" / f"{i:04d}.png")
        if i % 60 == 0:
            print("frame", i, flush=True)


def build_audio():
    names = ["f1", "f2", "f3", "f4", "f5"]
    track = None
    sr = None
    for name, at in zip(names, VO_AT):
        w = wave.open(str(OUT / f"{name}.wav"))
        sr = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
        if track is None:
            track = np.zeros(int(sr * DUR), np.float32)
        st = int(at * sr)
        en = min(len(track), st + len(data))
        track[st:en] += data[: en - st]
        print(f"  voice {name}: {len(data)/sr:.2f}s at {at:.2f}s -> {at + len(data)/sr:.2f}s")
    fade = int(sr * 0.005)
    for at in VO_AT:
        st = int(at * sr)
        track[st:st + fade] *= np.linspace(0, 1, fade)
    peak = np.max(np.abs(track)) or 1.0
    track = track / peak * 0.89 * 32767.0
    w = wave.open(str(OUT / "vo.wav"), "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(track.astype(np.int16).tobytes()); w.close()
    print("vo.wav", len(track) / sr, "s")


def encode():
    vo, norm = OUT / "vo.wav", OUT / "vo_norm.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vo),
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", "-ac", "2", str(norm)], check=True)
    mp4 = OUT / "friend_short.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                    "-framerate", str(FPS), "-i", str(OUT / "frames" / "%04d.png"), "-i", str(norm),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-profile:v", "high",
                    "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "160k",
                    "-ar", "44100", "-t", str(DUR), "-movflags", "+faststart", str(mp4)], check=True)
    print("wrote", mp4)



# --------------------------------------------------------------- the voice
# The 5 spoken Tamil lines (one per beat). The daily run rewrites this list
# together with TEXT above. `python3 render_friend.py voice` synthesises
# out/f1..f5.wav with the local indic-tiny-tts model (CC-BY 4.0, CPU).
VO = [
    "வெயில் நாளில் ஒரு காக்கை. தாகம் தாங்கல!",
    "தண்ணீர் பாத்திரம் கிடைச்சது. ஆனா தண்ணீர் கீழே!",
    "கூழாங்கல் ஒவ்வொன்றாய் போட்டது. தண்ணீர் மேலே வந்தது!",
    "சின்ன முயற்சி சேர்ந்தால் வழி பிறக்கும்!",
    "தினமும் புதிய கதை. சப்ஸ்கிரைப் பண்ணுங்க!",
]


def voice():
    import os
    d = os.environ.get("HF_TTS_DIR", "hf-tts")
    if d not in sys.path:
        sys.path.insert(0, d)
    from indic_tiny_tts import TinyTTSOnnx
    tts = TinyTTSOnnx.from_pretrained(d, threads=4)
    OUT.mkdir(parents=True, exist_ok=True)
    for k, txt in enumerate(VO, 1):
        wav = tts.synthesize(txt, voice="male", speed=1.0)
        tts.save_wav(wav, str(OUT / f"f{k}.wav"))
        print("f%d %.2f s  %s" % (k, len(wav) / tts.sample_rate, txt[:40]), flush=True)
    print("voice done")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "frames"
    if cmd == "still":
        OUT.joinpath("still").mkdir(parents=True, exist_ok=True)
        base.build_bgs()
        for tt in [float(x) for x in sys.argv[2:]]:
            frame(int(round(tt * FPS))).save(OUT / "still" / f"t{tt:05.2f}.png")
            print("still", tt)
    elif cmd == "frames":
        render_frames()
    elif cmd == "voice":
        voice()
    elif cmd == "audio":
        build_audio()
    elif cmd == "encode":
        encode()

"""Dyes the fighters' outfits for players 2 to 4 -> godot/hula/art/fight/skins/WHO_KEY_SKIN.webp (skin 0 is the texture as it is).
Only the cloth changes: the gold, the skin and the boots of the hero's sheet are left alone. python3 tools/jake_fight/dye.py
A new fighter: add a line to JOBS with the hues of his cloth (degrees, from..to) and how colourful a pixel must be to count,
and list the materials that wear it in his rig's DYED."""
import os
import sys
import numpy as np
from PIL import Image
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../godot/hula")
OUT = os.path.join(R, "art/fight/skins"); SIZE = 1024
# player 2 blue, 3 green, 4 purple, 4 = the red team, 5 = gold, for a player 1 who is the same as the one they fight: hue in degrees, colourfulness x, brightness x
DYE = {1: (214, .95, 1.10), 2: (132, .85, .88), 3: (276, .80, 1.05), 4: (354, 1.0, .95), 5: (47, 1.0, 1.45)}
JOBS = [("hero", "suit", "art/hero_outfit_albedo.png", (342, 9), .50, 1.0),
        # Jake: jacket, shirt and jeans are one sheet; keep/jake_coat.png (from tools/jake_model/build.py) leaves only the jacket to dye
        ("jake", "coat", "art/jake_model_cloth_albedo.jpg", (12, 64), .04, 1.10),
        ("autori", "photo_skin", "art/autori_albedo.png", (350, 14), 0.5, 1.0),
        ("autori", "photo_skin_001", "art/autori_albedo_4.png", (350, 14), 0.5, 1.0),
        # Cam: shirt + jeans share one cloth sheet (art/cam_cloth_albedo.png, extracted from cam.glb); dye the whole cloth
        ("cam", "duo_cloth", "art/cam_cloth_albedo.png", (340, 45), .10, 1.0)]

def hsv(a):
    mx = a.max(-1); mn = a.min(-1); d = mx - mn; q = np.where(d > 0, d, 1); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, ((g - b) / q) % 6, np.where(mx == g, (b - r) / q + 2, (r - g) / q + 4)) * 60 * (d > 0)
    return h, d / np.where(mx > 0, mx, 1), mx
def rgb(h, s, v):
    k = lambda n: (n + h / 60) % 6
    f = lambda n: v - v * s * np.clip(np.minimum(k(n), 4 - k(n)), 0, 1)
    return np.stack([f(5), f(3), f(1)], -1)

os.makedirs(OUT, exist_ok=True)
ONLY = sys.argv[1:]      # fighters to redo; none = everyone
for who, key, src, (lo, hi), smin, light, *vband in JOBS:
    if ONLY and who not in ONLY: continue
    im = Image.open(os.path.join(R, src)); al = im.getchannel("A") if im.mode == "RGBA" else None
    a = np.asarray(im.convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)).astype(np.float32) / 255; h, s, v = hsv(a)
    c = ((h - lo) % 360) <= ((hi - lo) % 360); w = (c * np.clip((s - smin) / .12, 0, 1))[..., None]
    if vband: w = w * ((v >= vband[0]) & (v <= vband[1]))[..., None]
    keep = os.path.join(os.path.dirname(os.path.abspath(__file__)), "keep", f"{who}_{key}.png")      # white = face: never dyed
    if os.path.exists(keep): w = w * (1 - np.asarray(Image.open(keep).convert("L").resize((SIZE, SIZE))).astype(np.float32)[..., None] / 255)
    mid = (lo + ((hi - lo) % 360) / 2) % 360; off = ((h - mid + 180) % 360) - 180      # what variation of hue there was stays, softer
    for n, (hue, cs, cv) in DYE.items():
        if n >= 4 and who == "hero": continue      # he is red already, and nobody fights him as the boss
        o = a * (1 - w) + rgb((hue + off * .4) % 360, np.clip(s * cs, 0, 1), np.clip(v * cv * light, 0, 1)) * w
        q = Image.fromarray((o * 255 + .5).astype(np.uint8))
        if al is not None and np.asarray(al).min() < 255: q.putalpha(al.resize((SIZE, SIZE), Image.LANCZOS))
        p = os.path.join(OUT, f"{who}_{key}_{n}.webp"); q.save(p, quality=86, method=6); print(p[len(OUT) + 1:], os.path.getsize(p) // 1024, "kB", f"{w.mean():.2f} of it dyed")

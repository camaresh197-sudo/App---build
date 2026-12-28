"""Cannon Mama palette: recolours Trashy Mama's three albedo sheets into a violet / cyan alternate palette.

Run from anywhere:  python godot/hula/art/fight/palettes/make_cannon.py
Output:             godot/hula/art/fight/palettes/cannon_{body,head,acc}_albedo.png
Same character, same skin: tan skin, gold trim, white and the lash sheet stay as they are.
Pink -> violet, green -> cyan, brown hair -> midnight indigo, blue irises -> amber; the lips keep their pink.
"""
import os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = HERE


def hsv(a):
    mx = a.max(-1); mn = a.min(-1); d = mx - mn; q = np.where(d > 0, d, 1)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, ((g - b) / q) % 6, np.where(mx == g, (b - r) / q + 2, (r - g) / q + 4)) * 60 * (d > 0)
    return h, d / np.where(mx > 0, mx, 1), mx


def rgb(h, s, v):
    k = lambda n: (n + h / 60) % 6
    f = lambda n: v - v * s * np.clip(np.minimum(k(n), 4 - k(n)), 0, 1)
    return np.stack([f(5), f(3), f(1)], -1)


def band(x, lo, hi, soft):
    return np.clip((x - lo) / soft, 0, 1) * np.clip((hi - x) / soft, 0, 1)


def hue_shift(a, h, s, v, rng, target, spread, sm, vm):
    """Recolour pixels whose hue is in rng = (lo, hi, sat_min, value_max); returns (image, weight)."""
    lo, hi, smin, vmax = rng
    w = band(h, lo - 4, hi + 4, 4.0) * np.clip((s - smin) / .12, 0, 1)
    if vmax is not None:
        w = w * np.clip((vmax - v) / .06, 0, 1)
    return w


def apply(a, h, s, v, w, lo, hi, target, spread, sm, vm):
    mid = (lo + ((hi - lo) % 360) / 2) % 360
    diff = ((h - mid + 180) % 360) - 180
    col = rgb((target + diff * spread) % 360, np.clip(s * sm, 0, 1), np.clip(v * vm, 0, 1))
    ww = w[..., None]
    return a * (1 - ww) + col * ww


# key -> [(hue_lo, hue_hi, sat_min, value_max or None, target_hue, hue_spread, sat_mul, value_mul)]
JOBS = {
    "body": [
        (290, 360, .15, None, 274, .35, .88, 1.00),      # hot-pink top -> violet
        (78, 160, .15, None, 188, .35, .95, 1.03),       # neon-green skirt -> electric cyan
    ],
    "head": [
        (2, 48, .22, .60, 232, .50, .85, 1.35),          # dark brown hair + brows -> midnight indigo
        (290, 360, .20, None, 276, .35, .88, 1.04),      # pink streak -> violet
        (175, 275, .25, None, 38, .20, 1.00, 1.00),      # blue irises -> amber
    ],
    "acc": [
        (290, 360, .15, None, 274, .35, .85, 1.00),      # pink accessories -> violet
        (78, 160, .15, None, 188, .35, .95, 1.03),       # green accessories -> cyan
    ],
}

LIPS = (0.24, 0.45, 0.40, 0.60)      # x0 x1 y0 y1 (fraction of the head sheet): lips stay pink

for key, rules in JOBS.items():
    im = Image.open(os.path.join(ART, "pillar_mama_%s_albedo.png" % key)).convert("RGB")
    W, H = im.size
    a = np.asarray(im).astype(np.float32) / 255
    h, s, v = hsv(a)
    yy, xx = np.mgrid[0:H, 0:W]
    lips = (xx >= LIPS[0] * W) & (xx <= LIPS[1] * W) & (yy >= LIPS[2] * H) & (yy <= LIPS[3] * H)
    o = a.copy()
    covered = np.zeros((H, W), dtype=bool)
    for rng in rules:
        w = hue_shift(a, h, s, v, rng[:4], rng[4], rng[5], rng[6], rng[7])
        if key == "head" and rng[0] == 290:
            w = w * (~lips)
        covered |= w > 0.001
        o = apply(o, h, s, v, w, rng[0], rng[1], rng[4], rng[5], rng[6], rng[7])
    out = np.where(covered[..., None], o, a)
    p = os.path.join(OUT, "cannon_%s_albedo.png" % key)
    Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8)).save(p, optimize=True)
    print(p, os.path.getsize(p) // 1024, "kB")

"""Body and face of the Wacky Chili Dog Guy: MakeHuman target weights (RECIPE) and a hand sculpt on top (sculpt), both read off the user's sheet:
a slim man of about 30, long face, square stubbly chin, heavy flat brows, wide grey-green eyes, a long nose and a crooked closed smile."""
import numpy as np
from mh import target

M = "macrodetails/"
RECIPE = [
    (M + "caucasian-male-young", 1.0),
    (M + "universal-male-young-averagemuscle-averageweight", 0.42), (M + "universal-male-young-averagemuscle-minweight", 0.33), (M + "universal-male-young-minmuscle-averageweight", 0.25),
    (M + "proportions/male-young-averagemuscle-averageweight-idealproportions", 0.55),
    ("torso/measure-shoulder-dist-incr", 0.25), ("hip/hip-scale-horiz-decr", 0.35),
    ("legs/l-upperleg-fat-decr", 0.6), ("legs/r-upperleg-fat-decr", 0.6), ("legs/l-lowerleg-muscle-decr", 0.5), ("legs/r-lowerleg-muscle-decr", 0.5),
    # the face: charming balanced ~29yo oval-square jaw, expressive eyes, warm half-smile
    ("head/head-oval", 0.42), ("head/head-rectangular", 0.08), ("head/head-fat-decr", 0.06), ("head/head-scale-vert-incr", 0.06), ("head/head-scale-horiz-decr", 0.14),
    ("chin/chin-height-incr", 0.12), ("chin/chin-prominent-incr", 0.16), ("chin/chin-bones-incr", 0.08), ("chin/chin-width-decr", 0.08),
    ("cheek/l-cheek-bones-incr", 0.20), ("cheek/r-cheek-bones-incr", 0.20),
    ("nose/nose-scale-vert-incr", 0.30), ("nose/nose-scale-depth-incr", 0.24), ("nose/nose-point-width-incr", 0.24), ("nose/nose-point-up", 0.14), ("nose/nose-volume-incr", 0.10), ("nose/nose-hump-decr", 0.15),
    ("eyes/l-eye-scale-incr", 0.58), ("eyes/r-eye-scale-incr", 0.58), ("eyes/l-eye-height2-decr", 0.25), ("eyes/r-eye-height2-decr", 0.30), ("eyes/l-eye-height3-incr", 0.08),
    ("eyes/l-eye-bag-decr", 0.45), ("eyes/r-eye-bag-decr", 0.45),
    ("mouth/mouth-scale-horiz-incr", 0.50), ("mouth/mouth-upperlip-volume-decr", 0.30), ("mouth/mouth-lowerlip-volume-decr", 0.18), ("mouth/mouth-upperlip-height-decr", 0.18), ("mouth/mouth-lowerlip-height-decr", 0.25), ("mouth/mouth-laugh-lines-in", 0.28), ("mouth/mouth-dimples-in", 0.14), ("mouth/mouth-trans-up", 0.12),
    ("ears/l-ear-wing-incr", 0.20), ("ears/r-ear-wing-incr", 0.20), ("ears/l-ear-scale-decr", 0.10), ("ears/r-ear-scale-decr", 0.10),
    ("neck/neck-scale-horiz-incr", 0.10), ("neck/measure-neck-height-incr", 0.38),
    ("expression/units/caucasian/mouth-corner-puller", 0.62),
]


def shaped(V):
    V = V.copy()
    for n, w in RECIPE:
        V += w * target(n, len(V))
    return V


def sculpt(P, eye_l, eye_r, chin_z, mouth_z, top_z):
    """The crooked half of him: his left mouth corner and left brow sit higher; warm masculine square jaw; expressive eyes."""
    x, y, z = P[:, 0].copy(), P[:, 1].copy(), P[:, 2].copy(); ax = np.abs(x); sx = np.sign(x); ez = 0.5 * (eye_l[2] + eye_r[2]); ey = 0.5 * (eye_l[1] + eye_r[1]); ex = 0.5 * (eye_l[0] - eye_r[0])
    G = lambda cx, cy, cz, rx, ry, rz, X=x: np.exp(-((X - cx) / rx) ** 2 - ((y - cy) / ry) ** 2 - ((z - cz) / rz) ** 2)
    front = y < ey + 0.03
    for e in (eye_l, eye_r):      # drawn eyes are bigger than real ones: the whole socket grows about the eyeball, which grows with it
        c = np.array([e[0], e[1], e[2]]); d = P - c; k = np.exp(-((np.linalg.norm(d * [1.0, 0.9, 1.15], axis=1) / 0.030) ** 4))[:, None]; P += d * k * np.array([0.20, 0.13, 0.22])
    g = G(ex * 0.85, ey - 0.012, mouth_z + 0.002, 0.014, 0.03, 0.014) * front; P[:, 2] += 0.0056 * g; P[:, 0] += 0.0020 * g      # friendly lopsided left mouth corner up
    g = G(ex, ey - 0.015, ez + 0.026, 0.026, 0.03, 0.012) * front; P[:, 2] += 0.0052 * g      # cheeky cocked left brow up
    g = G(ex, ey - 0.020, ez + 0.021, 0.026, 0.022, 0.0085, ax) * front; P[:, 1] -= 0.0028 * g      # soft brow ridge
    g = G(0.060, ey + 0.052, chin_z + 0.022, 0.022, 0.032, 0.020, ax); P[:, 0] += sx * 0.0015 * g      # friendly square jaw corners
    g = G(0.0, ey - 0.012, chin_z + 0.006, 0.020, 0.03, 0.014); P[:, 1] -= 0.0024 * g
    lo = np.clip((ez - z) / (ez - chin_z), 0, 1) * np.clip((z - (chin_z - .065)) / .055, 0, 1) * (y < ey + .13); P[:, 2] -= .0045 * lo      # balanced lower face
    tp = lo ** 1.6 * np.clip((ey + .10 - y) / .06, 0, 1); P[:, 0] *= 1 - .045 * tp      # gentle jaw taper
    un = np.exp(-((z - (chin_z - .026)) / .016) ** 2) * (np.abs(x) < .075) * np.clip((ey + .075 - y) / .05, 0, 1); P[:, 1] += .0065 * un; P[:, 2] += .0020 * un      # clean jawline off neck
    nk = np.clip(1 - np.abs(z - (chin_z - .042)) / .056, 0, 1) ** .7 * (np.abs(x) < .085); P[:, 0] *= 1 - .125 * nk      # natural athletic neck
    return P

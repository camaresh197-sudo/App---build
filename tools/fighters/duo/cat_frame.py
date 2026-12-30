"""Her body under the coat, read from the standing views on the sheet: joints, bones and the melted cones around them.
Metres, she faces -Y, x = her left; the floor is at z = FLOOR here (the sheet's eye line stays where the head was traced), cat_rig.py lifts her onto z = 0."""
import numpy as np
FLOOR = -.0145
SIDE = dict(scap=(.022, -.076, .284), shl=(.038, -.100, .205), elb=(.036, -.045, .142), wri=(.030, -.063, .042), paw=(.030, -.072, .003), toe=(.030, -.096, -.005),
            hip=(.030, .165, .238), knee=(.046, .128, .152), hock=(.044, .222, .080), bpaw=(.046, .200, .004), btoe=(.046, .164, -.004),
            ear0=(.036, -.128, .368), ear1=(.046, -.133, .394), ear2=(.054, -.138, .418))
TAIL = [(0, .212, .262), (0, .243, .246), (0, .262, .215), (0, .276, .181), (0, .292, .148), (0, .315, .119), (0, .345, .097), (0, .379, .085), (0, .414, .083)]


TOES = ((-.0158, .0052), (-.0054, 0), (.0054, 0), (.0158, .0052))      # across the paw, and how far the outer ones stand back


def crease(P):
    """1 in the grooves between her toes, 0 elsewhere"""
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]; f = y < .05; c = np.where(f, SIDE["toe"][0], SIDE["btoe"][0]); y0 = np.where(f, SIDE["toe"][1], SIDE["btoe"][1]); q = np.zeros(len(P))
    for g in (-.0106, 0, .0106): q = np.maximum(q, np.exp(-((x - c - g) / .0017) ** 2))
    return q * np.clip((y0 + .013 - y) / .006, 0, 1) * np.clip((.008 - z) / .004, 0, 1)


def smin(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)
def bar(P, a, b, ra, rb): a, b = np.array(a, float), np.array(b, float); d = b - a; t = np.clip(((P - a) @ d) / (d @ d), 0, 1); return np.linalg.norm(P - a - t[..., None] * d, axis=-1) - (ra + (rb - ra) * t)


def trunk(P):
    """signed distance of everything behind the head; P holds the left half (x >= 0)"""
    S = SIDE; D = bar(P, (0, .184, .238), (0, .090, .236), .060, .064); add = lambda D, a, b, ra, rb, k: smin(D, bar(P, a, b, ra, rb), k)
    D = add(D, (0, .090, .236), (0, -.020, .230), .064, .066, .03); D = add(D, (0, -.020, .230), (0, -.085, .229), .066, .053, .03); D = add(D, (0, -.088, .205), (0, -.030, .190), .038, .040, .03)      # chest, breastbone
    from scipy.interpolate import CubicSpline
    T = CubicSpline(np.arange(9), np.array(TAIL))(np.linspace(0, 8, 25)); R = np.interp(np.linspace(0, 8, 25), np.arange(9), (.021, .019, .0172, .0158, .0148, .0138, .0125, .0108, .0075)); t = np.full(D.shape, 1.0); w = P[..., 1] > .15
    for a, b, r0, r1 in zip(T, T[1:], R, R[1:]): t[w] = np.minimum(t[w], bar(P[w], a, b, r0, r1))
    D = smin(D, t, .014)
    D = add(D, (.024, -.070, .272), S["shl"], .032, .032, .024); D = add(D, S["shl"], S["elb"], .030, .0235, .018); D = add(D, S["elb"], S["wri"], .0215, .0150, .012); D = add(D, S["wri"], S["paw"], .0150, .0155, .010); D = add(D, (.030, -.070, .002), (.030, -.088, .001), .0168, .0150, .008)
    D = add(D, (.026, .165, .222), (.043, .138, .168), .050, .038, .022); D = add(D, (.044, .136, .166), S["hock"], .033, .0165, .016); D = add(D, S["hock"], S["bpaw"], .0155, .0148, .010); D = add(D, (.046, .198, .002), (.046, .172, .001), .0168, .0150, .008)
    t = np.full(D.shape, 1.0); w = P[..., 2] < .03
    for c in (S["toe"], S["btoe"]):
        for x, dy in TOES: t[w] = smin(t[w], bar(P[w], (c[0] + x * .92, c[1] + .012 + dy, .0030), (c[0] + x * 1.02, c[1] - .0050 + dy, -.0050), .0084, .0088), .0012)
    D = smin(D, t, .0035)
    return D


def bones(eye, hinge):
    """name, parent, head, tail, radius used for the weights (0 = not weighted by nearness)"""
    B = []; a = B.append; m = lambda p, s: tuple(np.array(p, float) * [s, 1, 1])
    a(("cat_root", "Root", (0, .150, FLOOR), (0, .230, FLOOR), 0)); a(("cat_pelvis", "cat_root", (0, .195, .250), (0, .120, .250), .058)); a(("cat_spine_1", "cat_pelvis", (0, .120, .250), (0, .060, .250), .058)); a(("cat_spine_2", "cat_spine_1", (0, .060, .250), (0, 0, .248), .060)); a(("cat_spine_3", "cat_spine_2", (0, 0, .248), (0, -.052, .247), .060)); a(("cat_chest", "cat_spine_3", (0, -.052, .247), (0, -.098, .252), .056))
    a(("cat_neck_1", "cat_chest", (0, -.094, .264), (0, -.112, .298), .048)); a(("cat_neck_2", "cat_neck_1", (0, -.112, .298), (0, -.128, .330), .046)); a(("cat_head", "cat_neck_2", (0, -.128, .330), (0, -.195, .340), .046)); a(("cat_jaw", "cat_head", tuple(hinge), (0, -.200, .294), 0))
    a(("cat_belly", "cat_spine_2", (0, .040, .200), (0, .040, .150), 0)); a(("cat_ruff", "cat_neck_1", (0, -.140, .250), (0, -.158, .190), 0))
    for i in range(8): a(("cat_tail_%d" % (i + 1), "cat_tail_%d" % i if i else "cat_pelvis", TAIL[i], TAIL[i + 1], .021 - .0013 * i))
    for s, sx in (("l", 1), ("r", -1)):
        S = {k: m(v, sx) for k, v in SIDE.items()}; e = np.array(m(eye, sx))
        for n, p, h, t, r in (("cat_scapula", "cat_chest", "scap", "shl", .030), ("cat_upperarm", "cat_scapula", "shl", "elb", .027), ("cat_forearm", "cat_upperarm", "elb", "wri", .019), ("cat_paw", "cat_forearm", "wri", "paw", .0155), ("cat_toe", "cat_paw", "paw", "toe", .015),
                              ("cat_thigh", "cat_pelvis", "hip", "knee", .042), ("cat_shin", "cat_thigh", "knee", "hock", .025), ("cat_foot", "cat_shin", "hock", "bpaw", .0155), ("cat_btoe", "cat_foot", "bpaw", "btoe", .015), ("cat_ear", "cat_head", "ear0", "ear1", 0), ("cat_eartip", "cat_ear", "ear1", "ear2", 0)): a((n + "_" + s, p + ("" if p in ("cat_chest", "cat_pelvis", "cat_head") else "_" + s), S[h], S[t], r))
        a(("cat_eye_" + s, "cat_head", tuple(e), tuple(e + [0, -.03, 0]), 0))
    return B

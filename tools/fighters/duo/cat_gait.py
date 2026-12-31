"""How she walks and gallops: foot positions read from the user's sheet of cat gaits, turned into turns of her real bones by two-link legs, so planted feet stay on the floor.
walk(t), run(t), t = 0..1 round the cycle -> [(bone, "x", degrees) | (bone, "loc", metres)], each turn on top of its parent's.  python3 cat_gait.py checks reach and floor."""
import numpy as np
import cat_frame as cf
S2 = {k: np.array(v[1:], float) for k, v in cf.SIDE.items()}; HIP = S2["hip"][1] - cf.FLOOR; SHO = S2["shl"][1] - cf.FLOOR; REACH = []
ang = lambda v: np.arctan2(v[1], v[0]); R = lambda a: np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]); ease = lambda t: t * t * (3 - 2 * t)
BODY = [("cat_pelvis", (.195, .250)), ("cat_spine_1", (.120, .250)), ("cat_spine_2", (.060, .250)), ("cat_spine_3", (0, .248)), ("cat_chest", (-.052, .247))]


def two(root, tgt, r0, r1, r2, free=0):
    """absolute turns of two links r0-r1-r2 (rest) hung from root so that their end meets tgt; the joint keeps bending the way it does at rest"""
    a, b = r1 - r0, r2 - r1; l1, l2 = np.linalg.norm(a), np.linalg.norm(b); d = tgt - root; L = l1 + l2; n = np.linalg.norm(d); n += free * (L * (.90 + .065 * np.tanh(max(n / L - .90, 0) / .065)) - n) if n > L * .90 else 0; REACH.append(n / L)      # free = 1: a leg in the air never quite locks straight
    n = np.clip(n, abs(l1 - l2) * 1.05, (l1 + l2) * .997); q = np.arccos(np.clip((l1 * l1 + n * n - l2 * l2) / (2 * l1 * n), -1, 1)); s = np.sign(a[0] * b[1] - a[1] * b[0])
    k = ang(d) - s * q; j = l1 * np.array([np.cos(k), np.sin(k)]); e = d / max(np.linalg.norm(d), 1e-9) * n - j; return k - ang(a), ang(e) - ang(b)


def build(legs, z, pitch, arch, scap, tail, neck, head, ext=0, loose=False):
    """legs[name] = (forward shift of the ball of the foot from its rest place, height, foot turn, toe turn), metres and degrees; arch > 0 rounds the back, ext = metres the back lengthens"""
    out = [("cat_root", "loc", (0, 0, z))]; d = np.radians; p0 = np.array([0., z]); turn = 0.; pos = np.array(BODY[0][1]) + p0; T = {}
    loc = [pitch - arch * .45] + [arch * .30] * 3 + [0]
    for i, (n, h) in enumerate(BODY):
        if i: pos = pos + R(turn) @ (np.array(h) - BODY[i - 1][1] + [-ext / 4, 0]); out.append((n, "loc", (0, -ext / 4, 0)))
        turn += d(loc[i]); T[n] = (pos.copy(), turn, np.array(h)); out.append((n, "x", loc[i]))
    for s in "lr":
        P, A, H = T["cat_chest"]; sc = P + R(A) @ (S2["scap"] - H); fw, up, foot, toe = legs["f" + s]; a0 = A + d(scap[s]); sh = sc + R(a0) @ (S2["shl"] - S2["scap"]); ball = S2["paw"] + [-fw, up]; f = d(foot); wr = ball - R(f) @ (S2["paw"] - S2["wri"])
        a1, a2 = two(sh, wr, S2["shl"], S2["elb"], S2["wri"], loose * min(up / .03, 1)); out += [(n + "_" + s, "x", float(np.degrees(v))) for n, v in (("cat_scapula", a0 - A), ("cat_upperarm", a1 - a0), ("cat_forearm", a2 - a1), ("cat_paw", f - a2), ("cat_toe", d(toe) - f))]
        P, A, H = T["cat_pelvis"]; hp = P + R(A) @ (S2["hip"] - H); fw, up, foot, toe = legs["h" + s]; ball = S2["bpaw"] + [-fw, up]; f = d(foot); hk = ball - R(f) @ (S2["bpaw"] - S2["hock"])
        a1, a2 = two(hp, hk, S2["hip"], S2["knee"], S2["hock"], loose * min(up / .03, 1)); out += [(n + "_" + s, "x", float(np.degrees(v))) for n, v in (("cat_thigh", a1 - A), ("cat_shin", a2 - a1), ("cat_foot", f - a2), ("cat_btoe", d(toe) - f))]
    A = np.degrees(T["cat_chest"][1]); out += [("cat_neck_1", "x", neck - A * .5), ("cat_neck_2", "x", neck * .6 - A * .5), ("cat_head", "x", head - neck * 1.6)]
    TL = np.array(cf.TAIL)[:, 1:]; rest = np.degrees([ang(b - a) for a, b in zip(TL, TL[1:])]); want = np.interp(np.arange(8), np.linspace(0, 7, len(tail)), tail) - rest; prev = np.degrees(T["cat_pelvis"][1])
    for i, w in enumerate(want): out.append(("cat_tail_%d" % (i + 1), "x", float(w - prev))); prev = w
    return [(n, k, (v if k == "loc" else (v + 180) % 360 - 180)) for n, k, v in out]


def walk(t, stride=1.07, duty=.60):
    """near hind, near front, far hind, far front, each a quarter later; two or three feet always carry her"""
    legs, sc = {}, {}
    for n, td, F, B, up in (("hl", 0, .100, .146, .022), ("fl", .25, .144, .088, .028), ("hr", .50, .100, .146, .022), ("fr", .75, .144, .088, .028)):
        F, B = F * stride, B * stride; p = (t - td) % 1; hind = n[0] == "h"
        if p < duty: k = p / duty; fw = F - (F + B) * k; lift = 0.; foot = np.interp(k, [0, .25, .60, 1], [-4, 0, 6, 46] if hind else [-24, -4, 4, 44]); toe = np.interp(k, [0, .12, 1], [-10, 0, 0] if hind else [-14, 0, 0])
        else: k = (p - duty) / (1 - duty); fw = -B + (F + B) * ease(k); lift = up * np.sin(np.pi * k) ** .8; foot = np.interp(k, [0, .35, .75, 1], [46, 52, 14, -4] if hind else [44, 50, 4, -24]); toe = np.interp(k, [0, .35, .75, 1], [0, 70, 20, -10] if hind else [0, 66, 6, -14])
        lift += .0085 * max(np.sin(np.radians(max(foot, 0))), 0) if p < duty else .0060 * (1 - k)      # the ball rolls up over the toes
        legs[n] = (fw, lift + .003, foot, toe)
        if not hind: sc[n[1]] = -17 * np.interp(fw, [-B, F], [-1, 1])
    w = np.sin(4 * np.pi * (t + .08)); return build(legs, -.017 + .003 * w, 1.0 * np.sin(4 * np.pi * t), 2, sc, (14, 42, 50, 48, 34, -20), 16 + 2 * w, 2, .010) + [("cat_pelvis", "z", 3.0 * np.sin(2 * np.pi * (t + .2))), ("cat_chest", "z", -4.0 * np.sin(2 * np.pi * (t + .2))), ("cat_neck_1", "z", 1.5 * np.sin(2 * np.pi * (t + .2)))]


def trot(t, stride=1.41, duty=.46):
    """beside his brisk walk: the legs go in diagonal pairs, with a short float after each pair"""
    legs, sc = {}, {}
    for n, td, F, B, up in (("hl", 0, .112, .134, .040), ("fr", 0, .126, .106, .050), ("hr", .5, .112, .134, .040), ("fl", .5, .126, .106, .050)):
        g = .246 / (F + B); F, B = F * stride * g, B * stride * g; p = (t - td) % 1; hind = n[0] == "h"
        if p < duty: k = p / duty; fw = F - (F + B) * k; lift = 0.; foot = np.interp(k, [0, .25, .60, 1], [-4, 0, 14, 60] if hind else [-24, -4, 10, 56]); toe = np.interp(k, [0, .12, 1], [-10, 0, 0] if hind else [-14, 0, 0])
        else: k = (p - duty) / (1 - duty); fw = -B + (F + B) * ease(k); lift = up * np.sin(np.pi * k) ** .8; foot = np.interp(k, [0, .30, .75, 1], [60, 74, 16, -4] if hind else [56, 84, 6, -24]); toe = np.interp(k, [0, .30, .75, 1], [0, 80, 20, -10] if hind else [0, 90, 6, -14])
        lift += .0085 * max(np.sin(np.radians(max(foot, 0))), 0) if p < duty else .0074 * (1 - k); legs[n] = (fw, lift + .003, foot, toe)
        if not hind: sc[n[1]] = -22 * np.interp(fw, [-B, F], [-1, 1])
    w = np.sin(4 * np.pi * (t - .10)); return build(legs, -.030 - .009 * w, .8 * np.sin(4 * np.pi * t), 1, sc, (16, 34, 62, 74, 70, 40), 14 + 2 * w, 2, .014) + [("cat_pelvis", "z", 3.5 * np.sin(2 * np.pi * (t + .25))), ("cat_chest", "z", -5.0 * np.sin(2 * np.pi * (t + .25))), ("cat_neck_1", "z", 2.0 * np.sin(2 * np.pi * (t + .25)))]


# the six gallop drawings: near and far hind, near and far front as (forward, height) in leg lengths, foot turns, height of hip and shoulder, roundness of the back, tail
RUN = [dict(h=((.06, 0), (.34, 0)), f=((-.18, .15), (.56, .26)), ft=(20, 4, 80, 34), hip=.80, sho=.87, arch=22, tail=(10, 50, 95, 100, 60), neck=8, ext=-.010),
       dict(h=((-.50, 0), (-.22, 0)), f=((.46, .24), (.94, .26)), ft=(46, 30, 20, -28), hip=.76, sho=.86, arch=0, tail=(0, 12, 50, 95, 90), neck=10, ext=.008),
       dict(h=((-.86, .02), (-.70, .01)), f=((.96, .34), (1.04, .20)), ft=(66, 60, -34, -34), hip=.79, sho=.88, arch=-13, tail=(-4, 8, 22, 40, 60), neck=16, ext=.022),
       dict(h=((-1.14, .20), (-1.02, .25)), f=((1.04, .40), (.34, 0)), ft=(92, 96, -40, -10), hip=.88, sho=.86, arch=-15, tail=(6, 2, -10, -20, -26), neck=18, ext=.030),
       dict(h=((-.78, .38), (-.58, .42)), f=((1.02, .16), (-.18, 0)), ft=(88, 82, -36, 16), hip=1.00, sho=.80, arch=8, tail=(22, 2, -16, -6, 24), neck=8, ext=.012),
       dict(h=((-.20, .16), (.08, .18)), f=((.44, 0), (-.66, .02)), ft=(50, 40, -6, 56), hip=.96, sho=.80, arch=24, tail=(20, 0, -14, -4, 24), neck=2, ext=-.008)]


def run(t):
    u = (t % 1) * 6; i = int(u); u -= i

    def K(g): a, b, c, e = (g(RUN[(i + j) % 6]) for j in (-1, 0, 1, 2)); return float(b + .5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - e + u * (3 * (b - c) + e - a))))
    U = .205; legs, sc = {}, {}
    for j, n in enumerate(("hl", "hr", "fl", "fr")):
        g = "h" if n[0] == "h" else "f"; q = j % 2; fw = U * K(lambda k: k[g][q][0]); up = max(U * K(lambda k: k[g][q][1]), 0); foot = K(lambda k: k["ft"][j]); fl = np.clip(up / .05, 0, 1); toe = fl * (foot + 22) if foot > 0 else foot * .5 * fl; up = max(up, .034 * np.sin(np.radians(np.clip(toe, 0, 90)))) + .0040 * np.sin(np.radians(max(foot, 0))); legs[n] = (fw, up, foot, toe)
        if g == "f": sc[n[1]] = float(np.clip(-fw / .15 * 19, -28, 18))
    hip, sho = K(lambda k: k["hip"]), K(lambda k: k["sho"]); z = (hip - 1) * HIP; pitch = float(np.degrees(np.arctan2((hip * HIP - sho * SHO) - (HIP - SHO), .265)))
    return build(legs, z, pitch, K(lambda k: k["arch"]), sc, [K(lambda k: k["tail"][i]) for i in range(5)], K(lambda k: k["neck"]), 2, K(lambda k: k["ext"]))


def pose(name): g, t = name.split(":"); return dict(walk=walk, trot=trot, run=run)[g](float(t))


if __name__ == "__main__":
    for g, n in ((walk, 24), (trot, 24), (run, 24)):
        REACH.clear(); [g(i / n) for i in range(n)]; r = np.array(REACH); print(g.__name__, "leg reach: longest %.3f of full length, over reach in %d of %d legs" % (r.max(), (r > .997).sum(), len(r)))

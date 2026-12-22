"""MakeHuman HM08 male (CC0) as a short, stocky punk on Patrick's bones, fingers included. fit(HEAD) -> dict(V, F, UV, FT, G, W)"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pillar_dancers", "mama"))
import mh
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
RECIPE = [("macrodetails/caucasian-male-young", 1.0), ("macrodetails/universal-male-young-averagemuscle-averageweight", .45), ("macrodetails/universal-male-young-averagemuscle-maxweight", .55), ("buttocks/buttocks-volume-incr", .8)]
unit = lambda v: v / np.linalg.norm(v)
def fr(d, side):
    d = unit(d); s = unit(side - d * (side @ d)); return np.stack([d, s, np.cross(d, s)], 1)
def rot(a, b):
    a = unit(a); b = unit(b); v = np.cross(a, b); c = a @ b; K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K / (1 + c)


def fit(HD):
    V, VT, F, FT, G = mh.load_base(); S = V.copy()
    for n, w in RECIPE: S += w * mh.target(n, len(V))
    jc = lambda n: S[np.unique(F[G == "joint-" + n])].mean(0)
    bones, W = mh.rig("game_engine"); names = list(W); wm = np.zeros((len(V), len(names)))
    for j, n in enumerate(names):
        for i, w in W[n]: wm[int(i), j] += w
    wm /= np.maximum(wm.sum(1, keepdims=True), 1e-9)
    s_ = {k: jc(n) for k, n in dict(hip="l-upper-leg", knee="l-knee", ankle="l-ankle", shoulder="l-shoulder", elbow="l-elbow", wrist="l-hand", head="head").items()}
    J = {k: np.array(HD[n]) for k, n in dict(hip="thigh.L", knee="shin.L", ankle="foot.L", shoulder="upperarm.L", elbow="forearm.L", wrist="hand.L").items()}
    FI = ["thumb", "index", "middle", "ring", "pinky"]; fs = {(f, k): jc("l-finger-%d-%d" % (i + 1, k)) for i, f in enumerate(FI) for k in (1, 2, 3, 4)}
    ft = {(f, k): np.array(HD["%s_%d.L" % (f, k)]) for f in FI for k in (1, 2, 3)}
    for f in FI: ft[(f, 4)] = ft[(f, 3)] + (ft[(f, 3)] - ft[(f, 2)]) * .95
    y0 = s_["shoulder"][1] * .5 + s_["hip"][1] * .5; hz, sz = s_["hip"][2], s_["shoulder"][2]
    def torso(P):
        Q = P.copy(); Q[:, 2] = np.interp(P[:, 2], [hz - .5, hz, sz, s_["head"][2], s_["head"][2] + .5], [.80 - .45, .80, 1.152, 1.30, 1.75]); Q[:, 1] = (P[:, 1] - y0) * 1.02
        Q[:, 0] = P[:, 0] * np.interp(Q[:, 2], [.70, .80, .92, 1.05, 1.152], [J["hip"][0] / s_["hip"][0]] * 2 + [1.10, 1.18, J["shoulder"][0] / s_["shoulder"][0]]); return Q
    def limb(P, a, b, A, B, thick, R=None):
        L0, L1 = np.linalg.norm(b - a), np.linalg.norm(B - A); d = (b - a) / L0; R = rot(b - a, B - A) if R is None else R; r = P - a; t = r @ d; return A + (R @ ((r - t[:, None] * d) * thick + (t * L1 / L0)[:, None] * d).T).T
    side0, side1 = fs[("pinky", 1)] - fs[("index", 1)], ft[("pinky", 1)] - ft[("index", 1)]
    Rh = fr(ft[("middle", 1)] - J["wrist"], side1) @ fr(fs[("middle", 1)] - s_["wrist"], side0).T; hk = np.linalg.norm(ft[("middle", 1)] - J["wrist"]) / np.linalg.norm(fs[("middle", 1)] - s_["wrist"])
    def hand(P): return J["wrist"] + (Rh @ ((P - s_["wrist"]) * 1.12 * np.array([1, 1, 1])).T).T
    # forearm: roll grows from the elbow (free) to the wrist (hand's roll)
    R0 = rot(s_["wrist"] - s_["elbow"], J["wrist"] - J["elbow"]); d1 = unit(J["wrist"] - J["elbow"]); a_ = R0 @ side0; b_ = Rh @ side0; a_ -= d1 * (a_ @ d1); b_ -= d1 * (b_ @ d1); roll = np.arctan2(np.cross(a_, b_) @ d1, a_ @ b_); print("ROLL deg", round(np.degrees(roll)), "hand scale", round(hk, 2))
    def forearm(P):
        Q = limb(P, s_["elbow"], s_["wrist"], J["elbow"], J["wrist"], 1.12, R0); r = Q - J["elbow"]; t = r @ d1; p = r - t[:, None] * d1; an = roll * ss(.05, .95, t / np.linalg.norm(J["wrist"] - J["elbow"])); return J["elbow"] + t[:, None] * d1 + p * np.cos(an)[:, None] + np.cross(d1, p) * np.sin(an)[:, None]
    kn = {f: hand(fs[(f, 1)][None])[0] for f in FI}
    def finger(P, f, k):
        a, b = fs[(f, k)], fs[(f, k + 1)]; A, B = ft[(f, k)], ft[(f, k + 1)]
        R = fr(B - A, side1 if f != "thumb" else np.array([0, 1., 0])) @ fr(b - a, side0 if f != "thumb" else Rh.T @ np.array([0, 1., 0])).T; return limb(P, a, b, A, B, 1.16, R)
    out = np.zeros_like(S); Tt = torso(S); acc = np.zeros(len(S))
    for j, n in enumerate(names):
        w = wm[:, j]
        if w.max() == 0: continue
        sd = 1 if n.endswith("_l") else -1; m = np.array([sd, 1, 1.0]); b = n[:-2]; P = S * m
        if b == "upperarm": X = limb(P, s_["shoulder"], s_["elbow"], J["shoulder"], J["elbow"], 1.10) * m
        elif b == "lowerarm": X = forearm(P) * m
        elif b == "hand": X = hand(P) * m
        elif b[:-3] in FI: X = finger(P, b[:-3], int(b[-1])) * m
        elif b == "thigh": X = limb(P, s_["hip"], s_["knee"], J["hip"], J["knee"], 1.04) * m
        elif b in ("calf", "foot", "ball"): X = limb(P, s_["knee"], s_["ankle"], J["knee"], J["ankle"], 1.05) * m
        else: X = Tt
        out += w[:, None] * X; acc += w
    out[acc < .5] = Tt[acc < .5]
    JW = {}; core = np.zeros(len(S))
    for j, n in enumerate(names):
        b, s = (n[:-2], "." + n[-1].upper()) if n[-2:] in ("_l", "_r") else (n, "")
        if not s: core += wm[:, j]; continue
        t = {"clavicle": "shoulder", "upperarm": "upperarm", "lowerarm": "forearm", "hand": "hand", "thigh": "thigh", "calf": "shin", "foot": "foot", "ball": "toe"}.get(b) or "%s_%s" % (b[:-3], b[-1]); JW[t + s] = JW.get(t + s, 0) + wm[:, j]
    z = out[:, 2]; lv = [("hips", None), ("spine", (.84, .94)), ("chest", (.98, 1.06)), ("chest_up", (1.07, 1.14)), ("neck", (1.17, 1.24)), ("head", (1.34, 1.42))]; up = [ss(*r, z) if r else np.ones(len(z)) for _, r in lv] + [np.zeros(len(z))]
    for k, (n, _) in enumerate(lv): JW[n] = core * (up[k] - up[k + 1])
    be = .55 * np.exp(-((out[:, 0] / .11) ** 2 + ((z - .905) / .055) ** 2)) * ss(.0, -.06, out[:, 1])
    for n in ("hips", "spine", "chest"): JW[n] = JW[n] * (1 - be)
    JW["belly"] = be * core
    return dict(V=out, F=F, UV=VT, FT=FT, G=G, W=JW, J=J)

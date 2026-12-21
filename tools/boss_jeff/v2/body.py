"""MakeHuman HM08 male (CC0) shaped and posed onto Jeff's bones. fit() -> dict(V, F, UV, W, S0)"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pillar_dancers", "mama"))
import mh
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
RECIPE = [("macrodetails/caucasian-male-young", 1.0), ("macrodetails/universal-male-young-averagemuscle-averageweight", .30), ("macrodetails/universal-male-young-maxmuscle-averageweight", .70),
          ("stomach/stomach-tone-incr", .9), ("torso/torso-muscle-pectoral-incr", .55), ("torso/torso-muscle-dorsi-incr", .35), ("torso/torso-vshape-incr", .35),
          ("buttocks/buttocks-volume-incr", 1.0), ("torso/measure-waist-circ-decr", .35), ("stomach/stomach-navel-in", .4)]
# Jeff's rest joints (Blender axes, metres)
J = dict(hips=(0, 0, .93), spine=(0, 0, 1.06), chest=(0, 0, 1.26), neck=(0, 0, 1.50), head=(0, 0, 1.66), clav=(.05, 0, 1.47), shoulder=(.248, 0, 1.488), elbow=(.47, 0, 1.22), wrist=(.64, -.03, .97), hip=(.12, 0, .93), knee=(.12, 0, .52), ankle=(.12, 0, .14))
J = {k: np.array(v, float) for k, v in J.items()}


def rot(a, b):
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b); v = np.cross(a, b); c = a @ b; K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K / (1 + c)


def fit():
    V, VT, F, FT, G = mh.load_base(); S = V.copy()
    for n, w in RECIPE: S += w * mh.target(n, len(V))
    jc = lambda n: S[np.unique(F[G == "joint-" + n])].mean(0)
    bones, W = mh.rig("game_engine")
    names = list(W); wm = np.zeros((len(V), len(names)))
    for j, n in enumerate(names):
        for i, w in W[n]: wm[int(i), j] += w
    wm /= np.maximum(wm.sum(1, keepdims=True), 1e-9)
    src = {k: jc(n) for k, n in dict(hip="l-upper-leg", knee="l-knee", ankle="l-ankle", clav="l-clavicle", shoulder="l-shoulder", elbow="l-elbow", wrist="l-hand", neck="neck", head="head", hips="pelvis", spine="spine-3", chest="spine-2").items()}
    print("SRC", {k: v.round(3).tolist() for k, v in src.items()})
    # torso: vertical remap through landmarks, x/y scale; limbs: bone frames
    zs = [src["hip"][2] - .06, src["hip"][2], src["shoulder"][2], src["neck"][2], src["head"][2], src["head"][2] + .3]
    H = 1.98 / 1.80
    y0 = src["shoulder"][1] * .5 + src["hip"][1] * .5
    def torso(P):
        Q = P.copy(); hz, sz = src["hip"][2], src["shoulder"][2]
        Q[:, 2] = np.interp(P[:, 2], [hz - .5, hz, sz, src["head"][2], src["head"][2] + .5], [.93 - .5 * H, .93, 1.488, 1.66, 1.66 + .5 * H])
        Q[:, 1] = (P[:, 1] - y0) * 1.08
        kx = np.interp(Q[:, 2], [.80, .93, 1.05, 1.20, 1.36, 1.488], [J["hip"][0] / src["hip"][0]] * 2 + [1.12, 1.16, 1.24, J["shoulder"][0] / src["shoulder"][0]]); Q[:, 0] = P[:, 0] * kx
        return Q
    def limb(P, a, b, A, B, thick):
        L0 = np.linalg.norm(b - a); L1 = np.linalg.norm(B - A); d = (b - a) / L0; R = rot(b - a, B - A); r = P - a; t = r @ d; perp = r - t[:, None] * d
        return A + (R @ (perp * thick + (t * L1 / L0)[:, None] * d).T).T
    out = np.zeros_like(S); T = torso(S); acc = np.zeros(len(S))
    for j, n in enumerate(names):
        w = wm[:, j]
        if w.max() == 0: continue
        s = 1 if n.endswith("_l") else -1; m = np.array([s, 1, 1.0]); b = n[:-2]
        g = {"upperarm": ("shoulder", "elbow", 1.14), "lowerarm": ("elbow", "wrist", 1.10), "thigh": ("hip", "knee", 1.06), "calf": ("knee", "ankle", 1.05)}.get(b)
        if b in ("hand", "foot", "ball") or b[:-3] in ("thumb", "index", "middle", "ring", "pinky"): g = ("elbow", "wrist", 1.10) if b not in ("foot", "ball") else ("knee", "ankle", 1.05)
        X = limb(S * m, src[g[0]], src[g[1]], J[g[0]], J[g[1]], g[2]) * m if g else T
        out += w[:, None] * X; acc += w
    out[acc < .5] = T[acc < .5]
    MAP = dict(pelvis="hips", spine_01="spine", spine_02="spine", spine_03="chest", neck_01="neck", head="head")
    JW = {}
    for j, n in enumerate(names):
        b, s = (n[:-2], "." + n[-1].upper()) if n[-2:] in ("_l", "_r") else (n, "")
        t = MAP.get(n) or {"clavicle": "shoulder", "upperarm": "upperarm", "lowerarm": "forearm", "thigh": "thigh", "calf": "shin", "foot": "foot", "ball": "foot"}.get(b, "hand" if s else "Root") + s
        JW[t] = JW.get(t, 0) + wm[:, j]
    return dict(V=out, F=F, UV=VT, FT=FT, G=G, W=JW, S=S)

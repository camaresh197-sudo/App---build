"""Jake's head: the old Jake's working head (eyes, lids, teeth, tongue, ears, 35 face shapes) reshaped to the 2-5 Jake's face.
Landmarks were read off flat front views of both heads. The warp is one smooth function, so a face shape is warp(v + d) - warp(v):
lids that met still meet, lips that touched still touch."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from kit import *

S = 1.06                                       # new face -> old Jake's size
C_N = np.array([-.0013, 1.562]); C_O = np.array([0., 1.689])      # between his irises, new and old
T2 = lambda q: (np.asarray(q, float) - C_N) * S + C_O                # flat painting -> model
T2i = lambda q: (np.asarray(q, float) - C_O) / S + C_N
EYE = {-1: np.array([-.0345, 1.689, .1475]), 1: np.array([.0345, 1.689, .1475])}      # old eyeball centres
IRIS = {-1: (-.0418, 1.5622), 1: (.0393, 1.5619)}                      # painted iris centres
LID = {      # new lids: outer corner ... inner corner, then the crease beside the nose
    -1: dict(up=[(-.0585, 1.5600), (-.053, 1.5650), (-.048, 1.5680), (-.042, 1.5687), (-.036, 1.5677), (-.030, 1.5642), (-.0253, 1.5585)],
             lo=[(-.0585, 1.5600), (-.053, 1.5557), (-.048, 1.5538), (-.042, 1.5533), (-.036, 1.5538), (-.030, 1.5558), (-.0253, 1.5585)], tip=(-.0225, 1.557)),
    1: dict(up=[(.0573, 1.5595), (.0521, 1.5647), (.0469, 1.5680), (.0402, 1.5687), (.035, 1.5687), (.0306, 1.5674), (.0269, 1.5632), (.0235, 1.558)],
            lo=[(.0573, 1.5595), (.055, 1.5570), (.0506, 1.5550), (.0439, 1.5538), (.038, 1.5534), (.0321, 1.5543), (.0269, 1.5560), (.0235, 1.558)], tip=(.0205, 1.5565))}
for _l in LID.values():      # lids at ease, as painted: the lashes themselves cover the top of the iris
    for _k, _d in (("up", -.0015), ("lo", .0005)): x0, x1 = _l[_k][0][0], _l[_k][-1][0]; _l[_k] = [(x, y + _d * np.sin(np.pi * np.clip((x - x0) / (x1 - x0), 0, 1)) ** .6) for x, y in _l[_k]]
OLD_UP = [(.0556, 1.685), (.0498, 1.6900), (.045, 1.6910), (.0387, 1.6913), (.034, 1.6908), (.029, 1.6899), (.025, 1.6882), (.0205, 1.6835)]
OLD_LO = [(.052, 1.6815), (.047, 1.6802), (.0387, 1.6796), (.034, 1.6798), (.028, 1.6805), (.024, 1.6813)]
PAIRS = [      # old (x, y) -> new (x, y)
    # lip line, upper lip top, lower lip bottom
    ((-.0350, 1.6047), (-.0411, 1.4883)), ((-.0296, 1.6035), (-.0352, 1.4853)), ((-.0250, 1.6022), (-.030, 1.4829)), ((-.0165, 1.6002), (-.0204, 1.4825)), ((-.0080, 1.5990), (-.010, 1.4821)), ((0, 1.5985), (-.0015, 1.4813)),
    ((.0080, 1.5990), (.0078, 1.4819)), ((.0160, 1.6004), (.0174, 1.4826)), ((.0245, 1.6027), (.0278, 1.4841)), ((.0300, 1.6045), (.0352, 1.4873)), ((.0352, 1.6060), (.0422, 1.4898)),
    ((-.0200, 1.6050), (-.0204, 1.4870)), ((-.0090, 1.6060), (-.0115, 1.4873)), ((0, 1.6050), (-.0019, 1.4857)), ((.0090, 1.6063), (.0078, 1.4873)), ((.0195, 1.6055), (.0220, 1.4868)),
    ((0, 1.5880), (-.0004, 1.4727)), ((-.0110, 1.5885), (-.0100, 1.4735)), ((.0110, 1.5885), (.0100, 1.4735)), ((-.0205, 1.5920), (-.0200, 1.4765)), ((.0205, 1.5925), (.0200, 1.4768)),
    # nose: under it, wings, tip, bridge
    ((0, 1.6240), (-.0015, 1.5040)), ((-.0195, 1.6360), (-.0228, 1.5180)), ((.0205, 1.6370), (.0218, 1.5180)), ((0, 1.6380), (-.0010, 1.5160)), ((0, 1.6640), (-.0012, 1.5380)), ((0, 1.6890), (-.0015, 1.5620)), ((0, 1.7120), (-.0030, 1.5860)),
    # brows
    ((-.0120, 1.7105), (-.0175, 1.5860)), ((-.0380, 1.7150), (-.0400, 1.5890)), ((-.0520, 1.7140), (-.0570, 1.5895)), ((-.0690, 1.7070), (-.0750, 1.5760)),
    ((.0120, 1.7110), (.0125, 1.5860)), ((.0380, 1.7170), (.0360, 1.5890)), ((.0520, 1.7165), (.0550, 1.5905)), ((.0690, 1.7090), (.0730, 1.5760)),
    # forehead, cheeks
    ((0, 1.7450), (-.0010, 1.6180)), ((-.0400, 1.7450), (-.0400, 1.6180)), ((.0400, 1.7450), (.0380, 1.6180)), ((-.0480, 1.6450), (-.0470, 1.5250)), ((.0480, 1.6450), (.0450, 1.5250)), ((-.0480, 1.6120), (-.0510, 1.4950)), ((.0480, 1.6120), (.0490, 1.4950)),
    ((0, 1.5650), (-.0005, 1.4520)), ((-.0250, 1.5650), (-.0250, 1.4550)), ((.0250, 1.5650), (.0250, 1.4550))]
JAW_NEW = [(.0770, 1.510), (.0735, 1.490), (.0692, 1.480), (.0627, 1.467), (.0490, 1.4485), (.0310, 1.434), (.0150, 1.4265), (0, 1.425)]


def flat(m_new, tex, half=.18, px=3600, cy=1.53):
    """The 2-5 Jake's face straight from the front: colour, depth, normal z on a grid; returns a sampler-friendly dict."""
    from texture import samp
    P, F = m_new["P"], m_new["F"]; s = px / 2 / half; q = np.stack([P[:, 0] * s + px / 2, px / 2 - (P[:, 1] - cy) * s, P[:, 2]], 1)
    z, i, w = raster(q, F, px, px); ok = i >= 0; fi = F[np.maximum(i, 0)]; uv = (m_new["UV"][fi] * w[..., None]).sum(2); n = (m_new["N"][fi] * w[..., None]).sum(2)
    c = samp(tex, uv); c[~ok] = 0; return dict(c=c, z=np.where(ok, z, np.nan), n=n, ok=ok, s=s, px=px, cy=cy)


def at(fl, k, xy):      # sample layer k of the flat view at new-model (x, y)
    import cv2
    xy = np.asarray(xy, float); a = np.nan_to_num(fl[k]).astype(np.float32); x = (xy[..., 0] * fl["s"] + fl["px"] / 2 - .5).astype(np.float32); y = (fl["px"] / 2 - (xy[..., 1] - fl["cy"]) * fl["s"] - .5).astype(np.float32)
    n = x.size; r = -(-n // 4096); X = np.zeros(r * 4096, np.float32); Y = X.copy(); X[:n] = x.ravel(); Y[:n] = y.ravel(); o = cv2.remap(a, X.reshape(r, -1), Y.reshape(r, -1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return o.reshape(r * 4096, -1)[:n].reshape(x.shape + ((-1,) if a.ndim == 3 else ()))


class Warp:
    def __init__(s, src, dst, lam=1e-7):
        s.c = np.asarray(src, float); d = np.asarray(dst, float) - s.c; n = len(s.c); K = np.linalg.norm(s.c[:, None] - s.c[None], axis=2)
        A = np.zeros((n + 4, n + 4)); A[:n, :n] = -K + np.eye(n) * -lam * 1e3; B = np.c_[np.ones(n), s.c]; A[:n, n:] = B; A[n:, :n] = B.T; s.w = np.linalg.solve(A, np.r_[d, np.zeros((4, 3))])
    def __call__(s, p):
        p = np.asarray(p, float); o = np.empty_like(p)
        for i in range(0, len(p), 20000):
            q = p[i:i + 20000]; K = -np.linalg.norm(q[:, None] - s.c[None], axis=2); o[i:i + 20000] = q + K @ s.w[:-4] + np.c_[np.ones(len(q)), q] @ s.w[-4:]
        return o


def surf(b, xy, side=0):      # front surface point of a mesh at (x, y)
    o = np.c_[xy, np.full(len(xy), 1.)]; t, _, _ = b.ray(o, [0, 0, -1]); return np.c_[xy, 1. - t]


def lid_pts(sd):
    """old rim point -> new rim point, same share of the way along the lid"""
    L_ = LID[sd]; out = []
    for old, new in ((OLD_UP, L_["up"]), (OLD_LO, L_["lo"])):
        n = np.array(new); u = (n[:, 0] - n[0, 0]) / (n[-1, 0] - n[0, 0]); f = PchipInterpolator(u, n[:, 1])
        for x, y in old:
            t = (x - .0556) / (.0205 - .0556); out.append(((sd * x, y), (n[0, 0] + t * (n[-1, 0] - n[0, 0]), float(f(t)))))
    return out


def heal(head, comp):
    """The old face shapes left the very middle of the lips behind (a spike when he opened his mouth), and the tongue and lower teeth never moved."""
    P, F, sk = head["P"], head["F"], comp == 0; wl, n = weld(P); mid = np.zeros(n, bool); mid[wl[sk & (np.abs(P[:, 0]) < np.where((P[:, 1] > 1.575) & (P[:, 1] < 1.606), .0135, .0042)) & (P[:, 2] > .05) & (P[:, 1] < 1.76)]] = True
    f = wl[F[comp[F[:, 0]] == 0]]; e = np.unique(np.sort(np.r_[f[:, :2], f[:, 1:], f[:, ::2]], 1), axis=0); e = np.r_[e, e[:, ::-1]]; e = e[mid[e[:, 0]]]; cnt = np.bincount(e[:, 0], minlength=n)[:, None]; first = np.zeros(n, int); first[wl] = np.arange(len(P)); out = {}
    lip = sk & (np.abs(np.abs(P[:, 0]) - .009) < .003) & (P[:, 1] > 1.588) & (P[:, 1] < 1.5945) & (P[:, 2] > .17); full = head["S"]["jawOpen"][lip][:, 1].mean(); hinge = np.array([0, 1.632, .03])
    for k, d in head["S"].items():
        x = d[first].copy(); x[mid] = 0
        for _ in range(400):
            a = np.zeros((n, 3)); np.add.at(a, e[:, 0], x[e[:, 1]]); x[mid] = (a / np.maximum(cnt, 1))[mid]
        x[mid, 0] *= np.clip(np.abs(P[first][mid, 0]) / .0042, 0, 1); y = np.where(sk[:, None], x[wl], d); o = np.clip(d[lip][:, 1].mean() / full, 0, 1.2) if k != "fat_face" else 0
        for part, a, b in ((3, .84, 1.08), (5, .74, .95)):      # they ride with the lower lip, a little less far
            i = comp == part; r = P[i] - hinge; t = .10 * o; dy, dz = (d[lip][:, 1].mean() * a, d[lip][:, 2].mean() * b) if o > .02 else (0, 0); y[i] = np.c_[np.zeros(len(r)), dy - r[:, 2] * t + .13 * t, dz + r[:, 1] * t]
        out[k] = y
    h = dict(head); h["S"] = out; return h


def build(head, comp, m_new, fl):
    """head: old Head mesh dict, comp: part number of each vertex. Returns the reshaped head, eyeball data and the warp."""
    head = heal(head, comp); P = head["P"]; skin = head["F"][comp[head["F"][:, 0]] == 0]; b = Bvh(P, skin); z_iris = float(np.mean([at(fl, "z", IRIS[k]) for k in IRIS])); Tz = lambda z: .1700 + (z - z_iris) * S
    depth = lambda xy: Tz(at(fl, "z", xy)); src, dst = [], []
    ec = {k: np.r_[T2(IRIS[k]), EYE[k][2] - .0005] for k in EYE}      # new eyeball centres
    for k in (-1, 1):      # the lids move with the eyeball
        pr = lid_pts(k) + [((k * .0152, 1.6838), LID[k]["tip"])]; q = np.array([a for a, _ in pr]); d = T2([c for _, c in pr])
        r = .0236; a = np.array([[x, y, EYE[k][2] + np.sqrt(max(r * r - (x - EYE[k][0]) ** 2 - (y - EYE[k][1]) ** 2, 1e-6))] for x, y in q]); a[-1, 2] = surf(b, q[-1:])[0, 2]
        rn = np.array([[x, y, ec[k][2] + np.sqrt(max(r * r - (x - ec[k][0]) ** 2 - (y - ec[k][1]) ** 2, 1e-6))] for x, y in d]); rn[-1, 2] = a[-1, 2] + (rn[-3, 2] - a[-3, 2]) * .5
        src += list(a); dst += list(rn)
    q = np.array([a for a, _ in PAIRS]); n = np.array([c for _, c in PAIRS]); a = surf(b, q)
    a[:11, 2] = np.maximum(surf(b, q[:11] + [0, .0022])[:, 2], surf(b, q[:11] - [0, .0022])[:, 2]) - .001      # not down between the lips
    lip = float(np.mean(depth(n[:11][3:8]) - a[:11, 2][3:8]))
    dz = depth(n) - a[:, 2]; dz[:21] = lip; dz[27:36] = np.clip(dz[27:36], -.012, .012); src += list(a); dst += list(np.c_[T2(n), a[:, 2] + dz])
    # jaw line: the old head's widest front-visible point at the matching height
    zc = P[np.unique(skin)]
    for x, y in JAW_NEW:
        yo = np.interp(y, [1.425, 1.483, 1.510], [1.5366, 1.5985, 1.6290]); near = zc[(np.abs(zc[:, 1] - yo) < .004) & (zc[:, 2] > .035)]
        for sd in ((-1, 1) if x else (1,)):
            v = near[np.argmax(near[:, 0] * sd)] if x else near[np.argmax(near[:, 2])]
            if x: src.append(v); dst.append([T2([x * sd - .0002, y])[0], T2([0, y])[1], v[2] - .004])
            else: src.append(v); dst.append([v[0], T2([0, y])[1], v[2] + (depth(np.array([[0, y + .004]]))[0] - v[2]) * .6])
    # the skull, ears, nape and neck stay (ears a touch lower and further back, as on the new head)
    for x, y, z, d in ((0, 1.825, .05, (0, 0, 0)), (0, 1.79, .13, (0, 0, .002)), (.07, 1.78, .08, (0, 0, 0)), (-.07, 1.78, .08, (0, 0, 0)), (0, 1.76, -.06, (0, 0, 0)), (0, 1.68, -.06, (0, 0, 0)), (.08, 1.72, .02, (0, 0, 0)), (-.08, 1.72, .02, (0, 0, 0)),
                       (.095, 1.676, .046, (0, -.006, -.006)), (-.095, 1.676, .046, (0, -.006, -.006)), (.085, 1.645, .05, (0, -.006, -.006)), (-.085, 1.645, .05, (0, -.006, -.006)), (0, 1.60, -.05, (0, 0, 0)), (.055, 1.56, .0, (0, 0, 0)), (-.055, 1.56, .0, (0, 0, 0)), (0, 1.545, .055, (0, .004, 0))):
        v = zc[np.argmin(np.linalg.norm(zc - [x, y, z], axis=1))]; src.append(v); dst.append(v + d)
    W = Warp(src, dst); ps = {}; Pn = W(P); eye = {}
    for k, c in ((-1, 2), (1, 6)):      # eyeballs stay round
        i = comp == c; eye[k] = i; Pn[i] = (P[i] - EYE[k]) * .975 + ec[k]
    for nme, d in head["S"].items():
        x = W(P + d) - Pn; x[np.linalg.norm(d, axis=1) < 1e-7] = 0; x[eye[-1] | eye[1]] = 0; ps[nme] = x
    # lids lie on the eyeball in the rest face and in every shape
    sk = comp == 0; N0 = head["N"]
    def hug(X):      # the outer skin a little above the inner layer of the lid
        for k in (-1, 1):
            r = X - ec[k]; l = np.linalg.norm(r, axis=1); R = np.where((N0 * (P - EYE[k])).sum(1) > 0, .0237, .0226); f = sk & (l < R) & (r[:, 2] > .006); X[f] = ec[k] + r[f] / l[f, None] * R[f, None]
        return X
    base = hug(Pn.copy()); moved = {q: hug(Pn + x) - base for q, x in ps.items()}
    out = dict(head); out["P"] = base; out["S"] = moved; print("head: %d landmarks, off by at most %.2f mm" % (len(src), 1e3 * np.abs(W(np.array(src)) - np.array(dst)).max()))
    return out, ec, W, Tz


def mould(P, F, use, Q, QF, keep_z, loose, it=8):
    """press skin onto the scan's surface. use: 0..1 how far each point follows; keep_z: 1 = only in depth (face landmarks stay put); loose: goes along with its neighbours (lips, lining of the mouth, lids)"""
    import body as B
    w, n = weld(P); fst = np.zeros(n, int); fst[w[::-1]] = np.arange(len(w))[::-1]; f = w[F]; p = P[fst].astype(np.float64); u, kz, lo_ = use[fst], keep_z[fst][:, None], np.zeros(n, bool); np.logical_or.at(lo_, w, loose); A, d = B.graph(f, n); b = Bvh(Q, QF); tot = np.zeros_like(p)
    for r in range(3):
        nn = normals(p, f); t, ww, dd = b.near(p, nn, .35); hit = b.at(Q, t, ww); free = (hit - p); x, tz, _ = b.ray(np.c_[p[:, :2], np.full(n, 1.)], [0, 0, -1]); dz = np.c_[np.zeros((n, 2)), np.where(x > 0, 1. - x - p[:, 2], 0)]; ok = ((t >= 0) & (dd < .025)) | (kz[:, 0] > .9); D = np.where((np.abs(dz[:, 2:]) < .022) & (x > 0)[:, None], dz, free) * kz + free * (1 - kz); sure = ok & ~lo_ & (u > .5) & (np.linalg.norm(D, axis=1) < .025)
        E = np.where(sure[:, None], D, 0); c = sure.astype(float); m = c.copy()
        for _ in range(300): E = np.where(sure[:, None] | (u < .01)[:, None], D * sure[:, None], (A @ E) / d[:, None])
        E = B.smear(A, d, E, it) * u[:, None]; p += E; tot += E
    return tot[w]


def skirt(h, F0, comp, isl, w, lower, down=.010, inward=.0015):
    """the lower edge of the head goes on a little way behind the neck: no crack can open there"""
    import body as B
    f = w[F0]; e = np.r_[f[:, :2], f[:, 1:], f[:, [2, 0]]]; o = np.r_[F0[:, :2], F0[:, 1:], F0[:, [2, 0]]]; u, i, c = np.unique(np.sort(e, 1), axis=0, return_inverse=True, return_counts=True); b = o[c[i.ravel()] == 1]; P = h["P"]; r = {tuple(x) for x in lower} | {tuple(x[::-1]) for x in lower}; b = np.array([x for x in b if tuple(w[x]) in r]); v = np.unique(b); k = len(P); m = {x: k + j for j, x in enumerate(v)}; out = dict(h)
    for q in ("P", "N", "UV", "uv2", "W"):
        if q in h: out[q] = np.concatenate([h[q], h[q][v]])
    out["P"][k:] += np.array([0, -down, 0]) - h["N"][v] * inward; out["S"] = {q: np.concatenate([d, d[v]]) for q, d in h["S"].items()}; t = [[p, m[p], m[q]] for p, q in b] + [[p, m[q], q] for p, q in b]; out["F"] = np.concatenate([h["F"], np.array(t, np.int32)]); out["hem"] = v; print("head skirt: %d edges" % len(b)); return out, np.r_[comp, comp[v]], np.r_[isl, isl[v]]


def ear(P, up=1.13, back=1.72, out=1.38, tilt=.20):
    """the ears at the size the scan has them; returns the points, and the points with the ears pressed flat (for the hair)"""
    from scipy.interpolate import RBFInterpolator
    from texture import smooth
    Q, W = P.astype(np.float64).copy(), P.astype(np.float64).copy(); c, r = np.array([.034, 1.662]), np.array([.026, .046]); z0, y0 = .051, 1.624
    for s in (-1, 1):
        k = (P[:, 0] * s > .055) & (P[:, 1] > 1.55) & (P[:, 1] < 1.80) & (P[:, 2] > -.09) & (P[:, 2] < .10); i = np.where(k)[0]; zy = Q[i][:, [2, 1]]; x = Q[i, 0] * s; e = np.linalg.norm((zy - c) / r, axis=1); ring = np.where(e > 1.12)[0]; ring = ring[:: max(1, len(ring) // 700)]
        wall = RBFInterpolator(zy[ring], x[ring], smoothing=1e-5, kernel="thin_plate_spline", neighbors=80); w = smooth(3.1, 1.0, e); w0 = wall(zy); d = np.c_[(zy[:, 0] - z0) * (back - 1) - tilt * (zy[:, 1] - y0), (zy[:, 1] - y0) * (up - 1)]; n = zy + d * w[:, None]; off = x - w0; near = smooth(1.35, 1.10, e)
        w1 = wall(n); Q[i, 0] = s * np.where(w > 0, w1 + off * (1 + (out - 1) * near), x); Q[i, 1], Q[i, 2] = n[:, 1], n[:, 0]; W[i] = Q[i]; W[i, 0] = s * np.where(w > 0, w1 + off * (1 - near), x); k_ = e < 1; print("ear %+d: z %.3f..%.3f y %.3f..%.3f out %.3f" % (s, n[k_ & (off > .006), 0].min(), n[k_ & (off > .006), 0].max(), n[k_ & (off > .006), 1].min(), n[k_ & (off > .006), 1].max(), np.abs(Q[i, 0]).max()))
    return Q.astype(np.float32), W.astype(np.float32)


def slit(P, F):
    """the old head is finer in places, and there extra points sit on the middle of a longer edge without being joined to it: (point, a, b) for each, and the edges of the true lower rim"""
    w, n = weld(P); fst = np.zeros(n, int); fst[w[::-1]] = np.arange(len(w))[::-1]; f = w[F]; e, c = np.unique(np.sort(np.r_[f[:, :2], f[:, 1:], f[:, [2, 0]]], 1), axis=0, return_counts=True); e = e[c == 1]; Q = P[fst].astype(np.float64); nb = {}
    for a, b in e: nb.setdefault(a, set()).add(b); nb.setdefault(b, set()).add(a)
    j = [(v, a, b) for a, b in e for v in nb[a] & nb[b] if np.linalg.norm(Q[v] - (Q[a] + Q[b]) / 2) < 3e-4]; done = {tuple(sorted(x)) for v, a, b in j for x in ((a, b), (a, v), (b, v))}; return w, fst, np.array(j), np.array([x for x in map(tuple, e) if x not in done])


def stitch(X, s, rounds=4):      # keeps those points on their edges; X: points, normals or shape moves per vertex
    w, fst, j, _ = s; Q = X[fst].astype(np.float64)
    for _ in range(rounds): Q[j[:, 0]] = .5 * (Q[j[:, 1]] + Q[j[:, 2]])
    k = np.isin(w, j[:, 0]); X = X.copy(); X[k] = Q[w[k]]; return X


def ease(P, F, ec, turns=14):      # the crease between the eye's inner corner and the nose, smoothed out
    import body as B
    from texture import smooth
    w, n = weld(P); fst = np.zeros(n, int); fst[w[::-1]] = np.arange(len(w))[::-1]; A, d = B.graph(w[F], n); Q = P[fst].astype(np.float64); k = np.zeros(n)
    for s in (-1, 1): l = np.linalg.norm(Q - ec[s], axis=1); k = np.maximum(k, smooth(.012, .005, np.hypot(Q[:, 0] - s * .0185, (Q[:, 1] - 1.679) * .7)) * smooth(.0232, .0246, l) * (Q[:, 2] > .08) * (np.asarray(A.sum(1)).ravel() > 0))
    for _ in range(turns): Q += ((A @ Q) / np.maximum(d, 1)[:, None] - Q) * k[:, None] * .7
    print("inner corners eased by %.1f mm at most" % (1000 * np.linalg.norm(Q - P[fst], axis=1).max())); return Q[w].astype(np.float32)


def unfold(P, F, ec, rounds=40):
    """places where the skin was pushed over itself (temples, back of the head, corners of the jaw) drawn smooth; ears, lips, nostrils and lids are folded by nature and stay"""
    import body as B
    w, n = weld(P); fst = np.zeros(n, int); fst[w[::-1]] = np.arange(len(w))[::-1]; f = w[F]; f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]; A, d = B.graph(f, n); d = np.maximum(d, 1); Q = P[fst].astype(np.float64); O = Q.copy(); x, y, z = np.abs(Q[:, 0]), Q[:, 1], Q[:, 2]
    own = ((x > .080) & (z < .080) & (y > 1.605) & (y < 1.735)) | ((np.hypot(Q[:, 0] / .05, (y - 1.604) / .02) < 1.25) & (z > .1)) | (np.minimum(*[np.linalg.norm(Q - ec[k], axis=1) for k in ec]) < .030) | ((x < .03) & (z > .15) & (y > 1.61) & (y < 1.67)); edge = np.zeros(n, bool); e, c = np.unique(np.sort(np.r_[f[:, :2], f[:, 1:], f[:, [2, 0]]], 1), axis=0, return_counts=True); edge[e[c == 1].ravel()] = True; can = ~own & ~edge
    for r in range(rounds):
        s = B.smear(A, d, corners(Q, f, np.arange(n)).astype(float), 10); q = np.cross(Q[f[:, 1]] - Q[f[:, 0]], Q[f[:, 2]] - Q[f[:, 0]]); q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-20); s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9); b = ((s[f] * q[:, None]).sum(2).mean(1) < .12) & can[f].all(1)
        if r == 0: first = b.sum()
        if not b.any(): break
        k = np.zeros(n); k[f[b].ravel()] = 1; k = np.minimum(1, 2.2 * B.smear(A, d, k, 3)) * can
        for _ in range(10): Q += ((A @ Q) / d[:, None] - Q) * k[:, None] * .8
    print("folded faces %d -> %d, moved %.1f mm at most" % (first, b.sum(), 1000 * np.linalg.norm(Q - O, axis=1).max())); return Q[w].astype(np.float32)


def bite(h, comp):      # lower teeth and tongue sit right behind the lower lip in every shape, the upper teeth show under the upper lip
    P, S_ = h["P"], h["S"]; j = S_["jawOpen"]; lip = (comp == 0) & (np.abs(P[:, 0]) < .012) & (P[:, 1] > 1.5995) & (P[:, 1] < 1.606) & (P[:, 2] > .165) & (j[:, 1] < -.018); full = j[lip].mean(0); print("lower lip's edge drops %.1f back %.1f mm (%d points)" % (*(-1000 * full[1:]), lip.sum())); h["S"] = {}; P[comp == 5] += np.array([0, -.003, -.020], P.dtype)
    for k, d in S_.items():
        d = d.copy(); m = d[lip].mean(0) if k != "fat_face" else np.zeros(3); o = np.clip(m[1] / full[1], 0, 1.2); hinge = np.array([0, 1.640, .04])
        for part, a, b in ((3, .76, 1.60), (5, .84, 1.0)): i = comp == part; r = P[i] - hinge; t = .10 * o; d[i] = np.c_[-(.32 if part == 3 else .10) * o * P[i][:, 0], (m[1] * a if o > 0 else 0) - (r[:, 2] - .10) * t, (m[2] * b if o > 0 else 0) + (r[:, 1] + .04) * t]
        d[comp == 5, 2] += .012 * min(1, o * 1.6); d[comp == 4] = [0, -.0065 * min(1, o * 1.6), .0015 * min(1, o * 1.6)]; h["S"][k] = d.astype(np.float32)
    return h

"""Pulls the base head onto the points traced from the user's picture:  python3 fit.py  ->  man_fit.npz (used by man_shape.Warp).
First a very smooth warp of space brings everything near, then the skin itself is solved: whole curves (lids, lips, nostrils, brow, outline) go to their
traced places and every vertex between them bends as little as it can."""
import os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd, sparse as sp
from scipy.sparse.linalg import spsolve
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import man_shape as ms, mh, trace as tr
MID = [244, 234, 227, 136, 5063, 5134, 302, 317, 5342, 455, 523, 496, 5337, 724, 733, 5211, 5296, 747, 783, 787, 791]      # the base mesh's midline, matching tr.PROF
curve = lambda pts, x: np.interp(x, *np.array(sorted((p[0], p[1]) for p in pts), float).T)


def raster(P, T, k, box):
    """orthographic id map; P columns = (x px, y px, depth: smaller is nearer)"""
    x0, y0, x1, y1 = box; W, H = int((x1 - x0) * k), int((y1 - y0) * k); Z = np.full((H, W), 9e9); I = -np.ones((H, W), int); q = (P[:, :2] - [x0, y0]) * k
    for t, (a, b, c) in enumerate(T):
        A, B, C = q[a], q[b], q[c]; lo = np.maximum(np.floor(np.minimum(np.minimum(A, B), C)).astype(int), 0); hi = np.minimum(np.ceil(np.maximum(np.maximum(A, B), C)).astype(int) + 1, [W, H])
        if (hi <= lo).any(): continue
        d = (B[0] - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (B[1] - A[1])
        if abs(d) < 1e-9: continue
        X, Y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5); u = ((X - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (Y - A[1])) / d; v = ((B[0] - A[0]) * (Y - A[1]) - (X - A[0]) * (B[1] - A[1])) / d; m = (u >= 0) & (v >= 0) & (u + v <= 1); z = P[a, 2] * (1 - u - v) + P[b, 2] * u + P[c, 2] * v; s = (slice(lo[1], hi[1]), slice(lo[0], hi[0])); m &= z < Z[s]; Z[s] = np.where(m, z, Z[s]); I[s] = np.where(m, t, I[s])
    return I, Z


class Face:
    """which vertices of the base mesh are the lids, the lips, the ears - found once on the resting base"""
    def __init__(s):
        V, VT, F, FT, G = mh.load_base(); s.F, s.G = F, G; s.S0 = ms.shaped(V); s.bd = bd = np.unique(F[G == "body"]); s.S0[:, 2] -= s.S0[bd][:, 2].min(); s.base = S = ms.Warp(s.S0, F, G, fit=False)(s.S0); n = len(V); isb = np.isin(np.arange(n), bd)
        tri = lambda f: np.vstack([f[:, [0, 1, 2]], f[:, [0, 2, 3]]]); s.head = lambda g: tri(F[G == g][(S[F[G == g]][:, :, 2] > 1.45).all(1)]); s.TB = s.head("body"); s.TE = np.vstack([s.head("helper-l-eye"), s.head("helper-r-eye")]); uvv = np.zeros((n, 2)); uvv[F.ravel()] = VT[FT.ravel()]
        def mask(f): im = np.asarray(Image.open(mh.DATA + "/textures/" + f).convert("L"), np.float32) / 255; v = nd.map_coordinates(im, [(1 - uvv[:, 1]) * (im.shape[0] - 1), uvv[:, 0] * (im.shape[1] - 1)], order=1); v[~isb] = 0; return v
        s.lip, e = mask("mpfb_lips.jpg"), mask("mpfb_ears.jpg"); s.ear = {sx: bd[(e[bd] > .5) & (S[bd][:, 0] * sx > .03) & (S[bd][:, 2] > 1.5)] for sx in (1, -1)}; s.ears = np.concatenate([s.ear[1], s.ear[-1]]); s.isb = isb
        k = bd[S[bd][:, 2] > 1.4]; from_ = S[k]; from scipy.spatial import cKDTree; _, i = cKDTree(from_).query(from_ * [-1, 1, 1]); s.twin = dict(zip(k, k[i]))
        q = bd[(s.lip[bd] > .15) & (S[bd][:, 0] > 0)]; s.cor = q[np.argmax(S[q][:, 0] - 1.5 * np.abs(S[q][:, 2] - S[523, 2] + .002) - .3 * np.maximum(S[q][:, 1] - S[455, 1] - .021, 0))]
        # left eye: skin points on the edge of what can be seen of the eyeball
        P = np.stack([S[:, 0], -S[:, 2], S[:, 1]], 1) * 1e3; e = S[np.unique(F[G == "helper-l-eye"])]; s.eye0 = e.mean(0); s.er = np.ptp(e[:, 0]) / 2; c = np.array([s.eye0[0], -s.eye0[2]]) * 1e3; box = (c[0] - 24, c[1] - 16, c[0] + 24, c[1] + 16); I, _ = raster(P, np.vstack([s.TB, s.TE]), 10, box); vis = I >= len(s.TB); lab, m = nd.label(vis); vis = lab == np.argmax(np.bincount(lab.ravel())[1:]) + 1; yy, xx = np.nonzero(vis); dist = nd.distance_transform_edt(~vis) / 10
        near = bd[np.linalg.norm(S[bd] - s.eye0, axis=1) < s.er * 1.6]; q = ((P[near][:, :2] - box[:2]) * 10).astype(int); ok = (q[:, 0] >= 0) & (q[:, 0] < vis.shape[1]) & (q[:, 1] >= 0) & (q[:, 1] < vis.shape[0]); near, q = near[ok], q[ok]; d = dist[q[:, 1], q[:, 0]]; r = np.linalg.norm(S[near] - s.eye0, axis=1); s.rim = near[(d < 1.0) & (r < s.er * 1.14) & (r > s.er * .995) & (S[near][:, 1] < s.eye0[1])]
        UPC, LOC, PINK = [11487, 6847, 6886, 6844], [11488, 11489, 6856, 6837], [7767, 7768, 7769, 7770, 7771, 7772, 13360, 13361, 13363, 13364, 13365, 6850, 6853]      # lid edges beside the pink inner corner
        s.rim = np.unique(np.r_[s.rim[(S[s.rim][:, 0] > S[6844, 0]) & ~np.isin(s.rim, PINK)], UPC, LOC, [11486, 11490, 11485, 11482]]); x = S[s.rim][:, 0]; s.xin, s.xout = S[UPC[0], 0], (xx.max() / 10 + box[0]) / 1e3
        def edge(C, h): a = np.array([(v / 10 + box[0], h(yy[xx == v]) / 10 + box[1]) for v in range(xx.min(), xx.max() + 1) if v / 10 + box[0] > S[C[-1], 0] * 1e3 + 1.0]); b = np.array([(S[v, 0] * 1e3, -S[v, 2] * 1e3) for v in C]); q = np.vstack([b, a]); return q[:, 0], nd.gaussian_filter1d(q[:, 1], 1.5)
        g = (x - s.xin) / (s.xout - s.xin); s.rimf = np.clip(g, 0, 1); X = np.clip(x, s.xin, s.xout) * 1e3; t, l = np.interp(X, *edge(UPC, np.min)), np.interp(X, *edge(LOC, np.max)); z = -S[s.rim][:, 2] * 1e3; s.rimup = z < (t + l) / 2
        s.rimdz = np.clip(np.where(s.rimup, t - z, l - z) / 1e3, -.0012, .0012); s.rimdx = np.clip((g - s.rimf) * (s.xout - s.xin), -.0012, .0012); s.rimr = np.clip(np.linalg.norm(S[s.rim] - s.eye0, axis=1) / s.er - 1, .0, .11); seen = np.zeros(n, bool); J, _ = raster(P, np.vstack([s.TB, s.TE]), 10, (c[0] - 34, c[1] - 26, c[0] + 34, c[1] + 26)); seen[s.TB[np.unique(J[(J >= 0) & (J < len(s.TB))])]] = True; s.pouch = np.setdiff1d(near[(r < s.er * 1.02) & ~seen[near]], np.r_[s.rim, PINK]); s.skin = np.setdiff1d(bd[(np.linalg.norm(S[bd] - s.eye0, axis=1) < s.er * 1.9) & seen[bd]], np.r_[s.rim, PINK])
        sn = np.zeros(n, bool); T = np.vstack([s.TB, s.TE])
        for d in DIRS: I = look(S, T, d, 2.5)[0]; sn[s.TB[np.unique(I[(I >= 0) & (I < len(s.TB))])]] = True
        s.hid = isb & ~sn & (S[:, 2] > 1.53); s.hid[s.ears] = False; s.hid[s.rim] = False; s.gap = {}; print("hidden points", int(s.hid.sum()))
        nb, fs = {}, {}
        for q in F[G == "body"]:
            if S[q][:, 2].min() > 1.5: [nb.setdefault(q[i], set()).update((q[i - 1], q[(i + 1) % 4])) for i in range(4)]; [fs.setdefault(v, []).append(set(q)) for v in q]
        def row(a, b, far):                                                                      # follow a row of the grid from a through b while it stays above the eye
            o = [a, b]
            while len(o) < 40:
                n_ = [v for v in nb[o[-1]] if not any(v in q and o[-2] in q for q in fs[o[-1]])]
                if len(nb[o[-1]]) != 4 or len(n_) != 1 or not far(n_[0]): break
                o.append(n_[0])
            return o
        up_ = lambda v: S[v, 2] > S[6802, 2] - .0005 + (S[11487, 2] - S[6802, 2]) * np.clip((s.xout - S[v, 0]) / (s.xout - s.xin), 0, 1); loop = lambda a, b: np.array(row(b, a, up_)[:1:-1] + [a, b][:0] + row(a, b, up_))
        s.fold, s.over = loop(6792, 6795), loop(11494, 11516); s.fold, s.over = [q[np.argsort(S[q][:, 0])] for q in (np.unique(s.fold), np.unique(s.over))]; print("fold rows", s.fold, s.over)
        print("rim points", len(s.rim), "upper", int(s.rimup.sum()), "corner", s.cor, "ear", len(s.ear[1]), "lip", int((s.lip > .5).sum()))


DIRS = [np.array(d, float) for d in ((0, 1, 0), (1, 0, 0), (-1, 0, 0), (.7, .7, 0), (-.7, .7, 0), (0, .7, .7), (0, .7, -.7), (.6, .5, .6), (-.6, .5, .6), (.6, .5, -.6), (-.6, .5, -.6), (0, -1, 0), (0, 0, -1))]      # viewing directions


def look(S, T, d, k=1.6):
    """what is seen of T along d, k px per mm -> id map, depth map, projected points (mm)"""
    d = d / np.linalg.norm(d); u = np.cross(d, [0, 0, 1.]) if abs(d[2]) < .99 else np.array([1., 0, 0]); u /= np.linalg.norm(u); v = np.cross(d, u); P = S @ np.stack([u, v, d], 1) * 1e3; q = P[np.unique(T)]; lo, hi = q[:, :2].min(0) - 1, q[:, :2].max(0) + 1; I, Z = raster(P, T, k, (*lo, *hi)); return I, Z, P, lo, d


def inside_out(S, f, skip=()):
    """pixels where the wrong side of the skin can be seen"""
    T = np.vstack([f.TB, f.TE]); n = np.cross(S[T[:, 1]] - S[T[:, 0]], S[T[:, 2]] - S[T[:, 0]]); o = []
    for d in DIRS[:5]:
        I, Z, P, lo, d = look(S, T, d); b = (I >= 0) & (I < len(f.TB)); w = b & ((n @ d)[np.maximum(I, 0)] > 0); w &= S[T[np.maximum(I, 0), 0], 2] > 1.50; o.append(int(w.sum()))
    f.wrong = I, w, T, lo; return o


def tuck(S, f, final=False):
    """places for the hidden skin (inside of mouth, nose, lids) that came too near the outer skin -> {vertex: point}"""
    o = {}; T = f.TB[~f.hid[f.TB].any(1)]; h = f.bd[f.hid[f.bd]]
    for j, d in enumerate((DIRS[0], DIRS[1], DIRS[2])):
        for P3, base in ((f.base, True), (S, False)):
            if base and j in f.gap: continue
            I, Z, P, lo, d_ = look(P3, T, d, 2); q = ((P[h][:, :2] - lo) * 2).astype(int); ok = (q >= 0).all(1) & (q[:, 0] < Z.shape[1]) & (q[:, 1] < Z.shape[0]); g = np.full(len(h), 99.); g[ok] = P[h[ok], 2] - Z[q[ok, 1], q[ok, 0]]; g[g < -900] = 99
            if base: f.gap[j] = np.where(g < 0, 99., g); continue
            need = np.where(f.gap[j] > 90, -99, np.minimum(f.gap[j] * .9, 4.)); m = (g < need) & (g > -12)
            for i, a in zip(h[m], (need - g)[m]): o[i] = o.get(i, S[i]) + d_ * (a + (0 if final else .3)) * 1e-3
    return o


def ballpos(): x, y, f, r = tr.BALL; return np.array([x * tr.PX, tr.py(f) + r, tr.fz(y)]), r


def targets(f, S, fine):
    """-> list of (vertex, x, y, z, weight); None leaves a direction free. Left side only, mirrored by the caller."""
    o = []; bd = f.bd; add = lambda i, x=None, y=None, z=None, w=1.0: o.append((int(i), x, y, z, w)); px = tr.PX
    for i, (a, b) in zip(MID, tr.PROF): add(i, 0., tr.py(a), tr.fz(b - tr.DY))
    c, r = ballpos(); up, lo = [np.array(sorted(q)) for q in (tr.LID_UP, tr.LID_LO)]; d0, d1 = up[0, 0], up[-1, 0]
    for i, k, u, dx, dz, rr in zip(f.rim, f.rimf, f.rimup, f.rimdx, f.rimdz, f.rimr):              # lids lie on the eyeball and keep their thickness
        d = d0 + (d1 - d0) * k; y = np.interp(d, up[:, 0], up[:, 1]) if u else np.interp(d, lo[:, 0], lo[:, 1]); x, z = d * px + dx, tr.fz(y) + dz; R = r + .0006 + (.0030 if u else .0010) * np.sin(np.pi * np.clip(k, 0, 1)) ** .7 + rr * .7 * r + .0030 * np.clip(1 - k / .25, 0, 1) ** 1.5; h = R * R - (x - c[0]) ** 2 - (z - c[2]) ** 2; w_ = np.clip((k - .82) / .18, 0, 1) ** 2; add(i, x, (c[1] - np.sqrt(max(h, 9e-6))) * (1 - w_) + tr.py(tr.CORNER_PX) * w_, z, 1.0 if fine else .3)
    if fine:                                                                                     # the fold: one row of points tucked in along it, the next row hangs over it
        cr = np.array(tr.CREASE, float); B = f.base
        for row, dy, over in ((f.fold, -1.2, .0005), (f.over, .5, .0013)):
            u_ = (B[row][:, 0] - B[row[0], 0]) / (B[row[-1], 0] - B[row[0], 0])
            for i, k in zip(row, u_):
                if k > .90: continue
                d = cr[0, 0] + (cr[-1, 0] - cr[0, 0]) * k; e = np.sin(np.pi * np.clip(k, .06, .94)) ** .5; x, z = d * px, tr.fz(np.interp(d, cr[:, 0], cr[:, 1]) + dy * e); R = r + .0027 + .0012 * e + over * e + .003 * np.clip(1 - k / .25, 0, 1) ** 1.5; h = R * R - (x - c[0]) ** 2 - (z - c[2]) ** 2; w_ = np.clip((k - .82) / .18, 0, 1) ** 2; add(i, x, (c[1] - np.sqrt(max(h, 9e-6))) * (1 - w_) + tr.py(tr.CORNER_PX) * w_, z, 1.)
    for v in (7767, 7768, 7769, 7770, 7771, 7772): add(v, 43.5 * px, tr.py(279), None, .8)          # pink inner corner: ends behind the eyeball
    for v in (13360, 13361, 13363, 13364, 13365): add(v, 40.5 * px, tr.py(271), None, .5)
    add(f.cor, 61 * px, tr.py(tr.MOUTH_CORNER_Y), tr.fz(514))
    for v, (tx, ty, s_) in list(tr.NOSE.items())[: None if fine else 5]: add(v, tx * px, tr.py(s_), tr.fz(ty), .8)
    for d, h, s_ in tr.BROW_DEPTH:                                                               # brow ridge: only its depth
        k = bd[(np.abs(S[bd][:, 0] - d * px) < .006) & (np.abs(S[bd][:, 2] - tr.fz(h)) < .006) & (S[bd][:, 1] < S[227, 1] + .06)]
        for i in k[np.argsort(np.hypot(S[k][:, 0] - d * px, S[k][:, 2] - tr.fz(h)))[:2]]: add(i, None, tr.py(s_) + .5 * (S[i, 0] / px - d) * px, None, .35)
    side = bd[(S[bd][:, 0] > 0) & ~np.isin(bd, f.ears) & (S[bd][:, 2] > 1.48) & (np.abs(S[bd][:, 0]) < .12)]
    for ty, w in tr.JAW:
        m = side[(np.abs(S[side][:, 2] - tr.fz(ty)) < .005) & (S[side][:, 1] < (-.055 if ty > 560 else .0))]
        if len(m) and S[m][:, 0].max() > .010: add(m[np.argmax(S[m][:, 0])], w * px, None, None, .6)
    for ty, w in tr.NECK: m = side[(np.abs(S[side][:, 2] - tr.fz(ty)) < .006) & (S[side][:, 1] > -.045) & (S[side][:, 1] < .05)]; add(m[np.argmax(S[m][:, 0])], w * px, None, None, .5)
    m = side[np.abs(S[side][:, 2] - tr.fz(290)) < .006]; add(m[np.argmax(S[m][:, 0])], 152 * px, None, None, .5)
    k = f.ear[1]; B = f.base; l, h = B[k].min(0), B[k].max(0); a, b, e, g, reach = tr.EAR; tl, th = np.array([tr.py(a), tr.fz(g - tr.DY)]), np.array([tr.py(b), tr.fz(e - tr.DY)])
    for j in k[:: 1 if fine else 8]: q = tl + (B[j][1:] - l[1:]) / (h[1:] - l[1:]) * (th - tl); add(j, (150 + (reach - 150) * (B[j, 0] - l[0]) / (h[0] - l[0])) * px, q[0], q[1], .5)
    mid = bd[np.abs(S[bd][:, 0]) < 1.5e-3]
    for a, b in tr.SKULL_BACK + tr.NECK_BACK: m = mid[(np.abs(S[mid][:, 2] - tr.fz(b - tr.DY)) < .010) & (S[mid][:, 1] > -.02)]; len(m) and add(m[np.argmax(S[m][:, 1])], 0., tr.py(a), None, .5)
    for a, b in tr.SKULL_TOP: m = mid[(np.abs(S[mid][:, 1] - tr.py(a)) < .014) & (S[mid][:, 2] > 1.7)]; len(m) and add(m[np.argmax(S[m][:, 2])], 0., None, tr.fz(b - tr.DY), .5)
    # lips: the border of the red and the seam, as whole curves
    B = f.base; hw = B[f.cor, 0]; L = bd[(f.lip[bd] > .30) & (B[bd][:, 0] > -1e-4) & (B[bd][:, 1] < B[f.cor, 1] + .004)]; seam = np.interp(B[L][:, 0] / hw, [0, .5, 1], [B[523, 2], B[523, 2], B[f.cor, 2]]); d = np.clip(B[L][:, 0] / hw * 61, 0, 61); D = {k: np.array(v, float) for k, v in tr.LIP_DEPTH.items()}
    if fine:
        for i, d_, sm in zip(L, d, seam):
            red = f.lip[i]
            if i in MID or i == f.cor: continue
            z, y0 = B[i, 2] - sm, B[i, 1]; topz = np.interp(d_, *TOPB(f).T) ; lowz = np.interp(d_, *LOWB(f).T)
            if z > 0: k = z / max(topz, 1e-4); a, b = curve(tr.LIP_MID, d_), curve(tr.LIP_TOP, d_)
            else: k = z / min(lowz, -1e-4); a, b = curve(tr.LIP_MID, d_), curve(tr.LIP_LOW, d_)
            if k <= 1.25: add(i, d_ * px, None, tr.fz(a + (b - a) * k), .6)
            if .75 < k < 1.25: q = D["top" if z > 0 else "low"]; add(i, None, tr.py(np.interp(d_, q[:, 0], q[:, 1])), None, .25)
    return o


def border(f, up):
    """height of the red's edge above the seam along the base lips"""
    if not hasattr(f, "_b"): f._b = {}
    if up not in f._b:
        B = f.base; hw = B[f.cor, 0]; o = []
        for d in np.linspace(0, 58, 14):
            k = f.bd[(np.abs(B[f.bd][:, 0] / hw * 61 - d) < 5) & (f.lip[f.bd] > .5) & (B[f.bd][:, 1] < B[f.cor, 1] + .002)]; s_ = np.interp(d / 61, [0, .5, 1], [B[523, 2], B[523, 2], B[f.cor, 2]]); z = B[k][:, 2] - s_; o.append((d, max(z.max(), .0012) if up else min(z.min(), -.0012)))
        f._b[up] = np.array(o)
    return f._b[up]
TOPB = lambda f: border(f, True); LOWB = lambda f: border(f, False)


def both(f, T): return T + [(f.twin[i], None if x is None else -x, y, z, w) for i, x, y, z, w in T if f.twin[i] != i]


def main():
    f = Face(); S = f.base.copy(); st = []; c, r = ballpos()
    for rnd in range(3):                                                                         # space
        T = both(f, targets(f, S, False)); i = np.array([t[0] for t in T]); src = S[i]; dst = np.array([[src[n, a] if t[1 + a] is None else t[1 + a] for a in range(3)] for n, t in enumerate(T)]); src = np.vstack([src, f.eye0 * 0 + c, c * [-1, 1, 1]]) if rnd else np.vstack([src, f.eye0, f.eye0 * [-1, 1, 1]]); dst = np.vstack([dst, c, c * [-1, 1, 1]]); q = S[f.bd]; q = q[(q[:, 2] > 1.42) & (q[:, 2] < 1.485)][::9]; src, dst = np.vstack([src, q]), np.vstack([dst, q]); key = np.unique(np.round(src / .004), axis=0, return_index=True)[1]; src, dst = src[key], dst[key]; n = len(src); d = dst - src
        K = ms.kernel(src, src); Q = np.hstack([np.ones((n, 1)), src]); w = np.linalg.solve(np.block([[K - np.eye(n) * .010, Q], [Q.T, np.zeros((4, 4))]]), np.vstack([d, np.zeros((4, 3))])); st.append((src, w)); S = S + ms.kernel(S, src) @ w[:n] + w[n] + S @ w[n + 1:]; print("warp", rnd, n, "mean miss before %.1f mm" % (np.linalg.norm(d, axis=1).mean() * 1e3))
    W = S.copy(); E = np.sort(np.stack([f.F[f.G == "body"], np.roll(f.F[f.G == "body"], -1, 1)], -1).reshape(-1, 2), 1); E = np.unique(E, axis=0); E = E[(S[E][:, :, 2] > 1.46).all(1)]; vs = np.unique(E); ix = -np.ones(len(S), int); ix[vs] = range(len(vs)); e = ix[E]; n = len(vs); ln = np.maximum(np.linalg.norm(f.base[E[:, 0]] - f.base[E[:, 1]], axis=1), 4e-4); wt = .004 / ln; A = sp.coo_matrix((np.r_[wt, wt], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr(); dg = np.asarray(A.sum(1)).ravel(); Lp = sp.identity(n) - sp.diags(1 / dg) @ A; M0 = (Lp.T @ Lp).tocsr()
    push = {}; BF = f.F[f.G == "body"]; BF = BF[(W[BF][:, :, 2] > 1.5).all(1)]; quadn = lambda P: np.cross(P[BF[:, 2]] - P[BF[:, 0]], P[BF[:, 3]] - P[BF[:, 1]])
    for rnd in range(9):                                                                         # skin: lids stay outside the eyeball, the pocket behind them inside it; the pushes this needs are spread like every other pull
        if rnd in (3, 6): push = {}
        T = both(f, targets(f, S, True)); D = np.zeros((n, 3)); low = W[vs][:, 2] < 1.478
        for a in range(3):
            C = np.zeros(n); b = np.zeros(n)
            for t in T:
                if t[1 + a] is not None and ix[t[0]] >= 0: C[ix[t[0]]] += t[4] * 2.0; b[ix[t[0]]] += t[4] * 2.0 * (t[1 + a] - W[t[0], a])
            for i, p in push.items(): C[ix[i]] += .5; b[ix[i]] += .5 * (p[a] - W[i, a])
            C[low] += 50; D[:, a] = spsolve((M0 + sp.diags(C + 1e-6)).tocsc(), b)
        S = W.copy(); S[vs] += D; np_ = 0
        for sx in (1, -1):
            o = c * [sx, 1, 1]
            for k, out in ((np.r_[f.rim, f.skin], True), (f.pouch, False)):
                k = k if sx > 0 else np.array([f.twin[a] for a in k]); q = S[k] - o; l = np.linalg.norm(q, axis=1); m = (l < r + .0006) & (q[:, 1] < .002) if out else (l > r - .0008) & (q[:, 1] < 0); p = o + q[m] / l[m][:, None] * (r + .0008 if out else r - .0012); push.update(zip(k[m], p)); np_ += int(m.sum())
                if rnd == 8: S[k[m]] = p
        if rnd in (1, 3, 5, 8): tk = tuck(S, f); push.update({i: p for i, p in tk.items() if ix[i] >= 0}); np_ += len(tk)
        if rnd == 8:
            for _ in range(6):
                tk = tuck(S, f, True)
                for i, p in tk.items(): S[i] = p
        flip = (np.sum(quadn(S) * quadn(W), axis=1) < 0) & ~np.isin(BF, np.r_[f.pouch, [f.twin[a] for a in f.pouch]]).any(1); rnd == 8 and print("pushed", np_, "wrong side seen", inside_out(S, f), "at", sorted(set(f.wrong[2][f.wrong[0][f.wrong[1]]].ravel()))[:40])
        er = [np.linalg.norm([0 if t[1 + a] is None else S[t[0], a] - t[1 + a] for a in range(3)]) * 1e3 for t in T]; print("skin", rnd, len(T), "miss mean %.2f mm, 95%% %.2f, worst %.2f" % (np.mean(er), np.percentile(er, 95), max(er)))
    B = f.base; hw = B[f.cor, 0]; k = f.bd[(f.lip[f.bd] > .3) & (B[f.bd][:, 1] < B[f.cor, 1] + .004) & (np.abs(B[f.bd][:, 0]) < hw * .96)]      # the lips meet: no gap to see through
    d = np.clip(np.abs(B[k][:, 0]) / hw, 0, 1); z = B[k][:, 2] - np.interp(d, [0, .5, 1], [B[523, 2], B[523, 2], B[f.cor, 2]]); m = np.abs(z) < .0022; k, d, z = k[m], d[m], z[m]; near = 1 - np.abs(z) / .0022
    meet = tr.fz(curve(tr.LIP_MID, d * 61)) - np.where(z > 0, .0006, -.0006); S[k, 2] += (meet - S[k, 2]) * np.clip(near * 1.6, 0, 1); print("seam points", len(k), "upper", int((z > 0).sum()))
    for h in ("helper-upper-teeth", "helper-lower-teeth", "helper-tongue"): k = np.unique(f.F[f.G == h]); m = f.bd[(f.lip[f.bd] > .5)]; S[k] += (S[m] - W[m]).mean(0) * [0, 1, 1]
    for g, sx in (("helper-l-eye", 1), ("helper-r-eye", -1)): k = np.unique(f.F[f.G == g]); q = f.base[k] - f.base[k].mean(0); q /= np.linalg.norm(q, axis=1, keepdims=True); S[k] = c * [sx, 1, 1] + q * r
    np.savez(os.path.join(HERE, "man_fit.npz"), n=len(st), R=S - W, ball=np.r_[c, r], **{"c%d" % i: a for i, (a, b) in enumerate(st)}, **{"w%d" % i: b for i, (a, b) in enumerate(st)}); return f, S


if __name__ == "__main__": main()

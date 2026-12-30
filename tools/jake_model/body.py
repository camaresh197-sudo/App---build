"""The 2-5 Jake's jacket, shirt, jeans and shoes refitted to the old Jake's skeleton. Numbers were read off slices of both models."""
import numpy as np
from scipy.interpolate import PchipInterpolator as Pch
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import coo_matrix
from kit import *
from texture import smooth

Y = Pch([-.05, 0, .095, .20, .45, .685, .84, 1.10, 1.335, 1.42, 1.47, 1.60], [-.05, 0, .098, .222, .534, .800, .955, 1.202, 1.414, 1.512, 1.562, 1.692])      # height: sole, ankle, knee, crotch, hip, shoulder, collar
DZ = Pch([0, .10, .15, .20, .30, .45, .60, .70, .84, 1.0, 1.1, 1.2, 1.335, 1.45, 1.6], [.074, .070, .068, .062, .050, .036, .023, .016, .016, .022, .040, .052, .060, .064, .064])
DX = Pch([0, .10, .20, .30, .45, .60, .70, .80], [.047, .047, .047, .047, .022, .002, 0, 0])
ARM_N = np.array([(.176, 1.382, -.036), (.200, 1.335, -.040), (.255, 1.225, -.044), (.312, 1.114, -.050), (.340, 1.072, -.041), (.365, 1.031, -.031), (.393, .988, -.011), (.422, .946, .009), (.447, .904, .022), (.470, .870, .035), (.50, .83, .05)])
NECK = np.array([(1.345, .036), (1.36, .040), (1.39, .055), (1.41, .061), (1.425, .068), (1.44, .074)]); ZC = np.array([(1.425, .012), (1.43, .008), (1.44, -.006), (1.45, -.017), (1.46, -.031), (1.47, -.046), (1.48, -.060)])


def line(pts, sig=.022, n=800):      # evenly spaced, rounded line; param = length from the second point
    pts = np.asarray(pts, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; t = np.linspace(0, s[-1], n); c = np.stack([np.interp(t, s, pts[:, k]) for k in range(3)], 1); ext = 200; d = t[1]
    a = np.r_[c[:1] + (c[:1] - c[1:2]) * np.arange(ext, 0, -1)[:, None], c, c[-1:] + (c[-1:] - c[-2:-1]) * np.arange(1, ext + 1)[:, None]]; a = gaussian_filter1d(a, sig / d, axis=0); T = np.gradient(a, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); return (np.arange(len(a)) - ext) * d - s[1], a, T


def rot(a, b):      # smallest turn that takes a onto b
    v = np.cross(a, b); c = (a * b).sum(1); K = np.zeros((len(a), 3, 3)); K[:, 0, 1], K[:, 0, 2], K[:, 1, 0], K[:, 1, 2], K[:, 2, 0], K[:, 2, 1] = -v[:, 2], v[:, 1], v[:, 2], -v[:, 0], -v[:, 1], v[:, 0]
    return np.eye(3) + K + (K @ K) / (1 + c)[:, None, None]


def torso(P):
    x, y, z = P.T; s = np.sign(x) * smooth(0, .05, np.abs(x)); th = np.radians(FOOT) * smooth(.40, .06, y); cx, cz = .143, -.060      # the feet turn to point ahead, as his did
    dx, dz = np.abs(x) - cx, z - cz; ax = cx + dx * np.cos(th) - dz * np.sin(th); az = cz + dx * np.sin(th) + dz * np.cos(th); leg = smooth(.72, .60, y); xx = np.where(leg > 0, np.sign(x) * (np.abs(x) * (1 - leg) + ax * leg), x); zz = z * (1 - leg) + az * leg
    return np.c_[xx + s * DX(np.clip(y, 0, .8)), Y(y), zz + DZ(np.clip(y, 0, 1.6))]


FOOT = 20.0


def refit(P, arm_w, jo):
    """arm_w: 0..1 how much each point belongs to a sleeve; jo: old rest joints by name"""
    out = torso(P); tn, Cn, Tn = line(ARM_N)
    for sd, nm in ((1, "l"), (-1, "r")):
        S, E, Wr = jo["upperarm_" + nm], jo["lowerarm_" + nm], jo["hand_" + nm]; up = S + (S - E) / np.linalg.norm(S - E) * .05; end = Wr + (Wr - E) / np.linalg.norm(Wr - E) * .06; to, Co, To = line(np.array([up, S, E, Wr, end]) * [sd, 1, 1])
        i = P[:, 0] * sd > .10; q = P[i] * [sd, 1, 1]; t = np.zeros(len(q))
        for _ in range(6):      # place along the sleeve: the plane square to the line that holds the point
            c = np.stack([np.interp(t, tn, Cn[:, k]) for k in range(3)], 1); T = np.stack([np.interp(t, tn, Tn[:, k]) for k in range(3)], 1); t = np.clip(t + ((q - c) * T).sum(1), tn[0], tn[-1])
        c = np.stack([np.interp(t, tn, Cn[:, k]) for k in range(3)], 1); T = np.stack([np.interp(t, tn, Tn[:, k]) for k in range(3)], 1); T /= np.linalg.norm(T, axis=1, keepdims=True)
        u = np.interp(t, [-.10, 0, .30, .53, .63], [-.10, 0, .249, .490, .590]); co = np.stack([np.interp(u, to, Co[:, k]) for k in range(3)], 1); T2 = np.stack([np.interp(u, to, To[:, k]) for k in range(3)], 1); T2 /= np.linalg.norm(T2, axis=1, keepdims=True)
        a = co + (rot(T, T2) @ (q - c)[..., None])[..., 0]; a *= [sd, 1, 1]; w = (arm_w[i] * smooth(-.02, .09, t))[:, None]; out[i] = out[i] * (1 - w) + a * w
    return out


def graph(F, n):
    e = np.r_[F[:, :2], F[:, 1:], F[:, ::2]]; e = np.unique(np.sort(e, 1), axis=0); A = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr(); d = np.asarray(A.sum(1)).ravel(); return A, np.maximum(d, 1)


def smear(A, d, x, it, lock=None):
    x = x.copy()
    for _ in range(it):
        y = (A @ x) / (d[:, None] if x.ndim > 1 else d); y = .5 * x + .5 * y; x = y if lock is None else np.where(lock if x.ndim == 1 else lock[:, None], x, y)
    return x


def not_body(P):      # his neck and head on the new model: replaced by the working head
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]; front = (y > 1.405) & (y <= 1.43) & (x < np.interp(y, NECK[:, 0], NECK[:, 1])) & (z > -.02); up = (y > 1.43) & (z > np.interp(y, ZC[:, 0], ZC[:, 1])); return front | up | (y > 1.474)


# ---- which cloth, whose weights
JKT, SHIRT, TEE, SKIN, JEAN, SHOE = range(6)
BITES = {1: [(-.343, -.300, 1.110, 1.144)], -1: [(.332, .360, 1.133, 1.158), (.329, .366, 1.100, 1.135), (.365, .391, 1.029, 1.068), (-.293, -.279, 1.133, 1.152), (-.356, -.345, 1.010, 1.034)]}      # wrong paint on the sleeves, front and back view
X0, X1, Y0, Y1, PX = -.56, .56, -.02, 1.52, 1700      # frame of the straight front and back views


def flats(m, tex):
    """the painting seen straight from the front and from behind: colour, depth, normal, seen"""
    from texture import samp
    import cv2
    from scipy.sparse.csgraph import connected_components as cc
    P, F, N, uv = m["P"], m["F"], m["N"], m["UV"]; W, Hh = int((X1 - X0) * PX), int((Y1 - Y0) * PX); o = []; isl = cc(coo_matrix((np.ones(len(F) * 2), (np.r_[F[:, 0], F[:, 1]], np.r_[F[:, 1], F[:, 2]])), (len(P), len(P))), False)[1][F[:, 0]]; crumb = np.bincount(isl)[isl] < 40      # crumbs of the old sheet: painted from the wrong place
    for s in (1, -1):
        q = np.c_[(P[:, 0] - X0) * PX, (Y1 - P[:, 1]) * PX, P[:, 2] * s]; z, i, w = raster(q, F, W, Hh); k = i >= 0; fi = F[i[k]]; ww = w[k][..., None]; c = np.zeros((Hh, W, 3), np.float32); n = np.zeros((Hh, W, 3), np.float32); c[k] = samp(tex, (uv[fi] * ww).sum(1)); n[k] = (N[fi] * ww).sum(1); bad = np.zeros((Hh, W), np.uint8); bad[k] = crumb[i[k]]; bad = cv2.dilate(bad, np.ones((5, 5), np.uint8)) * k; soft = cv2.medianBlur((np.clip(c, 0, 1) * 255).astype(np.uint8), 5).astype(np.float32) / 255
        for x0, x1, y0, y1 in BITES[s]:
            a, b_ = slice(int((Y1 - y1) * PX), int((Y1 - y0) * PX)), slice(int((x0 - X0) * PX), int((x1 - X0) * PX)); r = soft[a, b_]; ref = np.percentile(r.reshape(-1, 3), 70, axis=0); bad[a, b_] |= cv2.dilate((np.abs(r - ref).max(-1) > .10).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bad.dtype)
        c = cv2.inpaint((np.clip(c, 0, 1) * 255).astype(np.uint8), bad.astype(np.uint8), 5, cv2.INPAINT_TELEA).astype(np.float32) / 255; o.append(dict(c=c, bad=bad > 0, z=np.where(k, z, -9).astype(np.float32), n=n, ok=k, s=s))
    return o


def look(v, P, key="c"):      # bilinear lookup of a view at body points
    import cv2
    a = v[key]; n = len(P); r = (n + 4095) // 4096; mx, my = np.zeros((2, r * 4096), np.float32); mx[:n] = (P[:, 0] - X0) * PX - .5; my[:n] = (Y1 - P[:, 1]) * PX - .5; return cv2.remap(a, mx.reshape(r, 4096), my.reshape(r, 4096), cv2.INTER_LINEAR).reshape(r * 4096, *a.shape[2:])[:n]


def seen(v, P, tol=.004): return look(v, P, "z") - P[:, 2] * v["s"] < tol


def materials(P, N, F, views, A, d):
    """one label per welded point"""
    import cv2
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]; n = len(P); vote = np.zeros((n, 6)); f, b = views; mean = {}
    for v in views:
        k = seen(v, P) & (N[:, 2] * v["s"] > .35); c = look(dict(v, c=cv2.GaussianBlur(v["c"], (0, 0), 2)), P); h, s, l = cv2.cvtColor(c[None].astype(np.float32), cv2.COLOR_RGB2HSV)[0].T; low = y < .72; red = ((h > 325) | (h < 9)) & (s > .3); w = np.zeros((n, 6))
        w[:, JEAN] = low & (c[:, 2] > c[:, 0] * .96) & (s > .15) & (y > .075); w[:, SHOE] = low & (y < .14) & ~(w[:, JEAN] > 0); w[:, JEAN] += low & (y > .16); mid = (y > .70) & (x < .125) & (v["s"] > 0)
        w[:, SHIRT] = ~low & red & mid & (y < 1.45); w[:, SKIN] = mid & (y > 1.335) & (h > 9) & (h < 27) & (l > .75) & (s > .25) & (x < .06); w[:, TEE] = mid & (x < .062) & (y > .835) & (y < 1.36) & ~red & (w[:, SKIN] == 0) & (l > .55); w[:, JEAN] += ~low & (y < .84) & mid & (c[:, 2] > c[:, 0] * .96) & (s > .15); w[:, JKT] = ~low & (w[:, 1:].sum(1) == 0) & (l > .2); vote += w * k[:, None]
    # skirt and what is under it
    vote[(y < .70) & (y > .16) & (vote.sum(1) == 0), JEAN] = 1; vote[(y > .86) & (x > .13) & (vote.sum(1) == 0), JKT] = 1
    r = np.c_[P[:, 0], z - .0]; rn = r / np.maximum(np.linalg.norm(r, axis=1, keepdims=True), 1e-6); out = (N[:, ::2] * rn).sum(1); D = np.c_[rn[:, 0], np.zeros(n), rn[:, 1]]; bv = Bvh(P, F); U = D + np.array([0, .9, 0]); U /= np.linalg.norm(U, axis=1, keepdims=True); tr = np.maximum(bv.ray(P + D * .002, D, .09)[0], bv.ray(P + U * .003, U, .09)[0]); under = (y > .70) & (y < .83) & (out > .2) & (tr > 0); wall = (y > .725) & (y < .83) & (out < -.2); vote[under] = np.eye(6)[JEAN] * 4; vote[wall] = np.eye(6)[JKT] * 4
    trench = (y > 1.335) & (y < 1.47) & (z > -.03) & (x < np.interp(y, [1.335, 1.37, 1.41, 1.44], [.060, .066, .074, .060])) & (vote[:, [SHIRT, SKIN, TEE]].sum(1) == 0); vote[trench] = 0; vote[trench & (x > .045), SHIRT] = 1; vote[trench & (x <= .030) & (y > 1.375), SKIN] = 1      # between lapel and neck: shirt collar, then skin
    lock = vote.sum(1) > 0; p = vote / np.maximum(vote.sum(1, keepdims=True), 1); q = p.copy()
    for _ in range(60): q = np.where(lock[:, None], .5 * p + .5 * (A @ q) / d[:, None], (A @ q) / d[:, None])
    for _ in range(6): q = .3 * q + .7 * (A @ q) / d[:, None]
    return q.argmax(1), under, wall


def carry(P, N, mat, old, comps, A, d, smooth_it=8):
    """every point takes the weights of the nearest spot of the old Jake's same garment"""
    B, C, K = (old["mesh"][k][0] for k in ("Body", "Coat", "Acc")); lb, lc, la = comps(B), comps(C), comps(K); src = {JKT: [(C, np.isin(lc, (0, 1, 2, 5, 13, 14)))], SHIRT: [(B, np.isin(lb, (23, 4, 15)))], TEE: [(B, np.isin(lb, (5, 18)))], SKIN: [(B, np.isin(lb, (17, 5, 18)))], JEAN: [(B, lb == 2)], SHOE: [(K, np.isin(la, (56, 57, 168, 169, 170)))]}; W = np.zeros((len(P), B["W"].shape[1]))
    for k, ss in src.items():
        i = mat == k
        if not i.any(): continue
        m, sel = ss[0]; b = Bvh(m["P"], m["F"][sel[m["F"][:, 0]]]); t, w, dd = b.near(P[i], N[i], .25); bad = (t < 0) | (dd > .06)
        if bad.any(): t2, w2, _ = b.near(P[i][bad]); t[bad], w[bad] = t2, w2
        W[i] = b.at(m["W"], t, w)
    W = smear(A, d, W, smooth_it); return W / W.sum(1, keepdims=True)


def unwrap(m, scale, res=2048, pad=5):
    """charts for a cut-down mesh; scale: texel density per face's points (1 = normal)"""
    import xatlas
    P = m["P"].astype(np.float32); at = xatlas.Atlas(); at.add_mesh(P, m["F"].astype(np.uint32), m["N"].astype(np.float32)); co = xatlas.ChartOptions(); co.max_cost = 3.2; co.normal_deviation_weight = 1.4; co.roundness_weight = .05; co.straightness_weight = 4.; co.normal_seam_weight = 1.; co.max_iterations = 2; po = xatlas.PackOptions(); po.padding = pad; po.resolution = res; po.bruteForce = False; po.create_image = False
    at.generate(co, po); vm, f, uv = at[0]; o = {}
    for k, v in m.items():
        if k == "F": o[k] = f.astype(np.int32)
        elif isinstance(v, np.ndarray) and len(v) == len(P): o[k] = v[vm]
        elif k != "S": o[k] = v
    o["S"] = {q: v[vm] for q, v in m.get("S", {}).items()}; o["UV"] = uv.astype(np.float32); return o, at


def rims(F):      # open edges as closed loops of points
    e = np.r_[F[:, :2], F[:, 1:], F[:, [2, 0]]]; k = np.sort(e, 1); u, i, c = np.unique(k, axis=0, return_inverse=True, return_counts=True); b = e[c[i.ravel()] == 1]; nx = {}
    for p, q in b: nx.setdefault(int(p), []).append(int(q))
    out = []
    while nx:
        a = next(iter(nx)); l = [a]; c_ = a
        while c_ in nx:
            q = nx[c_].pop(); 
            if not nx[c_]: del nx[c_]
            if q == a: break
            l.append(q); c_ = q
        if len(l) > 2: out.append(np.array(l))
    return out


def trim(P, F, it=40):      # jagged open edges drawn smooth, the points behind them follow
    P = P.copy(); D = np.zeros_like(P); w = np.zeros(len(P))
    for l in rims(F):
        if len(l) < 12: continue
        q = P[l]
        for _ in range(it): q = .5 * q + .25 * (np.roll(q, 1, 0) + np.roll(q, -1, 0))
        D[l] = q - P[l]; w[l] = 1
    A, d = graph(F, len(P)); lock = w > 0; E = D.copy()
    for _ in range(6): E = np.where(lock[:, None], D, (A @ E) / d[:, None] * .75)
    return P + E


def lining(m, F, rim_pts, reach, off):      # inside faces near an opening, so nobody looks through the cloth
    from scipy.spatial import cKDTree
    d, _ = cKDTree(m["P"][rim_pts]).query(m["P"]); k = (d < reach)[F].all(1); f = F[k]; u, i = np.unique(f, return_inverse=True); q = {a: v[u].copy() for a, v in m.items() if isinstance(v, np.ndarray) and len(v) == len(m["P"])}; nr = np.isin(u, rim_pts); q["P"] = q["P"] - q["N"] * np.where(nr, 0, off)[:, None].astype(np.float32); q["N"] = -q["N"]; q["wall"][:] = 1; q["F"] = i.reshape(-1, 3)[:, ::-1].astype(np.int32); return q


def seat_neck(neck, P, N, F, mat):
    """neck tucked behind the shirt and chest; the chest's open edge laid onto the neck. Returns neck points, body points"""
    b = Bvh(P, F); q = neck["P"].astype(np.float64).copy(); t, w, d = b.near(q); hit, n = b.at(P, t, w), b.at(N, t, w); side = ((q - hit) * n).sum(1); low = smooth(1.535, 1.515, q[:, 1]); push = np.clip(side + .004, 0, .03) * low * (d < .03); q -= n * push[:, None]
    nb = Bvh(q, neck["F"]); X = P.copy(); D = np.zeros_like(X); w_ = np.zeros(len(X), bool)
    for l in rims(F):
        if len(l) < 12 or P[l].mean(0)[1] < 1.35: continue
        f = l[(mat[l] == SKIN) | ((P[l][:, 2] > .03) & (np.abs(P[l][:, 0]) < .055))]; t, w, _ = nb.near(P[f]); g = nb.at(q, t, w); nn = nb.at(normals(q, neck["F"]), t, w); D[f] = g + nn * .0004 - P[f]; l_ = np.linalg.norm(D[f], axis=1); D[f] *= np.minimum(1, .03 / np.maximum(l_, 1e-9))[:, None]; w_[f] = True; print("chest edge moved %.1f mm at most" % (1000 * np.linalg.norm(D[f], axis=1).max()))
    A, d = graph(F, len(P)); E = D.copy()
    for _ in range(14): E = np.where(w_[:, None], D, (A @ E) / d[:, None] * .9)
    return q, X + E

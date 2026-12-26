"""Stage 1: python3 geo.py OUT.npz -> every part: vertices, triangles, uv, bone weights, face shapes, normals."""
import sys, numpy as np
from scipy.spatial import cKDTree
from skimage import measure
from rig import *
rng = np.random.default_rng(5); PARTS = []
def ss(a, b, x): t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def W1(n, b): w = np.zeros((n, NB)); w[:, BI[b]] = 1; return w
def WB(n, d):
    w = np.zeros((n, NB))
    for b, x in d.items(): w[:, BI[b]] += x
    return w / w.sum(1, keepdims=True)
def normals(V, F):
    _, w = np.unique(np.round(V / 2e-5).astype(np.int64), axis=0, return_inverse=True); w = w.ravel(); fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); n = np.zeros((w.max() + 1, 3))
    for k in range(3): np.add.at(n, w[F[:, k]], fn)
    n = n[w]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
def add(mesh, rect, V, F, UV, W, K=None, N=None, cen=None):
    """cen: a centre per vertex; faces are turned to look away from it"""
    V = np.asarray(V, float); F = np.asarray(F, int); a = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1); F = F[a > 1e-11]
    if cen is not None:
        fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); d = (V[F] - np.broadcast_to(cen, V.shape)[F]).mean(1)
        if np.einsum("ij,ij->i", fn, d).sum() < 0: F = F[:, ::-1]
    PARTS.append(dict(mesh=mesh, rect=rect, V=V, F=F, UV=np.asarray(UV, float), W=W, K=K or {}, N=normals(V, F) if N is None else N)); return PARTS[-1]
def gridF(nu, nv):
    i = np.arange(nu * nv).reshape(nu, nv); a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel(); return np.vstack([np.c_[a, b, c], np.c_[a, c, d]])
def gridUV(nu, nv, u=(0, 1), v=(0, 1)): U, Q = np.meshgrid(np.linspace(*u, nu), np.linspace(*v, nv), indexing="ij"); return np.c_[U.ravel(), Q.ravel()]
def spline(P, n):
    from scipy.interpolate import CubicSpline
    P = np.asarray(P, float); t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, :3], axis=0), axis=1))]; return CubicSpline(t / t[-1], P)(np.linspace(0, 1, n))
def sweep(C, rad, ns, up=(0, 0, 1), close=False, shape=None):
    """tube along C; rad = (n,) or (n,2) along (side, up'). -> V, F, UV (u round, v along), centres"""
    C = np.asarray(C, float); n = len(C); T = np.gradient(C, axis=0) if not close else np.roll(C, -1, 0) - np.roll(C, 1, 0); T /= np.linalg.norm(T, axis=1, keepdims=True); rad = np.full(n, float(rad)) if np.ndim(rad) == 0 else np.asarray(rad, float); rad = np.c_[rad, rad] if rad.ndim == 1 else rad
    u = np.array(up, float); U = np.zeros((n, 3))
    for i in range(n): u = u - T[i] * (u @ T[i]); u = u / np.linalg.norm(u); U[i] = u
    S = np.cross(T, U); a = np.linspace(0, 2 * np.pi, ns + 1); ca, sa = np.cos(a), np.sin(a); m = np.ones((n, ns + 1)) if shape is None else shape(a, np.linspace(0, 1, n))
    V = C[:, None] + m[..., None] * (ca[None, :, None] * (S * rad[:, :1])[:, None] + sa[None, :, None] * (U * rad[:, 1:])[:, None]); V[:, -1] = V[:, 0]
    if close: V = np.vstack([V, V[:1]]); C = np.vstack([C, C[:1]]); n += 1
    uv = gridUV(n, ns + 1)[:, ::-1]; return V.reshape(-1, 3), gridF(n, ns + 1), uv, np.repeat(C, ns + 1, 0)
def mir(V): return V * np.array((-1, 1, 1))
MB = np.array([BI[n[:-2] + {".L": ".R", ".R": ".L"}[n[-2:]]] if n[-2:] in (".L", ".R") else BI[n] for n in BN]); swapLR = lambda k: k.replace("Left", "#").replace("Right", "Left").replace("#", "Right")
def both(mesh, rect, V, F, UV, W, K=None, cen=None):
    add(mesh, rect, V, F, UV, W, K, cen=cen); add(mesh, rect, mir(np.asarray(V)), np.asarray(F)[:, ::-1], UV, W[:, MB], {swapLR(k): d * np.array((-1, 1, 1)) for k, d in (K or {}).items()}, cen=None if cen is None else mir(np.broadcast_to(cen, np.shape(V))))

# ================================================================= the rolled tortilla
Y0, Y1, R0 = .425, 2.0, .135
def rad(y): y = np.asarray(y, float); return R0 - .013 * ss(1.72, 2.0, y) - .012 * ss(.80, .42, y) + .0022 * np.sin(y * 9.1 + .7) + .0015 * np.sin(y * 21.3)
def lump(th, y): return .0016 * np.sin(3 * th + 6 * y) + .0011 * np.sin(5 * th - 11 * y + 1) + .0009 * np.sin(9 * th + 17 * y)
def surf(a, y, n=0.0):
    """a = arc length from the front centre at R0"""
    th = np.asarray(a) / R0; r = rad(y) + lump(th, y) + n; return np.stack([r * np.sin(th), np.broadcast_to(y, r.shape) + 0.0, r * np.cos(th)], -1)
SPN = [("hips", .84), ("spine", .97), ("chest", 1.10), ("chest_up", 1.23), ("neck", 1.335), ("head", 1.42)]
def bodyW(y):
    y = np.asarray(y, float).ravel(); w = np.zeros((len(y), NB)); c = [np.ones(len(y))] + [ss(p - .055, p + .055, y) for _, p in SPN[1:]] + [np.zeros(len(y))]
    for k, (n, _) in enumerate(SPN): w[:, BI[n]] = c[k] - c[k + 1]
    t = ss(.80, .64, y); w[:, BI["tail"]] = w[:, BI["hips"]] * t; w[:, BI["hips"]] *= 1 - t; return w
YM, MW, SMC = MOUTH, .056, .011
def warp(a, y): return SMC * ((a / MW) ** 2 - .45) * np.exp(-((y - YM) / .030) ** 2) * ss(2.0, 1.0, np.abs(a) / MW)
# ---- shapes as fields on (arc a, height v above the mouth line, upper?, x-sign) -> d(arc), d(height), d(normal)
def fields(a, v, up):
    up = up.astype(float); dn = 1 - up; X = np.abs(a) / MW; wide = MW * (1 + np.abs(v) / .05); S = np.sqrt(np.clip(1 - (a / wide) ** 2, 0, 1)); gd = ss(-.075, 0, v) * dn; gu = ss(.060, 0, v) * up; near = np.exp(-(v / .022) ** 2); lipz = np.exp(-(v / .013) ** 2)
    c = lambda s, r=.026: np.exp(-(((a - s * MW) / r) ** 2 + (v / r) ** 2)); L, R = ss(-.012, .012, a), ss(.012, -.012, a); z = np.zeros_like(a); y = v + YM; g2 = lambda ca, cy, ra, ry: np.exp(-(((a - ca) / ra) ** 2 + ((y - cy) / ry) ** 2)); K = {}
    K["jawOpen"] = (z, -.003 * S * gd + .003 * S * gu, .001 * near); K["mouthClose"] = (z, .010 * S * gd - .002 * S * gu, z)
    K["mouthFunnel"] = (-.38 * a * near * ss(2.4, 1, X), S * (.013 * gu - .014 * gd), .013 * lipz * ss(1.5, .6, X)); K["mouthPucker"] = (-.55 * a * near * ss(2.4, 1, X), z, .017 * lipz * ss(1.5, .5, X))
    K["mouthRollLower"] = (z, .004 * S * gd, -.007 * lipz * dn * S); K["mouthRollUpper"] = (z, -.004 * S * gu, -.007 * lipz * up * S); K["mouthShrugLower"] = (z, .006 * near * S, .004 * lipz * dn * S); K["mouthShrugUpper"] = (z, .006 * near * S, .003 * lipz * up * S)
    for q, s, M in (("Left", 1, L), ("Right", -1, R)):
        K["mouthSmile" + q] = (.013 * s * c(s), .019 * c(s, .030), .006 * g2(s * .085, YM + .045, .030, .028)); K["mouthFrown" + q] = (.004 * s * c(s), -.017 * c(s, .030), z); K["mouthStretch" + q] = (.017 * s * c(s, .034), -.004 * c(s), z); K["mouthDimple" + q] = (.007 * s * c(s), .002 * c(s), -.006 * c(s, .016))
        K["mouthPress" + q] = (z, M * (.003 * S * gd - .003 * S * gu), -.004 * lipz * S * M); K["mouthLowerDown" + q] = (z, -.015 * S * gd * M, .003 * lipz * dn * S * M); K["mouthUpperUp" + q] = (z, .012 * S * gu * M, .003 * lipz * up * S * M)
        K["cheekSquint" + q] = (z, .006 * g2(s * .098, 1.60, .030, .032), .009 * g2(s * .098, 1.60, .030, .032)); K["noseSneer" + q] = (z, .009 * g2(s * .026, 1.605, .018, .026), .004 * g2(s * .026, 1.605, .018, .022))
        K["browDown" + q] = (-.006 * s * g2(s * .055, 1.775, .035, .025), -.018 * g2(s * .050, 1.775, .040, .028), .004 * g2(s * .045, 1.760, .035, .018)); K["browOuterUp" + q] = (z, .017 * g2(s * .085, 1.778, .030, .030), z)
    K["browInnerUp"] = (z, .017 * g2(0, 1.775, .038, .030), z); return K
def relief(a, y, v, up):
    """rest relief on the front: lips, nose, brow rolls, eye bags"""
    X = np.abs(a) / MW; lip = ss(1.25, .75, X); n = .0075 * lip * np.exp(-(((v - np.where(up, .010, -.011)) / .0085) ** 2)) - .003 * lip * np.exp(-(v / .004) ** 2)
    n = n + .040 * np.exp(-((a / .027) ** 2 + ((y - 1.606) / .025) ** 2) ** 1.25) + .008 * (np.exp(-(((a - .030) / .013) ** 2 + ((y - 1.596) / .013) ** 2)) + np.exp(-(((a + .030) / .013) ** 2 + ((y - 1.596) / .013) ** 2)))
    for s in (1, -1): n = n + .0085 * np.exp(-((np.abs(y - 1.772 + 5.5 * (a - s * .060) ** 2) / .012) ** 2)) * ss(.055, .030, np.abs(a - s * .060)) + .004 * np.exp(-((a - s * .092) / .028) ** 2 - ((y - 1.590) / .024) ** 2)
    return n - .0035 * np.exp(-(((np.abs(a) - .073) / .007) ** 2) - ((y - 1.475) / .028) ** 2)
def axis_list(segs): return np.concatenate([np.arange(a, b - 1e-9, (b - a) / round((b - a) / d)) for a, b, d in segs] + [[segs[-1][1]]])
HALF = np.pi * R0; A = axis_list([(-HALF, -.15, .0170), (-.15, -MW, .0072), (-MW, MW, .0045), (MW, .15, .0072), (.15, HALF, .0170)])
Yl = axis_list([(Y0, 1.33, .0260), (1.33, 1.40, .012), (1.40, YM, .0045), (YM, 1.53, .0045), (1.53, 1.80, .0062), (1.80, Y1, .018)]); iy = int(np.argmin(np.abs(Yl - YM))); Yl[iy] = YM
def skin(a, y, v, up): return surf(a, y + warp(a, y), relief(a, y, v, up))
def deltas(a, v, up, base_n=0.0, scale=1.0):
    y = v + YM; r = relief(a, y, v, up) + base_n; p0 = surf(a, y + warp(a, y), r); return {k: (surf(a + da, y + warp(a, y) + dy, r + dn) - p0) * scale for k, (da, dy, dn) in fields(a, v, up).items()}
g, h = np.meshgrid(A, Yl, indexing="ij"); a, y = g.ravel(), h.ravel(); v = y - YM; nu, nv = len(A), len(Yl); idx = np.arange(nu * nv).reshape(nu, nv); up = v > -1e-9
slit = np.where(np.abs(A) < MW - 1e-6)[0]; lo = np.full(nu, -1); base = nu * nv; lo[slit] = base + np.arange(len(slit)); a = np.r_[a, A[slit]]; y = np.r_[y, np.full(len(slit), YM)]; v = np.r_[v, np.zeros(len(slit))]; up = np.r_[up, np.zeros(len(slit), bool)]
F = gridF(nu, nv); below = (F // nv < 1e9) & np.isin(F, idx[slit, iy]) & (np.min(F % nv, axis=1) < iy)[:, None]; F = F.copy(); F[below] = lo[F[below] // nv]
def jawW(a, v, up):
    wide = MW * (1.05 + np.abs(v) / .05); return np.sqrt(np.clip(1 - (a / wide) ** 2, 0, 1)) * ss(-.085, -.004, v) * (~up)
def headjaw(w, j): w = w * (1 - j)[:, None]; w[:, BI["jaw"]] += j; return w
P0 = skin(a, y, v, up); W0 = headjaw(bodyW(y), jawW(a, v, up)); fade = ss(1.822, 1.800, y) * ss(1.404, 1.418, y) * ss(.143, .130, np.abs(a)); D0 = {k: q * fade[:, None] for k, q in deltas(a, v, up).items()}; UV0 = np.c_[(a / HALF + 1) / 2, (y - Y0) / (Y1 - Y0)]
fn = np.cross(P0[F[:, 1]] - P0[F[:, 0]], P0[F[:, 2]] - P0[F[:, 0]]); c = P0[F].mean(1) * (1, 0, 1)
if np.einsum("ij,ij->i", fn, c).sum() < 0: F = F[:, ::-1]
N0 = normals(P0, F); n1 = np.zeros_like(P0)            # normals must not weld the two lips together
for k in range(3): np.add.at(n1, F[:, k], np.cross(P0[F[:, 1]] - P0[F[:, 0]], P0[F[:, 2]] - P0[F[:, 0]]))
li = np.r_[idx[slit, iy], lo[slit]]; N0[li] = n1[li] / np.linalg.norm(n1[li], axis=1, keepdims=True)
fc = a[F].mean(1), y[F].mean(1); face = (np.abs(fc[0]) < .150) & (fc[1] > 1.40) & (fc[1] < 1.83)
def cut(sel, mesh, K):
    u, inv = np.unique(F[sel], return_inverse=True); add(mesh, "BODY", P0[u], inv.reshape(-1, 3), UV0[u], W0[u], {k: d[u] for k, d in D0.items()} if K else None, N=N0[u])
cut(face, "Taquito_face", True); cut(~face, "Taquito", False)
# mouth bag: rings from the slit inwards
loop = np.r_[idx[slit[0] - 1, iy], idx[slit, iy], idx[slit[-1] + 1, iy], lo[slit][::-1]]; la, lu = a[loop], up[loop]; lu = lu.copy(); lj = jawW(la, np.zeros(len(la)), lu); X = la / MW; rows, wr, kk = [], [], []; base_d = deltas(la, np.zeros(len(la)), lu)
bell = np.sqrt(np.clip(1 - X ** 2, 0, 1))
for dep, op, q in ((0, 0, 1), (.004, .0015, 1), (.010, .004, 1), (.018, .012, .98), (.035, .022, .95), (.055, .026, .90), (.075, .022, .75), (.090, .010, .45), (.094, 0, .05)):
    aa = la * q; yy = YM + warp(aa, np.full(len(aa), YM)) + bell * op * np.where(lu, 1, -1.15); rows.append(surf(aa, yy, relief(la, np.full(len(la), YM), np.zeros(len(la)), lu) - dep)); f = max(0, 1 - dep / .05); kk.append({k: d * f for k, d in base_d.items()}); j = np.maximum(lj, np.where(lu, 0, bell) * min(1, dep / .02)) if dep else lj; wr.append(headjaw(W1(len(la), "head"), j * (1 - .6 * dep / .094)))
nr, nl = len(rows), len(la); V = np.vstack([np.vstack([r, r[:1]]) for r in rows]); W = np.vstack([np.vstack([w, w[:1]]) for w in wr]); K = {k: np.vstack([np.vstack([q[k], q[k][:1]]) for q in kk]) for k in kk[0]}
add("Taquito_face", "mouth", V, gridF(nr, nl + 1), gridUV(nr, nl + 1)[:, ::-1], W, K); p = PARTS[-1]; mid = np.array((0, YM, .06)); d = p["V"][p["F"]].mean(1) - mid
if np.einsum("ij,ij->i", np.cross(p["V"][p["F"][:, 1]] - p["V"][p["F"][:, 0]], p["V"][p["F"][:, 2]] - p["V"][p["F"][:, 0]]), d).sum() > 0: p["F"] = p["F"][:, ::-1]; p["N"] = normals(p["V"], p["F"])
# teeth and tongue
def teeth(up_):
    s = 1 if up_ else -1; n = 7; wd = .0148
    for i in range(n):
        x = (i - (n - 1) / 2) * wd; wdt = wd * .485; hgt = (.0125 if abs(i - 3) < 2 else .0105) * (1 if up_ else .85); u_, q_ = np.meshgrid(np.linspace(0, 2 * np.pi, 9), np.linspace(-np.pi / 2, np.pi / 2, 7), indexing="ij"); sg = lambda t, e: np.sign(t) * np.abs(t) ** e
        px, py, pz = wdt * sg(np.cos(q_), .45) * sg(np.cos(u_), .5), hgt * sg(np.sin(q_), .5), .0052 * sg(np.cos(q_), .5) * sg(np.sin(u_), .6); th = x / .088; cy = YM + s * .0135 + (0 if up_ else -.002)
        C = np.array((.088 * np.sin(th), cy, .024 + .088 * np.cos(th))); V = C + np.stack([px * np.cos(th) + pz * np.sin(th), py, -px * np.sin(th) + pz * np.cos(th)], -1).reshape(-1, 3); add("Taquito_face", "teeth", V, gridF(9, 7), gridUV(9, 7), W1(len(V), "head" if up_ else "jaw"), cen=C)
teeth(True); teeth(False)
C = spline([(0, 1.440, .030), (0, 1.450, .055), (0, 1.4535, .080), (0, 1.4535, .100), (0, 1.452, .108)], 22); t = np.linspace(0, 1, 22); r = np.sqrt(np.clip(1 - np.clip((t - .55) / .45, 0, 1) ** 2, 0, 1)); V, Ft, uv, cen = sweep(C, np.c_[.028 * r + 1e-4, .0085 * r + 1e-4], 20, up=(0, 1, 0), shape=lambda an, tt: 1 - .30 * np.exp(-((an - np.pi / 2) / .28) ** 2)[None] * np.ones((len(tt), 1)))
z = V[:, 2]; add("Taquito_face", "tongue", V, Ft, uv, WB(len(V), {"tongue.1": 1 - ss(.070, .088, z) + 1e-6, "tongue.2": ss(.070, .088, z) * (1 - ss(.094, .106, z)), "tongue.3": ss(.094, .106, z)}), cen=cen)
# loose end of the wrap: a real sheet that runs down the front and round his left side, passing behind the head higher up
nuF, nvF = 22, 60; yy = np.linspace(Y0 + .004, 1.365, nvF); t = np.linspace(0, 1, nuF)
edge = lambda y: .012 + .010 * np.sin((y - .42) * 7.5) - .016 * np.exp(-((y - 1.00) / .10) ** 2) + .175 * ss(1.18, 1.37, y); lift = lambda y: .0065 + .010 * ss(.62, .42, y) + .003 * np.sin(y * 13)
def sheet(off, inner):
    Tt, Yy = np.meshgrid(t, yy, indexing="ij"); e = edge(Yy); s_ = Tt ** 1.5; ar = e + s_ * .20; n = lift(Yy) * (1 - ss(0, .9, Tt)) + .0004 - .0022 * ss(.8, 1, Tt) + off * (1 - ss(.6, 1, Tt)); return ar, Yy, n
arO, Yy, nO = sheet(.0045, 0); arI, _, nI = sheet(0, 1); rows = np.concatenate([surf(arI, Yy, nI)[::-1][-8:], surf(arO - .0015, Yy, (nI + nO) / 2 + .0002)[:1], surf(arO, Yy, nO)], 0); ar2 = np.concatenate([arI[::-1][-8:], arO[:1] - .0015, arO], 0); y2 = np.concatenate([Yy[::-1][-8:], Yy[:1], Yy], 0)
V = rows.reshape(-1, 3); F2 = gridF(rows.shape[0], nvF); fn = np.cross(V[F2[:, 1]] - V[F2[:, 0]], V[F2[:, 2]] - V[F2[:, 0]]); m = F2[:, 0] >= 12 * nvF; F2 = F2[:, ::-1] if np.einsum("ij,ij->i", fn[m], (V[F2[m]].mean(1) * (1, 0, 1))).sum() < 0 else F2
add("Taquito", "BODY", V, F2, np.c_[(ar2.ravel() / HALF + 1) / 2, (y2.ravel() - Y0) / (Y1 - Y0)], bodyW(y2.ravel()))
# ends: the roll (two visible layers) and the filling
def roll(top):
    s = 1 if top else -1; ye = Y1 if top else Y0; n = 84; tn = np.linspace(0, 1.9, n); th = tn * 2 * np.pi; rr = rad(ye) - .0085 - .0125 * tn; w_ = .0050; prof = [(rr, -.11), (rr, -.03), (rr, -.002), (rr - w_ * .3, .003), (rr - w_ * .7, .003), (rr - w_, -.002), (rr - w_, -.03), (rr - w_, -.11)]
    wob = .004 * np.sin(th * 3) + .003 * np.sin(th * 7.3 + 1) + .002 * np.sin(th * 13) - .004 * tn; wob = wob * ss(0, .12, tn); pts = np.stack([np.stack([r * np.sin(th), ye + s * (d + (wob if d > -.05 else 0 * wob)), r * np.cos(th)], -1) for r, d in prof], 1); V = pts.reshape(-1, 3); Fr = gridF(n, len(prof)); cen = np.repeat(np.stack([(rr - w_ / 2) * np.sin(th), np.full(n, ye - s * .05), (rr - w_ / 2) * np.cos(th)], -1), len(prof), 0)
    uv = np.c_[np.repeat(th / (2 * np.pi) % 1 * 0 + tn / 1.9, len(prof)), np.tile(np.linspace(0, 1, len(prof)), n)]; add("Taquito", "wrap", V, Fr, uv, bodyW(V[:, 1]), cen=cen)
    an = np.linspace(-np.pi, np.pi, 73); wv = .0025 * np.sin(5 * an) + .0018 * np.sin(9 * an + 1); rm_ = np.stack([surf(an * R0, np.full(73, ye), o_) + np.stack([0 * an, s * (h_ + wv * k_), 0 * an], -1) for o_, h_, k_ in ((0, 0, 0), (-.0002, .002, 1), (-.0016, .0048, 1), (-.0040, .0050, 1), (-.0058, .003, 1), (-.0066, -.002, 1), (-.0070, -.030, 0), (-.0070, -.09, 0))], 1)
    add("Taquito", "wrap", rm_.reshape(-1, 3), gridF(73, 8), np.c_[np.repeat(np.linspace(0, 1, 73), 8), np.tile((.0, .1, .3, .5, .7, .8, .9, 1), 73)], bodyW(rm_.reshape(-1, 3)[:, 1]), cen=np.repeat(surf(an * R0, np.full(73, ye - s * .02), -.0035), 8, 0))
    rb = rad(ye) - .0085 - .0125 * 1.9 + .004; nb = 28; g_, q_ = np.meshgrid(np.linspace(0, 2 * np.pi, 41), np.linspace(0, 1, 13), indexing="ij"); R_ = rb * q_; hh = ye - s * .020 + s * (.022 * (1 - q_ ** 2) + .004 * np.sin(5 * g_ + 9 * q_) * q_ + .003 * np.sin(11 * g_) * q_); V = np.stack([R_ * np.sin(g_), hh, R_ * np.cos(g_)], -1).reshape(-1, 3); wf = "filling" if top else "tail"
    add("Taquito", "bed", V, gridF(41, 13), np.c_[.5 + .5 * (V[:, 0] / rb), .5 + .5 * (V[:, 2] / rb)], W1(len(V), wf), cen=np.array((0, ye - s * .2, 0)))
    for i in range(56 if top else 34):
        k = ["meat", "meat", "cheese", "lettuce"][i % 4]; an, r_ = rng.uniform(0, 2 * np.pi), rb * np.sqrt(rng.uniform(0, .80)); L = {"meat": .036, "cheese": .034, "lettuce": .040}[k] * rng.uniform(.8, 1.25); d = rng.normal(size=3) * (1, .55, 1); d /= np.linalg.norm(d); c = np.array((r_ * np.sin(an), ye - s * .004 + s * (.020 * (1 - (r_ / rb) ** 2) + rng.uniform(-.002, .010)), r_ * np.cos(an)))
        b = np.cross(d, rng.normal(size=3)); b /= np.linalg.norm(b); tt = np.linspace(-1, 1, 7); C = c + np.outer(tt * L / 2, d) + np.outer((1 - tt ** 2) * L * .22, b); lim = np.linalg.norm(C[:, [0, 2]], axis=1); C[:, [0, 2]] *= np.minimum(1, (rb - .003) / np.maximum(lim, 1e-6))[:, None]; e = np.sqrt(np.clip(1 - np.abs(tt) ** 6, 0.02, 1))
        rr2 = {"meat": np.c_[.0052 * e, .0040 * e], "cheese": np.c_[.0026 * e, .0026 * e], "lettuce": np.c_[.0085 * e, .0011 * e]}[k]; sh = (lambda an_, t_: 1 + .22 * np.sin(3 * an_ + 14 * t_[:, None])) if k == "meat" else (lambda an_, t_: 1 + .25 * np.sin(26 * t_[:, None] + an_)) if k == "lettuce" else None
        V, Fs, uv, cen = sweep(C, rr2, 6, up=(.3, .2, .9), shape=sh); add("Taquito", k, V, Fs, uv, W1(len(V), wf), cen=cen)
roll(True); roll(False)

# ================================================================= eyes: ball, upper and lower lid
def cap(c, r, rim, thick, el, bone, sgn):
    """half shell whose rim turns about the eye's x axis; el = elevation of the rim at the front (deg)"""
    e = np.radians(el); ph = np.linspace(0, np.pi, 41); om = np.linspace(0, np.pi, 25); prof = [(r - thick, .0)] + [(r - thick / 2 + thick / 2 * np.cos(b), -sgn * thick / 2 * np.sin(b) / r) for b in np.linspace(np.pi, 0, 7)]
    ang, rr = [], []
    for q, o in prof: ang.append(o); rr.append(q)
    ang = np.r_[ang, sgn * om[1:]]; rr = np.r_[rr, np.full(len(om) - 1, r)]; P_, A_ = np.meshgrid(ph, ang, indexing="ij"); Rr = np.broadcast_to(rr, P_.shape); V = c + np.stack([Rr * np.cos(P_), Rr * np.sin(P_) * np.sin(e + A_), Rr * np.sin(P_) * np.cos(e + A_)], -1); return V.reshape(-1, 3), gridF(len(ph), len(ang)), len(ph), len(ang)
for q, s in (("L", 1), ("R", -1)):
    c = EYEC * (s, 1, 1); u_, q_ = np.meshgrid(np.linspace(0, 2 * np.pi, 41), np.linspace(0, np.pi, 25), indexing="ij"); d = np.stack([np.sin(q_) * np.cos(u_), np.sin(q_) * np.sin(u_), np.cos(q_)], -1).reshape(-1, 3); corn = 1 + .035 * np.exp(-(q_.ravel() / .42) ** 4); V = c + d * EYER * corn[:, None]; rr = q_.ravel() / np.pi * .5
    add("Taquito_face", "eye", V, gridF(41, 25), np.c_[.5 + rr * np.cos(u_.ravel()), .5 + rr * np.sin(u_.ravel())], W1(len(V), "eye." + q), cen=c)
    for bone, r, el, sg in (("lidU." + q, EYER * 1.10, 34, 1), ("lidL." + q, EYER * 1.075, -44, -1)):
        V, Fl, n1_, n2_ = cap(c, r, 0, .0048, el, bone, sg); add("Taquito_face", "BODY", V, Fl, np.c_[.60 + .20 * gridUV(n1_, n2_)[:, 0], (.73 if sg > 0 else .60) + .11 * gridUV(n1_, n2_)[:, 1]], W1(len(V), bone), cen=c)

# ================================================================= moustache: locks around one centre line per side
n = 60; ML = spline(STR, n); tL = np.linspace(0, 1, n); prof = np.interp(tL, [0, .10, .30, .55, .75, .90, 1], [.013, .021, .027, .022, .014, .007, .0015]); T_ = np.gradient(ML, axis=0); T_ /= np.linalg.norm(T_, axis=1, keepdims=True); Up = np.cross((0, 0, 1.0), T_); Up /= np.linalg.norm(Up, axis=1, keepdims=True); Fw = np.cross(T_, Up); Fw *= np.sign(Fw[:, 2:3])
def stW(x_t): return WB(len(x_t), {"head": 1 - ss(.02, .25, x_t) + 1e-6, "stache.1.L": ss(.02, .25, x_t) * (1 - ss(.35, .55, x_t)), "stache.2.L": ss(.35, .55, x_t) * (1 - ss(.62, .80, x_t)), "stache.3.L": ss(.62, .80, x_t)})
def stK(V):
    x, z = np.abs(V[:, 0]), np.zeros(len(V)); o = lambda dx=z, dy=z, dz=z: np.stack([dx + z, dy + z, dz + z], -1); tip = np.maximum(x - .02, 0)
    return {"mouthSmileLeft": o(.05 * x, .13 * tip, z), "mouthFrownLeft": o(z, -.13 * tip, z), "mouthUpperUpLeft": o(dy=.007 + z), "noseSneerLeft": o(dy=.006 * np.exp(-(x / .05) ** 2)), "mouthPucker": o(-.16 * x, z, .008 * np.exp(-(x / .07) ** 2)), "mouthFunnel": o(-.08 * x, .004 + z, .008 * np.exp(-(x / .07) ** 2)), "mouthStretchLeft": o(.06 * x), "mouthRollUpper": o(dy=-.003 + z, dz=-.003 + z), "mouthShrugUpper": o(dy=.005 + z), "mouthShrugLower": o(dy=.003 + z), "cheekSquintLeft": o(dy=.03 * tip)}
LK = [(0, 0, 1, .80)] + [(np.radians(a_), .62, e_, .44) for a_, e_ in zip(range(0, 360, 36), (.95, .80, 1, .72, .90, .78, .97, .70, .88, 1))]
for i, (an, off, end, th) in enumerate(LK):
    m_ = 30; ti = np.linspace(0 if off == 0 else .01, end, m_); L_ = lambda q: np.stack([np.interp(ti, tL, q[:, k]) for k in range(3)], -1); pr = np.interp(ti, tL, prof); sp = an + 1.5 * ti; flare = 1 + .55 * ss(.55 * end, end, ti) * (off > 0); C = L_(ML) + (L_(Up) * np.cos(sp)[:, None] + L_(Fw) * np.sin(sp)[:, None] * .72) * (pr * off * flare)[:, None]; r = pr * th * np.sqrt(np.clip(1 - ss(.35 * end, end, ti) * .97, .001, 1)) * ss(-.05, .06, ti - ti[0]) + 2e-4
    V, Fs, uv, cen = sweep(C, np.c_[r * 1.12, r * .92], 8, shape=lambda an_, t_: 1 + .075 * np.sin(5 * an_ + 7 * t_[:, None] + i)); tt = np.repeat(ti, 9); uv = np.c_[(uv[:, 0] * .5 + i * .137) % 1 * .5 + .25 * (i % 3) / 2, uv[:, 1]]; both("Taquito_face", "stache", V, Fs, uv, stW(tt), stK(V), cen=cen)

# ================================================================= noodle arms and legs
def limb(P, n, r, bones):
    C = spline(P, n); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; V, Fs, uv, cen = sweep(C, np.full(n, r), 12, up=(0, 0, 1)); st = np.repeat(s, 13); return C, s, V, Fs, uv, cen, st
at = lambda C, s, p: s[np.argmin(np.linalg.norm(C - p, axis=1))]
C, s, V, Fs, uv, cen, st = limb([(.085, 1.292, 0), SH, (.25, 1.187, .0), EL, (.52, 1.088, .008), WR, WR + (.03, 0, 0)], 48, .0145, None); e, h_, k = at(C, s, EL), at(C, s, WR), at(C, s, SH); m1, m2 = (k + e) / 2, (e + h_) / 2; q = lambda c_, w_: ss(c_ - w_, c_ + w_, st)
both("Taquito", "limb", V, Fs, uv, WB(len(V), {"shoulder.L": 1 - q(k, .025) + 1e-6, "upperarm.L": q(k, .025) * (1 - q(m1, .06)), "upperarm_twist.L": q(m1, .06) * (1 - q(e, .055)), "forearm.L": q(e, .055) * (1 - q(m2, .06)), "forearm_twist.L": q(m2, .06) * (1 - q(h_ - .01, .02)), "hand.L": q(h_ - .01, .02)}), cen=cen)
C, s, V, Fs, uv, cen, st = limb([(.070, .850, 0), TH, (.185, .715, .010), KN, (.262, .41, .008), (.268, .25, .0)], 48, .0155, None); e, k = at(C, s, KN), at(C, s, TH)
both("Taquito", "limb", V, Fs, uv, WB(len(V), {"hips": 1 - q(k, .02) + 1e-6, "thigh.L": q(k, .02) * (1 - q(e, .06)), "shin.L": q(e, .06)}), cen=cen)

# ================================================================= gloves and boots: smooth-union volumes
def seg(P, a, b, ra, rb, sc=(1, 1, 1)):
    sc = np.array(sc); P, a, b = P / sc, np.array(a) / sc, np.array(b) / sc; d = b - a; t = np.clip(((P - a) @ d) / max(d @ d, 1e-12), 0, 1); return (np.linalg.norm(P - a - t[..., None] * d, axis=-1) - (ra + (rb - ra) * t)) * sc.min()
def smin(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)
def march(f, lo, hi, d):
    ax = [np.arange(l, h + d, d) for l, h in zip(lo, hi)]; G = np.stack(np.meshgrid(*ax, indexing="ij"), -1); S = f(G.reshape(-1, 3)).reshape(G.shape[:3]); V, Fm, _, _ = measure.marching_cubes(S, 0, spacing=(d,) * 3); V = V + np.array(lo)
    from scipy.sparse import coo_matrix
    E = np.vstack([Fm[:, [0, 1]], Fm[:, [1, 2]], Fm[:, [2, 0]]]); M = coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (len(V),) * 2).tocsr(); dg = np.asarray(M.sum(1)); 
    for l in (.5, -.52, .5, -.52): V = V + l * (M @ V / dg - V)
    return V, Fm
FN = ("thumb", "index", "middle", "pinky"); FR = dict(thumb=(.0215, .0205), index=(.0215, .0195), middle=(.0225, .0205), pinky=(.0210, .0185))
def glove(P):
    d = smin(seg(P, (.032, .004, 0), (.076, .0, .002), .044, .050, (1, 1, .66)), seg(P, (.0, 0, 0), (.03, 0, 0), .026, .034, (1, 1, .85)), .020)
    for n_ in FN:
        J_ = finger(n_); r0, r1 = FR[n_]; f = seg(P, J_[0], J_[1], r0, r0); f = smin(f, seg(P, J_[1], J_[2], r0, r1 * 1.02), .004); f = smin(f, seg(P, J_[2], J_[3] - (J_[3] - J_[2]) * .5, r1 * 1.02, r1), .004); d = smin(d, f, .010 if n_ != "thumb" else .016)
    for yy_, x0 in ((.026, .040), (0, .036), (-.026, .040)): d = np.maximum(d, -seg(P, (x0, yy_, -.041), (x0 + .034, yy_ * 1.12, -.043), .0030, .0024))      # three darts on the back
    return d
V, Fg = march(glove, (-.035, -.085, -.055), (.225, .150, .065), .0072); w = np.zeros((len(V), NB)); dist, nm_ = [], []
for n_ in FN:
    J_ = finger(n_)
    for k in range(3): dist.append(seg(V, J_[k], J_[k + 1], 0, 0)); nm_.append(f"{n_}.{k+1}.L")
dist.append(np.minimum(seg(V, (.0, .0, 0), (.080, 0, 0), .028, .034), np.minimum(seg(V, (.06, 0, 0), (.080, .034, 0), .018, .012), seg(V, (.06, 0, 0), (.080, -.034, 0), .018, .012)))); nm_.append("hand.L"); D = np.array(dist).T; D = np.maximum(D, .002)
for i in range(4):                                                       # a finger only pulls on its own side
    o = np.min(np.delete(D[:, :12].reshape(-1, 4, 3), i, 1), axis=(1, 2)); D[:, 3 * i:3 * i + 3] += .03 * ss(0, .010, D[:, 3 * i:3 * i + 3].min(1) - o)[:, None]
p = D ** -4.0; p /= p.sum(1, keepdims=True)
for k, b in enumerate(nm_): w[:, BI[b]] = p[:, k]
both("Taquito", "glove", V + WR, Fg[:, ::-1], np.c_[(V[:, 0] + .04) / .27, (V[:, 1] + .09) / .25], w, cen=V * 0 + WR + (.06, 0, 0))
# dark band and rolled cuff
def ringx(x0, r, tube, rect, sc=(1, 1), n=36, m=14):
    an = np.linspace(0, 2 * np.pi, n, endpoint=False); C = np.stack([np.full(n, x0), r * sc[0] * np.cos(an), r * sc[1] * np.sin(an)], -1) + WR; V, Fs, uv, cen = sweep(C, tube, m, up=(1, 0, 0), close=True); both("Taquito", rect, V, Fs, uv[:, ::-1] * (3, 1), WB(len(V), {"hand.L": 1}), cen=cen)
def lathe(P, axis, org, n, rect, mesh, W, uvs=(1, 1), sc=(1, 1), fl=None):
    """P = (radius, along). axis 'x' or 'y'"""
    P = np.asarray(P, float); an = np.linspace(0, 2 * np.pi, n + 1); R_ = P[:, 0][None]; H = P[:, 1][None]; c_, s_ = np.cos(an)[:, None], np.sin(an)[:, None]
    V = np.stack([H + 0 * c_, R_ * c_ * sc[0], R_ * s_ * sc[1]], -1) if axis == "x" else np.stack([R_ * s_ * sc[0], H + 0 * c_, R_ * c_ * sc[1]], -1); V = V.reshape(-1, 3) + np.array(org); l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; l /= l[-1]; uv = np.c_[np.repeat(an / (2 * np.pi), len(P)) * uvs[0], np.tile(l, n + 1) * uvs[1]]; return V, gridF(n + 1, len(P)), uv
V, Fs, uv = lathe([(.012, -.030), (.028, -.031), (.0325, -.027), (.0335, -.018), (.0335, -.004), (.030, .002), (.02, .004)], "x", WR, 36, "bow", "Taquito", None); both("Taquito", "bow", V, Fs, uv, W1(len(V), "hand.L"), cen=WR + (-.015, 0, 0))
ringx(.003, .0325, .0085, "glove")
YR = np.radians(YAW); RY = np.array([[np.cos(YR), 0, np.sin(YR)], [0, 1, 0], [-np.sin(YR), 0, np.cos(YR)]]); FO = np.array((AN[0], 0, AN[2]))
heel = lambda z: .020 * ss(.085, -.005, z)
def boot(P):
    Q = P.copy(); Q[:, 1] -= heel(P[:, 2]); d = seg(Q, (0, .34, -.004), (0, .20, -.004), .058, .049, (1, 1, 1.05)); d = smin(d, seg(Q, (0, .20, -.004), (0, .085, -.012), .049, .050), .02); d = smin(d, seg(Q, (0, .062, -.018), (0, .056, .02), .050, .050, (.95, 1, 1)), .03); d = smin(d, seg(Q, (0, .060, .02), (0, .044, .105), .050, .042, (1.12, 1, 1)), .035); d = smin(d, seg(Q, (0, .044, .105), (0, .036, .182), .042, .024, (1.12, .9, 1)), .02)
    d = smin(d, seg(Q, (0, .115, .02), (0, .075, .075), .032, .030), .03); d = np.maximum(d, .0165 - Q[:, 1]); return np.maximum(d, P[:, 1] - .325)
V, Fb = march(boot, (-.075, .0, -.085), (.075, .345, .235), .0095); z = V[:, 2]
w = WB(len(V), {"shin.L": ss(.10, .20, V[:, 1]) + 1e-6, "foot.L": (1 - ss(.10, .20, V[:, 1])) * (1 - ss(.085, .135, z)), "toe.L": (1 - ss(.10, .20, V[:, 1])) * ss(.085, .135, z)}); wb = w
both("Taquito", "boot", V @ RY.T + FO, Fb[:, ::-1], np.c_[(z + .085) / .32, V[:, 1] / .345], w, cen=np.c_[0 * z, np.where(V[:, 1] > .12, V[:, 1], .06), np.where(V[:, 1] > .12, -.004, z * .9)] @ RY.T + FO)
G2 = np.stack(np.meshgrid(np.linspace(-.075, .075, 76), [.030], np.linspace(-.09, .24, 166), indexing="ij"), -1).reshape(-1, 3); G2[:, 1] += heel(G2[:, 2]); D2 = boot(G2).reshape(76, 166); ct = max(measure.find_contours(D2, -.0005), key=len)[:-1]; ct = np.c_[-.075 + ct[:, 0] * .002, -.09 + ct[:, 1] * .002]; l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([ct, ct[:1]]), axis=0), axis=1))]; ct = np.stack([np.interp(np.linspace(0, l[-1], 73)[:-1], l, np.r_[ct[:, k], ct[0, k]]) for k in (0, 1)], -1)
def slab(ol, prof, rect, bot):
    """outline (x,z) lofted through (grow, y or fn(z)); closed underneath"""
    c = ol.mean(0); d = ol - c; nr = np.roll(ol, -1, 0) - np.roll(ol, 1, 0); nr = np.c_[nr[:, 1], -nr[:, 0]]; nr /= np.linalg.norm(nr, axis=1, keepdims=True); nr *= np.sign((nr * d).sum()); R_ = []
    for g_, y_ in prof: q = ol + nr * g_ if g_ > -1 else c + d * .02; R_.append(np.c_[q[:, 0], y_(q[:, 1]) if callable(y_) else np.full(len(q), y_), q[:, 1]])
    V = np.stack([np.vstack([r, r[:1]]) for r in R_], 1); n_ = len(ol) + 1; V = V.reshape(-1, 3); wz = WB(len(V), {"foot.L": 1 - ss(.085, .135, V[:, 2]) + 1e-6, "toe.L": ss(.085, .135, V[:, 2])}); both("Taquito", rect, V @ RY.T + FO, gridF(n_, len(prof)), np.c_[(V[:, 2] + .09) / .33, np.tile(np.linspace(0, 1, len(prof)), n_)], wz, cen=np.array((c[0], .012, c[1])) @ RY.T + FO)
top_, bot_ = (lambda z: .0205 + heel(z)), (lambda z: .0085 + heel(z)); slab(ct, [(-.012, top_), (.002, top_), (.0055, lambda z: .0185 + heel(z)), (.0060, lambda z: .0145 + heel(z)), (.0050, lambda z: .0105 + heel(z)), (.002, bot_), (-2, bot_)], "sole", 0)
hl = ct[ct[:, 1] < .012]; hl = hl[np.argsort(np.arctan2(hl[:, 0], -(hl[:, 1] - .012)))]; hl = np.vstack([hl, np.c_[np.linspace(hl[-1, 0], hl[0, 0], 9)[1:-1], np.full(7, .012)]]); slab(hl, [(-.004, lambda z: .0135 + heel(z)), (.003, lambda z: .0115 + heel(z)), (.001, .016), (-.0015, .003), (-.003, 0.0), (-2, 0.0)], "sole", 0)
bt = lambda P_, rect, n_=40: (lambda V, Fs, uv: both("Taquito", rect, V @ RY.T + FO, Fs, uv, W1(len(V), "shin.L"), cen=np.array((0, .30, -.004)) @ RY.T + FO))(*lathe(P_, "y", (0, 0, -.004), n_, rect, "Taquito", None, sc=(1, 1.05)))
bt([(.0575, .287), (.0615, .289), (.0635, .296), (.0645, .325), (.0635, .336), (.060, .340), (.056, .337), (.0535, .325), (.050, .290), (.030, .282), (.002, .280)], "bow")
for yy_ in (.284,): bt([(.0560, yy_ - .005), (.0600, yy_ - .003), (.0608, yy_), (.0600, yy_ + .003), (.0560, yy_ + .005)], "gold")

# ================================================================= vest, bow tie, collar, belt, holster
nu, nv = 97, 26; GAP = np.radians(30); U_, Q_ = np.meshgrid(np.linspace(GAP, 2 * np.pi - GAP, nu), np.linspace(0, 1, nv), indexing="ij"); YT, YB = 1.322, .905
def vest(off):
    side = np.abs(np.sin(U_)) ** 1.5; fr = np.clip(np.cos(U_), 0, 1); yt = YT - .012 * np.cos(2 * U_); yb = YB + .020 * np.cos(U_) ** 2 - .020 * side; y_ = yt + (yb - yt) * Q_; f = Q_ ** 1.6; pleat = np.sin(U_ * 11) * .010 * Q_ ** 1.6 * (.4 + side)
    b = rad(y_) + .0165 * ss(0, .10, Q_) + .0035; rx = b + f * (.030 + .128 * side) + pleat; rz = b + f * .030 + pleat * .7; r = rx * np.sin(U_) ** 2 + rz * np.cos(U_) ** 2; edge_ = np.minimum(U_ - GAP, 2 * np.pi - GAP - U_); r = r + .012 * ss(.22, 0, edge_) * Q_ ** .6 + off; return np.stack([r * np.sin(U_), y_, r * np.cos(U_)], -1), y_
def vestW(V):
    y_, x = V[:, 1], V[:, 0]; q = ss(1.27, 1.00, y_); w = bodyW(np.maximum(y_, 1.09)); th = np.arctan2(np.abs(x), V[:, 2]); bk = ss(1.9, 2.7, th); L = ss(-.03, .03, x); w *= (1 - q * .85)[:, None]; w[:, BI["vest.B"]] += q * .85 * bk; w[:, BI["vest.L"]] += q * .85 * (1 - bk) * L; w[:, BI["vest.R"]] += q * .85 * (1 - bk) * (1 - L); sd = .36 * ss(.35, .85, np.abs(np.sin(th))) * ss(1.26, 1.12, y_)
    for b_, m_ in (("vest.L", L), ("vest.R", 1 - L)): t_ = w[:, BI[b_]] * sd; w[:, BI[b_]] -= t_; w[:, BI["upperarm" + b_[4:]]] += t_
    return w / w.sum(1, keepdims=True)
VO, yv = vest(.0032); VI, _ = vest(-.0012); V = VO.reshape(-1, 3); axc = V * (0, 1, 0); add("Taquito", "vest", V, gridF(nu, nv), gridUV(nu, nv), vestW(V), cen=axc); V = VI.reshape(-1, 3); add("Taquito", "lining", V, gridF(nu, nv), gridUV(nu, nv), vestW(V), cen=axc); p = PARTS[-1]; p["F"] = p["F"][:, ::-1]; p["N"] = -p["N"]
mid = (VO + VI) / 2; bd = np.vstack([mid[0, :], mid[1:-1, -1], mid[-1, ::-1], mid[1:-1, 0][::-1]]); V, Fs, uv, cen = sweep(bd, np.full(len(bd), .0046), 8, up=(0, 1, .2), close=True); add("Taquito", "gold", V, Fs, uv, vestW(cen), cen=cen)
for q0 in (.86,):                                                       # second braid line above the hem
    k = int(q0 * (nv - 1)); L_ = VO[2:-2, k] * 1; V, Fs, uv, cen = sweep(L_ + normals(VO.reshape(-1, 3), gridF(nu, nv)).reshape(nu, nv, 3)[2:-2, k] * 0, np.full(len(L_), .0026), 8, up=(0, 1, 0)); add("Taquito", "gold", V, Fs, uv, vestW(cen), cen=cen)
an = np.linspace(0, 2 * np.pi, 32, endpoint=False); d = np.array((.255, -.155, 0)); d /= np.linalg.norm(d); e1 = np.cross(d, (0, 0, 1.0)); ac = np.array((.166, 1.258, 0)); C = ac + np.outer(np.cos(an), e1) * .026 + np.outer(np.sin(an), (0, 0, 1.0)) * .026; V, Fs, uv, cen = sweep(C, np.full(32, .0062), 10, up=d, close=True); both("Taquito", "gold", V, Fs, uv, WB(len(V), {"shoulder.L": .5, "chest_up": .5}), cen=cen)
C = ac + np.outer(np.cos(np.linspace(0, 2 * np.pi, 33)), e1) * .026 + np.outer(np.sin(np.linspace(0, 2 * np.pi, 33)), (0, 0, 1.0)) * .026; V = np.vstack([C, np.repeat((ac + d * .002)[None], 33, 0)]); both("Taquito", "lining", V, gridF(2, 33), gridUV(2, 33), WB(len(V), {"shoulder.L": .5, "chest_up": .5}), cen=ac - d)
# collar band + two points
def zf(x, y, n_): r = rad(y) + n_; return np.sqrt(np.maximum(r * r - x * x, 0))
V, Fs, uv = lathe([(rad(1.345) + .001, 1.332), (rad(1.345) + .0105, 1.334), (rad(1.36) + .0115, 1.350), (rad(1.38) + .0105, 1.384), (rad(1.385) + .008, 1.389), (rad(1.385) - .001, 1.386)], "y", (0, 0, 0), 64, "white", "Taquito", None, uvs=(8, 1)); add("Taquito", "white", V, Fs, uv, bodyW(V[:, 1]), cen=V * (0, 1, 0))
s_, t_ = np.meshgrid(np.linspace(0, 1, 13), np.linspace(0, 1, 15), indexing="ij"); x = .012 + (.074 - .012) * s_ * (1 - t_) + .030 * t_ + .012 * s_ * t_ * (1 - t_); yk = 1.352 - .098 * t_ + .016 * s_ * (1 - t_)
for off, fl in ((.0145, 1), (.0110, -1)): V = np.stack([x, yk, zf(x, yk, off + .005 * np.sin(np.pi * t_))], -1).reshape(-1, 3); both("Taquito", "white", V, gridF(13, 15), gridUV(13, 15), bodyW(np.maximum(V[:, 1], 1.30)), cen=V * (1, 1, 0) + (0, 0, -9.0 * fl))
# bow tie
def lobe(u, v):
    x = .010 + .062 * u; hgt = (.0135 + .024 * u ** .8 - .005 * ss(.85, 1, u)); dp = .0125 * np.sqrt(np.clip(np.sin(np.pi * np.clip(u * .86 + .10, 0, 1)), 0, 1)) + .003; an = v * 2 * np.pi; pl = 1 - .16 * np.exp(-((np.cos(an)) / .28) ** 2) * (1 - u) + .05 * np.sin(6 * an) * (1 - u * .4); return np.stack([x + .004 * np.cos(2 * an) * u, BOW + hgt * np.cos(an) * 1.0, .1535 + dp * np.sin(an) * pl - .020 * u ** 2], -1)
u_, v_ = np.meshgrid(np.linspace(0, 1, 16), np.linspace(0, 1, 37), indexing="ij"); V = lobe(u_, v_); end = lobe(np.ones((5, 37)), v_[:5]); ce = end.mean((0, 1)); capd = np.stack([ce + (end[i] - ce) * f + (.003 * (1 - f ** 2) - .003, 0, 0) for i, f in enumerate((.93, .75, .5, .25, .01))]); V = np.concatenate([V, capd], 0); nn = V.shape[0]; V = V.reshape(-1, 3); both("Taquito", "bow", V, gridF(nn, 37), gridUV(nn, 37), W1(len(V), "bow"), cen=np.c_[V[:, 0], np.full(len(V), BOW), .1535 - .020 * ((V[:, 0] - .010) / .062) ** 2])
u_, q_ = np.meshgrid(np.linspace(0, 2 * np.pi, 33), np.linspace(-np.pi / 2, np.pi / 2, 17), indexing="ij"); sg = lambda t, e: np.sign(t) * np.abs(t) ** e; V = np.array((0, BOW, .157)) + np.stack([.0165 * sg(np.cos(q_), .5) * sg(np.cos(u_), .55), .0185 * sg(np.sin(q_), .6), .0150 * sg(np.cos(q_), .5) * sg(np.sin(u_), .55)], -1).reshape(-1, 3); add("Taquito", "bow", V, gridF(33, 17), gridUV(33, 17), W1(len(V), "bow"), cen=np.array((0, BOW, .157)))
# belt, tilted a little as drawn; buckle; holster
tilt = lambda x: .055 * x; bl = rad(WAIST) + .013
V, Fs, uv = lathe([(bl - .020, -.0235), (bl - .001, -.024), (bl + .0035, -.021), (bl + .0045, -.012), (bl + .0045, .012), (bl + .0035, .021), (bl - .001, .024), (bl - .020, .0235)], "y", (0, WAIST, 0), 64, "leather", "Taquito", None, uvs=(4, 1)); V[:, 1] += tilt(V[:, 0]); uv[:, 0] %= 1.0001
iu = np.repeat(np.arange(65), 8); uv[:, 0] = np.abs((iu / 64 * 4) % 2 - 1); add("Taquito", "leather", V, Fs, uv, bodyW(np.full(len(V), WAIST - .02)), cen=V * (0, 1, 0))
def rbox(c, h, r, n_=5, e=.32, taper=0):
    u_, q_ = np.meshgrid(np.linspace(0, 2 * np.pi, 4 * n_ + 1), np.linspace(-np.pi / 2, np.pi / 2, 2 * n_ + 1), indexing="ij"); V = np.stack([h[0] * sg(np.cos(q_), e) * sg(np.cos(u_), e), h[1] * sg(np.sin(q_), e), h[2] * sg(np.cos(q_), e) * sg(np.sin(u_), e)], -1).reshape(-1, 3); V[:, [0, 2]] *= (1 + taper * V[:, 1] / h[1])[:, None]; return V + np.array(c), gridF(4 * n_ + 1, 2 * n_ + 1), gridUV(4 * n_ + 1, 2 * n_ + 1)
zb = zf(.0, WAIST, .0195); fr = [(-.030, -.024), (.030, -.024), (.030, .024), (-.030, .024)]; C = []
for i in range(4):
    a_, b_ = np.array(fr[i]), np.array(fr[(i + 1) % 4]); C += [a_ + (b_ - a_) * t for t in np.linspace(.12, .88, 8)]
C = np.array(C); C = np.c_[C[:, 0], C[:, 1] + WAIST, zf(C[:, 0], WAIST, .0215)]; V, Fs, uv, cen = sweep(C, np.full(len(C), .0050), 10, up=(0, 0, 1), close=True); add("Taquito", "gold", V, Fs, uv, W1(len(V), "hips"), cen=cen); C = np.array([(-.002, WAIST, zb + .003), (.015, WAIST, zb + .005), (.030, WAIST, zb + .001)]); V, Fs, uv, cen = sweep(spline(C, 10), np.full(10, .0034), 8); add("Taquito", "gold", V, Fs, uv, W1(len(V), "hips"), cen=cen)
hq = np.radians(-68); RH = np.array([[np.cos(hq), 0, np.sin(hq)], [0, 1, 0], [-np.sin(hq), 0, np.cos(hq)]]); hc = np.array((np.sin(hq) * (bl + .030), WAIST - .040, np.cos(hq) * (bl + .030))); hw = lambda n_: W1(n_, "holster")
def hol(V, Fs, uv, rect, cen=(0, 0, 0)): V = np.asarray(V) @ RH.T + hc; add("Taquito", rect, V, Fs, uv, hw(len(V)), cen=np.asarray(cen) @ RH.T + hc)
hol(*rbox((0, 0, 0), (.040, .056, .0245), 0, taper=.10), "leather"); x_, t_ = np.meshgrid(np.linspace(-1, 1, 13), np.linspace(0, 1, 20), indexing="ij"); prof = spline([(0, .046, -.028), (0, .0615, -.016), (0, .064, .006), (0, .054, .0285), (0, .022, .0325), (0, -.012, .0315)], 20); hwid = .0465 * np.where(t_ < .72, 1, np.sqrt(np.clip(1 - ((t_ - .72) / .285) ** 2, 0, 1))); Vf = np.stack([x_ * hwid, np.broadcast_to(prof[:, 1], x_.shape), np.broadcast_to(prof[:, 2], x_.shape) - .010 * np.abs(x_) ** 6], -1)
nF = normals(Vf.reshape(-1, 3), gridF(13, 20)).reshape(Vf.shape); nF *= np.sign((nF[6, 11, 2])); 
for o_, sgn_ in ((.0030, 1), (0, -1)): V = (Vf + nF * o_).reshape(-1, 3); hol(V, gridF(13, 20), gridUV(13, 20), "leather", cen=V - nF.reshape(-1, 3) * sgn_)
bd = np.vstack([Vf[0], Vf[1:-1, -1], Vf[-1, ::-1]]); l = np.r_[True, np.linalg.norm(np.diff(bd, axis=0), axis=1) > 5e-4]; bd = bd[l]; V, Fs, uv, cen = sweep(bd, np.full(len(bd), .0026), 8, up=(.1, .2, 1)); hol(V, Fs, uv, "leather", cen=cen)
u_, q_ = np.meshgrid(np.linspace(0, 2 * np.pi, 21), np.linspace(0, np.pi / 2, 8), indexing="ij"); V = np.stack([.0085 * np.sin(q_) * np.cos(u_), .004 + .0085 * np.sin(q_) * np.sin(u_), .0345 + .0055 * np.cos(q_)], -1).reshape(-1, 3); hol(V, gridF(21, 8), gridUV(21, 8), "gold", cen=(0, .004, .03))
for sx in (-1, 1): V, Fs, uv = rbox((sx * .022, .062, -.020), (.0075, .036, .0045), 0); hol(V, Fs, uv, "leather", cen=(sx * .022, .062, -.020))

# ================================================================= sombrero (own mesh: hide it for the bare-headed look in the drawing)
HB = POS["hat"]; roll_ = np.radians(-9); pitch = np.radians(-7); RZ = np.array([[np.cos(roll_), -np.sin(roll_), 0], [np.sin(roll_), np.cos(roll_), 0], [0, 0, 1]]); RX = np.array([[1, 0, 0], [0, np.cos(pitch), -np.sin(pitch)], [0, np.sin(pitch), np.cos(pitch)]]); RT = RZ @ RX
NO = 38; outer = spline([(.0, .226, 0), (.052, .222, 0), (.098, .202, 0), (.130, .156, 0), (.147, .095, 0), (.155, .034, 0), (.166, .008, 0), (.195, -.005, 0), (.240, -.004, 0), (.290, .018, 0), (.325, .052, 0), (.338, .078, 0)], NO)[:, :2]; outer[0, 0] = 1e-4
def hat(P_, v0, v1, n_=64):
    an = np.linspace(0, 2 * np.pi, n_ + 1); r, y_ = P_[:, 0][None], P_[:, 1][None]; br = ss(.15, .33, r); y2 = y_ + br * (.030 * np.cos(2 * an)[:, None] * -1 + .006 * np.sin(5 * an)[:, None]); V = np.stack([r * np.sin(an)[:, None], y2 + 0 * r, r * np.cos(an)[:, None]], -1).reshape(-1, 3); return V, gridF(n_ + 1, len(P_)), np.c_[np.repeat(an / (2 * np.pi), len(P_)), np.tile(np.linspace(v0, v1, len(P_)), n_ + 1)]
def hadd(rect, V, Fs, uv, cen): add("Taquito_hat", rect, V @ RT.T + HB, Fs, uv, W1(len(V), "hat"), cen=cen @ RT.T + HB)
V, Fs, uv = hat(outer, 0, 1); nH = normals(V, Fs); nH *= np.sign(nH[5, 1]); hadd("hat", V, Fs, uv, V - nH); inn = V - nH * .006; hadd("hat", inn, Fs, uv * (1, .999), V + nH)
rm = V.reshape(65, NO, 3)[:-1, -1]; Vr, Fr, uvr, cen = sweep(rm - (0, .003, 0), np.full(64, .0085), 8, up=(0, 1, 0), close=True); hadd("gold", Vr, Fr, uvr, cen)
cr_ = outer[(outer[:, 0] < .164) & (outer[:, 1] > .006)][::-1]; hb = np.stack([np.interp(np.linspace(.020, .060, 9), cr_[:, 1], cr_[:, 0]) + .0022 + .0040 * np.sin(np.linspace(0, np.pi, 9)) ** .5, np.linspace(.020, .060, 9)], -1); Vr, Fr, uvr = lathe(hb, "y", (0, 0, 0), 80, "bow", None, None); uvr[:, 0] = np.abs((uvr[:, 0] * 4) % 2 - 1); hadd("bow", Vr, Fr, uvr, Vr * (0, 1, 0))
an = np.linspace(0, 2 * np.pi, 36, endpoint=False)
for i in range(18):                                                      # little bobbles round the brim
    k = int(i / 18 * 64); c = rm[k % 64] * .985 + (0, -.020, 0); u_, q_ = np.meshgrid(np.linspace(0, 2 * np.pi, 9), np.linspace(0, np.pi, 7), indexing="ij"); d = np.stack([np.sin(q_) * np.cos(u_), np.cos(q_), np.sin(q_) * np.sin(u_)], -1).reshape(-1, 3); hadd("tongue", c + d * .0105, gridF(9, 7), gridUV(9, 7), np.broadcast_to(c, d.shape))

out = {}; tot = {}
for i, p in enumerate(PARTS):
    w = p["W"]; o = np.argsort(-w, 1)[:, :4]; ww = np.take_along_axis(w, o, 1); ww[ww < .004] = 0; ww /= ww.sum(1, keepdims=True); tot[p["mesh"]] = tot.get(p["mesh"], 0) + len(p["F"])
    out.update({f"{i}_V": p["V"], f"{i}_F": p["F"], f"{i}_UV": p["UV"], f"{i}_N": p["N"], f"{i}_J": o, f"{i}_W": ww, f"{i}_m": np.array([p["mesh"], p["rect"]])}); [out.update({f"{i}_K_{k}": d}) for k, d in p["K"].items() if np.abs(d).max() > 1e-4]
np.savez(sys.argv[1], n=len(PARTS), **out); print("parts", len(PARTS), "tris", tot, sum(tot.values())); assert all(np.isfinite(p["V"]).all() and np.isfinite(p["N"]).all() for p in PARTS)

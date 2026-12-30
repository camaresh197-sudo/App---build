"""Cloth sheet for the refitted body: front and back painting where it faced the painter, everything else rebuilt from the cloth's own colour, folds and seams."""
import cv2, numpy as np
from kit import *
from texture import *
from paint_head import occl
import body as B


def tangents(m):
    P, F, uv, N = m["P"].astype(np.float64), m["F"], m["UV"].astype(np.float64), m["N"].astype(np.float64); e1, e2 = P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]; a, b = uv[F[:, 1]] - uv[F[:, 0]], uv[F[:, 2]] - uv[F[:, 0]]; det = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]; r = np.where(np.abs(det) > 1e-14, 1 / np.where(np.abs(det) > 1e-14, det, 1), 0)
    t = (e1 * b[:, 1:] - e2 * a[:, 1:]) * r[:, None]; q = (e2 * a[:, :1] - e1 * b[:, :1]) * r[:, None]; ar = np.linalg.norm(np.cross(e1, e2), axis=1, keepdims=True); t = t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12) * ar; q = q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-12) * ar; T, Q = np.zeros_like(P), np.zeros_like(P)
    for k in range(3): np.add.at(T, F[:, k], t); np.add.at(Q, F[:, k], q)
    T -= N * (T * N).sum(1, keepdims=True); l = np.linalg.norm(T, axis=1, keepdims=True); alt = np.cross(N, [0, 0, 1.]) + 1e-6; T = np.where(l > 1e-9, T / np.maximum(l, 1e-12), alt / np.linalg.norm(alt, axis=1, keepdims=True)); s = np.where((np.cross(N, T) * Q).sum(1) < 0, 1., -1.)      # v runs down the picture, so the glTF bitangent is -dP/dv
    return np.c_[T, s].astype(np.float32)


def texels(m, W, H=None):
    H = H or W; q = np.c_[m["UV"][:, 0] * W, m["UV"][:, 1] * H, np.zeros(len(m["P"]))]; _, i, w = raster(q, m["F"], W, H); ok = i >= 0; fi = m["F"][i[ok]]; ww = w[ok][..., None]; g = lambda a: (a[fi] * ww).sum(1); un = lambda v: v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9); return ok, g, un


def tnormal(m, g, un, want):      # wanted normals -> tangent space of the cut-down mesh
    T = m["T"]; n = un(g(m["N"])); t = un(g(T[:, :3])); s = np.sign(g(T[:, 3:])); b = np.cross(n, t) * s; return un(np.c_[(want * t).sum(1), (want * b).sum(1), np.maximum((want * n).sum(1), .05)])


def curvature(P, N, F, A, d, it=1):      # + in a groove, - on an edge (1/m)
    e = np.r_[F[:, :2], F[:, 1:], F[:, ::2]]; e = np.unique(np.sort(e, 1), axis=0); v = P[e[:, 1]] - P[e[:, 0]]; l = np.maximum((v * v).sum(1), 1e-8); c = np.zeros(len(P)); np.add.at(c, e[:, 0], (v * N[e[:, 0]]).sum(1) / l); np.add.at(c, e[:, 1], -(v * N[e[:, 1]]).sum(1) / l); return B.smear(A, d, c / d, it)


def y0_(q): return q[:, 1]


def dash(t, per, duty=.62): return smooth(duty * .5, duty * .5 - .08, np.abs(t / per % 1 - .5))


def trusted(v):      # where a straight view can be believed: away from its outlines and depth steps
    z = v["z"]; k = np.ones((7, 7), np.uint8); step = cv2.dilate(z, k) - cv2.erode(z, k); big = cv2.morphologyEx(v["bad"].astype(np.uint8), cv2.MORPH_OPEN, np.ones((23, 23), np.uint8)); m = v["ok"] & (step < .012) & (big == 0); return cv2.GaussianBlur(cv2.erode(m.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 1.5)


def strays(v):      # where the jeans zone shows jacket or shirt paint; where the jacket shows shirt paint
    c = cv2.GaussianBlur(v["c"], (0, 0), 1.2); g = lambda k, r: cv2.GaussianBlur(cv2.dilate(cv2.morphologyEx(k.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)), np.ones((r, r), np.uint8)).astype(np.float32), (0, 0), 4); hsv = cv2.cvtColor(c, cv2.COLOR_RGB2HSV); return g((c[..., 2] < c[..., 0] * 1.02) | (c.mean(-1) < .11), 21), g(((hsv[..., 0] > 325) | (hsv[..., 0] < 13)) & (hsv[..., 1] > .33) & (hsv[..., 2] < .72), 17)


def paint(hi, lo, views, face_skin, SZ=2048, extra=()):
    P0, N0, X, NX, F, mat = hi["P0"], hi["N0"], hi["P"], hi["N"], hi["F"], hi["mat"]; n = len(P0); A, d = B.graph(F, n); eye = np.eye(6, dtype=np.float32)[mat]; cur = curvature(X.astype(np.float64), NX, F, A, d, 1); wide = B.smear(A, d, cur, 14)
    vv = [dict(v, tr=trusted(v), lo=cv2.GaussianBlur(cv2.medianBlur((v["c"] * 255).astype(np.uint8), 9).astype(np.float32) / 255, (0, 0), 7)) for v in views]
    for v in vv: v["tan"], v["red"] = strays(v)
    # broad colour, spread under the surface from what the painter saw
    C, w = np.zeros((n, 3)), np.zeros(n); lim = np.where(mat == B.SHOE, .30, .62)
    for v in vv: k = B.seen(v, P0) * (N0[:, 2] * v["s"] > lim) * (B.look(v, P0, "tr") > .9); C += B.look(v, P0, "lo") * k[:, None]; w += k
    run = (mat == B.JEAN) & (P0[:, 1] > .68) & (P0[:, 1] < .84) & (C[:, 2] < C[:, 0] * 1.05); w[run] = 0; C[run] = 0
    base = np.array([np.median(C[(mat == j) & (w > 0)] / w[(mat == j) & (w > 0), None], axis=0) for j in range(6)]); lock = w > 0; C = np.where(lock[:, None], C / np.maximum(w, 1)[:, None], base[mat])
    G = C.copy(); e = A.tocoo(); same = mat[e.row] == mat[e.col]; As = B.coo_matrix((e.data[same], (e.row[same], e.col[same])), A.shape).tocsr(); ds = np.maximum(np.asarray(As.sum(1)).ravel(), 1)
    for _ in range(140): S = (As @ G) / ds[:, None]; G = np.where(lock[:, None], C, S)
    G = B.smear(As, ds, G, 4); G = .5 * G + .5 * base[mat]
    ok, g, un = texels(lo, SZ); p = g(lo["P"]); nl = un(g(lo["N"])); bv = Bvh(X, F); t, ww, _ = bv.near(p, nl, .3); bad = t < 0
    if bad.any(): t[bad], ww[bad], _ = bv.near(p[bad])
    at = lambda a: bv.at(a, t, ww); q, q0, n0, nx = at(X), at(P0), un(at(N0)), un(at(NX)); em = at(eye); sharp = em ** 6; sharp /= sharp.sum(1, keepdims=True); cu = at(cur[:, None])[:, 0]; wd = at(wide[:, None])[:, 0]; inner = at(hi["wall"][:, None].astype(np.float32))[:, 0]; liner = g(lo["wall"][:, None].astype(np.float32))[:, 0] * (g(lo["back"][:, None])[:, 0] > .5); inner = np.maximum(inner, liner); m = em.argmax(1); gc = at(G)
    # the painting itself
    c, wt = np.zeros((len(p), 3)), np.zeros(len(p)); lo_, hi_ = np.where(m == B.SHOE, .12, np.select([m == B.JKT, m == B.JEAN], [.42, .55], .30)), np.where(m == B.SHOE, .34, np.select([m == B.JKT, m == B.JEAN], [.64, .74], .50))
    for v in vv: k = np.clip(B.look(v, q0, "tr") * 1.6 - .5, 0, 1) * B.seen(v, q0, .003) * smooth(0, 1, (n0[:, 2] * v["s"] - lo_) / (hi_ - lo_)); c += B.look(v, q0) * k[:, None]; wt += k
    c /= np.maximum(wt, 1e-6)[:, None]; wt = np.clip(wt, 0, 1)
    zone = (m == B.JEAN) & (y0_(q0) > .682) & (y0_(q0) < .84); far = (m == B.JKT) & ((np.abs(q0[:, 0]) > .30) | ((y0_(q0) > 1.445) & (q0[:, 2] < 0))); off = sum(np.where(zone, B.look(v, q0, "tan") * np.where(np.abs(q0[:, 0]) > .05, 1, .0 if v["s"] > 0 else 1), np.where(far, B.look(v, q0, "red"), 0)) * (n0[:, 2] * v["s"] > 0) for v in vv); wt *= (1 - np.clip(off, 0, 1)) * (liner < .5)      # paint of one garment that had run onto the next
    # cloth for the rest
    ao = occl(bv, q, nx, .07, 40); x, y, z = q.T; ax = np.abs(x); y0 = q0[:, 1]; f1, f2, f3 = noise(q, .03, 1) - .5, noise(q * [1, .45, 1], .009, 2) - .5, noise(q, .0022, 3) - .5; edge = smooth(.22, .50, 1 - em.max(1))
    s = gc * (1 - .55 * edge)[:, None] * (1 + .16 * f1 + .13 * f2 + .06 * f3)[:, None]; top = .5 + .5 * nx[:, 1]; s *= (.80 + .30 * top)[:, None]
    groove = smooth(6, 34, cu) * .62 + smooth(4, 20, wd) * .25; ridge = smooth(-10, -45, cu) * .22; groove *= np.where(m == B.SHIRT, .3, 1); s *= (1 - groove)[:, None]; s = s + (1 - s) * (ridge * .5)[:, None] * np.array([1, .93, .8])
    line = np.zeros(len(p)); st = np.zeros(len(p)); J, L_ = m == B.JKT, m == B.JEAN; nout = n0[:, 0] * np.sign(q0[:, 0])
    def seam(dist, along, k, off=.0042):
        nonlocal line, st; line = np.maximum(line, smooth(.0016, .0005, np.abs(dist)) * k); st = np.maximum(st, smooth(.0010, .0004, np.abs(np.abs(dist) - off)) * dash(along, .0062) * k)
    trunk = J & (np.abs(q0[:, 0]) < .245) & (y0 > .74) & (y0 < 1.17) & (nout > .5); seam(q0[:, 2] + .035, y, trunk * 1.)
    zc = np.interp(y0, [.10, .15, .2, .3, .4, .5, .6, .7, .8], [-.055, -.061, -.05, -.049, -.021, -.004, .002, .0, 0.]); legs = L_ & (np.abs(n0[:, 0]) > .55) & (y0 > .12) & (y0 < .80) & (inner < .5); seam((q0[:, 2] - zc - .004), y, legs * .5)
    hem = np.interp(q0[:, 2], [-.18, -.10, .05, .18], [.758, .750, .738, .735]); seam(y0 - hem - .020, np.arctan2(q0[:, 0], q0[:, 2]) * .19, J & (inner < .3) & (y0 < .80) & (np.abs(q0[:, 0]) > .08), .0035)
    s *= (1 - .55 * line)[:, None]; s = s * (1 - .55 * st[:, None]) + .55 * st[:, None] * np.where(J[:, None], [.80, .62, .36], [.80, .62, .34])
    lin = smooth(.35, .7, inner); s = s * (1 - lin[:, None]) + lin[:, None] * (np.array([.30, .185, .115]) * (1 + .25 * f1 + .10 * np.sign(np.sin(x * 420)) * .5)[:, None])      # jacket lining
    sh = m == B.SHOE      # canvas shoe with a rubber sole
    if sh.any():
        yy = y0 + .0; bs = sh & (wt > .8) & (y0 > .034) & (c[:, 0] > c[:, 2] * 1.7) & (c.mean(1) > .2); brown = np.median(c[bs], axis=0) * 1.12 if bs.sum() > 50 else np.array([.44, .245, .135]); rub = np.array([.80, .755, .66]); up = brown * (1 + .22 * f1 + .16 * f2)[:, None] * (.78 + .34 * top)[:, None]; so = rub * (1 + .10 * f1 + .10 * f2)[:, None] * (.62 + .42 * smooth(.0, .012, yy))[:, None]; so *= (1 - .55 * smooth(.0014, .0006, np.abs(yy - .0295)))[:, None]; so = np.where((nx[:, 1] < -.6)[:, None], np.array([.34, .25, .19]) * (1 + .16 * np.sin(q[:, 2] * 420))[:, None], so)
        e = smooth(.0385, .0365, yy); ss = up * (1 - e[:, None]) + so * e[:, None]; ss *= (1 - .55 * smooth(.0022, .0008, np.abs(yy - .0375)))[:, None]; stt = smooth(.0009, .0004, np.abs(yy - .0425)) * dash(np.arctan2(q[:, 0] - np.sign(q[:, 0]) * .19, q[:, 2] - .08) * .1, .005); ss = ss * (1 - .6 * stt[:, None]) + .6 * stt[:, None] * np.array([.86, .74, .56]); ss *= ((1 - groove * .8) * (1 - .6 * edge))[:, None]; s = np.where(sh[:, None], ss, s)
    sk = m == B.SKIN; ks = sk & (wt > .5); gain = face_skin * .93 / np.maximum(np.median(c[ks], axis=0), .05) if ks.any() else 1; c = np.where(sk[:, None], c * gain, c); s = np.where(sk[:, None], face_skin * .82, s)
    o = c * wt[:, None] + s * (1 - wt[:, None]); o *= (1 - (1 - smooth(.10, .85, ao)) * np.where(m == B.SHIRT, .30, np.where(wt > .5, .42, .55)))[:, None]
    # open collar and chest: the painter's own front view, skin, shirt and tee alike
    v0 = next(v for v in vv if v["s"] > 0); kz = smooth(.104, .090, np.abs(q0[:, 0])) * smooth(1.322, 1.338, y0) * smooth(1.530, 1.515, y0) * smooth(-.030, .0, q0[:, 2]) * smooth(-.75, -.45, n0[:, 2]) * (liner < .5); vis = B.seen(v0, q0, .012); cz = B.look(v0, q0) * .94 * ((.90 + .10 * vis) * (1 - .14 * (1 - smooth(.10, .85, ao))))[:, None]; o = o * (1 - kz[:, None]) + cz * kz[:, None]; o = np.clip(o, 0, 1)
    rough = np.select([J, L_, m == B.SHOE, m == B.SKIN], [.80, .86, .62, .60], .88) + .05 * f2; alb = np.zeros((SZ, SZ, 3), np.float32); alb[ok] = o
    # relief: the full model's folds, the paint's own strokes, the weave
    lum = cv2.GaussianBlur(alb.mean(2), (0, 0), 1.2) - cv2.GaussianBlur(alb.mean(2), (0, 0), 6); lum[~cv2.erode(ok.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)] = 0; gx, gy = cv2.Sobel(lum, cv2.CV_32F, 1, 0, scale=.25), cv2.Sobel(lum, cv2.CV_32F, 0, 1, scale=.25)
    nt = tnormal(lo, g, un, nx); nt[:, 0] += -np.clip(gx[ok] * 3.2, -.35, .35); nt[:, 1] += np.clip(gy[ok] * 3.2, -.35, .35); nt = un(nt); nor = np.zeros((SZ, SZ, 3), np.float32); nor[..., 2] = 1; nor[ok] = nt; orm = np.zeros((SZ, SZ, 3), np.float32); orm[ok] = np.c_[.35 + .65 * smooth(.05, .9, ao), rough, np.zeros(len(p))]
    done = ok.copy(); return bleed(alb, done, 24), bleed(nor * .5 + .5, done, 24), bleed(orm, done, 24), dict(base=base, ok=ok)

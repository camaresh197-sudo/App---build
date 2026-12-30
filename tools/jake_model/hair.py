"""Jake's hair, a mesh of its own: the shape of the 2-5 Jake's hair cut off his scan as a shell, its good front and back paint kept,
the smeared rest repainted as strands that run from the crown."""
import cv2, numpy as np
from kit import *
from texture import *
import body as B

CROWN = np.array([.045, 1.715, -.030])                                # where his hair parts (scan space)
# his hair seen from the side, traced off the scan: temple, sideburn, the whole patch in front of the ear, round the ear, nape: (z, y)
UNDER = np.array([(.0800, 1.632), (.0700, 1.600), (.0600, 1.578), (.0575, 1.550), (.0550, 1.520), (.0525, 1.491), (.0310, 1.4905), (.0285, 1.514), (.0200, 1.520), (.0060, 1.521), (-.0010, 1.528), (-.0060, 1.542), (-.0130, 1.562), (-.0220, 1.577), (-.0380, 1.584), (-.0540, 1.580), (-.0620, 1.566), (-.0610, 1.548), (-.0500, 1.532), (-.0300, 1.518), (-.0120, 1.513), (-.0340, 1.502), (-.0710, 1.488), (-.1000, 1.480), (-.1400, 1.476), (-.200, 1.476), (-.200, 1.90), (.30, 1.90), (.30, 1.655), (.0900, 1.655)])


from scipy.ndimage import map_coordinates


def shrink(poly, d):      # the same outline, d further in
    k = 4000; im = np.zeros((int(.52 * k), int(.52 * k)), np.uint8); cv2.fillPoly(im, [np.round((poly - [-.21, 1.40]) * k).astype(np.int32)], 255); im = cv2.copyMakeBorder(im, 1, 1, 1, 1, cv2.BORDER_REPLICATE); r = int(d * k); im = cv2.erode(im, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)), borderValue=255)[1:-1, 1:-1]; c = max(cv2.findContours(im, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)[:, 0]; return c / k + np.array([-.21, 1.40])


SIDE = shrink(UNDER, .0022)      # the shell stops just inside the painted hairline, and above the head's lower edge
_k = (SIDE[:, 0] < -.028) & (SIDE[:, 1] < 1.53); SIDE[_k, 1] = np.maximum(SIDE[_k, 1], 1.503)


def normals_split(m):
    w, n = weld(m["P"]); f = m["F"]; q = np.cross(m["P"][f[:, 1]] - m["P"][f[:, 0]], m["P"][f[:, 2]] - m["P"][f[:, 0]]); o = np.zeros((n, 3))
    for k in range(3): np.add.at(o, w[f[:, k]], q)
    return (o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-20))[w].astype(np.float32)


def pile(ms):
    P, F, b = [], [], 0
    for p, f in ms: P.append(p); F.append(f + b); b += len(p)
    return np.concatenate(P), np.concatenate(F)


def inside(poly, a, b):
    r = np.zeros(len(a), bool); q = np.roll(poly, -1, 0)
    for (x0, y0), (x1, y1) in zip(poly, q): c = (y0 > b) != (y1 > b); r ^= c & (a < (x1 - x0) * (b - y0) / (y1 - y0 if y1 != y0 else 1e-12) + x0)
    return r


class View:      # a straight picture of the scan's head from the front (s = 1) or behind (s = -1)
    def __init__(v, m, tex, s, px=4200, x0=-.17, x1=.17, y0=1.42, y1=1.80):
        P, F = m["P"], m["F"]; v.s, v.px, v.x0, v.y1 = s, px, x0, y1; W, H = int((x1 - x0) * px), int((y1 - y0) * px); z, i, w = raster(np.c_[(P[:, 0] - x0) * px, (y1 - P[:, 1]) * px, P[:, 2] * s], F, W, H); k = i >= 0; fi = F[i[k]]; ww = w[k][..., None]; v.c = np.zeros((H, W, 3), np.float32); v.nz = np.zeros((H, W), np.float32)
        v.c[k] = samp(tex, (m["UV"][fi] * ww).sum(1)); v.nz[k] = (m["N"][fi][..., 2] * w[k]).sum(1) * s; v.z = np.where(k, z, -9).astype(np.float32); hsv = cv2.cvtColor(v.c, cv2.COLOR_RGB2HSV); good = k & (hsv[..., 1] > .50) & (hsv[..., 2] < .86); v.cutout = cv2.GaussianBlur(cv2.morphologyEx((((hsv[..., 1] > .50) & (hsv[..., 2] < np.where(y1 - np.arange(H) / px < 1.657, .66, .9)[:, None])) | ~k).astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))).astype(np.float32), (0, 0), 2.2); v.alpha = cv2.GaussianBlur(((hsv[..., 1] > .50) | ~k).astype(np.float32), (0, 0), 2.2); step = cv2.dilate(v.z, np.ones((5, 5), np.uint8)) - cv2.erode(v.z, np.ones((5, 5), np.uint8)); v.hair = cv2.GaussianBlur(cv2.erode((good & (step < .012)).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(np.float32), (0, 0), 3)
        sure = cv2.erode((k & (hsv[..., 1] > .56) & (hsv[..., 2] < .62) & (hsv[..., 0] > 12) & (hsv[..., 0] < 36) & (v.c.mean(-1) > .06)).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0; v.hc = bleed(v.c * sure[..., None], sure, 60)      # hair colour alone, grown over its own edges
        if s > 0:      # a crack of the scan at the root of the middle strand
            cx, cy, rr = int((-.0165 - x0) * px), int((y1 - 1.637) * px), int(.013 * px); q = (slice(cy - rr, cy + rr), slice(cx - rr, cx + rr)); v.cutout[q] = np.maximum(v.cutout[q], cv2.GaussianBlur(cv2.morphologyEx((v.cutout[q] > .5).astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (45, 45))).astype(np.float32), (0, 0), 2))
        r_ = max(1, int(.0045 * px)); v.core = cv2.GaussianBlur(cv2.erode((v.hair > .5).astype(np.uint8), np.ones((2 * r_ + 1, 2 * r_ + 1), np.uint8)).astype(np.float32), (0, 0), r_ * .4) if s < 0 else v.hair * np.where((y1 - np.arange(H) / px < 1.657)[:, None], smooth(.60, .50, hsv[..., 2]), 1)
    def __call__(v, a, P):
        n = len(P); r = (n + 4095) // 4096; mx, my = np.zeros((2, r * 4096), np.float32); mx[:n] = (P[:, 0] - v.x0) * v.px - .5; my[:n] = (v.y1 - P[:, 1]) * v.px - .5; return cv2.remap(a, mx.reshape(r, 4096), my.reshape(r, 4096), cv2.INTER_LINEAR).reshape(r * 4096, *a.shape[2:])[:n]


def cut(m, tex, to_model, skin):
    """hair shell in model space with its scan-space points; skin: (points, faces) of the working head"""
    w, n = weld(m["P"]); fst = np.zeros(n, int); fst[w[::-1]] = np.arange(len(w))[::-1]; F = w[m["F"]]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]; P = m["P"][fst].astype(np.float64); F = F[P[F][:, :, 1].min(1) > 1.44]; P, F = split(P, F); n = len(P); N = normals(P, F); vf, vb = View(m, tex, 1), View(m, tex, -1)
    A, d = B.graph(F, n); x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]; Q = to_model(P); sk = Bvh(*skin); t, ww, dd = sk.near(Q); hit = sk.at(skin[0], t, ww); nn = sk.at(normals(*skin), t, ww); out = ((Q - hit) * nn).sum(1)
    side = inside(SIDE, z, y); line = np.interp(P[:, 0], [-.083, -.066, -.060, 0, .060, .066, .083], [1.606, 1.606, 1.6035, 1.6035, 1.6035, 1.606, 1.606]); h = np.where(z < .075, side, y > line)      # over the forehead the strands are cut out of the paint
    q = h.astype(float); q = B.smear(A, d, q, 3); h = q > .45; f = F[h[F].all(1)]; f = largest(f, n); m2 = keep(dict(P=Q, P0=P, F=F, S={}), f); X, P0, f = m2["P"], m2["P0"], m2["F"]; A, d = B.graph(f, len(X))
    # stray pimples of the scan off the sides and back
    calm = smooth(1.665, 1.640, P0[:, 1]) * smooth(.075, .045, P0[:, 2]); S_ = B.smear(A, d, X, 16); X = X * (1 - calm[:, None]) + S_ * calm[:, None]; X = B.smear(A, d, X, 2); X = B.trim(X, f, 14)
    # never under the skin; the edge itself goes under, so the shell has no visible gap
    rim = np.zeros(len(X), bool); rl = [l for l in B.rims(f) if len(l) > 8]; rim[np.concatenate(rl)] = True
    for _ in range(3): t, ww, _ = sk.near(X); hit = sk.at(skin[0], t, ww); nn = sk.at(normals(*skin), t, ww); s = ((X - hit) * nn).sum(1); X += nn * np.clip(.0034 - s, 0, .02)[:, None]; X = np.where(rim[:, None], X, B.smear(A, d, X, 1))
    t, ww, _ = sk.near(X); hit = sk.at(skin[0], t, ww); nn = sk.at(normals(*skin), t, ww); D = np.where(rim[:, None], hit - nn * .0025 - X, 0); X = X + D; print("hair shell: %d triangles, %d edges" % (len(f), len(rl))); t, ww, _ = sk.near(X); hit = sk.at(skin[0], t, ww); nn = sk.at(normals(*skin), t, ww); return dict(P=X.astype(np.float32), P0=P0.astype(np.float32), N=normals(X, f).astype(np.float32), F=f, off=((X - hit) * nn).sum(1).astype(np.float32), rim=rim, S={}), (vf, vb)


def split(P, F):      # every triangle into four
    e = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1); u, i = np.unique(e, axis=0, return_inverse=True); i = i.ravel() + len(P); k = len(F); a, b, c = i[:k], i[k:2 * k], i[2 * k:]; return np.r_[P, P[u].mean(1)], np.r_[np.c_[F[:, 0], a, c], np.c_[a, F[:, 1], b], np.c_[c, b, F[:, 2]], np.c_[a, b, c]].astype(np.int32)


def largest(f, n):
    from scipy.sparse.csgraph import connected_components as cc
    l = cc(B.coo_matrix((np.ones(len(f) * 2), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), (n, n)), False)[1][f[:, 0]]; return f[l == np.bincount(l).argmax()]


def flow(p, n):      # which way a strand lies at p on a surface facing n
    d = p - CROWN; d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6); low = smooth(1.70, 1.60, p[:, 1])[:, None]; d = d * (1 - .55 * low) + np.array([0, -1., 0]) * .55 * low; d -= n * (d * n).sum(1, keepdims=True); return d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)


def stubble(p):      # 0..1: hair on the skin at scan-space points
    k = 6000; im = np.zeros((int(.52 * k), int(.52 * k)), np.uint8); cv2.fillPoly(im, [np.round(np.c_[(UNDER[:, 0] + .21) * k, (UNDER[:, 1] - 1.40) * k]).astype(np.int32)], 255); im = cv2.GaussianBlur(im, (0, 0), .0011 * k).astype(np.float32) / 255
    j = (noise(p * [1, .10, 1], .0020, 31) - .5) * .009 + (noise(p * [1, .15, 1], .006, 32) - .5) * .006; j = j + smooth(-.045, -.075, p[:, 2]) * (.007 - .016 * np.clip(np.abs(p[:, 0]) / .055, 0, 1) ** 1.4); return map_coordinates(im, [(p[:, 1] + j - 1.40) * k, (p[:, 2] + .21) * k], order=1, mode='nearest')


def locks(p, v, fine, R=.105, step=.030, width=.024):
    """broad soft locks falling from the crown, upper over lower, in the tones of the painted hair. Returns colour, height"""
    C = np.array([0, 1.600, -.020]); a = CROWN - C; a /= np.linalg.norm(a); b = np.cross(a, [0, 0, 1.]); b /= np.linalg.norm(b); c = np.cross(a, b); d = p - C; d /= np.linalg.norm(d, axis=1, keepdims=True); th = np.arccos(np.clip(d @ a, -1, 1)); ph = np.arctan2(d @ b, d @ c) + .30 * np.sin(th * 1.9) + .16 * (noise(p, .050, 21) - .5); s = th * R; n = len(p)
    val, hgt, free = np.full(n, .34), np.zeros(n), np.ones(n); rows = int(np.ceil(s.max() / step)) + 1
    for i in range(-2, rows):
        cnt = max(6, int(round(2 * np.pi * np.sin(np.clip((i * step + .03) / R, .2, np.pi - .3)) * R / width))); rg = np.random.default_rng(700 + i); e, ln, bd, tn, ofs = rg.uniform(-.014, .014, cnt), rg.uniform(.075, .115, cnt), rg.uniform(-.8, .8, cnt), rg.uniform(0, 1, cnt), rg.uniform(0, 1); u0 = ph / (2 * np.pi) * cnt + ofs; j0 = np.floor(u0)
        for dj in (0, -1, 1):
            j = ((j0 + dj) % cnt).astype(int); q = (s - i * step - e[j]) / ln[j]; u = (u0 - j0 - dj - .5) * 2 - bd[j] * q * np.abs(q); w = 1.5 * np.sqrt(np.clip(1 - np.clip(q, 0, 1) ** 1.6, 0, 1)); hit = np.where((free > .01) & (q > 0) & (q < 1) & (np.abs(u) < w))[0]
            r = np.abs(u[hit]) / w[hit]; q_ = q[hit]; t = tn[j[hit]]; x = .42 + (.20 + .18 * t) * np.exp(-((q_ - .45 - .2 * (t - .5)) / .26) ** 2) * (1 - r ** 2); x -= .20 * smooth(.72, 1.0, r) * smooth(.02, .25, q_); k = smooth(1.0, .93, r) * smooth(0, .10, q_) * free[hit]; val[hit] = val[hit] * (1 - k) + x * k; hgt[hit] = hgt[hit] * (1 - k) + (np.sqrt(1 - r ** 2) * .8 + .5 * q_) * k; free[hit] *= 1 - k
    val += .055 * fine; val *= 1 - .30 * smooth(1.60, 1.49, p[:, 1]); im = v.c[(v.hair > .95) & (v.alpha > .95)]; hs = cv2.cvtColor(im[None].astype(np.float32), cv2.COLOR_RGB2HSV)[0]; im = im[(hs[:, 0] > 14) & (hs[:, 0] < 34) & (hs[:, 1] > .55)]; im = im[np.argsort(im.mean(1))]; im = im[int(.04 * len(im)):int(.90 * len(im))]; pal = np.array([x.mean(0) for x in np.array_split(im, 48)])
    x = np.clip(val, 0, 1) * 47; k = np.minimum(x.astype(int), 46); f = (x - k)[:, None]; return pal[k] * (1 - f) + pal[k + 1] * f, (hgt - hgt.mean()) / hgt.std()


def fill(im, ok):      # holes filled smoothly from what is round them, coarse to fine
    a, w = im * ok[..., None], ok.astype(np.float32); L = []
    while min(w.shape) > 6: L.append((a, w)); h, k = (w.shape[0] + 1) // 2, (w.shape[1] + 1) // 2; a, w = cv2.resize(a, (k, h), interpolation=cv2.INTER_AREA), cv2.resize(w, (k, h), interpolation=cv2.INTER_AREA)
    c = a / np.maximum(w, 1e-6)[..., None]
    for a, w in L[::-1]: u = cv2.resize(c, (w.shape[1], w.shape[0]), interpolation=cv2.INTER_LINEAR); k = np.clip(w * 4, 0, 1)[..., None]; c = a / np.maximum(w, 1e-6)[..., None] * k + u * (1 - k)
    return c.astype(np.float32)


def clean(v):      # the painted hair of one picture alone: skin, flecks, the stretched outline and everything that is not hair are filled from the strokes beside them
    H = v.c.shape[0]; y = (v.y1 - np.arange(H) / v.px)[:, None]; hs = cv2.cvtColor(v.c, cv2.COLOR_RGB2HSV); sil = (v.z > -5).astype(np.uint8); body = cv2.erode(sil, np.ones((19, 19), np.uint8)) > 0; low = y < (1.657 if v.s > 0 else 1.60)
    ok = body & (hs[..., 0] > 8) & (hs[..., 0] < 42) & (hs[..., 1] > np.where(low, .56, .47)) & (hs[..., 2] < np.where(low, .52 if v.s > 0 else .62, .90)) & (y > 1.478)
    w = ok.astype(np.float32); m = cv2.GaussianBlur(hs[..., 2] * w, (0, 0), 45) / np.maximum(cv2.GaussianBlur(w, (0, 0), 45), 1e-4); d = cv2.distanceTransform(sil, cv2.DIST_L2, 5); ok &= ~cv2.dilate(((hs[..., 2] < .72 * m) & (d < 85) & (y > 1.60)).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)      # dark flecks along the outline
    n, l, st, _ = cv2.connectedComponentsWithStats(cv2.erode(ok.astype(np.uint8), np.ones((7, 7), np.uint8))); return fill(v.c, l == 1 + st[1:, 4].argmax())


def paint(hi, lo, views, blockers, SZ=2048):
    """the two painted pictures (front, back) on all they can see, drawn strands in the narrow band at the sides between them"""
    from paint_body import texels, tnormal
    from paint_head import occl
    from scipy.spatial import cKDTree
    ok, g, un = texels(lo, SZ); vf, vb = views; p0 = g(lo["P0"]).astype(np.float64); q = g(lo["P"]); off = g(lo["off"][:, None])[:, 0]; A, d = B.graph(hi["F"], len(hi["P"])); d = np.maximum(d, 1)      # p0: the place in the pictures, run smoothly over each triangle so that strokes stay whole
    w, n = weld(lo["P"]); fst = np.zeros(n, int); fst[w[::-1]] = np.arange(len(w))[::-1]; f = w[lo["F"]]; Al, dl = B.graph(f, n); nl = corners(lo["P0"], lo["F"], w); ns = un(g(B.smear(Al, np.maximum(dl, 1), nl[fst].astype(float), 3)[w])); nz = ns[:, 2]
    t, ww, _ = Bvh(hi["P"], hi["F"]).near(q); at = lambda a: (a[hi["F"][t]] * ww[..., None]).sum(1); fr_ = smooth(-.10, .10, nz)[:, None]; pic = vf(clean(vf), p0) * fr_ + vb(clean(vb), p0) * (1 - fr_); cov = smooth(.12, .36, np.abs(nz))
    # the pictures' own broad colour carried on across the sides
    vi = hi["F"][t].ravel(); sm, cn = np.zeros((len(hi["P"]), 3)), np.zeros(len(hi["P"])); k = cov ** 2 + 1e-4; np.add.at(sm, vi, np.repeat(pic * k[:, None], 3, 0)); np.add.at(cn, vi, np.repeat(k, 3)); low = at((B.smear(A, d, sm, 160) / np.maximum(B.smear(A, d, cn, 160), 1e-9)[:, None]).astype(np.float32))
    b = np.where(cov < .995)[0]; pb, nb = p0[b], ns[b]; wob = (noise(pb, .030, 5) - .5)[:, None] * .5; L = [np.zeros(len(b)) for _ in range(3)]
    for sgn in (1, -1):      # strands: noise dragged along the flow, three widths; wide ones bend the narrow ones
        p = pb.copy()
        for j in range(26):
            f_ = flow(p, nb); f_ = f_ + np.cross(nb, f_) * wob; p = p + f_ * .0011 * sgn
            for i, (sc, sd) in enumerate(((.0080, 1), (.0036, 2), (.0018, 3))): L[i] += noise(p, sc, sd) * (1 - j / 26)
    L = [(a - a.mean()) / a.std() for a in L]; lk, hl_ = locks(pb, vf, .8 * L[1] + .6 * L[2]); r = lk.mean(1) / lk.mean(); side = low[b] * (np.clip(r, .4, 1.8) ** .55 * (1 + .10 * np.clip(L[0], -2, 2) + .07 * np.clip(L[1], -2, 2)))[:, None]
    o = pic.copy(); c_ = cov[b][:, None]; o[b] = pic[b] * c_ + side * (1 - c_); o *= (1 - .42 * (1 - smooth(.12, .85, at(occl(Bvh(*blockers), hi["P"].astype(np.float64), hi["N"].astype(np.float64), .035, 64)[:, None])[:, 0])))[:, None]
    # cut-out: strands of the fringe as painted
    ax = np.abs(p0[:, 0]); fr = smooth(.066, .074, p0[:, 2]) * smooth(1.660, 1.650, p0[:, 1]) * smooth(.10, .25, nz) * smooth(.020, .014, off) * np.maximum(smooth(.070, .062, ax), smooth(.30, .55, nz)); cu_ = vf(vf.cutout, p0) * np.maximum(smooth(.062, .054, ax), smooth(1.609, 1.616, p0[:, 1] + .004 * (noise(p0, .004, 41) - .5))); al = 1 - fr * np.maximum(smooth(.062, .054, ax), smooth(.011, .008, off)); al = al + cu_ * (1 - al)
    alb = np.zeros((SZ, SZ, 3), np.float32); alb[ok] = np.clip(o, 0, 1); alpha = np.ones((SZ, SZ), np.float32); alpha[ok] = al; alpha = bleed(np.where(ok, alpha, 1)[..., None].repeat(3, 2), ok, 4)[..., 0]; near = cv2.dilate((ok & (alpha < .5)).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0; alpha[~ok & ~near] = 1
    im = np.zeros((SZ, SZ), np.float32); h = (o.mean(1) - .3) * 7; h[b] = h[b] * cov[b] + (.5 * hl_ + .15 * L[1] + .10 * L[2]) * (1 - cov[b]); im[ok] = h; im = cv2.GaussianBlur(bleed(im[..., None].repeat(3, 2), ok, 8)[..., 0], (0, 0), SZ / 1400); gx, gy = cv2.Sobel(im, cv2.CV_32F, 1, 0, scale=.125), cv2.Sobel(im, cv2.CV_32F, 0, 1, scale=.125); k = .9 * SZ / 1024
    nt = tnormal(lo, g, un, un(at(hi["N"]) * .5 + un(g(lo["N"])) * .5)); nt[:, 0] -= np.clip(gx[ok] * k, -.40, .40); nt[:, 1] += np.clip(gy[ok] * k, -.40, .40); nor = np.zeros((SZ, SZ, 3), np.float32); nor[ok] = un(nt) * .5 + .5; return np.dstack([bleed(alb, ok, 24), alpha]), cv2.resize(bleed(nor, ok, 24), (1024, 1024), interpolation=cv2.INTER_AREA)

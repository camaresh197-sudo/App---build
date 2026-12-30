"""Beard, brows and lashes, each its own mesh over the skin: hide, recolour or swap them."""
import os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import trace as tr


def build(mesh, material, image, P, V, VN, T, TUV, f, d):
    tufts(mesh, material, image, P, V, VN, T, f); brows(mesh, material, image, P, V, VN, T); lashes(mesh, material, image, P, d, V, T); lid_edges(mesh, material, image, P, d); inner_corners(mesh, material, image, P, d, V, T)


S_ = lambda e0, e1, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - e0) / (e1 - e0), 0, 1))
HERE = os.path.dirname(os.path.abspath(__file__))


def spaced(R, gap):
    """indices of points kept so that none stands closer to another than its own gap"""
    big = float(gap.max()); cell, pick = {}, []
    for i, p in enumerate(R):
        g = tuple((p // big).astype(int)); near = [m for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for m in cell.get((g[0] + dx, g[1] + dy, g[2] + dz), ())]
        if not near or (np.linalg.norm(R[near] - p, axis=1) > gap[i]).all(): pick.append(i); cell.setdefault(g, []).append(i)
    return np.array(pick)


def measured(name, u, v, image):
    """correction read from the last comparison with the picture (calib.py), at picture points"""
    path = os.path.join(HERE, name)
    if not os.path.exists(path): return np.ones((len(u), 3))
    im = image(path, True); w, h = im.size; px = np.array(im.pixels[:], np.float32).reshape(h, w, -1)[::-1, :, :3]
    return px[np.clip(np.rint(v).astype(int), 0, h - 1), np.clip(np.rint(u).astype(int), 0, w - 1)] * 1.8 + .4


def tufts(mesh, material, image, P, V, VN, T, f):
    """the beard itself: cards of long thin hairs that run the way his run in the picture, in the colour they have there"""
    rng = np.random.default_rng(11); den, thick = f["beard"], f["thick"]; A = V[T]; area = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1) * (den[T].mean(1) > np.where((np.abs(A[:, :, 0].mean(1)) < .040) & (A[:, :, 1].mean(1) < -.12), np.where(A[:, :, 2].mean(1) < tr.fz(512), .30, .50), .10) * (1 - .7 * tr.bare_strip(A.mean(1))))
    k = rng.choice(len(T), 90000, p=area / area.sum()); b = rng.dirichlet([1, 1, 1], len(k)); at = lambda q: (q[T[k]] * (b[:, :, None] if q.ndim == 2 else b)).sum(1)
    R, N, D, H, d, tone, cov = at(V), at(VN), at(den), at(thick), at(f["flow"]), at(f["tone"]), at(f["cover"]); unit = lambda q: q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)
    line = tr.shave(R); ok = (line > .6) & ~((N[:, 2] < -.35) & (R[:, 2] > tr.fz(468.5)) & (np.abs(R[:, 0]) < .022)) & ~((np.abs(R[:, 0]) < 42 * tr.PX) & (R[:, 1] < -.12) & (R[:, 2] < tr.fz(524)) & (R[:, 2] > tr.EYE_Z - (np.interp(np.abs(R[:, 0]) / tr.PX, [24, 32], [538, 541.5]) - tr.EYE_PX) * tr.PX));      # none on the underside of the nose, nor in the shadow right under the lip (they show as dark ticks)
    R, N, D, H, d, tone, cov, line = [q[ok] for q in (R, N, D, H, d, tone, cov, line)]; D = np.where(line < 6, np.maximum(D, .8), D); full = S_(.42, .85, D); pick = spaced(R, .00232 * (1 + 1.1 * (1 - full)) * (1 + .30 * (1 - cov)) * np.where((N[:, 2] < -.45) | (R[:, 2] < tr.fz(600)), .78, 1) * np.where((np.abs(R[:, 0]) < .036) & (R[:, 2] > tr.fz(506)) & (R[:, 1] < -.12), np.interp(line, [0, 5], [.80, 1]), np.interp(line, [0, 6], [.42, 1])) * np.where((np.abs(R[:, 0]) < .036) & (R[:, 2] > tr.fz(506)) & (R[:, 1] < -.12), np.interp(np.abs(R[:, 0]), [0, .005, .014], [.52, .62, .82]), 1)); line = line[pick]; R, N, D, H, d, tone, full, cov = [q[pick] for q in (R, N, D, H, d, tone, full, cov)]; n = len(R); N = unit(N)
    x, z = R[:, 0], R[:, 2]; ax = np.abs(x); mous = (ax < .036) & (z > tr.fz(506)) & (R[:, 1] < -.12); under = N[:, 2] < -.55; burn = (ax > .056) & (z > tr.fz(478))
    tree = KDTree(n); [tree.insert(p, i) for i, p in enumerate(R)]; tree.balance()
    d = unit(d - N * (d * N).sum(1)[:, None]); side = np.cross(N, d); cheek = S_(74, 96, ax / tr.PX) * (~burn) * (~under) * S_(3, 13, line); patch_ = np.exp(-((ax / tr.PX / 24) ** 4) - ((z - tr.fz(552)) / (6 * tr.PX)) ** 2) * (R[:, 1] < -.12); calm = np.clip((1 - .15 * mous) * (1 - S_(66, 92, ax / tr.PX)) * (R[:, 1] < -.10) * (1 - S_(.30, .75, -N[:, 2])), 0, 1); seeds = spaced(R, .0052 + .0022 * cheek); st = KDTree(len(seeds)); [st.insert(R[s], i) for i, s in enumerate(seeds)]; st.balance(); own = np.array([st.find(p)[1] for p in R])
    turn = (rng.normal(0, .15, n) + rng.normal(0, .17, len(seeds))[own]) * (1 - .5 * calm) * np.interp(line, [0, 8], [.45, 1]); d = d * np.cos(turn)[:, None] + side * np.sin(turn)[:, None]; side = np.cross(N, d)      # neighbours lean together, as locks do
    L = np.interp(H, [.0010, .0022, .0036, .0055], [.0058, .0078, .0094, .0110]) * rng.uniform(.90, 1.10, n) * (.62 + .38 * full); L[mous] = rng.uniform(.0062, .0090, mous.sum()) * np.interp(ax[mous], [0, .008, .02, .036], [.95, 1.0, 1.0, 1.05]); L[burn] = rng.uniform(.0056, .0082, burn.sum()); L *= 1 + .28 * cheek + .12 * calm * ~mous
    corner = np.hypot(ax - 62 * tr.PX, z - tr.fz(517)); L *= np.clip((corner - .001) / .007, .35, 1); wide = .0050 * rng.uniform(.85, 1.2, n) * (.55 + .45 * full)
    L *= np.interp(line, [0, 9], [.65, 1]); low_ = np.exp(-((ax / tr.PX - 78) / 26) ** 2 - ((z - tr.fz(590)) / (16 * tr.PX)) ** 2); L *= 1 + .25 * low_; lift = rng.uniform(.36, .52, n); lift[mous] = rng.uniform(.26, .42, mous.sum()); lift[burn] = rng.uniform(.20, .34, burn.sum()); full_ = S_(14, 42, ax / tr.PX) * (1 - S_(102, 122, ax / tr.PX)); lift[under] = (rng.uniform(.20, .30, n) + .46 * full_)[under]; L[under] *= (1 + .12 * full_)[under]; chin = (N[:, 1] < -.4) & (z < tr.fz(575)); lift[chin] = rng.uniform(.14, .24, chin.sum()); L[chin] *= .92; lift += .14 * low_; jut_ = np.exp(-((z - tr.fz(606)) / (15 * tr.PX)) ** 2 - (ax / tr.PX / 48) ** 4) * (R[:, 1] < -.09); lift += .26 * jut_; L *= 1 + .15 * jut_;      # the jaw corners stand fuller, so the bottom is a round U
    tips = tr.shave(R + d * (L * np.cos(lift))[:, None]); cut_ = np.clip((line + 1.6) / np.maximum(line - tips, 1e-3), .30, 1); L *= cut_; wide *= cut_ ** .6 * np.interp(line, [0, 7], [.36, 1])      # no hair hangs over the shaved line
    lip_ = np.array(sorted(tr.LIP_TOP), float); hr = (tr.EYE_Z - R[:, 2]) / tr.PX + tr.EYE_PX; over_ = (ax < 61 * tr.PX) & (R[:, 1] < -.12) & (hr < np.interp(ax / tr.PX, lip_[:, 0], lip_[:, 1]) + 1)
    for _ in range(12):      # the moustache is trimmed above the lip (user): no hair hangs over it
        q = R + d * (L * np.cos(lift * .8))[:, None] + N * (L * np.sin(lift) * .8)[:, None]; ht = (tr.EYE_Z - q[:, 2]) / tr.PX + tr.EYE_PX; L = np.where(over_ & (ht > np.interp(np.abs(q[:, 0]) / tr.PX, lip_[:, 0], lip_[:, 1]) - .4), L * .88, L)
    edge_ = np.array(tr.CHIN_HAIR, float)
    for _ in range(14):      # round the chin off along the outline in the picture
        q = R + d * (L * np.cos(lift * .8))[:, None] + N * (L * np.sin(lift) * .8)[:, None]; hs = (tr.EYE_Z - q[:, 2]) / tr.PX + tr.EYE_PX + tr.DY; s = (q[:, 1] - tr.Y0) / tr.PX + tr.X0; dx = np.abs(q[:, 0]) / tr.PX
        out_ = (dx < 62) & (hs > 545) & ((s < np.interp(hs, edge_[:, 0], edge_[:, 1]) + (dx / 62) ** 2 * 16) | (hs > np.interp(s, edge_[4:, 1], edge_[4:, 0]) + 1)); L = np.where(out_, L * .86, L); lift = np.where(out_, lift * .90, lift)
    bow = rng.normal(0, .06, n) * L * (1 - .3 * calm)
    tip = R + d * L[:, None]; pull = tip[seeds][own] - tip; pull -= N * (pull * N).sum(1)[:, None]; pull *= np.minimum(1, .0028 / np.maximum(np.linalg.norm(pull, axis=1), 1e-9))[:, None] * ((.45 - .30 * calm) * (.25 + .75 * full))[:, None]
    rows = []
    for t, w in ((0, .80), (.36, 1.0), (.70, .92), (1, .62)):
        p = R + N * .00012 + d * (L * t * np.cos(lift * .8))[:, None] + N * (L * np.sin(lift) * (1.25 * t - .45 * t * t))[:, None] + side * (bow * np.sin(np.pi * t * .85))[:, None] + pull * t * t; rows += [p - side * (wide * w * .5)[:, None], p + side * (wide * w * .5)[:, None]]
    Vv = np.stack(rows, 1).reshape(-1, 3)
    u_, v_ = x / tr.PX + tr.CX, (tr.EYE_Z - z) / tr.PX + tr.EYE_PX; s_ = (R[:, 1] - tr.Y0) / tr.PX + tr.X0; wf = S_(.45, .85, -N[:, 1])[:, None]; fix = measured("man_calib_beard.png", u_, v_, image) * wf + measured("man_calib_beard_side.png", s_, v_ + tr.DY, image) * (1 - wf); un = S_(.28, .82, -N[:, 2] + rng.normal(0, .09, n))[:, None]; fix = fix * (1 - un) + un * 1.55
    gold = .08 - .03 * mous + .16 * np.exp(-((z - tr.fz(590)) / .011) ** 2) * (ax < .034); q = rng.random(n); kind = np.where(q < gold, 2, np.where(q < gold + .42, 1, 0)); skin_ = np.median(f["skin"], axis=0) ** 2.2; own_ = np.maximum((tone ** 2.2 - (1 - cov)[:, None] * skin_) / cov[:, None], tone ** 2.2 * .45); lum_ = lambda q: (q @ [.3, .6, .1])[:, None]; red_, gold_ = np.array([[.117, .054, .031]]), np.array([[.40, .235, .130]]); ref_ = red_ / lum_(red_) + (gold_ / lum_(gold_) - red_ / lum_(red_)) * ((1 - S_(52, 92, ax / tr.PX)) * (1 - .50 * mous))[:, None] * (1 - un); own_ = lum_(own_) * (.40 * own_ / lum_(own_) + .60 * ref_); fix = lum_(fix); col = own_ * fix; lum = col @ [.3, .6, .1]; col *= (np.minimum(lum, .36 - .13 * S_(1.0, .72, cov)) / np.maximum(lum, 1e-6))[:, None]      # hair without the skin seen between; never as pale as skin
    near_ = np.array([tree.find_n(p, 14)[rng.integers(0, 14)][1] for p in R]); col = .45 * col + .55 * col[near_]      # hairs of neighbouring spots mingle, so no hard step from pale to dark
    lip_edge = (ax < 40 * tr.PX) & (z > tr.fz(542)) & (z < tr.fz(526)) & (R[:, 1] < -.12); tuft_ = (ax < 24 * tr.PX) & (z < tr.fz(541)) & (z > tr.fz(550)) & (R[:, 1] < -.12); col[lip_edge] = np.median(col[tuft_], axis=0) * rng.uniform(.9, 1.15, (int(lip_edge.sum()), 1))      # the lip's own shadow is not hair colour
    hue = np.array([[1.05, .99, .93], [1.0, 1.0, 1.0], [.97, 1.0, 1.07]])[kind]; col = col * hue * (np.array([.86, 1.04, 1.36])[kind] * (1 - calm) + np.array([.96, 1.02, 1.17])[kind] * calm)[:, None] * (1 + calm[:, None] * np.array([[.0, -.01, .09]])) * (1 - .10 * calm - .10 * mous * calm - .28 * patch_)[:, None] * (1 + rng.normal(0, .07, n))[:, None] / .66
    shade = (np.tile([.62, .92, 1.08, 1.18], (n, 1)) * (1 - calm)[:, None] + np.tile([.80, .95, 1.03, 1.08], (n, 1)) * calm[:, None]).repeat(2, 1).reshape(-1, 1); c = np.where((kind == 2) | (full < .45) | (rng.random(n) > .74 + .26 * (cov - .35) / .45), rng.integers(6, 8, n), rng.integers(0, 6, n)); c = np.where(((line < 6) & (rng.random(n) < .75)) | (rng.random(n) < S_(.88, .62, cov)), rng.integers(6, 8, n), c); flip = rng.random(n) < .5; F, uv = [], []
    for i in range(n):
        u0, u1 = c[i] / 8 + .003, (c[i] + 1) / 8 - .003
        if flip[i]: u0, u1 = u1, u0
        for r, (v0, v1) in enumerate(((.998, .64), (.64, .30), (.30, .003))): a_ = i * 8 + r * 2; F.append([a_, a_ + 2, a_ + 3, a_ + 1]); uv += [[u0, v0], [u0, v1], [u1, v1], [u1, v0]]
    soft_ = calm > rng.uniform(.3, .7, n); tn = np.repeat(col, 8, 0) * shade; nn = np.repeat(N, 8, 0); F, uv = np.array(F).reshape(n, 3, 4), np.array(uv).reshape(n, 3, 4, 2)
    for name, pick_ in (("tuft", ~soft_), ("tuft_calm", soft_)):
        i_ = np.flatnonzero(pick_); keep = np.repeat(pick_, 8); new = np.cumsum(keep) - 1
        mesh(name + "s", Vv[keep], new[F[i_]].reshape(-1, 4).tolist(), uv[i_].reshape(-1, 2).tolist(), material(name + "s", image(P(name)), cut=.34, rough=.62, spec=.0, vcol=True), normals=nn[keep], tone=tn[keep])
    print("BEARD cards", n, "of them calm", int(soft_.sum()), "triangles", n * 6)


def rim_line(S, ids, up, upper, side, n):
    k = ids[up == upper]; k = k[np.argsort(S[k, 0] * side)]; tl = np.array(sorted(tr.LID_UP if upper else tr.LID_LO), float); q = np.stack([S[k, 0] * side / tr.PX, (tr.EYE_Z - S[k, 2]) / tr.PX + tr.EYE_PX], 1)
    a, b = tl[:-1], tl[1:] - tl[:-1]; t = np.clip(((q[:, None] - a) * b).sum(2) / (b * b).sum(1), 0, 1); far = np.linalg.norm(q[:, None] - a - b * t[..., None], axis=2).min(1); k = k[(far < np.where(upper | (q[:, 0] > 60), 1.4, 9)) | (q[:, 0] > 90)]      # only points on the lid's edge (measured square to it: at the blunt outer end it runs steeply), not those round the pink corner
    p = S[k].copy(); t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; t /= t[-1]; q = np.linspace(0, 1, n); p = np.stack([np.interp(q, t, p[:, i]) for i in range(3)], 1)
    for _ in range(4): p[1:-1] = .5 * p[1:-1] + .25 * (p[:-2] + p[2:])
    return p, q


def lid_edges(mesh, material, image, P, d):
    """the lids are not paper: a soft round edge runs along both, so from the side they wrap the eye"""
    S, up = d["S"], d["rimup"]; c = d["ball"][:3]; mat = material("lid", image(P("white")), rough=.9, spec=.0, vcol=True); wet = material("wet", image(P("white")), rough=.3, spec=.4, vcol=True); m = 8
    for side, ids in ((1, d["rim"]), (-1, d["rimr"])):
        for upper in (True, False):
            p, q = rim_line(S, ids, up, upper, side, 40); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); out = p - c * [side, 1, 1]; out -= t * (out * t).sum(1)[:, None]; out /= np.linalg.norm(out, axis=1, keepdims=True); b = np.cross(t, out)
            rad = (.00040 if upper else .00034) * (.08 + .92 * np.clip(np.sin(np.pi * q), 0, 1) ** .7); mid = p + out * (rad * (.75 if upper else .35))[:, None] + [0, .00018, 0]; a = np.linspace(0, 2 * np.pi, m, endpoint=False)
            Vv = (mid[:, None] + rad[:, None, None] * (out[:, None] * np.cos(a)[None, :, None] + b[:, None] * np.sin(a)[None, :, None])).reshape(-1, 3); N = Vv - np.repeat(mid, m, 0)
            tone = np.array([92, 62, 52] if upper else [168, 124, 114], float) / 255; tone = np.tile(tone ** 2.2, (len(Vv), 1)); tone *= np.repeat(1 + 1.1 * np.clip(1 - q / .45, 0, 1), m)[:, None] if upper else 1; F, uv = [], []
            for j in range(len(p) - 1):
                for i_ in range(m):
                    a0, a1 = j * m + i_, j * m + (i_ + 1) % m; F.append([a0, a1, a1 + m, a0 + m]); uv += [[.5, .5]] * 4
            mesh("lid", Vv, F, uv, mat, normals=N, tone=tone)
            e = p + [0, 0, (-.4 if upper else 1.6) * tr.PX] * np.clip(np.sin(np.pi * q), 0, 1)[:, None] ** .6; e = e - c * [side, 1, 1]; e = c * [side, 1, 1] + e / np.linalg.norm(e, axis=1, keepdims=True) * (d["ball"][3] - .0002); e = p + (e - p) * np.clip((np.abs(p[:, 0]) / tr.PX - 45) / 11, .03, 1)[:, None]      # the wet inner edge: from the lid back onto the eyeball, so no slit is left
            k = np.linspace(0, 1, 5)[None, :, None]; Vv = (p[:, None] * (1 - k) + e[:, None] * k + (out * np.minimum(rad, .0003)[:, None])[:, None] * np.sin(np.pi * k)).reshape(-1, 3); q_ = Vv - c * [side, 1, 1]; l_ = np.linalg.norm(q_, axis=1, keepdims=True); Vv = c * [side, 1, 1] + q_ / l_ * np.maximum(l_, (q_[:, :1] * side > -26 * tr.PX) * d["ball"][3] + np.tile([.0006, .0006, .0005, .0003, -.0002], len(p))[:, None]); F, uv = [], []; N = np.repeat(out[:, None] * .8 + np.array([0, -.5, -.3 if upper else .5]), 5, 1).reshape(-1, 3)
            for j in range(len(p) - 1):
                if abs(p[j, 0]) < 45 * tr.PX: continue      # nearer the nose inner_corners closes the gap
                for i_ in range(4): a0 = j * 5 + i_; F.append([a0, a0 + 1, a0 + 6, a0 + 5][::side if upper else -side]); uv += [[.5, .5]] * 4
            mesh("lid", Vv, F, uv, wet, normals=N, tone=np.tile((np.array([118, 74, 64] if upper else [172, 128, 118], float) / 255) ** 2.2, (len(Vv), 1)) * np.repeat(1 - .38 * np.clip((q - .55) / .35, 0, 1), 5)[:, None])


def brows(mesh, material, image, P, V, VN, T):
    """brow hairs standing where the picture has them, running the way they run there"""
    b_ = np.load(P("brow").replace(".png", ".npz")); rng = np.random.default_rng(5); A = V[T]; mid = A.mean(1); h_ = (tr.EYE_Z - mid[:, 2]) / tr.PX + tr.EYE_PX; d_ = np.abs(mid[:, 0]) / tr.PX; near = (h_ > 305) & (h_ < 376) & (d_ > 12) & (d_ < 142) & (mid[:, 1] < -.085) & (VN[T].mean(1)[:, 1] < .1); T = T[near]; A = V[T]; area = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1)
    k = rng.choice(len(T), 60000, p=area / area.sum()); b = rng.dirichlet([1, 1, 1], len(k)); R = (V[T[k]] * b[:, :, None]).sum(1); N = (VN[T[k]] * b[:, :, None]).sum(1); N /= np.linalg.norm(N, axis=1, keepdims=True); sx = np.sign(R[:, 0])
    def read(name, q, at):
        m = b_[name]; i, j = np.rint(q[:, 1] - at[1]).astype(int), np.rint(q[:, 0] - at[0]).astype(int); ok = (i >= 0) & (j >= 0) & (i < m.shape[0]) & (j < m.shape[1]); v = m[np.clip(i, 0, m.shape[0] - 1), np.clip(j, 0, m.shape[1] - 1)]; return np.where(ok if v.ndim == 1 else ok[:, None], v, 0)
    qf, qs = tr.to_front(R), tr.to_side(R); D = read("dens", qf, b_["at"]); wf = S_(.20, .60, -N[:, 1]); D = D * wf + read("dens_s", qs, b_["at_s"]) * (1 - wf); D = D * np.interp(np.abs(R[:, 0]) / tr.PX, [22, 42], [.62, 1]); keep = rng.random(len(D)) < D ** 1.3 - .05; R, N, D, qf, sx = [q[keep] for q in (R, N, D, qf, sx)]
    pick = spaced(R, .00074 * (1 + .8 * (1 - D))); R, N, D, qf, sx = [q[pick] for q in (R, N, D, qf, sx)]; n = len(R); run, tone = read("run", qf, b_["at"]), read("tone", qf, b_["at"]); d = np.abs(R[:, 0]) / tr.PX
    lean = np.stack([sx * np.interp(d, [18, 30, 45, 140], [.25, .55, 1, 1]), np.interp(d, [18, 30, 45, 80, 110, 135], [1.0, .75, .28, .10, -.20, -.55])], 1); run = np.stack([run[:, 0], -run[:, 1]], 1); run = np.where((run * lean).sum(1)[:, None] < 0, -run, run); run = .55 * run + .45 * lean / np.linalg.norm(lean, axis=1, keepdims=True)
    e = np.stack([run[:, 0], np.zeros(n), run[:, 1]], 1); e -= N * (e * N).sum(1)[:, None]; e /= np.linalg.norm(e, axis=1, keepdims=True); side = np.cross(N, e); a = rng.normal(0, .17, n); e = e * np.cos(a)[:, None] + side * np.sin(a)[:, None]; side = np.cross(N, e)
    L = np.interp(d, [18, 40, 90, 130], [.0060, .0078, .0074, .0048]) * rng.uniform(.65, 1.15, n) * (.6 + .4 * D); lift = rng.uniform(.10, .30, n); bow = rng.normal(0, .07, n) * L; at = lambda t: R - N * .0001 + e * (L * t * np.cos(lift))[:, None] + N * (L * np.sin(lift) * (1.3 * t - .8 * t * t))[:, None] + side * (bow * np.sin(np.pi * t * .85))[:, None]
    wide = side * (rng.uniform(.00007, .00011, n))[:, None]; Vv = np.stack([at(0) - wide, at(0) + wide, at(.5) - wide * .9, at(.5) + wide * .9, at(1)], 1).reshape(-1, 3); F = [f_ for i in range(0, n * 5, 5) for f_ in ([i, i + 2, i + 3, i + 1], [i + 2, i + 4, i + 3])]; uv = [[.5, .5]] * (n * 7)      # every hair is a sliver of its own: cards of several showed as dashes
    pale = rng.random(n) < np.interp(d, [28, 50, 90, 125], [.05, .24, .36, .14]); col = np.clip(tone, .05, 1) ** 2.2 * np.where(pale, rng.uniform(1.15, 1.75, n), rng.uniform(.50, .98, n))[:, None] * np.where(pale[:, None], [1.02, .97, .86], [1.0, .97, .94]); blond = np.array([.58, .39, .22]) * rng.uniform(.6, 1.0, n)[:, None]; col = np.where((pale & (d > 42))[:, None], .55 * col + .45 * blond, col); lum = col @ [.3, .6, .1]; col *= (np.minimum(lum, np.interp(d, [30, 60], [.12, .30])) / np.maximum(lum, 1e-6))[:, None]; mesh("brows", Vv, F, uv, material("brows", image(P("white")), rough=.6, spec=.1, vcol=True), normals=np.repeat(N, 5, 0), tone=np.repeat(col, 5, 0)); print("BROW hairs", n, "triangles", n * 3)


def lashes(mesh, material, image, P, d, V, T):
    """thin round tapered hairs, seen from the front and the side alike: upper ones reach forward and curl up, lower ones are short and pale"""
    S, up = d["S"], d["rimup"]; c = d["ball"][:3]; mat = material("lash", image(P("white")), rough=.7, spec=.1, vcol=True); rng = np.random.default_rng(3); near = (np.abs(V[T][:, :, 2].mean(1) - tr.EYE_Z) < .03) & (V[T][:, :, 1].mean(1) < -.10); tree = BVHTree.FromPolygons(V.tolist(), T[near].tolist()); ring = np.stack([np.cos(np.arange(3) * 2.0944), np.sin(np.arange(3) * 2.0944)], 1); s_ = np.array([0, .34, .70, 1.0])
    for side, ids in ((1, d["rim"]), (-1, d["rimr"])):
        for upper, n, size, tone in ((True, 110, .0068, (64, 43, 32)), (False, 56, .0021, (124, 90, 74))):
            p, q = rim_line(S, ids, up, upper, side, n); q = np.clip(q + rng.uniform(-.5, .5, n) / n, 0, 1); p = np.stack([np.interp(q, np.linspace(0, 1, n), p[:, a]) for a in range(3)], 1); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); out = p - c * [side, 1, 1]; out /= np.linalg.norm(out, axis=1, keepdims=True)
            L = size * (.50 + .50 * np.sin(np.pi * np.clip(q * .82 + .10, 0, 1))) * (.80 + .28 * q) * np.clip((.975 - q) / .13, 0, 1) ** .6 * np.clip((np.abs(p[:, 0]) / tr.PX - (46 if upper else 52)) / (10 if upper else 16), 0, 1) * rng.uniform(.68, 1.10, n); fwd = out * np.stack([.8 - .5 * np.clip((q - .6) / .3, 0, 1), np.ones(n), np.full(n, .10)], 1) + [0, -.75, 0]; fwd /= np.linalg.norm(fwd, axis=1, keepdims=True)
            fan = side * ((q - .42) * .45 + rng.normal(0, .09, n)); fan += (fan[(np.arange(n) // 3 * 3 + 1).clip(0, n - 1)] - fan) * .6; Vv, F, uv = [], [], []      # three by three they lean together
            for k in np.flatnonzero(L > .0006):
                lift = (-.20 * s_ + .37 * s_ ** 2) if upper else (-.95 * s_ + .12 * s_ ** 2); go = fwd[k] * (s_ * (.95 if upper else .16))[:, None] + np.array([0, 0, 1.0]) * lift[:, None] + np.array([1.0, 0, 0]) * (fan[k] * s_ ** 1.3)[:, None]; m = p[k] + out[k] * (.0004 if upper else .0005) + go * L[k]
                deep = 0      # no lash sinks into the lid's skin: the whole hair leans out, so it keeps its curve
                for a in range(1, 4):
                    h_ = tree.ray_cast(Vector((m[a, 0], -1, m[a, 2])), Vector((0, 1, 0)))[0]
                    if h_ is not None: deep = max(deep, (m[a, 1] - h_[1] + .0002 + (.0009 if upper else .0007) * s_[a]) / s_[a])
                m[:, 1] -= min(deep, .006 if upper else .0012) * s_
                e1 = t[k]; e2 = np.cross(t[k], fwd[k]); b = len(Vv); r = (.00013 if upper else .000075) * (1 - .8 * s_)
                for a in range(3): Vv += [m[a] + r[a] * (e1 * x + e2 * y) for x, y in ring]
                Vv.append(m[3])
                for a in range(2):
                    for i in range(3): u, v = b + a * 3 + i, b + a * 3 + (i + 1) % 3; F.append([u, v, v + 3, u + 3]); uv += [[.5, .5]] * 4
                for i in range(3): F.append([b + 6 + i, b + 6 + (i + 1) % 3, b + 9]); uv += [[.5, .5]] * 3
            mesh("lash", np.array(Vv), F, uv, mat, tone=np.tile((np.array(tone, float) / 255) ** 2.2, (len(Vv), 1)))


def corner_edges(d, x, side):
    """depth of the lower and upper lid edge at x px from the middle, near the nose"""
    y_ = []
    for upper in (False, True): p, _ = rim_line(d["S"], d["rim" if side > 0 else "rimr"], d["rimup"], upper, side, 40); a = np.abs(p[:, 0]) / tr.PX; o = np.argsort(a); y_.append(np.interp(x, a[o], p[o, 1]))
    return y_


def inner_corners(mesh, material, image, P, d, V_, T_):
    """the inner corner of each eye: one smooth wet skin tucked under both lids, red in the very corner, running out under the white of the eyeball"""
    c, br = d["ball"][:3], d["ball"][3]; mat = material("corner", image(P("white")), rough=.16, spec=.10, vcol=True); nu, nv = 35, 17; x = np.linspace(35.4, 55.4, nu); lu, ll = [np.array(sorted(q), float) for q in (tr.LID_UP, tr.LID_LO)]; v = np.r_[-.25, np.linspace(0, 1, nv - 2), 1.25]
    near = (np.abs(V_[T_][:, :, 2].mean(1) - tr.EYE_Z) < .02) & (V_[T_][:, :, 1].mean(1) < -.13); tree = BVHTree.FromPolygons(V_.tolist(), T_[near].tolist())
    for side in (1, -1):
        lo, up = corner_edges(d, x, side); h0, h1 = np.interp(x, ll[:, 0], ll[:, 1]), np.interp(x, lu[:, 0], lu[:, 1]); q_ = 1 - S_(42, 47, x)
        skin = lambda h: np.array([(lambda o: -.15 if o is None else o[1])(tree.ray_cast(Vector((a * tr.PX * side, -1, tr.fz(b))), Vector((0, 1, 0)))[0]) for a, b in zip(x, h)]) + .0003
        lo, up = [e * (1 - q_) + np.minimum(e, np.convolve(np.pad(skin(h), 2, "edge"), np.ones(5) / 5, "valid")) * q_ for e, h in ((lo, h0 + .9), (up, h1 - .9))]      # in the very corner it lies just under the skin round it, or a dark hole is left
        X, V = np.meshgrid(x, v, indexing="ij"); k = np.clip(V, 0, 1); under = np.maximum(-V, V - 1) .clip(0) * 4
        H = h0[:, None] * (1 - k) + h1[:, None] * k + np.where(V < 0, 1.0, -1.0) * under; Z = tr.fz(H); edge = lo[:, None] * (1 - k) + up[:, None] * k; ball = c[1] - np.sqrt(np.maximum(br ** 2 - (X * tr.PX - c[0]) ** 2 - (Z - c[2]) ** 2, 1e-8)); bow = 4 * k * (1 - k)
        Y = edge + .0002 + .0007 * bow * (1 - S_(46, 50, X)) - .0005 * np.exp(-((X - 41.4) / 2.2) ** 2 - ((k - .45) / .26) ** 2) + .0007 * under + .0006 * (1 - S_(35.4, 37.4, X)); w = S_(46, 52, X); Y = Y * (1 - w) + (ball + .0002) * w + .0010 * S_(50.5, 55.4, X)
        red, rose, lid_ = [np.array(q, float) / 255 for q in ((166, 100, 88), (196, 154, 143), (164, 114, 100))]; white = tr.eye_white(X, H + 7 * (1 - S_(44.5, 49.3, X))); f1, f2, e_ = S_(40.5, 44, X)[..., None], S_(42.5, 48.5, X)[..., None], (1 - S_(.0, .20, np.minimum(k, 1 - k)))[..., None] * (1 - S_(46, 50, X))[..., None]
        col = red * (1 - f1) + rose * f1; col = col * (1 - f2) + white * f2; col = col * (1 - .7 * e_) + lid_ * .7 * e_; col = col * (1 - .22 * (1 - S_(0, .4, 1 - k)) * (1 - S_(44, 48, X)))[..., None]      # the upper lid throws a little shade
        wet_ = np.exp(-(((X - 41.6) / .55) ** 2 + ((k - .40) / .10) ** 2)) + .8 * np.exp(-(((X - 44.4) / .75) ** 2 + ((k - .30) / .06) ** 2)); col = col + (np.array([.96, .84, .80]) - col) * (.75 * wet_)[..., None]      # two small wet lights
        Q = np.stack([X * tr.PX, Y, Z], -1); N = np.cross(np.gradient(Q, axis=0), np.gradient(Q, axis=1)); N *= np.where(N[..., 1:2] > 0, -1, 1) / np.linalg.norm(N, axis=-1, keepdims=True); B = Q - c; B /= np.linalg.norm(B, axis=-1, keepdims=True); f3 = S_(43.5, 48.5, X)[..., None]; N = N * (1 - f3) + B * f3; N = (N / np.linalg.norm(N, axis=-1, keepdims=True) * [side, 1, 1]).reshape(-1, 3)      # lit like the eyeball where it meets it
        Vv = np.stack([X * tr.PX * side, Y, Z], -1).reshape(-1, 3); F = [[i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1][::side] for i in range(nu - 1) for j in range(nv - 1)]
        mesh("corner", Vv, F, [[.5, .5]] * (len(F) * 4), mat, normals=N, tone=col.reshape(-1, 3) ** 2.2)

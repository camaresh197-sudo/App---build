"""His hair: tapered locks of strands rooted on the scalp. They follow the way it falls in the picture, stand out as far as the front and side outlines,
stop along the traced hairline, and a few fringe locks are laid where the front view shows them."""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import trace as tr

NSEG = 6
FRINGE = [[(1345, 170), (1320, 225), (1296, 270)], [(1332, 166), (1298, 222), (1262, 262), (1232, 286)], [(1300, 160), (1262, 214), (1216, 262), (1194, 288)],
          [(1282, 162), (1226, 204), (1182, 250), (1164, 290)], [(1252, 166), (1190, 204), (1146, 254), (1138, 294)], [(1214, 172), (1152, 214), (1122, 270), (1126, 322)],
          [(1352, 170), (1342, 214), (1318, 250), (1302, 268)], [(1356, 170), (1378, 224), (1394, 262), (1408, 286)], [(1384, 178), (1422, 232), (1434, 286), (1440, 334)],
          [(1268, 176), (1256, 226), (1244, 262), (1222, 292)], [(1320, 160), (1286, 205), (1258, 240), (1236, 252)]]      # front-view pixels, root to tip


def S_(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def inside(poly, p):
    a = poly; b = np.roll(poly, -1, 0); x, y = p[:, 0, None], p[:, 1, None]
    c = (a[:, 1] > y) != (b[:, 1] > y); xi = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / np.where(b[:, 1] == a[:, 1], 1e-9, b[:, 1] - a[:, 1]); return ((x < xi) & c).sum(1) % 2 == 1


def reach(poly, o, d):
    """how far from o along d until the outline is crossed (0 when o is already outside)"""
    a = poly; e = np.roll(poly, -1, 0) - a; w = a[None] - o[:, None]; den = d[:, None, 0] * e[None, :, 1] - d[:, None, 1] * e[None, :, 0]; den = np.where(np.abs(den) < 1e-12, 1e-12, den)
    t = (w[..., 0] * e[None, :, 1] - w[..., 1] * e[None, :, 0]) / den; s = (w[..., 0] * d[:, None, 1] - w[..., 1] * d[:, None, 0]) / den
    t = np.where((t > 0) & (s >= 0) & (s <= 1), t, np.inf).min(1); return np.where(inside(poly, o) & np.isfinite(t), t, 0)


def side_m(pts):
    return np.array([(tr.py(x), tr.fz(y - tr.DY)) for x, y in pts])


SIDE_OUT = side_m(tr.HAIR_SIDE + [(450, 580), (200, 420)])
SIDE_REGION = side_m([(150, 0), (700, 0), (700, 546)] + tr.HAIRLINE_SIDE[::-1] + [(150, 285)])
_f = tr.HAIR_FRONT + [(440, 150), (520, 125), (600, 95)]
FRONT_OUT = np.array([(d * tr.PX, tr.fz(y)) for y, d in _f] + [(-d * tr.PX, tr.fz(y)) for y, d in _f[::-1]])


def envelope(p, n):
    """how far the hair stands off the skin here, read from the two outlines"""
    ds = n[:, 1:]; ls = np.maximum(np.linalg.norm(ds, axis=1), 1e-6); df = n[:, [0, 2]]; lf = np.maximum(np.linalg.norm(df, axis=1), 1e-6)
    ts = reach(SIDE_OUT, p[:, 1:], ds / ls[:, None]) / np.maximum(ls, .5); tf = reach(FRONT_OUT, p[:, [0, 2]], df / lf[:, None]) / np.maximum(lf, .5)
    a = n[:, 1] ** 2 + .35 * n[:, 2] ** 2; b = n[:, 0] ** 2 + .35 * n[:, 2] ** 2; t = np.clip((a * ts + b * tf) / np.maximum(a + b, 1e-6), .0025, .032)
    return np.minimum(t, .0045 + .030 * S_(tr.fz(430), tr.fz(330), p[:, 2]) + .030 * S_(-.02, .01, p[:, 1]))      # sideburns lie close


def build(mesh, material, image, P, V, VN, T, f, tones):
    rng = np.random.default_rng(7); bvh = BVHTree.FromPolygons(V.tolist(), T.tolist()); sc = f["scalp"]

    def near(q):
        h, n, i, _ = bvh.find_nearest(Vector(q)); w = VN[T[i]].mean(0); w = w / np.linalg.norm(w); return np.array(h), w

    A = V[T]; area = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1); area = area * ((sc[T] > .55).all(1))
    k = rng.choice(len(T), 40000, p=area / area.sum()); b = rng.dirichlet([1, 1, 1], len(k)); R = (V[T[k]] * b[:, :, None]).sum(1)
    cell, pick, r = {}, [], .0053
    for i, p in enumerate(R):                                                   # even spacing
        g = tuple((p // r).astype(int)); nb = [m for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for m in cell.get((g[0] + dx, g[1] + dy, g[2] + dz), ())]
        if all(np.linalg.norm(p - R[m]) > r for m in nb): pick.append(i); cell.setdefault(g, []).append(i)
    R = R[pick]; top = V[:, 2].max(); W = near((.014, -.035, top + .02))[0]                        # the crown it grows out from

    def flow(s, n):
        x, y, z = s; d = unit(s - W)
        front = S_(-.065, -.11, y) * S_(1.695, 1.725, z); left = S_(.018, .042, x); side = S_(.048, .070, abs(x)) * (1 - .6 * front); back = S_(-.035, .005, y) * S_(1.755, 1.72, z)
        fr = np.array([-.95, -.85, -.20]) * (1 - left) + np.array([.60, -.55, -.60]) * left
        d = d * (1 - front) + fr * front; d = d * (1 - side) + np.array([0, .50, -1.0]) * side; d = d * (1 - back * (1 - side)) + np.array([0, .10, -1.0]) * back * (1 - side)
        return unit(d - n * (d @ n))

    wv = rng.normal(size=(2, 5, 3)) * 110; wp = rng.uniform(0, 6.28, (2, 5))
    wave = lambda p, i: float(np.sin(wv[i] @ p + wp[i]).sum()) / 1.6            # neighbours lean and curl together

    locks = []                                                                  # (points, normals, width, lift share, flick)

    def grow(root, ln, width, share, flick, turn, curl, lay=0.0):
        s, n = near(root); pts, nrm = [s], [n]
        for i in range(1, NSEG + 1):
            d = flow(s, n); side = np.cross(n, d); a = turn + curl * (i / NSEG - .5); d = d * np.cos(a) + side * np.sin(a)
            s, n = near(s + d * ln / NSEG); pts.append(s); nrm.append(n)
        locks.append([np.array(pts), np.array(nrm), width, share, flick, lay, None])

    for p in R:
        x, y, z = p
        front = S_(-.065, -.11, y) * S_(1.695, 1.725, z); side = S_(.048, .070, abs(x)); low = S_(1.66, 1.615, z); burn = side * S_(1.70, 1.665, z) * S_(-.045, -.07, y)
        if burn > .5: continue
        ln = .060 + .016 * front; ln = ln * (1 - side) + .042 * side; ln = ln * (1 - low) + .028 * low; ln = ln * (1 - burn) + .022 * burn
        wd = .0094 * (1 - .30 * side) * (1 - .35 * burn)
        grow(p, ln * rng.uniform(.8, 1.2), wd * rng.uniform(.8, 1.2), rng.uniform(.35, 1.0) ** .7 * (1 - .45 * side * S_(1.73, 1.675, z)), rng.uniform(0, .006) if rng.random() < .45 else 0, wave(p, 0) * .26 + rng.normal() * .07, wave(p, 1) * .75 + rng.normal() * .18)
    A2 = V[T]; mid_ = A2.mean(1); zone = (sc[T] > .25).any(1) & (np.abs(mid_[:, 0]) > .05) & (mid_[:, 2] > 1.635) & (mid_[:, 2] < 1.708) & (mid_[:, 1] < -.02); ar2 = np.linalg.norm(np.cross(A2[:, 1] - A2[:, 0], A2[:, 2] - A2[:, 0]), axis=1) * zone
    if ar2.sum() > 0:
        k2 = rng.choice(len(T), 6000, p=ar2 / ar2.sum()); b2 = rng.dirichlet([1, 1, 1], len(k2)); taken = []
        for p in (V[T[k2]] * b2[:, :, None]).sum(1):
            if all(np.linalg.norm(p - q_) > .0033 for q_ in taken): taken.append(p); grow(p, rng.uniform(.012, .021), rng.uniform(.0032, .0044), rng.uniform(.08, .28), 0, rng.normal() * .18, rng.normal() * .5)
        print("temple hairs", len(taken))
    for p in R[rng.permutation(len(R))[:20]]:                                   # loose thin pieces that break up the outline
        if p[2] < 1.69 or np.linalg.norm(p - W) < .035: continue
        grow(p, rng.uniform(.035, .065), rng.uniform(.0028, .0045), rng.uniform(1.0, 1.22), rng.uniform(.001, .006), rng.normal() * .35, rng.normal() * .9)

    for path in FRINGE:                                                         # the pieces over the forehead, laid where the front view has them
        m = np.array([((u - tr.CX) * tr.PX, tr.fz(v)) for u, v in path]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(m, axis=0), axis=1))]
        for c in range(3):
            q = np.linspace(0, d[-1] * (1 if c == 0 else rng.uniform(.72, 1.02)), NSEG + 1); xz = np.stack([np.interp(q, d, m[:, 0]), np.interp(q, d, m[:, 1])], 1)
            if c: xz = xz + rng.normal(0, .0035, 2) * np.linspace(.6, 1, NSEG + 1)[:, None]
            pts, nrm = [], []
            for x, z in xz:
                h = bvh.ray_cast(Vector((x, -.40, z)), Vector((0, 1, 0)))
                s, n = (np.array(h[0]), near(h[0])[1]) if h[0] is not None and h[0][1] < -.02 else near((x, -.14, z))
                pts.append(s); nrm.append(n)
            s_ = np.linspace(0, 1, NSEG + 1); lift = np.interp(s_, [0, .35, .7, 1], [.014, .022, .020, .016]) * rng.uniform(.75, 1.15)
            locks.append([np.array(pts), np.array(nrm), (.0082 if c == 0 else .0042) * rng.uniform(.85, 1.15), 0, 0, 0, lift])

    TIPS = np.array([((q[-1][0] - tr.CX) * tr.PX, tr.fz(q[-1][1])) for q in FRINGE])
    allp = np.concatenate([l[0] for l in locks]); alln = np.concatenate([l[1] for l in locks]); env = envelope(allp, alln).reshape(len(locks), NSEG + 1)
    s_ = np.linspace(0, 1, NSEG + 1); Vv, F, UV, Nn, tone = [], [], [], [], []; base = 0; used = 0
    for j, (p, n, width, share, flick, lay, lift) in enumerate(locks):
        if lift is None:
            h = .0008 + np.maximum(env[j] * share - .0008, 0) * np.sin(np.pi / 2 * np.minimum(1, s_ * 1.7)) + flick * np.clip((s_ - .55) / .45, 0, 1) ** 2
        else: h = lift
        c = p + n * h[:, None]
        d0 = unit(np.gradient(c, axis=0)); across = unit(np.cross(n, d0)); ph = wave(p[1], 1) * 2.4 + rng.uniform(-.8, .8); amp = (.0034 if lift is None else .0016) * rng.uniform(.5, 1.3)      # his hair waves
        c = c + across * (amp * np.sin(s_ * 6.8 + ph) * s_)[:, None] + n * (amp * .55 * (1 + np.sin(s_ * 5.6 + ph + 1.7)) * s_)[:, None]
        if lift is None and p[0, 1] < -.062 and p[0, 2] > 1.69:                  # the fringe falls in separate pieces
            a_ = TIPS[np.argmin(np.abs(TIPS[:, 0] - c[-1, 0]))]
            if abs(a_[0] - c[-1, 0]) < .016: c[:, 0] += (a_[0] - c[-1, 0]) * .7 * s_ ** 2
        if lift is None:                                                        # neighbouring tips gather into soft bunches
            cell = np.floor(c[-1] / .019); tg = (cell + .5 + .25 * np.sin(cell[[1, 2, 0]] * 12.9 + cell * 4.1)) * .019 - c[-1]; tg -= n[-1] * (tg @ n[-1]); c = c + tg * (.55 * s_ ** 2)[:, None]
        if lift is None:                                                        # end it where the hairline is
            ok = np.where(np.abs(p[:, 0]) > .052, inside(SIDE_REGION, p[:, 1:] + [0, 0]), True)
            lim = tr.fz(np.interp(np.abs(p[:, 0]) / tr.PX, [0, 60, 100, 130, 160], [246, 256, 268, 280, 335]) + rng.triangular(-30, -12, 16)); ok &= (p[:, 1] > -.09) | (p[:, 2] > lim)
            n_ok = int(np.argmin(ok)) if not ok.all() else NSEG + 1
            if n_ok < 2: continue
            if n_ok <= NSEG:                                                    # shorten rather than cut square
                q = np.linspace(0, min(n_ok + .25, NSEG), NSEG + 1); c = np.stack([np.interp(q, np.arange(NSEG + 1), c[:, i]) for i in range(3)], 1); n = unit(np.stack([np.interp(q, np.arange(NSEG + 1), n[:, i]) for i in range(3)], 1))
        d = unit(np.gradient(c, axis=0)); side = unit(np.cross(n, d)); w = width * (1 - (.88 if p[-1, 1] < -.07 and p[-1, 2] > 1.69 else .45) * s_ ** 2)
        left = c - side * (w / 2)[:, None]; mid = c + n * (w * .16)[:, None]; right = c + side * (w / 2)[:, None]
        Vv.append(np.stack([left, mid, right], 1).reshape(-1, 3)); soft = unit(n + unit(c - [0, -.065, 1.675]) * 1.3); Nn.append(np.stack([unit(soft - side * .28), soft, unit(soft + side * .28)], 1).reshape(-1, 3))
        shade = 1.0 + .10 * wave(p[1], 0) + rng.uniform(-.07, .07) + (.30 if rng.random() < .07 else 0); tone.append(np.repeat(shade * (.72 + .28 * S_(0, .5, s_)), 3))
        col = rng.integers(0, 8); u = (col + np.array([.02, .5, .98])) / 8
        for i in range(NSEG):
            for e in range(2):
                a = base + i * 3 + e; F.append([a, a + 3, a + 4, a + 1]); v0, v1 = 1 - s_[i] * .995, 1 - s_[i + 1] * .995; UV += [[u[e], v0], [u[e], v1], [u[e + 1], v1], [u[e + 1], v0]]
        base += (NSEG + 1) * 3; used += 1
    Vv = np.concatenate(Vv); tone = np.concatenate(tone); print("HAIR locks", used, "triangles", len(F) * 2)
    mesh("hair", Vv, F, UV, material("hair", image(P("hair")), cut=.45, rough=.56, spec=.12, vcol=True), normals=np.concatenate(Nn), tone=np.repeat(tone[:, None], 3, 1))

"""His hair as tapered strand clumps over a dark cap, plus beard, brow and lash cards that carry the face shapes."""
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import fields, mh
ss = fields.ss


def build(c, Part, lock, cards, B):
    T, S, F, G, WM, HC, MO, BI = [c[k] for k in ("T", "S", "F", "G", "WM", "HC", "MO", "BI")]; nb = len(c["BN"]); rng = np.random.default_rng(11); objs = []
    d_ = np.linalg.norm(mh.target("ears/l-ear-scale-incr"), axis=1); ei = np.nonzero(d_ > d_.max() * .25)[0]; e = S[ei]; ear = np.array([(e[:, 0].min() + e[:, 0].max()) / 2, (e[:, 1].min() + e[:, 1].max()) / 2 - .002, (e[:, 2].min() + e[:, 2].max()) / 2])
    eye = c["J"]("helper-l-eye"); L = dict(eye=eye, mouth=MO, ear=ear); c["L"] = L
    m = (G == "body"); m &= S[F].mean(1)[:, 2] > MO[2] - .11; m &= np.abs(S[F].mean(1)[:, 0]) < .13; u = np.unique(F[m]); inv = -np.ones(len(S), int); inv[u] = range(len(u)); FF = inv[F[m]]; bv = BVHTree.FromPolygons(S[u].tolist(), FF.tolist())
    Cc = np.array([0, ear[1] - .012, eye[2] + .030]); top = float(bv.ray_cast(Vector(Cc + [0, 0, .4]), Vector((0, 0, -1)))[0].z); print("EAR", ear.round(3), "skull top %.3f" % top)
    def surf(q):
        d = np.asarray(q, float) - Cc; d /= max(np.linalg.norm(d), 1e-9); h = bv.ray_cast(Vector(Cc + d * .4), Vector(-d)); h = (h[0], h[1]) if h[0] is not None else (Vector(Cc + d * .1), Vector(d)); p = np.array(h[0]); r = np.linalg.norm(p - Cc); p = Cc + d * min(r, .118)      # never run off to the shoulders
        if abs(p[0]) > .079: p = p * [.079 / abs(p[0]), 1, 1]                      # hair lies over the skull, not on the ears
        return p, d
    # ---------------------------------------------------------------- locks
    hp = Part(nb); WH = np.array([.020, ear[1] + .022, top]); by, bw = ear[1], .025
    def wt(q, t):
        a = np.degrees(np.arctan2(abs(q[0]), -(q[1] - Cc[1]))); k = float(ss(.35, 1, t)) * .7; hi = float(ss(eye[2] + .075, eye[2] + .11, q[2])); s = "l" if q[0] > 0 else "r"; f, b = float(ss(60, 35, a)), float(ss(115, 145, a)); w = np.zeros(nb)
        for n, x in (("hair_top", hi), ("hair_front", f * (1 - hi)), ("hair_back", b * (1 - hi)), ("hair_" + s, (1 - f - b) * (1 - hi))): w[BI[n]] += x * k
        w[BI["head"]] = 1 - w.sum(); return w
    def lim(q, l):                                                              # stay under the headphone band and inside the cushions
        if abs(q[1] - by) < bw and q[2] > eye[2] + .03: l = min(l, .0135 if abs(q[1] - by) < .019 else .021)
        return l
    def body(q):                                                              # how far the hair stands off the skull
        a = np.degrees(np.arctan2(abs(q[0]), -(q[1] - Cc[1]))); e_ = q[2] - eye[2]; return float(np.interp(e_, [-.06, -.03, .02, .06, .10, .13], [.006, .010, .017, .023, .021, .017]) * np.interp(a, [0, 40, 70, 110, 140, 180], [.66, .84, 1.18, 1.05, 1.10, 1.10]))
    def grow(root, ln, lift, flick, jit, w, h, col, seg=8, down=0.0, curl=0.0, k=5, n=10, wavy=.16):
        p, nr = surf(root); pts = [p + nr * .003]; ang = jit; q = p; ph = rng.uniform(0, 6.28)
        for i in range(1, seg + 1):
            t = i / seg; d = q - WH; d = d - nr * (d @ nr); d /= max(np.linalg.norm(d), 1e-6); g = np.array([0, 0, -1.]); g = g - nr * (g @ nr); d = d * (1 - down) + g * down; s = np.cross(nr, d); ang += curl * (.4 + 1.6 * t) / seg; b = ang + wavy * math.sin(ph + t * 5.2) * t; d = d * math.cos(b) + s * math.sin(b); d /= np.linalg.norm(d)
            q = q + d * ln / seg; q, nr = surf(q); l = lift * body(q) * (.42 + .58 * math.sin(min(1, t * 1.5) * math.pi / 2)) + .0015 * t + flick * max(0, (t - .62) / .38) ** 1.6; pts.append(q + nr * lim(q, l))
        lock(hp, pts, w, h, T["hair"], wt, col, n=n, k=k, out=lambda x: x - Cc, tip=.05)
    # ---------------------------------------------------------------- cap: a dark skull cap that closes every gap
    cap = Part(nb); fc = np.nonzero(m)[0]; P0 = S; sc = fields.scalp(S, L, .010); eart = np.zeros(len(S), bool); eart[ei] = True
    keep = [i for i in fc if (sc[F[i]] > .35).all() and not eart[F[i]].any()]; ids = np.unique(F[keep]); ix = {k: n for n, k in enumerate(ids)}; Nn = np.array([(lambda d: d / np.linalg.norm(d))(S[i] - Cc) for i in ids]); lift = .001 + np.array([body(S[i]) for i in ids]) * .62 * ss(.35, 1.0, sc[ids])
    cap.add(S[ids] + Nn * lift[:, None], [[ix[k] for k in F[i]] for i in keep], [[(0, 0)] * 4] * len(keep), T["scalp"], WM[ids])
    # even roots over the scalp
    N = 1500; i = np.arange(N) + .5; ph = np.arccos(1 - 2 * i / N); th = math.pi * (1 + 5 ** .5) * i; D = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1); R = np.array([surf(Cc + q)[0] for q in D]); ok = (R[:, 2] - eye[2]) > fields.scalp_low(fields.az(R, L)) + .004; R = R[ok]; A = fields.az(R, L); E = R[:, 2] - eye[2]
    fw = rng.normal(size=(5, 3)) * 34; fp = rng.uniform(0, 6.28, 5); wave = lambda q: .30 * float(np.sin(fw @ np.asarray(q) + fp).sum()) / 1.6          # neighbours lean the same way
    picks = []                                                                  # thin to an even spacing
    for q in rng.permutation(len(R)):
        a, e_ = A[q], E[q]; sp = .0165 if e_ > .06 else .0150
        if all(np.linalg.norm(R[q] - R[r]) > sp for r in picks): picks.append(q)
    print("LOCKS", len(picks))
    for q in sorted(picks, key=lambda q: E[q]):                                  # low ones first, the crown lies on top
        a, e_ = A[q], E[q]; hi = ss(.03, .09, e_); front = ss(60, 30, a); back = ss(100, 140, a); side = 1 - max(front, back)
        ln = .066 + .026 * hi + .006 * back * (1 - hi) + rng.normal() * .007; ln = ln if e_ > .02 or a > 100 else .030
        if front > .5 and e_ < .095: ln *= .62
        if 78 < a < 104 and e_ < .06: ln = min(ln, .035)
        if a > 100: ln = min(ln, .020 + .55 * max(0, e_ + .060))                                             # the nape ends above the collar
        fl = rng.uniform(.004, .016) if rng.random() < .62 else 0.0
        if e_ > .115: fl *= .5
        grow(R[q], ln, rng.uniform(.72, 1.18), fl, wave(R[q]) + rng.normal() * .12, rng.uniform(.0110, .0165), rng.uniform(.0030, .0042), int(rng.integers(0, 6)), down=.10 + .25 * (1 - hi), curl=.5 * wave(R[q] + .3) + rng.normal() * .28)
    for q in rng.permutation(len(R))[:70]:                                      # a few thin strands on top break up the clumps
        a, e_ = A[q], E[q]
        if e_ < .0 or (a < 60 and e_ < .10): continue
        ln = min(rng.uniform(.045, .075), .020 + .55 * max(0, e_ + .060)); grow(R[q], ln, rng.uniform(1.1, 1.3), rng.uniform(.004, .016), wave(R[q]) + rng.normal() * .35, .0050, .0026, int(rng.integers(0, 6)), down=.12, curl=rng.normal() * .6, wavy=.35)
    # fringe: tips read off the front sheet (metres from the middle, above the eyes)
    on = lambda x, z, l: (lambda p, n: p + n * l)(*surf(np.array([x, -.16, eye[2] + z])))
    # every piece starts near the whorl, sweeps over the brow and turns outwards at the tip
    for j, (x0, x1, z1, w, out) in enumerate(((-.034, -.066, .016, .0095, -.010), (-.026, -.054, .024, .0090, -.009), (-.018, -.044, .030, .0095, -.010), (-.010, -.030, .026, .0085, -.009), (-.004, -.017, .034, .0085, -.008), (.003, -.004, .040, .0070, -.006), (.009, .009, .044, .0070, .005), (.014, .022, .036, .0085, .008), (.020, .036, .040, .0085, .010), (.026, .048, .028, .0090, .010), (.031, .058, .016, .0090, .010), (.036, .067, .006, .0080, .008),
                                              (-.022, -.036, .044, .0110, -.012), (-.006, -.022, .050, .0110, -.010), (.010, .016, .054, .0110, .008), (.022, .042, .050, .0110, .012), (.030, .062, .038, .0100, .012), (-.030, -.062, .036, .0105, -.012))):
        lay = .0035 * (j >= 12); r = surf(np.array([.016 + x0 * .45, Cc[1] - .030 - .010 * (j % 3), top + .03])); a_ = surf([x0 * .80 + .006, Cc[1] - .082, top - .006])
        p = [r[0] + r[1] * .008, a_[0] + a_[1] * (.016 + lay), on(x0 * .55 + x1 * .45, .080, .0165 + lay), on(x0 * .22 + x1 * .78, z1 + .029, .0140 + lay), on(x1 + out * .35, z1 + .012, .0100 + lay), on(x1 + out, z1 + .007, .0125 + lay)]
        lock(hp, p, w, .0036, T["hair"], wt, j % 6, n=12, k=5, out=lambda x: x - Cc, tip=.05)
    # nape: tapering pieces that hug the neck, end just above the collar and curl away at the tips
    def nk(a, e_, l):
        t = math.radians(a); d = np.array([math.sin(t), -math.cos(t), 0]); o = np.array([0, ear[1] + .012, eye[2] + e_]); h = bv.ray_cast(Vector(o + d * .3), Vector(-d)); p = np.array(h[0]) if h[0] is not None else o + d * .06; return p + d * l
    for row, (n_, e0, e1, w0_) in enumerate(((13, -.034, -.074, .0100), (15, -.050, -.094, .0085))):
        for i in range(n_):
            f_ = -1 + 2 * i / (n_ - 1); a = 180 - f_ * (66 if row == 0 else 60); s_ = np.sign(f_) if abs(f_) > .05 else (1 if i % 2 else -1); r_ = rng.uniform(-1, 1); end = e1 + .012 * abs(f_) + .008 * r_ + .010 * (i % 3 == 0); sw = -s_ * 7 * (1 if rng.random() < .7 else -1.2)
            p = [nk(a, e0 + .030, .016 if row == 0 else .010), nk(a + sw * .2, e0, .0185 if row == 0 else .0125), nk(a + sw * .6, (e0 + end) / 2, .0125 if row == 0 else .0085), nk(a + sw * .9, end + .010, .0070), nk(a + sw * 1.6, end - .002, .0095 + .005 * rng.random()), nk(a + sw * 2.4, end + .001, .0165 + .005 * rng.random())]
            lock(hp, p, w0_ * rng.uniform(.8, 1.15), .0034, T["hair"], wt, int(rng.integers(0, 6)), n=11, k=5, out=lambda x: (x - Cc) * [1, 1, .15], tip=.05)
    for sx, y0, x_, z_, z1, w in ((1, -.075, .068, .055, -.006, .0075), (-1, -.075, .068, .055, -.010, .0075), (1, -.062, .072, .050, -.022, .0070), (-1, -.062, .072, .050, -.020, .0070), (1, -.088, .064, .060, .012, .0075), (-1, -.086, .064, .062, .006, .0075)):   # locks in front of the cups
        yy = Cc[1] + y0 + .030; p = [surf([sx * .045, yy + .012, eye[2] + .10])[0] + [sx * .006, 0, .008], surf([sx * x_, yy, eye[2] + z_])[0] + [sx * .012, 0, 0], surf([sx * x_, yy - .002, eye[2] + (z_ + z1) / 2])[0] + [sx * .010, 0, 0], surf([sx * x_, yy - .006, eye[2] + z1])[0] + [sx * .008, -.004, 0]]
        lock(hp, p, w * .95, .0032, T["hair"], wt, int(rng.integers(0, 6)), n=9, k=5, out=lambda x: x - Cc, tip=.06)
    hp.join(cap); objs.append(c["make"]("Hair", hp.v, hp.f, hp.u, hp.t, hp.o, np.array(hp.w)))
    # ---------------------------------------------------------------- cards that ride on the skin: beard, brows, lashes
    cp = Part(nb); bf = np.nonzero(m)[0]; bf = bf[S[F[bf]].mean(1)[:, 1] < ear[1] + .02]; tri = np.vstack([F[bf][:, [0, 1, 2]], F[bf][:, [0, 2, 3]]]); a_ = S[tri]; cr = np.cross(a_[:, 1] - a_[:, 0], a_[:, 2] - a_[:, 0]); ar = np.linalg.norm(cr, axis=1); nn = cr / np.maximum(ar, 1e-12)[:, None]
    vn = np.zeros_like(S)
    for k in range(3): np.add.at(vn, tri[:, k], cr)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    def scatter(M, n, r):
        k = rng.choice(len(tri), n * 30, p=ar / ar.sum()); b = rng.dirichlet([1, 1, 1], len(k)); P = (S[tri[k]] * b[:, :, None]).sum(1); good = np.nonzero(rng.random(len(P)) < M(P))[0]; cell, pick = {}, []
        for i in good:                                                                           # even spacing, so no dark clusters
            g = tuple((P[i] // r).astype(int)); near = [m for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for m in cell.get((g[0] + dx, g[1] + dy, g[2] + dz), ())]
            if all(np.linalg.norm(P[i] - P[m]) > r for m in near): pick.append(i); cell.setdefault(g, []).append(i)
        pick = np.array(pick[:n]); return P[pick], k[pick], b[pick]
    pp, kk, bb, dd, ln, wd, co, cu, tg = [], [], [], [], [], [], [], [], []
    P, k, b = scatter(lambda p: np.clip(fields.beard(p, L) * np.where(p[:, 2] > MO[2] + .001, 1.0, .80), 0, 1), 2600, .0027); a = fields.az(P, L); z = P[:, 2] - MO[2]
    mus = (z > -.002) & (a < 16); d = np.stack([np.sign(P[:, 0]) * np.where(mus, .75, .10), np.where(mus, -.1, np.interp(a, [0, 30, 70], [-.10, -.35, -.55])), np.full(len(P), -1.)], 1); d += rng.normal(size=d.shape) * .16
    pp.append(P); kk.append(k); bb.append(b); dd.append(d); ln.append(np.where(mus, .0080, .0088 + .0035 * ss(-.02, -.05, z)) * rng.uniform(.8, 1.15, len(P))); wd.append(np.where(mus, .0050, .0056) * rng.uniform(.8, 1.2, len(P))); co.append(rng.integers(0, 4, len(P))); cu.append(np.where(mus, .10, np.interp(a, [0, 30, 50], [.18, .14, .05])) * rng.uniform(.5, 1.5, len(P))); tg += [T["cbeard"]] * len(P)
    def br(p): v, t = fields.brow(p, L); return (np.abs(v) < .85) * (t > 0) * (t < .97) * (p[:, 1] < eye[1] + .02) * 1.0
    P, k, b = scatter(br, 260, .0022); v, t = fields.brow(P, L); s = np.sign(P[:, 0]); d = np.stack([s * np.interp(t, [0, .2, 1], [.35, 1, 1]), 0 * t + .2, np.interp(t, [0, .15, .5, 1], [1, .45, .10, -.45]) - v * .25], 1)
    pp.append(P); kk.append(k); bb.append(b); dd.append(d); ln.append(np.interp(t, [0, .5, 1], [.0085, .0105, .0085])); wd.append(np.full(len(P), .0042)); co.append(rng.integers(0, 4, len(P))); cu.append(np.full(len(P), .09)); tg += [T["cbrow"]] * len(P)
    pp, kk, bb, dd, ln, wd, co, cu = [np.concatenate(q) for q in (pp, kk, bb, dd, ln, wd, co, cu)]; N3 = (vn[tri[kk]] * bb[:, :, None]).sum(1); N3 /= np.linalg.norm(N3, axis=1, keepdims=True); WT = (WM[tri[kk]] * bb[:, :, None]).sum(1); own = []
    for t_ in ("cbeard", "cbrow"): q = np.array([x == T[t_] for x in tg]); r = cards(cp, pp[q], dd[q], N3[q], ln[q], wd[q], T[t_], WT[q], co[q], cu[q], seg=1, root=.0006); own.append(np.nonzero(q)[0][r])
    own = np.concatenate(own); cardn = N3[own]; sh = {n: (dl[tri[kk]] * bb[:, :, None]).sum(1)[own] for n, dl in c["face_d"].items()}
    # upper lashes: MakeHuman's own lash strips keep the blink exact
    ls = np.isin(G, ["helper-l-eyelashes-1", "helper-r-eyelashes-1", "helper-l-eyelashes-2", "helper-r-eyelashes-2"]); lf = F[ls]; ids = np.unique(lf); ix = {k: i for i, k in enumerate(ids)}; V = S[ids].copy(); uu = c["VT"][c["FT"][ls]]; UVv = np.zeros((len(ids), 3))
    for g in np.unique(G[ls]):
        q = G[ls] == g; a = uu[q]; lo, hi = a.reshape(-1, 2).min(0), a.reshape(-1, 2).max(0); a = (a - lo) / (hi - lo)
        for f, w in zip(lf[q], a):
            for i, x in zip(f, w): UVv[ix[i]] = [x[0] + (2 if g.endswith("2") else 0), x[1], 0]
    for i in range(len(V)): p, n, _, dst = bv.find_nearest(Vector(V[i])); V[i] = np.array(p) + (V[i] - np.array(p)) * (.42 if UVv[i][0] >= 2 else .05)
    cp.add(V, [[ix[i] for i in f] for f in lf], [[(0, 0)] * 4] * len(lf), T["clash"], np.tile(B(head=1), (len(ids), 1)), o=list(UVv)); cardn = np.vstack([cardn, np.tile([0, -1., .2], (len(ids), 1))]); sh = {n: np.vstack([q, c["face_d"][n][ids]]) for n, q in sh.items()}
    o = c["make"]("Beard", cp.v, cp.f, cp.u, cp.t, cp.o, np.array(cp.w), sh); at = o.data.attributes.new("cardn", "FLOAT_VECTOR", "POINT"); at.data.foreach_set("vector", cardn.ravel()); objs.append(o)
    c["L"] = L; return dict(objs=objs, ear=ear, top=top + .0165)

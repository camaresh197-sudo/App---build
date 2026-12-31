"""The man's head for the game: the dense head is a 4-to-1 subdivision, so the clean cage inside it is taken back out (finer only round lids and lips).
Also: neck without folds, a blink that really closes, a tongue that goes with the jaw."""
import numpy as np
from lite_base import *


def cage(m, fine):
    """undo one subdivision. fine(centre) -> bool: keep that quad dense. Neighbours of dense quads take the extra edge points in, so nothing cracks"""
    T = m.F; Q = []; st = np.cumsum([0] + [len(f) for f in T]); i = 0; uvq = []; left = []
    while i < len(T):
        a = T[i]; b = T[i + 1] if i + 1 < len(T) else None
        if b and len(a) == 3 and a[0] == b[0] and a[2] == b[1]: Q.append([a[0], a[1], a[2], b[2]]); uvq.append([m.uv[st[i]], m.uv[st[i] + 1], m.uv[st[i] + 2], m.uv[st[i + 1] + 2]]); i += 2
        else: left.append(i); i += 1
    grp = {}
    for q, u in zip(Q, uvq): j = int(np.argmax(q)); r = [(j + k) % 4 for k in range(4)]; grp.setdefault(q[j], []).append(([q[k] for k in r], [u[k] for k in r]))
    big, small = [], []                              # big: ring of (corner, edge point) pairs round a face point
    for f, qs in grp.items():
        nx = {q[1]: (q, u) for q, u in qs}; q, u = qs[0]; ring = []; ok = len(qs) in (3, 4)
        for _ in qs:
            ring.append((q[2], u[2], q[3], u[3], q[1])); t = nx.get(q[3])
            if t is None: ok = False; break
            q, u = t
        if ok and q is qs[0][0] and not fine(m.V[f]): big.append(ring)
        else: small += qs
    used = {v for q, _ in small for v in q}; F, uv = [], []
    used |= {v for i in left for v in T[i]}
    for ring in big:
        f, u = [], []
        for c, uc, e, ue, _ in ring:
            f.append(c); u.append(uc)
            if e in used: f.append(e); u.append(ue)
        F.append(f); uv += u
    for q, u in small: F.append(q); uv += u
    for i in left: F.append(T[i]); uv += list(m.uv[st[i]:st[i + 1]])
    print("CAGE quads", len(Q), "big", len(big), "dense quads", len(small), "loose triangles", len(left), "-> triangles", tris(F))
    r = M(m.V, F, np.array(uv), m.W, m.K, m.N, m.C, m.mat, None); return sub(r, range(len(F)))


HEADD, BASED = np.array([0, .047, .006]), np.array([0, .012, 0])      # what posture.py moved


def neck(m, E):
    """posture.py moved each point by its bones, and next-door points with different bones folded over each other: the same move, spread evenly"""
    W = m.W; hd = sum(w for b, w in W.items() if b in ("head", "jaw")); nk = W.get("neck_01", 0 * hd); tot = np.maximum(sum(W.values()), 1e-6); z = m.V[:, 2] - 0.0; d = np.zeros_like(m.V)
    for _ in range(4): t = np.clip((m.V[:, 2] - d[:, 2] - .1 * 0 - 1.534) / (1.6393 - 1.534), 0, 1)[:, None]; d = (hd[:, None] * HEADD + nk[:, None] * (BASED * (1 - t) + HEADD * t)) / tot[:, None]
    free = S_(1.615, 1.585, m.V[:, 2]); s = smooth(d, E, 260, .6, free); return s - d


# ------------------------------------------------------------------ eyelids
FRONT = Vector((0, 1, 0))
NU, NL = 22, 18                                                # columns over the upper and the lower lid
FOLD, LAST = 8, 12                                             # rows: 0 tuck, 1 waterline, 2 lash line, 3-5 lid, 6-7 skin folded away behind the crease, 8 crease edge, 9-12 skin


def hit(T, x, z): r = T.ray_cast(Vector((float(x), -.3, float(z))), FRONT); return (np.array(r[0]), r[2]) if r[0] else (None, None)


def bary(V, F, f, p):
    a, b, c = V[F[f][0]], V[F[f][1]], V[F[f][2]]; M_ = np.stack([a - c, b - c], 1); w = np.linalg.lstsq(M_, p - c, rcond=None)[0]; w = np.clip([w[0], w[1], 1 - w.sum()], 0, 1); return w / w.sum()


def ballr(eye, B):
    """the eyeball's radius by angle from its front"""
    v = eye.V - B; r = np.linalg.norm(v, axis=1); a = np.arccos(np.clip(-v[:, 1] / r, -1, 1)); g = np.linspace(0, np.pi, 91); q = np.array([r[np.abs(a - t) < .05].max() if (np.abs(a - t) < .05).any() else .0149 for t in g])
    return lambda D: np.interp(np.arccos(np.clip(-D[..., 1] / np.linalg.norm(D, axis=-1), -1, 1)), g, q)


def lids(head, eye, s, B):
    """a ring of clean rows round one eye. s = +1 his left. Returns points, faces, row and column of each point, shapes, closed state"""
    from numpy.polynomial import polynomial as pl
    Th = BVHTree.FromPolygons(head.V.tolist(), head.F); Te = BVHTree.FromPolygons(eye.V.tolist(), eye.F); rb = ballr(eye, B)
    xs = np.arange(.019, .0515, .00025); zs = np.arange(1.684, 1.7045, .00025); up, lo, ok = [], [], []
    for x in xs:
        seen = []
        for z in zs:
            a, b = hit(Te, s * x, z)[0], hit(Th, s * x, z)[0]
            if a is not None and (b is None or a[1] < b[1]): seen.append(z)
        ok.append(len(seen) > 2); up.append(max(seen) if seen else 0); lo.append(min(seen) if seen else 0)
    ok = np.array(ok); xs, up, lo = xs[ok], np.array(up)[ok], np.array(lo)[ok]; x0, x1 = xs[0] - .0014, xs[-1] + .0007; xc, ha = (x0 + x1) / 2, (x1 - x0) / 2; t = (xs - xc) / ha
    ze0, ze1 = (up[0] + lo[0]) / 2 - .0002, (up[-1] + lo[-1]) / 2; base = lambda t: ze0 + (ze1 - ze0) * (t + 1) / 2; bump = lambda t: np.sqrt(np.maximum(1 - t * t, 0)) ** 1.25
    keep = np.abs(t) < .93; fit = lambda z: pl.polyfit(t[keep], (z[keep] - base(t[keep])) / bump(t[keep]), 5); cu, cl = fit(up), fit(lo); zu = lambda t: base(t) + bump(t) * pl.polyval(t, cu); zl = lambda t: base(t) + bump(t) * pl.polyval(t, cl)
    print("LID", s, "opening x %.1f..%.1f fit off by %.2f / %.2f mm" % (x0 * 1e3, x1 * 1e3, np.abs(zu(t[keep]) - up[keep]).max() * 1e3, np.abs(zl(t[keep]) - lo[keep]).max() * 1e3))
    # the crease: the step in depth over the lid
    fx, fz = [], []
    for x in np.arange(.0225, .049, .0005):
        z = np.arange(zu((x - xc) / ha) + .002, zu((x - xc) / ha) + .0085, .00015); y = np.array([hit(Th, s * x, q)[0][1] for q in z]); d = y[:-3] - y[3:]; k = int(np.argmax(d))
        if d[k] > .0003: fx.append((x - xc) / ha); fz.append(z[k] + .0002)
    fx, fz = np.array(fx), np.array(fz); cf = pl.polyfit(fx, fz, 4)
    for _ in range(3): g = np.abs(pl.polyval(fx, cf) - fz) < .0006; cf = pl.polyfit(fx[g], fz[g], 4)
    print("CREASE", s, len(fx), "used", g.sum(), "x", (fx[g].min() * ha + xc).round(4), (fx[g].max() * ha + xc).round(4))
    n = NU + NL; P = np.zeros((n, LAST + 1, 3)); deep = np.zeros(n); upper = np.zeros(n, bool); par = np.zeros(n)
    for c in range(n):
        ph = np.pi * c / NU if c <= NU else np.pi + np.pi * (c - NU) / NL; u = c <= NU; tt = -np.cos(ph); upper[c] = u and 0 < c < NU; par[c] = tt
        x, z = xc + ha * tt, (zu if u else zl)(tt); d = np.array([-np.cos(ph) * .75, np.sin(ph)]); d /= np.linalg.norm(d); w = np.sin(ph) if u else 0; deep[c] = float(S_(.28, .62, w)) if u else 0
        at = lambda k: hit(Th, s * (x + d[0] * k), z + d[1] * k)[0]
        def surf(k):                                                 # skin depth, never the stray inner side of a lid
            q = at(k); g = at(k + .0006); return g if q is None or (g is not None and q[1] - g[1] > .003) else q
        m_ = surf(.0005); m = np.array([s * x, m_[1], z]); v = m - B; r = np.linalg.norm(v); need = rb(v) + .0006
        if r < need: m = B + v / r * need
        P[c, 2] = m; v = m - B; r = np.linalg.norm(v); inn = max(rb(v) + .00012, min(r - .0007, .0182)); P[c, 1] = B + v / r * inn + [0, 0, .00012 * d[1]]; q = P[c, 1] + np.array([s * d[0], 0, d[1]]) * .0022 - B; P[c, 0] = B + q / np.linalg.norm(q) * (rb(q) + .0001 if inn < .0178 else np.linalg.norm(q) - .0006)
        if deep[c] > 0 or upper[c]:
            k = np.linspace(.0008, .0095, 88); zz = z + d[1] * k; gap = pl.polyval((x + d[0] * k - xc) / ha, cf); j = np.nonzero(zz >= gap)[0]; kf = k[j[0]] if len(j) else .0035; kf = kf * deep[c] + .0022 * (1 - deep[c])
            for r_, f in ((3, .33), (4, .66), (5, .96)): P[c, r_] = surf(.0005 + (kf - .0005) * f)
            e = surf(kf + .0007); e[2] = z + d[1] * (kf + .0001); e[0] = s * (x + d[0] * (kf + .0001)); P[c, 8] = e; g = min(.0034, kf * .95) * deep[c]
            P[c, 6] = P[c, 5] + [0, .0005 * deep[c], g]; P[c, 7] = P[c, 8] + [0, .0009 * deep[c], g * .92]; first = kf
        else: first = .0007; P[c, 3:9] = surf(first)
        reach = np.array([.0009, .0022, .0040, .0060]) + first * .8 - (.0010 if not u else 0) * 0; reach = first + np.array([.0008, .0020, .0036, .0054]) * (1 if not u else .85)
        for r_, k in zip(range(9, 13), reach): P[c, r_] = surf(k)
    for r_ in range(9, 13):                                          # even out along the ring
        for _ in range(2): P[:, r_, 1] = P[:, r_, 1] * .5 + (np.roll(P[:, r_, 1], 1) + np.roll(P[:, r_, 1], -1)) * .25
    for r_ in (2, 3, 4, 5, 8):
        y = P[:, r_, 1].copy(); P[:, r_, 1] = np.where(upper, y * .5 + (np.roll(y, 1) + np.roll(y, -1)) * .25, y)
    # closed: the lash line comes down to the lower lid, the folded skin rolls out over the ball
    Q = P.copy(); lowm = lambda t: np.stack([np.interp(t, par[NU:][::1], P[NU:, 2, k]) if k != 2 else zl(t) for k in range(3)], -1)
    lt = np.r_[par[NU:], -1.0]; lp = np.vstack([P[NU:, 2], P[0, 2]]); o_ = np.argsort(lt); lowr = lambda t: np.interp(t, lt[o_], np.linalg.norm(lp - B, axis=1)[o_])
    for c in range(n):
        tt = par[c]; line = zl(tt) + .14 * (zu(tt) - zl(tt)); open_ = zu(tt) - zl(tt); shut = float(S_(0, .0003, open_)); x = s * (xc + ha * tt)
        def on(z, gap):                                              # point at this x, z on the lid's own ball
            v = np.array([x, 0, z]) - B; v[1] = 0; R = .0165
            for _ in range(6): v[1] = -np.sqrt(max(R * R - v[0] ** 2 - v[2] ** 2, (.0012) ** 2)); R = max(rb(v) + gap, lowr(tt) + gap - .0008)
            return B + v
        if upper[c]:
            m = on(line - .00020, .0009); end_ = float(S_(.0050, .0022, open_)); m = m * (1 - end_) + np.array([x, np.interp(tt, lt[o_], lp[o_, 1]) - .0004, line - .0004]) * end_      # at the two corners it lands right on the lower rim, or a slit stays open
            m = P[c, 2] * (1 - shut) + m * shut; F_ = P[c, 8] + np.array([0, .0006, -.0004]) * deep[c]; a, b = m - B, F_ - B; ra, rb_ = np.linalg.norm(a), np.linalg.norm(b); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[c, 2:9], axis=0), axis=1))]; L /= L[-1]; L = L * .75 + np.linspace(0, 1, 7) * .25; th = np.arccos(np.clip(a @ b / ra / rb_, -1, 1))
            for j, t_ in enumerate(L):
                v = (np.sin((1 - t_) * th) * a / ra + np.sin(t_ * th) * b / rb_) / max(np.sin(th), 1e-6); R = max(ra + (rb_ - ra) * float(S_(.35, 1.0, t_)) - .0005 * deep[c] * np.exp(-((t_ - .86) / .07) ** 2), rb(v) + .0007); Q[c, 2 + j] = B + v / np.linalg.norm(v) * R
            Q[c, 9:12] = P[c, 9:12] + np.array([0, .0003, -.0003]) * deep[c] * np.array([1, .6, .25])[:, None]
            v = Q[c, 2] - B; Q[c, 1] = B + v * (1 - .0007 / np.linalg.norm(v)) + [0, 0, .0001]; Q[c, 0] = B + (Q[c, 3] - B) / np.linalg.norm(Q[c, 3] - B) * (rb(Q[c, 3] - B) + .00025)
        elif c > NU:
            rise = (line - P[c, 2, 2]) * shut
            for r_, k in ((0, 1), (1, 1), (2, 1), (3, .9), (4, .9), (5, .9), (6, .9), (7, .9), (8, .9), (9, .72), (10, .42), (11, .15)): Q[c, r_] = P[c, r_] + [0, -.0001 * k, rise * k]
            v = Q[c, 2] - B; r = np.linalg.norm(v); Q[c, 2] = B + v / r * max(r, rb(v) + .0004)
    # one point where rows fall together
    idx = np.zeros((n, LAST + 1), int); V, row, col, C = [], [], [], []
    for c in range(n):
        for r in range(LAST + 1):
            if 3 <= r <= 7 and not upper[c]: continue
            idx[c, r] = len(V); V.append(P[c, r]); C.append(Q[c, r]); row.append(r); col.append(c)
        if not upper[c]: idx[c, 3:8] = idx[c, 8]
    F, Fr, Fc = [], [], []
    for c in range(n):
        for r in range(LAST):
            q = [(c, r), ((c + 1) % n, r), ((c + 1) % n, r + 1), (c, r + 1)]; u = []; g = []
            for a in q:
                if idx[a] not in u: u.append(idx[a]); g.append(a)
            if len(u) > 2: F.append(u if s > 0 else u[::-1]); Fr.append(r); Fc.append(g if s > 0 else g[::-1])
    return dict(V=np.array(V), C=np.array(C), F=F, Fr=np.array(Fr), Fc=Fc, row=np.array(row), col=np.array(col), idx=idx, P=P, Q=Q, n=n, upper=upper, par=par, zu=zu, zl=zl, xc=xc, ha=ha, s=s, B=B, rb=rb, outer=idx[:, LAST])


def openings(L, P): t = (P[:, 0] * L["s"] - L["xc"]) / L["ha"]; return t


def off_almond(L, P):
    """distance from the opening, seen from the front"""
    A = L["P"][:, 2][:, [0, 2]]; q = P[:, [0, 2]]; best = np.full(len(P), 9.0)
    for a, b in zip(A, np.roll(A, -1, 0)): t = np.clip(((q - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1); best = np.minimum(best, np.linalg.norm(q - a - t[:, None] * (b - a), axis=1))
    return best


def in_poly(poly, q):
    c = np.zeros(len(q), bool); a = poly; b = np.roll(poly, -1, 0)
    for (x0, y0), (x1, y1) in zip(a, b):
        k = (y0 > q[:, 1]) != (y1 > q[:, 1]); c ^= k & (q[:, 0] < (x1 - x0) * (q[:, 1] - y0) / (y1 - y0 if y1 != y0 else 1e-12) + x0)
    return c


ROWV = np.array([0, .05, .11, .27, .42, .56, .72, .88, 1.0]); PX0, PY0, PW, PH = 1104, 620, 860, 200      # where the lids' own skin lies in the 2048 head texture (pixels from the top)


SET = {"eyeSquint": (.26, .0016), "eyeWide": (-.20, -.0004), "shocked": (-.20, -.0003), "wacky": (-.18, 0), "big_grin": (.15, .0012), "smile": (.05, .0007), "mouthSmile": (.03, .0005), "angry": (.13, .0004), "brow": (0, 0)}      # how far the lids go in a face shape: share of a blink, rise of the lower lid


def ring_move(a, k=2):
    for _ in range(k): a = a * .5 + (np.roll(a, 1, 0) + np.roll(a, -1, 0)) * .25
    return a


def put_lids(cg, head, L, alb, orm, slot, pink, dark):
    """cut the old eye out of the cage, sew the ring in, give it shapes, texture and weights. alb, orm: float pictures, changed in place"""
    s, B, n, P, Q, idx, upper = L["s"], L["B"], L["n"], L["P"], L["Q"], L["idx"], L["upper"]; Th = BVHTree.FromPolygons(head.V.tolist(), head.F); st3 = np.arange(len(head.F)) * 3
    d = off_almond(L, cg.V); frontal = (cg.V[:, 1] < -.066) & (cg.V[:, 0] * s > 0); inn = (d < .0074) & frontal
    inn |= in_poly(P[:, 12][:, [0, 2]], cg.V[:, [0, 2]]) & frontal
    keep = [i for i, f in enumerate(cg.F) if not any(inn[v] for v in f)]; par = np.arange(len(cg.V))      # what hung on the eye only (its socket) goes too
    def root(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for i in keep:
        for a, b in zip(cg.F[i], cg.F[i][1:]): par[root(a)] = root(b)
    from collections import Counter
    cnt = Counter(root(cg.F[i][0]) for i in keep); eyeish = {r for r in cnt if cnt[r] < 900 and np.linalg.norm(np.mean([cg.V[cg.F[i][0]] for i in keep if root(cg.F[i][0]) == r], 0) - B) < .03}; keep = [i for i in keep if root(cg.F[i][0]) not in eyeish]
    old = np.cumsum([0] + [len(f) for f in cg.F]); r_ = {}
    for i in range(len(cg.F)):
        for j, v in enumerate(cg.F[i]):
            if cg.uv[old[i] + j][0] < .54: r_[v] = cg.uv[old[i] + j]
    ec = Counter()
    for i in keep:
        f = cg.F[i]
        for a, b in zip(f, f[1:] + f[:1]): ec[(a, b)] += 1
    rim = {}
    for a, b in ec:
        if (b, a) not in ec and np.linalg.norm(cg.V[a] - B) < .045 and d[a] < .03 and cg.V[a][1] < -.05: rim.setdefault(a, []).append(b)
    best = []; ctr = P[:, 2].mean(0)[[0, 2]]
    for a0 in list(rim):
        lp, a = [a0], rim[a0][0]
        while a != a0 and a in rim and len(lp) < 500:
            lp.append(a); nx = rim[a]
            if len(nx) > 1: u = cg.V[a] - cg.V[lp[-2]]; nx = sorted(nx, key=lambda q: -((cg.V[q] - cg.V[a]) @ u))
            a = nx[0]
        if a == a0 and len(set(lp)) == len(lp) and len(lp) > len(best): best = lp
    if not best: print("RIM", s, len(rim), sorted((round(float(cg.V[a][0] * 1e3), 1), round(float(cg.V[a][2] * 1e3), 1), round(float(cg.V[a][1] * 1e3)), [int(x) for x in b], a) for a, b in rim.items()))
    hole = best; print("HOLE", s, "loop of", len(hole), "faces cut", len(cg.F) - len(keep), "socket pieces", len(eyeish))
    m = sub(cg, keep); used = np.unique([v for i in keep for v in cg.F[i]]); new = -np.ones(len(cg.V), int); new[used] = np.arange(len(used)); hole = [int(new[v]) for v in hole]; huv = {int(new[v]): r_[v] for v in best}; o0 = len(m.V)
    V, C = L["V"], L["C"]; row, col = L["row"], L["col"]; F = [list(f) for f in m.F]; uv = list(m.uv)
    # skin values under each point of the ring
    def under(p, face_only=False):
        for k in range(9):
            q, _, f, dd = Th.find_nearest(Vector((p + np.array([0, -.0002 * k, .0005 * k * (1 if p[2] > B[2] else -1)])).tolist())); w = bary(head.V, head.F, f, np.array(q)); t = (head.uv[st3[f]:st3[f] + 3] * w[:, None]).sum(0)
            if not face_only or head.uv[st3[f]:st3[f] + 3][:, 0].max() < .54: return head.F[f], w, t
        return head.F[f], w, t
    look = {}
    for r in range(8, 13):
        for c in range(n): look[c, r] = under(P[c, r], True)
    sm = lambda D, r: ring_move(np.stack([(D[look[c, r][0]] * look[c, r][1][:, None]).sum(0) for c in range(n)]), 3 if r < 12 else 1)
    K = {}; cz = np.array([np.sin(np.pi * c / NU) if c <= NU else 0 for c in range(n)]); up_m = [under(P[c, 2]) for c in range(n)]; travel = (Q[:, 2] - P[:, 2])[:, 2]; mid = [c for c in range(n) if upper[c] and cz[c] > .7]; lowmid = [c for c in range(n) if c > NU + 5 and c < n - 5]
    lift = {8: .9, 9: .72, 10: .42, 11: .15, 12: 0}
    for k, D in head.K.items():
        S = {r: sm(D, r) for r in range(8, 13)}; a = 0.; b = 0.
        if k.startswith(("blink", "wink")): a = 1. if k.endswith("_L" if s > 0 else "_R") else 0.
        elif np.abs(D).max() > 1e-5:
            ms = np.stack([(D[up_m[c][0]] * up_m[c][1][:, None]).sum(0) for c in range(n)]); a = float(np.clip(np.median([(ms[c, 2] - S[8][c, 2]) / travel[c] for c in mid]), -.22, .75)); b = float(np.clip(np.median([ms[c, 2] - S[9][c, 2] for c in lowmid]), -.001, .0022))
        for q, (a1, b1) in SET.items():
            if k.startswith(q) and not k.endswith("Right" if s > 0 else "Left"): a, b = a1, b1
        G = np.zeros((n, 13, 3))
        for r in range(13):
            for c in range(n):
                G[c, r] = S[max(r, 8)][c] * (0 if k.startswith("blink") else 1)
                if not upper[c] and c > NU: G[c, r, 2] += b * lift.get(r, 1) * np.sin(np.pi * (c - NU) / NL) ** .7
        if k.startswith("wink"): G *= .5
        G += a * (Q - P); G[:, 12] = S[12] * (0 if k.startswith(("blink", "wink")) else 1); K[k] = G[col, row]
        if a or b: print("  %s %s lid %.2f lower %.2f mm" % (k, "L" if s > 0 else "R", a, b * 1e3)) if k in ("blink_L", "blink_R") else None
    # skin colour of the lid, from the lid that shows and the skin above the crease
    H_ = alb.shape[0]; pick = lambda t: alb[int(np.clip((1 - t[1]) * H_, 0, H_ - 1)), int(np.clip(t[0] * H_, 0, H_ - 1)), :3]
    a_ = np.zeros((n, 3)); b_ = np.zeros((n, 3))
    for c in range(n):
        q = [pick(under(P[c, 3] * (1 - t) + P[c, 5] * t)[2]) for t in np.linspace(0, .8, 9)] if upper[c] else [pick(look[c, 9][2])]; a_[c] = np.median(q, 0); b_[c] = pick(look[c, 8][2]) * .5 + pick(look[c, 9][2]) * .5
    for c in (0, NU): a_[c] = b_[c]
    lum = a_.mean(1); med = np.median(a_[mid], 0); bad = np.linalg.norm(a_ - med, axis=1) > .16; a_[bad & upper] = med; a_ = ring_move(a_, 5); b_ = ring_move(b_, 3); y0 = PY0 + slot * (PH + 24); rng = np.random.default_rng(3); from_c = (np.arange(PW) + .5) / PW * n; ci = np.floor(from_c).astype(int); cf = (from_c - ci)[:, None]
    an, bn = a_[ci % n] * (1 - cf) + a_[(ci + 1) % n] * cf, b_[ci % n] * (1 - cf) + b_[(ci + 1) % n] * cf; upn = np.interp(from_c, np.arange(n + 1), np.r_[(np.arange(n) <= NU) * np.sin(np.pi * np.clip(np.arange(n) / NU, 0, 1)) ** .4, 0])
    for j in range(PH):
        t = (j + .5) / PH; w = S_(.45, .98, t); col_ = an * (1 - w) + bn * w; crease = .10 * np.exp(-((t - .87) / .05) ** 2); col_ = col_ * (1 - (crease * upn)[:, None]); lash = np.exp(-(max(t - .115, 0) / .035) ** 2) * (.35 + .65 * upn); col_ = col_ * (1 - lash[:, None]) + np.array(dark) * lash[:, None]
        k = S_(.125, .10, t); col_ = col_ * (1 - k) + np.array(pink) * k; alb[y0 + j, PX0:PX0 + PW] = np.clip(col_, 0, 1)
    g = np.kron(rng.normal(0, 1, (PH // 2, PW // 2)), np.ones((2, 2))); g = (g + np.roll(g, 1, 0) + np.roll(g, 1, 1) + np.roll(g, (1, 1), (0, 1))) / 2.6; alb[y0:y0 + PH, PX0:PX0 + PW] *= 1 + .022 * g[..., None]
    for e_ in range(1, 9):
        for A in (alb,): A[y0 - e_, PX0:PX0 + PW] = A[y0, PX0:PX0 + PW]; A[y0 + PH - 1 + e_, PX0:PX0 + PW] = A[y0 + PH - 1, PX0:PX0 + PW]
    alb[y0 - 8:y0 + PH + 8, PX0 - 8:PX0] = alb[y0 - 8:y0 + PH + 8, PX0:PX0 + 1]; alb[y0 - 8:y0 + PH + 8, PX0 + PW:PX0 + PW + 8] = alb[y0 - 8:y0 + PH + 8, PX0 + PW - 1:PX0 + PW]; orm[y0 - 8:y0 + PH + 8, PX0 - 8:PX0 + PW + 8, :3] = [1, .52, 0]
    orm[y0 - 8:y0 + int(PH * .1), PX0 - 8:PX0 + PW + 8, 1] = .25
    for f, r, g in zip(L["F"], L["Fr"], L["Fc"]):
        F.append([v + o0 for v in f]); wrap = any(c == n - 1 for c, _ in g)
        for c, q in g:
            if r < FOLD: uu = (PX0 + ((n if (c == 0 and wrap) else c) / n) * PW) / 2048; q_ = q if upper[c] or q < 3 else 8; uv.append([uu, 1 - (y0 + ROWV[q_] * PH) / 2048])
            else: uv.append(look[c, q][2])
    # sew: both loops by angle round the middle
    Vall = np.vstack([m.V, V]); mc = P[:, 2].mean(0); ang = lambda v: np.arctan2((v[2] - mc[2]) * 2.0, (v[0] - mc[0]))
    A = list(hole); O_ = [int(x) + o0 for x in L["outer"]]; ouv = {int(L["outer"][c]) + o0: look[c, 12][2] for c in range(n)}; allv = {**huv, **ouv}
    area = lambda l: sum(Vall[l[i]][0] * Vall[l[(i + 1) % len(l)]][2] - Vall[l[(i + 1) % len(l)]][0] * Vall[l[i]][2] for i in range(len(l)))
    if area(A) < 0: A = A[::-1]
    if area(O_) < 0: O_ = O_[::-1]
    for t in sew(Vall, A, O_):
        nrm = np.cross(Vall[t[1]] - Vall[t[0]], Vall[t[2]] - Vall[t[0]]); t = t if nrm[1] < 0 else t[::-1]; F.append(t); uv += [allv[v] for v in t]
    W = {}
    for b, w in head.W.items(): W[b] = np.array([(w[look[c, max(r, 8)][0]] * look[c, max(r, 8)][1]).sum() for c, r in zip(col, row)])
    W = {b: np.r_[m.W.get(b, np.zeros(o0)), w] for b, w in W.items()}
    return M(Vall, F, np.array(uv), W, {k: np.vstack([m.K[k] * (0 if k in ("blink_L", "blink_R", "wink_L", "wink_R") and False else 1), K[k]]) for k in m.K}, None, None, cg.mat, None)


def sew(V, A, B):
    """triangles between two closed loops running the same way, with the shortest cross edges in all"""
    j = int(np.argmin([np.linalg.norm(V[o] - V[A[0]]) for o in B])); B = B[j:] + B[:j]; A, B = A + [A[0]], B + [B[0]]; D = np.linalg.norm(V[A][:, None] - V[B][None], axis=2) ** 2; n, m = D.shape; C = np.full((n, m), 1e9); C[0, 0] = 0; S = np.zeros((n, m), int)
    for i in range(n):
        for j in range(m):
            if i and C[i - 1, j] + D[i, j] < C[i, j]: C[i, j], S[i, j] = C[i - 1, j] + D[i, j], 1
            if j and C[i, j - 1] + D[i, j] < C[i, j]: C[i, j], S[i, j] = C[i, j - 1] + D[i, j], 2
    i, j, T = n - 1, m - 1, []
    while i or j:
        if S[i, j] == 1: T.append([A[i - 1], A[i], B[j]]); i -= 1
        else: T.append([A[i], B[j], B[j - 1]]); j -= 1
    return T


def still(cg, Ls):
    """the new lids do all the closing: the old blink must not pull at the skin round them any more"""
    for k in ("blink_L", "blink_R", "wink_L", "wink_R"):
        d = np.minimum(*[off_almond(L, cg.V) for L in Ls]); cg.K[k] = cg.K[k] * (S_(.006, .014, d)[:, None] if k.startswith("wink") else 0)


def lash_strip(m, L, step, top):
    """each lash was a little three-sided tube (3 rings of 3 and a tip): now a flat blade, turning with the edge of the lid"""
    P = m.V.reshape(-1, 10, 3)[::step]; n = len(P); B, s = L["B"], L["s"]; ring = P[:, :9].reshape(n, 3, 3, 3); mid = ring.mean(2); ln = P[:, 9] - mid[:, 0]; ln /= np.linalg.norm(ln, axis=1, keepdims=True); side = np.cross(ln, np.array([0, -1.0, .25])); side /= np.linalg.norm(side, axis=1, keepdims=True); rad = np.linalg.norm(ring - mid[:, :, None], axis=3).mean(2) * 1.35
    V = np.concatenate([np.stack([mid - side[:, None] * rad[..., None], mid + side[:, None] * rad[..., None]], 2).reshape(n, 6, 3), P[:, 9:]], 1).reshape(-1, 3); F = [[7 * i + a for a in f] for i in range(n) for f in ((0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 6))]
    lim = range(0, NU + 1) if top else list(range(NU, L["n"])) + [0]; E, C = L["P"][list(lim), 2], L["Q"][list(lim), 2]; K = np.zeros_like(V); ang = lambda v: np.arctan2(v[2], -v[1])
    for i in range(n):
        r = mid[i, 0]; w = np.exp(-(np.linalg.norm(E - r, axis=1) / .0016) ** 2) + 1e-9; w /= w.sum(); a, b = w @ E, w @ C; th = (ang(b - B) - ang(a - B)) * (.72 if top else 1); fix = a - r; fix *= max(0, 1 - .0004 / max(np.linalg.norm(fix), 1e-9)); V[i * 7:i * 7 + 7] += fix; cs, sn = np.cos(th), np.sin(th); v = V[i * 7:i * 7 + 7] - a; y, z = -v[:, 1], v[:, 2]; K[i * 7:i * 7 + 7] = np.stack([v[:, 0], -(y * cs - z * sn), y * sn + z * cs], 1) - v + (b - a)
    return V, F, K


def eye_mesh(eye, B, bone, seg=24):
    rb = ballr(eye, B); A = np.radians([4, 9, 14, 19, 24, 28.5, 32.5, 37, 46, 60, 78, 100]); V = [B + [0, -rb(np.array([0, -1.0, 0])), 0]]; F = []
    for i, a in enumerate(A):
        for j in range(seg): t = 2 * np.pi * j / seg; d = np.array([np.sin(a) * np.cos(t), -np.cos(a), np.sin(a) * np.sin(t)]); V.append(B + d * rb(d))
    for j in range(seg): F.append([0, 1 + (j + 1) % seg, 1 + j][::-1])
    for i in range(len(A) - 1):
        for j in range(seg): a, b = 1 + i * seg + j, 1 + i * seg + (j + 1) % seg; F.append([a, b, b + seg, a + seg])
    V = np.array(V); n = normals(V, F); F = [f[::-1] for f in F] if ((V - B) * n).sum() < 0 else F
    uv = np.clip((V - B)[:, [0, 2]] / .0312 + .5, .002, .998); return M(V, F, uv, {bone: np.ones(len(V))})


CALM = {"v_AA": .60, "v_AE": .72, "v_OH": .55, "v_IH": .80, "v_L": .85, "shocked": .85, "wacky_excited": .85, "jawOpen": .82}      # speech opened the mouth as far as a scream


def calm(m):
    if "v_OH" in m.K and "v_OO" in m.K: m.K["v_OH"] = m.K["v_OH"] + .55 * m.K["v_OO"]      # rounder
    for k, q in CALM.items():
        if k in m.K: m.K[k] = m.K[k] * q


def bite(teeth, head):
    """the lower teeth go down as far as the lower lip does, so only their tips stand over it"""
    V = head.V; l = np.nonzero((np.abs(V[:, 0]) < .005) & (V[:, 1] < -.124) & (np.abs(V[:, 2] - 1.6262) < .0022))[0]
    for k, D in teeth.K.items():
        z = head.K[k][l, 2]; z = z[z < min(z.min() * .5, -.0008)]
        if not len(z): continue
        want = np.median(z) + .0012; have = D[teeth.V[:, 1] < -.112, 2].mean(); r = float(np.clip(want / have, .8, 1.9)); teeth.K[k] = D * [1, 1 + (r - 1) * .4, r]
        if abs(have) > .003: print("  BITE", k, "lip %.1f teeth %.1f -> x%.2f" % (np.median(z) * 1e3, have * 1e3, r))


def tongue(sk, teeth, mat):
    """it lay still while the jaw dropped: now it goes down with the lower teeth, the root less than the tip, and lies in the jaw as a soft hump"""
    v = np.unique([a for i, f in enumerate(sk.F) if sk.mi[i] == 1 for a in f]); y = sk.V[v, 1]; t = (y.max() - y) / (y.max() - y.min()); w = .45 + .52 * S_(.1, .85, t); X = np.c_[teeth.V, np.ones(len(teeth.V))]; x = sk.V[v, 0] / np.abs(sk.V[v, 0]).max(); top = S_(np.percentile(sk.V[v, 2], 30), sk.V[v, 2].max(), sk.V[v, 2])
    for k in teeth.K:
        A = np.linalg.lstsq(X, teeth.K[k], rcond=1e-4)[0]; E = (np.c_[sk.V[v], np.ones(len(v))] @ A) * w[:, None]; op = min(np.abs(teeth.K[k][:, 2]).max() / .02, 1); E[:, 2] += op * .0065 * np.exp(-((t - .55) / .33) ** 2) * (1 - .5 * x * x) - op * .0016 * top * np.exp(-(x / .16) ** 2); D = sk.K.get(k); D = np.zeros_like(sk.V) if D is None else D
        D[v] = E + (D[v] if k == "v_L" else 0); sk.K[k] = D
    st = np.cumsum([0] + [len(f) for f in sk.F]); lo, hi = sk.V[v].min(0), sk.V[v].max(0)
    for i, f in enumerate(sk.F):
        if sk.mi[i] == 1: sk.uv[st[i]:st[i + 1]] = np.stack([(sk.V[f, 0] - lo[0]) / (hi[0] - lo[0]), (hi[1] - sk.V[f, 1]) / (hi[1] - lo[1])], 1) * .96 + .02
    sk.mat = [sk.mat[0], mat, sk.mat[2]]


def tonguepic(n=128):
    y, x = np.mgrid[:n, :n] / (n - 1.); t = 1 - y; u = 2 * x - 1; r = np.random.default_rng(2).normal(0, 1, (n, n)); r = (r + np.roll(r, 1, 0) + np.roll(r, 1, 1)) / 1.7; c = np.array([.70, .37, .37]) * (.55 + .5 * S_(.05, .7, t))[..., None] + np.array([.06, .05, .05]) * (S_(.55, 1, t) * (1 - u * u))[..., None]; return np.clip(c * (1 - .16 * np.exp(-(u / .07) ** 2) * S_(.1, .3, t) + .035 * r)[..., None], 0, 1)


def stubble(alb):
    """short hairs up to the edge of the lips: under the long beard that band had been left bare"""
    C = np.array([(600, 258), (540, 292), (500, 345), (462, 395), (484, 470), (462, 545), (500, 608), (540, 668), (600, 705), (662, 684), (722, 624), (775, 560), (800, 480), (775, 400), (722, 335), (662, 280)], float) / 3.3333 + [640, 880]; C = np.vstack([C, C[:1]]); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; rng = np.random.default_rng(8); mid = C[:-1].mean(0); H = alb.shape[0]; n = 900
    t = rng.uniform(0, L[-1], n); p = np.stack([np.interp(t, L, C[:, k]) for k in (0, 1)], 1); out = p - mid; out /= np.linalg.norm(out, axis=1, keepdims=True); off = rng.uniform(1.5, 24, n) ** 1.0; p = p + out * off[:, None]; low = p[:, 0] > 640 + 600 / 3.3333; d = np.where(low[:, None], out * .8 + [.5, 0], np.stack([out[:, 0] * .2 + .35, out[:, 1] * 1.0], 1)); d += rng.normal(0, .22, d.shape); d /= np.linalg.norm(d, axis=1, keepdims=True); dark = np.array([.30, .185, .125]); light = np.array([.66, .45, .30])
    for i in range(n):
        if not low[i] and abs(p[i][1] - mid[1]) < 20: continue             # the dip under the nose stays bare
        ln = rng.uniform(5, 10); c = dark if rng.uniform() < .6 else light; c = c * rng.uniform(.85, 1.15); a0 = .62 * float(S_(0, 6, off[i]))
        for u in np.linspace(0, 1, int(ln * 2)):
            q = p[i] + d[i] * ln * u; x, y = q; j, k = int(y), int(x); fy, fx = y - j, x - k
            for a, b, w in ((0, 0, (1 - fy) * (1 - fx)), (0, 1, (1 - fy) * fx), (1, 0, fy * (1 - fx)), (1, 1, fy * fx)): alb[j + a, k + b] += (c - alb[j + a, k + b]) * w * a0 * (1 - .6 * u)


def flat(e):
    """the clear bulge in front of the iris sinks as a lid comes over it, or it comes through the lid when he blinks while looking aside"""
    for s, a in ((1, "L"), (-1, "R")):
        C = np.array([s * .035, -.093, 1.697]); on = np.nonzero(e.V[:, 0] * s > 0)[0]; r = np.linalg.norm(e.V[on] - C, axis=1); R = np.percentile(r, 40); q = np.minimum(R * .955 / r, 1); D = np.zeros_like(e.V); D[on] = (C - e.V[on]) * (1 - q)[:, None]; print("  EYE", a, "ball %.2f mm, bulge to %.2f" % (R * 1e3, r.max() * 1e3))
        for k in ("blink_", "wink_"): e.K[k + a] = D.copy()


def tuck(m):
    """the pink corner of the eye goes back behind the lid that comes over it; it used to stick through as a dark hook"""
    for k in m.K:
        if k.startswith(("blink", "wink")): m.K[k] = np.zeros_like(m.V) + [0, .0045, 0]
    return m


def lining(m):
    """the inside of the cheeks lay so close under the skin that it came through beside the mouth when the jaw dropped"""
    lv = np.array([v for f in m.F for v in f]); bag = np.zeros(len(m.V), bool); bag[lv[(m.uv[:, 1] < .17) & (m.uv[:, 0] > .6)]] = True; out = np.zeros(len(m.V), bool); out[lv[m.uv[:, 0] < .54]] = True; both = np.nonzero(bag & out)[0]
    if not len(both): both = np.nonzero(bag & (m.V[:, 1] < np.percentile(m.V[bag, 1], 5)))[0]
    b = np.nonzero(bag & ~out)[0]; d = near(tree(m.V[both]), m.V[b])[1]; w = S_(.0015, .010, d); c = np.array([0, -.062, 1.625]); m.V[b] += (c - m.V[b]) * np.array([.24, .10, .06]) * w[:, None]
    for k in m.K: m.K[k][b] *= 1 - .10 * w[:, None]
    print("LINING", len(b), "points in, up to %.1f mm" % ((np.abs(m.V[b, 0] / .76 * .24) * w).max() * 1e3))

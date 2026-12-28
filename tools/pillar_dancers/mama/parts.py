"""Hair, jewellery, boots, nails, lashes. Everything sits on the skin by raycast and takes the skin's weights where it rests on it."""
import math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
# acc atlas rectangles (x0, x1, y0, y1), y up
RECT = dict(boot=(0, .5, .5, 1), sole=(.5, 1, .75, 1), gps=(.5, .75, .5, .75), bootwhite=(.76, 1, .62, .74), bootgreen=(.76, 1, .5, .61), scrunchie=(0, .3, .3, .49),
            black=(.31, .6, .3, .49), gold=(0, .12, 0, .12), silver=(.13, .25, 0, .12), nail=(.26, .38, 0, .12), gem=(.39, .5, 0, .12), led=(.51, .6, 0, .12), led2=(.61, .7, 0, .12),
            liner=(.61, .8, .3, .49), tread=(0, .36, .13, .29))
HAIR = (.545, .995, .01, .70)        # strand strips in the head atlas: 4 columns (roots brown -> pink dip-dye)


class P:
    def __init__(s, nb): s.v = []; s.f = []; s.u = []; s.t = []; s.w = []; s.nb = nb
    def add(s, verts, faces, uvs, tag, w):
        b = len(s.v); s.v += [np.array(x, float) for x in verts]; w = np.asarray(w, float)
        s.w += [w] * len(verts) if w.ndim == 1 else list(w)
        for f, u in zip(faces, uvs): s.f.append([b + i for i in f]); s.u.append(u); s.t.append(tag)


def frame(d, up=(0, 0, 1)):
    d = np.asarray(d, float); d = d / np.linalg.norm(d); a = np.cross(up, d)
    if np.linalg.norm(a) < 1e-4: a = np.cross((0, 1, 0), d)
    a /= np.linalg.norm(a); return a, np.cross(d, a), d


def grid(p, rows, tag, w, rect, close=True, cap0=False, cap1=False, uoff=(0, 1), voff=(0, 1), flip=False):
    """rows: list of rings [(n,3)]"""
    n = len(rows[0]); m = len(rows); V = [q for r in rows for q in r]; F = []; U = []; x0, x1, y0, y1 = rect
    e = .006; x0 += e; x1 -= e; y0 += e; y1 -= e
    X = lambda u: x0 + (x1 - x0) * (uoff[0] + (uoff[1] - uoff[0]) * u); Y = lambda v: y0 + (y1 - y0) * (voff[0] + (voff[1] - voff[0]) * v)
    k = n if close else n - 1
    for i in range(m - 1):
        for j in range(k):
            j2 = (j + 1) % n; f = [i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j]
            u = [(X(j / k), Y(i / (m - 1))), (X((j + 1) / k), Y(i / (m - 1))), (X((j + 1) / k), Y((i + 1) / (m - 1))), (X(j / k), Y((i + 1) / (m - 1)))]
            F.append(f[::-1] if flip else f); U.append(u[::-1] if flip else u)
    for c, i in ((cap0, 0), (cap1, m - 1)):
        if c:
            f = [i * n + j for j in range(n)]; u = [(X(.5 + .4 * math.cos(2 * math.pi * j / n)), Y(.5 + .4 * math.sin(2 * math.pi * j / n))) for j in range(n)]
            r = (i == 0) != flip; F.append(f[::-1] if r else f); U.append(u[::-1] if r else u)
    if np.asarray(w).ndim == 2 and len(w) == m: w = np.repeat(np.asarray(w), n, 0)
    p.add(V, F, U, tag, w)


def torus(p, c, ax, R, r, tag, w, rect, n=16, k=5, sx=1.0, up=(0, 0, 1)):
    a, b, d = frame(ax, up); rows = []
    for i in range(k + 1):
        t = 2 * math.pi * i / k
        rows.append([np.asarray(c) + (a * math.cos(q) * sx + b * math.sin(q)) * (R + r * math.cos(t)) + d * r * math.sin(t) for q in np.linspace(0, 2 * math.pi, n, endpoint=False)])
    # weld the seam: rows[k] == rows[0]
    n0 = len(p.v); grid(p, rows, tag, w, rect)
    for f in p.f[-n * k:]:
        for j in range(4):
            if f[j] >= n0 + n * k: f[j] -= n * k
    del p.v[n0 + n * k:]; del p.w[n0 + n * k:]


def ball(p, c, r, tag, w, rect, n=8, m=5, sc=(1, 1, 1)):
    rows = [[np.asarray(c) + np.array([math.sin(t) * math.cos(q) * sc[0], math.sin(t) * math.sin(q) * sc[1], -math.cos(t) * sc[2]]) * r for q in np.linspace(0, 2 * math.pi, n, endpoint=False)] for t in np.linspace(.25, math.pi - .25, m)]
    grid(p, rows, tag, w, rect, cap0=True, cap1=True)


def box(p, c, axes, half, tag, w, rect, bev=.25, face_rect=None):
    a, b, d = [np.asarray(x, float) for x in axes]; hx, hy, hz = half; B = bev * min(half)
    def loop(ix, z): return [np.asarray(c) + a * x + b * y + d * z for x, y in ((-hx + ix, -hy + B + ix * 0), (-hx + B + ix * 0, -hy + ix), (hx - B, -hy + ix), (hx - ix, -hy + B), (hx - ix, hy - B), (hx - B, hy - ix), (-hx + B, hy - ix), (-hx + ix, hy - B))]
    rows = [loop(B, -hz), loop(0, -hz + B), loop(0, hz - B), loop(B, hz)]
    grid(p, rows, tag, w, rect, cap0=True, cap1=False)
    top = loop(B, hz); x0, x1, y0, y1 = face_rect or rect
    uv = [(x0 + (x1 - x0) * (.5 + .5 * np.dot(q - c, a) / hx), y0 + (y1 - y0) * (.5 + .5 * np.dot(q - c, b) / hy)) for q in top]
    p.add(top, [list(range(8))], [uv], tag, w)


def curve(pts, n):
    """Catmull-Rom through pts, n samples"""
    pts = [np.asarray(q, float) for q in pts]; q = [2 * pts[0] - pts[1]] + pts + [2 * pts[-1] - pts[-2]]; out = []
    for t in np.linspace(0, len(pts) - 1, n):
        i = min(int(t), len(pts) - 2); u = t - i; a, b, c, d = q[i:i + 4]
        out.append(.5 * ((2 * b) + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return out


def lock(p, pts, width, thick, tag, wf, strip, n=9, k=6, out=None, tip=.12, vr=(0, 1)):
    """tapered hair lock: lens cross-section; out(q) = outward direction at q"""
    C = curve(pts, n); rows = []; ws = []
    for i, c in enumerate(C):
        t = i / (n - 1); d = C[min(i + 1, n - 1)] - C[max(i - 1, 0)]; d /= np.linalg.norm(d)
        o = np.asarray(out(c), float); o -= d * np.dot(o, d); o /= max(np.linalg.norm(o), 1e-6); a = np.cross(d, o)
        prof = (.55 + .9 * t if t < .5 else 1.0) * (1 if t < .55 else max(tip, 1 - ((t - .55) / .45) ** 1.6))
        rows.append([c + a * math.cos(q) * width * prof + o * math.sin(q) * thick * prof for q in np.linspace(0, 2 * math.pi, k, endpoint=False)]); ws.append(wf(c, t))
    x0, x1, y0, y1 = HAIR; cw = (x1 - x0) / 4
    grid(p, rows, tag, np.array(ws), (x0 + cw * strip, x0 + cw * (strip + 1), y0, y1), cap1=True, voff=(1 - vr[0], 1 - vr[1]), flip=True)


def build(c):
    T, BI, S, S0, F, G, HEAD, cz, WM, ss, sk, SOLE = [c[k] for k in ("T", "BI", "S", "S0", "F", "G", "HEAD", "cz", "WM", "ss", "sk", "SOLE")]
    nb = len(BI); rng = np.random.default_rng(5)
    def B(**k):
        w = np.zeros(nb)
        for n, x in k.items(): w[BI[n]] = x
        return w
    me = sk.data; Vs = np.array([v.co for v in me.vertices]); bvh = BVHTree.FromPolygons([tuple(v) for v in Vs], [tuple(q.vertices) for q in me.polygons])
    vw = np.zeros((len(Vs), nb))
    for v in me.vertices:
        for g in v.groups: vw[v.index, g.group] = g.weight
    vw /= np.maximum(vw.sum(1, keepdims=True), 1e-9)
    def skinw(q):
        co, n, i, d = bvh.find_nearest(Vector(q)); vs = list(me.polygons[i].vertices); dd = 1 / (np.linalg.norm(Vs[vs] - np.array(co), axis=1) + 1e-4); return (vw[vs] * dd[:, None]).sum(0) / dd.sum()
    def hit(o, d):
        r = bvh.ray_cast(Vector(o), Vector(d).normalized()); return (np.array(r[0]), np.array(r[1])) if r[0] is not None else (None, None)
    acc, hair = P(nb), P(nb)
    # ================================================================= hair
    PT = c["PT"]; H = "head"; Cc = cz((0, -.045, 1.66))
    def wpony(q, t):
        x = t * 5.0 - .3; w = np.zeros(nb)
        for i in range(5):
            k = max(0, 1 - abs(x - i)); w[BI["ponytail_%d" % (i + 1)]] += k
        if x < 0: w[BI["ponytail_1"]] = 1
        if x > 4: w[:] = 0; w[BI["ponytail_5"]] = 1
        return w / w.sum()
    base = PT[0]; ax = PT[1] - PT[0]; a_, b_, d_ = frame(ax, (0, 1, 0))
    for ring, (nl, r0, spread, w0) in enumerate(((8, .010, .040, .040), (13, .024, .085, .036))):
        for i in range(nl):
            th = 2 * math.pi * (i + .5 * ring) / nl; e = a_ * math.cos(th) + b_ * math.sin(th); j = rng.uniform(-1, 1, 3); L = rng.uniform(.86, 1.1)
            side = np.array([e[0], 0, 0]); q = []
            for k, pt in enumerate(PT):
                t = k / 5; f = spread * (.25 + 1.25 * math.sin(min(1, t * 1.15) * math.pi * .62))
                flick = np.array([side[0] * .055, .045 * (.4 + e[1] * .4), .0]) * max(0, t - .72) * 3.4
                q.append(base + (np.asarray(pt) - base) * (1 if k < 2 else .25 + .75 * 1) + (e * r0 if k == 0 else (np.array([e[0] * 1.15, 0, 0]) + np.array([0, 1, 0]) * e.dot([0, .72, -.45]) * .75) * f) + flick + j * .010 * t + np.array([0, 0, -1]) * (L - 1) * .42 * t)
            lock(hair, q, w0 * rng.uniform(.85, 1.2), .011, T["hair"], wpony, [1, 2, 3, 1, 2][int(rng.integers(5))] if ring else 0, n=11, out=lambda q_: q_ - (Cc + [0, .10, -.2]) + np.array([0, .02, 0]))
    hw = B(head=1.0)
    # the gathered hair between skull and scrunchie, so the tail grows out of her head
    h0, _ = hit(Cc + (base - Cc) * 3, Cc - base); nk = []; x0, x1, y0, y1 = HAIR; TH = np.linspace(0, 2 * math.pi, 20, endpoint=False)
    for t, r in ((0, .056), (.35, .043), (.75, .034), (1.0, .031), (1.25, .028)):
        q = []
        for a in TH:
            e = (a_ * math.cos(a) + b_ * math.sin(a)) * (r + .0016 * math.cos(a * 10)); p_ = h0 + (base - h0) * t + e
            if t == 0: d = p_ - Cc; d /= np.linalg.norm(d); p_ = hit(Cc + d * .5, -d)[0] - d * .004
            q.append(p_)
        nk.append(q)
    grid(hair, nk, T["hair"], hw, (x0, x0 + (x1 - x0) / 4, y0, y1), voff=(1, .72))
    # bangs swept to her left + face-framing strands (own bones); every lock starts under the hair at the tie
    def on(p, lift):                                       # push a point onto the skull + lift
        d = np.asarray(p, float) - Cc; d /= np.linalg.norm(d); h, n = hit(Cc + d * .5, -d); return h + d * lift
    for i in range(6):
        t = i / 5; x0 = -.028 + .046 * t
        q = [on(cz((x0 * .5, .042, 1.775)), -.005), on(cz((x0 * .7, -.010, 1.785)), .007), on(cz((x0 + .006, -.075, 1.775)), .015 + .003 * (i % 2)), on(cz((x0 + .030 + .008 * i, -.125, 1.738 - .004 * i)), .020), on(cz((x0 + .052 + .009 * i, -.120, 1.712 - .006 * i)), .014)]
        lock(hair, q, .023, .008, T["hair"], lambda a, b: hw, [0, 1, 2, 0, 1, 3][i], n=11, out=lambda q_: q_ - Cc, vr=(0, .30 + .04 * (i % 3)))
    for s, sx in (("l", 1), ("r", -1)):
        for i in range(3):
            y = -.112 + .024 * i; x = .077 + .003 * i; ln = 1.560 - .030 * i - (.015 if s == "r" else 0)
            q = [on(cz((sx * .026, y + .055, 1.780)), -.005), on(cz((sx * .050, y + .015, 1.765)), .008), on(cz((sx * (x - .004), y, 1.715)), .012), cz((sx * (x + .012), y - .004, 1.655)), cz((sx * (x + .016), y - .010, 1.60)), cz((sx * (x + .004 + .006 * i), y - .020, ln))]
            wf = lambda q_, t: B(head=1 - float(ss(.25, .7, t)), **{"strand_" + s: float(ss(.25, .7, t))})
            lock(hair, q, .0165, .0065, T["hair"], wf, [2, 1, 3][i], n=12, k=6, out=lambda q_: q_ - Cc)
    # pleated scrunchie
    rows = []
    for i in range(7):
        t = 2 * math.pi * i / 6; r = []
        for j in range(28):
            q = 2 * math.pi * j / 28; R = .034 + (.017 + .005 * (j % 2)) * math.cos(t); r.append(base + d_ * (.010 + .018 * math.sin(t) * (1 + .15 * (j % 2))) + (a_ * math.cos(q) + b_ * math.sin(q)) * R)
        rows.append(r)
    grid(acc, rows, T["scrunchie"], hw, RECT["scrunchie"], uoff=(0, 1))
    # ================================================================= choker + chains
    nz = cz((0, -.02, 1.525)); axis = np.array([0, -.012, 0])
    def around(z, a, lift, yc=-.012):
        d = np.array([math.sin(a), -math.cos(a), 0]); h, n = hit(np.array([0, yc, z]) + d * .6, -d); return h + d * lift, d
    A = np.linspace(0, 2 * math.pi, 32, endpoint=False); rows = []
    NC = np.array([0, float(nz[1]) + .012, 0])
    rad = []
    for a in A:
        rr = []
        for dz in (-.016, 0, .016): h, d = around(nz[2] + dz + .012 * -math.cos(a) * .6, a, 0, NC[1]); rr.append(np.linalg.norm((h - NC)[:2]))
        rad.append(max(rr))
    rad = np.minimum(np.array(rad), np.median(rad) * 1.25)
    for dz, l in ((-.015, -.004), (-.017, .003), (-.014, .006), (.014, .006), (.017, .003), (.015, -.004)):
        rows.append([NC + np.array([math.sin(a) * (r + l), -math.cos(a) * (r + l), nz[2] + dz - .007 * math.cos(a)]) for a, r in zip(A, rad)])
    ck = B(neck_01=.75, head=.25); grid(acc, rows, T["black"], ck, RECT["black"], uoff=(0, 4 / 4))
    for i in range(16):
        a = 2 * math.pi * (i + .5) / 16; r = np.interp(a, A, rad); d = np.array([math.sin(a), -math.cos(a), 0]); q = NC + d * (r + .005) + [0, 0, nz[2] - .007 * math.cos(a)]
        x, y, z = frame(d); ring = [q + (x * math.cos(t) + y * math.sin(t)) * .0062 for t in np.linspace(0, 2 * math.pi, 5, endpoint=False)]
        grid(acc, [ring, [q + d * .013 + (x * math.cos(t) + y * math.sin(t)) * .0012 for t in np.linspace(0, 2 * math.pi, 5, endpoint=False)]], T["silver"], ck, RECT["silver"], cap1=True)
    fr = NC + np.array([0, -(rad[0] + .012), nz[2] - .022]); torus(acc, fr, (0, -1, .25), .015, .0032, T["silver"], ck, RECT["silver"], n=14, k=5)
    for z0, drop, R, k, seed in ((1.508, .092, .0082, 34, 0), (1.506, .132, .0098, 34, 1)):
        q = [];
        for a in np.linspace(-math.pi, math.pi, 160, endpoint=False):
            zz = z0 - drop * ((1 + math.cos(a)) / 2) ** 3.2; h, d = around(float(cz((0, -.05, zz))[2]), a, .0055); q.append(h)
        q = np.array(q)
        for _ in range(6): q = .25 * np.roll(q, 1, 0) + .5 * q + .25 * np.roll(q, -1, 0)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([q, q[:1]]), axis=0), axis=1))]; Q = np.vstack([q, q[:1]]); step = L[-1] / k; R = step * .62
        at = lambda s: np.array([np.interp(s % L[-1], L, Q[:, i]) for i in range(3)])
        for i in range(k):
            s = (i + .5) * step; p0 = at(s); d = at(s + .003) - at(s - .003); d /= np.linalg.norm(d); h, n, _, _ = bvh.find_nearest(Vector(p0)); n = np.array(n)
            sd = np.cross(d, n); tl = .5 if i % 2 else -.5; nn = n * math.cos(tl) + sd * math.sin(tl)
            if p0[1] > .02 and abs(p0[0]) < .05: continue                                 # under the ponytail
            a2 = np.cross(nn, d); rows2 = []; rr = R * .30
            for kk in range(5):
                t = 2 * math.pi * kk / 4; rows2.append([p0 + n * rr * .4 + (d * math.cos(u) * 1.15 + a2 * math.sin(u) * .72) * (R - rr + rr * math.cos(t)) + nn * rr * math.sin(t) for u in np.linspace(0, 2 * math.pi, 8, endpoint=False)])
            grid(acc, rows2, T["gold"], skinw(p0), RECT["gold"])
        if seed:                                                                           # heart pendant with a pink stone
            h, d = around(float(cz((0, -.05, z0 - drop))[2]) - .026, 0, .008); wp = skinw(h); n = np.array([0, -1, .15])
            pts = [(16 * math.sin(t) ** 3 / 16, (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 16) for t in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
            mk = lambda s_, o: [h + np.array([x * .021 * s_, 0, z * .021 * s_]) + n * o for x, z in pts]
            grid(acc, [mk(.85, -.003), mk(1, .001), mk(.9, .0055), mk(.66, .0045)], T["gold"], wp, RECT["gold"], cap0=True, cap1=False); grid(acc, [mk(.66, .0045), mk(.40, .009)], T["gem"], wp, RECT["gem"], cap1=True)
    # ================================================================= hoops, bangles, navel ring, studs
    for s, sx in (("l", 1), ("r", -1)):
        e = HEAD["earring_" + s]; h, n = hit(e + np.array([sx * .1, 0, .006]), (-sx, 0, 0)); e = np.array([h[0] if h is not None else e[0], e[1], e[2]])
        torus(acc, e + np.array([sx * .003, .0, -.036]), (1, 0, .0), .038, .0036, T["gold"], B(**{"earring_" + s: 1}), RECT["gold"], n=22, k=5)
        w0, e0 = HEAD["hand_" + s], HEAD["lowerarm_" + s]; d = (e0 - w0) / np.linalg.norm(e0 - w0)
        for i in range(3 if s == "l" else 2): torus(acc, w0 + d * (.022 + .015 * i) + np.array([0, .004, .001]), d + rng.uniform(-.12, .12, 3), .0355, .0052, T["gold"], B(**{"lowerarm_" + s: .8, "hand_" + s: .2}), RECT["gold"], n=18, k=5)
    h, n = hit((0, -1, float(cz((0, -.25, 1.050))[2])), (0, 1, 0)); wb = skinw(h)
    nav = h; torus(acc, h + [0, -.004, .004], (1, 0, 0), .009, .0018, T["silver"], wb, RECT["silver"], n=10, k=4); ball(acc, h + [0, -.010, -.010], .0072, T["gem"], wb, RECT["gem"], n=8, m=5)
    h, n = hit(cz((.0165, -.6, 1.6145)), (0, 1, 0)); ball(acc, h + n * .001, .0032, T["gem"], hw, RECT["silver"], n=6, m=4)   # nose stud
    # ================================================================= coffin nails
    fing = ["thumb", "index", "middle", "ring", "pinky"]
    for s, sx in (("l", 1), ("r", -1)):
        hb = HEAD["hand_" + s]; up = np.cross(HEAD["index_01_" + s] - hb, HEAD["pinky_01_" + s] - hb) * sx
        up /= np.linalg.norm(up)
        if up[2] < 0: up = -up                                                              # back of the hand faces up/out in the A pose
        for i, f in enumerate(fing):
            tip = S[np.unique(F[G == "joint-%s-finger-%d-4" % (s, i + 1)])].mean(0); j3 = HEAD[f + "_03_" + s]; d = tip - j3; d /= np.linalg.norm(d)
            u = up if f != "thumb" else np.cross(d, np.cross(up + .9 * np.array([-sx, 0, 0]), d))
            u = u - d * u.dot(d); u /= np.linalg.norm(u); a = np.cross(d, u); r0, _ = hit(tip - d * .008 + u * .05, -u)
            if r0 is None: r0 = tip + u * .006
            wd = .0058 if f != "thumb" else .0074; ln = .024 if f not in ("pinky", "thumb") else .020; rows = []
            for t, wx in ((-.25, .72), (0, 1), (.45, 1.0), (.85, .74), (1, .58)):
                rows.append([r0 + d * (ln * t) + a * wd * wx * x + u * (.0022 + .0022 * (1 - x * x) - .0045 * max(0, t) ** 2) for x in (-1, -.5, 0, .5, 1)] + [r0 + d * (ln * t) + a * wd * wx * x + u * (.0006 - .0045 * max(0, t) ** 2) for x in (.6, -.6)])
            grid(acc, rows, T["nail"], B(**{f + "_03_" + s: 1}), RECT["nail"], cap1=True, cap0=True)
    # ================================================================= platform boots
    for s, sx in (("l", 1), ("r", -1)):
        fj = HEAD["foot_" + s]; ax_ = fj[0]; wfoot = B(**{"foot_" + s: 1}); wc = lambda z: B(**{"foot_" + s: 1 - float(ss(.17, .27, z)), "calf_" + s: float(ss(.17, .27, z))})
        ot = sx * .10
        def pl(x, y, z): x2 = x * math.cos(ot) - y * math.sin(ot) * 1; return np.array([ax_ + x * math.cos(ot) - y * math.sin(ot), -.02 + x * math.sin(ot) + y * math.cos(ot), z])
        cy = lambda y: .064 - .012 * ss(-.05, .03, y) + .003 * ss(-.05, -.14, y)
        n = 30; out = []
        for i in range(n):                                                                  # outline, heel +y, toe -y
            t = 2 * math.pi * i / n; yy = math.cos(t); y = (.085 if yy > 0 else .200) * np.sign(yy) * abs(yy) ** .85; x = math.sin(t); x = np.sign(x) * abs(x) ** .72 * cy(y); out.append((x, y))
        ring = lambda k, z, dy=0: [pl(x * k, y * k + dy, z + .020 * float(ss(-.13, -.21, y)) * (1 if z < .02 else .5)) for x, y in out]
        rows = [ring(.86, .0), ring(1.0, .006), ring(1.04, .028), ring(.985, .034), ring(.985, .042), ring(1.045, .048), ring(1.045, .074), ring(1.0, SOLE + .001), ring(.90, SOLE + .002)]
        grid(acc, rows, T["sole"], wfoot, RECT["sole"], uoff=(0, 1))
        tr = RECT["tread"]; acc.add(rows[0], [list(range(n))[::-1]], [[(tr[0] + .01 + (tr[1] - tr[0] - .02) * (out[j][1] + .200) / .285, (tr[2] + tr[3]) / 2 + (tr[3] - tr[2] - .02) * out[j][0] * sx / .14) for j in range(n)][::-1]], T["sole"], wfoot)
        # one-piece upper: lofted from the sole outline over the toe box and instep into three fat rolls
        shin = HEAD["calf_" + s]; n = 24; T0 = [2 * math.pi * i / n for i in range(n)]; O = []
        for t in T0:
            yy = math.cos(t); y = (.085 if yy > 0 else .200) * np.sign(yy) * abs(yy) ** .85; x = math.sin(t); O.append((np.sign(x) * abs(x) ** .72 * cy(y), y))
        def shaft(z):
            r = .060 + .0105 * abs(math.sin(math.pi * 3 * max(0, z - .165) / .140)) ** .8 + .004 * float(ss(.2, .3, z)); k = (z - fj[2]) / (shin[2] - fj[2]); cc = fj + (shin - fj) * k + np.array([0, .004, 0]); cc[2] = z
            return [cc + np.array([math.sin(t + (ot if 0 else 0)) * r * .94, math.cos(t) * r * 1.03, 0]) for t in T0]
        rows = []; ws = []; top = shaft(.165)
        for u in (0, .14, .28, .42, .56, .70, .85):
            r = []
            for (x, y), q3 in zip(O, top):
                p0 = pl(x * .955, y * .965, SOLE - .008 + .010 * float(ss(-.13, -.21, y))); toe = float(ss(-.02, -.16, y)); p1 = p0 + [0, 0, .045 + .012 * toe]
                p2 = p0 + (q3 - p0) * np.array([.55, .55, 0]) + [0, 0, .066 + .008 * (1 - toe)]
                r.append(p0 * (1 - u) ** 3 + 3 * p1 * u * (1 - u) ** 2 + 3 * p2 * u * u * (1 - u) + q3 * u ** 3)
            rows.append(r); ws.append(wc(float(np.mean([q[2] for q in r]))))
        for z in np.linspace(.165, .305, 13): rows.append(shaft(z)); ws.append(wc(z))
        tp = rows[-1]; cc = np.mean(tp, 0); rows.append([cc + (q - cc) * .90 + [0, 0, .003] for q in tp]); ws.append(ws[-1]); rows.append([cc + (q - cc) * .84 - [0, 0, .03] for q in tp]); ws.append(ws[-1])
        grid(acc, rows, T["boot"], np.array(ws), RECT["boot"], flip=True)
        ub = BVHTree.FromPolygons([tuple(q) for r in rows for q in r], [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(rows) - 1) for j in range(n)])
        # tongue, lime straps, buckles
        for i, z in enumerate((.282, .240, .198, .160)):                                   # straps hug the upper by raycast
            rr = []
            for x in np.linspace(-1, 1, 9):
                an = x * 1.05; dr = np.array([math.sin(an + ot * .5), -math.cos(an + ot * .5), .0 if i < 3 else .55]); dr /= np.linalg.norm(dr); q0_ = np.array([ax_, fj[1] + .004, z - (0 if i < 3 else .03)])
                h_, n_, _, _ = ub.ray_cast(Vector(q0_ + dr * .3), Vector(-dr)); h_ = np.array(h_); up_ = np.array([0, 0, 1.0]) - dr * dr[2]; up_ /= np.linalg.norm(up_)
                rr.append([h_ + dr * .0060 + up_ * .0075, h_ + dr * .0060 - up_ * .0075, h_ - dr * .004 - up_ * .009, h_ - dr * .004 + up_ * .009])
            grid(acc, rr, T["bootgreen"] if i % 2 else T["bootwhite"], wc(z), RECT["bootgreen" if i % 2 else "bootwhite"], cap0=True, cap1=True)
        h_, n_, _, _ = ub.ray_cast(Vector((ax_, .4, .296)), Vector((0, -1, 0))); torus(acc, np.array(h_) + [0, .004, .004], (1, 0, 0), .013, .0035, T["bootgreen"], wc(.29), RECT["bootgreen"], n=10, k=4)
    # GPS ankle monitor over the right boot, double anklet left
    cf, ft = HEAD["calf_r"], HEAD["foot_r"]; z = .335; q0 = ft + (cf - ft) * ((z - ft[2]) / (cf[2] - ft[2])); q0[2] = z; rows = []; ang = np.linspace(0, 2 * math.pi, 22, endpoint=False); rad2 = []
    for a in ang: d = np.array([math.sin(a), -math.cos(a), 0]); h, _ = hit(q0 + d * .12, -d); rad2.append(np.linalg.norm((h - q0)[:2]))
    wk = B(calf_r=1)
    for dz, l in ((-.013, 0), (-.013, .005), (.013, .005), (.013, 0)): rows.append([q0 + np.array([math.sin(a) * (r + l), -math.cos(a) * (r + l), dz]) for a, r in zip(ang, rad2)])
    grid(acc, rows, T["black"], wk, RECT["black"])
    d = np.array([-.94, -.34, 0]); d /= np.linalg.norm(d); a, b, _ = frame(d); h, _ = hit(q0 + d * .12, -d); r = np.linalg.norm((h - q0)[:2]); bc = q0 + d * (r + .017)
    box(acc, bc, (a, b, d), (.030, .038, .016), T["gps"], wk, (.5, .52, .5, .52), bev=.4, face_rect=RECT["gps"])
    ball(acc, bc + d * .016 + b * .022 + a * .014, .0052, T["led"], wk, RECT["led"], n=8, m=4); ball(acc, bc + d * .016 + b * .022 - a * .014, .0038, T["led2"], wk, RECT["led2"], n=8, m=4)
    cf, ft = HEAD["calf_l"], HEAD["foot_l"]; q0 = ft + (cf - ft) * ((z - ft[2]) / (cf[2] - ft[2])); q0[2] = z
    for i in range(2):                                                                     # double gold anklet, fitted
        rows = []; sl = .10 * (-1) ** i
        for k in range(5):
            t = 2 * math.pi * k / 4; rr = []
            for a in np.linspace(0, 2 * math.pi, 20, endpoint=False):
                d = np.array([math.sin(a), -math.cos(a), 0]); zz = z + .012 * i - .004 + sl * .05 * math.cos(a); h, _ = hit(np.array([q0[0], q0[1], zz]) + d * .12, -d); rr.append(h + d * (.0030 + .0026 * math.cos(t)) + np.array([0, 0, .0026 * math.sin(t)]))
            rows.append(rr)
        grid(acc, rows, T["gold"], B(calf_l=1), RECT["gold"])
    # white pocket liners peeking under the front hems
    for sx in (1, -1):
        rows = []; ws = []
        for j in range(5):
            r = []; zz = .768 - .014 * j
            for i in range(4):
                x = sx * (.118 + .017 * i); h, n = hit(cz((x, -.6, zz)), (0, 1, 0)); r.append(h + n * (.0075 if j > 0 else -.004) + [0, -.002 * (i % 2), .010 * (i in (0, 3)) * (j == 4)]); ws.append(skinw(h))
            rows.append(r)
        grid(acc, rows, T["liner"], np.array(ws), RECT["liner"], close=False, flip=sx > 0)
    # ================================================================= lashes (MakeHuman lash strips: they carry the blink shapes)
    lsel = np.isin(G, ["helper-l-eyelashes-1", "helper-r-eyelashes-1", "helper-l-eyelashes-2", "helper-r-eyelashes-2"]); lf = F[lsel]; lu = mhuv(c, lsel); ids = np.unique(lf); inv = {i: k for k, i in enumerate(ids)}
    LV = S[ids].copy(); up2 = np.isin(ids, np.unique(F[np.isin(G, ["helper-l-eyelashes-2", "helper-r-eyelashes-2"])]))
    for i in range(len(LV)):
        co, n, _, dd = bvh.find_nearest(Vector(LV[i])); k = 1.75 if up2[i] else .70; co = np.array(co); LV[i] = co + (LV[i] - co) * k + (np.array([np.sign(LV[i][0]) * .35, 0, .35]) * dd * .9 if up2[i] else 0)
    lash = c["make"]("Lashes", LV, [[inv[i] for i in f] for f in lf], list(lu), [T["lash"]] * len(lf), S0[ids], np.tile(B(head=1), (len(ids), 1)), {k: d[ids] for k, d in c["face_d"].items()})
    o1 = c["make"]("Hair", hair.v, hair.f, hair.u, hair.t, hair.v, np.array(hair.w)); o2 = c["make"]("Acc", acc.v, acc.f, acc.u, acc.t, acc.v, np.array(acc.w))
    return [o1, o2, lash]


def mhuv(c, sel):
    import mh
    V, VT, F, FT, G = mh.load_base(); u = VT[FT[sel]].copy()
    for g in np.unique(G[sel]):
        m = G[sel] == g; a = u[m]; lo, hi = a.reshape(-1, 2).min(0), a.reshape(-1, 2).max(0); a = (a - lo) / (hi - lo); a[..., 1] = a[..., 1] * .5 + (.5 if g.endswith("2") else 0); u[m] = a
    return u

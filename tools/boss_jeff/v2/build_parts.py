"""Hat, hair, brows, goatee, shades, jewellery, boots, cape, belt, nails, stain. Everything rests on the body by raycast."""
import math
import numpy as np
from parts import P, grid, torus, ball, curve, frame
from atlas import T, RECT, CARD, top_b, sh_w, sh_h
A = np.array
def unit(v): v = np.asarray(v, float); return v / max(np.linalg.norm(v), 1e-9)
def heart2(n):
    """heart outline, width 1, centred, y up"""
    t = np.linspace(0, 2 * math.pi, n, endpoint=False); x = 16 * np.sin(t) ** 3; y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t); return np.stack([x / 32, (y + 2.5) / 32], 1)


def _bottom(x, z):
    """inside of a bottom seen from behind, cheek radius 1 (outline of the user's butt-cheek glasses, from ../jeff_hair.py)"""
    top = .62 - .12 * (x / 1.5) ** 2 - .10 * math.exp(-(x / .3) ** 2); hips = 1.62 - .55 * max(0., z + .15) ** 1.4; return z < top and abs(x) < hips and min((x - .6) ** 2, (x + .6) ** 2) + (z + .15) ** 2 < 1


def butt2(n):
    """the outline, width 1, centred, y up"""
    pts = []
    for t in np.linspace(0, 2 * math.pi, n, endpoint=False) + math.pi / n:
        lo, hi = 0., 2.5
        for _ in range(26): m = (lo + hi) / 2; lo, hi = (m, hi) if _bottom(math.sin(t) * m, -.2 + math.cos(t) * m) else (lo, m)
        pts.append((math.sin(t) * lo / 3.2, (math.cos(t) * lo - .0) / 3.2))
    return A(pts)


def heart(p, c, ax, up, nrm, size, depth, tag, w, rect, n=22, ring=None):
    """domed heart: rim, bevel, crown"""
    h = heart2(n) * size; ax, up, nrm = unit(ax), unit(up), unit(nrm); rows = []
    for s, z in ((1.0, 0), (1.0, .45), (.88, .8), (.55, 1.0)): rows.append([A(c) + ax * a * s + up * (b * s + .02 * size * (1 - s)) + nrm * z * depth for a, b in h])
    grid(p, rows, tag, w, rect, cap1=True, flip=True)
    if ring: heart_ring(p, c, ax, up, nrm, size * 1.0, ring, T["gold"], w, RECT["gold"], n, k=4)


def heart_ring(p, c, ax, up, nrm, size, r, tag, w, rect, n=26, k=5, lift=0.0, wrap=0.0, oval=1.0, shape=heart2):
    h = shape(n) * size; h[:, 1] *= oval; pts = [A(c) + ax * a + up * b + nrm * (lift - wrap * a * a) for a, b in h]; rows = []
    for i in range(n + 1):
        q, a, b = pts[i % n], pts[(i - 1) % n], pts[(i + 1) % n]; d = unit(unit(b - q) + unit(q - a)); o = unit(np.cross(d, nrm)); rows.append([q + (o * math.cos(t) + nrm * math.sin(t)) * r for t in np.linspace(0, 2 * math.pi, k, endpoint=False)])
    grid(p, rows, tag, w, rect, uoff=(0, 1), flip=False)


def fixband(p, f0, n):
    """3-row band: the outer face shows the whole stripe rect, the two edges only its rims"""
    x0, x1, y0, y1 = RECT["band"]; yy = [y0 + .001, y0 + .003, y1 - .003, y1 - .001]
    for k in range(3 * n):
        i = k // n; ys = [q[1] for q in p.u[f0 + k]]; lo = min(ys); p.u[f0 + k] = [(q[0], yy[i] if q[1] - lo < 1e-9 else yy[i + 1]) for q in p.u[f0 + k]]


def tube(p, pts, r, tag, wf, rect, n=20, k=6, up=(0, 0, 1), caps=True, vrep=1):
    C = curve(pts, n); rows = []; ws = []
    for i, c in enumerate(C):
        d = unit(C[min(i + 1, n - 1)] - C[max(i - 1, 0)]); a, b, _ = frame(d, up); rr = r(i / (n - 1)) if callable(r) else r; rows.append([c + (a * math.cos(q) + b * math.sin(q)) * rr for q in np.linspace(0, 2 * math.pi, k, endpoint=False)]); ws.append(wf(c, i / (n - 1)) if callable(wf) else wf)
    grid(p, rows, tag, A(ws), rect, cap0=caps, cap1=caps)


def lock(p, pts, width, thick, tag, w, strip, rect, n=7, out=None, vr=(0, 1), ncol=4, root=.7, curl=0.0):
    """hair lock: lens section (left, crown, right, under); the strand texture runs along it and its alpha tears the edges and tip"""
    C = curve(pts, n); rows = []
    for i, c in enumerate(C):
        t = i / (n - 1); d = unit(C[min(i + 1, n - 1)] - C[max(i - 1, 0)]); o = np.asarray(out(c), float); o = unit(o - d * np.dot(o, d)); a = np.cross(d, o); pr = (root + (1 - root) * min(1, t * 3)) * (1 - .45 * max(0, t - .5) * 2)
        rows.append([c - a * width * pr, c + o * thick * pr, c + a * width * pr, c - o * thick * pr * .5])
    x0, x1, y0, y1 = rect; cw = (x1 - x0) / ncol; X = [x0 + cw * strip + .003, x0 + cw * (strip + .5), x0 + cw * (strip + 1) - .003]; Y = lambda t: y1 - .002 - (y1 - y0 - .004) * (vr[0] + (vr[1] - vr[0]) * t); V = [q for r in rows for q in r]; F, U = [], []
    for i in range(n - 1):
        for j, (ua, ub) in enumerate(((0, 1), (1, 2), (2, 1), (1, 0))):
            j2 = (j + 1) % 4; F.append([i * 4 + j, (i + 1) * 4 + j, (i + 1) * 4 + j2, i * 4 + j2]); a, b = Y(i / (n - 1)), Y((i + 1) / (n - 1)); U.append([(X[ua], a), (X[ua], b), (X[ub], b), (X[ub], a)])
    p.add(V, F, U, tag, w if callable(w) is False else A([w(c) for c in C for _ in range(4)]))


def card(p, rows, tag, w, rect):
    """open strip of quads, rows root -> tip"""
    n = len(rows[0]); m = len(rows); x0, x1, y0, y1 = rect; F, U = [], []
    for i in range(m - 1):
        for j in range(n - 1): F.append([i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1]); a, b = x0 + (x1 - x0) * j / (n - 1), x0 + (x1 - x0) * (j + 1) / (n - 1); c, d = y1 - (y1 - y0) * i / (m - 1), y1 - (y1 - y0) * (i + 1) / (m - 1); U.append([(a, c), (a, d), (b, d), (b, c)])
    p.add([q for r in rows for q in r], F, U, tag, w)


def link(p, c, T_, ax, R, r, tag, w, rect, n=6, k=3, sx=1.5):
    """one chain link: long side along T_, opening towards ax"""
    T_ = unit(T_); ax = unit(np.asarray(ax, float) - T_ * np.dot(ax, T_)); torus(p, c, ax, R, r, tag, w, rect, n=n, k=k, sx=sx, up=np.cross(ax, T_))


def chain(p, pts, nrm, wf, R=.0038, r=.0012, tag="gold", n=6):
    """links along a curve, every other one turned"""
    C = A(curve(pts, 200)); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; m = max(3, int(s[-1] / (R * 2.35)))
    for i in range(m):
        t = (i + .5) / m; a = A([np.interp(t * s[-1], s, C[:, k]) for k in range(3)]); j = min(int(np.searchsorted(s, t * s[-1])), 198); d = unit(C[j + 1] - C[max(j - 1, 0)]); nn = A(nrm(a) if callable(nrm) else nrm, float); link(p, a, d, nn if i % 2 == 0 else np.cross(d, nn), R, r, T[tag], wf(a, t) if callable(wf) else wf, RECT[tag], n=n)


def studs(p, pts, r, tags, w, n=6, m=4):
    for i, q in enumerate(pts): t = tags[i % len(tags)]; ball(p, q, r, T[t], w(q) if callable(w) else w, RECT[t], n=n, m=m)


def star(p, c, ax, up, nrm, R, depth, tag, w):
    """domed five-point star"""
    ax, up, nrm = unit(ax), unit(up), unit(nrm); x0, x1, y0, y1 = RECT[tag]; V = [A(c) + nrm * depth] + [A(c) + (ax * math.sin(a) + up * math.cos(a)) * (R if i % 2 == 0 else R * .46) + nrm * (.0 if i % 2 == 0 else .15 * depth) for i in range(10) for a in [math.pi * i / 5]]; V += [q - nrm * depth * .5 for q in V[1:]]
    F = [[0, 1 + (i + 1) % 10, 1 + i] for i in range(10)] + [[1 + i, 1 + (i + 1) % 10, 11 + (i + 1) % 10, 11 + i] for i in range(10)]
    if np.dot(np.cross(V[F[0][1]] - V[0], V[F[0][2]] - V[0]), nrm) < 0: F = [f[::-1] for f in F]
    p.add(V, F, [[(x0 + (x1 - x0) * (.3 + .4 * (k % 2)), y0 + (y1 - y0) * (.3 + .4 * (k // 2))) for k in range(len(f))] for f in F], T[tag], w)


def build(c):
    B, HEAD, hit, inward, skinw, rng, EYE, scalpline, along, FB = [c[k] for k in ("B", "HEAD", "hit", "inward", "skinw", "rng", "EYE", "scalpline", "along", "FB")]; NB = c["NB"]; BI = c["BI"]
    cl, hr, fh, ln = P(NB), P(NB), P(NB), P(NB); ss = c["body"].ss; hd = B({"head": 1})
    # ============================================================= hat (frame: o, right x, front f, axis n)
    n_ = unit(HEAD["hat"] * 0 + [0, .296, .955]); f_ = A([0, -n_[2], n_[1]]); x_ = A([1., 0, 0]); o_ = A([0, .119, 1.9275]) + f_ * .075; wh = B({"hat": 1}); H = lambda x, f, h: o_ + x_ * x + f_ * f + n_ * h; N = 52; TH = np.linspace(0, 2 * math.pi, N, endpoint=False)
    def crown(t, k):
        """t angle (0 = front), k 0 base .. 1 top rim .. 2 centre"""
        s = math.sin(t); co = math.cos(t)
        if k <= 1: q = 1 - .13 * k ** 1.5; h = .010 + .150 * k; pin = .020 * k * math.exp(-((abs(t if t < math.pi else t - 2 * math.pi) - .75) / .30) ** 2); return ((.119 * q - pin * .9) * s, (.134 * q + .006 * k - pin * .5) * co, h + .010 * k * co)
        r = 2 - k; q = .87 * (1 - (1 - r) ** 2 * .0) * r; x = .119 * q * s; f = (.134 * q + .006 * r) * co; h = .160 + .010 * r * co + .010 * math.sin(min(1, (1 - r) * 3) * math.pi / 2); h -= .036 * math.exp(-(x / .026) ** 2) * (1 - .6 * ss(.5, 1, r) * (co < 0)); return (x, f, float(h))
    ks = [0, .2, .4, .6, .78, .92, 1.0, 1.06, 1.14, 1.26, 1.42, 1.60, 1.78, 1.93]; grid(cl, [[H(*crown(t, k)) for t in TH] for k in ks], T["hat"], wh, RECT["hat"], cap1=True, voff=(.45, 1), uoff=(0, 2) if 0 else (0, 1), flip=True)
    def brim(t, r):
        s, co = math.sin(t), math.cos(t); x = (.119 + (.238 - .119) * r - .022 * r * r * abs(s)) * s; f = (.134 + (.255 - .134) * r) * co; h = .010 + .088 * r ** 1.7 * abs(s) ** 2.2 - .020 * r ** 1.5 * co * co - (.006 * r if co > .7 else 0); return x, f, h
    rr = [0, .22, .44, .64, .82, .94, 1.0]; rows = [[H(*brim(t, r)) + n_ * (.0022) for t in TH] for r in rr] + [[H(*brim(t, r)) - n_ * (.0028) for t in TH] for r in rr[::-1]]
    grid(cl, rows, T["hat"], wh, RECT["hat"], voff=(0, .42))
    tb = [H(*(A(brim(t, 1.0)))) for t in np.linspace(0, 2 * math.pi, 53)]; tube(cl, tb, .0042, T["gold"], wh, RECT["gold"], n=61, k=4, caps=False)
    grid(cl, [[H(*(A(crown(t, k)) * [e, e, 1])) + n_ * dh for t in TH] for k, e, dh in ((0, 1.005, .000), (.02, 1.035, .001), (.17, 1.040, .0), (.20, 1.0, .0))], T["band"], wh, RECT["band"], flip=True); fixband(cl, len(cl.u) - 3 * N, N)
    cf = crown(0, .10); heart(cl, H(0, cf[1] * 1.045, .030), x_, n_, f_, .040, .008, T["gem"], wh, RECT["gem"], ring=.0028)
    for t in np.linspace(.35, 2 * math.pi - .35, 11): q = crown(t, .1); e = unit(x_ * math.sin(t) + f_ * math.cos(t)); ball(cl, H(q[0] * 1.045, q[1] * 1.045, .027), .0062, T["gold"], wh, RECT["gold"], n=6, m=4)
    hat_extra(cl, H, crown, brim, x_, f_, n_, wh)
    pl = B({"plume": 1})
    for j, (L, lean, w0, f0) in enumerate(((.225, .070, .031, .02), (.185, .105, .026, -.004), (.150, .040, .023, .036), (.205, .125, .024, .010), (.125, .085, .020, .026))):          # plumes on his left
        r0 = H(.122, f0, .022); pts = curve([r0, r0 + n_ * L * .45 + x_ * lean * .25 - f_ * .035, r0 + n_ * L * .85 + x_ * lean * .7 - f_ * .085, r0 + n_ * L * .96 + x_ * lean - f_ * .145 ], 13); rows = []
        for i, q in enumerate(pts): d = unit(pts[min(i + 1, 12)] - pts[max(i - 1, 0)]); a = unit(np.cross(d, x_ * .9 + f_ * .25)); m = np.cross(a, d); rows.append([q - a * w0 + m * .010, q - a * w0 * .5 + m * .003, q, q + a * w0 * .5 + m * .003, q + a * w0 + m * .010])
        n0 = len(hr.v); tube(cl, pts, lambda t: .0016 * (1 - .8 * t), T["white"], lambda q, t: B({"hat": 1 - min(1, t * 6), "plume": min(1, t * 6)}), RECT["white"], n=6, k=3); card(hr, rows, T["feather"], pl, (CARD["feather"][0] + .1 * (j % 3) + .002, CARD["feather"][0] + .1 * (j % 3 + 1) - .002, CARD["feather"][2], CARD["feather"][3]))
    # ============================================================= hair
    C0 = A([0, .020, 1.850])
    def on(q, lift):
        d = unit(A(q, float) - C0); co, n, i, dd = FB.ray_cast(tuple(C0 + d * .4), tuple(-d)); return (A(co) if co is not None else C0 + d * .13) + d * lift
    def pol(az, z, r=.14): a = math.radians(az); return A([math.sin(a) * r, -math.cos(a) * r + .02, z])
    outh = lambda q: A(q) - (C0 + [0, .0, -.05]); W = B({"head": 1}); WQ = lambda c: (lambda k: B({"head": 1 - k, "hat": k}))(float(np.clip((c[2] - 1.944) / .014, 0, 1)))        # quiff: hairline on the head, top squashed by the hat
    hx = lambda: int(rng.integers(3)); HR = CARD["hair"]
    nh = len(hr.v)
    for row, (z0, nl, up, wd) in enumerate(((1.947, 14, .016, .0150), (1.960, 14, .024, .0165), (1.972, 12, .024, .0175))):                       # pompadour under the brim
        for i in range(nl):
            az = -56 + 112 * (i + .5 * (row % 2)) / (nl - 1) + rng.uniform(-3, 3); e = math.cos(math.radians(az)); s = math.sin(math.radians(az)); r = on(pol(az, z0 - .012 * (1 - e)), .002); sw = .050 + rng.uniform(-.018, .018); up_ = up; up = up * rng.uniform(.8, 1.25)
            f = A([s, -e, 0]); q = [r, r + f * (.016 + .006 * e) + A([sw * .3, 0, .012 + .6 * up * e]), r + f * (.012 + .004 * e) + A([sw * .8, .012, .020 + 1.0 * up * e]), on(r + A([sw * 1.3, .055, .055]), .018 + .4 * up * e), on(r + A([sw * 1.4, .105, .070]), .012)]
            lock(hr, q, wd * rng.uniform(1.2, 2.0), .0026, T["hair"], WQ, hx(), HR, n=8, out=lambda q_: A(q_) - (C0 + [0, .01, .06]), vr=(0, .80)); up = up_
    for s in (1, -1):                                                                                                                                # swept sides
        for row, (azs, zz) in enumerate((((54, 63, 74), (1.926, 1.900, 1.868)), ((70, 86, 100), (1.930, 1.915, 1.905)), ((88, 104, 118), (1.942, 1.936, 1.930)))):
            for az, z in zip(azs, zz):
                for k in range(3):
                    a0 = az + 3.4 * k + rng.uniform(-2, 2); z1 = z - .008 * k; r = on(pol(s * a0, z1), .002); q = [r, on(pol(s * (a0 + 14), z1 + .010), .012), on(pol(s * (a0 + 34), z1 - .002), .013), on(pol(s * (a0 + 54), z1 - .030), .012), on(pol(s * (a0 + 68), z1 - .062), .012)]
                    lock(hr, q, .0180 * rng.uniform(.9, 1.25), .0026, T["hair"], WQ, hx(), HR, n=7, out=outh, vr=(0, .80))
        for k in range(5): z = 1.862 - .016 * k; r = on(pol(s * (74 + 1.5 * k), z), .001); lock(hr, [r, r + A([s * .004, .004, -.012]), r + A([s * .002, .006, -.026 - .002 * k])], .0060, .0025, T["hair"], W, hx(), HR, n=4, out=outh, vr=(.55, 1))              # sideburns
    for i, q in enumerate(hr.v[nh:]):                                                                                                                # nothing above the hat's brim plane
        h = float(np.dot(A(q) - o_, n_)) + .007
        if h > 0: hr.v[nh + i] = A(q) - n_ * h
    nk0 = lambda q: B({"head": 1 - .55 * float(ss(1.68, 1.57, q[2])), "neck": .55 * float(ss(1.68, 1.57, q[2])) * .7, "chest": .55 * float(ss(1.68, 1.57, q[2])) * .3})
    def nk(q):                                                                                                                                       # the mullet swings on two bones
        k = float(ss(.02, .08, q[1])); t1, t2 = k * float(ss(1.82, 1.71, q[2])), float(ss(1.71, 1.60, q[2])); return nk0(q) * (1 - t1) + B({"mullet.1": t1 * (1 - t2), "mullet.2": t1 * t2})
    for row, (z0, nl, L, wd) in enumerate(((1.945, 16, .20, .0135), (1.905, 19, .21, .0135), (1.865, 21, .225, .0130), (1.820, 21, .215, .0125), (1.775, 18, .200, .0122), (1.735, 15, .180, .0118))):       # the mullet: pink dip-dyed tips
        span = [78, 74, 70, 64, 56, 48][row]
        for i in range(nl):
            az = 180 - span + 2 * span * (i + .5 * (row % 2)) / (nl - .5) + rng.uniform(-2, 2); r = on(pol(az, z0), .002); e = A([math.sin(math.radians(az)), -math.cos(math.radians(az)), 0]); ze = max(z0 - L * rng.uniform(.88, 1.10), 1.572 + .02 * rng.random()); q = [r]
            for t in (.3, .6): z = z0 + (ze - z0) * t; b = on(pol(az, max(z, 1.715)), .014 + .004 * (5 - row) * .6); q.append(A([b[0] * (1 - .10 * t), b[1], z]))
            q.append(A([q[-1][0] * .98, q[-1][1] + .002, z0 + (ze - z0) * .85])); q.append(q[-1] + e * (.016 + .012 * rng.random()) + A([0, .004, -.012 - .5 * (z0 - ze) * .12])); low = z0 + (ze - z0) < 1.70
            lock(hr, q, wd * rng.uniform(1.1, 1.6), .0042, T["hair"], nk, 3 if (row >= 2 and rng.random() < .85) else hx(), HR, n=8, out=lambda q_: A([q_[0], q_[1] - .0, 0]) + 1e-4, vr=(0, 1))
    # ============================================================= brows, goatee (they ride the face shapes)
    fo = lambda q: A(c["face_near"](q)[3])
    fp = lambda x, z, lift: (lambda r: A(r[0]) + A(r[1]) * lift)(FB.ray_cast((x, -.4, z), (0, 1, 0)))
    for s in (1, -1):
        for i in range(15):
            t = i / 14; x = .0185 + .056 * t; z = 1.8800 + .0130 * math.sin(min(1, t * 1.25) * 1.75) - .010 * t * t; dx, dz = (.0045 + .010 * t), (.0085 - .012 * t); a = fp(s * x, z - .0035 * (1 - .5 * t), .0004); b = fp(s * (x + dx * .6), z + dz * .4, .0026); e_ = fp(s * (x + dx * 1.3), z + dz * .75, .0012); lock(fh, [a, b, e_], .0042 * (1 - .45 * t), .0005, T["brow"], hd, 0, CARD["brow"], n=3, out=fo, ncol=1)
    for row, (z0, xs, L, y_) in enumerate(((1.6925, (-.006, 0, .006), .020, 0), (1.684, (-.015, -.009, -.003, .003, .009, .015), .024, .002), (1.675, (-.021, -.0145, -.008, -.002, .004, .010, .0165, .022), .026, .004), (1.664, (-.023, -.016, -.010, -.0035, .0035, .010, .016, .023), .028, .006), (1.654, (-.018, -.011, -.004, .004, .011, .018), .026, .006))):
        for x in xs:
            x += rng.uniform(-.001, .001); r = fp(x, z0, .0003); tip = r + A([-x * .45, -.007 - y_ * .6, -L * rng.uniform(.9, 1.1)]); lock(fh, [r, (r + tip) / 2 + A([0, -.0045, 0]), tip], .0062, .0011, T["goatee"], hd, 0, CARD["goatee"], n=4, out=lambda q_: A([q_[0] * .4, -1, -.2]), ncol=1)
    # ============================================================= butt shades (user: "Can you make his glasses pink butt cheeks?"): two round cheeks and a crack in each gold rim
    wsd = B({"shades": 1}); up = unit((0, .06, 1)); GX = {}; NB_ = 38
    for s in (1, -1):
        c0 = A([s * .0520, -.1375, 1.8340]); nr = unit((s * .16, -1, .05)); ax = unit(np.cross(up, nr)); ax = ax * np.sign(ax[0]); u2 = np.cross(nr, ax); u2 = u2 * np.sign(u2[2]); size = .094
        heart_ring(cl, c0, ax, u2, nr, size, .0034, T["gold"], wsd, RECT["gold"], n=NB_, k=5, shape=butt2)
        h = butt2(NB_) * size; R_ = size / 3.2
        def cheek(a, b_): q = max(0., 1.12 - (((abs(a) / R_) - .60) ** 2 + (b_ / R_ + .05) ** 2)) ** .5; return .0010 + .0125 * q * (1 - .80 * math.exp(-(a / (R_ * .13)) ** 2))                    # how far the glass bulges: a dome per cheek, the crack between
        V = []; ks = (.16, .36, .56, .76, .92, 1.0)
        for k in ks: V += [c0 + ax * a * k + u2 * b_ * k + nr * (cheek(a * k, b_ * k) if k < 1 else .0004) for a, b_ in h]
        uv = [(.5 + a * k / size * .96, .5 + b_ * k / size * .96) for k in ks for a, b_ in h]; F = [list(range(NB_))] + [[i * NB_ + j, (i + 1) * NB_ + j, (i + 1) * NB_ + (j + 1) % NB_, i * NB_ + (j + 1) % NB_] for i in range(len(ks) - 1) for j in range(NB_)]
        nrm_ = np.cross(A(V[F[5][1]]) - V[F[5][0]], A(V[F[5][2]]) - V[F[5][0]]); F = [F[0] if np.dot(np.cross(A(V[1]) - V[0], A(V[NB_ // 2]) - V[0]), nr) > 0 else F[0][::-1]] + ([f[::-1] for f in F[1:]] if np.dot(nrm_, nr) < 0 else F[1:])
        ln.add(V, F, [[uv[i] for i in f] for f in F], T["lens"], wsd); GX[s] = (c0, ax, u2, nr)
        e = c0 + ax * s * size * .425 + u2 * .0125; ear = A([s * .1165, .012, 1.853]); tube(cl, [e, e + A([s * .010, .010, .003]), A([s * .1180, -.060, 1.852]), ear, ear + A([s * .001, .020, -.012]), ear + A([-s * .004, .030, -.036])], lambda t: .0030 - .0008 * t, T["gold"], wsd, RECT["gold"], n=14, k=5)
    a, b = GX[1][0], GX[-1][0]; tube(cl, [b + A([.0370, -.0035, .009]), A([0, -.1455, 1.8465]), a + A([-.0370, -.0035, .009])], .0030, T["gold"], wsd, RECT["gold"], n=9, k=6)
    # ============================================================= earrings, necklace, bandana
    for s in (1, -1):
        co = A([s * .131, .012, 1.782]); r, n = hit(A([s * .3, .012, 1.790]), (-s, 0, 0)); co = r + A([s * .002, 0, -.004]) if r is not None else co; er = B({"earring." + ("L" if s > 0 else "R"): 1}); ball(cl, co, .0042, T["gold"], hd, RECT["gold"], n=8, m=5); torus(cl, co + A([s * .001, 0, -.026]), (0 + .96, .28 * s, 0), .024, .0021, T["gold"], er, RECT["gold"], n=30, k=5); heart(cl, co + A([s * .002, -.002, -.062]), (.28 * -s, 1, 0), (0, 0, 1), (s, .28, 0), .020, .004, T["gem"], er, RECT["gem"], n=16, ring=.0016)
        chain(cl, [co + A([s * .002, -.002, -.071]), co + A([s * .002, -.002, -.098])], (s, .28, 0), er, R=.0024, r=.0009); star(cl, co + A([s * .002, -.002, -.108]), (.28 * -s, 1, 0), (0, 0, 1), (s, .28, 0), .011, .003, "gold", er)
        for dy, dz in ((.016, .024), (.020, .036), (.018, .048)): r, n = hit(A([s * .3, .012 + dy, 1.790 + dz]), (-s, 0, 0)); (ball(cl, r + A([s * .0015, 0, 0]), .0030, T["gem" if dz == .036 else "gold"], hd, RECT["gold"], n=6, m=4) if r is not None else None)
    NC = A([0, .012, 1.0]); rows = []; ws = []; nb = 36                                                                                              # rolled silk bandana hides the neck seam
    for k in range(9):
        t = 2 * math.pi * k / 8; rw = []; wr = []
        for j in range(nb):
            a = 2 * math.pi * j / nb; d = A([math.sin(a), -math.cos(a), 0]); z = 1.578 - .020 * math.cos(a) ; base = inward(A([0, .012, z]), d, .0); r = np.linalg.norm((base - A([0, .012, z]))[:2]) + .006; r = min(r, .118); f = .0025 * math.sin(a * 7 + 3 * math.cos(t)) + .002 * math.sin(a * 17 + t); rw.append(A([0, .012, z]) + d * (r + (.0135 + f) * (1 + math.cos(t)) * .8 - .004) + A([0, 0, .0235 * math.sin(t)])); wr.append(skinw(base))
        rows.append(rw); ws += wr
    n0 = len(cl.v); grid(cl, rows, T["bandana"], hd, RECT["bandana"], voff=(0, .55)); cl.w[n0:] = ws
    kn = min((q for q in rows[0]), key=lambda q: q[1]); wk = skinw(kn + A([0, .02, -.03])); heart(cl, kn + A([0, -.004, -.004]), (1, 0, 0), (0, .1, 1), (0, -1, .1), .046, .012, T["gold"], wk, RECT["gold"], n=24); heart(cl, kn + A([0, -.0125, -.003]), (1, 0, 0), (0, .1, 1), (0, -1, .1), .026, .006, T["gem"], wk, RECT["gem"], n=20)
    for s in (1, -1):
        rows = []; ws = []
        for i in range(7):
            t = i / 6; z = kn[2] - .008 - .046 * t; x = s * (.010 + .046 * t); half = .008 + .016 * t; r = []
            for j in range(5): u = j / 4 - .5; xx = x + 2 * half * u; b, n = hit((xx, -.6, z - .010 * abs(u) * t), (0, 1, 0)); y = (b[1] if b is not None else -.1) - .010 - .0035 * math.cos(u * 9 + s) * (1 - .3 * t); r.append(A([xx, y, z - .022 * t * (.5 - abs(u))])); ws.append(skinw(r[-1]))
            rows.append(r)
        n0 = len(cl.v); grid(cl, rows, T["bandana"], hd, RECT["bandana"], close=False, voff=(.55, 1), flip=False); cl.w[n0:] = ws
    # nameplate on a chain
    pts = []
    for a in np.linspace(-1.25, 1.25, 27): x = .098 * math.sin(a) ; z = 1.545 - .080 * (math.cos(a) - math.cos(1.25)) / (1 - math.cos(1.25)); q, n = hit((x, -.6, z), (0, 1, 0)); pts.append(q + n * .0035)
    c["name_at"] = pts[13]; n0 = len(cl.v); chain(cl, pts, lambda q: A([q[0] * 2, -1, .3]), lambda q, t: skinw(q), R=.0040, r=.0013)
    import bpy
    cu = bpy.data.curves.new("nm", "FONT"); cu.body = "JEFF"; cu.font = bpy.data.fonts.load("/usr/share/fonts/opentype/inter/Inter-Black.otf"); cu.size = .034; cu.extrude = .0018; cu.bevel_depth = .0006; cu.bevel_resolution = 0; cu.resolution_u = 3; cu.align_x = "CENTER"; to = bpy.data.objects.new("nm", cu); bpy.context.scene.collection.objects.link(to); me = to.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    x0, x1, y0, y1 = RECT["gold"]; base = pts[13] + A([0, -.004, -.026]); V = []
    for v in me.vertices: q = v.co; x, z = q.x * 1.0, q.y; b, n = hit((x, -.6, base[2] + .012), (0, 1, 0)); V.append(A([x, b[1] - .0060 - q.z - .10 * 0, base[2] + z]))
    F = [list(p_.vertices) for p_ in me.polygons]; wn = skinw(base); cl.add(V, F, [[(x0 + (x1 - x0) * (.2 + .6 * (i % 7) / 7), y0 + (y1 - y0) * (.3 + .4 * (i % 3) / 3)) for i in f] for f in F], T["gold"], B({"pendant": 1})); bpy.data.objects.remove(to)
    for x in (-.043, .043): ball(cl, base + A([x, -.004, .012]), .0034, T["gem"], B({"pendant": 1}), RECT["gem"], n=6, m=4)
    # ============================================================= top: heart brooch + fringe; belt and buckle
    b, n = hit((0, -.6, 1.330), (0, 1, 0)); heart(cl, b + A([0, .001, 0]), (1, 0, 0), (0, 0, 1), (0, -1, .02), .088, .014, T["gold"], skinw(b), RECT["gold"], n=30); heart(cl, b + A([0, -.011, .001]), (1, 0, 0), (0, 0, 1), (0, -1, .02), .058, .010, T["gem"], skinw(b), RECT["gem"], n=26)
    def around(zf, m, lift, c_=(0, -.005)):
        r = []
        for j in range(m): a = 2 * math.pi * j / m; d = A([math.sin(a), -math.cos(a), 0]); z = zf(a) if callable(zf) else zf; r.append(inward(A([c_[0], c_[1], z]), d, lift, c["bbvh"], .32))
        return r
    x0, x1, y0, y1 = CARD["fringe"]; nr = 5
    for lay, (m, z_, lf, ln_, fl) in enumerate(((56, .010, .0035, .104, .05), (48, .012, .0075, .074, .10))):
        r0 = around(lambda a: top_b(.16 * math.sin(a), -math.cos(a)) + z_, m, lf); V_, W_ = [], []
        for i in range(nr):
            t = i / (nr - 1); k = float(ss(-.15, .75, t)) if i else 0.
            for j, q in enumerate(r0): a = 2 * math.pi * j / m; V_.append(q + A([q[0] * fl * t, (q[1] + .005) * fl * t, -ln_ * t])); W_.append(skinw(q) * (1 - k) + k * B({"fringe.F": max(0, math.cos(a)) ** 2, "fringe.B": max(0, -math.cos(a)) ** 2, "fringe.L": max(0, math.sin(a)) ** 2, "fringe.R": max(0, -math.sin(a)) ** 2}))
        F_, U_ = [], []; X = lambda u: x0 + (x1 - x0) * u; Y = lambda k: y1 - .004 - (y1 - y0 - .006) * k / (nr - 1)
        for i in range(nr - 1):
            for j in range(m): j2 = (j + 1) % m; u0, u1 = (j % 11) / 11, (j % 11 + 1) / 11; F_.append([i * m + j, (i + 1) * m + j, (i + 1) * m + j2, i * m + j2]); U_.append([(X(u0), Y(i)), (X(u0), Y(i + 1)), (X(u1), Y(i + 1)), (X(u1), Y(i))])
        hr.add(V_, F_, U_, T["fringe"], W_)
    zb = lambda a: sh_w(.18 * math.sin(a), -.11 * math.cos(a)) + .001; m = 40; rows = [around(lambda a, d=d: zb(a) + d, m, l) for d, l in ((-.014, .002), (-.013, .0085), (.013, .0085), (.014, .002))]; n0 = len(cl.v); f0 = len(cl.u); grid(cl, rows, T["band"], hd, RECT["band"], flip=False); fixband(cl, f0, m); cl.w[n0:] = [skinw(q) for r in rows for q in r]
    b, n = hit((0, -.6, zb(0)), (0, 1, 0)); wb = B({"hips": 1}); heart(cl, b + A([0, -.004, -.004]), (1, 0, 0), (0, 0, 1), (0, -1, 0), .074, .012, T["gold"], wb, RECT["gold"], n=28); heart(cl, b + A([0, -.015, -.003]), (1, 0, 0), (0, 0, 1), (0, -1, 0), .046, .007, T["gem"], wb, RECT["gem"], n=24)
    for j in range(3, m - 2, 3): q = (rows[1][j] + rows[2][j]) / 2; d = unit(A([q[0], q[1] + .005, 0])); ball(cl, q + d * .0004, .0058, T["gold"], skinw(q), RECT["gold"], n=6, m=4)
    clothes_extra(cl, c, hit, skinw, around, zb, inward)
    # ============================================================= cuffs, rings, nails
    el, wr = c["body"].J["elbow"], c["body"].J["wrist"]
    for s, sfx in ((1, "L"), (-1, "R")):
        e, w_ = el * [s, 1, 1], wr * [s, 1, 1]; d = unit(w_ - e); a, b, _ = frame(d, (0, 0, 1)); L = np.linalg.norm(w_ - e)
        def ring_at(t, lift, m=20):
            o = e + d * t; out = []
            for q in np.linspace(0, 2 * math.pi, m, endpoint=False): v = a * math.cos(q) + b * math.sin(q); h1, _n = hit(o + v * .12, -v, c["bbvh"]); h2, _n = hit(o + v * .12, -v, c["hbvh"]); r = max([np.linalg.norm(h - o) for h in (h1, h2) if h is not None] + [.030]); out.append(o + v * (min(r, .046) + lift))
            return out
        wf = lambda t: B({"forearm." + sfx: 1 - float(ss(.25, .32, t)), "hand." + sfx: float(ss(.25, .32, t))}); prof = ((.262, .002), (.262, .0065), (.268, .0085), (.296, .0085), (.302, .0065), (.302, .002)); grid(cl, [ring_at(t, l) for t, l in prof], T["gold"], A([wf(.285)] * 6), RECT["gold"], flip=s < 0)
        for k, t in enumerate((.226, .238, .250)): r1 = ring_at(t, 0); grid(cl, [[q + (d * math.sin(p_) * .0048 + unit(q - (e + d * t)) * (.0045 + math.cos(p_) * .0048)) for q in r1] for p_ in np.linspace(0, 2 * math.pi, 6)], T["bangle"], B({"forearm." + sfx: 1}), (RECT["bangle"][0], RECT["bangle"][1], RECT["bangle"][2] + .1 * (k + (3 if s < 0 else 0)) / 6, RECT["bangle"][2] + .1 * (k + 1 + (3 if s < 0 else 0)) / 6), flip=s < 0)
        o = e + d * .282; v = unit(A([s * .75, -.45, .5])); v = unit(v - d * np.dot(v, d)); h1, _n = hit(o + v * .12, -v, c["bbvh"]); q = o + v * (min(np.linalg.norm((h1 if h1 is not None else o + v * .036) - o), .046) + .008); heart(cl, q, np.cross(-d, v), -d, v, .034, .007, T["gem"], wf(.285), RECT["gem"], n=20, ring=.0022)
    HV, HF, HW, _ = c["pull"](c["SRC"]("Jeff_0_skin"), False); HN = np.zeros_like(HV)
    for f in HF: n = np.cross(HV[f[1]] - HV[f[0]], HV[f[2]] - HV[f[0]]); HN[f] += n
    HN /= np.maximum(np.linalg.norm(HN, axis=1, keepdims=True), 1e-9)
    for sfx, s in (("L", 1), ("R", -1)):
        hand = HEAD["hand." + sfx]
        for fn in ("thumb", "index", "middle", "ring", "pinky"):
            b3 = BI["%s.3.%s" % (fn, sfx)]; m = HW[:, [BI["%s.%d.%s" % (fn, k, sfx)] for k in (2, 3)]].sum(1) > .5; V = HV[m]; Nn = HN[m]
            if len(V) < 8: continue
            j1 = HEAD["%s.1.%s" % (fn, sfx)]; far = V[np.argsort(-np.linalg.norm(V - j1, axis=1))[:10]].mean(0); near = V[np.linalg.norm(V - far, axis=1) < .017]; mid = V[(np.linalg.norm(V - far, axis=1) > .016) & (np.linalg.norm(V - far, axis=1) < .028)]; cn = near.mean(0); d = unit(far - (mid.mean(0) if len(mid) else j1)); palm = unit(A([-s * .8, -.1 if fn != "thumb" else .3, -.45])); dor = -palm if fn != "thumb" else unit(A([s * .25, -.95, .15])); dor = unit(dor - d * np.dot(dor, d)); a = np.cross(d, dor)
            if (fn, sfx) in (("index", "L"), ("ring", "L"), ("middle", "R"), ("pinky", "R")):
                dr = unit(far - j1); q0 = j1 + dr * np.linalg.norm(far - j1) * .30; a_, b_, _d = frame(dr); rr = [np.linalg.norm(h_ - q0) for h_, _n in (hit(q0 + v_ * .02, -v_, c["hbvh"]) for v_ in (a_ * math.cos(t) + b_ * math.sin(t) for t in np.linspace(0, 6.28, 9)[:-1])) if h_ is not None]; R_ = float(np.median(rr)) if rr else .009; w_ = HW[np.argmin(np.linalg.norm(HV - q0, axis=1))]; torus(cl, q0, dr, min(R_, .012) + .0010, .0018, T["gold"], w_, RECT["gold"], n=14, k=5); o_ = unit(A([s * .9, -.1, .4])); o_ = unit(o_ - dr * np.dot(o_, dr)); (heart if fn != "pinky" else heart)(cl, q0 + o_ * (min(R_, .012) + .0022), np.cross(dr, o_), -dr, o_, .013, .0045, T["gem"], w_, RECT["gem"], n=12)
            c["nails"] = c.get("nails", []) + [(fn + sfx, far.round(3).tolist(), d.round(2).tolist())]
            tip = far + dor * .0015; q0 = far - d * .011; h, _n = hit(q0 + dor * .03, -dor, c["hbvh"]); q0 = (h if h is not None else q0 + dor * .005) + dor * .0006; wd = .0050 if fn != "pinky" else .0040; wd = .0062 if fn == "thumb" else wd; rows = []
            for t, w1, l in ((0, .75, 0), (.35, 1, .0008), (.65, .92, .0006), (.88, .55, -.0005), (1, .10, -.0014)): q = q0 + d * .026 * t + dor * (l - .0022 * t * t); rows.append([q + a * wd * w1 * x + dor * z for x, z in ((-1, -.0014), (-.5, .0002), (.5, .0002), (1, -.0014))] + [q + a * wd * w1 * x + dor * z for x, z in ((.5, -.0014), (-.5, -.0014))])
            grid(cl, rows, T["nail"], B({"%s.3.%s" % (fn, sfx): 1}), RECT["nail"], cap0=True, cap1=True, flip=bool(np.dot(np.cross(rows[1][1] - rows[0][1], rows[0][2] - rows[0][1]), dor) > 0) is False)
    # ============================================================= boots
    for s, sfx in ((1, "L"), (-1, "R")):
        X = s * .12; M = 26; an = np.linspace(0, 2 * math.pi, M, endpoint=False); rows = []; ws = []; J = c["body"].J
        SHAPE = c["body_full"] if "body_full" in c else None; prof = [(.545, .062, .064, -.012), (.52, .062, .066, -.013), (.47, .057, .062, -.013), (.42, .058, .064, -.006), (.37, .060, .067, .002), (.32, .057, .063, .007), (.27, .050, .055, .008), (.23, .045, .049, .007), (.195, .043, .047, .004)]
        pz = A(prof)[::-1]; zs = np.r_[.545, .530, np.linspace(.515, .195, 17)]; prof = [(z, *[float(np.interp(z, pz[:, 0], pz[:, k])) for k in (1, 2, 3)]) for z in zs]
        for z, rx, ry, cy in prof:
            r = []
            for a in an: h_, _n = c["fullb"].ray_cast((X + .16 * math.sin(a), cy - .16 * math.cos(a), z), (-math.sin(a), math.cos(a), 0))[:2]; ho = math.hypot(h_[0] - X, h_[1] - cy) if h_ is not None else 0; q_ = float(ss(.20, .34, z)); r0_ = 1 / math.hypot(math.sin(a) / rx, math.cos(a) / ry); k_ = max(1.0, (r0_ * (1 - q_) + min(ho, .095) * q_ + .002) / r0_ if ho else 1); sc = .024 * math.cos(a) ** 8 * (z > .53) + .010 * math.cos(a) ** 8 * (.51 < z < .53); wr_ = .0034 * math.sin(z * 190 + 1.6 * math.sin(a + s) + math.cos(a) * 1.5) * float(ss(.36, .22, z)) + .0016 * math.sin(z * 120 + 2 * a) * float(ss(.42, .50, z)); r.append(A([X + (r0_ * k_ + .005 + wr_) * math.sin(a), cy - (r0_ * k_ + .005 + wr_) * math.cos(a), z + sc]))
            rows.append(r); t = float(ss(.60, .44, z)); f = float(ss(.20, .10, z)); ws.append(B({"thigh." + sfx: 1 - t, "shin." + sfx: t * (1 - f), "foot." + sfx: t * f}))
        for cy, cz_, tl, hd_, hw, k in ((.004, .162, 6, .054, .044, .35), (-.006, .135, 20, .062, .045, .7), (-.026, .114, 42, .063, .044, 1), (-.060, .092, 62, .050, .044, 1), (-.098, .076, 76, .036, .047, 1), (-.134, .068, 84, .027, .046, 1), (-.166, .064, 88, .021, .037, 1), (-.192, .061, 90, .0155, .024, 1), (-.212, .0595, 90, .009, .010, 1)):
            tr = math.radians(tl); db = A([0, math.cos(tr), -math.sin(tr)]); r = [A([X, cy, cz_]) + A([1, 0, 0]) * hw * math.sin(a) * (1 - .12 * max(0, -math.cos(a))) - db * hd_ * math.cos(a) for a in an]; rows.append(r); q = float(ss(-.095, -.14, cy)); ws.append(B({"shin." + sfx: 1 - k, "foot." + sfx: k * (1 - q), "toe." + sfx: k * q}))
        n0 = len(cl.v); grid(cl, rows, T["boot"], A(ws), (RECT["boot"][0], RECT["boot"][1], RECT["boot"][2], RECT["boot"][3]), cap1=True, voff=(1, 0), flip=False)
        rim = rows[0]; tube(cl, rim + [rim[0]], .0050, T["white"], ws[0], RECT["white"], n=31, k=4, caps=False)
        inn = [[q + (A([X, prof[0][3], 0]) - q) * [.10, .10, 0] + A([0, 0, -.03 * k]) for q in rim] for k in (0, 1)]; grid(cl, inn, T["boot"], ws[0], RECT["boot"], voff=(.97, 1), flip=True)
        bot = lambda i: rows[i]                                                                                                  # sole: platform, arch, flared heel
        def outline(y): return float(np.interp(-y, [.045, .072, .10, .134, .166, .192, .214], [.036, .043, .0495, .0490, .0405, .0275, .010]))
        ys = [-.066, -.078, -.10, -.125, -.15, -.172, -.192, -.206, -.216]; tw = lambda y: B({"foot." + sfx: 1 - float(ss(-.10, -.135, y)), "toe." + sfx: float(ss(-.10, -.135, y))}); top = lambda y: float(np.interp(-y, [.06, .10, .134, .166, .192, .216], [.052, .043, .0425, .0435, .046, .0505])); rr_ = []; w2 = []
        for y in ys: h = outline(y); z1 = top(y); z0 = .0 + .010 * float(ss(-.185, -.216, y)); rr_.append([A([X + a, y, z]) for a, z in ((-h, z1), (-h - .0025, z1 - .006), (-h - .001, z0 + .004), (-h + .004, z0), (h - .004, z0), (h + .001, z0 + .004), (h + .0025, z1 - .006), (h, z1))]); w2.append(tw(y))
        grid(cl, rr_, T["sole"], A(w2), RECT["sole"], cap0=True, cap1=True, flip=False); wf_ = B({"foot." + sfx: 1}); ar = [(-.062, .0475, .040), (-.035, .062, .033), (-.005, .079, .030), (.025, .0905, .032), (.048, .0945, .030), (.060, .0950, .018)]
        grid(cl, [[A([X + a, y, z]) for a, z in ((-h, zt + .005), (-h, zt - .005), (h, zt - .005), (h, zt + .005))] for y, zt, h in ar], T["heel"], wf_, RECT["heel"], cap0=True, cap1=True, flip=False)
        he = [(.093, .040, .029, .027), (.075, .044, .023, .021), (.050, .049, .0145, .0135), (.025, .052, .0105, .0100), (.010, .053, .0115, .0110), (.000, .053, .0135, .0130)]; grid(cl, [[A([X + rx * math.sin(a), cy + ry * math.cos(a), z]) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)] for z, cy, rx, ry in he], T["heel"], wf_, RECT["heel"], cap1=True, flip=False)
        b = A([X, -.060, .100]); h0 = A([X, -.074, .420]); q, n = None, None                               # big white heart on the shin, gold toe cap ring, ankle harness, spur
        yy = -.006 - .069; heart(cl, A([X, yy + .002, .425]), (1, 0, 0), (0, .04, 1), (0, -1, .04), .062, .009, T["white"], B({"shin." + sfx: 1}), RECT["white"], n=26, ring=.0026); heart(cl, A([X, yy - .0065, .4255]), (1, 0, 0), (0, .04, 1), (0, -1, .04), .030, .005, T["gem"], B({"shin." + sfx: 1}), RECT["gem"], n=20)
        boot_extra(cl, hr, X, s, sfx, rows, B, outline, top)
        ank = [A([X + .0520 * math.sin(a), .006 - .058 * math.cos(a), .176 + .020 * math.cos(a) * -1]) for a in np.linspace(0, 2 * math.pi, 25)]; tube(cl, ank, .0052, T["enamel"], B({"shin." + sfx: .5, "foot." + sfx: .5}), RECT["enamel"], n=33, k=5, caps=False)
        for sd in (1, -1): heart(cl, A([X + sd * .0560, -.002, .176]), (0, -sd, 0), (0, 0, 1), (sd, 0, 0), .026, .005, T["gold"], B({"shin." + sfx: .5, "foot." + sfx: .5}), RECT["gold"], n=16)
        sp = A([X, .066, .135]); tube(cl, [sp + A([0, -.006, 0]), sp + A([0, .018, -.004]), sp + A([0, .030, -.010])], .0040, T["gold"], wf_, RECT["gold"], n=5, k=6); st = []; cs = sp + A([0, .040, -.013])                    # star rowel
        for i in range(10): r_ = .017 if i % 2 == 0 else .007; a = 2 * math.pi * i / 10; st.append((r_ * math.cos(a), r_ * math.sin(a)))
        V = [cs + A([.003, 0, 0]), cs - A([.003, 0, 0])] + [cs + A([0, y, z]) for y, z in st]; F = [[0, 2 + i, 2 + (i + 1) % 10] for i in range(10)] + [[1, 2 + (i + 1) % 10, 2 + i] for i in range(10)]; x0, x1, y0, y1 = RECT["gold"]; cl.add(V, F, [[((x0 + x1) / 2, (y0 + y1) / 2)] * 3] * 20, T["gold"], wf_)
        for i in range(4):                                                                                                       # gold wing-tip stitching ridge over the toe
            pass
    # ============================================================= pride cape
    nu, nv = 57, 25; rows = []; ws = []
    for i in range(nv):
        t = i / (nv - 1); r = []
        for j in range(nu):
            u = 2 * j / (nu - 1) - 1; au = abs(u); hw = .215 + .185 * t ** .8; amp = (.004 + .019 * t) * (1 - .3 * au); x = hw * u; z = 1.478 + .020 * (1 - u * u) - (1.03 + .012 * math.cos(u * 12)) * t; y = float(np.interp(t, [0, .06, .18, .5, 1], [.080, .118, .150, .200, .240])) - .075 * au ** 3 * (1 - t) ** 3 + amp * math.sin(u * math.pi * 6.5 + .4) + .32 * amp * math.sin(u * math.pi * 13 + 2 * t) + .16 * amp * math.sin(u * math.pi * 24 + 5 * t); q = A([x, y, z])
            if t < .16: b, n = hit((x, .6, z), (0, -1, 0)); y = max(y, (b[1] if b is not None else -1) + .007); q[1] = y
            r.append(q); zz = z; k0 = float(ss(1.50, 1.36, zz)); a = np.interp(zz, [.47, .82, 1.17, 1.40], [2, 1.35, .35, 0]); w = np.zeros(NB); w[BI["chest"]] += 1 - k0
            i0 = min(int(a), 1); fr = a - i0; w[BI["cape.%d" % i0]] += k0 * (1 - fr); w[BI["cape.%d" % (i0 + 1)]] += k0 * fr; kw = .60 * float(ss(.30, .95, au) * ss(1.26, .95, zz)); w = w * (1 - kw); w[BI["wing." + ("L" if u > 0 else "R")]] += kw; ws.append(w)
        rows.append(r)
    n0 = len(cl.v); grid(cl, rows, T["cape"], hd, RECT["cape"], close=False, voff=(1, 0), uoff=(0, 1)); cl.w[n0:] = ws
    for rs in ([r[0] for r in rows], [r[-1] for r in rows], rows[0]):
        n0 = len(cl.v); id0 = {id(q): k for k, q in enumerate([q for r in rows for q in r])}; near = lambda q, t: ws[int(np.argmin(np.linalg.norm(A([p_ for r in rows for p_ in r]) - q, axis=1)))]; tube(cl, rs, .0045, T["gold"], near, RECT["gold"], n=30, k=4)
    cape_extra(cl, rows, ws)
    for s in (1, -1):
        q = rows[0][-3 if s > 0 else 2]; b, n = hit(q + A([0, -.3, .10]), q + A([0, .0, -.02]) - (q + A([0, -.3, .10]))); b = b if b is not None else q; n = n if n is not None else A([0, -1, 0]); heart(cl, b + n * .002, np.cross((0, 0, 1), n) * -1, np.cross(n, np.cross((0, 0, 1), n)), n, .052, .010, T["gold"], skinw(b), RECT["gold"], n=22)
    # ============================================================= stain: seat patch and drips, hidden inside him at rest
    v, f, w, k = c["pull"](c["SRC"]("Jeff_stain_1")); tgt = v + k["stain"]; bv = c["bbvh"]; V, F = [], []
    for q in tgt:
        co, n, i, d = bv.find_nearest(tuple(map(float, q))); co, n = A(co), A(n); s_ = (q - co) @ n; V.append(q if s_ > .004 and d < .03 else co + n * .0045)
    V = A(V); rest = np.stack([np.where(V[:, 2] > .84, 0, np.sign(V[:, 0]) * .11), np.zeros(len(V)), np.where(V[:, 2] > .84, .93, .80)], 1)
    c["stainN"] = len(V); print("NAILS", c.get("nails", [])[:5])
    return dict(cloth=cl, hair=hr, facehair=fh, lens=ln, stain=(rest, f, [T["poo"]] * len(f), [[(.5, .5)] * len(a) for a in f], w, V - rest))


def hat_extra(cl, H, crown, brim, x_, f_, n_, wh):
    x0, x1, y0, y1 = RECT["white"]
    for ring, up in ((.90, 1), (.55, 1)):                                                                          # saddle stitching: raised dashes on the brim
        m = 58 if ring > .7 else 40
        for i in range(m):
            t0, t1 = 2 * math.pi * i / m, 2 * math.pi * (i + .58) / m; a, b = [H(*brim(t, ring)) + n_ * .0032 for t in (t0, t1)]; d = unit(b - a); o = np.cross(d, n_) * .0013; V = [a - o, a + o, b + o, b - o]; V += [(a + b) / 2 + n_ * .0014]; F = [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]]
            if np.dot(np.cross(V[1] - V[0], V[4] - V[0]), n_) < 0: F = [f[::-1] for f in F]
            cl.add(V, F, [[((x0 + x1) / 2, (y0 + y1) / 2)] * 3] * 4, T["white"], wh)
    for t, h, R in ((-.62, .080, .021), (.62, .080, .021), (-1.15, .098, .013), (1.15, .098, .013)):                 # tin stars pinned to the crown
        k = (h - .010) / .150; q = A(H(*crown(t, k))); e = unit(H(*crown(t + .05, k)) - H(*crown(t - .05, k))); v = unit(H(*crown(t, k + .1)) - H(*crown(t, k - .1))); nn = np.cross(e, v); nn = nn * np.sign(np.dot(nn, x_ * math.sin(t) + f_ * math.cos(t))); star(cl, q + nn * .0015, e, v, nn, R, .0055, "gold", wh); ball(cl, q + nn * .0065, R * .2, T["gem"], wh, RECT["gem"], n=6, m=4)


def clothes_extra(cl, c, hit, skinw, around, zb, inward):
    """corset boning, cups, ruffle, back lacing; side-laced shorts with chains; garter"""
    from atlas import top_t
    B, bb, ss = c["B"], c["bbvh"], c["body"].ss; surf = lambda a, z, l: inward(A([0, -.005, z]), A([math.sin(a), -math.cos(a), 0]), l, bb if z < 1.1 else c["topbvh"], .32)
    for a0 in (.20, .62, 1.05, 1.6, 2.15):                                                                          # boning channels with gem ends
        for s in (1, -1):
            pts = []
            for t in np.linspace(0, 1, 10):
                a = s * (a0 + .10 * (t - .4) * (a0 < 1.4)); d = surf(a, 1.30, 0); lo, hi = top_b(d[0], d[1]) + .012, top_t(d[0], d[1]) - .010; hi = min(hi, 1.352) if a0 == .20 else hi; pts.append(surf(a, lo + (hi - lo) * t, .0018))
            tube(cl, pts, .0029, T["gold"], lambda q, t: skinw(q), RECT["gold"], n=11, k=4); studs(cl, [pts[0], pts[-1]], .0048, ["gem"], skinw)
    m = 132; rows = []; ws = []                                                                                    # satin ruffle along the neckline
    base = []
    for j in range(m): a = 2 * math.pi * j / m; q = surf(a, 1.375, 0); zt = top_t(q[0], q[1]) - .008; q = next((h for h in (surf(a, zt - k * .004, .003) for k in range(9)) if np.hypot(h[0], h[1] + .005) > .1001), q) * [1, 1, 0] + [0, 0, zt]; base.append(A(q))
    for t, up, o_ in ((0, -.004, .000), (.35, .005, .0045), (.7, .012, .009), (1, .016, .0135)):
        r = []
        for j, q in enumerate(base): a = 2 * math.pi * j / m; d = A([math.sin(a), -math.cos(a), 0]); wv = math.sin(a * 33) * t; r.append(q + d * (o_ + .0045 * wv) + A([0, 0, up + .0035 * math.cos(a * 33) * t]))
        rows.append(r)
    n0 = len(cl.v); w_ = [skinw(q) for q in base]; grid(cl, rows, T["white"], w_[0], RECT["white"]); cl.w[n0:] = w_ * 4
    grid(cl, [[q - (q - base[j]) * .06 for j, q in enumerate(r)] for r in rows], T["white"], w_[0], RECT["white"], flip=True); cl.w[-m * 4:] = w_ * 4
    studs(cl, [base[j] + unit(A([base[j][0], base[j][1] + .005, 0])) * .003 for j in range(0, m, 6)], .0030, ["gold", "gem"], skinw, n=5, m=3)
    zz = np.linspace(1.225, 1.375, 8); E = {s: [surf(math.pi - s * .17, z, .0015) for z in zz] for s in (1, -1)}                      # laced up the back
    for s in (1, -1):
        for q in E[s]: torus(cl, q, unit(A([q[0], q[1], 0])), .0050, .0014, T["gold"], skinw(q), RECT["gold"], n=7, k=3)
        for i in range(7): a, b = E[s][i], E[-s][i + 1]; tube(cl, [a, (a + b) / 2 + A([0, .006 + .002 * s, 0]), b], .0017, T["white"], lambda q, t: skinw(q), RECT["white"], n=5, k=4)
    k0 = (E[1][0] + E[-1][0]) / 2 + A([0, .008, -.004]); wk = skinw(k0); ball(cl, k0, .0055, T["white"], wk, RECT["white"], n=8, m=5)
    for s in (1, -1):
        tube(cl, [k0, k0 + A([s * .026, .008, .014]), k0 + A([s * .040, .006, -.002]), k0 + A([s * .020, .006, -.008]), k0], .0024, T["white"], wk, RECT["white"], n=14, k=5); tube(cl, [k0, k0 + A([s * .010, .010, -.030]), k0 + A([s * .018, .012, -.066])], .0020, T["white"], wk, RECT["white"], n=7, k=5); ball(cl, k0 + A([s * .018, .012, -.070]), .0042, T["gold"], wk, RECT["gold"], n=6, m=4)
    # shorts: side lacing over a skin gap look, belt loops, swags of chain, rhinestones round the buckle
    for s in (1, -1):
        for i, z in enumerate(np.linspace(.884, .958, 5)):
            q = [surf(s * (math.pi / 2 + k * .17), z + k * .0075, .0020) for k in (-1, 1)]; p_ = [surf(s * (math.pi / 2 + k * .17), z - k * .0075, .0020) for k in (-1, 1)]; md = surf(s * math.pi / 2, z, .0035)
            tube(cl, [q[0], md, q[1]], .0017, T["enamel"], lambda q, t: skinw(q), RECT["enamel"], n=3, k=3); tube(cl, [p_[0], md + A([s * .0022, 0, 0]), p_[1]], .0017, T["enamel"], lambda q, t: skinw(q), RECT["enamel"], n=3, k=3); studs(cl, [q[0], q[1]], .0034, ["gold"], skinw, n=6, m=3)
        for ang in (.62, 1.18, 1.95, 2.60):
            pts = [surf(s * ang, zb(s * ang) + d, l) for d, l in ((-.020, .002), (-.017, .0115), (0, .0125), (.017, .0115), (.020, .002))]; tg = A([math.cos(s * ang), math.sin(s * ang), 0]) * .0055; grid(cl, [[q - tg for q in pts], [q + tg for q in pts]], T["gold"], B({"hips": 1}), RECT["gold"], close=False, flip=True); cl.w[-10:] = [skinw(q) for _ in (0, 1) for q in pts]
        sf = "L" if s > 0 else "R"
        for sag, a1, k in ((.060, 1.75, 0), (.095, 2.15, 1)):
            pts = []
            for t in np.linspace(0, 1, 9): ang = s * (.42 + (a1 - .42) * t); z = .966 - sag * math.sin(math.pi * t) ** .85 * 1.0; q = surf(ang, max(z, .87), .0085 + .004 * k + .010 * math.sin(math.pi * t)); pts.append(A([q[0], q[1], z]))
            chain(cl, pts, lambda q: A([q[0], q[1], .1]), lambda q, t: (lambda u: B({"hips": 1 - u, "chain." + sf: u}))(.9 * math.sin(math.pi * t) ** .7), R=.0064 - .0007 * k, r=.0016)
            m_ = pts[4]; (star(cl, m_ + A([0, 0, -.015]) + unit(A([m_[0], m_[1], 0])) * .002, (-m_[1], m_[0], 0), (0, 0, 1), (m_[0], m_[1], 0), .012, .004, "gold", B({"chain." + sf: 1})) if k else heart(cl, m_ + A([0, 0, -.013]) + unit(A([m_[0], m_[1], 0])) * .001, (-m_[1], m_[0], 0), (0, 0, 1), (m_[0], m_[1], 0), .018, .004, T["gem"], B({"chain." + sf: 1}), RECT["gem"], n=14))
    b, n = hit((0, -.6, zb(0)), (0, 1, 0)); studs(cl, [b + A([x * .080, -.012, -.004 + y * .080]) for x, y in heart2(26)], .0030, ["gem", "white"], B({"hips": 1}), n=5, m=3)
    b, n = hit((0, -.6, 1.330), (0, 1, 0)); studs(cl, [b + A([x * .078, -.0125, y * .078]) for x, y in heart2(24)], .0027, ["white", "gem"], skinw(b), n=5, m=3)
    # lace garter on the left thigh
    o = A([.12, 0, .690]); m = 66; rows = []; bs = [inward(A([.118, 0, .690 + .008 * math.cos(2 * math.pi * j / m)]), A([math.sin(2 * math.pi * j / m), -math.cos(2 * math.pi * j / m), 0]), .0015, bb, .11) for j in range(m)]; w_ = [skinw(q) for q in bs]
    for dz, l, wv in ((.018, .0085, 1), (.010, .0040, .4), (.005, .0035, 0), (-.005, .0035, 0), (-.010, .0040, .4), (-.020, .0095, 1)): rows.append([q + unit(q - A([.118, 0, q[2]])) * (l + .0035 * wv * math.sin(2 * math.pi * j / m * 22)) + A([0, 0, dz + .002 * wv * math.cos(2 * math.pi * j / m * 22)]) for j, q in enumerate(bs)])
    n0 = len(cl.v); grid(cl, rows, T["white"], w_[0], RECT["white"], flip=True); cl.w[n0:] = w_ * 6; n0 = len(cl.v); grid(cl, [[q + unit(q - A([.118, 0, q[2]])) * l + A([0, 0, dz]) for q in bs[::3]] for dz, l in ((.0055, .003), (.004, .0062), (-.004, .0062), (-.0055, .003))], T["enamel"], w_[0], RECT["enamel"], flip=True); cl.w[n0:] = w_[::3] * 4
    q = min(bs, key=lambda q: q[1] - .4 * q[0]); d = unit(q - A([.118, 0, q[2]])); e = np.cross((0, 0, 1), d); wk = skinw(q); heart(cl, q + d * .0065, e, (0, 0, 1), d, .022, .005, T["gem"], wk, RECT["gem"], n=16, ring=.0018)
    for s in (1, -1): tube(cl, [q + d * .007, q + d * .012 + e * s * .022 + A([0, 0, .012]), q + d * .010 + e * s * .032, q + d * .010 + e * s * .018 + A([0, 0, -.008]), q + d * .007], .0032, T["enamel"], wk, RECT["enamel"], n=13, k=5)


def boot_extra(cl, hr, X, s, sfx, rows, B, outline, top):
    ws = B({"shin." + sfx: 1}); ft = B({"foot." + sfx: 1}); tb = B({"tassel." + sfx: 1}); r0 = A([X, -.0835, .512])
    ball(cl, r0 + A([0, -.004, .004]), .0085, T["gold"], ws, RECT["gold"], n=8, m=5); torus(cl, r0 + A([0, -.005, -.008]), (0, 0, 1), .0062, .0024, T["gold"], tb, RECT["gold"], n=10, k=5)                     # majorette tassel
    for i in range(16): a = 2 * math.pi * i / 16; q = .0062 if i % 2 else .0030; d = A([math.sin(a), -math.cos(a) * .8, 0]); tube(cl, [r0 + d * q + A([0, -.006, -.008]), r0 + d * (q + .0045) + A([0, -.008, -.030]), r0 + d * (q + .0030) + A([0, -.009, -.060 - .004 * (i % 3)])], lambda t: .0017 * (1 - .45 * t), T["white" if i % 3 else "gold"], tb, RECT["white" if i % 3 else "gold"], n=4, k=3)
    for z, tw in ((.250, 0), (.222, 1)):                                                                             # ankle straps with square buckles
        i = int(np.argmin([abs(r[len(r) // 4][2] - z) for r in rows[:19]])); q = rows[i]; c_ = A([X, sum(p[1] for p in q) / len(q), q[0][2]]); f = float(np.clip((.24 - z) / .04, 0, 1)); w = B({"shin." + sfx: 1 - .3 * f, "foot." + sfx: .3 * f})
        grid(cl, [[p + unit(p - c_) * l + A([0, 0, dz]) for p in q] for dz, l in ((-.0085, .0005), (-.0075, .0050), (.0075, .0050), (.0085, .0005))], T["white"], w, RECT["white"], flip=False)
        a = s * 1.15; p = c_ + A([math.sin(a) * .058, -math.cos(a) * .058, 0]); d = A([math.sin(a), -math.cos(a), 0]); e = A([math.cos(a), math.sin(a), 0]); p = min(q, key=lambda v: np.linalg.norm(v - p)) + d * .0065; cn = [p + e * .0125 * u + A([0, 0, .0115 * v]) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
        for k in range(4): tube(cl, [cn[k], cn[k + 1]], .0020, T["gold"], w, RECT["gold"], n=2, k=4)
        tube(cl, [p - e * .0125, p + e * .010 + d * .002], .0014, T["gold"], w, RECT["gold"], n=2, k=4)
    sd = lambda i, a: rows[i][int(round(a / (2 * math.pi) * len(rows[i]))) % len(rows[i])]
    for k, i in enumerate(range(3, 14, 2)):                                                                          # stars and stones climbing the outside of the shaft
        q = sd(i, s * 1.57); d = A([s, 0, 0]); (star(cl, q + d * .001, (0, -s, 0), (0, 0, 1), d, .0115 if k % 4 == 0 else .009, .0035, "gold", ws) if k % 2 == 0 else ball(cl, q, .0042, T["gem"], ws, RECT["gem"], n=6, m=4))
        for a in (s * .95, s * 2.2): p = sd(i + 1, a); ball(cl, p, .0030, T["gem" if k % 2 else "white"], ws, RECT["gem"], n=5, m=3)
    for s2 in (1, -1):                                                                                                # pull loops
        q = A([X + s2 * .064, -.012, .545]); tube(cl, [q + A([0, -.012, -.030]), q + A([s2 * .004, -.011, .016]), q + A([s2 * .005, 0, .024]), q + A([s2 * .004, .011, .016]), q + A([0, .012, -.030])], .0034, T["white"], B({"thigh." + sfx: .8, "shin." + sfx: .2}), RECT["white"], n=12, k=5)
    ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (x - a) / (b - a))))
    for i in range(11):                                                                                               # lug sole
        y = -.076 - .012 * i; h = outline(y) + .0028; w = B({"foot." + sfx: 1 - ss(-.10, -.135, y), "toe." + sfx: ss(-.10, -.135, y)}); z0 = .010 * ss(-.185, -.216, y)
        for q in (1, -1): V = [A([X + q * (h - .010 * (1 - u)), y + .0036 * v, z0 + z]) for z in (.0005, .013) for u, v in ((0, -1), (1, -1), (1, 1), (0, 1))]; x0, x1, y0, y1 = RECT["enamel"]; F = [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [4, 5, 6, 7]]; F = F if q > 0 else [f[::-1] for f in F]; cl.add(V, F, [[(x0 + .01, y0 + .01), (x1 - .01, y0 + .01), (x1 - .01, y1 - .01), (x0 + .01, y1 - .01)]] * 4, T["enamel"], w)


def cape_extra(cl, rows, ws):
    nv, nu = len(rows), len(rows[0]); G = A(rows); W = A(ws).reshape(nv, nu, -1)
    def at(uu, vv):
        a, b = np.clip(uu, 0, 1) * (nu - 1), np.clip(1 - vv, 0, 1) * (nv - 1); i, j = min(int(b), nv - 2), min(int(a), nu - 2); fa, fb = a - j, b - i; L = lambda M: (M[i, j] * (1 - fa) + M[i, j + 1] * fa) * (1 - fb) + (M[i + 1, j] * (1 - fa) + M[i + 1, j + 1] * fa) * fb; n = np.cross(G[i, j + 1] - G[i, j], G[i + 1, j] - G[i, j]); n = unit(n); return L(G), L(W), n * np.sign(n[1] + 1e-9)
    for size, r, tag in ((1.06, .0060, "gold"), (.80, .0036, "enamel")):                                               # raised heart on the back (same place as the painted one)
        pts, wh = [], []
        for x, y in heart2(38): p, w, n = at(.5 + x * .31 * size / .78, .60 + (y * .31 * size) / 1.02 ); pts.append(p + n * r * .6); wh.append(w)
        rr = []
        for i in range(39): q, a, b = pts[i % 38], pts[(i - 1) % 38], pts[(i + 1) % 38]; d = unit(b - a); o = np.cross(d, (0, 1, 0)); rr.append([q + (o * math.cos(t) + A([0, 1., 0]) * math.sin(t)) * r for t in np.linspace(0, 2 * math.pi, 5, endpoint=False)])
        grid(cl, rr, T[tag], A(wh + wh[:1]), RECT[tag], flip=True)
    for i in range(36):                                                                                                # pom-pom hem
        p, w, n = at((i + .5) / 36, 0.0); ball(cl, p + A([0, 0, -.010]), .0068, T["gold" if i % 2 else "enamel"], w, RECT["gold" if i % 2 else "enamel"], n=5, m=3)

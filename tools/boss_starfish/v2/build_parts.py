"""Mohawk, piercings, collar, cuffs, belt, chain, studs, spikes, boots, tape. Everything rests on the body by raycast."""
import math
import numpy as np
from parts import P, grid, torus, ball, curve, frame
from atlas_p import T, RECT, CARD
A = np.array; arm_bumps = []
def unit(v): v = np.asarray(v, float); return v / max(np.linalg.norm(v), 1e-9)
def cone(p, c, d, r, h, tag, w, n=6, base=.25):
    a, b, d = frame(d); c = np.asarray(c); rg = lambda k, z: [c + (a * math.cos(q) + b * math.sin(q)) * r * k + d * z for q in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    grid(p, [rg(1.15, -h * .1), rg(1, h * base * .5), rg(.12, h)], T[tag], w, RECT[tag], cap1=True)
def stud(p, c, d, r, w, tag="metal"): cone(p, c, d, r, r * 1.0, tag, w, 4, .1)
def tube(p, pts, r, tag, w, n=12, k=6):
    C = curve(pts, n); rows = []
    for i, c in enumerate(C): a, b, _ = frame(C[min(i + 1, n - 1)] - C[max(i - 1, 0)]); rows.append([c + (a * math.cos(q) + b * math.sin(q)) * r for q in np.linspace(0, 2 * math.pi, k, endpoint=False)])
    grid(p, rows, T[tag], A([w(c) for c in C]) if callable(w) else w, RECT[tag], cap0=True, cap1=True)
def square(p, c, ax, R, r, tag, w, rect, k=5):
    """square buckle: a 4-sided torus turned 45 degrees"""
    n0 = len(p.v); torus(p, c, ax, R, r, tag, w, rect, n=4, k=k); d = unit(ax); c = np.asarray(c)
    for i in range(n0, len(p.v)): q = np.asarray(p.v[i]) - c; s = math.sqrt(.5); p.v[i] = c + q * s + np.cross(d, q) * s + d * (d @ q) * (1 - s)
def star(p, c, ax, up, nr, R, depth, tag, w):
    o = [(math.sin(k * math.pi / 5) * (R if k % 2 == 0 else R * .48), math.cos(k * math.pi / 5) * (R if k % 2 == 0 else R * .48)) for k in range(10)]; c = np.asarray(c); f = lambda s, z: [c + ax * a * s + up * b * s + nr * z for a, b in o]; grid(p, [f(1, 0), f(1, depth * .5), f(.72, depth)], T[tag], w, RECT[tag], cap1=True, flip=True)


def build(c):
    B, BI, HEAD, NB, hit, skinw, HB, bb, J, rng, EYE, TIPS, CX = [c[k] for k in ("B", "BI", "HEAD", "NB", "hit", "skinw", "HB", "bb", "J", "rng", "EYE", "TIPS", "CX")]; vest, floppy = c["vest"], c["floppy"]
    cl, hr = P(NB), P(NB); hd = B({"head": 1})
    def ring(z, m, lift, tree=None, cy=0.0, far=.34, tilt=0.0):
        r = []
        for j in range(m): a = 2 * math.pi * j / m; d = A([math.sin(a), -math.cos(a), 0]); o = A([0, cy, z + tilt * math.cos(a)]); h, n = hit(o + d * far, -d, tree); r.append((h if h is not None else o + d * .1) + d * lift)
        return r
    def band(z, w2, m, th, tag, tree=None, cy=0., W=None, tilt=0., far=.34):
        rows = [ring(z + e, m, l, tree, cy, far, tilt) for e, l in ((-w2, -.002), (-w2 * .85, th), (w2 * .85, th), (w2, -.002))]; n0 = len(cl.v); grid(cl, rows, T[tag], hd, RECT[tag]); cl.w[n0:] = [skinw(q) if W is None else W for r in rows for q in r]; return [(a + b) / 2 for a, b in zip(rows[1], rows[2])]
    # ============================================================= mohawk: three spikes a station, over the top of the star and down the back
    x0, x1, y0, y1 = CARD["hair"]; cw = (x1 - x0) / 4; O = A([.003, .015, 1.56]); st = []
    for a in np.linspace(-70, 84, 21):
        d = A([0, math.sin(math.radians(a)), math.cos(math.radians(a))]); h = HB.ray_cast(tuple(map(float, O + d * .5)), tuple(map(float, -d)))
        if h[0] is not None: st.append((A(h[0]), d, a))
    for i, (r, d, a) in enumerate(st):
        L = (.115 - .038 * abs(a - 2) / 75)
        for j in (-1.5, -.75, 0, .75, 1.5) if i % 2 else (-1.1, -.35, .35, 1.1):
            root = r + A([j * .014, 0, 0]); h = HB.find_nearest(tuple(map(float, root))); root = A(h[0]) - d * .006; dd = unit(d + A([j * .27 + rng.uniform(-.09, .09), rng.uniform(-.09, .09), rng.uniform(-.05, .10)])); l = L * rng.uniform(.82, 1.12) * (1.05 - .16 * abs(j)); wd = .0145 * rng.uniform(.9, 1.15); s = int(rng.integers(4)); n = 7; rows, ws = [], []; sx = A([1., 0, 0]); sy = unit(np.cross(dd, sx)); ph = rng.uniform(0, 1)
            for k in range(n):
                t = k / (n - 1); c0 = root + dd * l * t + A([j * .006, .010, 0]) * t * t; q_ = (1 - t ** 1.5) * .96 + .04; rows.append([c0 + (sx * math.cos(q + ph) + sy * math.sin(q + ph)) * wd * q_ for q in np.linspace(0, 2 * math.pi, 5, endpoint=False)]); m = min(1, t * 1.3); ws.append(B({"head": 1 - m, "mohawk_1": m * (1 - .4 * t), "mohawk_2": m * .3 * t, "mohawk_3": m * .1 * t}))
            grid(hr, rows, T["hair"], A(ws), (x0 + cw * s, x0 + cw * (s + 1), y0, y1), cap1=True)
    # ============================================================= plaster on the cheek
    def patch(cx, cz, ang, hw, hh, tag):
        ca, sa = math.cos(ang), math.sin(ang); g = []
        for v in (-1, 0, 1): g.append([]); [g[-1].append((cx + ca * u * hw - sa * v * hh, cz + sa * u * hw + ca * v * hh)) for u in (-1, -.5, 0, .5, 1)]
        V, W = [], []
        for r in g:
            for x, z in r: h = HB.ray_cast((x, -.6, z), (0, 1, 0)); V.append(A([x, h[0][1] - .0022, z]))
        X0, X1, Y0, Y1 = RECT[tag]; F = [[i * 5 + j, i * 5 + j + 1, i * 5 + j + 6, i * 5 + j + 5] for i in range(2) for j in range(4)]; uv = [(X0 + (X1 - X0) * (.02 + .24 * j), Y0 + (Y1 - Y0) * (.02 + .48 * i)) for i in range(3) for j in range(5)]; cl.add(V, F, [[uv[i] for i in f] for f in F], T[tag], hd)
    patch(-.108, 1.462, 1.05, .026, .0095, "plaster"); patch(-.108, 1.462, -.55, .026, .0095, "plaster")
    # ============================================================= piercings
    def fp(x, z):
        h = HB.ray_cast((x, -.6, z), (0, 1, 0)); h = h if h[0] is not None else HB.find_nearest((x, -.05, z)); return A(h[0]), A(h[1])
    for x, z in ((-.074, 1.588), (-.055, 1.597), (.095, 1.598)):
        for e in (-.007, .007): r, n = fp(x + e * .5, z + e); ball(cl, r + n * .002, .0052, T["metal"], hd, RECT["metal"], n=8, m=5)
    jw = B({"jaw": 1}); torus(cl, (-.0065, -.1115, 1.4035), (1, 0, .1), .0095, .0017, T["metal"], jw, RECT["metal"], n=14, k=5); r, n = fp(.030, 1.376); ball(cl, r + n * .001, .0052, T["metal"], jw, RECT["metal"], n=8, m=5)
    for s, t in ((1, TIPS[1]), (-1, TIPS[2])):                                                         # rings through the side arms, a chain on his left
        for k in range(2 if s > 0 else 3):
            d = unit(t - CX); p0 = t - d * (.030 + .021 * k); lo = None
            h = HB.ray_cast((float(p0[0]), .02, 1.30), (0, 0, 1)); lo = h[0][2] if h[0] is not None else p0[1] - .03; torus(cl, (p0[0], .02, lo - .004), (1, 0, .3 * s), .0140, .0023, T["metal"], floppy(A([[p0[0], .02, p0[1]]]), hd[None])[0], RECT["metal"], n=16, k=5)
    # ============================================================= collar
    W = B({"neck": 1}); rows = []
    ctr = A([0, .010, 1.262])
    for e, r in ((-.017, .058), (-.015, .0655), (.015, .0655), (.017, .058)): rows.append([ctr + A([math.sin(a) * r, -math.cos(a) * r, e]) for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)])
    grid(cl, rows, T["leather"], W, RECT["leather"])
    for k in range(1, 14): a = 2 * math.pi * k / 14; d = A([math.sin(a), -math.cos(a), 0]); cone(cl, ctr + d * .064, d, .0068, .022, "metal", W)
    torus(cl, ctr + A([0, -.073, -.014]), (0, 1, .15), .016, .0028, T["metal"], W, RECT["metal"], n=18, k=6)
    # padlock on the ring
    for q in (0,): star(cl, ctr + A([0, -.076, -.046]), A([1., 0, 0]), A([0, 0, 1.]), A([0, -1., 0]), .019, .008, "gem", B({"pendant": 1})); torus(cl, ctr + A([0, -.075, -.030]), (1, 0, 0), .006, .0016, T["metal"], B({"pendant": 1}), RECT["metal"], n=10, k=4)
    # ============================================================= belt, buckle, wallet chain
    m = 44; mid = band(.868, .0175, m, .0060, "leather", bb)
    for j in range(m):
        q = mid[j]; d = unit([q[0], q[1], 0]); w = skinw(q)
        if j in (0, 1, m - 1): continue
        if j % 2 == 0: cone(cl, q + d * .0002, d, .0085, .0095, "metal", w, 4, .1)
    f0 = mid[0]; wb = skinw(f0); star(cl, f0 + A([0, -.002, 0]), A([1., 0, 0]), A([0, 0, 1.]), A([0, -1., 0]), .038, .010, "metal", wb); star(cl, f0 + A([0, -.011, 0]), A([1., 0, 0]), A([0, 0, 1.]), A([0, -1., 0]), .021, .005, "gem", wb)
    pts = curve([ring(.850, 40, .016, bb)[37], ring(.77, 40, .020, bb)[34], ring(.725, 40, .024, bb)[31], ring(.745, 40, .022, bb)[27], ring(.835, 40, .016, bb)[24]], 25)
    for i in range(24): c0 = (pts[i] + pts[i + 1]) / 2; d = unit(pts[i + 1] - pts[i]); s_ = unit(np.cross(d, unit([c0[0], c0[1], 0]))); u_ = float(np.clip((.860 - c0[2]) / .10, 0, .9)); torus(cl, c0, s_ if i % 2 else unit([c0[0], c0[1], 0]), .0092, .0022, T["metal"], skinw(c0) * (1 - u_) + B({"brace.R": u_}), RECT["metal"], n=8, k=4)
    # ============================================================= vest studs and shoulder spikes
    for s in (1, -1):
        for z in np.linspace(.985, 1.135, 7):
            x = s * (.070 + .035 * float(np.clip((z - 1.04) / .14, 0, 1)) + .010); h, n = hit((x, -.6, z), (0, 1, 0))
            if h is not None: stud(cl, h, n, .0070, skinw(h))
        for k, (x, y) in enumerate(((.125, .0), (.155, .012), (.185, .0), (.135, .045), (.165, .055), (.140, -.045), (.170, -.040))):
            h, n = hit((s * x, y, 1.6), (0, 0, -1))
            if h is not None: cone(cl, h, unit(n + A([s * .25, 0, .3])), .0088, .034 if k < 3 else .024, "metal", skinw(h), 6)
    # ============================================================= wrists: spiked leather on the left, pink rubber + rainbow on the right
    ax = unit(J["wrist"] - J["elbow"])
    for s, sf in ((1, "L"), (-1, "R")):
        m_ = A([s, 1, 1.]); a_ = ax * m_; a, b, _ = frame(a_); w = B({"forearm." + sf: 1}); w2 = B({"forearm." + sf: .6, "hand." + sf: .4})
        def cuff(t, hw, th, tag, w, n=20):
            rows = []
            for e, l in ((-hw, -.003), (-hw * .8, th), (hw * .8, th), (hw, -.003)):
                c0 = (J["elbow"] + (J["wrist"] - J["elbow"]) * t) * m_ + a_ * e; rw = []
                for q in np.linspace(0, 2 * math.pi, n, endpoint=False): d = a * math.cos(q) + b * math.sin(q); h, _n = hit(c0 + d * .11, -d, bb); rw.append((h if h is not None and np.linalg.norm(h - c0) < .06 else c0 + d * .032) + d * l)
                rows.append(rw)
            grid(cl, rows, T[tag], w, RECT[tag]); return c0 - a_ * hw, [(p + q) / 2 for p, q in zip(rows[1], rows[2])]
        if s > 0:
            c0, md = cuff(.78, .026, .005, "leather", w)
            for q in md[::2]: cone(cl, q, unit(q - c0), .0070, .021, "metal", w)
            for k, t in enumerate((.93, .97)): cuff(t, .0045, .0045, "pink" if k else "metal", w2, 16)
        else:
            c0, md = cuff(.80, .021, .0055, "pink", w)
            for q in md[::2]: stud(cl, q, unit(q - c0), .0072, w)
            for t_, cs in ((.905, ("gem", "lace")), (.955, ("pink", "gem", "lace", "leather"))):              # bead strings
                c0 = (J["elbow"] + (J["wrist"] - J["elbow"]) * t_) * m_
                for k, q in enumerate(np.linspace(0, 2 * math.pi, 15, endpoint=False)): d = a * math.cos(q) + b * math.sin(q); h, _n = hit(c0 + d * .11, -d, bb); tg = cs[k % len(cs)]; ball(cl, (h if h is not None and np.linalg.norm(h - c0) < .06 else c0 + d * .032) + d * .004, .0064, T[tg], w2, RECT[tg], n=7, m=5)
    # ============================================================= boots
    side = [((-.078, .338), (.074, .345), .076), ((-.074, .27), (.070, .27), .072), ((-.069, .205), (.066, .200), .066), ((-.076, .160), (.068, .135), .063), ((-.100, .132), (.080, .078), .064), ((-.132, .114), (.082, .036), .068), ((-.164, .106), (-.02, .030), .073), ((-.194, .096), (-.10, .030), .073), ((-.216, .076), (-.16, .030), .062), ((-.224, .052), (-.205, .030), .036)]
    for s, sf in ((1, "L"), (-1, "R")):
        cx = s * .121; wt = lambda y, z: (lambda a, b: B({"shin." + sf: a, "foot." + sf: (1 - a) * (1 - b), "toe." + sf: (1 - a) * b}))(float(np.clip((z - .13) / .07, 0, 1)), float(np.clip((-.095 - y) / .05, 0, 1))); N = 36; rows, ws = [], []
        def fine(t):                                                                                    # rows between the rows, with creases at the ankle
            q = A([[*a, *b, w] for a, b, w in t]); m = len(q); u = np.linspace(0, m - 1, 2 * m - 1); q = np.stack([np.interp(u, range(m), q[:, j]) for j in range(5)], 1); return [((r[0] - .0045 * math.sin(i * 1.9) * (5 < i < 13), r[1]), (r[2] + .004 * math.sin(i * 1.9) * (5 < i < 13), r[3]), r[4]) for i, r in enumerate(q)]
        top = [((-.066, .338), (.062, .345), .064)] + side
        for (yf, zf), (yb, zb), w2 in fine(top):
            r = []
            for q in np.linspace(0, 2 * math.pi, N, endpoint=False): ca, sa = -math.cos(q), math.sin(q); k = 1 / (abs(ca) ** 2.5 + abs(sa) ** 2.5) ** (1 / 2.5); r.append(A([cx + s * w2 * sa * k, (yf + yb) / 2 + (yb - yf) / 2 * ca * k * 1.0, (zf + zb) / 2 + (zb - zf) / 2 * ca * k])); ws.append(wt(r[-1][1], r[-1][2]))
            rows.append(r)
        n0 = len(cl.v); grid(cl, rows, T["boot"], hd, RECT["boot"], cap1=True, flip=s < 0, voff=(1, 0)); cl.w[n0:] = ws
        ol = []; N = 44
        for q in np.linspace(0, 2 * math.pi, N, endpoint=False): yy = -.068 - .165 * math.cos(q) * 1.0; t = (yy + .233) / .33; hw = (.080 * math.sin(math.pi * min(max(t, 0), 1) ** .62) ** .55) * (1 - .14 * math.exp(-((t - .62) / .16) ** 2)); ol.append(A([cx + s * (math.copysign(hw, math.sin(q)) if abs(math.sin(q)) > 1e-6 else 0), yy, 0]))
        so = lambda k, z: [A([cx + (p[0] - cx) * k, -.068 + (p[1] + .068) * (1 + (k - 1) * .6), z]) for p in ol]; rows = [so(.93, .0), so(1.0, .005), so(1.0, .020), so(.97, .023), so(1.02, .027), so(1.02, .042), so(.95, .048), so(.80, .050)]; n0 = len(cl.v); grid(cl, rows, T["sole"], hd, RECT["sole"], cap0=True, flip=s < 0); cl.w[n0:] = [wt(q[1], .02) for r in rows for q in r]
        for j in range(0, N, 2):                                                                        # lugs round the sole
            p0, p1 = so(1.0, .001)[j], so(1.0, .001)[(j + 1) % N]; o_ = unit(A([(p0[0] + p1[0]) / 2 - cx, (p0[1] + p1[1]) / 2 + .068, 0])) * .0055; z_ = A([0, 0, .019]); w = wt(p0[1], .02); i0 = [p0, p1, p1 + z_, p0 + z_]; V_ = i0 + [q + o_ for q in i0]; F_ = [[4, 5, 6, 7], [0, 1, 5, 4], [3, 7, 6, 2], [1, 2, 6, 5], [0, 4, 7, 3]]
            F_ = F_ if s < 0 else [f[::-1] for f in F_]; X = RECT["sole"]; cl.add(V_, F_, [[(X[0] + (X[1] - X[0]) * (j / N), X[2] + (X[3] - X[2]) * y_) for y_ in (.42, .42, .5, .5)] for _ in F_], T["sole"], w)
        for e in (1, -1):                                                                               # eyelets, pull loop
            for i in range(5): y, z = -.080 - .026 * i, .156 - .0115 * i; torus(cl, A([cx + e * .036, y, z - .008]), (e * .5, -.25, .85), .0062, .0017, T["metal"], wt(y, .1), RECT["metal"], n=10, k=4)
        tube(cl, [A([cx, .072, .335]), A([cx, .088, .362]), A([cx, .084, .372]), A([cx, .066, .345])], .0052, "pink", wt(0, .33), 9, 6)
        for zc, kk in ((.310, 1), (.252, 1), (.196, 0)):                                               # buckled straps
            f = np.interp(zc, [.16, .205, .27, .34], [0, 1, 2, 3]); g = lambda i: A([v for p in side[3 - i][:2] for v in p] + [side[3 - i][2]]); lo = int(min(f, 2)); sd = g(lo) * (1 - (f - lo)) + g(lo + 1) * (f - lo); yc, ry = (sd[0] + sd[2]) / 2, (sd[2] - sd[0]) / 2; rows = []
            for e, l in ((-.0125, -.002), (-.011, .0055), (.011, .0055), (.0125, -.002)): rows.append([A([cx + s * (sd[4] + l) * math.sin(q) * 1.02, yc - (ry + l) * math.cos(q) * 1.02, zc + e]) for q in np.linspace(0, 2 * math.pi, 26, endpoint=False)])
            w = wt(0, zc); grid(cl, rows, T["pink"], w, RECT["pink"], flip=s < 0); mid = [(a + b) / 2 for a, b in zip(rows[1], rows[2])]
            for j in (2, 4, 9, 11, 13, 15, 17, 22, 24): d = unit(mid[j] - A([cx, yc, zc])); stud(cl, mid[j], d, .0062, w)
            q = mid[6]; d = unit(q - A([cx, yc, zc])); square(cl, q + d * .002, d, .0155, .0028, T["metal"], w, RECT["metal"], k=5); tube(cl, [q + A([0, -.016, 0]) + d * .003, q + d * .005, q + A([0, .016, 0]) + d * .003], .0022, "metal", w, 3, 4)
        for i in range(4):                                                                             # laces over the instep
            y, z = -.084 - .026 * i, .150 - .0115 * i; f = lambda xx, e: A([cx + xx, y + e - .003, z + .004 - .55 * abs(e) * 0 - (abs(xx) / .034) ** 2 * .010 + .006]); w = wt(y, .1); tube(cl, [f(-.032, .008), f(0, 0), f(.032, -.008)], .0036, "lace", w, 5, 5); tube(cl, [f(-.032, -.008), f(0, .001), f(.032, .008)], .0036, "lace", w, 5, 5)
        b0 = A([cx, -.080, .172]); w = wt(-.08, .15)
        for e in (1, -1): tube(cl, [b0, b0 + A([e * .020, -.018, .012]), b0 + A([e * .040, -.012, -.002]), b0 + A([e * .022, -.016, -.010]), b0], .0034, "lace", w, 9, 5); tube(cl, [b0, b0 + A([e * .012, -.020, -.014]), b0 + A([e * .026, -.024, -.040])], .0034, "lace", w, 5, 5)
    # ============================================================= everything below: the 100k extras
    vr = (.17, .37, .62, .80)                                                                          # plain denim in the vest texture
    rows = []; aa = np.radians(np.linspace(-142, 142, 45))                                             # collar, stands up behind and folds over
    for r_, lf in ((.098, .000), (.092, .016), (.097, .027), (.110, .025), (.130, .012), (.150, .0065), (.153, .001)):
        rw = []
        for a in aa:
            f = float(np.clip((abs(math.degrees(a)) - 105) / 37, 0, 1)); r = r_ + (.018 * f if r_ > .12 else 0); x, y = math.sin(a) * r * 1.02, math.cos(a) * r * .92 + .004; h, n = hit((x, y, 1.6), (0, 0, -1), vest); 
            if h is None: q_ = vest.find_nearest((x, y, 1.17))[0]; h = A([x, y, q_[2]])
            rw.append(A([x, y, h[2] + lf * (1 - .35 * f) + .002]))
        rows.append(rw)
    for r in rows:                                                                                      # iron out raycast steps
        z = A([q[2] for q in r]); z = np.convolve(np.pad(z, 3, mode="edge"), np.ones(7) / 7, "valid")
        for q, zz in zip(r, z): q[2] = max(zz, q[2] - .004)
    n0 = len(cl.v); grid(cl, rows, T["vest"], hd, vr, close=False); cl.w[n0:] = [skinw(q) for r in rows for q in r]
    def bits(ps, L, tag, dn=(0, 0, -1), r=.0011):                                                      # frayed threads
        for q, n, w in ps: l = L * rng.uniform(.5, 1.4); s_ = A([rng.uniform(-.5, .5), rng.uniform(-.5, .5), 0]); tube(cl, [q, q + (A(dn) * .6 + n * .5 + s_ * .5) * l * .5, q + (A(dn) + n * .25 + s_) * l], r, tag, w, 4, 3)
    def hem(z, m, tree, a0=0): return [(q - 0, unit([q[0], q[1], 0]), skinw(q)) for q in ring(z, m, .001, tree) if abs(q[0]) < .24]
    bits([h for h in hem(.966, 84, vest)], .020, "pink"); bits(hem(.950, 90, bb), .017, "lace")
    for s in (1, -1):                                                                                    # sleeves, armholes, knee rips
        u = unit(J["elbow"] - J["shoulder"]) * A([s, 1, 1.]); a, b, _ = frame(u); c0 = J["shoulder"] * A([s, 1, 1.]) + u * .131; ps = []
        for q in np.linspace(0, 2 * math.pi, 30, endpoint=False):
            d = a * math.cos(q) + b * math.sin(q); h, n = hit(c0 + d * .14, -d, bb)
            if h is not None and np.linalg.norm(h - c0) < .09: ps.append((h, d, skinw(h)))
        bits(ps, .016, "lace", u)
        for (rx, rz, w_, k) in ((.004, .462, .036, 9), (.012, .625, .026, 6)) if s > 0 else ((-.004, .600, .034, 8), (.010, .660, .024, 5)):
            for x in np.linspace(-w_, w_, k):
                h, n = hit((s * (.108 + rx + x), -.5, rz + .010 * rng.uniform(-1, 1)), (0, 1, 0), bb)
                if h is not None: bits([(h, n, skinw(h))], .017, "lace")
    # braces hanging off the belt, clips at both ends, studs
    for s, sf in ((1, "L"), (-1, "R")):
        bw = B({"brace." + sf: 1}); R0 = ring(.862, 40, .010, bb); i0, i1 = (4, 14) if s > 0 else (36, 26); p0, p1 = R0[i0], R0[i1]; C = curve([p0, p0 * [1, 1, 0] * 1.10 + [s * .012, 0, .775], A([s * .236, .0, .640]), p1 * [1, 1, 0] * 1.12 + [s * .012, 0, .760], p1], 33); rows, ws = [], []
        for i, q in enumerate(C):
            t = unit(C[min(i + 1, 32)] - C[max(i - 1, 0)]); o_ = unit(A([q[0], q[1] * .5, 0])); o_ = unit(o_ - t * (o_ @ t)); sd = np.cross(t, o_) * s; m = float(np.clip((.852 - q[2]) / .07, 0, 1)); w = skinw(q) * (1 - m) + bw * m; e = [q + sd * a_ + o_ * b_ for a_, b_ in ((-.0115, 0), (-.0100, .0032), (.0100, .0032), (.0115, 0), (.0100, -.0022), (-.0100, -.0022))]; rows.append(e); ws.append(w)
            if i % 3 == 1: stud(cl, q + o_ * .003, o_, .0056, w)
            if i in (2, 30): square(cl, q + o_ * .003, o_, .0165, .0026, T["metal"], w, RECT["metal"], k=5)
        grid(cl, rows, T["leather"], A(ws), RECT["leather"], flip=s > 0)
    # bandana out of the back pocket
    rows, ws = [], []; h, n = hit((.080, .6, .806), (0, -1, 0), bb); h = h if h is not None else A([.095, .11, .806])
    for i in range(13):
        t = i / 12; w_ = .014 + .034 * min(1, t * 1.8) * (1 - .25 * t); rows.append([h + A([x * w_ + .012 * t, .012 + .012 * t + .008 * math.cos(x * 7.5 + 1.2 * t) * min(1, t * 2 + .2), .022 - .165 * t * (1 - .30 * abs(x) ** 1.5 * t) - .004 * math.cos(x * 7.5) * t]) for x in np.linspace(-1, 1, 15)]); m = float(np.clip((t - .10) / .3, 0, 1)); ws.append(skinw(h) * (1 - m) + B({"rag": m}))
    grid(cl, rows, T["rag"], A(ws), RECT["rag"], close=False)
    # belt loops, fly button, pocket rivets
    lo_ = ring(.868, 40, .0085, bb)
    for j in (4, 12, 20, 28, 36): q = lo_[j]; d = unit([q[0], q[1], 0]); tube(cl, [q + A([0, 0, .025]) - d * .006, q + A([0, 0, .021]) + d * .003, q + A([0, 0, -.021]) + d * .003, q + A([0, 0, -.026]) - d * .006], .0056, "pink", skinw(q), 9, 5)
    for x, y, z in ((.004, -1, .838), (.112, -1, .846), (-.112, -1, .846), (.160, -1, .812), (-.160, -1, .812), (.127, 1, .806), (-.127, 1, .806), (-.045, 1, .806), (.045, 1, .806)):
        h, n = hit((x, y * .6, z), (0, -y, 0), bb)
        if h is not None: ball(cl, h + n * .0006, .0060 if abs(x) < .01 else .0040, T["metal"], skinw(h), RECT["metal"], n=8, m=5)
    # chain necklace with a padlock, resting on the tee
    pts = []
    for j in range(38):
        a = 2 * math.pi * j / 38; x, y = math.sin(a) * .100, -math.cos(a) * .088 + .008; f = float(np.clip(math.cos(a), 0, 1)); h, n = hit((x * (1 - .25 * f), -.5, 1.176 - .050 * f ** 2), (0, 1, 0), bb) if f > .35 else hit((x, y, 1.6), (0, 0, -1)); pts.append((h if h is not None else A([x, y, 1.18])) + (n if n is not None else A([0, 0, 1.])) * .005)
    for _ in range(3): pts = [(pts[j - 1] + pts[j] * 2 + pts[(j + 1) % 38]) / 4 for j in range(38)]
    for j in range(38): q = pts[j]; d = pts[(j + 1) % 38] - pts[j - 1]; o_ = unit([q[0], q[1], .05]); s_ = unit(np.cross(d, o_)); torus(cl, q + o_ * .002, s_ if j % 2 else o_, .0092, .0021, T["metal"], skinw(q), RECT["metal"], n=8, k=4)
    q = pts[0] + A([0, -.006, -.024]); w = skinw(pts[0]); ball(cl, q, .0145, T["metal"], w, RECT["metal"], n=12, m=8); torus(cl, q + A([0, 0, .014]), (0, 1, 0), .0095, .0022, T["metal"], w, RECT["metal"], n=14, k=5); ball(cl, q + A([0, -.0125, -.002]), .0042, T["leather"], w, RECT["leather"], n=8, m=5)
    # glove studs (left), rings (right)
    for f in ("index", "middle", "ring", "pinky"):
        k0, k1 = HEAD[f + "_1.L"], HEAD[f + "_2.L"]; up = unit(np.cross(HEAD["pinky_1.L"] - HEAD["index_1.L"], k1 - k0)); up = up if up[0] > 0 else -up; h, n = hit(k0 + up * .08, -up, bb)
        if h is not None: cone(cl, h, n, .0075, .0150, "metal", skinw(h), 6)
        if f in ("index", "ring", "middle"):
            m_ = A([-1., 1, 1]); c0 = (k0 * .55 + k1 * .45) * m_; ax_ = (k1 - k0) * m_; torus(cl, c0, ax_, .0128, .0030, T["metal"], B({f + "_1.R": 1}), RECT["metal"], n=16, k=6); u_ = up * m_; ball(cl, c0 + u_ * .0150, .0066, T["gem" if f != "middle" else "pink"], B({f + "_1.R": 1}), RECT["gem" if f != "middle" else "pink"], n=8, m=6)
    # tubercles down the outside of the arms
    for s in (1, -1):
        m_ = A([s, 1, 1.])
        for a_, b_, k0, k1 in ((J["shoulder"], J["elbow"], .58, 1.0), (J["elbow"], J["wrist"], .06, .62)):
            u = unit(b_ - a_); o_ = unit(A([.8, .25, .6]) - u * (A([.8, .25, .6]) @ u)); e_ = np.cross(u, o_)
            for row in (-1, 0, 1):
                for t in np.arange(k0 + (.03 if row else 0), k1, .062):
                    c0 = a_ + (b_ - a_) * t; d = unit(o_ + e_ * row * .42); h, n = hit((c0 + d * .14) * m_, -d * m_, bb)
                    if h is not None and np.linalg.norm(h - c0 * m_) < .08: arm_bumps.append((h, n, (.0052 if row == 0 else .0038) * rng.uniform(.85, 1.15), skinw(h)))
    return cl, hr, arm_bumps

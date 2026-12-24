"""Everything he carries. Each prop is built in its own frame (a Kit: metres, X right / Y up / Z towards you) and then hung on the coat, so it can be moved without redrawing it."""
import math
import numpy as np
import mesh as M
from base import HEAD, BI, BN, ss
from mesh import A3, unit

rng = np.random.default_rng(11)
bone = lambda n: np.eye(len(BN))[BI[n]]


class Kit(M.Part):
    def __init__(s): super().__init__("kit", len(BN))
    def hang(s, p, o, X, Y, w, k=1.):
        """Place at o with the kit's X and Y along these directions."""
        X = unit(X); Z = unit(np.cross(X, Y)); Y = np.cross(Z, X); R = np.stack([X, Y, Z], 1); V = np.concatenate(s.V) * k @ R.T + o; p.add(V, s.F, s.U, s.T, w); return lambda q: np.asarray(o) + R @ (np.asarray(q, float) * k)


def ring2(r, n=16, sx=1., sy=1.): return [(r * sx * math.cos(a), r * sy * math.sin(a)) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]


def dog(T, R, length=.17, mustard=False, shreds=True, drip=True):
    """Chili dog lying along X, toppings up (Y)."""
    k = Kit(); one = np.ones(len(BN)); L = length / 2; bend = lambda x: .010 * (x / L) ** 2
    for s in (1, -1):      # bun: two fat halves, open at the top, soft ends
        rows = []
        for u in np.linspace(-1, 1, 19):
            x = u * L * .92; e = (1 - abs(u) ** 3.2) ** .5 if abs(u) < 1 else .0; e = max(e, .12); row = []
            for a in np.linspace(0, 2 * math.pi, 16, endpoint=False):
                ca, sa = math.cos(a), math.sin(a); z = s * (.021 * e + .020 * e * ca * s * (1 if ca * s > 0 else .62)); y = -.006 + .029 * e * sa * (1 if sa > 0 else .85) + .004 * math.sin(u * 2.4 + s); row.append(A3(x, y + bend(x), z))
            rows.append(row)
        M.grid(k, rows, T["bun"], one, R["bun"], close=True, cap0=True, cap1=True, turn=True)
    base = [ring2(.026, 12, 1, .5)]; M.grid(k, [[A3(u * L * .80, -.026 + bend(u * L) + y * .6, z) for z, y in base[0]] for u in np.linspace(-1, 1, 7)], T["bun"], one, R["bun"], close=True, cap0=True, cap1=True, turn=True)
    P = [A3(u * L * 1.13, .012 + bend(u * L) * 1.3, 0) for u in np.linspace(-1, 1, 9)]; M.tube(k, P, lambda t: .0165 * max(.18, (1 - abs(2 * t - 1) ** 9)) ** .5, T["sausage"], one, R["sausage"], k=14, n=21)
    for x in (-1, 1): M.ball(k, P[0 if x < 0 else -1] + A3(x * .0015, 0, 0), .0062, T["sausage"], one, R["sausage"], n=8, m=5)
    top = lambda x, z: .031 + bend(x) - 9 * z * z; rg = np.random.default_rng(int(length * 1000) + 3)      # chili: a lumpy blanket, then beans and mince on it
    rows = []
    for u in np.linspace(-1, 1, 21):
        x = u * L * .84; w = .0225 * (1 - abs(u) ** 6) + .004; row = []
        for j, v in enumerate(np.linspace(-1, 1, 9)): z = v * w * (1 + .16 * math.sin(u * 17 + (2 if v > 0 else 0))); row.append(A3(x + .002 * math.sin(v * 9 + u * 5), (top(x, z) if abs(v) < .95 else .012 + bend(x)) + .0032 * math.sin(u * 23 + v * 5) * math.cos(v * 6 + u * 9), z))
        rows.append(row)
    M.grid(k, rows, T["chili"], one, R["chili"], flip=False)
    for _ in range(26): x = rg.uniform(-.82, .82) * L; z = rg.uniform(-.019, .019); M.ball(k, A3(x, top(x, z) + .001, z), rg.uniform(.0042, .0068), T["chili"], one, R["chili"], n=7, m=4, sc=(1.25, .9, .8))
    if drip:
        for x, z, d in ((.72, .021, .030), (-.35, .0215, .016), (.25, .022, .012)): x *= L; y = .012 + bend(x); M.tube(k, [A3(x, y + .010, z), A3(x + .001, y - .004, z + .015), A3(x, y - .006 - d * .5, z + .0205), A3(x, y - .006 - d, z + .0195)], lambda t: .0035 + .0022 * ss(.55, .95, t), T["chili"], one, R["chili"], k=7, n=8)
    if shreds:
        for i in range(20): x = rg.uniform(-.75, .75) * L; z = rg.uniform(-.015, .015); a = rg.uniform(0, 3.14); l = rg.uniform(.010, .017); d = A3(math.cos(a), 0, math.sin(a)); c = A3(x, top(x, z) + .0045 + .003 * rg.random(), z); on = i % 3 == 0; M.tube(k, [c - d * l + A3(0, -.003, 0), c, c + d * l + A3(0, -.0035, 0)], .0021 if on else .0016, T["onion" if on else "cheese"], one, R["onion" if on else "cheese"], k=5, n=5)
    if mustard: M.tube(k, [A3(u * L * .80, top(u * L * .8, .010 * math.sin(u * 15)) + .0045, .0105 * math.sin(u * 15)) for u in np.linspace(-1, 1, 33)], .0030, T["mustard"], one, R["mustard"], k=6)
    return k


def revolver(T, R, chili=False):
    """Snub-nosed revolver, muzzle along +X, grip down (-Y). chili: the tiny one painted like a hot dog."""
    k = Kit(); one = np.ones(len(BN)); st, gr, dk = ("gunbun", "gunred", "metal") if chili else ("steel", "wood", "steel")
    q = lambda P, w, t, r: (M.grid(k, [[A3(x, y, z) for x, y in P] for z in (-w * .82, -w, w, w * .82)], T[t], one, R[r], close=True, cap0=True, cap1=True))
    cx = lambda x0, x1, r0, r1, y, t, r, n=14, z=0.: M.grid(k, [[A3(x, y + b, z + a) for a, b in ring2(rr, n)] for x, rr in ((x0, r0 * .8), (x0 + .001, r0), (x1 - .001, r1), (x1, r1 * .8))], T[t], one, R[r], close=True, cap0=True, cap1=True, flip=True)
    br0, br1 = (.0086, .0078) if chili else (.0072, .0066)
    cx(.012, .066, br0, br1, .014, st, st); cx(.0655, .0665, .0040, .0040, .014, "black", "black"); cx(.016, .056, .0036, .0034, .004, st, st, 10)      # barrel, ejector rod
    if chili:
        cx(.064, .071, .0052, .0044, .014, "gunred", "gunred", 12)      # tiny hot-dog tip peeking from bun barrel
        for sz in (-1, 1):      # bright wavy yellow mustard squiggle along both sides of the chili-dog barrel
            M.tube(k, [A3(x, .0155 + .0040 * math.sin((x - .010) * 145), sz * (.0076 + .0006 * math.cos((x - .010) * 90))) for x in np.linspace(.008, .062, 19)], .0022, T["mustard"], one, R["mustard"], k=5)
        M.tube(k, [A3(x, .0225 + .0010 * math.cos((x - .010) * 120), .0034 * math.sin((x - .010) * 145)) for x in np.linspace(.008, .060, 19)], .0022, T["mustard"], one, R["mustard"], k=5)
    q([(-.036, .016), (-.036, .003), (-.026, -.010), (.010, -.010), (.016, -.004), (.018, .020), (.010, .0235), (-.028, .0235)], .0068 if chili else .0062, st, st)      # frame
    n = 18; ro = [(.0135 * (1 if i % 3 else .86) * math.cos(a), .0135 * (1 if i % 3 else .86) * math.sin(a)) for i, a in enumerate(np.linspace(0, 2 * math.pi, n, endpoint=False))]      # fluted cylinder
    M.grid(k, [[A3(x, .007 + b * f, a * f) for a, b in (ro if fl else ring2(.0135, n))] for x, f, fl in ((-.022, .85, 0), (-.0205, 1, 0), (-.014, 1, 0), (-.011, 1, 1), (.0085, 1, 1), (.0095, .85, 1))], T["gunchili" if chili else st], one, R["gunchili" if chili else st], close=True, cap0=True, cap1=True, flip=True)
    M.tube(k, [A3(.010, -.009, 0), A3(.008, -.021, 0), A3(-.004, -.0265, 0), A3(-.016, -.022, 0), A3(-.021, -.010, 0)], .0019, T[st], one, R[st], k=6, n=14, sq=(1.5, .8)); M.tube(k, [A3(-.004, -.009, 0), A3(-.002, -.015, 0), A3(-.005, -.021, 0)], .0016, T[dk], one, R[dk], k=6, n=6)
    M.tube(k, [A3(-.030, .018, 0), A3(-.038, .026, 0), A3(-.0445, .0285, 0)], (.0034, .0022), T[dk], one, R[dk], k=6, n=6); q([(.058, .0195), (.063, .0195), (.061, .0245), (.057, .0225)], .0012, st, st)
    C = M.curve([A3(-.030, .008, 0), A3(-.038, -.008, 0), A3(-.044, -.026, 0), A3(-.054, -.044, 0)], 9); wd = [.0125, .0118, .0115, .0122, .0130, .0138, .0142, .0135, .009]; Tn = M.tangents(C)      # grip
    M.grid(k, [[c + A3(-t[1], t[0], 0) * math.cos(a) * w + A3(0, 0, 1) * math.sin(a) * (.0092 if i < 8 else .006) for a in np.linspace(0, 2 * math.pi, 14, endpoint=False)] for i, (c, t, w) in enumerate(zip(C, Tn, wd))], T[gr], one, R[gr], close=True, cap0=True, cap1=True)
    for z in (1, -1): M.ball(k, A3(-.043, -.020, z * .0092), .0030, T["metal"], one, R["metal"], n=8, m=4, sc=(1, 1, .4))
    return k


def phone(T, R, front, back=False, w=.041, h=.082):
    k = Kit(); one = np.ones(len(BN)); X, Y, Z = np.eye(3); M.slab(k, (0, 0, 0), X, Y, Z, w, h, .0062, T["phone_case"], one, R["phone_case"], r=.22, bevel=.55, k=4, front=(T[front], R[front]))
    for y, l in ((.030, .012), (.052, .006)): M.slab(k, (w, y, 0), Y, Z, X, l, .0016, .0012, T["black"], one, R["black"], k=1)
    if back:
        M.slab(k, (-w * .52, h * .70, .0070), X, Y, Z, .0150, .0165, .0022, T["black"], one, R["black"], r=.4, k=3)
        for x, y in ((-.0065, .0068), (.0065, .0068), (-.0065, -.0065)): M.grid(k, [[A3(-w * .52 + x + a, h * .70 + y + b, z) for a, b in ring2(r, 12)] for r, z in ((.0052, .009), (.0052, .0108), (.0040, .0108), (.0036, .0098))], T["metal" if 0 else "lens"], one, R["lens"], close=True, cap1=True)
    s = .0042      # the holster: a band across the middle and clips at the corners
    M.slab(k, (0, -h * .10, -.0085), X, Y, Z, w * 1.12, h * .30, .0032, T["strap"], one, R["strap"], r=.3, k=2)
    for x in (-1, 1): M.slab(k, (x * w * 1.05, -h * .10, -.001), X, Y, Z, .0022, h * .22, .0085, T["strap"], one, R["strap"], r=.3, k=1); M.slab(k, (x * (w - .0025), -h * .10, .0068), X, Y, Z, .0050, h * .20, .0012, T["strap"], one, R["strap"], r=.3, k=1)
    M.slab(k, (0, -h - .0010, .000), X, Y, Z, w * .55, .0020, .0085, T["strap"], one, R["strap"], r=.3, k=1); return k


def console(T, R):
    """Pretendo Bitch 2: 17 cm wide; blue left grip, red right grip."""
    k = Kit(); one = np.ones(len(BN)); X, Y, Z = np.eye(3); M.slab(k, (0, 0, 0), X, Y, Z, .058, .036, .0060, T["black"], one, R["black"], r=.10, bevel=.4, k=2, front=(T["screen"], R["screen"]))
    for s, t in ((-1, "joy_b"), (1, "joy_r")):
        M.slab(k, (s * .072, 0, .0005), X, Y, Z, .0145, .0375, .0082, T[t], one, R[t], r=.75, bevel=.5, k=4); M.grid(k, [[A3(s * .072 + a, s * -.014 + b, z) for a, b in ring2(r, 12)] for r, z in ((.0052, .008), (.0040, .0105), (.0066, .0125), (.0062, .0140), (.0045, .0134))], T["black"], one, R["black"], close=True, cap1=True)
        for a in range(4): q = a * math.pi / 2; M.grid(k, [[A3(s * .072 + .0062 * math.cos(q) + x, s * .012 + .0062 * math.sin(q) + y, z) for x, y in ring2(r, 8)] for r, z in ((.0024, .008), (.0024, .0100), (.0016, .0104))], T["black"], one, R["black"], close=True, cap1=True)
        M.slab(k, (s * .070, .0385, -.002), X, Y, Z, .011, .003, .005, T["black"], one, R["black"], r=.5, k=1)
    return k


def pack(T, R):
    """The fanny pack: a soft wedge with the print on its front, two zips and a pull on each."""
    k = Kit(); one = np.ones(len(BN)); W_, H_ = .100, .070; O = M.rrect(1, 1, .62, 5); n = len(O); lay = [(.90, .92, -.030), (1.0, 1.0, -.026), (1.035, 1.03, -.004), (1.0, .985, .018), (.93, .90, .0265)]; sag = lambda x, y: -.010 * (1 - x * x) * (y < 0) * abs(y)
    rows = [[A3(x * W_ * a * (1 - .10 * max(0, -y)), y * H_ * b + sag(x, y), z) for x, y in O] for a, b, z in lay]; M.grid(k, rows, T["pack"], one, R["pack"], close=True, cap0=True)
    m = 9; xs, ys = np.linspace(-1, 1, 2 * m - 1), np.linspace(-1, 1, m); F0 = []      # front: a pillow that carries the lettering
    for y in ys:
        row = []
        for x in xs: r = max(abs(x), abs(y)); u = math.atan2(y, x); c, s = math.cos(u), math.sin(u); e = 1 / max(abs(c), abs(s)); o_ = min((math.hypot(*q) for q in [np.array([np.interp(u % (2 * math.pi), np.unwrap(np.arctan2(O[:, 1], O[:, 0])) % (2 * math.pi + 1e-9), O[:, k_], period=2 * math.pi) for k_ in (0, 1)])]), default=1); f = r * o_; row.append(A3(f * c * W_ * .93 * (1 - .10 * max(0, -s * f)), f * s * H_ * .90 + sag(f * c, f * s), .0265 + .011 * (1 - f * f)))
        F0.append(row)
    M.grid(k, F0, T["pack_f"], one, R["pack_f"])
    for y0, x0, x1, z0, sl in ((.026, -.076, .080, .0300, .10), (.0665, -.082, .082, .010, .0)):      # zips (front pull sits clear left of PRETENDO)
        C = [A3(x, y0 + sl * x + sag(x / W_, y0 / H_), z0 + (.0085 * (1 - (x / W_) ** 2) if y0 < .05 else .0)) for x in np.linspace(x0, x1, 14)]; Nn = [unit(A3(0, .25 if y0 < .05 else .9, 1 if y0 < .05 else .45))] * 14; M.strap(k, C, Nn, .0058, .0026, T["zip"], one, R["zip"])
        e = C[0] if y0 < .05 else C[1]; nz = Nn[0]; dx = -.006 if y0 < .05 else -.002; M.slab(k, e + nz * .004, (1, 0, 0), np.cross(nz, (1, 0, 0)), nz, .0060, .0046, .0022, T["metal"], one, R["metal"], k=1); M.slab(k, e + nz * .0052 + A3(dx, -.016, .003), (1, .22, 0), (-.22, 1, 0), nz, .0044, .0105, .0014, T["metal"], one, R["metal"], r=.5, k=2)
    return k


def star(k, c, r, T, R):
    X = [A3(0, r, 0), A3(r * .16, r * .16, 0), A3(r * .72, 0, 0), A3(r * .16, -r * .16, 0), A3(0, -r, 0), A3(-r * .16, -r * .16, 0), A3(-r * .72, 0, 0), A3(-r * .16, r * .16, 0)]; m = R["gold"]; u = [((m[0] + m[1]) / 2, (m[2] + m[3]) / 2)] * 3; V = [A3(0, 0, r * .14), *X, A3(0, 0, -r * .14)]
    F = [[0, 1 + (i + 1) % 8, 1 + i] for i in range(8)] + [[9, 1 + i, 1 + (i + 1) % 8] for i in range(8)]; k.add(np.array(V) + c, F, [np.array(u)] * 16, T["gold"], np.ones(len(BN)))


def build(acc, glass, fx, T, R, coat, under, info):
    """coat = clothes.coat(...): on(point, offset) finds the outside of the coat. under(point, offset) = tee and shirts."""
    on = coat["on"]; H = HEAD; sp = lambda q: coat["wt"](np.array([q]))[0]; front = lambda x, z: A3(x, -.40, z); out = {}
    def hit(x, z, off=0.): return coat["hit"](x, z, off)      # first thing met coming from the front: coat or shirt
    # 1. the big dog in his right hand, toppings up, along the fingers' knuckles
    h, m1, i1, p1, th = [H[n + "_r"] for n in ("hand", "middle_01", "index_01", "pinky_01", "thumb_01")]; palm = info["palm"]; X = unit(i1 - p1); nrm = info["palm_n"]; k = dog(T, R, .185); out["dog"] = k.hang(acc, palm + nrm * .039, X, nrm, bone("prop_chili_dog"), 1.26)
    # 2. right front pocket: endless chili dog + golden sparkles ONLY (side-pocket steel gun removed per user spec)
    C = coat["pockets"]["r"]; up = C["Y"]; k = dog(T, R, .17, mustard=True, shreds=False, drip=False); ax = unit(up + C["X"] * -.42); out["pdog"] = k.hang(acc, C["top"] + ax * .058 + C["N"] * .014 - C["X"] * .002, ax, C["N"] + C["X"] * .45, bone("prop_pocket_dog"), 1.0)
    if fx is not None:
        k = Kit(); rs = np.random.default_rng(3); [star(k, A3(*q), r, T, R) for q, r in (((-.075, .085, .02), .017), ((-.060, -.010, .03), .013), ((.030, .110, .02), .010), ((.055, .060, .045), .013), ((.050, -.045, .050), .011), ((-.020, .145, .01), .009))]; k.hang(fx, C["top"] + up * .03, C["X"], up, bone("prop_pocket_dog"))
    # 3. chest pocket: tiny chili-dog revolver proud of the pocket rim (bun barrel w/ mustard down-left, curved grip sticking up-right)
    C = coat["pockets"]["chest"]; k = revolver(T, R, True); px_ = unit(-C["X"] * .62 - C["Y"] * .78 + C["N"] * .06); py_ = unit(-C["X"] * .78 + C["Y"] * .62 + C["N"] * .10); out["pistol"] = k.hang(acc, C["top"] + C["Y"] * .018 + C["N"] * .026 + C["X"] * .004, px_, py_, bone("prop_chest_pistol"), 1.25)
    # 4. the harness: continuous wrap over his right shoulder, across the chest, round his left side, up the back
    pts = [(-.118, 1.435), (-.102, 1.335), (-.072, 1.242), (-.02, 1.185), (.03, 1.145), (.085, 1.105), (.135, 1.070)]; C1 = [hit(x, z, .005) for x, z in M.curve([(x, z, 0) for x, z in pts], 22)[:, :2]]
    r = lambda th_, z: coat["round"](math.radians(th_), z, .005); back = [r(t, z) for t, z in zip(np.linspace(52, 215, 30), np.interp(np.linspace(0, 1, 30), [0, .22, .5, 1], [1.055, 1.045, 1.12, 1.435]))]
    p_bk, n_bk = back[-1]; p_fr, n_fr = C1[0]; top_c = 0.5 * (p_bk + p_fr) + A3(-.012, .0, .055); sh_pts = M.curve([p_bk, top_c + A3(0, .025, -.005), top_c, top_c + A3(0, -.025, -.005), p_fr], 7)[1:-1]
    sh_c = [on(q, .006) for q in sh_pts]; sh_c = [(c, unit(n * .5 + A3(-.15, 0, .85))) for c, n in sh_c]
    P = [c for c, _ in sh_c] + [c for c, _ in C1] + [q[0] for q in back] + [sh_c[0][0]]; N = [n for _, n in sh_c] + [n for _, n in C1] + [q[1] for q in back] + [sh_c[0][1]]; P, N = np.array(P), np.array(N)
    for _ in range(3): P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    M.strap(acc, P, N, .0185, .0032, T["strap"], lambda V: coat["wt"](V), R["strap"], caps=False)
    one = np.ones(len(BN))
    # 5. three phones on it
    for (x, z, tilt), nme, bk in (((-.082, 1.222, 27), "phone_cracked", False), ((.012, 1.150, 21), "phone_glow", False), ((.106, 1.088, 15), "phone_stickers", True)):
        c, n = hit(x, z, 0); t = math.radians(tilt); n = unit(n * .5 + A3(x * 1.6, -1, .02)); Y = unit(A3(math.sin(t), 0, math.cos(t)) - n * (A3(math.sin(t), 0, math.cos(t)) @ n)); X = np.cross(Y, n); cs = [hit(*(c + X * a * .041 + Y * b * .08)[[0, 2]], 0)[0] for a in (-1, 0, 1) for b in (-1, 0, 1)]; lift = max(float((q - c) @ n) for q in cs); k = phone(T, R, nme, bk); out[nme] = k.hang(acc, c + n * (min(lift, .035) + .0135), X, Y, bone("prop_phones"))
        if glass is not None and not bk: g = Kit(); M.slab(g, (0, 0, .0066), (1, 0, 0), (0, 1, 0), (0, 0, 1), .0395, .0805, .0003, T["glass"], one, (0, 1, 0, 1), r=.2, k=4); g.hang(glass, c + n * (min(lift, .035) + .0135), X, Y, bone("prop_phones"))
    # 6. fanny pack on his left hip, its belt over the coat and round the back
    th_ = 66; z = .885; c, n0 = coat["round"](math.radians(th_), z, 0); n = unit(n0 + A3(-.10, -.38, 0)); Y = unit(A3(0, 0, 1) - n * n[2]); X = np.cross(Y, n); X, Y = unit(X * math.cos(.20) + Y * math.sin(.20)), unit(Y * math.cos(.20) - X * math.sin(.20)); k = pack(T, R); w = bone("prop_fanny_pack"); pl = k.hang(acc, c + n * .034 + n0 * .010, X, Y, w); out["pack"] = pl
    zb = lambda t: .925 + .022 * ss(1.4, 3.4, t)
    for a, b, s in ((coat["edge_th"](.925) - .02, math.radians(th_ - 25), 1), (math.radians(th_ + 27), 2 * math.pi - coat["edge_th"](.947) + .02, -1)):
        q = np.linspace(a, b, 9 if s > 0 else 38); C2 = [coat["round"](t, zb(t), .004) for t in q]; P2 = np.array([v for v, _ in C2]); N2 = np.array([v for _, v in C2]); P2[1:-1] = (P2[:-2] + 2 * P2[1:-1] + P2[2:]) / 4; M.strap(acc, P2, N2, .0175, .0034, T["strap"], lambda V: coat["wt"](V), R["strap"])
        e, en, d0 = (P2[-1], N2[-1], P2[-1] - P2[-2]) if s > 0 else (P2[0], N2[0], P2[0] - P2[1]); g = pl(A3(-.078 * s, .002, -.004)); W3 = M.curve([e - unit(d0) * .006 + en * .0015, e + unit(d0) * .014 + en * .004, (e + g) / 2 + en * .004, g], 8); f = np.linspace(0, 1, 8); N3 = [unit(en * (1 - t) + n * t) for t in f]; wf = coat["wt"](e[None])[0][None] * (1 - f)[:, None] + w * f[:, None]; M.strap(acc, W3, N3, lambda t: .0190 + .021 * ss(.10, .85, t), .0050, T["pack"], np.repeat(wf, 8, 0), R["pack"])      # canvas wing
        if s > 0: i = 4; d = unit(P2[i + 1] - P2[i - 1]); k = Kit(); M.slab(k, (-.011, 0, .0050), (1, 0, 0), (0, 1, 0), (0, 0, 1), .016, .0205, .0058, T["black"], one, R["black"], r=.35, k=2); M.slab(k, (.015, 0, .0050), (1, 0, 0), (0, 1, 0), (0, 0, 1), .009, .0155, .0048, T["black"], one, R["black"], r=.35, k=2); k.hang(acc, P2[i], d, np.cross(N2[i], d), coat["wt"](P2[i:i + 1])[0])
    # 7. the console, folded away in the pack until he takes it out; its blue wrist strap hangs from the zip
    k = console(T, R); out["console"] = k.hang(acc, pl(A3(-.002, -.012, -.004)), X, Y, bone("prop_console")); a = pl(A3(.080, .058, .012)); l1, l2 = bone("lanyard_1"), bone("lanyard_2"); q = [a, a + X * .016 + n * .010 + A3(0, 0, -.004), a + X * .022 + n * .012 + A3(0, 0, -.050), a + X * .012 + n * .011 + A3(0, 0, -.105), a + X * .002 + n * .011 + A3(0, 0, -.060), a - X * .004 + n * .006 + A3(0, 0, -.002)]
    lw = lambda V: (lambda t: l1[None] * (1 - t)[:, None] + l2[None] * t[:, None])(ss(a[2] - .045, a[2] - .085, V[:, 2])); M.tube(acc, q, .0032, T["lan"], lw, R["lan"], k=6, n=26, sq=(1.5, .6)); M.slab(acc, a + X * .012 + n * .013 + A3(0, 0, -.105), X, Y, n, .0085, .0050, .0045, T["joy_b"], lw, R["joy_b"], k=2)
    # 8. brown sling pouch on his back, hung on the harness
    j = len(sh_c) + 22 + 17; c, n = P[j], N[j]; d = unit(P[j + 2] - P[j - 2]); Y = unit(np.cross(n, d)); Y = Y if Y[2] > 0 else -Y; X = np.cross(Y, n); k = Kit(); X0, Y0, Z0 = np.eye(3); M.slab(k, (0, 0, .020), X0, Y0, Z0, .072, .052, .020, T["sling"], one, R["sling"], r=.45, bevel=.7, k=4, bulge=.03); M.slab(k, (0, .018, .0415), X0, Y0, Z0, .070, .034, .0035, T["sling"], one, R["sling"], r=.55, bevel=.6, k=3); M.slab(k, (0, -.018, .0455), X0, Y0, Z0, .0085, .020, .0028, T["sling"], one, R["sling"], r=.4, k=2); M.slab(k, (0, -.026, .0485), X0, Y0, Z0, .0065, .0065, .0020, T["metal"], one, R["metal"], r=.4, k=2); k.hang(acc, c + n * .002, X, Y, sp(c)); return out

"""Everything he wears besides shirt and jeans: running shoes, headphones, pink backpack; and his hair, beard, brows and lashes.
Every part is modelled in its own small local space and that position is kept as "orig", so tex.py paints it there."""
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import parts
from parts import P, frame, grid, torus, ball
curve = lambda p, n: np.array(parts.curve(p, n))
R1 = (0, 1, 0, 1)
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
def lerp(x, a, b): return np.interp(x, a, b)


class Part(P):
    """P that also remembers the painting position of every vertex"""
    def __init__(s, nb): super().__init__(nb); s.o = []; s.om = None
    def add(s, verts, faces, uvs, tag, w, o=None):
        super().add(verts, faces, uvs, tag, w); s.o += [np.array(q, float) for q in (o if o is not None else (s.om(verts) if s.om else verts))]
    def move(s, f, w=None):
        s.v = [np.asarray(f(q)) for q in s.v]
        if w: s.w = [w(q) for q in s.v]
    def join(s, p): n = len(s.v); s.v += p.v; s.w += p.w; s.o += p.o; s.t += p.t; s.u += p.u; s.f += [[n + i for i in f] for f in p.f]
def strip(p, L, R, tag, w, thick=None, nrm=None, o=None):
    """flat band between two point rows; with thick it becomes a closed slab"""
    L, R = np.asarray(L), np.asarray(R); n = len(L)
    if thick is None: rows = np.stack([L, R], 1); grid(p, list(rows), tag, w, R1, close=False); return
    N = np.asarray(nrm); ring = []
    for i in range(n):
        m = (L[i] + R[i]) / 2; h = N[i] * thick / 2; ring.append(np.stack([L[i] - h * .6, L[i] + h * .6, L[i] * .85 + R[i] * .15 + h, L[i] * .15 + R[i] * .85 + h, R[i] + h * .6, R[i] - h * .6, L[i] * .15 + R[i] * .85 - h, L[i] * .85 + R[i] * .15 - h]))
    k = len(p.o); grid(p, ring, tag, w, R1, cap0=True, cap1=True)
    if o is not None:                                                           # painting space: across, along, height
        for i in range(n):
            for j, (u, h) in enumerate(((-1, -.6), (-1, .6), (-.7, 1), (.7, 1), (1, .6), (1, -.6), (.7, -1), (-.7, -1))): p.o[k + i * 8 + j] = np.array(o(i, u, h))
def tube(p, pts, r, tag, w, k=6, closed=False, sq=1.0, up=(0, 0, 1)):
    pts = np.asarray(pts, float); n = len(pts); rows = []; rr = np.broadcast_to(r, n)
    for i in range(n):
        d = pts[(i + 1) % n] - pts[i - 1] if closed else pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]; a, b, _ = frame(d, up)
        rows.append([pts[i] + (a * math.cos(q) + b * math.sin(q) * sq) * rr[i] for q in np.linspace(0, 2 * math.pi, k, endpoint=False)])
    if closed: rows.append(rows[0])
    grid(p, rows, tag, w, R1, cap0=not closed, cap1=not closed)
def rrect(w, h, rt, rb, n=7):
    """rounded rectangle, bottom centre at 0; counter-clockwise from the lower right"""
    q = []
    for cx, cy, r, a0 in ((w / 2 - rb, rb, rb, -90), (w / 2 - rt, h - rt, rt, 0), (-w / 2 + rt, h - rt, rt, 90), (-w / 2 + rb, rb, rb, 180)):
        for i in range(n): a = math.radians(a0 + 90 * i / (n - 1)); q.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return np.array(q)
def inset(q, d):
    e = np.roll(q, -1, 0) - np.roll(q, 1, 0); e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9); return q - np.stack([e[:, 1], -e[:, 0]], 1) * np.broadcast_to(d, len(q))[:, None]


# ================================================================= running shoe: x = outer side, y = towards the toe, z = up, metres
SL = .305
def shoe(T, nb, w0):
    p = Part(nb); n = 44; t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    # footprint: distance along the shoe and half widths for the outer and inner side
    f = .5 - .5 * np.cos(t); side = np.where(np.sin(t) >= 0, 1, -1); fx = [0, .02, .06, .14, .28, .42, .58, .72, .84, .93, .98, 1]
    wo = lerp(f, fx, [0, .014, .024, .0325, .0345, .0350, .0420, .0470, .0420, .029, .0155, 0]); wi = lerp(f, fx, [0, .014, .024, .0315, .0305, .0290, .0370, .0440, .0400, .028, .0150, 0])
    cx = lerp(f, [0, .3, .6, .85, 1], [0, .000, -.002, -.007, -.010]); O = np.stack([cx + np.where(side > 0, wo, -wi), f * SL], 1)
    for _ in range(2): O = .25 * np.roll(O, 1, 0) + .5 * O + .25 * np.roll(O, -1, 0)
    Ou = lambda d: inset(O, -d)
    roc = .020 * ss(.72, 1.0, f) ** 1.3 + .006 * ss(.12, 0, f)                 # rocker: toe and heel leave the ground
    ztop = lerp(f, [0, .1, .3, .5, .7, .85, 1], [.056, .054, .046, .042, .038, .038, .043])   # upper edge of the foam
    L = lambda d, z: [np.array([a, b, c]) for (a, b), c in zip(Ou(d), z)]
    zmid = roc + (ztop - roc) * lerp(f, [0, .5, 1], [.40, .46, .52])
    grid(p, [L(-.012, roc + .0005), L(-.002, roc), L(.0015, roc + .003), L(.002, roc + .0075), L(-.001, roc + .0085)], T["sole"], w0, R1, cap0=False)
    c = np.array([p.v[i] for i in range(n)]); m = len(p.v)                      # tread face
    ring = [L(-.012, roc + .0005), [np.array([a * .45 + .55 * b, q[1], q[2]]) for a, b, q in zip([v[0] for v in c], cx, c)]]
    grid(p, ring, T["sole"], w0, R1, flip=True)
    for i in range(1, n // 2): a, b = m + n + i, m + n + (n - i) % n; p_ = i + 1
    q = [m + n + i for i in range(n)]
    for i in range(0, n // 2):                                                  # close the middle with quads across
        a, b, c_, d = q[i], q[(i + 1) % n], q[(n - i - 1) % n], q[(n - i) % n]; s_ = list(dict.fromkeys([d, c_, b, a]))
        if len(s_) > 2: p.f.append(s_[::-1]); p.u.append([(0, 0)] * len(s_)); p.t.append(T["sole"])
    bulge = .0035 + .0035 * ss(.30, .05, f)
    grid(p, [L(-.001, roc + .0080), L(.0035, roc + .0105), L(bulge + .002, (roc + zmid) / 2 + .004), L(bulge, zmid), L(bulge - .0015, zmid + .0008)], T["midwhite"], w0, R1)
    grid(p, [L(bulge - .0015, zmid), L(bulge + .0010, zmid + .0030), L(bulge * .6 + .0012, zmid * .5 + ztop * .5), L(.0016, ztop - .0035), L(.0006, ztop), L(-.003, ztop - .001)], T["midblue"], w0, R1)
    # opening: heel -> ankle dips -> up to the top eyelets -> wide throat down to the toe box, as a loop with the same parameter
    kf = lerp(f, [0, .08, .20, .34, .46, .56, .76, .92, 1], [.060, .085, .165, .270, .355, .430, .570, .665, .690]) * SL
    kx = lerp(f, [0, .05, .14, .28, .40, .50, .62, .80, .93, 1], [0, .017, .0285, .0325, .0300, .0245, .0225, .0205, .0145, 0]) * side + lerp(f, [0, .5, 1], [0, -.001, -.006])
    kz = lerp(f, [0, .06, .18, .30, .42, .52, .64, .80, 1], [.128, .125, .108, .101, .108, .1165, .1045, .0870, .0745]); K = np.stack([kx, kf, kz], 1)
    for _ in range(2): K = .25 * np.roll(K, 1, 0) + .5 * K + .25 * np.roll(K, -1, 0)
    B0 = np.array(L(-.0025, ztop - .002)); out = Ou(1.0) - Ou(0.0); rows = []
    h1 = lerp(f, [0, .15, .4, .7, .9, 1], [.042, .040, .034, .028, .026, .028]); lean = lerp(f, [0, .15, .4, .7, 1], [.005, .004, .003, .004, .004])
    P1 = B0 + np.concatenate([out * lean[:, None], h1[:, None]], 1)
    sl = lerp(f, [0, .12, .3, .5, .7, .9, 1], [.022, .022, .022, .018, .018, .026, .046]); inw = K - P1; inw[:, 2] = 0; inw /= np.maximum(np.linalg.norm(inw, axis=1, keepdims=True), 1e-6)
    up = lerp(f, [0, .25, .5, .7, 1], [1.0, .95, .72, .50, .30]); P2 = K - (inw * np.sqrt(1 - up ** 2)[:, None] + np.stack([0 * up, 0 * up, up], 1)) * sl[:, None]
    for u in np.linspace(0, 1, 11): rows.append(list((1 - u) ** 3 * B0 + 3 * u * (1 - u) ** 2 * P1 + 3 * u * u * (1 - u) * P2 + u ** 3 * K))
    grid(p, rows, T["upper"], w0, R1)
    # collar: a fat cushion round the ankle that thins into the flat edge of the throat
    toin = -np.stack([side * np.ones(n), 0 * f, 0 * f], 1); toin[f < .10] = [0, 1, 0]; toin[f > .95] = [0, -1, 0]
    for _ in range(3): toin = .25 * np.roll(toin, 1, 0) + .5 * toin + .25 * np.roll(toin, -1, 0)
    toin /= np.maximum(np.linalg.norm(toin, axis=1, keepdims=True), 1e-6); pad = lerp(f, [0, .30, .42, .52, 1], [.0105, .0105, .0085, .0030, .0026])[:, None]; Z = lambda z: np.stack([0 * f, 0 * f, z * np.ones(n)], 1)
    grid(p, [list(K), list(K + Z(1) * pad * .38 + toin * pad * .22), list(K + Z(1) * pad * .48 + toin * pad * .60), list(K + Z(1) * pad * .25 + toin * pad * .98), list(K - Z(1) * pad * .60 + toin * pad * 1.12), list(K + Z(-.030) + toin * pad * .8)], T["lining"], w0, R1)
    # tongue: a thick padded flap that stands well above the collar
    c0 = lambda y: lerp(y, [0, .5, .72], [-.001, -.004, -.006]); ty = np.array([.70, .63, .56, .49, .43, .385, .350, .325, .312]) * SL; tz = np.array([.0745, .0835, .0935, .1040, .1150, .1270, .1400, .1510, .1560]); TW = np.array([.0130, .0170, .0190, .0205, .0225, .0240, .0240, .0205, .0110]); th = np.array([.003, .0035, .004, .005, .0065, .0080, .0085, .0070, .0035]); rows = []
    for a, b, w_, h in zip(ty, tz, TW, th):
        q = [np.array([c0(a / SL) + w_ * u, a + .010 * u * u * (a < .36 * SL) + n_ * h * .55, b - .0065 * u * u + n_ * h * .8]) for u, n_ in ((-1, 0), (-.72, .8), (-.25, 1), (.25, 1), (.72, .8), (1, 0), (.72, -.8), (.25, -1), (-.25, -1), (-.72, -.8))]; rows.append(q)
    grid(p, rows, T["tonguef"], w0, R1, cap0=True, cap1=True, flip=True)
    # laces: flat, fat, six rows crossing over the tongue, each tucked into its eyelet, and a bow
    S_ = np.linspace(0, 1, 7); ed_ = lambda s: (lerp(s, [0, 1], [.435, .665]) * SL, lerp(s, [0, .35, .7, 1], [.1195, .1060, .0905, .0815]))
    ey = lambda s, sx: np.array([c0(ed_(s)[0] / SL) + sx * lerp(s, [0, .6, 1], [.0275, .0240, .0175]), ed_(s)[0], ed_(s)[1]])
    def lace(q, r=.0036): tube(p, q, r, T["lace"], w0, k=6, sq=.55)
    for i in range(6):
        for sx in (1, -1):
            a, b = ey(S_[i], sx), ey(S_[i + 1], -sx); m = (a + b) / 2 + [0, 0, .0058 + (.0028 if sx * (-1) ** i > 0 else 0)]; lace(curve([a + [sx * .002, 0, -.004], a * .80 + m * .20 + [0, 0, .0030], m, b * .80 + m * .20 + [0, 0, .0030], b + [-sx * .002, 0, -.004]], 8))
    t0 = (ey(0, 1) + ey(0, -1)) / 2 + [0, .001, .0095]; lace(curve([ey(0, -1) + [-.002, 0, -.004], ey(0, -1) * .7 + t0 * .3 + [0, 0, .003], t0, ey(0, 1) * .7 + t0 * .3 + [0, 0, .003], ey(0, 1) + [.002, 0, -.004]], 9)); k0 = t0 + [0, .003, .0035]; ball(p, k0, .0060, T["lace"], w0, R1, n=8, m=5, sc=(1.25, .9, .8))
    for sx in (1, -1):
        lace(curve([k0, k0 + [sx * .013, .004, .0060], k0 + [sx * .027, .010, .0010], k0 + [sx * .034, .016, -.0085], k0 + [sx * .028, .021, -.0120], k0 + [sx * .014, .011, -.0040], k0], 14), .0031); lace(curve([k0, k0 + [sx * .008, .012, .0010], k0 + [sx * .016, .026, -.0100], k0 + [sx * .020, .038, -.0200]], 9), .0031)
    # heel pull
    return p


# ================================================================= headphones (local = head space around the ears' axis)
def phones(T, nb, c):
    p = Part(nb); w0 = np.zeros(nb); w0[c["BI"]["prop_phones"]] = 1; er, ez, top = c["ear"], 0.0, c["bandtop"]
    for sx in (1, -1):
        C = np.array([sx * er, 0, 0]); ax = np.array([sx, 0, .06]); ax /= np.linalg.norm(ax); a, b, d = frame(ax, (0, 0, 1)); Rr = lambda q, r, h, el=1.06: C + (a * math.cos(q) + b * math.sin(q) * el) * r + d * h; Q = np.linspace(0, 2 * math.pi, 26, endpoint=False)
        rows = lambda pr: [[Rr(q, r, h) for q in Q] for r, h in pr]
        grid(p, rows([(.020, -.004), (.024, -.010), (.031, -.0125), (.0365, -.009), (.0385, -.002), (.0375, .003)]), T["phonepad"], w0, R1)              # cushion
        grid(p, rows([(.0365, .002), (.0395, .0035), (.0400, .0100), (.0385, .0170), (.0345, .0212), (.0335, .0212)]), T["phone"], w0, R1)                 # housing
        grid(p, rows([(.0335, .0212), (.0325, .0196), (.0312, .0196), (.0302, .0216), (.026, .0232), (.013, .0242), (.003, .0244)]), T["phonetrim"], w0, R1, cap1=True)
        grid(p, rows([(.026, .0), (.020, -.004), (.002, -.003)]), T["phonepad"], w0, R1, cap1=True, flip=True)
        # yoke: two arms from the band down to the sides of the cup
        yk = lambda q, r=.0425, h=.010: Rr(q, r, h)
        tube(p, [yk(q) for q in np.linspace(math.radians(5), math.radians(175), 15)], .0034, T["phone"], w0, k=6)
        for q in (math.radians(5), math.radians(175)): ball(p, yk(q), .0055, T["phonetrim"], w0, R1, n=8, m=4)
    # band: arch over the hair, wide padded top, narrower sliders
    A = np.linspace(-90, 90, 27); L, R, N = [], [], []; hw = lerp(np.abs(A), [0, 38, 44, 60, 74, 90], [.0185, .0180, .0145, .0125, .0100, .0085]); th = lerp(np.abs(A), [0, 40, 46, 90], [.0100, .0095, .0060, .0050]); y0 = 0
    pts = np.array([[math.sin(math.radians(q)) * c["bandx"], 0, .040 + (top - .040) * max(math.cos(math.radians(q)), 0) ** .80] for q in A]); d = np.gradient(pts, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); nn = np.cross(d, [0, 1, 0]) * -1; nn *= np.sign((nn * (pts - [0, 0, .04])).sum(1, keepdims=True) + 1e-9)
    ring = [[pts[i] + np.array([0, y * hw[i], 0]) + nn[i] * h * th[i] for y, h in ((-1, -.25), (-1, .25), (-.8, .5), (0, .60), (.8, .5), (1, .25), (1, -.25), (.8, -.5), (-.8, -.5))] for i in range(len(A))]
    k = len(p.t); grid(p, ring, T["phoneband"], w0, R1, cap0=True, cap1=True)
    for i, q in enumerate(A):                                                   # seams where pad and slider meet
        if abs(abs(q) - 41.5) < 1: r = [x * 1.0 for x in ring[i]]; tube(p, [pts[i] + (x - pts[i]) * 1.04 for x in ring[i]], .0011, T["phonetrim"], w0, k=4, closed=True)
    return p


# ================================================================= pink daisy backpack: x across, y up, z = away from his back
BW, BH, BD = .290, .400, .098
def backpack(T, nb, wm):
    p = Part(nb); w0 = wm(0); q = rrect(BW, BH, .105, .040, 9)
    def shell(q, prof, tag, bend=None, cap=True, dome=0.0):
        """rings of the outline pulled in and pushed out along z; the front closes with a grid of quads"""
        rows = []
        for ins, z in prof: r = inset(q, ins); rows.append([np.array([a, b, z]) for a, b in r])
        n0 = len(p.v); grid(p, rows, tag, w0, R1); last = rows[-1]; cc = np.mean(last, 0)
        if cap:
            rr = [last] + [[cc + (x - cc) * k + [0, 0, dome * (1 - k * k)] for x in last] for k in (.72, .40, .12)]; grid(p, rr, tag, w0, R1, cap1=True)
        return rows
    shell(q, [(.030, -.004), (.012, -.006), (.003, 0), (0, .010), (-.004, .045), (-.002, .080), (.004, .092), (.016, .099), (.030, .101)], T["bag"], dome=.004)
    rows = [[np.array([a, b, z]) for a, b in inset(q, i)] for i, z in ((.030, -.004), (.075, -.005))]; grid(p, rows, T["bagback"], w0, R1, cap1=True, flip=True)
    for ins, z, r in ((-.0005, .010, .0030), (.0035, .092, .0030)): tube(p, [np.array([a, b, z]) for a, b in inset(q, ins - .0005)], r, T["piping"], w0, k=5, closed=True)
    zi = [np.array([a, b, .052]) for a, b in inset(q, -.0045)]; z_ = [v for v in zi if v[1] > .13]; i0 = next(i for i, v in enumerate(zi) if v[1] > .13); z_ = [zi[(i0 + i) % len(zi)] for i in range(len(z_))]
    strip(p, [v + [0, 0, -.009] for v in z_], [v + [0, 0, .009] for v in z_], T["ziptape"], w0, thick=.0015, nrm=[np.array([v[0], (v[1] - .2) * .8, 0]) / np.linalg.norm([v[0], (v[1] - .2) * .8]) for v in z_])
    tube(p, [v * [1.006, 1, 1] for v in z_], .0026, T["zip"], w0, k=5)
    def pull(c, d, n):
        a = np.cross(d, n); strip(p, [c - a * .0045, c - a * .0045 + d * .010], [c + a * .0045, c + a * .0045 + d * .010], T["metal"], w0, thick=.0045, nrm=[n, n]); strip(p, [c - a * .0035 + d * .011 + n * .001, c - a * .0045 + d * .036 + n * .0015], [c + a * .0035 + d * .011 + n * .001, c + a * .0045 + d * .036 + n * .0015], T["strap"], w0, thick=.0022, nrm=[n, n])
    pull(np.array([.010, BH + .003, .052]), np.array([.55, -.12, .83]) / 1.003, np.array([0, 1, .0])); pull(np.array([-.010, BH + .003, .052]), np.array([-.55, -.12, .83]) / 1.003, np.array([0, 1, 0.]))
    for y0, w, h, rt, d, tag, ypull in ((.012, .232, .190, .040, .036, "pocketlow", .10), (.214, .222, .130, .050, .030, "pocketup", .05)):       # two pockets
        r = rrect(w, h, rt, .032 if tag == "pocketlow" else .040, 8) + [0, y0]; zb = .096
        shell(r, [(-.001, zb), (-.0015, zb + d * .55), (.0015, zb + d * .85), (.007, zb + d), (.012, zb + d + .0008)], T[tag], dome=.0035)
        tube(p, [np.array([a, b, zb + d * .93]) for a, b in inset(r, .0030)], .0026, T["piping"], w0, k=5, closed=True)
        zz = [np.array([a, b, zb + d * .42]) for a, b in inset(r, -.0030)]; tube(p, zz, .0024, T["zip"], w0, k=5, closed=True); pull(np.array([-w / 2 - .0035, y0 + h * .52, zb + d * .42]), np.array([-.05, -1, .02]), np.array([-1., 0, 0]))
    for sx in (1, -1):                                                          # stretchy side pockets
        ys = np.linspace(.012, .165, 7); rows = []
        for y in ys:
            b = .010 * math.sin(math.pi * min(1, (y - .0) / .19)) + .003; hx = lerp(y, [0, .02, .04, .4], [BW / 2 - .022, BW / 2 - .005, BW / 2, BW / 2]); rows.append([np.array([sx * (hx + e), y, z]) for z, e in ((.008, .001), (.022, b), (.045, b + .004), (.068, b + .003), (.088, .002))])
        grid(p, rows, T["mesh"], w0, R1, close=False, flip=sx > 0); tube(p, [v + np.array([0, .001, 0]) for v in rows[-1]], .0036, T["piping"], w0, k=6)
    hpts = curve([(-.030, BH - .012, .006), (-.027, BH + .030, .000), (0, BH + .045, -.002), (.027, BH + .030, .000), (.030, BH - .012, .006)], 13); strip(p, hpts + [0, 0, -.011], hpts + [0, 0, .013], T["strap"], w0, thick=.0055, nrm=[np.array([v[0], v[1] - BH + .02, 0]) / np.linalg.norm([v[0], v[1] - BH + .02]) for v in hpts])
    return p


# ================================================================= hair and beard
def lock(p, pts, w, h, tag, wt, col, n=9, k=5, out=None, tip=.10, twist=0.0, blunt=.75):
    """a flattened, tapering strand clump along pts; out(q) = outside direction"""
    c = curve(pts, n); d = np.gradient(c, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9); rows = []; o = []
    for i in range(n):
        t = i / (n - 1); u = np.asarray(out(c[i]), float); u = u - d[i] * (u @ d[i]); u /= max(np.linalg.norm(u), 1e-6); s = np.cross(d[i], u)
        if twist: a = twist * t; u, s = u * math.cos(a) + s * math.sin(a), s * math.cos(a) - u * math.sin(a)
        W = w * (.55 + .45 * min(1, t / .22)) * (1 - (1 - tip) * max(0, (t - .30) / .70) ** (1 / blunt)); H = h * (.6 + .4 * min(1, t / .2)) * (1 - .85 * max(0, (t - .35) / .65) ** 1.3)
        cs = ((-1, -.10), (-.55, .62), (.05, 1), (.6, .55), (1, -.10), (0, -.55)) if k == 6 else ((-1, -.05), (-.35, .85), (.45, .75), (1, -.05), (0, -.5))
        rows.append([c[i] + s * W * a + u * H * b for a, b in cs]); o.append([np.array([col + .5 + .46 * a, t, b]) for a, b in cs])
    m = len(p.o); wts = np.array([wt(c[i], i / (n - 1)) for i in range(n)]); grid(p, rows, tag, wts, R1, cap1=True, flip=False)
    for i in range(n):
        for j in range(k): p.o[m + i * k + j] = o[i][j]


def cards(p, pts, dirs, nrm, L, W, tag, wts, cols, curl, seg=2, rng=None, root=.0, taper=.15):
    """alpha strand cards lying on a surface; returns the index of the root point for every vertex"""
    own = []
    for i, (q, d, n) in enumerate(zip(pts, dirs, nrm)):
        d = d - n * (d @ n); d /= max(np.linalg.norm(d), 1e-9); s = np.cross(d, n); V, O = [], []
        for j in range(seg + 1):
            t = j / seg; c = q - n * root + d * L[i] * t + n * L[i] * curl[i] * t ** 1.6
            for a in (-1, 1): V.append(c + s * W[i] * a * .5 * (1 - taper * t)); O.append(np.array([cols[i] + .5 + .5 * a, t, 0]))
        F = [[2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2] for j in range(seg)]; p.add(V, F, [[(0, 0)] * 4] * seg, tag, wts[i], o=O); own += [i] * len(V)
    return np.array(own)


def build(c):
    import hair
    T, BI, HEAD, TAIL, S, F, G, WM = [c[k] for k in ("T", "BI", "HEAD", "TAIL", "S", "F", "G", "WM")]; nb = len(c["BN"]); out = []
    B = lambda **k: (lambda w: (w.__setitem__([BI[n] for n in k], list(k.values())), w)[1])(np.zeros(nb))
    # shoes on the feet
    sh = Part(nb); s0 = shoe(T, nb, np.zeros(nb)); bf = np.unique(F[G == "body"])
    for s, sx in (("l", 1), ("r", -1)):
        ft = S[bf][(S[bf][:, 0] * sx > 0) & (S[bf][:, 2] < .055 + c["SOLE"])]; an = HEAD["foot_" + s]; bl = HEAD["ball_" + s]; d = (TAIL["ball_" + s] - an) * [1, 1, 0]; d /= np.linalg.norm(d); a = np.array([-d[1], d[0], 0]) * 1.0; a = a * np.sign(a[0]) * sx; y = (ft - an) @ d; xx = (ft - an) @ a; fl = y.max() - y.min(); mid = (y.max() + y.min()) / 2
        org = an * [1, 1, 0] + d * (mid - SL / 2 - .002) + a * ((xx.max() + xx.min()) / 2 + .003); by = float((bl - org) @ d); print("FOOT", s, "length %.3f ball at %.3f of %.3f" % (fl, by, SL))
        p = Part(nb); p.v = [org + a * v[0] + d * v[1] + np.array([0, 0, v[2]]) for v in s0.v]; p.o = list(s0.o); p.t = list(s0.t); p.u = list(s0.u); mir = np.cross(a, d)[2] < 0
        p.f = [f[::-1] if mir else list(f) for f in s0.f]; p.w = [(lambda k: B(**{"foot_" + s: 1 - k, "ball_" + s: k}))(float(ss(by - .022, by + .022, v[1]))) for v in s0.v]; sh.join(p)
    out.append(c["make"]("Shoes", sh.v, sh.f, sh.u, sh.t, sh.o, np.array(sh.w)))
    # hair first, so the band can rest on it
    hd = hair.build(c, Part, lock, cards, B); out += hd["objs"]
    ear = hd["ear"]; cc = dict(BI=BI, ear=ear[0] + .010, bandtop=hd["top"] - ear[2] + .002, bandx=ear[0] + .0205); ph = phones(T, nb, cc); ph.move(lambda v: v + [0, ear[1], ear[2]]); out.append(c["make"]("Phones", ph.v, ph.f, ph.u, ph.t, ph.o, np.array(ph.w)))
    # backpack against the shirt's back
    sm = c["shirt"].data; tr = BVHTree.FromPolygons([v.co[:] for v in sm.vertices], [tuple(q.vertices) for q in sm.polygons]); vg = {g.index: BI[g.name] for g in c["shirt"].vertex_groups if g.name in BI}
    def sw(q):
        h = tr.find_nearest(Vector(q)); w = np.zeros(nb)
        for i in sm.polygons[h[2]].vertices:
            k = 1 / (1e-4 + (sm.vertices[i].co - h[0]).length)
            for g in sm.vertices[i].groups:
                if g.group in vg: w[vg[g.group]] += g.weight * k
        return w / max(w.sum(), 1e-9)
    ztop = HEAD["clavicle_l"][2] + .012; zb = ztop - BH; yb = max(tr.ray_cast(Vector((x, .6, z)), Vector((0, -1, 0)))[0].y for x in (-.05, 0, .05) for z in (ztop - .08, ztop - .14, ztop - .20)); lean = math.radians(5)
    def place(v): x, y, z = v; y2 = y - BH; return np.array([x, yb + .006 + z * math.cos(lean) + y2 * math.sin(lean) * .4, ztop + y2 * math.cos(lean) - z * math.sin(lean) * .25])
    bp = backpack(T, nb, lambda q: B(prop_backpack=1)); bp.v = [place(v) for v in bp.v]; bp.w = [(lambda k: B(prop_backpack=1 - k, prop_backpack_low=k))(float(ss(.24, .08, o[1]))) for o in bp.o]
    for sx in (1, -1):                                                          # padded straps over the shoulders, webbing back under the arms
        A0 = place((sx * .048, BH - .030, -.004)); A1 = place((sx * .108, .030, .004)); zz = c["NK"][2]
        def hit(o, d): h = tr.ray_cast(Vector(o), Vector(d)); return (np.array(h[0]), np.array(h[1])) if h[0] is not None else None
        path, nrm = [], []; shx = HEAD["clavicle_l"][0]
        xa = lambda t: sx * float(np.interp(t, [0, .25, .5, .8, 1], [.075, .098, .112, .118, .128]))
        cen = np.array([0, -.005, zz - .17]); 
        for t in np.linspace(0, 1, 26):                                         # sweep round the shoulder in the side plane, from behind to the front ribs
            a = math.radians(np.interp(t, [0, .45, 1], [62, 118, 212])); x = xa(t); dr = np.array([0, math.cos(a), math.sin(a)]); h = hit(np.array([x, 0, zz - .17]) + dr * .5, -dr)
            if h: path.append(h[0]); nrm.append(h[1] if h[1] @ dr > 0 else -h[1])
        path, nrm = np.array(path), np.array(nrm)
        for _ in range(6): path[1:-1] = .25 * path[:-2] + .5 * path[1:-1] + .25 * path[2:]; nrm[1:-1] = .25 * nrm[:-2] + .5 * nrm[1:-1] + .25 * nrm[2:]
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True); path = path + nrm * .0085; path = np.vstack([A0, path]); nrm = np.vstack([nrm[0], nrm]); L_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        d = np.gradient(path, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); sd = np.cross(d, nrm); sd /= np.linalg.norm(sd, axis=1, keepdims=True); hw = np.interp(L_ / L_[-1], [0, .1, .75, 1], [.022, .029, .028, .022])[:, None]
        W_ = np.array([(lambda k, q: B(prop_backpack=1) * (1 - k) + sw(q) * k)(float(ss(.0, .16, l / L_[-1])), q) for q, l in zip(path, L_)]); strip(bp, path - sd * hw, path + sd * hw, T["strap"], np.repeat(W_, 8, 0), thick=.011, nrm=nrm, o=lambda i, u, h: (u, L_[i], h))
        # webbing from the front strap, round the ribs, to the lower corner of the bag
        e = path[-1]; q = [e + d[-1] * -.02 + nrm[-1] * .004]
        for ang in (20, 45, 70, 95, 120): t = math.radians(ang); dr = np.array([sx * math.sin(t), -math.cos(t), 0]); z = e[2] - .020 - .075 * (ang / 120); h = hit(np.array([sx * .02, 0, z]) + dr * .5, -dr); q.append(h[0] + dr * .005 if h else q[-1])
        q = [q[0]] + [x for x in q[1:] if x[1] > e[1] + .012] + [A1]; q = curve(q, 18); cn = np.array([[x[0] - sx * .02, x[1] - .0, 0] for x in q]); cn /= np.linalg.norm(cn, axis=1, keepdims=True); dd = np.gradient(q, axis=0); dd /= np.linalg.norm(dd, axis=1, keepdims=True); cn = cn - dd * (cn * dd).sum(1, keepdims=True); cn /= np.linalg.norm(cn, axis=1, keepdims=True); s2 = np.cross(dd, cn)
        W2 = np.array([(lambda k, x: sw(x) * (1 - k) + B(prop_backpack_low=1) * k)(float(ss(.5, 1, i / 17)), x) for i, x in enumerate(q)]); l2 = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; strip(bp, q - s2 * .0125, q + s2 * .0125, T["web"], np.repeat(W2, 8, 0), thick=.003, nrm=cn, o=lambda i, u, h: (u, l2[i], h))
        b = q[0] + cn[0] * .004                                                 # ladder buckle
        for a_, l_ in ((-.010, .019), (0, .019), (.010, .019)): tube(bp, [b + dd[0] * a_ - s2[0] * l_, b + dd[0] * a_ + s2[0] * l_], .0026, T["buckle"], W2[0], k=5)
        for s_ in (-1, 1): tube(bp, [b + s2[0] * s_ * .0175 - dd[0] * .012, b + s2[0] * s_ * .0175 + dd[0] * .012], .0030, T["buckle"], W2[0], k=5)
        tail = [b, b + cn[0] * .004 + [0, 0, -.03], b + cn[0] * .003 + [0, 0, -.085]]; tl = curve(tail, 6); strip(bp, tl - s2[0] * .0125, tl + s2[0] * .0125, T["web"], W2[0], thick=.0026, nrm=[cn[0]] * 6, o=lambda i, u, h: (u, i * .017, h))
    out.append(c["make"]("Backpack", bp.v, bp.f, bp.u, bp.t, bp.o, np.array(bp.w)))
    if c["CAT"] is not None:
        import cat
        out += cat.build(c, Part, cards)
    return out

"""Beat-up canvas sneakers, lofted from the sole outline up to the ankle opening; the left one has its toe worn through and the bare toes stick out."""
import math
import numpy as np
import mesh as M
from base import HEAD, BI, BN, ss
from mesh import A3, unit

NC = 36
def outline(a, w=1.):
    """Sole edge for angle a (0 = toe, +90 = his left): local (x, forward), forward measured from the ankle."""
    s, c = math.sin(a), math.cos(a); f = .218 * abs(c) ** .80 * (1 if c > 0 else 0) - (.074 * abs(c) ** .75 if c <= 0 else 0); x = math.copysign(abs(s) ** .72, s) * float(np.interp(f, [-.074, -.03, .04, .12, .17, .218], [.036, .0385, .0410, .0545, .0540, .044])); return x * w, f


def shoe(p, side, T, R):
    sx = 1 if side == "l" else -1; O = A3(HEAD["foot_l"][0] + .003, HEAD["foot_l"][1], 0) * A3(sx, 1, 1); wf, wb = np.zeros(len(BN)), np.zeros(len(BN)); wf[BI["foot_" + side]] = 1; wb[BI["ball_" + side]] = 1; bf = -(HEAD["ball_l"][1] - HEAD["foot_l"][1])
    W = lambda V: wf[None] * (1 - ss(bf - .030, bf + .028, O[1] - V[:, 1]))[:, None] + wb[None] * ss(bf - .030, bf + .028, O[1] - V[:, 1])[:, None]; L = lambda x, f, z: O + A3(x * sx, -f, z)
    A = np.linspace(-math.pi, math.pi, NC + 1)[:-1]; tr = lambda f: .010 * ss(.13, .225, f)      # toe spring
    def ring(k, z): return [L(*(lambda q: (q[0] * k, q[1] * (k if q[1] > 0 else k), z + tr(q[1])))(outline(a))) for a in A]
    fl = side == "r"; M.grid(p, [ring(.93, .001), ring(1.0, .004), ring(1.015, .014), ring(1.0, .0165), ring(1.012, .019), ring(1.005, .036), ring(.965, .0375), ring(.93, .030)], T["shoe_sole"], W, R["sole"], close=True, cap0=True, flip=fl, vs=[0, .12, .35, .42, .5, .92, .98, 1]); M.grid(p, [ring(.945, .029), ring(.5, .0285), ring(.1, .0285)], T["shoe_in"], W, R["shoe_in"], close=True, cap1=True, flip=fl)
    lv = np.array([0, .06, .14, .22, .30, .38, .46, .55, .64, .73, .82, .91, 1.]); P = np.zeros((len(lv), NC, 3))      # the upper: from the sole edge up and over to the ankle
    for j, a in enumerate(A):
        x0, f0 = outline(a); x0, f0 = x0 * .955, f0 * .962; ce, se = math.cos(a), math.sin(a); x1, f1 = .0375 * se, (.050 * ce if ce > 0 else .052 * ce); z1 = .128 + .010 * (ce < 0) * abs(ce) ** 2 - .010 * abs(se) ** 3; fr = max(0, ce) ** .9
        for i, v in enumerate(lv):
            h = v; bx = 1 - (1 - h) ** (1 + 0 * fr); rise = .034 * math.sin(min(1, h / .42) * math.pi / 2) if f0 > .05 else 0      # toe box stands up first
            if f0 > .02: g = ss(0, 1, min(1, f0 / .10)); zc = .034 + (rise * g + (z1 - .034 - .034 * g) * (h ** (1 + .55 * g))) ; k = h ** (1 + .85 * g)
            else: zc = .034 + (z1 - .034) * h; k = h ** 1.25
            x = x0 + (x1 - x0) * k; f = f0 + (f1 - f0) * k; bul = .004 * math.sin(math.pi * min(1, h * 1.3)); P[i, j] = L(x + bul * se, f + bul * ce * (ce < 0), zc + tr(f) * (1 - h))
    hole = (lambda i, j: False) if side == "r" else (lambda i, j: 0 <= i < 6 and abs(A[j] + math.pi / NC) < [.62, .78, .80, .74, .62, .42][i]); us = np.linspace(0, 1, NC + 1); vs = lv * .96
    if side == "l":      # torn edge: pull it about so it is not a clean arch, and let it curl up
        rg = np.random.default_rng(4)
        for i in range(8):
            for j in range(NC):
                nb = [hole(a_, b_ % NC) for a_ in (i - 1, i) for b_ in (j - 1, j)]
                if any(nb) and not all(nb): P[i, j] += L(rg.uniform(-.003, .003), rg.uniform(-.004, .003), rg.uniform(-.001, .005)) - O
    X = np.concatenate([P, (P[-1] * .93 + P[-1].mean(0) * .07 + A3(0, 0, -.001))[None], (P[-3] * .90 + P[-3].mean(0) * .10)[None]]); M.grid(p, X, T["shoe"], W, R["shoe_" + side], close=True, flip=fl, us=us, vs=np.concatenate([vs, [.98, 1]]), skip=hole)
    if side == "l": c_ = P.mean(1, keepdims=True); I = P[:8] - (P[:8] - c_[:8]) * .035 - A3(0, 0, .0012); M.grid(p, I, T["shoe_in"], W, R["shoe_in"], close=True, flip=not fl, skip=hole)
    top = lambda f: None; j0 = NC // 2; spine = P[:, j0]; c0 = spine[::-1]; nup = lambda f: unit(A3(0, -.55, 1))      # tongue, label, laces along the top of the foot
    at = lambda f: np.array([np.interp(f, (O[1] - c0[:, 1]), c0[:, k]) for k in range(3)]); base = [at(f) + A3(0, -.001, .0035) for f in (.088, .078, .070, .062)]; up = base[-1]; tg = [*base, up + A3(0, .010, .022), up + A3(0, .012, .044), up + A3(0, .004, .060)]; C = M.curve(tg, 10); Nn = [unit(np.cross(A3(sx, 0, 0) * sx, C[min(i + 1, 9)] - C[max(i - 1, 0)])) for i in range(10)]; Nn = [n if n[1] < .2 else -n for n in Nn]
    M.strap(p, C, Nn, lambda t: .021 + .009 * ss(.4, .9, t) - .006 * ss(.93, 1, t), .0035, T["tongue_s"], W, R["tongue"]); ST = [(f, .0195 + .004 * i / 4) for i, f in enumerate((.120, .106, .092, .078, .064))]
    def ey(f, x): j = j0 + x / .040 * NC * .23; j1 = int(math.floor(j)); q = P[:, j1 % NC] * (1 - (j - j1)) + P[:, (j1 + 1) % NC] * (j - j1); o = np.argsort(O[1] - q[:, 1]); return np.array([np.interp(f, (O[1] - q[:, 1])[o], q[o, k]) for k in range(3)])
    for i, (f, x) in enumerate(ST):
        for s in (1, -1): M.ball(p, ey(f, s * x) + A3(0, -.0006, .0008), .0036, T["metal"], W, R["metal"], n=8, m=4, sc=(1, 1, .45))
        a, b = (f, -x), (f, x); g = ST[i + 1] if i < 4 else None; bar = lambda q0, q1, h: M.tube(p, [ey(q0[0] * (1 - t) + q1[0] * t, q0[1] * (1 - t) + q1[1] * t) + A3(0, -.0012, .0012 + (h if .1 < t < .9 else 0)) for t in (0, .2, .5, .8, 1)], .0027, T["lace"], W, R["lace"], k=6, n=8, sq=(1.35, .7))
        if g: bar(a, (g[0], g[1]), .0022); bar(b, (g[0], -g[1]), .0050)
        else: bar(a, b, .0045)
    k = at(.060) + A3(0, -.008, .0125); M.ball(p, k, .0052, T["lace"], W, R["lace"], n=8, m=5, sc=(1.2, .9, .9))
    for s in (1, -1): M.tube(p, [k, k + A3(s * .016, -.006, .010), k + A3(s * .036, -.012, .003), k + A3(s * .034, -.020, -.014), k + A3(s * .015, -.012, -.006), k], .0026, T["lace"], W, R["lace"], k=6, n=18, sq=(1.3, .75)); M.tube(p, [k, k + A3(s * .010, -.014, -.002), k + A3(s * .022, -.026, -.014), k + A3(s * .024, -.030, -.028)], .0026, T["lace"], W, R["lace"], k=6, n=9, sq=(1.3, .75))
    return P

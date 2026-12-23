"""The clothes: thin fur coat (body, sleeves, one collar-and-lapel strip, patch pockets, buttons, elbow patches, fur cards), open flannel, tee, jeans.
Everything is lofted round the shaped body, so it fits whatever shape.py makes. th = angle round the trunk: 0 front, +90 his left, 180 back."""
import math
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import base as B, mesh as M
from base import S, F, G, WM, BI, BN, HEAD, ss
from mesh import A3, unit

rng = np.random.default_rng(77); NB = len(BN); SH = 1.28      # above SH the rows tilt up towards the neck
ARMB = [BI[n] for n in BN if n.startswith(("upperarm", "lowerarm", "forearm", "hand", "thumb", "index", "middle", "ring", "pinky"))]
bodyF = F[G == "body"]; armw = WM[:, ARMB].sum(1); headw = WM[:, [BI[n] for n in ("head", "jaw")]].sum(1)
FULL = M.Skin(S, bodyF, WM); TF = bodyF[(armw[bodyF].max(1) < .30) & (headw[bodyF].max(1) < .5)]; TRUNK = M.Skin(S, TF, WM)


def _hull():
    """The trunk without arms, its armholes closed by balls at the shoulders."""
    V = [tuple(v) for v in S]; T = [tuple(map(int, t)) for t in TRUNK.T]
    for s in "lr":
        for k, r in ((0, .060), (.16, .054)):
            c = HEAD["upperarm_" + s] * (1 - k) + HEAD["lowerarm_" + s] * k; q = M.Part("x", 1); M.ball(q, c, r, 0, np.ones(1), n=16, m=10); n0 = len(V); V += [tuple(v) for v in q.V[0]]; T += [tuple(n0 + i for i in f) for f in q.F]
    return BVHTree.FromPolygons(V, T)


HULL = _hull(); yc = lambda z: float(np.interp(z, [.6, .95, 1.2, 1.5], [-.012, -.018, -.036, -.045])); PHM = lambda th: math.radians(61 + 8 * abs(math.sin(th)) + 4 * (math.cos(th) < 0) * abs(math.cos(th)))


def ray(th, z, ph):
    o = A3(0, yc(z), z); d = A3(math.sin(th) * math.cos(ph), -math.cos(th) * math.cos(ph), math.sin(ph)); h = HULL.ray_cast(Vector(o + d * .7), Vector(-d))[0]; return o, d, (.12 if h is None else float((np.array(h) - o) @ d))


def smooth(X, k, wrap=False, keep=None):
    for _ in range(k):
        Y = np.pad(X, ((1, 1), (1, 1)) + ((0, 0),) * (X.ndim - 2), mode="edge")
        if wrap: Y[:, 0], Y[:, -1] = Y[:, -2], Y[:, 1]
        Z = .5 * X + .125 * (Y[:-2, 1:-1] + Y[2:, 1:-1] + Y[1:-1, :-2] + Y[1:-1, 2:]); X = Z if keep is None else np.where(keep, X, Z)
    return X


def gnormal(P):
    a, b = np.gradient(P, axis=1), np.gradient(P, axis=0); n = np.cross(a, b); return n / np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)


def shell(zs, phs, thf, n, ease, hang=0., sm=6, fold=None):
    """Rows bottom to top: zs = heights up to SH, phs = 0..1 tilts above it. thf(z, ph) -> (th0, th1). ease(th, z, ph) metres off the body. hang: how fast cloth may fall back in below the chest."""
    rows = [(z, 0.) for z in zs] + [(SH, p) for p in phs]; R, O, D, TH, K = [], [], [], [], []
    for z, p in rows:
        a, b = thf(z, p); q = [ray(t, z, p * PHM(t)) for t in np.linspace(a, b, n)]; TH.append(np.linspace(a, b, n)); O.append([x[0] for x in q]); D.append([x[1] for x in q]); R.append([x[2] + ease(t, z, p) for x, t in zip(q, TH[-1])]); K.append([x[2] + .65 * ease(t, z, p) for x, t in zip(q, TH[-1])])
    R, O, D = np.array(R), np.array(O), np.array(D); m = len(zs)
    if hang is not None:
        for i in range(m - 2, -1, -1): R[i] = np.maximum(R[i], R[i + 1] - hang * (zs[i + 1] - zs[i]))
    K = np.array(K)
    for _ in range(3): R = np.maximum(smooth(R, sm), K)
    R = smooth(R, 1); R = R + (0 if fold is None else fold(np.array(TH), np.array([[z + p * .25] * n for z, p in rows]))); return O + D * R[..., None], np.array(TH)


def trunkw(P, k=5, skirt=False):
    m, n = P.shape[:2]; W = TRUNK.w(P.reshape(-1, 3)).reshape(m, n, -1); W = smooth(W, k)
    if skirt:
        pz = HEAD["pelvis"][2]; t = ss(pz + .02, .68, P[..., 2]); x, y = P[..., 0], P[..., 1] - yc(.8); l = ss(-.04, .12, x) * ss(.12, -.02, y); r = ss(.04, -.12, x) * ss(.12, -.02, y); b = np.maximum(.04, ss(-.02, .11, y)); q = l + r + b; t2 = ss(.35, .95, t); C = np.zeros_like(W)
        for nme, w in (("l", l), ("r", r), ("b", b)): C[..., BI["coat_%s_1" % nme]] = w / q * (1 - t2); C[..., BI["coat_%s_2" % nme]] = w / q * t2
        W = W * (1 - .88 * t)[..., None] + C * (.88 * t)[..., None]
    return W / np.maximum(W.sum(2, keepdims=True), 1e-9)


# --------------------------------------------------------------- coat
HEM = .705
edge_x = lambda z: float(np.interp(z, [HEM, .85, .98, 1.10, 1.24, 1.36, 1.45], [.112, .104, .096, .090, .086, .079, .066]))
def _th0(z, p):
    zz = z if p == 0 else SH + .17 * p; t = .6
    for _ in range(6): r = ray(t, z, p * PHM(t))[2] * math.cos(p * PHM(t)) + .03; t = math.asin(min(.95, edge_x(zz) / r))
    return t
def coat_fold(TH, Z):
    k = ss(1.10, .72, Z); return k * (.0085 * np.sin(TH * 5 + 1.3 + 2 * Z) + .0055 * np.sin(TH * 9 + .4)) + .0035 * np.sin(Z * 55 + 3 * np.sin(TH * 2)) * np.exp(-((Z - 1.0) / .09) ** 2) + .003 * np.sin(Z * 46 + TH * 4) * np.exp(-((Z - 1.27) / .06) ** 2) * np.abs(np.sin(TH))


def arm_path(s, t0, n, t1=.985):
    a, b, c = [HEAD[k + s] for k in ("upperarm_", "lowerarm_", "hand_")]; L1, L2 = np.linalg.norm(b - a), np.linalg.norm(c - b); L = L1 + L2; ts = np.linspace(t0, t1, n) * L; P = []
    inw = unit(A3(0, a[1] - .01, a[2] - .045) - a); f = lambda q: a + inw * -q if q < 0 else (a + (b - a) * q / L1 if q < L1 else b + (c - b) * (q - L1) / L2)
    for t in ts: P.append(np.mean([f(t + d) for d in np.linspace(-.05, .05, 9)], 0))
    return np.array(P), ts / L, L1 / L


def armring(c, d, up, n):
    a = unit(up - d * (up @ d)); b = np.cross(d, a); return [a * math.cos(q) + b * math.sin(q) for q in np.linspace(0, 2 * math.pi, n, endpoint=False)]


def sleeve(s, n=22, m=26):
    """Rings from inside the shoulder to the cuff; column 0 runs along the top of the arm."""
    C, ts, te = arm_path(s, -.10, m, .955); T = M.tangents(C); up = A3(0, 0, 1.) + A3(.25 if s == "l" else -.25, 0, 0); P = np.zeros((m, n, 3))
    for i, (c, d, t) in enumerate(zip(C, T, ts)):
        rmin = np.interp(t, [-.10, 0, .10, .3, .48, .56, .8, .93, .955], [.036, .054, .0610, .061, .061, .062, .057, .060, .0595])
        for j, e in enumerate(armring(c, d, up, n)):
            h, _, _ = FULL.ray(c + e * .2, -e); r = 0 if h is None or t < .12 else min(float((h - c) @ e), .08); q = 2 * math.pi * j / n
            r = max(rmin, r + .012) * (1 - .34 * max(0, math.cos(q)) * ss(.26, -.02, t)); bend = np.exp(-((t - te) / .055) ** 2); r += .0055 * bend * math.sin((t - te) * 150) * (.4 + .6 * abs(math.sin(q / 2 + .4))) + .0035 * math.sin(t * 60 + 2 * math.sin(q)) * ss(.60, .80, t) * ss(.97, .88, t) + .003 * math.sin(t * 46 + q * 2) * ss(.08, .2, t) * ss(.45, .3, t); P[i, j] = c + e * r
    return slope(smooth(P, 1, wrap=True)), ts, C, T


def side_w(P): W = FULL.w(P); W[:, [BI[n] for n in BN if n.startswith(("thumb", "index", "middle", "ring", "pinky"))]] = 0; return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


def slope(P):
    """A shoulder that falls away evenly from the collar to the sleeve."""
    P = P.copy(); top = 1.472 - .80 * np.maximum(np.abs(P[..., 0]) - .145, 0); d = P[..., 2] - top; P[..., 2] = np.where(np.abs(P[..., 0]) > .12, P[..., 2] - (d + np.sqrt(d * d + 1e-4)) / 2, P[..., 2]); return P


def coat(p, T, R):
    """R = atlas rectangles. Returns the furry surfaces for the cards and a BVH of the outside for whatever lies on the coat."""
    zs = np.concatenate([np.linspace(HEM, 1.0, 13), np.linspace(1.0, SH, 12)[1:]]); phs = np.linspace(0, 1, 13)[1:]; n = 66
    def ease(t, z, p): f = abs(math.cos(t / 2)); return float(np.interp(z, [HEM, .82, .95, 1.1, 1.28], [.064, .058, .046, .036, .027])) * (1 - .62 * p) + (.007 * max(0, math.cos(t)) if p == 0 else .004 * (1 - p))
    P, TH = shell(zs, phs, lambda z, p: (_th0(z, p), 2 * math.pi - _th0(z, p)), n, ease, hang=.05, sm=7, fold=coat_fold); P = slope(P); N = gnormal(P); W = trunkw(P, 6, True); m = len(P)
    # turned-in edges: hem and fronts
    inn = lambda k, d: P[:, k] - N[:, k] * d
    def ext(X, off, isw=False):
        a = X[:, 0] if isw else P[:, 0] - N[:, 0] * .010 + unit(A3(0, .4, 0)) * 0; c = X[:, 3] if isw else inn(3, .013); d = X[:, -1] if isw else P[:, -1] - N[:, -1] * .010; e = X[:, -4] if isw else inn(-4, .013); return np.concatenate([c[:, None], a[:, None], X, d[:, None], e[:, None]], 1)
    Q, WQ = ext(P, 0), ext(W, 0, True); lo = Q[0] - np.concatenate([N[:1, :1], N[:1, :1], N[:1], N[:1, -1:], N[:1, -1:]], 1)[0] * .012; up = lo * 1; up[:, 2] += .045; Q = np.concatenate([up[None], lo[None], Q]); WQ = np.concatenate([WQ[:1], WQ[:1], WQ])
    us = np.concatenate([[0, .012], np.linspace(.02, .98, n), [.988, 1]]); vs = np.concatenate([[0, .012], np.linspace(.02, 1, m)]); M.grid(p, Q, T["coat"], WQ.reshape(-1, NB), R["coat_body"], us=us, vs=vs)
    tri = lambda X, wrap=False: np.concatenate([np.stack([X[:-1, :-1], X[:-1, 1:], X[1:, 1:]], 2).reshape(-1, 3, 3), np.stack([X[:-1, :-1], X[1:, 1:], X[1:, :-1]], 2).reshape(-1, 3, 3)])
    TR = tri(P); BV = BVHTree.FromPolygons([tuple(v) for v in TR.reshape(-1, 3)], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(TR))]); fur = [dict(P=P, N=N, W=W, flow="down", kind="body")]
    def on(q, off=0.): h, nn, _, _ = BV.find_nearest(Vector(q)); nn = np.array(nn); return np.array(h) + nn * off, nn
    # sleeves
    for s, r in (("l", R["sleeve_l"]), ("r", R["sleeve_r"])):
        P2, ts, C, Tn = sleeve(s); k = P2.shape[1]; NN = np.array([[unit(P2[i, j] - C[i]) for j in range(k)] for i in range(len(P2))]); W2 = side_w(P2.reshape(-1, 3)).reshape(P2.shape[:2] + (NB,)); W2 = smooth(W2, 9, wrap=True); W2 /= W2.sum(2, keepdims=True)
        e1 = P2[-1] - NN[-1] * .010 + Tn[-1] * .004; e2 = P2[-4] - NN[-4] * .013; X = np.concatenate([P2, e1[None], e2[None]]); WX = np.concatenate([W2, W2[-1:], W2[-4:-3]]); M.grid(p, X, T["coat"], WX.reshape(-1, NB), r, close=True, vs=np.concatenate([np.linspace(0, .97, len(P2)), [.985, 1]]))
        fur.append(dict(P=np.concatenate([P2, P2[:, :1]], 1), N=np.concatenate([NN, NN[:, :1]], 1), W=np.concatenate([W2, W2[:, :1]], 1), flow="along", kind="sleeve", ts=ts))
    # collar and lapels: one strip along the front edge, round the neck and down the other side, with a notch
    ei = [i for i in range(m) if P[i, 0, 2] > 1.095]; path = np.concatenate([P[ei, 0], P[-1, 1:-1], P[ei[::-1], -1]]); pn = np.concatenate([N[ei, 0], N[-1, 1:-1], N[ei[::-1], -1]]); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]); tot = L[-1]; half = tot / 2
    zf = np.interp(np.linspace(0, half, 200), L, path[:, 2]); sn = float(np.interp(1.375, zf[:np.argmax(zf)], np.linspace(0, half, 200)[:np.argmax(zf)]))      # notch height
    dq = np.array([-.010, 0, .10, .3, .55, .8, .96, 1.0, .985]); of = np.array([-.012, .010, .020, .019, .017, .017, .015, .008, -.002]); at = lambda X, q: np.array([np.interp(q, L, X[:, k]) for k in range(3)]); cols = []
    def panel(qs, wf, tilt, lift, rect, ctrl=None):
        """Rows across the strip at path lengths qs; wf(f) width, tilt(f) how far the row leans up (+) or down."""
        G_ = []
        def ends(q): c = at(path, q); tg = unit(at(path, q + .02) - at(path, q - .02)); nn = unit(at(pn, q)); f = min(q, tot - q) / sn; return c, c + unit(unit(np.cross(tg, nn)) + A3(0, 0, 1) * tilt(f)) * wf(f)
        if ctrl is not None: cv = np.array([ends(q)[1] for q in ctrl]); dense = M.curve(cv, 200); L2 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))]); k_ = [int(np.argmin(np.linalg.norm(dense - v, axis=1))) for v in cv]; outer = lambda q: np.array([np.interp(np.interp(q, ctrl, L2[k_]), L2, dense[:, k]) for k in range(3)])
        for q in qs:
            c = at(path, q); tg = unit(at(path, q + .015) - at(path, q - .015)); nn = unit(at(pn, q)); f = min(q, tot - q) / sn; w = wf(f); e = (outer(q) if ctrl is not None else ends(q)[1]) - c; w = np.linalg.norm(e); out = e / w; st = .032 * ss(1.25, 2.4, f); row = []
            for d, o in zip(dq, of):
                x = c + out * (max(d, 0) * w); h, hn = on(x); lay = max(0, float((x - h) @ hn)); y = h + hn * (o + lift * (d > 0) + min(lay, .02) * .5) + A3(0, 0, 1) * st * math.exp(-(max(d, 0) * w / .022) ** 2); row.append(y if d >= 0 else c - nn * .012 - A3(0, 0, .010) * (f > 1.5))
            G_.append(row)
        X = np.array(G_); X[1:-1, 1:] = (X[1:-1, 1:] + smooth(X, 3)[1:-1, 1:]) / 2; X[1:-1, 1:] = smooth(X, 1)[1:-1, 1:]; E0, E1 = X[:1] * 1, X[-1:] * 1      # closed ends
        for E, k in ((E0, 0), (E1, -1)):
            for j in range(E.shape[1]): h, hn = on(E[0, j]); E[0, j] = h - hn * .002
        X = np.concatenate([E0, X, E1]); W_ = trunkw(X, 2); vs = np.linspace(0, 1, len(X)); M.grid(p, X, T["collar"], W_.reshape(-1, NB), rect, turn=True, vs=vs, flip=True); cols.append(X); fur.append(dict(P=X[1:-1, 1:8], N=gnormal(X[1:-1, 1:8]), W=W_[1:-1, 1:8], flow="across", kind="collar", dens=2.6))
    lw = lambda f: float(np.interp(f, [0, .25, .6, .93, 1.0], [.004, .038, .074, .104, .108])); lq = np.concatenate([np.linspace(0, .9, 10), [.96, 1.0]]) * sn; lt = lambda f: .28 * ss(.7, 1.0, f)
    panel(lq, lw, lt, 0, R["lapel_l"]); panel((tot - lq)[::-1], lw, lt, 0, R["lapel_r"]); f0 = 1.02; cq = np.concatenate([[f0, f0 + .05], np.linspace(f0 + .14, half / sn, 16)]) * sn; cq = np.concatenate([cq, (tot - cq)[::-1][1:]])
    panel(cq, lambda f: float(np.interp(f, [f0, f0 + .06, 1.4, 1.9, 2.8], [.082, .084, .094, .086, .076])), lambda f: .62 * ss(1.5, f0, f), .004, R["collar"], ctrl=np.array([f0 * sn, 1.45 * sn, 1.95 * sn, half, tot - 1.95 * sn, tot - 1.45 * sn, tot - f0 * sn]))
    col = cols[2]; return dict(P=P, N=N, W=W, TH=TH, BV=BV, on=on, cols=cols, fur=fur, zs=zs)


# --------------------------------------------------------------- jeans: two tubes and a seat, dropped on the legs by Blender's cloth solver so the folds are real ones
NR, IN0, IN1 = 44, 16, 28      # points round a leg; IN0..IN1 = the inner arc both legs share at the crotch
def _legring(i, m):
    t = i / (m - 1); z = .872 - (.872 - .066) * t; k, a, h = HEAD["calf_l"], HEAD["foot_l"], HEAD["thigh_l"]; zz = [a[2] - .06, a[2], k[2], .80, .872]; c = A3(np.interp(z, zz, [a[0], a[0], k[0], .118, .098]), np.interp(z, zz, [a[1] - .012, a[1] - .008, k[1] + .010, -.022, -.016]), z); r = float(np.interp(z, [.066, .11, .35, .53, .70, .80, .872], [.0615, .0575, .0585, .0635, .076, .089, .097]))
    P = []
    for q in range(NR):
        a_ = 2 * math.pi * q / NR; d = A3(math.cos(a_), math.sin(a_), 0); x = c + d * r * A3(1, 1.02, 1)
        if z < .86: h_, _, _ = FULL.ray(c + d * (.3 if d[0] > -.05 else min(.3, (c[0] - .001) / -d[0])), -d); x = c + d * max(r * (1 if abs(d[0]) < .7 else .97), (0 if h_ is None else min(float((h_ - c) @ d), .15)) + .007)
        P.append(x)
    return np.array(P)


def jeans(p, T, R, collider):
    m, hz = 58, np.linspace(.872, .948, 7); leg = np.array([_legring(i, m) for i in range(m)])
    arc = np.arange(IN0, IN1 + 1); s = np.linspace(-1, 1, len(arc)); top = leg[0].copy(); top[arc] = np.stack([0 * s, -.012 - s * .072 + 0 * s, .838 + .034 * np.abs(s) ** 2.2], 1)
    th = lambda q: math.atan2(q[0], -(q[1] - yc(.9))); out_ = [k % NR for k in range(IN1, IN1 + NR - (IN1 - IN0) + 1)]      # front centre -> outside -> back centre
    for k in out_:
        if k in (IN0, IN1): continue
        t = th(top[k]); o, d, rr = ray(t, .90, 0); top[k, :2] = (o + d * (rr + .012))[:2]
    for i in range(9): f = ss(0, 1, i / 9.); leg[i] = top + (leg[i] - top) * f if i else top; leg[i, :, 2] = (1 - f) * (top[:, 2] - .0142 * i) + f * (.872 - (.806) * i / (m - 1))
    V = [tuple(x) for x in leg.reshape(-1, 3)]; idL = np.arange(m * NR).reshape(m, NR); idR = np.zeros((m, NR), int); n = len(V)
    for i in range(m):
        for k in range(NR):
            if i == 0 and k in arc: idR[i, k] = idL[i, k]
            else: q = leg[i, k]; V.append((-q[0], q[1], q[2])); idR[i, k] = n; n += 1
    hipI = [idL[0, k] for k in out_] + [idR[0, k] for k in out_[::-1][1:-1]]; H = len(hipI); rows = [hipI]; base = np.array([V[i] for i in hipI]); ang = [th(q) for q in base]; ang[0], ang[len(out_) - 1] = 0, math.pi
    for j, z in enumerate(hz[1:]):
        r_ = []
        for i, a in enumerate(ang): o, d, rr = ray(a, z, 0); q = o + d * (rr + .009 - .006 * ss(.905, .93, z)); f = ss(0, 1, (j + 1) / 4); q[:2] = base[i, :2] * (1 - f) + q[:2] * f; r_.append(n); n += 1; V.append(tuple(q))
        rows.append(r_)
    Fc, Uv = [], []; rl, rr_, rh = R["jean_l"], R["jean_r"], R["jean_hip"]; L = lambda r, u, v: (r[0] + (r[1] - r[0]) * u, r[2] + (r[3] - r[2]) * v)
    for ids, rc, mir in ((idL, rl, 0), (idR, rr_, 1)):
        for i in range(m - 1):
            for j in range(NR): k, k2 = (22 + j) % NR, (23 + j) % NR; f = [ids[i, k], ids[i + 1, k], ids[i + 1, k2], ids[i, k2]]; u = [L(rc, j / NR, 1 - i / (m - 1)), L(rc, j / NR, 1 - (i + 1) / (m - 1)), L(rc, (j + 1) / NR, 1 - (i + 1) / (m - 1)), L(rc, (j + 1) / NR, 1 - i / (m - 1))]; Fc.append(f[::-1] if mir else f); Uv.append(u[::-1] if mir else u)
    for j in range(len(rows) - 1):
        for i in range(H): i2 = (i + 1) % H; Fc.append([rows[j][i], rows[j][i2], rows[j + 1][i2], rows[j + 1][i]]); Uv.append([L(rh, i / H, j / 8), L(rh, (i + 1) / H, j / 8), L(rh, (i + 1) / H, (j + 1) / 8), L(rh, i / H, (j + 1) / 8)])
    V = np.array(V); pin = ss(.93, .965, V[:, 2]); V = drape("jeans", V, Fc, pin, collider, grow=.022, frames=40, bend=5); W = FULL.w(V); E = np.array([(f[i], f[(i + 1) % 4]) for f in Fc for i in range(4)])
    for _ in range(4): A = np.zeros_like(W); c = np.zeros(len(V)); np.add.at(A, E[:, 0], W[E[:, 1]]); np.add.at(A, E[:, 1], W[E[:, 0]]); np.add.at(c, E[:, 0], 1); np.add.at(c, E[:, 1], 1); W = .5 * W + .5 * A / c[:, None]
    n_ = np.zeros_like(V); q = np.array([(f[0], f[1], f[2], f[3]) for f in Fc]); fn = np.cross(V[q[:, 2]] - V[q[:, 0]], V[q[:, 3]] - V[q[:, 1]])
    for i in range(4): np.add.at(n_, q[:, i], fn)
    n_ /= np.maximum(np.linalg.norm(n_, axis=1, keepdims=True), 1e-9); near = np.maximum(ss(.075, .02, np.abs(V[:, 2] - .855)) * ss(.09, .05, np.abs(V[:, 0])), .75 * ss(.19, .15, V[:, 2]))
    for _ in range(5): A = np.zeros_like(V); np.add.at(A, E[:, 0], V[E[:, 1]]); np.add.at(A, E[:, 1], V[E[:, 0]]); V = V + (A / c[:, None] - V) * near[:, None] * .6      # soften the crotch seam
    x, y, z = np.abs(V[:, 0]), V[:, 1], V[:, 2]; kn = HEAD["calf_l"]; a = np.arctan2(x - np.interp(z, [.1, .53, .87], [.194, .147, .10]), -(y + .025)); fr = np.cos(a); sd = np.where(V[:, 0] > 0, 0., 1.7)      # what the solver does not make while he stands still: worn-in creases
    d = .0048 * np.sin((z - .50 + .22 * a * .1) * 175 + sd + 1.2 * np.sin(a * 2)) * np.exp(-((z - kn[2] + .045) / .055) ** 2) * (.45 + .55 * np.maximum(0, -fr)) + .0042 * np.sin((z * .8 + x * .9) * 120 + sd) * np.exp(-((z - .80) / .055) ** 2) * ss(.02, .06, x) + .0030 * np.sin((z - .4 * x) * 95 + sd + a) * np.exp(-((z - .27) / .09) ** 2)
    return V + n_ * d[:, None], Fc, Uv, W, idL, idR


def rip(V, F_, U, W, ids, i0, ks, up=.011, dn=.014):
    """Cuts the leg open along ring i0 over columns ks and pulls the lips apart. Returns new V, W and the two lips for the frayed threads."""
    V, W = V.copy(), W.copy(); n = len(V); lo = {}; m = len(ks); add, addw = [], []
    for j, k in enumerate(ks[1:-1]): lo[int(ids[i0, k])] = n + j; add.append(V[ids[i0, k]].copy()); addw.append(W[ids[i0, k]])
    V, W = np.concatenate([V, add]), np.concatenate([W, addw]); below = {int(ids[i0 + 1, k]) for k in ks}
    for f in F_:
        if below & set(f): 
            for i, q in enumerate(f):
                if q in lo and any(g in below for g in f): f[i] = lo[q]
    prof = np.sin(np.linspace(0, math.pi, m)) ** .7; jit = np.random.default_rng(5 + i0 + ks[0]).uniform(-.0025, .0025, (2, m)); A, C_ = [], []
    for j, k in enumerate(ks):
        a = int(ids[i0, k]); b = lo.get(a, a)
        for q, s_, amt in ((a, 1, up), (b, -1, dn)):
            for r_, f_ in ((0, 1.), (1, .55), (2, .25)):
                if r_ == 0: V[q] += [0, -.004 * prof[j], s_ * (amt * prof[j] + jit[int(s_ < 0), j] * (0 < j < m - 1))]
                elif q != a or s_ > 0: V[ids[i0 - s_ * r_, k], 2] += s_ * amt * prof[j] * f_
        A.append(V[a].copy()); C_.append(V[b].copy())
    return V, W, np.array(A), np.array(C_)


# --------------------------------------------------------------- tee and flannel
def under(X):
    """At the shoulders the coat always covers what is below: pull it in, and leave out the faces that lie wholly there, so nothing pokes through."""
    a, k = np.abs(X[..., 0]), ss(1.16, 1.27, X[..., 2]); X[..., 0] -= np.sign(X[..., 0]) * np.maximum(a - .115, 0) * .75 * k; X[..., 2] -= .030 * ss(.095, .175, a) * ss(1.25, 1.32, X[..., 2])
    return lambda i, j: bool(np.abs(X[i:i + 2, j:j + 2, 0]).min() > .112 and X[i:i + 2, j:j + 2, 2].min() > 1.27)


def tee(p, T, R):
    zs = np.linspace(.885, SH, 20); phs = np.linspace(0, .97, 10)[1:]; fold = lambda t, z: .0040 * np.sin(z * 42 + t * 3.5) * np.exp(-((z - .97) / .07) ** 2) + .0028 * np.sin(z * 30 - np.abs(t) * 5 + 1) * np.exp(-((z - 1.10) / .10) ** 2) + .004 * np.sin(t * 9 + 1) * ss(.98, .88, z)
    P, TH = shell(zs, phs, lambda z, q: (-1.45, 1.45), 30, lambda t, z, q: float(np.interp(z, [.885, .97, 1.1, 1.28], [.018, .015, .010, .008])) * (1 - .3 * q), hang=.10, sm=3, fold=fold); W = trunkw(P); lo = P[:1] - gnormal(P)[:1] * .006; up = lo + A3(0, 0, .03); X = np.concatenate([up, lo, P]); WX = np.concatenate([W[:1], W[:1], W])
    M.grid(p, X, T["tee"], WX.reshape(-1, NB), R["tee"], vs=np.concatenate([[0, .01], np.linspace(.02, 1, len(P))]), skip=under(X)); M.tube(p, P[-1] + gnormal(P)[-1] * .001, .0055, T["rib"], trunkw(P[-1:]).reshape(-1, NB).repeat(8, 0), R["rib"], k=8, sq=(1.35, .75)); return P


def flannel(p, T, R, on):
    ex = lambda z: float(np.interp(z, [.82, 1.0, 1.2, 1.40], [.080, .068, .056, .056])); zs = np.linspace(.893, SH, 18); phs = np.linspace(0, .93, 10)[1:]      # ends with the tee: lower down the jeans would come through
    def th0(z, q): t = .4; zz = z if q == 0 else SH + .17 * q; return [t := math.asin(min(.95, ex(zz) / (ray(t, z, q * PHM(t))[2] * math.cos(q * PHM(t)) + .015))) for _ in range(5)][-1]
    out = []
    for s in (1, -1):
        fold = lambda t, z: ss(1.05, .84, z) * (.0065 * np.sin(np.abs(t) * 11 + 2 + s)) + .003 * np.sin(z * 36 + t * 3 + s)
        P, TH = shell(zs, phs, lambda z, q: ((th0(z, q), 1.75) if s > 0 else (-1.75, -th0(z, q))), 14, lambda t, z, q: float(np.interp(z, [.82, .97, 1.1, 1.28], [.038, .026, .018, .0155])) * (1 - .25 * q), hang=.08, sm=3, fold=fold)
        for i in range(P.shape[0]):      # stay inside the coat wherever the coat covers it
            for j in range(P.shape[1]): h, hn = on(P[i, j]); k_ = (j if s > 0 else P.shape[1] - 1 - j); g = float((P[i, j] - h) @ hn); P[i, j] -= hn * max(0, g + .009 + .004 * min(k_, 3) / 3) * (1 if k_ > 1 else .5 * k_)
        N = gnormal(P); W = trunkw(P); e = 0 if s > 0 else -1; i2 = 2 if s > 0 else -3
        a, b = P[:, e] - N[:, e] * .005, P[:, i2] - N[:, i2] * .006; X = np.concatenate([b[:, None], a[:, None], P] if s > 0 else [P, a[:, None], b[:, None]], 1); WX = np.concatenate([W[:, [i2]], W[:, [e]], W] if s > 0 else [W, W[:, [e]], W[:, [i2]]], 1); lo = X[:1] - np.pad(N[:1], ((0, 0), ((2, 0) if s > 0 else (0, 2)), (0, 0)), mode="edge") * .005; X = np.concatenate([lo + A3(0, 0, .02), lo, X]); WX = np.concatenate([WX[:1], WX[:1], WX])
        M.grid(p, X, T["flannel"], WX.reshape(-1, NB), R["flan_l" if s > 0 else "flan_r"], skip=under(X)); out.append((P, N, W))
    P, N, W = out[1]      # buttons down his right front
    for i in (2, 6, 10, 14, 18):
        c = P[i, -1] * .55 + P[i, -2] * .45 + N[i, -1] * .003; X_, Y_, Z_ = M.frame(N[i, -1]); q = np.linspace(0, 2 * math.pi, 9)[:-1]; M.grid(p, [[c + (X_ * math.cos(a) + Y_ * math.sin(a)) * r + Z_ * h for a in q] for r, h in ((.0058, -.002), (.0060, .0012), (.0045, .0024), (.0030, .0012))], T["button"], W[i, -1], R["button"], close=True, cap1=True)
    for s in (1, -1):      # collar leaves: a stand round the neck, folded over, points in front
        q = np.linspace(.30, math.pi, 13); rows = []
        for a in q:
            z = 1.452 + .062 * (1 - math.cos(a)) / 2; ax_ = A3(0, -.050, z); d = A3(math.sin(a) * s, -math.cos(a), 0); h, _, _ = FULL.ray(ax_ + d * .3, -d); r = min(.105, float((h - ax_) @ d)) if h is not None else .07; f = ss(1.3, .30, a); o_ = unit(d * (1 - .55 * f) + A3(s * .30, -.42, 0) * f); c = ax_ + d * (r + .006); st = .024 - .002 * f; wd = .030 + .034 * f; dn = unit(o_ * (.40 + .22 * f) + A3(0, 0, -.80))
            top = c + A3(0, 0, st) + d * .004; tip = top + d * (.003 + .005 * f) + dn * wd; g = top + d * (.004 + .003 * f) + A3(0, 0, .001); rows.append([c - A3(0, 0, .012), c + A3(0, 0, st * .6), top, g, g * .5 + tip * .5 + d * .005, tip, tip - d * .004 + A3(0, 0, .002), g * .5 + tip * .5 - d * .001])
        X = np.array(rows); X[1:-1] = (X[:-2] + 2 * X[1:-1] + X[2:]) / 4; Wc = trunkw(X, 2); M.grid(p, X, T["flannel"], Wc.reshape(-1, NB), R["flan_c"], turn=True, flip=s < 0)
    for s in "lr":      # cuffs under the coat sleeves
        C, ts, te = arm_path(s, .86, 8, 1.012); Tn = M.tangents(C); X = []
        for i, (c, d) in enumerate(zip(C, Tn)):
            row = []
            for e in armring(c, d, A3(0, 0, 1), 16): h, _, _ = FULL.ray(c + e * .15, -e); row.append(c + e * ((.03 if h is None else min(.05, float((h - c) @ e))) + (.0095 if i < 7 else .0085)))
            X.append(row)
        X = smooth(np.array(X), 2, wrap=True); X = np.concatenate([X, X[-1:] * .9 + C[-1] * .1, X[-3:-2] * .88 + C[-3] * .12]); w = side_w(X.reshape(-1, 3)); M.grid(p, X, T["flannel"], w, R["cuff"], close=True)
    return out


def drape(name, V, Fc, pin, collider, grow=0., frames=40, mass=.35, bend=2.2, sew=None):
    sc = bpy.context.scene; me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], [list(map(int, f)) for f in Fc]); o = bpy.data.objects.new(name, me); B.col.objects.link(o); g = o.vertex_groups.new(name="pin")
    for i, w in enumerate(pin):
        if w > 0: g.add([i], float(w), "REPLACE")
    cm = bpy.data.meshes.new("c"); cm.from_pydata([tuple(v) for v in collider[0]], [], [list(map(int, f)) for f in collider[1]]); co = bpy.data.objects.new("c", cm); B.col.objects.link(co); co.modifiers.new("c", "COLLISION"); co.collision.thickness_outer = .003; co.collision.cloth_friction = 12
    md = o.modifiers.new("cl", "CLOTH"); st = md.settings; st.quality = 6; st.mass = mass; st.tension_stiffness = st.compression_stiffness = 25; st.shear_stiffness = 8; st.bending_stiffness = bend; st.vertex_group_mass = "pin"; st.shrink_min = -grow; st.air_damping = 2; md.collision_settings.use_self_collision = False; md.collision_settings.distance_min = .003; md.collision_settings.collision_quality = 3; md.point_cache.frame_start, md.point_cache.frame_end = 1, frames; sc.frame_start, sc.frame_end = 1, frames
    for f in range(1, frames + 1): sc.frame_set(f)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); X = np.zeros(len(V) * 3); e.data.vertices.foreach_get("co", X); X = X.reshape(-1, 3); sc.frame_set(1)
    for q in (o, co): d = q.data; bpy.data.objects.remove(q); bpy.data.meshes.remove(d)
    return X


# --------------------------------------------------------------- what is sewn on the coat, and its fur
def coat_api(I, others):
    """Lookups the props use: on(p), wt(points), hit(x, z) from the front over all layers, round(th, z) from the side, edge_th(z)."""
    P, W = I["P"], I["W"]; m, n = P.shape[:2]; q = np.array([[i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j] for i in range(m - 1) for j in range(n - 1)]); K = M.Skin(P.reshape(-1, 3), q, W.reshape(-1, NB)); V, T = [tuple(v) for v in P.reshape(-1, 3)], [tuple(map(int, t)) for t in K.T]
    for X in others: a, b = X.shape[:2]; n0 = len(V); V += [tuple(v) for v in X.reshape(-1, 3)]; T += [t for i in range(a - 1) for j in range(b - 1) for t in ((n0 + i * b + j, n0 + i * b + j + 1, n0 + (i + 1) * b + j + 1), (n0 + i * b + j, n0 + (i + 1) * b + j + 1, n0 + (i + 1) * b + j))]
    ALL = BVHTree.FromPolygons(V, T); flip = lambda v, d: v if v @ d < 0 else -v
    def cast(bv, o, d, off): h, nn, _, _ = bv.ray_cast(Vector(o), Vector(d)); h, nn = (h, nn) if h is not None else bv.find_nearest(Vector(o + d * .4))[:2]; nn = flip(np.array(nn), d); return np.array(h) + nn * off, nn
    I["wt"] = K.w; I["hit"] = lambda x, z, off=0.: cast(ALL, A3(x, -.6, z), A3(0, 1, 0), off); I["round"] = lambda th, z, off=0.: cast(ALL, A3(0, yc(z), z) + A3(math.sin(th), -math.cos(th), 0) * .6, -A3(math.sin(th), -math.cos(th), 0), off); I["edge_th"] = lambda z: _th0(z, 0); I["coat_round"] = lambda th, z, off=0.: cast(I["BV"], A3(0, yc(z), z) + A3(math.sin(th), -math.cos(th), 0) * .6, -A3(math.sin(th), -math.cos(th), 0), off)
    I["pockets"] = {}
    for k, th, zt, h in (("r", -53, .925, .150), ("l", 45, .915, .150)): c, nn = I["coat_round"](math.radians(th), zt - h / 2); I["pockets"][k] = _fr(c, nn, .061, h)
    c, nn = cast(I["BV"], A3(.138, -.6, 1.205), A3(0, 1, 0), 0); I["pockets"]["chest"] = _fr(c, nn, .043, .092); return I


def _fr(c, nn, hw, h): Y = unit(A3(0, 0, 1) - nn * nn[2]); return dict(c=c, N=nn, Y=Y, X=np.cross(Y, nn), hw=hw, h=h, top=c + Y * h / 2)


def sewn(p, T, R, I):
    on, wt = I["on"], I["wt"]
    for k, bul in (("r", .030), ("l", .016), ("chest", .014)):      # patch pockets with a hem, open at the top
        f = I["pockets"][k]; us, vs = np.linspace(-1, 1, 11), np.linspace(-1, 1, 10); rows = []
        for v in vs:
            row = []
            for u in us: rr = max(0, abs(u) - .72) / .28; vb = -1 + .16 * rr * rr; vv = max(v, vb); q = f["c"] + f["X"] * f["hw"] * u + f["Y"] * f["h"] / 2 * vv; h, nn = on(q); e = min(1, (1 - abs(u)) / .16, (vv + 1.02) / .16); row.append(h + nn * (.0045 * max(0, e) ** .5 + bul * max(0, 1 - u * u) * ss(-1, .9, v) * (1 if e > 0 else 0)) - nn * (.003 if e <= 0 else 0))
            rows.append(row)
        X = np.array(rows); nn = f["N"]; lip = X[-1:] + f["Y"] * .0015 - nn * .007 * (1 - us ** 2)[None, :, None]; inn = lip - f["Y"] * .045 - nn * .003; back = np.array([[on(f["c"] + f["X"] * f["hw"] * u + f["Y"] * (f["h"] / 2 - .045))[0] for u in us]]); Y = np.concatenate([X, lip, inn, back]); w = wt(Y.reshape(-1, 3)); M.grid(p, Y, T["pocket"], w, R["pocket_" + k], vs=np.concatenate([np.linspace(0, .86, 10), [.9, .97, 1]])); I["fur"].append(dict(P=X[:, 1:-1], N=gnormal(X)[:, 1:-1], W=w.reshape(Y.shape[:2] + (NB,))[:len(X), 1:-1], flow="down", kind="pocket", dens=.55))
    X = I["P"]; N = I["N"]; n = X.shape[1]      # buttons down his right front, holes on the left
    for z in (1.095, 1.010, .925, .840): i = int(np.argmin(abs(X[:, 0, 2] - z))); c = X[i, 2] * .5 + X[i, 3] * .5 + N[i, 2] * .017; a, b, d = M.frame(N[i, 2]); M.grid(p, [[c + (a * math.cos(t) + b * math.sin(t)) * r + d * h for t in np.linspace(0, 2 * math.pi, 17)[:-1]] for r, h in ((.0140, -.012), (.0150, .0005), (.0142, .0036), (.0110, .0042), (.0094, .0022))], T["button"], wt(c[None])[0], R["button"], close=True, cap1=True)
    for f in [q for q in I["fur"] if q["kind"] == "sleeve"]:      # suede elbow patches at the back of the elbow
        P2, N2, W2, ts = f["P"], f["N"], f["W"], f["ts"]; te = .56; i0 = int(np.argmin(abs(ts - te))); s = 1 if P2[i0, 0, 0] > 0 else -1; e = int(np.argmax([N2[i0, j] @ unit(A3(s * .25, .93, .25)) for j in range(P2.shape[1] - 1)])); f["patch"] = (i0, e); m, k = P2.shape[0], P2.shape[1] - 1; rows = []
        for v in np.linspace(-1, 1, 9):
            row = []
            for u in np.linspace(-1, 1, 9):
                r = max(abs(u), abs(v)); q = (abs(u) ** 3.2 + abs(v) ** 3.2) ** (1 / 3.2) if r > 0 else 1; s_ = r / q if q > 0 else 1; a, b = i0 + v * s_ * 3.3, e + u * s_ * 3.4; ia, jb = int(math.floor(a)), int(math.floor(b)); fa, fb = a - ia, b - jb; g = lambda A: sum(wv * A[min(max(ia + di, 0), m - 1), (jb + dj) % k] for di, dj, wv in ((0, 0, (1 - fa) * (1 - fb)), (1, 0, fa * (1 - fb)), (0, 1, (1 - fa) * fb), (1, 1, fa * fb))); edge = r > .99; row.append((g(P2) + unit(g(N2)) * (-.002 if edge else .0065 + .001 * (1 - r)), g(W2)))
            rows.append(row)
        M.grid(p, [[q[0] for q in r_] for r_ in rows], T["patch"], np.array([q[1] for r_ in rows for q in r_]), R["patch"], flip=False)


def fur(p, T, surfs, count, avoid, over, tiles=4, seed=5):
    """Little alpha cards that follow the lie of the fur. Their normals are the coat's own, so they shade as one soft surface."""
    rg = np.random.default_rng(seed); C = []
    for si, f in enumerate(surfs):
        P, N, W = f["P"], f["N"], f["W"]; m, n = P.shape[:2]; a = np.linalg.norm(np.cross(P[1:, :-1] - P[:-1, :-1], P[:-1, 1:] - P[:-1, :-1]), axis=2) * f.get("dens", 1.0)
        if f["kind"] == "body": a[:, [0, 1, -2, -1]] *= 1.5; a[:2] *= 1.7
        if f["kind"] == "sleeve": a[-2:] *= 1.8; a[:2] *= .1
        C.append((si, a))
    A = np.concatenate([a.ravel() for _, a in C]); ids = np.concatenate([np.stack([np.full(a.size, s), *[g.ravel() for g in np.meshgrid(range(a.shape[0]), range(a.shape[1]), indexing="ij")]], 1) for s, a in C]); cu = np.cumsum(A) / A.sum(); pick = np.searchsorted(cu, (np.arange(count) + rg.random(count)) / count); nz = lambda q: math.sin(q[0] * 23 + 1) * math.sin(q[2] * 17 + 2) + .6 * math.sin(q[1] * 31 + q[2] * 41)
    for s, i, j in ids[pick]:
        f = surfs[s]; P, N, W = f["P"], f["N"], f["W"]; u, v = rg.random(2); g = lambda X: X[i, j] * (1 - u) * (1 - v) + X[i, j + 1] * u * (1 - v) + X[i + 1, j] * (1 - u) * v + X[i + 1, j + 1] * u * v; q, nn, w = g(P), unit(g(N)), g(W); k = f["kind"]
        if k == "sleeve" and abs(i + v - f["patch"][0]) < 3.3 and abs((j + u - f["patch"][1] + 11) % 22 - 11) < 3.4: continue
        if avoid is not None:
            h = avoid.ray_cast(Vector(q - nn * .002), Vector(nn), .05)[0]
            if h is not None or avoid.find_nearest(Vector(q + nn * .004), .011)[0] is not None: continue
        sh = 0      # nothing grows under the lapels and pockets, and what grows beside them is darker, so their edges read
        if k in ("body", "sleeve"):
            if over.ray_cast(Vector(q - nn * .004), Vector(nn), .05)[0] is not None: continue
            h = over.find_nearest(Vector(q + nn * .008), .030)[3]; sh = 0 if h is None else 1.1 * (1 - h / .030) ** .7
        elif k == "collar": sh = -.75
        d = {"down": P[i, j] - P[i + 1, j], "along": P[min(i + 1, len(P) - 1), j] - P[i, j], "across": P[i, j + 1] - P[i, j]}[f["flow"]]; d = unit(d - nn * (d @ nn)); a = rg.normal(0, .38); d = d * math.cos(a) + np.cross(nn, d) * math.sin(a); r = np.cross(d, nn); L = rg.uniform(.017, .028) * (.66 if k == "pocket" else 1); w2 = rg.uniform(.0075, .0105); lf = rg.uniform(.20, .46) * (np.interp(i, [2, 11], [.35, 1]) if k == "sleeve" else 1.15 if k == "collar" else 1); t = int(np.clip((nz(q) * .5 + .5) * tiles + rg.normal(0, .34) - sh, 0, tiles - 1)); c = rg.integers(0, tiles); x0, x1, y0, y1 = (c + .02) / tiles, (c + .98) / tiles, (t + .02) / tiles, (t + .98) / tiles
        if rg.random() < .5: x0, x1 = x1, x0
        rows = [q - nn * .0025 - d * .004, q + d * L * .98 + nn * L * lf * .80]; V = [b + r * w2 * e * sd for b, e in zip(rows, (1, 1.10)) for sd in (-1, 1)]; vs = (y0, y1); N_ = [unit(nn + d * .25)] * 4
        p.add(V, [[0, 1, 3, 2]], [[(x0, vs[0]), (x1, vs[0]), (x1, vs[1]), (x0, vs[1])]], T["fur"], w, N_)


def threads(p, T, R, A, C_, W, seed):
    """Frayed threads across the ripped knees, thin and pale."""
    rg = np.random.default_rng(seed); n = len(A)
    for _ in range(9):
        i, j = sorted(rg.integers(1, n - 1, 2)); up = rg.random() < .6; a = (A if up else C_)[i]; b = (C_ if up else A)[min(max(i + rg.integers(-1, 2), 1), n - 2)]; f = rg.uniform(.35, 1.02); e = a * (1 - f) + b * f; M.tube(p, [a + A3(0, .001, 0), a * .6 + e * .4 + A3(rg.uniform(-.004, .004), -.004, 0), e + A3(rg.uniform(-.004, .004), -.003, 0)], (.0011, .0006), T["thread"], W, R["thread"], k=4, n=5)

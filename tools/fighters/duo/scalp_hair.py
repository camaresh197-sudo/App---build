"""His hair: see-through cards of fine hairs over the scalp. Way, colour and end of every card are read from the picture (hair_read.py);
they stand out as far as the front and side outlines. A few fringe pieces and stray hairs are laid where the picture shows them."""
import os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import trace as tr

NSEG = 8
FRINGE = [[(1262, 196), (1256, 228), (1236, 258), (1211, 279)], [(1296, 190), (1284, 232), (1262, 260), (1228, 293)], [(1300, 192), (1278, 236), (1252, 264), (1222, 284)], [(1354, 176), (1347, 212), (1330, 246), (1297, 273)],
          [(1206, 200), (1188, 240), (1181, 268), (1178, 293)], [(1190, 204), (1171, 240), (1160, 266), (1156, 280)], [(1366, 180), (1374, 220), (1386, 251), (1399, 283)], [(1376, 180), (1390, 220), (1405, 250), (1413, 279)],
          [(1240, 196), (1214, 236), (1200, 256), (1192, 274)], [(1330, 186), (1306, 222), (1284, 240), (1262, 252)]]      # front-view pixels, root to tip
CORNER = [[(312, 214), (313, 238), (318, 257), (338, 280)], [(318, 205), (322, 230), (334, 254), (358, 272)], [(332, 206), (338, 232), (350, 252), (374, 266)], [(345, 215), (352, 236), (366, 254), (388, 272)], [(338, 200), (346, 226), (360, 248), (384, 264)]]      # the sweep at the forehead corner, side-view pixels
FLICKS = [[(1258, 107), (1235, 100), (1223, 85)], [(1172, 147), (1152, 142), (1140, 130)], [(1360, 146), (1346, 104), (1325, 90), (1295, 88)], [(1358, 146), (1342, 112), (1318, 98), (1285, 97)], [(1360, 146), (1382, 128), (1408, 125), (1432, 148)],
          [(1362, 148), (1390, 135), (1418, 140), (1440, 164)], [(1438, 153), (1455, 173), (1468, 184)], [(1152, 160), (1128, 180), (1110, 190)], [(1240, 112), (1205, 116), (1180, 128)]]      # pieces that leave the outline
FLICKS_SIDE = [[(396, 118), (380, 108), (388, 98), (408, 89)], [(478, 118), (505, 112), (530, 128), (546, 166)], [(470, 124), (500, 118), (522, 134), (538, 172)], [(372, 124), (384, 103), (407, 87)], [(560, 170), (590, 200), (607, 240)]]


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


def edge_px(poly, p):
    """signed distance in pixels to a closed line, positive inside"""
    a = np.asarray(poly, float); e = np.roll(a, -1, 0) - a; w = p[:, None] - a[None]; t = np.clip((w * e).sum(2) / np.maximum((e * e).sum(1), 1e-9), 0, 1); d = np.linalg.norm(w - t[..., None] * e, axis=2).min(1); return np.where(inside(a, p), d, -d)


def front_uv(p): return np.stack([p[:, 0] / tr.PX + tr.CX, (tr.EYE_Z - p[:, 2]) / tr.PX + tr.EYE_PX], 1)
def side_uv(p): return np.stack([(p[:, 1] - tr.Y0) / tr.PX + tr.X0, (tr.EYE_Z - p[:, 2]) / tr.PX + tr.EYE_PX + tr.DY], 1)
def pick(im, uv): return im[np.clip(np.rint(uv[:, 1]).astype(int), 0, im.shape[0] - 1), np.clip(np.rint(uv[:, 0]).astype(int), 0, im.shape[1] - 1)]


def seen(q, n):
    return S_(.28, .70, -n[:, 1]) * (q[:, 1] < -.015), S_(.30, .75, np.abs(n[:, 0])) * (1 - .9 * S_(.35, .70, n[:, 2]) * (q[:, 0] < .015))


SIDE_PX = tr.HAIR_SIDE + tr.HAIRLINE_SIDE[::-1]


EDGE_SOFT = 9      # px the fuzz reaches past the hairline there
EDGE = np.array([(262, 352), (290, 340), (300, 345), (320, 372), (350, 386), (374, 389), (400, 384), (430, 382)], float)      # his hairline at the temple: height, side px


def temple_zone(uv):
    """1 where his side hair is short soft fuzz (between forehead corner, sideburn and ear)"""
    return S_(272, 290, uv[..., 1]) * S_(404, 384, uv[..., 1]) * S_(446, 420, uv[..., 0]) * (uv[..., 0] > 325)


def spaced(R, gap):
    big = float(gap.max()); cell, out = {}, []
    for i, p in enumerate(R):
        g = tuple((p // big).astype(int)); nb = [m for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for m in cell.get((g[0] + dx, g[1] + dy, g[2] + dz), ())]
        if not nb or (np.linalg.norm(R[nb] - p, axis=1) > gap[i]).all(): out.append(i); cell.setdefault(g, []).append(i)
    return np.array(out)


def gain(name, uv, image):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name)
    if not os.path.exists(path): return np.ones((len(uv), 3))
    im = image(path, True); w, h = im.size; return pick(np.array(im.pixels[:], np.float32).reshape(h, w, -1)[::-1, :, :3], uv) * 3 + .2 if "hair" not in name else np.maximum(pick(np.array(im.pixels[:], np.float32).reshape(h, w, -1)[::-1, :, :3], uv) * 3 + .2, .62)      # at the outline the measured gain runs to black


def cap(mesh, material, image, P, V, VN, T, sc, ph):
    """a dark inner layer under the cards, so nobody looks through the hair from the front or back"""
    import bpy
    keep = (sc[T] > .6).all(1); ids, inv = np.unique(T[keep], return_inverse=True); p, n = V[ids], unit(VN[ids]); a = np.where((p[:, 1] < -.075) & (np.abs(p[:, 0]) < .066), -edge_px(tr.FOREHEAD, front_uv(p)), 99); b = np.where((np.abs(p[:, 0]) > .05) | (p[:, 1] > -.03), edge_px(SIDE_PX, side_uv(p)) + 2 * S_(-.03, -.01, p[:, 1]), 99)
    deep = np.minimum(a, b); lo = np.interp(np.abs(p[:, 0]), [.036, .048], [20, 8]) + 8 * temple_zone(side_uv(p)); p = p + n * (envelope(p, n) * (.27 + .26 * S_(.35, .75, n[:, 2]) * S_(20, 60, deep)) * (1 - .45 * S_(.055, .066, np.abs(p[:, 0])) * S_(-.030, -.055, p[:, 1])) * S_(lo, lo + 60, deep) * (1 - .46 * S_(.055, .025, np.linalg.norm(p - np.array([.033, -.054, 1.77]), axis=1))) + .0002)[:, None]; me = bpy.data.meshes.new("cap"); tri = inv.reshape(-1, 3); tri = tri[(deep[tri] > lo[tri]).all(1)]; me.from_pydata(p.tolist(), [], tri.tolist()); o = bpy.data.objects.new("cap", me); bpy.context.collection.objects.link(o)
    m = o.modifiers.new("d", "DECIMATE"); m.ratio = min(1, 2400 / len(tri)); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); q = np.array([v.co[:] for v in e.vertices]); nq = np.array([v.normal[:] for v in e.vertices]); F = [list(f.vertices) for f in e.polygons]; bpy.data.objects.remove(o)
    wf, ws = S_(.28, .70, -nq[:, 1]) * (q[:, 1] < -.015), S_(.3, .75, np.abs(nq[:, 0])); col = (pick(ph["col"], front_uv(q)) * wf[:, None] + pick(ph["col"], side_uv(q)) * ws[:, None] + ph["dark"] * .25) / (wf + ws + .25)[:, None]; col = .6 * col + .4 * ph["dark"]
    print("HAIR cap triangles", sum(len(f) - 2 for f in F)); az = np.arctan2(q[:, 0] - .033, -(q[:, 1] + .054)) / (2 * np.pi); run = (np.hypot(q[:, 0] - .033, q[:, 1] + .054) + (1.79 - q[:, 2])) / .10; UV = []
    for t_ in F: u = az[t_].copy(); u[u < u.max() - .5] += 1; UV += [[a_ * 7, run[i]] for a_, i in zip(u, t_)]
    mesh("cap", q, F, UV, material("cap", image(P("hair_under")), rough=.9, spec=.0, vcol=True, glow=.22), normals=nq, tone=col * (1.35 + 2.95 * S_(.055, .066, np.abs(q[:, 0])) * S_(-.015, -.045, q[:, 1]))[:, None])


def build(mesh, material, image, P, V, VN, T, f, tones):
    rng = np.random.default_rng(7); bvh = BVHTree.FromPolygons(V.tolist(), T.tolist()); sc = f["scalp"]; ph = np.load(os.path.join(os.path.dirname(P("hair")), "hair_photo.npz")); ph = {k: ph[k] for k in ph.files}; TN = unit(VN[T].mean(1))

    def near(Q):
        hits = [bvh.find_nearest(Vector(q)) for q in Q]; return np.array([h[0] for h in hits]), TN[[h[2] for h in hits]]

    W = near([(.033, -.054, 1.79)])[0][0]                                       # the whorl it all grows out from (seen in both pictures)

    def designed(s, n):
        x, y, z = s.T; d = unit(s - W); front = (S_(-.065, -.11, y) * S_(1.695, 1.725, z))[:, None]; left = S_(.022, .046, x)[:, None]; side = (S_(.048, .070, np.abs(x)))[:, None] * (1 - .6 * front); back = (S_(-.035, .005, y) * S_(1.755, 1.72, z))[:, None]
        fr = np.array([[-.95, -.85, -.20]]) * (1 - left) + np.array([[.60, -.55, -.60]]) * left; d = d * (1 - front) + fr * front; d = d * (1 - side) + np.array([[0, .25, -1.0]]) * side; d = d * (1 - back * (1 - side)) + np.array([[0, .10, -1.0]]) * back * (1 - side)
        return unit(d - n * (d * n).sum(1)[:, None])

    def way(q, n, prev):
        """the direction the picture shows here, laid on the head"""
        d0 = designed(q, n); ref = d0 if prev is None else unit(.35 * d0 + prev); wf, ws = seen(q, n); a, b = pick(ph["dir"], front_uv(q)), pick(ph["dir"], side_uv(q)); sa, sb = pick(ph["sure"], front_uv(q)), pick(ph["sure"], side_uv(q))
        A = np.stack([a[:, 0], np.zeros(len(q)), -a[:, 1]], 1); A[:, 1] = -(A * n).sum(1) / np.minimum(n[:, 1], -.25); B = np.stack([np.zeros(len(q)), b[:, 0], -b[:, 1]], 1); B[:, 0] = -(B * n).sum(1) / np.where(np.abs(n[:, 0]) < .25, np.where(n[:, 0] < 0, -.25, .25), n[:, 0])
        A, B = unit(A), unit(B); A *= np.where((A * ref).sum(1) < 0, -1, 1)[:, None]; B *= np.where((B * ref).sum(1) < 0, -1, 1)[:, None]
        d = unit(.22 * d0 + A * (wf * S_(.15, .5, sa))[:, None] + B * (ws * S_(.15, .5, sb))[:, None]); d = d if prev is None else unit(.42 * d + .58 * prev); return unit(d - n * (d * n).sum(1)[:, None])

    A = V[T]; area = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1) * (sc[T] > .5).all(1); k = rng.choice(len(T), 60000, p=area / area.sum()); b = rng.dirichlet([1, 1, 1], len(k)); R = (V[T[k]] * b[:, :, None]).sum(1); N = unit((VN[T[k]] * b[:, :, None]).sum(1))
    fd = -edge_px(tr.FOREHEAD, front_uv(R)); sd = edge_px(SIDE_PX, side_uv(R)); fd = np.where((R[:, 1] > -.075) | (np.abs(R[:, 0]) > .064), 99, fd); ok = ((R[:, 1] > -.075) | (np.abs(R[:, 0]) > .064) | (fd > np.interp(np.abs(R[:, 0]), [.0, .045, .058], [9, 9, 5]))) & ((np.abs(R[:, 0]) < .052) | (sd > 2)); R, N, fd, sd = R[ok], N[ok], fd[ok], sd[ok]
    x, y, z = R.T; side = S_(.048, .066, np.abs(x)); burn = side * S_(1.705, 1.675, z) * S_(-.040, -.062, y); near_edge = np.maximum(side, S_(-.03, -.01, y)) * S_(16, 3, sd)      # sideburn and temple: short, close hair
    corner_ = side * S_(tr.fz(345), tr.fz(300), z) * S_(tr.fz(215), tr.fz(250), z) * S_(-.050, -.070, y); keep = spaced(R, .0037 * (1 - np.maximum(np.maximum(.46 * burn, .52 * near_edge), .34 * corner_))); R, N, side, burn, near_edge = [q[keep] for q in (R, N, side, burn, near_edge)]; n = len(R); x, y, z = R.T
    fuzz_ = (np.abs(x) > .045) & (temple_zone(side_uv(R)) > .5); layer = rng.choice(4, n, p=[.16, .50, .27, .07]); low = S_(1.665, 1.615, z)
    L = .066 + .010 * S_(-.06, -.10, y); L = L * (1 - side) + .054 * side; L = L * (1 - low) + .030 * low; L = L * (1 - near_edge) + .022 * near_edge; L = L * (1 - burn) + .017 * burn; L = L * rng.uniform(.82, 1.15, n)
    share = np.choose(layer, [rng.uniform(.42, .60, n), rng.uniform(.50, .84, n), rng.uniform(.82, .98, n), rng.uniform(.95, 1.06, n)]); wide = np.choose(layer, [.0088, .0050, .0040, .0066]) * rng.uniform(.85, 1.15, n) * (1 - .22 * side) * (1 - .46 * np.maximum(burn, near_edge)); h0 = .80 * S_(.05, .3, np.minimum(1, np.abs(sd[keep]) / 40) * np.minimum(1, np.maximum(fd[keep], 0) / 40))
    seeds = spaced(R, np.full(n, .0125)); kd = KDTree(len(seeds)); [kd.insert(R[s], i) for i, s in enumerate(seeds)]; kd.balance(); own = np.array([kd.find(p)[1] for p in R]); m = len(seeds)
    top = S_(tr.fz(262), tr.fz(205), z); sg = rng.choice([-1, 1], m); curl = (sg * rng.uniform(.15, .70, m))[own] * top; puff = 1 + (rng.uniform(.66, 1.30, m)[own] - 1) * top; tip = (np.where(rng.random(m) < .45, rng.uniform(.002, .006, m), rng.uniform(-.006, .002, m))[own] + rng.normal(0, .0012, n)) * top      # the top is tousled: each lock bends its own way, stands higher or lower, and some ends turn up
    h0 = h0 * (1 - .50 * S_(.045, .022, np.linalg.norm(R - W, axis=1)))      # round the whorl the root ends stood free above the crown
    lean = rng.normal(0, .10, m)[own] * (1 + 1.4 * top) + rng.normal(0, .05, n); s, nn = near(R); pts, nrm, prev = [s], [nn], None
    for i in range(NSEG):
        env = envelope(s, nn); d = way(s + nn * (env * np.minimum(share, 1))[:, None], nn, prev); prev = d; cr = np.cross(nn, d); ln = lean + curl * ((i + .5) / NSEG) ** 1.6 - .45 * curl * np.sin(np.pi * (i + .5) / NSEG); d = d * np.cos(ln)[:, None] + cr * np.sin(ln)[:, None]; s, nn = near(s + d * (L / NSEG)[:, None]); pts.append(s); nrm.append(nn)
    Pt, Nr = np.stack(pts, 1), np.stack(nrm, 1); env = envelope(Pt.reshape(-1, 3), Nr.reshape(-1, 3)).reshape(n, -1); s_ = np.linspace(0, 1, NSEG + 1)
    rise = np.minimum(env * share[:, None], env[:, :1] * (share * h0)[:, None] + (.30 + .14 * (1 - side))[:, None] * (1 + .5 * corner_[keep])[:, None] * L[:, None] * s_[None]); C = Pt + Nr * (.0006 + rise)[..., None]      # never steeper than hair stands up: short temple hairs stuck out sideways
    C = C + Nr * ((env * share[:, None] * (puff - 1)[:, None]) * np.sin(np.pi * np.minimum(1, s_ * .9)) + tip[:, None] * s_ ** 2.2)[..., None]
    mid = C[seeds][own]; pull = mid - C; pull -= Nr * (pull * Nr).sum(2)[..., None]; pull *= (np.minimum(1, (.0060 + .0045 * top)[:, None] / np.maximum(np.linalg.norm(pull, axis=2), 1e-9)) * (.55 + .25 * top)[:, None] * s_ ** 1.7)[..., None] * (np.minimum(1, L / .055) ** 1.5 * (1 - .6 * side))[:, None, None]; C = C + pull      # neighbours close into locks
    across = np.cross(Nr, unit(np.gradient(C, axis=1))); ph1, ph2 = rng.uniform(0, 6.28, m)[own], rng.uniform(0, 6.28, m)[own]; amp = (.0016 * np.minimum(1, L / .055) ** 2 * (1 - .75 * side) * (1 + .9 * top) * rng.uniform(.6, 1.3, n))[:, None]; C = C + across * (amp * np.sin(s_ * 6.2 + ph1[:, None]) * s_)[..., None] + Nr * (amp * .5 * (1 + np.sin(s_ * 5.2 + ph2[:, None])) * s_)[..., None]
    hw = np.interp((tr.EYE_Z - C[..., 2]) / tr.PX + tr.EYE_PX, [q[0] for q in tr.HAIR_FRONT] + [470, 560], [q[1] for q in tr.HAIR_FRONT] + [150, 140]) * tr.PX + (rng.random(n) ** 3 * .004 - .0015)[:, None]; hw = hw + .004 * S_(tr.fz(190), tr.fz(140), C[..., 2]) + .05 * S_(tr.fz(140), tr.fz(105), C[..., 2]); C[..., 0] = np.sign(C[..., 0]) * np.minimum(np.abs(C[..., 0]), hw)      # no wider than his hair is
    fl = C.reshape(-1, 3); df = -edge_px(tr.FOREHEAD, front_uv(fl)).reshape(n, -1); ds = edge_px(SIDE_PX, side_uv(fl)).reshape(n, -1)       # stop where his hair stops
    tol = rng.triangular(-9, 0, 9, m)[own] + rng.triangular(-9, -1, 5, n); tol2 = rng.triangular(-3, 0, 3, m)[own] + rng.triangular(-3, 0, 3, n); tol2 = np.where(C[:, 0, 1] > -.02, rng.uniform(1, 13, m)[own] + rng.uniform(-3, 6, n), tol2); go = ((df > -np.maximum(tol, -14)[:, None]) | (C[..., 1] > -.075)) & ((ds > -tol2[:, None]) | ((np.abs(C[..., 0]) < .052) & (C[..., 1] < -.02))); suv = side_uv(fl).reshape(n, -1, 2); go &= ~((np.abs(C[..., 0]) > .045) & (suv[..., 0] < 432) & (suv[..., 1] > 290 + (rng.uniform(-6, 12, m)[own] + rng.uniform(-4, 6, n))[:, None]) & (suv[..., 1] < 400)); go[:, 0] = True; last = np.where(go.all(1), NSEG, np.argmin(go, 1) - .55)
    su = side_uv(C.reshape(-1, 3)).reshape(n, -1, 2); wrong = (np.abs(C[:, 0, 0]) > .040) & (su[:, 0, 0] > 318) & (su[:, 0, 0] < 415) & (su[:, 0, 1] > 215) & (su[:, 0, 1] < 312) & (su[:, -1, 0] - su[:, 0, 0] < 4)      # at the corner his hair sweeps back; those running to the face crossed it
    paths = []                                                                  # (points, normals, width, column, shade, taper)
    for j in range(n):
        if last[j] < 2.4 or wrong[j] or fuzz_[j] or (top[j] > .5 and layer[j] > 1 and last[j] < 6) or (top[j] > .5 and np.linalg.norm(R[j] - W) > .032 and rng.random() < (0, .12, .75, .80)[layer[j]]): continue
        q = np.linspace(0, last[j], NSEG + 1); r_ = np.arange(NSEG + 1); c = np.stack([np.interp(q, r_, C[j, :, i]) for i in range(3)], 1); nj = unit(np.stack([np.interp(q, r_, Nr[j, :, i]) for i in range(3)], 1)); short = last[j] / NSEG
        paths.append((c, nj, min(wide[j], .26 * L[j] * short), rng.integers(4, 6) if max(burn[j], near_edge[j]) > .4 else rng.integers(0, 4) if layer[j] < 2 else rng.integers(2, 6) if layer[j] == 2 else rng.integers(6, 8), (.66, .90, 1.0, 1.0)[layer[j]], .58 if layer[j] else .30))
        if layer[j] and last[j] > NSEG - 2 and rng.random() < .26:                # single hairs lying over the locks
            o_ = unit(np.cross(nj, np.gradient(c, axis=0))) * (rng.normal(0, .0035) + rng.normal(0, .004) * s_ ** 2)[:, None]; paths.append((c + o_ + nj * .0012, nj, .0062, rng.integers(6, 8), rng.uniform(1.0, 1.28), .45))

    under = len(paths); locks(paths, rng, R[seeds][top[seeds] > .35], near, way); nape(paths, rng, R[seeds], near, way)

    def laid(px, spread, lift, width, copies, cols, taper, view="front", depth=0.0, sx=1):
        o = np.array([((u - tr.CX) * tr.PX, tr.fz(v)) for u, v in px]) if view == "front" else side_m(px); dd = np.r_[0, np.cumsum(np.linalg.norm(np.diff(o, axis=0), axis=1))]
        for c_ in range(copies):
            q = np.linspace(0, dd[-1] * (1 if c_ == 0 else rng.uniform(.75, 1.0)), 25); g = np.stack([np.interp(q, dd, o[:, 0]), np.interp(q, dd, o[:, 1])], 1)
            for _ in range(12): g[1:-1] = .5 * g[1:-1] + .25 * (g[:-2] + g[2:])
            g = g[np.rint(np.linspace(0, 24, NSEG + 1)).astype(int)]; g = g + rng.normal(0, spread, 2) * np.linspace(1, .5, NSEG + 1)[:, None] * (c_ > 0)
            if lift is None:                                                     # leaves the outline: a flat curve in the plane of the picture
                p = np.stack([g[:, 0], depth + rng.normal(0, .005) + rng.normal(-.006, .016) * s_ ** 1.5, g[:, 1]], 1) if view == "front" else np.stack([depth + rng.normal(0, .005) + rng.normal(0, .016) * s_ ** 1.5, g[:, 0], g[:, 1]], 1); nj = np.tile([[0, -1.0, .2]] if view == "front" else [[1.0, 0, .2]], (NSEG + 1, 1))
            else:
                hit = [bvh.ray_cast(Vector((x_, -.40, z_)), Vector((0, 1, 0))) if view == "front" else bvh.ray_cast(Vector((sx * .3, x_, z_)), Vector((-sx, 0, 0))) for x_, z_ in g]
                if any(h[0] is None for h in hit): continue
                if view == "side" and px[0][1] > 245 and edge_px(SIDE_PX, side_uv(np.array([h[0] for h in hit]))).min() < 2: continue      # temple strands stay behind his hairline
                p = np.array([h[0] for h in hit]); nj = TN[[h[2] for h in hit]]; p = p + nj * (np.interp(s_, [0, .35, .7, 1], lift) * rng.uniform(.75, 1.15))[:, None]
            paths.append((p, unit(nj), abs(width) * rng.uniform(.8, 1.15), int(rng.choice(cols)), 1.0 if width > 0 else -1.0 if lift is None else -.72, taper))
    for q in FRINGE: laid(q, .0024, [.010, .016, .012, .005], -.0034, 4, (4, 5), .80); laid(q, .0034, [.010, .017, .014, .006], -.0050, 3, (6, 7), .60)
    rooted = lambda q, c, k: [tuple(np.array(q[0], float) + (np.array(c, float) - q[0]) / np.hypot(*(np.array(c, float) - q[0])) * k)] + q      # start inside the hair, or they float beside it
    for q in FLICKS: laid(rooted(q, (1287, 260), 20), .0024, None, -.0042, 5, (4, 5, 6, 7), .70, depth=W[1] + .004)
    for q in FLICKS_SIDE: laid(rooted(q, (420, 300), 20), .0022, None, -.0020, 3, (6, 7), .75, "side", depth=W[0] * .5)

    for q in CORNER:
        for sx in (1, -1): laid(q, .0040, [.004, .0085, .0075, .0035], .0052, 7, (2, 3, 4, 5), .70, "side", sx=sx); laid(q, .0045, [.005, .0100, .0090, .0045], .0056, 2, (6, 7), .50, "side", sx=sx)
    hang(paths, rng, bvh); temple(paths, rng, V, VN, T, near, ph)
    grown = [eased(q) for q in paths[:under]]; grown = [q for q in grown if q is not None]; paths = grown + [q for q in map(eased, paths[under:]) if q is not None]; under = len(grown); long_ = [np.linalg.norm(np.diff(q[0], axis=0), axis=1).sum() > .030 for q in paths]; Vs, Ns, Ts, F, UV, base = [], [], [], [], [], 0
    fine_ = [q[3] > 5 or q[5] < .99 and i > under for i, q in enumerate(paths)]
    for ns, group in ((NSEG, [q for q, l_, k_ in zip(paths, long_, fine_) if l_ and k_]), (6, [q for q, l_, k_ in zip(paths, long_, fine_) if l_ and not k_]), (4, [q for q, l_ in zip(paths, long_) if not l_])):
        v_, n_, t_, f_, u_ = strips(group, ns, rng, ph, image); Vs.append(v_); Ns.append(n_); Ts.append(t_); F += [[a + base for a in q] for q in f_]; UV += u_; base += len(v_)
    cap(mesh, material, image, P, V, VN, T, sc, ph); print("HAIR cards", len(paths), "of roots", n, "triangles", len(F) * 2)
    mesh("hair", np.concatenate(Vs), F, UV, material("hair", image(P("hair")), cut=.36, rough=.70, spec=.0, vcol=True), normals=np.concatenate(Ns), tone=np.concatenate(Ts))


def locks(paths, rng, roots, near, way):
    """the tousled top: thick locks, each a bundle of cards on one curve that stands up, bends round and closes to a point; light above, dark below"""
    roots = roots[spaced(roots, np.full(len(roots), .0122))]; n = len(roots); s, nn = near(roots); s_ = np.linspace(0, 1, NSEG + 1); L = rng.uniform(.030, .050, n); sg = rng.choice([-1, 1], n); calm = 1 - .75 * S_(.044, .062, np.abs(roots[:, 0])); bend = sg * rng.uniform(1.0, 2.3, n) * calm; lean = -sg * rng.uniform(.3, .9, n) * calm; pts, nrm, prev = [s], [nn], None
    for i in range(NSEG):
        env = envelope(s, nn); d = way(s + nn * env[:, None], nn, prev); prev = d; a = lean + bend * ((i + .5) / NSEG) ** 1.4; d = d * np.cos(a)[:, None] + np.cross(nn, d) * np.sin(a)[:, None]; s, nn = near(s + d * (L / NSEG)[:, None]); pts.append(s); nrm.append(nn)
    Pt, Nr = np.stack(pts, 1), np.stack(nrm, 1); env = envelope(Pt.reshape(-1, 3), Nr.reshape(-1, 3)).reshape(n, -1); up = rng.uniform(.80, 1.28, n)[:, None]; end = np.where(rng.random(n) < .5, rng.uniform(.001, .007, n), rng.uniform(-.004, .0, n))[:, None]
    low_ = np.interp(np.hypot(roots[:, 0] - .033, roots[:, 1] + .054), [.022, .040], [.85, .12])[:, None]      # at the whorl the roots show from all sides and must not sink
    rise = np.minimum(env * up, env[:, :1] * .55 + .80 * L[:, None] * s_) * (1 - .30 * s_ ** 2.5) * (low_ + (1 - low_) * S_(0, .30, s_)) + end * s_ ** 3; C = Pt + Nr * np.maximum(rise, .002)[..., None]
    for _ in range(6): C[:, 1:-1] = .5 * C[:, 1:-1] + .25 * (C[:, :-2] + C[:, 2:])
    e_ = unit(np.diff(C, axis=1)); fair = ((e_[:, 1:] * e_[:, :-1]).sum(2).min(1) > .90) & ((e_[:, 0] * e_[:, -1]).sum(1) > -.15)      # a lock that kinks or folds back is left out whole
    across = unit(np.cross(Nr, unit(np.gradient(C, axis=1)))); hw_ = np.array(tr.HAIR_FRONT + [(470, 150)], float)
    body = (.50 + .50 * np.sin(np.pi * np.minimum(1, s_ * .9 + .1))) * (.20 + .80 * S_(0, .28, s_)) * (1 - .86 * s_ ** 1.8)
    for j in np.flatnonzero(fair):
        for _ in range(9):
            u, h = rng.uniform(-1, 1), rng.uniform(-1, 1); c = C[j] + across[j] * (u * .0056 * body)[:, None] + Nr[j] * ((h * .0024 - .0012 * u * u) * body)[:, None] + rng.normal(0, .0006, 3) * s_[:, None]
            q = np.linspace(0, NSEG * rng.uniform(.82, 1.0), NSEG + 1); c = np.stack([np.interp(q, np.arange(NSEG + 1), c[:, i]) for i in range(3)], 1); wide = np.interp((tr.EYE_Z - c[:, 2]) / tr.PX + tr.EYE_PX, hw_[:, 0], hw_[:, 1]) * tr.PX + .0025 + .012 * S_(tr.fz(190), tr.fz(130), c[:, 2])
            su_ = side_uv(c); ok = ((-edge_px(tr.FOREHEAD, front_uv(c)) > -5) | (c[:, 1] > -.075)) & ~((np.abs(c[:, 0]) > .045) & (su_[:, 0] < 430) & (su_[:, 1] > 298)) & (np.abs(c[:, 0]) < wide)
            if not ok.all(): continue
            paths.append((c, unit(Nr[j] + across[j] * u * .8), rng.uniform(.0040, .0056), int(rng.choice([0, 1, 2, 3, 3, 4, 5])), .70 + .24 * (h + 1), .62, .16))      # roots narrow and low, or each lock ends in a blunt stump


def nape(paths, rng, roots, near, way):
    """the back: overlapping layers of loose locks that fall from the crown, each swinging its own way, many with the end turned out"""
    keep = (roots[:, 1] > -.004) & (roots[:, 2] > 1.600) & (roots[:, 2] < 1.782) & (np.abs(roots[:, 0]) < .076); roots = roots[keep]; roots = roots[spaced(roots, np.full(len(roots), .0128))]; n = len(roots); s, nn = near(roots); s_ = np.linspace(0, 1, NSEG + 1); L = rng.uniform(.036, .058, n) * (1 - .35 * S_(1.665, 1.615, roots[:, 2])); sg = rng.choice([-1, 1], n); bend = sg * rng.uniform(.6, 1.9, n); lean = -sg * rng.uniform(.25, .80, n); pts, nrm, prev = [s], [nn], None
    for i in range(NSEG):
        env = envelope(s, nn); d = way(s + nn * env[:, None], nn, prev); prev = d; a = lean + bend * ((i + .5) / NSEG) ** 1.4; d = d * np.cos(a)[:, None] + np.cross(nn, d) * np.sin(a)[:, None]; s, nn = near(s + d * (L / NSEG)[:, None]); pts.append(s); nrm.append(nn)
    Pt, Nr = np.stack(pts, 1), np.stack(nrm, 1); env = envelope(Pt.reshape(-1, 3), Nr.reshape(-1, 3)).reshape(n, -1); up = rng.uniform(1.02, 1.42, n)[:, None]; end = np.where(rng.random(n) < .60, rng.uniform(.003, .013, n), rng.uniform(-.003, .0, n))[:, None]
    rise = np.minimum(env * up, env[:, :1] * .55 + .70 * L[:, None] * s_) * (1 - .22 * s_ ** 2.5) * (.30 + .70 * S_(0, .35, s_)) + end * s_ ** 3; C = Pt + Nr * np.maximum(rise, .002)[..., None]
    for _ in range(6): C[:, 1:-1] = .5 * C[:, 1:-1] + .25 * (C[:, :-2] + C[:, 2:])
    e_ = unit(np.diff(C, axis=1)); fair = ((e_[:, 1:] * e_[:, :-1]).sum(2).min(1) > .90) & ((e_[:, 0] * e_[:, -1]).sum(1) > -.1); across = unit(np.cross(Nr, unit(np.gradient(C, axis=1)))); body = (.50 + .50 * np.sin(np.pi * np.minimum(1, s_ * .9 + .1))) * (.25 + .75 * S_(0, .28, s_)) * (1 - .84 * s_ ** 1.8); lock_ = rng.choice([.62, .85, 1.05, 1.32, 1.62], n); hemline = rng.uniform(-26, -4, n)
    for j in np.flatnonzero(fair):
        for _ in range(7):
            u, h = rng.uniform(-1, 1), rng.uniform(-1, 1); c = C[j] + across[j] * (u * .0064 * body)[:, None] + Nr[j] * ((h * .0022 - .0014 * u * u) * body)[:, None] + rng.normal(0, .0006, 3) * s_[:, None]
            q = np.linspace(0, NSEG * rng.uniform(.80, 1.0), NSEG + 1); c = np.stack([np.interp(q, np.arange(NSEG + 1), c[:, i]) for i in range(3)], 1)
            if edge_px(SIDE_PX, side_uv(c)).min() < hemline[j] - 4 or c[:, 2].min() < 1.568: continue
            paths.append((c, unit(Nr[j] + across[j] * u * .8), rng.uniform(.0044, .0062), int(rng.choice([0, 1, 2, 3, 3, 4, 5])), (.70 + .24 * (h + 1)) * lock_[j], .60, .20))


def temple(paths, rng, V, VN, T, near, ph):
    """short soft hair at the temples: rooted in the skin, thin and pale at the edge, sweeping back and then down, thicker toward the ear"""
    uv = side_uv(V); pick_ = (np.abs(V[:, 0]) > .040) & (uv[:, 0] > 322) & (uv[:, 0] < 450) & (uv[:, 1] > 262) & (uv[:, 1] < 408) & (V[:, 1] < .0); F_ = T[pick_[T].all(1)]; A = V[F_]; area = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1); k = rng.choice(len(F_), 26000, p=area / area.sum()); b = rng.dirichlet([1, 1, 1], len(k)); R = (V[F_[k]] * b[:, :, None]).sum(1)
    q = side_uv(R); e = edge_px(SIDE_PX, q); out = -EDGE_SOFT * S_(352, 330, q[:, 1]); keep = (rng.random(len(R)) < temple_zone(q) * S_(-1, 1, (e - out - 5) / 22)) & (e > out); R, e = R[keep], e[keep]; k = spaced(R, .0030 - .0004 * S_(10, 30, e)); R, e = R[k], e[k]; q = side_uv(R); n = len(R); s, nn = near(R)
    L = (.0125 + .0125 * S_(0, 26, e)) * (1 - .25 * S_(355, 385, q[:, 1])) * rng.uniform(.78, 1.25, n); thick = S_(6, 38, e); lift = rng.uniform(.10, .95, n) * thick; turn = rng.normal(0, .13, n); a0 = pick(ph["dir"], q); sure0 = pick(ph["sure"], q); pts, nrm, env = [s], [nn], [envelope(s, nn)]
    for i in range(NSEG):
        u = side_uv(s); t = np.maximum(S_(290, 372, u[:, 1]), .8 * S_(385, 435, u[:, 0])); t = np.radians(36 + 44 * t); D = np.stack([np.cos(t), np.sin(t)], 1); a = a0 * np.where((a0 * D).sum(1) < 0, -1, 1)[:, None]; D = D + .5 * sure0[:, None] * a; w = np.stack([np.zeros(n), D[:, 0], -D[:, 1]], 1); w = unit(w - nn * (w * nn).sum(1)[:, None]); w = w * np.cos(turn)[:, None] + np.cross(nn, w) * np.sin(turn)[:, None]
        s, nn = near(s + w * (L / NSEG)[:, None]); pts.append(s); nrm.append(nn); env.append(envelope(s, nn))
    Pt, Nr, env = np.stack(pts, 1), np.stack(nrm, 1), np.stack(env, 1); s_ = np.linspace(0, 1, NSEG + 1)
    for _ in range(12): Pt[:, 1:-1] = .5 * Pt[:, 1:-1] + .25 * (Pt[:, :-2] + Pt[:, 2:]); Nr[:, 1:-1] = .5 * Nr[:, 1:-1] + .25 * (Nr[:, :-2] + Nr[:, 2:]); env[:, 1:-1] = .5 * env[:, 1:-1] + .25 * (env[:, :-2] + env[:, 2:])
    rise = .0005 + env * lift[:, None] * .8 + (.07 + .16 * thick)[:, None] * L[:, None] * s_ * (1 - .45 * s_); C = Pt + Nr * rise[..., None]; print("HAIR temple cards", n)
    for j in range(n): paths.append((C[j], Nr[j], rng.uniform(.0040, .0058), int(rng.choice([6, 7] if thick[j] < .30 else [6, 7, 4, 5] if thick[j] < .7 else [4, 5, 2, 3])), (1.55 - .55 * thick[j]) * rng.uniform(.9, 1.08), .45, .7))


def hang(paths, rng, bvh):
    """beside the temples the front view looks into the hair from its edge: strands hang there, turned to the front"""
    line = EDGE; fh = np.array(tr.HAIR_FRONT, float)
    for sx in (1, -1):
        for _ in range(130):
            v = np.linspace(0, 1, NSEG + 1) * rng.uniform(34, 60) + rng.uniform(228, 330); off = rng.uniform(24, 50); f = rng.uniform(.06, .60); p = []
            for q in v:
                yy, zz = tr.py(np.interp(q + tr.DY, line[:, 0], line[:, 1]) + off), tr.fz(q); h = bvh.ray_cast(Vector((sx * .3, yy, zz)), Vector((-sx, 0, 0)))
                if h[0] is None: break
                skin = abs(h[0][0]); out = (np.interp(q, fh[:, 0], fh[:, 1]) - 4) * tr.PX
                if out < skin + .001: break
                p.append((sx * (skin + f * (out - skin)), yy, zz))
            if len(p) < 5: continue
            p = np.array(p); inside_ = (edge_px(SIDE_PX, side_uv(p)) > 0) & (-edge_px(tr.FOREHEAD, front_uv(p)) > -2)
            if not inside_[:4].all(): continue
            e = len(p) if inside_.all() else int(np.argmin(inside_)); q = np.linspace(0, e - 1, NSEG + 1); p = np.stack([np.interp(q, np.arange(len(p)), p[:, i]) for i in range(3)], 1)
            paths.append((p, np.tile(unit(np.array([sx * rng.uniform(.5, 1.0), -.70, .1])), (NSEG + 1, 1)), rng.uniform(.0055, .0082), int(rng.integers(1, 6)), rng.uniform(.80, 1.0), .5, .12))


def eased(q):
    """even steps and no sharp bends; one that still folds back on itself is dropped"""
    c, nj = q[0].copy(), q[1]
    for _ in range(7): c[1:-1] = .5 * c[1:-1] + .25 * (c[:-2] + c[2:])
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; t = np.linspace(0, d[-1], NSEG + 1); c = np.stack([np.interp(t, d, c[:, i]) for i in range(3)], 1); nj = unit(np.stack([np.interp(t, d, nj[:, i]) for i in range(3)], 1)); e = unit(np.diff(c, axis=0))
    if q[4] > 0 and (e[0] * e[-1]).sum() < (-.2 if c[0, 2] > tr.fz(215) else .2): return None                      # curled round like a hook
    return None if d[-1] < (.020 if c[0, 2] > tr.fz(205) else .006) or (e[1:] * e[:-1]).sum(1).min() < .925 else (c, nj) + tuple(q[2:])


def strips(paths, ns, rng, ph, image):
    """flat strips along the paths, coloured from the picture"""
    s_ = np.linspace(0, 1, ns + 1); g_ = s_ * NSEG; M = len(paths); re = lambda a: np.stack([np.interp(g_, np.arange(NSEG + 1), a[:, i]) for i in range(3)], 1); C = np.stack([re(p[0]) for p in paths]); Nj = unit(np.stack([re(p[1]) for p in paths]))
    wd, col, shade, taper = [np.array([p[i] for p in paths]) for i in (2, 3, 4, 5)]; d = unit(np.gradient(C, axis=1)); root = np.array([p[6] if len(p) > 6 else .62 for p in paths])[:, None]
    sd_ = unit(np.cross(Nj, d)); at_ = C[:, 1]; front_side = S_(.066, .078, np.abs(at_[:, 0])) * S_(-.005, -.03, at_[:, 1]) * S_(1.625, 1.65, at_[:, 2]); roll = (np.clip(rng.normal(0, .42, M), -.95, .95) * (1 - front_side) + rng.normal(0, 1.0, M) * front_side)[:, None, None]; sd_ = sd_ * np.cos(roll) + unit(np.cross(d, sd_)) * np.sin(roll); w = wd[:, None] * (1 - taper[:, None] * s_[None] ** 1.6) * (root + (1 - root) * S_(0, .22, s_)[None]) * .5
    Vv = np.stack([C - sd_ * w[..., None], C + sd_ * w[..., None]], 2); fl = Vv.reshape(-1, 3); soft = unit(Nj + unit(C - np.array([0, -.065, 1.675])) * 1.3 + np.array([0, -1.3, .35]) * (S_(.055, .068, np.abs(C[..., 0])) * S_(.0, -.035, C[..., 1]))[..., None]); Nn = np.stack([unit(soft - sd_ * .18), unit(soft + sd_ * .18)], 2).reshape(-1, 3); nq = np.repeat(Nj.reshape(-1, 3), 2, 0)
    wf, ws = seen(fl, nq); wf, ws = wf ** 2 * pick(ph["inner"], front_uv(fl)), ws ** 2 * pick(ph["inner"], side_uv(fl)); w0 = (.03 + .16 * S_(-.02, .02, fl[:, 1]))[:, None]; own_ = np.repeat((1 + .22 * np.sin(C[:, ns // 2] @ np.array([210., 160., 130.])) + rng.normal(0, .07, M)), 2 * (ns + 1))[:, None]; flat = ph["mid"][None] * own_
    tone = (pick(ph["col"], front_uv(fl)) * gain("man_calib_hair.png", front_uv(fl), image) * wf[:, None] + pick(ph["col"], side_uv(fl)) * gain("man_calib_hair_side.png", side_uv(fl), image) * ws[:, None] + flat * .57 * (1.05 + .55 * S_(-.03, -.06, fl[:, 1]))[:, None] * w0) / ((wf + ws)[:, None] + w0)
    calm = temple_zone(side_uv(C[:, ns // 2])) * (np.abs(C[:, 0, 0]) > .045); q_ = tone.reshape(M, ns + 1, 2, 3); q_ = .85 * q_.mean(2, keepdims=True) + .15 * q_
    for _ in range(ns): q_ = np.concatenate([(3 * q_[:, :1] + q_[:, 1:2]) / 4, .5 * q_[:, 1:-1] + .25 * (q_[:, :-2] + q_[:, 2:]), (3 * q_[:, -1:] + q_[:, -2:-1]) / 4], 1)      # one colour per strand: read point by point it went blurry, like ribbon
    tone = (q_ * (1 + (rng.choice([.76, .90, 1.0, 1.10, 1.28], M, p=[.14, .22, .30, .22, .12]) - 1) * (1 - .6 * calm))[:, None, None, None]).reshape(-1, 3); lm = tone @ [.3, .6, .1]; top_ = np.percentile(lm, 92); tone = tone * np.minimum(1, top_ / np.maximum(lm, 1e-6))[:, None] ** .8      # no single pale stripes
    out_ = np.repeat(shade < 0, 2 * (ns + 1)); tone[out_] = (ph["mid"] * .40 * own_)[out_]; shade = np.abs(shade)      # over the backdrop there is no hair colour to read
    g_t = (tone @ [.3, .6, .1])[:, None]; tone = tone + (g_t * np.array([1.06, 1.0, .90]) - tone) * (.18 * S_(np.median(g_t), 2.2 * np.median(g_t), g_t)); tone = tone / .34 * np.repeat(shade, 2 * (ns + 1))[:, None] * np.tile(np.repeat(.80 + .20 * S_(0, .4, s_), 2), M)[:, None] * np.repeat(rng.normal(1, .06, M), 2 * (ns + 1))[:, None]
    F, UV = [], []; flip = rng.random(M) < .5
    for j in range(M):
        u0, u1 = col[j] / 8 + .003, (col[j] + 1) / 8 - .003
        if flip[j]: u0, u1 = u1, u0
        for i in range(ns): a = (j * (ns + 1) + i) * 2; v0, v1 = .998 - s_[i] * .994, .998 - s_[i + 1] * .994; F.append([a, a + 2, a + 3, a + 1]); UV += [[u0, v0], [u0, v1], [u1, v1], [u1, v0]]
    return fl, Nn, np.clip(tone, .002, 1.2), F, UV

"""Last touches on the head mesh, shared by the check render and the build:
extra edges along the jaw so it can fold into a crisp line, and the ear's folds made deeper. Skin only, after the fit."""
import numpy as np, bmesh
import trace as tr

S_ = lambda e0, e1, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - e0) / (e1 - e0), 0, 1))


def line():
    J = np.array(tr.JAWLINE, float); return np.stack([tr.py(J[:, 0]), tr.fz(J[:, 1] - tr.DY)], 1)


def signed(p, C):
    """(y, z) points -> distance below the jaw line, fraction of the way from chin to ear"""
    a, ab = C[:-1], C[1:] - C[:-1]; L = np.linalg.norm(ab, axis=1); l0 = np.r_[0, np.cumsum(L)]; q = p[:, None] - a; t = np.clip((q * ab).sum(2) / (L * L), 0, 1); d = q - ab * t[..., None]; m = np.argmin(np.linalg.norm(d, axis=2), axis=1); r = np.arange(len(p)); d, t = d[r, m], t[r, m]
    return (d[:, 0] * ab[m, 1] - d[:, 1] * ab[m, 0]) / L[m], (l0[m] + t * L[m]) / l0[-1]


def jaw_edges(bm):
    C = line()
    for off in (0.0, .0045, .011, -.006):
        for a, b in zip(C[:-1], C[1:]):
            ab = b - a; L = np.linalg.norm(ab); n = np.array([ab[1], -ab[0]]) / L; co = a + n * off; fs = []
            for f in bm.faces:
                c = f.calc_center_median(); p = np.array([c.y, c.z]) - co
                if abs(c.x) > .004 and c.y < -.035 and -.12 < (p @ ab) / (L * L) < 1.12 and abs(p @ n) < .012: fs.append(f)
            geom = fs + list({e for f in fs for e in f.edges}) + list({v for f in fs for v in f.verts}); bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, *co), plane_no=(0, *n), dist=.0006)


def jaw_shape(co):
    low, u = signed(co[:, 1:], line()); w = S_(.02, .22, u) * (1 - S_(.74, .96, u)) * S_(.006, .024, np.abs(co[:, 0])) * (co[:, 1] < -.04) * (np.abs(co[:, 2] - 1.56) < .07)
    dx = (tr.RIDGE * (1 - S_(0, .010, -low)) * (1 - S_(0, .003, low)) - tr.TUCK * S_(.0004, .0055, low) * (1 - S_(.008, .022, low))) * w
    co[:, 0] += np.sign(co[:, 0]) * np.maximum(dx, -np.abs(co[:, 0]) * .45); return co


def ear_shape(co, edges, ear, normal):
    """-> new positions, how deep each ear point lies in a fold (0..1, for shading)"""
    n = len(co); deg = np.bincount(edges.ravel(), minlength=n).astype(float)
    def mean(v):
        out = np.zeros_like(v); np.add.at(out, edges[:, 0], v[edges[:, 1]]); np.add.at(out, edges[:, 1], v[edges[:, 0]]); return out / np.maximum(deg, 1).reshape((-1,) + (1,) * (v.ndim - 1))
    w = ear.copy()
    for _ in range(2): w = np.maximum(w * .6 + mean(w) * .4, mean(w) * .5)
    sm = co.copy()
    for _ in range(12): sm = np.where((w > .01)[:, None], mean(sm), co)
    fold = co - sm; cav = np.clip(-(fold * normal).sum(1) / .0016, 0, 1) * w; co = co.copy(); co[:, 0] += tr.EAR_DEEPEN * fold[:, 0] * w; sx = np.sign(co[:, 0])
    outer = w * np.clip(normal[:, 0] * sx * 1.6, 0, 1)
    for (px_, py_, r, amp) in tr.EAR_FOLDS:
        g = np.exp(-(((co[:, 1] - tr.py(px_)) ** 2 + (co[:, 2] - tr.fz(py_ - tr.DY)) ** 2) / (r * .001) ** 2)) * outer; co[:, 0] += sx * amp * .001 * g; cav = np.maximum(cav, g * min(max(-amp / 2.5, 0), 1))
    front, back, top = tr.py(tr.EAR[0]), tr.py(tr.EAR[1]), tr.fz(tr.EAR[2] - tr.DY); e = ear > .5                        # widen to the traced width, lift the rim to the traced height
    if e.any():
        yb, zc = co[e][:, 1].max(), co[e][:, 2].mean(); ky = np.clip((back - front) / (yb - co[e][:, 1].min()), 1, 1.14); kz = np.clip((top - zc) / (co[e][:, 2].max() - zc), 1, 1.1)
        co[:, 1] += (yb + (co[:, 1] - yb) * ky - co[:, 1]) * w; co[:, 2] += np.where(co[:, 2] > zc, (co[:, 2] - zc) * (kz - 1), 0) * w
    tall = (tr.EYE_Z - co[:, 2]) / tr.PX + tr.EYE_PX; widest = np.interp(tall, *np.array(tr.EAR_TAPER, float).T) * tr.PX; over = np.maximum(np.abs(co[:, 0]) - widest, 0); co[:, 0] -= np.sign(co[:, 0]) * over * .95 * np.clip(w * 9, 0, 1)      # the lobe tapers into the head
    return co, cav


curve = lambda pts, x: np.interp(x, *np.array(sorted(pts), float).T)


def lip_edges(bm):
    near = lambda v: abs(v.co.x) < 90 * tr.PX and tr.fz(566) < v.co.z < tr.fz(488) and v.co.y < -.140
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if near(e.verts[0]) and near(e.verts[1])], cuts=1, use_grid_fill=True)


def lip_shape(co, normal):
    """the lower lip as its own roll: fuller, with a hollow under it and at the mouth corners -> co, how far along the lip (0 seam .. 1 lower border), mm below the border, hollow (0..1)"""
    d = np.abs(co[:, 0]) / tr.PX; t = d / 61; zm = tr.fz(curve(tr.LIP_MID, np.minimum(d, 61))); zl = tr.fz(curve(tr.LIP_LOW, np.minimum(d, 61))); gap = np.maximum(zm - zl, .0012); zl = zm - gap
    u = (zm - co[:, 2]) / gap; v = (zl - co[:, 2]) * 1000; face = S_(.15, .5, -normal[:, 1]) * (co[:, 1] < -.140) * (np.abs(co[:, 2] - tr.fz(525)) < .03)
    roll = S_(0, .35, u) * (1 - S_(.8, 1.15, u)) * np.interp(t, [0, .25, .55, .8, 1], [.95, 1, .65, .2, 0]); hollow = S_(-.5, 1.6, v) * (1 - S_(3.0, 9.5, v)) * np.interp(t, [0, .25, .55, .85, 1.1, 1.35], [.75, .95, .8, .45, .15, 0])
    corner = np.exp(-(((np.abs(co[:, 0]) - 62 * tr.PX) ** 2 + (co[:, 2] - tr.fz(516)) ** 2) / .0042 ** 2)); hollow = hollow * face; corner = corner * face
    co[:, 1] += -tr.LIP_ROLL * roll * face + tr.LIP_HOLLOW * hollow + tr.LIP_CORNER * corner; return co, u, v, np.maximum(hollow, corner * .8)


def lip_paint(c, co, u, v, hollow):
    """c: linear colour per point. Lower lip from the traced outline, so the red is exactly as wide and as deep as in the picture"""
    lin = lambda *a: np.array(a) ** 2.2; d = np.abs(co[:, 0]) / tr.PX; front = (co[:, 1] < -.140) & (np.abs(co[:, 2] - tr.fz(525)) < .03)
    red = S_(-.05, .12, u) * (1 - S_(-1.3, .7, v)) * (1 - S_(30, 47, d)) * front * (u > -.02)
    col = lin(.73, .43, .42)[None] + (lin(.79, .51, .50) - lin(.73, .43, .42))[None] * (np.exp(-((d / 24) ** 2 + ((u - .42) / .28) ** 2)))[:, None]; col = col * (1 - .10 * S_(.65, 1.0, u))[:, None]
    c[:, :3] = c[:, :3] * (1 - red[:, None] * .9) + col * red[:, None] * .9; c[:, :3] *= (1 - np.array([.20, .30, .30]) * (hollow * (1 - red))[:, None]); return c


def smooth_area(co, edges, w, n):
    deg = np.maximum(np.bincount(edges.ravel(), minlength=len(co)), 1)[:, None]
    for _ in range(n):
        m = np.zeros_like(co); np.add.at(m, edges[:, 0], co[edges[:, 1]]); np.add.at(m, edges[:, 1], co[edges[:, 0]]); co = co + (m / deg - co) * (.6 * w)[:, None]
    return co


def nose_shape(co, edges, nos, nr):
    """the side outline exactly as traced, and the nostrils a little deeper"""
    d = np.abs(co[:, 0]) / tr.PX; z = co[:, 2]; want = np.array(tr.PROF_NOSE, float); zz = tr.fz(want[:, 0] - tr.DY); yy = tr.py(want[:, 1] - 1.0)
    mid = np.nonzero((d < 9) & (co[:, 1] < -.150) & (z > zz.min() - .004) & (z < zz.max() + .004))[0]; bins = np.linspace(zz.min(), zz.max(), 26); have, at = [], []
    for b in bins:
        m = mid[np.abs(z[mid] - b) < .0022]
        if len(m): have.append(co[m, 1].min()); at.append(b)
    have = np.interp(bins, at, have); delta = np.interp(bins, zz[::-1], yy[::-1]) - have
    for _ in range(3): delta[1:-1] = .25 * delta[:-2] + .5 * delta[1:-1] + .25 * delta[2:]
    front = np.interp(z, bins, have); w = (1 - S_(8, 34, d)) * (1 - S_(.004, .017, co[:, 1] - front)) * S_(zz.min() - .002, zz.min() + .006, z) * (1 - S_(zz.max() - .008, zz.max(), z))
    co = co.copy(); co[:, 1] += np.interp(z, bins, delta) * w
    up = S_(0, 1, nos) * (co[:, 1] < -.135); co[:, 2] += tr.NOSTRIL_UP * up
    s = (co[:, 1] - tr.Y0) / tr.PX + tr.X0; h = (tr.EYE_Z - co[:, 2]) / tr.PX + tr.EYE_PX + tr.DY; (d0, s0), (d1, s1) = tr.NOSTRIL_AXIS; c = d0 + (d1 - d0) * np.clip((s - s0) / (s1 - s0), 0, 1)
    hole = (1 - S_(1.8, 4.6, np.abs(d - c))) * S_(196, 204, s) * (1 - S_(219, 227, s)) * (h > 450) * (h < 471) * (nr[:, 2] < .15); co[:, 2] += tr.NOSTRIL_RISE * tr.PX * hole      # a real opening, not a dent
    lobe = np.exp(-((d - 33) / 7.5) ** 2 - ((s - 230) / 9.5) ** 2) * S_(444, 461, h) * (1 - S_(467, 474, h)) * (1 - hole); co[:, 2] -= tr.WING_DROP * tr.PX * lobe; pinch = np.exp(-((d - 28.5) / 4.5) ** 2) * S_(200, 212, s) * (1 - S_(231, 239, s)) * S_(452, 460, h) * (1 - S_(474, 480, h)); co[:, 0] -= np.sign(co[:, 0]) * tr.WING_IN * tr.PX * pinch      # each wing ends in a round lobe
    wb = np.array(tr.WING_BACK, float); s = (co[:, 1] - tr.Y0) / tr.PX + tr.X0; h = (tr.EYE_Z - co[:, 2]) / tr.PX + tr.EYE_PX + tr.DY; co[:, 1] += tr.PX * np.interp(h, wb[:, 0], wb[:, 1]) * S_(220, 236, s) * (1 - S_(247, 266, s)) * S_(17, 26, d) * (1 - S_(42, 58, d))      # the ball of each wing reaches back over the cheek
    fo = np.array(tr.CHEEK_FOLD, float); s = (co[:, 1] - tr.Y0) / tr.PX + tr.X0; co += nr * (-.0007 * np.exp(-((s - np.interp(h, fo[:, 1], fo[:, 0])) / 3.2) ** 2) * S_(440, 450, h) * (1 - S_(474, 488, h)) * S_(38, 44, d) * (1 - S_(70, 84, d)))[:, None]
    line_ = np.array([(tr.py(a), tr.fz(b - tr.DY)) for a, b in tr.ALA_CREASE]); q = co[:, 1:]; dist = np.full(len(co), 9.0)
    for a, b in zip(line_[:-1], line_[1:]): t = np.clip(((q - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1); dist = np.minimum(dist, np.linalg.norm(q - a - t[:, None] * (b - a), axis=1))
    sl = np.array([(a * tr.PX, tr.fz(b)) for a, b in tr.SILL]); q2 = np.stack([np.abs(co[:, 0]), co[:, 2]], 1); ds = np.full(len(co), 9.0)
    for a, b in zip(sl[:-1], sl[1:]): t = np.clip(((q2 - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1); ds = np.minimum(ds, np.linalg.norm(q2 - a - t[:, None] * (b - a), axis=1))
    near_ = (np.abs(co[:, 1] - np.median(co[(ds < .002) & (co[:, 1] < -.150), 1])) < .006) & (co[:, 1] < -.150); roll = np.clip(1 - (ds / .0026) ** 2, 0, 1) ** 2 * near_
    co[:, 1] -= .0010 * roll; co[:, 2] += .0007 * roll
    side = S_(.008, .012, np.abs(co[:, 0])) * (1 - S_(.026, .030, np.abs(co[:, 0]))) * (co[:, 1] < -.150); co[:, 0] -= np.sign(co[:, 0]) * .0004 * np.clip(1 - (dist / .0034) ** 2, 0, 1) ** 2 * side      # the fold that rounds the ala off
    return co


def grown(on, edges, k):
    """the points on, and k rings of neighbours"""
    on = on.copy()
    for _ in range(k): g = on.copy(); g[edges[on[edges[:, 0]], 1]] = True; g[edges[on[edges[:, 1]], 0]] = True; on = g
    return on


def throat(co, edges):
    """one smooth round neck under the chin, in place of a thin ridge with deep hollows beside it"""
    co = co.copy(); n = len(co); T_ = np.array(tr.THROAT, float); C_ = np.array(tr.CREASE_LOW, float); cr = lambda d: np.interp(d, C_[:, 0], C_[:, 1])
    side = lambda c: (np.abs(c[:, 0]) / tr.PX, (c[:, 1] - tr.Y0) / tr.PX + tr.X0, (tr.EYE_Z - c[:, 2]) / tr.PX + tr.EYE_PX + tr.DY)
    front = lambda d, h: np.interp(h, T_[:, 1], T_[:, 0]) + 116 * (1 - np.sqrt(1 - np.minimum(d / 122, .97) ** 2))
    d, s, h = side(co); w = (1 - S_(82, 110, d)) * (1 - S_(690, 765, h)); hh = np.maximum(h, cr(d)); on = (s > front(d, hh) + .5) & (h > cr(d) - 34) & (s < 485) & (w > .01)
    seed = on & (np.abs(d - 20) < 14) & (np.abs(h - 680) < 25)
    while True:
        g = seed.copy(); a, b = edges[:, 0], edges[:, 1]; g[b[seed[a]]] = True; g[a[seed[b]]] = True; g &= on
        if g.sum() == seed.sum(): break
        seed = g
    on = seed; q = co.copy(); q[on, 1] = tr.py(front(d, hh)[on]); q[on, 2] = tr.fz(hh[on] - tr.DY); deg = np.maximum(np.bincount(edges.ravel(), minlength=n), 1)[:, None]
    for _ in range(80):
        m = np.zeros_like(q); np.add.at(m, edges[:, 0], q[edges[:, 1]]); np.add.at(m, edges[:, 1], q[edges[:, 0]]); q[on] = .4 * q[on] + .6 * (m / deg)[on]; d1, s1, h1 = side(q); low = on & (h1 > cr(d1) - 1); q[low, 1] = tr.py(front(d1, h1)[low])
    co += (q - co) * (w * on)[:, None]; d, s, h = side(co); print("throat points moved", int(on.sum()))
    co = smooth_area(co, edges, np.exp(-((h - cr(d)) / 9) ** 2) * (np.abs(s - front(d, cr(d))) < 26) * (d < 112), 8)
    neck = S_(4, 14, h - cr(d)) * (1 - S_(730, 765, h)) * (s < 470) * (d < 122); corner = np.exp(-((d - 104) / 20) ** 2 - ((h - 572) / 26) ** 2) * S_(372, 390, s) * (1 - S_(440, 462, s)) * grown(on, edges, 5)
    return smooth_area(co, edges, np.clip(.8 * neck + corner, 0, 1), 30)


def chin_out(co):
    """the solve leaves the chin some 5 mm behind the profile in the picture: bring it out to the traced line"""
    d = np.abs(co[:, 0]) / tr.PX; h = (tr.EYE_Z - co[:, 2]) / tr.PX + tr.EYE_PX; co = co.copy(); co[:, 1] -= .0046 * S_(546, 566, h) * (1 - S_(592, 622, h)) * (1 - S_(16, 74, d)) * (co[:, 1] < -.10); return co


def corner_tuck(co):
    """the skin at the inner eye corner may only just show in front of the eyeball, not swell over it"""
    px = tr.PX; bx, by, bf, br = tr.BALL; cy, cz = tr.py(bf) + br, tr.fz(by); up, lo = [np.array(sorted(q)) for q in (tr.LID_UP, tr.LID_LO)]
    d = np.abs(co[:, 0]) / px; y = (tr.EYE_Z - co[:, 2]) / px + tr.EYE_PX; h = br ** 2 - (np.abs(co[:, 0]) - bx * px) ** 2 - (co[:, 2] - cz) ** 2
    inside = (h > 0) & (d > 33) & (d < 62) & (y > np.interp(d, up[:, 0], up[:, 1]) + .3) & (y < np.interp(d, lo[:, 0], lo[:, 1]) - .3)
    ball = cy - np.sqrt(np.maximum(h, 0)); back = S_(41, 46, d); lim = ball - .0004 + back * .0024
    co = co.copy(); m = inside & (co[:, 1] < lim); co[m, 1] = lim[m]; print("corner points tucked", int(m.sum())); return co


def apply(me):
    """me: a mesh with a point float attribute 'ear' and colour 'c' -> refined in place"""
    bm = bmesh.new(); bm.from_mesh(me); jaw_edges(bm); lip_edges(bm); bm.normal_update(); bm.verts.index_update()
    co = np.array([v.co for v in bm.verts]); nr = np.array([v.normal for v in bm.verts]); edges = np.array([(e.verts[0].index, e.verts[1].index) for e in bm.edges]); lay = bm.verts.layers.float["ear"]; ear = np.array([v[lay] for v in bm.verts]); ln_ = bm.verts.layers.float["nos"]; nos = np.array([v[ln_] for v in bm.verts])
    co, cav = ear_shape(co, edges, ear, nr); co = nose_shape(co, edges, nos, nr); co = corner_tuck(co); co = chin_out(jaw_shape(co)); co = throat(co, edges); co, lu, lv, hollow = lip_shape(co, nr); kc = np.exp(-(((np.abs(co[:, 0]) - 61 * tr.PX) ** 2 + (co[:, 2] - tr.fz(514)) ** 2) / .0048 ** 2)) * (co[:, 1] < -.135); co = smooth_area(co, edges, kc, 30); co = smooth_area(co, edges, S_(2.5, 6, lv) * (1 - S_(20, 28, lv)) * (1 - S_(85, 100, np.abs(co[:, 0]) / tr.PX)) * S_(.1, .4, -nr[:, 1]) * (co[:, 1] < -.13), 14)
    low, u = signed(co[:, 1:], line()); on = (np.abs(low) < .0009) & (u > .12) & (u < .95) & (np.abs(co[:, 0]) > .012) & (co[:, 1] < -.04)
    cr = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge"); bm.edges.index_update()
    for e in bm.edges:
        if on[e.verts[0].index] and on[e.verts[1].index]: e[cr] = .55
    for v, p in zip(bm.verts, co): v.co = p
    bm.verts.index_update(); bm.to_mesh(me); bm.free(); me.update()
    at = me.color_attributes["c"]; c = np.empty(len(at.data) * 4); at.data.foreach_get("color", c); c = c.reshape(-1, 4); c[:, :3] *= (1 - np.array([.28, .45, .48]) * cav[:, None]); c = lip_paint(c, co, lu, lv, hollow); at.data.foreach_set("color", c.astype(np.float32).ravel())

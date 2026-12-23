"""3D parts for Unhinged Bald Sniper Dad Backup Dancer matching the 2D concept art 1:1:
- Tiny subtle balding stray side wisps (mostly shiny bald dome)
- Chunky crooked dark tortoiseshell round glasses w/ silver hinges, nose pads & glossy curved lenses
- Rumpled sweat-stained unbuttoned white short-sleeve collared button-up shirt (smooth torso BVH drape over
  his Peter-Griffin beer belly, open V-neck, folded shirt collar flaps, front placket + buttons, untucked hem flare,
  seamless short sleeves w/ small tear notch on right sleeve)
- Brown leather belt w/ beveled silver buckle, prong & 5 olive belt loops hugging waist below belly
- Classic brown leather penny loafers w/ dark rubber sole & heel, moc-toe apron, and penny saddle strap
- Olive-drab padded tactical canvas sling raycast flush onto the outer shirt surface (zero floating/clipping!)
  w/ shoulder pad and gunmetal adjustment buckles
- Detailed back-slung precision tactical sniper rifle (adjustable cheek-riser stock, pistol grip, receiver,
  bolt handle, box magazine, vented rail handguard, folding twin-leg bipod, fluted barrel + ported muzzle brake,
  and big variable tactical scope w/ turrets, rings & tinted lenses)."""
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# Acc atlas UV rectangles (x0, x1, y0, y1), v up — zero overlaps
RECT = dict(
    shirt=(0.00, 0.42, 0.56, 0.99),
    collar=(0.43, 0.68, 0.78, 0.99),
    button=(0.69, 0.80, 0.88, 0.99),
    glasses=(0.81, 0.99, 0.78, 0.99),
    belt=(0.43, 0.68, 0.56, 0.77),
    buckle=(0.69, 0.84, 0.56, 0.77),
    sling=(0.85, 0.99, 0.56, 0.77),
    sling_pad=(0.69, 0.84, 0.78, 0.87),
    loafer=(0.00, 0.36, 0.24, 0.55),
    loafer_sole=(0.37, 0.56, 0.24, 0.55),
    gun_metal=(0.57, 0.78, 0.24, 0.55),
    gun_fde=(0.79, 0.99, 0.24, 0.55),
    gun_grip=(0.00, 0.30, 0.01, 0.23),
    scope_lens=(0.31, 0.55, 0.01, 0.23),
    pants=(0.56, 0.99, 0.01, 0.23),
)
HAIR = (0.545, 0.995, 0.01, 0.70)


class P:
    def __init__(self, nb):
        self.v = []
        self.f = []
        self.u = []
        self.t = []
        self.w = []
        self.nb = nb

    def add(self, verts, faces, uvs, tag, w):
        b = len(self.v)
        self.v += [np.array(x, float) for x in verts]
        w = np.asarray(w, float)
        self.w += [w] * len(verts) if w.ndim == 1 else list(w)
        for f, u in zip(faces, uvs):
            self.f.append([b + i for i in f])
            self.u.append(u)
            self.t.append(tag)


def frame(d, up=(0, 0, 1)):
    d = np.asarray(d, float)
    d = d / max(np.linalg.norm(d), 1e-8)
    a = np.cross(up, d)
    if np.linalg.norm(a) < 1e-4:
        a = np.cross((0, 1, 0), d)
    a /= np.linalg.norm(a)
    return a, np.cross(d, a), d


def grid(p, rows, tag, w, rect, close=True, cap0=False, cap1=False, uoff=(0, 1), voff=(0, 1), flip=False):
    n = len(rows[0])
    m = len(rows)
    V = [q for r in rows for q in r]
    F, U = [], []
    x0, x1, y0, y1 = rect
    e = 0.004
    x0 += e
    x1 -= e
    y0 += e
    y1 -= e
    X = lambda u: x0 + (x1 - x0) * (uoff[0] + (uoff[1] - uoff[0]) * u)
    Y = lambda v: y0 + (y1 - y0) * (voff[0] + (voff[1] - voff[0]) * v)
    k = n if close else n - 1
    for i in range(m - 1):
        for j in range(k):
            j2 = (j + 1) % n
            f = [i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j]
            u = [
                (X(j / k), Y(i / (m - 1))),
                (X((j + 1) / k), Y(i / (m - 1))),
                (X((j + 1) / k), Y((i + 1) / (m - 1))),
                (X(j / k), Y((i + 1) / (m - 1))),
            ]
            F.append(f[::-1] if flip else f)
            U.append(u[::-1] if flip else u)
    for c, i in ((cap0, 0), (cap1, m - 1)):
        if c:
            f = [i * n + j for j in range(n)]
            u = [(X(0.5 + 0.4 * math.cos(2 * math.pi * j / n)), Y(0.5 + 0.4 * math.sin(2 * math.pi * j / n))) for j in range(n)]
            r = (i == 0) != flip
            F.append(f[::-1] if r else f)
            U.append(u[::-1] if r else u)
    if np.asarray(w).ndim == 2 and len(w) == m:
        w = np.repeat(np.asarray(w), n, 0)
    p.add(V, F, U, tag, w)


def torus(p, c, ax, R, r, tag, w, rect, n=18, k=6, sx=1.0, sy=1.0, up=(0, 0, 1)):
    a, b, d = frame(ax, up)
    rows = []
    for i in range(k + 1):
        t = 2 * math.pi * i / k
        rows.append([
            np.asarray(c) + (a * math.cos(q) * sx + b * math.sin(q) * sy) * (R + r * math.cos(t)) + d * r * math.sin(t)
            for q in np.linspace(0, 2 * math.pi, n, endpoint=False)
        ])
    n0 = len(p.v)
    grid(p, rows, tag, w, rect)
    for f in p.f[-n * k:]:
        for j in range(4):
            if f[j] >= n0 + n * k:
                f[j] -= n * k
    del p.v[n0 + n * k:]
    del p.w[n0 + n * k:]


def ball(p, c, r, tag, w, rect, n=8, m=5, sc=(1, 1, 1)):
    rows = [
        [
            np.asarray(c) + np.array([math.sin(t) * math.cos(q) * sc[0], math.sin(t) * math.sin(q) * sc[1], -math.cos(t) * sc[2]]) * r
            for q in np.linspace(0, 2 * math.pi, n, endpoint=False)
        ]
        for t in np.linspace(0.20, math.pi - 0.20, m)
    ]
    grid(p, rows, tag, w, rect, cap0=True, cap1=True)


def box(p, c, ax, size, tag, w, rect, up=(0, 0, 1)):
    a, b, d = frame(ax, up)
    sa, sb, sd = size
    c = np.asarray(c, float)
    rows = []
    for s_d in (-sd, sd):
        rows.append([
            c - a * sa - b * sb + d * s_d,
            c + a * sa - b * sb + d * s_d,
            c + a * sa + b * sb + d * s_d,
            c - a * sa + b * sb + d * s_d,
        ])
    grid(p, rows, tag, w, rect, close=True, cap0=True, cap1=True)


def cyl(p, p0, p1, r0, r1, tag, w, rect, k=12, cap0=True, cap1=True):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    a, b, _ = frame(p1 - p0, up=(0, 1, 0))
    rows = [
        [p0 + (a * math.cos(th) + b * math.sin(th)) * r0 for th in np.linspace(0, 2 * math.pi, k, endpoint=False)],
        [p1 + (a * math.cos(th) + b * math.sin(th)) * r1 for th in np.linspace(0, 2 * math.pi, k, endpoint=False)],
    ]
    grid(p, rows, tag, w, rect, cap0=cap0, cap1=cap1)


def curve(pts, n):
    pts = [np.asarray(q, float) for q in pts]
    q = [2 * pts[0] - pts[1]] + pts + [2 * pts[-1] - pts[-2]]
    out = []
    for t in np.linspace(0, len(pts) - 1, n):
        i = min(int(t), len(pts) - 2)
        u = t - i
        a, b, c, d = q[i:i + 4]
        out.append(0.5 * ((2 * b) + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return out


def tube(p, pts, r0, r1, tag, wf, rect, k=6, cap0=True, cap1=True, segs=None):
    C = curve(pts, segs if segs else max(6, len(pts) * 2))
    rows = []
    ws = []
    for i, c in enumerate(C):
        t = i / (len(C) - 1)
        d = C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]
        a_, b_, _ = frame(d, up=(0, 0, 1))
        r = r0 * (1 - t) + r1 * t
        rows.append([c + (a_ * math.cos(th) + b_ * math.sin(th)) * r for th in np.linspace(0, 2 * math.pi, k, endpoint=False)])
        ws.append(wf(c, t))
    grid(p, rows, tag, np.array(ws), rect, cap0=cap0, cap1=cap1)


def ribbon_surf(p, pts, norms, half_w, half_t, tag, wf, rect, cap0=True, cap1=True):
    """Flat strap whose thickness direction aligns with explicit surface normals norms[i]."""
    rows = []
    ws = []
    m = len(pts)
    for i in range(m):
        t = i / max(m - 1, 1)
        d = pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)]
        d /= max(np.linalg.norm(d), 1e-8)
        n = norms[i] - d * np.dot(norms[i], d)
        n /= max(np.linalg.norm(n), 1e-8)
        a_ = np.cross(d, n)
        a_ /= max(np.linalg.norm(a_), 1e-8)
        w_ = half_w(t) if callable(half_w) else half_w
        th_ = half_t(t) if callable(half_t) else half_t
        c = pts[i]
        rows.append([c - a_ * w_ + n * th_, c + a_ * w_ + n * th_, c + a_ * w_ - n * th_, c - a_ * w_ - n * th_])
        ws.append(wf(c, t))
    grid(p, rows, tag, np.array(ws), rect, close=True, cap0=cap0, cap1=cap1)


def lock(p, pts, width, thick, tag, wf, strip, n=7, k=4, out=None, tip=0.05):
    C = curve(pts, n)
    rows = []
    ws = []
    for i, c in enumerate(C):
        t = i / (n - 1)
        d = C[min(i + 1, n - 1)] - C[max(i - 1, 0)]
        d /= max(np.linalg.norm(d), 1e-8)
        o = np.asarray(out(c), float)
        o -= d * np.dot(o, d)
        o /= max(np.linalg.norm(o), 1e-6)
        a = np.cross(d, o)
        prof = max(tip, 1.0 - t ** 1.3)
        rows.append([c + a * math.cos(q) * width * prof + o * math.sin(q) * thick * prof for q in np.linspace(0, 2 * math.pi, k, endpoint=False)])
        ws.append(wf(c, t))
    x0, x1, y0, y1 = HAIR
    cw = (x1 - x0) / 4
    grid(p, rows, tag, np.array(ws), (x0 + cw * strip, x0 + cw * (strip + 1), y0, y1), cap1=True, flip=True)


def mhuv(c, sel):
    import mh
    V, VT, F, FT, G = mh.load_base()
    u = VT[FT[sel]].copy()
    for g in np.unique(G[sel]):
        m = G[sel] == g
        a = u[m]
        lo, hi = a.reshape(-1, 2).min(0), a.reshape(-1, 2).max(0)
        a = (a - lo) / np.maximum(hi - lo, 1e-6)
        a[..., 1] = a[..., 1] * 0.5 + (0.5 if g.endswith("2") else 0.0)
        u[m] = a
    return u


def build(c):
    T, BI, S, S0, F, G, HEAD, cz, ss, sk, SOLE = [
        c[k] for k in ("T", "BI", "S", "S0", "F", "G", "HEAD", "cz", "ss", "sk", "SOLE")
    ]
    EYE_L, EYE_R, EYE_Z, EYE_Y, HEAD_TOP, NECK_Z, MOUTH_Z, WAIST_Z0, HEM_Z0, ANKLE_Z0, HEAD_CY0 = [
        c[k] for k in ("EYE_L", "EYE_R", "EYE_Z", "EYE_Y", "HEAD_TOP", "NECK_Z", "MOUTH_Z", "WAIST_Z0", "HEM_Z0", "ANKLE_Z0", "HEAD_CY0")
    ]
    nb = len(BI)

    def B(**k):
        w = np.zeros(nb)
        for n, x in k.items():
            if n in BI:
                w[BI[n]] = x
        s = w.sum()
        return w / s if s > 0 else w

    sk_v = [v.co[:] for v in sk.data.vertices]
    sk_f = [tuple(p.vertices) for p in sk.data.polygons]
    bvh = BVHTree.FromPolygons(sk_v, sk_f)
    sk_w = np.zeros((len(sk.data.vertices), nb))
    for i, v in enumerate(sk.data.vertices):
        for g in v.groups:
            if g.group < nb:
                sk_w[i, g.group] = g.weight

    # Torso-only BVH excluding arms so shirt & sling drape smoothly over his big round belly!
    arm_cols = [BI[n + "_" + s] for n in ("upperarm", "lowerarm", "hand") for s in ("l", "r") if (n + "_" + s) in BI]
    v_arm = sk_w[:, arm_cols].sum(axis=1) > 0.35
    sk_f_torso = [f for f in sk_f if not any(v_arm[vi] for vi in f)]
    bvh_torso = BVHTree.FromPolygons(sk_v, sk_f_torso)

    def skinw(pt, tree=bvh):
        co, _, fi, _ = tree.find_nearest(Vector(pt))
        if fi is None:
            return B(spine_02=1)
        poly = sk.data.polygons[fi]
        ws = np.mean([sk_w[vi] for vi in poly.vertices], axis=0)
        s = ws.sum()
        return ws / s if s > 1e-6 else B(spine_02=1)

    def hit(orig, d, tree=bvh):
        h, n, _, _ = tree.ray_cast(Vector(orig), Vector(d))
        if h is None:
            h, n, _, _ = tree.find_nearest(Vector(orig))
        return np.array(h), np.array(n)

    hair = P(nb)
    acc = P(nb)
    glass = P(nb)
    hw = B(head=1.0)
    rw_gun = B(rifle=1.0)
    Cc = cz((0.0, HEAD_CY0, EYE_Z + 0.025))

    def on_skull(p, lift):
        d = np.asarray(p, float) - Cc
        d /= max(np.linalg.norm(d), 1e-8)
        h, _, _, _ = bvh.ray_cast(Vector(Cc + d * 0.45), Vector(-d))
        if h is None:
            h, _, _, _ = bvh.find_nearest(Vector(p))
        return np.array(h) + d * lift

    # ================================================================= 1. TINY STRAY BALD-SIDE WISPS (matching 2D concept!)
    for sx in (1, -1):
        for i_w, (z_off, y_off, L_w, up_w) in enumerate((
            (0.032, 0.024, 0.018, 0.010),
            (0.014, 0.056, 0.016, 0.005),
            (-0.008, 0.078, 0.014, -0.003),
        )):
            p0 = on_skull(cz((sx * 0.088, EYE_Y + y_off, EYE_Z + z_off)), 0.001)
            out_d = np.array([sx * 0.85, 0.25, 0.45])
            out_d /= np.linalg.norm(out_d)
            q = [p0 - out_d * 0.004, p0 + out_d * (L_w * 0.55) + np.array([0, 0, up_w * 0.4]), p0 + out_d * L_w + np.array([0, 0, up_w])]
            lock(hair, q, 0.0028, 0.0018, T["hair"], lambda a, b: hw, i_w % 4, n=6, k=4, out=lambda q_: q_ - Cc, tip=0.05)

    # ================================================================= 2. CROOKED DARK ROUND GLASSES + HINGES + LENSES
    el_s = S[np.unique(F[G == "helper-l-eye"])].mean(0)
    er_s = S[np.unique(F[G == "helper-r-eye"])].mean(0)
    g_y = float(min(el_s[1], er_s[1])) - 0.024
    # Askew/crooked tilt matching the unhinged concept art
    gl_c = np.array([float(el_s[0]) + 0.0045, g_y, float(el_s[2]) + 0.0028])
    gr_c = np.array([float(er_s[0]) - 0.0045, g_y, float(er_s[2]) - 0.0032])
    R_gl = 0.0265

    for sx, gc in ((1, gl_c), (-1, gr_c)):
        torus(acc, gc, (0, -1, 0), R_gl, 0.0046, T["glasses"], hw, RECT["glasses"], n=24, k=8, sx=1.06, sy=0.96)
        lens_rows = [
            [gc + np.array([math.cos(th) * r_ * 1.04, -0.0020 * (1 - r_ / R_gl), math.sin(th) * r_ * 0.94]) for th in np.linspace(0, 2 * math.pi, 18, endpoint=False)]
            for r_ in (R_gl * 0.90, R_gl * 0.48, R_gl * 0.08)
        ]
        grid(glass, lens_rows, T["glass"], hw, (0.04, 0.48, 0.04, 0.96), cap1=True)
        # Temple hinge + ear arm
        p_hg = gc + np.array([sx * (R_gl * 1.06 + 0.003), 0.003, 0.003])
        box(acc, p_hg, (0, 1, 0), (0.0042, 0.0032, 0.0048), T["buckle"], hw, RECT["buckle"])
        p_t0 = p_hg + np.array([sx * 0.002, 0.003, 0.0])
        p_t1 = np.array([sx * (abs(gc[0]) + R_gl + 0.022), gc[1] + 0.055, gc[2] + 0.002])
        p_t2 = np.array([sx * (abs(gc[0]) + R_gl + 0.020), gc[1] + 0.125, gc[2] - 0.002])
        p_t3 = np.array([sx * (abs(gc[0]) + R_gl + 0.014), gc[1] + 0.152, gc[2] - 0.028])
        tube(acc, [p_t0, p_t1, p_t2, p_t3], 0.0038, 0.0028, T["glasses"], lambda a, b: hw, RECT["glasses"], k=6)

    p_br_l = gl_c + np.array([-R_gl * 1.02, 0, 0.003])
    p_br_r = gr_c + np.array([R_gl * 1.02, 0, 0.003])
    p_br_m = 0.5 * (p_br_l + p_br_r) + np.array([0, -0.004, 0.005])
    tube(acc, [p_br_l, p_br_m, p_br_r], 0.0038, 0.0038, T["glasses"], lambda a, b: hw, RECT["glasses"], k=6)

    # ================================================================= 3. RUMPLED SWEAT-STAINED UNBUTTONED WHITE COLLARED SHIRT
    SH_L = HEAD["upperarm_l"]
    SH_R = HEAD["upperarm_r"]
    SH_Z_S = float(SH_L[2])
    SH_X_S = abs(float(SH_L[0]))
    SH_Y_S = float(SH_L[1])
    WAIST_Z_S = float(cz((0, 0, WAIST_Z0))[2])
    SHIRT_BOT_Z = WAIST_Z_S - 0.015  # sits right at/over the brown belt, untucked flap on front-left!

    n_ang = 48
    n_body = 13
    n_yoke = 4
    angs = np.linspace(math.pi, 3.0 * math.pi, n_ang, endpoint=False)  # back center = 0, front center = n_ang//2

    raw_rad = np.zeros((n_body, n_ang))
    z_grid = np.zeros((n_body, n_ang))
    for iz in range(n_body):
        tv = iz / (n_body - 1)
        r_cap = (SH_X_S + 0.025) if tv > 0.65 else 0.34
        for ia, a in enumerate(angs):
            d = np.array([math.sin(a), -math.cos(a), 0.0])
            # Partially untucked corner flapping down over left-front waist (+X front, a ~ 2*pi + 0.35)
            untuck = -0.055 * math.exp(-(((a - (2.0 * math.pi + 0.28)) / 0.34) ** 2))
            rumple_z = 0.008 * math.sin(a * 5.0 + 0.4) + 0.005 * math.cos(a * 9.0)
            z_lo = SHIRT_BOT_Z + untuck + rumple_z
            side_w = abs(math.sin(a)) ** 1.4
            z_sh_top = SH_Z_S + 0.022 + 0.022 * side_w - 0.012 * max(0.0, math.cos(a)) ** 1.6
            zz = z_lo * (1.0 - tv) + z_sh_top * tv
            z_grid[iz, ia] = zz
            h_, _ = hit(np.array([0.0, SH_Y_S, zz]) + d * 0.55, -d, tree=bvh_torso)
            r_hit = float(np.hypot(h_[0], h_[1] - SH_Y_S))
            r_min = (SH_X_S * 0.90 * side_w + 0.13 * (1.0 - side_w)) if tv > 0.65 else 0.11
            raw_rad[iz, ia] = min(max(r_hit, r_min), r_cap)

    smooth_rad = raw_rad.copy()
    for _ in range(3):
        smooth_rad = 0.25 * np.roll(smooth_rad, -1, axis=1) + 0.50 * smooth_rad + 0.25 * np.roll(smooth_rad, 1, axis=1)

    sh_rows = []
    sh_ws = []
    for iz in range(n_body):
        tv = iz / (n_body - 1)
        ring = []
        rw = []
        for ia, a in enumerate(angs):
            zz = z_grid[iz, ia]
            # Soft cotton drape over the beer belly with realistic rumpled horizontal creases
            crease = (0.0040 * math.sin(tv * 18.0 + a * 2.0) + 0.0030 * math.cos(a * 7.0)) * (1.0 - 0.55 * tv)
            drape = (0.016 * (1.0 - tv) + 0.011 * tv) + crease
            r_cur = smooth_rad[iz, ia] + drape
            pt = np.array([math.sin(a) * r_cur, SH_Y_S - math.cos(a) * r_cur, zz])
            ring.append(pt)
            rw.append(skinw(pt, tree=bvh_torso))
        sh_rows.append(ring)
        sh_ws.append(rw)

    # Shoulder yoke curving up to an unbuttoned open V-neck collar!
    neck_rx, neck_ry = 0.092, 0.095
    neck_ring = []
    for ia, a in enumerate(angs):
        # Deep crisp V-neck dip right at center front (cos(a) > 0) showing bare chest skin!
        v_dip = 0.072 * max(0.0, math.cos(a)) ** 3.2
        zn = SH_Z_S + 0.072 - v_dip
        nx_ = math.sin(a) * neck_rx
        ny_ = SH_Y_S - math.cos(a) * neck_ry
        h_n, _ = hit(np.array([nx_, ny_, zn]) + np.array([math.sin(a), -math.cos(a), 0.22]) * 0.30, np.array([-math.sin(a), math.cos(a), -0.22]), tree=bvh_torso)
        if np.hypot(h_n[0], h_n[1] - SH_Y_S) > np.hypot(nx_, ny_ - SH_Y_S) - 0.010:
            nx_, ny_ = h_n[0] + math.sin(a) * 0.012, h_n[1] - math.cos(a) * 0.012
        neck_ring.append(np.array([nx_, ny_, zn]))

    sh_edge = sh_rows[-1]
    for iy in range(1, n_yoke + 1):
        ty = iy / n_yoke
        ring = []
        rw = []
        for ia, a in enumerate(angs):
            p0 = sh_edge[ia]
            p1 = neck_ring[ia]
            p_cand = p0 * (1.0 - ty) + p1 * ty + np.array([0.0, 0.0, 0.018 * math.sin(ty * math.pi) * (0.35 + 0.65 * abs(math.sin(a)))])
            h_top, _ = hit(np.array([p_cand[0], p_cand[1], SH_Z_S + 0.110]), (0.0, 0.0, -1.0), tree=bvh_torso)
            if (SH_Z_S - 0.02) < h_top[2] < (SH_Z_S + 0.088) and p_cand[2] < h_top[2] + 0.012:
                p_cand[2] = h_top[2] + 0.012
            p_cand[2] = min(p_cand[2], SH_Z_S + 0.090)
            ring.append(p_cand)
            rw.append(skinw(p_cand, tree=bvh_torso))
        sh_rows.append(ring)
        sh_ws.append(rw)

    # Solidified rolled inner shirt hem
    hem_in = [np.array([q[0] * 0.94, SH_Y_S + (q[1] - SH_Y_S) * 0.94, q[2] + 0.006]) for q in sh_rows[0]]
    sh_rows_full = [hem_in] + sh_rows
    sh_ws_full = [sh_ws[0]] + sh_ws
    sh_w_flat = [w_ for rw in sh_ws_full for w_ in rw]
    shirt_v_start = len(acc.v)
    shirt_f_start = len(acc.f)
    grid(acc, sh_rows_full, T["shirt"], np.array(sh_w_flat), RECT["shirt"], close=True)
    # Build a BVH of the outer shirt so the canvas sling hugs it with ZERO gaps/clipping!
    bvh_shirt = BVHTree.FromPolygons(acc.v[shirt_v_start:], [[idx - shirt_v_start for idx in f] for f in acc.f[shirt_f_start:]])

    # Crisp folded dress-shirt collar flaps flanking the unbuttoned V-neck!
    col_ring = sh_rows[-1]
    # Back collar stand + turned-down pointed collar flaps on left & right of V-neck
    col_rows = [
        [q + np.array([0, 0, -0.006]) for q in col_ring],
        [q + np.array([0, 0, 0.024 * (1.0 - 0.65 * max(0.0, math.cos(angs[i])) ** 2)]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.06 for i, q in enumerate(col_ring)],
        [q + np.array([0, 0, -0.018 - 0.024 * max(0.0, math.cos(angs[i]))]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.24 for i, q in enumerate(col_ring)],
    ]
    col_w = [skinw(q, tree=bvh_torso) for r in col_rows for q in r]
    grid(acc, col_rows, T["collar"], np.array(col_w), RECT["collar"], close=True)

    # Center front shirt placket strip + 4 crisp buttons running down the belly!
    front_idx = n_ang // 2
    plack_pts = [sh_rows[iz][front_idx] + np.array([0.0, -0.004, 0.0]) for iz in range(1, n_body)]
    plack_norms = [np.array([0.0, -1.0, 0.0]) for _ in plack_pts]
    ribbon_surf(acc, plack_pts, plack_norms, 0.013, 0.0025, T["collar"], lambda c_, t_: skinw(c_, tree=bvh_torso), RECT["collar"])
    for iz_b in (2, 5, 8, 10):
        pb = sh_rows[iz_b][front_idx] + np.array([0.0, -0.007, 0.0])
        ball(acc, pb, 0.0065, T["button"], skinw(pb, tree=bvh_torso), RECT["button"], n=8, m=4, sc=(1.0, 0.42, 1.0))

    # Seamless short sleeves (with small classic notch on right sleeve matching concept art!)
    for s, sx in (("l", 1), ("r", -1)):
        p_sh = HEAD["upperarm_" + s]
        p_el = HEAD["lowerarm_" + s]
        sl_pts = [p_sh * (1 - t) + p_el * t for t in np.linspace(-0.18, 0.72, 10)]
        sl_rows = []
        sl_ws = []
        n_sl = 24
        for i_s, pt in enumerate(sl_pts):
            t = i_s / (len(sl_pts) - 1)
            d = sl_pts[min(i_s + 1, len(sl_pts) - 1)] - sl_pts[max(i_s - 1, 0)]
            a_, b_, _ = frame(d, up=(0, 0, 1))
            ring = []
            cap_taper = 0.85 + 0.15 * min(1.0, t / 0.25)
            for j in range(n_sl):
                ang = 2 * math.pi * j / n_sl
                rd = a_ * math.cos(ang) + b_ * math.sin(ang)
                notch = (-0.014 * math.exp(-((ang - 1.2) / 0.22) ** 2)) * (t ** 2) if s == "r" else 0.0
                r_sl = (0.088 + 0.014 * t + 0.003 * math.sin(ang * 4.0)) * cap_taper
                z_lift = 0.010 * max(0.0, rd[2]) * (1.0 - t)
                ring.append(pt + d * (notch / max(np.linalg.norm(d), 1e-6)) + rd * r_sl + np.array([0, 0, z_lift]))
            sl_rows.append(ring)
            sl_ws.append(B(**{"spine_03": max(0.0, 0.45 - t * 0.75), "clavicle_" + s: max(0.0, 0.35 - t * 0.45), "upperarm_" + s: min(1.0, 0.35 + t * 0.90)}))
        # Rolled cuff lip inside end of sleeve
        cuff_in = [sl_pts[-1] + (q - sl_pts[-1]) * 0.82 for q in sl_rows[-1]]
        sl_rows.append(cuff_in)
        sl_ws.append(sl_ws[-1])
        grid(acc, sl_rows, T["shirt"], np.array(sl_ws), RECT["shirt"], close=True)

    # ================================================================= 4. BROWN LEATHER BELT + SILVER BUCKLE + BELT LOOPS
    n_b = 40
    b_angs = np.linspace(0, 2 * math.pi, n_b, endpoint=False)
    b_pts = []
    for a in b_angs:
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        zb = WAIST_Z_S - 0.022 * float(ss(0.04, -0.10, -math.cos(a) * 0.15)) + 0.010 * float(ss(-0.02, 0.10, -math.cos(a) * 0.15))
        h_, _ = hit(np.array([0.0, SH_Y_S, zb]) + d * 0.50, -d, tree=bvh_torso)
        b_pts.append(h_ + d * 0.016)
    belt_rows = [
        [q + np.array([0, 0, -0.019]) - np.array([q[0], q[1] - SH_Y_S, 0]) * 0.03 for q in b_pts],
        [q + np.array([0, 0, -0.019]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.035 for q in b_pts],
        [q + np.array([0, 0, 0.019]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.035 for q in b_pts],
        [q + np.array([0, 0, 0.019]) - np.array([q[0], q[1] - SH_Y_S, 0]) * 0.03 for q in b_pts],
    ]
    belt_w = [skinw(q, tree=bvh_torso) for r in belt_rows for q in r]
    grid(acc, belt_rows, T["belt"], np.array(belt_w), RECT["belt"], close=True)

    # Silver rectangular buckle + prong centered at front (a = 0 -> index 0)
    p_bk = b_pts[0] + np.array([0.0, -0.007, 0.0])
    w_bk = skinw(p_bk, tree=bvh_torso)
    box(acc, p_bk + np.array([-0.024, 0, 0]), (0, -1, 0), (0.005, 0.023, 0.005), T["buckle"], w_bk, RECT["buckle"])
    box(acc, p_bk + np.array([0.024, 0, 0]), (0, -1, 0), (0.005, 0.023, 0.005), T["buckle"], w_bk, RECT["buckle"])
    box(acc, p_bk + np.array([0, 0, 0.021]), (0, -1, 0), (0.028, 0.005, 0.005), T["buckle"], w_bk, RECT["buckle"])
    box(acc, p_bk + np.array([0, 0, -0.021]), (0, -1, 0), (0.028, 0.005, 0.005), T["buckle"], w_bk, RECT["buckle"])
    box(acc, p_bk + np.array([0.004, -0.002, 0]), (1, 0, 0), (0.003, 0.003, 0.022), T["buckle"], w_bk, RECT["buckle"])

    # 5 olive chino belt loops around waist
    for idx_l in (4, 11, 20, 29, 36):
        ql = b_pts[idx_l]
        od = np.array([ql[0], ql[1] - SH_Y_S, 0.0])
        od /= max(np.linalg.norm(od), 1e-6)
        box(acc, ql + od * 0.007, od, (0.008, 0.024, 0.005), T["pants"], skinw(ql, tree=bvh_torso), RECT["pants"])

    # ================================================================= 5. CLASSIC BROWN LEATHER PENNY LOAFERS
    for s, sx in (("l", 1), ("r", -1)):
        fj = HEAD["foot_" + s]
        shin = HEAD["calf_" + s]
        ax_ = float(fj[0])
        ot = sx * 0.14
        wfoot = B(**{"foot_" + s: 1.0})

        def pl(x, y, z):
            return np.array([ax_ + x * math.cos(ot) - y * math.sin(ot), fj[1] - 0.026 + x * math.sin(ot) + y * math.cos(ot), z])

        cy = lambda y: 0.056 - 0.007 * ss(-0.04, 0.04, y) + 0.006 * ss(-0.04, -0.15, y)
        n_s = 28
        out = []
        for i in range(n_s):
            t = 2 * math.pi * i / n_s
            yy = math.cos(t)
            y = (0.072 if yy > 0 else 0.185) * np.sign(yy) * abs(yy) ** 0.85
            x = math.sin(t)
            x = np.sign(x) * abs(x) ** 0.78 * cy(y)
            out.append((x, y))

        def s_ring(k, z_lvl):
            return [pl(x * k, y * k, z_lvl + 0.005 * float(ss(-0.12, -0.185, y))) for x, y in out]

        # Dark brown stacked loafer sole with slight heel lift
        sole_rows = [
            s_ring(0.95, 0.0),
            s_ring(1.03, 0.004),
            s_ring(1.04, SOLE * 0.60),
            s_ring(1.01, SOLE + 0.002),
            s_ring(0.88, SOLE + 0.002),
        ]
        grid(acc, sole_rows, T["loafer_sole"], wfoot, RECT["loafer_sole"], cap0=True)

        # Smooth rounded leather penny-loafer upper
        n_u = 24
        T0 = [2 * math.pi * i / n_u for i in range(n_u)]
        O = []
        for t in T0:
            yy = math.cos(t)
            y = (0.072 if yy > 0 else 0.185) * np.sign(yy) * abs(yy) ** 0.85
            x = math.sin(t)
            O.append((np.sign(x) * abs(x) ** 0.78 * cy(y), y))

        z_lo_top = SOLE + 0.068

        def lo_ring(z):
            r = 0.048
            k = (z - fj[2]) / max(shin[2] - fj[2], 1e-4)
            cc = fj + (shin - fj) * k + np.array([0, 0.004, 0])
            cc[2] = z
            return [cc + np.array([math.sin(t) * r * 0.98, math.cos(t) * r * 1.12, -0.012 * max(0.0, -math.cos(t))]) for t in T0]

        rows_lo = []
        top_lo = lo_ring(z_lo_top)
        for u in (0.0, 0.25, 0.50, 0.76, 1.0):
            r = []
            for (x, y), q3 in zip(O, top_lo):
                p0 = pl(x * 0.97, y * 0.97, SOLE - 0.002 + 0.004 * float(ss(-0.12, -0.185, y)))
                toe = float(ss(-0.02, -0.16, y))
                p1 = p0 + np.array([0, 0, 0.028 + 0.012 * toe])
                p2 = p0 + (q3 - p0) * np.array([0.55, 0.55, 0]) + np.array([0, 0, 0.038 + 0.006 * (1 - toe)])
                r.append(p0 * (1 - u) ** 3 + 3 * p1 * u * (1 - u) ** 2 + 3 * p2 * u * u * (1 - u) + q3 * u ** 3)
            rows_lo.append(r)
        grid(acc, rows_lo, T["loafer"], wfoot, RECT["loafer"], flip=True)

        # Penny-loafer leather saddle strap across instep + raised moc-toe horseshoe ridge!
        saddle_pts = [
            pl(-0.056, -0.068, SOLE + 0.018),
            pl(-0.042, -0.072, SOLE + 0.050),
            pl(0.0, -0.076, SOLE + 0.062),
            pl(0.042, -0.072, SOLE + 0.050),
            pl(0.056, -0.068, SOLE + 0.018),
        ]
        saddle_ns = [np.array([0, -0.35, 0.94]) for _ in saddle_pts]
        ribbon_surf(acc, saddle_pts, saddle_ns, 0.018, 0.0038, T["loafer"], lambda a, b: wfoot, RECT["loafer"])
        moc_pts = [
            pl(-0.036, -0.088, SOLE + 0.048),
            pl(-0.034, -0.145, SOLE + 0.038),
            pl(0.0, -0.162, SOLE + 0.034),
            pl(0.034, -0.145, SOLE + 0.038),
            pl(0.036, -0.088, SOLE + 0.048),
        ]
        tube(acc, moc_pts, 0.0036, 0.0036, T["loafer_sole"], lambda a, b: wfoot, RECT["loafer_sole"], k=5, segs=12)

    # ================================================================= 6. OLIVE-DRAB PADDED CANVAS SLING (RAYCAST FLUSH ON SHIRT!)
    # Runs over RIGHT shoulder (-X), diagonally across chest & round belly to LEFT waist (+X), and wraps behind back!
    sling_raw = []
    # Front diagonal sweep: right shoulder (-0.15, top) -> center chest -> left belly -> left hip (+X)
    n_sl_f = 18
    for i in range(n_sl_f):
        t = i / (n_sl_f - 1)
        x_s = -0.155 * (1.0 - t) + 0.215 * t
        z_s = (SH_Z_S + 0.068) * (1.0 - t) + (WAIST_Z_S + 0.025) * t
        # Raycast onto outer shirt surface from front-side direction!
        ang_s = math.atan2(x_s, 0.22)
        d_out = np.array([math.sin(ang_s), -math.cos(ang_s), 0.18 * (1.0 - t)])
        d_out /= np.linalg.norm(d_out)
        h_sh, n_sh, _, _ = bvh_shirt.ray_cast(Vector(np.array([x_s, SH_Y_S, z_s]) + d_out * 0.45), Vector(-d_out))
        if h_sh is None:
            h_sh, n_sh, _, _ = bvh_shirt.find_nearest(Vector(np.array([x_s, SH_Y_S - 0.22, z_s])))
        n_v = np.array(n_sh, float)
        if np.dot(n_v, d_out) < 0:
            n_v = -n_v
        sling_raw.append((np.array(h_sh) + n_v * 0.008, n_v))

    # Over-shoulder cap connecting back of right shoulder (-X, +Y) to front of right shoulder
    sh_cap = []
    for t in np.linspace(0.0, 1.0, 7)[:-1]:
        y_s = (SH_Y_S + 0.14) * (1.0 - t) + (SH_Y_S - 0.04) * t
        h_t, n_t, _, _ = bvh_shirt.ray_cast(Vector((-0.155, y_s, SH_Z_S + 0.28)), Vector((0, 0, -1)))
        if h_t is None:
            h_t, n_t, _, _ = bvh_shirt.find_nearest(Vector((-0.155, y_s, SH_Z_S + 0.06)))
        n_v = np.array(n_t, float)
        if n_v[2] < 0:
            n_v = -n_v
        sh_cap.append((np.array(h_t) + n_v * 0.008, n_v))

    # Back wrap from left hip (+X) diagonally across back to right back shoulder (-X)
    back_wrap = []
    for t in np.linspace(0.0, 1.0, 14)[1:-1]:
        x_s = 0.215 * (1.0 - t) + (-0.155) * t
        z_s = (WAIST_Z_S + 0.025) * (1.0 - t) + (SH_Z_S + 0.045) * t
        d_bk = np.array([x_s * 1.4, 0.35, 0.0])
        d_bk /= max(np.linalg.norm(d_bk), 1e-6)
        h_b, n_b, _, _ = bvh_shirt.ray_cast(Vector(np.array([0.0, SH_Y_S, z_s]) + d_bk * 0.55), Vector(-d_bk))
        if h_b is None:
            h_b, n_b, _, _ = bvh_shirt.find_nearest(Vector((x_s, SH_Y_S + 0.18, z_s)))
        n_v = np.array(n_b, float)
        if np.dot(n_v, d_bk) < 0:
            n_v = -n_v
        back_wrap.append((np.array(h_b) + n_v * 0.009, n_v))

    all_sling = sh_cap + sling_raw + back_wrap + [sh_cap[0]]
    sl_pts_c = [q[0] for q in all_sling]
    sl_ns_c = [q[1] for q in all_sling]
    ribbon_surf(acc, sl_pts_c, sl_ns_c, 0.022, 0.0055, T["sling"], lambda c_, t_: skinw(c_, tree=bvh_torso), RECT["sling"], cap0=False, cap1=False)

    # Padded shoulder cushion over right collarbone/chest (indices 4..12) + 2 tactical slider buckles!
    pad_pts = [q[0] + q[1] * 0.004 for q in all_sling[4:12]]
    pad_ns = [q[1] for q in all_sling[4:12]]
    ribbon_surf(acc, pad_pts, pad_ns, 0.032, 0.0085, T["sling_pad"], lambda c_, t_: skinw(c_, tree=bvh_torso), RECT["sling_pad"])
    for idx_sb in (12, 16):
        psb, nsb = all_sling[idx_sb]
        box(acc, psb + nsb * 0.005, nsb, (0.026, 0.015, 0.006), T["gun_metal"], skinw(psb, tree=bvh_torso), RECT["gun_metal"])

    # ================================================================= 7. DETAILED PRECISION TACTICAL SNIPER RIFLE ON BACK
    # Local rifle coordinate frame:
    #   origin O_r behind right back/shoulder
    #   u_len = direction from buttstock -> muzzle (up & slightly outward to -X right shoulder, matching concept art!)
    #   u_up  = top-of-receiver/scope direction (pointing back-left away from back)
    #   u_rt  = thickness normal
    O_r = np.array([-0.15, SH_Y_S + 0.215, SH_Z_S - 0.04])
    u_len = np.array([-0.40, 0.04, 0.915])
    u_len /= np.linalg.norm(u_len)
    u_rt = np.cross(u_len, np.array([0.0, 1.0, 0.0]))
    u_rt /= np.linalg.norm(u_rt)
    u_up = np.cross(u_rt, u_len)
    u_up /= np.linalg.norm(u_up)

    def rpt(s_len, s_up=0.0, s_rt=0.0):
        return O_r + u_len * s_len + u_up * s_up + u_rt * s_rt

    def rbox(s_len, s_up, s_rt, half_l, half_u, half_r, tag, rect):
        box(acc, rpt(s_len, s_up, s_rt), u_len, (half_r, half_u, half_l), tag, rw_gun, rect, up=u_up)

    # (a) Adjustable precision FDE/olive sniper buttstock (s_len = -0.46..-0.12)
    rbox(-0.29, -0.022, 0.0, 0.165, 0.056, 0.022, T["gun_fde"], RECT["gun_fde"])
    # Raised black cheek rest on top of stock + thick rubber recoil buttpad
    rbox(-0.26, 0.040, 0.0, 0.088, 0.020, 0.024, T["gun_grip"], RECT["gun_grip"])
    rbox(-0.465, -0.022, 0.0, 0.016, 0.062, 0.024, T["gun_grip"], RECT["gun_grip"])
    # Ergonomic black pistol grip jutting down-back from receiver
    cyl(acc, rpt(-0.11, -0.035, 0.0), rpt(-0.16, -0.125, 0.0), 0.019, 0.016, T["gun_grip"], rw_gun, RECT["gun_grip"], k=10)

    # (b) Upper & lower receiver (s_len = -0.12..+0.16) + bolt handle + detachable box magazine
    rbox(0.02, 0.008, 0.0, 0.145, 0.044, 0.024, T["gun_metal"], RECT["gun_metal"])
    # Picatinny top rail along receiver + handguard
    rbox(0.16, 0.056, 0.0, 0.255, 0.010, 0.015, T["gun_metal"], RECT["gun_metal"])
    # Tactical bolt handle sticking cleanly out the side
    cyl(acc, rpt(-0.04, 0.018, 0.022), rpt(-0.06, 0.010, 0.062), 0.006, 0.005, T["gun_metal"], rw_gun, RECT["gun_metal"], k=8)
    ball(acc, rpt(-0.062, 0.008, 0.066), 0.011, T["gun_grip"], rw_gun, RECT["gun_grip"], n=8, m=5)
    # Box magazine jutting cleanly from bottom of receiver (prominent silhouette detail!)
    rbox(0.06, -0.095, 0.0, 0.048, 0.078, 0.018, T["gun_metal"], RECT["gun_metal"])

    # (c) Vented FDE/olive M-LOK / quad-rail tactical handguard (s_len = +0.16..+0.42)
    rbox(0.29, 0.008, 0.0, 0.135, 0.036, 0.026, T["gun_fde"], RECT["gun_fde"])
    # Side accessory rails
    for sg in (-1, 1):
        rbox(0.29, 0.008, sg * 0.028, 0.115, 0.012, 0.006, T["gun_metal"], RECT["gun_metal"])

    # (d) Long heavy fluted precision barrel + ported rectangular muzzle brake (s_len = +0.42..+0.84)
    cyl(acc, rpt(0.41, 0.014, 0.0), rpt(0.76, 0.014, 0.0), 0.016, 0.013, T["gun_metal"], rw_gun, RECT["gun_metal"], k=12)
    rbox(0.80, 0.014, 0.0, 0.044, 0.020, 0.018, T["gun_metal"], RECT["gun_metal"])

    # (e) Folding twin-leg tactical bipod mounted under handguard (folded forward like concept art!)
    rbox(0.36, -0.042, 0.0, 0.024, 0.018, 0.022, T["gun_metal"], RECT["gun_metal"])
    for sg in (-1, 1):
        cyl(acc, rpt(0.37, -0.052, sg * 0.018), rpt(0.58, -0.068, sg * 0.030), 0.009, 0.008, T["gun_metal"], rw_gun, RECT["gun_metal"], k=8)
        ball(acc, rpt(0.59, -0.070, sg * 0.031), 0.014, T["gun_grip"], rw_gun, RECT["gun_grip"], n=8, m=4)

    # (f) Large precision variable tactical scope + dual mount rings + elevation/windage turrets + blue-tinted lenses!
    for s_ring in (-0.01, 0.13):
        rbox(s_ring, 0.088, 0.0, 0.016, 0.028, 0.022, T["gun_metal"], RECT["gun_metal"])
    # Main 34mm scope tube, flared ocular eyepiece (rear), big flared objective bell (front)
    cyl(acc, rpt(-0.08, 0.116, 0.0), rpt(0.18, 0.116, 0.0), 0.020, 0.020, T["gun_metal"], rw_gun, RECT["gun_metal"], k=14)
    cyl(acc, rpt(-0.17, 0.116, 0.0), rpt(-0.08, 0.116, 0.0), 0.029, 0.022, T["gun_metal"], rw_gun, RECT["gun_metal"], k=14)
    cyl(acc, rpt(0.18, 0.116, 0.0), rpt(0.31, 0.116, 0.0), 0.021, 0.036, T["gun_metal"], rw_gun, RECT["gun_metal"], k=16)
    # Scope elevation & windage turret knobs
    cyl(acc, rpt(0.06, 0.136, 0.0), rpt(0.06, 0.158, 0.0), 0.013, 0.012, T["gun_grip"], rw_gun, RECT["gun_grip"], k=10)
    cyl(acc, rpt(0.06, 0.116, 0.018), rpt(0.06, 0.116, 0.040), 0.011, 0.010, T["gun_grip"], rw_gun, RECT["gun_grip"], k=10)
    # Tinted optical lenses on front & rear scope bells
    cyl(acc, rpt(0.308, 0.116, 0.0), rpt(0.314, 0.116, 0.0), 0.031, 0.031, T["scope_lens"], rw_gun, RECT["scope_lens"], k=16)
    cyl(acc, rpt(-0.174, 0.116, 0.0), rpt(-0.168, 0.116, 0.0), 0.024, 0.024, T["scope_lens"], rw_gun, RECT["scope_lens"], k=14)

    # ================================================================= 8. SUBTLE NATURAL LASHES
    lsel = np.isin(G, ["helper-l-eyelashes-1", "helper-r-eyelashes-1", "helper-l-eyelashes-2", "helper-r-eyelashes-2"])
    lf = F[lsel]
    lu = mhuv(c, lsel)
    ids = np.unique(lf)
    inv = {i: k for k, i in enumerate(ids)}
    LV = S[ids].copy()
    lash = c["make"](
        "Lashes", LV, [[inv[i] for i in f] for f in lf], list(lu), [T["lash"]] * len(lf),
        S0[ids], np.tile(B(head=1), (len(ids), 1)), {k: d[ids] for k, d in c["face_d"].items()},
    )

    o1 = c["make"]("Hair", hair.v, hair.f, hair.u, hair.t, hair.v, np.array(hair.w))
    o2 = c["make"]("Acc", acc.v, acc.f, acc.u, acc.t, acc.v, np.array(acc.w))
    o3 = c["make"]("Glass", glass.v, glass.f, glass.u, glass.t, glass.v, np.array(glass.w))
    return [o1, o2, o3, lash]

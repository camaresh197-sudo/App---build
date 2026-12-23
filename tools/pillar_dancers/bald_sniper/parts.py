"""3D parts for Unhinged Bald Sniper Dad Backup Dancer (v3) matching the 2D concept art 1:1:
- Crooked dark tortoiseshell round glasses w/ silver hinges & glossy curved lenses
- Open C-shaped folded dress-shirt collar (zero spikes!) + front button placket & 4 buttons snapped to surface-cut shirt
- Brown leather belt w/ silver rectangular buckle, prong & 5 fitted olive belt loops hugging exact waistband
- Classic brown leather penny loafers w/ dark rubber soles, moc-toe ridge & penny saddle straps
- Stocky, accurately proportioned (1.08m) side-flat tactical sniper rifle resting snugly against his back:
  scope inward-up beside neck, bipod/mag/grip outward past right shoulder, chunky cheek-riser stock,
  vented FDE handguard, heavy bull barrel + 3-port brake, large tactical scope, and twin swivel D-rings
- Flush-draped 40-point olive canvas sling terminating cleanly at rifle swivels w/ tapered shoulder pad & flat tangent-aligned slider buckle."""
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# Acc atlas UV rectangles (x0, x1, y0, y1), v up — zero overlaps
RECT = dict(
    collar=(0.00, 0.34, 0.72, 0.99),
    button=(0.35, 0.48, 0.84, 0.99),
    glasses=(0.49, 0.74, 0.72, 0.99),
    belt=(0.75, 0.99, 0.72, 0.99),
    buckle=(0.35, 0.48, 0.72, 0.83),
    sling=(0.00, 0.34, 0.48, 0.71),
    sling_pad=(0.35, 0.60, 0.48, 0.71),
    pants=(0.61, 0.99, 0.48, 0.71),
    loafer=(0.00, 0.36, 0.24, 0.47),
    loafer_sole=(0.37, 0.56, 0.24, 0.47),
    gun_metal=(0.57, 0.78, 0.24, 0.47),
    gun_fde=(0.79, 0.99, 0.24, 0.47),
    gun_grip=(0.00, 0.36, 0.01, 0.23),
    scope_lens=(0.37, 0.70, 0.01, 0.23),
)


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
    """Flat strap whose thickness aligns with explicit surface normals norms[i]."""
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
    SH_Z0_RAW, SH_Y0_RAW, GUT_ZC0 = c["SH_Z0_RAW"], c["SH_Y0_RAW"], c["GUT_ZC0"]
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
    sk_tag = np.zeros(len(sk.data.polygons), int)
    sk.data.attributes["tag"].data.foreach_get("value", sk_tag)

    sk_w = np.zeros((len(sk.data.vertices), nb))
    for i, v in enumerate(sk.data.vertices):
        for g in v.groups:
            if g.group < nb:
                sk_w[i, g.group] = g.weight

    # Exact subset BVHs built from the actual surface-cut Shirt and Pants faces!
    arm_prefixes = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")
    arm_cols = [BI[n] for n in BI if n.startswith(arm_prefixes)]
    v_arm = sk_w[:, arm_cols].sum(axis=1) > 0.35

    sk_f_shirt_torso = [sk_f[i] for i in range(len(sk_f)) if sk_tag[i] == T["shirt"] and not any(v_arm[vi] for vi in sk_f[i])]
    sk_f_pants = [sk_f[i] for i in range(len(sk_f)) if sk_tag[i] == T["pants"]]
    sk_f_body = [sk_f[i] for i in range(len(sk_f)) if not any(v_arm[vi] for vi in sk_f[i])]

    bvh_shirt = BVHTree.FromPolygons(sk_v, sk_f_shirt_torso)
    bvh_pants = BVHTree.FromPolygons(sk_v, sk_f_pants)
    bvh_body = BVHTree.FromPolygons(sk_v, sk_f_body)

    def skinw(pt, tree=bvh_body, faces=sk_f_body):
        co, _, fi, _ = tree.find_nearest(Vector(pt))
        if fi is None:
            return B(spine_02=1)
        ws = np.mean([sk_w[vi] for vi in faces[fi]], axis=0)
        s = ws.sum()
        return ws / s if s > 1e-6 else B(spine_02=1)

    def skinw_shirt(pt):
        return skinw(pt, tree=bvh_shirt, faces=sk_f_shirt_torso)

    def skinw_pants(pt):
        return skinw(pt, tree=bvh_pants, faces=sk_f_pants)

    SH_L = HEAD["upperarm_l"]
    SH_Z_S = float(SH_L[2])
    SH_Y_S = float(SH_L[1])
    WAIST_Z_S = float(cz((0, 0, WAIST_Z0))[2])
    GUT_Z_S = float(cz((0, 0, GUT_ZC0))[2])

    hair = P(nb)
    acc = P(nb)
    glass = P(nb)
    hw = B(head=1.0)
    rw_gun = B(rifle=1.0)
    Cc = cz((0.0, HEAD_CY0, EYE_Z + 0.025))

    # ================================================================= 1. TINY HIDDEN DUMMY HAIR (cleanly bald!)
    ball(hair, Cc, 0.001, T["hair"], hw, (0.56, 0.62, 0.05, 0.12), n=4, m=3)

    # ================================================================= 2. CROOKED DARK TORTOISESHELL ROUND GLASSES
    el_s = S[np.unique(F[G == "helper-l-eye"])].mean(0)
    er_s = S[np.unique(F[G == "helper-r-eye"])].mean(0)
    g_y = float(min(el_s[1], er_s[1])) - 0.023
    # Askew/crooked tilt matching the unhinged concept art, seated cleanly below the arched brows!
    gl_c = np.array([float(el_s[0]) + 0.0040, g_y, float(el_s[2]) + 0.0022])
    gr_c = np.array([float(er_s[0]) - 0.0040, g_y, float(er_s[2]) - 0.0026])
    R_gl = 0.0255

    for sx, gc in ((1, gl_c), (-1, gr_c)):
        torus(acc, gc, (0, -1, 0), R_gl, 0.0044, T["glasses"], hw, RECT["glasses"], n=24, k=8, sx=1.06, sy=0.95)
        lens_rows = [
            [gc + np.array([math.cos(th) * r_ * 1.04, -0.0020 * (1 - r_ / R_gl), math.sin(th) * r_ * 0.93]) for th in np.linspace(0, 2 * math.pi, 18, endpoint=False)]
            for r_ in (R_gl * 0.90, R_gl * 0.48, R_gl * 0.08)
        ]
        grid(glass, lens_rows, T["glass"], hw, (0.04, 0.48, 0.04, 0.96), cap1=True)
        p_hg = gc + np.array([sx * (R_gl * 1.06 + 0.003), 0.003, 0.003])
        box(acc, p_hg, (0, 1, 0), (0.0040, 0.0030, 0.0045), T["buckle"], hw, RECT["buckle"])
        p_t0 = p_hg + np.array([sx * 0.002, 0.003, 0.0])
        p_t1 = np.array([sx * (abs(gc[0]) + R_gl + 0.022), gc[1] + 0.055, gc[2] + 0.002])
        p_t2 = np.array([sx * (abs(gc[0]) + R_gl + 0.020), gc[1] + 0.125, gc[2] - 0.002])
        p_t3 = np.array([sx * (abs(gc[0]) + R_gl + 0.014), gc[1] + 0.152, gc[2] - 0.028])
        tube(acc, [p_t0, p_t1, p_t2, p_t3], 0.0036, 0.0026, T["glasses"], lambda a, b: hw, RECT["glasses"], k=6)

    p_br_l = gl_c + np.array([-R_gl * 1.02, 0, 0.003])
    p_br_r = gr_c + np.array([R_gl * 1.02, 0, 0.003])
    p_br_m = 0.5 * (p_br_l + p_br_r) + np.array([0, -0.004, 0.005])
    tube(acc, [p_br_l, p_br_m, p_br_r], 0.0036, 0.0036, T["glasses"], lambda a, b: hw, RECT["glasses"], k=6)

    # ================================================================= 3. OPEN C-SHAPED DRESS COLLAR + PLACKET + 4 BUTTONS
    # Open strip from front-left V-neck edge (+0.28 rad) around back (pi) to front-right (-0.28 rad): ZERO V-cusp spikes!
    n_col = 32
    col_angs = np.linspace(0.28, 2.0 * math.pi - 0.28, n_col)
    col_base = []
    col_nrm = []
    for a in col_angs:
        z_n0 = max(SH_Z0_RAW - 0.055, (NECK_Z - 0.012) - 0.092 * max(0.0, math.cos(a)) ** 2.2)
        p_est = cz((math.sin(a) * 0.092, SH_Y0_RAW - math.cos(a) * 0.092, z_n0))
        h_, n_, _, _ = bvh_shirt.find_nearest(Vector(p_est))
        h_v, n_v = np.array(h_, float), np.array(n_, float)
        d_rad = np.array([math.sin(a), -math.cos(a), 0.0])
        if np.dot(n_v, d_rad) < 0:
            n_v = -n_v
        col_base.append(h_v + n_v * 0.004)
        col_nrm.append(n_v)

    # Smooth collar base & normals
    for _ in range(3):
        nb_ = col_base.copy()
        nn_ = col_nrm.copy()
        for i in range(1, n_col - 1):
            nb_[i] = 0.25 * col_base[i - 1] + 0.50 * col_base[i] + 0.25 * col_base[i + 1]
            v_n = 0.25 * col_nrm[i - 1] + 0.50 * col_nrm[i] + 0.25 * col_nrm[i + 1]
            nn_[i] = v_n / max(np.linalg.norm(v_n), 1e-6)
        col_base, col_nrm = nb_, nn_

    col_rows = [[], [], []]
    for i, a in enumerate(col_angs):
        q = col_base[i]
        nv = col_nrm[i]
        # Soft pointed flap near front ends (t_front near 1), compact rolled band at back neck
        front_f = max(0.0, math.cos(a))
        lift = 0.018 * (1.0 - 0.45 * front_f)
        flap_len = 0.026 + 0.022 * front_f
        rad_out = np.array([math.sin(a), -math.cos(a), 0.0])
        # Row 0: tucked cleanly on neckline; Row 1: collar fold crest; Row 2: soft flat collar point resting on chest!
        col_rows[0].append(q - np.array([0, 0, 0.005]))
        col_rows[1].append(q + np.array([0, 0, lift]) + rad_out * 0.008)
        p_tip = q + rad_out * (flap_len * 0.72) + np.array([0, 0, -flap_len * 0.70])
        ht, nt, _, _ = bvh_shirt.find_nearest(Vector(p_tip))
        ht_v = np.array(ht, float)
        nt_v = np.array(nt, float)
        if np.dot(nt_v, rad_out) < 0:
            nt_v = -nt_v
        # Keep collar tip resting snugly right outside the shirt surface!
        p_tip_surf = ht_v + nt_v * 0.007
        col_rows[2].append(0.55 * p_tip_surf + 0.45 * p_tip)

    col_w = [skinw_shirt(q) for r in col_rows for q in r]
    grid(acc, col_rows, T["collar"], np.array(col_w), RECT["collar"], close=False)

    # Center front shirt placket & 4 crisp buttons snapped flush onto the surface-cut shirt!
    z_pl_hi = float(cz((0, -0.10, SH_Z0_RAW - 0.055))[2])
    z_pl_lo = WAIST_Z_S - 0.010
    pl_pts, pl_ns = [], []
    for zz in np.linspace(z_pl_lo, z_pl_hi, 14):
        h_, n_, _, _ = bvh_shirt.ray_cast(Vector((0.0, SH_Y_S - 0.55, zz)), Vector((0.0, 1.0, 0.0)))
        if h_ is None:
            h_, n_, _, _ = bvh_shirt.find_nearest(Vector((0.0, SH_Y_S - 0.28, zz)))
        hv, nv = np.array(h_, float), np.array(n_, float)
        if nv[1] > 0:
            nv = -nv
        pl_pts.append(hv + nv * 0.0035)
        pl_ns.append(nv)
    ribbon_surf(acc, pl_pts, pl_ns, 0.013, 0.0024, T["collar"], lambda c_, t_: skinw_shirt(c_), RECT["collar"])
    for idx_b in (2, 5, 8, 11):
        pb = pl_pts[idx_b] + pl_ns[idx_b] * 0.0035
        ball(acc, pb, 0.0068, T["button"], skinw_shirt(pb), RECT["button"], n=8, m=4, sc=(1.0, 0.45, 1.0))

    # ================================================================= 4. BROWN LEATHER BELT + SILVER BUCKLE + FITTED BELT LOOPS
    # Raycast directly onto pants waistband at exact waist(p) height (zero floating/dangling pegs!)
    n_b = 44
    b_angs = np.linspace(0, 2 * math.pi, n_b, endpoint=False)
    b_pts = []
    for a in b_angs:
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        y_est = -math.cos(a) * 0.18
        zb0 = WAIST_Z0 - 0.026 * float(ss(0.04, -0.10, y_est)) + 0.020 * float(ss(-0.02, 0.10, y_est))
        zb = float(cz((0, y_est, zb0 - 0.012))[2])
        h_, _, _, _ = bvh_pants.ray_cast(Vector(np.array([0.0, SH_Y_S, zb]) + d * 0.65), Vector(-d))
        if h_ is None:
            h_, _, _, _ = bvh_pants.find_nearest(Vector(np.array([0.0, SH_Y_S, zb]) + d * 0.25))
        b_pts.append(np.array(h_, float) + d * 0.007)

    # Smooth belt loop slightly so it wraps crisply over the trousers
    for _ in range(2):
        b_pts = [0.25 * b_pts[(i - 1) % n_b] + 0.50 * b_pts[i] + 0.25 * b_pts[(i + 1) % n_b] for i in range(n_b)]

    belt_rows = [
        [q + np.array([0, 0, -0.018]) - np.array([q[0], q[1] - SH_Y_S, 0]) * 0.02 for q in b_pts],
        [q + np.array([0, 0, -0.018]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.032 for q in b_pts],
        [q + np.array([0, 0, 0.018]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.032 for q in b_pts],
        [q + np.array([0, 0, 0.018]) - np.array([q[0], q[1] - SH_Y_S, 0]) * 0.02 for q in b_pts],
    ]
    belt_w = [skinw_pants(q) for r in belt_rows for q in r]
    grid(acc, belt_rows, T["belt"], np.array(belt_w), RECT["belt"], close=True)

    p_bk = b_pts[0] + np.array([0.0, -0.007, 0.0])
    w_bk = skinw_pants(p_bk)
    box(acc, p_bk + np.array([-0.023, 0, 0]), (0, -1, 0), (0.005, 0.022, 0.005), T["buckle"], w_bk, RECT["buckle"])
    box(acc, p_bk + np.array([0.023, 0, 0]), (0, -1, 0), (0.005, 0.022, 0.005), T["buckle"], w_bk, RECT["buckle"])
    box(acc, p_bk + np.array([0, 0, 0.020]), (0, -1, 0), (0.027, 0.005, 0.005), T["buckle"], w_bk, RECT["buckle"])
    box(acc, p_bk + np.array([0, 0, -0.020]), (0, -1, 0), (0.027, 0.005, 0.005), T["buckle"], w_bk, RECT["buckle"])
    box(acc, p_bk + np.array([0.004, -0.002, 0]), (1, 0, 0), (0.003, 0.003, 0.020), T["buckle"], w_bk, RECT["buckle"])

    # Fitted olive chino belt loops (exact belt height ±0.019m hugging belt!)
    for idx_l in (5, 13, 22, 31, 39):
        ql = b_pts[idx_l]
        od = np.array([ql[0], ql[1] - SH_Y_S, 0.0])
        od /= max(np.linalg.norm(od), 1e-6)
        box(acc, ql + od * 0.005, od, (0.007, 0.019, 0.0045), T["pants"], skinw_pants(ql), RECT["pants"])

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

        sole_rows = [
            s_ring(0.95, 0.0),
            s_ring(1.03, 0.004),
            s_ring(1.04, SOLE * 0.60),
            s_ring(1.01, SOLE + 0.002),
            s_ring(0.88, SOLE + 0.002),
        ]
        grid(acc, sole_rows, T["loafer_sole"], wfoot, RECT["loafer_sole"], cap0=True)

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

    # ================================================================= 6. STOCKY SIDE-FLAT TACTICAL SNIPER RIFLE (1.08m!)
    # Flat side rests snugly against back (u_rt ~ +Y), scope points inward-up (+X/+Z) beside neck,
    # bipod/mag/grip point outward (-X) past right shoulder — matching the 2D concept art 1:1!
    u_len = np.array([-0.42, -0.05, 0.905])
    u_len /= np.linalg.norm(u_len)
    u_rt = np.array([-0.22, 0.97, 0.0])
    u_rt -= u_len * np.dot(u_rt, u_len)
    u_rt /= np.linalg.norm(u_rt)
    u_up = np.cross(u_rt, u_len)
    u_up /= np.linalg.norm(u_up)  # points inward (+X) & up (+Z) toward his neck!

    h_bk, _, _, _ = bvh_shirt.find_nearest(Vector((-0.145, SH_Y_S + 0.16, SH_Z_S - 0.04)))
    O_r = np.array(h_bk, float) + u_rt * 0.034

    def rpt(s_len, s_up=0.0, s_rt=0.0):
        return O_r + u_len * s_len + u_up * s_up + u_rt * s_rt

    def rbox(s_len, s_up, s_rt, half_l, half_u, half_r, tag, rect):
        box(acc, rpt(s_len, s_up, s_rt), u_len, (half_r, half_u, half_l), tag, rw_gun, rect, up=u_up)

    # (a) Chunky adjustable FDE/olive precision sniper buttstock (-0.42..-0.12)
    rbox(-0.27, -0.022, 0.0, 0.150, 0.062, 0.026, T["gun_fde"], RECT["gun_fde"])
    rbox(-0.24, 0.048, 0.0, 0.085, 0.024, 0.028, T["gun_grip"], RECT["gun_grip"])
    rbox(-0.425, -0.022, 0.0, 0.018, 0.068, 0.028, T["gun_grip"], RECT["gun_grip"])
    cyl(acc, rpt(-0.11, -0.040, 0.0), rpt(-0.16, -0.135, 0.0), 0.022, 0.018, T["gun_grip"], rw_gun, RECT["gun_grip"], k=10)

    # (b) Beefy upper & lower receiver (-0.12..+0.14) + bolt handle + prominent box magazine
    rbox(0.01, 0.010, 0.0, 0.135, 0.050, 0.028, T["gun_metal"], RECT["gun_metal"])
    rbox(0.12, 0.064, 0.0, 0.225, 0.011, 0.017, T["gun_metal"], RECT["gun_metal"])
    cyl(acc, rpt(-0.04, 0.020, 0.026), rpt(-0.06, 0.012, 0.066), 0.007, 0.006, T["gun_metal"], rw_gun, RECT["gun_metal"], k=8)
    ball(acc, rpt(-0.062, 0.010, 0.070), 0.012, T["gun_grip"], rw_gun, RECT["gun_grip"], n=8, m=5)
    rbox(0.05, -0.105, 0.0, 0.052, 0.085, 0.021, T["gun_metal"], RECT["gun_metal"])

    # (c) Chunky vented FDE/olive tactical handguard (+0.14..+0.36) + side rails
    rbox(0.25, 0.010, 0.0, 0.115, 0.042, 0.029, T["gun_fde"], RECT["gun_fde"])
    for sg in (-1, 1):
        rbox(0.25, 0.010, sg * 0.031, 0.098, 0.014, 0.006, T["gun_metal"], RECT["gun_metal"])

    # (d) Shorter, thicker heavy bull barrel + 3-port rectangular muzzle brake (+0.35..+0.66)
    cyl(acc, rpt(0.35, 0.016, 0.0), rpt(0.59, 0.016, 0.0), 0.018, 0.016, T["gun_metal"], rw_gun, RECT["gun_metal"], k=12)
    rbox(0.625, 0.016, 0.0, 0.040, 0.023, 0.020, T["gun_metal"], RECT["gun_metal"])

    # (e) Chunky folded twin-leg bipod under handguard (outer -X silhouette, stops cleanly short of muzzle!)
    rbox(0.31, -0.045, 0.0, 0.026, 0.020, 0.025, T["gun_metal"], RECT["gun_metal"])
    for sg in (-1, 1):
        cyl(acc, rpt(0.32, -0.056, sg * 0.020), rpt(0.47, -0.070, sg * 0.032), 0.011, 0.010, T["gun_metal"], rw_gun, RECT["gun_metal"], k=8)
        ball(acc, rpt(0.48, -0.072, sg * 0.034), 0.018, T["gun_grip"], rw_gun, RECT["gun_grip"], n=8, m=4)

    # (f) Bold readable variable tactical scope (large r=0.044 objective bell, turrets & tinted lenses!)
    for s_ring in (-0.02, 0.10):
        rbox(s_ring, 0.094, 0.0, 0.017, 0.030, 0.024, T["gun_metal"], RECT["gun_metal"])
    cyl(acc, rpt(-0.07, 0.126, 0.0), rpt(0.14, 0.126, 0.0), 0.023, 0.023, T["gun_metal"], rw_gun, RECT["gun_metal"], k=14)
    cyl(acc, rpt(-0.15, 0.126, 0.0), rpt(-0.07, 0.126, 0.0), 0.032, 0.024, T["gun_metal"], rw_gun, RECT["gun_metal"], k=14)
    cyl(acc, rpt(0.14, 0.126, 0.0), rpt(0.25, 0.126, 0.0), 0.024, 0.044, T["gun_metal"], rw_gun, RECT["gun_metal"], k=16)
    cyl(acc, rpt(0.04, 0.148, 0.0), rpt(0.04, 0.174, 0.0), 0.015, 0.014, T["gun_grip"], rw_gun, RECT["gun_grip"], k=10)
    cyl(acc, rpt(0.04, 0.126, 0.020), rpt(0.04, 0.126, 0.046), 0.013, 0.012, T["gun_grip"], rw_gun, RECT["gun_grip"], k=10)
    cyl(acc, rpt(0.248, 0.126, 0.0), rpt(0.255, 0.126, 0.0), 0.038, 0.038, T["scope_lens"], rw_gun, RECT["scope_lens"], k=16)
    cyl(acc, rpt(-0.155, 0.126, 0.0), rpt(-0.148, 0.126, 0.0), 0.027, 0.027, T["scope_lens"], rw_gun, RECT["scope_lens"], k=14)

    # Twin gunmetal sling swivel D-rings on the body-facing side (-u_rt) of the rifle!
    SWIVEL_FRONT = rpt(0.18, -0.01, -0.028)
    SWIVEL_REAR = rpt(-0.28, -0.04, -0.026)
    torus(acc, SWIVEL_FRONT, u_len, 0.014, 0.0038, T["gun_metal"], rw_gun, RECT["gun_metal"], n=12, k=5)
    torus(acc, SWIVEL_REAR, u_len, 0.014, 0.0038, T["gun_metal"], rw_gun, RECT["gun_metal"], n=12, k=5)

    # ================================================================= 7. FLUSH 40-POINT OLIVE CANVAS SLING TERMINATING AT RIFLE SWIVELS
    # Control guide from SWIVEL_FRONT -> top of right shoulder -> diagonal across chest & beer gut -> left hip -> back -> SWIVEL_REAR!
    guide_raw = [
        SWIVEL_FRONT,
        np.array([-0.155, SH_Y_S + 0.08, SH_Z_S + 0.085]),
        np.array([-0.145, SH_Y_S - 0.05, SH_Z_S + 0.080]),
        np.array([-0.080, SH_Y_S - 0.18, SH_Z_S + 0.010]),
        np.array([0.030, SH_Y_S - 0.27, GUT_Z_S + 0.080]),
        np.array([0.160, SH_Y_S - 0.25, GUT_Z_S - 0.025]),
        np.array([0.235, SH_Y_S - 0.04, WAIST_Z_S + 0.030]),
        np.array([0.170, SH_Y_S + 0.15, WAIST_Z_S + 0.045]),
        np.array([0.010, SH_Y_S + 0.18, GUT_Z_S + 0.010]),
        SWIVEL_REAR,
    ]
    n_sl_pts = 40
    pts_sl = curve(guide_raw, n_sl_pts)
    nrms_sl = [u_rt.copy() for _ in range(n_sl_pts)]

    # Project interior body-wrap points onto bvh_shirt with 4 passes of outward-only Laplacian smoothing!
    for _pass in range(4):
        for i in range(2, n_sl_pts - 2):
            h_, n_, _, _ = bvh_shirt.find_nearest(Vector(pts_sl[i]))
            hv, nv = np.array(h_, float), np.array(n_, float)
            ref_out = np.array([hv[0], hv[1] - SH_Y_S, 0.30 * (hv[2] - GUT_Z_S)])
            ref_out /= max(np.linalg.norm(ref_out), 1e-6)
            if np.dot(nv, ref_out) < 0:
                nv = -nv
            nrms_sl[i] = nv
            # Outward-only clamp: strap NEVER sinks into chest or beer belly!
            lift = max(float(np.dot(pts_sl[i] - hv, nv)), 0.0065)
            pts_sl[i] = hv + nv * min(lift, 0.014)
        # Smooth positions & normals across neighbors (endpoints pinned to swivels!)
        np_ = [pts_sl[0]]
        nn_ = [nrms_sl[0]]
        for i in range(1, n_sl_pts - 1):
            np_.append(0.25 * pts_sl[i - 1] + 0.50 * pts_sl[i] + 0.25 * pts_sl[i + 1])
            vn = 0.25 * nrms_sl[i - 1] + 0.50 * nrms_sl[i] + 0.25 * nrms_sl[i + 1]
            nn_.append(vn / max(np.linalg.norm(vn), 1e-6))
        np_.append(pts_sl[-1])
        nn_.append(nrms_sl[-1])
        pts_sl, nrms_sl = np_, nn_

    # Final outward snap so zero belly clipping remains after smoothing
    for i in range(2, n_sl_pts - 2):
        h_, _, _, _ = bvh_shirt.find_nearest(Vector(pts_sl[i]))
        hv = np.array(h_, float)
        d_n = float(np.dot(pts_sl[i] - hv, nrms_sl[i]))
        if d_n < 0.0060:
            pts_sl[i] = hv + nrms_sl[i] * 0.0065

    def sling_w(c_, t_):
        if t_ < 0.08:
            u = t_ / 0.08
            return rw_gun * (1.0 - u) + skinw_shirt(c_) * u
        if t_ > 0.92:
            u = (1.0 - t_) / 0.08
            return rw_gun * (1.0 - u) + skinw_shirt(c_) * u
        return skinw_shirt(c_)

    ribbon_surf(acc, pts_sl, nrms_sl, 0.020, 0.0032, T["sling"], sling_w, RECT["sling"])

    # Tapered padded shoulder cushion over right collarbone / upper chest (indices 5..15)
    pad_slice = pts_sl[5:16]
    pad_nrms = nrms_sl[5:16]
    pad_pts = [p + n * 0.0028 for p, n in zip(pad_slice, pad_nrms)]
    ribbon_surf(
        acc, pad_pts, pad_nrms,
        lambda t_: 0.020 + 0.011 * math.sin(t_ * math.pi),
        0.0055,
        T["sling_pad"],
        lambda c_, t_: skinw_shirt(c_),
        RECT["sling_pad"],
    )

    # 1 clean flat rectangular slider buckle oriented ALONG the strap tangent (never poking sideways!)
    idx_sb = 16
    psb = pts_sl[idx_sb] + nrms_sl[idx_sb] * 0.0035
    tang_sb = pts_sl[idx_sb + 1] - pts_sl[idx_sb - 1]
    tang_sb /= max(np.linalg.norm(tang_sb), 1e-6)
    box(acc, psb, tang_sb, (0.024, 0.0045, 0.012), T["gun_metal"], skinw_shirt(psb), RECT["gun_metal"], up=nrms_sl[idx_sb])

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

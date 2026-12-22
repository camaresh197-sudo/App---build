"""3D parts for Goofy Adult Drooling Dancer matching the 2D concept 1:1:
- Balding horseshoe wild spiky dark-to-teal hair + front center cowlick tuft
- Chunky round neon-lime nerd glasses + translucent glass lenses
- Glistening hanging drool strand with teardrop drip (weighted to drool_1/2!)
- Baggy tattered burnt-orange crop tee with jagged ripped hem, torn teal collar, giant silver safety pin,
  mismatched ragged teal (left) & purple (right) short sleeves
- Neon-lime belt with silver buckle, duct-tape patch, flopping belt tail & inside-out white left pocket
- Mismatched wristbands: frayed coral-red (right) & lime-green + duct tape (left)
- Mismatched socks (slouchy yellow/purple striped right; tall white polka-dot left),
  chunky cyan left orthopedic ankle brace with straps & hinges,
  and beat-up mismatched sneakers (red/yellow right w/ untied laces; lime/purple + duct-tape left)."""
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# Acc atlas UV rectangles (x0, x1, y0, y1), v up
RECT = dict(
    shirt_orange=(0.00, 0.34, 0.66, 0.99),
    shirt_teal=(0.35, 0.56, 0.78, 0.99),
    shirt_purple=(0.57, 0.78, 0.78, 0.99),
    shoe_red=(0.00, 0.34, 0.33, 0.65),
    shoe_lime=(0.35, 0.69, 0.33, 0.65),
    shoe_sole=(0.70, 0.99, 0.33, 0.55),
    sock_yel=(0.00, 0.24, 0.01, 0.32),
    sock_dot=(0.25, 0.49, 0.01, 0.32),
    brace_cyan=(0.50, 0.74, 0.01, 0.32),
    brace_strap=(0.75, 0.99, 0.01, 0.16),
    neon_green=(0.79, 0.99, 0.78, 0.99),
    wrist_red=(0.35, 0.56, 0.66, 0.77),
    wrist_green=(0.57, 0.78, 0.66, 0.77),
    pocket=(0.79, 0.99, 0.56, 0.77),
    silver=(0.75, 0.87, 0.17, 0.32),
    duct_tape=(0.88, 0.99, 0.17, 0.32),
    lace=(0.70, 0.99, 0.56, 0.65),
)
# Wait: make sure pocket and lace don't overlap! Give pocket (0.79, 0.99, 0.66, 0.77) and lace (0.70, 0.99, 0.56, 0.65)
RECT["pocket"] = (0.79, 0.99, 0.66, 0.77)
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


def torus(p, c, ax, R, r, tag, w, rect, n=14, k=5, sx=1.0, up=(0, 0, 1)):
    a, b, d = frame(ax, up)
    rows = []
    for i in range(k + 1):
        t = 2 * math.pi * i / k
        rows.append([
            np.asarray(c) + (a * math.cos(q) * sx + b * math.sin(q)) * (R + r * math.cos(t)) + d * r * math.sin(t)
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


def ball(p, c, r, tag, w, rect, n=7, m=4, sc=(1, 1, 1)):
    rows = [
        [
            np.asarray(c) + np.array([math.sin(t) * math.cos(q) * sc[0], math.sin(t) * math.sin(q) * sc[1], -math.cos(t) * sc[2]]) * r
            for q in np.linspace(0, 2 * math.pi, n, endpoint=False)
        ]
        for t in np.linspace(0.22, math.pi - 0.22, m)
    ]
    grid(p, rows, tag, w, rect, cap0=True, cap1=True)


def tube(p, pts, r0, r1, tag, wf, rect, k=6, cap0=True, cap1=True):
    C = curve(pts, max(6, len(pts) * 2))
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


def lock(p, pts, width, thick, tag, wf, strip, n=7, k=5, out=None, tip=0.06, vr=(0, 1)):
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
        prof = (0.85 + 0.30 * t if t < 0.35 else 1.0) * (1.0 if t < 0.38 else max(tip, 1.0 - ((t - 0.38) / 0.62) ** 1.25))
        rows.append([
            c + a * math.cos(q) * width * prof + o * math.sin(q) * thick * prof
            for q in np.linspace(0, 2 * math.pi, k, endpoint=False)
        ])
        ws.append(wf(c, t))
    x0, x1, y0, y1 = HAIR
    cw = (x1 - x0) / 4
    grid(p, rows, tag, np.array(ws), (x0 + cw * strip, x0 + cw * (strip + 1), y0, y1), cap1=True, voff=(1 - vr[0], 1 - vr[1]), flip=True)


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
    DROOL_TOP, DROOL_MID, DROOL_BOT = c["DROOL_TOP"], c["DROOL_MID"], c["DROOL_BOT"]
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

    def skinw(pt):
        co, _, fi, _ = bvh.find_nearest(Vector(pt))
        if fi is None:
            return B(spine_02=1)
        poly = sk.data.polygons[fi]
        ws = np.mean([sk_w[vi] for vi in poly.vertices], axis=0)
        s = ws.sum()
        return ws / s if s > 1e-6 else B(spine_02=1)

    def hit(orig, d):
        h, n, _, _ = bvh.ray_cast(Vector(orig), Vector(d))
        if h is None:
            h, n, _, _ = bvh.find_nearest(Vector(orig))
        return np.array(h), np.array(n)

    def snap(pt, lift=0.004):
        h, n, _, _ = bvh.find_nearest(Vector(pt))
        return np.array(h) + np.array(n) * lift, np.array(n)

    hair = P(nb)
    acc = P(nb)
    glass = P(nb)
    hw = B(head=1.0)
    Cc = cz((0.0, HEAD_CY0, EYE_Z + 0.025))

    # Skull-only BVH excluding protruding dumbo ears
    ear_z_lo = cz((0, 0, EYE_Z - 0.050))[2]
    ear_z_hi = cz((0, 0, EYE_Z + 0.030))[2]
    sk_f_no_ear = [
        f for f in sk_f
        if not any(abs(sk_v[vi][0]) > 0.088 and ear_z_lo < sk_v[vi][2] < ear_z_hi for vi in f)
    ]
    bvh_skull = BVHTree.FromPolygons(sk_v, sk_f_no_ear)

    def on_skull(p, lift):
        d = np.asarray(p, float) - Cc
        d /= max(np.linalg.norm(d), 1e-8)
        h, _, _, _ = bvh_skull.ray_cast(Vector(Cc + d * 0.45), Vector(-d))
        if h is None:
            h, _, _, _ = bvh_skull.find_nearest(Vector(p))
        return np.array(h) + d * lift

    # ================================================================= 1. WILD SPIKY BALDING HAIR + TEAL COWLICK TUFT
    # (a) Iconic single wild spiky teal-tipped cowlick tuft right at the front-top of his bald forehead!
    for i_c, (dx, dz_k, L_c, ang_c) in enumerate((
        (0.000, 0.0, 0.055, 0.15),
        (-0.008, -0.003, 0.044, -0.25),
        (0.010, -0.002, 0.042, 0.42),
    )):
        p0 = on_skull(cz((dx, EYE_Y + 0.012, HEAD_TOP - 0.006 + dz_k)), 0.002)
        q = [
            p0 - np.array([0, 0, 0.008]),
            p0 + np.array([math.sin(ang_c) * L_c * 0.35, -0.010, L_c * 0.45]),
            p0 + np.array([math.sin(ang_c) * L_c * 0.72, -0.014, L_c * 0.85]),
            p0 + np.array([math.sin(ang_c) * L_c * 1.15, -0.006, L_c * 0.98]),
        ]
        lock(hair, q, 0.014, 0.008, T["hair"], lambda a, b: hw, 2 + (i_c % 2), n=7, k=5, out=lambda q_: q_ - Cc, tip=0.05)

    # (b) Wild spiky dark-to-teal tufts sticking OUT sideways above & behind both giant ears!
    for sx in (1, -1):
        for i_s, (z_off, y_off, out_len, up_kick) in enumerate((
            (0.045, 0.032, 0.068, 0.036),
            (0.036, 0.052, 0.075, 0.028),
            (0.022, 0.068, 0.066, 0.014),
            (0.012, 0.042, 0.054, 0.018),
            (-0.006, 0.078, 0.056, -0.008),
            (-0.026, 0.082, 0.048, -0.022),
        )):
            p0 = on_skull(cz((sx * 0.072, EYE_Y + y_off, EYE_Z + z_off)), 0.003)
            out_d = np.array([sx * 0.85, 0.25 + 0.15 * (i_s % 2), 0.20 + up_kick * 8.0])
            out_d /= np.linalg.norm(out_d)
            q = [
                p0 - out_d * 0.010,
                p0 + out_d * (out_len * 0.40),
                p0 + out_d * (out_len * 0.78) + np.array([0, 0.006, up_kick * 0.45]),
                p0 + out_d * out_len + np.array([sx * 0.008, 0.012, up_kick]),
            ]
            lock(hair, q, 0.016, 0.0085, T["hair"], lambda a, b: hw, i_s % 4, n=7, k=5, out=lambda q_: q_ - Cc, tip=0.05)

    # (c) Messy spiky dark-brown-to-teal back fringe (strictly below the shiny bald dome!)
    for layer, (z_top, z_bot, flare, cnt) in enumerate((
        (EYE_Z + 0.044, EYE_Z - 0.005, 0.042, 11),
        (EYE_Z + 0.012, EYE_Z - 0.055, 0.032, 11),
        (EYE_Z - 0.020, EYE_Z - 0.088, 0.020, 9),
    )):
        for i in range(cnt):
            ang = math.pi * (0.62 + 0.76 * (i / max(cnt - 1, 1)))
            sa, ca = math.sin(ang), math.cos(ang)
            p0 = on_skull(cz((sa * 0.068, HEAD_CY0 - ca * 0.072, z_top)), 0.005)
            rad_d = np.array([sa, -ca, 0.12 if layer == 0 else -0.25])
            rad_d /= np.linalg.norm(rad_d)
            q = [
                p0 - rad_d * 0.006,
                p0 + rad_d * (flare * 0.45) + np.array([0, 0, (z_bot - z_top) * 0.30]),
                p0 + rad_d * (flare * 0.85) + np.array([0, 0, (z_bot - z_top) * 0.70]),
                p0 + rad_d * (flare * (1.10 + 0.25 * (i % 2))) + np.array([0, 0, (z_bot - z_top) + 0.010 * (layer == 0)]),
            ]
            lock(hair, q, 0.016, 0.0085, T["hair"], lambda a, b: hw, (i + layer) % 4, n=7, k=5, out=lambda q_: q_ - Cc, tip=0.05)

    # ================================================================= 2. CHUNKY ROUND NEON-LIME NERD GLASSES + TRANSLUCENT LENSES
    el_s = S[np.unique(F[G == "helper-l-eye"])].mean(0)
    er_s = S[np.unique(F[G == "helper-r-eye"])].mean(0)
    emid = 0.5 * (el_s + er_s)
    # Slight comical tilt (left frame slightly higher!)
    g_y = float(min(el_s[1], er_s[1])) - 0.022
    gl_c = np.array([float(el_s[0]) + 0.003, g_y, float(el_s[2]) + 0.002])
    gr_c = np.array([float(er_s[0]) - 0.003, g_y, float(er_s[2]) - 0.002])
    R_gl = 0.0325

    for gc in (gl_c, gr_c):
        # Chunky neon-lime circular frame
        torus(acc, gc, (0, -1, 0), R_gl, 0.0058, T["neon_green"], hw, RECT["neon_green"], n=20, k=6)
        # Translucent curved glass lens disk inside frame
        lens_rows = [
            [gc + np.array([math.cos(th) * r_, -0.002 * (1 - r_ / R_gl), math.sin(th) * r_]) for th in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
            for r_ in (R_gl * 0.92, R_gl * 0.48, R_gl * 0.08)
        ]
        grid(glass, lens_rows, T["glass"], hw, (0.04, 0.48, 0.04, 0.96), cap1=True)

    # Curved neon-lime nose bridge connecting the two big circular lenses
    p_br_l = gl_c + np.array([-R_gl * 0.94, 0, 0.003])
    p_br_r = gr_c + np.array([R_gl * 0.94, 0, 0.003])
    p_br_m = 0.5 * (p_br_l + p_br_r) + np.array([0, -0.005, 0.006])
    tube(acc, [p_br_l, p_br_m, p_br_r], 0.0046, 0.0046, T["neon_green"], lambda a, b: hw, RECT["neon_green"], k=6)

    # Neon-lime side temple arms sweeping back over his giant dumbo ears!
    for sx, gc in ((1, gl_c), (-1, gr_c)):
        p_t0 = gc + np.array([sx * R_gl * 0.98, 0.002, 0.004])
        p_t1 = np.array([sx * 0.095, gc[1] + 0.052, gc[2] + 0.004])
        p_t2 = np.array([sx * 0.092, gc[1] + 0.118, gc[2] + 0.002])
        p_t3 = np.array([sx * 0.084, gc[1] + 0.145, gc[2] - 0.022])
        tube(acc, [p_t0, p_t1, p_t2, p_t3], 0.0042, 0.0032, T["neon_green"], lambda a, b: hw, RECT["neon_green"], k=5)

    # ================================================================= 3. GLISTENING HANGING DROOL STRAND (GLASS MATERIAL + DROOL BONES!)
    d_pts = curve([DROOL_TOP + np.array([0, 0.005, 0.004]), DROOL_TOP, DROOL_MID, DROOL_BOT], 14)
    d_rows = []
    d_ws = []
    for i_d, pt in enumerate(d_pts):
        t = i_d / (len(d_pts) - 1)
        d = d_pts[min(i_d + 1, len(d_pts) - 1)] - d_pts[max(i_d - 1, 0)]
        a_, b_, _ = frame(d, up=(0, 1, 0))
        # Wide wet mouth-corner root -> thin stretching saliva string -> plump glistening teardrop drip at tip!
        if t < 0.72:
            r = 0.0055 * (1 - t) + 0.0022 * t
        else:
            u_d = (t - 0.72) / 0.28
            r = 0.0022 + 0.0048 * math.sin(u_d * math.pi * 0.85)
        d_rows.append([pt + (a_ * math.cos(th) + b_ * math.sin(th)) * r for th in np.linspace(0, 2 * math.pi, 8, endpoint=False)])
        if t < 0.25:
            d_ws.append(B(head=1.0 - t * 2.0, drool_1=t * 2.0))
        elif t < 0.65:
            u = (t - 0.25) / 0.40
            d_ws.append(B(drool_1=1.0 - u, drool_2=u))
        else:
            d_ws.append(B(drool_2=1.0))
    grid(glass, d_rows, T["drool"], np.array(d_ws), (0.52, 0.96, 0.04, 0.96), cap0=True, cap1=True)

    # ================================================================= 4. BAGGY MANGLED BURNT-ORANGE CROP TEE + MISMATCHED RAGGED SLEEVES + SAFETY PIN
    SH_L = HEAD["upperarm_l"]
    SH_R = HEAD["upperarm_r"]
    NECK_S = HEAD["neck_01"]
    SH_Z_S = float(SH_L[2])
    WAIST_Z_S = float(cz((0, 0, WAIST_Z0))[2])
    SHIRT_BOT_Z = WAIST_Z_S + 0.048  # cropped right above belly button like concept!

    # (a) Baggy orange shirt torso with rumpled folds & JAGGED RIPPED BOTTOM HEM!
    n_ang = 32
    n_z = 11
    sh_rows = []
    sh_ws = []
    angs = np.linspace(0, 2 * math.pi, n_ang, endpoint=False)
    for iz in range(n_z):
        tv = iz / (n_z - 1)  # 0 = torn bottom hem, 1 = shoulder/collar top
        ring = []
        rw = []
        for ia, a in enumerate(angs):
            d = np.array([math.sin(a), -math.cos(a), 0.0])
            # Jagged torn bottom hem (sharp asymmetrical rips!)
            rip_z = 0.024 * math.sin(a * 5.0 + 0.7) + 0.015 * math.cos(a * 11.0 - 0.3) + 0.010 * math.sin(a * 17.0)
            z_lo = SHIRT_BOT_Z + rip_z
            # Scoop/torn neckline at top (slightly crooked & torn wider on left!)
            z_hi = SH_Z_S + 0.055 - 0.036 * max(0.0, math.cos(a - 0.20)) ** 1.8 - 0.014 * max(0.0, -math.cos(a)) ** 2
            zz = z_lo * (1.0 - tv) + z_hi * tv
            h_, _ = hit(np.array([0.0, 0.0, zz]) + d * 0.45, -d)
            # Limit radial hit so arms don't pull torso mesh sideways
            rad_xy = min(float(np.hypot(h_[0], h_[1])), 0.148 if tv > 0.72 else 0.140)
            h_clamped = np.array([math.sin(a) * rad_xy, -math.cos(a) * rad_xy, zz])
            # Baggy loose drape (extra loose & wavy at the tattered crop hem!)
            bag = (0.026 * (1.0 - tv) + 0.008 * tv) + 0.006 * math.sin(a * 6.0 + tv * 2.5) * (1.0 - 0.5 * tv)
            pt = h_clamped + d * bag
            ring.append(pt)
            rw.append(skinw(pt))
        sh_rows.append(ring)
        sh_ws.append(rw)
    sh_w_flat = [w_ for rw in sh_ws for w_ in rw]
    grid(acc, sh_rows, T["shirt_orange"], np.array(sh_w_flat), RECT["shirt_orange"], close=True)

    # (b) Torn crooked teal collar rib hugging the neckline of the orange tee!
    col_pts = sh_rows[-1]
    col_rows = [
        [q + np.array([0, 0, -0.012]) + (q - np.array([0, 0, q[2]])) * 0.03 for q in col_pts],
        [q + np.array([0, 0, 0.004]) + (q - np.array([0, 0, q[2]])) * 0.05 for q in col_pts],
        [q + np.array([0, 0, 0.006]) - (q - np.array([0, 0, q[2]])) * 0.04 for q in col_pts],
    ]
    col_w = [skinw(q) for r in col_rows for q in r]
    grid(acc, col_rows, T["shirt_teal"], np.array(col_w), RECT["shirt_teal"], close=True)

    # (c) Giant metallic silver SAFETY PIN pinned diagonally across his left chest (+X)!
    p_sp1, n_sp1 = hit(np.array([0.022, -0.45, SH_Z_S - 0.022]), (0, 1, 0))
    p_sp2, n_sp2 = hit(np.array([0.072, -0.45, SH_Z_S + 0.022]), (0, 1, 0))
    p_sp1 = p_sp1 + n_sp1 * 0.022
    p_sp2 = p_sp2 + n_sp2 * 0.020
    w_sp = skinw(0.5 * (p_sp1 + p_sp2))
    d_sp = p_sp2 - p_sp1
    perp_sp = np.cross(d_sp, np.array([0, -1, 0]))
    perp_sp /= max(np.linalg.norm(perp_sp), 1e-8)
    tube(acc, [p_sp1, p_sp2], 0.0028, 0.0028, T["silver"], lambda a, b: w_sp, RECT["silver"], k=5)
    tube(acc, [p_sp1 + perp_sp * 0.011, p_sp2 + perp_sp * 0.011], 0.0024, 0.0024, T["silver"], lambda a, b: w_sp, RECT["silver"], k=5)
    torus(acc, p_sp1 + perp_sp * 0.0055, (0, -1, 0), 0.0065, 0.0026, T["silver"], w_sp, RECT["silver"], n=10, k=4)
    ball(acc, p_sp2 + perp_sp * 0.0055, 0.0075, T["silver"], w_sp, RECT["silver"], n=7, m=4, sc=(1.2, 0.55, 0.85))

    # (d) Mismatched ragged loose short sleeves: LEFT (+X) = TEAL, RIGHT (-X) = PURPLE!
    for s, sx, tag_sl, rect_sl in (("l", 1, T["shirt_teal"], RECT["shirt_teal"]), ("r", -1, T["shirt_purple"], RECT["shirt_purple"])):
        p_sh = HEAD["upperarm_" + s]
        p_el = HEAD["lowerarm_" + s]
        # Start embedded inside shoulder seam (t=-0.08) to just above elbow (t=0.78)
        sl_pts = [p_sh * (1 - t) + p_el * t for t in np.linspace(-0.08, 0.78, 8)]
        sl_rows = []
        sl_ws = []
        for i_s, pt in enumerate(sl_pts):
            t = i_s / (len(sl_pts) - 1)
            d = sl_pts[min(i_s + 1, len(sl_pts) - 1)] - sl_pts[max(i_s - 1, 0)]
            a_, b_, _ = frame(d, up=(0, 0, 1))
            ring = []
            for j in range(18):
                ang = 2 * math.pi * j / 18
                rd = a_ * math.cos(ang) + b_ * math.sin(ang)
                # Loose hanging baggy sleeve radius + jagged torn cuff notch at the end!
                rip_l = (0.016 * math.sin(ang * 5.0 + sx) + 0.010 * math.cos(ang * 9.0)) * (t ** 2)
                r_sl = 0.048 + 0.012 * t + 0.004 * math.sin(ang * 4.0)
                ring.append(pt + d * (rip_l / max(np.linalg.norm(d), 1e-6)) + rd * r_sl)
            sl_rows.append(ring)
            sl_ws.append(B(**{"upperarm_" + s: 1.0 - 0.15 * t, "spine_03": 0.15 * (1 - t)}))
        grid(acc, sl_rows, tag_sl, np.array(sl_ws), rect_sl, close=True, flip=(sx < 0))

    # ================================================================= 5. NEON-LIME BELT, BUCKLE, DUCT TAPE, FLOPPING TAIL & WHITE INSIDE-OUT POCKET
    A_w = np.linspace(0, 2 * math.pi, 32, endpoint=False)
    wb_pts = []
    wb_ns = []
    for a in A_w:
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        z_a = WAIST_Z_S + 0.008 * float(ss(-0.06, 0.05, -math.cos(a) * 0.06))
        h_, _ = hit(np.array([0.0, 0.0, z_a]) + d * 0.45, -d)
        wb_pts.append(h_)
        wb_ns.append(d)

    wb_rows = []
    wb_w_list = []
    for dz, l_off in ((-0.015, 0.004), (-0.016, 0.013), (0.015, 0.013), (0.014, 0.004)):
        ring = [p + d * l_off + np.array([0, 0, dz]) for p, d in zip(wb_pts, wb_ns)]
        wb_rows.append(ring)
        wb_w_list.extend([skinw(q) for q in ring])
    grid(acc, wb_rows, T["neon_green"], np.array(wb_w_list), RECT["neon_green"], close=True)

    # Metallic silver rectangular belt buckle at front center
    p_bk, n_bk = hit(np.array([0.0, -0.45, WAIST_Z_S]), (0, 1, 0))
    p_bk = p_bk + n_bk * 0.016
    wb_bk = skinw(p_bk)
    torus(acc, p_bk, (0, -1, 0), 0.020, 0.0045, T["silver"], wb_bk, RECT["silver"], n=12, k=4, sx=1.25)

    # Flopping loose neon-lime belt tail hanging down at front-left (weighted to belt_tail!)
    bt_pts = curve([
        p_bk + np.array([0.026, -0.003, 0.002]),
        p_bk + np.array([0.055, -0.010, -0.026]),
        p_bk + np.array([0.072, -0.014, -0.065]),
        p_bk + np.array([0.082, -0.012, -0.098]),
    ], 8)
    bt_rows = []
    bt_ws = []
    for i_b, pt in enumerate(bt_pts):
        t = i_b / (len(bt_pts) - 1)
        d = bt_pts[min(i_b + 1, len(bt_pts) - 1)] - bt_pts[max(i_b - 1, 0)]
        a_, b_, _ = frame(d, up=(0, -1, 0))
        w_t, th_t = 0.015, 0.0035
        bt_rows.append([pt - a_ * w_t + b_ * th_t, pt + a_ * w_t + b_ * th_t, pt + a_ * w_t - b_ * th_t, pt - a_ * w_t - b_ * th_t])
        bt_ws.append(B(pelvis=1.0 - t, belt_tail=t))
    grid(acc, bt_rows, T["neon_green"], np.array(bt_ws), RECT["neon_green"], close=True, cap1=True)

    # White inside-out pocket bag flopping out of left side of pink plaid shorts (+X)!
    p_pk, _ = hit(np.array([0.45, -0.02, WAIST_Z_S - 0.052]), (-1, 0, 0))
    pk_pts = [
        p_pk + np.array([0.006, 0.0, 0.005]),
        p_pk + np.array([0.026, -0.004, -0.022]),
        p_pk + np.array([0.030, -0.006, -0.058]),
        p_pk + np.array([0.018, -0.003, -0.082]),
    ]
    pk_rows = []
    for i_p, pt in enumerate(pk_pts):
        t = i_p / (len(pk_pts) - 1)
        rx_p = 0.014 * (0.6 + 0.6 * math.sin(t * math.pi))
        ry_p = 0.030 * (0.55 + 0.65 * math.sin(t * math.pi))
        pk_rows.append([pt + np.array([math.cos(th) * rx_p, math.sin(th) * ry_p, 0]) for th in np.linspace(0, 2 * math.pi, 10, endpoint=False)])
    grid(acc, pk_rows, T["pocket"], skinw(p_pk), RECT["pocket"], cap0=True, cap1=True)

    # ================================================================= 6. MISMATCHED WRISTBANDS (RED RIGHT, GREEN + DUCT-TAPE LEFT)
    for s, sx, tag_w, rect_w in (("r", -1, T["wrist_red"], RECT["wrist_red"]), ("l", 1, T["wrist_green"], RECT["wrist_green"])):
        p_wr = HEAD["hand_" + s]
        p_el = HEAD["lowerarm_" + s]
        d_wr = p_wr - p_el
        d_wr /= max(np.linalg.norm(d_wr), 1e-8)
        a_, b_, _ = frame(d_wr, up=(0, 0, 1))
        wr_rows = []
        wr_ws = []
        for off_w, rad_k in ((-0.044, 0.004), (-0.038, 0.011), (-0.012, 0.011), (-0.006, 0.004)):
            pt = p_wr + d_wr * off_w
            ring = []
            for j in range(14):
                ang = 2 * math.pi * j / 14
                rd = a_ * math.cos(ang) + b_ * math.sin(ang)
                h_, _ = hit(pt + rd * 0.14, -rd)
                dist = max(0.018, float(np.dot(h_ - pt, rd)))
                ring.append(pt + rd * (dist + rad_k))
            wr_rows.append(ring)
            wr_ws.append(B(**{"lowerarm_" + s: 0.78, "hand_" + s: 0.22}))
        grid(acc, wr_rows, tag_w, np.array(wr_ws), rect_w, close=True, flip=(sx < 0))
        if s == "l":
            # Silver button/duct-tape rivet on left green wristband
            pt_b = p_wr - d_wr * 0.025 + b_ * 0.032
            ball(acc, pt_b, 0.0075, T["silver"], B(lowerarm_l=0.8, hand_l=0.2), RECT["silver"], n=7, m=4)

    # ================================================================= 7. MISMATCHED SOCKS + LEFT CYAN ANKLE BRACE + BEAT-UP MISMATCHED SNEAKERS
    for s, sx in (("r", -1), ("l", 1)):
        fj = HEAD["foot_" + s]
        shin = HEAD["calf_" + s]
        ax_ = fj[0]
        wfoot = B(**{"foot_" + s: 1.0})
        wc = lambda z: B(**{"foot_" + s: 1.0 - float(ss(SOLE + 0.04, SOLE + 0.12, z)), "calf_" + s: float(ss(SOLE + 0.04, SOLE + 0.12, z))})
        ot = sx * 0.10

        # (a) Mismatched socks hugging the spindly calves!
        z_sock_bot = SOLE + 0.055
        z_sock_top = SOLE + (0.215 if s == "r" else 0.275)  # left polka-dot sock taller than slouchy right yellow sock!
        sock_rows = []
        sock_ws = []
        for iz, zz in enumerate(np.linspace(z_sock_bot, z_sock_top, 10)):
            t_s = iz / 9.0
            k_c = (zz - fj[2]) / max(shin[2] - fj[2], 1e-4)
            cc = fj + (shin - fj) * k_c
            cc[2] = zz
            # Slouchy bunched folds on right yellow sock, slight scrunch on left polka-dot sock
            slouch = (0.0055 * math.sin(t_s * 14.0) if s == "r" else 0.0022 * math.sin(t_s * 10.0)) + 0.0045
            ring = []
            for j in range(16):
                ang = 2 * math.pi * j / 16
                rd = np.array([math.sin(ang), -math.cos(ang), 0.0])
                h_, _ = hit(cc + rd * 0.15, -rd)
                dist = max(0.024, float(np.dot(h_ - cc, rd)))
                ring.append(cc + rd * (dist + slouch))
            sock_rows.append(ring)
            sock_ws.append(wc(zz))
        grid(acc, sock_rows, T["sock_yel"] if s == "r" else T["sock_dot"], np.array(sock_ws), RECT["sock_yel"] if s == "r" else RECT["sock_dot"], close=True)

        # (b) CHUNKY CYAN ORTHOPEDIC ANKLE BRACE (AFO) on LEFT leg (+X) matching 2D concept 1:1!
        if s == "l":
            br_z0 = SOLE + 0.045
            br_z1 = SOLE + 0.215
            br_rows = []
            br_ws = []
            # U-shaped rigid cyan shell wrapping the back & sides of the ankle/lower shin (open in front!)
            br_angs = np.linspace(math.pi * 0.34, math.pi * 1.66, 14)
            for iz, zz in enumerate(np.linspace(br_z0, br_z1, 8)):
                k_c = (zz - fj[2]) / max(shin[2] - fj[2], 1e-4)
                cc = fj + (shin - fj) * k_c
                cc[2] = zz
                row_out = []
                for ang in br_angs:
                    rd = np.array([math.sin(ang), -math.cos(ang), 0.0])
                    h_, _ = hit(cc + rd * 0.16, -rd)
                    dist = max(0.032, float(np.dot(h_ - cc, rd)))
                    row_out.append(cc + rd * (dist + 0.0135))
                br_rows.append(row_out)
                br_ws.append(wc(zz))
            grid(acc, br_rows, T["brace_cyan"], np.array(br_ws), RECT["brace_cyan"], close=False)

            # Two darker cyan Velcro wrap straps going ALL the way around the front of the brace!
            for z_st in (SOLE + 0.115, SOLE + 0.185):
                k_c = (z_st - fj[2]) / max(shin[2] - fj[2], 1e-4)
                cc = fj + (shin - fj) * k_c
                cc[2] = z_st
                st_rows = []
                for dz_s, rad_s in ((-0.014, 0.011), (-0.014, 0.018), (0.014, 0.018), (0.014, 0.011)):
                    ring = []
                    for j in range(18):
                        ang = 2 * math.pi * j / 18
                        rd = np.array([math.sin(ang), -math.cos(ang), 0.0])
                        h_, _ = hit(cc + rd * 0.16, -rd)
                        dist = max(0.033, float(np.dot(h_ - cc, rd)))
                        ring.append(cc + rd * (dist + rad_s) + np.array([0, 0, dz_s]))
                    st_rows.append(ring)
                grid(acc, st_rows, T["brace_strap"], wc(z_st), RECT["brace_strap"], close=True)
            # Side silver ankle hinge rivets on the cyan brace
            for sg in (-1, 1):
                ball(acc, np.array([ax_ + sg * 0.048, fj[1] + 0.004, SOLE + 0.072]), 0.0075, T["silver"], wfoot, RECT["silver"], n=7, m=4)

        # (c) Beat-up oversized goofy sneakers (RIGHT = red/yellow high-top; LEFT = lime/purple + duct-tape!)
        def pl(x, y, z):
            return np.array([ax_ + x * math.cos(ot) - y * math.sin(ot), fj[1] - 0.022 + x * math.sin(ot) + y * math.cos(ot), z])

        cy = lambda y: 0.050 - 0.006 * ss(-0.04, 0.03, y) + 0.008 * ss(-0.04, -0.14, y)
        n_s = 26
        out = []
        for i in range(n_s):
            t = 2 * math.pi * i / n_s
            yy = math.cos(t)
            y = (0.068 if yy > 0 else 0.175) * np.sign(yy) * abs(yy) ** 0.84
            x = math.sin(t)
            x = np.sign(x) * abs(x) ** 0.72 * cy(y)
            out.append((x, y))

        def s_ring(k, z_lvl):
            return [pl(x * k, y * k, z_lvl + 0.008 * float(ss(-0.11, -0.175, y))) for x, y in out]

        sole_rows = [s_ring(0.94, 0.0), s_ring(1.03, 0.006), s_ring(1.04, SOLE - 0.004), s_ring(1.00, SOLE + 0.003), s_ring(0.88, SOLE + 0.004)]
        grid(acc, sole_rows, T["shoe_sole"], wfoot, RECT["shoe_sole"], cap0=True)

        # Sneaker upper lofted over oversized goofy toe box up to ankle collar
        n_u = 22
        T0 = [2 * math.pi * i / n_u for i in range(n_u)]
        O = []
        for t in T0:
            yy = math.cos(t)
            y = (0.068 if yy > 0 else 0.175) * np.sign(yy) * abs(yy) ** 0.84
            x = math.sin(t)
            O.append((np.sign(x) * abs(x) ** 0.72 * cy(y), y))

        z_sh_top = SOLE + (0.095 if s == "r" else 0.078)  # right red sneaker is slightly higher-top!

        def sh_ring(z):
            r = 0.044
            k = (z - fj[2]) / max(shin[2] - fj[2], 1e-4)
            cc = fj + (shin - fj) * k + np.array([0, 0.002, 0])
            cc[2] = z
            return [cc + np.array([math.sin(t) * r * 0.96, math.cos(t) * r * 1.06, 0]) for t in T0]

        rows_sn = []
        ws_sn = []
        top_sn = sh_ring(z_sh_top)
        for u in (0.0, 0.22, 0.45, 0.68, 0.86, 1.0):
            r = []
            for (x, y), q3 in zip(O, top_sn):
                p0 = pl(x * 0.96, y * 0.96, SOLE - 0.003 + 0.006 * float(ss(-0.11, -0.175, y)))
                toe = float(ss(-0.02, -0.15, y))
                p1 = p0 + np.array([0, 0, 0.036 + 0.014 * toe])
                p2 = p0 + (q3 - p0) * np.array([0.55, 0.55, 0]) + np.array([0, 0, 0.048 + 0.008 * (1 - toe)])
                r.append(p0 * (1 - u) ** 3 + 3 * p1 * u * (1 - u) ** 2 + 3 * p2 * u * u * (1 - u) + q3 * u ** 3)
            rows_sn.append(r)
            ws_sn.append(wc(float(np.mean([q[2] for q in r]))))
        grid(acc, rows_sn, T["shoe_red"] if s == "r" else T["shoe_lime"], np.array(ws_sn), RECT["shoe_red"] if s == "r" else RECT["shoe_lime"], flip=True)

        # Untied flopping shoelaces trailing off the sneakers!
        p_lc0 = pl(0.0, -0.065, z_sh_top - 0.010)
        for sg in (-1, 1):
            lc_pts = [
                p_lc0 + np.array([sg * 0.012, 0.0, 0.0]),
                p_lc0 + np.array([sg * 0.038, -0.015, -0.024]),
                p_lc0 + np.array([sg * 0.056, -0.028, -0.048]),
                p_lc0 + np.array([sg * 0.072, -0.018, -0.058]),
            ]
            tube(acc, lc_pts, 0.0026, 0.0022, T["lace"], lambda a, b: wfoot, RECT["lace"], k=5)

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

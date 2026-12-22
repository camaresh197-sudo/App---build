"""3D parts for Goofy Adult Drooling Dancer (v2 high-detail edition) matching the 2D concept 1:1:
- Wavy, layered, organic tousled dark-to-teal balding horseshoe hair + curved front cowlick tuft
- Chunky round neon-lime nerd glasses w/ duct-tape bridge wrap, metallic temple hinges, nose pads & glossy lenses
- Glistening translucent drool strand + lip-corner saliva bridge (weighted to drool_1/2)
- Baggy tattered burnt-orange crop tee (smooth torso-only BVH drape, solidified hem, dangling frayed threads,
  torn V-notch teal collar, detailed silver safety pin w/ clasp & coil, seamlessly seated purple/teal sleeves w/ stitched shoulder seams)
- Neon-lime webbed belt w/ beveled silver buckle + prong, duct-tape patch, 5 plaid belt loops, flopping tail w/ eyelets,
  inside-out creased white pocket, and frayed hanging shorts hem threads
- Mismatched wristbands: frayed coral-red terry (right) & lime-green + 3D duct-tape wrap + metallic button snap (left)
- Mismatched socks (accordion-slouched yellow/purple striped right; crumpled-cuff tall white polka-dot left),
  molded cyan left orthopedic ankle brace w/ foam liner trim, Velcro straps, plastic D-ring buckles & silver pivot hinges,
  and beat-up oversized sneakers (rubber toe-cap bumper, 3D tongue, padded collar, 4 pairs of silver eyelets,
  crisscross 3D laces + floppy untied ends w/ aglets, purple midfoot strap & diagonal duct-tape patch on left)."""
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# Acc atlas UV rectangles (x0, x1, y0, y1), v up — zero overlaps
RECT = dict(
    shirt_orange=(0.00, 0.34, 0.66, 0.99),
    shirt_teal=(0.35, 0.56, 0.78, 0.99),
    shirt_purple=(0.57, 0.78, 0.78, 0.99),
    neon_green=(0.79, 0.99, 0.78, 0.99),
    wrist_red=(0.35, 0.50, 0.66, 0.77),
    wrist_green=(0.51, 0.66, 0.66, 0.77),
    pocket=(0.67, 0.83, 0.66, 0.77),
    belt_loop=(0.84, 0.99, 0.66, 0.77),
    shoe_red=(0.00, 0.33, 0.33, 0.65),
    shoe_lime=(0.34, 0.67, 0.33, 0.65),
    shoe_sole=(0.68, 0.84, 0.45, 0.65),
    shoe_toe=(0.85, 0.99, 0.45, 0.65),
    lace=(0.68, 0.84, 0.33, 0.44),
    brace_pad=(0.85, 0.99, 0.33, 0.44),
    sock_yel=(0.00, 0.24, 0.01, 0.32),
    sock_dot=(0.25, 0.49, 0.01, 0.32),
    brace_cyan=(0.50, 0.74, 0.01, 0.32),
    brace_strap=(0.75, 0.99, 0.01, 0.16),
    silver=(0.75, 0.87, 0.17, 0.32),
    duct_tape=(0.88, 0.99, 0.17, 0.32),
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


def torus(p, c, ax, R, r, tag, w, rect, n=16, k=6, sx=1.0, sy=1.0, up=(0, 0, 1)):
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
    """Oriented 3D box centered at c with local (a, b, d) half-extents size=(sa, sb, sd)."""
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


def ribbon(p, pts, half_w, half_t, tag, wf, rect, up=(0, 0, 1), cap0=True, cap1=True):
    """Flat strap/tape/thread ribbon along curve pts."""
    C = curve(pts, max(6, len(pts) * 2))
    rows = []
    ws = []
    for i, c in enumerate(C):
        t = i / (len(C) - 1)
        d = C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]
        a_, b_, _ = frame(d, up=up)
        w_ = half_w(t) if callable(half_w) else half_w
        th_ = half_t(t) if callable(half_t) else half_t
        rows.append([c - a_ * w_ + b_ * th_, c + a_ * w_ + b_ * th_, c + a_ * w_ - b_ * th_, c - a_ * w_ - b_ * th_])
        ws.append(wf(c, t))
    grid(p, rows, tag, np.array(ws), rect, close=True, cap0=cap0, cap1=cap1)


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


def lock(p, pts, width, thick, tag, wf, strip, n=9, k=5, out=None, tip=0.05, vr=(0, 1)):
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
        prof = (0.85 + 0.30 * t if t < 0.30 else 1.0) * (1.0 if t < 0.35 else max(tip, 1.0 - ((t - 0.35) / 0.65) ** 1.2))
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

    # Torso-only BVH excluding arms so the orange shirt drapes cleanly without arm-pinch ridges!
    arm_cols = [BI[n + "_" + s] for n in ("upperarm", "lowerarm", "hand") for s in ("l", "r") if (n + "_" + s) in BI]
    v_arm = sk_w[:, arm_cols].sum(axis=1) > 0.30
    sk_f_torso = [f for f in sk_f if not any(v_arm[vi] or abs(sk_v[vi][0]) > 0.165 for vi in f)]
    bvh_torso = BVHTree.FromPolygons(sk_v, sk_f_torso)

    def skinw(pt):
        co, _, fi, _ = bvh.find_nearest(Vector(pt))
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

    # ================================================================= 1. WAVY LAYERED TOUSLED BALDING HAIR + TEAL COWLICK TUFT
    # (a) Curved messy center-front cowlick tuft (5 layered wavy locks curling playfully up & sideways!)
    for i_c, (dx, dy_k, dz_k, L_c, ang_c, curl_y, w_c) in enumerate((
        (0.000, 0.008, 0.000, 0.062, 0.22, -0.016, 0.0145),
        (-0.009, 0.012, -0.003, 0.050, -0.28, -0.012, 0.0125),
        (0.011, 0.011, -0.002, 0.048, 0.48, -0.010, 0.0120),
        (-0.003, 0.018, 0.001, 0.042, 0.08, 0.012, 0.0110),
        (0.006, 0.016, -0.004, 0.038, 0.65, 0.004, 0.0095),
    )):
        p0 = on_skull(cz((dx, EYE_Y + dy_k, HEAD_TOP - 0.006 + dz_k)), 0.002)
        q = [
            p0 - np.array([0, 0, 0.008]),
            p0 + np.array([math.sin(ang_c) * L_c * 0.28, curl_y * 0.65, L_c * 0.44]),
            p0 + np.array([math.sin(ang_c) * L_c * 0.72, curl_y * 0.30, L_c * 0.86]),
            p0 + np.array([math.sin(ang_c) * L_c * 1.20, -curl_y * 0.55, L_c * 0.94]),
        ]
        lock(hair, q, w_c, w_c * 0.52, T["hair"], lambda a, b: hw, 2 + (i_c % 2), n=9, k=5, out=lambda q_: q_ - Cc, tip=0.04)

    # (b) Layered organic wavy side tufts flaring & curling around both giant ears (2 tiers x 5 = 10 per side!)
    for sx in (1, -1):
        side_specs = [
            # Upper wild teal-tipped waves arcing up & back over ears
            (0.048, 0.028, 0.068, 0.034, 0.018, 0.0155),
            (0.042, 0.048, 0.076, 0.026, 0.024, 0.0160),
            (0.030, 0.066, 0.072, 0.014, 0.026, 0.0150),
            (0.018, 0.036, 0.056, 0.018, 0.014, 0.0135),
            (0.008, 0.058, 0.064, 0.004, 0.022, 0.0145),
            # Lower shaggy locks curving down & slightly out behind the ears
            (-0.006, 0.076, 0.058, -0.012, 0.020, 0.0140),
            (-0.020, 0.082, 0.054, -0.024, 0.016, 0.0135),
            (-0.034, 0.074, 0.046, -0.030, 0.010, 0.0125),
            # Shorter wispy temple curls along the receding balding edge
            (0.054, 0.040, 0.040, 0.018, 0.010, 0.0105),
            (0.032, 0.024, 0.036, 0.010, 0.006, 0.0095),
        ]
        for i_s, (z_off, y_off, out_len, up_kick, back_curl, w_l) in enumerate(side_specs):
            p0 = on_skull(cz((sx * 0.070, EYE_Y + y_off, EYE_Z + z_off)), 0.003)
            out_d = np.array([sx * 0.80, 0.34 + 0.14 * (i_s % 2), 0.16 + up_kick * 6.0])
            out_d /= np.linalg.norm(out_d)
            # Organic S-curve wave instead of straight spike!
            q = [
                p0 - out_d * 0.009,
                p0 + out_d * (out_len * 0.36) + np.array([sx * 0.004, back_curl * 0.25, up_kick * 0.20]),
                p0 + out_d * (out_len * 0.74) + np.array([sx * 0.006, back_curl * 0.85, up_kick * 0.55]),
                p0 + out_d * (out_len * 1.02) + np.array([sx * 0.002, back_curl * 1.30, up_kick * 1.05]),
            ]
            lock(hair, q, w_l, w_l * 0.52, T["hair"], lambda a, b: hw, i_s % 4, n=9, k=5, out=lambda q_: q_ - Cc, tip=0.04)

    # (c) 3-tier shaggy wavy horseshoe back fringe (strictly below the shiny bald crown!)
    for layer, (z_top, z_bot, flare, cnt, w_b) in enumerate((
        (EYE_Z + 0.046, EYE_Z - 0.008, 0.044, 13, 0.0155),
        (EYE_Z + 0.014, EYE_Z - 0.056, 0.036, 13, 0.0150),
        (EYE_Z - 0.018, EYE_Z - 0.090, 0.024, 11, 0.0135),
    )):
        for i in range(cnt):
            ang = math.pi * (0.60 + 0.80 * (i / max(cnt - 1, 1)))
            sa, ca = math.sin(ang), math.cos(ang)
            p0 = on_skull(cz((sa * 0.068, HEAD_CY0 - ca * 0.072, z_top)), 0.004)
            rad_d = np.array([sa, -ca, 0.14 if layer == 0 else -0.22])
            rad_d /= np.linalg.norm(rad_d)
            sway = (0.010 if (i % 2 == 0) else -0.010) * (1.0 - 0.2 * layer)
            tang = np.array([ca, sa, 0.0])
            q = [
                p0 - rad_d * 0.006,
                p0 + rad_d * (flare * 0.42) + tang * (sway * 0.4) + np.array([0, 0, (z_bot - z_top) * 0.28]),
                p0 + rad_d * (flare * 0.86) + tang * (sway * 1.0) + np.array([0, 0, (z_bot - z_top) * 0.68]),
                p0 + rad_d * (flare * (1.12 + 0.22 * (i % 3 == 0))) + tang * (sway * 0.6) + np.array([0, 0, (z_bot - z_top) + 0.012 * (layer == 0)]),
            ]
            lock(hair, q, w_b, w_b * 0.52, T["hair"], lambda a, b: hw, (i + layer) % 4, n=9, k=5, out=lambda q_: q_ - Cc, tip=0.04)

    # ================================================================= 2. CHUNKY ROUND NEON-LIME NERD GLASSES + BRIDGE TAPE + HINGES + LENSES
    el_s = S[np.unique(F[G == "helper-l-eye"])].mean(0)
    er_s = S[np.unique(F[G == "helper-r-eye"])].mean(0)
    g_y = float(min(el_s[1], er_s[1])) - 0.023
    gl_c = np.array([float(el_s[0]) + 0.0075, g_y, float(el_s[2]) + 0.0022])
    gr_c = np.array([float(er_s[0]) - 0.0075, g_y, float(er_s[2]) - 0.0022])
    R_gl = 0.0315

    for sx, gc in ((1, gl_c), (-1, gr_c)):
        torus(acc, gc, (0, -1, 0), R_gl, 0.0058, T["neon_green"], hw, RECT["neon_green"], n=24, k=8)
        # Subtle curved glossy lens inside rim
        lens_rows = [
            [gc + np.array([math.cos(th) * r_, -0.0024 * (1 - r_ / R_gl), math.sin(th) * r_]) for th in np.linspace(0, 2 * math.pi, 18, endpoint=False)]
            for r_ in (R_gl * 0.90, R_gl * 0.48, R_gl * 0.08)
        ]
        grid(glass, lens_rows, T["glass"], hw, (0.04, 0.48, 0.04, 0.96), cap1=True)
        # Metallic silver temple hinge block + twin rivet dots
        p_hg = gc + np.array([sx * (R_gl + 0.004), 0.003, 0.004])
        box(acc, p_hg, (0, 1, 0), (0.0052, 0.0038, 0.0055), T["silver"], hw, RECT["silver"])
        ball(acc, p_hg + np.array([0, -0.0058, 0.001]), 0.0018, T["silver"], hw, RECT["silver"], n=6, m=3)
        # Clear/off-white nose pad tucked inside lower inner rim
        p_np = gc + np.array([-sx * (R_gl * 0.72), 0.009, -0.005])
        ball(acc, p_np, 0.0042, T["pocket"], hw, RECT["pocket"], n=6, m=4, sc=(0.55, 0.9, 1.35))
        # Neon temple arm hooking cleanly over the giant ears
        p_t0 = p_hg + np.array([sx * 0.002, 0.003, 0.0])
        p_t1 = np.array([sx * 0.097, gc[1] + 0.054, gc[2] + 0.004])
        p_t2 = np.array([sx * 0.094, gc[1] + 0.120, gc[2] + 0.002])
        p_t3 = np.array([sx * 0.085, gc[1] + 0.148, gc[2] - 0.026])
        tube(acc, [p_t0, p_t1, p_t2, p_t3], 0.0042, 0.0032, T["neon_green"], lambda a, b: hw, RECT["neon_green"], k=6)

    # Nose bridge + lumpy silver duct-tape repair wrap right in the center!
    p_br_l = gl_c + np.array([-R_gl * 0.96, 0, 0.003])
    p_br_r = gr_c + np.array([R_gl * 0.96, 0, 0.003])
    p_br_m = 0.5 * (p_br_l + p_br_r) + np.array([0, -0.005, 0.006])
    tube(acc, [p_br_l, p_br_m, p_br_r], 0.0044, 0.0044, T["neon_green"], lambda a, b: hw, RECT["neon_green"], k=6)
    tape_pts = [p_br_m + np.array([-0.0055, -0.0005, 0.0]), p_br_m + np.array([0.0, -0.001, 0.0008]), p_br_m + np.array([0.0055, -0.0005, 0.0])]
    tube(acc, tape_pts, 0.0062, 0.0062, T["duct_tape"], lambda a, b: hw, RECT["duct_tape"], k=8, segs=6)

    # ================================================================= 3. GLISTENING TRANSLUCENT DROOL STRAND + LIP SALIVA BRIDGE
    dt0 = DROOL_TOP + np.array([0.002, 0.014, 0.003])
    dt1 = DROOL_TOP + np.array([0.001, 0.006, -0.003])
    dm1 = DROOL_MID + np.array([0.000, 0.004, 0.000])
    db1 = DROOL_BOT + np.array([0.000, 0.003, 0.008])
    d_pts = curve([dt0, dt1, dm1, db1], 16)
    d_rows = []
    d_ws = []
    for i_d, pt in enumerate(d_pts):
        t = i_d / (len(d_pts) - 1)
        d = d_pts[min(i_d + 1, len(d_pts) - 1)] - d_pts[max(i_d - 1, 0)]
        a_, b_, _ = frame(d, up=(0, 1, 0))
        if t < 0.72:
            r = 0.0035 * (1 - t) + 0.0014 * t + 0.0004 * math.sin(t * 18.0)
        else:
            u_d = (t - 0.72) / 0.28
            r = 0.0014 + 0.0038 * math.sin(u_d * math.pi * 0.85)
        d_rows.append([pt + (a_ * math.cos(th) + b_ * math.sin(th)) * r for th in np.linspace(0, 2 * math.pi, 8, endpoint=False)])
        if t < 0.25:
            d_ws.append(B(head=1.0 - t * 2.0, drool_1=t * 2.0))
        elif t < 0.65:
            u = (t - 0.25) / 0.40
            d_ws.append(B(drool_1=1.0 - u, drool_2=u))
        else:
            d_ws.append(B(drool_2=1.0))
    grid(glass, d_rows, T["drool"], np.array(d_ws), (0.52, 0.96, 0.04, 0.96), cap0=True, cap1=True)

    # Secondary tiny glistening saliva strand stretching across the open mouth corner!
    s_p0 = dt0 + np.array([0.006, 0.001, 0.007])
    s_p1 = dt0 + np.array([0.004, -0.001, -0.001])
    s_p2 = dt0 + np.array([0.005, 0.001, -0.009])
    tube(glass, [s_p0, s_p1, s_p2], 0.0013, 0.0013, T["drool"], lambda a, b: hw, (0.54, 0.94, 0.06, 0.94), k=6, segs=6)

    # ================================================================= 4. BAGGY MANGLED BURNT-ORANGE CROP TEE + SHOULDER YOKE + SEAMLESS MISMATCHED SLEEVES + SAFETY PIN
    SH_L = HEAD["upperarm_l"]
    SH_R = HEAD["upperarm_r"]
    SH_Z_S = float(SH_L[2])
    SH_X_S = abs(float(SH_L[0]))
    SH_Y_S = float(SH_L[1])
    WAIST_Z_S = float(cz((0, 0, WAIST_Z0))[2])
    SHIRT_BOT_Z = WAIST_Z_S + 0.046

    # Start angle at pi (CENTER BACK) so there is ZERO UV seam down the center of his chest!
    n_ang = 44
    n_body = 11
    n_yoke = 4
    angs = np.linspace(math.pi, 3.0 * math.pi, n_ang, endpoint=False)

    # (a) Body tube from jagged ripped crop hem up to upper chest / shoulder line
    raw_rad = np.zeros((n_body, n_ang))
    z_grid = np.zeros((n_body, n_ang))
    for iz in range(n_body):
        tv = iz / (n_body - 1)
        r_cap = (SH_X_S + 0.012) if tv > 0.65 else 0.132
        for ia, a in enumerate(angs):
            d = np.array([math.sin(a), -math.cos(a), 0.0])
            rip_z = (
                0.022 * math.sin(a * 5.0 + 0.7)
                + 0.013 * math.cos(a * 11.0 - 0.3)
                + 0.007 * math.sin(a * 19.0 + 1.1)
            )
            z_lo = SHIRT_BOT_Z + rip_z
            # Upper chest / shoulder cap height (higher on sides over deltoids, slightly lower in front)
            side_w = abs(math.sin(a)) ** 1.5
            z_sh_top = SH_Z_S + 0.016 + 0.022 * side_w - 0.014 * max(0.0, math.cos(a - 0.20)) ** 1.6
            zz = z_lo * (1.0 - tv) + z_sh_top * tv
            z_grid[iz, ia] = zz
            h_, _ = hit(np.array([0.0, SH_Y_S, zz]) + d * 0.45, -d, tree=bvh)
            r_hit = float(np.hypot(h_[0], h_[1] - SH_Y_S))
            # Guarantee full shoulder width across upper chest/deltoids (never narrows into a bib!)
            r_min = (SH_X_S * 0.94 * side_w + 0.088 * (1.0 - side_w)) if tv > 0.65 else 0.075
            raw_rad[iz, ia] = min(max(r_hit, r_min), r_cap)

    # Smooth angularly so cotton drapes softly with ZERO rib bumps or seams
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
            drape = (0.024 * (1.0 - tv) + 0.010 * tv) + (0.0045 * math.sin(a * 6.0 + 0.5) + 0.0025 * math.cos(a * 11.0)) * (1.0 - 0.72 * tv)
            r_cur = smooth_rad[iz, ia] + drape
            pt = np.array([math.sin(a) * r_cur, SH_Y_S - math.cos(a) * r_cur, zz])
            ring.append(pt)
            rw.append(skinw(pt))
        sh_rows.append(ring)
        sh_ws.append(rw)

    # (b) Seamless shoulder yoke curving over the top of BOTH shoulders right to the torn teal neck collar!
    neck_rx, neck_ry = 0.068, 0.070
    neck_ring = []
    for ia, a in enumerate(angs):
        # Asymmetric sagging torn neckline (sags lower on front-right near safety pin, matching 2D concept!)
        neck_dip = 0.036 * max(0.0, math.cos(a - 0.25)) ** 1.7 + 0.012 * max(0.0, math.cos(a + 0.55)) ** 4.0 + 0.010 * max(0.0, -math.cos(a)) ** 2
        zn = SH_Z_S + 0.066 - neck_dip
        nx_ = math.sin(a) * neck_rx
        ny_ = SH_Y_S - math.cos(a) * neck_ry
        # Lift slightly off neck/collarbone surface so it never clips skin
        h_n, _ = hit(np.array([nx_, ny_, zn]) + np.array([math.sin(a), -math.cos(a), 0.25]) * 0.25, np.array([-math.sin(a), math.cos(a), -0.25]), tree=bvh)
        if np.linalg.norm(h_n[:2] - np.array([0, SH_Y_S])) > np.hypot(nx_, ny_ - SH_Y_S) - 0.008:
            nx_, ny_ = h_n[0] + math.sin(a) * 0.010, h_n[1] - math.cos(a) * 0.010
        neck_ring.append(np.array([nx_, ny_, zn]))

    sh_edge = sh_rows[-1]
    for iy in range(1, n_yoke + 1):
        ty = iy / n_yoke
        # Ease inward over the shoulder dome
        ring = []
        rw = []
        for ia, a in enumerate(angs):
            p0 = sh_edge[ia]
            p1 = neck_ring[ia]
            # Smooth dome arc over the trapezius/shoulders!
            p_lerp = p0 * (1.0 - ty) + p1 * ty
            dome_z = 0.016 * math.sin(ty * math.pi) * (0.35 + 0.65 * abs(math.sin(a)))
            p_cand = p_lerp + np.array([0.0, 0.0, dome_z])
            # Raycast straight down strictly from below chin/ears (SH_Z_S + 0.080) onto shoulder/clavicle surface!
            h_top, _ = hit(np.array([p_cand[0], p_cand[1], SH_Z_S + 0.080]), (0.0, 0.0, -1.0), tree=bvh)
            if (SH_Z_S - 0.02) < h_top[2] < (SH_Z_S + 0.066) and p_cand[2] < h_top[2] + 0.011:
                p_cand[2] = h_top[2] + 0.011
            p_cand[2] = min(p_cand[2], SH_Z_S + 0.070)
            ring.append(p_cand)
            rw.append(skinw(p_cand))
        sh_rows.append(ring)
        sh_ws.append(rw)

    # Solidified rolled inner hem rim at bottom (gives cloth real physical thickness!)
    hem_in = [
        np.array([q[0] * 0.94, SH_Y_S + (q[1] - SH_Y_S) * 0.94, q[2] + 0.005])
        for q in sh_rows[0]
    ]
    sh_rows_full = [hem_in] + sh_rows
    sh_ws_full = [sh_ws[0]] + sh_ws
    sh_w_flat = [w_ for rw in sh_ws_full for w_ in rw]
    grid(acc, sh_rows_full, T["shirt_orange"], np.array(sh_w_flat), RECT["shirt_orange"], close=True)

    # Dangling frayed cloth strips / loose threads hanging off the ripped crop-tee hem!
    for idx_f in (2, 7, 13, 19, 25, 31, 36, 41):
        p_f0 = sh_rows[0][idx_f]
        L_f = 0.022 + 0.018 * ((idx_f * 7) % 5) / 4.0
        sw_f = 0.006 * math.sin(idx_f * 2.3)
        wf_ = skinw(p_f0)
        f_pts = [
            p_f0 + np.array([0, 0, 0.004]),
            p_f0 + np.array([sw_f * 0.4, -0.002, -L_f * 0.5]),
            p_f0 + np.array([sw_f, 0.001, -L_f]),
        ]
        tube(acc, f_pts, 0.0024, 0.0007, T["shirt_orange"], lambda a, b, w_=wf_: w_, RECT["shirt_orange"], k=4, segs=5)

    # Torn teal crew-neck collar rib trim seated cleanly around the top of the shoulder yoke!
    col_pts = sh_rows[-1]
    col_rows = [
        [q + np.array([0, 0, -0.012]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.045 for q in col_pts],
        [q + np.array([0, 0, 0.004]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.065 for q in col_pts],
        [q + np.array([0, 0, 0.007]) - np.array([q[0], q[1] - SH_Y_S, 0]) * 0.040 for q in col_pts],
    ]
    col_w = [skinw(q) for r in col_rows for q in r]
    grid(acc, col_rows, T["shirt_teal"], np.array(col_w), RECT["shirt_teal"], close=True)

    # Detailed giant metallic silver safety pin anchored directly ON the outer front-left orange chest surface!
    # angs starts at pi (back), so front-center is index n_ang//2 = 22, front-left (+X) is indices 24..27
    p_sp1 = sh_rows[n_body - 2][24] + np.array([0.0, -0.006, 0.0])
    p_sp2 = sh_rows[n_body + 1][27] + np.array([0.0, -0.006, 0.0])
    w_sp = skinw(0.5 * (p_sp1 + p_sp2))
    d_sp = p_sp2 - p_sp1
    d_sp_u = d_sp / max(np.linalg.norm(d_sp), 1e-8)
    perp_sp = np.cross(d_sp_u, np.array([0, -1, 0]))
    perp_sp /= max(np.linalg.norm(perp_sp), 1e-8)
    tube(acc, [p_sp1, p_sp2], 0.0028, 0.0024, T["silver"], lambda a, b: w_sp, RECT["silver"], k=6)
    tube(acc, [p_sp1 + perp_sp * 0.012, p_sp2 + perp_sp * 0.012], 0.0025, 0.0025, T["silver"], lambda a, b: w_sp, RECT["silver"], k=6)
    torus(acc, p_sp1 + perp_sp * 0.006, (0, -1, 0), 0.0068, 0.0026, T["silver"], w_sp, RECT["silver"], n=12, k=5)
    torus(acc, p_sp1 + perp_sp * 0.006 + np.array([0, -0.0026, 0]), (0, -1, 0), 0.0064, 0.0022, T["silver"], w_sp, RECT["silver"], n=12, k=5)
    box(acc, p_sp2 + perp_sp * 0.006, d_sp_u, (0.0085, 0.0044, 0.0110), T["silver"], w_sp, RECT["silver"])

    # Seamlessly seated mismatched ragged short sleeves: LEFT (+X) = TEAL, RIGHT (-X) = PURPLE!
    for s, sx, tag_sl, rect_sl in (("l", 1, T["shirt_teal"], RECT["shirt_teal"]), ("r", -1, T["shirt_purple"], RECT["shirt_purple"])):
        p_sh = HEAD["upperarm_" + s]
        p_el = HEAD["lowerarm_" + s]
        # Start cleanly inside the orange shoulder yoke cap at t=-0.16 so there is ZERO bare shoulder gap!
        sl_pts = [p_sh * (1 - t) + p_el * t for t in np.linspace(-0.16, 0.80, 10)]
        sl_rows = []
        sl_ws = []
        n_sl = 22
        for i_s, pt in enumerate(sl_pts):
            t = i_s / (len(sl_pts) - 1)
            d = sl_pts[min(i_s + 1, len(sl_pts) - 1)] - sl_pts[max(i_s - 1, 0)]
            a_, b_, _ = frame(d, up=(0, 0, 1))
            ring = []
            # Taper neatly at the shoulder seam so sleeve joins smoothly onto orange shoulder yoke
            cap_taper = 0.82 + 0.18 * min(1.0, t / 0.25)
            for j in range(n_sl):
                ang = 2 * math.pi * j / n_sl
                rd = a_ * math.cos(ang) + b_ * math.sin(ang)
                rip_l = (0.017 * math.sin(ang * 5.0 + sx) + 0.010 * math.cos(ang * 9.0) + 0.005 * math.sin(ang * 13.0)) * (t ** 2)
                r_sl = (0.056 + 0.011 * t + 0.003 * math.sin(ang * 5.0)) * cap_taper
                z_lift = 0.008 * max(0.0, rd[2]) * (1.0 - t)
                ring.append(pt + d * (rip_l / max(np.linalg.norm(d), 1e-6)) + rd * r_sl + np.array([0, 0, z_lift]))
            sl_rows.append(ring)
            sl_ws.append(B(**{"upperarm_" + s: 0.72 + 0.28 * t, "spine_03": 0.28 * (1 - t)}))
        grid(acc, sl_rows, tag_sl, np.array(sl_ws), rect_sl, close=True, flip=(sx < 0))

        # Dangling frayed threads hanging off each ripped sleeve cuff!
        for jf in (2, 8, 14, 19):
            pf0 = sl_rows[-1][jf]
            w_sf = B(**{"upperarm_" + s: 0.95, "lowerarm_" + s: 0.05})
            tube(acc, [pf0, pf0 + np.array([sx * 0.004, 0.0, -0.016]), pf0 + np.array([sx * 0.006, -0.002, -0.030])], 0.0020, 0.0006, tag_sl, lambda a, b, w_=w_sf: w_, rect_sl, k=4, segs=5)

    # ================================================================= 5. NEON-LIME BELT, DUCT-TAPE PATCH, 5 PLAID BELT LOOPS, BUCKLE + PRONG, FLOPPING TAIL & POCKET
    A_w = np.linspace(0, 2 * math.pi, 36, endpoint=False)
    wb_pts = []
    wb_ns = []
    for a in A_w:
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        z_a = WAIST_Z_S + 0.008 * float(ss(-0.06, 0.05, -math.cos(a) * 0.06))
        h_, _ = hit(np.array([0.0, 0.0, z_a]) + d * 0.45, -d, tree=bvh_torso)
        wb_pts.append(h_)
        wb_ns.append(d)

    wb_rows = []
    wb_w_list = []
    for dz, l_off in ((-0.015, 0.004), (-0.016, 0.014), (0.015, 0.014), (0.014, 0.004)):
        ring = [p + d * l_off + np.array([0, 0, dz]) for p, d in zip(wb_pts, wb_ns)]
        wb_rows.append(ring)
        wb_w_list.extend([skinw(q) for q in ring])
    grid(acc, wb_rows, T["neon_green"], np.array(wb_w_list), RECT["neon_green"], close=True)

    # Silver duct-tape repair wrap around back-right of neon belt (matches 2D concept back view!)
    tp_idx = [i for i in range(13, 18)]
    tp_rows = []
    tp_ws = []
    for dz, l_off in ((-0.018, 0.012), (-0.018, 0.0175), (0.017, 0.0175), (0.017, 0.012)):
        ring = [wb_pts[i] + wb_ns[i] * l_off + np.array([0, 0, dz]) for i in tp_idx]
        tp_rows.append(ring)
        tp_ws.extend([skinw(q) for q in ring])
    grid(acc, tp_rows, T["duct_tape"], np.array(tp_ws), RECT["duct_tape"], close=False)

    # 5 mismatched pink-plaid fabric belt loops around the waist (one slightly crooked!)
    for i_lp, idx_b in enumerate((3, 9, 17, 24, 32)):
        p_lp = wb_pts[idx_b]
        n_lp = wb_ns[idx_b]
        tang_lp = np.array([-n_lp[1], n_lp[0], 0.0])
        tilt = 0.005 if i_lp == 1 else (-0.004 if i_lp == 4 else 0.0)
        lp_pts = [
            p_lp + n_lp * 0.009 + np.array([0, 0, -0.023]) - tang_lp * tilt,
            p_lp + n_lp * 0.0175 + np.array([0, 0, -0.010]),
            p_lp + n_lp * 0.0175 + np.array([0, 0, 0.010]),
            p_lp + n_lp * 0.009 + np.array([0, 0, 0.022]) + tang_lp * tilt,
        ]
        w_lp = skinw(p_lp)
        ribbon(acc, lp_pts, 0.0065, 0.0022, T["belt_loop"], lambda a, b, w_=w_lp: w_, RECT["belt_loop"], up=n_lp)

    # Detailed 3D metallic rectangular buckle + center prong pin + keeper loop!
    p_bk, n_bk = hit(np.array([0.0, -0.45, WAIST_Z_S]), (0, 1, 0), tree=bvh_torso)
    p_bk = p_bk + n_bk * 0.0175
    wb_bk = skinw(p_bk)
    bw_h, bh_h = 0.024, 0.020
    bk_loop = [
        p_bk + np.array([-bw_h, -0.002, -bh_h]),
        p_bk + np.array([bw_h, -0.002, -bh_h]),
        p_bk + np.array([bw_h, -0.002, bh_h]),
        p_bk + np.array([-bw_h, -0.002, bh_h]),
        p_bk + np.array([-bw_h, -0.002, -bh_h]),
    ]
    tube(acc, bk_loop, 0.0044, 0.0044, T["silver"], lambda a, b: wb_bk, RECT["silver"], k=6, cap0=False, cap1=False, segs=16)
    # Center crossbar + buckle prong pin
    tube(acc, [p_bk + np.array([-0.008, -0.002, -bh_h]), p_bk + np.array([-0.008, -0.002, bh_h])], 0.0028, 0.0028, T["silver"], lambda a, b: wb_bk, RECT["silver"], k=5)
    tube(acc, [p_bk + np.array([-0.008, -0.004, 0.0]), p_bk + np.array([bw_h + 0.002, -0.005, 0.0])], 0.0024, 0.0018, T["silver"], lambda a, b: wb_bk, RECT["silver"], k=5)

    # Loose flopping neon belt tail with silver eyelets!
    bt_pts = curve([
        p_bk + np.array([0.025, -0.004, 0.002]),
        p_bk + np.array([0.056, -0.012, -0.028]),
        p_bk + np.array([0.074, -0.016, -0.068]),
        p_bk + np.array([0.084, -0.014, -0.104]),
    ], 10)
    bt_rows = []
    bt_ws = []
    for i_b, pt in enumerate(bt_pts):
        t = i_b / (len(bt_pts) - 1)
        d = bt_pts[min(i_b + 1, len(bt_pts) - 1)] - bt_pts[max(i_b - 1, 0)]
        a_, b_, _ = frame(d, up=(0, -1, 0))
        w_t = 0.015 * (1.0 - 0.25 * max(0.0, (t - 0.80) / 0.20))
        th_t = 0.0036
        bt_rows.append([pt - a_ * w_t + b_ * th_t, pt + a_ * w_t + b_ * th_t, pt + a_ * w_t - b_ * th_t, pt - a_ * w_t - b_ * th_t])
        bt_ws.append(B(pelvis=1.0 - t, belt_tail=t))
    grid(acc, bt_rows, T["neon_green"], np.array(bt_ws), RECT["neon_green"], close=True, cap1=True)
    # 3 silver punched belt eyelets along the flopping tail
    for idx_e in (3, 5, 7):
        te = idx_e / (len(bt_pts) - 1)
        torus(acc, bt_pts[idx_e] + np.array([0, -0.0038, 0]), (0, -1, 0), 0.0032, 0.0011, T["silver"], B(pelvis=1.0 - te, belt_tail=te), RECT["silver"], n=8, k=4)

    # Inside-out white left pocket hanging from hip with soft creases!
    p_pk, _ = hit(np.array([0.45, -0.02, WAIST_Z_S - 0.052]), (-1, 0, 0), tree=bvh_torso)
    pk_pts = [
        p_pk + np.array([0.005, 0.0, 0.006]),
        p_pk + np.array([0.028, -0.005, -0.022]),
        p_pk + np.array([0.032, -0.008, -0.060]),
        p_pk + np.array([0.020, -0.004, -0.088]),
    ]
    pk_rows = []
    for i_p, pt in enumerate(pk_pts):
        t = i_p / (len(pk_pts) - 1)
        rx_p = 0.014 * (0.65 + 0.55 * math.sin(t * math.pi))
        ry_p = 0.032 * (0.58 + 0.62 * math.sin(t * math.pi))
        ring = []
        for th in np.linspace(0, 2 * math.pi, 14, endpoint=False):
            crease = 1.0 + 0.14 * math.sin(th * 3.0 + t * 4.0)
            ring.append(pt + np.array([math.cos(th) * rx_p * crease, math.sin(th) * ry_p * crease, 0]))
        pk_rows.append(ring)
    grid(acc, pk_rows, T["pocket"], skinw(p_pk), RECT["pocket"], cap0=True, cap1=True)

    # Frayed dangling pink plaid threads hanging from the ripped shorts leg hems!
    HEM_Z_S = float(cz((0, 0, HEM_Z0))[2])
    for s, sx in (("l", 1), ("r", -1)):
        th_pt = HEAD["thigh_" + s]
        kn_pt = HEAD["calf_" + s]
        k_h = (HEM_Z_S - th_pt[2]) / max(kn_pt[2] - th_pt[2], -1e-4)
        c_h = th_pt + (kn_pt - th_pt) * k_h
        c_h[2] = HEM_Z_S
        w_sh = B(**{"thigh_" + s: 1.0})
        for j_t, ang_t in enumerate((-0.8, 0.2, 1.3, 2.5)):
            rd = np.array([math.sin(ang_t), -math.cos(ang_t), 0.0])
            pt0 = c_h + rd * 0.056 + np.array([0, 0, 0.008 * math.sin(ang_t * 3.0)])
            Lt = 0.022 + 0.014 * (j_t % 2)
            tube(acc, [pt0, pt0 + rd * 0.003 + np.array([0, 0, -Lt * 0.5]), pt0 + rd * 0.005 + np.array([0, 0, -Lt])], 0.0020, 0.0006, T["belt_loop"], lambda a, b, w_=w_sh: w_, RECT["belt_loop"], k=4, segs=5)

    # ================================================================= 6. MISMATCHED WRISTBANDS (w/ 3D duct-tape wrap & snap button!)
    for s, sx, tag_w, rect_w in (("r", -1, T["wrist_red"], RECT["wrist_red"]), ("l", 1, T["wrist_green"], RECT["wrist_green"])):
        p_wr = HEAD["hand_" + s]
        p_el = HEAD["lowerarm_" + s]
        d_wr = p_wr - p_el
        d_wr /= max(np.linalg.norm(d_wr), 1e-8)
        a_, b_, _ = frame(d_wr, up=(0, 0, 1))
        wr_rows = []
        wr_ws = []
        for off_w, rad_k in ((-0.048, 0.004), (-0.042, 0.0115), (-0.026, 0.0120), (-0.010, 0.0115), (-0.004, 0.004)):
            pt = p_wr + d_wr * off_w
            ring = []
            for j in range(16):
                ang = 2 * math.pi * j / 16
                rd = a_ * math.cos(ang) + b_ * math.sin(ang)
                h_, _ = hit(pt + rd * 0.14, -rd)
                dist = min(0.034, max(0.018, float(np.dot(h_ - pt, rd))))
                fray = 0.0014 * math.sin(ang * 7.0) if s == "r" else 0.0
                ring.append(pt + rd * (dist + rad_k + fray))
            wr_rows.append(ring)
            wr_ws.append(B(**{"lowerarm_" + s: 0.78, "hand_" + s: 0.22}))
        grid(acc, wr_rows, tag_w, np.array(wr_ws), rect_w, close=True, flip=(sx < 0))
        if s == "l":
            # Distinct 3D silver duct-tape repair band wrapped around the green wristband + raised silver snap button!
            dt_rows = []
            for off_t, rad_t in ((-0.032, 0.0135), (-0.018, 0.0135)):
                pt = p_wr + d_wr * off_t
                ring = []
                for j in range(16):
                    ang = 2 * math.pi * j / 16
                    rd = a_ * math.cos(ang) + b_ * math.sin(ang)
                    h_, _ = hit(pt + rd * 0.14, -rd)
                    dist = min(0.034, max(0.018, float(np.dot(h_ - pt, rd))))
                    ring.append(pt + rd * (dist + rad_t))
                dt_rows.append(ring)
            grid(acc, dt_rows, T["duct_tape"], B(lowerarm_l=0.78, hand_l=0.22), RECT["duct_tape"], close=True)
            pt_b = p_wr - d_wr * 0.025 + b_ * 0.034
            torus(acc, pt_b, b_, 0.0068, 0.0024, T["silver"], B(lowerarm_l=0.8, hand_l=0.2), RECT["silver"], n=10, k=5)
            ball(acc, pt_b, 0.0052, T["silver"], B(lowerarm_l=0.8, hand_l=0.2), RECT["silver"], n=7, m=4, sc=(1.0, 0.55, 1.0))

    # ================================================================= 7. MISMATCHED SOCKS + DETAILED CYAN ANKLE BRACE + SUPER-DETAILED SNEAKERS
    for s, sx in (("r", -1), ("l", 1)):
        fj = HEAD["foot_" + s]
        shin = HEAD["calf_" + s]
        ax_ = fj[0]
        wfoot = B(**{"foot_" + s: 1.0})
        wc = lambda z: B(**{"foot_" + s: 1.0 - float(ss(SOLE + 0.04, SOLE + 0.12, z)), "calf_" + s: float(ss(SOLE + 0.04, SOLE + 0.12, z))})
        ot = sx * 0.10

        # (a) Mismatched socks with rich accordion slouch (right) / crumpled torn top cuff (left)!
        z_sock_bot = SOLE + 0.055
        z_sock_top = SOLE + (0.215 if s == "r" else 0.278)
        sock_rows = []
        sock_ws = []
        for iz, zz in enumerate(np.linspace(z_sock_bot, z_sock_top, 12)):
            t_s = iz / 11.0
            k_c = (zz - fj[2]) / max(shin[2] - fj[2], 1e-4)
            cc = fj + (shin - fj) * k_c
            cc[2] = zz
            if s == "r":
                slouch = 0.0065 * math.sin(t_s * 16.0) + 0.0050
            else:
                # Folded crumpled cuff at very top of left tall polka-dot sock
                cuff = 0.0045 * max(0.0, (t_s - 0.82) / 0.18)
                slouch = 0.0025 * math.sin(t_s * 10.0) + 0.0045 + cuff
            ring = []
            for j in range(18):
                ang = 2 * math.pi * j / 18
                rd = np.array([math.sin(ang), -math.cos(ang), 0.0])
                h_, _ = hit(cc + rd * 0.14, -rd)
                dist = min(0.040, max(0.024, float(np.dot(h_ - cc, rd))))
                z_wob = (0.006 * math.sin(ang * 3.0 + 0.5) if (s == "l" and iz == 11) else 0.0)
                ring.append(cc + rd * (dist + slouch) + np.array([0, 0, z_wob]))
            sock_rows.append(ring)
            sock_ws.append(wc(zz))
        grid(acc, sock_rows, T["sock_yel"] if s == "r" else T["sock_dot"], np.array(sock_ws), RECT["sock_yel"] if s == "r" else RECT["sock_dot"], close=True)

        # (b) Detailed molded cyan orthopedic ankle brace (AFO) on LEFT leg (+X) w/ foam padding liner, buckles & metal pivot hinges!
        if s == "l":
            br_z0 = SOLE + 0.052
            br_z1 = SOLE + 0.218
            br_angs = np.linspace(math.pi * 0.32, math.pi * 1.68, 16)
            # Outer molded cyan shell + inner thickened rim (solid 3D wall!)
            br_rows = []
            br_ws = []
            for iz, zz in enumerate(np.linspace(br_z0, br_z1, 9)):
                t_b = iz / 8.0
                k_c = (zz - fj[2]) / max(shin[2] - fj[2], 1e-4)
                cc = fj + (shin - fj) * k_c
                cc[2] = zz
                r_shell = 0.045 + 0.0035 * t_b
                row_out = [cc + np.array([math.sin(ang) * r_shell * 0.96, -math.cos(ang) * r_shell * 1.06, 0.0]) for ang in br_angs]
                br_rows.append(row_out)
                br_ws.append(wc(zz))
            grid(acc, br_rows, T["brace_cyan"], np.array(br_ws), RECT["brace_cyan"], close=False)

            # Soft grey-white neoprene foam liner peeking cleanly around the top & front vertical edges of the cyan shell!
            pad_top_pts = [q + np.array([0, 0, 0.005]) - np.array([q[0] - ax_, q[1] - fj[1], 0]) * 0.06 for q in br_rows[-1]]
            tube(acc, pad_top_pts, 0.0055, 0.0055, T["brace_pad"], lambda c_, t_: wc(br_z1), RECT["brace_pad"], k=6, segs=16)
            for edge_i in (0, -1):
                edge_pts = [row[edge_i] for row in br_rows]
                tube(acc, edge_pts, 0.0044, 0.0044, T["brace_pad"], lambda c_, t_: wc(c_[2]), RECT["brace_pad"], k=6, segs=10)

            # Twin Velcro straps wrapping around brace + 3D dark teal plastic D-ring buckles on front-outer side!
            for z_st in (SOLE + 0.115, SOLE + 0.186):
                k_c = (z_st - fj[2]) / max(shin[2] - fj[2], 1e-4)
                cc = fj + (shin - fj) * k_c
                cc[2] = z_st
                st_rows = []
                for dz_s, rad_s in ((-0.013, 0.042), (-0.013, 0.051), (0.013, 0.051), (0.013, 0.042)):
                    ring = [cc + np.array([math.sin(ang) * rad_s * 0.96, -math.cos(ang) * rad_s * 1.06, dz_s]) for ang in np.linspace(0, 2 * math.pi, 20, endpoint=False)]
                    st_rows.append(ring)
                grid(acc, st_rows, T["brace_strap"], wc(z_st), RECT["brace_strap"], close=True)
                # 3D rectangular strap buckle clasp on outer-front face
                p_bcl = cc + np.array([0.036, -0.038, 0.0])
                box(acc, p_bcl, (0.7, -0.7, 0.0), (0.009, 0.017, 0.005), T["silver"], wc(z_st), RECT["silver"])

            # Detailed metallic side ankle pivot hinge discs + center pivot screws!
            for sg in (-1, 1):
                p_hg_a = np.array([ax_ + sg * 0.046, fj[1] + 0.004, SOLE + 0.074])
                torus(acc, p_hg_a, (sg, 0, 0), 0.0095, 0.0032, T["silver"], wfoot, RECT["silver"], n=12, k=5)
                ball(acc, p_hg_a + np.array([sg * 0.002, 0, 0]), 0.0062, T["silver"], wfoot, RECT["silver"], n=8, m=4, sc=(0.5, 1.0, 1.0))

        # (c) Beat-up oversized goofy sneakers w/ toe-cap bumper, 3D tongue, padded collar, eyelets & crisscross laces!
        def pl(x, y, z):
            return np.array([ax_ + x * math.cos(ot) - y * math.sin(ot), fj[1] - 0.022 + x * math.sin(ot) + y * math.cos(ot), z])

        cy = lambda y: 0.050 - 0.006 * ss(-0.04, 0.03, y) + 0.008 * ss(-0.04, -0.14, y)
        n_s = 28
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

        # Chunky sculpted vulcanized rubber sole with raised foxing ridge
        sole_rows = [
            s_ring(0.93, 0.0),
            s_ring(1.03, 0.005),
            s_ring(1.05, SOLE * 0.55),
            s_ring(1.04, SOLE - 0.003),
            s_ring(1.01, SOLE + 0.005),
            s_ring(0.88, SOLE + 0.005),
        ]
        grid(acc, sole_rows, T["shoe_sole"], wfoot, RECT["shoe_sole"], cap0=True)

        # Raised scuffed rubber toe-cap bumper wrapping around the front toe of BOTH sneakers!
        toe_pts_2d = [(x, y) for x, y in out if y < -0.115]
        # Sort left-to-right across toe front
        toe_pts_2d.sort(key=lambda q: q[0])
        if len(toe_pts_2d) >= 5:
            tc_rows = [
                [pl(x * 1.04, y * 1.04, SOLE + 0.002 + 0.008 * float(ss(-0.11, -0.175, y))) for x, y in toe_pts_2d],
                [pl(x * 1.03, y * 1.03, SOLE + 0.018 + 0.008 * float(ss(-0.11, -0.175, y))) for x, y in toe_pts_2d],
                [pl(x * 0.94, y * 0.94, SOLE + 0.032 + 0.006 * float(ss(-0.11, -0.175, y))) for x, y in toe_pts_2d],
                [pl(x * 0.80, y * 0.80, SOLE + 0.042) for x, y in toe_pts_2d],
            ]
            grid(acc, tc_rows, T["shoe_toe"], wfoot, RECT["shoe_toe"], close=False)

        # Sneaker upper lofted over oversized goofy toe box up to ankle collar
        n_u = 24
        T0 = [2 * math.pi * i / n_u for i in range(n_u)]
        O = []
        for t in T0:
            yy = math.cos(t)
            y = (0.068 if yy > 0 else 0.175) * np.sign(yy) * abs(yy) ** 0.84
            x = math.sin(t)
            O.append((np.sign(x) * abs(x) ** 0.72 * cy(y), y))

        z_sh_top = SOLE + (0.098 if s == "r" else 0.080)

        def sh_ring(z):
            r = 0.045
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
                p1 = p0 + np.array([0, 0, 0.036 + 0.015 * toe])
                p2 = p0 + (q3 - p0) * np.array([0.55, 0.55, 0]) + np.array([0, 0, 0.048 + 0.008 * (1 - toe)])
                r.append(p0 * (1 - u) ** 3 + 3 * p1 * u * (1 - u) ** 2 + 3 * p2 * u * u * (1 - u) + q3 * u ** 3)
            rows_sn.append(r)
            ws_sn.append(wc(float(np.mean([q[2] for q in r]))))
        grid(acc, rows_sn, T["shoe_red"] if s == "r" else T["shoe_lime"], np.array(ws_sn), RECT["shoe_red"] if s == "r" else RECT["shoe_lime"], flip=True)

        # Padded sneaker ankle collar rim + 3D sneaker tongue sticking up in front!
        tube(acc, top_sn + [top_sn[0]], 0.0062, 0.0062, T["shoe_toe"] if s == "r" else T["shirt_purple"], lambda c_, t_: wc(z_sh_top), RECT["shoe_toe"] if s == "r" else RECT["shirt_purple"], k=6, cap0=False, cap1=False, segs=n_u)
        tg_pts = [
            pl(0.0, -0.105, SOLE + 0.048),
            pl(0.0, -0.072, SOLE + 0.072),
            pl(0.0, -0.052, z_sh_top + 0.014),
            pl(0.0, -0.056, z_sh_top + 0.026),
        ]
        ribbon(acc, tg_pts, lambda t_: 0.024 + 0.005 * t_, 0.0045, T["shoe_red"] if s == "r" else T["shoe_lime"], lambda c_, t_: wfoot, RECT["shoe_red"] if s == "r" else RECT["shoe_lime"], up=(0, -1, 0))

        # 4 pairs of metallic silver eyelets + crisscross 3D shoelaces up the vamp!
        ey_l, ey_r = [], []
        for ie, (ye, ze, xe) in enumerate((
            (-0.118, SOLE + 0.050, 0.022),
            (-0.098, SOLE + 0.062, 0.024),
            (-0.078, SOLE + 0.075, 0.026),
            (-0.058, z_sh_top - 0.006, 0.027),
        )):
            pl_e = pl(xe, ye, ze)
            pr_e = pl(-xe, ye, ze)
            ey_l.append(pl_e)
            ey_r.append(pr_e)
            torus(acc, pl_e, (0, -0.5, 0.85), 0.0038, 0.0014, T["silver"], wfoot, RECT["silver"], n=8, k=4)
            torus(acc, pr_e, (0, -0.5, 0.85), 0.0038, 0.0014, T["silver"], wfoot, RECT["silver"], n=8, k=4)
        # Bottom bar + crisscross X-laces
        tube(acc, [ey_l[0], 0.5 * (ey_l[0] + ey_r[0]) + np.array([0, -0.003, 0.004]), ey_r[0]], 0.0028, 0.0028, T["lace"], lambda a, b: wfoot, RECT["lace"], k=5, segs=6)
        for ie in range(3):
            m1 = 0.5 * (ey_l[ie] + ey_r[ie + 1]) + np.array([0, -0.004, 0.005])
            m2 = 0.5 * (ey_r[ie] + ey_l[ie + 1]) + np.array([0, -0.005, 0.007])
            tube(acc, [ey_l[ie], m1, ey_r[ie + 1]], 0.0026, 0.0026, T["lace"], lambda a, b: wfoot, RECT["lace"], k=5, segs=6)
            tube(acc, [ey_r[ie], m2, ey_l[ie + 1]], 0.0026, 0.0026, T["lace"], lambda a, b: wfoot, RECT["lace"], k=5, segs=6)

        # Untied flopping shoelaces w/ silver aglets trailing off the sides!
        for sg, p_st in ((1, ey_l[-1]), (-1, ey_r[-1])):
            lc_pts = [
                p_st,
                p_st + np.array([sg * 0.026, -0.015, -0.022]),
                p_st + np.array([sg * 0.044, -0.026, -0.048]),
                p_st + np.array([sg * 0.058, -0.016, -0.058]),
            ]
            tube(acc, lc_pts, 0.0026, 0.0022, T["lace"], lambda a, b: wfoot, RECT["lace"], k=5)
            # Plastic/metal aglet tip
            tube(acc, [lc_pts[-1], lc_pts[-1] + np.array([sg * 0.008, 0.004, -0.003])], 0.0024, 0.0020, T["silver"], lambda a, b: wfoot, RECT["silver"], k=5, segs=4)

        # Extra sneaker-specific signature 3D details matching the 2D concept 1:1!
        if s == "l":
            # Purple velcro midfoot strap across top of left lime/purple sneaker + 3D diagonal silver duct-tape patch!
            str_pts = [
                pl(-0.054, -0.088, SOLE + 0.022),
                pl(-0.036, -0.090, SOLE + 0.058),
                pl(0.0, -0.092, SOLE + 0.072),
                pl(0.036, -0.090, SOLE + 0.058),
                pl(0.054, -0.088, SOLE + 0.022),
            ]
            ribbon(acc, str_pts, 0.011, 0.0030, T["shirt_purple"], lambda a, b: wfoot, RECT["shirt_purple"], up=(0, 1, 0))
            dt_sn = [
                pl(0.048, -0.118, SOLE + 0.016),
                pl(0.054, -0.076, SOLE + 0.036),
                pl(0.050, -0.034, SOLE + 0.054),
            ]
            ribbon(acc, dt_sn, 0.011, 0.0024, T["duct_tape"], lambda a, b: wfoot, RECT["duct_tape"], up=(1, 0, 0))
        else:
            # Heel pull-tab loop on back of right red high-top sneaker!
            ht_pts = [
                pl(0.0, 0.052, z_sh_top - 0.006),
                pl(0.0, 0.064, z_sh_top + 0.014),
                pl(0.0, 0.050, z_sh_top + 0.018),
                pl(0.0, 0.046, z_sh_top - 0.004),
            ]
            tube(acc, ht_pts, 0.0032, 0.0032, T["shoe_toe"], lambda a, b: wc(z_sh_top), RECT["shoe_toe"], k=5, segs=8)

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

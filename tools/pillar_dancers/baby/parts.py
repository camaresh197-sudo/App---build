"""3D parts for Mama's 1-Year-Old Breakdance Prodigy matching baby_prodigy_turnaround_v1 1:1:
- Backwards lime-green & hot-pink mini snapback cap w/ front strap cutout, top pink button, flat back brim
- Fluffy messy brown hair w/ hot-pink streaks poking through front keyhole & curling under cap rim
- Open cropped lime-green & hot-pink raglan zip track jacket w/ twin white sleeve stripes, ribbed pink cuffs/hem/collar, silver zipper & pocket welts
- Chunky gold Cuban link chain w/ 3D 3-point royal crown pendant (weighted to chain_pendant)
- Clipped hot-pink pacifier on front-right jacket lapel (weighted to paci_swing)
- Lime-green diaper Velcro tabs + white shorts drawstring bow
- Fluffy hot-pink left wrist sweatband + padded black/lime b-boy knee pads on both knees
- Oversized chunky pink, white & lime-green high-top breakdance sneakers w/ Velcro ankle straps & fat white laces."""
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

RECT = dict(
    cap_green=(0.00, 0.24, 0.66, 0.99),
    cap_pink=(0.25, 0.49, 0.66, 0.99),
    jacket_green=(0.50, 0.74, 0.66, 0.99),
    jacket_sleeve=(0.75, 0.99, 0.66, 0.99),
    shoe_pink=(0.00, 0.32, 0.33, 0.65),
    shoe_white=(0.33, 0.56, 0.49, 0.65),
    shoe_sole=(0.33, 0.56, 0.33, 0.48),
    rib_pink=(0.57, 0.78, 0.49, 0.65),
    jacket_pink=(0.79, 0.99, 0.49, 0.65),
    knee_black=(0.57, 0.78, 0.33, 0.48),
    knee_green=(0.79, 0.99, 0.33, 0.48),
    gold=(0.00, 0.16, 0.17, 0.32),
    silver=(0.17, 0.33, 0.17, 0.32),
    paci_pink=(0.34, 0.50, 0.17, 0.32),
    paci_nip=(0.51, 0.66, 0.17, 0.32),
    diaper_tab=(0.67, 0.83, 0.17, 0.32),
    wrist_pink=(0.84, 0.99, 0.17, 0.32),
    white_trim=(0.00, 0.49, 0.01, 0.16),
    lace=(0.50, 0.99, 0.01, 0.16),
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


def ribbon(p, pts, half_w, half_t, tag, wf, rect, up=(0, 0, 1), cap0=True, cap1=True):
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


def lock(p, pts, width, thick, tag, wf, strip, n=8, k=5, out=None, tip=0.05, vr=(0, 1)):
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
        prof = (0.85 + 0.25 * t if t < 0.30 else 1.0) * (1.0 if t < 0.35 else max(tip, 1.0 - ((t - 0.35) / 0.65) ** 1.25))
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
    EYE_L, EYE_R, EYE_Z, EYE_Y, HEAD_TOP, HEAD_R, NECK_Z, MOUTH_Z, WAIST_Z0, HEM_Z0, DIAPER_TOP_Z0, TEE_HEM_Z0, ANKLE_Z0, HEAD_CY0 = [
        c[k] for k in (
            "EYE_L", "EYE_R", "EYE_Z", "EYE_Y", "HEAD_TOP", "HEAD_R", "NECK_Z", "MOUTH_Z",
            "WAIST_Z0", "HEM_Z0", "DIAPER_TOP_Z0", "TEE_HEM_Z0", "ANKLE_Z0", "HEAD_CY0",
        )
    ]
    CHAIN_PT, PACI_PT = c["CHAIN_PT"], c["PACI_PT"]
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

    def hit(orig, d, tree=bvh):
        h, n, _, _ = tree.ray_cast(Vector(orig), Vector(d))
        if h is None:
            h, n, _, _ = tree.find_nearest(Vector(orig))
        return np.array(h), np.array(n)

    hair = P(nb)
    acc = P(nb)
    hw = B(head=1.0)

    # Skull center & skull-only BVH (excluding ears)
    Cc = cz((0.0, HEAD_CY0, EYE_Z + 0.025))
    H_TOP_S = float(cz((0.0, HEAD_CY0, HEAD_TOP))[2])
    EYE_Z_S = float(cz((0.0, EYE_Y, EYE_Z))[2])
    EYE_Y_S = float(cz((0.0, EYE_Y, EYE_Z))[1])
    ear_z_lo = EYE_Z_S - 0.045
    ear_z_hi = EYE_Z_S + 0.032
    sk_f_no_ear = [
        f for f in sk_f
        if not any(abs(sk_v[vi][0]) > 0.072 and ear_z_lo < sk_v[vi][2] < ear_z_hi for vi in f)
    ]
    bvh_skull = BVHTree.FromPolygons(sk_v, sk_f_no_ear)

    def on_skull(p, lift):
        d = np.asarray(p, float) - Cc
        d /= max(np.linalg.norm(d), 1e-8)
        h, _, _, _ = bvh_skull.ray_cast(Vector(Cc + d * 0.40), Vector(-d))
        if h is None:
            h, _, _, _ = bvh_skull.find_nearest(Vector(p))
        return np.array(h) + d * lift

    # ================================================================= 1. BACKWARDS LIME-GREEN & HOT-PINK MINI SNAPBACK CAP!
    # Measure exact baby skull radii around cap band level so the cap fits like a glove!
    cap_z0 = EYE_Z_S + 0.036
    cap_z_top = H_TOP_S + 0.018
    cap_angs = np.linspace(0, 2 * math.pi, 36, endpoint=False)
    # Sample smooth skull silhouette at the cap band
    band_r = []
    for a in cap_angs:
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        h_, _ = hit(np.array([0.0, Cc[1], cap_z0 + 0.012]) + d * 0.35, -d, tree=bvh_skull)
        band_r.append(float(np.hypot(h_[0], h_[1] - Cc[1])))
    band_r = np.array(band_r)
    for _ in range(3):
        band_r = 0.25 * np.roll(band_r, -1) + 0.50 * band_r + 0.25 * np.roll(band_r, 1)
    cap_rx = float(band_r.max()) + 0.011
    cap_ry = float(band_r.mean()) + 0.012

    # 6-panel rounded baseball cap dome with a cute arched FRONT KEYHOLE CUTOUT above the pink snapback strap!
    cap_rows = []
    n_el = 10
    for ie in range(n_el):
        te = ie / (n_el - 1)
        # Dome profile: slightly vertical sides transitioning smoothly to rounded crown
        elev = te * (math.pi * 0.495)
        r_sc = (math.cos(elev) ** 0.82)
        z_base = cap_z0 + (cap_z_top - cap_z0) * (math.sin(elev) ** 0.88)
        ring = []
        for ia, a in enumerate(cap_angs):
            # Front keyhole cutout (around a = 0 / 2*pi, front -Y!) lifts the bottom edge into a classic snapback arch!
            front_w = max(0.0, math.cos(a)) ** 4.5
            keyhole = 0.036 * front_w * (1.0 - te) ** 2.2
            # Back dips slightly lower above the flat back brim
            back_dip = -0.010 * max(0.0, -math.cos(a)) ** 2.0 * (1.0 - te)
            zz = z_base + keyhole + back_dip
            r_cur = (band_r[ia] + 0.012) * r_sc
            ring.append(np.array([math.sin(a) * r_cur, Cc[1] - math.cos(a) * r_cur, zz]))
        cap_rows.append(ring)
    grid(acc, cap_rows, T["cap_green"], hw, RECT["cap_green"], close=True, cap1=True)

    # Cute hot-pink top cap button right on the crown!
    ball(acc, np.array([0.0, Cc[1], cap_z_top + 0.004]), 0.011, T["cap_pink"], hw, RECT["cap_pink"], n=10, m=5, sc=(1.0, 1.0, 0.52))

    # Pink plastic snapback adjustment strap spanning cleanly across the front forehead cutout!
    strap_angs = np.linspace(-0.56, 0.56, 12)
    st_pts = [
        np.array([math.sin(a) * (cap_rx * 0.96), Cc[1] - math.cos(a) * (cap_ry * 1.02), cap_z0 + 0.012])
        for a in strap_angs
    ]
    ribbon(acc, st_pts, 0.0085, 0.0032, T["cap_pink"], lambda a, b: hw, RECT["cap_pink"], up=(0, 0, 1))
    # Tiny raised snapback nub dots along the front pink strap!
    for a_dot in np.linspace(-0.24, 0.24, 5):
        p_d = np.array([math.sin(a_dot) * (cap_rx * 0.96), Cc[1] - math.cos(a_dot) * (cap_ry * 1.055), cap_z0 + 0.012])
        ball(acc, p_d, 0.0024, T["cap_pink"], hw, RECT["cap_pink"], n=6, m=3)

    # Flat curved HOT-PINK BACKWARDS BRIM sticking cleanly out the BACK (+Y) of the snapback cap!
    brim_angs = np.linspace(math.pi * 0.64, math.pi * 1.36, 18)
    br_in, br_mid, br_out, br_out_b, br_in_b = [], [], [], [], []
    for a in brim_angs:
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        r0 = float(np.interp(a, cap_angs, band_r)) + 0.010
        ext = 0.072 * (math.sin((a - math.pi * 0.64) / (math.pi * 0.72) * math.pi) ** 0.55)
        p0 = np.array([math.sin(a) * r0, Cc[1] - math.cos(a) * r0, cap_z0 - 0.004])
        p1 = p0 + d * (ext * 0.55) + np.array([0, 0, -0.004])
        p2 = p0 + d * ext + np.array([0, 0, -0.010])
        br_in.append(p0 + np.array([0, 0, 0.003]))
        br_mid.append(p1 + np.array([0, 0, 0.003]))
        br_out.append(p2 + np.array([0, 0, 0.002]))
        br_out_b.append(p2 + np.array([0, 0, -0.003]))
        br_in_b.append(p0 + np.array([0, 0, -0.003]))
    grid(acc, [br_in, br_mid, br_out, br_out_b, br_in_b], T["cap_pink"], hw, RECT["cap_pink"], close=False)

    # ================================================================= 2. FLUFFY MESSY BROWN & HOT-PINK TODDLER HAIR (peeking through keyhole & under cap!)
    # (a) Playful brown-and-hot-pink cowlick locks poking right out of the front snapback keyhole!
    for i_c, (dx, L_c, ang_c, w_c, st_c) in enumerate((
        (-0.012, 0.044, -0.25, 0.013, 3),
        (0.000, 0.048, 0.12, 0.014, 1),
        (0.013, 0.040, 0.38, 0.012, 2),
        (-0.022, 0.032, -0.45, 0.010, 0),
        (0.022, 0.030, 0.50, 0.010, 3),
    )):
        p0 = np.array([dx, Cc[1] - cap_ry * 0.88, cap_z0 + 0.015])
        q = [
            p0 + np.array([0, 0.010, -0.004]),
            p0 + np.array([math.sin(ang_c) * L_c * 0.35, -0.016, L_c * 0.38]),
            p0 + np.array([math.sin(ang_c) * L_c * 0.72, -0.018, L_c * 0.75]),
            p0 + np.array([math.sin(ang_c) * L_c * 1.05, -0.008, L_c * 0.92]),
        ]
        lock(hair, q, w_c, w_c * 0.58, T["hair"], lambda a, b: hw, st_c, n=8, k=5, out=lambda q_: q_ - Cc, tip=0.05)

    # (b) Cute forehead wispy bangs peeking gently below the pink front snapback strap!
    for i_b, (dx, L_b, sw_b, st_b) in enumerate((
        (-0.032, 0.028, -0.010, 0),
        (-0.014, 0.030, -0.005, 3),
        (0.006, 0.028, 0.008, 1),
        (0.026, 0.026, 0.012, 2),
    )):
        p0 = on_skull(np.array([dx, Cc[1] - cap_ry, cap_z0 + 0.006]), 0.004)
        q = [
            p0 + np.array([0, 0.006, 0.006]),
            p0 + np.array([sw_b * 0.4, -0.006, -L_b * 0.35]),
            p0 + np.array([sw_b * 0.9, -0.008, -L_b * 0.72]),
            p0 + np.array([sw_b * 1.3, -0.004, -L_b]),
        ]
        lock(hair, q, 0.011, 0.006, T["hair"], lambda a, b: hw, st_b, n=7, k=5, out=lambda q_: q_ - Cc, tip=0.06)

    # (c) Fluffy baby tufts peeking out around both sides & back under the snapback rim!
    for i_h in range(20):
        ang = math.pi * (0.36 + 1.28 * (i_h / 19.0))
        sa, ca = math.sin(ang), math.cos(ang)
        p0 = on_skull(np.array([sa * cap_rx, Cc[1] - ca * cap_ry, cap_z0 - 0.006]), 0.004)
        rad_d = np.array([sa, -ca, -0.35])
        rad_d /= np.linalg.norm(rad_d)
        L_h = 0.038 + 0.010 * (i_h % 3 == 0)
        flick = 0.012 * (1.0 if (i_h % 2 == 0) else -0.6)
        q = [
            p0 + np.array([0, 0, 0.012]),
            p0 + rad_d * (L_h * 0.42),
            p0 + rad_d * (L_h * 0.80) + np.array([sa * flick * 0.5, -ca * flick * 0.5, -0.006]),
            p0 + rad_d * L_h + np.array([sa * flick, -ca * flick, -0.002]),
        ]
        lock(hair, q, 0.013, 0.007, T["hair"], lambda a, b: hw, i_h % 4, n=7, k=5, out=lambda q_: q_ - Cc, tip=0.05)

    # ================================================================= 3. OPEN CROPPED LIME-GREEN & HOT-PINK ZIP-UP TRACK JACKET!
    SH_L = HEAD["upperarm_l"]
    SH_R = HEAD["upperarm_r"]
    SH_Z_S = float(SH_L[2])
    SH_X_S = abs(float(SH_L[0]))
    SH_Y_S = float(SH_L[1])
    J_BOT_Z = float(cz((0, 0, TEE_HEM_Z0))[2]) - 0.010
    J_TOP_Z = SH_Z_S + 0.044

    # Open front arc: leaves front opening from a = -0.38 to +0.38 so crisp white tee & gold crown chain show cleanly!
    n_ja = 32
    n_jb = 9
    n_jy = 3
    j_angs = np.linspace(0.38, 2.0 * math.pi - 0.38, n_ja)

    j_rad = np.zeros((n_jb, n_ja))
    j_zg = np.zeros((n_jb, n_ja))
    for iz in range(n_jb):
        tv = iz / (n_jb - 1)
        r_cap = (SH_X_S + 0.012) if tv > 0.62 else (SH_X_S + 0.004)
        for ia, a in enumerate(j_angs):
            d = np.array([math.sin(a), -math.cos(a), 0.0])
            side_w = abs(math.sin(a)) ** 1.4
            z_sh_t = SH_Z_S + 0.014 + 0.016 * side_w
            zz = J_BOT_Z * (1.0 - tv) + z_sh_t * tv
            j_zg[iz, ia] = zz
            h_, _ = hit(np.array([0.0, SH_Y_S, zz]) + d * 0.35, -d, tree=bvh)
            r_hit = float(np.hypot(h_[0], h_[1] - SH_Y_S))
            r_min = (SH_X_S * 0.90 * side_w + 0.072 * (1.0 - side_w)) if tv > 0.60 else 0.068
            j_rad[iz, ia] = min(max(r_hit, r_min), r_cap)

    for _ in range(2):
        # Smooth interior columns only (open arc!)
        j_rad[:, 1:-1] = 0.25 * j_rad[:, :-2] + 0.50 * j_rad[:, 1:-1] + 0.25 * j_rad[:, 2:]

    j_rows = []
    j_ws = []
    for iz in range(n_jb):
        tv = iz / (n_jb - 1)
        ring = []
        rw = []
        for ia, a in enumerate(j_angs):
            # Puffy bomber jacket silhouette (gently bloused mid-torso, tucked at ribbed hem!)
            puff = 0.014 + 0.008 * math.sin(tv * math.pi)
            r_cur = j_rad[iz, ia] + puff
            pt = np.array([math.sin(a) * r_cur, SH_Y_S - math.cos(a) * r_cur, j_zg[iz, ia]])
            ring.append(pt)
            rw.append(skinw(pt))
        j_rows.append(ring)
        j_ws.append(rw)

    # Shoulder yoke curving cleanly over both shoulders to neck collar (clamped strictly below chin!)
    nk_r = 0.056
    nk_ring = [
        np.array([math.sin(a) * nk_r, SH_Y_S - math.cos(a) * nk_r, J_TOP_Z - 0.012 * max(0.0, math.cos(a))])
        for a in j_angs
    ]
    sh_edge = j_rows[-1]
    for iy in range(1, n_jy + 1):
        ty = iy / n_jy
        ring = []
        rw = []
        for ia, a in enumerate(j_angs):
            p_cand = sh_edge[ia] * (1.0 - ty) + nk_ring[ia] * ty + np.array([0, 0, 0.010 * math.sin(ty * math.pi)])
            h_top, _ = hit(np.array([p_cand[0], p_cand[1], J_TOP_Z + 0.018]), (0, 0, -1), tree=bvh)
            if (SH_Z_S - 0.015) < h_top[2] < (J_TOP_Z + 0.004) and p_cand[2] < h_top[2] + 0.010:
                p_cand[2] = h_top[2] + 0.010
            p_cand[2] = min(p_cand[2], J_TOP_Z + 0.008)
            ring.append(p_cand)
            rw.append(skinw(p_cand))
        j_rows.append(ring)
        j_ws.append(rw)

    j_w_flat = [w_ for rw in j_ws for w_ in rw]
    grid(acc, j_rows, T["jacket_green"], np.array(j_w_flat), RECT["jacket_green"], close=False)

    # Hot-pink ribbed bottom bomber waistband + hot-pink standing neck collar!
    hb_pts = j_rows[0]
    hb_rows = [
        [q + np.array([0, 0, -0.016]) - np.array([q[0], q[1] - SH_Y_S, 0]) * 0.04 for q in hb_pts],
        [q + np.array([0, 0, -0.016]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.05 for q in hb_pts],
        [q + np.array([0, 0, 0.004]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.05 for q in hb_pts],
        [q + np.array([0, 0, 0.004]) - np.array([q[0], q[1] - SH_Y_S, 0]) * 0.04 for q in hb_pts],
    ]
    grid(acc, hb_rows, T["rib_pink"], np.array([skinw(q) for r in hb_rows for q in r]), RECT["rib_pink"], close=False)

    col_pts = j_rows[-1]
    col_rows = [
        [q + np.array([0, 0, -0.004]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.05 for q in col_pts],
        [q + np.array([0, 0, 0.016]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.08 for q in col_pts],
        [q + np.array([0, 0, 0.016]) - np.array([q[0], q[1] - SH_Y_S, 0]) * 0.06 for q in col_pts],
        [q + np.array([0, 0, -0.004]) - np.array([q[0], q[1] - SH_Y_S, 0]) * 0.04 for q in col_pts],
    ]
    grid(acc, col_rows, T["rib_pink"], np.array([skinw(q) for r in col_rows for q in r]), RECT["rib_pink"], close=False)

    # Metallic silver zipper tracks + pink front hem piping along BOTH open jacket front edges!
    for edge_i in (0, -1):
        z_pts = [row[edge_i] for row in j_rows]
        tube(acc, z_pts, 0.0034, 0.0034, T["silver"], lambda c_, t_: skinw(c_), RECT["silver"], k=6, segs=len(z_pts))
        # Cute little silver zipper slider pull at bottom of front-left edge!
        if edge_i == 0:
            box(acc, z_pts[0] + np.array([0, -0.005, -0.008]), (0, -1, 0), (0.0045, 0.008, 0.003), T["silver"], skinw(z_pts[0]), RECT["silver"])

    # Slanted hot-pink welt pocket trims on BOTH front lime jacket panels!
    for ia0, ia1 in ((2, 5), (n_ja - 3, n_ja - 6)):
        p_pk0 = j_rows[2][ia0] + np.array([0, -0.004, 0])
        p_pk1 = j_rows[5][ia1] + np.array([0, -0.004, 0])
        tube(acc, [p_pk0, p_pk1], 0.0042, 0.0042, T["rib_pink"], lambda c_, t_: skinw(c_), RECT["rib_pink"], k=6, segs=6)

    # Seamless Raglan Track-Jacket Sleeves (hot-pink top w/ twin white stripes -> lime-green forearm -> hot-pink ribbed cuff!)
    for s, sx in (("l", 1), ("r", -1)):
        p_sh = HEAD["upperarm_" + s]
        p_el = HEAD["lowerarm_" + s]
        p_wr = HEAD["hand_" + s]
        # Curve from inside shoulder yoke through elbow to 3/4 pushed-up forearm!
        sl_pts = curve([
            p_sh + np.array([-sx * 0.025, 0, 0.008]),
            p_sh * 0.65 + p_el * 0.35,
            p_el,
            p_el * 0.52 + p_wr * 0.48,
        ], 12)
        sl_rows = []
        sl_ws = []
        n_sl = 20
        for i_s, pt in enumerate(sl_pts):
            t = i_s / (len(sl_pts) - 1)
            d = sl_pts[min(i_s + 1, len(sl_pts) - 1)] - sl_pts[max(i_s - 1, 0)]
            a_, b_, _ = frame(d, up=(0, 0, 1))
            # Puffy raglan sleeve blousing neatly above the elastic cuff!
            r_sl = 0.044 + 0.008 * math.sin(t * math.pi) - 0.008 * max(0.0, (t - 0.80) / 0.20)
            ring = [pt + (a_ * math.cos(2 * math.pi * j / n_sl) + b_ * math.sin(2 * math.pi * j / n_sl)) * r_sl for j in range(n_sl)]
            sl_rows.append(ring)
            w_u = max(0.0, 1.0 - max(0.0, (t - 0.45) / 0.45))
            w_sp = 0.25 * max(0.0, 1.0 - t * 3.0)
            sl_ws.append(B(**{"upperarm_" + s: w_u * (1 - w_sp), "lowerarm_" + s: (1 - w_u) * (1 - w_sp), "spine_03": w_sp}))
        grid(acc, sl_rows, T["jacket_sleeve"], np.array(sl_ws), RECT["jacket_sleeve"], close=True, flip=(sx < 0))

        # Thick hot-pink ribbed cuff at end of each sleeve!
        cuff_d = sl_pts[-1] - sl_pts[-2]
        cuff_d /= max(np.linalg.norm(cuff_d), 1e-8)
        a_c, b_c, _ = frame(cuff_d, up=(0, 0, 1))
        cf_rows = []
        for off_c, rc in ((-0.004, 0.032), (0.000, 0.038), (0.018, 0.038), (0.022, 0.030)):
            pt_c = sl_pts[-1] + cuff_d * off_c
            cf_rows.append([pt_c + (a_c * math.cos(2 * math.pi * j / 16) + b_c * math.sin(2 * math.pi * j / 16)) * rc for j in range(16)])
        grid(acc, cf_rows, T["rib_pink"], B(**{"lowerarm_" + s: 0.90, "upperarm_" + s: 0.10}), RECT["rib_pink"], close=True, flip=(sx < 0))

    # ================================================================= 4. CHUNKY GOLD CUBAN LINK CHAIN + 3D ROYAL CROWN PENDANT!
    # Loop cleanly around neck front over crisp white baby tee!
    ch_pts = []
    for k_c in range(17):
        t = k_c / 16.0
        ang = -math.pi * 0.58 + math.pi * 1.16 * t
        x_c = math.sin(ang) * 0.056
        y_c = SH_Y_S - math.cos(ang) * 0.088 - 0.012 * (math.cos(ang) ** 2)
        z_c = J_TOP_Z - 0.006 - 0.068 * (math.cos(ang) ** 1.4)
        ch_pts.append(np.array([x_c, y_c, z_c]))

    # Chunky alternating interlocking gold Cuban links!
    for i_l in range(len(ch_pts) - 1):
        p_m = 0.5 * (ch_pts[i_l] + ch_pts[i_l + 1])
        t_c = 1.0 - abs(2.0 * (i_l / max(len(ch_pts) - 2, 1)) - 1.0)
        ax_l = (0, -1, 0) if (i_l % 2 == 0) else (ch_pts[i_l + 1] - ch_pts[i_l])
        w_l = B(spine_03=1.0 - 0.65 * t_c, chain_pendant=0.65 * t_c)
        torus(acc, p_m, ax_l, 0.0082, 0.0034, T["gold"], w_l, RECT["gold"], n=10, k=5, sx=1.25)

    # Detailed 3D 3-Point Golden Royal Crown Pendant hanging right at bottom center of the chain!
    p_cr = ch_pts[len(ch_pts) // 2] + np.array([0.0, -0.008, -0.022])
    w_cr = B(chain_pendant=0.85, spine_03=0.15)
    # Crown base bar
    box(acc, p_cr + np.array([0, 0, -0.009]), (0, -1, 0), (0.020, 0.0065, 0.0045), T["gold"], w_cr, RECT["gold"])
    # 3 sculpted royal crown points (left, taller center, right) + pearl ball tips!
    for sx_p, h_p, tilt_p in ((-0.016, 0.022, -0.22), (0.0, 0.028, 0.0), (0.016, 0.022, 0.22)):
        p_b = p_cr + np.array([sx_p, 0, -0.005])
        p_t = p_cr + np.array([sx_p + tilt_p * 0.018, 0, -0.005 + h_p])
        tube(acc, [p_b, 0.5 * (p_b + p_t), p_t], 0.0068, 0.0022, T["gold"], lambda a, b: w_cr, RECT["gold"], k=6, segs=5)
        ball(acc, p_t + np.array([0, 0, 0.002]), 0.0040, T["gold"], w_cr, RECT["gold"], n=7, m=4)
    # Raised shiny center star jewel on the crown face!
    ball(acc, p_cr + np.array([0, -0.0055, -0.002]), 0.0052, T["gold"], w_cr, RECT["gold"], n=6, m=4, sc=(1.0, 0.45, 1.0))

    # ================================================================= 5. CLIPPED HOT-PINK PACIFIER ON FRONT-RIGHT JACKET LAPEL!
    p_pc = j_rows[n_jb - 1][-1] + np.array([-0.006, -0.014, -0.012])
    w_pc = B(paci_swing=0.75, spine_03=0.25)
    # Silver lapel clip & short pink ribbon tether
    box(acc, p_pc + np.array([0.004, 0.002, 0.020]), (0, -1, 0), (0.006, 0.007, 0.004), T["silver"], B(spine_03=1.0), RECT["silver"])
    tube(acc, [p_pc + np.array([0.004, 0.001, 0.016]), p_pc + np.array([0.0, -0.002, 0.004])], 0.0024, 0.0024, T["paci_pink"], lambda a, b: w_pc, RECT["paci_pink"], k=5, segs=4)
    # Iconic curved pink butterfly pacifier shield + center knob + dangling grab ring + translucent-white bulb nipple!
    ball(acc, p_pc, 0.016, T["paci_pink"], w_pc, RECT["paci_pink"], n=12, m=6, sc=(1.25, 0.35, 0.92))
    ball(acc, p_pc + np.array([0, -0.006, 0]), 0.0068, T["paci_pink"], w_pc, RECT["paci_pink"], n=8, m=4)
    torus(acc, p_pc + np.array([0, -0.011, -0.007]), (0, -0.85, 0.52), 0.011, 0.0026, T["paci_pink"], w_pc, RECT["paci_pink"], n=14, k=5)
    ball(acc, p_pc + np.array([0, 0.007, -0.014]), 0.0085, T["paci_nip"], w_pc, RECT["paci_nip"], n=9, m=5, sc=(0.82, 0.82, 1.35))

    # ================================================================= 6. LIME-GREEN DIAPER VELCRO TABS + WHITE SHORTS DRAWSTRING BOW!
    DP_Z_S = float(cz((0, 0, 0.5 * (DIAPER_TOP_Z0 + WAIST_Z0)))[2])
    SH_W_Z = float(cz((0, 0, WAIST_Z0 - 0.008))[2])
    for sx_t in (-1, 1):
        ang_t = sx_t * 0.52
        d_t = np.array([math.sin(ang_t), -math.cos(ang_t), 0.0])
        h_t, n_t = hit(np.array([0.0, SH_Y_S, DP_Z_S]) + d_t * 0.35, -d_t)
        p_t = h_t + n_t * 0.004
        # Crisp rectangular lime-green diaper Velcro fastening tab!
        box(acc, p_t, n_t, (0.016, 0.012, 0.0045), T["diaper_tab"], skinw(p_t), RECT["diaper_tab"])

    # Crisp white shorts drawstring + twin dangling aglet strings on front center of pink velour shorts!
    p_dr, n_dr = hit(np.array([0.0, -0.35, SH_W_Z - 0.010]), (0, 1, 0))
    p_dr = p_dr + n_dr * 0.006
    w_dr = skinw(p_dr)
    ball(acc, p_dr, 0.0055, T["white_trim"], w_dr, RECT["white_trim"], n=7, m=4)
    for sx_d in (-1, 1):
        dr_pts = [
            p_dr,
            p_dr + np.array([sx_d * 0.012, -0.006, -0.016]),
            p_dr + np.array([sx_d * 0.015, -0.005, -0.044]),
            p_dr + np.array([sx_d * 0.014, -0.004, -0.062]),
        ]
        tube(acc, dr_pts, 0.0026, 0.0022, T["white_trim"], lambda a, b: w_dr, RECT["white_trim"], k=5)

    # ================================================================= 7. HOT-PINK LEFT WRIST SWEATBAND + PADDED BLACK/LIME B-BOY KNEE PADS!
    # Left wrist pink terrycloth sweatband (matches concept!)
    p_wr_l = HEAD["hand_l"]
    p_el_l = HEAD["lowerarm_l"]
    d_wl = p_wr_l - p_el_l
    d_wl /= max(np.linalg.norm(d_wl), 1e-8)
    a_w, b_w, _ = frame(d_wl, up=(0, 0, 1))
    wb_rows = []
    for off_w, rw in ((-0.036, 0.004), (-0.032, 0.011), (-0.012, 0.011), (-0.008, 0.004)):
        pt = p_wr_l + d_wl * off_w
        ring = []
        for j in range(16):
            ang = 2 * math.pi * j / 16
            rd = a_w * math.cos(ang) + b_w * math.sin(ang)
            h_, _ = hit(pt + rd * 0.12, -rd)
            dist = min(0.032, max(0.016, float(np.dot(h_ - pt, rd))))
            ring.append(pt + rd * (dist + rw))
        wb_rows.append(ring)
    grid(acc, wb_rows, T["wrist_pink"], B(lowerarm_l=0.80, hand_l=0.20), RECT["wrist_pink"], close=True)

    # Padded B-Boy Knee Pads on BOTH chubby knees (matte black neoprene + back straps + domed lime-green knee shell w/ rivets!)
    for s, sx in (("l", 1), ("r", -1)):
        kn = HEAD["calf_" + s]
        wk = B(**{"calf_" + s: 0.65, "thigh_" + s: 0.35})
        # Matte-black neoprene wrap & twin horizontal back straps
        for z_off_st, hh_st in ((-0.018, 0.010), (0.018, 0.010)):
            cc = kn + np.array([0, 0, z_off_st])
            st_rows = []
            for dz_k, r_k in ((-hh_st, 0.036), (-hh_st, 0.043), (hh_st, 0.043), (hh_st, 0.036)):
                ring = []
                for j in range(18):
                    ang = 2 * math.pi * j / 18
                    rd = np.array([math.sin(ang), -math.cos(ang), 0.0])
                    h_, _ = hit(cc + rd * 0.14, -rd)
                    dist = min(0.046, max(0.028, float(np.dot(h_ - cc, rd))))
                    ring.append(cc + rd * (dist + (r_k - 0.034)) + np.array([0, 0, dz_k]))
                st_rows.append(ring)
            grid(acc, st_rows, T["knee_black"], wk, RECT["knee_black"], close=True)

        # Front thick black pad backing + domed bright lime-green hard protective knee cap shell!
        p_kn_f, n_kn_f = hit(kn + np.array([0, -0.25, 0.002]), (0, 1, 0))
        box(acc, p_kn_f + n_kn_f * 0.008, n_kn_f, (0.036, 0.034, 0.008), T["knee_black"], wk, RECT["knee_black"])
        ball(acc, p_kn_f + n_kn_f * 0.014, 0.028, T["knee_green"], wk, RECT["knee_green"], n=14, m=7, sc=(1.02, 0.48, 1.05))
        # 4 tiny corner rivet dots on the lime-green knee cap!
        for rx_k in (-0.016, 0.016):
            for rz_k in (-0.015, 0.015):
                ball(acc, p_kn_f + n_kn_f * 0.022 + np.array([rx_k, 0.002, rz_k]), 0.0032, T["knee_black"], wk, RECT["knee_black"], n=6, m=3)

    # ================================================================= 8. OVERSIZED CHUNKY PINK, WHITE & LIME HIGH-TOP BREAKDANCE SNEAKERS!
    for s, sx in (("r", -1), ("l", 1)):
        fj = HEAD["foot_" + s]
        shin = HEAD["calf_" + s]
        ax_ = fj[0]
        wfoot = B(**{"foot_" + s: 1.0})
        wc = lambda z: B(**{"foot_" + s: 1.0 - float(ss(SOLE + 0.03, SOLE + 0.09, z)), "calf_" + s: float(ss(SOLE + 0.03, SOLE + 0.09, z))})
        ot = sx * 0.08

        def pl(x, y, z):
            return np.array([ax_ + x * math.cos(ot) - y * math.sin(ot), fj[1] - 0.018 + x * math.sin(ot) + y * math.cos(ot), z])

        # Cute oversized chunky toddler high-top footprint!
        cy = lambda y: 0.044 - 0.004 * ss(-0.03, 0.02, y) + 0.007 * ss(-0.03, -0.11, y)
        n_s = 26
        out = []
        for i in range(n_s):
            t = 2 * math.pi * i / n_s
            yy = math.cos(t)
            y = (0.056 if yy > 0 else 0.128) * np.sign(yy) * abs(yy) ** 0.82
            x = math.sin(t)
            x = np.sign(x) * abs(x) ** 0.70 * cy(y)
            out.append((x, y))

        def s_ring(k, z_lvl):
            return [pl(x * k, y * k, z_lvl + 0.006 * float(ss(-0.08, -0.128, y))) for x, y in out]

        # Chunky crisp white sneaker sole!
        sole_rows = [
            s_ring(0.94, 0.0),
            s_ring(1.04, 0.005),
            s_ring(1.05, SOLE * 0.55),
            s_ring(1.04, SOLE - 0.002),
            s_ring(1.00, SOLE + 0.004),
            s_ring(0.88, SOLE + 0.004),
        ]
        grid(acc, sole_rows, T["shoe_sole"], wfoot, RECT["shoe_sole"], cap0=True)

        # High-top sneaker upper (pink/white/lime-green matching Mama's color palette!)
        n_u = 22
        T0 = [2 * math.pi * i / n_u for i in range(n_u)]
        O = []
        for t in T0:
            yy = math.cos(t)
            y = (0.056 if yy > 0 else 0.128) * np.sign(yy) * abs(yy) ** 0.82
            x = math.sin(t)
            O.append((np.sign(x) * abs(x) ** 0.70 * cy(y), y))

        z_sh_top = SOLE + 0.086

        def sh_ring(z):
            r = 0.040
            k = (z - fj[2]) / max(shin[2] - fj[2], 1e-4)
            cc = fj + (shin - fj) * k + np.array([0, 0.002, 0])
            cc[2] = z
            return [cc + np.array([math.sin(t) * r * 0.96, math.cos(t) * r * 1.05, 0]) for t in T0]

        rows_sn = []
        ws_sn = []
        top_sn = sh_ring(z_sh_top)
        for u in (0.0, 0.22, 0.45, 0.68, 0.86, 1.0):
            r = []
            for (x, y), q3 in zip(O, top_sn):
                p0 = pl(x * 0.96, y * 0.96, SOLE - 0.002 + 0.005 * float(ss(-0.08, -0.128, y)))
                toe = float(ss(-0.02, -0.11, y))
                p1 = p0 + np.array([0, 0, 0.032 + 0.012 * toe])
                p2 = p0 + (q3 - p0) * np.array([0.55, 0.55, 0]) + np.array([0, 0, 0.044 + 0.006 * (1 - toe)])
                r.append(p0 * (1 - u) ** 3 + 3 * p1 * u * (1 - u) ** 2 + 3 * p2 * u * u * (1 - u) + q3 * u ** 3)
            rows_sn.append(r)
            ws_sn.append(wc(float(np.mean([q[2] for q in r]))))
        grid(acc, rows_sn, T["shoe_pink"], np.array(ws_sn), RECT["shoe_pink"], flip=True)

        # Padded hot-pink high-top ankle collar + 3D pink Velcro ankle strap + crisp white sneaker tongue!
        tube(acc, top_sn + [top_sn[0]], 0.0065, 0.0065, T["rib_pink"], lambda c_, t_: wc(z_sh_top), RECT["rib_pink"], k=6, cap0=False, cap1=False, segs=n_u)
        str_pts = [
            pl(-0.046, -0.028, z_sh_top - 0.014),
            pl(-0.034, -0.048, z_sh_top - 0.010),
            pl(0.0, -0.056, z_sh_top - 0.008),
            pl(0.034, -0.048, z_sh_top - 0.010),
            pl(0.046, -0.028, z_sh_top - 0.014),
        ]
        ribbon(acc, str_pts, 0.011, 0.0032, T["jacket_pink"], lambda a, b: wc(z_sh_top), RECT["jacket_pink"], up=(0, 1, 0))
        # Raised sneaker tongue sticking cleanly above collar
        tg_pts = [
            pl(0.0, -0.082, SOLE + 0.042),
            pl(0.0, -0.056, SOLE + 0.066),
            pl(0.0, -0.044, z_sh_top + 0.016),
        ]
        ribbon(acc, tg_pts, lambda t_: 0.022 + 0.004 * t_, 0.0045, T["shoe_white"], lambda a, b: wfoot, RECT["shoe_white"], up=(0, -1, 0))
        # Diagonal bright lime-green side stripe bar on outer sneaker side!
        for sg_s in (-1, 1):
            ls_pts = [
                pl(sg_s * 0.043, -0.068, SOLE + 0.012),
                pl(sg_s * 0.045, -0.045, SOLE + 0.032),
                pl(sg_s * 0.042, -0.022, SOLE + 0.052),
            ]
            ribbon(acc, ls_pts, 0.009, 0.0022, T["knee_green"], lambda a, b: wfoot, RECT["knee_green"], up=(sg_s, 0, 0))

        # Fat crisp white b-boy crisscross shoelaces + silver eyelets!
        ey_l, ey_r = [], []
        for ye, ze, xe in ((-0.088, SOLE + 0.044, 0.019), (-0.072, SOLE + 0.056, 0.021), (-0.056, SOLE + 0.068, 0.022)):
            pl_e, pr_e = pl(xe, ye, ze), pl(-xe, ye, ze)
            ey_l.append(pl_e)
            ey_r.append(pr_e)
            torus(acc, pl_e, (0, -0.5, 0.85), 0.0032, 0.0012, T["silver"], wfoot, RECT["silver"], n=7, k=4)
            torus(acc, pr_e, (0, -0.5, 0.85), 0.0032, 0.0012, T["silver"], wfoot, RECT["silver"], n=7, k=4)
        for ie in range(3):
            mid = 0.5 * (ey_l[ie] + ey_r[ie]) + np.array([0, -0.004, 0.004])
            tube(acc, [ey_l[ie], mid, ey_r[ie]], 0.0036, 0.0036, T["lace"], lambda a, b: wfoot, RECT["lace"], k=5, segs=6)

    # ================================================================= 9. CUTE CURVED BABY EYELASHES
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
    return [o1, o2, lash]

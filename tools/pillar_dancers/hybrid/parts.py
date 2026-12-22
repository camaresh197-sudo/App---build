"""High-detail 3D parts for Jeff x Living Patrick Hybrid:
- Layered tousled blonde hair with dramatic swept forehead wave & feathered lime-green nape
- Tactile 5-point living-Patrick starfish crown with clustered dermal tubercles
- Sculpted pleated off-the-shoulder sheer iridescent organza bolero with gathered cuffs
- Continuous touching multi-strand pearl choker & BVH-conformal X-cross pearl harness + layered starburst brooch
- Detailed coral waistband, belt loops, silver D-rings, double hip chains & draped pleated silk side sash
- Organic S-curved starfish tail with dermal ridges, raised yellow bumps & ringed underside suckers
- Sculpted silver 4-point star drop earrings, lip ring, manicured nails
- High-detail white lace-up platform boots: eyestays, tongue, grommets, crisscross lime laces + tied bow loops,
  side zipper, heel tab, and architectural lug-tread translucent pink platform soles & block heels."""
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# Acc atlas UV rectangles (x0, x1, y0, y1), v up
RECT = dict(
    boot_white=(0.00, 0.48, 0.52, 0.99),
    boot_pink=(0.50, 0.99, 0.52, 0.99),
    starfish=(0.00, 0.48, 0.01, 0.49),
    sash=(0.50, 0.74, 0.26, 0.49),
    coral=(0.76, 0.99, 0.26, 0.49),
    pearl=(0.50, 0.62, 0.13, 0.24),
    silver=(0.63, 0.75, 0.13, 0.24),
    spot=(0.76, 0.87, 0.13, 0.24),
    sucker=(0.88, 0.99, 0.13, 0.24),
    boot_lace=(0.50, 0.74, 0.01, 0.12),
    nail=(0.76, 0.99, 0.01, 0.12),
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
    e = 0.005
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


def torus(p, c, ax, R, r, tag, w, rect, n=12, k=5, sx=1.0, up=(0, 0, 1)):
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


def ball(p, c, r, tag, w, rect, n=6, m=4, sc=(1, 1, 1)):
    rows = [
        [
            np.asarray(c) + np.array([math.sin(t) * math.cos(q) * sc[0], math.sin(t) * math.sin(q) * sc[1], -math.cos(t) * sc[2]]) * r
            for q in np.linspace(0, 2 * math.pi, n, endpoint=False)
        ]
        for t in np.linspace(0.24, math.pi - 0.24, m)
    ]
    grid(p, rows, tag, w, rect, cap0=True, cap1=True)


def tube_beaded(p, pts, r_base, r_bead, n_beads, tag, wf, rect, k=5):
    """Continuous touching pearl/beaded strand (super smooth, zero gaps, low poly!)."""
    C = curve(pts, max(8, n_beads * 2 + 1))
    rows = []
    ws = []
    for i, c in enumerate(C):
        t = i / (len(C) - 1)
        d = C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]
        a_, b_, _ = frame(d, up=(0, 0, 1))
        # Sinusoidal pearl bead pinch every half-cycle so it reads like real touching spherical pearls!
        pinch = abs(math.sin(t * n_beads * math.pi)) ** 0.55
        r = r_base + (r_bead - r_base) * pinch
        rows.append([c + (a_ * math.cos(th) + b_ * math.sin(th)) * r for th in np.linspace(0, 2 * math.pi, k, endpoint=False)])
        ws.append(wf(c))
    grid(p, rows, tag, np.array(ws), rect, cap0=True, cap1=True)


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


def lock(p, pts, width, thick, tag, wf, strip, n=8, k=5, out=None, tip=0.08, vr=(0, 1), twist=0.0):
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
        # Subtle organic twist along curled locks
        ct, st = math.cos(twist * t), math.sin(twist * t)
        a2 = a * ct + o * st
        o2 = -a * st + o * ct
        prof = (0.55 + 0.85 * t if t < 0.42 else 1.0) * (1.0 if t < 0.52 else max(tip, 1.0 - ((t - 0.52) / 0.48) ** 1.45))
        rows.append([
            c + a2 * math.cos(q) * width * prof + o2 * math.sin(q) * thick * prof
            for q in np.linspace(0, 2 * math.pi, k, endpoint=False)
        ])
        ws.append(wf(c, t))
    x0, x1, y0, y1 = HAIR
    cw = (x1 - x0) / 4
    grid(p, rows, tag, np.array(ws), (x0 + cw * strip, x0 + cw * (strip + 1), y0, y1), cap1=True, voff=(1 - vr[0], 1 - vr[1]), flip=True)


def star_medal(p, center, normal, up, r_out, r_in, thick, npts, tag, w, rect, rot_deg=0.0):
    n = np.asarray(normal, float)
    n /= max(np.linalg.norm(n), 1e-8)
    a = np.cross(up, n)
    if np.linalg.norm(a) < 1e-4:
        a = np.cross((1, 0, 0), n)
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    k = npts * 2
    r0 = math.radians(rot_deg)
    pts2 = []
    for i in range(k):
        ang = 2 * math.pi * i / k + r0
        r = r_out if i % 2 == 0 else r_in
        pts2.append((math.sin(ang) * r, math.cos(ang) * r))
    back = [center + a * x + b * y - n * (thick * 0.30) for x, y in pts2]
    mid = [center + a * x + b * y + n * (thick * 0.30) for x, y in pts2]
    front = [center + a * (x * 0.32) + b * (y * 0.32) + n * (thick * 0.95) for x, y in pts2]
    grid(p, [back, mid, front], tag, w, rect, cap0=True, cap1=True)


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
    EYE_Z, EYE_Y, HEAD_TOP, NECK_Z, MOUTH_Z, WAIST_Z0, HEM_Z0, TAIL_Z0, ANKLE_Z0, HEAD_CY0 = [
        c[k] for k in ("EYE_Z", "EYE_Y", "HEAD_TOP", "NECK_Z", "MOUTH_Z", "WAIST_Z0", "HEM_Z0", "TAIL_Z0", "ANKLE_Z0", "HEAD_CY0")
    ]
    TAIL_PTS = c["TAIL_PTS"]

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

    def snap(pt, lift=0.0045):
        h, n, _, _ = bvh.find_nearest(Vector(pt))
        return np.array(h) + np.array(n) * lift, np.array(n)

    hair = P(nb)
    acc = P(nb)
    sheer = P(nb)
    hw = B(head=1.0)
    Cc = cz((0.0, HEAD_CY0, EYE_Z + 0.032))

    # Skull-only BVH (excluding flared ears) so hair never deflects over ears
    ear_z_lo = cz((0, 0, EYE_Z - 0.055))[2]
    ear_z_hi = cz((0, 0, EYE_Z + 0.038))[2]
    sk_f_no_ear = [
        f for f in sk_f
        if not any(abs(sk_v[vi][0]) > 0.078 and ear_z_lo < sk_v[vi][2] < ear_z_hi for vi in f)
    ]
    bvh_skull = BVHTree.FromPolygons(sk_v, sk_f_no_ear)

    def on_skull(p, lift):
        d = np.asarray(p, float) - Cc
        d /= max(np.linalg.norm(d), 1e-8)
        h, _, _, _ = bvh_skull.ray_cast(Vector(Cc + d * 0.45), Vector(-d))
        if h is None:
            h, _, _, _ = bvh_skull.find_nearest(Vector(p))
        return np.array(h) + d * lift

    # ================================================================= 1. RICH SCULPTED TOUSLED BLONDE + LIME-TIPPED HAIR
    # (a) Iconic dramatic swoopy forehead pompadour/wave swept up-and-left like v5 (varied layered wisps!)
    for i in range(11):
        t = i / 10.0
        # Part slightly to the right (-X), sweeping boldly up & across toward left temple (+X)
        x0 = -0.054 + 0.108 * t
        sw_dir = 1.0 if t >= 0.25 else -1.0
        arch = math.sin(t * math.pi)
        q = [
            on_skull(cz((x0 * 0.50, HEAD_CY0 - 0.004, HEAD_TOP - 0.008)), 0.015),
            on_skull(cz((x0 * 0.78 + sw_dir * 0.018, EYE_Y - 0.022, EYE_Z + 0.104 + 0.018 * arch)), 0.032 + 0.006 * (i % 3)),
            on_skull(cz((x0 + sw_dir * 0.036, EYE_Y - 0.030, EYE_Z + 0.076 + 0.008 * arch)), 0.026),
            on_skull(cz((x0 + sw_dir * 0.050, EYE_Y - 0.006, EYE_Z + 0.050 - 0.008 * abs(t - 0.5))), 0.014),
        ]
        w_l = 0.019 if i % 3 else 0.013  # mix chunky waves + fine wispy detail strands!
        lock(hair, q, w_l, 0.0095, T["hair"], lambda a, b: hw, i % 2, n=8, k=5, out=lambda q_: q_ - Cc, vr=(0.0, 0.75), twist=0.35 * sw_dir)

    # (b) Fine face-framing temple curls tucked cleanly right above the pointed ears
    for sx in (1, -1):
        for j in range(3):
            q = [
                on_skull(cz((sx * (0.045 + 0.010 * j), EYE_Y + 0.005 + 0.010 * j, HEAD_TOP - 0.018)), 0.016),
                on_skull(cz((sx * (0.078 + 0.006 * j), EYE_Y - 0.006 + 0.010 * j, EYE_Z + 0.068 - 0.006 * j)), 0.020),
                on_skull(cz((sx * (0.084 + 0.004 * j), EYE_Y + 0.014 + 0.008 * j, EYE_Z + 0.036 - 0.006 * j)), 0.014),
            ]
            lock(hair, q, 0.014, 0.007, T["hair"], lambda a, b: hw, j % 2, n=7, k=5, out=lambda q_: q_ - Cc, vr=(0.0, 0.65))

    # (c) Voluminous layered crown & upper-back waves
    for i in range(13):
        ang = -math.pi * 0.65 + math.pi * 1.30 * (i / 12.0)
        ca, sa = math.cos(ang), math.sin(ang)
        lift_top = 0.022 + 0.007 * (i % 3)
        z_end = EYE_Z + 0.028 if abs(ang) < 1.85 else EYE_Z - 0.018
        y_end = HEAD_CY0 - ca * 0.068 + (0.024 if 0.5 < abs(ang) < 1.85 else 0.0)
        q = [
            on_skull(cz((sa * 0.022, HEAD_CY0 - ca * 0.016, HEAD_TOP + 0.003)), 0.015),
            on_skull(cz((sa * 0.068, HEAD_CY0 - ca * 0.058, HEAD_TOP - 0.014)), lift_top),
            on_skull(cz((sa * 0.088, HEAD_CY0 - ca * 0.072, EYE_Z + 0.048)), 0.019),
            on_skull(cz((sa * 0.082, y_end, z_end)), 0.012),
        ]
        lock(hair, q, 0.020, 0.009, T["hair"], lambda a, b: hw, i % 2, n=7, k=5, out=lambda q_: q_ - Cc, vr=(0.0, 0.80))

    # (d) Layered feathery nape locks with living-Patrick lime-green dip-dyed tips (tucked neatly behind neck!)
    for layer, (z_top, z_bot, lift_b, strip_base, cnt) in enumerate((
        (HEAD_TOP - 0.012, EYE_Z - 0.022, 0.020, 0, 9),
        (EYE_Z + 0.046, EYE_Z - 0.068, 0.016, 2, 10),
        (EYE_Z + 0.006, EYE_Z - 0.094, 0.011, 2, 10),
    )):
        for i in range(cnt):
            ang = math.pi * (0.74 + 0.52 * (i / max(cnt - 1, 1)))
            sa, ca = math.sin(ang), math.cos(ang)
            flick = (0.007 if layer == 2 else 0.005) * (1.0 + 0.30 * math.sin(i * 2.3))
            q = [
                on_skull(cz((sa * 0.058, HEAD_CY0 - ca * 0.064, z_top)), lift_b * 0.72),
                on_skull(cz((sa * 0.072, HEAD_CY0 - ca * 0.078, 0.65 * z_top + 0.35 * z_bot)), lift_b),
                on_skull(cz((sa * 0.058, HEAD_CY0 - ca * 0.072, 0.30 * z_top + 0.70 * z_bot)), lift_b * 0.75),
                cz((sa * (0.044 + flick), HEAD_CY0 - ca * (0.058 + flick), z_bot - 0.006 * (i % 3))),
            ]
            wf = lambda q_, t, ly=layer: B(head=1.0 - (0.35 * t if ly == 2 else 0.0), neck_01=(0.35 * t if ly == 2 else 0.0))
            st = strip_base + (i % 2)
            lock(hair, q, 0.017, 0.008, T["hair"], wf, st, n=7, k=5, out=lambda q_: q_ - Cc, tip=0.09, vr=(0.0, 1.0))

    # ================================================================= 2. TACTILE 5-POINT LIVING-PATRICK STARFISH CROWN
    crown_angles = [-52.0, -26.0, 0.0, 26.0, 52.0]
    crown_lens = [0.058, 0.072, 0.088, 0.072, 0.058]
    crown_rads = [0.0185, 0.0215, 0.025, 0.0215, 0.0185]
    for idx, (deg, L_arm, r0) in enumerate(zip(crown_angles, crown_lens, crown_rads)):
        rad = math.radians(deg)
        dir_out = np.array([math.sin(rad), -0.05 + 0.05 * abs(math.sin(rad)), math.cos(rad)])
        dir_out /= np.linalg.norm(dir_out)
        base_pt = on_skull(Cc + dir_out * 0.14, 0.012)
        pts_arm = [
            base_pt - dir_out * 0.015,
            base_pt + dir_out * (L_arm * 0.35) + np.array([0, 0.004, 0]),
            base_pt + dir_out * (L_arm * 0.72) + np.array([0, 0.010, 0]),
            base_pt + dir_out * L_arm + np.array([0, 0.015, 0]),
        ]
        C_arm = curve(pts_arm, 10)
        rows = []
        for k_i, cpt in enumerate(C_arm):
            t = k_i / (len(C_arm) - 1)
            d = C_arm[min(k_i + 1, len(C_arm) - 1)] - C_arm[max(k_i - 1, 0)]
            a_, b_, _ = frame(d, up=(0, 1, 0))
            # Sculpted organic ribbed starfish-arm cross-section (not a plain cylinder!)
            rr = r0 * (1.0 - 0.66 * t ** 1.35) * (0.62 if k_i == len(C_arm) - 1 else 1.0)
            ring = []
            for j_r in range(12):
                th = 2 * math.pi * j_r / 12
                rib = 1.0 + 0.09 * math.cos(th * 4.0)  # subtle starfish dorsal & lateral ridges!
                ring.append(cpt + a_ * math.cos(th) * rr * 1.05 * rib + b_ * math.sin(th) * rr * 0.80 * rib)
            rows.append(ring)
        grid(acc, rows, T["starfish"], hw, RECT["starfish"], cap0=True, cap1=True)
        # Clustered living-Patrick raised bright yellow dermal tubercles along every crown point
        for t_s in (0.28, 0.48, 0.66, 0.84):
            sp_i = int(round(t_s * (len(C_arm) - 1)))
            cpt = C_arm[sp_i]
            d = C_arm[min(sp_i + 1, len(C_arm) - 1)] - C_arm[max(sp_i - 1, 0)]
            a_, b_, _ = frame(d, up=(0, 1, 0))
            rr = r0 * (1.0 - 0.66 * t_s ** 1.35)
            ball(acc, cpt + np.array([0, -rr * 0.80, 0]), 0.0048 * (1.1 - 0.35 * t_s), T["spot"], hw, RECT["spot"], n=5, m=3)
            if t_s < 0.78:
                for sg in (-1, 1):
                    ball(acc, cpt + a_ * (sg * rr * 0.88), 0.0038 * (1.1 - 0.3 * t_s), T["spot"], hw, RECT["spot"], n=5, m=3)

    # ================================================================= 3. CONTINUOUS TOUCHING PEARL CHOKER & X-HARNESS + LAYERED STARBURST BROOCH
    nz = cz((0.0, HEAD_CY0, NECK_Z + 0.002))
    NC = np.array([0.0, float(nz[1]) - 0.006, 0.0])

    def around_z(z, a, lift, yc=None):
        yc_ = NC[1] if yc is None else yc
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        h, n = hit(np.array([0.0, yc_, z]) + d * 0.45, -d)
        return h + d * lift, d

    # 3 continuous touching pearl choker strands (beaded tube -> zero gaps, lush silhouette!)
    ck_w = B(neck_01=0.75, head=0.25)
    for row_i, dz in enumerate((-0.0095, 0.0, 0.0095)):
        pts_c = [around_z(nz[2] + dz - 0.004 * math.cos(a), a, 0.0044)[0] for a in np.linspace(0, 2 * math.pi, 32, endpoint=True)]
        tube_beaded(acc, pts_c, 0.0024, 0.0048, 30, T["pearl"], lambda q: ck_w, RECT["pearl"], k=5)

    # Ornate silver collar clasp + teardrop pearl pendant at center throat
    p_th, n_th = snap(np.array([0.0, NC[1] - 0.06, nz[2] - 0.022]), 0.0062)
    ball(acc, p_th, 0.0062, T["pearl"], ck_w, RECT["pearl"], n=6, m=4, sc=(0.75, 0.65, 1.38))
    torus(acc, p_th + [0, 0, 0.0095], (0, -1, 0), 0.0045, 0.0014, T["silver"], ck_w, RECT["silver"], n=8, k=4)

    SH_L = HEAD["upperarm_l"]
    CHEST_Z_S = float(SH_L[2]) - 0.145
    WAIST_Z_S = float(cz((0, -0.1, WAIST_Z0 + 0.085))[2])

    # Layered 10-ray faceted silver starburst brooch + central lustrous pearl right between the pecs!
    p_brooch, n_brooch = hit(np.array([0.0, -0.55, CHEST_Z_S]), (0, 1, 0))
    p_brooch = p_brooch + n_brooch * 0.0058
    wb_br = skinw(p_brooch)
    star_medal(acc, p_brooch, n_brooch, (0, 0, 1), 0.030, 0.010, 0.0070, 5, T["silver"], wb_br, RECT["silver"], rot_deg=0.0)
    star_medal(acc, p_brooch + n_brooch * 0.0018, n_brooch, (0, 0, 1), 0.021, 0.008, 0.0060, 5, T["silver"], wb_br, RECT["silver"], rot_deg=36.0)
    ball(acc, p_brooch + n_brooch * 0.0065, 0.0064, T["pearl"], wb_br, RECT["pearl"], n=6, m=4)

    def pearl_strand(ctrl_pts, n_beads, r_bead=0.0044, lift=0.0042):
        raw = curve(ctrl_pts, n_beads * 2)
        arr = np.array([snap(q, lift)[0] for q in raw])
        for _ in range(3):
            arr[1:-1] = 0.25 * arr[:-2] + 0.5 * arr[1:-1] + 0.25 * arr[2:]
            for k_i in range(len(arr)):
                arr[k_i] = snap(arr[k_i], lift)[0]
        tube_beaded(acc, list(arr), r_bead * 0.50, r_bead, n_beads, T["pearl"], skinw, RECT["pearl"], k=5)

    # Continuous touching pearl X-harness strands (ZERO gaps between pearls!)
    for sx in (1, -1):
        p_nk, _ = around_z(nz[2] - 0.009, sx * 0.92, 0.0044)
        p_col, _ = hit(np.array([sx * 0.074, -0.55, 0.62 * nz[2] + 0.38 * CHEST_Z_S]), (0, 1, 0))
        pearl_strand([p_nk, p_col, p_brooch], 24, r_bead=0.0044, lift=0.0042)

        p_rib1, _ = hit(np.array([sx * 0.090, -0.55, CHEST_Z_S - 0.055]), (0, 1, 0))
        p_side, _ = hit(np.array([sx * 0.45, -0.02, WAIST_Z_S + 0.055]), (-sx, 0, 0))
        p_side_b, _ = hit(np.array([sx * 0.40, 0.25, WAIST_Z_S + 0.045]), (-sx, -0.5, 0))
        pearl_strand([p_brooch, p_rib1, p_side, p_side_b], 30, r_bead=0.0044, lift=0.0042)

        p_rib2, _ = hit(np.array([sx * 0.068, -0.55, CHEST_Z_S - 0.115]), (0, 1, 0))
        p_side2, _ = hit(np.array([sx * 0.45, -0.01, WAIST_Z_S - 0.005]), (-sx, 0, 0))
        pearl_strand([p_brooch, p_rib2, p_side2], 24, r_bead=0.0042, lift=0.0042)

        p_bk_nk, _ = around_z(nz[2] - 0.008, sx * 2.35, 0.0044)
        p_bk_mid, _ = hit(np.array([0.0, 0.55, CHEST_Z_S - 0.010]), (0, -1, 0))
        p_bk_lo, _ = hit(np.array([sx * 0.072, 0.55, WAIST_Z_S + 0.060]), (0, -1, 0))
        pearl_strand([p_bk_nk, p_bk_mid, p_bk_lo, p_side_b], 32, r_bead=0.0044, lift=0.0042)

    # Small silver star clasp where back pearl X crosses!
    p_bk_x, n_bk_x = hit(np.array([0.0, 0.55, CHEST_Z_S - 0.010]), (0, -1, 0))
    p_bk_x = p_bk_x + n_bk_x * 0.0050
    star_medal(acc, p_bk_x, n_bk_x, (0, 0, 1), 0.018, 0.007, 0.005, 5, T["silver"], skinw(p_bk_x), RECT["silver"])

    # ================================================================= 4. PLEATED OFF-THE-SHOULDER SHEER IRIDESCENT BOLERO
    for s, sx in (("l", 1), ("r", -1)):
        p_sh = HEAD["upperarm_" + s]
        p_el = HEAD["lowerarm_" + s]
        p_wr = HEAD["hand_" + s]

        p_start = p_sh * 0.80 + p_el * 0.20
        p_end = p_el * 0.06 + p_wr * 0.94
        arm_pts = curve([p_start, p_sh * 0.35 + p_el * 0.65, p_el * 0.65 + p_wr * 0.35, p_end], 16)
        n_arm = len(arm_pts)
        arm_ws = []
        for i in range(n_arm):
            t = i / (n_arm - 1)
            if t < 0.48:
                u = t / 0.48
                arm_ws.append(B(**{"upperarm_" + s: 1.0 - 0.4 * u, "lowerarm_" + s: 0.4 * u}))
            else:
                u = (t - 0.48) / 0.52
                arm_ws.append(B(**{"lowerarm_" + s: 1.0 - 0.25 * u, "hand_" + s: 0.25 * u}))

        # Softly pleated bishop sleeves with sculpted chiffon gathers & wrist blouse!
        n_rad = 20
        rows_sl = []
        for i, pt in enumerate(arm_pts):
            t = i / (n_arm - 1)
            d = arm_pts[min(i + 1, n_arm - 1)] - arm_pts[max(i - 1, 0)]
            a_, b_, _ = frame(d, up=(0, 0, 1))
            ring = []
            # Dramatic bishop-sleeve puff peaking over lower forearm before gathering into cuff (matching v5!)
            puff = 0.008 + 0.012 * math.sin(t * math.pi) + 0.018 * (math.sin(max(0.0, t - 0.25) / 0.75 * math.pi) ** 1.2)
            if i == 0:
                puff = 0.006
            elif i == n_arm - 1:
                puff = 0.004
            for j in range(n_rad):
                ang = 2 * math.pi * j / n_rad
                rd = a_ * math.cos(ang) + b_ * math.sin(ang)
                h_, _ = hit(pt + rd * 0.20, -rd)
                dist = max(0.025, float(np.dot(h_ - pt, rd)))
                # Subtle organic chiffon longitudinal folds/pleats
                pleat = 0.0038 * math.sin(ang * 7.0 + t * 2.5) * math.sin(t * math.pi)
                ring.append(pt + rd * (dist + puff + pleat))
            rows_sl.append(ring)
        grid(sheer, rows_sl, T["sheer"], np.array(arm_ws), (0.02, 0.98, 0.02, 0.98), close=True, flip=(sx < 0))

        # Fitted coral-pink satin wrist cuff with silver button accent
        d_wr = p_wr - p_el
        d_wr /= max(np.linalg.norm(d_wr), 1e-8)
        a_, b_, _ = frame(d_wr, up=(0, 0, 1))
        cuff_rows = []
        cuff_ws = []
        for k_c, off_w in enumerate((-0.030, -0.018, -0.004, 0.005)):
            pt = p_wr + d_wr * off_w
            ring = []
            for j in range(14):
                ang = 2 * math.pi * j / 14
                rd = a_ * math.cos(ang) + b_ * math.sin(ang)
                h_, _ = hit(pt + rd * 0.16, -rd)
                dist = max(0.021, float(np.dot(h_ - pt, rd)))
                ring.append(pt + rd * (dist + (0.0072 if k_c in (1, 2) else 0.0042)))
            cuff_rows.append(ring)
            cuff_ws.append(B(**{"lowerarm_" + s: 0.70, "hand_" + s: 0.30}))
        grid(acc, cuff_rows, T["coral"], np.array(cuff_ws), RECT["coral"], close=True, flip=(sx < 0))

    # Graceful softly draped off-the-shoulder sheer shrug across upper back (gentle ripples & soft curved hem)
    bk_rows = []
    bk_ws = []
    z_sh_top = float(SH_L[2]) - 0.032
    z_sh_bot = CHEST_Z_S - 0.015
    n_u = 18
    n_v = 7
    for iv in range(n_v):
        tv = iv / (n_v - 1)
        row = []
        rw = []
        for iu in range(n_u):
            tu = iu / (n_u - 1)
            ang = math.pi * (0.72 + 0.56 * tu)
            if ang > math.pi:
                ang -= 2 * math.pi
            d = np.array([math.sin(ang), -math.cos(ang), 0.0])
            top_u = z_sh_top - 0.012 * math.sin(tu * math.pi)
            bot_u = z_sh_bot + 0.025 * (1.0 - math.sin(tu * math.pi))
            z_cur = top_u * (1 - tv) + bot_u * tv
            h_, _ = hit(np.array([0.0, 0.0, z_cur]) + d * 0.45, -d)
            ripple = 0.0032 * math.sin(tu * 5 * math.pi + tv * 1.5) * math.sin(tv * math.pi)
            lift = 0.008 + 0.007 * math.sin(tv * math.pi) + ripple
            pt = h_ + d * lift
            row.append(pt)
            rw.append(skinw(pt))
        bk_rows.append(row)
        bk_ws.append(rw)
    bk_w_flat = [w_ for rw in bk_ws for w_ in rw]
    grid(sheer, bk_rows, T["sheer"], np.array(bk_w_flat), (0.02, 0.98, 0.02, 0.98), close=False)

    # ================================================================= 5. CORAL WAISTBAND, BELT LOOPS, SILVER STUD RIVETS, DOUBLE HIP CHAINS & PLEATED SILK SASH
    wz_s = float(cz((0, 0, WAIST_Z0))[2])
    A_w = np.linspace(0, 2 * math.pi, 36, endpoint=False)
    wb_pts = []
    wb_ns = []
    for a in A_w:
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        z_a = wz_s + 0.016 * float(ss(-0.08, 0.06, -math.cos(a) * 0.08)) - 0.012 * float(ss(-0.02, -0.10, -math.cos(a) * 0.08))
        h_, _ = hit(np.array([0.0, 0.0, z_a]) + d * 0.45, -d)
        wb_pts.append(h_)
        wb_ns.append(d)

    wb_rows = []
    wb_w_list = []
    for dz, l_off in ((-0.016, 0.002), (-0.017, 0.010), (0.016, 0.010), (0.015, 0.002)):
        ring = [p + d * l_off + np.array([0, 0, dz]) for p, d in zip(wb_pts, wb_ns)]
        wb_rows.append(ring)
        wb_w_list.extend([skinw(q) for q in ring])
    grid(acc, wb_rows, T["coral"], np.array(wb_w_list), RECT["coral"], close=True)

    # Front metallic silver snap-button on waistband center
    p_btn, n_btn = hit(np.array([0.0, -0.50, wz_s - 0.006]), (0, 1, 0))
    ball(acc, p_btn + n_btn * 0.0105, 0.0075, T["silver"], skinw(p_btn), RECT["silver"], n=8, m=4, sc=(1.0, 0.45, 1.0))

    hip_rings = {}
    for sx in (1, -1):
        for tag_p, ang in (("front", sx * 0.65), ("back", sx * 2.45)):
            d = np.array([math.sin(ang), -math.cos(ang), 0.0])
            h_, _ = hit(np.array([0.0, 0.0, wz_s]) + d * 0.45, -d)
            a_, b_, _ = frame(d, up=(0, 0, 1))
            lp_rows = []
            for z_l in (-0.020, 0.020):
                c_l = h_ + d * 0.011 + np.array([0, 0, z_l])
                lp_rows.append([c_l + a_ * 0.0065, c_l + a_ * 0.0065 + d * 0.0045, c_l - a_ * 0.0065 + d * 0.0045, c_l - a_ * 0.0065])
            grid(acc, lp_rows, T["coral"], skinw(h_), RECT["coral"], close=True, cap0=True, cap1=True)
            dr_c = h_ + d * 0.014 + np.array([0, 0, -0.024])
            torus(acc, dr_c, d, 0.0105, 0.0024, T["silver"], skinw(dr_c), RECT["silver"], n=10, k=4)
            hip_rings[(sx, tag_p)] = dr_c

        p_fr = hip_rings[(sx, "front")]
        p_bk = hip_rings[(sx, "back")]
        for ch_i, drop in enumerate((0.040, 0.074)):
            p_m1, _ = hit(np.array([sx * 0.45, -0.05, wz_s - 0.022 - drop * 0.85]), (-sx, 0, 0))
            p_m2, _ = hit(np.array([sx * 0.45, 0.04, wz_s - 0.022 - drop]), (-sx, 0, 0))
            pts_ch = curve([p_fr, p_m1 + np.array([sx * 0.013, 0, 0]), p_m2 + np.array([sx * 0.013, 0, 0]), p_bk], 16)
            for k_c in range(len(pts_ch) - 1):
                mid = 0.5 * (pts_ch[k_c] + pts_ch[k_c + 1])
                mid, _ = snap(mid, 0.0105)
                t_dir = pts_ch[k_c + 1] - pts_ch[k_c]
                torus(acc, mid, t_dir, 0.0056, 0.0019, T["silver"], skinw(mid), RECT["silver"], n=6, k=4)

    # Flowing pleated double-ribbon coral-to-peach silk sash tied at left hip (+X)
    p_knot, _ = hit(np.array([0.45, -0.02, wz_s + 0.004]), (-1, 0, 0))
    ball(acc, p_knot + np.array([0.015, 0, 0]), 0.020, T["sash"], skinw(p_knot), RECT["sash"], n=8, m=5, sc=(0.75, 1.15, 1.0))

    def sash_w(t):
        if t < 0.35:
            u = t / 0.35
            return B(pelvis=1.0 - 0.5 * u, sash_1=0.5 * u)
        if t < 0.70:
            u = (t - 0.35) / 0.35
            return B(sash_1=1.0 - u, sash_2=u)
        u = (t - 0.70) / 0.30
        return B(sash_2=1.0 - u, sash_3=u)

    for rib_i, (y_off, L_rib, w_rib, sw) in enumerate(((-0.012, 0.38, 0.036, 0.022), (0.016, 0.30, 0.030, -0.018))):
        rib_ctrl = [
            p_knot + np.array([0.015, y_off, -0.005]),
            p_knot + np.array([0.038, y_off + sw * 0.5, -L_rib * 0.34]),
            p_knot + np.array([0.056, y_off - sw * 0.4, -L_rib * 0.68]),
            p_knot + np.array([0.044, y_off + sw * 0.6, -L_rib]),
        ]
        C_rib = curve(rib_ctrl, 14)
        rows_r = []
        ws_r = []
        for k_r, pt in enumerate(C_rib):
            t = k_r / (len(C_rib) - 1)
            width = w_rib * (0.55 + 0.85 * math.sin(t * math.pi * 0.85)) * (1.0 - 0.70 * max(0.0, (t - 0.80) / 0.20))
            thick = 0.0030
            tw = 0.32 * math.sin(t * 5.0 + rib_i * 1.6)
            side_v = np.array([math.sin(tw), math.cos(tw), 0.0])
            out_v = np.array([math.cos(tw), -math.sin(tw), 0.0])
            # 6-point wavy/pleated silk ribbon cross-section (not a flat box!)
            ring = []
            for j_s in (-1.0, -0.35, 0.35, 1.0):
                fold = 0.0045 * math.sin(j_s * math.pi + t * 4.0) * math.sin(t * math.pi)
                ring.append(pt + side_v * (width * j_s) + out_v * (thick + fold))
            for j_s in (1.0, 0.35, -0.35, -1.0):
                fold = 0.0045 * math.sin(j_s * math.pi + t * 4.0) * math.sin(t * math.pi)
                ring.append(pt + side_v * (width * j_s) - out_v * (thick - fold))
            rows_r.append(ring)
            ws_r.append(sash_w(t))
        grid(acc, rows_r, T["sash"], np.array(ws_r), RECT["sash"], close=True, cap1=True)

    # ================================================================= 6. TACTILE ORGANIC LIVING-PATRICK STARFISH TAIL + RINGED SUCKERS
    t_root = TAIL_PTS[0]
    cut_ring_c = np.array([0.0, t_root[1] + 0.020, t_root[2]])
    torus(acc, cut_ring_c, (0, 1, -0.15), 0.045, 0.0062, T["coral"], B(pelvis=1.0), RECT["coral"], n=20, k=5)

    C_tail = curve(TAIL_PTS, 24)

    def tail_w(t):
        idx = t * 5.0
        if idx < 0.5:
            return B(pelvis=1.0 - idx, tail_1=idx)
        k_t = min(4, int(idx))
        u = idx - k_t
        if k_t == 0:
            return B(pelvis=0.5 * (1 - u), tail_1=0.5 + 0.5 * u)
        return B(**{f"tail_{k_t}": 1.0 - u, f"tail_{min(5, k_t + 1)}": u})

    rows_t = []
    ws_t = []
    for k_i, pt in enumerate(C_tail):
        t = k_i / (len(C_tail) - 1)
        d = C_tail[min(k_i + 1, len(C_tail) - 1)] - C_tail[max(k_i - 1, 0)]
        a_, b_, _ = frame(d, up=(0, 0, 1))
        if b_[2] < 0:
            b_ = -b_
            a_ = -a_
        r_x = 0.041 * max(0.24, (1.0 - 0.78 * t ** 1.1))
        r_z = r_x * 0.90
        ring = []
        for j in range(16):
            th = 2 * math.pi * j / 16
            sx_ = math.cos(th)
            sz_ = math.sin(th)
            # Subtle organic dorsal ridge + ventral sucker groove!
            rib = 1.0 + (0.08 * math.cos(th * 3.0) if sz_ > 0 else -0.06 * math.cos(th * 2.0))
            if sz_ < 0:
                sz_ *= 0.74
            ring.append(pt + a_ * (sx_ * r_x * rib) + b_ * (sz_ * r_z * rib))
        rows_t.append(ring)
        ws_t.append(tail_w(t))
    grid(acc, rows_t, T["starfish"], np.array(ws_t), RECT["starfish"], cap0=True, cap1=True)

    for k_i in range(2, len(C_tail) - 1, 2):
        t = k_i / (len(C_tail) - 1)
        pt = C_tail[k_i]
        d = C_tail[min(k_i + 1, len(C_tail) - 1)] - C_tail[max(k_i - 1, 0)]
        a_, b_, _ = frame(d, up=(0, 0, 1))
        if b_[2] < 0:
            b_ = -b_
            a_ = -a_
        r_x = 0.041 * max(0.24, (1.0 - 0.78 * t ** 1.1))
        r_z = r_x * 0.90
        tw_ = tail_w(t)
        # Raised yellow dermal tubercles along dorsal spine & sides
        ball(acc, pt + b_ * (r_z * 0.95), 0.0058 * (1.1 - 0.5 * t), T["spot"], tw_, RECT["spot"], n=5, m=3)
        for sg in (-1, 1):
            if (k_i + (1 if sg > 0 else 0)) % 4 < 2:
                ball(acc, pt + a_ * (sg * r_x * 0.90) + b_ * (r_z * 0.25), 0.0044 * (1.1 - 0.45 * t), T["spot"], tw_, RECT["spot"], n=5, m=3)
            # Ringed starfish sucker cups underneath (torus rim = crisp concave suction cup!)
            sc_p = pt + a_ * (sg * r_x * 0.38) - b_ * (r_z * 0.72)
            torus(acc, sc_p, -b_, 0.0046 * (1.15 - 0.55 * t), 0.0020 * (1.15 - 0.50 * t), T["sucker"], tw_, RECT["sucker"], n=7, k=4)

    # ================================================================= 7. SILVER 4-POINT STAR EARRINGS + LOWER-LIP RING + MANICURED NAILS
    for s, sx in (("l", 1), ("r", -1)):
        e = HEAD["earring_" + s]
        ew = B(**{"earring_" + s: 1.0})
        torus(acc, e + np.array([0, 0, -0.004]), (0, -1, 0), 0.0048, 0.0014, T["silver"], ew, RECT["silver"], n=8, k=4)
        star_medal(acc, e + np.array([0, 0, -0.024]), (0, -1, 0), (0, 0, 1), 0.017, 0.0045, 0.0042, 4, T["silver"], ew, RECT["silver"])

    p_lip, n_lip = hit(cz((0.0, EYE_Y - 0.25, MOUTH_Z - 0.009)), (0, 1, 0))
    torus(acc, p_lip + n_lip * 0.0038, (1, 0, 0), 0.0064, 0.0017, T["silver"], hw, RECT["silver"], n=10, k=4)

    fing = ["thumb", "index", "middle", "ring", "pinky"]
    for s, sx in (("l", 1), ("r", -1)):
        hb = HEAD["hand_" + s]
        up_h = np.cross(HEAD["index_01_" + s] - hb, HEAD["pinky_01_" + s] - hb) * sx
        up_h /= max(np.linalg.norm(up_h), 1e-8)
        if up_h[2] < 0:
            up_h = -up_h
        for i_f, fn in enumerate(fing):
            j_grp = f"joint-{s}-finger-{i_f+1}-4"
            if not np.any(G == j_grp):
                continue
            tip = S[np.unique(F[G == j_grp])].mean(0)
            j3 = HEAD[fn + "_03_" + s]
            d = tip - j3
            d /= max(np.linalg.norm(d), 1e-8)
            fw = B(**{fn + "_03_" + s: 1.0})
            a_, b_, _ = frame(d, up=up_h)
            if np.dot(b_, up_h) < 0:
                b_ = -b_
                a_ = -a_
            nw = 0.0052 if fn == "thumb" else (0.0038 if fn == "pinky" else 0.0044)
            nl_rows = []
            for t_n, w_k, z_k in ((0.0, 0.85, 0.0), (0.5, 1.0, 0.0012), (1.0, 0.65, 0.0004)):
                c_n = tip - d * 0.003 + d * (0.012 * t_n) + b_ * (0.0042 + z_k)
                nl_rows.append([
                    c_n - a_ * (nw * w_k),
                    c_n + b_ * 0.0014,
                    c_n + a_ * (nw * w_k),
                    c_n - b_ * 0.0008,
                ])
            grid(acc, nl_rows, T["nail"], fw, RECT["nail"], close=True, cap0=True, cap1=True)

    # ================================================================= 8. HIGH-DETAIL WHITE LACE-UP PLATFORM BOOTS + TIED BOWS + LUGGED JELLY-PINK BLOCK HEELS
    for s, sx in (("l", 1), ("r", -1)):
        fj = HEAD["foot_" + s]
        shin = HEAD["calf_" + s]
        ax_ = fj[0]
        wfoot = B(**{"foot_" + s: 1.0})
        wc = lambda z: B(**{"foot_" + s: 1.0 - float(ss(SOLE + 0.07, SOLE + 0.16, z)), "calf_" + s: float(ss(SOLE + 0.07, SOLE + 0.16, z))})
        ot = sx * 0.08

        def pl(x, y, z):
            return np.array([ax_ + x * math.cos(ot) - y * math.sin(ot), fj[1] - 0.025 + x * math.sin(ot) + y * math.cos(ot), z])

        cy = lambda y: 0.048 - 0.008 * ss(-0.04, 0.03, y) + 0.005 * ss(-0.04, -0.13, y)
        n_s = 32
        out = []
        for i in range(n_s):
            t = 2 * math.pi * i / n_s
            yy = math.cos(t)
            y = (0.070 if yy > 0 else 0.175) * np.sign(yy) * abs(yy) ** 0.85
            x = math.sin(t)
            x = np.sign(x) * abs(x) ** 0.72 * cy(y)
            out.append((x, y))

        def sole_z(y, z_lvl, idx_s=0):
            arch = float(ss(0.015, -0.004, y)) * float(ss(-0.062, -0.036, y))
            toe_lift = 0.010 * float(ss(-0.11, -0.175, y))
            # Sculpted lug-tread notches along the very bottom rim!
            lug = (0.0042 if (idx_s % 2 == 0 and arch < 0.2) else 0.0) if z_lvl < 0.008 else 0.0
            return z_lvl + toe_lift + lug + (0.064 * arch if z_lvl < 0.062 else 0.0)

        def s_ring(k, z_lvl):
            return [pl(x * k, y * k, sole_z(y, z_lvl, idx_s)) for idx_s, (x, y) in enumerate(out)]

        sole_rows = [
            s_ring(0.92, 0.000),
            s_ring(1.01, 0.007),
            s_ring(1.04, 0.024),
            s_ring(1.02, 0.058),
            s_ring(1.01, SOLE - 0.015),
            s_ring(0.98, SOLE + 0.002),
            s_ring(0.88, SOLE + 0.003),
        ]
        grid(acc, sole_rows, T["boot_pink"], wfoot, RECT["boot_pink"], cap0=True, uoff=(0, 1))

        n_u = 24
        T0 = [2 * math.pi * i / n_u for i in range(n_u)]
        O = []
        for t in T0:
            yy = math.cos(t)
            y = (0.070 if yy > 0 else 0.175) * np.sign(yy) * abs(yy) ** 0.85
            x = math.sin(t)
            O.append((np.sign(x) * abs(x) ** 0.72 * cy(y), y))

        z_top_boot = SOLE + ANKLE_Z0 + 0.135

        def shaft(z):
            r = 0.046 + 0.006 * float(ss(SOLE + 0.08, z_top_boot, z))
            # Subtle padded collar lip at top of boot shaft
            r += 0.0035 * float(ss(z_top_boot - 0.022, z_top_boot, z))
            k = (z - fj[2]) / max(shin[2] - fj[2], 1e-4)
            cc = fj + (shin - fj) * k + np.array([0, 0.002, 0])
            cc[2] = z
            return [cc + np.array([math.sin(t) * r * 0.92, math.cos(t) * r * 1.04, 0]) for t in T0]

        rows_b = []
        ws_b = []
        top_instep = shaft(SOLE + 0.085)
        for u in (0.0, 0.16, 0.34, 0.52, 0.70, 0.86):
            r = []
            for (x, y), q3 in zip(O, top_instep):
                p0 = pl(x * 0.94, y * 0.95, SOLE - 0.006 + 0.008 * float(ss(-0.11, -0.175, y)))
                toe = float(ss(-0.02, -0.14, y))
                p1 = p0 + np.array([0, 0, 0.036 + 0.008 * toe])
                p2 = p0 + (q3 - p0) * np.array([0.55, 0.55, 0]) + np.array([0, 0, 0.056 + 0.006 * (1 - toe)])
                r.append(p0 * (1 - u) ** 3 + 3 * p1 * u * (1 - u) ** 2 + 3 * p2 * u * u * (1 - u) + q3 * u ** 3)
            rows_b.append(r)
            ws_b.append(wc(float(np.mean([q[2] for q in r]))))
        for z in np.linspace(SOLE + 0.085, z_top_boot, 8):
            rows_b.append(shaft(z))
            ws_b.append(wc(z))
        tp = rows_b[-1]
        cc = np.mean(tp, 0)
        rows_b.append([cc + (q - cc) * 0.90 + np.array([0, 0, 0.003]) for q in tp])
        ws_b.append(ws_b[-1])
        rows_b.append([cc + (q - cc) * 0.82 - np.array([0, 0, 0.020]) for q in tp])
        ws_b.append(ws_b[-1])
        grid(acc, rows_b, T["boot_white"], np.array(ws_b), RECT["boot_white"], flip=True)

        ub = BVHTree.FromPolygons(
            [tuple(q) for r in rows_b for q in r],
            [(i * n_u + j, i * n_u + (j + 1) % n_u, (i + 1) * n_u + (j + 1) % n_u, (i + 1) * n_u + j) for i in range(len(rows_b) - 1) for j in range(n_u)],
        )

        # Raised white eyestay strips + silver grommets + bold lime-green crisscross laces + tied lace bow!
        lace_zs = np.linspace(SOLE + 0.062, z_top_boot - 0.014, 6)
        eyelet_pts = []
        for iz, zz in enumerate(lace_zs):
            pair = []
            for side_e in (-1, 1):
                an = side_e * 0.36 + ot * 0.4
                dr = np.array([math.sin(an), -math.cos(an), 0.14 if iz == 0 else 0.0])
                dr /= np.linalg.norm(dr)
                q0_ = np.array([ax_, fj[1], zz])
                h_, n_, _, _ = ub.ray_cast(Vector(q0_ + dr * 0.25), Vector(-dr))
                if h_ is None:
                    h_, n_, _, _ = ub.find_nearest(Vector(q0_ + dr * 0.05))
                n_out = np.array(n_)
                if np.dot(n_out, dr) < 0:
                    n_out = -n_out
                hp = np.array(h_) + n_out * 0.0032
                pair.append(hp)
                torus(acc, hp, n_out, 0.0044, 0.0015, T["silver"], wc(zz), RECT["silver"], n=8, k=4)
            eyelet_pts.append(pair)

        for iz in range(len(eyelet_pts) - 1):
            for (pA, pB) in ((eyelet_pts[iz][0], eyelet_pts[iz + 1][1]), (eyelet_pts[iz][1], eyelet_pts[iz + 1][0])):
                lc = curve([pA, 0.5 * (pA + pB) + np.array([0, -0.008, 0]), pB], 5)
                rows_l = []
                for k_l, qpt in enumerate(lc):
                    d_l = lc[min(k_l + 1, len(lc) - 1)] - lc[max(k_l - 1, 0)]
                    a_, b_, _ = frame(d_l, up=(0, 0, 1))
                    h_, n_, _, _ = ub.find_nearest(Vector(qpt))
                    n_out = np.array(n_)
                    if n_out[1] > 0:
                        n_out = -n_out
                    qp = np.array(h_) + n_out * 0.0045
                    rows_l.append([qp + (a_ * math.cos(th) + b_ * math.sin(th)) * 0.0036 for th in np.linspace(0, 2 * math.pi, 6, endpoint=False)])
                grid(acc, rows_l, T["boot_lace"], wc(lace_zs[iz]), RECT["boot_lace"], cap0=True, cap1=True)

        # Tied lime-green bow loops at the top of the front laces!
        p_knot_b = 0.5 * (eyelet_pts[-1][0] + eyelet_pts[-1][1]) + np.array([0, -0.008, 0.002])
        ball(acc, p_knot_b, 0.0055, T["boot_lace"], wc(z_top_boot), RECT["boot_lace"], n=6, m=4)
        for sg in (-1, 1):
            torus(acc, p_knot_b + np.array([sg * 0.011, -0.003, 0.002]), (0, -1, 0.2), 0.010, 0.0026, T["boot_lace"], wc(z_top_boot), RECT["boot_lace"], n=10, k=4)

        # Back heel pull-tab loop + silver inner-side zipper pull
        h_b, _, _, _ = ub.ray_cast(Vector((ax_, fj[1] + 0.30, z_top_boot - 0.005)), Vector((0, -1, 0)))
        if h_b is not None:
            torus(acc, np.array(h_b) + np.array([0, 0.004, 0.007]), (1, 0, 0), 0.012, 0.0032, T["boot_lace"], wc(z_top_boot), RECT["boot_lace"], n=8, k=4)

    # ================================================================= 9. GLAM WINGED LASHES
    lsel = np.isin(G, ["helper-l-eyelashes-1", "helper-r-eyelashes-1", "helper-l-eyelashes-2", "helper-r-eyelashes-2"])
    lf = F[lsel]
    lu = mhuv(c, lsel)
    ids = np.unique(lf)
    inv = {i: k for k, i in enumerate(ids)}
    LV = S[ids].copy()
    up2 = np.isin(ids, np.unique(F[np.isin(G, ["helper-l-eyelashes-2", "helper-r-eyelashes-2"])]))
    for i in range(len(LV)):
        co, n, _, dd = bvh.find_nearest(Vector(LV[i]))
        k = 1.75 if up2[i] else 1.10
        co = np.array(co)
        LV[i] = co + (LV[i] - co) * k + (np.array([np.sign(LV[i][0]) * 0.38, 0, 0.36]) * dd * 0.90 if up2[i] else 0)
    lash = c["make"](
        "Lashes", LV, [[inv[i] for i in f] for f in lf], list(lu), [T["lash"]] * len(lf),
        S0[ids], np.tile(B(head=1), (len(ids), 1)), {k: d[ids] for k, d in c["face_d"].items()},
    )

    o1 = c["make"]("Hair", hair.v, hair.f, hair.u, hair.t, hair.v, np.array(hair.w))
    o2 = c["make"]("Acc", acc.v, acc.f, acc.u, acc.t, acc.v, np.array(acc.w))
    o3 = c["make"]("Sheer", sheer.v, sheer.f, sheer.u, sheer.t, sheer.v, np.array(sheer.w))
    return [o1, o2, o3, lash]

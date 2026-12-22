"""3D parts for Jeff x Living Patrick Hybrid: tousled blonde/lime hair, 5-point starfish crown,
sheer off-the-shoulder bloused bolero, BVH-conformal pearl choker + X-cross harness + silver star brooch,
coral waistband + hip chains + flowing side sash, S-curved starfish tail with spots & suckers,
star drop earrings, lower-lip ring, manicured nails, sleek white lace-up platform boots, and lashes."""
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
# Head atlas hair strip region: 4 columns (0,1 = sunlit blonde; 2,3 = blonde -> living Patrick lime-green tips)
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


def ball(p, c, r, tag, w, rect, n=8, m=5, sc=(1, 1, 1)):
    rows = [
        [
            np.asarray(c) + np.array([math.sin(t) * math.cos(q) * sc[0], math.sin(t) * math.sin(q) * sc[1], -math.cos(t) * sc[2]]) * r
            for q in np.linspace(0, 2 * math.pi, n, endpoint=False)
        ]
        for t in np.linspace(0.22, math.pi - 0.22, m)
    ]
    grid(p, rows, tag, w, rect, cap0=True, cap1=True)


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


def lock(p, pts, width, thick, tag, wf, strip, n=8, k=6, out=None, tip=0.10, vr=(0, 1)):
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
        prof = (0.60 + 0.80 * t if t < 0.45 else 1.0) * (1.0 if t < 0.55 else max(tip, 1.0 - ((t - 0.55) / 0.45) ** 1.5))
        rows.append([
            c + a * math.cos(q) * width * prof + o * math.sin(q) * thick * prof
            for q in np.linspace(0, 2 * math.pi, k, endpoint=False)
        ])
        ws.append(wf(c, t))
    x0, x1, y0, y1 = HAIR
    cw = (x1 - x0) / 4
    grid(p, rows, tag, np.array(ws), (x0 + cw * strip, x0 + cw * (strip + 1), y0, y1), cap1=True, voff=(1 - vr[0], 1 - vr[1]), flip=True)


def star_medal(p, center, normal, up, r_out, r_in, thick, npts, tag, w, rect):
    """Sculpted faceted n-point star charm / brooch sitting flush along normal."""
    n = np.asarray(normal, float)
    n /= max(np.linalg.norm(n), 1e-8)
    a = np.cross(up, n)
    if np.linalg.norm(a) < 1e-4:
        a = np.cross((1, 0, 0), n)
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    k = npts * 2
    pts2 = []
    for i in range(k):
        ang = 2 * math.pi * i / k
        r = r_out if i % 2 == 0 else r_in
        pts2.append((math.sin(ang) * r, math.cos(ang) * r))
    back = [center + a * x + b * y - n * (thick * 0.35) for x, y in pts2]
    mid = [center + a * x + b * y + n * (thick * 0.25) for x, y in pts2]
    front = [center + a * (x * 0.42) + b * (y * 0.42) + n * (thick * 0.85) for x, y in pts2]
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
    SASH_PTS = c["SASH_PTS"]

    nb = len(BI)
    rng = np.random.default_rng(11)

    def B(**k):
        w = np.zeros(nb)
        for n, x in k.items():
            if n in BI:
                w[BI[n]] = x
        s = w.sum()
        return w / s if s > 0 else w

    # BVH on the actual shaped Skin mesh so every part hugs the body accurately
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

    def on_skull(p, lift):
        d = np.asarray(p, float) - Cc
        d /= max(np.linalg.norm(d), 1e-8)
        h, _ = hit(Cc + d * 0.45, -d)
        return h + d * lift

    # ================================================================= 1. TOUSLED BLONDE + LIME-TIPPED HAIR
    # (a) Signature swoopy blonde front wave arching across forehead (left-swept like v5)
    for i in range(9):
        t = i / 8.0
        x0 = -0.055 + 0.115 * t
        q = [
            on_skull(cz((x0 * 0.55, HEAD_CY0 - 0.01, HEAD_TOP - 0.015)), 0.016),
            on_skull(cz((x0 * 0.85 + 0.012, EYE_Y - 0.018, EYE_Z + 0.095 + 0.010 * math.sin(t * math.pi))), 0.028 + 0.005 * (i % 2)),
            on_skull(cz((x0 + 0.030, EYE_Y - 0.030, EYE_Z + 0.068 - 0.012 * t)), 0.025),
            on_skull(cz((x0 + 0.048, EYE_Y - 0.012, EYE_Z + 0.040 - 0.016 * t)), 0.016),
        ]
        lock(hair, q, 0.022, 0.010, T["hair"], lambda a, b: hw, i % 2, n=8, k=6, out=lambda q_: q_ - Cc, vr=(0.0, 0.72))

    # (b) Tousled voluminous crown & upper-side curls framing the starfish crown
    for i in range(14):
        ang = -math.pi * 0.72 + math.pi * 1.44 * (i / 13.0)
        ca, sa = math.cos(ang), math.sin(ang)
        lift_top = 0.022 + 0.007 * (i % 3)
        q = [
            on_skull(cz((sa * 0.025, HEAD_CY0 - ca * 0.02, HEAD_TOP + 0.002)), 0.016),
            on_skull(cz((sa * 0.072, HEAD_CY0 - ca * 0.062, HEAD_TOP - 0.015)), lift_top),
            on_skull(cz((sa * 0.096, HEAD_CY0 - ca * 0.078, EYE_Z + 0.042)), 0.022),
            on_skull(cz((sa * 0.098, HEAD_CY0 - ca * 0.068, EYE_Z + 0.008 - 0.018 * max(0.0, -ca))), 0.014),
        ]
        # Avoid covering the front of the ears
        if 0.35 < abs(ang) < 1.95:
            q[-1] = on_skull(cz((sa * 0.088, HEAD_CY0 + 0.030, EYE_Z + 0.032)), 0.018)
        lock(hair, q, 0.023, 0.010, T["hair"], lambda a, b: hw, i % 2, n=8, k=6, out=lambda q_: q_ - Cc, vr=(0.0, 0.78))

    # (c) Layered back & feathered lime-green-tipped nape locks (matching v5's exact dyed-nape hair!)
    for layer, (z_top, z_bot, lift_b, strip_base) in enumerate((
        (HEAD_TOP - 0.015, EYE_Z - 0.030, 0.022, 0),
        (EYE_Z + 0.048, EYE_Z - 0.085, 0.020, 2),
        (EYE_Z + 0.010, EYE_Z - 0.118, 0.016, 2),
    )):
        cnt = 9 if layer < 2 else 11
        for i in range(cnt):
            ang = math.pi * (0.58 + 0.84 * (i / max(cnt - 1, 1)))  # back arc around skull
            sa, ca = math.sin(ang), math.cos(ang)
            flick = (0.014 if layer == 2 else 0.008) * (1.0 + 0.35 * math.sin(i * 2.1))
            q = [
                on_skull(cz((sa * 0.068, HEAD_CY0 - ca * 0.070, z_top)), lift_b * 0.75),
                on_skull(cz((sa * 0.085, HEAD_CY0 - ca * 0.088, 0.65 * z_top + 0.35 * z_bot)), lift_b),
                on_skull(cz((sa * 0.080, HEAD_CY0 - ca * 0.082, 0.30 * z_top + 0.70 * z_bot)), lift_b * 0.85),
                cz((sa * (0.068 + flick), HEAD_CY0 - ca * (0.075 + flick), z_bot - 0.008 * (i % 3))),
            ]
            # Smooth neck weight on lowest nape tips
            wf = lambda q_, t, ly=layer: B(head=1.0 - (0.35 * t if ly == 2 else 0.0), neck_01=(0.35 * t if ly == 2 else 0.0))
            st = strip_base + (i % 2)
            lock(hair, q, 0.020, 0.009, T["hair"], wf, st, n=8, k=6, out=lambda q_: q_ - Cc, tip=0.08, vr=(0.0, 1.0))

    # ================================================================= 2. 5-POINT LIVING-PATRICK STARFISH CROWN
    # Organic tapering rounded-tip starfish crest rising cleanly OUT of the top of the blonde hair!
    crown_angles = [-62.0, -31.0, 0.0, 31.0, 62.0]
    crown_lens = [0.052, 0.068, 0.084, 0.068, 0.052]
    crown_rads = [0.017, 0.020, 0.023, 0.020, 0.017]
    for idx, (deg, L_arm, r0) in enumerate(zip(crown_angles, crown_lens, crown_rads)):
        rad = math.radians(deg)
        # Base sits embedded inside top hair crown slightly behind forehead wave
        dir_out = np.array([math.sin(rad), -0.10 + 0.06 * abs(math.sin(rad)), math.cos(rad)])
        dir_out /= np.linalg.norm(dir_out)
        base_pt = on_skull(Cc + dir_out * 0.14, 0.006)
        # Gentle organic backward arch along the starfish arm
        pts_arm = [
            base_pt - dir_out * 0.012,
            base_pt + dir_out * (L_arm * 0.35) + np.array([0, 0.004, 0]),
            base_pt + dir_out * (L_arm * 0.72) + np.array([0, 0.009, 0]),
            base_pt + dir_out * L_arm + np.array([0, 0.013, 0]),
        ]
        C_arm = curve(pts_arm, 9)
        rows = []
        for k_i, cpt in enumerate(C_arm):
            t = k_i / (len(C_arm) - 1)
            d = C_arm[min(k_i + 1, len(C_arm) - 1)] - C_arm[max(k_i - 1, 0)]
            a_, b_, _ = frame(d, up=(0, 1, 0))
            # Wide fleshy base tapering cleanly to a rounded starfish tip (NEVER inverted!)
            rr = r0 * max(0.14, (1.0 - t ** 1.25))
            rows.append([
                cpt + a_ * math.cos(th) * rr * 1.05 + b_ * math.sin(th) * rr * 0.78
                for th in np.linspace(0, 2 * math.pi, 12, endpoint=False)
            ])
        grid(acc, rows, T["starfish"], hw, RECT["starfish"], cap0=True, cap1=True)
        # Living Patrick bright yellow raised bumps on front & sides of each crown point
        for t_s in (0.32, 0.56, 0.76):
            sp_i = int(round(t_s * (len(C_arm) - 1)))
            cpt = C_arm[sp_i]
            d = C_arm[min(sp_i + 1, len(C_arm) - 1)] - C_arm[max(sp_i - 1, 0)]
            a_, b_, _ = frame(d, up=(0, 1, 0))
            rr = r0 * max(0.14, (1.0 - t_s ** 1.25))
            # Front spot + side spot
            ball(acc, cpt + np.array([0, -rr * 0.78, 0]), 0.0044 * (1.1 - 0.4 * t_s), T["spot"], hw, RECT["spot"], n=7, m=4)
            if t_s < 0.7:
                for sg in (-1, 1):
                    ball(acc, cpt + a_ * (sg * rr * 0.85), 0.0034, T["spot"], hw, RECT["spot"], n=6, m=4)

    # ================================================================= 3. PEARL CHOKER + BVH-CONFORMAL X-CROSS PEARL HARNESS + STAR BROOCH
    nz = cz((0.0, HEAD_CY0, NECK_Z + 0.015))
    NC = np.array([0.0, float(nz[1]) - 0.008, 0.0])

    def around_z(z, a, lift, yc=None):
        yc_ = NC[1] if yc is None else yc
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        h, n = hit(np.array([0.0, yc_, z]) + d * 0.45, -d)
        return h + d * lift, d

    # 3-row pearl choker hugging the neck tightly
    ck_w = B(neck_01=0.75, head=0.25)
    for row_i, dz in enumerate((-0.010, 0.0, 0.010)):
        n_prl = 28
        for j in range(n_prl):
            a = 2 * math.pi * (j + 0.5 * (row_i % 2)) / n_prl
            p_h, _ = around_z(nz[2] + dz - 0.005 * math.cos(a), a, 0.0042)
            ball(acc, p_h, 0.0042, T["pearl"], ck_w, RECT["pearl"], n=7, m=4)

    # Teardrop silver/pearl pendant at center throat
    p_th, n_th = snap(np.array([0.0, NC[1] - 0.06, nz[2] - 0.024]), 0.0065)
    ball(acc, p_th, 0.0060, T["pearl"], ck_w, RECT["pearl"], n=8, m=5, sc=(0.75, 0.65, 1.35))
    torus(acc, p_th + [0, 0, 0.009], (0, -1, 0), 0.0042, 0.0012, T["silver"], ck_w, RECT["silver"], n=10, k=4)

    # Chest starfish brooch center & waist coordinates in S frame
    CHEST_Z_S = float(HEAD["spine_03"][2]) - 0.020
    WAIST_Z_S = float(cz((0, -0.1, WAIST_Z0 + 0.085))[2])
    SH_L = HEAD["upperarm_l"]
    SH_R = HEAD["upperarm_r"]

    p_brooch, n_brooch = hit(np.array([0.0, -0.55, CHEST_Z_S]), (0, 1, 0))
    p_brooch = p_brooch + n_brooch * 0.0060
    star_medal(acc, p_brooch, n_brooch, (0, 0, 1), 0.026, 0.010, 0.007, 5, T["silver"], skinw(p_brooch), RECT["silver"])
    ball(acc, p_brooch + n_brooch * 0.0045, 0.0055, T["pearl"], skinw(p_brooch), RECT["pearl"], n=8, m=5)

    def pearl_chain(ctrl_pts, n_pearls, r_pearl=0.0040, lift=0.0042):
        # Sample along curve, snap EVERY pearl onto actual skin via BVH so ZERO floating!
        raw = curve(ctrl_pts, n_pearls * 2)
        snapped = [snap(q, lift)[0] for q in raw]
        # Smooth gently while staying on surface
        arr = np.array(snapped)
        for _ in range(3):
            arr[1:-1] = 0.25 * arr[:-2] + 0.5 * arr[1:-1] + 0.25 * arr[2:]
            for k_i in range(len(arr)):
                arr[k_i] = snap(arr[k_i], lift)[0]
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(arr, axis=0), axis=1))]
        if L[-1] < 1e-4:
            return
        for s_val in np.linspace(0.0, L[-1], n_pearls):
            pt = np.array([np.interp(s_val, L, arr[:, dim]) for dim in range(3)])
            pt, _ = snap(pt, lift)
            ball(acc, pt, r_pearl, T["pearl"], skinw(pt), RECT["pearl"], n=6, m=4)

    # Front X-cross pearl harness: choker sides -> chest star brooch -> draped around lower ribs to sides/back
    for sx in (1, -1):
        # Upper diagonal: neck side -> chest star brooch
        p_nk, _ = around_z(nz[2] - 0.010, sx * 0.65, 0.0045)
        p_mid, _ = hit(np.array([sx * 0.048, -0.55, 0.52 * nz[2] + 0.48 * CHEST_Z_S]), (0, 1, 0))
        pearl_chain([p_nk, p_mid, p_brooch], 17, r_pearl=0.0038, lift=0.0042)

        # Lower diagonal drape: chest star brooch -> curving down across ribs -> side waist -> back X center
        p_rib1, _ = hit(np.array([sx * 0.068, -0.55, CHEST_Z_S - 0.055]), (0, 1, 0))
        p_side, _ = hit(np.array([sx * 0.45, -0.02, WAIST_Z_S + 0.035]), (-sx, 0, 0))
        p_side_b, _ = hit(np.array([sx * 0.40, 0.25, WAIST_Z_S + 0.025]), (-sx, -0.5, 0))
        pearl_chain([p_brooch, p_rib1, p_side, p_side_b], 24, r_pearl=0.0038, lift=0.0042)

        # Second lower belly-drape swag (matching v5's double curved pearl strands on torso!)
        p_rib2, _ = hit(np.array([sx * 0.058, -0.55, CHEST_Z_S - 0.115]), (0, 1, 0))
        p_side2, _ = hit(np.array([sx * 0.45, -0.01, WAIST_Z_S - 0.015]), (-sx, 0, 0))
        pearl_chain([p_brooch, p_rib2, p_side2], 18, r_pearl=0.0036, lift=0.0042)

        # Back X-cross: back choker -> center upper back -> lower side waist
        p_bk_nk, _ = around_z(nz[2] - 0.008, sx * 2.50, 0.0045)
        p_bk_mid, _ = hit(np.array([0.0, 0.55, CHEST_Z_S - 0.015]), (0, -1, 0))
        p_bk_lo, _ = hit(np.array([sx * 0.065, 0.55, WAIST_Z_S + 0.055]), (0, -1, 0))
        pearl_chain([p_bk_nk, p_bk_mid, p_bk_lo, p_side_b], 26, r_pearl=0.0038, lift=0.0042)

    # ================================================================= 4. OFF-THE-SHOULDER SHEER IRIDESCENT BOLERO
    # Bare shoulders + bloused long translucent sleeves + fitted coral wrist cuffs + curved sheer back panel!
    for s, sx in (("l", 1), ("r", -1)):
        p_sh = HEAD["upperarm_" + s]
        p_el = HEAD["lowerarm_" + s]
        p_wr = HEAD["hand_" + s]

        # Build spine along arm from just below bare shoulder cap (t=0.18) to wrist (t=0.95)
        arm_pts = []
        arm_ws = []
        n_arm = 16
        for i in range(n_arm):
            t = i / (n_arm - 1)
            if t < 0.48:
                u = t / 0.48
                u_arm = 0.16 + 0.84 * u
                pt = p_sh * (1 - u_arm) + p_el * u_arm
                w_ = B(**{"upperarm_" + s: 1.0 - 0.35 * u, "lowerarm_" + s: 0.35 * u})
            else:
                u = (t - 0.48) / 0.52
                u_arm = 0.94 * u
                pt = p_el * (1 - u_arm) + p_wr * u_arm
                w_ = B(**{"lowerarm_" + s: 1.0 - 0.25 * u, "hand_" + s: 0.25 * u})
            arm_pts.append(pt)
            arm_ws.append(w_)

        n_rad = 18
        rows_sl = []
        for i, pt in enumerate(arm_pts):
            t = i / (n_arm - 1)
            d = arm_pts[min(i + 1, n_arm - 1)] - arm_pts[max(i - 1, 0)]
            a_, b_, _ = frame(d, up=(0, 0, 1))
            ring = []
            # Soft bloused sheer puff: fitted at top off-shoulder band, gently billowy over forearm, gathered at cuff!
            puff = 0.011 + 0.016 * math.sin(t * math.pi) + 0.012 * math.sin(max(0.0, t - 0.40) / 0.60 * math.pi)
            if i == 0:
                puff = 0.007
            elif i == n_arm - 1:
                puff = 0.004
            for j in range(n_rad):
                ang = 2 * math.pi * j / n_rad
                rd = a_ * math.cos(ang) + b_ * math.sin(ang)
                h_, _ = hit(pt + rd * 0.20, -rd)
                # Ensure clean minimum radius around arm axis
                dist = max(0.026, float(np.dot(h_ - pt, rd)))
                ring.append(pt + rd * (dist + puff))
            rows_sl.append(ring)
        grid(sheer, rows_sl, T["sheer"], np.array(arm_ws), (0.02, 0.98, 0.02, 0.98), close=True, flip=(sx < 0))

        # Fitted coral-pink wrist cuff at the end of the sheer sleeve (matching v5!)
        d_wr = p_wr - p_el
        d_wr /= max(np.linalg.norm(d_wr), 1e-8)
        a_, b_, _ = frame(d_wr, up=(0, 0, 1))
        cuff_rows = []
        cuff_ws = []
        for k_c, off_w in enumerate((-0.028, -0.016, -0.004, 0.004)):
            pt = p_wr + d_wr * off_w
            ring = []
            for j in range(16):
                ang = 2 * math.pi * j / 16
                rd = a_ * math.cos(ang) + b_ * math.sin(ang)
                h_, _ = hit(pt + rd * 0.16, -rd)
                dist = max(0.022, float(np.dot(h_ - pt, rd)))
                ring.append(pt + rd * (dist + (0.0065 if k_c in (1, 2) else 0.0040)))
            cuff_rows.append(ring)
            cuff_ws.append(B(**{"lowerarm_" + s: 0.70, "hand_" + s: 0.30}))
        grid(acc, cuff_rows, T["coral"], np.array(cuff_ws), RECT["coral"], close=True, flip=(sx < 0))

    # Curved sheer bolero back-shrug drape bridging left and right sleeves across the upper back (open in front!)
    bk_rows = []
    bk_ws = []
    z_sh_top = float(SH_L[2]) - 0.018
    z_sh_bot = CHEST_Z_S - 0.045
    n_u = 16
    n_v = 7
    for iv in range(n_v):
        tv = iv / (n_v - 1)
        zz = z_sh_top * (1 - tv) + z_sh_bot * tv
        row = []
        rw = []
        for iu in range(n_u):
            tu = iu / (n_u - 1)
            # Sweep around the back from right front-armpit (-0.70*pi) across center back (pi) to left front-armpit (+0.70*pi)
            ang = math.pi * (0.62 + 0.76 * tu)
            if ang > math.pi:
                ang -= 2 * math.pi
            d = np.array([math.sin(ang), -math.cos(ang), 0.0])
            # Slight curved hemline arch in center back
            z_cur = zz - 0.018 * math.sin(tu * math.pi) * (1 - 0.4 * tv)
            h_, _ = hit(np.array([0.0, 0.0, z_cur]) + d * 0.45, -d)
            lift = 0.010 + 0.008 * math.sin(tv * math.pi)
            pt = h_ + d * lift
            row.append(pt)
            rw.append(skinw(pt))
        bk_rows.append(row)
        bk_ws.append(rw)
    # Flatten weights per vertex for grid
    bk_w_flat = [w_ for rw in bk_ws for w_ in rw]
    grid(sheer, bk_rows, T["sheer"], np.array(bk_w_flat), (0.02, 0.98, 0.02, 0.98), close=False)

    # ================================================================= 5. CORAL WAISTBAND, BELT LOOPS, HIP CHAINS & FLOWING SIDE SASH
    wz_s = float(cz((0, 0, WAIST_Z0))[2])
    A_w = np.linspace(0, 2 * math.pi, 36, endpoint=False)
    wb_pts = []
    wb_ns = []
    for a in A_w:
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        # Match shorts waist dip/rise
        z_a = wz_s + 0.016 * float(ss(-0.08, 0.06, -math.cos(a) * 0.08)) - 0.012 * float(ss(-0.02, -0.10, -math.cos(a) * 0.08))
        h_, _ = hit(np.array([0.0, 0.0, z_a]) + d * 0.45, -d)
        wb_pts.append(h_)
        wb_ns.append(d)

    wb_rows = []
    wb_w_list = []
    for dz, l_off in ((-0.014, 0.002), (-0.015, 0.009), (0.014, 0.009), (0.013, 0.002)):
        ring = [p + d * l_off + np.array([0, 0, dz]) for p, d in zip(wb_pts, wb_ns)]
        wb_rows.append(ring)
        wb_w_list.extend([skinw(q) for q in ring])
    grid(acc, wb_rows, T["coral"], np.array(wb_w_list), RECT["coral"], close=True)

    # 4 belt loops + silver hip D-rings + double draped silver hip chains (both hips, matching v5!)
    hip_rings = {}
    for sx in (1, -1):
        for tag_p, ang in (("front", sx * 0.65), ("back", sx * 2.45)):
            d = np.array([math.sin(ang), -math.cos(ang), 0.0])
            h_, _ = hit(np.array([0.0, 0.0, wz_s]) + d * 0.45, -d)
            # Belt loop strap
            a_, b_, _ = frame(d, up=(0, 0, 1))
            lp_rows = []
            for z_l in (-0.018, 0.018):
                c_l = h_ + d * 0.010 + np.array([0, 0, z_l])
                lp_rows.append([c_l + a_ * 0.006, c_l + a_ * 0.006 + d * 0.004, c_l - a_ * 0.006 + d * 0.004, c_l - a_ * 0.006])
            grid(acc, lp_rows, T["coral"], skinw(h_), RECT["coral"], close=True, cap0=True, cap1=True)
            # Silver D-ring hanging at bottom of belt loop
            dr_c = h_ + d * 0.013 + np.array([0, 0, -0.022])
            torus(acc, dr_c, d, 0.0095, 0.0022, T["silver"], skinw(dr_c), RECT["silver"], n=12, k=4)
            hip_rings[(sx, tag_p)] = dr_c

        # Double draped silver chains curving smoothly along outer hip from front D-ring to back D-ring
        p_fr = hip_rings[(sx, "front")]
        p_bk = hip_rings[(sx, "back")]
        for ch_i, drop in enumerate((0.042, 0.072)):
            p_m1, _ = hit(np.array([sx * 0.45, -0.05, wz_s - 0.022 - drop * 0.85]), (-sx, 0, 0))
            p_m2, _ = hit(np.array([sx * 0.45, 0.04, wz_s - 0.022 - drop]), (-sx, 0, 0))
            pts_ch = curve([p_fr, p_m1 + np.array([sx * 0.012, 0, 0]), p_m2 + np.array([sx * 0.012, 0, 0]), p_bk], 16)
            for k_c in range(len(pts_ch) - 1):
                mid = 0.5 * (pts_ch[k_c] + pts_ch[k_c + 1])
                mid, _ = snap(mid, 0.010)
                t_dir = pts_ch[k_c + 1] - pts_ch[k_c]
                torus(acc, mid, t_dir, 0.0052, 0.0017, T["silver"], skinw(mid), RECT["silver"], n=8, k=4)

    # Flowing double-ribbon coral-to-peach silk sash tied at left hip (+X)
    p_knot, n_knot = hit(np.array([0.45, -0.02, wz_s + 0.004]), (-1, 0, 0))
    ball(acc, p_knot + np.array([0.014, 0, 0]), 0.018, T["sash"], skinw(p_knot), RECT["sash"], n=10, m=6, sc=(0.8, 1.1, 1.0))

    def sash_w(t):
        if t < 0.35:
            u = t / 0.35
            return B(pelvis=1.0 - 0.5 * u, sash_1=0.5 * u)
        if t < 0.70:
            u = (t - 0.35) / 0.35
            return B(sash_1=1.0 - u, sash_2=u)
        u = (t - 0.70) / 0.30
        return B(sash_2=1.0 - u, sash_3=u)

    for rib_i, (y_off, L_rib, w_rib, sw) in enumerate(((-0.010, 0.36, 0.032, 0.018), (0.014, 0.28, 0.026, -0.015))):
        rib_ctrl = [
            p_knot + np.array([0.014, y_off, -0.005]),
            p_knot + np.array([0.036, y_off + sw * 0.5, -L_rib * 0.34]),
            p_knot + np.array([0.052, y_off - sw * 0.4, -L_rib * 0.68]),
            p_knot + np.array([0.042, y_off + sw * 0.6, -L_rib]),
        ]
        C_rib = curve(rib_ctrl, 12)
        rows_r = []
        ws_r = []
        for k_r, pt in enumerate(C_rib):
            t = k_r / (len(C_rib) - 1)
            d = C_rib[min(k_r + 1, len(C_rib) - 1)] - C_rib[max(k_r - 1, 0)]
            d /= max(np.linalg.norm(d), 1e-8)
            width = w_rib * (0.55 + 0.85 * math.sin(t * math.pi * 0.85)) * (1.0 - 0.65 * max(0.0, (t - 0.82) / 0.18))
            thick = 0.0032
            # Ribbon oriented roughly tangent to thigh (facing +/-X) with soft twist
            tw = 0.25 * math.sin(t * 4.5 + rib_i * 1.5)
            side_v = np.array([math.sin(tw), math.cos(tw), 0.0])
            out_v = np.array([math.cos(tw), -math.sin(tw), 0.0])
            rows_r.append([
                pt - side_v * width + out_v * thick,
                pt + side_v * width + out_v * thick,
                pt + side_v * width - out_v * thick,
                pt - side_v * width - out_v * thick,
            ])
            ws_r.append(sash_w(t))
        grid(acc, rows_r, T["sash"], np.array(ws_r), RECT["sash"], close=True, cap1=True)

    # ================================================================= 6. ORGANIC LIVING-PATRICK STARFISH TAIL + CUTOUT TRIM
    # Pink trim ring cleanly framing the circular back cutout in the shorts
    t_root = TAIL_PTS[0]
    cut_ring_c = np.array([0.0, t_root[1] + 0.020, t_root[2]])
    torus(acc, cut_ring_c, (0, 1, -0.15), 0.045, 0.0055, T["coral"], B(pelvis=1.0), RECT["coral"], n=22, k=5)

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
        # Ensure b_ points generally upward/dorsal (+Z/+Y)
        if b_[2] < 0:
            b_ = -b_
            a_ = -a_
        # Organic tapering starfish arm radius
        r_x = 0.040 * max(0.24, (1.0 - 0.78 * t ** 1.1))
        r_z = r_x * 0.90
        ring = []
        for j in range(16):
            th = 2 * math.pi * j / 16
            # Slightly flattened underside for the sucker rows, fuller dorsal ridge
            sx_ = math.cos(th)
            sz_ = math.sin(th)
            if sz_ < 0:
                sz_ *= 0.76
            ring.append(pt + a_ * (sx_ * r_x) + b_ * (sz_ * r_z))
        rows_t.append(ring)
        ws_t.append(tail_w(t))
    grid(acc, rows_t, T["starfish"], np.array(ws_t), RECT["starfish"], cap0=True, cap1=True)

    # Raised bright yellow living-Patrick star bumps on dorsal/sides + double row of underside suckers!
    for k_i in range(3, len(C_tail) - 1, 2):
        t = k_i / (len(C_tail) - 1)
        pt = C_tail[k_i]
        d = C_tail[min(k_i + 1, len(C_tail) - 1)] - C_tail[max(k_i - 1, 0)]
        a_, b_, _ = frame(d, up=(0, 0, 1))
        if b_[2] < 0:
            b_ = -b_
            a_ = -a_
        r_x = 0.040 * max(0.24, (1.0 - 0.78 * t ** 1.1))
        r_z = r_x * 0.90
        tw_ = tail_w(t)
        # Dorsal yellow star spot
        ball(acc, pt + b_ * (r_z * 0.92), 0.0052 * (1.1 - 0.5 * t), T["spot"], tw_, RECT["spot"], n=7, m=4)
        # Alternating side yellow spots
        for sg in (-1, 1):
            if (k_i + (1 if sg > 0 else 0)) % 4 < 2:
                ball(acc, pt + a_ * (sg * r_x * 0.88) + b_ * (r_z * 0.25), 0.0040 * (1.1 - 0.45 * t), T["spot"], tw_, RECT["spot"], n=6, m=4)
        # Underside double row of pale pink/cream starfish sucker cups (matching v5!)
        for sg in (-1, 1):
            sc_p = pt + a_ * (sg * r_x * 0.38) - b_ * (r_z * 0.74)
            ball(acc, sc_p, 0.0054 * (1.15 - 0.55 * t), T["sucker"], tw_, RECT["sucker"], n=7, m=4, sc=(1.0, 1.0, 0.65))

    # ================================================================= 7. SILVER 4-POINT STAR EARRINGS + LOWER-LIP RING + MANICURED NAILS
    for s, sx in (("l", 1), ("r", -1)):
        e = HEAD["earring_" + s]
        ew = B(**{"earring_" + s: 1.0})
        torus(acc, e + np.array([0, 0, -0.004]), (0, -1, 0), 0.0045, 0.0012, T["silver"], ew, RECT["silver"], n=10, k=4)
        star_medal(acc, e + np.array([0, 0, -0.022]), (0, -1, 0), (0, 0, 1), 0.015, 0.0042, 0.0038, 4, T["silver"], ew, RECT["silver"])

    # Living Patrick silver lower-lip ring (raycast directly onto center lower lip!)
    p_lip, n_lip = hit(cz((0.0, EYE_Y - 0.25, MOUTH_Z - 0.011)), (0, 1, 0))
    torus(acc, p_lip + n_lip * 0.0030, (1, 0, 0), 0.0055, 0.0013, T["silver"], hw, RECT["silver"], n=12, k=4)

    # Glossy hot-pink manicured fingernails on all 10 MakeHuman fingers (matching v5!)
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
                c_n = tip - d * 0.003 + d * (0.011 * t_n) + b_ * (0.0042 + z_k)
                nl_rows.append([
                    c_n - a_ * (nw * w_k),
                    c_n + b_ * 0.0014,
                    c_n + a_ * (nw * w_k),
                    c_n - b_ * 0.0008,
                ])
            grid(acc, nl_rows, T["nail"], fw, RECT["nail"], close=True, cap0=True, cap1=True)

    # ================================================================= 8. SLEEK WHITE LACE-UP PLATFORM BOOTS WITH TRANSLUCENT PINK BLOCK HEELS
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
        n_s = 28
        out = []
        for i in range(n_s):
            t = 2 * math.pi * i / n_s
            yy = math.cos(t)
            y = (0.070 if yy > 0 else 0.175) * np.sign(yy) * abs(yy) ** 0.85
            x = math.sin(t)
            x = np.sign(x) * abs(x) ** 0.72 * cy(y)
            out.append((x, y))

        # (a) Chunky translucent hot-pink platform sole + recessed arch + distinct tall block heel (matching v5!)
        def sole_z(y, z_lvl):
            # Arch cutout underneath between heel (y > 0.008) and forefoot platform (y < -0.042)
            arch = float(ss(0.012, -0.006, y)) * float(ss(-0.052, -0.028, y))
            toe_lift = 0.012 * float(ss(-0.11, -0.175, y))
            return z_lvl + toe_lift + (0.046 * arch if z_lvl < 0.048 else 0.0)

        def s_ring(k, z_lvl):
            return [pl(x * k, y * k, sole_z(y, z_lvl)) for x, y in out]

        sole_rows = [
            s_ring(0.92, 0.000),
            s_ring(1.00, 0.006),
            s_ring(1.03, 0.022),
            s_ring(1.02, 0.046),
            s_ring(1.00, SOLE - 0.018),
            s_ring(0.98, SOLE + 0.002),
            s_ring(0.88, SOLE + 0.003),
        ]
        grid(acc, sole_rows, T["boot_pink"], wfoot, RECT["boot_pink"], cap0=True, uoff=(0, 1))

        # (b) Sleek fitted white lace-up ankle-boot upper lofted cleanly to mid-shin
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
            # Snug sleek glam boot shaft following the shin axis cleanly
            r = 0.046 + 0.006 * float(ss(SOLE + 0.08, z_top_boot, z))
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
        # Collar lip tucked neatly inward
        tp = rows_b[-1]
        cc = np.mean(tp, 0)
        rows_b.append([cc + (q - cc) * 0.90 + np.array([0, 0, 0.002]) for q in tp])
        ws_b.append(ws_b[-1])
        rows_b.append([cc + (q - cc) * 0.82 - np.array([0, 0, 0.020]) for q in tp])
        ws_b.append(ws_b[-1])
        grid(acc, rows_b, T["boot_white"], np.array(ws_b), RECT["boot_white"], flip=True)

        ub = BVHTree.FromPolygons(
            [tuple(q) for r in rows_b for q in r],
            [(i * n_u + j, i * n_u + (j + 1) % n_u, (i + 1) * n_u + (j + 1) % n_u, (i + 1) * n_u + j) for i in range(len(rows_b) - 1) for j in range(n_u)],
        )

        # (c) Crisscrossing lime-green/cyan front laces + metallic silver eyelets (raycast flush onto boot vamp!)
        lace_zs = np.linspace(SOLE + 0.055, z_top_boot - 0.015, 6)
        eyelet_pts = []
        for iz, zz in enumerate(lace_zs):
            pair = []
            for side_e in (-1, 1):
                an = side_e * 0.34 + ot * 0.4
                dr = np.array([math.sin(an), -math.cos(an), 0.12 if iz == 0 else 0.0])
                dr /= np.linalg.norm(dr)
                q0_ = np.array([ax_, fj[1], zz])
                h_, n_, _, _ = ub.ray_cast(Vector(q0_ + dr * 0.25), Vector(-dr))
                if h_ is None:
                    h_, n_, _, _ = ub.find_nearest(Vector(q0_ + dr * 0.05))
                hp = np.array(h_) + np.array(n_) * 0.0025
                pair.append(hp)
                torus(acc, hp, np.array(n_), 0.0038, 0.0012, T["silver"], wc(zz), RECT["silver"], n=8, k=4)
            eyelet_pts.append(pair)

        # Crisscross lace cords between eyelet rows
        for iz in range(len(eyelet_pts) - 1):
            for (pA, pB) in ((eyelet_pts[iz][0], eyelet_pts[iz + 1][1]), (eyelet_pts[iz][1], eyelet_pts[iz + 1][0])):
                lc = curve([pA, 0.5 * (pA + pB) + np.array([0, -0.004, 0]), pB], 5)
                rows_l = []
                for k_l, qpt in enumerate(lc):
                    d_l = lc[min(k_l + 1, len(lc) - 1)] - lc[max(k_l - 1, 0)]
                    a_, b_, _ = frame(d_l, up=(0, 0, 1))
                    h_, n_, _, _ = ub.find_nearest(Vector(qpt))
                    qp = np.array(h_) + np.array(n_) * 0.0038
                    rows_l.append([qp + (a_ * math.cos(th) + b_ * math.sin(th)) * 0.0024 for th in np.linspace(0, 2 * math.pi, 6, endpoint=False)])
                grid(acc, rows_l, T["boot_lace"], wc(lace_zs[iz]), RECT["boot_lace"], cap0=True, cap1=True)

        # Back heel pull-tab loop in lime/cyan accent
        h_b, n_b, _, _ = ub.ray_cast(Vector((ax_, fj[1] + 0.30, z_top_boot - 0.005)), Vector((0, -1, 0)))
        if h_b is not None:
            torus(acc, np.array(h_b) + np.array([0, 0.004, 0.006]), (1, 0, 0), 0.011, 0.0030, T["boot_lace"], wc(z_top_boot), RECT["boot_lace"], n=10, k=4)

    # ================================================================= 9. GLAM WINGED LASHES (MakeHuman lash strips)
    lsel = np.isin(G, ["helper-l-eyelashes-1", "helper-r-eyelashes-1", "helper-l-eyelashes-2", "helper-r-eyelashes-2"])
    lf = F[lsel]
    lu = mhuv(c, lsel)
    ids = np.unique(lf)
    inv = {i: k for k, i in enumerate(ids)}
    LV = S[ids].copy()
    up2 = np.isin(ids, np.unique(F[np.isin(G, ["helper-l-eyelashes-2", "helper-r-eyelashes-2"])]))
    for i in range(len(LV)):
        co, n, _, dd = bvh.find_nearest(Vector(LV[i]))
        k = 1.65 if up2[i] else 1.05
        co = np.array(co)
        LV[i] = co + (LV[i] - co) * k + (np.array([np.sign(LV[i][0]) * 0.35, 0, 0.35]) * dd * 0.85 if up2[i] else 0)
    lash = c["make"](
        "Lashes", LV, [[inv[i] for i in f] for f in lf], list(lu), [T["lash"]] * len(lf),
        S0[ids], np.tile(B(head=1), (len(ids), 1)), {k: d[ids] for k, d in c["face_d"].items()},
    )

    o1 = c["make"]("Hair", hair.v, hair.f, hair.u, hair.t, hair.v, np.array(hair.w))
    o2 = c["make"]("Acc", acc.v, acc.f, acc.u, acc.t, acc.v, np.array(acc.w))
    o3 = c["make"]("Sheer", sheer.v, sheer.f, sheer.u, sheer.t, sheer.v, np.array(sheer.w))
    return [o1, o2, o3, lash]

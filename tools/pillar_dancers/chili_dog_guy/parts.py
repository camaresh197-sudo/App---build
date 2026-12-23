"""High-detail 3D parts for Wacky Chili Dog Guy (~100k tri hero build) matching the 2D concept art 1:1
(STRICTLY NO side pocket gun — keeps chest pocket chili-dog mini-pistol & endless chili dogs!):
- 78 layered tousled chestnut-brown spiky hair locks (front quiff weighted to hair_front)
- Open thigh-length thin shaggy brown fur coat (smooth BVH-draped torso + sleeves + flowing coat_l/r/b tails,
  notched furry lapels, 220+ layered sculpted shaggy fur tufts, 3 wooden buttons, chest & hip pockets)
- Giant loaded chili dog held in right hand (bun, frankfurter, 42 sculpted chili lumps + drips, 24 cheese strands, mustard zigzag)
- Second loaded chili dog peeking from right front coat pocket (ZERO side pocket gun!)
- Tiny chili-dog-colored mini-pistol tucked into left chest coat pocket
- 3x Chest Phone Pouches on diagonal black crossbody harness + back pouch (Phone 1 cracked, Phone 2 glowing UI, Phone 3 sticker triple-cam)
- "PRETENDO BITCH 2" tan canvas fanny pack on left hip + Pretendo Bitch 2 handheld console (Blue/Red Joy-Cons, sticks, buttons, blue lanyard)
- Beat-up olive-brown canvas sneakers: closed right shoe, BIG RIPPED OPEN TOE HOLE on left shoe exposing all 5 bare MakeHuman toes!"""
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# Coat atlas UV rectangles (dedicated 2048px fur coat PBR atlas)
COAT_RECT = dict(
    fur_coat=(0.00, 0.54, 0.00, 1.00),
    fur_tuft=(0.55, 0.99, 0.25, 1.00),
    coat_btn=(0.55, 0.99, 0.00, 0.24),
)

# Acc atlas UV rectangles (dedicated 2048px props & sneakers PBR atlas, v up — zero overlaps)
RECT = dict(
    bun=(0.00, 0.22, 0.78, 0.99),
    sausage=(0.23, 0.40, 0.78, 0.99),
    chili=(0.41, 0.62, 0.78, 0.99),
    cheese=(0.63, 0.80, 0.88, 0.99),
    mustard=(0.63, 0.80, 0.78, 0.87),
    pistol_grip=(0.81, 0.99, 0.88, 0.99),
    pistol_chili=(0.81, 0.99, 0.78, 0.87),
    pistol_metal=(0.81, 0.99, 0.67, 0.77),
    phone_cracked=(0.00, 0.26, 0.44, 0.77),
    phone_glow=(0.27, 0.53, 0.44, 0.77),
    phone_stickers=(0.54, 0.80, 0.44, 0.77),
    phone_case=(0.81, 0.99, 0.55, 0.66),
    harness=(0.81, 0.99, 0.44, 0.54),
    fanny_front=(0.00, 0.36, 0.22, 0.43),
    fanny_tan=(0.37, 0.64, 0.22, 0.43),
    zipper=(0.65, 0.76, 0.33, 0.43),
    metal=(0.65, 0.76, 0.22, 0.32),
    console_body=(0.77, 0.99, 0.33, 0.43),
    console_screen=(0.77, 0.99, 0.22, 0.32),
    joycon_blue=(0.00, 0.16, 0.01, 0.21),
    joycon_red=(0.17, 0.33, 0.01, 0.21),
    lanyard=(0.34, 0.46, 0.01, 0.21),
    shoe_canvas=(0.47, 0.72, 0.01, 0.21),
    shoe_sole=(0.73, 0.86, 0.01, 0.21),
    shoe_toe=(0.87, 0.99, 0.11, 0.21),
    lace=(0.87, 0.99, 0.01, 0.10),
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
    e = 0.003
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


def ball(p, c, r, tag, w, rect, n=12, m=7, sc=(1, 1, 1), ax=None, up=(0, 0, 1)):
    c = np.asarray(c, float)
    if ax is not None:
        a, b, d = frame(ax, up)
    else:
        a, b, d = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])
    rows = [
        [
            c + (a * math.sin(t) * math.cos(q) * sc[0] + b * math.sin(t) * math.sin(q) * sc[1] - d * math.cos(t) * sc[2]) * r
            for q in np.linspace(0, 2 * math.pi, n, endpoint=False)
        ]
        for t in np.linspace(0.18, math.pi - 0.18, m)
    ]
    grid(p, rows, tag, w, rect, cap0=True, cap1=True)


def rbox(p, c, ax, size, tag, w, rect, up=(0, 0, 1), bevel=0.22):
    """Beveled smooth rounded 3D box (much nicer silhouettes than hard cubes!)."""
    a, b, d = frame(ax, up)
    sa, sb, sd = size
    c = np.asarray(c, float)
    # 8-point rounded rectangle ring
    ring_2d = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        for t in (0.0, 1.0):
            dx = sx * (sa * (1.0 - bevel) if (t == 0 and sx * sy > 0 or t == 1 and sx * sy < 0) else sa)
            dy = sy * (sb * (1.0 - bevel) if (t == 1 and sx * sy > 0 or t == 0 and sx * sy < 0) else sb)
            ring_2d.append((dx, dy))
    # Sort counter-clockwise
    ring_2d.sort(key=lambda q: math.atan2(q[1], q[0]))
    zs = [(-sd, 1.0 - bevel * 0.6), (-sd * (1.0 - bevel * 0.5), 1.0), (sd * (1.0 - bevel * 0.5), 1.0), (sd, 1.0 - bevel * 0.6)]
    rows = [[c + a * (rx * sc) + b * (ry * sc) + d * zz for rx, ry in ring_2d] for zz, sc in zs]
    grid(p, rows, tag, w, rect, close=True, cap0=True, cap1=True)


def plane_card(p, c, right, up_v, hw, hh, tag, w, rect):
    """Flat quad mapped 0..1 cleanly to rect (ideal for phone screens & printed fanny pack front!)."""
    c = np.asarray(c, float)
    r, u = np.asarray(right, float), np.asarray(up_v, float)
    rows = [
        [c - r * hw - u * hh, c + r * hw - u * hh],
        [c - r * hw + u * hh, c + r * hw + u * hh],
    ]
    grid(p, rows, tag, w, rect, close=False)


def cyl(p, p0, p1, r0, r1, tag, w, rect, k=14, cap0=True, cap1=True):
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


def tube(p, pts, r0, r1, tag, wf, rect, k=8, cap0=True, cap1=True, segs=None):
    C = curve(pts, segs if segs else max(8, len(pts) * 2))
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


def lock(p, pts, width, thick, tag, wf, rect, n=11, k=6, out=None, tip=0.05):
    C = curve(pts, n)
    rows = []
    ws = []
    for i, c in enumerate(C):
        t = i / (n - 1)
        d = C[min(i + 1, n - 1)] - C[max(i - 1, 0)]
        d /= max(np.linalg.norm(d), 1e-8)
        o = np.asarray(out(c), float) if callable(out) else np.asarray(out, float)
        o -= d * np.dot(o, d)
        o /= max(np.linalg.norm(o), 1e-6)
        a = np.cross(d, o)
        prof = (0.85 + 0.30 * t if t < 0.25 else 1.0) * (1.0 if t < 0.30 else max(tip, 1.0 - ((t - 0.30) / 0.70) ** 1.15))
        rows.append([c + a * math.cos(q) * width * prof + o * math.sin(q) * thick * prof for q in np.linspace(0, 2 * math.pi, k, endpoint=False)])
        ws.append(wf(c, t))
    grid(p, rows, tag, np.array(ws), rect, cap1=True, flip=True)


def add_chili_dog(acc, center, axis_len, axis_up, scale, w, T, seed=11):
    """Build a super-detailed sculpted loaded chili dog (split toasted bun, frankfurter, chunky chili + drips, shredded cheese, wavy mustard!)."""
    rng = np.random.default_rng(seed)
    u_l = np.asarray(axis_len, float)
    u_l /= np.linalg.norm(u_l)
    u_u = np.asarray(axis_up, float)
    u_u -= u_l * np.dot(u_u, u_l)
    u_u /= np.linalg.norm(u_u)
    u_s = np.cross(u_u, u_l)
    u_s /= np.linalg.norm(u_s)
    c0 = np.asarray(center, float)

    def pt(sl, su, ss_):
        return c0 + u_l * (sl * scale) + u_u * (su * scale) + u_s * (ss_ * scale)

    # 1. Soft split toasted bun (2 curved puffy bread lobes cradling the frankfurter!)
    for sg in (-1.0, 1.0):
        b_rows = []
        for t in np.linspace(-1.0, 1.0, 14):
            end_tap = math.sqrt(max(0.08, 1.0 - (t * 0.96) ** 2))
            sl = t * 0.092
            ring = []
            for th in np.linspace(0, 2 * math.pi, 14, endpoint=False):
                # Puffy D-shaped bun lobe profile
                rs = (0.018 * math.cos(th) + sg * 0.019) * (0.65 + 0.35 * end_tap)
                ru = (0.024 * math.sin(th) - 0.008) * (0.55 + 0.45 * end_tap)
                ring.append(pt(sl, ru, rs))
            b_rows.append(ring)
        grid(acc, b_rows, T["bun"], w, RECT["bun"], cap0=True, cap1=True)

    # 2. Plump curved glossy red-brown frankfurter sticking out past both ends of the bun!
    dog_pts = [pt(t * 0.112, 0.008 + 0.006 * (1.0 - t * t), 0.0) for t in np.linspace(-1.0, 1.0, 14)]
    tube(acc, dog_pts, 0.0155 * scale, 0.0155 * scale, T["sausage"], lambda a, b: w, RECT["sausage"], k=14, segs=18)
    for end_t in (-1.0, 1.0):
        ball(acc, pt(end_t * 0.112, 0.008, 0.0), 0.0152 * scale, T["sausage"], w, RECT["sausage"], n=12, m=6, ax=u_l, up=u_u)

    # 3. Sculpted chunky lumpy chili-con-carne mound along the top + dripping chili drop!
    n_lumps = 38 if scale >= 0.85 else 22
    for i in range(n_lumps):
        sl = rng.uniform(-0.085, 0.085)
        ss_ = rng.uniform(-0.016, 0.016)
        su = 0.022 + 0.010 * (1.0 - (sl / 0.095) ** 2) + rng.uniform(-0.004, 0.007)
        rad = rng.uniform(0.0075, 0.0135) * scale
        sc = (rng.uniform(0.85, 1.3), rng.uniform(0.85, 1.3), rng.uniform(0.65, 1.05))
        ball(acc, pt(sl, su, ss_), rad, T["chili"], w, RECT["chili"], n=8, m=5, sc=sc)
    # Dripping chili tear falling off front-side bun rim (iconic detail from concept art!)
    if scale >= 0.85:
        drip_pts = [pt(0.068, 0.018, -0.024), pt(0.072, -0.004, -0.032), pt(0.074, -0.030, -0.035)]
        tube(acc, drip_pts, 0.0055 * scale, 0.0022 * scale, T["chili"], lambda a, b: w, RECT["chili"], k=6, segs=8)
        ball(acc, pt(0.074, -0.038, -0.036), 0.0052 * scale, T["chili"], w, RECT["chili"], n=8, m=5, sc=(0.8, 0.8, 1.35))

    # 4. Sculpted shredded cheddar cheese strands crisscrossing the chili!
    n_ch = 22 if scale >= 0.85 else 12
    for i in range(n_ch):
        sl = rng.uniform(-0.076, 0.076)
        ang_c = rng.uniform(-0.9, 0.9)
        L_c = rng.uniform(0.014, 0.024)
        p_a = pt(sl - math.cos(ang_c) * L_c * 0.5, 0.032, -math.sin(ang_c) * L_c * 0.5)
        p_m = pt(sl, 0.036, 0.0)
        p_b = pt(sl + math.cos(ang_c) * L_c * 0.5, 0.032, math.sin(ang_c) * L_c * 0.5)
        tube(acc, [p_a, p_m, p_b], 0.0020 * scale, 0.0018 * scale, T["cheese"], lambda a, b: w, RECT["cheese"], k=5, segs=5)

    # 5. Continuous wavy yellow mustard zigzag ribbon piped across the top!
    m_pts = [
        pt(t * 0.084, 0.036 + 0.003 * (1.0 - t * t), 0.011 * math.sin(t * 6.0 * math.pi))
        for t in np.linspace(-1.0, 1.0, 26)
    ]
    tube(acc, m_pts, 0.0026 * scale, 0.0026 * scale, T["mustard"], lambda a, b: w, RECT["mustard"], k=6, segs=32)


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
    SH_L0, SH_R0, ELB_L0, ELB_R0, HND_L0, HND_R0 = [c[k] for k in ("SH_L0", "SH_R0", "ELB_L0", "ELB_R0", "HND_L0", "HND_R0")]
    DOG_PALM, PKT_DOG_P, PISTOL_P, PHONES_P, FANNY_P, CONS_P, LAN_P = [
        c[k] for k in ("DOG_PALM", "PKT_DOG_P", "PISTOL_P", "PHONES_P", "FANNY_P", "CONS_P", "LAN_P")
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
    sk_tag = np.zeros(len(sk.data.polygons), int)
    sk.data.attributes["tag"].data.foreach_get("value", sk_tag)
    sk_w = np.zeros((len(sk.data.vertices), nb))
    for i, v in enumerate(sk.data.vertices):
        for g in v.groups:
            if g.group < nb:
                sk_w[i, g.group] = g.weight

    # Torso BVH strictly excluding arm/hand/finger vertices so coat & straps drape smoothly without arm ridges!
    arm_prefixes = ("upperarm", "lowerarm", "forearm", "hand", "thumb", "index", "middle", "ring", "pinky")
    arm_cols = [BI[n] for n in BI if n.startswith(arm_prefixes)]
    v_arm = sk_w[:, arm_cols].sum(axis=1) > 0.30
    SH_L = HEAD["upperarm_l"]
    SH_Z_S = float(SH_L[2])
    SH_X_S = abs(float(SH_L[0]))
    SH_Y_S = float(SH_L[1])
    PELV_S = HEAD["pelvis"]
    WAIST_Z_S = float(cz((0, 0, WAIST_Z0))[2])
    COAT_BOT_Z = float(PELV_S[2] - 0.255)

    sk_f_torso = [f for f in sk_f if not any(v_arm[vi] or abs(sk_v[vi][0]) > SH_X_S * 1.05 for vi in f)]
    bvh_torso = BVHTree.FromPolygons(sk_v, sk_f_torso)
    bvh_full = BVHTree.FromPolygons(sk_v, sk_f)

    def skinw_torso(pt):
        co, _, fi, _ = bvh_torso.find_nearest(Vector(pt))
        if fi is None:
            return B(spine_02=1)
        ws = np.mean([sk_w[vi] for vi in sk_f_torso[fi]], axis=0)
        s = ws.sum()
        return ws / s if s > 1e-6 else B(spine_02=1)

    def coat_w(pt):
        """Smooth coat skinning: upper torso follows spine/chest, lower coat skirt blends onto coat_l/r/b_1/2 chains!"""
        z = float(pt[2])
        if z >= PELV_S[2] + 0.02:
            return skinw_torso(pt)
        t_skirt = float(ss(PELV_S[2] + 0.02, COAT_BOT_Z, z))
        base_w = skinw_torso(pt)
        x, y = float(pt[0]), float(pt[1])
        # Blend skirt onto left/right/back 2-joint coat tail chains!
        w_l = float(ss(-0.04, 0.12, x) * ss(0.10, -0.04, y - SH_Y_S))
        w_r = float(ss(0.04, -0.12, x) * ss(0.10, -0.04, y - SH_Y_S))
        w_b = max(0.05, float(ss(-0.04, 0.10, y - SH_Y_S)))
        sw = w_l + w_r + w_b
        w_l, w_r, w_b = w_l / sw, w_r / sw, w_b / sw
        t2 = float(ss(0.35, 0.95, t_skirt))
        tail_w = (
            B(coat_l_1=w_l * (1 - t2), coat_l_2=w_l * t2,
              coat_r_1=w_r * (1 - t2), coat_r_2=w_r * t2,
              coat_b_1=w_b * (1 - t2), coat_b_2=w_b * t2)
        )
        out = base_w * (1.0 - t_skirt * 0.85) + tail_w * (t_skirt * 0.85)
        return out / max(out.sum(), 1e-6)

    def hit_torso(orig, d):
        h, n, _, _ = bvh_torso.ray_cast(Vector(orig), Vector(d))
        if h is None:
            h, n, _, _ = bvh_torso.find_nearest(Vector(orig))
        return np.array(h, float), np.array(n, float)

    hair = P(nb)
    coat = P(nb)
    acc = P(nb)
    glass = P(nb)
    hw = B(head=1.0)
    Cc = cz((0.0, HEAD_CY0, EYE_Z + 0.025))

    def on_skull(p, lift):
        d = np.asarray(p, float) - Cc
        d /= max(np.linalg.norm(d), 1e-8)
        h, _, _, _ = bvh_full.ray_cast(Vector(Cc + d * 0.45), Vector(-d))
        if h is None:
            h, _, _, _ = bvh_full.find_nearest(Vector(p))
        return np.array(h, float) + d * lift

    # ================================================================= 1. FULL SCULPTED 360-DEGREE TOUSLED MESSY HAIR (RECESSED SHADOW CAP + 148 CHUNKY LAYERED LOCKS!)
    x0_h, x1_h, y0_h, y1_h = HAIR
    cw_h = (x1_h - x0_h) / 4.0
    hrect = lambda idx: (x0_h + cw_h * (idx % 4), x0_h + cw_h * ((idx % 4) + 1), y0_h, y1_h)

    # (0) Tightly recessed dark under-cap (only 5-8mm off skull so it acts purely as deep root shadow, NEVER shows as a smooth helmet!)
    cap_rows = []
    cap_ws = []
    n_ca_h = 30
    n_cr_h = 9
    for ir in range(n_cr_h):
        tv = ir / (n_cr_h - 1)
        ring = []
        rw = []
        for ia in range(n_ca_h):
            ang = math.pi + 2.0 * math.pi * ia / n_ca_h
            sa, ca = math.sin(ang), math.cos(ang)
            front_w = float(ss(-0.2, 0.85, ca))
            back_w = float(ss(0.1, -0.85, ca))
            ang_w = ((ang + math.pi) % (2.0 * math.pi)) - math.pi
            ear_notch = math.exp(-((abs(ang_w) - 1.55) / 0.34) ** 2)
            z_edge = (EYE_Z + 0.058) * front_w + (EYE_Z - 0.068) * back_w + (EYE_Z - 0.010) * (1.0 - front_w - back_w)
            z_edge += 0.032 * ear_notch
            zz = z_edge * (1.0 - tv) + (HEAD_TOP + 0.004) * tv
            rad_xy = max(0.012, math.sqrt(max(0.0, 1.0 - (tv * 0.96) ** 2)))
            probe = cz((sa * 0.092 * rad_xy, HEAD_CY0 - ca * 0.102 * rad_xy, zz))
            thick_c = -0.002 if ir == 0 else (0.005 + 0.003 * math.sin(tv * math.pi))
            pt = on_skull(probe, thick_c)
            if ir == n_cr_h - 1:
                pt = on_skull(cz((0.0, HEAD_CY0 + 0.008, HEAD_TOP + 0.006)), 0.007)
            ring.append(pt)
            rw.append(hw)
        cap_rows.append(ring)
        cap_ws.append(rw)
    grid(hair, cap_rows, T["hair"], np.array([w_ for rw in cap_ws for w_ in rw]), hrect(0), close=True, cap1=True, uoff=(0.25, 0.75))

    rng_h = np.random.default_rng(119)

    # (a) Playful wispy swept forehead bangs (20 overlapping tapered fringe locks parting loosely near center-left!)
    for i in range(20):
        u = i / 19.0
        ang = (u - 0.5) * 1.75
        sa, ca = math.sin(ang), math.cos(ang)
        p0 = on_skull(cz((sa * 0.072, HEAD_CY0 - ca * 0.068, EYE_Z + 0.094 + rng_h.uniform(-0.004, 0.006))), 0.011)
        # Casual tousled part near u=0.35: left locks sweep left-down, right locks sweep right-down!
        part_s = 1.0 if u >= 0.35 else -1.0
        sw_x = part_s * (0.018 + 0.014 * abs(u - 0.35)) + rng_h.uniform(-0.008, 0.008)
        drop_z = -0.044 - 0.014 * (1.0 - abs(u - 0.45)) + rng_h.uniform(-0.007, 0.006)
        q = [
            p0 - np.array([0, 0, -0.004]),
            on_skull(p0 + np.array([sw_x * 0.4, -0.024 * ca, drop_z * 0.35]), 0.016),
            on_skull(p0 + np.array([sw_x * 0.9, -0.032 * ca, drop_z * 0.76]), 0.014),
            p0 + np.array([sw_x * 1.25 + sa * 0.016, -0.036 * ca, drop_z * 1.06]),
        ]
        w_hf = lambda c_, t_: B(head=max(0.35, 1.0 - t_ * 0.65), hair_front=min(0.65, t_ * 0.65))
        lock(hair, q, 0.016, 0.0062, T["hair"], w_hf, hrect(i), n=9, k=6, out=lambda q_: q_ - Cc, tip=0.04)

    # (b) FULL-WIDTH iconic concept-art spiky tousled crown (28 chunky asymmetrical clumps across ENTIRE head width!)
    for i in range(28):
        u = i / 27.0
        tier_q = i % 3
        ang = (u - 0.50) * 2.35  # full width temple-to-temple (NOT a narrow central ridge!)
        sa, ca = math.sin(ang), math.cos(ang)
        z_base = EYE_Z + 0.072 + 0.014 * tier_q
        p0 = on_skull(cz((sa * 0.078, HEAD_CY0 - ca * (0.068 - 0.036 * tier_q), z_base)), 0.009)
        # Signature dynamic wind-tousled jagged crown: larger bold spiky clumps sweeping UP-LEFT (-X viewer-left) & UP-RIGHT!
        sweep_x = sa * 0.044 + (0.022 * (0.45 - u)) + rng_h.uniform(-0.014, 0.014)
        lift_z = 0.026 + 0.030 * math.exp(-((u - 0.32) / 0.42) ** 2) + 0.016 * math.exp(-((u - 0.74) / 0.25) ** 2) + rng_h.uniform(-0.008, 0.014)
        back_y = -0.018 * ca + 0.032 * tier_q + rng_h.uniform(-0.012, 0.014)
        q = [
            p0 - np.array([0, 0, 0.006]),
            p0 + np.array([sweep_x * 0.40, back_y * 0.38, lift_z * 0.56]),
            p0 + np.array([sweep_x * 0.85, back_y * 0.82, lift_z * 0.94]),
            p0 + np.array([sweep_x * 1.32, back_y * 1.18, lift_z * 1.02]),
        ]
        w_hf = lambda c_, t_: B(head=max(0.30, 1.0 - t_ * 0.70), hair_front=min(0.70, t_ * 0.70))
        lock(hair, q, 0.0185, 0.0075, T["hair"], w_hf, hrect(i + 1), n=10, k=6, out=lambda q_: q_ - Cc, tip=0.04)

    # (c) Dense 360-degree upper-crown, temple & upper-back overlapping shingle locks (44 wide locks COMPLETELY hiding the under-cap!)
    for i in range(44):
        u = i / 43.0
        row_t = i % 2
        ang = math.pi * (0.20 + 1.60 * u)  # right temple all the way around back to left temple
        sa, ca = math.sin(ang), math.cos(ang)
        z_start = HEAD_TOP - 0.006 - 0.024 * row_t + rng_h.uniform(-0.006, 0.006)
        r_start = 0.036 + 0.038 * row_t
        p0 = on_skull(cz((sa * r_start, HEAD_CY0 - ca * r_start, z_start)), 0.009)
        out_r = np.array([sa, -ca, 0.0])
        out_r /= max(np.linalg.norm(out_r), 1e-6)
        tang = np.array([ca, sa, 0.0])
        kick = rng_h.uniform(-0.015, 0.015)
        len_d = 0.095 + 0.025 * (1 - row_t) + rng_h.uniform(-0.010, 0.014)
        q = [
            p0,
            on_skull(p0 + out_r * 0.028 + np.array([0, 0, -len_d * 0.28]), 0.018),
            on_skull(p0 + out_r * 0.044 + tang * kick + np.array([0, 0, -len_d * 0.68]), 0.017),
            on_skull(p0 + out_r * 0.056 + tang * (kick * 1.5) + np.array([0, 0, -len_d]), 0.023),
        ]
        lock(hair, q, 0.022, 0.0085, T["hair"], lambda a, b: hw, hrect(i + 2), n=10, k=6, out=lambda q_: q_ - Cc, tip=0.05)

    # (d) Lower sideburn, over-ear & shaggy back-nape feathered layer (36 tapered tousled locks!)
    for i in range(36):
        u = i / 35.0
        ang = math.pi * (0.30 + 1.40 * u)
        sa, ca = math.sin(ang), math.cos(ang)
        p0 = on_skull(cz((sa * 0.076, HEAD_CY0 - ca * 0.078, EYE_Z + 0.016 + rng_h.uniform(-0.006, 0.008))), 0.010)
        out_r = np.array([sa, -ca, -0.15])
        out_r /= max(np.linalg.norm(out_r), 1e-6)
        kick = 0.012 * (1 if i % 2 == 0 else -1) + rng_h.uniform(-0.006, 0.006)
        tang = np.array([ca, sa, 0.0])
        q = [
            p0,
            on_skull(p0 + out_r * 0.016 + np.array([0, 0, -0.026]), 0.015),
            on_skull(p0 + out_r * 0.022 + tang * kick + np.array([0, 0, -0.058]), 0.016),
            p0 + out_r * 0.034 + tang * (kick * 1.4) + np.array([0, 0, -0.082]),
        ]
        lock(hair, q, 0.017, 0.0068, T["hair"], lambda a, b: hw, hrect(i + 3), n=8, k=6, out=lambda q_: q_ - Cc, tip=0.04)

    # (e) 20 Fine spiky silhouette flyaway tufts around crown & temples for crisp hand-drawn concept-art outline!
    for i in range(20):
        u = i / 19.0
        ang = (u - 0.5) * 2.8
        sa, ca = math.sin(ang), math.cos(ang)
        p0 = on_skull(cz((sa * 0.068, HEAD_CY0 - ca * 0.060, HEAD_TOP - 0.022 + rng_h.uniform(-0.010, 0.010))), 0.012)
        dir_f = np.array([sa * 0.042 + rng_h.uniform(-0.014, 0.014), -ca * 0.022 + rng_h.uniform(-0.010, 0.014), rng_h.uniform(0.018, 0.044)])
        q = [p0, p0 + dir_f * 0.45, p0 + dir_f * 0.90, p0 + dir_f * 1.25 + np.array([0, 0, -0.006])]
        lock(hair, q, 0.0095, 0.0042, T["hair"], lambda a, b: hw, hrect(i), n=7, k=5, out=lambda q_: q_ - Cc, tip=0.03)

    # ================================================================= 2. THIN SHAGGY BROWN FUR COAT (PLUSH WIDE NOTCHED LAPELS, SEAMLESS SHOULDERS, FINE SHAGGY FUR FRINGE!)
    n_ca = 56
    n_cz = 22
    # Slightly wider open front (0.45 rad) so maroon plaid flannel plackets + vintage graphic tee read clearly down center chest!
    c_angs = np.linspace(0.45, 2.0 * math.pi - 0.45, n_ca)
    raw_cr = np.zeros((n_cz, n_ca))
    cz_grid = np.zeros((n_cz, n_ca))

    for iz in range(n_cz):
        tv = iz / (n_cz - 1)
        for ia, a in enumerate(c_angs):
            d = np.array([math.sin(a), -math.cos(a), 0.0])
            side_w = abs(math.sin(a)) ** 1.25
            z_top = SH_Z_S + 0.056 + 0.014 * (1.0 - side_w)
            zz = COAT_BOT_Z * (1.0 - tv) + z_top * tv
            cz_grid[iz, ia] = zz
            z_probe = max(zz, PELV_S[2] - 0.05)
            h_, _ = hit_torso(np.array([0.0, SH_Y_S, z_probe]) + d * 0.55, -d)
            r_h = float(np.hypot(h_[0], h_[1] - SH_Y_S))
            rear_arm = float(ss(0.62, 0.90, tv)) * float(ss(0.15, -0.60, math.cos(a))) * side_w
            r_cap = (SH_X_S * 1.16) * side_w + 0.24 * (1.0 - side_w)
            r_min = (SH_X_S * 0.99 * side_w + 0.135 * (1.0 - side_w)) if tv > 0.66 else 0.138
            raw_cr[iz, ia] = min(max(r_h, r_min) + 0.016 * rear_arm, r_cap)

    sm_cr = raw_cr.copy()
    for _ in range(3):
        sm = sm_cr.copy()
        sm[:, 1:-1] = 0.25 * sm_cr[:, :-2] + 0.50 * sm_cr[:, 1:-1] + 0.25 * sm_cr[:, 2:]
        sm_cr = np.maximum(sm_cr, sm)

    coat_rows = []
    coat_ws = []
    for iz in range(n_cz):
        tv = iz / (n_cz - 1)
        ring = []
        rw = []
        for ia, a in enumerate(c_angs):
            zz = cz_grid[iz, ia]
            if iz == 0:
                zz -= 0.007 * (0.5 + 0.5 * math.sin(a * 19.0 + 0.6 * math.cos(a * 11.0)))
            flare_hem = 0.034 * (1.0 - tv) ** 1.35
            shag_wob = 0.004 * math.sin(a * 15.0 + tv * 14.0)
            r_cur = sm_cr[iz, ia] + 0.021 + flare_hem + shag_wob
            pt = np.array([math.sin(a) * r_cur, SH_Y_S - math.cos(a) * r_cur, zz])
            ring.append(pt)
            rw.append(coat_w(pt))
        coat_rows.append(ring)
        coat_ws.append(rw)

    # Smooth sloping shoulder yoke closing cleanly over traps to neck collar base
    n_yk = 4
    c_edge = coat_rows[-1]
    neck_r = []
    for a in c_angs:
        zn = SH_Z_S + 0.088 - 0.034 * max(0.0, math.cos(a))
        neck_r.append(np.array([math.sin(a) * 0.088, SH_Y_S - math.cos(a) * 0.090, zn]))
    for iy in range(1, n_yk + 1):
        ty = iy / n_yk
        ring, rw = [], []
        for ia, a in enumerate(c_angs):
            p_cand = c_edge[ia] * (1.0 - ty) + neck_r[ia] * ty + np.array([0, 0, 0.012 * math.sin(ty * math.pi)])
            ring.append(p_cand)
            rw.append(skinw_torso(p_cand))
        coat_rows.append(ring)
        coat_ws.append(rw)

    hem_in = [np.array([q[0] * 0.90, SH_Y_S + (q[1] - SH_Y_S) * 0.90, q[2] + 0.014]) for q in coat_rows[0]]
    coat_rows_full = [hem_in] + coat_rows
    coat_ws_full = [coat_ws[0]] + coat_ws
    coat_v0 = len(coat.v)
    coat_f0 = len(coat.f)
    grid(coat, coat_rows_full, T["fur_coat"], np.array([w_ for rw in coat_ws_full for w_ in rw]), COAT_RECT["fur_coat"], close=False)

    bvh_coat = BVHTree.FromPolygons(coat.v[coat_v0:], [[idx - coat_v0 for idx in f] for f in coat.f[coat_f0:]])

    # Plush wide folded notched fur lapels & thick rolled front edges matching the concept art!
    lap_outer_pts = []
    for side_idx, sx in ((0, 1.0), (-1, -1.0)):
        edge_pts = [coat_rows[iz][side_idx] for iz in range(len(coat_rows))]
        tube(coat, edge_pts, 0.0095, 0.0085, T["fur_coat"], lambda c_, t_: coat_w(c_), COAT_RECT["fur_coat"], k=8, segs=24)
        lap_rows = [[], [], [], []]
        lap_ws = [[], [], [], []]
        for iz in range(12, len(coat_rows)):
            u_l = (iz - 12) / max(len(coat_rows) - 13, 1)
            q = coat_rows[iz][side_idx]
            # Big cozy shearling/fur coat lapel: wide triangular peak across upper chest + crisp lapel notch!
            lw = 0.082 * math.sin(min(1.0, u_l * 1.15) * math.pi * 0.84) + 0.012
            lw -= 0.022 * math.exp(-((u_l - 0.77) / 0.065) ** 2)
            cand_m = q + np.array([sx * lw * 0.50, -0.010, 0.002])
            cand_o = q + np.array([sx * lw, 0.004, 0.004])
            hm, nm, _, _ = bvh_coat.find_nearest(Vector(cand_m))
            ho, no, _, _ = bvh_coat.find_nearest(Vector(cand_o))
            nm, no = np.array(nm, float), np.array(no, float)
            if nm[1] > 0:
                nm = -nm
            if no[1] > 0:
                no = -no
            p_in = q + np.array([0.0, -0.006, 0.0])
            p_mid = np.array(hm, float) + nm * 0.013
            p_out = np.array(ho, float) + no * 0.010
            p_lip = np.array(ho, float) + no * 0.002
            for k_r, pt_ in enumerate((p_in, p_mid, p_out, p_lip)):
                lap_rows[k_r].append(pt_)
                lap_ws[k_r].append(skinw_torso(pt_))
            if iz % 2 == 0:
                lap_outer_pts.append((p_out, no, skinw_torso(p_out)))
        grid(coat, lap_rows, T["fur_coat"], np.array([w_ for rw in lap_ws for w_ in rw]), COAT_RECT["fur_coat"], close=False)

    # Thick folded plush shaggy fur collar around back neck connecting smoothly into both lapels
    bk_col = coat_rows[-1]
    c_col_rows = [
        [q - np.array([0, 0, 0.004]) for q in bk_col],
        [q + np.array([0, 0, 0.044]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.14 for q in bk_col],
        [q + np.array([0, 0, 0.010]) + np.array([q[0], q[1] - SH_Y_S, 0]) * 0.38 for q in bk_col],
    ]
    grid(coat, c_col_rows, T["fur_coat"], np.array([skinw_torso(q) for r in c_col_rows for q in r]), COAT_RECT["fur_coat"], close=False)

    # NATURAL SLOPING FUR COAT SLEEVES (tucked smoothly inside shoulder yoke, zero armpit gaps!)
    cuff_wisp_sites = []
    for s, sx in (("l", 1.0), ("r", -1.0)):
        p_sh = HEAD["upperarm_" + s]
        p_el = HEAD["lowerarm_" + s]
        p_hd = HEAD["hand_" + s]
        sl_pts = (
            [p_sh + np.array([-sx * 0.052, 0.012, -0.015]), p_sh + np.array([-sx * 0.012, 0.005, -0.008])]
            + [p_sh * (1 - t) + p_el * t for t in np.linspace(0.05, 1.0, 9)]
            + [p_el * (1 - t) + p_hd * t for t in np.linspace(0.14, 0.80, 7)]
        )
        sl_rows, sl_ws = [], []
        n_sl = 24
        for i_s, pt in enumerate(sl_pts):
            t = i_s / (len(sl_pts) - 1)
            d = sl_pts[min(i_s + 1, len(sl_pts) - 1)] - sl_pts[max(i_s - 1, 0)]
            a_, b_, _ = frame(d, up=(0, 0, 1))
            if i_s == 0:
                r_sl = 0.060
            elif i_s == 1:
                r_sl = 0.074
            else:
                ts = (i_s - 1) / (len(sl_pts) - 2)
                r_sl = (0.075 * (1.0 - ts) + 0.056 * ts) + 0.003 * math.sin(ts * 12.0)
            ring = []
            for j in range(n_sl):
                ang_s = 2.0 * math.pi * j / n_sl
                dy_arm = math.sin(ang_s)
                r_loc = r_sl * (1.16 if (i_s <= 2 and dy_arm < 0.0) else (0.94 if (i_s <= 2 and dy_arm > 0.2) else 1.0))
                ring.append(pt + (a_ * math.cos(ang_s) + b_ * dy_arm) * r_loc)
            sl_rows.append(ring)
            if i_s <= 2:
                u_s = i_s / 3.0
                w_s = B(**{"spine_03": 0.55 * (1 - u_s), "clavicle_" + s: 0.30, "upperarm_" + s: 0.15 + 0.55 * u_s})
            elif t < 0.60:
                u_s = (t - 0.15) / 0.45
                w_s = B(**{"upperarm_" + s: 1.0 - 0.65 * u_s, "upperarm_twist_" + s: 0.65 * u_s})
            else:
                u_s = (t - 0.60) / 0.40
                w_s = B(**{"lowerarm_" + s: 1.0 - 0.70 * u_s, "forearm_twist_" + s: 0.70 * u_s})
            sl_ws.append(w_s)
        cuff_in = [sl_pts[-1] + (q - sl_pts[-1]) * 0.78 for q in sl_rows[-1]]
        sl_rows.append(cuff_in)
        sl_ws.append(sl_ws[-1])
        grid(coat, sl_rows, T["fur_coat"], np.array(sl_ws), COAT_RECT["fur_coat"], close=True, cap0=True)
        cuff_ring = sl_rows[-2]
        tube(coat, cuff_ring + [cuff_ring[0]], 0.0085, 0.0085, T["fur_tuft"], lambda c_, t_, ws_=sl_ws[-2]: ws_, COAT_RECT["fur_tuft"], k=6, cap0=False, cap1=False, segs=n_sl)
        d_cuff = sl_pts[-1] - sl_pts[-2]
        d_cuff /= max(np.linalg.norm(d_cuff), 1e-6)
        for j_c in range(0, n_sl, 2):
            q_c = cuff_ring[j_c]
            out_c = q_c - sl_pts[-1]
            out_c /= max(np.linalg.norm(out_c), 1e-6)
            cuff_wisp_sites.append((q_c, out_c, d_cuff, sl_ws[-2]))

    # 3 Carved Dark Wooden Coat Buttons down the right front edge
    for iz_b in (7, 11, 15):
        pb = coat_rows[iz_b][-1] + np.array([0.006, -0.011, 0.0])
        ball(coat, pb, 0.0110, T["coat_btn"], coat_w(pb), COAT_RECT["coat_btn"], n=10, m=5, sc=(1.0, 0.42, 1.0))

    # 3 Sculpted Open-Top Furry Coat Pockets with dark recessed pocket opening slits!
    # (1) Left chest welt pocket (+X chest -> holds the tiny chili-dog-colored pistol!)
    p_cp = np.array([0.132, SH_Y_S - 0.135, SH_Z_S - 0.072])
    hc_p, nc_p, _, _ = bvh_coat.find_nearest(Vector(p_cp))
    hc_p, nc_p = np.array(hc_p, float), np.array(nc_p, float)
    if nc_p[1] > 0:
        nc_p = -nc_p
    w_cp = skinw_torso(hc_p)
    rbox(coat, hc_p + nc_p * 0.010, nc_p, (0.044, 0.036, 0.010), T["fur_coat"], w_cp, COAT_RECT["fur_coat"])
    # Dark recessed pocket opening slit + top fur welt lip
    rbox(acc, hc_p + nc_p * 0.016 + np.array([0, 0, 0.031]), nc_p, (0.038, 0.005, 0.006), T["phone_case"], w_cp, RECT["phone_case"])

    # (2) Right front hip patch pocket (-X hip -> holds ONLY the peeking pocket chili dog! ZERO side pocket gun!)
    p_rp = np.array([-0.158, PELV_S[1] - 0.125, PELV_S[2] - 0.105])
    hr_p, nr_p, _, _ = bvh_coat.find_nearest(Vector(p_rp))
    hr_p, nr_p = np.array(hr_p, float), np.array(nr_p, float)
    if nr_p[1] > 0:
        nr_p = -nr_p
    w_rp = coat_w(hr_p)
    rbox(coat, hr_p + nr_p * 0.014, nr_p, (0.056, 0.062, 0.015), T["fur_coat"], w_rp, COAT_RECT["fur_coat"])
    rbox(acc, hr_p + nr_p * 0.022 + np.array([0, 0, 0.056]), nr_p, (0.048, 0.006, 0.008), T["phone_case"], w_rp, RECT["phone_case"])

    # (3) Left front hip patch pocket (+X hip)
    p_lp = np.array([0.158, PELV_S[1] - 0.125, PELV_S[2] - 0.105])
    hl_p, nl_p, _, _ = bvh_coat.find_nearest(Vector(p_lp))
    hl_p, nl_p = np.array(hl_p, float), np.array(nl_p, float)
    if nl_p[1] > 0:
        nl_p = -nl_p
    w_lp = coat_w(hl_p)
    rbox(coat, hl_p + nl_p * 0.012, nl_p, (0.052, 0.058, 0.013), T["fur_coat"], w_lp, COAT_RECT["fur_coat"])
    rbox(acc, hl_p + nl_p * 0.019 + np.array([0, 0, 0.052]), nl_p, (0.044, 0.005, 0.007), T["phone_case"], w_lp, RECT["phone_case"])

    # FINE ORGANIC SHAGGY FUR FRINGE WISPS along hem, lapels, collar & cuffs (thin feathered strands -> true shaggy fur silhouette!)
    rng_f = np.random.default_rng(404)
    # (a) Dense irregular fine shaggy fur fringe around bottom hem (56 varied thin wisps!)
    for ia in range(n_ca):
        q = coat_rows[0][ia]
        out_n = np.array([q[0], q[1] - SH_Y_S, -0.04])
        out_n /= max(np.linalg.norm(out_n), 1e-6)
        tang = np.cross(np.array([0, 0, 1.0]), out_n)
        tang /= max(np.linalg.norm(tang), 1e-6)
        L_w = rng_f.uniform(0.022, 0.042)
        jit = rng_f.uniform(-0.008, 0.008)
        q_w = [
            q + np.array([0, 0, 0.012]) - out_n * 0.001,
            q + out_n * 0.006 + tang * (jit * 0.4) + np.array([0, 0, -L_w * 0.35]),
            q + out_n * 0.009 + tang * jit + np.array([0, 0, -L_w]),
        ]
        lock(coat, q_w, rng_f.uniform(0.0085, 0.0135), 0.0024, T["fur_tuft"], lambda a, b, wt=coat_w(q): wt, COAT_RECT["fur_tuft"], n=5, k=4, out=out_n, tip=0.05)

    # (b) Soft feathered shaggy fur wisps framing the outer lapel borders & collar edge
    for pt_l, n_l, w_l in lap_outer_pts:
        L_w = rng_f.uniform(0.018, 0.032)
        tang = np.cross(np.array([0, 0, 1.0]), n_l)
        tang /= max(np.linalg.norm(tang), 1e-6)
        jit = rng_f.uniform(-0.007, 0.007)
        q_w = [
            pt_l - n_l * 0.002,
            pt_l + n_l * 0.004 + tang * jit + np.array([0, 0, -L_w * 0.5]),
            pt_l + n_l * 0.005 + tang * (jit * 1.4) + np.array([0, 0, -L_w]),
        ]
        lock(coat, q_w, 0.0095, 0.0022, T["fur_tuft"], lambda a, b, wt=w_l: wt, COAT_RECT["fur_tuft"], n=4, k=4, out=n_l, tip=0.05)

    # (c) Fine fur fringe wisps around both sleeve cuffs
    for q_c, out_c, d_cuff, w_c in cuff_wisp_sites:
        L_w = rng_f.uniform(0.016, 0.028)
        q_w = [q_c - d_cuff * 0.008, q_c + out_c * 0.005 + d_cuff * (L_w * 0.35), q_c + out_c * 0.008 + d_cuff * L_w]
        lock(coat, q_w, 0.0085, 0.0022, T["fur_tuft"], lambda a, b, wt=w_c: wt, COAT_RECT["fur_tuft"], n=4, k=4, out=out_c, tip=0.05)

    # Rebuild bvh_coat including plush lapels so chest straps & phones ride cleanly ON TOP of lapels (ZERO clipping!)
    bvh_coat_all = BVHTree.FromPolygons(coat.v[coat_v0:], [[idx - coat_v0 for idx in f] for f in coat.f[coat_f0:]])

    # ================================================================= 3. GIANT LOADED CHILI DOG IN RIGHT PALM + POCKET CHILI DOG (ZERO SIDE GUN!)
    w_dog = B(prop_chili_dog=1.0)
    add_chili_dog(acc, DOG_PALM, np.array([0.82, -0.52, -0.24]), np.array([0.0, -0.22, -0.97]), 1.15, w_dog, T, seed=11)

    w_pdog = B(prop_pocket_dog=1.0)
    pkt_dog_pos = hr_p + nr_p * 0.015 + np.array([-0.004, -0.004, 0.054])
    add_chili_dog(acc, pkt_dog_pos, np.array([-0.26, -0.14, 0.95]), np.array([-0.82, -0.50, -0.28]), 0.72, w_pdog, T, seed=22)

    # ================================================================= 4. TINY CHILI-DOG-COLORED PISTOL TUCKED IN LEFT CHEST POCKET!
    w_pis = B(prop_chest_pistol=1.0)
    O_pis = hc_p + nc_p * 0.014 + np.array([0.004, -0.003, 0.037])
    u_pl = np.array([-0.68, -0.14, 0.72])
    u_pl /= np.linalg.norm(u_pl)
    u_pu = np.cross(u_pl, np.array([0.0, -1.0, 0.0]))
    u_pu /= np.linalg.norm(u_pu)
    grip_pts = [O_pis - u_pl * 0.016, O_pis - u_pl * 0.036 + u_pu * 0.014, O_pis - u_pl * 0.046 + u_pu * 0.036]
    tube(acc, grip_pts, 0.0105, 0.0125, T["pistol_grip"], lambda a, b: w_pis, RECT["pistol_grip"], k=10, segs=10)
    ball(acc, grip_pts[-1], 0.0125, T["pistol_grip"], w_pis, RECT["pistol_grip"], n=10, m=6)
    rbox(acc, O_pis + u_pl * 0.008, u_pl, (0.010, 0.013, 0.024), T["pistol_chili"], w_pis, RECT["pistol_chili"], up=u_pu)
    cyl(acc, O_pis + u_pl * 0.020, O_pis + u_pl * 0.062, 0.0085, 0.0078, T["pistol_chili"], w_pis, RECT["pistol_chili"], k=10)
    ball(acc, O_pis + u_pl * 0.064, 0.0072, T["sausage"], w_pis, RECT["sausage"], n=8, m=5)
    pm_pts = [O_pis + u_pl * (-0.004 + 0.060 * t) - u_pu * (0.0105 + 0.003 * math.sin(t * 14.0)) for t in np.linspace(0, 1, 10)]
    tube(acc, pm_pts, 0.0020, 0.0020, T["mustard"], lambda a, b: w_pis, RECT["mustard"], k=5, segs=12)
    torus(acc, O_pis - u_pl * 0.008 + u_pu * 0.015, np.cross(u_pl, u_pu), 0.0085, 0.0020, T["pistol_metal"], w_pis, RECT["pistol_metal"], n=10, k=5)
    ball(acc, O_pis - u_pl * 0.020 - u_pu * 0.011, 0.0048, T["pistol_metal"], w_pis, RECT["pistol_metal"], n=8, m=4)

    # ================================================================= 5. 3x CHEST PHONE POUCHES — PARALLEL PORTRAIT ROW WITH HOLSTER CLIPS ON SMOOTH HARNESS!
    w_ph = B(prop_phones=1.0)
    h_guide = [
        np.array([-0.132, SH_Y_S + 0.075, SH_Z_S + 0.072]),
        np.array([-0.128, SH_Y_S - 0.045, SH_Z_S + 0.068]),
        np.array([-0.095, SH_Y_S - 0.165, SH_Z_S - 0.045]),
        np.array([0.008, SH_Y_S - 0.188, SH_Z_S - 0.145]),
        np.array([0.115, SH_Y_S - 0.168, SH_Z_S - 0.238]),
        np.array([0.198, SH_Y_S - 0.015, WAIST_Z_S + 0.065]),
        np.array([0.148, SH_Y_S + 0.150, WAIST_Z_S + 0.085]),
        np.array([0.005, SH_Y_S + 0.170, SH_Z_S - 0.110]),
        np.array([-0.120, SH_Y_S + 0.150, SH_Z_S + 0.010]),
    ]
    n_hp = 48
    pts_h = curve(h_guide + [h_guide[0]], n_hp)
    nrms_h = []
    for i in range(n_hp):
        hh, nh, _, _ = bvh_coat_all.find_nearest(Vector(pts_h[i]))
        hv, nv = np.array(hh, float), np.array(nh, float)
        ref = np.array([hv[0], hv[1] - SH_Y_S, 0.22 * (hv[2] - (SH_Z_S - 0.12))])
        ref /= max(np.linalg.norm(ref), 1e-6)
        if np.dot(nv, ref) < 0:
            nv = -nv
        nrms_h.append(nv)
        pts_h[i] = hv + nv * 0.009
    for _ in range(5):
        pts_h = [0.25 * pts_h[(i - 1) % n_hp] + 0.50 * pts_h[i] + 0.25 * pts_h[(i + 1) % n_hp] for i in range(n_hp)]
        nrms_h = [(0.25 * nrms_h[(i - 1) % n_hp] + 0.50 * nrms_h[i] + 0.25 * nrms_h[(i + 1) % n_hp]) for i in range(n_hp)]
        nrms_h = [nv / max(np.linalg.norm(nv), 1e-6) for nv in nrms_h]
        for i in range(n_hp):
            hh, _, _, _ = bvh_coat_all.find_nearest(Vector(pts_h[i]))
            pts_h[i] = np.array(hh, float) + nrms_h[i] * 0.010
    ribbon_surf(acc, pts_h, nrms_h, 0.016, 0.0034, T["harness"], lambda a, b: w_ph, RECT["harness"], cap0=False, cap1=False)

    # Sculpted tan sling pouch on back of diagonal harness
    bk_i = 37
    p_bkp = pts_h[bk_i] + nrms_h[bk_i] * 0.022
    t_bkp = pts_h[(bk_i + 1) % n_hp] - pts_h[(bk_i - 1) % n_hp]
    rbox(acc, p_bkp, t_bkp, (0.036, 0.022, 0.082), T["fanny_tan"], w_ph, RECT["fanny_tan"], up=nrms_h[bk_i])

    # UNIFIED DIAGONAL CHEST ROW FOR ALL 3 PHONES (strictly IN FRONT OF lapels & strap + tactical side clips!)
    ph_a = np.array([-0.082, SH_Y_S - 0.185, SH_Z_S - 0.082])
    ph_b = np.array([0.098, SH_Y_S - 0.185, SH_Z_S - 0.222])
    strap_dir = ph_b - ph_a
    strap_dir[1] = 0.0
    strap_dir /= np.linalg.norm(strap_dir)
    n_chest = np.array([0.0, -1.0, 0.05])
    n_chest /= np.linalg.norm(n_chest)
    p_up_uni = np.cross(n_chest, strap_dir)
    if p_up_uni[2] < 0:
        p_up_uni = -p_up_uni
    p_up_uni /= np.linalg.norm(p_up_uni)
    p_rt_uni = np.cross(p_up_uni, n_chest)
    p_rt_uni /= np.linalg.norm(p_rt_uni)

    ph_mid = 0.5 * (ph_a + ph_b)
    front_strap_y = min(p[1] for p in pts_h if -0.14 < p[0] < 0.14 and p[1] < SH_Y_S)
    coat_y = min(
        bvh_coat_all.ray_cast(Vector((ph_mid[0] + s_off * strap_dir[0], SH_Y_S - 0.65, ph_mid[2] + s_off * strap_dir[2])), Vector((0, 1, 0)))[0].y
        if bvh_coat_all.ray_cast(Vector((ph_mid[0] + s_off * strap_dir[0], SH_Y_S - 0.65, ph_mid[2] + s_off * strap_dir[2])), Vector((0, 1, 0)))[0] is not None
        else SH_Y_S - 0.16
        for s_off in (-0.11, -0.05, 0.0, 0.05, 0.11)
    )
    y_clear = min(coat_y, front_strap_y)

    phone_specs = [
        (-0.088, T["phone_cracked"], RECT["phone_cracked"], True, False),
        (0.000, T["phone_glow"], RECT["phone_glow"], True, False),
        (0.088, T["phone_stickers"], RECT["phone_stickers"], False, True),
    ]
    for s_off, p_tag, p_rect, has_glass, has_cams in phone_specs:
        yaw_p = s_off * 0.85
        n_out = np.array([math.sin(yaw_p), -math.cos(yaw_p), 0.05])
        n_out /= np.linalg.norm(n_out)
        p_up = p_up_uni - n_out * np.dot(p_up_uni, n_out)
        p_up /= np.linalg.norm(p_up)
        p_rt = np.cross(p_up, n_out)
        p_rt /= np.linalg.norm(p_rt)

        pc = ph_mid + strap_dir * s_off
        pc[1] = y_clear - 0.015 + 0.008 * abs(s_off / 0.09)
        rbox(acc, pc, n_out, (0.038, 0.068, 0.009), T["phone_case"], w_ph, RECT["phone_case"], up=p_up, bevel=0.20)
        # Tactical holster strap clips hugging left & right phone bezels onto the diagonal harness!
        for sg_c in (-1.0, 1.0):
            rbox(acc, pc + p_rt * (sg_c * 0.039) - n_out * 0.002, n_out, (0.0045, 0.015, 0.012), T["harness"], w_ph, RECT["harness"], up=p_up, bevel=0.20)
        plane_card(acc, pc + n_out * 0.0102, p_rt, p_up, 0.033, 0.062, p_tag, w_ph, p_rect)
        if has_glass:
            plane_card(glass, pc + n_out * 0.0114, p_rt, p_up, 0.033, 0.062, T["glass"], w_ph, (0.04, 0.48, 0.04, 0.96))
        if has_cams:
            cam_c = pc + n_out * 0.0114 - p_rt * 0.013 + p_up * 0.039
            rbox(acc, cam_c, n_out, (0.015, 0.016, 0.003), T["phone_case"], w_ph, RECT["phone_case"], up=p_up)
            for dx_c, dz_c in ((-0.0055, 0.0055), (-0.0055, -0.0055), (0.0055, 0.0)):
                torus(acc, cam_c + n_out * 0.0035 + p_rt * dx_c + p_up * dz_c, n_out, 0.0044, 0.0013, T["metal"], w_ph, RECT["metal"], n=10, k=4)

    # ================================================================= 6. "PRETENDO BITCH 2" TAN FANNY PACK + HANDHELD CONSOLE + LANYARD!
    w_fp = B(prop_fanny_pack=1.0)
    w_cn = B(prop_console=1.0)
    # Waist strap hugs his left hip & back coat cleanly, tucking UNDER right open coat front so it NEVER slices across right pocket!
    fp_pts, fp_ns = [], []
    for a in np.linspace(0.05, 1.38 * math.pi, 28):
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        zb = float(PELV_S[2] - 0.012)
        # On front-left (+X) & back wrap outside coat; on front-center hug jeans waist cleanly!
        use_bvh = bvh_coat if a > 0.35 else bvh_torso
        hf, nf, _, _ = use_bvh.ray_cast(Vector(np.array([0, SH_Y_S, zb]) + d * 0.55), Vector(-d))
        if hf is None:
            hf, nf, _, _ = use_bvh.find_nearest(Vector(np.array([0, SH_Y_S, zb]) + d * 0.22))
        hv, nv = np.array(hf, float), np.array(nf, float)
        if np.dot(nv, d) < 0:
            nv = -nv
        fp_pts.append(hv + nv * 0.008)
        fp_ns.append(nv)
    ribbon_surf(acc, fp_pts, fp_ns, 0.016, 0.0035, T["harness"], lambda a, b: w_fp, RECT["harness"], cap0=True, cap1=True)

    # Plump tan canvas fanny pack on left hip (+X front-left angle, gently hip-tilted ~10° like concept art!)
    fp_out = np.array([0.58, -0.81, -0.06])
    fp_out /= np.linalg.norm(fp_out)
    fp_rt = np.cross(np.array([-0.16, 0.0, 0.987]), fp_out)
    fp_rt /= np.linalg.norm(fp_rt)
    fp_up = np.cross(fp_out, fp_rt)
    fp_up /= np.linalg.norm(fp_up)
    fp_c = FANNY_P + fp_out * 0.024
    rbox(acc, fp_c, fp_out, (0.098, 0.056, 0.044), T["fanny_tan"], w_fp, RECT["fanny_tan"], up=fp_up, bevel=0.30)
    rbox(acc, fp_c + fp_out * 0.042 - fp_up * 0.004, fp_out, (0.078, 0.042, 0.012), T["fanny_tan"], w_fp, RECT["fanny_tan"], up=fp_up, bevel=0.22)
    plane_card(acc, fp_c + fp_out * 0.0555 - fp_up * 0.004, fp_rt, fp_up, 0.070, 0.036, T["fanny_front"], w_fp, RECT["fanny_front"])
    z_pts = [fp_c + fp_up * 0.048 + fp_out * 0.012 + fp_rt * (t * 0.088) for t in np.linspace(-1, 1, 10)]
    tube(acc, z_pts, 0.0042, 0.0042, T["zipper"], lambda a, b: w_fp, RECT["zipper"], k=6, segs=12)
    rbox(acc, fp_c + fp_up * 0.048 + fp_out * 0.024 - fp_rt * 0.045, fp_out, (0.006, 0.012, 0.003), T["metal"], w_fp, RECT["metal"], up=fp_up)

    # PRETENDO BITCH 2 HANDHELD CONSOLE (Switch-style, peeking cleanly out of fanny pack, rigged to prop_console!)
    cn_c = CONS_P + fp_out * 0.024 + fp_up * 0.034
    rbox(acc, cn_c, fp_out, (0.072, 0.044, 0.008), T["console_body"], w_cn, RECT["console_body"], up=fp_up, bevel=0.14)
    plane_card(acc, cn_c + fp_out * 0.0092, fp_rt, fp_up, 0.062, 0.036, T["console_screen"], w_cn, RECT["console_screen"])
    plane_card(glass, cn_c + fp_out * 0.0102, fp_rt, fp_up, 0.062, 0.036, T["glass"], w_cn, (0.52, 0.96, 0.04, 0.96))
    for sg_j, j_tag, j_rect in ((-1.0, T["joycon_blue"], RECT["joycon_blue"]), (1.0, T["joycon_red"], RECT["joycon_red"])):
        jc = cn_c + fp_rt * (sg_j * 0.086)
        rbox(acc, jc, fp_out, (0.017, 0.044, 0.009), j_tag, w_cn, j_rect, up=fp_up, bevel=0.28)
        st_z = 0.014 if sg_j < 0 else -0.010
        cyl(acc, jc + fp_out * 0.008 + fp_up * st_z, jc + fp_out * 0.016 + fp_up * st_z, 0.0055, 0.0068, T["console_body"], w_cn, RECT["console_body"], k=10)
        bt_z = -0.012 if sg_j < 0 else 0.014
        for dx_b, dz_b in ((0, 0.007), (0, -0.007), (0.007, 0), (-0.007, 0)):
            ball(acc, jc + fp_out * 0.010 + fp_rt * dx_b + fp_up * (bt_z + dz_b), 0.0026, T["console_body"], w_cn, RECT["console_body"], n=6, m=4)

    # Woven blue wrist lanyard hanging cleanly from right coral-red Joy-Con
    lan_p0 = cn_c + fp_rt * 0.102 + fp_up * 0.002
    lan_pts = [
        lan_p0,
        lan_p0 + fp_rt * 0.016 - fp_up * 0.055,
        lan_p0 + fp_rt * 0.022 - fp_up * 0.115,
        lan_p0 + fp_rt * 0.004 - fp_up * 0.118,
        lan_p0 + fp_rt * 0.004 - fp_up * 0.052,
        lan_p0,
    ]
    def lan_w(c_, t_):
        u_l = 1.0 - abs(t_ * 2.0 - 1.0)
        return B(prop_console=max(0.0, 1.0 - u_l * 2.0), lanyard_1=max(0.0, 1.0 - abs(u_l - 0.5) * 2.0), lanyard_2=max(0.0, (u_l - 0.4) * 1.65))
    tube(acc, lan_pts, 0.0038, 0.0038, T["lanyard"], lan_w, RECT["lanyard"], k=6, segs=18)

    # ================================================================= 7. BEAT-UP OLIVE-BROWN SNEAKERS — CLEAN RIPPED TOE HOLE ON LEFT SHOE EXPOSING ALL 5 BARE TOES!
    for s, sx in (("l", 1.0), ("r", -1.0)):
        fj = HEAD["foot_" + s]
        shin = HEAD["calf_" + s]
        ax_ = float(fj[0])
        ot = sx * 0.12
        wfoot = B(**{"foot_" + s: 1.0})
        wtoe = B(**{"foot_" + s: 0.35, "ball_" + s: 0.65})
        wc = lambda z: B(**{"foot_" + s: 1.0 - ss(SOLE + 0.04, SOLE + 0.11, z), "calf_" + s: ss(SOLE + 0.04, SOLE + 0.11, z)})

        def pl(x, y, z):
            return np.array([ax_ + x * math.cos(ot) - y * math.sin(ot), fj[1] - 0.024 + x * math.sin(ot) + y * math.cos(ot), z])

        cy = lambda y: 0.050 - 0.006 * ss(-0.04, 0.04, y) + 0.006 * ss(-0.04, -0.15, y)
        n_s = 32
        out = []
        for i in range(n_s):
            t = 2 * math.pi * i / n_s
            yy = math.cos(t)
            y = (0.068 if yy > 0 else 0.180) * np.sign(yy) * abs(yy) ** 0.85
            x = math.sin(t)
            x = np.sign(x) * abs(x) ** 0.74 * cy(y)
            out.append((x, y))

        def s_ring(k, z_lvl):
            return [pl(x * k, y * k, z_lvl + 0.005 * float(ss(-0.12, -0.180, y))) for x, y in out]

        sole_rows = [
            s_ring(0.94, 0.0),
            s_ring(1.03, 0.004),
            s_ring(1.04, SOLE * 0.58),
            s_ring(1.01, SOLE + 0.002),
            s_ring(0.88, SOLE + 0.002),
        ]
        sole_ws = [[wtoe if y < -0.075 else wfoot for x, y in out] for _ in sole_rows]
        grid(acc, sole_rows, T["shoe_sole"], np.array([w_ for rw in sole_ws for w_ in rw]), RECT["shoe_sole"], cap0=True)

        n_u = 28
        T0 = [2 * math.pi * i / n_u for i in range(n_u)]
        O = []
        for t in T0:
            yy = math.cos(t)
            y = (0.068 if yy > 0 else 0.180) * np.sign(yy) * abs(yy) ** 0.85
            x = math.sin(t)
            O.append((np.sign(x) * abs(x) ** 0.74 * cy(y), y))

        z_sh_top = SOLE + 0.088

        def sh_ring(z):
            r = 0.044
            k = (z - fj[2]) / max(shin[2] - fj[2], 1e-4)
            cc = fj + (shin - fj) * k + np.array([0, 0.002, 0])
            cc[2] = z
            return [cc + np.array([math.sin(t) * r * 0.96, math.cos(t) * r * 1.06, 0]) for t in T0]

        top_sn = sh_ring(z_sh_top)
        if s == "r":
            toe_pts_2d = sorted([(x, y) for x, y in out if y < -0.115], key=lambda q: q[0])
            if len(toe_pts_2d) >= 5:
                tc_rows = [
                    [pl(x * 1.04, y * 1.04, SOLE + 0.002 + 0.006 * float(ss(-0.11, -0.180, y))) for x, y in toe_pts_2d],
                    [pl(x * 1.02, y * 1.02, SOLE + 0.017 + 0.006 * float(ss(-0.11, -0.180, y))) for x, y in toe_pts_2d],
                    [pl(x * 0.93, y * 0.93, SOLE + 0.030 + 0.004 * float(ss(-0.11, -0.180, y))) for x, y in toe_pts_2d],
                    [pl(x * 0.78, y * 0.78, SOLE + 0.038) for x, y in toe_pts_2d],
                ]
                grid(acc, tc_rows, T["shoe_toe"], wtoe, RECT["shoe_toe"], close=False)

            rows_sn, ws_sn = [], []
            for u in (0.0, 0.22, 0.45, 0.68, 0.86, 1.0):
                r = []
                for (x, y), q3 in zip(O, top_sn):
                    p0 = pl(x * 0.96, y * 0.96, SOLE - 0.002 + 0.005 * float(ss(-0.11, -0.180, y)))
                    toe = float(ss(-0.02, -0.15, y))
                    p1 = p0 + np.array([0, 0, 0.032 + 0.012 * toe])
                    p2 = p0 + (q3 - p0) * np.array([0.55, 0.55, 0]) + np.array([0, 0, 0.044 + 0.006 * (1 - toe)])
                    r.append(p0 * (1 - u) ** 3 + 3 * p1 * u * (1 - u) ** 2 + 3 * p2 * u * u * (1 - u) + q3 * u ** 3)
                rows_sn.append(r)
                ws_sn.append(wc(float(np.mean([q[2] for q in r]))))
            grid(acc, rows_sn, T["shoe_canvas"], np.array(ws_sn), RECT["shoe_canvas"], flip=True)
        else:
            # LEFT SNEAKER: BIG RIPPED OPEN TOE HOLE — upper cuts cleanly behind toes (y >= -0.068) so ALL 5 BARE TOES POKE OUT UNOBSTRUCTED!
            open_idx = [i for i, (x, y) in enumerate(O) if y > -0.068]
            open_idx.sort(key=lambda i: math.atan2(O[i][0], O[i][1]))
            rows_sn, ws_sn = [], []
            for u in (0.0, 0.25, 0.52, 0.78, 1.0):
                r = []
                for idx_o in open_idx:
                    x, y = O[idx_o]
                    q3 = top_sn[idx_o]
                    p0 = pl(x * 0.97, y * 0.97, SOLE - 0.002)
                    p1 = p0 + np.array([0, 0, 0.036])
                    p2 = p0 + (q3 - p0) * np.array([0.55, 0.55, 0]) + np.array([0, 0, 0.046])
                    r.append(p0 * (1 - u) ** 3 + 3 * p1 * u * (1 - u) ** 2 + 3 * p2 * u * u * (1 - u) + q3 * u ** 3)
                rows_sn.append(r)
                ws_sn.append(wc(float(np.mean([q[2] for q in r]))))
            grid(acc, rows_sn, T["shoe_canvas"], np.array(ws_sn), RECT["shoe_canvas"], close=False, flip=True)
            # Clean frayed olive-brown torn canvas arch framing his 5 bare toes cleanly from above (zero toe clipping!)
            rip_arch = [
                pl(-0.050, -0.068, SOLE + 0.012),
                pl(-0.046, -0.072, SOLE + 0.044),
                pl(0.0, -0.078, SOLE + 0.058),
                pl(0.046, -0.072, SOLE + 0.044),
                pl(0.050, -0.068, SOLE + 0.012),
            ]
            tube(acc, rip_arch, 0.0045, 0.0045, T["shoe_canvas"], lambda a, b: wfoot, RECT["shoe_canvas"], k=6, segs=12)

        # Padded collar rim, eyelets & crisscross laces on BOTH sneakers (kept cleanly behind the rip on left shoe!)
        tube(acc, top_sn + [top_sn[0]], 0.0055, 0.0055, T["shoe_canvas"], lambda c_, t_: wc(z_sh_top), RECT["shoe_canvas"], k=6, cap0=False, cap1=False, segs=n_u)
        ey_l, ey_r = [], []
        eye_rows = (
            ((-0.095, SOLE + 0.054, 0.020), (-0.078, SOLE + 0.064, 0.022), (-0.062, SOLE + 0.074, 0.024), (-0.048, z_sh_top - 0.006, 0.025))
            if s == "r"
            else ((-0.070, SOLE + 0.058, 0.022), (-0.058, SOLE + 0.068, 0.023), (-0.048, SOLE + 0.076, 0.024), (-0.038, z_sh_top - 0.006, 0.025))
        )
        for ye, ze, xe in eye_rows:
            pl_e, pr_e = pl(xe, ye, ze), pl(-xe, ye, ze)
            ey_l.append(pl_e)
            ey_r.append(pr_e)
            torus(acc, pl_e, (0, -0.5, 0.85), 0.0036, 0.0013, T["metal"], wfoot, RECT["metal"], n=8, k=4)
            torus(acc, pr_e, (0, -0.5, 0.85), 0.0036, 0.0013, T["metal"], wfoot, RECT["metal"], n=8, k=4)
        for ie in range(3):
            m1 = 0.5 * (ey_l[ie] + ey_r[ie + 1]) + np.array([0, -0.004, 0.005])
            m2 = 0.5 * (ey_r[ie] + ey_l[ie + 1]) + np.array([0, -0.005, 0.007])
            tube(acc, [ey_l[ie], m1, ey_r[ie + 1]], 0.0026, 0.0026, T["lace"], lambda a, b: wfoot, RECT["lace"], k=5, segs=6)
            tube(acc, [ey_r[ie], m2, ey_l[ie + 1]], 0.0026, 0.0026, T["lace"], lambda a, b: wfoot, RECT["lace"], k=5, segs=6)
        for sg_b, p_b in ((1, ey_l[-1]), (-1, ey_r[-1])):
            bow_pts = [p_b, p_b + np.array([sg_b * 0.026, -0.014, 0.008]), p_b + np.array([sg_b * 0.032, -0.016, -0.010]), p_b + np.array([sg_b * 0.008, -0.006, -0.004])]
            tube(acc, bow_pts, 0.0025, 0.0023, T["lace"], lambda a, b: wfoot, RECT["lace"], k=5, segs=8)

    # 7b. Delicate frayed pale-grey cotton threads bridging across both ripped knee holes!
    for s, sx in (("l", 1.0), ("r", -1.0)):
        kn_c = HEAD["calf_" + s]
        wk = B(**{"thigh_" + s: 0.55, "calf_" + s: 0.45})
        z_off_k = -0.006 if s == "l" else 0.008
        for dz_t, sag in ((-0.006, -0.002), (0.001, -0.003), (0.008, -0.001)):
            pts_th = []
            for tx in np.linspace(-0.036, 0.036, 7):
                probe = Vector((kn_c[0] + tx, kn_c[1] - 0.25, kn_c[2] + z_off_k + dz_t))
                hk, nk, _, _ = bvh_full.ray_cast(probe, Vector((0, 1, 0)))
                if hk is not None:
                    pts_th.append(np.array(hk, float) + np.array([0.0, -0.0085, sag * (1.0 - (tx / 0.036) ** 2)]))
            if len(pts_th) >= 4:
                tube(acc, pts_th, 0.0013, 0.0012, T["lace"], lambda a, b, w_=wk: w_, RECT["lace"], k=4, segs=7)

    # ================================================================= 8. NATURAL LASHES (with all 34 face shapes!)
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
    o2 = c["make"]("Coat", coat.v, coat.f, coat.u, coat.t, coat.v, np.array(coat.w))
    o3 = c["make"]("Acc", acc.v, acc.f, acc.u, acc.t, acc.v, np.array(acc.w))
    o4 = c["make"]("Glass", glass.v, glass.f, glass.u, glass.t, glass.v, np.array(glass.w))
    return [o1, o2, o3, o4, lash]

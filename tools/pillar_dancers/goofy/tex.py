"""Stage 2 - 3D body-space PBR texture painter for Goofy Adult Drooling Dancer.
Outputs {body,head,acc}_{albedo,normal,orm}.png, glass_albedo.png (RGBA), lash.png (RGBA)."""
import os
import sys
import math
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

D = dict(np.load(sys.argv[1]))
OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
SC = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0

TAGS = [str(x) for x in D["TAGS"]]
T = {n: i for i, n in enumerate(TAGS)}
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
hx = lambda h: np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])
g2 = lambda x, s: np.exp(-(x / s) ** 2)
mix = lambda a, b, w: a * (1.0 - np.clip(np.asarray(w), 0, 1)[..., None]) + b * np.clip(np.asarray(w), 0, 1)[..., None]

rng = np.random.default_rng(43)
VOL = nd.zoom(rng.normal(size=(24, 24, 24)), 1)


def noise(P, f, o=0.0):
    return nd.map_coordinates(VOL, [(P[..., i] * f + 7.3 * i + o) % 24 for i in range(3)], order=1, mode="grid-wrap") * 0.8


def fbm(P, f):
    return noise(P, f) * 0.55 + noise(P, f * 2.1, 3.0) * 0.30 + noise(P, f * 4.3, 9.0) * 0.15


def raster(uv, vals, tag, size):
    N = size
    buf = [np.zeros((N, N, v.shape[2] if v.ndim == 3 else 1), np.float32) for v in vals]
    tg = -np.ones((N, N), int)
    for k in range(len(uv)):
        p = np.stack([uv[k, :, 0] * N - 0.5, (1.0 - uv[k, :, 1]) * N - 0.5], 1)
        lo = np.maximum(np.floor(p.min(0)).astype(int), 0)
        hi = np.minimum(np.ceil(p.max(0)).astype(int) + 1, N)
        if (hi <= lo).any():
            continue
        a, b, c = p
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9:
            continue
        X, Y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
        w1 = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / det
        w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / det
        w0 = 1.0 - w1 - w2
        m = (w0 > -0.02) & (w1 > -0.02) & (w2 > -0.02)
        if not m.any():
            continue
        y, x = Y[m], X[m]
        W = np.stack([w0[m], w1[m], w2[m]], 1)
        tg[y, x] = tag[k]
        for B, v in zip(buf, vals):
            vv = v[k] if v.ndim == 3 else v[k][:, None]
            B[y, x] = W @ vv
    return buf, tg


def fill(img, mask):
    idx = nd.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    return img[tuple(idx)]


def normal_from(h, P, mask, strength=1.5):
    dPx = np.linalg.norm(np.gradient(P, axis=1), axis=2)
    dPy = np.linalg.norm(np.gradient(P, axis=0), axis=2)
    good = nd.binary_erosion(mask, iterations=2)
    if good.any():
        med = float(np.median(dPx[good]))
        dPx = np.clip(dPx, max(med * 0.3, 1e-6), max(med * 4.0, 1e-5))
        dPy = np.clip(dPy, max(med * 0.3, 1e-6), max(med * 4.0, 1e-5))
    else:
        dPx = np.maximum(dPx, 1e-4)
        dPy = np.maximum(dPy, 1e-4)
    gx = np.gradient(h, axis=1) / dPx * strength
    gy = np.gradient(h, axis=0) / dPy * strength
    gx[~good] = 0
    gy[~good] = 0
    n = np.stack([-gx, gy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=2, keepdims=True)


METAL = 0.40


def save(name, img, size=None):
    img = np.nan_to_num(img, nan=0.5, posinf=1.0, neginf=0.0)
    if name.endswith("_orm"):
        img = img * [1.0, 1.0, METAL]
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
    if size and im.size[0] != size:
        im = im.resize((size, size), Image.BOX if name.endswith("orm") else Image.LANCZOS)
    im.save(os.path.join(OUT, name + ".png"), optimize=True)


def skin_base(P):
    n1 = fbm(P, 26.0)
    n2 = noise(P, 130.0)
    base = np.broadcast_to(hx("d69d7e"), P.shape).copy()
    base = mix(base, hx("b07054"), 0.32 * ss(-0.3, 0.9, n1))
    base = mix(base, hx("efc0a4"), 0.24 * ss(0.2, 1.1, -n1))
    base = mix(base, hx("cb7b68"), 0.16 * ss(0.2, 1.0, n2))
    h = 0.000035 * n2
    return base, h


HEAD_TOP, EYE_Z, EYE_Y, NECK_Z, CHIN_Z, MOUTH_Z, WAIST_Z0, HEM_Z0, HEAD_CY0, ANKLE_Z0 = D["landmarks"]


def body():
    N = int(1024 * SC)
    m0 = D["Skin_mat"] == 0
    (P, no, ao), tg = raster(D["Skin_uv"][m0], [D["Skin_o"][m0], D["Skin_n"][m0], D["Skin_ao"][m0]], D["Skin_tag"][m0], N)
    mask = tg >= 0
    P = fill(P, mask)
    ao = fill(ao, mask)[..., 0]
    tg = fill(tg, mask)
    x, y, z = [P[..., i].astype(float) for i in range(3)]
    ax = np.abs(x)

    A, H = skin_base(P)
    R = 0.56 + 0.04 * noise(P, 85.0)
    M = np.zeros_like(R)

    fr = y < -0.01
    nav = D["navel"]
    leg_hp, leg_kn, leg_an = D["leg"][0]

    # Scrawny adult body shading: prominent bony knees, elbows, navel, subtle tummy scruff
    nv_d = np.hypot(x - nav[0], z - nav[2])
    A = mix(A, hx("7e4634"), 0.65 * ss(0.011, 0.003, nv_d) * fr)
    kn_z = float(leg_kn[2])
    knee_r = np.exp(-((z - kn_z) / 0.045) ** 2) * (ax < 0.18)
    A = mix(A, hx("cc7264"), 0.34 * knee_r)
    A = mix(A, hx("f8ceb2"), 0.25 * np.exp(-((z - (kn_z + 0.008)) / 0.018) ** 2) * fr * (ax < 0.18))

    # --- MANGLED HOT-PINK TARTAN PLAID SHORTS (matching 2D concept 1:1!)
    sh_mask = tg == T["shorts"]
    # 3D-space plaid pattern wraps cleanly over hips/thighs without seam breaks!
    u_pl = (np.arctan2(x, -y) * 0.12 + x * 0.6) * 28.0
    v_pl = (z - HEM_Z0) * 38.0
    f1 = np.abs((u_pl % 1.0) - 0.5)
    f2 = np.abs((v_pl % 1.0) - 0.5)
    dark_stripe = np.maximum(ss(0.11, 0.05, f1), ss(0.11, 0.05, f2))
    thin_line = np.maximum(ss(0.035, 0.015, np.abs(f1 - 0.26)), ss(0.035, 0.015, np.abs(f2 - 0.26)))
    plaid = np.broadcast_to(hx("ea3688"), P.shape).copy()
    plaid = mix(plaid, hx("8c124c"), 0.58 * dark_stripe)
    plaid = mix(plaid, hx("2c0824"), 0.68 * thin_line)
    plaid = mix(plaid, hx("ff88c0"), 0.32 * (ss(0.04, 0.01, np.abs(f1 - 0.36)) + ss(0.04, 0.01, np.abs(f2 - 0.36))))
    # Rumpled cotton folds & slightly distressed grime near ripped hem
    fold = fbm(P * [1.5, 1.5, 2.5], 32.0)
    plaid = mix(plaid, hx("521432"), 0.30 * ss(0.1, 1.0, -fold) + 0.32 * ss(HEM_Z0 + 0.035, HEM_Z0 - 0.005, z))
    A = np.where(sh_mask[..., None], plaid, A)
    H = np.where(sh_mask, 0.0008 * fold + 0.0003 * noise(P, 220.0), H)
    R = np.where(sh_mask, 0.72 + 0.08 * noise(P, 110.0), R)
    M = np.where(sh_mask, 0.0, M)

    A = A * (0.44 + 0.56 * ss(0.04, 0.88, ao))[..., None]
    nm = normal_from(H, P, mask, strength=1.5)
    save("body_albedo", A)
    save("body_normal", nm * 0.5 + 0.5, N // 2)
    save("body_orm", np.stack([0.34 + 0.66 * ao, R, M], -1), N // 2)


def head():
    N = int(1024 * SC)
    m1 = D["Skin_mat"] == 1

    def cat(k, extra):
        return np.concatenate([D["Skin_" + k][m1], extra], 0)

    nh = len(D["Hair_uv"])
    uv = cat("uv", D["Hair_uv"])
    (P, no, ao, lip, lid), tg = raster(
        uv,
        [cat("o", D["Hair_o"]), cat("n", D["Hair_n"]), cat("ao", D["Hair_ao"]), cat("lip", np.zeros((nh, 3))), cat("lid", np.zeros((nh, 3)))],
        cat("tag", D["Hair_tag"]),
        N,
    )
    mask = tg >= 0
    P = fill(P, mask)
    ao = fill(ao, mask)[..., 0]
    lip = fill(lip, mask)[..., 0]
    lid = fill(lid, mask)[..., 0]
    tg = fill(tg, mask)
    x, y, z = [P[..., i].astype(float) for i in range(3)]
    ax = np.abs(x)
    vv, uu = np.meshgrid(1.0 - (np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")

    A, H = skin_base(P)
    R = 0.54 + 0.04 * noise(P, 90.0)
    M = np.zeros_like(R)
    ex, ey, ez = D["eye"][0]
    ex = abs(float(ex))
    ey = float(ey)
    ez = float(ez)
    fr = y < (ey + 0.045)

    # Shiny balding dome & receding forehead (lower roughness on bare crown!)
    dome = ss(ez + 0.032, HEAD_TOP - 0.012, z) * (tg == T["skin"])
    A = mix(A, hx("f4c4a8"), 0.25 * dome)
    R = R * (1.0 - 0.26 * dome) + 0.28 * dome

    # Goofy adult features: reddish goofy nose, warm pink dumbo ears, gaunt cheek hollows, tired under-eye bags!
    A = mix(A, hx("d8645a"), 0.42 * np.exp(-(x / 0.013) ** 2 - ((z - (ez - 0.028)) / 0.012) ** 2) * fr)
    ear_m = ss(0.056, 0.072, ax) * ss(ez - 0.045, ez - 0.015, z) * ss(ez + 0.030, ez + 0.005, z)
    A = mix(A, hx("d27066"), 0.36 * ear_m)
    A = mix(A, hx("965848"), 0.38 * np.exp(-((ax - 0.040) / 0.016) ** 2 - ((z - (ez - 0.034)) / 0.012) ** 2) * fr)
    # Tired purple-brown under-eye bags
    dx, dz = ax - ex, z - ez
    bag = fr * np.exp(-((dx) / 0.016) ** 2 - ((dz + 0.014) / 0.0055) ** 2)
    A = mix(A, hx("8e565e"), 0.42 * bag)

    # Scraggly 5-o'clock adult jaw & chin stubble (makes him unmistakably an adult, NOT a kid!)
    stubble_zone = fr * ss(ez - 0.025, MOUTH_Z + 0.005, z) * ss(CHIN_Z - 0.020, CHIN_Z + 0.005, z) * ss(0.055, 0.036, ax)
    stubble_zone = np.maximum(stubble_zone, (y < ey + 0.075) * ss(ez - 0.032, MOUTH_Z - 0.005, z) * ss(CHIN_Z - 0.015, CHIN_Z + 0.012, z) * ss(0.062, 0.042, ax))
    dots = ss(0.3, 1.2, noise(P, 420.0)) * ss(0.0, 1.0, noise(P, 260.0, 5.0))
    A = mix(A, hx("4a3830"), 0.48 * stubble_zone * (0.45 + 0.55 * dots))

    # Thick messy expressive adult dark eyebrows (asymmetrical goofy arch!)
    t_b = (ax - 0.008) / 0.036
    # Left eyebrow (+X) raised higher than right eyebrow (-X) for goofy expression!
    asym_b = np.where(x > 0, 0.0038, -0.0010)
    bz = ez + 0.018 + asym_b + 0.009 * np.sin(np.clip(t_b, 0, 1) * 2.5)
    bw = 0.0052 * (1.0 - 0.40 * np.clip(t_b, 0, 1) ** 2)
    br_h = 0.65 + 0.35 * noise(P * [4.0, 1.0, 1.0], 240.0)
    br = ss(bw + 0.0010, bw - 0.0005, np.abs(z - bz)) * (t_b > 0) * (t_b < 1) * fr
    A = mix(A, hx("241c1a") * br_h[..., None], 0.94 * br)
    H += 0.0005 * br * br_h

    # Natural chapped adult lips + wet gloss corner near drool
    L_lip = lip / max(float(D["Skin_lip"].max()), 1e-6)
    lm = ss(0.07, 0.16, L_lip)
    A = mix(A, hx("b86862"), 0.72 * lm)
    R = R * (1.0 - lm) + lm * 0.22

    # Dark horseshoe scalp fringe base
    sc = tg == T["scalp"]
    sc_c = mix(np.broadcast_to(hx("282628"), P.shape), hx("1e565e"), 0.30 * ss(-0.2, 0.8, noise(P, 110.0)))
    A = np.where(sc[..., None], sc_c, A)
    R = np.where(sc, 0.55, R)

    # Mouth interior & crooked gapped adult teeth!
    for k, c, r_ in (("mouth", "4e141c", 0.35), ("socket", "9e544a", 0.50), ("tongue", "c45264", 0.28)):
        w_ = tg == T[k]
        A = np.where(w_[..., None], hx(c) * (1 + 0.1 * noise(P, 200.0))[..., None], A)
        R = np.where(w_, r_, R)
    te = tg == T["teeth"]
    ta = np.arctan2(x, -(y + 0.085))
    # Prominent tooth gaps (classic goofy gapped adult grin!)
    gap = g2((ta / 0.21 + 0.5) % 1.0 - 0.5, 0.09) + g2(ta - 0.02, 0.04)
    t_col = np.broadcast_to(hx("ebe2c4"), P.shape) * (1.0 - 0.65 * np.clip(gap, 0, 1))[..., None]
    A = np.where(te[..., None], t_col, A)
    R = np.where(te, 0.18, R)
    ao = np.where(np.isin(tg, [T["teeth"], T["tongue"]]), 0.88, np.where(tg == T["mouth"], np.maximum(ao, 0.40), ao))

    # Hilarious asymmetrical googly eyes (wide white bloodshot-hint sclera + slightly off-center darting pupils!)
    for idx_e, (u0, px_off, py_off, ir_r) in enumerate((
        (0.60, 0.0018, 0.0012, 0.0046),   # right eye looking slightly inward/up
        (0.73, -0.0022, -0.0014, 0.0040),  # left eye looking slightly outward/down -> classic googly derp!
    )):
        X, Y = (uu - u0) / 0.055 * 0.0175, (vv - 0.79) / 0.055 * 0.0175
        r_e = np.hypot(X, Y)
        r_p = np.hypot(X - px_off, Y - py_off)
        E = (np.abs(uu - u0) < 0.06) & (np.abs(vv - 0.79) < 0.06)
        C = np.broadcast_to(hx("f8f5f0"), P.shape).copy()
        C = mix(C, hx("d87470"), 0.25 * ss(0.011, 0.017, r_e))
        I = mix(np.broadcast_to(hx("7a6852"), P.shape), hx("2c2018"), ss(0.002, ir_r, r_p))
        C = mix(C, I, ss(ir_r + 0.0002, ir_r - 0.0002, r_p))
        C = mix(C, hx("050508"), ss(ir_r * 0.56 + 0.0002, ir_r * 0.56 - 0.0002, r_p))
        C = mix(C, np.ones(3), 0.95 * ss(0.0013, 0.0009, np.hypot(X - px_off + 0.0016, Y - py_off - 0.0016)))
        A = np.where(E[..., None], C, A)
        R = np.where(E, 0.04, R)
        H = np.where(E, 0.0, H)
        ao = np.where(E, 1.0, ao)

    # Hair strips (4 cols): messy dark charcoal-brown roots -> vivid teal-blue tips (matching 2D concept 1:1!)
    x0, x1, y0, y1 = 0.545, 0.995, 0.01, 0.70
    HS = (uu > x0) & (uu < x1) & (vv > y0) & (vv < y1)
    cw = (x1 - x0) / 4.0
    k = np.clip(((uu - x0) / cw).astype(int), 0, 3)
    fu = ((uu - x0) / cw) % 1.0
    t = np.clip((vv - y0) / (y1 - y0), 0.0, 1.0)
    ln_ = nd.gaussian_filter(rng.normal(size=(44, N)), (1.5, 1.0), mode="wrap")
    ln_ /= ln_.std()
    sx = nd.map_coordinates(ln_, [t * 9.0 + 2.0 * k, uu * N + 5.0 * np.sin(t * 5.0 + k)], order=1, mode="wrap")
    fine = nd.gaussian_filter1d(rng.normal(size=N), 0.7)
    fine /= fine.std()
    sx = 0.7 * sx + 0.5 * np.broadcast_to(fine, (N, N))

    dark = mix(np.broadcast_to(hx("2e2826"), P.shape), hx("584c46"), 0.45 * ss(0.2, 1.5, sx))
    dark = mix(dark, hx("141212"), 0.55 * ss(0.2, 1.5, -sx))
    teal = mix(np.broadcast_to(hx("2496a0"), P.shape), hx("62d8dc"), 0.50 * ss(0.2, 1.5, sx))
    teal = mix(teal, hx("105660"), 0.55 * ss(0.2, 1.5, -sx))
    dye = ss(0.58, 0.22, t + 0.06 * sx + np.array([0.05, -0.05, 0.12, 0.0])[k])
    C = mix(dark, teal, dye)
    edge_sh = 1.0 - 0.28 * (np.abs(fu - 0.5) * 2.0) ** 2.0
    C *= edge_sh[..., None]
    A = np.where(HS[..., None], C, A)
    H = np.where(HS, 0.0009 * sx, H)
    R = np.where(HS, 0.48 - 0.06 * sx, R)
    ao = np.where(HS, 0.68 + 0.32 * ss(0.98, 0.72, t), ao)

    A = A * np.where(HS, 1.0, (0.46 + 0.54 * ss(0.04, 0.88, ao)))[..., None]
    mk = mask & ~HS
    nm = normal_from(H, P, mk, strength=1.5)
    hn = normal_from(H, np.stack([uu * 0.08 / cw, vv * 0.50 / (y1 - y0), vv * 0], -1), HS, strength=1.6)
    nm = np.where(HS[..., None], hn, nm)
    save("head_albedo", A)
    save("head_normal", nm * 0.5 + 0.5, N // 2)
    save("head_orm", np.stack([0.34 + 0.66 * ao, R, M], -1), N // 2)


def acc():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.modules.setdefault("mathutils", type(sys)("mathutils"))
    mu = sys.modules["mathutils"]
    mu.Vector = None
    b_ = type(sys)("mathutils.bvhtree")
    b_.BVHTree = None
    sys.modules["mathutils.bvhtree"] = b_
    from parts import RECT

    N = int(1024 * SC)
    vv, uu = np.meshgrid(1.0 - (np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
    A = np.ones((N, N, 3)) * 0.5
    H = np.zeros((N, N))
    R = np.ones((N, N)) * 0.65
    M = np.zeros((N, N))
    n1 = nd.gaussian_filter(rng.normal(size=(N, N)), 8.0, mode="wrap")
    n1 /= n1.std()
    n2 = nd.gaussian_filter(rng.normal(size=(N, N)), 1.6, mode="wrap")
    n2 /= n2.std()

    def put(k, c, h, r, m):
        x0, x1, y0, y1 = RECT[k]
        w = (uu >= x0) & (uu < x1) & (vv >= y0) & (vv < y1)
        u, v = (uu - x0) / (x1 - x0), (vv - y0) / (y1 - y0)
        f = lambda q: q(u, v) if callable(q) else q
        A[w] = np.broadcast_to(f(c), A.shape)[w]
        H[w] = np.broadcast_to(f(h), H.shape)[w]
        R[w] = np.broadcast_to(f(r), H.shape)[w]
        M[w] = np.broadcast_to(f(m), H.shape)[w]

    flat = lambda c: np.broadcast_to(hx(c), A.shape)

    # Tattered distressed cotton shirts (burnt orange torso, teal left sleeve, purple right sleeve) with moth holes & grime!
    def shirt_tex(base_hex, dark_hex):
        def fn(u, v):
            C = mix(flat(base_hex), hx(dark_hex), 0.35 * ss(-0.2, 1.3, n1))
            # Grime/fraying near tattered bottom hem (v near 0)
            C = mix(C, hx("4a3222"), 0.42 * ss(0.22, 0.0, v))
            # Small dark distressed moth holes!
            holes = ss(1.75, 2.15, n1 + 0.5 * n2) * (v < 0.70)
            C = mix(C, hx("261812"), 0.85 * holes)
            return C
        return fn

    put("shirt_orange", shirt_tex("e0862c", "9e4e14"), lambda u, v: 0.0008 * n2 + 0.0005 * n1, 0.80, 0.0)
    put("shirt_teal", shirt_tex("329c98", "1a6260"), lambda u, v: 0.0008 * n2 + 0.0005 * n1, 0.78, 0.0)
    put("shirt_purple", shirt_tex("7c50a8", "4a286e"), lambda u, v: 0.0008 * n2 + 0.0005 * n1, 0.78, 0.0)

    # Neon-lime glasses & webbed belt
    put("neon_green", lambda u, v: mix(flat("b4e826"), hx("d6ff48"), 0.30 * ss(0.2, 1.4, n1)), lambda u, v: 0.0004 * n2, 0.24, 0.05)
    put("silver", lambda u, v: mix(flat("dce2ec"), hx("8a96ac"), 0.35 * ss(-0.1, 1.3, n1)), 0.0, 0.16, 1.0)
    put("duct_tape", lambda u, v: mix(flat("a4aab4"), hx("747a84"), 0.35 * ss(0.0, 1.4, n1)), lambda u, v: 0.0005 * n2, 0.34, 0.35)
    put("pocket", lambda u, v: mix(flat("e6e0d4"), hx("b4aa98"), 0.35 * ss(0.0, 1.4, n1)), lambda u, v: 0.0006 * n2, 0.82, 0.0)

    # Mismatched wristbands: frayed coral-red right; lime-green + duct-tape patch left
    put("wrist_red", lambda u, v: mix(flat("d84c44"), hx("8e2620"), 0.35 * ss(-0.1, 1.3, n1)), lambda u, v: 0.0010 * n2, 0.86, 0.0)
    put("wrist_green", lambda u, v: mix(mix(flat("58b83a"), hx("9aa2ac"), ss(0.32, 0.36, u) * ss(0.68, 0.64, u)), hx("2c681c"), 0.25 * ss(0.1, 1.4, n1)), lambda u, v: 0.0009 * n2, 0.72, 0.10)

    # Slouchy yellow crew sock with twin purple stripes (right leg)
    def sock_y(u, v):
        C = mix(flat("e2c444"), hx("a88820"), 0.30 * ss(0.0, 1.3, n1))
        st = g2(np.abs(v - 0.78), 0.032) + g2(np.abs(v - 0.88), 0.032)
        return mix(C, hx("6c3c94"), 0.92 * np.clip(st, 0, 1))

    put("sock_yel", sock_y, lambda u, v: 0.0008 * np.sin(u * 140) + 0.0005 * n2, 0.86, 0.0)

    # Tall off-white polka-dot sock (left leg)
    def sock_d(u, v):
        C = mix(flat("e6dfd2"), hx("bdb4a4"), 0.28 * ss(0.0, 1.3, n1))
        du = ((u * 5.0) % 1.0) - 0.5
        dv = ((v * 6.0) % 1.0) - 0.5
        dots = ss(0.24, 0.18, np.hypot(du, dv))
        return mix(C, hx("d8463e"), 0.90 * dots)

    put("sock_dot", sock_d, lambda u, v: 0.0007 * n2, 0.85, 0.0)

    # Cyan orthopedic ankle brace + darker teal Velcro straps
    put("brace_cyan", lambda u, v: mix(flat("3ec4dc"), hx("208ca6"), 0.30 * ss(0.0, 1.3, n1)), lambda u, v: 0.0003 * n2, 0.26, 0.05)
    put("brace_strap", lambda u, v: mix(flat("1e7c96"), hx("104e62"), 0.35 * ss(0.0, 1.3, n1)), lambda u, v: 0.0007 * n2, 0.72, 0.0)

    # Beat-up mismatched sneakers!
    # Right sneaker: red canvas with yellow racing stripe & white toe cap
    def sh_r(u, v):
        C = mix(flat("d23632"), hx("881818"), 0.32 * ss(-0.1, 1.3, n1))
        stripe = g2(np.abs(v - 0.35), 0.055)
        C = mix(C, hx("e8c436"), 0.90 * stripe)
        C = mix(C, hx("ece6dc"), 0.92 * ss(0.20, 0.12, v))  # worn white toe cap/rand
        return mix(C, hx("4e3e34"), 0.32 * ss(0.15, 0.0, v))

    put("shoe_red", sh_r, lambda u, v: 0.0008 * n2, 0.62, 0.0)

    # Left sneaker: lime-green + purple panels + diagonal silver duct-tape repair patch!
    def sh_l(u, v):
        C = mix(flat("9cc44a"), hx("744c9e"), ss(0.45, 0.55, v))
        tape = g2(np.abs((u - 0.5) * 0.7 + (v - 0.45)), 0.075)
        C = mix(C, hx("a4acb8"), 0.92 * tape)
        return mix(C, hx("4c3e32"), 0.32 * ss(0.18, 0.0, v))

    put("shoe_lime", sh_l, lambda u, v: 0.0008 * n2, 0.60, 0.08)
    put("shoe_sole", lambda u, v: mix(flat("dcd4c4"), hx("7e7262"), 0.45 * ss(0.35, 0.0, v) + 0.25 * ss(0.1, 1.3, n1)), lambda u, v: 0.0012 * n2, 0.72, 0.0)
    put("lace", lambda u, v: mix(flat("e8dfd0"), hx("a49884"), 0.35 * ss(0.0, 1.3, n1)), lambda u, v: 0.0006 * n2, 0.80, 0.0)

    X = np.stack([uu * 0.42, vv * 0.42, vv * 0], -1)
    save("acc_albedo", A)
    save("acc_normal", normal_from(H, X, np.ones((N, N), bool), strength=1.6) * 0.5 + 0.5, N // 2)
    save("acc_orm", np.stack([np.ones((N, N)), R, M], -1), N // 2)


def glass():
    """RGBA texture: left half = translucent nerd eyeglass lenses w/ glint; right half = wet glistening drool!"""
    N = 512
    vv, uu = np.meshgrid(1.0 - (np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
    col = np.zeros((N, N, 3))
    alpha = np.zeros((N, N))

    # Left half (u < 0.5): crystal eyeglass lens with crisp white diagonal reflection streak!
    ml = uu < 0.5
    glint = g2(np.abs((uu * 2.0 - 0.35) + (vv - 0.65) * 0.7), 0.08)
    col_l = mix(np.broadcast_to(hx("d8f4ff"), (N, N, 3)), hx("ffffff"), 0.85 * glint)
    al_l = 0.14 + 0.36 * glint

    # Right half (u >= 0.5): wet translucent glistening drool strand + bright white specular highlight!
    shine = g2(np.abs(((uu - 0.5) * 2.0) - 0.32), 0.14)
    col_r = mix(np.broadcast_to(hx("e2f6ff"), (N, N, 3)), hx("ffffff"), 0.88 * shine)
    al_r = 0.64 + 0.28 * shine

    col = np.where(ml[..., None], col_l, col_r)
    alpha = np.where(ml, al_l, al_r)
    save("glass_albedo", np.dstack([col, np.clip(alpha, 0.10, 0.94)]))


def lash():
    N = 256
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    for i in range(32):
        u = (i + 0.5) / 32
        d.line([(u * N, N * 0.50), (u * N, N * 0.34)], fill=220, width=3)
    d.rectangle((0, int(N * 0.48), N, int(N * 0.52)), fill=240)
    a = np.asarray(im, float) / 255.0
    save("lash", np.dstack([np.ones((N, N, 3)) * 0.06, a]))


if __name__ == "__main__":
    body()
    head()
    acc()
    glass()
    lash()
    print("TEX DONE")

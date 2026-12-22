"""Stage 2 - 3D body-space PBR texture painter for Mama's 1-Year-Old Breakdance Prodigy.
Outputs {body,head,acc}_{albedo,normal,orm}.png, lash.png (RGBA)."""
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

rng = np.random.default_rng(77)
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


def normal_from(h, P, mask, strength=1.4):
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


METAL = 0.55


def save(name, img, size=None):
    img = np.nan_to_num(img, nan=0.5, posinf=1.0, neginf=0.0)
    if name.endswith("_orm"):
        img = img * [1.0, 1.0, METAL]
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
    if size and im.size[0] != size:
        im = im.resize((size, size), Image.BOX if name.endswith("orm") else Image.LANCZOS)
    im.save(os.path.join(OUT, name + ".png"), optimize=True)


def skin_base(P):
    # Warm soft golden-tan baby skin matching Pregnant Mama's family complexion!
    n1 = fbm(P, 28.0)
    n2 = noise(P, 140.0)
    base = np.broadcast_to(hx("dfa080"), P.shape).copy()
    base = mix(base, hx("be7c5e"), 0.22 * ss(-0.3, 0.9, n1))
    base = mix(base, hx("f5c5a8"), 0.22 * ss(0.2, 1.1, -n1))
    base = mix(base, hx("e08876"), 0.12 * ss(0.2, 1.0, n2))
    h = 0.000020 * n2
    return base, h


HEAD_TOP, EYE_Z, EYE_Y, NECK_Z, CHIN_Z, MOUTH_Z, WAIST_Z0, HEM_Z0, HEAD_CY0, ANKLE_Z0, DIAPER_TOP_Z0, TEE_HEM_Z0 = D["landmarks"]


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
    R = 0.52 + 0.03 * noise(P, 85.0)
    M = np.zeros_like(R)

    fr = y < -0.005
    nav = D["navel"]
    arm_sh, arm_el, arm_hd = D["arm"][0]

    # Cute chubby baby belly button, rosy baby elbows & knuckles
    nv_d = np.hypot(x - nav[0], z - nav[2])
    A = mix(A, hx("965844"), 0.62 * ss(0.009, 0.0025, nv_d) * fr)
    A = mix(A, hx("f8ceb6"), 0.25 * ss(0.015, 0.007, nv_d) * ss(0.004, 0.008, nv_d) * fr)
    hd_x = abs(float(arm_hd[0]))
    A = mix(A, hx("de8072"), 0.24 * ss(hd_x - 0.01, hd_x + 0.04, ax) * (z > WAIST_Z0))

    # --- 1. CRISP WHITE CROPPED BABY TEE
    tee_m = tg == T["tee"]
    t_fold = fbm(P * [2.0, 2.0, 3.0], 32.0)
    tee_c = mix(np.broadcast_to(hx("f4f2ee"), P.shape), hx("d2cfc8"), 0.28 * ss(0.1, 1.1, -t_fold))
    tee_c = mix(tee_c, hx("c6c2ba"), 0.30 * ss(TEE_HEM_Z0 + 0.012, TEE_HEM_Z0, z))
    A = np.where(tee_m[..., None], tee_c, A)
    H = np.where(tee_m, 0.00035 * t_fold + 0.00005 * noise(P, 180.0), H)
    R = np.where(tee_m, 0.78, R)

    # --- 2. PUFFY CRINKLED WHITE TODDLER DIAPER WAISTBAND
    dp_m = tg == T["diaper"]
    gath = np.sin(np.arctan2(x, -y) * 28.0)
    dp_c = mix(np.broadcast_to(hx("f6f5f2"), P.shape), hx("d4d6dc"), 0.32 * ss(-0.3, 0.9, gath) + 0.22 * ss(0.1, 1.0, -t_fold))
    # Subtle gathered elastic waist ridge near top of diaper
    dp_c = mix(dp_c, hx("cfd4dc"), 0.35 * g2(np.abs(z - (DIAPER_TOP_Z0 - 0.009)), 0.003))
    A = np.where(dp_m[..., None], dp_c, A)
    H = np.where(dp_m, 0.00045 * gath + 0.00025 * t_fold, H)
    R = np.where(dp_m, 0.84, R)

    # --- 3. PLUSH HOT-PINK VELOUR B-BOY SHORTS w/ TWIN WHITE SIDE STRIPES & WHITE HEM PIPING!
    sh_m = tg == T["shorts"]
    vel = fbm(P * [2.5, 2.5, 3.0], 36.0)
    vel_micro = noise(P, 240.0)
    pink = mix(np.broadcast_to(hx("e6367c"), P.shape), hx("9c1850"), 0.34 * ss(0.0, 1.1, -vel))
    pink = mix(pink, hx("ff7ab0"), 0.26 * ss(0.1, 1.2, vel))
    # Crisp twin vertical white racing stripes down BOTH outer thighs (|x| > 0.045, y near 0)!
    side_y = y - float(D["leg"][0][0][1])
    st_side = (g2(np.abs(side_y - 0.011), 0.0038) + g2(np.abs(side_y + 0.011), 0.0038)) * ss(0.055, 0.075, ax)
    # Crisp white athletic dolphin-hem piping along bottom edge of shorts!
    hem_z_local = HEM_Z0 + 0.014 * ss(0.055, 0.11, ax)
    hem_pipe = ss(0.011, 0.005, z - hem_z_local)
    # Waistband gather seam lines
    waist_st = g2(np.abs(z - (WAIST_Z0 - 0.010)), 0.0025)
    pink = mix(pink, hx("78123c"), 0.38 * waist_st)
    pink = mix(pink, hx("f6f4f0"), 0.94 * np.clip(st_side + hem_pipe, 0, 1))

    A = np.where(sh_m[..., None], pink, A)
    H = np.where(sh_m, 0.00055 * vel + 0.00010 * vel_micro + 0.00025 * hem_pipe, H)
    R = np.where(sh_m, 0.72 + 0.06 * vel_micro, R)

    # --- 4. FINGERLESS BLACK & LIME-GREEN BREAKDANCE GRIP GLOVES!
    gl_m = tg == T["glove"]
    hand_x = abs(float(arm_hd[0]))
    t_gl = ss(hand_x - 0.012, hand_x + 0.038, ax)
    # Black wrist Velcro cuff -> bright lime-green padded back-of-hand -> black palm/knuckle trim!
    gl_c = np.broadcast_to(hx("8cd432"), P.shape).copy()
    gl_c = mix(gl_c, hx("24262a"), 0.95 * (ss(0.28, 0.16, t_gl) + ss(0.84, 0.94, t_gl) + ss(-0.005, -0.018, y - float(arm_hd[1]))))
    # Knuckle reinforcement stitching
    kn_d = g2(np.abs(t_gl - 0.70), 0.04) * (y > float(arm_hd[1]) - 0.005)
    gl_c = mix(gl_c, hx("1c1e22"), 0.60 * kn_d)
    A = np.where(gl_m[..., None], gl_c, A)
    H = np.where(gl_m, 0.00025 * kn_d + 0.00008 * vel_micro, H)
    R = np.where(gl_m, 0.58, R)

    A = A * (0.48 + 0.52 * ss(0.04, 0.88, ao))[..., None]
    nm = normal_from(H, P, mask, strength=1.4)
    save("body_albedo", A)
    save("body_normal", nm * 0.5 + 0.5, N // 2)
    save("body_orm", np.stack([0.36 + 0.64 * ao, R, M], -1), N // 2)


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
    R = 0.48 + 0.03 * noise(P, 90.0)
    M = np.zeros_like(R)
    ex, ey, ez = D["eye"][0]
    ex = abs(float(ex))
    ey = float(ey)
    ez = float(ez)
    fr = y < (ey + 0.045)

    # Adorable rosy chubby toddler cheeks + cute button-nose blush + warm ear rim!
    cheek = fr * np.exp(-((ax - 0.034) / 0.020) ** 2 - ((z - (ez - 0.018)) / 0.014) ** 2)
    A = mix(A, hx("e87872"), 0.38 * cheek)
    A = mix(A, hx("e68074"), 0.28 * np.exp(-(x / 0.010) ** 2 - ((z - (ez - 0.016)) / 0.008) ** 2) * fr)
    ear_m = ss(0.052, 0.066, ax) * ss(ez - 0.030, ez - 0.008, z) * ss(ez + 0.024, ez + 0.004, z)
    A = mix(A, hx("d87a6e"), 0.32 * ear_m)

    # Expressive thick dark chestnut toddler eyebrows (left brow cocked slightly higher for prodigy swagger!)
    t_b = (ax - 0.006) / 0.030
    asym_b = np.where(x > 0, 0.0032, -0.0008)
    bz = ez + 0.0165 + asym_b + 0.0065 * np.sin(np.clip(t_b, 0, 1) * 2.6)
    bw = 0.0044 * (1.0 - 0.35 * np.clip(t_b, 0, 1) ** 2)
    br_h = 0.65 + 0.35 * noise(P * [5.0, 1.0, 1.5], 260.0)
    br = ss(bw + 0.0008, bw - 0.0005, np.abs(z - bz)) * (t_b > 0) * (t_b < 1) * fr
    A = mix(A, hx("362018") * br_h[..., None], 0.94 * br)
    H += 0.00045 * br * br_h

    # Soft rosy baby lips + subtle lid crease shading
    L_lip = lip / max(float(D["Skin_lip"].max()), 1e-6)
    lm = ss(0.07, 0.16, L_lip)
    A = mix(A, hx("d67474"), 0.72 * lm)
    R = R * (1.0 - lm) + lm * 0.24
    L_lid = lid / max(float(D["Skin_lid"].max()), 1e-6)
    A = mix(A, hx("a86658"), 0.28 * ss(0.10, 0.45, L_lid) * fr)

    # Dark chestnut brown + hot-pink streak scalp base
    sc = tg == T["scalp"]
    sc_c = mix(np.broadcast_to(hx("46281c"), P.shape), hx("d82874"), 0.28 * ss(0.2, 1.0, noise(P, 80.0)))
    A = np.where(sc[..., None], sc_c, A)
    R = np.where(sc, 0.54, R)

    # Mouth interior & adorable tiny pearly-white baby teeth (prominent front two baby teeth!)
    for k, c, r_ in (("mouth", "561620", 0.34), ("socket", "a86056", 0.48), ("tongue", "d86476", 0.26)):
        w_ = tg == T[k]
        A = np.where(w_[..., None], hx(c) * (1 + 0.08 * noise(P, 200.0))[..., None], A)
        R = np.where(w_, r_, R)
    te = tg == T["teeth"]
    ta = np.arctan2(x, -(y + 0.065))
    # Cute baby teeth: bright white front incisors, softly shadowed sides!
    front2 = ss(0.38, 0.18, np.abs(ta))
    gap = g2(ta, 0.03) + 0.5 * g2(np.abs(ta) - 0.17, 0.025)
    t_col = mix(np.broadcast_to(hx("f8f5ee"), P.shape), hx("5e1a24"), 0.55 * (1.0 - front2)) * (1.0 - 0.45 * np.clip(gap, 0, 1))[..., None]
    A = np.where(te[..., None], t_col, A)
    R = np.where(te, 0.14, R)
    ao = np.where(np.isin(tg, [T["teeth"], T["tongue"]]), 0.90, np.where(tg == T["mouth"], np.maximum(ao, 0.42), ao))

    # Big sparkling Pixar-style dark brown-amber toddler eyes w/ huge crisp glossy catchlights!
    for u0 in (0.60, 0.73):
        X, Y = (uu - u0) / 0.055 * 0.0175, (vv - 0.79) / 0.055 * 0.0175
        r_e = np.hypot(X, Y)
        ang_e = np.arctan2(Y, X)
        E = (np.abs(uu - u0) < 0.06) & (np.abs(vv - 0.79) < 0.06)
        C = np.broadcast_to(hx("fbf9f6"), P.shape).copy()
        C = mix(C, hx("d2b8b4"), 0.20 * ss(0.012, 0.0175, r_e))
        # Large soulful dark chocolate-amber baby iris!
        ir_r = 0.0082
        fib = 0.5 + 0.5 * np.sin(ang_e * 28.0)
        I = mix(np.broadcast_to(hx("5c321a"), P.shape), hx("2c140a"), 0.55 * fib + 0.55 * ss(ir_r * 0.65, ir_r, r_e))
        I = mix(I, hx("8c542c"), 0.45 * ss(0.0, -0.006, Y) * ss(ir_r, ir_r * 0.4, r_e))
        C = mix(C, I, ss(ir_r + 0.0003, ir_r - 0.0003, r_e))
        C = mix(C, hx("050406"), ss(ir_r * 0.52 + 0.0002, ir_r * 0.52 - 0.0002, r_e))
        # Big bright Pixar catchlights!
        C = mix(C, np.ones(3), 0.98 * ss(0.0024, 0.0015, np.hypot(X + 0.0024, Y - 0.0026)))
        C = mix(C, np.ones(3), 0.80 * ss(0.0012, 0.0006, np.hypot(X - 0.0022, Y + 0.0024)))
        A = np.where(E[..., None], C, A)
        R = np.where(E, 0.02, R)
        H = np.where(E, 0.0, H)
        ao = np.where(E, 1.0, ao)

    # Hair strips (4 cols): rich warm chestnut brown w/ vivid hot-pink Mama streaks!
    x0, x1, y0, y1 = 0.545, 0.995, 0.01, 0.70
    HS = (uu > x0) & (uu < x1) & (vv > y0) & (vv < y1)
    cw = (x1 - x0) / 4.0
    k = np.clip(((uu - x0) / cw).astype(int), 0, 3)
    fu = ((uu - x0) / cw) % 1.0
    t = np.clip((vv - y0) / (y1 - y0), 0.0, 1.0)
    ln_ = nd.gaussian_filter(rng.normal(size=(44, N)), (1.4, 0.9), mode="wrap")
    ln_ /= ln_.std()
    sx = nd.map_coordinates(ln_, [t * 9.0 + 2.0 * k, uu * N + 5.0 * np.sin(t * 5.0 + k)], order=1, mode="wrap")
    fine = nd.gaussian_filter1d(rng.normal(size=N), 0.7)
    fine /= fine.std()
    sx = 0.7 * sx + 0.5 * np.broadcast_to(fine, (N, N))

    brown = mix(np.broadcast_to(hx("543020"), P.shape), hx("8c563a"), 0.45 * ss(0.2, 1.5, sx))
    brown = mix(brown, hx("28140c"), 0.55 * ss(0.2, 1.5, -sx))
    pink_h = mix(np.broadcast_to(hx("ec2c82"), P.shape), hx("ff7ec0"), 0.48 * ss(0.2, 1.5, sx))
    pink_h = mix(pink_h, hx("961250"), 0.52 * ss(0.2, 1.5, -sx))
    # Cols 0 & 2 mostly chestnut brown w/ pink tips; Cols 1 & 3 vivid hot-pink streaks like Mama!
    is_pk = np.where((k == 1) | (k == 3), ss(0.82, 0.30, t + 0.06 * sx), ss(0.32, 0.08, t + 0.06 * sx))
    C = mix(brown, pink_h, is_pk)
    edge_sh = 1.0 - 0.26 * (np.abs(fu - 0.5) * 2.0) ** 2.0
    C *= edge_sh[..., None]
    A = np.where(HS[..., None], C, A)
    H = np.where(HS, 0.0009 * sx, H)
    R = np.where(HS, 0.42 - 0.06 * sx, R)
    ao = np.where(HS, 0.68 + 0.32 * ss(0.98, 0.70, t), ao)

    A = A * np.where(HS, 1.0, (0.48 + 0.52 * ss(0.04, 0.88, ao)))[..., None]
    mk = mask & ~HS
    nm = normal_from(H, P, mk, strength=1.4)
    hn = normal_from(H, np.stack([uu * 0.08 / cw, vv * 0.50 / (y1 - y0), vv * 0], -1), HS, strength=1.6)
    nm = np.where(HS[..., None], hn, nm)
    save("head_albedo", A)
    save("head_normal", nm * 0.5 + 0.5, N // 2)
    save("head_orm", np.stack([0.36 + 0.64 * ao, R, M], -1), N // 2)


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
    R = np.ones((N, N)) * 0.55
    M = np.zeros((N, N))
    n1 = nd.gaussian_filter(rng.normal(size=(N, N)), 8.0, mode="wrap")
    n1 /= n1.std()
    n2 = nd.gaussian_filter(rng.normal(size=(N, N)), 1.5, mode="wrap")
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

    # 6-panel stitched lime-green snapback crown + stitched hot-pink brim & strap!
    def cap_g(u, v):
        C = mix(flat("8ed83c"), hx("68aa1c"), 0.24 * ss(-0.1, 1.3, n1))
        # 6 vertical panel stitch seams + small embroidered vent eyelets!
        p_seam = g2(np.abs(((u * 6.0) % 1.0) - 0.5), 0.018)
        C = mix(C, hx("508414"), 0.55 * p_seam)
        vent = ss(0.032, 0.020, np.hypot((((u * 6.0 + 0.5) % 1.0) - 0.5) * 0.4, (v - 0.58)))
        C = mix(C, hx("36580e"), 0.65 * vent)
        return C

    put("cap_green", cap_g, lambda u, v: 0.00010 * n1 + 0.00004 * n2, 0.72, 0.0)

    def cap_p(u, v):
        C = mix(flat("ec4890"), hx("b41e64"), 0.24 * ss(-0.1, 1.3, n1))
        st = (g2(np.abs(v - 0.25), 0.02) + g2(np.abs(v - 0.55), 0.02)) * (np.sin(u * 140.0) > 0.0)
        return mix(C, hx("ff98c8"), 0.42 * np.clip(st, 0, 1))

    put("cap_pink", cap_p, lambda u, v: 0.00009 * n1 + 0.00003 * n2, 0.68, 0.0)

    # Satin-nylon lime-green track jacket torso w/ subtle sporty sheen & soft folds!
    put(
        "jacket_green",
        lambda u, v: mix(mix(flat("82cf2c"), hx("529414"), 0.28 * ss(-0.1, 1.3, n1)), hx("b6f062"), 0.22 * ss(0.2, 1.2, -n1)),
        lambda u, v: 0.00012 * n1 + 0.00003 * n2,
        0.44,
        0.04,
    )
    put("jacket_pink", lambda u, v: mix(flat("e83e88"), hx("b01c5e"), 0.26 * ss(-0.1, 1.3, n1)), lambda u, v: 0.00009 * n1, 0.48, 0.02)

    # Raglan track jacket sleeve: HOT PINK upper (v < 0.52) w/ TWIN CRISP WHITE RACING STRIPES -> LIME GREEN lower (v >= 0.52)!
    def sleeve_tex(u, v):
        pk = mix(flat("e83e88"), hx("ae1c5e"), 0.25 * ss(-0.1, 1.3, n1))
        gr = mix(flat("82cf2c"), hx("529414"), 0.25 * ss(-0.1, 1.3, n1))
        C = mix(pk, gr, ss(0.50, 0.55, v))
        # Twin crisp white athletic stripes running down the outer sleeve (u ~ 0.22..0.28 & 0.72..0.78)!
        st = (g2(np.abs(u - 0.22), 0.028) + g2(np.abs(u - 0.30), 0.028)) * ss(0.62, 0.50, v)
        C = mix(C, hx("f8f8f6"), 0.96 * np.clip(st, 0, 1))
        return C

    put("jacket_sleeve", sleeve_tex, lambda u, v: 0.00011 * n1 + 0.00003 * n2, 0.46, 0.03)

    # Knitted ribbed hot-pink bomber cuffs, hem & collar!
    put(
        "rib_pink",
        lambda u, v: mix(flat("e43680"), hx("9a1650"), 0.28 * (0.5 + 0.5 * np.sin(u * 120.0))),
        lambda u, v: 0.00018 * np.sin(u * 120.0) + 0.00005 * n2,
        0.78,
        0.0,
    )

    # Lustrous metallic gold Cuban link chain & crown pendant + bright silver zipper/clip!
    put("gold", lambda u, v: mix(flat("ffd048"), hx("c88a12"), 0.32 * ss(-0.1, 1.3, n1)), lambda u, v: 0.00004 * n2, 0.16, 1.0)
    put("silver", lambda u, v: mix(flat("e4eaf2"), hx("9aa6b8"), 0.30 * ss(-0.1, 1.3, n1)), 0.0, 0.14, 1.0)

    # Glossy hot-pink pacifier shield + milky translucent-white bulb nipple!
    put("paci_pink", lambda u, v: mix(flat("f24c9a"), hx("c82472"), 0.24 * ss(0.0, 1.3, n1)), 0.0, 0.22, 0.05)
    put("paci_nip", lambda u, v: mix(flat("eae6e2"), hx("c6c0bc"), 0.25 * ss(0.0, 1.3, n1)), 0.0, 0.18, 0.0)

    # Diaper lime-green Velcro tabs + crisp white drawstring + pink terry wrist sweatband!
    put("diaper_tab", lambda u, v: mix(flat("9ee048"), hx("72b022"), 0.25 * ss(0.0, 1.3, n1)), lambda u, v: 0.00008 * n2, 0.62, 0.0)
    put("white_trim", lambda u, v: mix(flat("f6f5f2"), hx("d6d4ce"), 0.22 * ss(0.0, 1.3, n1)), lambda u, v: 0.00008 * n2, 0.72, 0.0)
    put("wrist_pink", lambda u, v: mix(flat("eb3a86"), hx("a41856"), 0.32 * ss(-0.1, 1.3, n1)), lambda u, v: 0.00022 * np.sin(u * 130.0) + 0.00010 * n2, 0.86, 0.0)

    # Matte black neoprene knee-pad wraps + glossy molded lime-green protective knee shell!
    put("knee_black", lambda u, v: mix(flat("2a2c32"), hx("181a1e"), 0.34 * ss(0.0, 1.3, n1)), lambda u, v: 0.00010 * n2, 0.74, 0.0)
    put("knee_green", lambda u, v: mix(flat("82d42e"), hx("549a12"), 0.28 * ss(0.0, 1.3, n1)), lambda u, v: 0.00005 * n2, 0.26, 0.05)

    # Chunky pink, white & lime-green high-top breakdance sneakers (matching Mama's drip!)
    def shoe_pk(u, v):
        # White vamp/side panels + crisp hot-pink toe overlay, heel counter & upper ankle!
        C = mix(flat("f6f4f2"), hx("dcd8d4"), 0.18 * ss(0.0, 1.3, n1))
        pk = mix(flat("ee3c8a"), hx("b41a60"), 0.24 * ss(-0.1, 1.3, n1))
        # Pink lower mudguard & upper ankle collar!
        is_pk = np.clip(ss(0.24, 0.18, v) + ss(0.68, 0.74, v), 0, 1)
        C = mix(C, pk, is_pk)
        # Subtle white panel stitch lines
        st = (g2(np.abs(v - 0.26), 0.012) + g2(np.abs(v - 0.66), 0.012)) * (np.sin(u * 160.0) > 0.1)
        C = mix(C, hx("ffffff"), 0.65 * np.clip(st, 0, 1))
        return C

    put("shoe_pink", shoe_pk, lambda u, v: 0.00009 * n1 + 0.00005 * n2, 0.46, 0.0)
    put("shoe_white", lambda u, v: mix(flat("f6f5f2"), hx("dcd8d2"), 0.22 * ss(0.0, 1.3, n1)), lambda u, v: 0.00008 * n2, 0.52, 0.0)
    put(
        "shoe_sole",
        lambda u, v: mix(mix(flat("f2f0ec"), hx("d0ccc4"), 0.28 * ss(0.25, 0.0, v)), hx("ee408c"), 0.75 * g2(np.abs(v - 0.78), 0.04)),
        lambda u, v: 0.00018 * n2,
        0.64,
        0.0,
    )
    put("lace", lambda u, v: mix(flat("faf8f4"), hx("d8d4cc"), 0.22 * ss(0.0, 1.3, n1)), lambda u, v: 0.00014 * np.sin(u * 150.0), 0.76, 0.0)

    X = np.stack([uu * 0.42, vv * 0.42, vv * 0], -1)
    save("acc_albedo", A)
    save("acc_normal", normal_from(H, X, np.ones((N, N), bool), strength=1.2) * 0.5 + 0.5, N // 2)
    save("acc_orm", np.stack([np.ones((N, N)), R, M], -1), N // 2)


def lash():
    N = 256
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    for k in range(2):
        y0, y1 = (0, N // 2) if k == 0 else (N // 2, N)
        for i in range(48):
            x = int((i + 0.5) / 48 * N)
            L = int((0.34 + 0.44 * math.sin(math.pi * (i + 0.5) / 48)) * (N // 2))
            d.line([(x, y1), (x + int((i - 24) * 0.16), y1 - L)], fill=245, width=2)
    a = np.asarray(im, float) / 255.0
    rgb = np.zeros((N, N, 3))
    rgb[...] = hx("1e120e")
    save("lash", np.dstack([rgb, a]))


body()
head()
acc()
lash()
print("TEX DONE")

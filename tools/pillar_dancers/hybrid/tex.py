"""Stage 2 - 3D body-space PBR texture painter for Jeff x Living Patrick Hybrid.
Usage: python3 tex.py g.npz OUTDIR [scale]
Outputs {body,head,acc}_{albedo,normal,orm}.png, sheer_albedo.png (RGBA), lash.png (RGBA)."""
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

rng = np.random.default_rng(19)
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


def normal_from(h, P, mask, strength=1.0):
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


METAL = 0.38  # Compatibility renderer: keep partial metallic so highlights shine without turning black


def save(name, img, size=None):
    if name.endswith("_orm"):
        img = img * [1.0, 1.0, METAL]
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
    if size and im.size[0] != size:
        im = im.resize((size, size), Image.BOX if name.endswith("orm") else Image.LANCZOS)
    im.save(os.path.join(OUT, name + ".png"), optimize=True)


def skin_base(P):
    n1 = fbm(P, 26.0)
    n2 = noise(P, 110.0)
    base = np.broadcast_to(hx("f0be9c"), P.shape).copy()
    base = mix(base, hx("dc9874"), 0.28 * ss(-0.4, 0.8, n1))
    base = mix(base, hx("ffdac0"), 0.22 * ss(0.2, 1.1, -n1))
    base = mix(base, hx("e89e86"), 0.14 * ss(0.2, 1.0, n2))
    h = 0.00018 * n2
    return base, h


def patrick_spots(P, freq=38.0, thresh=0.72):
    """Raised living-Patrick bright yellow star-spot pattern in 3D space (smooth across UV seams!)."""
    # Grid of jittered 3D spot centers via wrapped Voronoi-like cell check
    Q = P * freq
    cell = np.floor(Q)
    frac = Q - cell - 0.5
    # Deterministic per-cell jitter in [-0.28, 0.28]
    h1 = np.sin(cell[..., 0] * 127.1 + cell[..., 1] * 311.7 + cell[..., 2] * 74.7) * 43758.5453
    h2 = np.sin(cell[..., 0] * 269.5 + cell[..., 1] * 183.3 + cell[..., 2] * 246.1) * 43758.5453
    h3 = np.sin(cell[..., 0] * 113.5 + cell[..., 1] * 271.9 + cell[..., 2] * 124.6) * 43758.5453
    jx = (h1 - np.floor(h1) - 0.5) * 0.52
    jy = (h2 - np.floor(h2) - 0.5) * 0.52
    jz = (h3 - np.floor(h3) - 0.5) * 0.52
    keep = ((h1 * 3.7) % 1.0) > (1.0 - thresh)
    d = np.sqrt((frac[..., 0] - jx) ** 2 + (frac[..., 1] - jy) ** 2 + (frac[..., 2] - jz) ** 2)
    r_spot = 0.17 + 0.08 * ((h2 * 5.3) % 1.0)
    return ss(r_spot + 0.035, r_spot - 0.025, d) * keep.astype(float)


HEAD_TOP, EYE_Z, EYE_Y, NECK_Z, CHIN_Z, MOUTH_Z, WAIST_Z0, HEM_Z0, TAIL_Z0, HEAD_CY0, ANKLE_Z0 = D["landmarks"]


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
    R = 0.45 + 0.06 * noise(P, 70.0)
    M = np.zeros_like(R)

    # Subtle twink torso contour (pectoral/rib shadow, slim abs, warm pink nipples, navel)
    fr = y < -0.02
    nav = D["navel"]
    # Nipples (subtle slim male)
    nip_z = float(WAIST_Z0 + 0.305)
    nip = np.exp(-((ax - 0.082) / 0.010) ** 2 - ((z - nip_z) / 0.009) ** 2) * fr
    A = mix(A, hx("c97b6d"), 0.65 * nip)
    H += 0.0010 * nip
    # Soft slim ab/linea alba definition
    ab = np.exp(-(x / 0.011) ** 2) * ss(WAIST_Z0 + 0.03, WAIST_Z0 + 0.09, z) * ss(nip_z - 0.02, nip_z - 0.10, z) * fr
    A = mix(A, hx("c48466"), 0.18 * ab)
    # Navel shadow
    nv_d = np.hypot(x - nav[0], z - nav[2])
    A = mix(A, hx("9e5e48"), 0.55 * ss(0.011, 0.003, nv_d) * fr)

    # Living-Patrick magenta-purple starfish skin gradient on FOREARMS/HANDS and LOWER CALVES/SHINS!
    arm_sh, arm_el, arm_hd = D["arm"][0]  # left arm in ORIG frame (+X)
    leg_hp, leg_kn, leg_an = D["leg"][0]  # left leg
    # Distance along arm from elbow toward hand (symmetric in |x|)
    u_arm = np.zeros_like(z)
    for arm_j in D["arm"]:
        sh, el, hd = arm_j
        v_ef = hd - el
        L_ef = max(np.linalg.norm(v_ef), 1e-4)
        proj = ((P - el) @ v_ef) / (L_ef * L_ef)
        perp = np.linalg.norm((P - el) - np.clip(proj, -0.3, 1.4)[..., None] * v_ef, axis=-1)
        near_arm = ss(0.11, 0.06, perp) * ss(-0.18, 0.42, proj)
        u_arm = np.maximum(u_arm, near_arm)

    # Lower calves/shins below knee (z < leg_kn[2])
    u_leg = ss(float(leg_kn[2]) + 0.02, float(leg_an[2]) + 0.12, z) * (ax < 0.28) * ss(float(leg_hp[2]), float(leg_kn[2]) + 0.04, z)
    # Subtle mottled organic starfish edge
    edge_n = 0.14 * fbm(P, 22.0)
    sf_m = np.clip(np.maximum(u_arm, u_leg) + edge_n * np.maximum(u_arm, u_leg) * 1.5, 0.0, 1.0)
    sf_m = ss(0.12, 0.72, sf_m)

    # Vibrant living Patrick magenta-purple starfish skin (matching patrick_front.png!)
    sf_col = mix(np.broadcast_to(hx("c428a4"), P.shape), hx("9c1882"), 0.40 * ss(-0.3, 0.8, fbm(P, 30.0)))
    sf_col = mix(sf_col, hx("e850c8"), 0.25 * ss(0.2, 1.0, noise(P, 60.0)))
    spots_b = patrick_spots(P, freq=34.0, thresh=0.72) * ss(0.25, 0.65, sf_m)
    sf_col = mix(sf_col, hx("ffe628"), 0.95 * spots_b)

    A = mix(A, sf_col, sf_m)
    H += sf_m * (0.00045 * noise(P, 85.0) + 0.0022 * spots_b)
    R = R * (1.0 - 0.30 * sf_m) + 0.34 * sf_m

    # Also scatter subtle yellow starfish freckles on outer upper shoulders/collarbones (like v5!)
    sh_fr = ss(0.14, 0.20, ax) * ss(float(arm_sh[2]) - 0.06, float(arm_sh[2]) + 0.04, z) * (1.0 - sf_m)
    sh_sp = patrick_spots(P, freq=42.0, thresh=0.55) * sh_fr
    A = mix(A, hx("ffd836"), 0.65 * sh_sp)
    H += 0.0008 * sh_sp

    # Metallic iridescent cyan-to-magenta booty shorts (matching v5's exact ombre!)
    sh_mask = tg == T["shorts"]
    t_sh = np.clip((z - HEM_Z0) / max(WAIST_Z0 - HEM_Z0, 0.05), 0.0, 1.0)
    # Iridescent sheen shift by surface angle + subtle fabric ripples
    ang_sh = np.arctan2(x, -y)
    irid = 0.5 + 0.5 * np.sin(ang_sh * 2.0 + t_sh * 3.5 + 0.6 * fbm(P, 18.0))
    sh_c = mix(np.broadcast_to(hx("d436b8"), P.shape), hx("38d6f0"), ss(0.18, 0.82, t_sh))
    sh_c = mix(sh_c, hx("b896ff"), 0.38 * irid)
    sh_c = mix(sh_c, hx("ff88dc"), 0.24 * (1.0 - t_sh) * irid)
    # Subtle side seam & front fly stitch lines
    seam_f = g2(x, 0.0022) * (y < 0) * (z > HEM_Z0 + 0.03) * (z < WAIST_Z0 - 0.01)
    seam_s = g2(y, 0.0028) * (ax > 0.12)
    hem_st = g2(z - (HEM_Z0 + 0.018), 0.0025)
    stitch = np.maximum(np.maximum(seam_f, seam_s), hem_st)
    sh_c = mix(sh_c, hx("ff64a8"), 0.45 * stitch)

    A = np.where(sh_mask[..., None], sh_c, A)
    H = np.where(sh_mask, 0.0005 * fbm(P, 45.0) - 0.0007 * stitch, H)
    R = np.where(sh_mask, 0.22 + 0.06 * noise(P, 90.0), R)
    M = np.where(sh_mask, 0.85, M)

    A = A * (0.64 + 0.36 * ss(0.05, 0.85, ao))[..., None]
    nm = normal_from(H, P, mask)
    save("body_albedo", A)
    save("body_normal", nm * 0.5 + 0.5, N // 2)
    save("body_orm", np.stack([0.38 + 0.62 * ao, R, M], -1), N // 2)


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
    R = 0.44 + 0.05 * noise(P, 80.0)
    M = np.zeros_like(R)
    ex, ey, ez = D["eye"][0]  # left eye (+X)
    ex = abs(float(ex))
    ey = float(ey)
    ez = float(ez)
    fr = y < (ey + 0.045)

    # Living-Patrick magenta-purple starfish skin patches on POINTED EARS, CHEEKBONES, TEMPLES, JAWLINE & NECK SIDES!
    # Sweeps organically from the outer face/ears toward the cheekbones (just like v5, in living Patrick's magenta + yellow spots!)
    ear_m = ss(0.058, 0.078, ax) * ss(ez - 0.065, ez - 0.030, z) * ss(ez + 0.045, ez + 0.015, z)
    cheek_m = ss(0.044, 0.072, ax + 0.008 * fbm(P, 35.0)) * ss(CHIN_Z - 0.03, ez - 0.010, z) * ss(ez + 0.045, ez - 0.005, z) * (y < ey + 0.11)
    neck_sf = ss(0.038, 0.062, ax) * ss(ez - 0.065, CHIN_Z - 0.035, z)
    sf_face = np.clip(np.maximum(ear_m, np.maximum(cheek_m * 0.85, neck_sf * 0.70)), 0.0, 1.0)
    sf_face = ss(0.18, 0.75, sf_face) * (tg == T["skin"])

    sf_col = mix(np.broadcast_to(hx("c82ca8"), P.shape), hx("9c1882"), 0.35 * ss(-0.3, 0.8, fbm(P, 42.0)))
    spots_f = patrick_spots(P, freq=62.0, thresh=0.72) * ss(0.20, 0.65, sf_face)
    # Plus signature yellow freckles on cheekbones right near the starfish transition
    cheek_freck = patrick_spots(P, freq=88.0, thresh=0.55) * fr * ss(0.034, 0.058, ax) * ss(ez - 0.035, ez - 0.005, z) * ss(ez + 0.012, ez - 0.008, z)
    sf_col = mix(sf_col, hx("ffe628"), 0.92 * spots_f)

    A = mix(A, sf_col, sf_face)
    A = mix(A, hx("ffe438"), 0.80 * cheek_freck)
    H += sf_face * (0.0003 * noise(P, 100.0) + 0.0016 * spots_f) + 0.0008 * cheek_freck
    R = R * (1.0 - 0.20 * sf_face) + 0.34 * sf_face

    # Sculpted glam blush, contour & nose highlight
    A = mix(A, hx("e85086"), 0.32 * np.exp(-((ax - 0.042) / 0.016) ** 2 - ((z - (ez - 0.022)) / 0.011) ** 2) * fr)
    A = mix(A, hx("ffe0c6"), 0.36 * np.exp(-(x / 0.0045) ** 2) * (z > ez - 0.032) * (z < ez + 0.012) * fr)

    # Glam eyeshadow (vibrant purple-pink / gold shimmer) + bold winged black eyeliner (matching v5 + Jeff!)
    dx, dz = ax - ex, z - ez
    near = fr & (np.abs(dx) < 0.036) & (tg == T["skin"])
    sh_eye = np.exp(-np.clip(np.abs(dx - 0.003) / 0.022, 0, 9) ** 4) * ss(-0.002, 0.004, dz) * ss(0.019 + 0.12 * np.clip(dx, 0, 1), 0.009, dz) * near
    A = mix(A, hx("c65cff"), 0.65 * sh_eye)
    core = np.maximum(ss(0.0008, 0.0035, lid) * near, sh_eye * ss(0.013, 0.007, dz))
    shim = ss(1.1, 1.8, noise(P, 2400.0))
    A = mix(A, hx("ff48b0"), 0.72 * core)
    A = mix(A, hx("ffe878"), 0.65 * core * shim)
    R = R * (1.0 - 0.45 * core)
    # Lower waterline + dramatic winged cat-eye liner
    A = mix(A, hx("160c14"), 0.70 * near * np.exp(-((dz + 0.0080 - 8 * dx * dx) / 0.0017) ** 2) * ss(0.020, 0.011, np.abs(dx)))
    wl = 0.0038 + 0.44 * (dx - 0.015)
    wing = near * (dx > 0.012) * (dx < 0.031) * ss(0.0024, 0.0014, np.abs(dz - wl) + 0.0015 * ss(0.017, 0.031, dx))
    A = mix(A, hx("08080c"), 0.96 * wing)

    # Jeff's sharp arched dark eyebrows
    t_b = (ax - 0.012) / 0.042
    bz = ez + 0.0185 + 0.0125 * np.sin(np.clip(t_b, 0, 1) * 2.15) - 0.005 * np.clip(t_b, 0, 1) ** 2
    bw = 0.0036 * (1.0 - 0.65 * np.clip(t_b, 0, 1) ** 2)
    br = ss(bw + 0.0007, bw - 0.0005, np.abs(z - bz)) * (t_b > 0) * (t_b < 1) * fr
    A = mix(A, hx("2e1e14"), 0.94 * br)
    H += 0.00035 * br

    # Full glossy rose-berry lips
    L_lip = lip / max(float(D["Skin_lip"].max()), 1e-6)
    lm = ss(0.07, 0.16, L_lip)
    ln = lm * ss(0.36, 0.20, L_lip)
    A = mix(A, hx("e0467e"), 0.92 * lm)
    A = mix(A, hx("8f1e4c"), 0.72 * ln)
    A = mix(A, hx("ffa6cc"), 0.30 * lm * ss(0.5, 0.9, L_lip))
    R = R * (1.0 - lm) + lm * 0.12

    # Jeff's signature crisp small pointed chin goatee (matching v5 & Jeff!)
    gt_w = 0.014 * ss(CHIN_Z - 0.006, MOUTH_Z - 0.016, z) + 0.004
    gt = fr * (z > CHIN_Z - 0.008) * (z < MOUTH_Z - 0.013) * ss(gt_w + 0.003, gt_w - 0.002, ax)
    gt_hair = 0.75 + 0.25 * noise(P * [3.5, 1.0, 0.8], 180.0)
    A = mix(A, hx("3d2a1c") * gt_hair[..., None], 0.90 * gt)
    H += 0.0003 * gt * gt_hair

    # Scalp blonde base (with lime-green tint at lower back nape) so zero bald gaps peek under 3D hair locks
    sc = tg == T["scalp"]
    sc_nape = ss(ez - 0.01, ez - 0.06, z) * (y > HEAD_CY0 + 0.02)
    sc_col = mix(np.broadcast_to(hx("f0d27a"), P.shape), hx("58ec44"), sc_nape)
    sc_col *= (0.88 + 0.16 * noise(P, 95.0))[..., None]
    A = np.where(sc[..., None], sc_col, A)
    R = np.where(sc, 0.42, R)

    # Mouth interior, sockets, tongue, teeth (bright clean buck-tooth smile!)
    for k, c, r_ in (("mouth", "7a2230", 0.35), ("socket", "c06a5c", 0.5), ("tongue", "d85a70", 0.3)):
        w_ = tg == T[k]
        A = np.where(w_[..., None], hx(c) * (1 + 0.1 * noise(P, 200.0))[..., None], A)
        R = np.where(w_, r_, R)
    te = tg == T["teeth"]
    A = np.where(te[..., None], hx("faf6ec"), A)
    R = np.where(te, 0.14, R)
    ao = np.where(np.isin(tg, [T["teeth"], T["tongue"]]), 0.92, np.where(tg == T["mouth"], np.maximum(ao, 0.45), ao))

    # Eyes: vibrant living-Patrick golden-yellow / chartreuse glam irises with crisp catchlights!
    for u0 in (0.60, 0.73):
        X, Y = (uu - u0) / 0.055 * 0.0165, (vv - 0.79) / 0.055 * 0.0165
        r = np.hypot(X, Y)
        an = np.arctan2(Y, X)
        E = (np.abs(uu - u0) < 0.06) & (np.abs(vv - 0.79) < 0.06)
        fib = np.interp(((an + math.pi) / (2 * math.pi) * 512) % 512, np.arange(513), np.r_[(f_ := nd.gaussian_filter1d(rng.normal(size=512), 2, mode="wrap") * 2.5), f_[0]])
        C = np.broadcast_to(hx("f6f2f0"), P.shape).copy()
        C = mix(C, hx("d87a80"), 0.25 * ss(0.010, 0.016, r))
        ir = 0.0068
        # Bright golden-yellow -> lime-gold iris (fusing living Patrick's yellow spots/lime vibes + v5's glowing eyes!)
        I = mix(np.broadcast_to(hx("ffee38"), P.shape), hx("88d824"), ss(0.0032, 0.0064, r)) * (1.0 + 0.18 * fib)[..., None]
        I = mix(I, hx("fff6a8"), 0.45 * ss(0.0038, 0.0026, r))
        I = mix(I, hx("1c2808"), 0.90 * ss(0.0056, 0.0067, r))
        C = mix(C, I, ss(ir + 0.0002, ir - 0.0002, r))
        C = mix(C, hx("040406"), ss(0.0029, 0.0025, r))
        for hx0, hy0, hr, hv in ((-0.0022, 0.0026, 0.0014, 1.0), (0.0020, -0.0021, 0.0007, 0.85)):
            C = mix(C, np.ones(3), hv * ss(hr + 0.0002, hr - 0.0002, np.hypot(X - hx0, Y - hy0)))
        C *= (1.0 - 0.34 * ss(0.002, 0.011, Y))[..., None]
        A = np.where(E[..., None], C, A)
        R = np.where(E, 0.05, R)
        H = np.where(E, 0.0, H)
        M = np.where(E, 0.0, M)
        ao = np.where(E, 1.0, ao)

    # Hair strips (4 columns): 0,1 = sunlit golden-platinum blonde; 2,3 = blonde roots -> living Patrick lime-green tips!
    x0, x1, y0, y1 = 0.545, 0.995, 0.01, 0.70
    HS = (uu > x0) & (uu < x1) & (vv > y0) & (vv < y1)
    cw = (x1 - x0) / 4.0
    k = np.clip(((uu - x0) / cw).astype(int), 0, 3)
    fu = ((uu - x0) / cw) % 1.0
    t = np.clip((vv - y0) / (y1 - y0), 0.0, 1.0)  # t=1 root, t=0 tip
    ln_ = nd.gaussian_filter(rng.normal(size=(40, N)), (1.6, 1.1), mode="wrap")
    ln_ /= ln_.std()
    sx = nd.map_coordinates(ln_, [t * 9.0 + 2.0 * k, uu * N + 5.0 * np.sin(t * 5.0 + k)], order=1, mode="wrap")
    fine = nd.gaussian_filter1d(rng.normal(size=N), 0.7)
    fine /= fine.std()
    sx = 0.7 * sx + 0.5 * np.broadcast_to(fine, (N, N))

    blonde = mix(np.broadcast_to(hx("f0d07c"), P.shape), hx("fff0b4"), 0.50 * ss(0.1, 1.5, sx))
    blonde = mix(blonde, hx("b88c42"), 0.50 * ss(0.2, 1.6, -sx))
    blonde = mix(blonde, hx("c69c52"), 0.35 * ss(0.84, 1.0, t))  # warmer golden roots

    lime = mix(np.broadcast_to(hx("48e63a"), P.shape), hx("a4ff5c"), 0.50 * ss(0.2, 1.5, sx))
    lime = mix(lime, hx("1c9a26"), 0.55 * ss(0.2, 1.5, -sx))
    # Only columns 2 and 3 get the lime-green nape dip-dye!
    dye = ss(0.58, 0.24, t + 0.05 * sx) * (k >= 2).astype(float)
    C = mix(blonde, lime, dye)
    C *= (1.0 + 0.10 * np.cos(fu * 4 * math.pi))[..., None]
    A = np.where(HS[..., None], C, A)
    H = np.where(HS, 0.00055 * sx, H)
    R = np.where(HS, 0.34 - 0.05 * sx, R)
    M = np.where(HS, 0.0, M)
    ao = np.where(HS, 0.80 + 0.20 * ss(0.98, 0.80, t), ao)

    A = A * np.where(HS, 1.0, (0.64 + 0.36 * ss(0.05, 0.85, ao)))[..., None]
    mk = mask & ~HS
    nm = normal_from(H, P, mk)
    hn = normal_from(H, np.stack([uu * 0.10 / cw, vv * 0.55 / (y1 - y0), vv * 0], -1), HS)
    nm = np.where(HS[..., None], hn, nm)
    save("head_albedo", A)
    save("head_normal", nm * 0.5 + 0.5, N // 2)
    save("head_orm", np.stack([0.38 + 0.62 * ao, R, M], -1), N // 2)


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
    R = np.ones((N, N)) * 0.45
    M = np.zeros((N, N))
    n1 = nd.gaussian_filter(rng.normal(size=(N, N)), 8.0, mode="wrap")
    n1 /= n1.std()
    n2 = nd.gaussian_filter(rng.normal(size=(N, N)), 1.4, mode="wrap")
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

    # Living Patrick vibrant magenta-purple starfish texture (crown + tail) with tactile skin bumps
    put(
        "starfish",
        lambda u, v: mix(mix(flat("c828a8"), hx("96147e"), 0.38 * ss(-0.3, 1.2, n1)), hx("f05ed4"), 0.25 * ss(0.3, 1.5, n2)),
        lambda u, v: 0.0014 * n2 + 0.0008 * n1,
        lambda u, v: 0.34 + 0.06 * n1,
        0.0,
    )
    # Bright living-Patrick sunshine yellow raised bumps
    put("spot", lambda u, v: mix(flat("ffe826"), hx("ffc010"), 0.30 * ss(0.0, 1.4, n1)), lambda u, v: 0.0012 * n2, 0.28, 0.0)
    # Pale pink/cream starfish suckers
    put("sucker", lambda u, v: mix(flat("ffd6ec"), hx("ff9ec8"), 0.35 * ss(0.0, 1.4, n1)), lambda u, v: 0.0008 * n2, 0.30, 0.0)
    # Lustrous iridescent pearl
    put("pearl", lambda u, v: mix(flat("fff8fc"), hx("f0d8ee"), 0.35 * ss(0.0, 1.3, n1)), 0.0, 0.12, 0.15)
    # Polished metallic silver (brooch, earrings, lip ring, hip chains, D-rings, boot eyelets)
    put("silver", lambda u, v: mix(flat("eef2f8"), hx("c4d0e2"), 0.25 * ss(0.0, 1.4, n1)), 0.0, 0.14, 1.0)
    # Satin coral-hot-pink waistband, belt loops, wrist cuffs, cutout trim
    put(
        "coral",
        lambda u, v: mix(flat("ff688c"), hx("ff98ae"), 0.30 * ss(0.1, 1.4, n1)),
        lambda u, v: 0.0004 * n2,
        0.34,
        0.08,
    )
    # Flowing coral-to-peach silk side sash (matching v5!)
    put(
        "sash",
        lambda u, v: mix(mix(flat("ff6a8a"), hx("ffaa7e"), ss(0.15, 0.85, v)), hx("ffd4b0"), 0.35 * ss(0.4, 1.4, n1)),
        lambda u, v: 0.0005 * np.sin(u * 20.0) + 0.0003 * n2,
        0.28,
        0.05,
    )
    # Glossy hot-pink manicure nails
    put("nail", lambda u, v: mix(flat("ff3898"), hx("ffa6d6"), 0.35 * ss(0.4, 1.0, v)), 0.0, 0.06, 0.05)

    # Sleek glossy white lace-up ankle boot upper with lime-green accent collar/heel panel (v5!)
    def boot_w(u, v):
        C = mix(flat("f8f7fc"), hx("d6d8e6"), 0.22 * ss(0.1, 1.4, n1))
        # Subtle panel stitching lines
        st = g2(np.abs(v - 0.35), 0.010) + g2(np.abs(v - 0.88), 0.010)
        C = mix(C, hx("b8bcd0"), 0.45 * st)
        # Lime-green/mint heel accent stripe near back seam (u near 0 or 1, v mid)
        heel_acc = (ss(0.12, 0.06, u) + ss(0.88, 0.94, u)) * ss(0.15, 0.22, v) * ss(0.68, 0.60, v)
        C = mix(C, hx("48e66c"), 0.92 * np.clip(heel_acc, 0, 1))
        return C

    put("boot_white", boot_w, lambda u, v: 0.0003 * n2, 0.24, 0.04)

    # Translucent glowing hot-pink/coral platform sole & block heel (matching v5!)
    def boot_p(u, v):
        C = mix(flat("ff4684"), hx("ff98b6"), ss(0.25, 0.90, v))
        C = mix(C, hx("ff1e68"), 0.45 * ss(0.35, 0.05, v))
        C = mix(C, hx("ffc8dc"), 0.30 * ss(0.4, 1.4, n1))
        return C

    put("boot_pink", boot_p, lambda u, v: 0.0018 * (np.sin(u * 2 * math.pi * 36) > 0) * (v < 0.25), 0.14, 0.06)

    # Bright lime-green / mint boot laces & pull tab
    put(
        "boot_lace",
        lambda u, v: mix(flat("4ee872"), hx("a2ff96"), 0.35 * (np.sin(u * 160) > 0)),
        lambda u, v: 0.0006 * np.sin(u * 180),
        0.50,
        0.0,
    )

    X = np.stack([uu * 0.42, vv * 0.42, vv * 0], -1)
    save("acc_albedo", A)
    save("acc_normal", normal_from(H, X, np.ones((N, N), bool)) * 0.5 + 0.5, N // 2)
    save("acc_orm", np.stack([np.ones((N, N)), R, M], -1), N // 2)


def sheer():
    """Pearlescent translucent pink-lavender sheer chiffon for off-the-shoulder bolero (RGBA)."""
    N = 512
    vv, uu = np.meshgrid(1.0 - (np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
    n1 = nd.gaussian_filter(rng.normal(size=(N, N)), 10.0, mode="wrap")
    n1 /= n1.std()
    # Delicate iridescent pink-pearl sheen
    col = mix(np.broadcast_to(hx("ffd4ec"), (N, N, 3)), hx("e6dcff"), 0.45 * (0.5 + 0.5 * np.sin(uu * 6.0 + vv * 5.0 + 0.8 * n1)))
    col = mix(col, hx("ffffff"), 0.28 * ss(0.4, 1.5, n1))
    # Subtle micro-chiffon weave + slightly denser hem edges
    edge = np.maximum(ss(0.06, 0.01, vv), ss(0.94, 0.99, vv))
    alpha = 0.32 + 0.07 * (0.5 + 0.5 * np.sin(uu * 140) * np.sin(vv * 140)) + 0.22 * edge
    rgba = np.dstack([col, np.clip(alpha, 0.22, 0.65)])
    save("sheer_albedo", rgba)


def lash():
    N = 512
    S_ = 4
    W_ = N * S_
    im = Image.new("L", (W_, W_), 0)
    d = ImageDraw.Draw(im)
    for i in range(52):
        u = (i + 0.5) / 52
        L_ = (0.24 + 0.20 * (i % 3 == 0)) * (0.7 + 0.5 * u)
        c = 0.018 * rng.uniform(-1, 1) + 0.032
        pts = [(u * W_, W_ * 0.5), ((u + c * 0.4) * W_, W_ * (0.5 - L_ * 0.5)), ((u + c) * W_, W_ * (0.5 - L_))]
        for k in range(20):
            t = k / 19.0
            a = (1 - t) ** 2 * pts[0][0] + 2 * (1 - t) * t * pts[1][0] + t ** 2 * pts[2][0]
            b = (1 - t) ** 2 * pts[0][1] + 2 * (1 - t) * t * pts[1][1] + t ** 2 * pts[2][1]
            r = 14 * (1 - t) + 3 * t
            d.ellipse((a - r, b - r, a + r, b + r), fill=255)
    d.rectangle((0, W_ * 0.45, W_, W_ * 0.50), fill=255)
    for i in range(24):
        u = (i + 0.5) / 24
        d.line([(u * W_, W_ * 0.52), ((u + 0.01) * W_, W_ * 0.74)], fill=255, width=12)
    d.rectangle((0, W_ * 0.505, W_, W_ * 0.53), fill=255)
    a = np.asarray(im.resize((N, N), Image.LANCZOS), float) / 255.0
    save("lash", np.dstack([np.ones((N, N, 3)) * 0.02, a]))


if __name__ == "__main__":
    body()
    head()
    acc()
    sheer()
    lash()
    print("TEX DONE")

"""Stage 2 - High-detail 3D body-space PBR texture painter for Jeff x Living Patrick Hybrid.
Usage: python3 tex.py g.npz OUTDIR [scale]
Outputs high-contrast anatomical skin, bumpy tactile starfish skin, rich dimensional blonde/lime hair,
metallic stitched ombre shorts, paneled white leather boots, glossy jelly-pink heels, and iridescent sheer organza."""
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

rng = np.random.default_rng(29)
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


METAL = 0.42  # Compatibility renderer balance: bright sheen without turning black


def save(name, img, size=None):
    img = np.nan_to_num(img, nan=0.5, posinf=1.0, neginf=0.0)
    if name.endswith("_orm"):
        img = img * [1.0, 1.0, METAL]
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
    if size and im.size[0] != size:
        im = im.resize((size, size), Image.BOX if name.endswith("orm") else Image.LANCZOS)
    im.save(os.path.join(OUT, name + ".png"), optimize=True)


def skin_base(P):
    """Rich warm peach-tan stylized human skin with fine pore grain & warm subsurface micro-variation."""
    n1 = fbm(P, 24.0)
    n2 = noise(P, 130.0)
    pores = noise(P, 340.0)
    base = np.broadcast_to(hx("d99a76"), P.shape).copy()
    base = mix(base, hx("b66c4e"), 0.34 * ss(-0.3, 0.9, n1))
    base = mix(base, hx("f2c4a4"), 0.28 * ss(0.15, 1.1, -n1))
    base = mix(base, hx("d67e6a"), 0.18 * ss(0.2, 1.0, n2))
    h = 0.00024 * n2 + 0.00014 * pores
    return base, h


def patrick_spots(P, freq=36.0, thresh=0.72):
    """Raised living-Patrick yellow tubercles + recessed dark halo ring in 3D space."""
    Q = P * freq
    cell = np.floor(Q)
    frac = Q - cell - 0.5
    h1 = np.sin(cell[..., 0] * 127.1 + cell[..., 1] * 311.7 + cell[..., 2] * 74.7) * 43758.5453
    h2 = np.sin(cell[..., 0] * 269.5 + cell[..., 1] * 183.3 + cell[..., 2] * 246.1) * 43758.5453
    h3 = np.sin(cell[..., 0] * 113.5 + cell[..., 1] * 271.9 + cell[..., 2] * 124.6) * 43758.5453
    jx = (h1 - np.floor(h1) - 0.5) * 0.50
    jy = (h2 - np.floor(h2) - 0.5) * 0.50
    jz = (h3 - np.floor(h3) - 0.5) * 0.50
    keep = ((h1 * 3.7) % 1.0) > (1.0 - thresh)
    d = np.sqrt((frac[..., 0] - jx) ** 2 + (frac[..., 1] - jy) ** 2 + (frac[..., 2] - jz) ** 2)
    r_spot = 0.18 + 0.08 * ((h2 * 5.3) % 1.0)
    core = ss(r_spot + 0.03, r_spot - 0.03, d) * keep.astype(float)
    halo = ss(r_spot + 0.12, r_spot + 0.02, d) * (1.0 - core) * keep.astype(float)
    return core, halo


HEAD_TOP, EYE_Z, EYE_Y, NECK_Z, CHIN_Z, MOUTH_Z, WAIST_Z0, HEM_Z0, TAIL_Z0, HEAD_CY0, ANKLE_Z0 = D["landmarks"]


def body():
    N = int(1536 * SC)  # Crisp high-res body PBR map!
    m0 = D["Skin_mat"] == 0
    (P, no, ao), tg = raster(D["Skin_uv"][m0], [D["Skin_o"][m0], D["Skin_n"][m0], D["Skin_ao"][m0]], D["Skin_tag"][m0], N)
    mask = tg >= 0
    P = fill(P, mask)
    ao = fill(ao, mask)[..., 0]
    tg = fill(tg, mask)
    x, y, z = [P[..., i].astype(float) for i in range(3)]
    ax = np.abs(x)

    A, H = skin_base(P)
    R = 0.44 + 0.06 * noise(P, 85.0)
    M = np.zeros_like(R)

    fr = y < -0.01
    bk = y > 0.02
    nav = D["navel"]
    arm_sh, arm_el, arm_hd = D["arm"][0]
    leg_hp, leg_kn, leg_an = D["leg"][0]

    # --- Sculpted Anatomical Shading (collarbones, neck hollow, pecs, ribs, abs, iliac V, back spine, knee/elbow warmth!)
    sh_z = float(arm_sh[2])
    nip_z = sh_z - 0.155
    # Collarbone ridges & hollows (above & below clavicles)
    clav_z = sh_z + 0.042 + 0.12 * ax
    clav_hi = np.exp(-((z - clav_z) / 0.008) ** 2) * ss(0.015, 0.04, ax) * ss(0.155, 0.115, ax) * fr
    clav_sh = np.exp(-((z - (clav_z + 0.015)) / 0.011) ** 2) * ss(0.02, 0.05, ax) * ss(0.15, 0.11, ax) * fr
    throat_h = np.exp(-(x / 0.018) ** 2 - ((z - (sh_z + 0.045)) / 0.018) ** 2) * fr
    A = mix(A, hx("ffe0c4"), 0.34 * clav_hi)
    A = mix(A, hx("96523b"), 0.38 * np.maximum(clav_sh, throat_h))
    H += 0.0012 * clav_hi - 0.0010 * throat_h

    # Lean twink pec contour & sternum valley
    pec_u = np.exp(-((ax - 0.075) / 0.048) ** 2 - ((z - (nip_z - 0.022)) / 0.013) ** 2) * fr
    stern = np.exp(-(x / 0.014) ** 2) * ss(nip_z - 0.03, nip_z + 0.02, z) * ss(sh_z + 0.03, nip_z + 0.05, z) * fr
    A = mix(A, hx("a45c42"), 0.30 * np.maximum(pec_u, stern))
    # Subtle warm rose nipples
    nip = np.exp(-((ax - 0.082) / 0.0105) ** 2 - ((z - nip_z) / 0.0095) ** 2) * fr
    A = mix(A, hx("b66258"), 0.72 * nip)
    H += 0.0014 * nip

    # Slim waist / linea alba / subtle lean abs / iliac V-line above booty shorts
    ab_mid = np.exp(-(x / 0.010) ** 2) * ss(WAIST_Z0 + 0.03, WAIST_Z0 + 0.09, z) * ss(nip_z - 0.01, nip_z - 0.09, z) * fr
    ab_side = np.exp(-((ax - 0.052) / 0.014) ** 2) * ss(WAIST_Z0 + 0.04, WAIST_Z0 + 0.11, z) * ss(nip_z - 0.03, nip_z - 0.10, z) * fr
    iliac = np.exp(-((z - (WAIST_Z0 + 0.015 + 0.65 * (ax - 0.045))) / 0.011) ** 2) * ss(0.035, 0.060, ax) * ss(0.145, 0.115, ax) * fr
    A = mix(A, hx("9e5c42"), 0.28 * ab_mid + 0.24 * ab_side + 0.30 * iliac)
    # Navel depth
    nv_d = np.hypot(x - nav[0], z - nav[2])
    A = mix(A, hx("804230"), 0.65 * ss(0.012, 0.003, nv_d) * fr)

    # Back spine valley & shoulder blade sculpt
    sp_v = np.exp(-(x / 0.015) ** 2) * ss(WAIST_Z0 + 0.02, WAIST_Z0 + 0.10, z) * ss(sh_z + 0.05, sh_z - 0.04, z) * bk
    scap = np.exp(-((ax - 0.072) / 0.032) ** 2 - ((z - (sh_z - 0.065)) / 0.055) ** 2) * bk
    A = mix(A, hx("9c563e"), 0.35 * sp_v)
    A = mix(A, hx("f4c8aa"), 0.22 * scap)

    # Subsurface peach-coral warmth on knees, shins, shoulders & elbows (gives instant life!)
    kn_z = float(leg_kn[2])
    knee_w = np.exp(-((z - kn_z) / 0.055) ** 2) * (ax < 0.22)
    knee_hi = np.exp(-((z - (kn_z + 0.010)) / 0.022) ** 2) * fr * (ax < 0.22)
    knee_sh = np.exp(-((z - (kn_z - 0.032)) / 0.016) ** 2) * fr * (ax < 0.22)
    A = mix(A, hx("cf7066"), 0.28 * knee_w)
    A = mix(A, hx("ffd8bc"), 0.26 * knee_hi)
    A = mix(A, hx("9e5642"), 0.24 * knee_sh)

    # --- Tactile Living-Patrick Magenta-Purple Starfish Skin on Forearms/Hands & Calves/Shins
    u_arm = np.zeros_like(z)
    for arm_j in D["arm"]:
        sh, el, hd = arm_j
        v_ef = hd - el
        L_ef = max(np.linalg.norm(v_ef), 1e-4)
        proj = ((P - el) @ v_ef) / (L_ef * L_ef)
        perp = np.linalg.norm((P - el) - np.clip(proj, -0.3, 1.4)[..., None] * v_ef, axis=-1)
        near_arm = ss(0.11, 0.055, perp) * ss(-0.15, 0.45, proj)
        u_arm = np.maximum(u_arm, near_arm)

    u_leg = ss(kn_z + 0.01, float(leg_an[2]) + 0.13, z) * (ax < 0.28) * ss(float(leg_hp[2]), kn_z + 0.04, z)
    edge_n = 0.18 * fbm(P, 26.0)
    sf_raw = np.maximum(u_arm, u_leg)
    sf_m = ss(0.14, 0.70, np.clip(sf_raw + edge_n * sf_raw * 1.6, 0.0, 1.0))

    # Rich jewel-toned living-Patrick magenta-violet with dark plum pore crevices & bumpy yellow tubercles!
    sf_pores = noise(P, 165.0)
    sf_col = mix(np.broadcast_to(hx("b41e96"), P.shape), hx("680a5c"), 0.45 * ss(-0.2, 0.9, fbm(P, 34.0)))
    sf_col = mix(sf_col, hx("e848c6"), 0.30 * ss(0.25, 1.1, noise(P, 70.0)))
    sf_col = mix(sf_col, hx("4e0648"), 0.28 * ss(0.3, 1.1, -sf_pores))
    sp_core, sp_halo = patrick_spots(P, freq=36.0, thresh=0.74)
    sp_core *= ss(0.20, 0.60, sf_m)
    sp_halo *= ss(0.20, 0.60, sf_m)
    sf_col = mix(sf_col, hx("5a0850"), 0.60 * sp_halo)  # dark recessed ring around each yellow tubercle!
    sf_col = mix(sf_col, hx("ffe620"), 0.96 * sp_core)
    sf_col = mix(sf_col, hx("fff89a"), 0.45 * sp_core * ss(0.1, 1.0, noise(P, 120.0)))

    A = mix(A, sf_col, sf_m)
    H += sf_m * (0.00095 * sf_pores + 0.0038 * sp_core - 0.0012 * sp_halo)
    R = R * (1.0 - 0.38 * sf_m) + (0.26 - 0.06 * sp_core) * sf_m

    # Scattered transitional yellow/coral star speckles on upper shoulders & upper thighs/elbows
    sh_fr = ss(0.13, 0.21, ax) * ss(sh_z - 0.08, sh_z + 0.05, z) * (1.0 - sf_m)
    sp_sh, _ = patrick_spots(P, freq=46.0, thresh=0.58)
    A = mix(A, hx("ffda38"), 0.72 * sp_sh * sh_fr)
    H += 0.0014 * sp_sh * sh_fr

    # --- High-Detail Holographic Metallic Cyan-to-Magenta Booty Shorts (matching v5!)
    sh_mask = tg == T["shorts"]
    t_sh = np.clip((z - HEM_Z0) / max(WAIST_Z0 - HEM_Z0, 0.05), 0.0, 1.0)
    ang_sh = np.arctan2(x, -y)
    fold_n = fbm(P * [1.2, 1.2, 2.8], 26.0)
    irid = 0.5 + 0.5 * np.sin(ang_sh * 2.5 + t_sh * 4.2 + 1.1 * fold_n)
    sh_c = mix(np.broadcast_to(hx("b61ea2"), P.shape), hx("22c4e8"), ss(0.16, 0.84, t_sh))
    sh_c = mix(sh_c, hx("8b5cf6"), 0.42 * irid)
    sh_c = mix(sh_c, hx("ff7ad8"), 0.28 * (1.0 - t_sh) * irid)
    # Deep holographic fold crease shading (gives realistic fitted fabric tension!)
    sh_c = mix(sh_c, hx("2e0e52"), 0.38 * ss(0.1, 1.0, -fold_n))
    # Front fly flap, curved front pockets, side seams, double hem topstitching!
    fly = g2(x - 0.004, 0.0022) * (y < 0) * (z > HEM_Z0 + 0.04) * (z < WAIST_Z0 - 0.008)
    fly_j = g2(np.hypot(x - 0.018, z - (HEM_Z0 + 0.065)) - 0.018, 0.0020) * (y < 0) * (x > 0.003) * (z < WAIST_Z0 - 0.01)
    pock = g2(np.hypot(ax - 0.145, z - (WAIST_Z0 - 0.005)) - 0.058, 0.0024) * (y < -0.02)
    seam_s = g2(y, 0.0025) * (ax > 0.11)
    hem_st = np.maximum(g2(z - (HEM_Z0 + 0.014), 0.0020), g2(z - (HEM_Z0 + 0.021), 0.0018))
    stitch = np.clip(fly + fly_j + pock + seam_s + hem_st, 0.0, 1.0)
    sh_c = mix(sh_c, hx("240a3a"), 0.60 * stitch)
    sh_c = mix(sh_c, hx("ff7ec0"), 0.45 * hem_st)

    A = np.where(sh_mask[..., None], sh_c, A)
    H = np.where(sh_mask, 0.0012 * fold_n - 0.0014 * stitch, H)
    R = np.where(sh_mask, 0.18 + 0.07 * noise(P, 95.0), R)
    M = np.where(sh_mask, 0.90, M)

    # Strong studio crevice AO so pearls, waistband & joints pop with real 3D depth!
    A = A * (0.44 + 0.56 * ss(0.04, 0.88, ao))[..., None]
    nm = normal_from(H, P, mask, strength=1.8)
    save("body_albedo", A)
    save("body_normal", nm * 0.5 + 0.5, N // 2)
    save("body_orm", np.stack([0.32 + 0.68 * ao, R, M], -1), N // 2)


def head():
    N = int(1536 * SC)  # Crisp high-res face + hair PBR map!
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
    R = 0.42 + 0.05 * noise(P, 90.0)
    M = np.zeros_like(R)
    ex, ey, ez = D["eye"][0]
    ex = abs(float(ex))
    ey = float(ey)
    ez = float(ez)
    fr = y < (ey + 0.045)

    # Tactile living-Patrick magenta-violet starfish patches + dark plum ear hollows + raised yellow spots
    ear_m = ss(0.056, 0.078, ax) * ss(ez - 0.065, ez - 0.030, z) * ss(ez + 0.045, ez + 0.015, z)
    cheek_m = ss(0.042, 0.070, ax + 0.008 * fbm(P, 38.0)) * ss(CHIN_Z - 0.03, ez - 0.010, z) * ss(ez + 0.045, ez - 0.005, z) * (y < ey + 0.11)
    neck_sf = ss(0.036, 0.060, ax) * ss(ez - 0.065, CHIN_Z - 0.035, z)
    sf_face = ss(0.16, 0.74, np.clip(np.maximum(ear_m, np.maximum(cheek_m * 0.85, neck_sf * 0.72)), 0.0, 1.0)) * (tg == T["skin"])

    sf_p = noise(P, 180.0)
    sf_col = mix(np.broadcast_to(hx("b82098"), P.shape), hx("680a5c"), 0.42 * ss(-0.2, 0.9, fbm(P, 46.0)))
    # Sculpted darker plum shading inside the outer ear conch / fin ribs!
    ear_rib = np.sin((z - ez) * 140.0 + ax * 40.0) * ear_m
    sf_col = mix(sf_col, hx("520846"), 0.40 * ear_m * ss(0.0, 0.8, -ear_rib))
    sp_f, sp_fh = patrick_spots(P, freq=64.0, thresh=0.74)
    sp_f *= ss(0.20, 0.60, sf_face)
    sp_fh *= ss(0.20, 0.60, sf_face)
    sf_col = mix(sf_col, hx("540648"), 0.55 * sp_fh)
    sf_col = mix(sf_col, hx("ffe620"), 0.95 * sp_f)

    # Golden-yellow cheekbone star freckles fading across the transition
    chk_fr, _ = patrick_spots(P, freq=92.0, thresh=0.58)
    chk_fr *= fr * ss(0.030, 0.056, ax) * ss(ez - 0.038, ez - 0.005, z) * ss(ez + 0.014, ez - 0.008, z)
    A = mix(A, sf_col, sf_face)
    A = mix(A, hx("ffe030"), 0.84 * chk_fr)
    H += sf_face * (0.0006 * sf_p + 0.0028 * sp_f - 0.0009 * sp_fh + 0.0008 * ear_rib) + 0.0012 * chk_fr
    R = R * (1.0 - 0.28 * sf_face) + 0.28 * sf_face

    # Sculpted glam cheekbone contour, coral blush, nose-bridge/tip glow, philtrum & under-lip shadow!
    A = mix(A, hx("a45446"), 0.36 * np.exp(-((ax - 0.048) / 0.018) ** 2 - ((z - (ez - 0.042)) / 0.012) ** 2) * fr)  # cheek hollow contour
    A = mix(A, hx("e24878"), 0.38 * np.exp(-((ax - 0.042) / 0.016) ** 2 - ((z - (ez - 0.020)) / 0.011) ** 2) * fr)  # rose blush
    A = mix(A, hx("ffdec0"), 0.42 * np.exp(-(x / 0.0042) ** 2) * (z > ez - 0.034) * (z < ez + 0.012) * fr)           # nose bridge highlight
    A = mix(A, hx("e07e72"), 0.28 * np.exp(-(x / 0.011) ** 2 - ((z - (ez - 0.032)) / 0.008) ** 2) * fr)              # warm nose tip
    A = mix(A, hx("944e3c"), 0.32 * np.exp(-(x / 0.015) ** 2 - ((z - (MOUTH_Z - 0.016)) / 0.006) ** 2) * fr)         # labiomental crease

    # Dramatic glam multi-tone violet/magenta/gold shimmer eyeshadow + razor-sharp winged black eyeliner!
    dx, dz = ax - ex, z - ez
    near = fr & (np.abs(dx) < 0.038) & (tg == T["skin"])
    sh_eye = np.exp(-np.clip(np.abs(dx - 0.003) / 0.023, 0, 9) ** 4) * ss(-0.002, 0.004, dz) * ss(0.020 + 0.13 * np.clip(dx, 0, 1), 0.009, dz) * near
    A = mix(A, hx("8c24e0"), 0.72 * sh_eye)
    core = np.maximum(ss(0.0008, 0.0035, lid) * near, sh_eye * ss(0.013, 0.007, dz))
    shim = ss(0.9, 1.7, noise(P, 2600.0))
    A = mix(A, hx("ff32a6"), 0.76 * core)
    A = mix(A, hx("ffea70"), 0.75 * core * shim)
    R = R * (1.0 - 0.55 * core)
    # Smokey lower lashline + dramatic sharp cat-eye wing
    A = mix(A, hx("140814"), 0.80 * near * np.exp(-((dz + 0.0080 - 8 * dx * dx) / 0.0018) ** 2) * ss(0.021, 0.011, np.abs(dx)))
    wl = 0.0038 + 0.45 * (dx - 0.015)
    wing = near * (dx > 0.011) * (dx < 0.032) * ss(0.0026, 0.0014, np.abs(dz - wl) + 0.0015 * ss(0.017, 0.032, dx))
    A = mix(A, hx("06050a"), 0.98 * wing)

    # Jeff's sculpted sharp arched brows with fine hair-stroke texture
    t_b = (ax - 0.012) / 0.042
    bz = ez + 0.0185 + 0.0128 * np.sin(np.clip(t_b, 0, 1) * 2.15) - 0.005 * np.clip(t_b, 0, 1) ** 2
    bw = 0.0038 * (1.0 - 0.65 * np.clip(t_b, 0, 1) ** 2)
    br_h = 0.70 + 0.30 * noise(P * [4.0, 1.0, 1.2], 260.0)
    br = ss(bw + 0.0007, bw - 0.0005, np.abs(z - bz)) * (t_b > 0) * (t_b < 1) * fr
    A = mix(A, hx("26160e") * br_h[..., None], 0.95 * br)
    H += 0.00055 * br * br_h

    # Lush glossy berry-rose lips with dark liner, creases & glossy highlight
    L_lip = lip / max(float(D["Skin_lip"].max()), 1e-6)
    lm = ss(0.07, 0.16, L_lip)
    ln = lm * ss(0.36, 0.18, L_lip)
    cr_ = noise(P * [1.0, 0.4, 0.15], 900.0)
    A = mix(A, hx("d6326e"), 0.94 * lm)
    A = mix(A, hx("78123c"), 0.82 * ln)
    A = mix(A, hx("ffb2d6"), 0.38 * lm * ss(0.55, 0.92, L_lip))
    H += lm * 0.00022 * cr_
    R = R * (1.0 - lm) + lm * 0.08

    # Jeff's neat pointed chin goatee strictly on chin tip
    gt_z0 = CHIN_Z - 0.012
    gt_z1 = CHIN_Z + 0.010
    gt_t = np.clip((z - gt_z0) / max(gt_z1 - gt_z0, 1e-4), 0.0, 1.0)
    gt_w = 0.0025 + 0.0085 * gt_t
    gt = fr * (z > gt_z0) * (z < gt_z1) * ss(gt_w + 0.0025, gt_w - 0.0015, ax) * (1.0 - ss(0.02, 0.08, lm))
    gt_hair = 0.72 + 0.28 * noise(P * [3.8, 1.0, 0.8], 220.0)
    A = mix(A, hx("482e1c") * gt_hair[..., None], 0.88 * gt)
    H += 0.0004 * gt * gt_hair

    # Deeper honey-blonde scalp base (with emerald-lime nape) so hair roots have rich shadow!
    sc = tg == T["scalp"]
    sc_nape = ss(ez - 0.01, ez - 0.06, z) * (y > HEAD_CY0 + 0.02)
    sc_col = mix(np.broadcast_to(hx("a67834"), P.shape), hx("28a62a"), sc_nape)
    sc_col *= (0.82 + 0.24 * noise(P, 110.0))[..., None]
    A = np.where(sc[..., None], sc_col, A)
    R = np.where(sc, 0.45, R)

    for k, c, r_ in (("mouth", "681826", 0.32), ("socket", "a8564c", 0.48), ("tongue", "c84862", 0.26)):
        w_ = tg == T[k]
        A = np.where(w_[..., None], hx(c) * (1 + 0.1 * noise(P, 200.0))[..., None], A)
        R = np.where(w_, r_, R)
    te = tg == T["teeth"]
    A = np.where(te[..., None], hx("f8f2e6"), A)
    R = np.where(te, 0.12, R)
    ao = np.where(np.isin(tg, [T["teeth"], T["tongue"]]), 0.90, np.where(tg == T["mouth"], np.maximum(ao, 0.42), ao))

    # Luminous living-Patrick golden-chartreuse eyes with deep starburst iris fibers & crisp catchlights!
    for u0 in (0.60, 0.73):
        X, Y = (uu - u0) / 0.055 * 0.0165, (vv - 0.79) / 0.055 * 0.0165
        r = np.hypot(X, Y)
        an = np.arctan2(Y, X)
        E = (np.abs(uu - u0) < 0.06) & (np.abs(vv - 0.79) < 0.06)
        fib = np.interp(((an + math.pi) / (2 * math.pi) * 512) % 512, np.arange(513), np.r_[(f_ := nd.gaussian_filter1d(rng.normal(size=512), 1.8, mode="wrap") * 2.8), f_[0]])
        C = np.broadcast_to(hx("f4f0ee"), P.shape).copy()
        C = mix(C, hx("c46068"), 0.30 * ss(0.0095, 0.016, r))
        ir = 0.0070
        I = mix(np.broadcast_to(hx("ffe61e"), P.shape), hx("58c418"), ss(0.0030, 0.0066, r)) * (1.0 + 0.24 * fib)[..., None]
        I = mix(I, hx("fff6a0"), 0.50 * ss(0.0038, 0.0025, r))
        I = mix(I, hx("101c04"), 0.94 * ss(0.0056, 0.0069, r))
        C = mix(C, I, ss(ir + 0.0002, ir - 0.0002, r))
        C = mix(C, hx("030306"), ss(0.0029, 0.0025, r))
        for hx0, hy0, hr, hv in ((-0.0022, 0.0027, 0.0015, 1.0), (0.0021, -0.0021, 0.0008, 0.88)):
            C = mix(C, np.ones(3), hv * ss(hr + 0.0002, hr - 0.0002, np.hypot(X - hx0, Y - hy0)))
        C *= (1.0 - 0.42 * ss(0.0015, 0.011, Y))[..., None]  # rich upper-eyelid shadow!
        A = np.where(E[..., None], C, A)
        R = np.where(E, 0.04, R)
        H = np.where(E, 0.0, H)
        M = np.where(E, 0.0, M)
        ao = np.where(E, 1.0, ao)

    # Rich Dimensional Hair Strips: deep honey-caramel roots -> golden blonde -> champagne sheen (cols 2-3: emerald -> electric lime tips!)
    x0, x1, y0, y1 = 0.545, 0.995, 0.01, 0.70
    HS = (uu > x0) & (uu < x1) & (vv > y0) & (vv < y1)
    cw = (x1 - x0) / 4.0
    k = np.clip(((uu - x0) / cw).astype(int), 0, 3)
    fu = ((uu - x0) / cw) % 1.0
    t = np.clip((vv - y0) / (y1 - y0), 0.0, 1.0)
    ln_ = nd.gaussian_filter(rng.normal(size=(48, N)), (1.4, 1.0), mode="wrap")
    ln_ /= ln_.std()
    sx = nd.map_coordinates(ln_, [t * 10.0 + 2.0 * k, uu * N + 6.0 * np.sin(t * 5.0 + k)], order=1, mode="wrap")
    fine = nd.gaussian_filter1d(rng.normal(size=N), 0.65)
    fine /= fine.std()
    sx = 0.68 * sx + 0.55 * np.broadcast_to(fine, (N, N))

    blonde = mix(np.broadcast_to(hx("d6a446"), P.shape), hx("fff0b4"), 0.58 * ss(0.15, 1.5, sx))
    blonde = mix(blonde, hx("7a4e1c"), 0.62 * ss(0.15, 1.5, -sx))          # deep strand crevices!
    blonde = mix(blonde, hx("6e4418"), 0.58 * ss(0.76, 1.0, t))           # rich dark honey roots!
    # Subtle edge darkening across each lock ribbon so overlapping locks read cleanly!
    edge_sh = 1.0 - 0.28 * (np.abs(fu - 0.5) * 2.0) ** 2.2
    blonde *= edge_sh[..., None]

    lime = mix(np.broadcast_to(hx("2ad438"), P.shape), hx("a8ff56"), 0.52 * ss(0.2, 1.5, sx))
    lime = mix(lime, hx("0d6e22"), 0.65 * ss(0.15, 1.5, -sx))
    lime *= edge_sh[..., None]
    dye = ss(0.56, 0.20, t + 0.05 * sx) * (k >= 2).astype(float)
    C = mix(blonde, lime, dye)
    A = np.where(HS[..., None], C, A)
    H = np.where(HS, 0.0010 * sx, H)
    R = np.where(HS, 0.30 - 0.08 * sx, R)
    M = np.where(HS, 0.0, M)
    ao = np.where(HS, 0.65 + 0.35 * ss(0.98, 0.72, t), ao)

    A = A * np.where(HS, 1.0, (0.46 + 0.54 * ss(0.04, 0.88, ao)))[..., None]
    mk = mask & ~HS
    nm = normal_from(H, P, mk, strength=1.8)
    hn = normal_from(H, np.stack([uu * 0.08 / cw, vv * 0.50 / (y1 - y0), vv * 0], -1), HS, strength=1.8)
    nm = np.where(HS[..., None], hn, nm)
    save("head_albedo", A)
    save("head_normal", nm * 0.5 + 0.5, N // 2)
    save("head_orm", np.stack([0.32 + 0.68 * ao, R, M], -1), N // 2)


def acc():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.modules.setdefault("mathutils", type(sys)("mathutils"))
    mu = sys.modules["mathutils"]
    mu.Vector = None
    b_ = type(sys)("mathutils.bvhtree")
    b_.BVHTree = None
    sys.modules["mathutils.bvhtree"] = b_
    from parts import RECT

    N = int(1536 * SC)
    vv, uu = np.meshgrid(1.0 - (np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
    A = np.ones((N, N, 3)) * 0.5
    H = np.zeros((N, N))
    R = np.ones((N, N)) * 0.42
    M = np.zeros((N, N))
    n1 = nd.gaussian_filter(rng.normal(size=(N, N)), 9.0, mode="wrap")
    n1 /= n1.std()
    n2 = nd.gaussian_filter(rng.normal(size=(N, N)), 1.6, mode="wrap")
    n2 /= n2.std()
    n3 = nd.gaussian_filter(rng.normal(size=(N, N)), 3.8, mode="wrap")
    n3 /= n3.std()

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

    # Rich tactile living-Patrick magenta-plum starfish crown & tail with deep porous bumps!
    put(
        "starfish",
        lambda u, v: mix(mix(mix(flat("b81e98"), hx("5e0854"), 0.48 * ss(-0.2, 1.1, n1)), hx("f056d2"), 0.30 * ss(0.3, 1.4, n3)), hx("3d0438"), 0.30 * ss(0.4, 1.3, -n2)),
        lambda u, v: 0.0028 * n3 + 0.0018 * n2,
        lambda u, v: 0.26 + 0.08 * n1,
        0.04,
    )
    put("spot", lambda u, v: mix(flat("ffe61e"), hx("e69c00"), 0.36 * ss(-0.1, 1.3, n1)), lambda u, v: 0.0020 * n2, 0.22, 0.0)
    put("sucker", lambda u, v: mix(flat("ffd0e8"), hx("c86898"), 0.42 * ss(-0.1, 1.3, n1)), lambda u, v: 0.0014 * n2, 0.26, 0.0)
    # Lustrous warm-tinted iridescent pearl with subtle shading
    put("pearl", lambda u, v: mix(mix(flat("fff4f8"), hx("d6b8d8"), 0.40 * ss(0.0, 1.3, n1)), hx("c8e8f8"), 0.22 * ss(0.3, 1.5, -n1)), 0.0, 0.10, 0.22)
    # Gleaming studio silver chrome
    put("silver", lambda u, v: mix(flat("e8eef8"), hx("9aaac4"), 0.35 * ss(-0.1, 1.3, n1)), lambda u, v: 0.0003 * n2, 0.12, 1.0)
    # Stitched coral-pink satin waistband, belt loops & wrist cuffs
    put(
        "coral",
        lambda u, v: mix(mix(flat("f24e7c"), hx("ffa0b8"), 0.32 * ss(0.2, 1.4, n1)), hx("a62048"), 0.45 * (g2(np.abs(v - 0.18), 0.025) + g2(np.abs(v - 0.82), 0.025))),
        lambda u, v: 0.0007 * n2 - 0.0009 * (g2(np.abs(v - 0.18), 0.025) + g2(np.abs(v - 0.82), 0.025)),
        0.28,
        0.10,
    )
    # Rich coral-to-peach draped silk side sash with sheen folds
    put(
        "sash",
        lambda u, v: mix(mix(flat("f24e76"), hx("ff9c66"), ss(0.12, 0.88, v)), hx("ffd8b0"), 0.42 * ss(0.2, 1.3, np.sin(u * 18.0) + 0.5 * n1)),
        lambda u, v: 0.0010 * np.sin(u * 18.0) + 0.0004 * n2,
        0.22,
        0.08,
    )
    put("nail", lambda u, v: mix(flat("ff2288"), hx("fface0"), 0.40 * ss(0.45, 1.0, v)), 0.0, 0.05, 0.08)

    # Studio-paneled white leather boot upper: stitched toe cap, heel counter, padded collar, subtle grain!
    def boot_w(u, v):
        C = mix(flat("dfe0ea"), hx("b4b8cc"), 0.32 * ss(-0.1, 1.3, n1))
        # Crisp stitched panel seams + toe-cap seam + collar seam
        st = g2(np.abs(v - 0.24), 0.010) + g2(np.abs(v - 0.52), 0.009) + g2(np.abs(v - 0.88), 0.012)
        C = mix(C, hx("7c829c"), 0.72 * st)
        # Subtle lower-boot darkening near sole welt for real grounded contact!
        C = mix(C, hx("9ea2b8"), 0.45 * ss(0.14, 0.0, v))
        # Vivid emerald-lime heel counter accent panel (matching v5!)
        heel_acc = (ss(0.13, 0.06, u) + ss(0.87, 0.94, u)) * ss(0.15, 0.22, v) * ss(0.68, 0.60, v)
        C = mix(C, hx("30d85c"), 0.94 * np.clip(heel_acc, 0, 1))
        return C

    def boot_wh(u, v):
        st = g2(np.abs(v - 0.24), 0.010) + g2(np.abs(v - 0.52), 0.009) + g2(np.abs(v - 0.88), 0.012)
        return 0.0006 * n2 - 0.0014 * st

    put("boot_white", boot_w, boot_wh, 0.24, 0.06)

    # Glossy jelly-pink platform sole & tall block heel with deep tread contrast!
    def boot_p(u, v):
        C = mix(flat("f22e74"), hx("ff9ec0"), ss(0.28, 0.92, v))
        C = mix(C, hx("a80c46"), 0.58 * ss(0.32, 0.04, v))
        # Glossy translucent vertical highlight ribs along block heel
        C = mix(C, hx("ffd6e8"), 0.32 * (0.5 + 0.5 * np.sin(u * 24.0)) * ss(0.2, 0.8, v))
        return C

    put("boot_pink", boot_p, lambda u, v: 0.0028 * (np.sin(u * 2 * math.pi * 32) > 0) * (v < 0.28), 0.09, 0.10)

    # Crisp woven bright lime-green boot laces
    put(
        "boot_lace",
        lambda u, v: mix(flat("28d858"), hx("a4ff8a"), 0.42 * (np.sin(u * 180) > 0)),
        lambda u, v: 0.0010 * np.sin(u * 200),
        0.44,
        0.0,
    )

    X = np.stack([uu * 0.42, vv * 0.42, vv * 0], -1)
    save("acc_albedo", A)
    save("acc_normal", normal_from(H, X, np.ones((N, N), bool), strength=2.0) * 0.5 + 0.5, N // 2)
    save("acc_orm", np.stack([np.ones((N, N)), R, M], -1), N // 2)


def sheer():
    """Luminous iridescent pink-lavender-aqua organza with subtle pleated fold shimmer (RGBA)."""
    N = 512
    vv, uu = np.meshgrid(1.0 - (np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
    n1 = nd.gaussian_filter(rng.normal(size=(N, N)), 14.0, mode="wrap")
    n1 /= n1.std()
    fold = 0.5 + 0.5 * np.sin(uu * 14.0 * math.pi + 1.2 * n1)
    col = mix(np.broadcast_to(hx("f8b4de"), (N, N, 3)), hx("c8d4ff"), 0.42 * fold)
    col = mix(col, hx("fff2fa"), 0.38 * ss(0.55, 0.98, fold))
    edge = np.maximum(ss(0.06, 0.01, vv), ss(0.94, 0.99, vv))
    alpha = 0.28 + 0.14 * fold + 0.26 * edge
    rgba = np.dstack([col, np.clip(alpha, 0.22, 0.68)])
    save("sheer_albedo", rgba)


def lash():
    N = 512
    S_ = 4
    W_ = N * S_
    im = Image.new("L", (W_, W_), 0)
    d = ImageDraw.Draw(im)
    for i in range(56):
        u = (i + 0.5) / 56
        L_ = (0.26 + 0.22 * (i % 3 == 0)) * (0.7 + 0.5 * u)
        c = 0.018 * rng.uniform(-1, 1) + 0.036
        pts = [(u * W_, W_ * 0.5), ((u + c * 0.4) * W_, W_ * (0.5 - L_ * 0.5)), ((u + c) * W_, W_ * (0.5 - L_))]
        for k in range(20):
            t = k / 19.0
            a = (1 - t) ** 2 * pts[0][0] + 2 * (1 - t) * t * pts[1][0] + t ** 2 * pts[2][0]
            b = (1 - t) ** 2 * pts[0][1] + 2 * (1 - t) * t * pts[1][1] + t ** 2 * pts[2][1]
            r = 15 * (1 - t) + 3 * t
            d.ellipse((a - r, b - r, a + r, b + r), fill=255)
    d.rectangle((0, W_ * 0.445, W_, W_ * 0.50), fill=255)
    for i in range(26):
        u = (i + 0.5) / 26
        d.line([(u * W_, W_ * 0.52), ((u + 0.01) * W_, W_ * 0.74)], fill=255, width=13)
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

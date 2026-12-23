"""Stage 2 - 3D body-space PBR texture painter for Unhinged Bald Sniper Dad Backup Dancer (v3).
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


METAL = 0.72


def save(name, img, size=None):
    img = np.nan_to_num(img, nan=0.5, posinf=1.0, neginf=0.0)
    if name.endswith("_orm"):
        img = img * [1.0, 1.0, METAL]
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
    if size and im.size[0] != size:
        im = im.resize((size, size), Image.BOX if name.endswith("orm") else Image.LANCZOS)
    im.save(os.path.join(OUT, name + ".png"), optimize=True)


def skin_base(P):
    n1 = fbm(P, 24.0)
    n2 = noise(P, 125.0)
    base = np.broadcast_to(hx("df9f82"), P.shape).copy()
    base = mix(base, hx("bd6e58"), 0.34 * ss(-0.3, 0.9, n1))
    base = mix(base, hx("f4c4a8"), 0.22 * ss(0.2, 1.1, -n1))
    base = mix(base, hx("cf7664"), 0.18 * ss(0.2, 1.0, n2))
    h = 0.00004 * n2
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
    R = 0.54 + 0.05 * noise(P, 85.0)
    M = np.zeros_like(R)

    fr = y < -0.01
    arm_sh, arm_el, arm_hd = D["arm"][0]
    el_x = abs(float(arm_el[0]))
    hd_x = abs(float(arm_hd[0]))
    sh_z = float(arm_sh[2])

    # Chest hair peeking out of his unbuttoned V-neck collar!
    chest_h = fr * ss(0.09, 0.01, ax) * ss(sh_z - 0.12, sh_z + 0.03, z) * ss(NECK_Z + 0.01, NECK_Z - 0.03, z)
    ch_dots = ss(0.10, 1.10, noise(P, 340.0)) * ss(-0.1, 0.9, noise(P, 180.0, 2.0))
    A = mix(A, hx("4a3228"), 0.55 * chest_h * ch_dots)

    # Forearm hair + ruddy elbows & weathered knuckles!
    fa_m = ss(el_x - 0.02, el_x + 0.04, ax) * ss(hd_x + 0.01, hd_x - 0.04, ax) * (z > WAIST_Z0 - 0.15)
    fa_hair = fa_m * ss(0.25, 1.15, noise(P * [1.0, 2.5, 2.5], 260.0))
    A = mix(A, hx("5e3e30"), 0.30 * fa_hair)
    A = mix(A, hx("cc6a5c"), 0.34 * np.exp(-((ax - el_x) / 0.035) ** 2) * (z > WAIST_Z0 - 0.15))
    A = mix(A, hx("d27064"), 0.30 * ss(hd_x - 0.02, hd_x + 0.07, ax) * (z > WAIST_Z0 - 0.15))

    # --- SURFACE-CUT RUMPLED SWEAT-STAINED OFF-WHITE COLLARED SHIRT (3D body-space seamless!)
    sh = tg == T["shirt"]
    sh_fold = fbm(P * [1.5, 1.5, 2.6], 24.0)
    sh_weave = 0.5 * np.sin((x * 420.0 + z * 420.0))
    shirt_c = np.broadcast_to(hx("dcd6c8"), P.shape).copy()
    shirt_c = mix(shirt_c, hx("b6ad98"), 0.30 * ss(-0.1, 1.0, -sh_fold))
    shirt_c = mix(shirt_c, hx("eee9dd"), 0.18 * ss(0.1, 1.0, sh_fold))
    # Horizontal rumpled belly folds across lower front torso
    belly_cr = fr * ss(sh_z - 0.04, WAIST_Z0 + 0.06, z) * (0.5 + 0.5 * np.sin((z - WAIST_Z0) * 115.0 + 1.4 * sh_fold))
    shirt_c = mix(shirt_c, hx("a99f8a"), 0.22 * belly_cr)
    # Authentic coffee & sweat stains on upper chest & beer belly!
    stain = np.zeros_like(z)
    for sx_s, sz_s, sr_s in ((-0.03, sh_z - 0.06, 0.048), (0.06, sh_z - 0.10, 0.042), (-0.07, WAIST_Z0 + 0.13, 0.045), (0.04, WAIST_Z0 + 0.08, 0.050)):
        d_st = np.hypot(x - sx_s, z - sz_s) + 0.012 * sh_fold
        stain = np.maximum(stain, ss(sr_s * 1.25, sr_s * 0.25, d_st) * fr)
    shirt_c = mix(shirt_c, hx("b39c72"), 0.52 * stain)
    # Subtle underarm & hem grime
    pit = np.exp(-((ax - 0.18) / 0.055) ** 2 - ((z - (sh_z - 0.06)) / 0.055) ** 2)
    shirt_c = mix(shirt_c, hx("bfa87e"), 0.38 * pit)

    A = np.where(sh[..., None], shirt_c, A)
    H = np.where(sh, 0.00055 * sh_fold + 0.00010 * sh_weave + 0.00018 * belly_cr, H)
    R = np.where(sh, 0.82 + 0.06 * noise(P, 110.0), R)
    M = np.where(sh, 0.0, M)

    # --- OLIVE-GREEN STRAIGHT-LEG CHINO PANTS (rich twill weave, creases, stitched fly & pockets, scuffed cuffs!)
    pn = tg == T["pants"]
    twill = 0.5 * np.sin((x * 380.0 + z * 380.0))
    fold = fbm(P * [1.8, 1.8, 2.8], 26.0)
    chino = np.broadcast_to(hx("68764e"), P.shape).copy()
    chino = mix(chino, hx("485434"), 0.36 * ss(-0.1, 1.0, -fold) + 0.25 * ss(WAIST_Z0 - 0.04, WAIST_Z0 + 0.01, z))
    chino = mix(chino, hx("869468"), 0.22 * ss(0.1, 1.0, fold))
    knee_z = float(D["leg"][0][1][2])
    knee_cr = np.exp(-((z - knee_z) / 0.06) ** 2) * (0.5 + 0.5 * np.sin((z - knee_z) * 120.0 + x * 35.0))
    chino = mix(chino, hx("3d482c"), 0.24 * knee_cr)
    chino = mix(chino, hx("504b38"), 0.34 * ss(HEM_Z0 + 0.08, HEM_Z0, z) * ss(-0.2, 0.9, noise(P, 60.0)))
    fly = fr * ss(0.004, 0.001, np.abs(x - 0.016)) * ss(WAIST_Z0 - 0.12, WAIST_Z0 - 0.02, z) * (np.sin(z * 420.0) > 0.0)
    pkt = fr * ss(0.005, 0.0015, np.abs(ax - (0.145 - 0.32 * np.clip(WAIST_Z0 - z, 0, 0.14)))) * ss(WAIST_Z0 - 0.14, WAIST_Z0 - 0.01, z)
    chino = mix(chino, hx("323b24"), 0.55 * np.clip(fly + pkt, 0, 1))

    A = np.where(pn[..., None], chino, A)
    H = np.where(pn, 0.00070 * fold + 0.00014 * twill + 0.00018 * noise(P, 180.0), H)
    R = np.where(pn, 0.78 + 0.07 * noise(P, 100.0), R)
    M = np.where(pn, 0.0, M)

    A = A * (0.48 + 0.52 * ss(0.04, 0.88, ao))[..., None]
    nm = normal_from(H, P, mask, strength=1.5)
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
    R = 0.50 + 0.04 * noise(P, 90.0)
    M = np.zeros_like(R)
    ex, ey, ez = D["eye"][0]
    ex = abs(float(ex))
    ey = float(ey)
    ez = float(ez)
    fr = y < (ey + 0.055)
    skin_m = tg == T["skin"]

    # Shiny sweaty bald dome & forehead (low roughness + subtle lower-side buzz shadow)
    dome = ss(ez + 0.025, HEAD_TOP - 0.010, z) * skin_m
    A = mix(A, hx("f4c4a8"), 0.25 * dome)
    R = R * (1.0 - 0.42 * dome) + 0.20 * dome
    buzz_zone = ss(0.058, 0.080, ax) * ss(ez - 0.045, ez - 0.015, z) * ss(ez + 0.045, ez + 0.015, z) * (y > ey + 0.015) * skin_m
    buzz_back = (y > ey + 0.075) * ss(ez - 0.055, ez - 0.020, z) * ss(ez + 0.045, ez + 0.015, z) * skin_m
    buzz = np.clip(np.maximum(buzz_zone, buzz_back), 0, 1) * ss(0.1, 1.1, noise(P, 440.0))
    A = mix(A, hx("5c4438"), 0.34 * buzz)

    # 3 deep curved anxious forehead worry creases
    for z_wr, w_wr in ((ez + 0.037, 0.0020), (ez + 0.048, 0.0020), (ez + 0.059, 0.0018)):
        wr_arch = z_wr + 0.0035 * np.cos(np.clip(ax / 0.052, 0, 1) * math.pi * 0.5)
        wr = fr * skin_m * np.exp(-((z - wr_arch) / w_wr) ** 2) * ss(0.056, 0.020, ax)
        A = mix(A, hx("8a4838"), 0.42 * wr)
        H -= 0.00034 * wr

    # Flushed ruddy bulbous nose, weathered cheeks & deep nasolabial smile folds
    A = mix(A, hx("d65852"), 0.54 * np.exp(-(x / 0.018) ** 2 - ((z - (ez - 0.030)) / 0.015) ** 2) * fr)
    A = mix(A, hx("f8ceb6"), 0.26 * np.exp(-(x / 0.007) ** 2 - ((z - (ez - 0.025)) / 0.007) ** 2) * fr)
    A = mix(A, hx("cf6258"), 0.34 * np.exp(-((ax - 0.044) / 0.022) ** 2 - ((z - (ez - 0.032)) / 0.018) ** 2) * fr)
    nl_x = 0.018 + 0.026 * np.clip((ez - 0.026 - z) / 0.042, 0, 1)
    naso = fr * skin_m * np.exp(-((ax - nl_x) / 0.0042) ** 2) * ss(ez - 0.022, ez - 0.032, z) * ss(MOUTH_Z - 0.022, MOUTH_Z - 0.004, z)
    A = mix(A, hx("804236"), 0.50 * naso)
    H -= 0.00036 * naso

    # Heavy burnt-out purple-red under-eye bags + crisp dark eyelid/lashline rim framing the eyes!
    dx, dz = ax - ex, z - ez
    bag = fr * np.exp(-((dx) / 0.022) ** 2 - ((dz + 0.017) / 0.0080) ** 2)
    bag_cr = fr * np.exp(-((dx) / 0.020) ** 2 - ((dz + 0.021) / 0.0028) ** 2)
    A = mix(A, hx("703648"), 0.68 * bag)
    A = mix(A, hx("4c202e"), 0.60 * bag_cr)
    H -= 0.00034 * bag_cr
    # Clean dark cartoon eyelid outline along upper/lower lid crease (from m_lid!)
    L_lid = lid / max(float(D["Skin_lid"].max()), 1e-6)
    lid_rim = ss(0.18, 0.48, L_lid) * fr * skin_m
    A = mix(A, hx("3c1c1e"), 0.55 * lid_rim)

    # Heavy patchy scruffy jaw, double-chin, jowl & upper-lip stubble
    jaw_st = (y < ey + 0.095) * ss(ez - 0.022, MOUTH_Z + 0.002, z) * ss(NECK_Z - 0.015, CHIN_Z - 0.005, z) * ss(0.092, 0.052, ax)
    ulip_st = fr * np.exp(-(x / 0.030) ** 2) * ss(MOUTH_Z + 0.020, MOUTH_Z + 0.008, z) * ss(MOUTH_Z + 0.001, MOUTH_Z + 0.006, z)
    stubble_zone = np.clip(np.maximum(jaw_st, ulip_st * 0.90), 0, 1) * skin_m
    patchy = 0.60 + 0.40 * ss(-0.3, 0.6, fbm(P, 38.0))
    dots = ss(0.02, 0.95, noise(P, 420.0)) * ss(-0.2, 0.85, noise(P, 230.0, 4.0))
    A = mix(A, hx("32221a"), 0.84 * stubble_zone * patchy * (0.48 + 0.52 * dots))
    H += 0.00024 * stubble_zone * dots
    R = R + 0.12 * stubble_zone * dots

    # ORGANIC ARCHED WORRIED EYEBROWS (tapered ends, curved above glasses rims — NO rectangular black bars!)
    t_b = np.clip((ax - 0.008) / 0.038, 0.0, 1.0)
    end_tap = ss(0.0, 0.14, t_b) * ss(1.0, 0.80, t_b)
    asym_b = np.where(x > 0, 0.0020, -0.0015)
    bz = ez + 0.0235 + asym_b + 0.0075 * np.sin(t_b * math.pi * 0.85) + 0.0035 * (1.0 - t_b) ** 2
    bw = 0.0046 * (0.55 + 0.55 * np.sin(t_b * math.pi) ** 0.55)
    br_h = 0.60 + 0.40 * noise(P * [5.5, 1.0, 1.5], 260.0)
    br_edge = 0.0008 * noise(P * [6.0, 1.0, 1.5], 240.0)
    br = ss(bw + 0.0010, bw - 0.0006, np.abs(z - bz + br_edge)) * end_tap * fr * skin_m
    A = mix(A, hx("2a1c16") * br_h[..., None], 0.94 * br)
    H += 0.00065 * br * br_h
    R = np.where(br > 0.3, 0.65, R)

    # Chapped weathered lips
    L_lip = lip / max(float(D["Skin_lip"].max()), 1e-6)
    lm = ss(0.07, 0.16, L_lip)
    A = mix(A, hx("b4645e"), 0.72 * lm)
    R = R * (1.0 - lm) + lm * 0.28

    # Mouth interior & crooked yellowed teeth with clear missing front gap tooth
    for k, c, r_ in (("mouth", "441018", 0.32), ("socket", "944c46", 0.48), ("tongue", "c25060", 0.24)):
        w_ = tg == T[k]
        A = np.where(w_[..., None], hx(c) * (1 + 0.12 * noise(P, 200.0))[..., None], A)
        R = np.where(w_, r_, R)
    te = tg == T["teeth"]
    ta = np.arctan2(x, -(y + 0.085))
    gap_tooth = ss(0.085, 0.055, np.abs(ta - 0.065)) * (z > MOUTH_Z - 0.002)
    seams = g2((ta / 0.18 + 0.5) % 1.0 - 0.5, 0.075)
    t_col = mix(np.broadcast_to(hx("ebe0be"), P.shape), hx("cbb684"), 0.40 * ss(-0.2, 0.9, noise(P, 180.0)))
    t_col = t_col * (1.0 - 0.58 * np.clip(seams, 0, 1))[..., None]
    t_col = mix(t_col, hx("260a0e"), 0.96 * gap_tooth)
    A = np.where(te[..., None], t_col, A)
    R = np.where(te, 0.18, R)
    ao = np.where(np.isin(tg, [T["teeth"], T["tongue"]]), 0.88, np.where(tg == T["mouth"], np.maximum(ao, 0.40), ao))

    # EXPRESSIVE CARTOON UNHINGED EYES (crisp sclera, upper-lid shadow, readable iris+pupil, clean catchlight!)
    for idx_e, (u0, px_off, py_off, ir_r) in enumerate((
        (0.60, 0.0015, 0.0006, 0.0056),
        (0.73, -0.0016, -0.0004, 0.0050),
    )):
        X, Y = (uu - u0) / 0.055 * 0.0175, (vv - 0.79) / 0.055 * 0.0175
        r_e = np.hypot(X, Y)
        r_p = np.hypot(X - px_off, Y - py_off)
        E = (np.abs(uu - u0) < 0.06) & (np.abs(vv - 0.79) < 0.06)
        C = np.broadcast_to(hx("fbf9f5"), P.shape).copy()
        # Soft outer-corner reddish-pink tiredness (NO ugly red stripes!) + upper eyelid cast shadow
        C = mix(C, hx("d67474"), 0.22 * ss(0.0115, 0.0170, r_e))
        C *= (1.0 - 0.30 * ss(0.0025, 0.0115, Y))[..., None]
        # Readable dark-brown cartoon iris with crisp limbal ring
        I = mix(np.broadcast_to(hx("4a3528"), P.shape), hx("120d0a"), ss(ir_r * 0.65, ir_r * 0.98, r_p))
        C = mix(C, I, ss(ir_r + 0.0003, ir_r - 0.0003, r_p))
        # Crisp black pupil + bright glossy white catchlight!
        C = mix(C, hx("040406"), ss(ir_r * 0.68 + 0.00025, ir_r * 0.68 - 0.00025, r_p))
        C = mix(C, np.ones(3), 0.96 * ss(0.0018, 0.0011, np.hypot(X - px_off + 0.0018, Y - py_off - 0.0018)))
        A = np.where(E[..., None], C, A)
        R = np.where(E, 0.03, R)
        H = np.where(E, 0.0, H)
        ao = np.where(E, 1.0, ao)

    x0, x1, y0, y1 = 0.545, 0.995, 0.01, 0.70
    HS = (uu > x0) & (uu < x1) & (vv > y0) & (vv < y1)
    A = np.where(HS[..., None], hx("362822"), A)
    R = np.where(HS, 0.55, R)

    A = A * np.where(HS, 1.0, (0.48 + 0.52 * ss(0.04, 0.88, ao)))[..., None]
    mk = mask & ~HS
    nm = normal_from(H, P, mk, strength=1.5)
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
    R = np.ones((N, N)) * 0.65
    M = np.zeros((N, N))
    n1 = nd.gaussian_filter(rng.normal(size=(N, N)), 10.0, mode="wrap")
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

    # Shirt collar & placket matching the surface-cut shirt off-white tone!
    put("collar", lambda u, v: mix(flat("e0dacd"), hx("b8b09c"), 0.30 * ss(0.0, 1.3, n1)), lambda u, v: 0.00010 * n1 + 0.00003 * n2, 0.80, 0.0)
    put("button", lambda u, v: mix(flat("726a5e"), hx("3c3630"), 0.36 * ss(0.0, 1.2, n2)), lambda u, v: 0.00005 * n2, 0.30, 0.15)
    put("glasses", lambda u, v: mix(flat("2a1a12"), hx("5e3820"), 0.40 * ss(0.3, 1.3, n1)), lambda u, v: 0.00003 * n2, 0.22, 0.08)
    put("belt", lambda u, v: mix(flat("5a3620"), hx("382012"), 0.38 * ss(-0.1, 1.3, n1)), lambda u, v: 0.00012 * n2, 0.46, 0.0)
    put("buckle", lambda u, v: mix(flat("cad0d8"), hx("7c8490"), 0.34 * ss(-0.1, 1.3, n1)), lambda u, v: 0.00004 * np.sin(u * 180.0), 0.22, 1.0)

    def sling_tex(u, v):
        web = 0.5 + 0.5 * np.sin(u * 140.0) * np.sin(v * 80.0)
        C = mix(flat("626444"), hx("42442c"), 0.30 * ss(-0.1, 1.3, n1) + 0.16 * web)
        edge = (g2(np.abs(v - 0.10), 0.025) + g2(np.abs(v - 0.90), 0.025)) * (np.sin(u * 180.0) > 0.0)
        return mix(C, hx("8c8e66"), 0.40 * np.clip(edge, 0, 1))

    put("sling", sling_tex, lambda u, v: 0.00020 * np.sin(u * 140.0) + 0.00010 * n2, 0.84, 0.0)
    put("sling_pad", lambda u, v: mix(flat("525438"), hx("343624"), 0.36 * ss(-0.1, 1.2, n1)), lambda u, v: 0.00024 * np.sin(u * 90.0) + 0.00012 * n2, 0.86, 0.0)
    put("pants", lambda u, v: mix(flat("68764e"), hx("485434"), 0.32 * ss(0.0, 1.3, n1)), lambda u, v: 0.00014 * n2, 0.78, 0.0)

    def loafer_tex(u, v):
        C = mix(flat("78482c"), hx("4a2a16"), 0.38 * ss(-0.1, 1.3, n1) + 0.28 * ss(0.22, 0.0, v))
        return mix(C, hx("9c6440"), 0.22 * ss(0.3, 1.2, -n1))

    put("loafer", loafer_tex, lambda u, v: 0.00010 * n2 + 0.00008 * n1, 0.38, 0.0)
    put("loafer_sole", lambda u, v: mix(flat("2a1c14"), hx("18100c"), 0.36 * ss(0.0, 1.2, n1)), lambda u, v: 0.00018 * n2, 0.72, 0.0)

    put("gun_metal", lambda u, v: mix(flat("34383e"), hx("1c1e22"), 0.42 * ss(-0.1, 1.3, n1)), lambda u, v: 0.00006 * np.sin(u * 200.0) + 0.00005 * n2, 0.34, 0.92)

    def fde_tex(u, v):
        C = mix(flat("6b664a"), hx("4a4632"), 0.32 * ss(-0.1, 1.3, n1))
        slots = ss(0.20, 0.10, np.abs(((u * 8.0) % 1.0) - 0.5)) * ss(0.26, 0.14, np.abs(((v * 3.0) % 1.0) - 0.5))
        return mix(C, hx("222422"), 0.65 * slots)

    put("gun_fde", fde_tex, lambda u, v: 0.00014 * n2 - 0.00025 * ss(0.20, 0.10, np.abs(((u * 8.0) % 1.0) - 0.5)) * ss(0.26, 0.14, np.abs(((v * 3.0) % 1.0) - 0.5)), 0.58, 0.12)
    put("gun_grip", lambda u, v: mix(flat("202224"), hx("101112"), 0.40 * (np.sin(u * 160.0) * np.sin(v * 160.0) > 0.2)), lambda u, v: 0.00022 * np.sin(u * 160.0) * np.sin(v * 160.0), 0.72, 0.05)
    put("scope_lens", lambda u, v: mix(flat("1e4e6e"), hx("5cb8e6"), 0.55 * ss(0.45, 0.10, np.hypot(u - 0.35, v - 0.65))), lambda u, v: 0.0, 0.06, 0.85)

    X = np.stack([uu * 0.42, vv * 0.42, vv * 0], -1)
    save("acc_albedo", A)
    save("acc_normal", normal_from(H, X, np.ones((N, N), bool), strength=1.2) * 0.5 + 0.5, N // 2)
    save("acc_orm", np.stack([np.ones((N, N)), R, M], -1), N // 2)


def glass():
    N = 512
    vv, uu = np.meshgrid(1.0 - (np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
    glint = g2(np.abs((uu * 2.0 - 0.35) + (vv - 0.65) * 0.7), 0.075) + 0.45 * g2(np.abs((uu * 2.0 - 0.52) + (vv - 0.52) * 0.7), 0.035)
    col = mix(np.broadcast_to(hx("d8eef8"), (N, N, 3)), hx("ffffff"), 0.88 * np.clip(glint, 0, 1))
    alpha = 0.14 + 0.36 * np.clip(glint, 0, 1)
    save("glass_albedo", np.dstack([col, np.clip(alpha, 0.10, 0.75)]))


def lash():
    N = 256
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    for k in range(2):
        y0, y1 = (0, N // 2) if k == 0 else (N // 2, N)
        for i in range(40):
            x = int((i + 0.5) / 40 * N)
            L = int((0.22 + 0.34 * math.sin(math.pi * (i + 0.5) / 40)) * (N // 2))
            d.line([(x, y1), (x + int((i - 20) * 0.16), y1 - L)], fill=220, width=2)
    a = np.asarray(im, float) / 255.0
    rgb = np.zeros((N, N, 3))
    rgb[...] = hx("221814")
    save("lash", np.dstack([rgb, a]))


body()
head()
acc()
glass()
lash()
print("TEX DONE")

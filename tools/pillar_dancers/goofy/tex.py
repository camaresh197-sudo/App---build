"""Stage 2 - 3D body-space PBR texture painter for Goofy Adult Drooling Dancer (v2 high-detail edition).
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


METAL = 0.42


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
    base = np.broadcast_to(hx("d89e7e"), P.shape).copy()
    base = mix(base, hx("b06d52"), 0.32 * ss(-0.3, 0.9, n1))
    base = mix(base, hx("f0c2a6"), 0.24 * ss(0.2, 1.1, -n1))
    base = mix(base, hx("ca7864"), 0.16 * ss(0.2, 1.0, n2))
    # Subtle warm subsurface undertones & organic skin micro-grain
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
    R = 0.55 + 0.04 * noise(P, 85.0)
    M = np.zeros_like(R)

    fr = y < -0.01
    nav = D["navel"]
    leg_hp, leg_kn, leg_an = D["leg"][0]
    arm_sh, arm_el, arm_hd = D["arm"][0]

    # --- Rich scrawny adult body anatomy: collarbones, bony rib/sternum hints, tummy scruff, knobby knees & elbows, knuckles!
    # Collarbones (prominent skinny clavicles)
    cl_z = float(arm_sh[2]) + 0.036
    cl_line = np.exp(-((z - (cl_z - 0.012 * np.clip(ax / 0.10, 0, 1))) / 0.007) ** 2) * ss(0.11, 0.015, ax) * fr
    A = mix(A, hx("f4cbb0"), 0.34 * cl_line)
    A = mix(A, hx("945440"), 0.32 * np.exp(-((z - (cl_z - 0.015 - 0.012 * np.clip(ax / 0.10, 0, 1))) / 0.009) ** 2) * ss(0.11, 0.015, ax) * fr)
    H += 0.00018 * cl_line

    # Belly button + subtle scrawny tummy hair line + slight ribcage shadow below crop tee
    nv_d = np.hypot(x - nav[0], z - nav[2])
    A = mix(A, hx("784030"), 0.72 * ss(0.012, 0.003, nv_d) * fr)
    tummy_hair = fr * np.exp(-(x / 0.016) ** 2) * ss(WAIST_Z0 - 0.01, WAIST_Z0 + 0.02, z) * ss(nav[2] + 0.025, nav[2] - 0.005, z) * ss(0.2, 1.1, noise(P, 380.0))
    A = mix(A, hx("4e382c"), 0.35 * tummy_hair)

    # Knobby scrawny kneecaps + rosy joint blush + slight shin scrape on right leg!
    kn_z = float(leg_kn[2])
    knee_r = np.exp(-((z - kn_z) / 0.045) ** 2) * (ax < 0.18)
    A = mix(A, hx("cc6c5e"), 0.38 * knee_r)
    A = mix(A, hx("fae4cc"), 0.32 * np.exp(-((z - (kn_z + 0.010)) / 0.015) ** 2) * fr * (ax < 0.18))
    A = mix(A, hx("8c4e3e"), 0.28 * np.exp(-((z - (kn_z - 0.022)) / 0.012) ** 2) * fr * (ax < 0.18))
    # Subtle bony shin ridge highlight & faint elbow blush
    shin_r = ss(float(leg_an[2]) + 0.08, kn_z - 0.04, z) * ss(kn_z, kn_z - 0.05, z) * fr * (ax < 0.18)
    A = mix(A, hx("f2c8ae"), 0.18 * shin_r * np.exp(-((ax - abs(float(leg_kn[0]))) / 0.012) ** 2))
    # Elbows & hands blush / knuckle shading
    el_x = abs(float(arm_el[0]))
    hd_x = abs(float(arm_hd[0]))
    A = mix(A, hx("ca6c5e"), 0.32 * np.exp(-((ax - el_x) / 0.032) ** 2) * (z > WAIST_Z0))
    A = mix(A, hx("d2786a"), 0.28 * ss(hd_x - 0.02, hd_x + 0.06, ax) * (z > WAIST_Z0))
    # Subtle forearm vein/tendon tint
    vein = ss(el_x + 0.02, hd_x - 0.02, ax) * ss(hd_x + 0.02, hd_x - 0.03, ax) * ss(0.55, 1.15, np.abs(noise(P * [1.0, 4.0, 4.0], 85.0)))
    A = mix(A, hx("948088"), 0.12 * vein)

    # --- RICH WOVEN MANGLED HOT-PINK TARTAN PLAID SHORTS (matching 2D concept 1:1!)
    sh_mask = tg == T["shorts"]
    u_pl = (np.arctan2(x, -y) * 0.12 + x * 0.6) * 28.0
    v_pl = (z - HEM_Z0) * 38.0
    f1 = np.abs((u_pl % 1.0) - 0.5)
    f2 = np.abs((v_pl % 1.0) - 0.5)
    dark_stripe = np.maximum(ss(0.115, 0.055, f1), ss(0.115, 0.055, f2))
    cross_dark = ss(0.115, 0.055, f1) * ss(0.115, 0.055, f2)
    thin_line = np.maximum(ss(0.032, 0.012, np.abs(f1 - 0.25)), ss(0.032, 0.012, np.abs(f2 - 0.25)))
    light_pin = np.maximum(ss(0.026, 0.008, np.abs(f1 - 0.37)), ss(0.026, 0.008, np.abs(f2 - 0.37)))
    twill = 0.5 * np.sin((u_pl + v_pl) * 28.0)

    plaid = np.broadcast_to(hx("ea3486"), P.shape).copy()
    plaid = mix(plaid, hx("9a1452"), 0.56 * dark_stripe)
    plaid = mix(plaid, hx("4e0a2c"), 0.48 * cross_dark)
    plaid = mix(plaid, hx("240822"), 0.72 * thin_line)
    plaid = mix(plaid, hx("ffaad6"), 0.42 * light_pin)

    # Stitched front fly & back pocket outlines!
    fly_seam = fr * ss(0.004, 0.001, np.abs(x - 0.014)) * ss(WAIST_Z0 - 0.095, WAIST_Z0 - 0.015, z) * (np.sin(z * 420.0) > 0.0)
    plaid = mix(plaid, hx("ffd2e8"), 0.55 * fly_seam)
    bk_pkt = (~fr) * (ss(0.0035, 0.001, np.abs(ax - 0.024)) + ss(0.0035, 0.001, np.abs(ax - 0.088))) * ss(WAIST_Z0 - 0.095, WAIST_Z0 - 0.030, z) * ss(WAIST_Z0 - 0.020, WAIST_Z0 - 0.030, z)
    plaid = mix(plaid, hx("620c36"), 0.45 * np.clip(bk_pkt, 0, 1))

    # Rumpled cloth folds, waist shadow under belt, and pale frayed distressed hem edge!
    fold = fbm(P * [1.5, 1.5, 2.5], 34.0)
    plaid = mix(plaid, hx("4c102e"), 0.32 * ss(0.1, 1.0, -fold) + 0.38 * ss(WAIST_Z0 - 0.035, WAIST_Z0 + 0.005, z))
    fray_hem = ss(HEM_Z0 + 0.024, HEM_Z0 - 0.004, z)
    plaid = mix(plaid, hx("f4b6d4"), 0.45 * fray_hem * ss(0.1, 0.9, noise(P, 260.0)))
    plaid = mix(plaid, hx("4a1828"), 0.25 * fray_hem * ss(0.2, 0.9, -noise(P, 180.0)))

    A = np.where(sh_mask[..., None], plaid, A)
    H = np.where(sh_mask, 0.00075 * fold + 0.00018 * twill + 0.00022 * noise(P, 220.0), H)
    R = np.where(sh_mask, 0.74 + 0.08 * noise(P, 110.0), R)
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
    R = 0.52 + 0.04 * noise(P, 90.0)
    M = np.zeros_like(R)
    ex, ey, ez = D["eye"][0]
    ex = abs(float(ex))
    ey = float(ey)
    ez = float(ez)
    fr = y < (ey + 0.045)
    skin_m = tg == T["skin"]

    # Shiny balding dome & receding forehead (lower roughness + sun freckles/age spots!)
    dome = ss(ez + 0.030, HEAD_TOP - 0.010, z) * skin_m
    A = mix(A, hx("f6c8ac"), 0.28 * dome)
    R = R * (1.0 - 0.30 * dome) + 0.24 * dome
    # Delicate freckles & adult sun spots on bald dome, nose bridge & upper cheeks
    spot_zone = np.maximum(dome * 0.85, fr * np.exp(-(x / 0.048) ** 2 - ((z - (ez - 0.020)) / 0.022) ** 2))
    spots = ss(1.42, 1.85, noise(P, 210.0) + 0.45 * noise(P, 380.0, 4.0)) * spot_zone * skin_m
    A = mix(A, hx("8c5238"), 0.52 * spots)

    # Horizontal forehead worry creases (3 subtle curved wrinkles painted + normal-bumped!)
    for z_wr, w_wr in ((ez + 0.036, 0.0020), (ez + 0.045, 0.0020), (ez + 0.054, 0.0018)):
        wr_arch = z_wr + 0.003 * np.cos(np.clip(ax / 0.045, 0, 1) * math.pi * 0.5)
        wr = fr * skin_m * np.exp(-((z - wr_arch) / w_wr) ** 2) * ss(0.048, 0.018, ax)
        A = mix(A, hx("8e503e"), 0.36 * wr)
        H -= 0.00028 * wr

    # Goofy adult features: reddish goofy bulbous nose, warm dumbo ears w/ deep inner shadow, gaunt cheek hollows!
    A = mix(A, hx("da6056"), 0.48 * np.exp(-(x / 0.014) ** 2 - ((z - (ez - 0.028)) / 0.013) ** 2) * fr)
    A = mix(A, hx("f8ceb6"), 0.28 * np.exp(-(x / 0.006) ** 2 - ((z - (ez - 0.024)) / 0.006) ** 2) * fr)
    # Giant dumbo ears: warm pink outer rim + deep reddish-brown inner ear hollow shadow!
    ear_m = ss(0.056, 0.072, ax) * ss(ez - 0.045, ez - 0.015, z) * ss(ez + 0.030, ez + 0.005, z)
    ear_in = ss(0.062, 0.074, ax) * ss(0.088, 0.076, ax) * ss(ez - 0.030, ez - 0.008, z) * ss(ez + 0.015, ez - 0.002, z) * (y < ey + 0.065)
    A = mix(A, hx("d66c62"), 0.42 * ear_m)
    A = mix(A, hx("78362e"), 0.48 * ear_in)
    # Gaunt sunken cheek hollows & prominent nasolabial smile folds!
    A = mix(A, hx("905040"), 0.44 * np.exp(-((ax - 0.042) / 0.016) ** 2 - ((z - (ez - 0.035)) / 0.014) ** 2) * fr)
    nl_x = 0.015 + 0.022 * np.clip((ez - 0.024 - z) / 0.036, 0, 1)
    naso = fr * skin_m * np.exp(-((ax - nl_x) / 0.0038) ** 2) * ss(ez - 0.020, ez - 0.030, z) * ss(MOUTH_Z - 0.018, MOUTH_Z - 0.002, z)
    A = mix(A, hx("86483a"), 0.45 * naso)
    H -= 0.00032 * naso

    # Deepened tired purple-brown under-eye bags + crow's feet wisps!
    dx, dz = ax - ex, z - ez
    bag = fr * np.exp(-((dx) / 0.017) ** 2 - ((dz + 0.0145) / 0.0058) ** 2)
    bag_cr = fr * np.exp(-((dx) / 0.016) ** 2 - ((dz + 0.0175) / 0.0020) ** 2)
    A = mix(A, hx("844c58"), 0.48 * bag)
    A = mix(A, hx("66363e"), 0.42 * bag_cr)
    H -= 0.00024 * bag_cr
    # Subtle crow's feet fanning out from outer eye corners
    cf_dx = ax - (ex + 0.017)
    for slope in (-0.35, 0.0, 0.35):
        cf = fr * skin_m * ss(0.0, 0.003, cf_dx) * ss(0.016, 0.004, cf_dx) * np.exp(-((dz - slope * cf_dx) / 0.0014) ** 2)
        A = mix(A, hx("884e3e"), 0.32 * cf)
        H -= 0.00018 * cf

    # Prominent scrawny neck tendons & Adam's apple!
    neck_fr = fr * skin_m * ss(CHIN_Z - 0.008, NECK_Z + 0.010, z) * ss(NECK_Z - 0.035, NECK_Z - 0.005, z)
    adam = neck_fr * np.exp(-(x / 0.010) ** 2 - ((z - (NECK_Z + 0.002)) / 0.011) ** 2)
    tend = neck_fr * np.exp(-((ax - 0.016) / 0.006) ** 2)
    A = mix(A, hx("f2c6aa"), 0.28 * adam)
    A = mix(A, hx("8a4e3e"), 0.36 * tend)
    H += 0.00025 * adam - 0.00020 * tend

    # Rich, unmistakable 38yo adult 5-o'clock jaw, chin, cheek & upper-lip stubble!
    jaw_st = (y < ey + 0.072) * ss(ez - 0.028, MOUTH_Z - 0.002, z) * ss(CHIN_Z - 0.022, CHIN_Z + 0.006, z) * ss(0.062, 0.038, ax)
    ulip_st = fr * np.exp(-(x / 0.024) ** 2) * ss(MOUTH_Z + 0.018, MOUTH_Z + 0.007, z) * ss(MOUTH_Z + 0.001, MOUTH_Z + 0.005, z)
    stubble_zone = np.clip(np.maximum(jaw_st, ulip_st * 0.85), 0, 1) * skin_m
    dots = ss(0.15, 1.15, noise(P, 480.0)) * ss(-0.1, 0.9, noise(P, 290.0, 5.0))
    A = mix(A, hx("46342c"), 0.62 * stubble_zone * (0.42 + 0.58 * dots))
    # Subtle salt-and-pepper scruff micro-bump & roughness
    H += 0.00014 * stubble_zone * dots
    R = R + 0.08 * stubble_zone * dots

    # Thick messy bushy adult eyebrows with individual hair strokes (asymmetrical goofy arch!)
    t_b = (ax - 0.007) / 0.038
    asym_b = np.where(x > 0, 0.0042, -0.0012)
    bz = ez + 0.0185 + asym_b + 0.0095 * np.sin(np.clip(t_b, 0, 1) * 2.5)
    bw = 0.0058 * (1.0 - 0.36 * np.clip(t_b, 0, 1) ** 2)
    br_h = 0.55 + 0.45 * noise(P * [5.0, 1.0, 1.5], 280.0)
    br_edge = 0.0012 * noise(P * [4.0, 1.0, 1.0], 210.0)
    br = ss(bw + 0.0012, bw - 0.0006, np.abs(z - bz + br_edge)) * (t_b > 0) * (t_b < 1) * fr
    A = mix(A, hx("1e1614") * br_h[..., None], 0.96 * br)
    H += 0.00065 * br * br_h
    R = np.where(br > 0.3, 0.65, R)

    # Natural chapped adult lips + glossy wet drool shine on right mouth corner (-X)!
    L_lip = lip / max(float(D["Skin_lip"].max()), 1e-6)
    lm = ss(0.07, 0.16, L_lip)
    A = mix(A, hx("b6625c"), 0.74 * lm)
    wet_corner = fr * np.exp(-((x + 0.022) / 0.014) ** 2 - ((z - (MOUTH_Z - 0.010)) / 0.016) ** 2)
    R = R * (1.0 - lm) + lm * 0.20
    R = R * (1.0 - 0.75 * wet_corner) + 0.08 * wet_corner

    # Dark horseshoe scalp fringe base w/ soft receding hairline stipple
    sc = tg == T["scalp"]
    sc_c = mix(np.broadcast_to(hx("242224"), P.shape), hx("1e5a64"), 0.34 * ss(-0.2, 0.8, noise(P, 110.0)))
    A = np.where(sc[..., None], sc_c, A)
    R = np.where(sc, 0.58, R)

    # Mouth interior & crooked gapped adult teeth w/ gum tint & tooth grooves!
    for k, c, r_ in (("mouth", "4a121a", 0.32), ("socket", "9a5046", 0.48), ("tongue", "c65062", 0.24)):
        w_ = tg == T[k]
        A = np.where(w_[..., None], hx(c) * (1 + 0.12 * noise(P, 200.0))[..., None], A)
        R = np.where(w_, r_, R)
    te = tg == T["teeth"]
    ta = np.arctan2(x, -(y + 0.085))
    gap = g2((ta / 0.20 + 0.5) % 1.0 - 0.5, 0.085) + 1.2 * g2(ta - 0.02, 0.045)
    t_col = mix(np.broadcast_to(hx("eee4c6"), P.shape), hx("d2be90"), 0.35 * ss(-0.2, 0.9, noise(P, 180.0)))
    t_col = t_col * (1.0 - 0.72 * np.clip(gap, 0, 1))[..., None]
    A = np.where(te[..., None], t_col, A)
    R = np.where(te, 0.16, R)
    ao = np.where(np.isin(tg, [T["teeth"], T["tongue"]]), 0.88, np.where(tg == T["mouth"], np.maximum(ao, 0.40), ao))

    # Hilarious bloodshot asymmetrical googly eyes (detailed radial hazel-brown iris + glossy catchlights!)
    for idx_e, (u0, px_off, py_off, ir_r) in enumerate((
        (0.60, 0.0018, 0.0012, 0.0048),
        (0.73, -0.0022, -0.0014, 0.0042),
    )):
        X, Y = (uu - u0) / 0.055 * 0.0175, (vv - 0.79) / 0.055 * 0.0175
        r_e = np.hypot(X, Y)
        r_p = np.hypot(X - px_off, Y - py_off)
        ang_p = np.arctan2(Y - py_off, X - px_off)
        E = (np.abs(uu - u0) < 0.06) & (np.abs(vv - 0.79) < 0.06)
        C = np.broadcast_to(hx("faf6ef"), P.shape).copy()
        # Subtle reddish corner sclera tint + tiny bloodshot veins
        veins = ss(0.0085, 0.016, r_e) * ss(0.55, 0.95, np.abs(np.sin(ang_p * 7.0 + r_e * 280.0)))
        C = mix(C, hx("d65e5c"), 0.28 * ss(0.010, 0.017, r_e) + 0.35 * veins)
        # Detailed radial striated hazel-amber iris + dark limbal border
        fib = 0.5 + 0.5 * np.sin(ang_p * 26.0 + 1.8 * np.sin(ang_p * 9.0))
        I = mix(np.broadcast_to(hx("967a4e"), P.shape), hx("4a341e"), 0.55 * fib)
        I = mix(I, hx("241812"), ss(ir_r * 0.72, ir_r * 0.98, r_p))
        C = mix(C, I, ss(ir_r + 0.00025, ir_r - 0.00025, r_p))
        # Crisp black pupil + twin bright specular catchlights!
        C = mix(C, hx("050508"), ss(ir_r * 0.54 + 0.0002, ir_r * 0.54 - 0.0002, r_p))
        C = mix(C, np.ones(3), 0.96 * ss(0.0014, 0.0009, np.hypot(X - px_off + 0.0017, Y - py_off - 0.0017)))
        C = mix(C, np.ones(3), 0.72 * ss(0.0008, 0.0004, np.hypot(X - px_off - 0.0015, Y - py_off + 0.0015)))
        A = np.where(E[..., None], C, A)
        R = np.where(E, 0.03, R)
        H = np.where(E, 0.0, H)
        ao = np.where(E, 1.0, ao)

    # Hair strips (4 cols): rich dark charcoal-brown roots -> vivid electric teal-cyan tips w/ fine strand highlights!
    x0, x1, y0, y1 = 0.545, 0.995, 0.01, 0.70
    HS = (uu > x0) & (uu < x1) & (vv > y0) & (vv < y1)
    cw = (x1 - x0) / 4.0
    k = np.clip(((uu - x0) / cw).astype(int), 0, 3)
    fu = ((uu - x0) / cw) % 1.0
    t = np.clip((vv - y0) / (y1 - y0), 0.0, 1.0)
    ln_ = nd.gaussian_filter(rng.normal(size=(48, N)), (1.4, 0.9), mode="wrap")
    ln_ /= ln_.std()
    sx = nd.map_coordinates(ln_, [t * 10.0 + 2.0 * k, uu * N + 6.0 * np.sin(t * 5.5 + k)], order=1, mode="wrap")
    fine = nd.gaussian_filter1d(rng.normal(size=N), 0.65)
    fine /= fine.std()
    sx = 0.68 * sx + 0.55 * np.broadcast_to(fine, (N, N))

    dark = mix(np.broadcast_to(hx("2c2624"), P.shape), hx("5c5048"), 0.48 * ss(0.2, 1.5, sx))
    dark = mix(dark, hx("121010"), 0.58 * ss(0.2, 1.5, -sx))
    teal = mix(np.broadcast_to(hx("2098a4"), P.shape), hx("6ce2e6"), 0.55 * ss(0.2, 1.5, sx))
    teal = mix(teal, hx("0e525c"), 0.58 * ss(0.2, 1.5, -sx))
    dye = ss(0.56, 0.20, t + 0.06 * sx + np.array([0.05, -0.05, 0.12, 0.0])[k])
    C = mix(dark, teal, dye)
    edge_sh = 1.0 - 0.30 * (np.abs(fu - 0.5) * 2.0) ** 2.0
    C *= edge_sh[..., None]
    A = np.where(HS[..., None], C, A)
    H = np.where(HS, 0.0010 * sx, H)
    R = np.where(HS, 0.44 - 0.07 * sx, R)
    ao = np.where(HS, 0.65 + 0.35 * ss(0.98, 0.70, t), ao)

    A = A * np.where(HS, 1.0, (0.46 + 0.54 * ss(0.04, 0.88, ao)))[..., None]
    mk = mask & ~HS
    nm = normal_from(H, P, mk, strength=1.5)
    hn = normal_from(H, np.stack([uu * 0.08 / cw, vv * 0.50 / (y1 - y0), vv * 0], -1), HS, strength=1.7)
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
    n1 = nd.gaussian_filter(rng.normal(size=(N, N)), 9.0, mode="wrap")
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

    # --- Tattered distressed knitted cotton shirts (fine rib knit, soft vertical drapery folds, authentic moth holes w/ frayed rings, stitch lines!)
    def shirt_tex(base_hex, dark_hex, light_hex, seed_off=0.0):
        def fn(u, v):
            # Subtle vertical drapery fold shading + woven cotton micro-variation
            drape = 0.5 + 0.5 * np.sin(u * 7.0 * 2.0 * math.pi + 0.5 + seed_off) * (1.0 - 0.5 * v)
            C = mix(flat(base_hex), hx(dark_hex), 0.26 * (1.0 - drape) + 0.22 * ss(-0.1, 1.4, n1))
            C = mix(C, hx(light_hex), 0.18 * drape * ss(0.1, 1.1, -n1))
            # Soft neckline & frayed tattered bottom-hem wear/grime
            C = mix(C, hx("543622"), 0.36 * ss(0.18, 0.0, v))
            C = mix(C, hx(dark_hex), 0.28 * ss(0.90, 1.0, v))
            # Contrast hand-stitched hem line near top & bottom edges
            st_line = (g2(np.abs(v - 0.92), 0.008) + g2(np.abs(v - 0.14), 0.008)) * (np.sin(u * 140.0) > 0.1)
            C = mix(C, hx(light_hex), 0.45 * np.clip(st_line, 0, 1))
            # Authentic small circular/oval moth holes with pale frayed thread ring around dark core!
            for hu, hv, hr in ((0.18, 0.26, 0.022), (0.64, 0.20, 0.018), (0.82, 0.46, 0.015), (0.37, 0.16, 0.020)):
                du_ = ((u - hu + seed_off) % 1.0) - 0.5
                du_ = np.minimum(np.abs(u - ((hu + seed_off) % 1.0)), 1.0 - np.abs(u - ((hu + seed_off) % 1.0)))
                d_h = np.hypot(du_ * 1.15, (v - hv) * 1.55)
                ring_h = ss(hr * 1.65, hr * 1.10, d_h) * ss(hr * 0.70, hr * 1.05, d_h)
                core_h = ss(hr * 1.05, hr * 0.65, d_h)
                C = mix(C, hx(light_hex), 0.55 * ring_h)
                C = mix(C, hx("24140e"), 0.90 * core_h)
            return C
        return fn

    def shirt_h(u, v):
        # Fine knitted jersey vertical micro-rib + soft fold height (NO crinkly blobs!)
        knit = 0.000045 * np.sin(u * 320.0) + 0.000030 * np.sin(v * 260.0)
        fold = 0.00018 * np.sin(u * 7.0 * 2.0 * math.pi + 0.5) * (1.0 - 0.5 * v)
        return knit + fold + 0.00004 * n2

    put("shirt_orange", shirt_tex("e4882a", "9c4c12", "f8ba6a", 0.0), shirt_h, 0.82, 0.0)
    put("shirt_teal", shirt_tex("309e9a", "185c5a", "74d6d2", 0.31), shirt_h, 0.80, 0.0)
    put("shirt_purple", shirt_tex("8052ac", "48246c", "bc96e2", 0.67), shirt_h, 0.80, 0.0)

    # Neon-lime webbed belt & glasses (diagonal nylon webbing rib + edge stitch!)
    def neon_tex(u, v):
        C = mix(flat("b4ea24"), hx("dcff52"), 0.28 * ss(0.1, 1.3, n1))
        web = 0.5 + 0.5 * np.sin((u * 90.0 + v * 90.0))
        C = mix(C, hx("86b414"), 0.16 * web)
        edge = (g2(np.abs(v - 0.12), 0.025) + g2(np.abs(v - 0.88), 0.025)) * (np.sin(u * 160.0) > 0.0)
        return mix(C, hx("ecff8a"), 0.35 * np.clip(edge, 0, 1))

    put("neon_green", neon_tex, lambda u, v: 0.00014 * np.sin(u * 90.0 + v * 90.0) + 0.00008 * n2, 0.30, 0.04)

    # Matching pink tartan plaid for belt loops & frayed shorts hem threads!
    def loop_plaid(u, v):
        s1 = g2(np.abs((u * 4.0) % 1.0 - 0.5), 0.12)
        s2 = g2(np.abs((v * 4.0) % 1.0 - 0.5), 0.12)
        C = mix(flat("ea3486"), hx("8a124a"), 0.58 * np.maximum(s1, s2))
        return mix(C, hx("280822"), 0.65 * g2(np.abs((u * 4.0) % 1.0 - 0.22), 0.04))

    put("belt_loop", loop_plaid, lambda u, v: 0.00018 * n2, 0.76, 0.0)

    # Brushed specular silver metal + fiberglass-grid glossy silver duct tape!
    put("silver", lambda u, v: mix(flat("e2e8f2"), hx("8e9ab0"), 0.35 * ss(-0.1, 1.3, n1)), lambda u, v: 0.00004 * np.sin(u * 220.0), 0.15, 1.0)
    put(
        "duct_tape",
        lambda u, v: mix(mix(flat("acb2bc"), hx("767e8a"), 0.34 * ss(0.0, 1.3, n1)), hx("d2d8e2"), 0.24 * (np.sin(u * 140.0) * np.sin(v * 140.0) > 0.3)),
        lambda u, v: 0.00016 * np.sin(u * 140.0) * np.sin(v * 140.0) + 0.00012 * n2,
        0.30,
        0.42,
    )
    put(
        "pocket",
        lambda u, v: mix(mix(flat("eae4d8"), hx("b4aa98"), 0.36 * ss(-0.1, 1.3, n1)), hx("9c907e"), 0.35 * g2(np.abs(v - 0.16), 0.025) * (np.sin(u * 120.0) > 0.0)),
        lambda u, v: 0.00018 * n1 + 0.00008 * n2,
        0.84,
        0.0,
    )

    # Mismatched wristbands: frayed terrycloth coral-red right; ribbed lime-green left
    put("wrist_red", lambda u, v: mix(flat("dc4c44"), hx("8a221c"), 0.36 * ss(-0.1, 1.3, n1)), lambda u, v: 0.00028 * np.sin(u * 160.0) + 0.00016 * n2, 0.88, 0.0)
    put("wrist_green", lambda u, v: mix(flat("58be3a"), hx("2a6a1a"), 0.32 * ss(0.0, 1.3, n1)), lambda u, v: 0.00028 * np.sin(u * 160.0) + 0.00016 * n2, 0.84, 0.0)

    # Slouchy yellow crew sock with crisp twin purple varsity stripes & vertical knit ribs (right leg)
    def sock_y(u, v):
        C = mix(flat("e6c846"), hx("ac8c20"), 0.28 * ss(0.0, 1.3, n1))
        st = g2(np.abs(v - 0.78), 0.028) + g2(np.abs(v - 0.88), 0.028)
        C = mix(C, hx("6c3898"), 0.94 * np.clip(st, 0, 1))
        # Subtle slouch fold darkening & heel dirt
        C = mix(C, hx("786428"), 0.22 * (0.5 + 0.5 * np.sin(v * 28.0)) * (v < 0.65))
        return C

    put("sock_yel", sock_y, lambda u, v: 0.00028 * np.sin(u * 140.0) + 0.00010 * n2, 0.86, 0.0)

    # Tall off-white polka-dot sock with crisp red dots & subtle worn shading (left leg)
    def sock_d(u, v):
        C = mix(flat("eae3d6"), hx("c2b8a8"), 0.26 * ss(0.0, 1.3, n1))
        du = ((u * 5.0) % 1.0) - 0.5
        dv = ((v * 6.0) % 1.0) - 0.5
        dots = ss(0.24, 0.17, np.hypot(du, dv))
        C = mix(C, hx("dc423a"), 0.92 * dots)
        return mix(C, hx("9a8e7a"), 0.24 * ss(0.18, 0.0, v))

    put("sock_dot", sock_d, lambda u, v: 0.00018 * np.sin(u * 130.0) + 0.00010 * n2, 0.86, 0.0)

    # Molded cyan orthopedic ankle brace + woven Velcro straps + perforated grey-white neoprene foam liner!
    put(
        "brace_cyan",
        lambda u, v: mix(mix(flat("3ec8e0"), hx("1c86a2"), 0.30 * ss(0.0, 1.3, n1)), hx("9ae8f6"), 0.28 * g2(np.abs(v - 0.92), 0.04)),
        lambda u, v: 0.00006 * n2,
        0.24,
        0.05,
    )
    put(
        "brace_strap",
        lambda u, v: mix(flat("1c7a94"), hx("0e4a5e"), 0.36 * ss(0.0, 1.3, n1)),
        lambda u, v: 0.00022 * np.sin(u * 150.0) * np.sin(v * 90.0) + 0.00012 * n2,
        0.74,
        0.0,
    )
    def pad_tex(u, v):
        du = ((u * 12.0) % 1.0) - 0.5
        dv = ((v * 8.0) % 1.0) - 0.5
        perf = ss(0.24, 0.14, np.hypot(du, dv))
        C = mix(flat("d8dce0"), hx("9aa2ac"), 0.28 * ss(0.0, 1.3, n1))
        return mix(C, hx("6c747e"), 0.50 * perf)

    put("brace_pad", pad_tex, lambda u, v: -0.00020 * ss(0.24, 0.14, np.hypot(((u * 12.0) % 1.0) - 0.5, ((v * 8.0) % 1.0) - 0.5)), 0.88, 0.0)

    # --- Super-detailed Beat-Up Mismatched Sneakers (canvas weave, panel seams, yellow chevron, purple quarter, scuffing!)
    def sh_r(u, v):
        C = mix(flat("d63430"), hx("8a1616"), 0.30 * ss(-0.1, 1.3, n1))
        # Crisp varsity yellow side chevron stripe!
        stripe = g2(np.abs(v - (0.36 + 0.10 * np.sin(u * 2.0 * math.pi))), 0.048)
        C = mix(C, hx("f0c832"), 0.94 * stripe)
        # Contrast white canvas panel top-stitching!
        seam = (g2(np.abs(v - 0.58), 0.012) + g2(np.abs(v - 0.24), 0.012)) * (np.sin(u * 180.0) > 0.1)
        C = mix(C, hx("f4eee2"), 0.72 * np.clip(seam, 0, 1))
        # Lower foxing border & street scuff grime
        C = mix(C, hx("eee8dc"), 0.92 * ss(0.16, 0.10, v))
        return mix(C, hx("4e3c30"), 0.38 * ss(0.16, 0.0, v) + 0.20 * ss(0.8, 1.5, n1))

    put("shoe_red", sh_r, lambda u, v: 0.00014 * np.sin(u * 220.0) * np.sin(v * 220.0) + 0.00015 * n2, 0.64, 0.0)

    def sh_l(u, v):
        C = mix(flat("a0ca48"), hx("744aa2"), ss(0.44, 0.54, v))
        # Panel stitching + worn grime scuffs
        seam = g2(np.abs(v - 0.49), 0.014) * (np.sin(u * 180.0) > 0.1)
        C = mix(C, hx("f2ecd8"), 0.68 * seam)
        C = mix(C, hx("5e7c24"), 0.26 * ss(0.2, 1.3, n1) * (v < 0.48))
        return mix(C, hx("4c3c30"), 0.36 * ss(0.18, 0.0, v))

    put("shoe_lime", sh_l, lambda u, v: 0.00014 * np.sin(u * 220.0) * np.sin(v * 220.0) + 0.00015 * n2, 0.62, 0.04)

    # Scuffed cream rubber sole & knurled rubber toe-cap bumper w/ dark foxing pin-stripe!
    def sole_tex(u, v):
        C = mix(flat("e2dacb"), hx("8a7c6a"), 0.42 * ss(0.32, 0.0, v) + 0.24 * ss(0.1, 1.3, n1))
        fox = g2(np.abs(v - 0.76), 0.035)
        return mix(C, hx("36302c"), 0.72 * fox)

    put("shoe_sole", sole_tex, lambda u, v: 0.00028 * np.sin(u * 160.0) + 0.00020 * n2, 0.74, 0.0)
    put(
        "shoe_toe",
        lambda u, v: mix(mix(flat("eae2d4"), hx("988a76"), 0.34 * ss(0.0, 1.3, n1)), hx("5e5244"), 0.35 * ss(0.22, 0.0, v)),
        lambda u, v: 0.00026 * np.sin((u + v) * 140.0) + 0.00012 * n2,
        0.66,
        0.0,
    )
    put("lace", lambda u, v: mix(flat("eee5d6"), hx("9e927e"), 0.36 * ss(0.0, 1.3, n1)), lambda u, v: 0.00020 * np.sin(u * 180.0), 0.80, 0.0)

    X = np.stack([uu * 0.42, vv * 0.42, vv * 0], -1)
    save("acc_albedo", A)
    save("acc_normal", normal_from(H, X, np.ones((N, N), bool), strength=1.2) * 0.5 + 0.5, N // 2)
    save("acc_orm", np.stack([np.ones((N, N)), R, M], -1), N // 2)


def glass():
    """RGBA texture: left half = translucent nerd eyeglass lenses w/ crisp diagonal glint; right half = wet glistening drool!"""
    N = 512
    vv, uu = np.meshgrid(1.0 - (np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
    ml = uu < 0.5
    glint = g2(np.abs((uu * 2.0 - 0.35) + (vv - 0.65) * 0.7), 0.075) + 0.45 * g2(np.abs((uu * 2.0 - 0.52) + (vv - 0.52) * 0.7), 0.035)
    col_l = mix(np.broadcast_to(hx("d8f4ff"), (N, N, 3)), hx("ffffff"), 0.88 * np.clip(glint, 0, 1))
    al_l = 0.14 + 0.36 * np.clip(glint, 0, 1)

    shine = g2(np.abs(((uu - 0.5) * 2.0) - 0.32), 0.11)
    col_r = mix(np.broadcast_to(hx("d4f2ff"), (N, N, 3)), hx("ffffff"), 0.94 * shine)
    al_r = 0.38 + 0.46 * shine

    col = np.where(ml[..., None], col_l, col_r)
    alpha = np.where(ml, al_l, al_r)
    save("glass_albedo", np.dstack([col, np.clip(alpha, 0.10, 0.86)]))


def lash():
    N = 256
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    for k in range(2):
        y0, y1 = (0, N // 2) if k == 0 else (N // 2, N)
        for i in range(44):
            x = int((i + 0.5) / 44 * N)
            L = int((0.28 + 0.42 * math.sin(math.pi * (i + 0.5) / 44)) * (N // 2))
            d.line([(x, y1), (x + int((i - 22) * 0.18), y1 - L)], fill=235, width=2)
    a = np.asarray(im, float) / 255.0
    rgb = np.zeros((N, N, 3))
    rgb[...] = hx("1a1412")
    save("lash", np.dstack([rgb, a]))


body()
head()
acc()
glass()
lash()
print("TEX DONE")

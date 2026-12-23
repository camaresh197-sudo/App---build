"""Stage 2 - 2048px 3D body-space & atlas PBR texture painter for Wacky Chili Dog Guy.
Outputs {body,head,coat,acc}_{albedo,normal,orm}.png, acc_emit.png, glass_albedo.png (RGBA), lash.png (RGBA)."""
import os
import sys
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd

D = dict(np.load(sys.argv[1]))
OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
SC = float(sys.argv[3]) if len(sys.argv) > 3 else 1.5

TAGS = [str(x) for x in D["TAGS"]]
T = {n: i for i, n in enumerate(TAGS)}
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
hx = lambda h: np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])
g2 = lambda x, s: np.exp(-(x / s) ** 2)
mix = lambda a, b, w: a * (1.0 - np.clip(np.asarray(w), 0, 1)[..., None]) + b * np.clip(np.asarray(w), 0, 1)[..., None]

rng = np.random.default_rng(313)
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


METAL = 0.45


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
    base = np.broadcast_to(hx("c98f70"), P.shape).copy()
    base = mix(base, hx("a4674d"), 0.30 * ss(-0.3, 0.9, n1))
    base = mix(base, hx("e2b695"), 0.22 * ss(0.2, 1.1, -n1))
    base = mix(base, hx("bf745e"), 0.16 * ss(0.2, 1.0, n2))
    h = 0.000035 * n2
    return base, h


def load_font(sz):
    for fp in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ):
        if os.path.exists(fp):
            return ImageFont.truetype(fp, sz)
    try:
        return ImageFont.load_default(size=sz)
    except TypeError:
        return ImageFont.load_default()


HEAD_TOP, EYE_Z, EYE_Y, NECK_Z, CHIN_Z, MOUTH_Z, WAIST_Z0, HEM_Z0, HEAD_CY0, ANKLE_Z0, KNEE_Z0 = D["landmarks"]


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

    # Subtle kneecap warmth (visible through ripped jeans!) + bare left foot/toes & soft toenail tips!
    A = mix(A, hx("bf7362"), 0.32 * np.exp(-((z - KNEE_Z0) / 0.035) ** 2) * fr * (ax < 0.22))
    lfoot = ss(ANKLE_Z0 + 0.01, ANKLE_Z0 - 0.05, z) * (x > 0.0)
    A = mix(A, hx("c27462"), 0.26 * lfoot)
    toenails = lfoot * ss(-0.115, -0.145, y) * ss(0.012, 0.026, z) * (no[..., 2] > 0.55)
    A = mix(A, hx("e8cab8"), 0.55 * toenails)
    R = np.where(toenails > 0.35, 0.26, R)

    # --- 1. WARM VINTAGE CREAM GRAPHIC TEE (peeking down center chest, rich folds & bold graphic!)
    tm = tg == T["tee"]
    t_fold = fbm(P * [1.6, 1.6, 2.5], 28.0)
    tee = np.broadcast_to(hx("c8c0ae"), P.shape).copy()
    tee = mix(tee, hx("a49a86"), 0.34 * ss(-0.1, 1.0, -t_fold))
    gx, gz = x, z - (WAIST_Z0 + 0.26)
    gr = np.hypot(gx, gz)
    ga = np.arctan2(gz, gx)
    star = ss(0.088 + 0.018 * np.sin(ga * 7.0), 0.072 + 0.018 * np.sin(ga * 7.0), gr) * fr
    inner_em = ss(0.046, 0.034, gr) * fr
    tee = mix(tee, hx("daa328"), 0.90 * star)
    tee = mix(tee, hx("c64628"), 0.85 * inner_em)
    A = np.where(tm[..., None], tee, A)
    H = np.where(tm, 0.00042 * t_fold + 0.00010 * noise(P, 220.0), H)
    R = np.where(tm, 0.88, R)

    # --- 2. OPEN REDDISH-MAROON PLAID FLANNEL SHIRT (peeking down chest & wrist cuffs!)
    fl = tg == T["flannel"]
    u_pl = (np.arctan2(x, -y) * 0.14 + x * 0.65) * 32.0
    v_pl = (z - WAIST_Z0) * 38.0
    f1 = np.abs((u_pl % 1.0) - 0.5)
    f2 = np.abs((v_pl % 1.0) - 0.5)
    band = np.maximum(ss(0.14, 0.07, f1), ss(0.14, 0.07, f2))
    cross = ss(0.14, 0.07, f1) * ss(0.14, 0.07, f2)
    thin = np.maximum(ss(0.035, 0.012, np.abs(f1 - 0.26)), ss(0.035, 0.012, np.abs(f2 - 0.26)))
    plaid = np.broadcast_to(hx("8e3742"), P.shape).copy()
    plaid = mix(plaid, hx("421c27"), 0.60 * band)
    plaid = mix(plaid, hx("20101a"), 0.54 * cross)
    plaid = mix(plaid, hx("d2b2a4"), 0.36 * thin)
    fl_fold = fbm(P * [1.5, 1.5, 2.2], 26.0)
    plaid = mix(plaid, hx("2a1016"), 0.26 * ss(0.1, 1.0, -fl_fold))
    A = np.where(fl[..., None], plaid, A)
    H = np.where(fl, 0.00050 * fl_fold + 0.00016 * noise(P, 200.0), H)
    R = np.where(fl, 0.88, R)

    # --- 3. DISTRESSED CHARCOAL-GREY WORN JEANS (twill weave, thigh scuffs, frayed knee rip borders — zero crotch smudge!)
    jn = tg == T["jeans"]
    twill = 0.5 * np.sin((x * 460.0 + z * 460.0))
    j_fold = fbm(P * [1.8, 1.8, 3.0], 26.0)
    denim = np.broadcast_to(hx("323438"), P.shape).copy()
    denim = mix(denim, hx("1e2024"), 0.45 * ss(-0.1, 1.0, -j_fold))
    # Worn dusty-grey fading & light chalky scuffs across front thighs & shins (matches concept art!)
    wear = fr * np.exp(-((z - (KNEE_Z0 + 0.14)) / 0.19) ** 2) * ss(0.16, 0.03, np.abs(ax - 0.09))
    denim = mix(denim, hx("5c5f63"), 0.52 * wear * (0.55 + 0.45 * ss(-0.2, 0.9, j_fold)))
    scuff = fr * ss(0.55, 1.25, noise(P * [3.5, 1.0, 1.8], 42.0)) * ss(HEM_Z0 + 0.04, WAIST_Z0 - 0.08, z)
    denim = mix(denim, hx("787670"), 0.28 * scuff)
    # Pale frayed denim cotton threads ringing both ripped knee holes!
    knee_ring = fr * np.exp(-((z - KNEE_Z0) / 0.038) ** 2) * ss(0.082, 0.034, np.abs(ax - 0.095))
    denim = mix(denim, hx("a4a29b"), 0.56 * knee_ring * ss(0.05, 0.95, noise(P, 300.0)))
    # Scuffed dirty hem cuffs
    denim = mix(denim, hx("544c42"), 0.40 * ss(HEM_Z0 + 0.10, HEM_Z0, z) * ss(-0.2, 0.9, noise(P, 65.0)))
    A = np.where(jn[..., None], denim, A)
    H = np.where(jn, 0.00068 * j_fold + 0.00018 * twill + 0.00016 * noise(P, 200.0), H)
    R = np.where(jn, 0.88 + 0.05 * noise(P, 110.0), R)

    A = A * (0.48 + 0.52 * ss(0.04, 0.88, ao))[..., None]
    nm = normal_from(H, P, mask, strength=1.5)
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
    R = 0.50 + 0.04 * noise(P, 90.0)
    M = np.zeros_like(R)
    ex, ey, ez = D["eye"][0]
    ex, ey, ez = abs(float(ex)), float(ey), float(ez)
    fr = y < (ey + 0.055)
    skin_m = tg == T["skin"]

    # Warm healthy charismatic cheek & nose blush + subtle smile lines
    A = mix(A, hx("d68472"), 0.24 * np.exp(-((ax - 0.040) / 0.022) ** 2 - ((z - (ez - 0.026)) / 0.016) ** 2) * fr)
    A = mix(A, hx("d88472"), 0.28 * np.exp(-(x / 0.014) ** 2 - ((z - (ez - 0.028)) / 0.012) ** 2) * fr)
    A = mix(A, hx("f8d6be"), 0.20 * np.exp(-(x / 0.006) ** 2 - ((z - (ez - 0.023)) / 0.006) ** 2) * fr)

    # Clean dark cartoon eyelid outline along upper/lower lid crease!
    L_lid = lid / max(float(D["Skin_lid"].max()), 1e-6)
    lid_rim = ss(0.16, 0.45, L_lid) * fr * skin_m
    A = mix(A, hx("341b18"), 0.58 * lid_rim)

    # Charming visible 2-day scruffy jawline, chin & upper-lip stubble (matches concept art!)
    jaw_st = (y < ey + 0.092) * ss(ez - 0.022, MOUTH_Z - 0.002, z) * ss(CHIN_Z - 0.026, CHIN_Z + 0.004, z) * ss(0.076, 0.044, ax)
    ulip_st = fr * np.exp(-(x / 0.028) ** 2) * ss(MOUTH_Z + 0.018, MOUTH_Z + 0.007, z) * ss(MOUTH_Z + 0.001, MOUTH_Z + 0.005, z)
    stubble = np.clip(np.maximum(jaw_st, ulip_st * 0.85), 0, 1) * skin_m
    dots = ss(0.05, 1.05, noise(P, 480.0)) * ss(-0.20, 0.90, noise(P, 260.0, 3.0))
    A = mix(A, hx("483226"), 0.60 * stubble * (0.48 + 0.52 * dots))
    H += 0.00015 * stubble * dots
    R = R + 0.08 * stubble * dots

    # Expressive organic tapered dark chestnut eyebrows (feathered tail, left brow charmingly arched!)
    t_b = np.clip((ax - 0.007) / 0.041, 0.0, 1.0)
    end_tap = ss(0.0, 0.12, t_b) * ss(1.0, 0.52, t_b)
    asym_b = np.where(x > 0, 0.0030, -0.0005)
    bz = ez + 0.0195 + asym_b + 0.0072 * np.sin(t_b * math.pi * 0.80) - 0.0025 * ss(0.65, 1.0, t_b)
    bw = 0.0052 * (0.42 + 0.68 * np.sin(t_b * math.pi) ** 0.65)
    br_h = 0.60 + 0.40 * noise(P * [5.5, 1.0, 1.5], 280.0)
    br_edge = 0.0009 * noise(P * [6.0, 1.0, 1.5], 240.0)
    br = ss(bw + 0.0012, bw - 0.0005, np.abs(z - bz + br_edge)) * end_tap * fr * skin_m
    A = mix(A, hx("362115") * br_h[..., None], 0.90 * br)
    H += 0.00070 * br * br_h
    R = np.where(br > 0.3, 0.74, R)

    # Healthy warm natural lips
    L_lip = lip / max(float(D["Skin_lip"].max()), 1e-6)
    lm = ss(0.07, 0.16, L_lip)
    A = mix(A, hx("b66960"), 0.65 * lm)
    R = R * (1.0 - lm) + lm * 0.28

    # Dark chestnut scalp under hair cap & locks
    sc = tg == T["scalp"]
    A = np.where(sc[..., None], hx("362014") * (1.0 + 0.10 * noise(P, 140.0))[..., None], A)
    R = np.where(sc, 0.68, R)

    # Mouth interior & clean bright teeth
    for k, c, r_ in (("mouth", "4a141c", 0.30), ("socket", "9a5248", 0.45), ("tongue", "cc5a6a", 0.22)):
        w_ = tg == T[k]
        A = np.where(w_[..., None], hx(c) * (1 + 0.10 * noise(P, 200.0))[..., None], A)
        R = np.where(w_, r_, R)
    te = tg == T["teeth"]
    ta = np.arctan2(x, -(y + 0.085))
    seams = g2((ta / 0.17 + 0.5) % 1.0 - 0.5, 0.070)
    t_col = hx("f4efe4") * (1.0 - 0.45 * np.clip(seams, 0, 1))[..., None]
    A = np.where(te[..., None], t_col, A)
    R = np.where(te, 0.14, R)
    ao = np.where(np.isin(tg, [T["teeth"], T["tongue"]]), 0.90, np.where(tg == T["mouth"], np.maximum(ao, 0.40), ao))

    # Rich soulful warm hazel-brown eyes (larger natural iris + upper-lid shadow so gaze feels warm & relaxed!)
    for u0 in (0.60, 0.73):
        X, Y = (uu - u0) / 0.055 * 0.0175, (vv - 0.79) / 0.055 * 0.0175
        r_e = np.hypot(X, Y)
        ang_e = np.arctan2(Y, X)
        ir_r = 0.0074
        E = (np.abs(uu - u0) < 0.06) & (np.abs(vv - 0.79) < 0.06)
        C = np.broadcast_to(hx("ede8e0"), P.shape).copy()
        C = mix(C, hx("c88882"), 0.20 * ss(0.011, 0.017, r_e))
        C *= (1.0 - 0.36 * ss(0.0010, 0.0105, Y))[..., None]
        fib = 0.5 + 0.5 * np.sin(ang_e * 28.0 + 1.5 * np.sin(ang_e * 11.0))
        I = mix(np.broadcast_to(hx("684224"), P.shape), hx("321d0e"), 0.55 * fib)
        I = mix(I, hx("9e703a"), 0.36 * ss(ir_r * 0.65, ir_r * 0.34, r_e))
        I = mix(I, hx("160e08"), ss(ir_r * 0.75, ir_r * 0.98, r_e))
        C = mix(C, I, ss(ir_r + 0.0003, ir_r - 0.0003, r_e))
        C = mix(C, hx("040406"), ss(ir_r * 0.46 + 0.0002, ir_r * 0.46 - 0.0002, r_e))
        C = mix(C, np.ones(3), 0.94 * ss(0.0019, 0.0011, np.hypot(X + 0.0020, Y - 0.0020)))
        C = mix(C, np.ones(3), 0.68 * ss(0.0009, 0.0005, np.hypot(X - 0.0018, Y + 0.0017)))
        A = np.where(E[..., None], C, A)
        R = np.where(E, 0.04, R)
        H = np.where(E, 0.0, H)
        ao = np.where(E, 1.0, ao)

    # Rich matte-natural tousled chestnut-brown hair strips (ZERO shiny plastic highlight!)
    x0, x1, y0, y1 = 0.545, 0.995, 0.01, 0.70
    HS = (uu > x0) & (uu < x1) & (vv > y0) & (vv < y1)
    cw = (x1 - x0) / 4.0
    k = np.clip(((uu - x0) / cw).astype(int), 0, 3)
    fu = ((uu - x0) / cw) % 1.0
    t = np.clip((vv - y0) / (y1 - y0), 0.0, 1.0)
    ln_ = nd.gaussian_filter(rng.normal(size=(48, N)), (1.4, 0.9), mode="wrap")
    ln_ /= ln_.std()
    sx_h = nd.map_coordinates(ln_, [t * 10.0 + 2.0 * k, uu * N + 5.0 * np.sin(t * 5.0 + k)], order=1, mode="wrap")
    fine = nd.gaussian_filter1d(rng.normal(size=N), 0.65)
    fine /= fine.std()
    sx_h = 0.68 * sx_h + 0.52 * np.broadcast_to(fine, (N, N))
    h_col = mix(np.broadcast_to(hx("4a2d19"), P.shape), hx("7c502f"), 0.50 * ss(0.15, 1.4, sx_h) + 0.18 * ss(0.6, 0.1, t))
    h_col = mix(h_col, hx("211209"), 0.62 * ss(0.15, 1.4, -sx_h) + 0.30 * ss(0.70, 1.0, t))
    h_col *= (1.0 - 0.22 * (np.abs(fu - 0.5) * 2.0) ** 2.0)[..., None]
    A = np.where(HS[..., None], h_col, A)
    H = np.where(HS, 0.0011 * sx_h, H)
    R = np.where(HS, 0.68 - 0.05 * sx_h, R)
    ao = np.where(HS, 0.68 + 0.32 * ss(0.98, 0.65, t), ao)

    A = A * np.where(HS, 1.0, (0.48 + 0.52 * ss(0.04, 0.88, ao)))[..., None]
    mk = mask & ~HS
    nm = normal_from(H, P, mk, strength=1.5)
    hn = normal_from(H, np.stack([uu * 0.08 / cw, vv * 0.50 / (y1 - y0), vv * 0], -1), HS, strength=1.7)
    nm = np.where(HS[..., None], hn, nm)
    save("head_albedo", A)
    save("head_normal", nm * 0.5 + 0.5, N // 2)
    save("head_orm", np.stack([0.36 + 0.64 * ao, R, M], -1), N // 2)


def coat():
    """Dedicated 2048px long-fiber shaggy brown fur coat PBR atlas (deep combed sable fur + wooden buttons!)."""
    N = int(1024 * SC)
    vv, uu = np.meshgrid(1.0 - (np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
    fur_coarse = nd.gaussian_filter(rng.normal(size=(N, N)), (22.0, 1.8), mode="wrap")
    fur_coarse /= fur_coarse.std()
    fur_fine = nd.gaussian_filter(rng.normal(size=(N, N)), (8.5, 0.70), mode="wrap")
    fur_fine /= fur_fine.std()
    fur_clump = nd.gaussian_filter(rng.normal(size=(N, N)), (26.0, 10.0), mode="wrap")
    fur_clump /= fur_clump.std()
    fib = 0.52 * fur_fine + 0.40 * fur_coarse + 0.25 * fur_clump

    A = np.broadcast_to(hx("684224"), (N, N, 3)).copy()
    A = mix(A, hx("9c6c3e"), 0.52 * ss(0.12, 1.5, fib))
    A = mix(A, hx("321b0c"), 0.68 * ss(0.08, 1.5, -fib))
    tuft_m = (uu >= 0.55) & (vv >= 0.25)
    t_v = np.clip((vv - 0.25) / 0.75, 0.0, 1.0)
    tuft_c = mix(A, hx("aa7a4a"), 0.30 * ss(0.55, 0.05, t_v))
    tuft_c = mix(tuft_c, hx("2e180a"), 0.38 * ss(0.70, 1.0, t_v))
    A = np.where(tuft_m[..., None], tuft_c, A)

    H = 0.00062 * fur_fine + 0.00050 * fur_coarse + 0.00032 * fur_clump
    R = np.clip(0.92 - 0.05 * fib, 0.80, 0.98)
    M = np.zeros((N, N))

    btn_m = (uu >= 0.55) & (vv < 0.24)
    bu = (uu - 0.55) / 0.44 - 0.5
    bv = vv / 0.24 - 0.5
    br = np.hypot(bu, bv)
    btn_c = mix(np.broadcast_to(hx("462c1c"), (N, N, 3)), hx("28160c"), 0.55 * ss(0.32, 0.46, br))
    holes = np.zeros((N, N))
    for hx_b, hy_b in ((-0.10, -0.10), (0.10, -0.10), (-0.10, 0.10), (0.10, 0.10)):
        holes = np.maximum(holes, ss(0.055, 0.030, np.hypot(bu - hx_b, bv - hy_b)))
    btn_c = mix(btn_c, hx("120a06"), 0.90 * holes)
    A = np.where(btn_m[..., None], btn_c, A)
    H = np.where(btn_m, -0.0004 * holes + 0.0001 * fur_clump, H)
    R = np.where(btn_m, 0.36, R)

    X = np.stack([uu * 0.48, vv * 0.48, vv * 0], -1)
    save("coat_albedo", A)
    save("coat_normal", normal_from(H, X, np.ones((N, N), bool), strength=2.0) * 0.5 + 0.5, N // 2)
    save("coat_orm", np.stack([np.ones((N, N)), R, M], -1), N // 2)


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
    EM = np.zeros((N, N, 3))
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

    # --- Chili dog food textures (mouth-watering stylized PBR!)
    put("bun", lambda u, v: mix(mix(flat("e6b064"), hx("b87630"), 0.45 * ss(0.1, 1.2, n1)), hx("f8ddb0"), 0.35 * ss(0.3, 1.3, -n1)), lambda u, v: 0.00018 * n2, 0.72, 0.0)
    put("sausage", lambda u, v: mix(flat("b43e2a"), hx("721c12"), 0.36 * ss(0.0, 1.3, n1)), lambda u, v: 0.00008 * n2, 0.24, 0.02)
    put("chili", lambda u, v: mix(mix(flat("6e2e18"), hx("381408"), 0.48 * ss(-0.1, 1.2, n2)), hx("a64e24"), 0.32 * ss(0.4, 1.4, n1)), lambda u, v: 0.00045 * n2 + 0.00020 * n1, 0.32, 0.0)
    put("cheese", lambda u, v: mix(flat("f4c436"), hx("dc9216"), 0.32 * ss(0.0, 1.2, n1)), lambda u, v: 0.00010 * n2, 0.34, 0.0)
    put("mustard", lambda u, v: mix(flat("f2cc22"), hx("caa010"), 0.25 * ss(0.0, 1.2, n1)), lambda u, v: 0.00006 * n2, 0.28, 0.0)

    # --- Chili-dog-colored mini chest pistol!
    put("pistol_grip", lambda u, v: mix(flat("d89a50"), hx("9a5c24"), 0.38 * ss(0.0, 1.2, n1)), lambda u, v: 0.00012 * n2, 0.56, 0.0)
    put("pistol_chili", lambda u, v: mix(mix(flat("9e4422"), hx("56200e"), 0.44 * ss(-0.1, 1.2, n2)), hx("eab838"), 0.38 * ss(0.45, 1.15, n1)), lambda u, v: 0.00025 * n2, 0.36, 0.12)
    put("pistol_metal", lambda u, v: mix(flat("4a4e56"), hx("222428"), 0.38 * ss(0.0, 1.2, n1)), lambda u, v: 0.00006 * n2, 0.28, 0.92)

    # --- Harness, phone cases, zipper & metal
    put("harness", lambda u, v: mix(flat("2a2c30"), hx("181a1e"), 0.35 * (0.5 + 0.5 * np.sin(u * 140.0))), lambda u, v: 0.00018 * np.sin(u * 140.0), 0.78, 0.0)
    put("phone_case", lambda u, v: mix(flat("202226"), hx("101114"), 0.30 * ss(0.0, 1.2, n1)), lambda u, v: 0.00005 * n2, 0.42, 0.15)
    put("zipper", lambda u, v: mix(flat("2a2622"), hx("8a7c66"), 0.45 * (np.sin(u * 260.0) > 0.2)), lambda u, v: 0.00025 * np.sin(u * 260.0), 0.34, 0.70)
    put("metal", lambda u, v: mix(flat("cfd4dc"), hx("7a8290"), 0.34 * ss(0.0, 1.2, n1)), lambda u, v: 0.00004 * n2, 0.20, 1.0)

    # --- Tan fanny pack & Pretendo Bitch 2 handheld console colors
    put("fanny_tan", lambda u, v: mix(flat("be9c6e"), hx("8c6c42"), 0.34 * ss(-0.1, 1.3, n1)), lambda u, v: 0.00018 * np.sin(u * 180.0) * np.sin(v * 180.0) + 0.00012 * n2, 0.80, 0.0)
    put("console_body", lambda u, v: mix(flat("22262c"), hx("14161a"), 0.30 * ss(0.0, 1.2, n1)), lambda u, v: 0.00004 * n2, 0.32, 0.18)
    put("console_screen", lambda u, v: mix(flat("1a2634"), hx("385a78"), 0.45 * ss(0.8, 0.1, np.hypot(u - 0.3, v - 0.7))), lambda u, v: 0.0, 0.06, 0.25)
    put("joycon_blue", lambda u, v: mix(flat("34a8e4"), hx("1e7cb6"), 0.25 * ss(0.0, 1.3, n1)), lambda u, v: 0.00004 * n2, 0.36, 0.04)
    put("joycon_red", lambda u, v: mix(flat("ec5652"), hx("ba2e2c"), 0.25 * ss(0.0, 1.3, n1)), lambda u, v: 0.00004 * n2, 0.36, 0.04)
    put("lanyard", lambda u, v: mix(flat("3e7eb0"), hx("24547a"), 0.32 * (0.5 + 0.5 * np.sin(u * 120.0))), lambda u, v: 0.00016 * np.sin(u * 120.0), 0.82, 0.0)

    # --- Beat-up olive-brown sneakers
    put("shoe_canvas", lambda u, v: mix(mix(flat("72604c"), hx("4a3c2e"), 0.38 * ss(-0.1, 1.3, n1)), hx("968268"), 0.26 * ss(0.4, 1.3, -n1)), lambda u, v: 0.00018 * np.sin(u * 220.0) * np.sin(v * 220.0) + 0.00012 * n2, 0.76, 0.0)
    def sole_tex(u, v):
        C = mix(flat("dfd6c4"), hx("8a7c68"), 0.42 * ss(0.32, 0.0, v) + 0.24 * ss(0.1, 1.3, n1))
        return mix(C, hx("36302c"), 0.70 * g2(np.abs(v - 0.75), 0.035))
    put("shoe_sole", sole_tex, lambda u, v: 0.00024 * n2, 0.72, 0.0)
    put("shoe_toe", lambda u, v: mix(flat("e4dccb"), hx("948670"), 0.38 * ss(0.0, 1.3, n1)), lambda u, v: 0.00020 * n2, 0.68, 0.0)
    put("lace", lambda u, v: mix(flat("ebe4d4"), hx("9a8e7c"), 0.34 * ss(0.0, 1.3, n1)), lambda u, v: 0.00018 * np.sin(u * 180.0), 0.82, 0.0)

    # --- CRISP PIL-PAINTED HERO GRAPHICS (3 distinct phones + "PRETENDO BITCH 2" fanny pack!)
    pil_im = Image.fromarray((np.clip(A, 0, 1) * 255 + 0.5).astype(np.uint8))
    pil_em = Image.fromarray((np.clip(EM, 0, 1) * 255 + 0.5).astype(np.uint8))
    dr = ImageDraw.Draw(pil_im)
    de = ImageDraw.Draw(pil_em)

    def rect_px(key):
        x0, x1, y0, y1 = RECT[key]
        return int(x0 * N), int((1.0 - y1) * N), int(x1 * N), int((1.0 - y0) * N)

    # 1. Phone 1: Cracked black glass screen with crisp radiating spiderweb fractures!
    x0, y0, x1, y1 = rect_px("phone_cracked")
    dr.rectangle([x0, y0, x1, y1], fill=(24, 28, 36))
    cx, cy = (x0 + x1) // 2, int(y0 + (y1 - y0) * 0.44)
    for ang_d in (12, 48, 86, 128, 165, 205, 245, 290, 330):
        ang = math.radians(ang_d)
        r_max = min(x1 - x0, y1 - y0) * 0.62
        p1 = (cx + int(math.cos(ang) * r_max * 0.45), cy + int(math.sin(ang) * r_max * 0.45))
        p2 = (cx + int(math.cos(ang + 0.14) * r_max), cy + int(math.sin(ang + 0.14) * r_max))
        dr.line([(cx, cy), p1, p2], fill=(220, 232, 245), width=max(2, N // 512))
    for rr in (0.12, 0.24, 0.36):
        rad = int(min(x1 - x0, y1 - y0) * rr)
        dr.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(185, 205, 222), width=max(1, N // 768))
    dr.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=(245, 250, 255))

    # 2. Phone 2: Glowing rich sky-blue/indigo smartphone UI with vivid colorful app icons (+ subtle emission!)
    x0, y0, x1, y1 = rect_px("phone_glow")
    pw, ph = x1 - x0, y1 - y0
    for yy in range(y0, y1):
        t = (yy - y0) / max(ph, 1)
        col_bg = (int(56 + 78 * t), int(136 - 26 * t), int(218 - 18 * t))
        dr.line([(x0, yy), (x1, yy)], fill=col_bg)
        de.line([(x0, yy), (x1, yy)], fill=(int(col_bg[0] * 0.28), int(col_bg[1] * 0.28), int(col_bg[2] * 0.28)))
    # Colorful app icon grid (3x4 + bottom dock)
    app_cols = [
        (235, 68, 64), (58, 195, 88), (52, 130, 235), (242, 180, 32),
        (178, 82, 232), (240, 122, 36), (42, 188, 208), (232, 78, 152),
        (82, 202, 142), (242, 152, 58), (92, 102, 238), (225, 58, 92),
    ]
    ic_s = max(8, pw // 7)
    for idx_i, col_i in enumerate(app_cols):
        rr_i, cc_i = divmod(idx_i, 4)
        ix = x0 + int(pw * (0.14 + cc_i * 0.22))
        iy = y0 + int(ph * (0.20 + rr_i * 0.16))
        dr.rounded_rectangle([ix, iy, ix + ic_s, iy + ic_s], radius=max(3, ic_s // 4), fill=col_i, outline=(245, 248, 255), width=2)
        de.rounded_rectangle([ix, iy, ix + ic_s, iy + ic_s], radius=max(3, ic_s // 4), fill=(int(col_i[0] * 0.42), int(col_i[1] * 0.42), int(col_i[2] * 0.42)))
    # Bottom dock bar
    dr.rounded_rectangle([x0 + pw // 10, y1 - ph // 6, x1 - pw // 10, y1 - ph // 20], radius=10, fill=(180, 208, 240))

    # 3. Phone 3: Dark matte triple-camera phone back covered in colorful wacky stickers!
    x0, y0, x1, y1 = rect_px("phone_stickers")
    pw, ph = x1 - x0, y1 - y0
    dr.rectangle([x0, y0, x1, y1], fill=(54, 56, 66))
    # Yellow smiley sticker
    sx, sy, sr = x0 + int(pw * 0.62), y0 + int(ph * 0.36), int(pw * 0.14)
    dr.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(252, 214, 48), outline=(255, 255, 255), width=3)
    dr.ellipse([sx - sr // 2, sy - sr // 3, sx - sr // 5, sy - sr // 10], fill=(25, 25, 25))
    dr.ellipse([sx + sr // 5, sy - sr // 3, sx + sr // 2, sy - sr // 10], fill=(25, 25, 25))
    dr.arc([sx - sr // 2, sy - sr // 5, sx + sr // 2, sy + sr // 2], 15, 165, fill=(25, 25, 25), width=3)
    # Pizza slice sticker
    px, py = x0 + int(pw * 0.32), y0 + int(ph * 0.56)
    dr.polygon([(px, py - int(pw * 0.16)), (px - int(pw * 0.15), py + int(pw * 0.14)), (px + int(pw * 0.15), py + int(pw * 0.14))], fill=(246, 188, 58), outline=(255, 255, 255))
    dr.ellipse([px - 6, py - 2, px + 6, py + 10], fill=(210, 52, 42))
    # Pink star / rainbow sticker on lower right
    rx, ry, rr_s = x0 + int(pw * 0.68), y0 + int(ph * 0.72), int(pw * 0.16)
    dr.rounded_rectangle([rx - rr_s, ry - rr_s // 2, rx + rr_s, ry + rr_s // 2], radius=8, fill=(240, 88, 156), outline=(255, 255, 255), width=3)
    dr.rounded_rectangle([rx - rr_s + 6, ry - rr_s // 4, rx + rr_s - 6, ry + rr_s // 4], radius=5, fill=(72, 206, 232))
    # Bright coral chili-pepper sticker on lower left
    cx_s, cy_s = x0 + int(pw * 0.32), y0 + int(ph * 0.80)
    dr.ellipse([cx_s - int(pw * 0.16), cy_s - int(pw * 0.08), cx_s + int(pw * 0.16), cy_s + int(pw * 0.08)], fill=(235, 72, 48), outline=(255, 255, 255), width=3)

    # 4. "PRETENDO BITCH 2" Fanny Pack Front Panel (crisp warm canvas + stitched pocket + bold black text!)
    x0, y0, x1, y1 = rect_px("fanny_front")
    pw, ph = x1 - x0, y1 - y0
    dr.rectangle([x0, y0, x1, y1], fill=(192, 158, 112))
    # Subtle stitched border & top zipper seam
    m_p = max(6, pw // 24)
    dr.rounded_rectangle([x0 + m_p, y0 + m_p, x1 - m_p, y1 - m_p], radius=12, outline=(124, 94, 58), width=max(2, N // 512))
    dr.line([(x0 + m_p, y0 + int(ph * 0.18)), (x1 - m_p, y0 + int(ph * 0.18))], fill=(62, 46, 32), width=max(4, N // 320))
    fnt = load_font(max(22, int(ph * 0.25)))
    for line, y_frac in (("PRETENDO", 0.34), ("BITCH 2", 0.64)):
        bb = dr.textbbox((0, 0), line, font=fnt)
        tw = bb[2] - bb[0]
        tx = x0 + (pw - tw) // 2
        ty = y0 + int(ph * y_frac) - (bb[3] - bb[1]) // 2
        dr.text((tx, ty), line, fill=(28, 22, 18), font=fnt)

    A = np.asarray(pil_im, float) / 255.0
    EM = np.asarray(pil_em, float) / 255.0
    # Lower roughness on glass phone screens & glossy stickers!
    for k_g in ("phone_cracked", "phone_glow", "phone_stickers"):
        x0_u, x1_u, y0_u, y1_u = RECT[k_g]
        mw = (uu >= x0_u) & (uu < x1_u) & (vv >= y0_u) & (vv < y1_u)
        R = np.where(mw, 0.14 if k_g != "phone_stickers" else 0.32, R)
        M = np.where(mw, 0.12, M)

    X = np.stack([uu * 0.42, vv * 0.42, vv * 0], -1)
    save("acc_albedo", A)
    save("acc_emit", EM, N // 2)
    save("acc_normal", normal_from(H, X, np.ones((N, N), bool), strength=1.2) * 0.5 + 0.5, N // 2)
    save("acc_orm", np.stack([np.ones((N, N)), R, M], -1), N // 2)


def glass():
    N = 512
    vv, uu = np.meshgrid(1.0 - (np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
    glint = g2(np.abs((uu * 2.0 - 0.35) + (vv - 0.65) * 0.7), 0.08) + 0.45 * g2(np.abs((uu * 2.0 - 0.52) + (vv - 0.52) * 0.7), 0.035)
    col = mix(np.broadcast_to(hx("d4f0ff"), (N, N, 3)), hx("ffffff"), 0.88 * np.clip(glint, 0, 1))
    alpha = 0.12 + 0.36 * np.clip(glint, 0, 1)
    save("glass_albedo", np.dstack([col, np.clip(alpha, 0.08, 0.70)]))


def lash():
    N = 256
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    for k in range(2):
        y0, y1 = (0, N // 2) if k == 0 else (N // 2, N)
        for i in range(44):
            x = int((i + 0.5) / 44 * N)
            L = int((0.24 + 0.36 * math.sin(math.pi * (i + 0.5) / 44)) * (N // 2))
            d.line([(x, y1), (x + int((i - 22) * 0.16), y1 - L)], fill=225, width=2)
    a = np.asarray(im, float) / 255.0
    rgb = np.zeros((N, N, 3))
    rgb[...] = hx("261812")
    save("lash", np.dstack([rgb, a]))


body()
head()
coat()
acc()
glass()
lash()
print("TEX DONE")

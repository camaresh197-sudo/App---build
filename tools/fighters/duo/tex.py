"""Stage 2 - paints every texture from geometry.  python3 tex.py g.npz OUTDIR [scale] [names]
Every texel knows its place on the model, so skin, prints, stitching and coat are painted in real space and cross the UV seams cleanly.
All artwork (mask print, daisies, cat on the backpack, shoe pattern) is drawn here from shapes. Heights in metres -> tangent normals."""
import sys, os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fields
D = dict(np.load(sys.argv[1])); OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True); SC = float(sys.argv[3]) if len(sys.argv) > 3 else 1
T = {str(n): i for i, n in enumerate(D["TAGS"])}; MH = os.environ.get("MPFB_DATA", "/home/user/makehumancommunity/mpfb2/src/mpfb/data") + "/textures/"
ss = fields.ss; hx = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]); g2 = lambda x, s: np.exp(-(np.asarray(x) / s) ** 2)
L = dict(eye=D["eye"][0], mouth=D["mouth"], ear=D["ear"])
VOL = np.random.default_rng(3).normal(size=(24, 24, 24))
def noise(P, f, o=0): f = np.broadcast_to(f, 3); return nd.map_coordinates(VOL, [(P[..., i] * f[i] + 7.3 * i + o) % 24 for i in range(3)], order=1, mode="grid-wrap") * .8
def fbm(P, f): return noise(P, f) * .55 + noise(P, np.multiply(f, 2.1), 3) * .3 + noise(P, np.multiply(f, 4.3), 9) * .15
def mix(a, b, w): w = np.clip(np.asarray(w), 0, 1)[..., None]; return a * (1 - w) + b * w


def raster(uv, vals, tag, N):
    buf = [np.zeros((N, N, v.shape[2] if v.ndim == 3 else 1), np.float32) for v in vals]; tg = -np.ones((N, N), int)
    for k in range(len(uv)):
        p = np.stack([uv[k, :, 0] * N - .5, (1 - uv[k, :, 1]) * N - .5], 1); lo = np.maximum(np.floor(p.min(0)).astype(int), 0); hi = np.minimum(np.ceil(p.max(0)).astype(int) + 1, N)
        if (hi <= lo).any(): continue
        a, b, c = p; det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9: continue
        X, Y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1])); w1 = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / det; w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / det; w0 = 1 - w1 - w2; m = (w0 > -.03) & (w1 > -.03) & (w2 > -.03)
        if not m.any(): continue
        y, x = Y[m], X[m]; W = np.stack([w0[m], w1[m], w2[m]], 1); tg[y, x] = tag[k]
        for B, v in zip(buf, vals): vv = v[k] if v.ndim == 3 else v[k][:, None]; B[y, x] = W @ vv
    return buf, tg
def fill(img, mask): i = nd.distance_transform_edt(~mask, return_distances=False, return_indices=True); return img[tuple(i)]
def normal_from(h, P, mask):
    dx = np.linalg.norm(np.gradient(P, axis=1), axis=2); dy = np.linalg.norm(np.gradient(P, axis=0), axis=2); good = nd.binary_erosion(mask, iterations=2); med = np.median(dx[good]); dx = np.clip(dx, med * .3, med * 4); dy = np.clip(dy, med * .3, med * 4)
    gx = np.gradient(h, axis=1) / dx; gy = np.gradient(h, axis=0) / dy; gx[~good] = 0; gy[~good] = 0; n = np.stack([-gx, gy, np.ones_like(h)], -1); return n / np.linalg.norm(n, axis=2, keepdims=True)
def save(name, img): Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, name + ".png"))
METAL = .30        # no reflection probe on the stages: full metal renders black in the compatibility renderer
def write(name, A, H, R, M, ao, P, mask, lowao=.55, occ=1.0):
    ao = np.clip(ao, 0, 1); n = normal_from(H, P, mask); A = A * (1 - (1 - ao) * lowao * .55)[..., None]
    save(name + "_albedo", fill(A, mask)); save(name + "_normal", fill(n * .5 + .5, mask)); save(name + "_orm", fill(np.stack([1 - (1 - ao) * occ, R, M * METAL], -1), mask))
def load(names, N, extra=()):
    """rasterise several objects into one sheet"""
    uv = np.concatenate([D[n + "_uv"] for n in names]); tg = np.concatenate([D[n + "_tag"] for n in names]); f = lambda k: np.concatenate([D[n + "_" + k] for n in names]); return raster(uv, [f("p"), f("o"), f("n"), f("ao")] + [D[e] for e in extra], tg, N)


# ================================================================= skin
SKIN = hx("d8a184")
def skin(P, no, face):
    a = np.broadcast_to(SKIN, P.shape).copy(); n = fbm(P, 26); a = mix(a, hx("c98568"), .30 * ss(.05, .8, n)); a = mix(a, hx("e6b89d"), .30 * ss(.05, .8, -n)); a *= (1 + .025 * fbm(P + 2, 120))[..., None]
    a = mix(a, hx("8f5236"), .30 * ss(1.45, 1.9, noise(P, 700)) * ss(0, .5, noise(P, 14)))
    return a, .00005 * noise(P, 1300) + .00004 * noise(P, 2700, 5)
def muv(img, U): im = np.asarray(Image.open(MH + img).convert("L"), np.float32) / 255; h, w = im.shape; return nd.map_coordinates(im, [(1 - U[..., 1]) * (h - 1), U[..., 0] * (w - 1)], order=1, mode="nearest")


def head():
    N = int(2048 * SC); m = D["Skin_mat"] == 1; g = lambda k: D["Skin_" + k][m]; (P, no, ao, lip, lid, U), tg = raster(g("uv"), [g("p"), g("n"), g("ao"), g("lip"), g("lid"), g("muv")], g("tag"), N); mask = tg >= 0; ao, lip, lid = ao[..., 0], lip[..., 0], lid[..., 0]
    P = fill(P, mask).astype(float); x, y, z = P[..., 0], P[..., 1], P[..., 2]; ax = np.abs(x); e, mo = L["eye"], L["mouth"]; nose = D["nose"]; A, H = skin(P, no, True); R = .56 + .05 * noise(P, 90); M = np.zeros_like(R)
    front = ss(-.02, -.07, y)
    # colour of the face: ruddy cheeks, nose and ears, cooler jaw, shade in the eye hollows
    d = np.linalg.norm((P - [0, nose[1] + .004, nose[2] + .002]) * [1, .8, 1], axis=-1); A = mix(A, hx("c96f58"), .42 * g2(d, .017))
    for s in (1, -1): d = np.linalg.norm((P - [s * .043, -.128, nose[2] + .008]) * [1, .6, 1.2], axis=-1); A = mix(A, hx("cf7560"), .52 * g2(d, .022))
    A = mix(A, hx("c8745c"), .40 * ss(.068, .078, ax) * (np.abs(y - L["ear"][1]) < .035) * (z > mo[2])); A = mix(A, hx("e8bfa6"), .35 * g2(z - e[2] - .045, .022) * front * ss(.05, .03, ax)); A = mix(A, hx("ecc4ac"), .30 * g2(x, .005) * ss(nose[2] + .004, nose[2] + .02, z) * ss(e[2] + .02, e[2], z) * front)
    ex = ax - e[0]; A = mix(A, hx("b06f58"), .34 * g2(ex, .020) * g2(z - e[2] + .011, .0055) * front); A = mix(A, hx("a86650"), .30 * g2(ex + .015, .008) * g2(z - e[2], .009) * front); H -= .00025 * g2(z - e[2] + .0145 + 6 * (ex + .002) ** 2, .0009) * ss(.018, .010, np.abs(ex)) * front
    crz = z - e[2] - .0098 - .0016 * np.cos(np.clip(ex / .018, -1, 1) * 1.5) + .10 * np.clip(ex - .006, 0, 1); cr_ = ss(.0205, .0150, np.abs(ex - .001)) * front; A = mix(A, hx("8a4f3c"), .62 * g2(crz, .0011) * cr_); A = mix(A, hx("c08066"), .25 * ss(.0, -.002, crz) * ss(-.007, -.004, crz) * cr_); H -= .00055 * g2(crz, .0010) * cr_
    fold = ax - .0165 - .42 * (nose[2] - z).clip(0, 1); A = mix(A, hx("b87258"), .28 * g2(fold, .0035) * ss(mo[2] + .002, mo[2] + .010, z) * ss(nose[2] + .008, nose[2] - .002, z) * front); H -= .0003 * g2(fold, .0022) * ss(mo[2] + .002, mo[2] + .010, z) * ss(nose[2] + .006, nose[2] - .002, z) * front
    for k, zz in enumerate((.052, .061)): H -= .00016 * g2(z - e[2] - zz - .003 * np.cos(ax * 60), .0011) * ss(.045, .03, ax) * front       # faint brow lines
    # lips
    l = nd.gaussian_filter(ss(.35, .65, muv("mpfb_lips.jpg", fill(U, mask))), 1.2) * front * (tg == T["skin"]); A = mix(A, hx("bd7062"), .85 * l); A = mix(A, hx("8f4b41"), .55 * l * g2(z - mo[2], .0014)); A = mix(A, hx("d39583"), .30 * l * g2(z - mo[2] + .0055, .0022)); H += -.00012 * l * np.abs(np.sin(x * 2300 + 2 * noise(P, 160))); R -= .14 * l
    # beard base: even, close-cropped, fine strokes following the growth; the edge fades into single hairs
    b = fields.beard(P, L) * (1 - l); an = np.arctan2(x, -(y - L["ear"][1] - .02)); Q = np.stack([an * .085, z * .13 + .22 * ax * .13, y * .10], -1); st = noise(Q, 2300) * .55 + noise(Q + 3, 3900) * .5; edge = ss(-.25, .25, b - .45 + .42 * st); cov = np.clip(.40 * ss(.05, .9, b) + .60 * edge * ss(.02, .25, b), 0, 1); tone = mix(np.broadcast_to(hx("65462f"), P.shape).copy(), hx("492f1f"), .70 * ss(-.1, .9, st)); tone = mix(tone, hx("86634a"), .60 * ss(.15, 1.0, -st)); tone = mix(tone, hx("3e271b"), .30 * ss(mo[2] - .025, mo[2] - .055, z)); A = mix(A, tone, .94 * cov); H += .00020 * b * st; R += .16 * b
    shade = ss(mo[2] - .10, mo[2] - .055, z) * ss(-.01, -.05, y) * (1 - b) * ss(mo[2] - .03, mo[2] - .05, z); A = mix(A, hx("9a7360"), .20 * shade)                                                                                                                     # stubble under the chin
    v, t = fields.brow(P, L); br = ss(1.15, .55, np.abs(v)) * ss(-.03, .06, t) * ss(1.04, .92, t) * front; sb = noise(np.stack([ax * .30 - z * .15, z + .35 * ax, 0 * z], -1), 1600); A = mix(A, hx("4c3426"), br * np.clip(.78 + .30 * sb, 0, .95)); H += .00018 * br * sb
    # scalp under the hair
    sc = fields.scalp(P, L, .009); A = mix(A, hx("2c1a11"), .92 * sc); R += .2 * sc
    # lids
    q = np.linalg.norm((P - e * [1, 1, 1])[..., 1:], axis=-1); li = ss(.25, .8, lid / max(lid.max(), 1e-6)) * front; A = mix(A, hx("b97a64"), .30 * li); rim = np.minimum(*[np.linalg.norm(P - D["eye"][i], axis=-1) for i in (0, 1)]); r0 = float(D["eyer"]); A = mix(A, hx("5b3226"), .70 * ss(r0 * 1.12, r0 * 1.03, rim) * (tg == T["skin"])); R = np.where((rim < r0 * 1.05) & (tg == T["skin"]), .35, R)
    # eyes: grey-blue
    for i, s in enumerate((1, -1)):
        k = (tg == T["eye"]) & (x * s > 0); c = D["eye"][i]; dx, dz = x - c[0] + s * .0004, z - c[2]; rr = np.hypot(dx, dz) / r0; an = np.arctan2(dz, dx); fib = nd.map_coordinates(VOL[0], [(an / math.pi * 12 * 4) % 24, (rr * 6) % 24], order=1, mode="grid-wrap") + .7 * np.sin(an * 41 + 2 * np.sin(an * 7)); ir = .375
        w = np.broadcast_to(hx("e9e2dc"), P.shape).copy(); w = mix(w, hx("d49c90"), .55 * ss(.55, 1.0, np.abs(dx) / r0)); I = mix(np.broadcast_to(hx("6d7f88"), P.shape).copy(), hx("a2b0b4"), .50 * ss(.1, 1.2, fib) * ss(.36, .22, rr)); I = mix(I, hx("9a8a68"), .35 * g2(rr - .185, .035)); I = mix(I, hx("1d2a33"), ss(.285, .37, rr)); w = mix(w, I, ss(ir + .022, ir - .018, rr)); w = mix(w, hx("0a0a0c"), ss(.172, .148, rr)); w *= (1 - .50 * ss(.10, .62, dz / r0))[..., None]; w = mix(w, hx("ffffff"), .9 * ss(.060, .036, np.hypot(dx / r0 + .11 , dz / r0 - .13)))
        A[k] = w[k]; H[k] = 0; R[k] = .10
    for n, c, r in (("teeth", "e6dccb", .25), ("tongue", "b4605a", .45), ("mouth", "5a201f", .5), ("socket", "6b3a30", .6)): k = tg == T[n]; A[k] = hx(c); R[k] = r; H[k] = 0
    k = tg == T["mouth"]; A[k] *= (.35 + .65 * ss(-.085, -.12, y))[k][:, None]
    write("head", A, H, R, M, ao * 1.0 + (tg == T["eye"]) * 1.0, P, mask)


def body():
    N = int(1024 * SC); m = D["Skin_mat"] == 0; g = lambda k: D["Skin_" + k][m]; (P, no, ao, U), tg = raster(g("uv"), [g("p"), g("n"), g("ao"), g("muv")], g("tag"), N); mask = tg >= 0; ao = ao[..., 0]; U = fill(U, mask); P = fill(P, mask).astype(float); A, H = skin(P, no, False); R = .55 + .05 * noise(P, 80); x = np.abs(P[..., 0])
    a, b, h = [np.array(q) * [1, 1, 1] for q in D["arm"][0]]; Q = P * [1, 1, 1]; Q[..., 0] = x; v = h - b; t = ((Q - b) @ v) / (v @ v); nail = ss(.35, .7, muv("mpfb_fingernails.jpg", U)) * (t > 1); A = mix(A, hx("c27a62"), .30 * ss(1.25, 1.75, t)); A = mix(A, hx("bf7860"), .25 * g2(t, .10))
    up = ss(.1, .6, no[..., 2]); vein = np.abs(noise(P, 38)) ; A = mix(A, hx("9d8a86"), .20 * ss(.10, .0, vein) * ss(.3, .8, t) * up); H += .0004 * ss(.12, .0, vein) * ss(.3, .8, t) * ss(1.45, 1.2, t) * up                                             # veins on forearm and back of the hand
    hair = noise(np.stack([Q @ np.cross(v / np.linalg.norm(v), [0, 0, 1.]), Q @ v / np.linalg.norm(v) * .10, P[..., 2]], -1), 700); A = mix(A, hx("6b442c"), .26 * ss(.75, 1.3, hair) * ss(.05, .3, t) * ss(1.0, .8, t) * ss(-.3, .4, no[..., 2]))
    kn = np.abs(((t * 9.5) % 1) - .5); H -= .00012 * ss(.09, 0, kn) * ss(1.3, 1.5, t); A = mix(A, hx("e3b3a0"), .75 * nail); R -= .22 * nail; k = tg == T["sock"]; A[k] = hx("222226"); write("body", A * .93, H, R, np.zeros_like(R), ao, P, mask)


# ================================================================= cloth: red shirt with my own mask print, washed black jeans
def shirt_print(X, Z):
    """X, Z metres from the middle of the mask -> (web lines, black eye shapes, white lenses)"""
    c = np.array([0, .0]); r = np.hypot(X, Z * 1.02); a = np.arctan2(Z, X); n = 14; spoke = np.abs(((a / (2 * math.pi) * n + .5) % 1) - .5) * 2 * math.pi / n * r; out = .132 + .014 * np.cos(a * 2) + .012 * np.sin(a) ** 2; lines = ss(.0019, .0009, spoke) * (r > .004)
    f = np.abs(((a / (2 * math.pi) * n) % 1) - .5) * 2                                   # 0 between spokes, 1 on them: rings sag towards the middle
    for k in range(1, 8): q = out * (k / 7) ** 1.15; lines = np.maximum(lines, ss(.0017, .0008, np.abs(r - q * (.90 + .10 * f ** 2))))
    lines = lines * ss(out + .001, out - .001, r * (1 / (.90 + .10 * f ** 2)) * .995); x = np.abs(X)
    from PIL import ImageDraw
    def lens(pts):                                                                      # a smooth closed shape through these points (mm from the middle, right side), mirrored
        q = np.array(pts, float); k = len(q); t = np.arange(k * 16) / 16; j = t.astype(int); w = (t - j)[:, None]; p0, p1, p2, p3 = [q[(j + o_) % k] for o_ in (-1, 0, 1, 2)]; c_ = .5 * (2 * p1 + (p2 - p0) * w + (2 * p0 - 5 * p1 + 4 * p2 - p3) * w ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * w ** 3)
        im = Image.new("L", (2400, 2400)); ImageDraw.Draw(im).polygon([(1200 + 10 * u, 1200 - 10 * v) for u, v in c_], fill=255); m = nd.gaussian_filter(np.asarray(im, float) / 255, 4); return nd.map_coordinates(m, [1200 - Z * 1e4, 1200 + x * 1e4], order=1, mode="constant")
    return lines, lens([(12, -24), (24, 2), (44, 22), (70, 42), (96, 58), (100, 36), (96, 10), (86, -17), (64, -36), (38, -42), (20, -36)]), lens([(27, -16), (40, 2), (60, 17), (84, 29), (85, 10), (77, -11), (59, -24), (39, -25)])


def folds(th, z, rows):
    """soft cloth folds round a tube: (height, depth, width, tilt, where it is deepest (angle), how far round it goes)"""
    f = 0
    for i, (z0, am, wd, tl, ph, go) in enumerate(rows): c_ = z0 + tl * np.sin(th - ph) + .22 * wd * np.sin(5 * th + 7 * i); f = f + am * np.clip(go + (1 - go) * np.cos(th - ph), 0, 1) ** 1.3 * (np.exp(-((z - c_) / wd) ** 2) - .6 * np.exp(-((z - c_ + 1.6 * wd) / (wd * .8)) ** 2))
    return f

def cloth():
    N = int(2048 * SC); (P, O, no, ao), tg = load(["Shirt", "Jeans"], N); mask = tg >= 0; ao = ao[..., 0]; P = fill(P, mask).astype(float); O = fill(O, mask).astype(float); no = fill(no, mask); x, y, z = [P[..., i] for i in range(3)]; ax = np.abs(x); sh = (tg == T["shirt"]) | (tg == T["collar"]); A = np.zeros(P.shape); H = np.zeros(x.shape); R = np.full(x.shape, .86)
    # shirt
    a = np.broadcast_to(hx("9c2023"), P.shape).copy(); n = fbm(P, 11); a = mix(a, hx("7c1519"), .55 * ss(.05, .9, n)); a = mix(a, hx("b8403c"), .42 * ss(.05, .9, -n)); a = mix(a, hx("5f1115"), .22 * ss(.3, 1.0, fbm(P + 5, 34))); a = mix(a, hx("c25a52"), .20 * ss(.45, 1.1, noise(P * [1, 1, .35], 95))); a *= (1 + .05 * noise(P, 900))[..., None]
    ln, bk, wh = shirt_print(x, z - 1.325); fr = (no[..., 1] < -.12) & (ax < .16); worn = ss(-1.1, -.3, noise(P, 170) + .5 * noise(P, 420)); a = mix(a, hx("37090d"), .88 * ln * fr * (1 - bk) * worn); a = mix(a, hx("131114"), .95 * bk * fr * (.94 + .06 * worn)); a = mix(a, hx("dfdcd8"), .96 * wh * fr * (.93 + .07 * worn))
    h = .00012 * np.sin(x * 5200) * np.sin(z * 5200) + .00035 * fbm(P, 60); wr = noise(np.stack([x * .9, y * .9, z * 2.2], -1), 16) + .6 * noise(np.stack([x * 1.6 + z, y, z * 1.4], -1), 24, 4); h += .0014 * np.abs(wr) ** 1.4 * ss(1.02, 1.12, 2.30 - z)                                   # soft creases
    ts = np.arctan2(x, -(y - .005)); rows = [(.975, .0032, .010, .010, .5, .25), (1.000, .0036, .011, .016, -.8, .2), (1.030, .0034, .012, -.018, .9, .1), (1.062, .0030, .013, .020, -.3, .0), (1.100, .0024, .014, -.022, .5, -.1), (.985, .0036, .011, .014, 2.8, .2), (1.018, .0038, .012, -.016, -2.7, .15), (1.055, .0034, .013, .020, 2.6, .05), (1.095, .0026, .014, -.024, -2.9, -.05), (1.150, .0018, .016, .030, 1.5, -.3), (1.150, .0018, .016, -.030, -1.5, -.3)]
    fo = folds(ts, z, rows) * (np.abs(O[..., 0]) < .20); h = h + .8 * fo; fo = nd.gaussian_filter(fo, 1.5); lowz = ss(1.24, 1.08, z); a = a * ((.95 - .13 * lowz) * (1 + .03 * np.clip(fo / .0034, 0, 1) - .30 * np.clip(-fo / .0020 - .1, 0, 1)))[..., None]      # the slack over the waistband lies in swags
    HEM = float(D["HEM"]); zz = O[..., 2]; seam = lambda d, w=.0009: g2(d, w); st = lambda u: (np.sin(u * 2100) > -.35)
    for off in (.018, .0225): k = seam(zz - HEM - off, .0007) * st(np.arctan2(x, -y) * .16); h -= .0004 * k; a = mix(a, hx("6d1216"), .55 * k)
    arm = D["arm"][0]; Q = O.copy(); Q[..., 0] = np.abs(Q[..., 0]); v = arm[1] - arm[0]; t = ((Q - arm[0]) @ v) / (v @ v); al = np.linalg.norm(v)
    for off in (.018, .0225): k = seam((float(D["SLEEVE"]) - t) * al - off, .0007) * (np.abs(O[..., 0]) > .17); h -= .0004 * k; a = mix(a, hx("6d1216"), .55 * k)
    k = seam(np.abs(O[..., 0]) - .166 - .10 * (O[..., 2] - 1.42), .0016) * (O[..., 2] > 1.24); h -= .0009 * k; a = mix(a, hx("5c0f13"), .40 * k)                                     # armhole seam
    co = tg == T["collar"]; rib = np.sin(np.arctan2(x, -(y + .01)) * 190); h = np.where(co, .0005 * rib, h); a = np.where(co[..., None], a * (.90 + .07 * rib)[..., None], a); A[sh] = a[sh]; H[sh] = h[sh]
    # jeans: washed black denim
    j = ~sh; sx = np.sign(x); leg = D["leg"][0]; axx = np.interp(z, [leg[2][2], leg[1][2], leg[0][2]], [leg[2][0], leg[1][0], leg[0][0]]); axy = np.interp(z, [leg[2][2], leg[1][2], leg[0][2]], [leg[2][1], leg[1][1], leg[0][1]]); u, w = ax - axx, y - axy; th = np.arctan2(u, -w); a = np.broadcast_to(hx("1c1b1b"), P.shape).copy(); tw = np.sin((th * .085 + z) * 3600) * np.sin((th * .085 - z * .3) * 5200); a = mix(a, hx("3a393a"), .20 * ss(.0, 1, tw)); fade = g2(th - .1, .62) * (g2(z - .72, .13) * .75 + g2(z - .50, .075) * .55 + g2(z - .33, .10) * .30); seat = g2(np.abs(th) - 2.7, .7) * g2(z - .90, .07) * .4; a = mix(a, hx("4d4a48"), np.clip(fade + seat, 0, 1) * (.58 + .34 * fbm(P, 60))); a = mix(a, hx("111112"), .45 * ss(.1, .9, fbm(P + 4, 14)))
    wh = g2(((z - .86 + .35 * (ax - .03)) * 26 % 1) - .5, .16) * ss(.80, .84, z) * ss(.91, .885, z) * (w < 0) * ss(.03, .06, ax); a = mix(a, hx("716d6b"), .22 * wh); fr_ = np.where(x > 0, 0, .5); rows = [(.125, .0050, .0065, .008, .3, .5), (.146, .0052, .007, -.010, 2.6, .45), (.168, .0050, .0075, .011, -1.6, .4), (.192, .0044, .008, -.012, .9, .35), (.220, .0036, .009, .014, -2.4, .25), (.252, .0028, .010, .016, 1.6, .1), (.290, .0020, .012, .018, -.6, 0), (.455, .0034, .009, .016, 3.0, .15), (.482, .0040, .010, -.018, 2.7, .2), (.512, .0042, .010, .016, -2.8, .2), (.545, .0036, .011, .022, 2.9, .1), (.500, .0022, .010, .012, -.4, -.1), (.530, .0022, .011, -.014, .5, -.1), (.580, .0024, .013, -.026, 3.0, 0), (.735, .0024, .012, .040, -.9, -.1), (.770, .0028, .013, .050, -.9, -.1), (.805, .0028, .013, .056, -.8, -.1), (.790, .0024, .012, .030, 2.9, 0)]
    fo = folds(th + fr_, z, rows); a = a * ((1 - .20 * ss(.70, .45, z) - .12 * ss(.76, .86, z)) * (1 + np.clip(fo / .0042 - .1, -1, 1) * .62))[..., None] * np.array([1.03, .985, .92]); a = mix(a, hx("575350"), .42 * ss(.45, 1.1, fo / .0042))      # worn pale along the ridges, dark in the hollows
    h = .00010 * tw + .85 * fo; cr = noise(np.stack([th * .07, z * 1.0, 0 * z], -1), [26, 26, 62]) ; h += .0010 * np.abs(cr) ** 1.3 * (.35 + ss(.30, .12, z) + g2(z - .52, .07)); fr = ss(.02, -.02, w)
    ST = hx("6f5a43")
    def stitch(d, run, s=.0008, depth=.0005): global_ = seam(d, s) * (np.sin(run * 1500) > -.2); return global_
    def line(a, h, d, run, dbl=True, ridge=.0010):
        h = h - .0011 * g2(d, .0011) + ridge * ss(.0012, .0035, d) * ss(.0105, .0085, d)
        for o_ in ((.0028, .0088) if dbl else (.0028,)): k = stitch(d - o_, run); a = mix(a, ST, .75 * k); h = h - .0004 * k
        return a, h
    a, h = line(a, h, (th - 1.52) * .075 * (z < .93) + 9 * (z >= .93), z, True)                                                                    # outer seam
    ins = np.where(np.abs(th) > 2.0, 9, (-1.62 - th) * .07); a, h = line(a, h, np.where(z < .84, ins, 9), z, False)                                    # inner seam
    a, h = line(a, h, z - .131 - 0 * z + .0 - (z > .2) * 9 - .0, th * .07, False); hemd = z - .118; h += .0008 * ss(.0, .003, -hemd + .012) * (z < .2) * 0
    fly = ax; mid = (z > .855) & (w < 0) & (z < .99); h = np.where(mid, h - .0012 * g2(x, .0012), h); cv = np.where(z > .895, x - .032, np.hypot(x, z - .895) - .032) * 1.0; k = stitch(cv, z) * (x > -.002) * mid + stitch(cv + .006, z) * (x > -.002) * mid; a = mix(a, ST, .75 * np.clip(k, 0, 1)); h -= .0004 * np.clip(k, 0, 1)
    pk = (ax - .150) ** 2 / .062 ** 2 + (z - .985) ** 2 / .058 ** 2; pd = (np.sqrt(pk) - 1) * .058; f_ = (w < .01) & (z > .90) & (ax > .05) & (ax < .165); h = np.where(f_, h - .0014 * ss(.0, -.0015, pd) * ss(-.006, -.003, pd) - .0004 * 0, h); kk = (stitch(pd - .003, th * .07) + stitch(pd - .009, th * .07)) * f_; a = mix(a, ST, .75 * kk); a = mix(a, hx("141415"), .6 * ss(.0, -.002, pd) * ss(-.010, -.006, pd) * f_)
    bx, bz = ax - .082, z - .885; back = (w > .02) & (z > .78); sd = np.maximum(np.abs(bx) - .062 - .06 * bz.clip(-.1, .1), np.maximum(bz - .055, -bz - .072 + .30 * np.abs(bx))); h = np.where(back, h + .0011 * ss(.001, -.001, sd), h); kk = (stitch(sd + .003, bx + bz) + stitch(sd + .009, bx + bz)) * back; a = mix(a, ST, .75 * np.clip(kk, 0, 1)); yo = z - .955 + .12 * ax; a, h2 = line(a, h, np.where(back, yo, 9), x); h = np.where(back, h2, h); h = np.where(back & (ax < .02), h - .0012 * g2(x, .0012), h)
    A[j] = a[j]; H[j] = h[j]; R[j] = .84; write("cloth", A, H, R, np.zeros_like(R), ao, P, mask, lowao=.8)


# ================================================================= gear
def stamp(w, h): im = Image.new("L", (w, h), 0); return im, ImageDraw.Draw(im)
def samp(im, u, v): A_ = np.asarray(im, np.float32) / 255; h, w = A_.shape; return nd.map_coordinates(A_, [(1 - v) * (h - 1), u * (w - 1)], order=1, mode="constant")
def cr(pts, n=60):
    q = [2 * np.array(pts[0], float) - pts[1]] + [np.array(p, float) for p in pts] + [2 * np.array(pts[-1], float) - pts[-2]]; o = []
    for t in np.linspace(0, len(pts) - 1, n): i = min(int(t), len(pts) - 2); u = t - i; a, b, c, d = q[i:i + 4]; o.append(.5 * ((2 * b) + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return np.array(o)
def daisies(U, V, pts, r):
    """-> petals, hearts"""
    pet = np.zeros(U.shape); he = np.zeros(U.shape)
    for i, (cx, cy, k) in enumerate(pts):
        du, dv = (U - cx) / (r * k), (V - cy) / (r * k); q = np.hypot(du, dv); m = q < 1.15; a = np.arctan2(dv, du) + i * .7; pr = .58 + .42 * np.abs(np.cos(a * 4)) ** .55; pet = np.where(m, np.maximum(pet, ss(pr + .03, pr - .03, q)), pet); he = np.where(m, np.maximum(he, ss(.30, .24, q)), he)
    return pet, he
def kitty():
    """his own black cat with a pink bow, one paw at her chin - drawn for this backpack"""
    S = 4; W, H_ = 420 * S, 400 * S; ims = {k: stamp(W, H_) for k in ("line", "fur", "inner", "bow", "bowd", "eye", "pupil", "white", "shirt")}; dr = {k: v[1] for k, v in ims.items()}; E = lambda k, x, y, a, b, f=255: dr[k].ellipse(((x - a) * S, (y - b) * S, (x + a) * S, (y + b) * S), fill=f); PG = lambda k, p, f=255: dr[k].polygon([tuple(q * S) for q in cr(p + [p[0]], 90)], fill=f); PL = lambda k, p, f=255: dr[k].polygon([(a * S, b * S) for a, b in p], fill=f)
    def both(p, w=7, shrink=None): dr["line"].line([tuple(q * S) for q in cr(p + [p[0]], 90)], fill=255, width=w * S * 2, joint="curve"); PG("line", p); PG("fur", p)
    PG("line", [(125, 410), (132, 330), (165, 292), (255, 292), (288, 330), (295, 410)]); PG("shirt", [(133, 410), (140, 334), (168, 300), (252, 300), (280, 334), (287, 410)])
    for s in (1, -1):
        X = lambda v: 210 + s * v; PL("line", [(X(44), 92), (X(118), 22), (X(132), 150)]); PL("fur", [(X(56), 96), (X(112), 42), (X(122), 146)]); PL("inner", [(X(76), 98), (X(106), 66), (X(110), 132)])
    E("line", 210, 185, 146, 118); E("fur", 210, 185, 138, 110)
    for s in (1, -1): E("eye", 210 + s * 62, 196, 27, 31); E("pupil", 210 + s * 60, 196, 12, 25); E("white", 210 + s * 62 - 7, 184, 7, 8)
    PG("inner", [(199, 222), (221, 222), (210, 235)]); [dr["white"].line([tuple(q * S) for q in cr(p, 40)], fill=150, width=3 * S) for p in ([(210, 235), (206, 248), (190, 250)], [(210, 235), (214, 248), (230, 250)], [(118, 212), (70, 204), (40, 206)], [(118, 226), (72, 228), (42, 238)], [(302, 212), (350, 204), (380, 206)], [(302, 226), (348, 228), (378, 238)])]
    E("line", 150, 300, 34, 30); E("fur", 150, 300, 27, 23); [dr["white"].line([(q * S, 306 * S), (q * S, 318 * S)], fill=130, width=3 * S) for q in (142, 156)]
    for p in ([(300, 72), (262, 34), (238, 58), (246, 104), (292, 88)], [(300, 72), (346, 30), (374, 60), (362, 108), (310, 90)]): dr["bowd"].line([tuple(q * S) for q in cr(p + [p[0]], 60)], fill=255, width=12 * S); PG("bowd", p); PG("bow", p)
    E("bowd", 302, 76, 22, 20); E("bow", 302, 76, 16, 14); return {k: v[0].resize((W // 2, H_ // 2), Image.LANCZOS) for k, v in ims.items()}


def gear():
    N = int(2048 * SC); (P, O, no, ao), tg = load(["Shoes", "Phones", "Backpack"], N); mask = tg >= 0; ao = ao[..., 0]; Pw = fill(P, mask).astype(float); O = fill(O, mask).astype(float); no = fill(no, mask); u, v, w = [O[..., i] for i in range(3)]; A = np.full(O.shape, .5); H = np.zeros(u.shape); R = np.full(u.shape, .7); M = np.zeros(u.shape); is_ = lambda *n: np.isin(tg, [T[k] for k in n])
    # ---- shoes (u outer side, v heel -> toe, w up)
    SL = .305; f = v / SL; knit = np.sin(v * 2600 + 900 * w) * np.sin(w * 2600 - 500 * u); a = np.broadcast_to(hx("d6ea78"), O.shape).copy(); a = mix(a, hx("bcd64c"), .35 * ss(-.2, .8, knit)); a = mix(a, hx("e3f27c"), .30 * ss(0, .8, fbm(O, 30))); h = .00022 * knit; r = np.full(u.shape, .78)
    ed = ss(.0245, .0225, np.abs(u + .004) - .0025 * np.sin(f * 95) + .010 * ss(.45, .40, f)) * (f > .40) * (f < .735) * ss(.070, .078, w); a = mix(a, hx("ebf55e"), .85 * ed); h += .0010 * ed                                                                      # scalloped eyestay
    ho = ss(.75, .95, np.sin(u * 900 + 40 * np.sin(v * 30)) * np.sin(v * 520)) * (f > .72) * (f < .93) * (w > .052); a = mix(a, hx("8fae34"), .7 * ho); h -= .0005 * ho                                                                                                     # breathing holes in the toe box
    lat = u > 0; q = (f - .30); zc = w - .047                                                                              # five fine lines sweep up the outer side
    st = np.zeros(u.shape); bandm = np.zeros(u.shape)
    for k in range(5): c = .000 + .060 * ss(.66 - .025 * k, .12, f) ** 1.15 * (1 - .10 * k) + .0008 * k; st = np.maximum(st, ss(.0013, .0007, np.abs(zc - c + .004)) * ss(.70 - .03 * k, .66 - .03 * k, f) * ss(.10, .14, f))
    a = mix(a, hx("46545c"), .92 * st * lat); r -= .25 * st * lat; h += .0003 * st * lat
    pat = lambda f0, z0, l, k: ss(.0012, -.0004, np.maximum(np.abs((f - f0) * SL) - l, 0) + np.maximum(np.abs(w - z0) - k, 0) - .0020); rf = pat(.86, .056, .014, .0022) * lat; a = mix(a, hx("8f9595"), rf); r = np.where(rf > .5, .35, r); hp = pat(.055, .092, .010, .010); a = mix(a, hx("b7cf4a"), .5 * hp)
    toe = ss(.952, .968, f + .10 * (np.abs(u + .009) / .05) ** 2 * -1) * ss(.066, .060, w); a = mix(a, hx("2b343b"), toe); k = is_("upper"); A[k], H[k], R[k] = a[k], h[k], r[k]
    k = is_("lining"); A[k] = mix(np.broadcast_to(hx("b9dc5e"), O.shape), hx("2a2f33"), ss(.108, .092, w))[k]; H[k] = (.0003 * knit)[k]; k = is_("tonguef"); t_ = mix(np.broadcast_to(hx("dcee62"), O.shape), hx("8b9296"), ss(.0005, -.0005, np.maximum(np.abs(u + .003) - .0105, np.abs(w - .1415) - .0085))); A[k] = t_[k]; H[k] = (.0003 * knit)[k]; k = is_("lace"); A[k] = (hx("dff27a") * (.92 + .08 * np.sin((u + v + w) * 2600))[..., None])[k]; H[k] = (.0003 * np.sin((u + v + w) * 2600))[k]
    rip = np.sin(w * 900 + 22 * np.sin(f * 9) + 1.5 * np.sin(f * 40)); k = is_("midblue"); A[k] = mix(np.broadcast_to(hx("bcd7dc"), O.shape), hx("9fc0c8"), .4 * ss(-.2, 1, rip))[k]; H[k] = (.0007 * rip)[k]; R[k] = .62; tb = mix(A, hx("2b343b"), ss(.945, .962, f)); A[k] = tb[k]; k = is_("midwhite"); A[k] = mix(np.broadcast_to(hx("eceeec"), O.shape), hx("c9ced0"), .30 * ss(0, 1, rip))[k]; A[k] = mix(A, hx("2b343b"), ss(.945, .962, f))[k]; H[k] = (.0004 * rip)[k]; R[k] = .6
    k = is_("sole"); s_ = mix(np.broadcast_to(hx("2c353c"), O.shape), hx("bfe04a"), ss(.21, .19, f)); tr = np.maximum(np.sin(v * 420 + 6 * np.abs(u) * 40), np.sin(v * 420 - 6 * np.abs(u) * 40)); s_ = mix(s_, hx("e6e9e8"), ss(.5, .46, f) * ss(.27, .31, f) * ss(.010, .007, np.abs(u))); A[k] = (s_ * (.75 + .25 * ss(-.2, .3, tr))[..., None])[k]; H[k] = (.0012 * ss(-.2, .3, tr))[k]; R[k] = .8
    # ---- headphones
    for n, c, ro in (("phone", "17181a", .48), ("phoneband", "1b1c1e", .60), ("phonepad", "131315", .72), ("phonetrim", "26282b", .32)): k = is_(n); A[k] = hx(c); R[k] = ro
    k = is_("phonepad"); an = np.arctan2(w, v); H[k] = (.0006 * np.abs(np.sin(an * 26)))[k]; k = is_("phonetrim"); d = np.hypot(v, w); A[k] = mix(A, hx("3c3f43"), g2(d - .0302, .0008) + .5 * g2(d - .0325, .0006))[k]; H[k] = (.00004 * noise(O, 2500))[k]; k = is_("phoneband"); H[k] = (.0003 * noise(O, 420) - .0006 * g2(np.abs(v) - .0135, .0006) * (w > .10))[k]
    # ---- backpack (u across, v up, w away from the back); seen from behind his left is on the left, so the artwork is mirrored here
    u = np.where(is_("pocketup", "pocketlow"), -u, u)
    pink = hx("dd5a94"); base = np.broadcast_to(pink, O.shape).copy(); base = mix(base, hx("c44580"), .35 * ss(.1, .9, fbm(O, 12))); base = mix(base, hx("ee7fb0"), .25 * ss(.1, .9, -fbm(O, 16))); lea = .00016 * noise(O, 900) + .00012 * noise(O, 1700, 4) + .0010 * np.abs(noise(O, 22)) ** 1.5; k = is_("bag", "bagback", "strap", "web", "piping", "mesh", "ziptape"); A[k] = base[k]; H[k] = lea[k]; R[k] = .55
    k = is_("piping"); A[k] = hx("c9447f"); R[k] = .45; k = is_("ziptape"); A[k] = hx("b83a72"); k = is_("zip"); tz = np.sin((u + v) * 1500) > 0; A[k] = np.where(tz[..., None], hx("8b8d92"), hx("4e5055"))[k]; M[k] = 1; R[k] = .35; H[k] = (.0005 * tz)[k]; k = is_("metal", "buckle"); A[k] = hx("9a9ca1"); M[k] = 1; R[k] = .3; k = is_("buckle"); A[k] = hx("3b3c40"); M[k] = .6
    k = is_("mesh"); net = np.maximum(np.abs(np.sin((v + w) * 620)), np.abs(np.sin((v - w) * 620))); A[k] = mix(np.broadcast_to(hx("8e2c5c"), O.shape), hx("e97aae"), ss(.80, .95, net))[k]; H[k] = (.0010 * ss(.75, .95, net))[k]; R[k] = .7
    k = is_("strap"); e_ = np.abs(np.abs(u) - .80); s2 = g2(e_, .03) * (np.sin(v * 1700) > -.2) * (np.abs(u) <= 1.01); A[k] = mix(base, hx("f3a5c8"), .7 * s2)[k]; H[k] = (lea - .0006 * s2)[k]; k = is_("web"); H[k] = (.0004 * np.sin(v * 2600))[k]; A[k] = (base * (.86 + .06 * np.sin(v * 2600))[..., None])[k]
    hot = np.broadcast_to(hx("ff4191"), O.shape).copy(); g = .0105; du = ((u / g + (np.floor(v / (g * .5)) % 2) * .5 + .5) % 1 - .5) * g; dv = ((v / (g * .5)) % 1 - .5) * g * .5; hot = mix(hot, hx("ffd3e4"), .9 * ss(.0016, .0010, np.hypot(du, dv))); fz = ss(.10, .115, w) * (no[..., 1] > .1)
    LOW = [(-.092, .185, .9), (-.060, .176, .7), (.088, .187, .8), (.098, .150, 1.0), (.092, .060, 1.0), (.100, .100, .75), (-.098, .140, .8), (-.090, .095, 1.05), (-.095, .045, .8), (-.075, .030, .9), (.078, .030, .8), (.058, .190, .6), (-.030, .192, .7), (.018, .192, .55)]; UPP = [(-.080, .325, 1.0), (-.040, .330, .8), (.000, .328, .9), (.045, .327, 1.0), (.085, .318, .8), (-.092, .285, .8), (.095, .280, 1.0), (-.075, .243, 1.0), (-.030, .236, .75), (.012, .240, .95), (.052, .236, .8), (.086, .245, .85), (-.052, .238, .5)]
    up = is_("pocketup"); lo_ = is_("pocketlow"); a = hot.copy(); pe, he = daisies(u, v, UPP, .0150); a = np.where((v > .205)[..., None], mix(mix(a, hx("fffdf8"), pe), hx("ffc928"), he), a); pl, hl = daisies(u, v, LOW, .0150); a = np.where((v <= .205)[..., None], mix(mix(a, hx("fffdf8"), pl), hx("ffc928"), hl), a)
    # hand-lettered "meow" on the upper pocket
    im, dr = stamp(1000, 360); X0 = 90; W_ = 26
    def pen(pts, r): [dr.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=255) for p in cr(pts, 160)]
    LET = [[(0, 260), (12, 130), (20, 250), (55, 125), (92, 145), (92, 255), (130, 125), (170, 145), (172, 240), (205, 255)], [(235, 205), (320, 170), (300, 120), (245, 140), (235, 215), (280, 262), (345, 235)], [(440, 130), (385, 150), (385, 235), (440, 262), (490, 225), (480, 150), (440, 130)], [(540, 130), (560, 245), (610, 250), (640, 150), (655, 245), (705, 250), (745, 125), (775, 120)]]
    def word(r): d_ = Image.new("L", (1000, 360), 0); nonlocal_ = ImageDraw.Draw(d_); [[nonlocal_.ellipse((p[0] + X0 - r, p[1] - r, p[0] + X0 + r, p[1] + r), fill=255) for p in cr(l, 200)] for l in LET]; return d_
    uu, vv = (u + .082) / .164, (v - .250) / .059; o1, o2, o3 = [samp(word(r), uu, vv) * up * (np.abs(uu - .5) < .5) for r in (38, 27, 17)]; a = mix(a, hx("ff4191"), samp(word(52), uu, vv) * (np.abs(uu - .5) < .5) * up); a = mix(a, hx("441e50"), o2); a = mix(a, hx("f59ac4"), o3)
    kt = kitty(); uu, vv = (u + .084) / .168, (v - .014) / .160; s = lambda n: samp(kt[n], uu, vv) * lo_ * (vv > .0)
    for n, c in (("line", "441e50"), ("shirt", "ff9cc6"), ("fur", "1d1a20"), ("inner", "e88aae"), ("eye", "ffd53a"), ("pupil", "120f14"), ("white", "f4f2f4"), ("bowd", "441e50"), ("bow", "ff5ea6")): a = mix(a, hx(c), s(n))
    k = up | lo_; fr = fz[..., None]; A[k] = (a * fr + base * (1 - fr))[k]; sew = .0; H[k] = (lea * .5 + .0003 * np.maximum(pe, pl) + .0004 * o3 + .0004 * s("fur"))[k]; R[k] = .50
    write("gear", A, H, R, M, ao, np.where((tg >= 0)[..., None], O, O) * 1.0, mask, lowao=.8)


# ================================================================= cat
def cat():
    import cat_sdf as cs
    N = int(2048 * SC); (P, O, no, ao), tg = load(["Cat"], N); mask = tg >= 0; ao = ao[..., 0]; O = fill(O, mask).astype(float); no = fill(no, mask); x, y, z = [O[..., i] for i in range(3)]; ax = np.abs(x); H = np.zeros(x.shape); R = np.full(x.shape, .78)
    nose = np.array(cs.J["nose"]); hd = ss(-.128, -.150, y) * (z > .285); q = O - (nose + [0, 0, -.006]); rad = np.linalg.norm(q, axis=-1); flow = np.where((hd > .5)[..., None], np.stack([np.arctan2(q[..., 0], q[..., 2]) * .045, rad * .13, q[..., 1] * .3], -1), np.stack([x, y * .16 + z * .10, z * .55 - y * .1], -1)); st = noise(flow, 900) * .6 + noise(flow + 1, 1700) * .5; big = fbm(O, 20)
    a = np.broadcast_to(hx("241d1c"), O.shape).copy(); a = mix(a, hx("4a3731"), .60 * ss(.1, 1.0, st)); a = mix(a, hx("57504e"), .40 * hd * ss(.35, 1.1, st) * ss(.330, .345, z) * ss(.030, .010, ax)); a = mix(a, hx("0d0b0c"), .60 * ss(.1, .9, -st)); a = mix(a, hx("4a332b"), .30 * ss(.1, .8, big) * (1 - hd)); H += .00035 * st
    muz = hd * ss(.034, .018, rad); a = mix(a, hx("3b302e"), .45 * muz); br = hd * g2(x, .0085) * ss(-.185, -.200, y) * ss(.322, .330, z); a = mix(a, hx("4a4040"), .45 * br)
    for s in (1, -1):                                                                      # inner ears, dark rims round the eyes
        e0, e1 = np.array(cs.EAR[0]) * [s, 1, 1], np.array(cs.EAR[1]) * [s, 1, 1]; v = e1 - e0; t = ((O - e0) @ v) / (v @ v); c = O - e0 - t[..., None] * v; wd = .0215 * (1 - .86 * np.clip(t, 0, 1) ** 1.25); inn = (no[..., 1] < -.02) * ss(.02, .20, t) * ss(1.0, .90, t) * ss(wd, wd - .004, np.hypot(c[..., 0], c[..., 2])) * (x * s > .012) * (z > .368); a = mix(a, hx("6d4a42"), .88 * inn); a = mix(a, hx("94675c"), .55 * inn * ss(.25, .6, t) * ss(.95, .6, t)); a = mix(a, hx("2b2120"), .55 * inn * ss(.3, .9, noise(np.stack([c[..., 0] * 1.0, 0 * t, t * .010], -1), 1300))); H = np.where(inn > .5, H * .3, H)
        e = np.array(cs.SIDE["eye"]) * [s, 1, 1]; d = np.linalg.norm(O - e, axis=-1); a = mix(a, hx("060405"), .95 * ss(.0158, .0140, d) * (tg == T["cat"])); tear = O - e - np.array([-s * .0100, -.004, -.0062]); a = mix(a, hx("0a0707"), .8 * ss(.0065, .0025, np.linalg.norm(tear * [1.5, .6, .8], axis=-1)) * (tg == T["cat"]))
    # nose leather: a flat rounded triangle, the split below it and the soft W of the mouth
    zn = z - .3185; hwid = np.interp(zn, [-.0062, -.0035, .0010, .0040, .0052], [.0005, .0032, .0066, .0072, .0054]); fr = ss(-.2040, -.2075, y) * (tg == T["cat"]); ns = ss(.0008, -.0006, ax - hwid) * ss(-.0066, -.0058, zn) * ss(.0056, .0046, zn) * fr; a = mix(a, hx("4b352f"), .97 * ns); a = mix(a, hx("6f5048"), .55 * ns * ss(.0, .004, zn)); no_ = np.hypot((ax - .0041) / 1.5, (zn + .0002 + .25 * (ax - .0041))); a = mix(a, hx("160b0a"), .92 * ns * ss(.0019, .0010, no_)); H = np.where(ns > .5, .00018 * noise(O, 1500), H) - .0012 * ns * ss(.0022, .0010, no_); R = np.where(ns > .5, .42, R)
    ml = .3122 - .0085; phl = g2(x, .0007) * ss(.3120, .3100, z) * ss(ml - .001, ml + .001, z) * fr; w_ = z - (ml + .0040 * ss(.0, .020, ax) ** 1.0 - .0035 * np.sin(np.clip(ax / .018, 0, 1) * math.pi)); ln = g2(w_, .0008) * ss(.0215, .0180, ax) * ss(-.188, -.196, y) * (tg == T["cat"]); a = mix(a, hx("080506"), .9 * np.maximum(phl, ln)); H -= .0008 * np.maximum(phl, ln)
    for r_ in range(3):                                                                    # whisker spots
        for k_ in range(3): p_ = np.array([.0105 + .0050 * k_, 0, .3105 - .0040 * r_ + .0006 * k_]); a = mix(a, hx("0a0708"), .75 * ss(.0011, .0006, np.hypot(ax - p_[0], z - p_[2])) * fr)
    pad = ss(-.80, -.93, no[..., 2]) * (z < .010); a = mix(a, hx("332624"), .7 * pad); inside = (tg == T["cat"]) * (y > -.2045) * (np.abs(z - .3005) < .009) * (ax < .013) * (y < -.165) * (ao < .35); a = mix(a, hx("5a2a2a"), .85 * inside)
    # eyes: gold, slit pupil (O here is already the eye's own space: right, up, forward)
    k = tg == T["cateye"]; rr = np.hypot(x, y) / .0118; an = np.arctan2(y, x); fib = nd.map_coordinates(VOL[1], [(an / math.pi * 48) % 24, (rr * 4) % 24], order=1, mode="grid-wrap"); ir = mix(np.broadcast_to(hx("e6bd3e"), O.shape).copy(), hx("f7e27c"), .6 * ss(.1, 1, fib) * ss(.9, .5, rr)); ir = mix(ir, hx("b8bd3c"), .55 * g2(rr - .32, .13)); ir = mix(ir, hx("7a4a0c"), ss(.70, .90, rr)); ir = mix(ir, hx("120c06"), ss(.88, .95, rr)); sl = np.sqrt((x / .0028) ** 2 + (y / .0076) ** 2); ir = mix(ir, hx("050405"), ss(1.08, .92, sl)); ir *= (1 - .45 * ss(.15, .8, y / .0118))[..., None]; ir = mix(ir, hx("ffffff"), .95 * ss(.0019, .0012, np.hypot(x + .0026, y - .0036))); A = a; A[k] = ir[k]; H[k] = 0; R[k] = .08
    k = tg == T["catlid"]; lk = mix(np.broadcast_to(hx("050405"), O.shape).copy(), a, ss(.02, .16, y)); A[k] = lk[k]
    for n, c, r in (("catteeth", "ece6d8", .3), ("cattongue", "c47878", .5)): k = tg == T[n]; A[k] = hx(c); R[k] = r; H[k] = 0
    write("cat", A, H, R, np.zeros_like(R), np.where(tg == T["cateye"], 1, ao), O, mask, lowao=.7)


# ================================================================= strands: hair, beard, brows, lashes, coat, whiskers
def strands():
    from uvs_rects import STR
    N = int(1024 * SC); K = 2; W = N * K; rng = np.random.default_rng(8); C = np.zeros((W, W, 3), np.float32); Al = np.zeros((W, W), np.float32); Hh = np.zeros((W, W), np.float32)
    def hair_block(rect, cols, dark, light, tipc, n, fringe):
        x0, x1, y0, y1 = [int(round(v * W)) for v in (rect[0], rect[1], 1 - rect[3], 1 - rect[2])]; w = (x1 - x0) // cols; h = y1 - y0
        for c in range(cols):
            Y, X = np.mgrid[0:h, 0:w]; u = X / w; t = Y / h; wob = .05 * np.sin(t * 4 + c * 1.7) * t; f = u + wob; pr = nd.gaussian_filter1d(rng.normal(size=w * 2), 1.6 * K); pr2 = nd.gaussian_filter1d(rng.normal(size=w * 2), 7 * K); pr /= pr.std(); pr2 /= pr2.std(); ix = np.clip(f * w + w * .5, 0, 2 * w - 1); s = np.interp(ix, np.arange(2 * w), pr); b = np.interp(ix, np.arange(2 * w), pr2); v = .5 * s + .6 * b; col = mix(np.broadcast_to(hx(dark), (h, w, 3)).copy(), hx(light), ss(-.6, 1.7, v)); col = mix(col, hx(tipc), .45 * ss(.45, 1, t) * ss(-1, 1.2, v)); col *= (.55 + .45 * ss(0, .22, t))[..., None]; col *= (1 + .35 * g2(t - .33 - .03 * b, .10) * ss(-.5, 1.2, s))[..., None]; C[y0:y0 + h, x0 + c * w:x0 + (c + 1) * w] = col; Hh[y0:y0 + h, x0 + c * w:x0 + (c + 1) * w] = .5 * s + .5 * b; Al[y0:y0 + h, x0 + c * w:x0 + (c + 1) * w] = 1
    hair_block(STR["hair"][:4], 6, "3a2317", "7a5138", "946848", 0, 0); hair_block(STR["scalp"][:4], 1, "24150d", "4a3020", "4a3020", 0, 0)
    def tuft(rect, cols, n, dark, light, tipc, wr, spread, conv, base=.0, curl=.10, jag=.35, root=.50):
        """each column: many tapering hairs that leave a common root and close to a few points"""
        x0, x1, y0, y1 = [v * W for v in (rect[0], rect[1], 1 - rect[3], 1 - rect[2])]; cw = (x1 - x0) / cols; h = y1 - y0
        for c in range(cols):
            tips = np.sort(rng.uniform(.16, .84, conv)); bx0, by0, bx1, by1 = int(x0 + c * cw), int(y0), int(x0 + (c + 1) * cw), int(y1); col = Image.new("RGB", (W, W)); order = rng.permutation(n); cd, cl, ct = [hx(q) for q in (dark, light, tipc)]
            for i in order:
                r = .5 + (i / (n - 1) - .5) * spread; tip = tips[np.argmin(np.abs(tips - r))]; end = rng.uniform(1 - jag, .985); bend = rng.normal() * curl; m = 34; t = np.linspace(0, end, m); k = t / end; xs = r * (1 - k ** 1.4 * .82) + tip * k ** 1.4 * .82 + bend * k * (1 - k) + .035 * np.sin(k * 5 + i) * k; xs = np.clip(xs, .03, .97); q = rng.random(); cc = mix(cd[None], cl, np.array([q]))[0]; wd = wr * W * (1 - k ** 1.6) + .35 * K
                X = x0 + (c + xs) * cw; Y = y0 + 3 * K + t * (h - 8 * K)
                for j in range(m - 1):
                    a = np.array([X[j], Y[j]]); b = np.array([X[j + 1], Y[j + 1]]); ww = (wd[j] + wd[j + 1]) / 2; lo = np.maximum(np.floor(np.minimum(a, b) - ww - 1).astype(int), [bx0, by0]); hi = np.minimum(np.ceil(np.maximum(a, b) + ww + 2).astype(int), [bx1, by1])
                    if (hi <= lo).any(): continue
                    yy, xx = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]]; d = b - a; tt = np.clip(((xx - a[0]) * d[0] + (yy - a[1]) * d[1]) / max(d @ d, 1e-6), 0, 1); dist = np.hypot(xx - a[0] - tt * d[0], yy - a[1] - tt * d[1]); al = np.clip(ww + .5 - dist, 0, 1); s = (slice(lo[1], hi[1]), slice(lo[0], hi[0])); shade = (root + (1 - root) * ss(0, .35, k[j])) * (1 - .22 * np.clip(dist / max(ww, .5), 0, 1)); cj = mix(cc[None], ct, np.array([.55 * k[j]]))[0]; C[s] = C[s] * (1 - al[..., None]) + cj * shade[..., None] * al[..., None]; Al[s] = np.maximum(Al[s], al); Hh[s] = Hh[s] * (1 - al) + (q + 1 - .6 * np.clip(dist / max(ww, .5), 0, 1)) * al
    tuft(STR["cbeard"][:4], 4, 15, "573a28", "7d5940", "8d684c", .0021, .90, 6, jag=.55, root=.97); tuft(STR["cbrow"][:4], 4, 13, "3f2a1e", "5a3f2f", "5a3f2f", .0022, .82, 3, jag=.4, root=.9); tuft(STR["cfur"][:4], 6, 46, "1a1514", "493530", "7a5747", .0024, .94, 7, jag=.42)
    x0, x1, y0, y1 = [int(v * W) for v in (STR["clash"][0], STR["clash"][1], 1 - STR["clash"][3], 1 - STR["clash"][2])]; hw = (x1 - x0) // 2
    for half, (n, ln, th) in enumerate(((0, .30, .9), (46, .72, 1.5))):                    # lower, upper lashes: root line at v = 0
        for i in range(n):
            u = (i + .5) / n; l = ln * (.55 + .45 * math.sin(math.pi * u ** .8)) * rng.uniform(.8, 1.1)
            for t in np.linspace(0, 1, 60): X = x0 + half * hw + (u + .035 * t * (u - .3)) * hw; Y = y1 - 2 - t * l * (y1 - y0); r = th * K * .5 * (1 - .75 * t); Al[int(Y - r):int(Y + r) + 1, int(X - r):int(X + r) + 1] = 1; C[int(Y - r):int(Y + r) + 1, int(X - r):int(X + r) + 1] = hx("1d1310")
        if half: Al[y1 - int(.24 * (y1 - y0)):y1, x0 + hw + 2:x0 + 2 * hw - 2] = 1; C[y1 - int(.24 * (y1 - y0)):y1, x0 + hw:x0 + 2 * hw] = hx("1a110e")
    x0, x1, y0, y1 = [int(v * W) for v in (STR["cwhisker"][0], STR["cwhisker"][1], 1 - STR["cwhisker"][3], 1 - STR["cwhisker"][2])]; Al[y0:y1, x0:x1] = 1; C[y0:y1, x0:x1] = hx("d2ccc6")
    al = np.asarray(Image.fromarray((Al * 255).astype(np.uint8)).resize((N, N), Image.BOX), np.float32) / 255; w = np.asarray([np.asarray(Image.fromarray((C[..., i] * Al).astype(np.float32)).resize((N, N), Image.BOX)) for i in range(3)]).transpose(1, 2, 0); col = w / np.maximum(al, 1e-4)[..., None]; col = fill(col, al > .05); hh = np.asarray(Image.fromarray(Hh.astype(np.float32)).resize((N, N), Image.BOX)); gx = np.gradient(hh, axis=1) * -.55; gy = np.gradient(hh, axis=0) * .12; n = np.stack([gx, gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=2, keepdims=True); n[al < .5] = [0, 0, 1]
    save("strand_albedo", np.concatenate([col, np.clip((al - .5) * 1.0 + .5 + .10 * (al > .2), 0, 1)[..., None]], -1)); save("strand_normal", n * .5 + .5)


if __name__ == "__main__":
    ALL = dict(head=head, body=body, cloth=cloth, gear=gear, cat=cat, strands=strands); want = sys.argv[4].split(",") if len(sys.argv) > 4 else list(ALL)
    import multiprocessing as mp, time, traceback
    def run(n):
        t = time.time()
        try: ALL[n](); print("TEX %-8s %.1fs" % (n, time.time() - t), flush=True)
        except Exception: print("FAILED", n, traceback.format_exc()[-900:], flush=True)
    ps = [mp.get_context("fork").Process(target=run, args=(n,)) for n in want]; [p.start() for p in ps]; [p.join() for p in ps]

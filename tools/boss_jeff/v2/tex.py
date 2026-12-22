"""Stage 2: paints every texture from geometry.  python3 tex.py g.npz OUTDIR [scale] [head,body,cloth,cards,lens]
Each texel knows its rest position on Jeff (metres), so makeup, muscles, sequins and tattoos are painted in body space and cross UV seams.
Outputs {head,body,cloth}_{albedo,normal,orm}.png, cards_albedo.png (alpha) + cards_normal.png, lens_albedo.png (alpha)."""
import sys, os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as nd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atlas import T, RECT, CARD
D = dict(np.load(sys.argv[1])); OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True); SC = float(sys.argv[3]) if len(sys.argv) > 3 else 1
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
hx = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]); g2 = lambda x, s: np.exp(-(x / s) ** 2); rng = np.random.default_rng(3); VOL = rng.normal(size=(24, 24, 24))
def noise(P, f, o=0): return nd.map_coordinates(VOL, [(P[..., i] * f + 7.3 * i + o) % 24 for i in range(3)], order=1, mode="grid-wrap") * .8
def fbm(P, f): return noise(P, f) * .55 + noise(P, f * 2.1, 3) * .3 + noise(P, f * 4.3, 9) * .15
def mix(a, b, w): w = np.clip(np.asarray(w), 0, 1)[..., None]; return a * (1 - w) + b * w
METAL = .30        # no reflection probe on the stages: full metal renders black in the compatibility renderer
FONT = "/usr/share/fonts/opentype/inter/Inter-Black.otf"


def raster(uv, vals, tag, N):
    buf = [np.zeros((N, N, v.shape[2] if v.ndim == 3 else 1), np.float32) for v in vals]; tg = -np.ones((N, N), int)
    for k in range(len(uv)):
        p = np.stack([uv[k, :, 0] * N - .5, (1 - uv[k, :, 1]) * N - .5], 1); lo = np.maximum(np.floor(p.min(0)).astype(int), 0); hi = np.minimum(np.ceil(p.max(0)).astype(int) + 1, N)
        if (hi <= lo).any(): continue
        a, b, c = p; det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9: continue
        X, Y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1])); w1 = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / det; w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / det; w0 = 1 - w1 - w2; m = (w0 > -.02) & (w1 > -.02) & (w2 > -.02)
        if not m.any(): continue
        y, x = Y[m], X[m]; W = np.stack([w0[m], w1[m], w2[m]], 1); tg[y, x] = tag[k]
        for B_, v in zip(buf, vals): B_[y, x] = W @ (v[k] if v.ndim == 3 else v[k][:, None])
    return buf, tg
def fill(img, mask): i = nd.distance_transform_edt(~mask, return_distances=False, return_indices=True); return img[tuple(i)]
def normal_from(h, P, mask, strength=1.0):
    dx = np.linalg.norm(np.gradient(P, axis=1), axis=2); dy = np.linalg.norm(np.gradient(P, axis=0), axis=2); good = nd.binary_erosion(mask, iterations=2); med = np.median(dx[good]); dx = np.clip(dx, med * .3, med * 4); dy = np.clip(dy, med * .3, med * 4)
    gx = np.gradient(h, axis=1) / dx * strength; gy = np.gradient(h, axis=0) / dy * strength; gx[~good] = 0; gy[~good] = 0; gx, gy = np.clip(gx, -1.6, 1.6), np.clip(gy, -1.6, 1.6); n = np.stack([-gx, gy, np.ones_like(h)], -1); return n / np.linalg.norm(n, axis=2, keepdims=True)
def save(name, img, size=None):
    if name.endswith("_orm"): img = img * [1, 1, METAL]
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))
    if size and im.size[0] != size: im = im.resize((size, size), Image.BOX if name.endswith("orm") else Image.LANCZOS)
    im.save(os.path.join(OUT, name + ".png"), optimize=True)
def cat(objs, k): return np.concatenate([D[o + "_" + k] for o in objs])
def sample(im, u, v): a = np.asarray(im, np.float32) / 255; H, W = a.shape; return nd.map_coordinates(a, [(1 - v) * (H - 1), u * (W - 1)], order=1, mode="constant")
_t = np.linspace(0, 2 * math.pi, 721); _hx, _hy = 16 * np.sin(_t) ** 3 / 16, (13 * np.cos(_t) - 5 * np.cos(2 * _t) - 2 * np.cos(3 * _t) - np.cos(4 * _t) + 2.5) / 16; _ha = np.arctan2(_hx, _hy); _o = np.argsort(_ha); _HA, _HR = _ha[_o], np.hypot(_hx, _hy)[_o]
def heartf(x, y): return np.hypot(x, y) - np.interp(np.arctan2(x, y), _HA, _HR, period=2 * math.pi)        # radial distance to a heart of half-width 1, < 0 inside


def skin(P):
    a = np.broadcast_to(hx("e0a27c"), P.shape).copy(); n = fbm(P, 20); a = mix(a, hx("cd8560"), .30 * ss(.05, .7, n)); a = mix(a, hx("f0bd98"), .30 * ss(.05, .7, -n)); a *= (1 + .03 * noise(P, 70))[..., None]
    return a, .00005 * noise(P, 1500) + .00004 * noise(P, 3000, 5)


def head():
    N = int(2048 * SC); (P, no, ao), tg = raster(D["Jeff_face_uv"], [D["Jeff_face_o"], D["Jeff_face_n"], D["Jeff_face_ao"]], D["Jeff_face_tag"], N); mask = tg >= 0
    P = fill(P, mask).astype(float); ao = fill(ao, mask)[..., 0]; tg = fill(tg, mask); x, y, z = [P[..., i] for i in range(3)]; ax = np.abs(x); fr = y < -.03; ex, ey, ez = D["eye"][0]
    A, H = skin(P); R = .62 + .06 * noise(P, 80); M = np.zeros_like(R); f3 = lambda c, r: np.exp(-((ax - c[0]) / r[0]) ** 2 - ((y - c[1]) / r[1]) ** 2 - ((z - c[2]) / r[2]) ** 2)
    A = mix(A, hx("c4614a"), .30 * f3((0, -.150, 1.775), (.016, .03, .014)) + .30 * f3((.118, .03, 1.82), (.02, .05, .035)))                                        # warm nose, ears
    A = mix(A, hx("9c5a3c"), .42 * np.exp(-((z - 1.752 - .55 * (ax - .06)) / .012) ** 2) * ss(.045, .075, ax) * (y < .0))                                         # contour under the cheekbone
    A = mix(A, hx("f0507e"), .55 * f3((.066, -.085, 1.782), (.022, .05, .014)))                                                                                  # blush
    hl = f3((.068, -.085, 1.800), (.017, .04, .006)) + .8 * np.exp(-(x / .0045) ** 2) * (z > 1.775) * (z < 1.835) * (y < -.12) + .5 * f3((0, -.12, 1.905), (.022, .04, .02)); A = mix(A, hx("ffe3cc"), .55 * hl); R -= .20 * hl
    gl = ss(1.25, 1.7, noise(P, 1400)) * f3((.066, -.085, 1.800), (.026, .05, .016)); A = mix(A, hx("ffffff"), .85 * gl); R -= .2 * gl                                  # glitter on the cheekbones
    fk = ss(1.25, 1.6, noise(P, 620, 4)) * f3((.035, -.12, 1.785), (.040, .05, .016)); A = mix(A, hx("9a5434"), .55 * fk)                                       # freckles
    sb = np.maximum(ss(1.735, 1.700, z) * ss(.05, -.02, y) * ss(1.60, 1.63, z), 0) * ss(1.3, .2, heartf((x) / .034, (z - 1.716) / .020) * 0 + 0.0); stub = sb * (.30 + .55 * ss(.2, 1.1, noise(P, 1100, 2))); A = mix(A, hx("7a5648"), .42 * stub); H += .00005 * stub   # stubble
    # eyes: hot-pink to violet shadow, black wing, lower smudge
    dx, dz = ax - ex, z - ez; near = fr & (np.abs(dx) < .040) & (tg == T["skin"]); sh = np.exp(-np.clip(np.abs(dx - .003) / .0265, 0, 9) ** 4) * ss(-.002, .005, dz) * ss(.0290 + .14 * np.clip(dx, 0, 1), .013, dz) * near
    A = mix(A, hx("9a4ae0"), .72 * sh); co = sh * ss(.0185, .010, dz); A = mix(A, hx("ff2f9c"), .9 * co); A = mix(A, hx("ffe0f4"), .8 * co * ss(1.0, 1.7, noise(P, 2200))); R -= .18 * sh
    A = mix(A, hx("1a0a14"), .55 * near * np.exp(-((dz + .0098 - 8 * dx * dx) / .0017) ** 2) * ss(.021, .012, np.abs(dx))); wl = .0025 + .50 * (dx - .017); A = mix(A, hx("08050a"), .95 * near * (dx > .012) * (dx < .036) * ss(.0026, .0016, np.abs(dz - wl) + .0018 * ss(.018, .036, dx)))
    t = (ax - .0185) / .060; bz = 1.8785 + .0130 * np.sin(np.clip(t * 1.25, 0, 1) * 1.75) - .010 * np.clip(t, 0, 1) ** 2; bw = .0058 * (1 - .75 * np.clip(t, 0, 1) ** 1.6); A = mix(A, hx("4a2a18"), .62 * ss(bw + .0016, bw - .001, np.abs(z - bz)) * ss(-.03, .06, t) * ss(1.03, .95, t) * fr * ss(-.6, .4, noise(P, 900)))
    gt = np.exp(-(x / .021) ** 4 - ((z - 1.668) / .022) ** 4) * (y < -.05); A = mix(A, hx("5a3826"), .75 * gt)
    lp = tg == T["lips"]; lc = nd.gaussian_filter(lp.astype(float), 2.0 * SC); cr = noise(P * [1, .4, .15], 900); C = mix(np.broadcast_to(hx("ff2a8c"), P.shape), hx("ff9cce"), .5 * ss(.1, 1, cr) * g2(x, .02)); edge = lc * (1 - ss(.60, .98, nd.gaussian_filter(lp.astype(float), 7 * SC))); A = mix(A, C, ss(.35, .65, lc)); A = mix(A, hx("8a0c4a"), .75 * edge); H += lc * .00014 * cr; R = R * (1 - lc) + lc * .12
    A = mix(A, hx("2a120c"), .95 * ss(.0018, .0012, np.sqrt((x - .034) ** 2 + (z - 1.747) ** 2)) * fr)                                                        # beauty mark
    # hair-coloured scalp
    a = np.degrees(np.abs(np.arctan2(x, -(y - .02)))); d = z - np.interp(a, [0, 25, 45, 58, 68, 78, 92, 108, 125, 150, 180], [1.947, 1.950, 1.938, 1.915, 1.875, 1.835, 1.880, 1.840, 1.760, 1.700, 1.690]); st = np.interp((np.arctan2(x, -(y - .02)) * 150 + 3 * z * 20) % 512, np.arange(513), np.r_[(q := nd.gaussian_filter1d(rng.normal(size=512), 1.0, mode="wrap") * 1.6), q[0]])
    sk = np.isin(tg, [T["skin"], T["scalp"]]); hm = ss(-.003, .004, d + .0016 * st) * sk; A = mix(A, hx("b08850"), ss(-.012, .002, d + .002 * st) * sk * .4); A = mix(A, np.broadcast_to(hx("c9a868"), P.shape) * (1 + .22 * st)[..., None], hm); H = H * (1 - hm) + hm * .0004 * st; R = R * (1 - hm) + hm * .5
    for k, c, r_ in (("mouth", "7a1830", .35), ("gums", "d8687a", .25), ("tongue", "e8607e", .28)): w = tg == T[k]; A = np.where(w[..., None], hx(c) * (1 + .1 * noise(P, 200))[..., None], A); R = np.where(w, r_, R)
    te = tg == T["teeth"]; A = np.where(te[..., None], np.broadcast_to(hx("fbf6ea"), P.shape), A); gd = te & (z > np.median(z[te & mask])) & (x > .0095) & (x < .0185) & (y < -.095); A = np.where(gd[..., None], hx("ffc23c"), A); R = np.where(te, .15, R); M = np.where(gd, 1, M); ao = np.where(np.isin(tg, [T["teeth"], T["tongue"]]), .9, np.where(tg == T["mouth"], np.maximum(ao, .45), ao))
    vv, uu = np.meshgrid(1 - (np.arange(N) + .5) / N, (np.arange(N) + .5) / N, indexing="ij"); x0, x1, y0, y1 = RECT["eye"]; X, Y = (uu - (x0 + x1) / 2) / ((x1 - x0) * .48) * .0175, (vv - (y0 + y1) / 2) / ((y1 - y0) * .48) * .0175; r = np.hypot(X, Y); an = np.arctan2(Y, X); E = (uu > x0) & (uu < x1) & (vv > y0) & (vv < y1); fib = np.interp(((an + math.pi) / (2 * math.pi) * 512) % 512, np.arange(513), np.r_[(f_ := nd.gaussian_filter1d(rng.normal(size=512), 2, mode="wrap") * 2.5), f_[0]])
    C = mix(np.broadcast_to(hx("f6f1f1"), P.shape), hx("d8665c"), .30 * ss(.010, .0165, r)); ir = .0078; I = mix(np.broadcast_to(hx("4ab8f0"), P.shape), hx("1450a8"), ss(.0035, .0074, r)) * (1 + .20 * fib)[..., None]; I = mix(I, hx("9df0c0"), .5 * ss(.0042, .0030, r)); I = mix(I, hx("081428"), .9 * ss(.0064, .0077, r)); C = mix(C, I, ss(ir + .0002, ir - .0002, r)); C = mix(C, hx("030306"), ss(.0034, .0030, r))
    for a0, b0, hr_, hv in ((-.0026, .0030, .0015, 1), (.0024, -.0026, .0007, .8)): C = mix(C, np.ones(3), hv * ss(hr_ + .0002, hr_ - .0002, np.hypot(X - a0, Y - b0)))
    C = C * (1 - .35 * ss(.002, .012, Y))[..., None]; A = np.where(E[..., None], C, A); R = np.where(E, .06, R); H = np.where(E, 0, H); M = np.where(E, 0, M); ao = np.where(E, 1, ao)
    A = A * (.60 + .40 * ss(.05, .8, ao))[..., None]; A = mix(A, A * hx("ff9a80"), .22 * ss(.8, .3, ao) * (tg == T["skin"])); save("head_albedo", A); save("head_normal", normal_from(H, P, mask & ~E) * .5 + .5, N // 2); save("head_orm", np.stack([.35 + .65 * ao, R, M], -1), N // 2)


def body():
    from atlas import top_t, top_b, sh_w, sh_h
    N = int(2048 * SC); O = ["Jeff", "Hands"]; (P, no, ao), tg = raster(cat(O, "uv"), [cat(O, "o"), cat(O, "n"), cat(O, "ao")], cat(O, "tag"), N); mask = tg >= 0
    P = fill(P, mask).astype(float); no = fill(no, mask); ao = fill(ao, mask)[..., 0]; tg = fill(tg, mask); x, y, z = [P[..., i] for i in range(3)]; ax = np.abs(x); A, H = skin(P); R = .61 + .07 * noise(P, 60); M = np.zeros_like(R); tr = ax < .26; fr = (y < -.02) & tr; bk = (y > .02) & tr
    # muscles: grooves painted and cut into the normal map
    gr = np.zeros_like(R); add = lambda w: np.maximum(gr, w); lin = g2(x, .0050) * ss(.99, 1.01, z) * ss(1.44, 1.40, z) * fr; gr = add(.9 * lin)
    for zc, s_ in ((1.165, 0), (1.120, 0), (1.072, 0)): gr = add(.85 * g2(z - zc - .006 * np.sin(ax * 40), .0045) * ss(.066, .050, ax) * ss(.004, .014, ax) * fr)
    gr = add(.8 * g2(ax - .064 - .02 * (z - 1.08), .0055) * ss(1.00, 1.03, z) * ss(1.22, 1.17, z) * fr); gr = add(.8 * g2((z - .985) - .72 * (ax - .085), .0055) * ss(.055, .080, ax) * ss(.165, .14, ax) * fr)              # abs, linea semilunaris, V
    for k in range(4): gr = add(.45 * g2(z - (1.215 - .030 * k) + .5 * (ax - .11), .0045) * ss(.085, .10, ax) * ss(.16, .13, ax) * (y < 0) * tr)                                      # serratus
    gr = add(.85 * g2(x, .0065) * ss(1.0, 1.05, z) * ss(1.50, 1.42, z) * bk); gr = add(.45 * g2((ax - .055) - .25 * (1.40 - z), .009) * ss(1.24, 1.30, z) * ss(1.46, 1.40, z) * bk)                   # spine, shoulder blades
    gr = add(.5 * g2(z - 1.462 - .10 * ax, .0055) * ss(.02, .04, ax) * ss(.20, .16, ax) * (y < 0))                                                                               # collarbones
    leg = (z < .84) & (ax < .3); gr = add(.42 * g2((ax - .135) + .10 * (z - .68), .006) * ss(.55, .60, z) * (y < -.02) * leg); gr = add(.35 * g2((ax - .095) - .16 * (z - .66), .006) * ss(.54, .58, z) * ss(.74, .68, z) * (y < -.02) * leg)
    sh, el, wr = D["shoulder"], D["elbow"], D["wrist"]; Q = np.stack([ax, y, z], -1); d1 = (el - sh) / np.linalg.norm(el - sh); s1 = (Q - sh) @ d1; per = Q - sh - s1[..., None] * d1; up = np.array([0, 0, 1.0]); a1 = np.cross(up, d1); a1 /= np.linalg.norm(a1); b1 = np.cross(d1, a1); an = np.arctan2(per @ a1, per @ b1); arm = (ax > .24) & (s1 > .0) & (s1 < .34)
    gr = add(.45 * g2(np.linalg.norm(per, axis=-1) * np.sin(an * 1.0 + .0), .005) * ss(.10, .14, s1) * ss(.32, .27, s1) * arm); gr = add(.42 * g2(s1 - .105 - .03 * np.cos(an * 2), .007) * arm)
    skm = tg == T["skin"]; A = mix(A, hx("b06a4a"), .50 * gr * skm); H -= .0021 * gr; bul = nd.gaussian_filter(gr, 14 * SC); A = mix(A, hx("f6c8a4"), .40 * ss(.05, .30, bul) * (1 - gr) * skm)
    nv = np.exp(-(x / .0075) ** 2 - ((z - 1.035) / .011) ** 2) * fr; A = mix(A, hx("8a4632"), .75 * nv); H -= .003 * nv
    A = mix(A, hx("b85e48"), .30 * g2(z - .55, .03) * leg * (y < 0) + .25 * ((Q - el) ** 2).sum(-1).__lt__(.0025)); tr_ = ss(.55, .95, noise(P, 1000, 3)) * g2(x, .010) * ss(1.03, 1.00, z) * fr * ss(.965, .975, z); A = mix(A, hx("5a3826"), .6 * tr_)
    oil = ss(.2, .9, no @ np.array([.0, -.6, .8])); R -= .09 * oil * skm; gl = ss(1.35, 1.75, noise(P, 1300)) * ss(-.1, .7, fbm(P, 14)) * (z > 1.40) * skm; A = mix(A, hx("ffe6f6"), .8 * gl); R -= .15 * gl                                      # body glitter on chest and shoulders
    # tattoos: starfish heart with banner on the left arm, stars down the right, lips on the right thigh
    L1 = (x > 0) & arm; q = (an + 1.15 + math.pi) % (2 * math.pi) - math.pi; hu, hv = q * .050 / .036, -(s1 - .180) / .036; f = heartf(hu, hv); ins = (np.abs(hu) < 1.5) & (np.abs(hv) < 1.6) & L1; A = mix(A, hx("e01850"), .90 * ss(.06, -.06, f) * ins); A = mix(A, hx("20101c"), .9 * ins * ss(.13, .05, np.abs(f))); sa = np.arctan2(hu, hv - .05); sr = np.hypot(hu, hv - .05); star = ss(.03, -.03, sr - (.44 + .20 * np.cos(5 * sa))) * ins; A = mix(A, hx("ff9ac0"), .95 * star)
    for ox in (-.10, .10): A = mix(A, hx("20101c"), ss(.065, .045, np.hypot(hu - ox, hv - .12)) * ins)
    A = mix(A, hx("20101c"), ss(.035, .02, np.abs(np.hypot(hu, hv - .02) - .14)) * (hv < -.02) * ins); bn = (np.abs(hu) < 1.42) & (np.abs(hv + 1.05 + .08 * np.sin(hu * 2)) < .30) & L1; A = np.where(bn[..., None], hx("f6e2b8"), A); im = Image.new("L", (620, 120), 0); ImageDraw.Draw(im).text((310, 62), "PATRICK", font=ImageFont.truetype(FONT, 118), fill=255, anchor="mm"); tx = sample(im, .5 + hu / 2.7, .5 + (hv + 1.05 + .08 * np.sin(hu * 2)) / .50) * bn; A = mix(A, hx("20101c"), .95 * tx); A = mix(A, hx("20101c"), .9 * (bn & (np.abs(np.abs(hv + 1.05 + .08 * np.sin(hu * 2)) - .275) < .03)))
    R1 = (x < 0) & arm
    for k, (sc, ac, r0, c) in enumerate(((.10, .9, .016, "e40303"), (.145, 1.35, .013, "ff8c00"), (.185, .8, .015, "ffe000"), (.225, 1.3, .012, "10a040"), (.262, .85, .013, "2060ff"), (.295, 1.3, .010, "9030a0"))): u, v = ((an + ac + math.pi) % (2 * math.pi) - math.pi) * .050, s1 - sc; r = np.hypot(u, v); t = np.arctan2(u, v); e = r0 * (.62 + .30 * np.cos(5 * t)); A = mix(A, hx("20101c"), .9 * ss(.0016, .0004, r - e) * R1); A = mix(A, hx(c), .9 * ss(.0, -.0014, r - e + .0012) * R1)
    # nails' beds stay skin; knuckles a little redder
    A = mix(A, hx("c8705a"), .25 * ((ax > .62) & (z < .86)))
    # ---- top: hot-pink sequins, boned seams, gold piping
    b_ = tg == T["top"]; tt = np.where(y < -.02, 1.425 + .022 * g2(ax - .085, .045) - .030 * g2(x, .030), 1.425 - .035 * ss(-.02, .06, y)); bt = 1.195 - .022 * g2(x, .05) * (y < 0); dt, db = tt - z, z - bt; ang = np.arctan2(x, -(y + .01)); per_ = ang * .165; s_ = .0082; row = np.floor(z / (s_ * .8)); u = (per_ / s_ + .5 * (row % 2)) % 1 - .5; v = (z / (s_ * .8)) % 1 - .5; rd = np.hypot(u, v * .85); rv = np.sin((np.floor(per_ / s_ + .5 * (row % 2)) * 12.9898 + row * 78.233)) * 43758.5453; rv = rv - np.floor(rv); disc = ss(.52, .44, rd)
    C = mix(np.broadcast_to(hx("c00a62"), P.shape), hx("ff2f98"), disc * (.45 + .55 * rv)); C = mix(C, hx("ffc4e6"), .85 * disc * ss(.86, .93, rv)); C = mix(C, hx("ffffff"), .6 * disc * g2(rd - .30, .10) * (v > 0)); C = mix(C, hx("7a0440"), .55 * ss(.25, .5, rd)); HT = .0009 * disc * (1 - rd) + .0007 * disc * (rv - .5) * u * 2; RT = .22 + .15 * rv; MT = .9 * disc
    bone = np.zeros_like(R)
    # the boning is geometry since v3 (build_parts.clothes_extra)
    pipe = np.maximum(np.maximum(ss(.0085, .0075, dt), ss(.0085, .0075, db)), bone * .9); C = mix(C, mix(np.broadcast_to(hx("ffc23c"), P.shape), hx("fff0b0"), .5 + .5 * np.sin((per_ + z) * 1500)), pipe); HT = HT * (1 - pipe) + pipe * (.0016 + .0003 * np.sin((per_ + z) * 1500)); A = np.where(b_[..., None], C, A); H = np.where(b_, HT, H); R = np.where(b_, RT, R); M = np.where(b_, np.maximum(MT, pipe), M)
    # ---- shorts: gold lame with stretch folds, lace-up fly, side stars, cheeky hem
    q_ = tg == T["shorts"]; w1 = .985 + .012 * ss(-.04, .08, y) - .018 * ss(-.03, -.10, y); h1 = .842 + .010 * ss(0, .08, y) + .030 * ss(.10, .20, ax) - .042 * ss(.042, .028, ax); fan = np.arctan2(ax - .02, z - .82); fold = np.sin(fan * 26 + 2.5 * noise(P, 22)) * np.exp(-np.hypot(ax - .03, z - .86) / .06) * .9 + .7 * noise(P * [.6, .6, 1.6], 42) + .5 * np.sin((z + .25 * ax) * 230 + 3 * noise(P, 16)) * ss(.09, .17, ax)
    C = mix(np.broadcast_to(hx("f5ae22"), P.shape), hx("fff0a0"), .75 * ss(.1, 1.1, fold)); C = mix(C, hx("a86408"), .65 * ss(.1, 1.1, -fold)); C *= (1 + .05 * noise(P, 900))[..., None]; HS = .0017 * fold + .00012 * noise(P, 900); hem = ss(.0095, .0085, z - h1); C = mix(C, hx("ff2f98"), hem); C = mix(C, hx("ffffff"), .9 * hem * ss(.0021, .0014, np.hypot(((np.arctan2(y, ax - .11) * .09) / .012 % 1 - .5) * .012, z - h1 - .0048))); HS = HS * (1 - hem) + .0012 * hem; seam = g2(x, .0014) * (y > 0); C = mix(C, hx("8a5208"), .7 * seam); HS -= .0012 * seam
    fly = (ax < .013) & (y < 0); C = np.where(fly[..., None], hx("d81a78"), C); la = (z * 55) % 1 - .5; lace = np.minimum(np.abs(la - x * 34), np.abs(la + x * 34)); C = np.where(((lace < .10) & (ax < .017) & (y < 0))[..., None], hx("ffffff"), C); HS = np.where((lace < .10) & (ax < .017) & (y < 0), .0016, HS); ey = ss(.0032, .0024, np.hypot(ax - .0165, ((z * 55 + .5) % 1 - .5) / 55)) * (y < 0); C = mix(C, hx("fff4c0"), ey)
    for zc, yc in ((.915, .0), (.915, .0)): t = np.arctan2(y - yc, z - zc); r = np.hypot(y - yc, z - zc); e = .024 * (.62 + .30 * np.cos(5 * t)); w = (ax > .13) * ss(.0012, -.0008, r - e); C = mix(C, hx("ff2f98"), w); HS += .0009 * w
    jt = Image.new("L", (900, 330), 0); ImageDraw.Draw(jt).text((450, 165), "JEFF", font=ImageFont.truetype(FONT, 330), fill=255, anchor="mm"); bu = ((y > .03) & (ax < .16)); jx = sample(jt, .5 - x / .235, .5 + (z - .925) / .080) * bu; jo = sample(jt.filter(ImageFilter.MaxFilter(21)), .5 - x / .235, .5 + (z - .925) / .080) * bu; C = mix(C, hx("8a0c50"), jo); C = mix(C, mix(np.broadcast_to(hx("ff2f98"), P.shape), hx("ffffff"), .75 * (rng.random((N, N)) > .72)), jx); HS += .0010 * jo
    A = np.where(q_[..., None], C, A); H = np.where(q_, HS, H); R = np.where(q_, .24 + .10 * jo, R); M = np.where(q_, 1 - .8 * np.maximum(hem, jo), M)
    A = A * (.60 + .40 * ss(.05, .85, ao))[..., None]; A = mix(A, A * hx("ff9a80"), .22 * ss(.8, .3, ao) * skm); save("body_albedo", A); save("body_normal", normal_from(H, P, mask) * .5 + .5, N // 2); save("body_orm", np.stack([.35 + .65 * ao, R, M], -1), N // 2)


def cloth():
    N = int(2048 * SC); vv, uu = np.meshgrid(1 - (np.arange(N) + .5) / N, (np.arange(N) + .5) / N, indexing="ij"); A = np.ones((N, N, 3)) * .5; H = np.zeros((N, N)); R = np.ones((N, N)) * .5; M = np.zeros((N, N)); n1 = nd.gaussian_filter(rng.normal(size=(N, N)), 14 * SC, mode="wrap"); n1 /= n1.std(); n2 = nd.gaussian_filter(rng.normal(size=(N, N)), 1.2, mode="wrap"); n2 /= n2.std(); flat = lambda c: np.broadcast_to(hx(c), A.shape)
    def put(k, c, h, r, m, sz=(.3, .3)):
        x0, x1, y0, y1 = RECT[k]; e = .001; w = (uu >= x0 - e) & (uu < x1 + e) & (vv >= y0 - e) & (vv < y1 + e); u, v = (uu - x0) / (x1 - x0), (vv - y0) / (y1 - y0); f = lambda q: q(u, v) if callable(q) else q; A[w] = np.broadcast_to(f(c), A.shape)[w]; H[w] = np.broadcast_to(f(h), H.shape)[w]; R[w] = np.broadcast_to(f(r), H.shape)[w]; M[w] = np.broadcast_to(f(m), H.shape)[w]
        PX[w] = np.stack([u * sz[0], v * sz[1], u * 0], -1)[w]
    PX = np.stack([uu, vv, vv * 0], -1)
    def boot_stitch(u, v):                                                                                    # western flame stitching on the shaft, mirrored each side
        a = np.abs(((u * 2 + .5) % 1) - .5) * 2; b = np.clip((v - .52) / .44, 0, 1); L = np.zeros_like(u)
        for k in range(4): c = .16 + .17 * k + .135 * np.sin(b * 11 + k * .35) * (1 - .3 * k / 3); L = np.maximum(L, ss(.022, .012, np.abs(a - c)) * (b > .02) * (b < .97 - .06 * k))
        return L
    def bootc(u, v):
        C = mix(flat("ff3ea6"), hx("ff9ad4"), .16 * ss(.1, 1.6, n1)); C = mix(C, hx("c0106c"), .16 * ss(.1, 1.6, -n1)); st = boot_stitch(u, v); C = mix(C, hx("ffd24a"), .95 * st); toe = ss(.150, .145, v); C = mix(C, hx("ffc83c"), toe); wing = ss(.012, .007, np.abs(v - .20 - .035 * np.cos(u * 2 * math.pi * 1) - .012 * np.abs(np.sin(u * math.pi * 9)))); C = mix(C, hx("ffffff"), .95 * wing); C = mix(C, hx("ffffff"), .9 * ss(.006, .004, np.abs(v - .955))); return mix(C, hx("ffffff"), .8 * ss(3.0, 3.4, n2))
    put("boot", bootc, lambda u, v: .0010 * boot_stitch(u, v) + .0008 * ss(.150, .145, v) + .0003 * n1, lambda u, v: .16 + .04 * n1, lambda u, v: np.maximum(ss(.150, .145, v), .0), (.38, .72))
    put("sole", lambda u, v: mix(mix(flat("fff8ff"), hx("ff5ab4"), (np.abs(u - .5) > .30) * ((v * 14) % 1 < .5) * .0 + ss(.05, .03, np.abs(np.abs(u - .5) - .36))), hx("d8d0e4"), .3 * ss(.2, 1.5, n1)), lambda u, v: .0012 * (np.sin(v * 240) > 0) * (np.abs(u - .5) < .28), .30, 0, (.25, .2))
    put("gold", lambda u, v: mix(mix(flat("ffb62a"), hx("fff0a8"), .5 * ss(0, 1.5, n1)), hx("c87a10"), .35 * ss(.3, 1.6, -n1)), lambda u, v: .0002 * n1, lambda u, v: .16 + .05 * ss(0, 1, n1), 1); put("heel", lambda u, v: mix(flat("ffb62a"), hx("fff0a8"), .6 * ss(.0, 1, np.sin(v * 30))), 0, .14, 1)
    fac = lambda u, v: np.sin(np.floor(u * 7) * 12.9 + np.floor((v + .5 * (np.floor(u * 7) % 2)) * 7) * 78.2) * .5 + .5
    put("gem", lambda u, v: mix(mix(flat("ff1266"), hx("ff86c0"), fac(u, v)), hx("ffffff"), .85 * ss(.90, .96, fac(u, v))), lambda u, v: .004 * (np.abs((u * 7) % 1 - .5) + np.abs((v * 7) % 1 - .5)) * .3, .05, .15, (.05, .05))
    put("white", flat("fff6ff"), lambda u, v: .0001 * n2, .22, 0); put("enamel", lambda u, v: mix(flat("ff48a8"), hx("ffc0e4"), .6 * (np.sin(u * 160) > .2)), 0, .15, .2); put("nail", lambda u, v: mix(mix(flat("ff1878"), hx("ffd4ec"), ss(.35, 1, v)), hx("ffffff"), .9 * ss(1.9, 2.4, n2)), 0, .06, 0)
    PR = ["e40303", "ff8c00", "ffe600", "0a9a34", "1f50ff", "8a2aa0"]
    put("bangle", lambda u, v: np.array([hx(c) for c in PR])[np.clip((v * 6).astype(int), 0, 5)] * (1 + .25 * np.sin(v * 6 * 2 * math.pi))[..., None], 0, .12, .1)
    put("band", lambda u, v: mix(np.array([hx(c) for c in PR[::-1]])[np.clip((v * 6).astype(int), 0, 5)] * (1 - .25 * (np.abs((v * 6) % 1 - .5) > .42))[..., None], hx("ffffff"), .85 * ss(2.4, 2.9, n2)), lambda u, v: .0010 * np.abs(np.sin(v * 6 * math.pi)) ** .5 + .0002 * np.sin(u * 900), .35, .2, (.8, .05))
    def hatc(u, v):
        C = mix(flat("ff62bc"), hx("ff9cd6"), .18 * ss(.0, 1.6, n1)); C = mix(C, hx("d42c8c"), .14 * ss(.0, 1.6, -n1)); C *= (1 + .035 * n2)[..., None]; st = (np.sin(u * 2 * math.pi * 150) > -.3) * np.maximum(ss(.004, .0025, np.abs(v - .165)), np.maximum(ss(.004, .0025, np.abs(v - .185)), ss(.004, .0025, np.abs(v - .255)))); C = mix(C, hx("fff0fa"), .95 * st); C = mix(C, hx("a01060"), .5 * ss(.03, .0, np.abs(v - .455))); return mix(C, hx("ffffff"), .8 * ss(2.9, 3.4, n2))
    put("hat", hatc, lambda u, v: .00025 * n2 + .0004 * n1 + .0009 * np.maximum(ss(.006, .003, np.abs(v - .165)), ss(.006, .003, np.abs(v - .185))), .70, 0, (.8, .55))
    def ban(u, v):
        q1, q2 = (u * 14) % 1 - .5, (v * 7 + .5 * (np.floor(u * 14) % 2)) % 1 - .5; C = mix(flat("2340d8"), hx("1428a0"), .5 * ss(-.5, 1.5, n1)); f = heartf(q1 * 3.4, q2 * 3.4); C = mix(C, hx("ff9ad8"), ss(.12, -.12, f) * (np.hypot(q1, q2) < .42)); dd = np.hypot((u * 28) % 1 - .5, (v * 14) % 1 - .5); C = mix(C, hx("ffffff"), ss(.13, .09, dd) * (f > .5)); return mix(C, hx("ffffff"), ss(.018, .012, np.abs(v - .975)) + ss(.010, .006, np.abs(v - .565)))
    put("bandana", ban, lambda u, v: .0010 * n1 + .0014 * np.sin(u * 60 + 4 * n1 * .3) * (v < .55), .42, 0, (.6, .22))
    def cape(u, v):
        k = np.clip((u * 6).astype(int), 0, 5); C = np.array([hx(c) for c in PR])[k]; e = np.abs((u * 6) % 1 - .5); C = mix(C, C * .55, .8 * ss(.480, .497, e)); C = C * (1 + .04 * n1 * .6 + .02 * np.sin(v * 900))[..., None]; X, Y = (u - .5) * .78, (v - .60) * 1.02; f = heartf(X / .155, Y / .155); C = mix(C, hx("ffc23c"), ss(.05, -.02, f) * 1.0); C = mix(C, hx("ff2f98"), ss(-.13, -.17, f)); im = Image.new("L", (400, 400), 0); ImageDraw.Draw(im).text((200, 205), "J", font=ImageFont.truetype(FONT, 330), fill=255, anchor="mm"); j = sample(im, .5 - X / .22, .5 + (Y - .015) / .22); C = mix(C, hx("ffd860"), j); r = noise(np.stack([u * 3, v * 4, u * 0], -1), 90); C = mix(C, hx("ffffff"), .85 * ss(1.35, 1.6, r))
        for a, b, s_ in ((.10, .22, .030), (.27, .13, .022), (.42, .25, .020), (.58, .12, .026), (.74, .24, .022), (.90, .15, .030)): X, Y = (u - a) * .78, (v - b) * 1.02; t = np.arctan2(X, Y); C = mix(C, hx("ffe9a0"), ss(.0012, -.0008, np.hypot(X, Y) - s_ * (.62 + .30 * np.cos(5 * t))))
        return mix(C, hx("ffc23c"), ss(.016, .012, v) + .9 * ss(.004, .0025, np.abs(v - .030)))
    put("cape", cape, lambda u, v: .00010 * np.sin(v * 900) + .0006 * n1 + .0010 * ss(.05, -.02, heartf((u - .5) * .78 / .155, (v - .60) * 1.02 / .155)), .34, .05, (.8, 1.03))
    save("cloth_albedo", A); save("cloth_normal", normal_from(H, PX, np.ones((N, N), bool)) * .5 + .5, N // 2)
    (P, ao), tg = raster(D["Cloth_uv"], [D["Cloth_o"], D["Cloth_ao"]], D["Cloth_tag"], N // 2); save("cloth_orm", np.stack([np.ones((N, N)), R, M], -1), N // 2)


def cards():
    N = int(1024 * SC); vv, uu = np.meshgrid(1 - (np.arange(N) + .5) / N, (np.arange(N) + .5) / N, indexing="ij"); A = np.ones((N, N, 3)) * .5; Al = np.ones((N, N)); H = np.zeros((N, N))
    ln = nd.gaussian_filter(rng.normal(size=(40, N)), (1.6, 1.0), mode="wrap"); ln /= ln.std(); fine = nd.gaussian_filter1d(rng.normal(size=N), .6); fine /= fine.std(); n2 = rng.random((N, N))
    def strands(x0, x1, y0, y1, ncol, seed): t = 1 - np.clip((vv - y0) / (y1 - y0), 0, 1); k = np.clip(((uu - x0) / (x1 - x0) * ncol).astype(int), 0, ncol - 1); fu = ((uu - x0) / (x1 - x0) * ncol) % 1; s = nd.map_coordinates(ln, [t * 7 + 3 * k + seed, uu * N + 4 * np.sin(t * 4 + k)], order=1, mode="wrap"); return t, k, fu, .7 * s + .55 * np.broadcast_to(fine, (N, N))
    def tear(t, fu, s, a=.70, w=.5): e = np.abs(fu - .5) * 2; return (e < 1.0 - .20 * (s < -.3) * (t > .12) - w * ss(a - .25, 1, t) + .10 * s * ss(.1, .5, t)) & (t < 1.0 - .22 * np.abs(s) * ss(.0, 1, e) - .16 * ss(-.2, 1.2, s))
    x0, x1, y0, y1 = CARD["hair"]; W = (uu < x1) & (vv >= y0); t, k, fu, s = strands(x0, x1, y0, y1, 4, 0); C = mix(np.broadcast_to(hx("f8e6b0"), A.shape), hx("fffdf0"), .85 * ss(.0, 1.5, s) + np.array([0, .2, -.15, 0])[k]); C = mix(C, hx("b88c48"), .60 * ss(.2, 1.6, -s)); C = mix(C, hx("8a6230"), .50 * ss(.12, .0, t))
    pk = mix(np.broadcast_to(hx("ff2f98"), A.shape), hx("ffa8da"), .55 * ss(.2, 1.6, s)); pk = mix(pk, hx("b00c64"), .6 * ss(.2, 1.5, -s)); C = mix(C, pk, ss(.50, .74, t + .06 * s) * (k == 3)); C *= (1 - .16 * (np.abs(fu - .5) * 2) ** 2)[..., None]; A = np.where(W[..., None], C, A); Al = np.where(W, tear(t, fu, s), Al); H = np.where(W, .8 * s, H)
    for n, c1, c2 in (("goatee", "4a2a18", "8a5a38"), ("brow", "4a2a18", "80502e")): x0, x1, y0, y1 = CARD[n]; W = (uu >= x0) & (uu < x1) & (vv >= y0); t, k, fu, s = strands(x0, x1, y0, y1, 1, 9); C = mix(np.broadcast_to(hx(c1), A.shape), hx(c2), .8 * ss(0, 1.5, s)); C = mix(C, hx("20100a"), .6 * ss(.1, 1.5, -s)); A = np.where(W[..., None], C, A); Al = np.where(W, tear(t, fu, s, .75, .7), Al); H = np.where(W, .8 * s, H)
    x0, x1, y0, y1 = CARD["feather"]                                                                    # three plumes
    for j, (c1, c2) in enumerate((("ff5ab4", "ffd0ec"), ("ffffff", "ffc4e8"), ("ffc83c", "fff0b0"))):
        a, b = x0 + .1 * j, x0 + .1 * (j + 1); W = (uu >= a) & (uu < b) & (vv >= y0); t = 1 - np.clip((vv - y0) / (y1 - y0), 0, 1); e = (uu - a) / (b - a) * 2 - 1; ae = np.abs(e); wd = .93 * np.clip(np.sin(np.clip(t * 1.05 + .04, 0, 1) * math.pi), 0, 1) ** .42 * (1 - .15 * t); ph = (t * 46 + ae * 5) % 1; split = ss(.12, .03, np.abs(((t * 9 + ae * 1.3 + .3 * j) % 1) - .5)) * ss(.35, .6, ae); al = ((ae < wd - .10 * (ph > .55)) & ~(split > .5) & (t > .10)) | (ae < .07); C = mix(np.broadcast_to(hx(c1), A.shape), hx(c2), ss(.0, 1, t) * .6 + .35 * (np.sin(ph * 2 * math.pi) * .5 + .5)); C = mix(C, hx("fff6fb"), ss(.09, .05, ae)); A = np.where(W[..., None], C, A); Al = np.where(W, al, Al); H = np.where(W, .5 * np.sin(ph * 2 * math.pi), H)
    x0, x1, y0, y1 = CARD["fringe"]; W = (uu < x1) & (vv < y1); u = uu / x1; t = 1 - np.clip(vv / y1, 0, 1); n = 33; c = (u * n) % 1; r = np.sin(np.floor(u * n) * 12.9898) * 43758.5453; r -= np.floor(r); al = ((np.abs(c - .5 - .10 * np.sin(t * 5 + r * 6) * t) < .34) & (t < .86 + .14 * r)) | (t < .10); C = mix(np.broadcast_to(hx("ffc23c"), A.shape), hx("fff2b8"), ss(.3, 0, np.abs(c - .4)) * .8); C = mix(C, hx("ff2f98"), ss(.62, .80, t)); C = mix(C, hx("c07810"), .6 * (np.abs(c - .5) > .26)); C = mix(C, hx("ff2f98"), t < .10); A = np.where(W[..., None], C, A); Al = np.where(W, al, Al); H = np.where(W, 1 - np.abs(c - .5) * 2, H)
    x0, x1, y0, y1 = CARD["dark"]; W = (uu > x0 - .02) & (uu < x1 + .02) & (vv > y0 - .02) & (vv < y1 + .02); A = np.where(W[..., None], .03, A); Al = np.where(W, 1, Al)
    al = np.asarray(Image.fromarray((Al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.8)), float) / 255; A = fill(A, Al > .5); save("cards_albedo", np.dstack([A, al])); gx, gy = np.gradient(nd.gaussian_filter(H, .6), axis=1), np.gradient(nd.gaussian_filter(H, .6), axis=0); n = np.stack([-gx * .8, gy * .3, np.ones_like(H)], -1); n /= np.linalg.norm(n, axis=2, keepdims=True); save("cards_normal", n * .5 + .5, N // 2 if SC >= 1 else N)


def lens():
    """pink bottoms: a soft light on each cheek, a darker crack, the thigh crease; nearly opaque, his eyes only show when the shades slide down"""
    N = 512; vv, uu = np.meshgrid(1 - (np.arange(N) + .5) / N, (np.arange(N) + .5) / N, indexing="ij"); x, y = (uu - .5) / .96 * 3.2, (vv - .5) / .96 * 3.2; ax = np.abs(x); C = mix(np.broadcast_to(hx("ff4f9f"), (N, N, 3)), hx("e0287c"), ss(.55, 1.05, np.hypot(ax - .60, y + .05))); C = mix(C, hx("ffa6cf"), .85 * np.exp(-((ax - .68) / .42) ** 2 - ((y - .12) / .36) ** 2)); C = mix(C, hx("ffffff"), .80 * np.exp(-((ax - .82) / .13) ** 2 - ((y - .26) / .09) ** 2))
    cr = ss(.085, .030, ax + .05 * ss(.2, .6, y)) * ss(.72, .40, y); C = mix(C, hx("d02070"), .75 * ss(.30, .04, ax)); C = mix(C, hx("8a0c44"), cr); save("lens_albedo", np.dstack([C, np.clip(.93 + cr, 0, 1)]))


if __name__ == "__main__":
    for k in (sys.argv[4].split(",") if len(sys.argv) > 4 else ["body", "head", "cloth", "cards", "lens"]): globals()[k]()

"""Stage 2: python3 paint.py g.npz OUTDIR scale [head,body,cloth]
Every texel knows its rest position on Patrick (metres); skin, denim, rips and tattoos are painted there. Writes {head,body,cloth}_{albedo,normal,orm}.png."""
import sys, os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as nd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "..", "boss_jeff", "v2")); import tex
from tex import D, SC, ss, hx, g2, noise, fbm, mix, raster, fill, normal_from, save, sample, heartf, FONT
sys.path.insert(0, HERE)
from atlas_p import T, RECT, CARD, VEST_Z
rng = np.random.default_rng(8); PX_ = 0
def cells(P, f, seed=0):
    """nearest jittered lattice point: distance (cells), random id 0..1"""
    s = P.shape[:-1]; Q = (P * f).reshape(-1, 3).astype(np.float32); I = np.floor(Q).astype(np.int64); best = np.full(len(Q), 9., np.float32); bid = np.zeros(len(Q), np.float32)
    J = np.random.default_rng(seed).random((32, 32, 32, 4)).astype(np.float32)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1): K = I + [a, b, c]; j = J[K[:, 0] % 32, K[:, 1] % 32, K[:, 2] % 32]; d = np.linalg.norm(K + .15 + .7 * j[:, :3] - Q, axis=1); m = d < best; best[m] = d[m]; bid[m] = j[m, 3]
    return best.reshape(s), bid.reshape(s)
def starf(x, y, r=1.0): a = np.arctan2(x, y); k = np.abs(((a / (2 * math.pi) * 5 + .5) % 1) - .5) * 2; return np.hypot(x, y) - r * (.46 + .54 * (1 - k) ** 1.25)        # < 0 inside a star, point up
def text(s, size=300, w=1600, h=400, font=FONT): im = Image.new("L", (w, h), 0); ImageDraw.Draw(im).text((w // 2, h // 2), s, font=ImageFont.truetype(font, size), fill=255, anchor="mm"); return im
def onto(im, X, Y, wd, ht): return sample(im, X / wd + .5, Y / ht + .5) * (np.abs(X) < wd / 2) * (np.abs(Y) < ht / 2)


def skin(P):
    """starfish: mottled magenta, tubercles in two sizes, raised yellow spots"""
    n = fbm(P, 16); C = np.broadcast_to(hx("b0309a"), P.shape).copy(); C = mix(C, hx("6c1a70"), .60 * ss(.0, .7, n)); C = mix(C, hx("d0489c"), .55 * ss(.05, .7, -n)); C = mix(C, hx("5030a0"), .30 * ss(.1, .7, noise(P, 9, 5)))
    d, i = cells(P, 135, 1); b1 = ss(.42, .12, d) * (i > .35); C = mix(C, hx("ee78bc"), .55 * b1); C = mix(C, hx("4c1050"), .35 * ss(.10, .0, np.abs(d - .48)) * (i > .35)); d, i = cells(P, 330, 2); b2 = ss(.45, .1, d) * (i > .4); C = mix(C, hx("c850a4"), .30 * b2)
    d, i = cells(P + .004 * np.stack([noise(P, 60), noise(P, 60, 4), noise(P, 60, 8)], -1), 21, 3); r = .16 + .16 * ((i * 7.3) % 1); on = i > .52; sp = ss(r, r - .035, d) * on; C = mix(C, hx("5a1258"), .6 * ss(r + .07, r, d) * on); C = mix(C, hx("ffc83a"), sp); C = mix(C, hx("fff0a0"), .65 * ss(r * .7, .0, d) * on); C = mix(C, hx("e8860c"), .5 * ss(.035, .0, np.abs(d - r + .04)) * on)
    C = mix(C * np.array([.74, .55, .90]), C, sp)                                                       # deep purple: the stage spots bleach anything lighter
    skin.halo = ss(r + .12, r + .05, d) * on
    return C, .0011 * b1 * (1 - sp) + .00035 * b2 + .0014 * sp, sp


def head():
    N = int(2048 * SC); (P, no, ao), tg = raster(D["Patrick_face_uv"], [D["Patrick_face_o"], D["Patrick_face_n"], D["Patrick_face_ao"]], D["Patrick_face_tag"], N); mask = tg >= 0; P = fill(P, mask).astype(float); ao = fill(ao, mask)[..., 0]; no = fill(no, mask); tg = fill(tg, mask); x, y, z = [P[..., i] for i in range(3)]
    vv, uu = np.meshgrid(1 - (np.arange(N) + .5) / N, (np.arange(N) + .5) / N, indexing="ij"); A, H, sp = skin(P); R = .50 + .08 * noise(P, 60) - .12 * sp; fr = y < .035; hd = (z > 1.25) & (np.abs(y) < .16) & (tg == T["skin"])
    E = [((.064, 1.523), .058), ((-.062, 1.526), .050)]; de = np.min([np.hypot(x - c[0], z - c[1]) - r for c, r in E], axis=0); fc = ss(.10, .03, np.hypot((x - .010) / 1.5, z - 1.45)) * fr * hd; H = H * (1 - .75 * fc)
    A = mix(A, hx("821a8a"), np.maximum(.55 * fc, skin.halo * ss(.10, .35, fc))); H = H * (1 - ss(.10, .35, fc) * sp)                                                                 # calmer skin round the mouth
    for k, (tx, tz) in enumerate(((0, 1.735), (.247, 1.60), (-.24, 1.602), (.15, 1.272), (-.15, 1.272))):   # tubercle rows down each arm, pale tips
        d = np.array([tx - .003, tz - 1.495]); L = np.linalg.norm(d); d /= L; a = (x - .003) * d[0] + (z - 1.495) * d[1]; b = (x - .003) * -d[1] + (z - 1.495) * d[0]; A = mix(A, hx("ff9a6a"), .55 * ss(L * .72, L * 1.02, a) * hd * (np.abs(b) < .09)); m = hd * ss(.09, .12, a) * ss(L * .99, L * .93, a) * (1 if k else (~fr) * 1.0)
        for o, s in ((0, .0062), (.016, .0044), (-.016, .0044)): c = ((a / .0145 + (.5 if o else 0)) % 1 - .5) * .0145; q = np.hypot(c, b - o * (1 - .5 * a / L)); t = 0 * m; A = mix(A, hx("5a1258"), 0 * m); A = mix(A, hx("ffb0d8"), .85 * t); H += .0018 * t
    eye = hd & fr; A = mix(A, hx("241034"), .80 * ss(.020, .001, de) * eye); A = mix(A, hx("ff2fa0"), .55 * ss(.013, 0, np.abs(de - .021)) * eye * ss(1.50, 1.545, z)); gl = rng.random((N, N)) > .985; A = mix(A, hx("ffd0f0"), .8 * gl * ss(.028, .006, de) * eye * (z > 1.51))
    for c, w, l in ((-.082, .0035, .050), (-.060, .0045, .072), (-.045, .003, .040), (.050, .003, .045), (.072, .0048, .078), (.092, .0035, .052)):      # mascara runs
        z0 = 1.470; t = np.clip((z0 + .012 - z) / l, 0, 1); q = np.abs(x - c - .0025 * np.sin(z * 160 + c * 90)); A = mix(A, hx("1c0c28"), .72 * ss(w * (1 - .5 * t), w * .3, q) * (1 - t ** 3) * (z < z0 + .012) * eye)
    A = mix(A, hx("ff5a9c"), .40 * np.maximum(np.exp(-((x + .125) / .026) ** 2 - ((z - 1.475) / .022) ** 2), np.exp(-((x - .135) / .026) ** 2 - ((z - 1.470) / .022) ** 2)) * eye)
    a, b = (x - .118) * .5 + (z - 1.430) * .866, -(x - .118) * .866 + (z - 1.430) * .5; ln = ss(.0018, .0008, np.abs(b + .002 * np.sin(a * 150))) * (np.abs(a) < .030); st = ss(.0013, .0006, np.abs((a % .010) - .005)) * (np.abs(b) < .0065) * (np.abs(a) < .030); A = mix(A, hx("ff9cc0"), .8 * ss(.005, .001, np.abs(b)) * (np.abs(a) < .032) * eye); A = mix(A, hx("3c0830"), .9 * ln * eye); A = mix(A, hx("f4f0ff"), .95 * st * eye); H += (.0010 * st - .0014 * ln) * eye          # stitched scar
    X, Y = x + .125, z - 1.552; f = starf(X / .017, Y / .017); A = mix(A, hx("141018"), ss(.16, .06, f) * eye); A = mix(A, hx("9cff2a"), ss(.02, -.08, f) * eye)        # face-paint star
    def tg_(n): return tg == T[n]
    lp = tg_("lips"); s_ = nd.gaussian_filter(rng.normal(size=(N, N)), (6 * SC, .8)); s_ /= s_.std(); C = mix(np.broadcast_to(hx("4a1050"), A.shape), hx("9a2c90"), .5 * ss(0, 2, s_)); A = np.where(lp[..., None], C, A); H = np.where(lp, .0002 * s_, H); R = np.where(lp, .16, R)
    for n, c, r in (("mouth", "5c1030", .35), ("gums", "c04a68", .25), ("tongue", "e85a86", .35)): m = tg_(n); A = np.where(m[..., None], hx(c) * (1 + .12 * noise(P, 200))[..., None], A); R = np.where(m, r, R); H = np.where(m, .0002 * noise(P, 500), H)
    x0, x1, y0, y1 = RECT["bump"]; h = np.clip((vv - y0) / (y1 - y0), 0, 1); m = tg_("bump"); C = mix(np.broadcast_to(hx("5a1a68"), A.shape), hx("d860b0"), ss(.10, .55, h)); C = mix(C, hx("ffb0d8"), ss(.55, 1., h)); A = np.where(m[..., None], C, A); R = np.where(m, .34, R); H = np.where(m, 0, H)
    te = tg_("teeth"); C = mix(np.broadcast_to(hx("fff4d4"), A.shape), hx("d8b060"), .7 * ss(.004, .0, np.abs(z - 1.4305)) + .35 * ss(.2, .8, noise(P, 90))); C = np.where(((x > .049) & (z > 1.4085))[..., None], hx("ffc030"), C); A = np.where(te[..., None], C, A); R = np.where(te, .14, R); H = np.where(te, 0, H)
    x0, x1, y0, y1 = RECT["eye"]; X, Y = (uu - (x0 + x1) / 2) / ((x1 - x0) * .49) * 2.1, (vv - (y0 + y1) / 2) / ((y1 - y0) * .49) * 2.1; r = np.hypot(X, Y); an = np.arctan2(X, Y); wob = nd.gaussian_filter1d(rng.normal(size=720), 1.0, mode="wrap"); wob /= wob.std(); fb = wob[((an / (2 * math.pi) % 1) * 720).astype(int) % 720]
    C = mix(np.broadcast_to(hx("fbf6ee"), A.shape), hx("ffb8b8"), .8 * ss(.75, 1.5, r)); vn = ss(.10, .02, np.abs(((an * 14 / (2 * math.pi) + .35 * np.sin(r * 9 + 3 * np.floor(an * 14 / (2 * math.pi)))) % 1) - .5)) * ss(.72, 1.15, r); C = mix(C, hx("d82038"), .65 * vn); C = mix(C, hx("0c2838"), ss(.655, .625, r)); I = mix(np.broadcast_to(hx("22b8d8"), A.shape), hx("a8fff4"), .5 * ss(.2, 1.8, fb)); I = mix(I, hx("0a5c90"), .6 * ss(.2, 1.8, -fb)); I = mix(I, hx("ffe04a"), .85 * ss(.46 + .035 * fb, .40, r)); C = np.where((r < .600)[..., None], I, C); C = mix(C, hx("08060c"), ss(.375, .355, r)); C = mix(C, hx("ffffff"), ss(.105, .085, np.hypot(X + .20, Y - .22)) + .7 * ss(.05, .035, np.hypot(X - .20, Y + .20)))
    m = tg_("eye"); A = np.where(m[..., None], C, A); R = np.where(m, .05, R); H = np.where(m, 0, H); no_ao = m | te | tg_("bump")
    x0, x1, y0, y1 = RECT["lid"]; h = np.abs(vv - (y0 + y1) / 2) / ((y1 - y0) / 2); up = vv > (y0 + y1) / 2; C = mix(np.broadcast_to(hx("1c1030"), A.shape), hx("ff2fa8"), ss(.55, .74, h) * up); C = mix(C, hx("30e0ff"), .85 * ss(.76, .92, h) * up); C = mix(C, hx("08060c"), ss(.52, .46, h)); C = mix(C, hx("ffffff"), .85 * (rng.random((N, N)) > .975) * (h > .52)); m = tg_("lid"); A = np.where(m[..., None], C, A); R = np.where(m, .22, R); H = np.where(m, 0, H)
    A = A * np.where(no_ao, .85 + .15 * ao, .55 + .45 * ss(.05, .8, ao))[..., None]; save("head_albedo", A); save("head_normal", normal_from(H, P, mask & ~tg_("eye")) * .5 + .5, N // 2); save("head_orm", np.stack([.35 + .65 * ao, R, np.zeros_like(R)], -1), N // 2)


def body():
    N = int(2048 * SC); (P, no, ao), tg = raster(D["Patrick_uv"], [D["Patrick_o"], D["Patrick_n"], D["Patrick_ao"]], D["Patrick_tag"], N); mask = tg >= 0; P = fill(P, mask).astype(float); ao = fill(ao, mask)[..., 0]; no = fill(no, mask); tg = fill(tg, mask); x, y, z = [P[..., i] for i in range(3)]; ax = np.abs(x); s = np.sign(x)
    A, H, sp = skin(P); R = .50 + .08 * noise(P, 60) - .12 * sp; sh, el, wr = D["shoulder"], D["elbow"], D["wrist"]; Q = np.stack([ax, y, z], -1)
    d2 = (wr - el) / np.linalg.norm(wr - el); s2 = (Q - el) @ d2; p2 = Q - el - s2[..., None] * d2; hand = s2 > np.linalg.norm(wr - el); H *= np.where(hand, .55, 1)
    # belly button, belly fuzz line
    r = np.hypot(x, (z - .905) * .8); fr = (y < -.03) & (ax < .2); A = mix(A, hx("3c0a40"), .9 * ss(.010, .004, r) * fr); H -= .003 * ss(.011, .004, r) * fr
    # tattoos: heart + JEFF on his left forearm, barbed wire on the right
    o = np.cross(d2, [0, 1., 0]); o /= np.linalg.norm(o); e1 = np.cross(d2, o); X = p2 @ e1; dep = p2 @ o; Y = -(s2 - .108); f = heartf(X / .026, Y / .026); side = (dep > 0) == (o[0] > 0); m = side & (s > 0) & ~hand & (s2 > .03); A = mix(A, hx("180818"), ss(.18, .06, f) * m); A = mix(A, hx("ff2050"), ss(.02, -.08, f) * m); A = mix(A, hx("ff90a8"), .7 * ss(.30, .10, np.hypot(X / .026 + .42, Y / .026 - .42)) * m)
    j = onto(text("JEFF", 330), X * 1.0, Y - .001, .062, .0155 * 1.0); bn = (np.abs(X) < .034) & (np.abs(Y - .001) < .0085); A = mix(A, hx("fff2d8"), bn * m * 1.0); A = mix(A, hx("180818"), j * m); m2 = (s < 0) & ~hand; an = np.arctan2(p2 @ e1, p2 @ o); w = np.minimum(np.abs(s2 - .085 - .005 * np.sin(an * 5)), np.abs(s2 - .085 + .005 * np.sin(an * 5))); brb = ss(.0016, .0008, np.abs(((an * 5 / math.pi) % 1 - .5) * .02 - (s2 - .085))) * (np.abs(s2 - .085) < .012); A = mix(A, hx("140614"), .9 * np.maximum(ss(.0022, .0012, w), brb) * m2)
    tip = np.min([np.linalg.norm(Q - q, axis=-1) for q in D["tipf"]], axis=0); nl = ss(.0135, .0115, tip) * (np.einsum("...i,i", no * np.stack([s, s * 0 + 1, s * 0 + 1], -1), o * np.sign(o[0])) > .30) * hand; A = mix(A, hx("0c0a14"), nl); R = np.where(nl > .5, .10, R); H = np.where(nl > .5, .0008, H)
    A = mix(A, hx("ff8ac0"), .30 * ss(.2, 1, np.einsum("...i,i", no * np.stack([-s, s * 0 + 1, s * 0 + 1], -1), o * np.sign(o[0]))) * hand)
    # ---------------------------------------------------------------- tee
    te = tg == T["tee"]; f1 = fbm(P, 14); C = mix(np.broadcast_to(hx("f2ecdc"), A.shape), hx("c8bca8"), .55 * ss(.1, .8, f1)); C = mix(C, hx("b89858"), .45 * ss(.35, .75, noise(P, 26, 11))); wv = np.sin(x * 5200) * np.sin(z * 5200) * .00003; Ht = .0022 * np.sin(z * 90 + 26 * x + 5 * noise(P, 10)) * ss(.2, .8, noise(P, 9, 2) + .4) * .6 + wv
    hem = np.minimum(np.abs(z - .957), 1); C = mix(C, hx("ff2f9c"), .9 * ss(.0015, .0008, hem) * (np.sin(x * 900) > -.2) * (ax < .22)); C = mix(C, hx("8a7a60"), .5 * ss(.958, .944, z) * (ax < .22))
    fl = os.path.join(HERE, "flyer.png"); px, pz = x / .108, (z - 1.050) / .130; fm = (np.abs(px) < .5) & (np.abs(pz) < .5) & (y < -.03)
    if os.path.exists(fl):
        im = np.asarray(Image.open(fl).convert("RGB"), np.float32) / 255; F_ = np.stack([nd.map_coordinates(im[..., k], [(.5 - pz) * (im.shape[0] - 1), (px + .5) * (im.shape[1] - 1)], order=1, mode="nearest") for k in range(3)], -1); C = np.where(fm[..., None], F_, C); Ht = np.where(fm, .0012 + .0004 * noise(P, 40), Ht)
    for sx in (-1, 1):
        for sz in (-1, 1): a, b = (px * .108 - sx * .049), (pz * .130 - sz * .060); u, v = (a + b * sx * sz) * .707, (-a * sx * sz + b) * .707; m = (np.abs(v if sx * sz > 0 else u) < .0065) & (np.abs(u if sx * sz > 0 else v) < .017) if False else (np.abs(a * sx * .707 + b * sz * .707) < .0065) & (np.abs(a * sx * .707 - b * sz * .707) < .017); m &= y < -.03; C = mix(C, hx("d8d4e8"), .62 * m); Ht = np.where(m, .0018, Ht)
    A = np.where(te[..., None], C, A); H = np.where(te, Ht, H); R = np.where(te, .82, R)
    # ---------------------------------------------------------------- jeans
    je = tg == T["jeans"]; lx = ax - .108; tw = np.sin((x * .8 + y * .6 + z) * 2100); C = mix(np.broadcast_to(hx("f0489c"), A.shape), hx("ff9ad0"), .75 * np.exp(-(lx / .035) ** 2) * (y < 0) * ss(.30, .45, z) * ss(.80, .66, z) + .35 * ss(.1, .8, f1)); C = mix(C, hx("a01c6c"), .55 * ss(.1, .8, -f1) + .5 * ss(.02, .0, ax) * (z < .78)); C = C * (1 + .025 * tw + .05 * noise(P, 400))[..., None]; Hj = .00004 * tw
    for zc, zw in ((.455, .035), (.80, .03)): k = np.exp(-((z - zc) / zw) ** 2); w = np.sin(z * 300 + 55 * ax + 14 * noise(P, 11)) * k * ss(-.3, .5, noise(P, 18, 6)); Hj += .0011 * w; C = mix(C, hx("ffc4e4"), .16 * ss(.2, 1, w)); C = mix(C, hx("a01c6c"), .16 * ss(.2, 1, -w))
    def line(d, on, gap=.0022): nonlocal C, Hj; run = np.sin((x + y + z * 1.7) * 900) > -.35; C = mix(C, hx("8c1458"), .55 * ss(.0016, .0004, np.abs(d)) * on); q = np.minimum(np.abs(d - gap), np.abs(d + gap)); C = mix(C, hx("ffe24a"), ss(.0011, .0006, q) * run * on); Hj += -.0008 * ss(.0016, .0004, np.abs(d)) * on
    cy = np.interp(z, [.29, .444, .62, .80], [-.005, -.018, -.010, .0]); line(y - cy - .004, (lx > .02) & (z < .855)); fj = (y < -.03); line(x - .004, fj & (z > .745) & (z < .855), .0030); line(np.hypot(x - .004 - .020, z - .775) - .020, fj & (x < .024) & (x > .004) & (z < .775) & (z > .75)); line(np.hypot(ax - .165, z - .862) - .056, fj & (z < .855) & (ax < .158), .0022)
    bk = y > .02; px, pz = ax - .085, z - .765; bx = np.maximum(np.abs(px) - .040, np.maximum(pz - .042, -pz - .040 - .010 * (1 - np.abs(px) / .040))); line(bx, bk & (bx < .006) & (bx > -.006)); f = np.abs(starf(px / .026, pz / .026)); C = mix(C, hx("ffe24a"), ss(.10, .05, f) * bk * (np.sin((x + z) * 1200) > -.4)); line(x, bk & (z < .845) & (z > .70)); line(z - .826 + .10 * ax, bk & (ax < .19))
    skc, skh, _ = A, H, 0
    for sg, cx, cz, w, h, sd in ((1, .004, .462, .040, .030, 1), (-1, -.004, .600, .036, .020, 2), (-1, .010, .660, .026, .011, 3), (1, .012, .625, .028, .013, 4), (-1, .0, .395, .030, .012, 5)):      # rips: skin and slack white threads
        X, Y = lx - cx, z - cz; f = np.hypot(X / w, Y / h) + .16 * noise(P, 130, sd) ; m = (s == sg) & (y < -.01) & je; hole = ss(1.0, .93, f) * m; th = ss(.55, .85, np.sin(Y * 2 * math.pi / .0048 + 1.6 * np.sin(X * 60 + sd)) + .25 * noise(P, 300)); C = mix(C, hx("fff0f8"), .85 * ss(1.35, .98, f) * m * (.6 + .4 * (noise(P, 500) > -.1))); S_, _, _ = (skc, 0, 0); C = mix(C, mix(np.broadcast_to(hx("96288a"), A.shape), hx("6c1a70"), ss(.6, 1, f)), hole); C = mix(C, hx("fff6fb"), hole * th * .95); Hj = Hj * (1 - hole) + hole * (-.0022 + .0016 * th)
    X, Y = lx - .0, z - .468; m = (s < 0) & (y < -.02) & je; U_, V__ = X * .96 + Y * .2, Y * .96 - X * .2; bx = np.maximum(np.abs(U_) - .036, np.abs(V__) - .034); ck = (np.floor(U_ / .012) + np.floor(V__ / .0114)) % 2; C = np.where(((bx < 0) & m)[..., None], np.where(ck[..., None] > 0, hx("16121e"), hx("f4eefa")) * (1 + .10 * tw)[..., None], C); st = (np.abs(bx) < .0045) & (np.sin((X + Y * 1.0) * 700) > .2) & m; C = np.where(st[..., None], hx("9cff2a"), C); Hj = np.where((bx < 0) & m, Hj + .0016, Hj)          # checkerboard knee patch
    A = np.where(je[..., None], C, A); H = np.where(je, Hj, H); R = np.where(je, .74, R)
    gl = tg == T["glove"]; t = s2 - np.linalg.norm(wr - el); C = mix(np.broadcast_to(hx("1a1820"), A.shape), hx("443c52"), .6 * ss(.1, .9, noise(P, 40))); C = mix(C, hx("7c7088"), .4 * ss(.55, .8, noise(P, 90, 3))); st = np.maximum(ss(.0014, .0007, np.abs(t + .012)), ss(.0014, .0007, np.abs(t - .098))) * (np.sin(np.arctan2(p2 @ e1, p2 @ o) * 40) > -.2); C = mix(C, hx("ff4aa8"), st); A = np.where(gl[..., None], C, A); H = np.where(gl, .0005 * noise(P, 160) - .0012 * ss(.004, .001, np.abs((t % .024) - .012)) * (t < .02), H); R = np.where(gl, .36, R)
    A = A * (.50 + .50 * ss(.05, .85, ao))[..., None]; save("body_albedo", A); save("body_normal", normal_from(H, P, mask) * .5 + .5, N // 2); save("body_orm", np.stack([.35 + .65 * ao, R, np.zeros_like(R)], -1), N // 2)


def cloth():
    N = int(2048 * SC); vv, uu = np.meshgrid(1 - (np.arange(N) + .5) / N, (np.arange(N) + .5) / N, indexing="ij"); A = np.ones((N, N, 3)) * .5; H = np.zeros((N, N)); R = np.ones((N, N)) * .5; M = np.zeros((N, N)); PX = np.stack([uu, vv, vv * 0], -1); n1 = nd.gaussian_filter(rng.normal(size=(N, N)), 14 * SC, mode="wrap"); n1 /= n1.std(); n2 = nd.gaussian_filter(rng.normal(size=(N, N)), 1.2, mode="wrap"); n2 /= n2.std(); flat = lambda c: np.broadcast_to(hx(c), A.shape)
    def put(k, c, h, r, m, sz=(.2, .2), rect=None):
        x0, x1, y0, y1 = rect or RECT[k]; e = .002; w = (uu >= x0 - e) & (uu < x1 + e) & (vv >= y0 - e) & (vv < y1 + e); u, v = (uu - x0) / (x1 - x0), (vv - y0) / (y1 - y0); f = lambda q: q(u, v) if callable(q) else q
        A[w] = np.broadcast_to(f(c), A.shape)[w]; H[w] = np.broadcast_to(f(h), H.shape)[w]; R[w] = np.broadcast_to(f(r), H.shape)[w]; M[w] = np.broadcast_to(f(m), H.shape)[w]; PX[w] = np.stack([u * sz[0], v * sz[1], u * 0], -1)[w]
    hv = {}
    def vest(u, v):
        X, Z = -(u - .5) * 1.07, VEST_Z[0] + v * (VEST_Z[1] - VEST_Z[0]); Z0 = Z - .6 * .10; tw = np.sin((X + Z) * 2400); C = mix(flat("e0187c"), hx("ff62b0"), .45 * ss(0, 1.8, n1)); C = mix(C, hx("8c0a50"), .5 * ss(0, 1.8, -n1)); C = C * (1 + .03 * tw + .04 * n2)[..., None]; h = .00005 * tw + .0004 * n1; hh = np.zeros_like(u)
        def patch(cx, cz, w, ht, bg, edge="fff0fa", ang=0.):
            nonlocal C, h; a, b = X - cx, Z0 - cz; a, b = a * math.cos(ang) + b * math.sin(ang), -a * math.sin(ang) + b * math.cos(ang); bx = np.maximum(np.abs(a) - w, np.abs(b) - ht); C = np.where((bx < 0)[..., None], hx(bg) * (1 + .06 * tw)[..., None], C); st = (np.abs(bx + .002) < .0012) & (np.sin((a + b) * 1500) > -.2); C = np.where(st[..., None], hx(edge), C); h = np.where(bx < 0, h + .0016, h); return a, b, bx < 0
        # back: rocker, star, rocker
        a, b, m = patch(0, 1.162, .118, .0175, "14101c", "9cff2a"); t = onto(text("PATRICK", 330, 1700, 380), a, b, .215, .048); C = mix(C, hx("9cff2a"), t * m)
        a, b = X, Z0 - 1.088; f = starf(a / .060, b / .060); C = mix(C, hx("14101c"), ss(.10, .06, f)); C = mix(C, hx("a83a9c"), ss(.0, -.05, f)); h = np.where(f < .08, h + .0016, h); st = (np.abs(f - .075) < .012) & (np.sin(np.arctan2(a, b) * 90) > -.2); C = np.where(st[..., None], hx("9cff2a"), C)
        for e in (-1, 1): q = np.hypot(a - e * .0135, b - .004); C = mix(C, hx("ffffff"), ss(.0115, .0105, q)); C = mix(C, hx("10101c"), np.maximum(ss(.0022, .0014, np.abs((a - e * .0135) - (b - .004))) , ss(.0022, .0014, np.abs((a - e * .0135) + (b - .004)))) * (q < .0085))
        C = mix(C, hx("14101c"), ss(.0024, .0014, np.abs(b + .019 - .010 * np.cos(a * 90) * 0 + (a / .02) ** 2 * -.004)) * (np.abs(a) < .019)); C = mix(C, hx("ff5a8c"), ss(.0070, .0060, np.hypot((a - .006) * 1.1, b + .0255)) * (b < -.0185))
        a, b, m = patch(0, 1.018, .100, .0150, "14101c", "30e0ff"); t = onto(text("GAY SHOW", 300, 1800, 380), a, b, .190, .040); C = mix(C, hx("30e0ff"), t * m)
        # front: X runs to +-.535 at the opening; his left = negative X
        a, b, m = patch(-.395, 1.105, .026, .026, "ffe24a", "14101c", .15); q = np.hypot(a, b); C = mix(C, hx("14101c"), m * np.maximum(ss(.0022, .0012, np.abs(q - .019)), np.maximum(ss(.0035, .0025, np.hypot(np.abs(a) - .0065, b - .005)), ss(.0020, .0012, np.abs(q - .011)) * (b < -.002))))
        a, b, m = patch(-.400, 1.030, .034, .018, "5a1ea0", "ffe24a", -.10); C = mix(C, hx("ffe24a"), onto(text("LOUD", 320, 1200, 380), a, b, .062, .0196) * m)
        a, b, m = patch(.400, 1.100, .036, .017, "14101c", "ffffff", .08); C = mix(C, hx("ffffff"), onto(text("I ♥ JEFF", 260, 1400, 380, "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") if os.path.exists("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") else text("JEFF", 300, 1100, 380), a, b, .066, .018) * m)
        a, b, m = patch(.392, 1.030, .022, .024, "30e0ff", "14101c", -.18); zz = np.abs(a + .35 * b - .006 * np.sign(b)) ; C = mix(C, hx("ffe24a"), ss(.0065, .0055, zz + np.abs(b) * .18) * m * (np.abs(b) < .020))
        for zc in (.972,): q = np.abs(Z0 - zc); C = mix(C, hx("ffe24a"), ss(.0012, .0007, q) * (np.sin(X * 900) > -.3))
        hh = h; hv["h"] = hh; return C
    put("vest", vest, lambda u, v: hv["h"], .62, 0, (1.07, .46))
    def boot(u, v):
        sc = ss(1.6, 2.2, np.abs(n1) + .4 * n2); C = mix(flat("1a1820"), hx("3c3848"), .5 * ss(0, 2, n1)); C = mix(C, hx("6c6478"), .45 * sc); toe = ss(.285, .275, v); C = mix(C, hx("c4c8d4"), toe); C = mix(C, hx("787c8c"), .6 * toe * ss(.4, 1.8, n1)); ln = np.maximum(ss(.0035, .002, np.abs(v - .30)), np.maximum(ss(.0035, .002, np.abs(v - .315)), ss(.0035, .002, np.abs(v - .955)))); ln = np.maximum(ln, ss(.0045, .003, np.abs(np.abs(u - .5) - .09)) * (v > .33)); C = mix(C, hx("ff4aa8"), ln * (np.sin((u + v) * 700) > -.35)); return C
    put("boot", boot, lambda u, v: .0003 * n1 + .0001 * n2 + .0016 * ss(.29, .27, v), lambda u, v: .24 + .10 * ss(0, 2, n1), lambda u, v: ss(.285, .275, v), (.45, .60))
    put("sole", lambda u, v: mix(mix(flat("f4f2fa"), hx("14101c"), ((v > .40) & (v < .54)) * 1.0), hx("8a8478"), .55 * ss(.2, 1.8, n1) + .3 * ss(1, 2, n2)), lambda u, v: .0016 * (np.sin(u * 2 * math.pi * 34) > 0) * ((v < .30) | (v > .58)), .60, 0, (.8, .08))
    put("leather", lambda u, v: mix(mix(flat("17151c"), hx("403a4c"), .6 * ss(.2, 1.8, n1)), hx("ff4aa8"), np.maximum(ss(.025, .012, np.abs(v - .40)), ss(.025, .012, np.abs(v - .60))) * (np.sin(u * 420) > -.2) * .9), lambda u, v: .0002 * n2 + .0004 * n1, .34, 0, (.9, .04)); put("metal", lambda u, v: mix(mix(flat("c8ccd8"), hx("ffffff"), .5 * ss(0, 1.5, n1)), hx("6c7084"), .5 * ss(.2, 1.6, -n1)), 0, .16, 1)
    put("pink", lambda u, v: mix(flat("ff2492"), hx("ff8cca"), .5 * ss(0, 1.8, n1)), lambda u, v: .0003 * n1, .28, 0); put("lace", lambda u, v: mix(flat("fbf8ff"), hx("9cff2a"), 1.0 * (np.sin((u + v) * 60) > .75)), 0, .8, 0); put("gem", lambda u, v: mix(mix(flat("20d8ff"), hx("b0fff8"), ss(.2, 1.6, n1)), hx("0868c0"), .6 * ss(.2, 1.6, -n1)), 0, .06, .1)
    dl, il = cells(np.stack([uu * 46 + .35 * n1, vv * 46 + .35 * nd.shift(n1, (0, 40), mode="wrap"), uu * 0], -1), 1., 9); put("rag", lambda u, v: mix(mix(mix(flat("ff8a1e"), hx("ffc24a"), .6 * ss(0, 1.6, n1)), hx("c04a08"), ss(.34, .28, dl)), hx("1c0c10"), ss(.12, .07, np.abs(dl - .36)) * (np.sin(il * 40 + np.arctan2(np.sin(uu * 300), np.sin(vv * 300)) * 2) > -.55)), lambda u, v: .0002 * n2, .7, 0, (.12, .19)); put("plaster", lambda u, v: mix(mix(flat("f0b890"), hx("fff4e8"), ss(.26, .24, np.abs(u - .5)) * ss(.42, .38, np.abs(v - .5))), hx("a86c48"), .6 * (np.hypot((u * 22) % 1 - .5, (v * 7) % 1 - .5) < .16) * (np.abs(u - .5) > .28)), 0, .7, 0)
    ln = nd.gaussian_filter1d(rng.normal(size=N), 1.6 * SC); ln /= ln.std(); S = np.broadcast_to(ln, (N, N))
    def hair(u, v): k = np.floor(u * 4); t = np.clip(v + .05 * S, 0, 1); C = mix(flat("0f5a18"), hx("4cd41c"), ss(.0, .28, t)); C = mix(C, hx("a4ff2c"), ss(.25, .60, t)); C = mix(C, hx("f8ff6a"), ss(.66, .98, t) * (.6 + .4 * (k % 2))); C = mix(C, hx("f0ffb0"), .35 * ss(.6, 1.8, S)); return mix(C, hx("1c8a18"), .55 * ss(.5, 1.8, -S))
    put("hair", hair, lambda u, v: .0005 * S, .46, 0, (.2, .1), CARD["hair"]); put("tape", lambda u, v: mix(mix(flat("d0cce0"), hx("ffffff"), .6 * ss(0, 1.5, n1)), hx("a8c890"), .5 * ss(.25, .1, np.abs(u - .5))), lambda u, v: .0004 * n1, .22, 0, (.11, .022), CARD["tape"])
    save("cloth_albedo", A); save("cloth_normal", normal_from(H, PX, np.ones((N, N), bool)) * .5 + .5, N // 2); save("cloth_orm", np.stack([np.ones((N, N)), R, M], -1), N // 2)


if __name__ == "__main__":
    for k in (sys.argv[4] if len(sys.argv) > 4 else "body,head,cloth").split(","): globals()[k]()

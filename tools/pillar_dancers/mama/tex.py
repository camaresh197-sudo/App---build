"""Stage 2 - paints every texture from geometry.  python3 tex.py g.npz OUTDIR [scale]
Each atlas texel knows its rest position on the body ("orig" metres), so makeup, prints, stitching and tattoos are painted in body space
and cross UV seams cleanly. Height -> tangent normal. Outputs {head,body,acc}_{albedo,normal,orm}.png, acc_emit.png, lash.png"""
import sys, os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as nd
D = dict(np.load(sys.argv[1])); OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True); SC = float(sys.argv[3]) if len(sys.argv) > 3 else 1
TAGS = [str(x) for x in D["TAGS"]]; T = {n: i for i, n in enumerate(TAGS)}
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
hx = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
g2 = lambda x, s: np.exp(-(x / s) ** 2)
rng = np.random.default_rng(3)
VOL = [nd.zoom(rng.normal(size=(24, 24, 24)), 1)] ; VOL = VOL[0]
def noise(P, f, o=0):
    """smooth 3D noise, about -1..1, f = cells per metre"""
    return nd.map_coordinates(VOL, [(P[..., i] * f + 7.3 * i + o) % 24 for i in range(3)], order=1, mode="grid-wrap") * .8
def fbm(P, f): return noise(P, f) * .55 + noise(P, f * 2.1, 3) * .3 + noise(P, f * 4.3, 9) * .15


def raster(uv, vals, tag, size):
    N = size; buf = [np.zeros((N, N, v.shape[2] if v.ndim == 3 else 1), np.float32) for v in vals]; tg = -np.ones((N, N), int)
    for k in range(len(uv)):
        p = np.stack([uv[k, :, 0] * N - .5, (1 - uv[k, :, 1]) * N - .5], 1); lo = np.floor(p.min(0)).astype(int); hi = np.ceil(p.max(0)).astype(int) + 1
        lo = np.maximum(lo, 0); hi = np.minimum(hi, N)
        if (hi <= lo).any(): continue
        a, b, c = p; det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9: continue
        X, Y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1])); w1 = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / det; w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / det; w0 = 1 - w1 - w2
        m = (w0 > -.02) & (w1 > -.02) & (w2 > -.02)
        if not m.any(): continue
        y, x = Y[m], X[m]; W = np.stack([w0[m], w1[m], w2[m]], 1); tg[y, x] = tag[k]
        for B, v in zip(buf, vals): vv = v[k] if v.ndim == 3 else v[k][:, None]; B[y, x] = W @ vv
    return buf, tg


def fill(img, mask):
    i = nd.distance_transform_edt(~mask, return_distances=False, return_indices=True); return img[tuple(i)]


def normal_from(h, P, mask, strength=1.0):
    """h in metres, P = position map -> tangent-space normal (OpenGL)"""
    dPx = np.linalg.norm(np.gradient(P, axis=1), axis=2); dPy = np.linalg.norm(np.gradient(P, axis=0), axis=2)
    good = nd.binary_erosion(mask, iterations=2); med = np.median(dPx[good]); dPx = np.clip(dPx, med * .3, med * 4); dPy = np.clip(dPy, med * .3, med * 4)
    gx = np.gradient(h, axis=1) / dPx * strength; gy = np.gradient(h, axis=0) / dPy * strength; gx[~good] = 0; gy[~good] = 0
    n = np.stack([-gx, gy, np.ones_like(h)], -1); return n / np.linalg.norm(n, axis=2, keepdims=True)


METAL = .30        # the stage has no reflection probe: full metal renders black in the compatibility renderer
def save(name, img, size=None):
    if name.endswith("_orm"): img = img * [1, 1, METAL]
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))
    if size and im.size[0] != size: im = im.resize((size, size), Image.BOX if name.endswith("orm") else Image.LANCZOS)
    im.save(os.path.join(OUT, name + ".png"), optimize=True)
def mix(a, b, w): w = np.clip(np.asarray(w), 0, 1)[..., None]; return a * (1 - w) + b * w


# ------------------------------------------------------------------ hand-lettered stamps
GLY = {   # brush strokes on a 0..1 x-height grid
    "D": (1.05, [[(.28, 1.55), (.22, .9), (.12, .05), (.3, -.02), (.75, .1), (1.0, .7), (.85, 1.35), (.4, 1.62), (-.05, 1.42), (-.1, 1.15), (.08, 1.05)]]),
    "a": (.78, [[(.62, .82), (.3, .98), (.03, .5), (.18, .03), (.5, .3), (.64, .9)], [(.64, .95), (.58, .3), (.68, .02), (.92, .3)]]),
    "d": (.80, [[(.62, .82), (.3, .98), (.03, .5), (.18, .03), (.5, .3), (.64, .8)], [(.82, 1.72), (.66, .9), (.58, .3), (.70, .02), (.94, .3)]]),
    "y": (.95, [[(.05, .9), (.02, .3), (.25, .02), (.52, .35), (.62, .95)], [(.62, .95), (.52, .1), (.35, -.6), (.02, -.82), (-.1, -.5), (.4, -.12), (1.25, .28), (1.7, .05)]]),
    "J": (.75, [[(-.02, 1.35), (.2, 1.6), (.75, 1.52), (.95, 1.62)], [(.6, 1.52), (.55, .6), (.38, -.25), (.02, -.45), (-.18, -.1), (.1, .15), (.7, .25)]]),
    "u": (.82, [[(.05, .92), (.02, .3), (.22, .02), (.5, .3), (.62, .95)], [(.62, .95), (.56, .3), (.68, .02), (.94, .3)]]),
    "i": (.45, [[(.12, .92), (.06, .3), (.18, .02), (.45, .3)], [(.18, 1.32), (.20, 1.36)]]),
    "c": (.70, [[(.60, .78), (.42, .98), (.08, .7), (.06, .2), (.32, .0), (.74, .3)]]),
}
def cr(pts, n=60):
    q = [2 * np.array(pts[0]) - pts[1]] + [np.array(p, float) for p in pts] + [2 * np.array(pts[-1]) - pts[-2]]; o = []
    for t in np.linspace(0, len(pts) - 1, n):
        i = min(int(t), len(pts) - 2); u = t - i; a, b, c, d = q[i:i + 4]; o.append(.5 * ((2 * b) + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return np.array(o)
def script(dr, word, x, y, s, w, slant=.22):
    for ch in word:
        adv, st = GLY[ch]
        for k in st:
            c = cr(k, 90); X = x + (c[:, 0] + slant * c[:, 1]) * s; Y = y - c[:, 1] * s; dx, dy = np.gradient(X), np.gradient(Y); dn = np.abs(dy) / np.maximum(np.hypot(dx, dy), 1e-6)
            for a, b, e in zip(X, Y, dn): r = w * (.45 + .75 * e); dr.ellipse((a - r, b - r, a + r, b + r), fill=255)
        x += adv * s
    return x
def stamp(w, h): im = Image.new("L", (w, h), 0); return im, ImageDraw.Draw(im)
def stroke(dr, pts, w0, w1=None, n=80, sym=None):
    c = cr(pts, n); W = np.linspace(w0, w0 if w1 is None else w1, n)
    for (a, b), r in zip(c, W):
        dr.ellipse((a - r, b - r, a + r, b + r), fill=255)
        if sym is not None: dr.ellipse((2 * sym - a - r, b - r, 2 * sym - a + r, b + r), fill=255)
def sample(im, u, v):
    """u,v 0..1 (v up); 0 outside"""
    A = np.asarray(im, np.float32) / 255; H, W = A.shape; r = nd.map_coordinates(A, [(1 - v) * (H - 1), u * (W - 1)], order=1, mode="constant"); return r
# lower-back butterfly + Daddy
tat, dr = stamp(1200, 620); cx = 600
for pts, a, b in (([(cx, 250), (cx + 70, 120), (cx + 210, 40), (cx + 330, 70), (cx + 320, 170), (cx + 210, 230), (cx + 60, 270)], 11, 5), ([(cx + 40, 230), (cx + 130, 150), (cx + 240, 110), (cx + 270, 150), (cx + 190, 195), (cx + 60, 245)], 7, 3),
                  ([(cx, 270), (cx + 90, 285), (cx + 190, 260), (cx + 230, 300), (cx + 150, 345), (cx + 20, 300)], 9, 4),
                  ([(cx + 230, 290), (cx + 340, 240), (cx + 450, 260), (cx + 560, 180), (cx + 590, 120)], 12, 1), ([(cx + 330, 250), (cx + 440, 200), (cx + 470, 130), (cx + 430, 100), (cx + 400, 140)], 8, 2),
                  ([(cx + 400, 255), (cx + 490, 290), (cx + 570, 270), (cx + 580, 235)], 8, 2), ([(cx + 300, 300), (cx + 400, 340), (cx + 480, 330), (cx + 500, 300)], 7, 2), ([(cx, 240), (cx + 20, 130), (cx + 60, 70), (cx + 85, 75)], 5, 2)): stroke(dr, pts, a, b, sym=cx)
dr.ellipse((cx - 13, 130, cx + 13, 320), fill=255); script(dr, "Daddy", 385, 530, 100, 9.5)
tatc = Image.new("L", tat.size, 0); dc = ImageDraw.Draw(tatc)                                 # pink fill in the wings
for s_ in (1, -1): dc.polygon([tuple((cx + s_ * (a - cx), b)) for a, b in cr([(cx, 250), (cx + 70, 120), (cx + 210, 40), (cx + 330, 70), (cx + 320, 170), (cx + 210, 230), (cx + 60, 270), (cx, 270)], 80)], fill=255)
tatc = tatc.filter(ImageFilter.GaussianBlur(10))
ju, dr = stamp(1100, 520); e_ = script(dr, "Juicy", 200, 300, 165, 24); stroke(dr, [(330, 455), (560, 425), (800, 440), (930, 400)], 5, 12)
jul = ju.filter(ImageFilter.MaxFilter(17)).filter(ImageFilter.GaussianBlur(2))


def skin_base(P, face=False):
    """spray tan: patchy orange-brown with redder joints"""
    a = np.broadcast_to(hx("c98058"), P.shape).copy(); n = fbm(P, 22); m = fbm(P + 3, 70)
    a = mix(a, hx("b5683f"), .32 * ss(.05, .7, n)); a = mix(a, hx("dc9a74"), .30 * ss(.05, .7, -n)); a *= (1 + .035 * m)[..., None]
    f = noise(P, 900); a = mix(a, hx("8a4a2c"), (.16 if face else .35) * ss(1.35, 1.75, f) * ss(-.2, .4, noise(P, 9)))              # freckles
    return a, .00006 * noise(P, 1500) + .00004 * noise(P, 3100, 5)


def body():
    N = int(2048 * SC); m = D["Skin_mat"] == 0
    (P, no, ao), tg = raster(D["Skin_uv"][m], [D["Skin_o"][m], D["Skin_n"][m], D["Skin_ao"][m]], D["Skin_tag"][m], N); mask = tg >= 0; ao = ao[..., 0]
    P = fill(P, mask); x, y, z = [P[..., i].astype(float) for i in range(3)]; ax = np.abs(x)
    A, H = skin_base(P); R = .50 + .07 * noise(P, 60); M = np.zeros_like(R)
    A = mix(A, hx("b0523c"), .35 * ss(.05, .0, np.abs(z - .52)) * (y < -.02) * (ax < .22))                                     # knees
    nv = D["navel"]; d = np.sqrt((x - nv[0]) ** 2 + (z - nv[2]) ** 2); front = ss(-.06, -.12, y) * (ax < .22)
    A = mix(A, hx("9c4f36"), .55 * g2(d, .012) * front); A = mix(A, hx("8c4a30"), .38 * g2(x, .0035) * front * ss(1.17, 1.12, z) * ss(.86, .92, z))      # navel, linea nigra
    th = np.arctan2(x, -(y + .02)); w = th + .06 * noise(P, 26) + .02 * noise(P, 80)                                             # stretch marks
    st = ss(.75, .97, np.sin(w * 46)) * ss(.25, .55, ax / .17) * ss(1.09, 1.02, z) * ss(.90, .95, z) * ss(-.02, -.08, y) * ss(-.3, .5, noise(P, 34)); A = mix(A, hx("e8aa92"), .62 * st); H -= .00035 * st
    belly_red = g2((z - 1.02), .10) * front; A = mix(A, hx("d08064"), .25 * belly_red)
    # bikini tan lines from the last beach day
    sx = ax - (.085 + .42 * (1.47 - z) * 0); strap = ss(.0085, .0065, np.abs(ax - .092 - .10 * (z - 1.36))) * (z > 1.33) * (z < 1.50) * (y > -.16); A = mix(A, hx("ecb998"), .55 * strap)
    # chest blush + shoulder shine
    A = mix(A, hx("c8603f"), .22 * g2(z - 1.38, .05) * (y < -.05) * (ax < .16)); R -= .10 * g2(z - 1.42, .05)
    # tattoos: lower back, heart with banner on the left arm, barbed wire on the right arm, tally of kids on the left thigh
    bk = ss(.02, .04, y) * (ax < .16); u = .5 - x / .235; v = (z - 1.036) / .122
    t = sample(tat, u, v) * bk; tc = sample(tatc, u, v) * bk; A = mix(A, hx("d8508c"), .50 * tc); A = mix(A, hx("1c2030"), .88 * t)
    for s_, (sh, el, wr) in zip((1, -1), D["arm"]):
        d_ = el - sh; L = np.linalg.norm(d_); d_ /= L; r = P - sh; s = r @ d_; up = np.array([0, 0, 1.0]); a = np.cross(up, d_); a /= np.linalg.norm(a); b = np.cross(d_, a); an = np.arctan2(r @ a, r @ b); near = (np.sign(x) == s_) & (s > .06) & (s < L * .85) & (np.linalg.norm(r - s[..., None] * d_, axis=-1) < .075)
        if s_ < 0:
            c0 = .15; w_ = np.minimum(np.abs(s - c0 - .0045 * np.sin(an * 9)), np.abs(s - c0 + .0045 * np.sin(an * 9))); t = ss(.0021, .0013, w_)
            k = (an / (2 * math.pi) * 9) % 1 - .5; t = np.maximum(t, ss(.0018, .0010, np.minimum(np.abs((s - c0) - k * .10), np.abs((s - c0) + k * .10))) * (np.abs(s - c0) < .013) * (np.abs(k) < .13)); A = mix(A, hx("20242e"), .85 * t * near)
        else:
            q = (an - .35 + math.pi) % (2 * math.pi) - math.pi; hx_, hy = q * .046 / .021, -(s - .135) / .021; f = (hx_ ** 2 + hy ** 2 - 1) ** 3 - hx_ ** 2 * hy ** 3; ins = (np.abs(hx_) < 1.4) & (np.abs(hy) < 1.5); t = ss(.06, -.06, f) * ins * near
            A = mix(A, hx("c01830"), .85 * t); A = mix(A, hx("20141c"), .9 * near * ins * ss(.35, .05, np.abs(f)) * (np.abs(f) < .35)); bn = near * (np.abs(hx_) < 1.45) * ss(.30, .26, np.abs(hy - .02 - .12 * np.sin(hx_ * 2))); A = mix(A, hx("f0dcb8"), .92 * bn)
            t_, dt = stamp(500, 110); dt.text((250, 55), "BABY #6", font=ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Black.otf", 92), fill=255, anchor="mm"); A = mix(A, hx("20141c"), sample(t_, .5 + hx_ / 2.7, .5 + (hy - .02 - .12 * np.sin(hx_ * 2)) / .50) * bn)
    # ---- bandeau: neon ribbed tube with shirring in the middle and a contrast band
    b_ = tg == T["bra"]; b_ = fill(b_, mask); top = 1.352 - .020 * np.exp(-(x / .028) ** 2) * (y < 0) + (lambda k: .012 * np.exp(-((ax - .075) / .045) ** 2) * k - .010 * (1 - k))(ss(-.012, -.055, y)); bot = 1.168 + .057 * ss(-.075, .045, y); dt_, db = top - z, z - bot
    ang = np.arctan2(x, -(y + .03)); rib = np.sin(ang * 150); sh_ = g2(x, .022) * (y < 0); fold = np.sin(z * 520 + 2 * noise(P, 50)) * sh_ + .7 * noise(P * [1, 1, .25], 60) * (1 - sh_)
    C = np.broadcast_to(hx("43e02c"), P.shape) * (1 + .05 * rib + .10 * fold)[..., None]; C = mix(C, hx("b9ff5a"), .35 * ss(.2, 1, fold)); bandm = np.maximum(ss(.0125, .0115, dt_), ss(.0125, .0115, db)); C = mix(C, hx("1fa81e"), .75 * bandm); stch = (np.sin(ang * 260) > -.2) * np.maximum(g2(dt_ - .0145, .0010), g2(db - .0145, .0010)); C = mix(C, hx("eaffc8"), .9 * stch)
    A = np.where(b_[..., None], C, A); H = np.where(b_, .00022 * rib * (1 - bandm) + .0011 * fold * (1 - bandm) + .0009 * bandm + .0003 * stch, H); R = np.where(b_, .62, R)
    # ---- velour shorts
    s_ = fill(tg == T["shorts"], mask); wl = .985 + .045 * ss(-.10, .06, y) - .055 * ss(-.05, -.16, y); hl = .762 - .022 * ss(.0, .09, y) + .022 * ss(.12, .24, ax); dw, dh = wl - z, z - hl
    nap = noise(P * [1, 1, .5], 240) * .5 + noise(P, 700) * .5; soft = fbm(P + 1, 26); C = np.broadcast_to(hx("f0207c"), P.shape) * (1 + .06 * nap + .13 * soft)[..., None]; C = mix(C, hx("ff7ab8"), .30 * ss(.15, .8, soft))
    side = g2(np.abs(y - .012) , .0) if 0 else ss(.0175, .0165, np.abs(y - .012)) * (ax > .13); pipe = np.maximum(ss(.0055, .0045, np.abs(np.abs(y - .012) - .0115)) * (ax > .13), 0); C = mix(C, hx("ffffff"), .95 * pipe)
    seam = g2(x, .0016) * (np.abs(y) > .03); C = mix(C, hx("8a0c48"), .7 * seam); HS = .00022 * nap + .0009 * soft - .0014 * seam + .0007 * pipe
    cuffm = ss(.0165, .0155, dh); C = mix(C, hx("c8146a"), .6 * cuffm); HS += .0010 * cuffm + .0004 * cuffm * np.sin(np.arctan2(y, ax - .10) * 90)
    fly = g2(np.abs(x - .012), .0011) * (y < -.05) * (z > .84); C = mix(C, hx("8a0c48"), .5 * fly); HS -= .0006 * fly
    RS, MS = .78 - .08 * soft, np.zeros_like(R)
    bt = ss(.04, .055, y) * (ax < .20); u = .5 - x / .262; v = (z - .845) / .124; L_ = sample(jul, u, v) * bt; J = sample(ju, u, v) * bt; C = mix(C, hx("7c0a44"), .92 * L_); gl = rng.random((N, N)); C = mix(C, mix(np.broadcast_to(hx("f4f0ff"), P.shape), hx("ffd0f0"), ss(.6, .9, gl)), J); C = np.clip(C, 0, 1.0); HS += .0009 * L_ + .0009 * J; RS = RS * (1 - J) + J * (.22 + .3 * gl); MS = np.maximum(MS, .55 * J)
    # studded belt
    dw = dw / np.clip(np.sqrt(np.clip(1 - nd.gaussian_filter(fill(no, mask)[..., 2], 2) ** 2, 0, 1)), .45, 1)
    be = ss(.0275, .0265, dw) * ss(.0015, .0025, dw); aa = np.arctan2(x, -(y - .02)); q_ = s_ & mask & (np.abs(dw - .0145) < .0012); o_ = np.argsort(aa[q_]); bn_ = np.linspace(-math.pi, math.pi, 181); ix = np.digitize(aa[q_], bn_)
    pt = np.array([[x[q_][ix == i].mean(), y[q_][ix == i].mean(), z[q_][ix == i].mean()] if (ix == i).any() else [np.nan] * 3 for i in range(1, 181)]); ok = ~np.isnan(pt[:, 0]); bc_ = .5 * (bn_[1:] + bn_[:-1]); pt = np.stack([np.interp(bc_, bc_[ok], pt[ok, j]) for j in range(3)], 1); pt = np.stack([nd.gaussian_filter1d(pt[:, j], 2, mode="wrap") for j in range(3)], 1)
    al = np.interp(aa, bc_, np.r_[0, np.cumsum(np.linalg.norm(np.diff(pt, axis=0), axis=1))]); per = al.max(); ns = round(per / .0165); sq = np.hypot(((al / per * ns) % 1 - .5) * .0165, dw - .0145); stud = ss(.0058, .0050, sq) * be; eg = be * np.maximum(g2(dw - .004, .0008), g2(dw - .025, .0008)) * (np.sin(aa * 330) > -.2)
    C = mix(C, hx("3a1030"), be); C = mix(C, hx("ff9fd0"), eg); C = mix(C, hx("f2f2fa"), stud); HS = HS * (1 - be) + be * .0012 + .0024 * np.sqrt(np.clip(1 - (sq / .0058) ** 2, 0, 1)) * stud; RS = RS * (1 - be) + be * (.38 * (1 - stud) + .16 * stud); MS = MS * (1 - be) + stud
    bk_ = (np.abs(x) < .021) * (y < 0) * be; fr = bk_ * np.maximum(np.abs(x) > .0155, np.abs(dw - .0145) > .0085); C = mix(C, hx("ffd24a"), fr); C = mix(C, hx("3a1030"), bk_ * (1 - fr)); MS = np.where(bk_ > 0, fr, MS); HS = HS + .0015 * fr
    A = np.where(s_[..., None], C, A); H = np.where(s_, HS, H); R = np.where(s_, RS, R); M = np.where(s_, MS, M)
    ao = fill(ao, mask); A = A * (.62 + .38 * ss(.05, .85, ao))[..., None]; A = mix(A, A * hx("ff9a80"), .25 * ss(.8, .3, ao) * (~(b_ | s_)))
    save("body_albedo", A); save("body_normal", normal_from(H, P, mask) * .5 + .5, N // 2); save("body_orm", np.stack([.35 + .65 * ao, R, M], -1), N // 2)


def human(A, H, R, P, x, y, z, no):
    """her face as skin instead of vinyl: blotchy blood colour, pores, creases, and shine only where a face is oily"""
    ax = np.abs(x); f = ss(-.03, -.085, y) * ss(1.545, 1.572, z); G = lambda cx, cz, sx, sz: np.exp(-((ax - cx) / sx) ** 2 - ((z - cz) / sz) ** 2) * f
    nose, wing, cheek, chin, fore = G(0, 1.622, .013, .012), G(.013, 1.614, .006, .007), G(.045, 1.618, .020, .018), G(0, 1.556, .016, .010), G(0, 1.695, .045, .018)
    blot = fbm(P, 95); mott = fbm(P + 5, 260); veins = ss(.80, 1.25, 1 - np.abs(noise(P, 330, 4)) * 3) * ss(.0, .6, noise(P, 60, 8))
    A = mix(A, hx("a8452f"), np.clip(.24 * nose + .34 * wing + .20 * cheek + .20 * chin, 0, .5) * (.75 + .5 * ss(-.5, .6, blot)))                    # blood under the thin skin
    A = mix(A, hx("c99a62"), .22 * fore); A = mix(A, hx("7d5a4c"), .20 * G(0, 1.588, .020, .006)); A = mix(A, hx("6f4a52"), .30 * G(.026, 1.633, .013, .0045))    # sallow forehead, upper lip, tired eyes
    A = A * (1 + .070 * blot + .055 * mott)[..., None]; A = mix(A, hx("b03a30"), .30 * veins * np.clip(cheek + wing, 0, 1))
    for cx, cz, r in ((.041, 1.592, .0016), (-.050, 1.603, .0012), (-.012, 1.553, .0017), (.018, 1.690, .0014), (-.031, 1.698, .0011)):              # spots she picked at
        d = np.sqrt((x - cx) ** 2 + (z - cz) ** 2); A = mix(A, hx("a5322a"), .55 * g2(d, r * 1.5) * f); H = H + .00030 * g2(d, r) * f
    # pores: small pits, biggest on nose and inner cheeks; between them the fine criss-cross of skin
    size = np.clip(.45 + .75 * nose + .6 * wing + .55 * G(.030, 1.622, .016, .014) + .25 * fore + .3 * chin, 0, 1.2); pit = ss(.30, .95, noise(P, 640, 2)) + .6 * ss(.4, 1.0, noise(P + .01, 980, 6))
    H = H - .000125 * pit * size * f - .000045 * np.abs(noise(P * [1, 1, 1.6], 760, 11)) * f; A = A * (1 - .055 * pit * size * f)[..., None]
    # creases: forehead, between the brows, crow's feet, under the eye, nose to mouth
    wob = .0016 * noise(P, 45, 3); cr_ = np.zeros_like(x)
    for zz, k in ((1.6880, .26), (1.6965, .34)): cr_ += k * g2(z - zz - wob - 2.2 * x * x, .0012) * ss(.040, .024, ax) * (.55 + .45 * ss(-.4, .4, noise(P, 70, 5)))
    dx, dz = ax - .0465, z - 1.6455
    for a in (-.42, -.05, .34): cr_ += .38 * g2(dz - a * dx + .3 * wob, .0007) * ss(.001, .004, dx) * ss(.017, .009, dx)
    ex = ax - .0295; cr_ += .55 * g2(z - 1.6335 - 14 * ex * ex + .25 * wob, .0008) * ss(.019, .011, np.abs(ex)); cr_ += .22 * g2(z - 1.6290 - 11 * ex * ex + .3 * wob, .0008) * ss(.017, .009, np.abs(ex))
    t = np.clip((1.614 - z) / .034, 0, 1); cr_ += .50 * g2(ax - .0175 - .0135 * t ** .8 + .4 * wob, .0026) * ss(1.616, 1.608, z) * ss(1.577, 1.587, z)
    cr_ = np.clip(cr_, 0, 1.2) * f; H = H - .00034 * cr_; A = mix(A, A * hx("c08070"), .42 * cr_)
    oil = np.clip(.9 * nose + .75 * G(0, 1.692, .026, .013) + .45 * G(.048, 1.627, .013, .006) + .35 * chin, 0, 1); r = .60 - .17 * oil + .05 * blot + .06 * mott + .10 * pit * size
    return A, H, R * (1 - f) + r * f


HL_A, HL_Z = [0, 25, 45, 60, 75, 88, 105, 125, 150, 180], [1.722, 1.719, 1.706, 1.690, 1.655, 1.640, 1.645, 1.600, 1.570, 1.562]
def head():
    N = int(2048 * SC); m = D["Skin_mat"] == 1; uv = np.concatenate([D["Skin_uv"][m], D["Hair_uv"]]); cat = lambda a, b: np.concatenate([D["Skin_" + a][m], b])
    nh = len(D["Hair_uv"]); (P, no, ao, lip, lid), tg = raster(uv, [cat("o", D["Hair_o"]), cat("n", D["Hair_n"]), cat("ao", D["Hair_ao"]), cat("lip", np.zeros((nh, 3))), cat("lid", np.zeros((nh, 3)))], cat("tag", D["Hair_tag"]), N); mask = tg >= 0
    P = fill(P, mask); no = fill(no, mask); ao = fill(ao, mask)[..., 0]; lip = fill(lip, mask)[..., 0]; lid = fill(lid, mask)[..., 0]; tg = fill(tg, mask); x, y, z = [P[..., i].astype(float) for i in range(3)]; ax = np.abs(x)
    vv, uu = np.meshgrid(1 - (np.arange(N) + .5) / N, (np.arange(N) + .5) / N, indexing="ij")
    A, H = skin_base(P, True); R = .52 + .06 * noise(P, 80); M = np.zeros_like(R); ex, ey, ez = D["eye"][0]; fr = y < -.06
    # contour, blush, highlight
    A = mix(A, hx("d8405c"), .42 * np.exp(-((ax - .054) / .017) ** 2 - ((z - 1.608 - .35 * (ax - .054)) / .012) ** 2) * fr); A = mix(A, hx("96502f"), .35 * np.exp(-((z - 1.588 - .55 * (ax - .06)) / .008) ** 2) * ss(.035, .055, ax) * fr)
    A = mix(A, hx("ffd9b8"), .40 * np.exp(-(x / .0045) ** 2) * (z > 1.612) * (z < 1.66) * fr); A = mix(A, hx("ffd9b8"), .35 * np.exp(-((ax - .050) / .012) ** 2 - ((z - 1.625) / .005) ** 2) * fr); R -= .14 * np.exp(-((ax - .050) / .014) ** 2 - ((z - 1.624) / .007) ** 2) * fr
    A = mix(A, hx("b45444"), .30 * np.exp(-(x / .014) ** 2 - ((z - 1.607) / .008) ** 2) * fr); A, H, R = human(A, H, R, P, x, y, z, no)
    # eyeshadow: electric blue, lilac towards the brow, shimmer; winged liner; tired red under-eye
    dx, dz = ax - ex, z - ez; near = fr & (np.abs(dx) < .036) & (tg == T["skin"])
    sh = np.exp(-np.clip(np.abs(dx - .003) / .0235, 0, 9) ** 4) * ss(-.002, .004, dz) * ss(.0205 + .12 * np.clip(dx, 0, 1), .010, dz) * near; A = mix(A, hx("b48cff"), .62 * sh); core = np.maximum(ss(.0008, .0035, lid) * near, sh * ss(.0135, .008, dz)); shim = ss(1.2, 1.9, noise(P, 2600)); A = mix(A, hx("1fa0f0"), .88 * core); A = mix(A, hx("d8f4ff"), .7 * core * shim); R = R * (1 - .5 * core)
    A = mix(A, hx("241418"), .55 * near * np.exp(-((dz + .0086 - 9 * dx * dx) / .0016) ** 2) * ss(.021, .012, np.abs(dx)))      # smudged lower liner
    wl = .0040 + .42 * (dx - .017); wing = near * (dx > .014) * (dx < .031) * ss(.0022, .0014, np.abs(dz - wl) + .0016 * ss(.018, .031, dx)); A = mix(A, hx("08080c"), .95 * wing)
    sock = nd.distance_transform_edt(~((tg == T["socket"]) & mask)); 
    # brows: thin, over-plucked, drawn on
    t = (ax - .0135) / .040; bz = ez + .0195 + .0125 * np.sin(np.clip(t, 0, 1) * 2.25) * 1.0 - .006 * np.clip(t, 0, 1) ** 2; bw = .0024 * (1 - .75 * np.clip(t, 0, 1) ** 2); br = ss(bw + .0006, bw - .0004, np.abs(z - bz)) * (t > 0) * (t < 1) * fr; A = mix(A, hx("3a1c12"), .93 * br); H += .0003 * br
    # lips: dark liner, glossy bubble-gum pink
    L = nd.gaussian_filter(lip, 7 * SC) / D["Skin_lip"].max(); lm = ss(.07, .16, L); ln = lm * ss(.36, .20, L); A = mix(A, hx("f0408e"), .95 * lm); A = mix(A, hx("8a1a40"), .80 * ln); cr_ = noise(P * [1, .4, .15], 900); A = mix(A, hx("ff9cc8"), .30 * lm * ss(.5, .9, L)); A = A * (1 - .16 * lm * ss(.1, .8, -cr_))[..., None]; H += lm * .00026 * cr_; R = R * (1 - lm) + lm * (.27 + .10 * ss(.0, .8, -cr_))
    A = mix(A, hx("2a120c"), .95 * ss(.0014, .0009, np.sqrt((x + .0185) ** 2 + (z - 1.6005) ** 2)) * fr)                          # beauty mark
    # hairline: scalp pulled back tight to the ponytail, baby hairs laid down with gel
    a = np.degrees(np.abs(np.arctan2(x, -(y + .045)))); zl = np.interp(a, HL_A, HL_Z); d = z - zl; pt = np.array([0, .055, 1.752]); q = P - pt; nn = np.stack([np.arctan2(q[..., 0], -q[..., 1]), np.arctan2(q[..., 2], np.hypot(q[..., 0], q[..., 1]))], -1); fan = np.arctan2(q[..., 0], np.where(np.abs(q[..., 2]) > 1e-5, -q[..., 1] * .6 + q[..., 2] * .8, 1e-5)); strand = np.interp((fan * 160) % 512, np.arange(513), np.r_[(s_ := nd.gaussian_filter1d(rng.normal(size=512), 1.0, mode="wrap") * 1.6), s_[0]])
    ear = (ax > .0705) & (((y + .046) / .030) ** 2 + ((z - 1.627) / .037) ** 2 < 1 + .04 * noise(P, 260)); sk = np.isin(tg, [T["skin"], T["scalp"]]); hm = ss(-.0010, .0045, d + .0013 * strand + .0030 * noise(P, 120)) * (~ear) * sk; fuzz = ss(-.009, .002, d + .0022 * strand) * (~ear) * sk * .30
    C = np.broadcast_to(hx("4a2513"), P.shape) * (1 + .30 * strand)[..., None]; C = mix(C, hx("9a5c30"), .35 * ss(.6, 1.6, strand)); A = mix(A, hx("5a3020"), fuzz); A = mix(A, C, hm); H = H * (1 - hm) + hm * .0005 * strand; R = R * (1 - hm) + hm * (.60 - .06 * strand)
    # mouth, sockets, tongue, teeth (one gold)
    for k, c, r_ in (("mouth", "7a2230", .35), ("socket", "c06a5c", .5), ("tongue", "d85a70", .3)): w_ = tg == T[k]; A = np.where(w_[..., None], hx(c) * (1 + .1 * noise(P, 200))[..., None], A); R = np.where(w_, r_, R)
    te = tg == T["teeth"]; tz = z - np.median(z[te & mask]) if te.any() else z; ta = np.arctan2(x, -(y + .105)); gap = g2((ta / .235 + .5) % 1 - .5, .07); C = np.broadcast_to(hx("f4ecd8"), P.shape) * (1 - .35 * gap)[..., None]; up = np.median(z[te & mask]); go = te & (z > up) & (ta / .235 > .5) & (ta / .235 < 1.5); C = np.where(go[..., None], hx("ffc23c") * (1 - .4 * gap)[..., None], C); A = np.where(te[..., None], C, A); R = np.where(te, .18, R); M = np.where(go, 1.0, M)
    ao = np.where(np.isin(tg, [T["teeth"], T["tongue"]]), .9, np.where(tg == T["mouth"], np.maximum(ao, .45), ao))
    # eyes: icy blue-green contacts
    for u0 in (.60, .73):
        X, Y = (uu - u0) / .055 * .0168, (vv - .79) / .055 * .0168; r = np.hypot(X, Y); an = np.arctan2(Y, X); E = (np.abs(uu - u0) < .06) & (np.abs(vv - .79) < .06); fib = np.interp(((an + math.pi) / (2 * math.pi) * 512) % 512, np.arange(513), np.r_[(f_ := nd.gaussian_filter1d(rng.normal(size=512), 2, mode="wrap") * 2.5), f_[0]])
        C = np.broadcast_to(hx("f3eeee"), P.shape).copy(); vein = ss(1.0, 1.6, np.abs(noise(np.stack([an * .02, r, r * 0], -1), 420))) * ss(.0085, .013, r); C = mix(C, hx("d86a60"), .35 * vein + .30 * ss(.010, .016, r)); ir = .0066
        I = mix(np.broadcast_to(hx("38d8e8"), P.shape), hx("0c6aa8"), ss(.003, .0062, r)) * (1 + .20 * fib)[..., None]; I = mix(I, hx("f4e070"), .55 * ss(.0036, .0026, r)); I = mix(I, hx("06182c"), .9 * ss(.0054, .0065, r)); C = mix(C, I, ss(ir + .0002, ir - .0002, r)); C = mix(C, hx("030306"), ss(.0029, .0025, r))
        for hx0, hy0, hr, hv in ((-.0022, .0026, .0013, 1), (.0020, -.0022, .0006, .8)): C = mix(C, np.ones(3), hv * ss(hr + .0002, hr - .0002, np.hypot(X - hx0, Y - hy0)))
        C *= (1 - .38 * ss(.002, .011, Y))[..., None]; A = np.where(E[..., None], C, A); R = np.where(E, .06, R); H = np.where(E, 0, H); M = np.where(E, 0, M); ao = np.where(E, 1, ao)
    # hair strips: chestnut roots, highlights, hot-pink dip-dye
    x0, x1, y0, y1 = .545, .995, .01, .70; HS = (uu > x0) & (uu < x1) & (vv > y0) & (vv < y1); cw = (x1 - x0) / 4; k = np.clip(((uu - x0) / cw).astype(int), 0, 3); fu = ((uu - x0) / cw) % 1; t = np.clip((vv - y0) / (y1 - y0), 0, 1)
    ln_ = nd.gaussian_filter(rng.normal(size=(int(40), N * 1)), (1.6, 1.1), mode="wrap"); ln_ /= ln_.std(); sx = nd.map_coordinates(ln_, [t * 9 + 2 * k, uu * N + 5 * np.sin(t * 5 + k)], order=1, mode="wrap"); fine = nd.gaussian_filter1d(rng.normal(size=N), .7); fine /= fine.std(); sx = .7 * sx + .5 * np.broadcast_to(fine, (N, N))
    dye = ss(.58, .30, t + .05 * sx + np.array([.0, .06, -.05, .02])[k]); base = mix(np.broadcast_to(hx("54290f"), P.shape), hx("8f5226"), .45 * ss(.2, 1.6, sx) + np.array([0, .25, .1, .4])[k] * .6); base = mix(base, hx("2c1408"), .55 * ss(.2, 1.5, -sx)); base = mix(base, hx("2a1208"), .45 * ss(.86, 1.0, t))
    pk = mix(np.broadcast_to(hx("ff2a92"), P.shape), hx("ff8ad0"), .55 * ss(.3, 1.6, sx)); pk = mix(pk, hx("b00c60"), .6 * ss(.2, 1.5, -sx)); C = mix(base, pk, dye); C *= (1 + .10 * np.cos(fu * 4 * math.pi))[..., None]; A = np.where(HS[..., None], C, A); H = np.where(HS, .00034 * sx, H); R = np.where(HS, .62 - .05 * sx, R); M = np.where(HS, 0, M); ao = np.where(HS, .8 + .2 * ss(.98, .8, t), ao)
    A = A * np.where(HS, 1, (.62 + .38 * ss(.05, .8, ao)))[..., None]; mk = mask & ~HS; nm = normal_from(H, P, mk)
    hn = normal_from(H, np.stack([uu * .10 / cw * 1.0, vv * .55 / (y1 - y0), vv * 0], -1), HS); nm = np.where(HS[..., None], hn, nm)
    save("head_albedo", A); save("head_normal", nm * .5 + .5); save("head_orm", np.stack([.35 + .65 * ao, R, M], -1), N // 2)


def acc():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.modules.setdefault("mathutils", type(sys)("mathutils")); mu = sys.modules["mathutils"]; mu.Vector = mu.Matrix = None; b_ = type(sys)("mathutils.bvhtree"); b_.BVHTree = None; sys.modules["mathutils.bvhtree"] = b_
    from parts import RECT
    N = int(1024 * SC); vv, uu = np.meshgrid(1 - (np.arange(N) + .5) / N, (np.arange(N) + .5) / N, indexing="ij"); A = np.ones((N, N, 3)) * .5; H = np.zeros((N, N)); R = np.ones((N, N)) * .5; M = np.zeros((N, N)); Em = np.zeros((N, N, 3)); n1 = nd.gaussian_filter(rng.normal(size=(N, N)), 9, mode="wrap"); n1 /= n1.std(); n2 = nd.gaussian_filter(rng.normal(size=(N, N)), 1.2, mode="wrap"); n2 /= n2.std()
    def put(k, c, h, r, m, e=None):
        x0, x1, y0, y1 = RECT[k]; w = (uu >= x0) & (uu < x1) & (vv >= y0) & (vv < y1); u, v = (uu - x0) / (x1 - x0), (vv - y0) / (y1 - y0); f = lambda q: q(u, v) if callable(q) else q
        c = f(c); A[w] = np.broadcast_to(c, A.shape)[w]; H[w] = np.broadcast_to(f(h), H.shape)[w]; R[w] = np.broadcast_to(f(r), H.shape)[w]; M[w] = np.broadcast_to(f(m), H.shape)[w]
        if e is not None: Em[w] = np.broadcast_to(f(e), A.shape)[w]
    flat = lambda c: np.broadcast_to(hx(c), A.shape)
    def boot(u, v):                                                              # patent pink puffer: diamond quilt on the rolls, glitter, scuffs
        q1, q2 = (u * 16 + v * 18) % 1, (u * 16 - v * 18) % 1; ln = np.maximum(g2(np.minimum(q1, 1 - q1), .05), g2(np.minimum(q2, 1 - q2), .05)); C = mix(flat("ff2f93"), hx("ff86c4"), .30 * ss(.2, 1.4, n1)); C = mix(C, hx("a80c58"), .65 * ln); C = mix(C, hx("ffffff"), .8 * ss(2.5, 3.0, n2)); C = mix(C, hx("ffffff"), .95 * (ss(.012, .008, np.abs(v - .955)))); return mix(C, hx("6a2038"), .30 * ss(.10, .0, v) * ss(.0, 1.2, n1))
    def booth(u, v): q1, q2 = (u * 16 + v * 18) % 1, (u * 16 - v * 18) % 1; return .0045 * np.abs(np.sin(q1 * math.pi)) ** .55 * np.abs(np.sin(q2 * math.pi)) ** .55
    put("boot", boot, booth, lambda u, v: .20 + .06 * n1, 0)
    def sole(u, v): C = mix(flat("f8f6ff"), hx("cfc8dc"), .35 * ss(.2, 1.5, n1)); C = mix(C, hx("ff4aa4"), ss(.035, .025, np.abs(v - .50))); C = mix(C, hx("55e040"), ss(.022, .014, np.abs(v - .73))); return mix(C, hx("5a4a50"), .7 * ss(.20, .05, v + .03 * n1))
    put("sole", sole, lambda u, v: .003 * (np.sin(u * 2 * math.pi * 44) > 0) * (v > .28) * (v < .44), .42, 0)
    def tread(u, v):                                                             # worn rubber: chevrons, a pink heel plug, dirt under heel and ball
        ch = ss(.10, .16, np.abs(((u * 13 + np.abs(v - .5) * 5) % 1) - .5)); C = mix(flat("efeaf4"), hx("9a90a4"), .75 * (1 - ch)); C = mix(C, hx("ff4aa4"), ss(.10, .09, np.hypot((u - .84), (v - .5) * .45))); return mix(C, hx("6a5a58"), .55 * ss(-.6, 1.4, n1) * np.clip(g2(u - .30, .20) + g2(u - .85, .14), 0, 1))
    put("tread", tread, lambda u, v: .0022 * ss(.10, .16, np.abs(((u * 13 + np.abs(v - .5) * 5) % 1) - .5)), .62, 0)
    for k, c, c2 in (("bootwhite", "ffffff", "c9c4d8"), ("bootgreen", "4be23a", "1e8a20")): put(k, lambda u, v, c=c, c2=c2: mix(flat(c), hx(c2), .8 * ((np.abs(v - .5) > .30) & (np.sin(u * 200) > 0)) + .25 * ss(.2, 1.5, n1)), lambda u, v: .0009 * np.sin(u * 420) * .4 + .0004 * n2, .55, 0)
    put("scrunchie", lambda u, v: mix(mix(flat("39ea35"), hx("c2ff6a"), .5 + .5 * np.sin(u * 2 * math.pi * 28)), hx("107a18"), .45 * ss(.0, 1.6, n1)), lambda u, v: .003 * np.sin(u * 2 * math.pi * 28), .30, 0)
    put("black", lambda u, v: mix(flat("1a181d"), hx("4a4450"), .30 * ss(.4, 1.6, n2) + .8 * (np.sin(u * 380) > 0) * ss(.03, .02, np.abs(np.abs(v - .5) - .22))), lambda u, v: .00012 * n2, .38, 0)
    put("gold", lambda u, v: mix(flat("ffbe3a"), hx("ffe79a"), .4 * ss(.0, 1.5, n1)), lambda u, v: .0003 * n1, lambda u, v: .17 + .05 * ss(0, 1, n1), 1); put("silver", flat("e4e8f0"), 0, .16, 1)
    put("nail", lambda u, v: mix(mix(flat("ff1f8c"), hx("ffffff"), ss(.72, .78, v) * .0 + .75 * ss(2.0, 2.6, n2)), hx("ffd0ea"), .35 * ss(.75, 1, v)), 0, .06, 0); put("gem", lambda u, v: mix(flat("ff3fa8"), hx("ffd6f0"), .5 + .5 * np.sin(u * 40) * np.sin(v * 30)), 0, .05, .2, flat("50102c"))
    put("led", flat("ff2a20"), 0, .3, 0, flat("ff1408")); put("led2", flat("40ff60"), 0, .3, 0, flat("18ff40")); put("liner", lambda u, v: mix(flat("fbfaff"), hx("a8a4bc"), .5 * (np.maximum(ss(.05, .03, np.abs(u - .08)), ss(.05, .03, np.abs(u - .92))) * (np.sin(v * 130) > 0)) + .22 * ss(.3, 1.5, n1)), lambda u, v: .0004 * np.sin(u * 420) * np.sin(v * 420), .85, 0)
    x0, x1, y0, y1 = RECT["gps"]; w, h = int((x1 - x0) * N), int((y1 - y0) * N); S_ = 4; im = Image.new("RGB", (w * S_, h * S_), (30, 30, 35)); d = ImageDraw.Draw(im); F_ = lambda s: ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Black.otf", int(s * w * S_)); W_, H_ = w * S_, h * S_
    d.rounded_rectangle((W_ * .06, H_ * .05, W_ * .94, H_ * .95), int(W_ * .08), outline=(70, 70, 80), width=int(W_ * .02)); d.rounded_rectangle((W_ * .14, H_ * .40, W_ * .86, H_ * .60), int(W_ * .03), fill=(250, 200, 40)); d.text((W_ * .5, H_ * .50), "HOUSE ARREST", font=F_(.078), fill=(20, 20, 20), anchor="mm"); d.text((W_ * .5, H_ * .70), "GPS-420", font=F_(.13), fill=(230, 230, 240), anchor="mm"); d.text((W_ * .5, H_ * .83), "DO NOT REMOVE", font=F_(.06), fill=(255, 70, 60), anchor="mm")
    for i in range(5): d.rectangle((W_ * (.30 + .08 * i), H_ * .34, W_ * (.34 + .08 * i), H_ * .37), fill=(90, 90, 100))
    g = np.asarray(im.resize((w, h), Image.LANCZOS), float) / 255; j, i = int((1 - y1) * N), int(x0 * N); A[j:j + h, i:i + w] = g; H[j:j + h, i:i + w] = .0004 * g.mean(-1); R[j:j + h, i:i + w] = .45; M[j:j + h, i:i + w] = 0
    (P, ao), tg = raster(D["Acc_uv"], [D["Acc_o"], D["Acc_ao"]], D["Acc_tag"], N)
    save("acc_albedo", A); X = np.stack([uu * .42, vv * .42, vv * 0], -1); save("acc_normal", normal_from(H, X, np.ones((N, N), bool)) * .5 + .5); save("acc_orm", np.stack([np.ones((N, N)), R, M], -1), N // 2); save("acc_emit", Em, N // 4)


def lash():
    N = 512; S_ = 4; im = Image.new("L", (N * S_, N * S_), 0); d = ImageDraw.Draw(im); W_ = N * S_
    for i in range(34):                                                          # upper row: v .5 (root) .. 1 (tip)
        u = (i + .5) / 34; L_ = (.25 + .17 * (i % 2 == 0)) * (.7 + .5 * u); c = (.02 * rng.uniform(-1, 1) + .035); p = cr([(u * W_, W_ * .5), ((u + c * .4) * W_, W_ * (.5 - L_ * .5)), ((u + c) * W_, W_ * (.5 - L_))], 160)
        for (a, b), r in zip(p, np.linspace(30, 7, 160)): d.ellipse((a - r, b - r, a + r, b + r), fill=255)
    d.rectangle((0, W_ * .445, W_, W_ * .5), fill=255)
    for i in range(26):
        u = (i + .5) / 26; L_ = .13; p = [(u * W_, W_ * (.52)), ((u + .01) * W_, W_ * (.52 + L_))]; d.line(p, fill=255, width=16)
    d.rectangle((0, W_ * .505, W_, W_ * .53), fill=255); a = np.asarray(im.resize((N, N), Image.LANCZOS), float) / 255; save("lash", np.dstack([np.ones((N, N, 3)) * .02, a]))


if __name__ == "__main__":
    w = sys.argv[4].split(",") if len(sys.argv) > 4 else ["body", "head", "acc", "lash"]
    for k in w: globals()[k]()
    print("TEX", w)

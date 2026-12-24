"""Stage 2: paints the textures of the Wacky Chili Dog Guy from geo.py's OUT.npz. Everything is painted by position on him (or by picture for the props), so no seams.
Usage: python3 tex.py GEO.npz TEXDIR [SCALE=2] [head|body|coat|fur|acc ...]   (SCALE 2 = 2048 px)"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as nd
from atlas import TAGS, T, BODY, COAT, ACC, HAIR, BROW

D = dict(np.load(sys.argv[1])); OUT = sys.argv[2]; SC = float(sys.argv[3]) / 2 if len(sys.argv) > 3 else 1.; WHAT = sys.argv[4:] or ["head", "body", "coat", "fur", "acc"]; os.makedirs(OUT, exist_ok=True)
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
hx = lambda h: np.array([int(h[i:i + 2], 16) / 255. for i in (0, 2, 4)]); bump = lambda x, s: np.exp(-(np.asarray(x) / s) ** 2)
def mix(a, b, w): w = np.clip(w, 0, 1)[..., None]; return a * (1 - w) + b * w
rng = np.random.default_rng(313); VOL = rng.normal(size=(24, 24, 24)); EYE_Z, NECK_Z, CHIN_Z, MOUTH_Z = D["landmarks"]


def noise(P, f, o=0.): return nd.map_coordinates(VOL, [(P[..., i] * f + 7.3 * i + o) % 24 for i in range(3)], order=1, mode="grid-wrap") * .8
def fbm(P, f, o=0.): return noise(P, f, o) * .55 + noise(P, f * 2.1, 3. + o) * .30 + noise(P, f * 4.3, 9. + o) * .15


def raster(uv, vals, tag, N):
    """Triangles into an N x N map: interpolated vals and the tag of each texel (-1 = empty)."""
    buf = [np.zeros((N, N, v.shape[2] if v.ndim == 3 else 1), np.float32) for v in vals]; tg = -np.ones((N, N), np.int32); PX = np.stack([uv[..., 0] * N - .5, (1 - uv[..., 1]) * N - .5], 2)
    for k in range(len(uv)):
        a, b, c = p = PX[k]; lo = np.maximum(np.floor(p.min(0)).astype(int), 0); hi = np.minimum(np.ceil(p.max(0)).astype(int) + 1, N); det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if (hi <= lo).any() or abs(det) < 1e-9: continue
        X, Y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1])); w1 = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / det; w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / det; w0 = 1 - w1 - w2; m = (w0 > -.03) & (w1 > -.03) & (w2 > -.03)
        if not m.any(): continue
        y, x = Y[m], X[m]; W = np.stack([w0[m], w1[m], w2[m]], 1); tg[y, x] = tag[k]
        for B, v in zip(buf, vals): B[y, x] = W @ (v[k] if v.ndim == 3 else v[k][:, None])
    return buf, tg


def fields(objs, N, extra=()):
    c = lambda k: np.concatenate([D[o + "_" + k] for o in objs]); vals = [c("p"), c("ao")] + [np.concatenate([D[o + "_" + e] if o + "_" + e in D else np.zeros((len(D[o + "_uv"]), 3, 3), np.float32) for o in objs]) for e in extra]; B, tg = raster(c("uv"), vals, c("tag"), N); mask = tg >= 0; ix = nd.distance_transform_edt(~mask, return_distances=False, return_indices=True); f = lambda a: a[tuple(ix)]; return [f(B[0]).astype(float), f(B[1])[..., 0].astype(float)] + [f(b).astype(float) for b in B[2:]], f(tg), mask


def normal(h, px, mask=None, k=1.):
    """h in metres, px = metres per texel."""
    gx, gy = np.gradient(h, axis=1) / px * k, np.gradient(h, axis=0) / px * k
    if mask is not None: g = nd.binary_erosion(mask, iterations=2); gx, gy = gx * g, gy * g
    n = np.stack([-gx, gy, np.ones_like(h)], -1); return n / np.linalg.norm(n, axis=2, keepdims=True)
def pxsize(P, mask): a = np.linalg.norm(np.gradient(P, axis=1), axis=2); b = np.linalg.norm(np.gradient(P, axis=0), axis=2); g = nd.binary_erosion(mask, iterations=2); m = float(np.median(a[g])); return np.clip((a + b) / 2, m * .5, m * 2.5)


def save(name, img, size=None):
    im = Image.fromarray((np.clip(np.nan_to_num(img), 0, 1) * 255 + .5).astype(np.uint8))
    if size and im.size[0] != size: im = im.resize((size, size), Image.BOX)
    if name.endswith("_albedo"): im.save(os.path.join(OUT, name + ".jpg"), quality=92, subsampling=0)      # a third of the size, no visible loss
    else: im.save(os.path.join(OUT, name + ".png"))
def out(name, A, n, ao, R, M, N): save(name + "_albedo", A); save(name + "_normal", n * .5 + .5, N // 2); save(name + "_orm", np.stack([.30 + .70 * ao, R, M], -1), N // 2)


def grid2(N): vv, uu = np.meshgrid(1 - (np.arange(N) + .5) / N, (np.arange(N) + .5) / N, indexing="ij"); return uu, vv
def inrect(uu, vv, r): u, v = (uu - r[0]) / (r[1] - r[0]), (vv - r[2]) / (r[3] - r[2]); return (u >= -.01) & (u <= 1.01) & (v >= -.01) & (v <= 1.01), u, v
def strands(N, sx, sy, seed, wob=0.):
    """Noise drawn out along v: hairs. sx, sy = width and length in texels; wob = how far clumps wander sideways."""
    r = np.random.default_rng(seed); a = nd.gaussian_filter(r.normal(size=(N, N)), (sy, sx), mode="wrap"); a /= a.std()
    if wob: w = nd.gaussian_filter(r.normal(size=(N, N)), (sy * 1.2, sx * 14), mode="wrap"); w /= w.std(); y, x = np.mgrid[0:N, 0:N]; a = nd.map_coordinates(a, [y, (x + w * wob) % N], order=1, mode="grid-wrap")
    return a


def skin_col(P): n = fbm(P, 24.); A = np.broadcast_to(hx("d9a07e"), P.shape).copy(); A = mix(A, hx("c47d60"), .28 * ss(-.2, 1., n)); A = mix(A, hx("ecb996"), .26 * ss(.1, 1.1, -n)); return mix(A, hx("cc846a"), .12 * ss(.2, 1., noise(P, 150.)))


def head():
    N = int(2048 * SC); (P, ao, ex), tg, mask = fields(("Head", "Hair"), N, ("ex",)); uu, vv = grid2(N); x, y, z = [P[..., i] for i in range(3)]; ax = np.abs(x); el, er = D["eye"]; eR = float(D["eye_r"]); ey, ez, exx = el[1], (el[2] + er[2]) / 2, el[0]; px = pxsize(P, mask); R = .52 + .05 * noise(P, 90.); M = np.zeros((N, N)); H = .00005 * noise(P, 420.) + .00004 * noise(P, 900.)
    A = skin_col(P); sk = tg == T["skin"]; fr = ss(ey + .075, ey + .03, y); lip = ex[..., 0] / D["Head_ex"][..., 0].max(); lid = ex[..., 1] / D["Head_ex"][..., 1].max(); k = 1.22
    # warm zones: cheeks, nose, ears, under the eyes; cooler jaw
    A = mix(A, hx("d9785f"), .22 * bump(ax - .046, .020) * bump(z - (ez - .036), .017) * fr); A = mix(A, hx("d5705a"), .24 * bump(x, .019) * bump(z - (ez - .046), .014) * fr); A = mix(A, hx("cf7059"), .42 * ss(.082, .092, ax) * bump(z - (ez - .01), .05)); A = mix(A, hx("f0c7a6"), .30 * bump(x, .006) * bump(z - (ez - .02), .02) * fr); A = mix(A, hx("ecc09e"), .22 * bump(x, .04) * bump(z - (ez + .055), .02) * fr)
    for s, e in ((1, el), (-1, er)): dx, dz = (x - e[0]) * s, z - e[2]; q = np.hypot(dx / 1.35, dz); A = mix(A, hx("b5705a"), .26 * bump(q - eR * 1.12, eR * .30) * fr * (dz > 0)); A = mix(A, hx("b8776a"), .20 * bump(q - eR * 1.18, eR * .24) * fr * (dz <= 0))
    A = mix(A, hx("24140e"), .85 * ss(.42, .80, lid) * fr * sk * ss(ez - .010, ez + .001, z)); A = mix(A, hx("8a4a3c"), .35 * ss(.42, .80, lid) * fr * sk)      # lash line
    for dz, a in ((.060, .08), (.069, .05)): A = mix(A, hx("a8664e"), a * bump(z - (ez + dz + .0035 * np.sin(x * 60 + dz * 90)), .0011) * ss(.042, .022, np.abs(x - .004)) * fr); H -= .00012 * bump(z - (ez + dz + .0035 * np.sin(x * 60 + dz * 90)), .0014) * ss(.042, .022, np.abs(x - .004)) * fr
    # stubble: thousands of dots scattered over jaw, chin and lip
    jaw = ss(ez - .040, ez - .064, z + .010 * ss(.045, .075, ax) * -1) * ss(CHIN_Z - .050, CHIN_Z - .020, z) * ss(ey + .125, ey + .100, y); hollow = bump(ax - .036, .016) * bump(z - (MOUTH_Z + .010), .012); st = np.clip(jaw * (1 - .55 * hollow), 0, 1); st = np.maximum(st, .95 * ss(MOUTH_Z + .002, MOUTH_Z + .006, z) * ss(ez - .050, ez - .056, z) * ss(.036, .026, ax) * fr); st *= sk * (1 - ss(.22, .40, lip)) * fr ** .3; sb = ss(.10, .5, ex[..., 2])
    dots = ss(.1, .9, noise(P, 1500.)) * ss(-.8, .3, noise(P, 420., 5.)); A = mix(A, hx("826454"), .56 * st); A = mix(A, hx("46342b"), .40 * st * dots); H += .00016 * st * dots; R += .06 * st
    lm = ss(.26, .46, lip) * sk; A = mix(A, hx("c67d6a"), .40 * lm); A = mix(A, hx("783630"), .75 * bump(z - (MOUTH_Z - .0005), .0014) * ss(.9, .3, lip) * lm); R = R * (1 - lm) + .42 * lm
    # scalp under the hair (deep chestnut matching hair roots)
    A = mix(A, hx("331e11") * (1 + .10 * noise(P * [1, 1, .3], 300.))[..., None], sk * ss(.25, .62, ex[..., 2] + .22 * noise(P * [1, 1, .35], 260.))); R = np.where(sk & (ex[..., 2] > .5), .75, R)
    for t, c, r in (("mouth", "4a141c", .35), ("socket", "8a4a40", .5), ("tongue", "c4606a", .28), ("teeth", "f2ebdc", .18)): w = tg == T[t]; A = np.where(w[..., None], hx(c) * (1 + .06 * noise(P, 200.))[..., None], A); R = np.where(w, r, R)
    te = tg == T["teeth"]; A = np.where(te[..., None], A * (1 - .30 * bump((np.arctan2(x, -(y - ey - .05)) / .16) % 1. - .5, .06))[..., None], A); ao = np.where(te | (tg == T["tongue"]), np.maximum(ao, .75), ao)
    # eyes: warm soulful dark hazel-brown, dark limbal ring, crisp catchlights, centered gaze
    E = tg == T["eye"]
    for u0, s in ((.895, 1), (.730, -1)):
        X, Y = (uu - u0) / .07, (vv - .765) / .07; q = np.hypot(X, Y); an = np.arctan2(Y, X); m = E & (np.abs(X) < 1.2); C = mix(np.broadcast_to(hx("f6f1ea"), P.shape), hx("d59a90"), .55 * ss(.62, 1., q)); C = mix(C, hx("b9a7a0"), .55 * ss(.15, .75, Y)); ir = .54; fb = .5 + .5 * np.sin(an * 34 + 2 * np.sin(an * 13)); I = mix(np.broadcast_to(hx("6a4224"), P.shape), hx("3e2310"), .58 * fb); I = mix(I, hx("a67638"), .52 * bump(q - .26, .060) * (.5 + .5 * fb)); I = mix(I, hx("1d1108"), ss(ir * .78, ir * .98, q)); I = mix(I, hx("1f120a"), .50 * ss(-.05, .42, Y)); I = mix(I, hx("9e7242"), .32 * bump(X + .02, .22) * bump(Y + .24, .12)); C = mix(C, I, ss(ir + .02, ir - .02, q)); C = mix(C, hx("060505"), ss(.215, .185, q)); C = mix(C, np.ones(3), ss(.100, .072, np.hypot(X + .15, Y - .18))); C = mix(C, np.ones(3), .7 * ss(.048, .032, np.hypot(X - .17, Y + .16))); A = np.where(m[..., None], C, A); R = np.where(m, .08, R); H = np.where(m, 0, H); ao = np.where(m, 1, ao)
    b = tg == T["brow"]; _, u, v = inrect(uu, vv, BROW); bs = np.clip(np.sin((v * 46 + 7 * u) * 2 + 2.2 * noise(P, 160.)) * .5 + .5 + .25 * noise(P, 700.), 0, 1); A = np.where(b[..., None], mix(np.broadcast_to(hx("24140b"), P.shape), hx("4c2d1a"), .72 * bs ** 1.5), A); H = np.where(b, .0005 * bs, H); R = np.where(b, .76, R)
    hm, u, v = inrect(uu, vv, HAIR); hm &= tg == T["hair"]; s1, s2 = strands(N, 1.6 * SC, 90 * SC, 1), strands(N, 5 * SC, 160 * SC, 2); c = np.floor(u * 4); cu = (u * 4) % 1; hh = .75 * s1 + .42 * s2; hh = nd.gaussian_filter(np.where(hm, hh, 0), 0); hc = [hh[hm & (c == i)] for i in range(4)]; hh = np.select([c == i for i in range(4)], [(hh - q.mean()) / q.std() for q in hc], hh)      # the four strand columns end up equally light
    C = mix(np.broadcast_to(hx("452917"), P.shape), hx("6b4225"), .78 * ss(-.1, 1.6, hh + .16 * np.sin(c * 2.1))); C = mix(C, hx("24140a"), .72 * ss(.2, 1.9, -hh)); C = mix(C, hx("1e1008"), .55 * ss(.26, .0, v)); C = mix(C, hx("7a4d2c"), .28 * bump(v - .50, .18) * ss(.1, .9, 1 - np.abs(cu * 2 - 1))); C = mix(C, hx("20120a"), .32 * ss(.80, 1., np.abs(cu * 2 - 1))); A = np.where(hm[..., None], C, A); H = np.where(hm, .00042 * hh, H); R = np.where(hm, .74 - .05 * hh, R)
    ao = np.where(hm, 1., ao)      # all clumps share four strips, so no clump's own shadow may be painted there
    A = A * (.42 + .58 * ss(.02, .85, ao))[..., None]; out("head", A, normal(H, px, mask), ao, R, M, N)


def body():
    N = int(2048 * SC); (P, ao), tg, mask = fields(("Body",), N); uu, vv = grid2(N); x, y, z = [P[..., i] for i in range(3)]; ax = np.abs(x); px = pxsize(P, mask); M = np.zeros((N, N)); A = skin_col(P); R = np.full((N, N), .55); H = .00006 * noise(P, 400.); hd = D["hand"]; w = ax > hd[0] - .02; A = mix(A, hx("cc7a62"), .30 * w * ss(.0, .9, noise(P, 55.))); toe = z < .10; A = mix(A, hx("c9705a"), .35 * toe * ss(-.3, .8, noise(P, 60.))); A = mix(A, hx("5a4030"), .55 * toe * ss(.1, 1., fbm(P, 60., 4.))); kn = (z > .3) & (z < .7) & (tg == T["skin"]); A = mix(A, hx("c4705c"), .4 * kn)
    n1, n2 = fbm(P, 9.), fbm(P, 30., 2.)
    # jeans: washed-out charcoal, worn pale on the thighs, brown dirt, scuffs
    j = tg == T["jeans"]; kz = D["knee"][2]; lx = np.interp(z, [.1, .53, .87], [.194, .147, .10]); a = np.arctan2(ax - lx, -(y + .025)); f = np.cos(a); C = np.broadcast_to(hx("2f302e"), P.shape).copy(); C = mix(C, hx("565650"), .80 * bump(a + .1, .60) * (bump(z - .70, .12) + .75 * bump(z - .47, .06) + .35 * bump(z - .28, .1)) * ss(-.9, .8, n1 + .4)); C = mix(C, hx("1f2224"), .55 * ss(.2, 1., -n1)); C = mix(C, hx("83634a"), .85 * ss(-.10, .75, fbm(P, 7., 5.)) * (.35 + .65 * (bump(z - .60, .12) + bump(z - .25, .12))) * ss(-.3, .5, f)); C = mix(C, hx("8a8478"), .55 * ss(.75, 1.2, fbm(P, 16., 8.)) * ss(0, .6, f)); tw = np.sin((uu * N * .55 + vv * N * .55) / SC); C = C * (1 + .035 * tw + .06 * noise(P, 500.))[..., None]
    _, ul, vl = inrect(uu, vv, BODY["jean_l"]); _, ur, vr = inrect(uu, vv, BODY["jean_r"]); isl = (uu < .2575) & (vv < .805); u_, v_ = np.where(isl, ul, ur), np.where(isl, vl, vr); leg = j & (vv < .805); sm = lambda d, w_: bump(d, w_)
    for c0 in (.0, 1., .5): C = np.where(leg[..., None], mix(mix(C, hx("1a1c1e"), .75 * sm(u_ - c0, .006)), hx("6a6a64"), .5 * sm(np.abs(u_ - c0) - .016, .0028) * (np.sin(v_ * 900) > -.2)), C); H = H + leg * (.0009 * sm(u_ - c0 - .010, .010) - .0012 * sm(u_ - c0, .004))
    C = np.where(leg[..., None], mix(C, hx("6a6a64"), .55 * sm(v_ - .028, .0016) * (np.sin(u_ * 260) > -.2)), C); C = np.where(leg[..., None], mix(C, hx("8a8a86"), .5 * ss(.012, .0, v_) * ss(-.2, .6, noise(P, 300.))), C)
    rp = np.exp(-(((z - kz) / .030) ** 2)) * bump(a, .75) * leg; C = mix(C, hx("9a9a94"), .75 * rp * ss(-.1, .9, noise(P * [1.4, 1, .5], 330.)) * ss(0, .5, rp)); fly = j & (y < -.02); C = np.where(fly[..., None], mix(mix(C, hx("17191a"), .8 * sm(x - .002, .0014) * ss(.85, .87, z)), hx("5c5c58"), .5 * sm(np.abs(x - .024 - .02 * ss(.885, .86, z) * -1), .0011) * ss(.875, .89, z) * (np.sin(z * 2200) > -.2)), C)
    for i in range(16):      # scratches
        r = np.random.default_rng(i + 50); zc, ac, an, L = r.uniform(.2, .82), r.uniform(-.5, .5), r.uniform(-.9, .9), r.uniform(.010, .026); q1, q2 = (z - zc), (a - ac) * .075; s_ = (x > 0) == (i % 2 == 0); t1, t2 = q1 * math.cos(an) - q2 * math.sin(an), q1 * math.sin(an) + q2 * math.cos(an); C = np.where((leg & s_)[..., None], mix(C, hx("9a8f80"), .50 * bump(t1, .0009) * ss(L, L * .5, np.abs(t2))), C)
    A = np.where(j[..., None], C, A); H = np.where(j, H + .00002 * tw + .0009 * fbm(P * [1, 1, 1.5], 40.), H); R = np.where(j, .86, R)
    th = tg == T["thread"]; A = np.where(th[..., None], hx("a5a39c"), A); R = np.where(th, .9, R)
    # tee: cream, old, with the great mustard splat
    t = (tg == T["tee"]) | (tg == T["rib"]); C = np.broadcast_to(hx("e4dcc6"), P.shape).copy(); C = mix(C, hx("bfae8c"), .40 * ss(.1, 1., n1)); C = mix(C, hx("a08a66"), .35 * ss(.45, 1.1, n2)); yc_, zc_ = 0.004, 1.205; q = np.hypot((x - yc_) / 1.0, (z - zc_) / 1.12); an = np.arctan2(z - zc_, x - yc_); rad = .074 + .011 * np.sin(an * 5 + 1) + .009 * np.sin(an * 11 + 2) + .006 * np.sin(an * 19); sp = ss(rad + .0015, rad - .0015, q)
    for dx, l, w_ in ((-.035, .075, .0052), (-.008, .115, .0065), (.018, .088, .0050), (.042, .060, .0045)): zz = zc_ - z; sp = np.maximum(sp, ss(w_ + .001, w_ - .001, np.hypot(x - yc_ - dx, np.maximum(0, zz - l)) - .0035 * ss(l - .02, l, zz)) * (zz > 0))
    for i in range(16): r = np.random.default_rng(i + 9); q0 = r.uniform(.080, .115); a0 = r.uniform(0, 6.28); sp = np.maximum(sp, ss(.0065, .0048, np.hypot(x - yc_ - q0 * math.cos(a0) * .8, z - zc_ - q0 * math.sin(a0)) + r.uniform(0, .004)))
    ed = sp * ss(.0, 1., 1 - nd.gaussian_filter(sp, 7 * SC)) * 2; C = mix(C, hx("e6ab2a"), .95 * sp); C = mix(C, hx("b87814"), .65 * ed * sp); C = mix(C, hx("f6cf5c"), .5 * sp * ss(.1, .9, noise(P, 60.))); A = np.where(t[..., None], C, A); H = np.where(t, .00030 * noise(P, 700.) * .3 + .0011 * nd.gaussian_filter(sp, 3 * SC) + .0010 * fbm(P * [1, 1, 1.4], 36.), H); R = np.where(t, .88 - .50 * sp, R); rb = tg == T["rib"]; H = np.where(rb, .0004 * np.sin(np.arctan2(x, -(y + .045)) * 260), H)
    # flannel: rose and plum checks, laid in the cloth's own directions
    fl = tg == T["flannel"]; wx, wy = np.zeros((N, N)), np.zeros((N, N))
    for k, (W_, H_) in dict(flan_l=(.215, .60), flan_r=(.215, .60), flan_c=(.30, .10), cuff=(.23, .10)).items(): m, u, v = inrect(uu, vv, BODY[k]); wx, wy = np.where(m, u * W_, wx), np.where(m, v * H_, wy)
    def band(d, p, o, w_, s): return ss(w_ + s, w_ - s, np.abs(((d + o) / p + .5) % 1. - .5) * p)
    p_ = .046; C = np.broadcast_to(hx("a4616a"), P.shape).copy()
    for d in (wx, wy): C = mix(C, hx("55354f"), .56 * band(d, p_, 0, .0095, .0008)); C = mix(C, hx("3a2740"), .50 * band(d, p_, .0, .0035, .0006)); C = mix(C, hx("e0a8a4"), .55 * band(d, p_, .021, .0011, .0004)); C = mix(C, hx("6f5a86"), .45 * band(d, p_, .0155, .0016, .0005))
    C = mix(C, hx("6a4038"), .35 * ss(.1, 1., n1)); wv = np.sin(wx * 5200) * np.sin(wy * 5200); C = C * (1 + .06 * wv + .05 * noise(P, 600.))[..., None]; _, u, v = inrect(uu, vv, BODY["flan_r"]); _, ub, _ = inrect(uu, vv, BODY["flan_l"]); pk = fl & (vv < .8) & (vv > .21) & (((uu > .875) & (np.abs(u - .82) < .008)) | ((uu < .87) & (uu > .75) & (np.abs(ub - .18) < .008))); C = np.where(pk[..., None], C * .55, C); A = np.where(fl[..., None], C, A); H = np.where(fl, .00012 * wv + .0010 * fbm(P * [1, 1, 1.3], 38.) - .0008 * pk, H); R = np.where(fl, .90, R); b = tg == T["button"]; A = np.where(b[..., None], hx("d8cdbb"), A); R = np.where(b, .35, R)
    ao = np.where((tg == T["skin"]) & toe, np.maximum(ao, .72), ao); A = A * (.38 + .62 * ss(.02, .85, ao))[..., None]; out("body", A, normal(H, px, mask), ao, R, M, N)


FURC = ["56381d", "694525", "7c532e", "91643a"]      # rich chestnut brown dark to light; card tiles use the same four
def coat():
    N = int(2048 * SC); (P, ao), tg, mask = fields(("Coat",), N); uu, vv = grid2(N); x, y, z = [P[..., i] for i in range(3)]; px = pxsize(P, mask); s1, s2, s3 = strands(N, 1.3 * SC, 9 * SC, 3, 5 * SC), strands(N, 3.2 * SC, 17 * SC, 4, 9 * SC), strands(N, 11 * SC, 34 * SC, 5, 22 * SC); cl = np.isin(tg, [T["collar"], T["pocket"]]); s1, s2, s3 = np.where(cl, strands(N, .9 * SC, 26 * SC, 13, 3 * SC), s1), np.where(cl, strands(N, 1.9 * SC, 46 * SC, 14, 5 * SC), s2), np.where(cl, strands(N, 5 * SC, 70 * SC, 15, 9 * SC), s3); h = .42 * s1 + .55 * s2 + .50 * s3; big = np.sin(x * 23 + 1) * np.sin(z * 17 + 2) + .6 * np.sin(y * 31 + z * 41); L = .60 + .18 * h + .12 * big; c = [hx(q) for q in FURC]; C = np.broadcast_to(c[0], P.shape).copy()
    for i in range(1, 4): C = mix(C, c[i], ss((i - 1) / 3. + .02, i / 3. + .05, L))
    C = mix(C, hx("382210"), .40 * ss(.55, 1.6, -h)); C = mix(C, hx("54371d"), .30 * ss(.2, 1., fbm(P, 6., 3.))); H = .0011 * h; R = np.full((N, N), .93)
    _, u, v = inrect(uu, vv, COAT["patch"]); p = tg == T["patch"]; rr = (np.abs(u * 2 - 1) ** 3.2 + np.abs(v * 2 - 1) ** 3.2) ** (1 / 3.2) if True else 0; rr = np.maximum(np.abs(u * 2 - 1), np.abs(v * 2 - 1)); C2 = np.broadcast_to(hx("5a3a22"), P.shape) * (1 + .10 * fbm(P, 60.) + .05 * noise(P, 500.))[..., None]; C2 = mix(C2, hx("7c5636"), .45 * ss(.1, .9, fbm(P, 25., 7.))); st = bump(rr - .86, .014) * (np.sin((np.where(np.abs(u * 2 - 1) > np.abs(v * 2 - 1), v, u)) * 150) > -.1); C2 = mix(C2, hx("c9a878"), .8 * st); C = np.where(p[..., None], C2, C); H = np.where(p, .0002 * noise(P, 500.) + .0006 * st - .0006 * bump(rr - .86, .03), H); R = np.where(p, .85, R)
    pk = tg == T["pocket"]
    for k in ("pocket_r", "pocket_l", "pocket_chest"): m, u, v = inrect(uu, vv, COAT[k]); m &= pk; q = np.minimum(np.minimum(u, 1 - u), v / .9); sm_ = bump(q - .055, .012); C = np.where(m[..., None], mix(C, hx("33210f"), .55 * sm_ + .45 * bump(v - .74, .008) * (v < .8) + .7 * ss(.88, .93, v)), C); H = H - m * (.0012 * sm_ + .0010 * bump(v - .74, .010))
    b = tg == T["button"]; _, u, v = inrect(uu, vv, COAT["button"]); C = np.where(b[..., None], hx("4a3020") * (1 + .16 * np.sin(u * 50) * .5 + .1 * noise(P, 300.))[..., None], C); R = np.where(b, .38, R); H = np.where(b, 0, H); ao = np.where(b, ao, .62 + .38 * ao); C = C * (.36 + .64 * ss(.02, .80, ao))[..., None]; out("coat", C, normal(H, px, mask, .8), ao, R, np.zeros((N, N)), N)


def fur():
    """4 x 4 tufts with alpha: rows dark to light, columns different shapes. Roots at the bottom."""
    n = int(256 * max(SC, .5)); k = 4; im = np.zeros((4 * n, 4 * n, 4), np.float32); rg = np.random.default_rng(8)
    for r in range(4):
        for c in range(4):
            q = n * k; I = Image.new("RGB", (q, q), tuple(int(255 * v) for v in hx(FURC[r]) * .8)); Al = Image.new("L", (q, q), 0); d, da = ImageDraw.Draw(I), ImageDraw.Draw(Al); base, lt = hx(FURC[r]), hx(FURC[min(r + 1, 3)])
            for i in range(110):
                x0 = rg.uniform(.10, .90); f = i / 110; ln = rg.uniform(.45, .97) * (1 - .35 * abs(x0 - .5) * 2); s0 = rg.uniform(0, .30) * (.3 + 1.4 * abs(x0 - .5) + .5 * (i > 40)); bx = (x0 - .5) * rg.uniform(.05, .35) + rg.normal(0, .05); w = rg.uniform(.006, .015); pts = []; col = base * (1 - f) + lt * f; col = np.clip(col * rg.uniform(.84, 1.12), 0, 1); cl = tuple(int(255 * v) for v in col)
                for t in np.linspace(0, 1, 9): cx = x0 + bx * t * t; pts.append((cx, 1 - s0 - t * (ln - s0), w * (1 - t) ** .75 * min(1, .12 + t * 5)))
                po = [((a - w_) * q, b * q) for a, b, w_ in pts] + [((a + w_) * q, b * q) for a, b, w_ in pts[::-1]]; d.polygon(po, fill=cl); da.polygon(po, fill=255)
            a = np.asarray(Al.resize((n, n), Image.BOX), np.float32) / 255; g = np.asarray(I, np.float32) / 255; m = np.asarray(Al) > 0; ix = nd.distance_transform_edt(~m[::2, ::2], return_distances=False, return_indices=True); g = g[::2, ::2][tuple(ix)]; g = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((n, n), Image.BOX), np.float32) / 255; vv = np.linspace(1, 0, n)[:, None, None]; g = g * (.86 + .20 * vv); y0 = (3 - r) * n; im[y0:y0 + n, c * n:c * n + n, :3] = g; im[y0:y0 + n, c * n:c * n + n, 3] = a
    save("fur", im)


# --------------------------------------------------------------- props: painted as pictures, one per rectangle
def font(sz):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if os.path.exists(f): return ImageFont.truetype(f, sz)
    return ImageFont.load_default(size=sz)
RGB = lambda h: tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def blank(w, h, c): return Image.new("RGB", (w, h), RGB(c))
def grain(img, s, a, seed=0): r = np.random.default_rng(seed); n = nd.gaussian_filter(r.normal(size=img.shape[:2]), s); return img * (1 + a * (n / n.std()))[..., None]
F_ = lambda im: np.asarray(im, np.float32) / 255
def phone_pic(w, h, kind):
    k = 3; W, H_ = w * k, h * k; im = blank(W, H_, dict(cracked="6d7073", glow="2b2e33", stickers="6c7077")[kind]); d = ImageDraw.Draw(im); r = np.random.default_rng(6); s = (int(W * .085), int(H_ * .115), int(W * .915), int(H_ * .865)); U = W / 100
    if kind != "stickers":
        d.rounded_rectangle((W * .36, H_ * .050, W * .64, H_ * .064), U * 2, fill=RGB("1a1b1d")); d.ellipse((W * .43, H_ * .900, W * .57, H_ * .900 + W * .14), outline=RGB("1a1b1d" if kind == "cracked" else "8a8e94"), width=int(U * 2))
    if kind == "cracked":
        d.rectangle(s, fill=RGB("23272e")); g = Image.new("RGB", (W, H_), RGB("4a525c")); m = Image.new("L", (W, H_), 0); ImageDraw.Draw(m).polygon([(s[0], s[1] + H_ * .3), (s[2], s[1]), (s[2], s[1] + H_ * .25), (s[0], s[1] + H_ * .62)], fill=70); im.paste(g, (0, 0), m); d = ImageDraw.Draw(im); cx, cy = W * .50, H_ * .44; an = np.sort(r.uniform(0, 6.283, 17)); rad = [[(cx + math.cos(a + r.normal(0, .05)) * q, cy + math.sin(a + r.normal(0, .05)) * q) for q in (W * .07, W * .17, W * .30, W * .47, W * .8)] for a in an]
        inn = lambda p: (min(max(p[0], s[0]), s[2]), min(max(p[1], s[1]), s[3]))
        for i, q in enumerate(rad):
            d.line([(cx, cy)] + [inn(p) for p in q], fill=RGB("dfe8ee"), width=int(U * r.uniform(.6, 1.5)))
            for j in (0, 1, 2):
                if r.random() < .75: d.line([inn(q[j]), inn(rad[(i + 1) % 17][j])], fill=RGB("b8c6d0"), width=int(U * .8))
        d.polygon([(cx + math.cos(a) * W * (.10 if i % 2 else .045), cy + math.sin(a) * W * (.10 if i % 2 else .045)) for i, a in enumerate(np.linspace(0, 6.283, 17)[:-1])], fill=RGB("08090b"))
    elif kind == "glow":
        yy, xx = np.mgrid[0:H_, 0:W]; t = (yy / H_ * .8 + xx / W * .2); g = mix(np.broadcast_to(hx("53d6ee"), (H_, W, 3)), hx("5c7fe6"), ss(.25, .6, t)); g = mix(g, hx("c06ad8"), ss(.55, .9, t)); 
        for (a, b, c, col, al) in ((.9, .5, .55, "a9f0f4", .55), (-.6, 1., .95, "3a58c8", .35), (1.3, .7, 1.25, "e79ae0", .45), (.4, -1, -.1, "e8fbff", .35)): g = mix(g, hx(col), al * ss(-.004, .004, a * xx / W + b * yy / H_ * 1.0 - c))
        im.paste(Image.fromarray((g * 255).astype(np.uint8)).crop(s), s[:2]); d = ImageDraw.Draw(im); d.text((W * .5, H_ * .24), "4:20", font=font(int(W * .20)), fill=(255, 255, 255), anchor="mm"); d.text((W * .5, H_ * .31), "HOT DOG TIME", font=font(int(W * .058)), fill=(240, 250, 255), anchor="mm")
        for i, c in enumerate(("57d98a", "f2f6f8", "4aa8f0", "f0565e")): x0 = W * (.15 + i * .185); d.rounded_rectangle((x0, H_ * .775, x0 + W * .145, H_ * .775 + W * .145), U * 3.5, fill=RGB(c)); d.ellipse((x0 + W * .045, H_ * .775 + W * .045, x0 + W * .10, H_ * .775 + W * .10), fill=RGB("ffffff" if i != 1 else "8aa0b0"))
    else:
        def st(cx, cy, a, fn, sz):
            q = Image.new("RGBA", (int(sz * 2.4), int(sz * 2.4)), (0, 0, 0, 0)); fn(ImageDraw.Draw(q), sz * 1.2, sz); al = q.split()[3].filter(ImageFilter.MaxFilter(2 * int(U * 1.2) + 1)); o = Image.new("RGBA", q.size, (245, 245, 240, 255)); o.putalpha(al); o.alpha_composite(q); o = o.rotate(a, Image.BICUBIC, expand=True); im.paste(o.convert("RGB"), (int(cx * W - o.size[0] / 2), int(cy * H_ - o.size[1] / 2)), o.split()[3])
        E = lambda dd, c, x, y, rx, ry, f: dd.ellipse((c + x - rx, c + y - ry, c + x + rx, c + y + ry), fill=RGB(f)); z = W * .125
        def smile(dd, c, s_): E(dd, c, 0, 0, s_, s_, "f2c832"); [E(dd, c, q * s_ * .35, -s_ * .25, s_ * .13, s_ * .20, "2a2014") for q in (-1, 1)]; dd.arc((c - s_ * .55, c - s_ * .45, c + s_ * .55, c + s_ * .6), 20, 160, fill=RGB("2a2014"), width=int(s_ * .16))
        def bear(dd, c, s_): [E(dd, c, q * s_ * .65, -s_ * .65, s_ * .35, s_ * .35, "7a4a28") for q in (-1, 1)]; E(dd, c, 0, 0, s_, s_ * .95, "8e5a32"); E(dd, c, 0, s_ * .3, s_ * .45, s_ * .35, "d8b088"); E(dd, c, 0, s_ * .18, s_ * .15, s_ * .11, "22160e"); [E(dd, c, q * s_ * .4, -s_ * .15, s_ * .11, s_ * .11, "22160e") for q in (-1, 1)]
        def skull(dd, c, s_): E(dd, c, 0, 0, s_ * .9, s_, "e0508c"); [E(dd, c, q * s_ * .35, 0, s_ * .22, s_ * .28, "501830") for q in (-1, 1)]; dd.line((c - s_ * .4, c + s_ * .6, c + s_ * .4, c + s_ * .6), fill=RGB("501830"), width=int(s_ * .12))
        def card(col, txt): return lambda dd, c, s_: (dd.rounded_rectangle((c - s_ * .8, c - s_ * 1.05, c + s_ * .8, c + s_ * 1.05), s_ * .2, fill=RGB(col)), dd.text((c, c), txt, font=font(int(s_ * .9)), fill=(255, 255, 255), anchor="mm"))
        def label(dd, c, s_): dd.rounded_rectangle((c - s_ * 1.15, c - s_ * .5, c + s_ * 1.15, c + s_ * .5), s_ * .15, fill=RGB("d23a34")); dd.text((c, c), "CHILI", font=font(int(s_ * .66)), fill=(255, 240, 220), anchor="mm")
        st(.74, .19, 12, skull, z); st(.52, .37, -8, smile, z * 1.05); st(.24, .47, 10, bear, z * 1.1); st(.76, .52, -14, card("4fae62", "$"), z); st(.27, .74, 8, card("4f7fd8", "#1"), z * 1.05); st(.68, .70, 10, label, z * 1.1); st(.62, .88, -6, lambda dd, c, s_: (E(dd, c, 0, 0, s_, s_, "8a52c0"), dd.text((c, c), "PB2", font=font(int(s_ * .75)), fill=(255, 255, 255), anchor="mm")), z * .95)
    return F_(im.resize((w, h), Image.LANCZOS))


def acc():
    N = int(2048 * SC); (P, ao), tg, mask = fields(("Acc", "FX"), N); uu, vv = grid2(N); A = np.full((N, N, 3), .5); R = np.full((N, N), .6); M = np.zeros((N, N)); H = np.zeros((N, N)); E = np.zeros((N, N, 3)); px = pxsize(P, mask); m_ = .0006      # H here in rough metres
    def put(k, col, rough=.6, metal=0., h=None, emit=None):
        r = ACC[k]; x0, x1, y0, y1 = int(round(r[0] * N)), int(round(r[1] * N)), int(round((1 - r[3]) * N)), int(round((1 - r[2]) * N)); w, hh = x1 - x0, y1 - y0; v, u = np.meshgrid(1 - (np.arange(hh) + .5) / hh, (np.arange(w) + .5) / w, indexing="ij"); g = lambda q: q(u, v, w, hh) if callable(q) else q; A[y0:y1, x0:x1] = g(col); R[y0:y1, x0:x1] = g(rough); M[y0:y1, x0:x1] = g(metal)
        if h is not None: H[y0:y1, x0:x1] = g(h)
        if emit is not None: E[y0:y1, x0:x1] = g(emit)
    def nz(w, h, s, seed): r = np.random.default_rng(seed); a = nd.gaussian_filter(r.normal(size=(h, w)), s * SC, mode="wrap"); return a / a.std()
    flat = lambda c, w, h: np.broadcast_to(hx(c), (h, w, 3)).copy()
    def bun(u, v, w, h): t = .5 + .5 * np.sin(v * 2 * math.pi - .2); C = mix(flat("e8b566", w, h), hx("c07a2c"), ss(.35, .95, t)); C = mix(C, hx("f4d79a"), .85 * ss(.45, .10, t)); C = mix(C, hx("a45f1f"), .45 * ss(.5, 1.6, nz(w, h, 9, 1)) * t); return mix(C, hx("fff0c8"), .35 * ss(1.6, 2.4, nz(w, h, 2.2, 2)))
    put("bun", bun, .48, 0, lambda u, v, w, h: .0003 * nz(w, h, 3, 3)); put("sausage", lambda u, v, w, h: mix(mix(flat("b23a1e", w, h), hx("7c1f10"), .7 * ss(.0, 1.4, nz(w, h, 10, 4))), hx("e0693c"), .45 * ss(.7, 1.8, nz(w, h, 5, 5))), .22, 0, lambda u, v, w, h: .0004 * nz(w, h, 7, 6))
    put("chili", lambda u, v, w, h: mix(mix(mix(flat("7e2a12", w, h), hx("46130a"), .8 * ss(-.1, 1.2, nz(w, h, 6, 7))), hx("b5481c"), .75 * ss(.6, 1.5, nz(w, h, 4, 8))), hx("d98a3a"), .6 * ss(1.7, 2.3, nz(w, h, 3, 9))), .30, 0, lambda u, v, w, h: .0011 * nz(w, h, 4, 8)); put("cheese", lambda u, v, w, h: mix(flat("f6b52c", w, h), hx("ffd870"), .6 * ss(0, 1.5, nz(w, h, 6, 10))), .42); put("onion", lambda u, v, w, h: mix(flat("f3eedc", w, h), hx("d6cfae"), .6 * ss(0, 1.5, nz(w, h, 6, 11))), .35); put("mustard", lambda u, v, w, h: mix(flat("f2bb14", w, h), hx("d08c08"), .4 * ss(0, 1.5, nz(w, h, 8, 12))), .25)
    put("black", lambda u, v, w, h: grain(flat("1d1e20", w, h), 1, .05), .42); metal_ = lambda c, a, s: (lambda u, v, w, h: mix(mix(flat(c, w, h), hx("2a2c30"), a * ss(.4, 1.8, nz(w, h, 7, s))), hx("dfe6ea"), .5 * ss(1.5, 2.6, nd.gaussian_filter1d(nz(w, h, .8, s + 1), 9 * SC, axis=1) * 3)))
    put("metal", metal_("9ca0a2", .35, 20), .40, .5, None); put("steel", metal_("868e96", .55, 22), lambda u, v, w, h: .30 + .10 * ss(0, 1.5, nz(w, h, 7, 22)), .5, None); wood = lambda u, v, w, h: mix(flat("7a4a28", w, h), hx("3f2212"), .75 * ss(-.2, 1.2, np.sin(u * 26 + 2.2 * nz(w, h, 18, 24)) + .3 * nz(w, h, 1.5, 25))); put("wood", wood, .45, 0, None)
    put("gunbun", lambda u, v, w, h: mix(bun(u, v, w, h), hx("f5bc42"), .45), .38); put("gunchili", lambda u, v, w, h: mix(mix(flat("8a3014", w, h), hx("4a150a"), .7 * ss(0, 1.2, nz(w, h, 4, 27))), hx("f2bb14"), ss(.035, .022, np.abs(v - .5 - .16 * np.sin(u * 40)))), .30, 0, lambda u, v, w, h: .0006 * nz(w, h, 4, 27)); put("gunred", lambda u, v, w, h: mix(mix(flat("b03a20", w, h), hx("7a1c10"), .6 * ss(0, 1.4, nz(w, h, 8, 28))), hx("e87848"), .4 * ss(1., 2., nz(w, h, 5, 29))), .25)
    for k, n in (("phone_cracked", "cracked"), ("phone_glow", "glow"), ("phone_stickers", "stickers")): lit = lambda u, v: ss(.08, .09, u) * ss(.92, .91, u) * ss(.13, .14, v) * ss(.89, .88, v); put(k, lambda u, v, w, h, n=n: phone_pic(w, h, n) * (1 - .75 * lit(u, v) * (n == "glow"))[..., None], .28 if n != "stickers" else .45, 0, None, (lambda u, v, w, h: phone_pic(w, h, "glow") * lit(u, v)[..., None] * .80) if n == "glow" else None)
    put("phone_case", lambda u, v, w, h: grain(flat("33363b", w, h), 1, .05), .40, .3); web = lambda u, v, w, h: grain(mix(flat("2b2a2b", w, h), hx("4a4644"), .55 * ss(.2, 1., np.sin(v * h * 1.1 / SC) * np.sin(u * w * .8 / SC))) * (1 - .25 * ss(.0, 1.6, nz(w, h, 14, 30)))[..., None], 1, .05); put("strap", web, .82, 0, lambda u, v, w, h: .0003 * np.sin(v * h * 1.1 / SC) * np.sin(u * w * .8 / SC))
    can = lambda c, s: (lambda u, v, w, h: grain(mix(mix(flat(c, w, h), hx("7a5a30"), .45 * ss(.1, 1.4, nz(w, h, 26, s))), hx("dcc08a"), .35 * ss(.4, 1.7, nz(w, h, 18, s + 1))) * (1 + .05 * np.sin(u * w * 1.5 / SC) * np.sin(v * h * 1.5 / SC))[..., None], .8, .05, s)); cn = lambda u, v, w, h: .00022 * np.sin(u * w * 1.5 / SC) * np.sin(v * h * 1.5 / SC) + .0010 * nz(w, h, 16, 33); put("pack", can("b98f57", 32), .85, 0, cn)
    def front(u, v, w, h):
        C = can("bf955c", 34)(u, v, w, h); k = 3; im = Image.new("L", (w * k, h * k), 0); d = ImageDraw.Draw(im); f = font(int(h * k * .152)); d.text((w * k * .590, h * k * .525), "PRETENDO", font=f, fill=255, anchor="mm"); d.text((w * k * .590, h * k * .705), "BITCH 2", font=f, fill=255, anchor="mm"); t = F_(im.resize((w, h), Image.LANCZOS)); C = mix(C, hx("33241a"), .92 * t * ss(-2.2, -.6, nz(w, h, 1.6, 36))); q = np.hypot(np.maximum(np.abs(u * 2 - 1) - .45, 0) / .55, np.maximum(np.abs(v * 2 - 1) - .30, 0) / .70); st = bump(q - .84, .012) * (np.sin(np.arctan2(v - .5, u - .5) * 170) > -.2); C = mix(C, hx("5a4224"), .75 * bump(q - .92, .02)); return mix(C, hx("6e5230"), .8 * st)
    put("pack_f", front, .85, 0, cn); put("zip", lambda u, v, w, h: mix(flat("2e2c2c", w, h), hx("a8a8a4"), ss(.16, .13, np.abs(((v if h > w else v) - .5) % 1. - .5)) * 0 + ss(.12, .10, np.abs(u - .30)) * (np.sin(v * 180) > -.1)), .5, lambda u, v, w, h: .7 * ss(.12, .10, np.abs(u - .30)), None)
    put("sling", lambda u, v, w, h: grain(mix(mix(flat("70492a", w, h), hx("3f2614"), .6 * ss(.0, 1.5, nz(w, h, 16, 40))), hx("a87a4c"), .45 * ss(.8, 2., nz(w, h, 8, 41))), .8, .05), .58, 0, lambda u, v, w, h: .0004 * nz(w, h, 2, 42)); put("lens", lambda u, v, w, h: mix(flat("0b0c12", w, h), hx("32457a"), .6 * ss(0, 1.5, nz(w, h, 8, 43))), .08, .2)
    put("joy_b", lambda u, v, w, h: grain(flat("1fa6e0", w, h), 1, .03), .40); put("joy_r", lambda u, v, w, h: grain(flat("e8443c", w, h), 1, .03), .40); put("lan", lambda u, v, w, h: grain(flat("2590d6", w, h), 1, .05) * (1 + .1 * np.sin(v * h * 1.2 / SC))[..., None], .75); gold = lambda u, v, w, h: flat("ffd75a", w, h); put("gold", gold, .35, 0, None, lambda u, v, w, h: flat("ffc440", w, h) * .85)
    def screen(u, v, w, h):
        k = 3; im = blank(w * k, h * k, "10131c"); d = ImageDraw.Draw(im); W, Q = w * k, h * k; d.rectangle((W * .06, Q * .07, W * .94, Q * .93), fill=RGB("3a78d8")); d.rectangle((W * .06, Q * .70, W * .94, Q * .93), fill=RGB("4caf3c")); d.ellipse((W * .70, Q * .13, W * .82, Q * .13 + W * .12), fill=RGB("ffe066")); d.rounded_rectangle((W * .30, Q * .50, W * .58, Q * .68), Q * .08, fill=RGB("e8b060")); d.rounded_rectangle((W * .27, Q * .47, W * .61, Q * .56), Q * .05, fill=RGB("b83a20")); d.text((W * .5, Q * .26), "CHILI KART", font=font(int(Q * .13)), fill=(255, 255, 255), anchor="mm"); return F_(im.resize((w, h), Image.LANCZOS))
    put("screen", lambda u, v, w, h: screen(u, v, w, h) * .3, .15, 0, None, lambda u, v, w, h: screen(u, v, w, h) * .75)
    put("sole", lambda u, v, w, h: mix(mix(mix(flat("d9cfb8", w, h), hx("8d7a5e"), .75 * ss(-.2, 1.5, nz(w, h, 9, 50))), hx("4e4030"), .7 * ss(.8, 2., nz(w, h, 4, 51))), hx("6b5a44"), .7 * bump(v - .47, .030) + .4 * bump(v - .80, .015)), .75, 0, lambda u, v, w, h: -.0010 * bump(v - .47, .03)); put("lace", lambda u, v, w, h: mix(flat("dcd6c6", w, h), hx("8f8470"), .5 * ss(.0, 1.6, nz(w, h, 7, 52))) * (1 + .10 * np.sin(v * h * 1. / SC) * np.sin(u * w / SC))[..., None], .85); put("shoe_in", lambda u, v, w, h: grain(flat("5c4835", w, h), 2, .10), .9)
    put("tongue", lambda u, v, w, h: mix(mix(flat("80603f", w, h), hx("4c3826"), .6 * ss(0, 1.5, nz(w, h, 10, 53))), hx("bfa87e"), ss(.02, .0, np.maximum(np.abs(u - .30) - .16, np.abs(v - .80) - .07))), .85)
    # the sneakers' canvas is painted by position: toe caps, patches, dirt, a hole's rim
    sh = tg == T["shoe"]; f = D["ank"][1] - P[..., 1]; x, z = P[..., 0], P[..., 2]; lx = np.abs(x) - D["ank"][0]; left = x > 0; n1, n2 = fbm(P, 22.), fbm(P, 60., 4.); C = np.broadcast_to(hx("6f5a3e"), P.shape).copy(); C = mix(C, hx("5a5d42"), .55 * ss(-.1, .8, fbm(P, 11., 6.))); C = np.where(left[..., None], mix(C, hx("74452f"), .55), C); C = mix(C, hx("9c4f3a"), .75 * ss(.50, .62, fbm(P, 17., 11.))); C = mix(C, hx("382a1c"), .55 * ss(.1, 1., n2)); C = mix(C, hx("a08a66"), .40 * ss(.3, 1., n1)); wv = np.sin(uu * N * 1.6 / SC) * np.sin(vv * N * 1.6 / SC); C = C * (1 + .06 * wv)[..., None]; HH = .00020 * wv + .0006 * n2
    cap = ss(.0012, -.0012, .158 - .012 * bump(lx, .03) * -1 - f + 6. * lx * lx * -1) * (z < .09); C3 = mix(mix(np.broadcast_to(hx("dbcfb2"), P.shape), hx("9a8462"), .75 * ss(-.1, 1., n1)), hx("5a4632"), .6 * ss(.35, 1.1, n2)); tear = ss(.0095, .0075, np.hypot(lx + .010, (f - .200) * 1.4) + .003 * noise(P, 300.)); C3 = mix(C3, hx("5e2f1e"), tear * ~left); C = mix(C, C3, cap); HH = HH * (1 - .8 * cap) + .0012 * cap; cl = np.abs(.158 + .012 * bump(lx, .03) - f - 6. * lx * lx); C = mix(C, hx("33271a"), .65 * bump(cl - .002, .0016) * (z < .09)); side = np.abs(np.abs(lx) - .031) ; q = bump(f - (.045 + (z - .05) * .9), .0014) * (f > .03) * (f < .09) * (z < .12); C = mix(C, hx("c9b48c"), .6 * q * (np.sin(z * 2600) > -.3)); C = mix(C, hx("3a2c1e"), .55 * ss(.052, .040, z)); A = np.where(sh[..., None], C, A); R = np.where(sh, .86 - .2 * cap, R); H = np.where(sh, HH, H); M = np.where(sh, 0, M)
    a_ = np.where(np.isin(tg, [T["shoe"]]), ao, 1.)      # only the shoes own their texels; the other props share theirs
    A = A * (.42 + .58 * ss(.02, .85, a_))[..., None]; out("acc", A, normal(H, np.maximum(px, .00015), None, .8), a_, R, M, N); save("acc_emit", E, N // 2)


for w in WHAT: globals()[w]()

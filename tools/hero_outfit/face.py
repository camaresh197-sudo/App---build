"""python3 face.py OUTDIR : the hero's painted skin (over the head mesh's own spherical UVs), eye, brow and mustache textures. head.npz = the head mesh of hero3d.gd (dump_head.gd)."""
import sys
from concurrent.futures import ThreadPoolExecutor
from lib import *
OUT = sys.argv[1]; D = np.load(HERE + "/head.npz"); V, UV = D["v"].astype(float), D["uv"].astype(float); SEG = 256; R_ = (len(V) - 2) // SEG; rng = np.random.default_rng(8); pi = np.pi
def sculpt(P):      # = _sculpt() in hero3d.gd: the bones under the face
    x, y, z = [P[..., i].copy() for i in range(3)]; ax = np.abs(x); G = lambda cx, cy, sx, sy: np.exp(-((ax - cx) / sx) ** 2 - ((y - cy) / sy) ** 2)
    def seg(a0, b0, a1, b1, w): d = np.array([a1 - a0, b1 - b0]); u = np.clip(((ax - a0) * d[0] + (y - b0) * d[1]) / (d @ d), 0, 1); return np.exp(-((ax - a0 - u * d[0]) ** 2 + (y - b0 - u * d[1]) ** 2) / w ** 2)
    fr = ss(.0, .045, z); m = fr * (1 - np.exp(-(((ax - .0415) / .030) ** 2 + ((y - .045) / .022) ** 2) ** 2)); sd = ss(-.02, .03, z) * ss(.030, .060, ax)
    dz = .0038 * seg(.044, .004, .074, .020, .0185) * m - .0062 * seg(.056, -.034, .066, -.056, .020) * m - .0024 * G(.074, .072, .020, .022) * m + .0030 * seg(.016, .067, .060, .072, .011) * m - .0018 * G(0, .052, .012, .013) * fr - .0030 * G(.021, .038, .0075, .012) * fr + (.0045 * G(0, -.103, .019, .014) + .0022 * G(.017, -.106, .011, .011) - .0030 * G(0, -.0835, .024, .0062) - .0014 * G(0, -.105, .0032, .010)) * fr - .0007 * seg(.029, -.028, .036, -.048, .0085) * m - .0015 * G(0, -.036, .0034, .008) * fr + .0008 * G(.0055, -.036, .0026, .008) * fr
    dx = .0034 * seg(.050, .010, .082, .026, .022) * sd - .0058 * G(.080, -.045, .030, .028) * sd - .0040 * G(.090, .072, .030, .022) * sd - ax * .165 * ss(-.030, -.112, y) * ss(-.02, .04, z) * ss(.012, .05, ax) + .0040 * G(.074, -.075, .016, .016) * ss(-.045, -.01, z) * (1 - ss(.02, .05, z)); k = z >= -.03; return np.stack([x + np.sign(x) * dx * k, y, z + dz * k], -1)
V = sculpt(V)
def save(n, a): Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save("%s/%s.png" % (OUT, n), optimize=True)
def skin(W=2048, H=2048):
    g = V[1:-1].reshape(R_, SEG, 3); ph = UV[1:-1, 1].reshape(R_, SEG)[:, 0]; th = UV[1:-1, 0].reshape(R_, SEG)[0]; g = np.concatenate([np.repeat(V[:1][None], SEG, 1), g, np.repeat(V[-1:][None], SEG, 1)]); ph = np.r_[0, ph, 1]; g = np.concatenate([g[:, -2:], g, g[:, :2]], 1); th = np.r_[th[-2:] - 1, th, th[:2] + 1]
    r = np.interp((np.arange(H) + .5) / H, ph, np.arange(len(ph))); c = np.interp((np.arange(W) + .5) / W, th, np.arange(len(th))); RR, CC = np.meshgrid(r, c, indexing="ij"); P = np.stack([nd.map_coordinates(g[..., i], [RR, CC], order=1) for i in range(3)], -1); P = nd.gaussian_filter(P, (1.5, 1.5, 0), mode=("nearest", "wrap", "nearest"))
    x, y, z = [P[..., i] for i in range(3)]; ax = np.abs(x); fr = ss(.0, .035, z); a = np.ones(P.shape) * .965; h = 0 * x; ro = .56 + 0 * x
    n1, n2 = fbm(P, 26), fbm(P, 70); a = a * (1 + .035 * n1 + .035 * n2)[..., None]; n3, n4 = fbm(P, 170), fbm(P, 330); face_ = ss(.0, .03, z) * ss(.15, .11, y)
    blob = lambda cx, cy, sx, sy: np.exp(-((ax - cx) / sx) ** 2 - ((y - cy) / sy) ** 2) * fr
    def tone(w, c): nonlocal a; a = a * (1 - np.clip(w, 0, 1)[..., None] * (1 - A(c)))
    tone(.42 * blob(.047, -.004, .022, .018) * (1 + .3 * n2), (1.0, .86, .82)); tone(.4 * blob(0, .0, .012, .014), (1.0, .86, .82)); tone(.35 * blob(.085, .03, .03, .05), (.95, .92, .91))
    tone(np.clip(.5 + .9 * n2 + .5 * n3, 0, 1) * .30 * face_, (.97, .84, .78)); tone(np.clip(.9 * n1 - .7 * n3, 0, 1) * .22 * face_, (.86, .84, .80))      # blood and sun under the skin: uneven, as real skin is ("way too smooth", user, 2026-12-22)
    hol = np.exp(-(((ax - .066) * .80 + (y + .046) * .60) / .020) ** 2 - (((y + .046) * .80 - (ax - .066) * .60) / .013) ** 2) * fr; tone(.62 * hol, (.80, .72, .68)); tone(.55 * blob(.0215, .040, .008, .013), (.76, .62, .58)); tone(.50 * blob(0, -.0835, .022, .0055), (.80, .72, .68)); tone(.45 * blob(.078, .068, .016, .024), (.84, .78, .75)); a = a * (1 + .07 * blob(.056, .006, .020, .010) + .07 * blob(0, .030, .0045, .022) + .06 * blob(0, -.104, .012, .008) + .05 * blob(.034, .072, .018, .006))[..., None]; a = a * (1 + .07 * blob(.060, -.012, .020, .009) + .05 * blob(0, .09, .035, .02) - .10 * blob(0, -.0655, .016, .0045) - .07 * blob(.092, .055, .016, .03))[..., None]      # the hollow under the cheekbone, light on the bone and the forehead, shade under the lip and at the temple      # cheeks, nose, temples
    ro -= .03 * blob(0, .01, .016, .03) + .08 * blob(0, .105, .035, .02) + .06 * blob(.045, .008, .018, .010) - .06 * n2
    area = np.linalg.norm(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)), axis=2); front = (z > -.06) & (y < .14)
    def dots(n, wt, r0, r1):                                                                                 # n round dots spread by real area (the texture is stretched over the head), radius r0..r1 -> 0..1
        q = (wt * area * front).ravel(); i = rng.choice(q.size, n, p=q / q.sum()); m = front & (nd.maximum_filter(wt, 9) > .002); o = np.zeros((H, W)); rd = rng.uniform(r0, r1, n); d, k = cKDTree(P.reshape(-1, 3)[i]).query(P[m], distance_upper_bound=r1 * 1.3, workers=2); ok = np.isfinite(d); v = np.zeros(len(d)); v[ok] = ss(1.25, .35, d[ok] / rd[k[ok]]); o[m] = v; return o
    N1 = nd.gaussian_filter(rng.normal(size=(H, W)), 1.6, mode="wrap"); N1 /= N1.std(); zone = np.clip(.40 + .9 * blob(0, .0, .03, .02) + .7 * blob(.035, .0, .025, .025) + .4 * blob(0, .1, .06, .03), 0, 1.4)
    pore = dots(42000, .25 * fr + zone * fr, .00022, .00042); big = dots(5200, (.10 * face_ + blob(0, -.004, .018, .016) + .8 * blob(.032, -.012, .020, .018)) * fr + 1e-9, .00034, .00060)
    h += -.00007 * pore * zone - .00011 * big + .000020 * N1 + face_ * (.00016 * n3 + .00011 * n4); a = a * (1 - .06 * pore * zone)[..., None] * (1 - .07 * big)[..., None] * (1 + .030 * n4 * face_)[..., None]; ro += .05 * n3 * face_ + .06 * pore * zone
    def line(pts, w, d, k=1., mir=True, soft=1.):                                                                            # a crease on the front of the face
        nonlocal h, a
        q = PC(np.arange(len(pts)), A(pts, float))(np.linspace(0, len(pts) - 1, 160)); t = np.linspace(0, 1, 160); fade = np.sin(pi * np.clip(t * .94 + .03, 0, 1)) ** .7; m = (y > q[:, 1].min() - .01) & (y < q[:, 1].max() + .01) & (z > .015) & (ax < np.abs(q[:, 0]).max() + .01); X = ax if mir else x; e, i = cKDTree(q).query(np.stack([X[m], y[m]], 1), distance_upper_bound=.008); ok = np.isfinite(e); e = np.where(ok, e, 1.); f = fade[np.where(ok, i, 0)]; c = g2(e, w) * f; h[m] -= d * c - .35 * d * g2(e - 2.0 * w, w * 1.1) * f; a[m] *= (1 - .20 * k * c)[:, None] * [1, 1.0, 1.0] 
    line([(.0225, -.012), (.0285, -.021), (.0335, -.030)], .0022, .00016, .25); line([(.020, .0635), (.032, .0700), (.050, .0705), (.064, .0600)], .0007, .00012, .4)      # he is about 30: a hint of the smile fold and the lid crease, no wrinkles (user, 2026-12-22)
    # the lips: centered at x=0 matching LIP_XC=0 in hero3d.gd (the red itself is the head's vertex colour)
    u = x / .0307; au = np.abs(u); dl = y + .0455; q1 = np.clip(1 - u * u, 0, 1); hu = np.maximum(.0012, .0060 * q1 ** .55 + .0013 * g2(au - .20, .10 * .7071) - .0011 * g2(u, .075 * .7071)); hl = np.maximum(.0015, .0090 * q1 ** .65); v = np.where(dl >= 0, dl / hu, -dl / hl); lip = ss(1.10, .92, v) * ss(1.05, .97, au) * fr
    cr = np.sin(x * 2 * pi / .0017 + 1.6 * np.sin(x * 700) + 1.2 * n2) * (.5 + .5 * n1); h += .00004 * cr * lip * ss(.05, .3, v); a = a * (1 + .035 * cr * lip)[..., None]; low = (dl < 0) * lip
    a = a * (1 + .10 * low * g2(v - .42, .20) * ss(.9, .2, au) - .16 * lip * ss(.75, 1.0, v) - .30 * lip * ss(.22, .0, v) - .06 * (dl >= 0) * lip)[..., None]; ro = ro - .06 * lip - .07 * low * g2(v - .45, .2)
    # nose: the groove round each wing, a warm tip, shine along the bridge
    wing = np.hypot((ax - .0115) / .0092, (y + .0165) / .0098); al_ = g2(wing - 1.10, .20) * ss(-.024, -.018, y) * ss(.004, .010, ax) * fr; a = a * (1 - .09 * al_)[..., None]; tone(.38 * blob(0, -.012, .012, .008), (1.0, .80, .74)); ro -= .05 * blob(0, -.010, .009, .007)
    # shave shadow: every dot a cut hair
    jaw = ss(-.020, -.040, y) * ss(-.165, -.125, y) * ss(-.035, .01, z) * (1 - ss(.055, .085, ax) * ss(-.075, -.05, y)); side = g2(ax - .118 * 0 - ax, 1) * ss(.02, -.03, y) * ss(-.09, -.05, y) * ss(-.045, -.02, z) * ss(.03, .0, z); beard = np.clip(jaw + .7 * side, 0, 1) * (1 - lip) * (1 - .75 * g2(ax - .030, .010) * g2(y + .078, .012)); d2 = dots(15000, beard + 1e-9, .00020, .00034); a = a * (1 - A((.12, .10, .085)) * (beard * (1 + .35 * n2))[..., None]) * (1 - .50 * d2)[..., None]; h += .00005 * d2
    for cx, cy, r in ((.036, -.021, .0010),): w = np.exp(-(((x - cx) ** 2 + (y - cy) ** 2) / r ** 2) ** 2) * fr; tone(w, (.42, .34, .32)); h += .00025 * w                               # moles
    fk = dots(420, (blob(.045, .0, .030, .018) + blob(0, .004, .014, .014) + .4 * blob(.03, .10, .05, .02)) * fr + 1e-9, .0005, .0011); tone(.18 * fk, (.78, .66, .60))
    # the scalp under the hair: dark roots with a softer feathered hairline (no harsh cut edge under hair_top)
    hl, ph = hairline(P); rag = .0035 * fbm(P, 420) + .0025 * fbm(P, 900); fade = np.interp(ph, [0, 55, 75, 100, 180], [.012, .015, .016, .040, .050]); k = ss(-.003, fade, hl + rag) ** .85; sk = nd.gaussian_filter(rng.normal(size=(H, W)), (7, .8), mode="wrap"); sk /= sk.std(); k = np.clip(k * (1 + .22 * sk * (1 - .6 * k)), 0, 1) * ss(-.13, -.10, y); a = a * (1 - k)[..., None] + k[..., None] * A((.150, .140, .165)) * (1 + .25 * sk)[..., None]; h = h * (1 - k) + .00004 * sk * k; ro = ro * (1 - k) + .62 * k
    sm = lambda q: nd.gaussian_filter(q, 9, mode=("nearest", "wrap")); dx = np.maximum(sm(np.linalg.norm(np.gradient(P, axis=1), axis=2)), 1.6e-4); dy = np.maximum(sm(np.linalg.norm(np.gradient(P, axis=0), axis=2)), 1.6e-4); n = unit(np.stack([-np.gradient(h, axis=1) / dx, np.gradient(h, axis=0) / dy, np.ones_like(h)], -1)); fade = (ss(0, .06, (np.arange(H) + .5) / H) * ss(1, .94, (np.arange(H) + .5) / H))[:, None, None]; n = unit(n * [1, 1, 1] * np.concatenate([fade * np.ones((1, 1, 2)), np.ones((H, 1, 1))], -1)); save("hero_face_albedo", a); save("hero_face_normal", n * .5 + .5); save("hero_face_rough", np.repeat(ro[::4, ::4, None], 3, 2)); print("skin", a.mean().round(3))
def hairs(name, W, H, n, slant, curl, edge, c0, c1, tip):
    """a ribbon of hair: u = along it, v = across (0 = lower edge). alpha = real strands past a solid middle"""
    al = np.zeros((H, W)); he = np.zeros((H, W)); sh = np.zeros((H, W)); u = np.linspace(0, 1, 40)
    for k in np.argsort(rng.random(n)):
        t0 = rng.uniform(-.10, .97); v0 = rng.normal(.5, .20); L = rng.uniform(.10, .26) * (1 - .35 * max(t0, 0)); sl = slant * (1 - t0) * rng.uniform(.4, 1.4) + rng.normal(0, .10); X = (t0 + L * u) * W; Y = (1 - np.clip(v0, .12, .88) - sl * .5 * u - curl * u ** 2 * rng.uniform(-1, 1)) * H; w = rng.uniform(.8, 1.7) * (1 - .85 * u ** 1.6); b = rng.uniform(.2, 1)
        for x, y, r in zip(np.interp(np.linspace(0, 1, 160), u, X), np.interp(np.linspace(0, 1, 160), u, Y), np.interp(np.linspace(0, 1, 160), u, w)):
            i0, i1, j0, j1 = int(y - r - 1), int(y + r + 2), int(x - r - 1), int(x + r + 2)
            if i0 < 0 or j0 < 0 or i1 > H or j1 > W: continue
            yy, xx = np.ogrid[i0:i1, j0:j1]; d = np.sqrt((yy + .5 - y) ** 2 + (xx + .5 - x) ** 2); c = np.clip(r - d + .5, 0, 1); q = al[i0:i1, j0:j1]; np.maximum(q, c, out=q); m = c > .4; he[i0:i1, j0:j1][m] = b + .5 * np.clip(1 - d / max(r, .5), 0, 1)[m]; sh[i0:i1, j0:j1][m] = b
    v = (np.arange(H) + .5) / H; uu = (np.arange(W) + .5) / W; core = ss(edge, edge * .55, np.abs(v - .5))[:, None] * ss(tip * .4, tip * 1.6, uu)[None]; al = np.maximum(al, core); col = mix(np.broadcast_to(c0, (H, W, 3)), c1, sh * .9); hh = nd.gaussian_filter(he, .7) * 1.5; n_ = unit(np.stack([-np.gradient(hh, axis=1), np.gradient(hh, axis=0), np.ones_like(hh)], -1)); save(name, np.concatenate([col, al[..., None]], -1)); save(name + "_n", n_ * .5 + .5); print(name)
def eye():
    N = 256; y, x = (np.mgrid[0:N, 0:N] + .5) / N * 2 - 1; r = np.hypot(x, y); a = np.arctan2(y, x); f = sum(np.sin(a * k + 2.3 * np.sin(a * (k // 7) + k) + r * q) for k, q in ((37, 3), (61, -5), (97, 6), (23, 2))) / 4; cr = .40 + .035 * np.sin(a * 9 + 1) + .02 * np.sin(a * 23); c = mix(np.broadcast_to(srgb("7a431c"), (N, N, 3)), srgb("dca14e"), np.clip(.45 + .7 * f, 0, 1) * ss(.95, .45, r)); c = mix(c, srgb("f4cd80"), .8 * g2(r - cr, .07) * (.7 + .5 * f)); c = mix(c, srgb("4a2410"), .55 * g2(r - cr - .10, .035)); c = mix(c, srgb("4a2410"), .7 * ss(.70, .93, r)); c = mix(c, srgb("1d0e06"), ss(.87, .985, r)); c = mix(c, srgb("fff0cf"), .22 * ss(.2, .9, -y * -1) * (r > .4) * ss(.9, .6, r)); c = mix(c, srgb("060302"), ss(.355, .325, r)); save("hero_iris", c)
    H, W = 256, 512; v, u = np.mgrid[0:H, 0:W]; v = (v + .5) / H; u = (u + .5) / W; du = (u + .5) % 1 - .5; ang = np.hypot(du * 2 * pi, (v - .5) * pi); c = np.ones((H, W, 3)) * srgb("f6f1e8"); c = mix(c, srgb("e3b3a2"), .6 * ss(.85, 1.5, ang)); q = np.zeros((H, W)); m = 16
    for k in range(m):
        s = 1 if k % 2 else -1; p = np.array([s * rng.uniform(1.25, 1.5), rng.uniform(-.55, .55)]); d = np.array([-s, -.35 * p[1]])
        for _ in range(110):
            d = d + rng.normal(0, .30, 2); d /= np.linalg.norm(d); d[0] = -s * abs(d[0]); p = p + d * .008; i, j = int((p[1] / pi + .5) * H) % H, int((p[0] / (2 * pi)) * W) % W; q[i, j] = 1
            if abs(p[0]) < .66: break
    q = np.clip(nd.gaussian_filter(q, .7) * 2.6, 0, 1); c = mix(c, srgb("c86a5c"), .10 * q); c = c * (1 - .22 * ss(.10, .32, .5 - v) )[..., None]; save("hero_sclera", c); print("eye")
def lid():
    """the skin round the eye socket (right eye; the left is its mirror): normal, how far the lid shell stands proud of the skin, skin uv for both sides"""
    import json
    from scipy.interpolate import griddata
    N = 56; E = .034; ex, ey, ez = .0415, .045, .0626; g = (np.arange(N) + .5) / N * 2 * E - E; X, Y = np.meshgrid(g, g); m = V[:, 2] > .01; q = np.stack([X + ex, Y + ey], -1); Z = griddata(V[m][:, :2], V[m][:, 2], q, "linear"); n = unit(np.stack([-np.gradient(Z, g, axis=1), -np.gradient(Z, g, axis=0), np.ones_like(Z)], -1)); R = .0272; d = np.sqrt(np.maximum(R * R - X ** 2 - Y ** 2, 0)); pr = np.where(X ** 2 + Y ** 2 < R * R, ez + d - Z, -.004); out = [n[..., 0], n[..., 1], n[..., 2], pr * 100]
    for s in (1, -1): out += [griddata(V[m][:, :2], UV[m][:, i], q * [s, 1], "linear") for i in (0, 1)]
    json.dump({"n": N, "e": E, "d": np.stack(out, -1).round(4).reshape(-1).tolist()}, open(OUT + "/hero_lid.json", "w")); print("lid", np.isnan(np.stack(out)).sum(), pr.max())
if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor as E
    with E(4) as ex: [f.result() for f in (ex.submit(skin), ex.submit(hairs, "hero_brow", 512, 128, 420, .55, .10, .20, srgb("120b07"), srgb("4a3323"), .11), ex.submit(hairs, "hero_must", 512, 160, 620, -.25, .10, .30, srgb("0f0906"), srgb("463022"), .02), ex.submit(eye), ex.submit(lid))]

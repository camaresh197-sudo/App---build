"""Stage 2: python3 tex.py OUTDIR -> body and cloth atlases (albedo, normal, orm), 2048 px."""
import sys, numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from rig import *
S = 2048; out = sys.argv[1]; rng = np.random.default_rng(9)
def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def noise(h, w, cx, cy, o=4, seed=0, wrap=True):
    """fractal value noise, cx x cy cells, tiles across x"""
    r = np.random.default_rng(seed); z = np.zeros((h, w)); amp = 1; tot = 0
    for k in range(o):
        gx, gy = int(cx * 2 ** k), int(cy * 2 ** k); g = r.random((gy + 3, gx)); g = np.hstack([g, g[:, :3]]); X, Y = np.meshgrid(np.arange(w) / w * gx, np.arange(h) / h * gy); z += amp * map_coordinates(g, [Y + 1, X], order=2, mode="nearest"); tot += amp; amp *= .5
    return z / tot
def mix(a, b, t): return np.asarray(a, float) * (1 - t[..., None]) + np.asarray(b, float) * t[..., None]
C = lambda h: np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255
def nmap(H, k):
    """height in pixels -> OpenGL normal (y up)"""
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / 2 * k; gy = np.gradient(H, axis=0) * k; n = np.stack([-gx, gy, np.ones_like(H)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); return n * .5 + .5
save = lambda a, n: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(f"{out}/{n}.png")

# ------------------------------------------------ fried tortilla: x = round the roll (.848 m), y = height (1.575 m), v up
h, w = S, S; vv = 1 - (np.arange(h) + .5) / h; uu = (np.arange(w) + .5) / w; U, V = np.meshgrid(uu, vv); y = .425 + V * 1.575; a = (U * 2 - 1) * np.pi * .135
big = noise(h, w, 4, 7, 4, 1); mid = noise(h, w, 13, 24, 4, 2); fine = noise(h, w, 90, 170, 3, 3); grain = noise(h, w, 300, 560, 2, 4)
c = mix(C("f0bf62"), C("d58c30"), ss(.34, .66, .6 * big + .4 * mid)); c = mix(c, C("b8651c"), .75 * ss(.54, .74, .55 * mid + .45 * big)); c = mix(c, C("f9dc94"), .50 * ss(.56, .70, noise(h, w, 9, 15, 3, 5)))
H = (mid - .5) * 5 + (fine - .5) * 2.2 + (grain - .5) * .9
# blisters: raised, toasted on top, dark rim
n = 520; bx, by = rng.random(n) * w, rng.random(n) * h; br = np.clip(rng.lognormal(2.35, .55, n), 4, 46); bl, rim, tst = np.zeros((h, w)), np.zeros((h, w)), np.zeros((h, w)); face = lambda X, Y: abs((X / w * 2 - 1) * .424) < .085 and 1.43 < .425 + (1 - Y / h) * 1.575 < 1.75
for X, Y, r in zip(bx, by, br):
    if face(X, Y): r = min(r, 8)
    m = int(r * 2) + 2; ys = np.arange(max(0, int(Y) - m), min(h, int(Y) + m)); xs = np.arange(int(X) - m, int(X) + m); q, p = np.meshgrid(xs - X, ys - Y); an = np.arctan2(p, q * .8); d = np.hypot(q * .80, p) / (r * (1 + .16 * np.sin(3 * an + X) + .10 * np.sin(5 * an + Y))); ix = np.ix_(ys, xs % w)
    bl[ix] = np.maximum(bl[ix], np.sqrt(np.clip(1 - d ** 2, 0, 1)) * min(1, r / 18)); rim[ix] = np.maximum(rim[ix], np.exp(-((d - 1.0) / .16) ** 2)); tst[ix] = np.maximum(tst[ix], ss(1.05, .25, d) * rng.uniform(.25, 1))
H += bl * 7.5 - rim * 1.6; c = mix(c, C("8a4413"), .62 * tst * ss(.30, .60, mid + .1)); c = mix(c, C("a85c1c"), .38 * rim)
sp = noise(h, w, 210, 400, 2, 8); c = mix(c, C("8a4a18"), .40 * ss(.74, .84, sp))
ends = np.maximum(ss(1.90, 2.0, y + (mid - .5) * .07), ss(.51, .425, y + (mid - .5) * .07)); c = mix(c, C("8f4a14"), .70 * ends); c = mix(c, C("4a2208"), .55 * np.maximum(ss(1.965, 2.0, y + (fine - .5) * .03), ss(.455, .425, y + (fine - .5) * .03)))
c = c * (.95 + .09 * grain[..., None]); c = c * (.96 + .08 * fine[..., None])
X = np.abs(a) / .056; yl = MOUTH + .011 * (X ** 2 - .45); lip = ss(1.18, .92, X) * np.exp(-(((y - yl) / .0165) ** 4)); c = mix(c, C("b4562c"), .72 * lip); H = H * (1 - .8 * lip)
ck = np.exp(-((np.abs(a) - .098) / .024) ** 2 - ((y - 1.588) / .022) ** 2) + .8 * np.exp(-(a / .024) ** 2 - ((y - 1.606) / .022) ** 2); c = mix(c, C("cf5f2c"), .42 * np.clip(ck, 0, 1))
save(c, "body_albedo"); save(nmap(gaussian_filter(H, .8, mode=("nearest", "wrap")), .34), "body_normal")
ro = .50 + .22 * (mid - .5) - .10 * bl + .10 * grain - .12 * lip; save(np.stack([1 - .35 * rim * .5, ro, 0 * ro], -1), "body_orm")

# ------------------------------------------------ cloth atlas
A = np.full((S, S, 3), .5); N = np.zeros((S, S)); R = np.full((S, S), .8); M = np.zeros((S, S)); NK = np.ones((S, S))
def put(name, f):
    x0, y0, x1, y1 = RECT[name]; w_, h_ = x1 - x0, y1 - y0; p = 6; u = np.clip((np.arange(w_) + .5 - p) / (w_ - 2 * p), 0, 1); v = 1 - np.clip((np.arange(h_) + .5 - p) / (h_ - 2 * p), 0, 1); U, V = np.meshgrid(u, v); alb, hgt, rgh, met = f(U, V, h_, w_); s = np.s_[y0:y1, x0:x1]
    A[s] = np.broadcast_to(alb, (h_, w_, 3)); N[s] = hgt; R[s] = rgh; M[s] = met; gx = np.gradient(np.broadcast_to(hgt, (h_, w_)).astype(float), axis=1); gy = np.gradient(np.broadcast_to(hgt, (h_, w_)).astype(float), axis=0); q = np.stack([-gx, gy, np.ones((h_, w_))], -1); NM[s] = q / np.linalg.norm(q, axis=-1, keepdims=True)
NM = np.zeros((S, S, 3)); NM[..., 2] = 1
def f_hat(U, V, h, w):                                                   # v: 0 crown top .. 1 brim edge
    a, l = U * 2 * np.pi, V; weave = np.sin(a * 110 + np.pi * np.floor(l * 150)) * .5 + np.sin(l * 150 * np.pi * 2) * .5; n1 = noise(h, w, 12, 10, 4, 21); c = mix(C("e2bd6c"), C("b98a3c"), ss(.35, .7, n1)); c = c * (.90 + .10 * weave[..., None]); wob = (n1 - .5) * .008
    for lo, hi, col in ((.10, .155, "a3231b"), (.21, .265, "a3231b"), (.32, .375, "a3231b"), (.625, .675, "a3231b"), (.735, .785, "a3231b"), (.845, .895, "a3231b"), (.170, .182, "245b35"), (.280, .292, "245b35"), (.690, .702, "245b35"), (.800, .812, "245b35")): m = ss(lo - .003, lo + .003, l + wob) * ss(hi + .003, hi - .003, l + wob); c = mix(c, C(col) * (.84 + .16 * weave[..., None]), .94 * m)
    return c, weave * .75 + n1 * 3, .82 - .05 * weave, 0
put("hat", f_hat)
def f_vest(U, V, h, w):                                                  # v: 1 at the shoulders in GEO order 0 -> see flip in export
    t = V; tw = np.sin((U * w * .9 + V * h * .9) * .9) * .5; n1 = noise(h, w, 10, 5, 4, 31); c = mix(C("231c22"), C("382c34"), ss(.3, .7, n1)) * (.90 + .10 * tw[..., None]); H = tw * .35 + n1 * 2; e = np.minimum(U, 1 - U)
    def braid(d, r=.5): return ss(1, .6, np.abs(d) / r)
    g = np.zeros_like(U); fr = 26; ph = (U * fr) % 1 - .5; yy = (t - .74) / .10                # row of loops above the hem
    d = np.abs(np.hypot(ph * 1.15, yy * .5) - .33); g = np.maximum(g, ss(.075, .035, d) * (np.abs(yy) < .95)); g = np.maximum(g, ss(.10, .06, np.hypot(ph, yy * .43)))
    g = np.maximum(g, ss(.007, .004, np.abs(t - .665))); g = np.maximum(g, ss(.007, .004, np.abs(t - .82)))
    e2 = (e - .055) / .030; q = (t * 13) % 1 - .5; d = np.abs(np.hypot(q, e2 * .42) - .32); g = np.maximum(g, ss(.085, .04, d) * (t < .64) * (t > .06) * (np.abs(e2) < 1.0)); g = np.maximum(g, ss(.0042, .0022, np.abs(e - .092)) * (t < .665))
    th = .85 + .15 * np.sin((U * w + V * h) * 1.1); c = mix(c, C("d9a534") * th[..., None], g); return c, H + g * 2.6, .82 - .36 * g, .55 * g
put("vest", f_vest)
def f_lin(U, V, h, w): n1 = noise(h, w, 6, 4, 3, 41); s = np.sin(U * 260) * .5; return mix(C("7c1518"), C("a8242a"), n1) * (.94 + .06 * s[..., None]), n1 * 2, .45, 0
put("lining", f_lin)
def leather(c0, c1, seed, k=1.0):
    def f(U, V, h, w): n1 = noise(h, w, 7, 7, 4, seed); g = noise(h, w, 60, 60, 2, seed + 1); cr = ss(.44, .40, noise(h, w, 22, 22, 2, seed + 2)); return mix(C(c0), C(c1), ss(.3, .7, n1)) * (.86 + .22 * g[..., None]) * (1 - .18 * cr[..., None]), (g * 2.2 + n1 * 3 - cr) * k, .50 + .2 * (g - .5), 0
    return f
def f_boot(U, V, h, w):                                                  # side view: u = heel..toe, v = ground..top
    c, H, r, _ = leather("6b3414", "934d20", 51, .6)(U, V, h, w); z = U * .32 - .085; y = V * .345; r = r * np.ones_like(U); st = np.zeros_like(U)
    def line(d, wd=.0011): return np.exp(-(d / wd) ** 2)
    for k in range(3): st = np.maximum(st, line(np.abs(z + .004) - (.040 - .010 * k) * np.sqrt(np.clip(np.sin(np.pi * np.clip((y - .155) / .125, 0, 1)), 0, 1)) + 1e9 * ((y < .155) | (y > .28)) * 0 + ((y < .158) | (y > .277)) * 1))
    toe = ss(.105, .125, z); st = np.maximum(st, line(z - .118 - .22 * (y - .05) ** 1 * 0 - .010 * np.cos((y - .045) * 90), .0012)); st = np.maximum(st, line(z - .124 - .010 * np.cos((y - .045) * 90), .0012)); cap_ = ss(.121, .124, z - .010 * np.cos((y - .045) * 90)); hc = ss(-.030, -.033, z + .012 * np.cos(y * 60)) * (y < .115)
    c = mix(c, c * .62, np.clip(cap_ + hc, 0, 1)); dash = .5 + .5 * np.sign(np.sin((z + y) * 1500)); c = mix(c, C("e8c77c"), .90 * st * (.35 + .65 * dash)); c = c * (.80 + .20 * ss(0, .07, y))[..., None]; return c, H + st * 1.2 + 2.0 * np.clip(cap_ + hc, 0, 1), r - .08 * cap_, 0
put("boot", f_boot)
def f_lea(U, V, h, w): c, H, r, _ = leather("1b1512", "2e241d", 61, .45)(U, V, h, w); e = np.minimum(V, 1 - V); s = np.exp(-((e - .16) / .016) ** 2) * (np.sin(U * 420) > -.3); return mix(c, C("a98d5c"), .75 * s), H + s * 1.6, r - .06, 0
put("leather", f_lea)
def f_eye(U, V, h, w):
    x, y_ = U - .5, V - .5; r = np.hypot(x, y_) / .5 * 180; an = np.arctan2(y_, x); fib = noise(h, w, 8, 8, 4, 71); c = np.ones((h, w, 3)) * C("f7f3e6"); vein = ss(.022, .0, np.abs(noise(h, w, 9, 9, 4, 72) - .5)) * ss(48, 120, r); c = mix(c, C("cf4a3e"), .55 * vein); c = mix(c, C("e6cdb0"), .5 * ss(60, 130, r))
    ir = .5 + .5 * np.sin(an * 38 + 6 * fib); ic = mix(C("5a3012"), C("a86a26"), ir * ss(26, 12, r)); c = mix(c, ic, ss(27.5, 26, r)); c = mix(c, C("1d0f06"), ss(3.0, 1.2, np.abs(r - 26.0)) * .85); c = mix(c, C("060404"), ss(14.6, 13.4, r)); return c, 0 * U, np.where(r < 60, .06, .14), 0
put("eye", f_eye)
def f_sta(U, V, h, w): s = noise(h, w, 70, 3, 3, 81); s2 = noise(h, w, 24, 2, 2, 82); return mix(C("150d0a"), C("4a3022"), ss(.35, .75, .6 * s + .4 * s2)), s * 5.5 + s2 * 4, .46 + .15 * s, 0
put("stache", f_sta)
def f_glo(U, V, h, w): t = noise(h, w, 100, 100, 2, 91); n1 = noise(h, w, 6, 6, 3, 92); return mix(C("ebe7dc"), C("cfc8b8"), ss(.45, .8, n1)) * (.97 + .04 * t[..., None]), t * .35 + n1 * .8, .78, 0
put("glove", f_glo); put("white", f_glo)
def f_meat(U, V, h, w): s = noise(h, w, 34, 4, 3, 101); n1 = noise(h, w, 5, 5, 3, 102); return mix(mix(C("5a2611"), C("9c5024"), ss(.3, .7, s)), C("c47a3a"), .5 * ss(.6, .8, n1)), s * 5, .42, 0
put("meat", f_meat)
def f_let(U, V, h, w): n1 = noise(h, w, 8, 8, 4, 111); return mix(mix(C("3f8a26"), C("9fce4c"), ss(.3, .7, n1)), C("e6f0b4"), .7 * ss(.10, .0, np.abs(U - .5))), n1 * 5, .45, 0
put("lettuce", f_let)
put("cheese", lambda U, V, h, w: (mix(C("f2a51e"), C("ffc94a"), noise(h, w, 5, 5, 3, 121)), noise(h, w, 12, 12, 3, 122) * 2, .40, 0))
def f_bed(U, V, h, w): n1 = noise(h, w, 22, 22, 3, 131); n2 = noise(h, w, 14, 14, 3, 132); c = mix(C("4a1f0e"), C("8c4520"), n1); c = mix(c, C("eba52b"), ss(.60, .66, n2)); c = mix(c, C("5d9a30"), ss(.63, .68, noise(h, w, 15, 15, 3, 133))); return c, n1 * 7, .5, 0
put("bed", f_bed)
def f_bow(U, V, h, w): n1 = noise(h, w, 5, 5, 3, 141); s = np.sin((U * w + V * h) * .8) * .5; return mix(C("0f0d11"), C("26222c"), n1) * (.93 + .07 * s[..., None]), n1 * 2 + s * .3, .40 + .1 * n1, 0
put("bow", f_bow)
def f_mou(U, V, h, w): n1 = noise(h, w, 8, 8, 3, 151); return mix(mix(C("b4562c"), C("8c2a26"), ss(.02, .14, V)), C("240606"), ss(.15, .60, V)) * (.9 + .15 * n1[..., None]), n1 * 2, .72, 0
put("mouth", f_mou)
put("tongue", lambda U, V, h, w: (mix(C("b8323a"), C("d8555a"), noise(h, w, 30, 30, 2, 161)), noise(h, w, 34, 34, 2, 162) * 3, .55, 0)); put("teeth", lambda U, V, h, w: (mix(C("f4ecd0"), C("dcc58c"), ss(.45, .8, noise(h, w, 5, 5, 3, 171))), 0 * U, .16, 0))
put("gold", lambda U, V, h, w: (mix(C("e0a92e"), C("f6cf62"), noise(h, w, 9, 9, 3, 181)) * (.88 + .12 * np.sin(V * 190 + U * 60)[..., None]), np.sin(V * 190 + U * 60) * .5, .34, .85))
put("limb", lambda U, V, h, w: (mix(C("15110f"), C("2a221d"), noise(h, w, 9, 3, 3, 191)), noise(h, w, 60, 12, 2, 192) * .8, .42, 0)); put("sole", leather("2a170c", "46290f", 201)); 
def f_wrap(U, V, h, w): n1 = noise(h, w, 40, 6, 4, 211); n2 = noise(h, w, 140, 26, 3, 212); r = np.exp(-((V - .5) / .16) ** 2); c = mix(C("e6b45a"), C("b9742a"), n1); c = mix(c, C("fbe3a6"), .55 * r * n2); c = mix(c, C("7c3f12"), .55 * ss(.56, .74, n1)); return c, n1 * 6 + n2 * 4, .62, 0
put("wrap", f_wrap)
save(A, "cloth_albedo"); save(NM * .5 + .5, "cloth_normal"); save(np.stack([np.ones((S, S)), R, M], -1), "cloth_orm")

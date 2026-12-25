# second half of build.py (exec'd there): boots, hands, sombrero, then pack, paint and write
# ================================================================ boots. rings from the shaft down and forward to the toe: (v, y, z, tilt, half width, front/top, back/bottom)
BT = curve((0, .190, .002, 0, .053, .053, .057), (.18, .135, .0, 0, .047, .047, .051), (.34, .092, -.002, 8, .0425, .049, .054), (.48, .064, .006, 32, .0405, .050, .068), (.60, .046, .034, 60, .0405, .042, .062), (.72, .028, .072, 80, .0445, .034, .040), (.83, .016, .112, 90, .0470, .0270, .030), (.92, .011, .152, 90, .0395, .0200, .026), (.975, .008, .182, 90, .0240, .0135, .020), (1, .007, .199, 90, .0015, .0010, .001))
INS = curve((-.08, .019), (-.01, .018), (.035, .008), (.080, -.0085), (.14, -.0095), (.20, -.0045)); BX = lambda z: .100 + .10 * np.maximum(z - .02, 0) * .5
def P_boot(u, v):
    k = BT(v); a = (u - .5) * 2 * pi; sx, cz = sup(a, 2.2); t = np.radians(k[..., 2]); e = np.where(cz > 0, k[..., 4] * cz, k[..., 5] * cz); y = k[..., 0] + e * np.sin(t); z = k[..., 1] + e * np.cos(t)
    cr = .0020 * np.sin(z * 2 * pi / .0125 + sx) * g2(z - .092, .016) * (cz > 0) + .0018 * np.sin(y * 2 * pi / .014 + 2 * sx) * g2(y - .100, .022); y = y + cr; f = INS(z); y = np.where(v > .3, f + .5 * ((y - f) + np.sqrt((y - f) ** 2 + 3e-6)), y); return np.stack([BX(z) + sx * (k[..., 3] + cr), y, z], -1)
def w_boot(X, s):
    n = len(X); y, z = X[:, 1], X[:, 2]; sh = ss(.085, .150, y); t = ss(.070, .110, z) * (1 - sh); return pack_w(n, {"shin_" + s: sh, "ankle_" + s: (1 - sh) * ss(.03, .085, y) * (1 - ss(.0, .05, z)), "foot_" + s: (1 - sh) * (1 - ss(.03, .085, y) * (1 - ss(.0, .05, z))) * (1 - t) + 0 * t, "toe_" + s: t})
BOOT = srgb("3a1d12")
SHAFT = mirror(np.concatenate([stroke([(0, .020), (.013, .034), (.030, .036), (.040, .020)], .0010), stroke([(0, .008), (.016, .022), (.030, .022), (.036, .006)], .0010), stroke([(0, -.006), (.014, .008), (.026, .006)], .0010), spiral((.016, -.014), .010, pi / 2, 1.3, .0010), leaf((0, .046), pi / 2, .016, .003, 0)]))
def paint_boot(u, v, P):
    x, y, z = [P[..., i] for i in range(3)]; n = fbm(P, 45); a = mix(np.broadcast_to(BOOT, P.shape), BOOT * .45, .45 + .9 * n); a = mix(a, srgb("7c4322"), .5 * g2(z - .13, .05) * ss(0, .02, y - INS(z) - .008)); h = .00018 * noise(P, 900) + .0002 * n; r = .30 + .10 * n; m = 0 * h; o = 1 - .5 * ss(.012, 0, y - INS(z)) * (v > .4)
    sz = (z - (.152 - 14 * (x - BX(z)) ** 2)); cap = ss(.0, .0012, sz); s1 = g2(np.abs(sz + .0045) , .0008); s2 = g2(np.abs(sz + .0075), .0008); dash = np.sin((x + y) * 2 * pi / .0045) > -.3; st_ = np.clip(s1 + s2, 0, 1) * dash * (v > .7) * (y > INS(z) + .003)
    q = (z - .030) - .55 * np.abs(x - BX(z)) + (y - .055) * .5; s3 = (g2(q, .0009) + g2(q - .0035, .0009)) * dash * (v > .42) * (y > INS(z) + .004); a = mix(a, srgb("e7c47a"), .9 * np.clip(st_ + s3, 0, 1)); h = h + .0004 * np.clip(st_ + s3, 0, 1) - .0007 * g2(sz, .0012) * (v > .7) + .0006 * cap
    g = cap * (v > .7); a = mix(a, GOLD * (.80 + .25 * ss(-.0, .02, y))[..., None], g); r = r * (1 - g) + .24 * g; m = m + .30 * g; an = (u - .5) * 2 * pi; a, h, r, m, o = gild(a, h, r, m, o, np.where(v < .4, an * .05, 9), y - .125, SHAFT * [1, 1, .9], .0007, srgb("e7c47a")); return a, h, r, m, o
AT.want("boot", 300, 470, paint_boot, P_boot); M.grid("boots", "boot", AT, P_boot, 36, 50, w_boot, mirror=True, vs=np.r_[np.linspace(0, .3, 9), np.linspace(.32, .97, 36), .985, .994, 1.])
OUTL = curve((-.0695, .0008), (-.066, .017), (-.055, .030), (-.03, .0375), (.01, .0375), (.05, .0405), (.10, .0510), (.14, .0470), (.175, .0315), (.194, .0165), (.2055, .0008))
def outline(u, pad=0., z0=-.0695, z1=.2055):
    a = u * 2 * pi; t = .5 - .5 * np.cos(a); z = z0 + (z1 - z0) * t; w = OUTL(z) * np.sign(np.sin(a)); return w, z
def P_sole(u, v):
    w, z = outline(u); e = np.interp(v, [0, .22, .34, .60, .72, 1], [-.35, .0035, .0045, .0045, .0020, -.02]); W = np.maximum(np.abs(w) + e, 0) * np.sign(w) * np.where(v < .22, np.interp(v, [0, .22], [.72, 1]), np.interp(v, [.72, 1], [1, .0])); y = np.interp(v, [0, .22, .34, .60, .72, 1], [.003, .003, .0015, -.0095, -.0105, -.0105]); return np.stack([BX(z) + W, INS(z) + y - 0, z - e * np.cos(u * 2 * pi) ** 3 * (v > .1) * (v < .72)], -1)
def paint_sole(u, v, P): n = fbm(P, 50); a = np.broadcast_to(srgb("2a1710"), P.shape) * (1 + .3 * n)[..., None]; s_ = g2(v - .13, .035) * (np.sin(P[..., 2] * 2 * pi / .0050) > -.2); lay = .5 + .5 * np.sin(v * 2 * pi * 9) * (v > .34) * (v < .6); a = mix(a * (.7 + .3 * lay)[..., None], srgb("e7c47a"), s_ * .9); return a, .0004 * s_ + .0002 * lay, .55 + 0 * n
AT.want("sole", 500, 40, paint_sole, P_sole); M.grid("soles", "sole", AT, P_sole, 72, 10, w_boot, mirror=True, vs=A([0, .22, .28, .34, .47, .60, .66, .72, .9, 1.]))
def P_heel(u, v):
    a = u * 2 * pi; t = np.interp(v, [0, .75, .80, 1], [0, 1, 1, 1]); r = np.interp(v, [.80, 1], [1, 0]); k = 1 - .20 * t; sx, cz = sup(a, 2.6); z = -.036 + cz * .0325 * k * r - .004 * t * 0; z = np.where(cz > 0, -.036 + cz * .026 * k * r, z); return np.stack([.100 + sx * .0345 * k * r, INS(z * 0 - .036) * (1 - t) - .0075 * (1 - t) + (-.020) * t, z], -1)
def paint_heel(u, v, P): lay = .5 + .5 * np.sin(v / .75 * 2 * pi * 6); return np.broadcast_to(srgb("3a2015"), P.shape) * (.65 + .4 * lay)[..., None], .0003 * lay, .45 + 0 * u
AT.want("heel", 200, 50, paint_heel, P_heel); M.grid("heels", "heel", AT, P_heel, 28, 8, w_boot, mirror=True, vs=A([0, .19, .38, .56, .74, .77, .80, .9, 1.]))
# spurs
wf = rigid("foot_$"); SY = .036
def sp_c(v): a = (v - .5) * 3.5; return np.stack([.100 + .0475 * np.sin(a), SY + .006 * np.cos(a) * 0 + .004 * np.sin(np.abs(a)), -.0135 - .0600 * np.cos(a) + .004 * np.sin(np.abs(a))], -1)
AT.want("spur", 20, 200, rope_paint(.16, .011, .004, SIL * 1.05, SIL * .45), tube(sp_c, .0042)); M.grid("spurs", "spur", AT, tube(sp_c, .0042), 8, 40, wf, mirror=True)
M.grid("spurs", "spur", AT, tube(lambda v: A([.100, SY, -.074]) + np.stack([0 * v, .010 * v, -.034 * v], -1), lambda v: .0055 - .0020 * v), 8, 6, wf, mirror=True)
def P_row(u, v): a = u * 2 * pi; r = .019 * np.interp(v, [0, .5, 1], [0, .45, 1.]) * np.where(v > .5, 1 - .38 * (v - .5) * 2 * np.abs(np.sin(a * 5)), 1); return np.stack([.0022 * (1 - v ** 3), .046 + r * np.cos(a), -.113 + r * np.sin(a)], -1)
def paint_row(u, v, P): d = .5 + .5 * np.cos(u * 2 * pi * 10); q = np.clip(.55 + .5 * d, 0, 1) * (1 - .6 * g2(v - .3, .06)); return mix(GOLD_D * .5, GOLD * 1.1, q), .0004 * q, .28 + 0 * u, .3 + 0 * u, q
AT.want("row", 160, 40, paint_row, P_row)
for sx in (1, -1): M.grid("spurs", "row", AT, lambda u, v, sx=sx: A([.1, 0, 0]) + P_row(u, v) * [sx, 1, 1], 40, 4, wf, mirror=True, face=(sx, 0, 0))
rosette("spurs", A([.1485, .040, -.014]), (1, 0, 0), .0085, wf, "rog", 12)

# ================================================================ hands
def hand_part(path):
    d = np.load(path); V, F, N, TL = d["V"], d["F"], d["N"], d["TL"]; R = A(REST["hand_r"]); B = np.stack([R[:3], R[3:6], R[6:9]], 1); O = R[9:]; SK = srgb("a9714b")
    x, y, z = V.T; fd = [(np.sin((f - 1.5) * .17), -np.cos((f - 1.5) * .17)) for f in range(4)]
    def lines(X, Y, P, side):
        """creases (palm side) or knuckles, tendons and nails (back). -> albedo, height, rough"""
        nn = fbm(P, 70); a = np.broadcast_to(SK, P.shape) * (1 + .10 * nn)[..., None]; h = .00010 * noise(P, 1100) + .00006 * noise(P, 2300, 3); r = .56 + .06 * nn; near = np.zeros_like(X)
        for f in range(4):
            kx, ky = -.03 + .02 * f, -.075; dx, dy = fd[f]; t = (X - kx) * dx + (Y - ky) * dy; c = np.abs((X - kx) * dy - (Y - ky) * dx); on_ = (c < .0115) * 1.; L = TL[f]
            if side < 0:                                                                                              # back of the hand
                for at, k in ((.048, 1), (.048 + L * .52, .8)):
                    for o_ in (-.0028, 0, .0028): q = g2(t - at - o_ - 14 * c * c * np.sign(o_), .00055) * ss(.0085, .004, c); h = h - .0005 * k * q; a = a * (1 - .30 * k * q)[..., None]
                    a = mix(a, SK * [.86, .66, .60], .35 * k * g2(t - at, .0065) * on_)
                a = mix(a, SK * [.90, .70, .62], .40 * g2(np.hypot(X - kx, Y - ky), .0085)); q = g2(c - .0, .0016) * ss(-.055, -.02, t) * ss(.0, -.012, t); h = h + .0007 * q; a = a * (1 + .05 * q)[..., None]          # knuckle, tendon
            else:
                for at in (.012, .048, .048 + L * .52): q = g2(t - at + 10 * c * c, .0007) * on_; h = h - .0006 * q; a = a * (1 - .20 * q)[..., None]
                a = mix(a, srgb("c98a6a"), .45 * g2(t - .048 - L * .8, .010) * on_ + .25 * on_ * (t > .012))
        if side > 0:
            a = mix(a, srgb("c4855f"), .45 * ss(-.085, -.06, Y) * ss(.02, -.01, Y)); 
            for pts in ([(.036, -.040), (.012, -.036), (-.004, -.050), (-.034, -.062)], [(.034, -.046), (.012, -.050), (-.002, -.062), (-.012, -.074)][:0] or [(.036, -.052), (.014, -.060), (-.010, -.066), (-.028, -.070)], [(.036, -.044), (.010, -.032), (.004, -.014), (.008, .002)]):
                c, hh, _ = sew(X, Y, stroke(PC(np.arange(len(pts)), A(pts))(np.linspace(0, len(pts) - 1, 40)), .0005, .0003, 60), .0005, .0006); h = h - hh; a = a * (1 - .20 * c)[..., None]
        else:
            for pts in ([(-.004, .0), (-.010, -.022), (-.020, -.040), (-.022, -.060)], [(-.010, -.022), (.002, -.040), (.008, -.058)], [(.016, .0), (.014, -.024), (.020, -.045)]): c, hh, _ = sew(X, Y, stroke(pts, .0013, .0008, 60), .0012, .0007); h = h + hh * .9; a = mix(a, SK * [.80, .84, .86], .30 * c)          # veins
        th = .7; tx, ty = np.sin(th), -np.cos(th); t = (X - .03) * tx + (Y + .02) * ty; c = np.abs((X - .03) * ty - (Y + .02) * tx); q = (g2(t - .036, .0007) + g2(t - .039, .0006) + g2(t - .033, .0006)) * (c < .011) * (t > 0); h = h - .0004 * q; a = a * (1 - .25 * q)[..., None]
        return a, h, r
    X0, X1, Y0, Y1 = V[:, 0].min() - .002, V[:, 0].max() + .002, V[:, 1].min() - .002, V[:, 1].max() + .002
    for key, sd in (("hback", -1), ("hpalm", 1)): AT.want(key, 300, int(300 * (Y1 - Y0) / (X1 - X0)), lambda u, v, P, sd=sd: lines(P[..., 0], P[..., 1], P, sd), lambda u, v: np.stack([X0 + u * (X1 - X0), Y1 - v * (Y1 - Y0), 0 * u], -1))
    fn = N[F].mean(1)[:, 2]; W_ = A(V) @ B.T + O
    def w_hand(X, s):
        L = (A(X) - O) @ B; X_, Y_ = L[:, 0], L[:, 1]; D_ = []; 
        for f in range(4): dx, dy = fd[f]; t = (X_ + .03 - .02 * f) * dx + (Y_ + .075) * dy; D_.append((t, np.abs((X_ + .03 - .02 * f) * dy - (Y_ + .075) * dx)))
        th = .7; tx, ty = np.sin(th), -np.cos(th); tt = (X_ - .03) * tx + (Y_ + .02) * ty; tc = np.abs((X_ - .03) * ty - (Y_ + .02) * tx); isT = ss(.0165, .0115, tc) * ss(-.004, .010, tt) * ss(-.076, -.066, Y_ - .4 * np.maximum(X_ - .042, 0) * 0 + np.where(X_ > .046, .03, 0)); b = np.argmin(np.stack([c for _, c in D_]), 0); d = {}; r = np.arange(len(X_)); t = np.stack([q for q, _ in D_])[b, r]; g = ss(-.009, .009, t) * (1 - isT); g2_ = ss(.040, .056, t); fo = ss(.004, .030, Y_)
        d["hand_" + s] = (1 - g) * (1 - isT) * (1 - fo); d["fore_" + s] = (1 - g) * (1 - isT) * fo; d["thumb_" + s] = isT * (1 - ss(.029, .043, tt)); d["thtip_" + s] = isT * ss(.029, .043, tt)
        for f in range(4): k = f if s == "r" else 3 - f; d["fg%d_%s" % (k, s)] = g * (1 - g2_) * (b == f); d["fh%d_%s" % (k, s)] = g * g2_ * (b == f)
        return pack_w(len(X_), d)
    def late():
        for key, sel in (("hback", fn < 0), ("hpalm", fn >= 0)):
            f = F[sel]; ids, inv = np.unique(f, return_inverse=True); X = V[ids]; uv = AT.uv(key, (X[:, 0] - X0) / (X1 - X0), (Y1 - X[:, 1]) / (Y1 - Y0)); n = N[ids]; t = A([[1., 0, 0]]) - n * n[:, :1]; t = unit(t); w = np.sign((np.cross(n, t) * [0, 1, 0]).sum(1)); w[w == 0] = 1; M.raw("hands", X @ B.T + O, n @ B.T, np.c_[t @ B.T, w], uv, inv.reshape(-1, 3), w_hand, True)
    def nail(c, d, r, w, L_):
        s_ = A([-d[1], d[0], 0]); 
        def P(u, v): x = (u - .5) * 2; W = w * (1 - .12 * v - .35 * ss(.75, 1, v) * np.abs(x) ** 3); zz = -np.sqrt(np.maximum(r * r - (x * W) ** 2 * .9, 0)) - .0004 - .0008 * v; return (c + np.outer((v * L_).ravel(), d).reshape(v.shape + (3,)) + (x * W)[..., None] * s_ + np.stack([0 * u, 0 * u, zz + .0012 * ss(.12, 0, v)], -1)) @ B.T + O
        return P
    ns = []
    for f in range(4): d_ = A([fd[f][0], fd[f][1], 0]); p = A([-.03 + .02 * f, -.075, 0]) + d_ * (.048 + TL[f] - .0125); q = [.86, .96, 1., .98][f]; ns.append(nail(p, d_, .0068 * q, .0052 * q, .0125))
    d_ = A([np.sin(.7), -np.cos(.7), 0]); ns.append(nail(A([.03, -.02, .01]) + d_ * (.036 + .0205), d_, .0078, .0064, .0140))
    def paint_nail(u, v, P): a = mix(np.broadcast_to(srgb("d79a86"), P.shape), srgb("f0ddcf"), ss(.80, .86, v) + .55 * g2(v - .06, .07) * g2(u - .5, .3)); e = ss(.40, .5, np.abs(u - .5)); return a * (1 - .35 * e)[..., None], 0 * u, .25 + 0 * u
    AT.want("nail", 40, 48, paint_nail, ns[2]); [M.grid("nails", "nail", AT, P, 6, 6, w_hand, mirror=True, face=-B[:, 2]) for P in ns]; return late
late = hand_part(sys.argv[2])

# ================================================================ sombrero (hat-joint space, metres / 1.22)
Rh = A(REST["hat"]); HB = np.stack([Rh[:3], Rh[3:6], Rh[6:9]], 1); HO = Rh[9:]; hatw = lambda p: p @ HB.T + HO; whx = rigid("hat")
BRY = curve((.060, .002), (.090, .000), (.136, -.004), (.204, .002), (.245, .013), (.272, .031), (.288, .054), (.2925, .066)); dip = lambda a, r: .0065 * np.cos(2 * a) * (r / .29) ** 2 * -1 + .0014 * np.sin(5 * a + 1) * (r / .29) ** 3
def brim(a, r, off=0.):
    y = BRY(r) + dip(a, r); e = 1e-3; sl = (BRY(r + e) - BRY(r - e)) / (2 * e); q = np.hypot(1, sl); rr = r - off * sl / q; return np.stack([np.sin(a) * rr, y + off / q, np.cos(a) * rr], -1)
CRR = curve((0, .0885), (.03, .0868), (.07, .0840), (.11, .0800), (.145, .0745), (.172, .0670), (.192, .0520), (.202, .0300), (.206, .0005))
def crown(a, v, off=0.):
    y = np.interp(v, [0, .72, .90, 1], [0, .160, .197, .206]); r = CRR(y); d = sum(g2((a - c + pi) % (2 * pi) - pi, .36) for c in (pi / 4, 3 * pi / 4, 5 * pi / 4, 7 * pi / 4)); r = r * (1 - .20 * d * g2(y - .160, .038)) ; y2 = y - .016 * g2(r, .030) * (y > .15) - .006 * d * ss(.15, .19, y); k = 1 + off / np.maximum(r, .02); return np.stack([np.sin(a) * r * k, y2 + off * ss(.14, .20, y), np.cos(a) * r * k * 1.03], -1)
def felt(P): n = fbm(P, 60); f = noise(P, 420) * .5 + noise(P, 900, 4) * .5; return np.clip(np.ones(P.shape) * (.93 + .05 * n + .035 * f)[..., None], 0, 1), .00022 * f + .0003 * n, .88 + .05 * n
RB = np.r_[np.linspace(.086, .204, 9), np.linspace(.214, .2925, 13)]; rb = lambda v: np.interp(v, np.linspace(0, 1, len(RB)), RB)
def P_bt(u, v): return hatw(brim(u * 2 * pi, rb(v), .0045))
def P_bb(u, v): return hatw(brim(u * 2 * pi, rb(v), -.0045))
def paint_bt(u, v, P): a, h, r = felt(P); o = 1 - .55 * ss(.10, .0, v); return a * (1 - .28 * ss(.12, .0, v))[..., None], h, r, 0 * h, o
HA.want("bt", 1000, 250, paint_bt, P_bt); HA.want("bb", 1000, 220, paint_bt, P_bb); H.grid("brim top", "bt", HA, P_bt, 112, len(RB) - 1, whx, face=(0, 1, 0)); H.grid("brim under", "bb", HA, P_bb, 112, len(RB) - 1, whx, face=(0, -1, 0))
VC = np.r_[np.linspace(0, .5, 7), np.linspace(.56, 1, 13)]; vc_ = lambda v: np.interp(v, np.linspace(0, 1, len(VC)), VC)
def P_cr(u, v): return hatw(crown(u * 2 * pi, 1 - vc_(1 - v)))
def paint_cr(u, v, P): a, h, r = felt(P); L = (P - HO) @ HB / (1.22 ** 2); d = sum(g2((u * 2 * pi - c + pi) % (2 * pi) - pi, .30) for c in (pi / 4, 3 * pi / 4, 5 * pi / 4, 7 * pi / 4)) * g2(L[..., 1] - .15, .035); return a * (1 - .16 * d - .25 * ss(.035, .0, L[..., 1]))[..., None], h, r, 0 * h, 1 - .4 * d
HA.want("cr", 900, 380, paint_cr, P_cr); H.grid("crown", "cr", HA, P_cr, 72, len(VC) - 1, whx)
# rolled edge, hat band, ropes: main atlas
def ringt(c, r): return tube(lambda v: hatw(c(v * 2 * pi)), r)
HT = Mesh()
AT.want("rim", 26, 1000, rope_paint(2.24, .0135, .008), ringt(lambda a: brim(a, .2925 + 0 * a, 0), .0085)); HT.grid("rim rope", "rim", AT, ringt(lambda a: brim(a, .2925 + 0 * a, 0), .0085), 8, 128, whx)
def P_rb(o): return lambda u, v: hatw(brim(v * 2 * pi / 8, .262 + .0275 * u, o))
RL = 2 * pi * .276 * 1.22 / 8
AT.want("rib", 56, 330, band_paint(RL, .044, VB(RL, .0145, RL / 4, .0014)), P_rb(.006))
for k in range(8):
    for o, fl in ((.0062, True), (-.0062, False)): HT.grid("brim ribbon", "rib", AT, lambda u, v, k=k, o=o: hatw(brim((v + k) * 2 * pi / 8, .262 + .0275 * u, o * (1 - .25 * np.abs(2 * u - 1)))), 5, 14, whx, face=(0, o, 0))
def P_bnd(u, v): a = u * 2 * pi; y = .010 + .034 * (1 - v); r = CRR(y) + .0022; return hatw(np.stack([np.sin(a) * r, y, np.cos(a) * r * 1.03], -1))
AT.want("bnd", 700, 50, tr(band_paint(.68, .041, VB(.68, .013, .0567, .0013))), P_bnd); HT.grid("hat band", "bnd", AT, P_bnd, 64, 3, whx)
for y in (.0085, .0465): c = lambda a, y=y: np.stack([np.sin(a) * (CRR(y + 0 * a) + .0035), y + 0 * a, np.cos(a) * (CRR(y + 0 * a) + .0035) * 1.03], -1); AT.want("tq%d" % (y > .02), 22, 460, rope_paint(.69, .0105, .005), ringt(c, .0056)); HT.grid("hat ropes", "tq%d" % (y > .02), AT, ringt(c, .0056), 7, 84, whx)
for k in range(12): a = k * pi / 6; n = A([np.sin(a), 0, np.cos(a)]); p = hatw(n * [CRR(.0275) + .0025, 0, (CRR(.0275) + .0025) * 1.03] + [0, .0275, 0]); rosette("hat conchos", p, n, .0135, whx, "ros", 16, mir=False)
HT.q += [q for q in M.q if q[0][0] == "hat conchos"]; M.q = [q for q in M.q if q[0][0] != "hat conchos"]
# gold embroidery on the felt: cut-out alpha shells, one repeat of eight
def brim_motif(R0, R1): W = R1 - R0; c = (R0 + R1) / 2; L = 2 * pi * c * 1.22 / 8; o = [vine(L, W * 1.22 * .5, L / 1.0, .0030)]; o += [flower((L * .5, 0), .021, 8), leaf((L * .5, .018), pi / 2, .030, .0070, 0), leaf((L * .5, -.018), -pi / 2, .030, .0070, 0)] + [A([[L * k, s * W * .47, .0032]]) for k in np.arange(.0625, 1, .125) for s in (-1, 1)]; q = np.concatenate(o); return np.concatenate([q, q[q[:, 0] < L * .3] + [L, 0, 0], q[q[:, 0] > L * .7] - [L, 0, 0]]), L
def shell(P, S, X, Y):
    c, hh, a = sew(X, Y, S, .0006, .0018); sh = .5 + .5 * np.sin((X * .8 + Y) * 2 * pi / .0034 + a); return mix(GOLD_D, GOLD * 1.08, .40 + .3 * sh + .45 * hh / .0018), hh + .0002 * sh, .38 + 0 * c, .3 + 0 * c, .6 + .4 * c, c
for key, R0, R1, o, fl, wd in (("et", .118, .252, .0062, True, 380), ("eb", .150, .256, -.0062, False, 380)):
    S, L = brim_motif(R0, R1); AT.want(key, wd, 380 if key == "et" else 300, lambda u, v, P, S=S, L=L, W=(R1 - R0) * 1.22: shell(P, S, u * L, (.5 - v) * W), lambda u, v, R0=R0, R1=R1, o=o: hatw(brim(u * 2 * pi / 8, R1 + (R0 - R1) * v, o)))
    for k in range(8): TR.grid("brim embroidery", key, AT, lambda u, v, R0=R0, R1=R1, o=o, k=k: hatw(brim((u + k - .5) * 2 * pi / 8, R1 + (R0 - R1) * v, o)), 14, 10, whx, face=(0, o, 0))
CM = mirror(np.concatenate([flower((0, .0), .020, 8), spiral((.034, .010), .017, pi, 1.6, .0026, 1), spiral((.030, -.026), .013, pi, 1.4, .0024, -1), leaf((0, .020), pi / 2, .048, .0095, 0), leaf((.014, .024), 1.0, .034, .0070, .2), leaf((.042, .026), .9, .026, .0055, .2), leaf((.012, -.022), -1.1, .026, .0060, -.2), leaf((.05, -.012), -.3, .018, .0045)]))
AT.want("ec", 300, 330, lambda u, v, P: shell(P, CM, (u - .5) * .130, (.5 - v) * .140), lambda u, v: hatw(crown((u - .5) * 1.25, .24 + .50 * (1 - v), .0022)))
for k in range(4): TR.grid("crown embroidery", "ec", AT, lambda u, v, k=k: hatw(crown((u - .5) * 1.25 + k * pi / 2, .24 + .50 * (1 - v), .0022)), 14, 14, whx, face=lambda X: X * [0, 1, 0] + HO * [1, 0, 1])

# ================================================================ hair: tapered locks that flow down the old hair shell (head-joint space)
HS, HP = Mesh(), Mesh()          # hair: sides, back and sideburns (always seen) / the swept-back top (inside the crown when the hat is on: hero3d.gd then draws it in the portrait only)
def hair():
    """hair cards with real strands over the scalp painted in face.py: thick on top and combed back from the hairline, short and tapered at the sides and nape"""
    D = np.load(HERE + "/head.npz"); V = D["v"].astype(float); g = V[1:-1].reshape(-1, 256, 3); rg = np.random.default_rng(11); Rj = A(REST["head"]); B = np.stack([Rj[:3], Rj[3:6], Rj[6:9]], 1); O = Rj[9:]
    n = np.cross(np.roll(g, -1, 1) - np.roll(g, 1, 1), np.gradient(g, axis=0)); n = unit(n); n *= np.sign((n * (g - A([0, .05, -.04]))).sum(-1).mean()); S, n = g.reshape(-1, 3), n.reshape(-1, 3); k = (S[:, 1] > -.13) & np.isfinite(n).all(1); S, n = S[k], n[k]; T_ = cKDTree(S)
    def proj(p): d, i = T_.query(p, k=10); w = 1 / (d + 1e-4); w /= w.sum(); return (S[i] * w[:, None]).sum(0), unit((n[i] * w[:, None]).sum(0))
    ear = lambda p: (((p[2] + .056) / .031) ** 2 + ((p[1] - .013) / .053) ** 2) < 1 and abs(p[0]) > .06
    PART = .042
    def comb(p):                                                                      # which way the hair is combed at p
        fw = ss(-.005, .035, p[2]) * ss(.098, .112, p[1]); top = max(ss(.108, .150, p[1]), fw); back = ss(-.085, -.135, p[2]); sd = np.sign(p[0]) if abs(p[0]) > 1e-3 else 1.
        a = A([.55 if p[0] > PART else -.42 * ss(.10, -.02, p[2]), 1.6 * ss(.0, .05, p[2]), -1.]); b = A([0, -.75, -.75]) * (1 - ss(.02, -.03, p[1])) + A([0, -1, -.12]) * ss(.02, -.03, p[1]); c = A([.10 * sd, -1, -.1]); return unit((a * top + b * (1 - top)) * (1 - back) + c * back)
    def card(M_, C, Ns, W, nu, arch, var, flat=.6, wt=None):
        nv = len(C); T = unit(np.gradient(C, axis=0)); Sd = unit(np.cross(T, Ns)); xs = np.linspace(-1, 1, nu); v = np.linspace(0, 1, nv)
        X = C[:, None] + Sd[:, None] * (W[:, None] * xs)[..., None] - Ns[:, None] * (arch * xs[None] ** 2 * np.minimum(1, W[:, None] / .006))[..., None]; N = unit(Ns[:, None] + Sd[:, None] * (flat * xs)[None, :, None]); u = (var + .03 + .94 * (xs + 1) / 2) / 3; uv = AT.uv("hair", np.broadcast_to(u, X.shape[:2]), np.broadcast_to(.012 + .933 * v[:, None], X.shape[:2]))      # stay clear of the next texture in the atlas: it showed as specks past the tips
        T4 = np.broadcast_to(Sd[:, None], X.shape); T3 = unit(T4 - N * (T4 * N).sum(-1, keepdims=True)); w = np.sign((np.cross(N, T3) * -T[:, None]).sum(-1)); w[w == 0] = 1; i = np.arange(nv * nu).reshape(nv, nu); a_, b_, c_, d_ = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(); F_ = np.concatenate([np.stack([a_, c_, b_], 1), np.stack([b_, c_, d_], 1)]); q = X.reshape(-1, 3)[F_[0]]
        if np.cross(q[1] - q[0], q[2] - q[0]) @ N.reshape(-1, 3)[F_[0, 0]] < 0: F_ = F_[:, ::-1]
        M_.raw("hair", X.reshape(-1, 3) @ B.T + O, unit(N.reshape(-1, 3) @ B.T), np.c_[unit(T3.reshape(-1, 3) @ B.T), w.reshape(-1)], uv.reshape(-1, 2), F_, (lambda _, s: wt(X.reshape(-1, 3))) if wt else rigid("head"))
    def scatter(m, rad, seed):
        C = S[m]; C = C[np.random.default_rng(seed).permutation(len(C))]; out = []; t = None
        for p in C:
            r = rad(p)
            if t is None or np.min(np.linalg.norm(t - p, axis=1)) > r: out.append(p); t = A(out)
        return out
    hl, ph = hairline(S); st_ = .004
    def walk(p, L, stop):
        C, Ns = [], []; p, m = proj(p); wob = rg.normal(0, .10)
        for i in range(max(4, int(L / st_))):
            C.append(p); Ns.append(m); d = comb(p) + A([wob, 0, 0]) * ss(.10, .15, p[1]) + A([0, 0, wob]) * ss(.15, .10, p[1]); d = unit(d - m * (d @ m)); q = p + d * st_
            if stop and (ear(q) or hairline(q)[0] < -.004): break
            p, m = proj(q)
        return A(C), A(Ns)
    def smooth(C, Ns, nv): t = np.linspace(0, len(C) - 1, nv); C = PC(np.arange(len(C)), nd.gaussian_filter1d(C, 1.2, axis=0, mode="nearest"))(t); return C, unit(np.stack([np.interp(t, np.arange(len(Ns)), nd.gaussian_filter1d(Ns[:, i], 1.5, mode="nearest")) for i in range(3)], 1))
    # sides, back, sideburns: densely shingled slim sideburns & temples (dense locks 0/1, continuous overlap, no polka-dot gaps)
    low = (hl > .001) & (S[:, 1] < .145) & (ph > 56); low &= ~A([ear(p) for p in S]); roots = scatter(low, lambda p: .0052 if hairline(p)[1] < 96 else (.0068 if hairline(p)[1] < 110 else .0105), 1); roots.sort(key=lambda p: p[1])
    for p in roots:
        h = max(float(hairline(p)[0]), 0); phi = float(hairline(p)[1]); is_sb = phi < 94 and p[1] < .075
        g_ = ss(.0, .085, h); L = (.024 + .022 * g_) if is_sb else (.026 + .042 * g_ + rg.uniform(0, .010)); C, Ns = walk(p, L, True)
        if len(C) < 3: continue
        C, Ns = smooth(C, Ns, 5); v = np.linspace(0, 1, 5)
        lift_s = (.0012 + .0007 * g_ * np.sin(np.pi * np.clip(v * .85 + .05, 0, 1))) if is_sb else (.0014 + (.0008 + .0034 * g_) * np.sin(np.pi * np.clip(v * .86 + .05, 0, 1)) + rg.uniform(0, .0008) * ss(0, .02, h))
        C = C + Ns * lift_s[:, None]
        w_s = rg.uniform(.0046, .0062) * np.interp(v, [0, .25, 1], [.9, 1.0, .42]) if is_sb else rg.uniform(.0054, .0078) * (.72 + .28 * ss(0, .03, h)) * np.interp(v, [0, .25, 1], [.88, 1.0, .55])
        card(HS, C, Ns, w_s, 3, .00010 if is_sb else .00030, int(rg.choice(2)) if phi < 106 else int(rg.choice(3, p=[.40, .40, .20])), .12)
    # the length (user, 2026-12-22: "You can't even see his hair now"): loose waves from behind the ears to the collar, uneven ends that flick out. This is what shows under the hat
    def sway(q): k = ss(.01, -.15, q[:, 1]); sh = ss(-.045, .045, q[:, 0]); return pack_w(len(q), {"head": 1 - .85 * k, "hair_l": .60 * k * (1 - sh), "hair_r": .60 * k * sh, "neck": .25 * k})
    lg = (ph > 104) & (hl > .004) & (S[:, 1] > -.070) & (S[:, 1] < .130); lg &= ~A([ear(p) for p in S]); roots = scatter(lg, lambda p: .0125 if p[1] > -.01 else .0155, 4); roots.sort(key=lambda p: p[1]); ax_ = A([0, 0, -.045])
    for li, p in enumerate(roots):
        p, m = proj(p); sd = 1. if p[0] > 0 else -1.; phi = float(hairline(p)[1]); sf = ss(135, 104, phi); end = -.148 + .026 * sf + rg.normal(0, .010); cl = round(phi / 13) * 1.9 + (sd > 0) * 1.3; amp = rg.uniform(.004, .0075); lay = .0018 + .0085 * li / len(roots); C, Ns = [], []; st2 = .008; wd = rg.normal(0, .05)
        for i in range(60):
            C.append(p + m * lay * min(1, i / 4 + .1)); Ns.append(m)
            if p[1] < end: break
            fall = ss(.02, -.05, p[1]); d = comb(p) * (1 - fall) + A([0, -1, 0]) * fall + A([wd, 0, 0]); d[2] -= 2.2 * sf * ss(-.108, -.080, p[2]) * (p[1] > -.055)                                        # cleanly behind the ear, then down
            t_ = unit(d - m * (d @ m) * (1 - .75 * fall)); q = p + t_ * st2; out = unit((q - ax_) * [1, 0, 1]); s_, n_ = proj(q); rad = max(np.linalg.norm((s_ - ax_)[[0, 2]]), .092 + .012 * ss(-.10, -.15, q[1])); g_ = ss(.0, -.05, q[1]); nq = s_ * (1 - g_) + (ax_ + out * rad + [0, q[1], 0]) * g_; p, m = nq, unit(n_ * (1 - g_) + out * g_)
        if len(C) < 7: continue
        C, Ns = smooth(A(C), A(Ns), 11); v = np.linspace(0, 1, 11); y = C[:, 1]; k = ss(.07, -.05, y); Sd = unit(np.cross(np.gradient(C, axis=0), Ns)); w_ = y * 88 + cl
        C = C + Sd * (amp * k * np.sin(w_))[:, None] + Ns * (.0045 * k * (1 + np.cos(w_ + .6)) + .016 * ss(.80, 1.05, v))[:, None]; card(HS, C, Ns, rg.uniform(.0085, .0135) * np.interp(v, [0, .15, .65, 1], [.6, 1, .9, .36]), 4, .0024, rg.choice(3, p=[.4, .35, .25]), .55, sway)
    # the sides: tucked cleanly behind the ear AND hugged into the back hair curtain (|x| <= 0.104) so there is zero detached gap from behind
    for sd in (1, -1):
        N_ = 92
        for k_ in range(N_):
            la = k_ / (N_ - 1); f = rg.random() * 1.35; dz = -.036 * f + rg.normal(0, .003); ox = -.016 * (1 - la) ** 1.2 * rg.uniform(.6, 1); en = -.148 + .020 * (1 - f) + rg.normal(0, .012)          # la = layer (0 against the neck, 1 outside), f = front to back
            s0, m0 = proj(A([sd * .086, .104 + .020 * rg.random(), -.052 - .046 * f])); K = [s0 + m0 * .0015, A([sd * (.091 + .004 * la), .078, -.074 + dz * .7]), A([sd * (.092 + .005 * la + ox * .15), .042, -.088 + dz * .6]), A([sd * (.093 + .006 * la + ox * .35), -.004, -.092 + dz * .6]), A([sd * (.096 + .008 * la + ox * .6), -.050, -.078 + dz * .7]), A([sd * (.100 + .010 * la + ox * .7), -.095, -.064 + dz * .8]), A([sd * (.104 + .011 * la + ox * .6), en, -.056 + dz * .85])]
            K = A(K); tk = np.r_[0, np.cumsum(np.linalg.norm(np.diff(K, axis=0), axis=1))]; t = np.linspace(0, tk[-1], 13); C = PC(tk, K)(t); v = t / t[-1]; out = unit((C - A([0, 0, -.045])) * [1, 0, 1]); out = unit(out + A([sd * .9, 0, 0])); Sd = unit(np.cross(unit(np.gradient(C, axis=0)), out)); w_ = C[:, 1] * 92 + 2.2 * round(f * 3) + .5 * sd + rg.normal(0, .25); a_ = rg.uniform(.0050, .0080) * ss(.06, -.04, C[:, 1])
            C = C + Sd * (a_ * np.sin(w_))[:, None] + out * (.55 * a_ * np.cos(w_ + .5) + .010 * ss(.86, 1.05, v))[:, None]; card(HS, C, out, rg.uniform(.0085, .0125) * np.interp(v, [0, .12, .7, 1], [.55, 1, .9, .34]), 4, .0024, rg.choice(3, p=[.42, .38, .20]), .55, sway)
    # swept temple accent lock rooted UP inside the hairline on hair_top (HP), tucking cleanly into the right temple hair instead of floating on the forehead
    for k_, (x0, x1, y1, w0) in enumerate(((.040, .084, .112, .0068), (.046, .088, .118, .0058))):
        C, Ns = [], []
        for t in np.linspace(0, 1, 14): q = A([x0 + (x1 - x0) * (.15 * np.sin(np.pi * t) + t ** 1.35), .144 + (y1 - .144) * np.sin(np.pi / 2 * min(1, t * 1.05)), .10]); s_, m = proj(q); s_, m = proj(A([q[0], q[1], s_[2]])); C.append(s_ + m * (.0014 + .0038 * np.sin(np.pi * min(1, t * .9 + .05)) + .0005 * k_)); Ns.append(m)
        C, Ns = smooth(A(C), A(Ns), 10); card(HP, C, Ns, w0 * np.interp(np.linspace(0, 1, 10), [0, .2, .65, 1], [.55, 1, .8, .25]), 5, .0010, k_ % 2)
    # the top, back to front: strictly positive lift so curved temples never poke through as zebra strips; longer at the rear crown to blend seamlessly into hair_side
    up = (hl > .002) & (S[:, 1] > .112); roots = scatter(up, lambda p: .0076 if hairline(p)[0] < .016 else .0115, 2); roots.sort(key=lambda p: p[2])
    for p in roots:
        fr = ss(-.02, .07, p[2]); bk = ss(-.02, -.09, p[2]); ed = ss(PART + .004, PART - .012, p[0]); L = (.066 + .056 * fr + .026 * bk) * rg.uniform(.88, 1.12); C, Ns = walk(p, L, False); C, Ns = smooth(C, Ns, 10); v = np.linspace(0, 1, 10); side = ss(.055, .085, abs(p[0]))
        H_ = (.0065 + .0135 * fr) * (1 - .62 * side) * (.72 + .28 * ed) * rg.uniform(.88, 1.12); lift = .0014 + H_ * ss(.04, .38, v) * (1 - .68 * ss(.45, 1, v)); C = C + Ns * lift[:, None]
        wv = .0020 * np.sin(v * 7 + p[0] * 60 + p[2] * 25); C = C + unit(np.cross(np.gradient(C, axis=0), Ns)) * (wv * ss(.1, .5, v))[:, None]; card(HP, C, Ns, rg.uniform(.0092, .0132) * np.interp(v, [0, .18, .7, 1], [.45, 1, .95, .52]), 5, .0016, rg.integers(3))
    # fine feathered baby hairs along the front hairline, sitting just outside the skin so the transition is soft without poke-through
    fl = (np.abs(hl - .002) < .003) & (ph < 72); 
    for p in scatter(fl, lambda p: .0038, 3):
        C, Ns = walk(p, rg.uniform(.014, .024), False); C, Ns = smooth(C, Ns, 4); v = np.linspace(0, 1, 4); C = C + Ns * (.0010 + (.0026 * ss(.10, .13, p[1]) + .0006) * v)[:, None]; card(HP if p[1] > .114 else HS, C, Ns, rg.uniform(.0036, .0052) * np.interp(v, [0, .3, 1], [.55, 1, .8]), 2, .0, 2)
def paint_hair(u, v, P):
    """three locks side by side: solid-core tapered strands (clean alpha edge, no pixel-dust fuzz at ends, soft root entry)"""
    H, W = u.shape; rg = np.random.default_rng(9); al = np.zeros((H, W)); he = np.zeros((H, W)); sh = np.zeros((H, W)); vv = v[:, 0]; X = u[0] * 3
    for k in range(3):
        n = (155, 135, 105)[k]; c0 = np.clip(rg.normal(.5, .23, n), .05, .95)
        for c in c0[rg.permutation(n)]:
            out = abs(c - .5) * 2; end = np.clip(1.00 - (.44 if k == 2 else .28) * rg.random() ** 1.3 - .24 * out, .44, .965); beg = rg.uniform(0, .04 + .10 * out); w = rg.uniform(.010, .016) * (1.25 if k < 2 else 1.08); b = rg.uniform(0, 1); x = k + .03 + .94 * (c + (.5 - c) * .76 * vv ** 2.1 + .016 * np.sin(vv * rg.uniform(3, 8) + rg.uniform(0, 6))); wt = w * ss(beg, beg + .06, vv) * (1 - ss(end - .26, end, vv)) ** .6
            d = 1 - np.abs(X[None] - x[:, None]) / np.maximum(wt[:, None], 1e-5); m = d > 0; m &= wt[:, None] > .0048; he = np.where(m, b + .6 * np.clip(d, 0, 1), he); sh = np.where(m, b, sh); cov = np.where(m, ss(0.0, 0.30, d), 0.0); al = np.maximum(al, cov)
    # Soften root entry (v < 0.035) so hairline cards blend without leaving short-card gaps
    al = al * ss(0.0, 0.035, v)
    bnd = nd.gaussian_filter(rg.normal(size=(H, W)), (50, 6)); bnd /= bnd.std(); k = np.clip(.12 + .62 * sh + .12 * bnd, 0, 1); a = mix(np.broadcast_to(srgb("130c08"), P.shape), srgb("553a27"), k ** 1.5); a = a * (.84 + .16 * ss(0, .22, v))[..., None]; return a, .00022 * nd.gaussian_filter(he, .5), .50 - .10 * k, 0 * u, .62 + .38 * np.clip(he, 0, 1), al
AT.want("hair", 420, 420, paint_hair, lambda u, v: st(u * .066, v * .10))

# ================================================================ write
AT.pack(); HA.pack(); print("atlas use %.2f, felt %.2f  %.1fs" % (AT.used, HA.used, time.time() - t0))
from concurrent.futures import ThreadPoolExecutor
AT.paint(); HA.paint(); late(); hair(); print("painted %.1fs" % (time.time() - t0))
AL = AT.al.copy(); solid = AL[..., 3] > .02; i = nd.distance_transform_edt(~solid, return_distances=False, return_indices=True); AL[..., :3] = AL[..., :3][tuple(i)]
imgs = [("albedo", png(AL)), ("normal", png(AT.no * .5 + .5)), ("orm", png(AT.orm[::2, ::2] * .5 + AT.orm[1::2, 1::2] * .5)), ("felt", png(HA.al[..., :3])), ("felt_n", png(HA.no * .5 + .5))]
pbr = lambda a, o, **k: dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=a), **(dict(metallicRoughnessTexture=dict(index=o)) if o is not None else dict(metallicFactor=0, roughnessFactor=.88))), **(dict(occlusionTexture=dict(index=o)) if o is not None else {}), **k)
mats = [dict(name="outfit", normalTexture=dict(index=1), **pbr(0, 2)), dict(name="hat_felt", normalTexture=dict(index=4), **pbr(3, None)), dict(name="hat_trim", normalTexture=dict(index=1), alphaMode="MASK", alphaCutoff=.5, **pbr(0, 2)), dict(name="hair", normalTexture=dict(index=1), alphaMode="MASK", alphaCutoff=.38, doubleSided=True, **pbr(0, 2))]
D = {"body": M.done(), "felt": H.done(), "ht": HT.done(), "tr": TR.done(), "hs": HS.done(), "hp": HP.done()}; write_glb(sys.argv[1], [("outfit", [(D["body"], 0)]), ("sombrero", [(D["felt"], 1), (D["ht"], 0), (D["tr"], 2)]), ("hair_side", [(D["hs"], 3)]), ("hair_top", [(D["hp"], 3)])], mats, imgs)
for m in (M, H, HT, TR, HS, HP): print({k: v for k, v in m.log.items()}, sum(m.log.values()))
print("total tris", sum(len(d[6]) for d in D.values()), "%.1f MB" % (os.path.getsize(sys.argv[1]) / 1e6), "%.1fs" % (time.time() - t0))

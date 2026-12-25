"""python3 build.py OUT.glb [hands.npz]  -> the hero's outfit (charro suit, belt, boots, sombrero, hands). See README.md"""
import sys, time
from lib import *
t0 = time.time(); AT = Atlas(2048); HA = Atlas(1024); M, H, TR = Mesh(), Mesh(), Mesh()          # M = atlas material, H = felt (recoloured by the wardrobe), TR = hat trim with cut-out alpha
RED, DRED, IVORY, LEA, BLK, SIL = map(srgb, ("a5121d", "5c0a14", "f1e8d6", "7a4520", "1d1512", "d5dbe4"))
pi = np.pi

# ================================================================ body
TOR = curve(*[(.70, .170, .120, .112), (.80, .183, .126, .118), (.86, .182, .126, .114), (.90, .176, .121, .108), (.96, .166, .117, .103), (1.02, .160, .121, .101), (1.08, .164, .128, .107), (1.14, .172, .134, .117), (1.20, .183, .138, .125), (1.26, .194, .139, .128), (1.32, .211, .128, .121), (1.370, .209, .106, .112), (1.398, .168, .088, .104), (1.420, .116, .078, .098), (1.44, .084, .067, .092)])
def torso(th, y, off=0.):
    """th: 0 = front, + = his side r (x+)"""
    k = TOR(y); W, F, B = k[..., 0] + off, k[..., 1] + off, k[..., 2] + off; sx, cz = sup(th, 2.35); f = cz > 0; pec = .010 * g2(np.abs(sx * W) - .075, .045) * g2(y - 1.245, .05) * f; bl = .008 * g2(np.abs(sx * W) - .085, .045) * g2(y - 1.25, .07) * ~f - .008 * g2(sx * W, .022) * g2(y - 1.18, .17) * ~f
    return np.stack([sx * W, y + 0 * sx, np.where(f, cz * (F + pec), cz * (B + bl))], -1)
TAX = lambda X: X * [0, 1, 0]
def w_torso(X, s):
    y, x = X[:, 1], np.abs(X[:, 0]); d = chain(y, [("pelvis", .885, .05), ("spine", 1.035, .07), ("spine2", 1.185, .07), ("chest", 0, 0)]); c = ss(.10, .20, x) * ss(1.22, 1.34, y); 
    sh = c * .30 * ss(.16, .205, x); d = {k: v * (1 - c * .55 - sh) for k, v in d.items()}; d["clav_" + s] = c * .55; d["shoulder_" + s] = sh; return pack_w(len(X), d)

# ---- jacket: half of it, mirrored. u 0 = centre back, 1 = front edge; v 0 = neck, 1 = hem
EDGE = curve((.925, .098), (.95, .088), (1.0, .074), (1.10, .062), (1.20, .058), (1.30, .062), (1.37, .070), (1.41, .078), (1.44, .083))
def y_j(u, v): hem = .928 - .014 * ss(.72, 1, u) + .010 * g2(u, .25); return 1.438 + (hem - 1.438) * v
def th_edge(y): W = TOR(y)[..., 0]; return np.arcsin(np.clip(EDGE(y) / W, 0, .985) ** (2.35 / 2))
def P_jac(u, v, off=.0085):
    y = y_j(u, v); th = pi + (th_edge(y) - pi) * u; P = torso(th, y, off + .004 * ss(.80, 1, v)); fold = .0022 * np.sin(u * 21 + 6 * v) * ss(.55, .95, v) * ss(.05, .3, u) * ss(1, .8, u) + .0025 * np.sin((y * 95) + 5 * u) * g2(u - .52, .13) * g2(y - 1.03, .09)      # hem flutes, side creases at the waist
    n = unit(P * [1, 0, 1]); return P + n * fold[..., None]
def cloth(P, base=RED, f=1.):
    a = np.broadcast_to(base, P.shape).copy(); n = fbm(P, 14 * f); a = a * (1 + .16 * n)[..., None]; weave = np.sin(P[..., 0] * 2 * pi / .0026 + P[..., 1] * 2 * pi / .0026) * np.sin((P[..., 1] + P[..., 2]) * 2 * pi / .0026); w1, w2 = fbm(P * [1, .60, 1] + 3.1, 13 * f), fbm(P * [1.0, .8, 1] - 1.7, 31 * f); rd = np.clip(1 - np.abs(w1) * 1.5, 0, 1) ** 5; r2 = np.clip(1 - np.abs(w2) * 1.5, 0, 1) ** 6
    a = a * (1 + .15 * rd - .055 + .05 * r2 - .07 * np.clip(-w1, 0, 1))[..., None]; return a * (1 + .07 * weave)[..., None], .00014 * weave + .0011 * fbm(P, 9 * f) + .00115 * rd + .00042 * r2, .80 + .08 * n - .05 * rd      # the ridges of soft creases catch the light (user, 2026-12-23: more detail and definition)
def back_motif():
    """horseshoe with a rose between scrolls, drawn on x >= 0 and mirrored"""
    a = np.linspace(-.82 * pi, 0, 60); hs = np.c_[.050 * np.cos(a + pi / 2), -.054 * np.sin(a + pi / 2) + .012, 0 * a + .0068]; hs = hs[hs[:, 0] >= -1e-3]; o = [hs, flower((0, .010), .026, 8, pi / 2), flower((0, .010), .012, 5)]
    for y, r, x, h in ((.030, .030, .100, 1), (-.040, .024, .082, -1), (.082, .021, .062, -1), (-.095, .019, .050, 1)): o += [spiral((x, y), r, pi if h > 0 else pi, 1.7, .0021, h), leaf((x + r * .7, y + h * r * .7), h * .9, .040, .0072, .2), leaf((x + r * .2, y - h * r), -h * 1.0, .032, .0060, -.2), flower((x, y), .008, 5)]
    o += [stroke([(.0, -.052), (.012, -.075), (.050, -.098)], .0022, .0016), stroke([(.052, .02), (.075, .0), (.100, .0)], .0022), stroke([(0, .072), (.02, .085), (.062, .103)], .0020), leaf((0, -.058), -pi / 2, .055, .0085, 0), leaf((0, .070), pi / 2, .040, .0080, 0), leaf((.118, .040), .5, .035, .007), leaf((.108, -.052), -.5, .030, .006)]
    return mirror(np.concatenate(o))
BACK = back_motif()
def chest_motif():
    o = [spiral((.0, .0), .026, 0, 1.6, .0020, 1), spiral((.012, -.052), .019, pi, 1.5, .0018, -1), spiral((-.006, .046), .017, 0, 1.5, .0018, -1), leaf((.022, .012), .8, .035, .0068), leaf((-.024, -.012), 3.7, .030, .0062), leaf((.02, -.075), -1.2, .034, .0062, .2), leaf((-.008, .064), 1.8, .032, .0060), stroke([(.024, -.01), (.026, -.03), (.012, -.034)], .0018), stroke([(-.02, .018), (-.022, .032), (-.006, .030)], .0018), flower((0, 0), .010, 6)]; return np.concatenate(o)
CHEST = chest_motif()
def paint_jac(u, v, P):
    al, he, ro = cloth(P); me, ao = 0 * he, 1 + 0 * he; x, y, z = [P[..., i] for i in range(3)]; bk = u < .5
    for c, w in ((.265 + .05 * (v - .5) ** 2, .0035), (.60, .003)): d = np.abs(u - c) * .42; al *= (1 - .45 * g2(d, .0016))[..., None]; he -= .0011 * g2(d, .0016); s_ = g2(np.abs(d - .005), .0008) * (np.sin(y * 2 * pi / .0065) > -.2); al = mix(al, GOLD, .75 * s_); he += .0004 * s_      # seams, topstitched
    pw = np.abs((y - 1.128) - .22 * (x - .10)); pin = (~bk) & (x > .066) & (x < .138) & (z > 0); al = al * (1 - .72 * g2(pw, .0022) * pin)[..., None]; he = he - .0016 * g2(pw, .0022) * pin; c_ = g2(np.abs(pw - .0062), .0016) * pin; al = mix(al, GOLD, .92 * np.clip(c_, 0, 1)); he = he + .0010 * c_; me = np.maximum(me, .3 * c_)      # a welt pocket, corded in gold
    pull = (~bk) * np.sin((y * 1.0 + .85 * np.abs(x - .06)) * 2 * pi / .031) * g2(y - 1.075, .050) * ss(.03, .07, x) * ss(.17, .11, x); he = he + .0013 * pull; al = al * (1 + .10 * pull)[..., None]; arm_ = np.sin((y - .9 * x) * 2 * pi / .027) * g2(x - .165, .028) * g2(y - 1.29, .055); he = he + .0014 * arm_; al = al * (1 + .12 * arm_)[..., None]      # cloth pulled by the button and by the arm
    X = np.where(bk, x, 9); a, h, r, m, o = gild(al, he, ro, me, ao, X, y - 1.215, BACK * 1.18, .0016)
    X = np.where(~bk, x, 9); a, h, r, m, o = gild(a, h, r, m, o, X - .148, y - 1.205, CHEST * 1.12, .0014)
    yk = np.where(x > .05, y - (1.385 - .25 * np.maximum(x - .05, 0)), 9); q = np.abs(yk + .040 * 1.0); br = g2(q, .0018) + g2(np.abs(q - .006), .0012); a = mix(a, GOLD, .9 * np.clip(br, 0, 1) * ss(.20, .24, u) * 0 + 0 * br)
    o = o * (1 - .30 * ss(.9, 1, v)) * (1 - .35 * g2(P[..., 0] - .20, .02) * ss(1.2, 1.3, y)); return a, h, r, m, o
AT.want("jac", 660, 800, paint_jac, P_jac); M.grid("jacket", "jac", AT, P_jac, 56, 64, w_torso, mirror=True, face=TAX)
def P_lin(u, v): return P_jac(.74 + .26 * u, v, .003)
def paint_plain(col, rough=.6, f=1.): 
    def p(u, v, P): a, h, r = cloth(P, col, f); return a, h, 0 * r + rough
    return p
AT.want("lin", 90, 90, paint_plain(DRED, .5), P_lin); M.grid("lining", "lin", AT, P_lin, 8, 40, w_torso, mirror=True, face=TAX, inn=True)

# ---- lapel: an embroidered band down the front edge
VB = lambda L, half, per, w=.0011: vine(L, half, per, w)
def band_paint(L, W, S, base=DRED, rope=True):
    """u across 0..1, v along"""
    def p(u, v, P):
        a, h, r = cloth(P, base); X, Y = v * L, (u - .5) * W; a, h, r, m, o = gild(a, h, r, 0 * h, 1 + 0 * h, X, Y, S, .0012)
        if rope:
            for e in (-1, 1): d = Y - e * (W / 2 - .0034); c = ss(.0034, .0026, np.abs(d)); tw = .5 + .5 * np.sin((X + e * d * 1.2) * 2 * pi / .0062); a = mix(a, mix(GOLD_D * .8, GOLD * 1.05, tw), c); h = h + c * (.0010 * np.sqrt(np.clip(1 - (d / .0034) ** 2, 0, 1)) + .0005 * tw); r = r * (1 - c) + .38 * c; m = np.maximum(m, .3 * c)
        return a, h, r, m, o
    return p
LB = .56; BW = .046
def P_lap(u, v):
    y = 1.436 - (1.436 - .930) * v; W_ = BW * (1 - .10 * v); vv = (y - 1.438) / (y_j(1., 1.) - 1.438); U0 = 1 - (u * W_) / .43; P = P_jac(U0, vv, .0105 + .0030 * np.sin(pi * np.clip(u, 0, 1))); return P + np.stack([0 * u, 0 * u, .0025 * (1 - u)], -1)
AT.want("lap", 84, 900, band_paint(LB, BW, VB(LB, BW * .36, .062, .0012)), P_lap); M.grid("lapel", "lap", AT, P_lap, 8, 64, w_torso, mirror=True, face=TAX)
def P_edge(u, v): c = P_lap(0 * u, v); a = u * 2 * pi; return c + np.stack([-.0045 * np.cos(a), 0 * a, .0045 * np.sin(a) - .003], -1)                         # corded front edge
def rope_paint(L, per=.0062, R=.004, c1=GOLD, c2=GOLD_D):
    def p(u, v, P): tw = .5 + .5 * np.sin((v * L / per + u) * 2 * pi); return mix(c2 * .75, c1 * 1.05, tw), .0010 * tw, .40 + 0 * u, .30 + 0 * u, .65 + .35 * tw
    return p
AT.want("cord", 26, 900, rope_paint(LB), P_edge); M.grid("edge cord", "cord", AT, P_edge, 8, 90, w_torso, mirror=True)
def P_hem(u, v): th = pi + (th_edge(y_j(1., 1.)) - pi) * v; uu = v; vv = 1 - (1 - u) * .040 / .51; return P_jac(uu, vv, .0100 + .002 * np.sin(pi * u))
AT.want("hem", 74, 720, band_paint(.44, .040, VB(.44, .0145, .055, .0012)), P_hem); M.grid("hem band", "hem", AT, P_hem, 6, 56, w_torso, mirror=True, face=TAX)

# ---- shirt: pleated front, stand collar
def P_shirt(u, v): y = 1.43 - .53 * v; th = (u - .5) * 2.05; return torso(th, y, .0005)
def paint_shirt(u, v, P):
    x = P[..., 0]; a, h, r = cloth(P, IVORY, .7); pl = np.abs(((np.abs(x) - .012) / .0085) % 1 - .5) * 2; on = ss(.010, .014, np.abs(x)); h = h * .5 + on * .0012 * pl; a = a * (1 - .20 * on * ss(.35, 0, pl))[..., None]; pk = ss(.0115, .010, np.abs(x)); h = h + .0012 * pk; stt = g2(np.abs(np.abs(x) - .0085), .0006) * (np.sin(P[..., 1] * 2 * pi / .005) > 0); a = a * (1 - .25 * stt)[..., None]
    sh = ss(.085, .035, np.abs(x)); return a * (.62 + .38 * sh)[..., None], h, .7 + 0 * h, 0 * h, .55 + .45 * sh
AT.want("shirt", 330, 470, paint_shirt, P_shirt); M.grid("shirt", "shirt", AT, P_shirt, 26, 36, w_torso, face=TAX)
def P_col(u, v):
    th = u * 2 * pi; k = 1 - v; R = curve((0, .079, .064, .080), (.5, .0745, .059, .084), (1, .0755, .060, .086))(k); y = 1.398 + .049 * k - .010 * k * np.cos(th) * 1.3; return np.stack([np.sin(th) * R[..., 0], y, np.where(np.cos(th) > 0, np.cos(th) * R[..., 1], np.cos(th) * R[..., 2])], -1)
AT.want("col", 300, 40, lambda u, v, P: (cloth(P, IVORY, .7)[0], .0008 * ss(.12, .16, v), .7 + 0 * u), P_col); M.grid("shirt collar", "col", AT, P_col, 48, 6, w_torso); M.grid("collar inside", "col", AT, lambda u, v: P_col(u, v) * [.965, 1, .965], 48, 6, w_torso, inn=True)
M.grid("collar seal", "lin", AT, lambda u, v: P_col(u, 1 - 0 * v) * np.stack([1 - .38 * v, 1 + 0 * v, 1 - .38 * v], -1), 36, 2, w_torso, face=(0, 1, 0))

# ---- jacket collar: a rolled band snug round the shirt collar, meeting the lapels
def P_jcol(u, v): th = pi - u * (pi - .95); k = 1 - v; y = 1.425 + .028 * np.sin(k * 2.6) - .004 * k; o = .006 + .011 * v + .004 * np.sin(pi * v); R = TOR(1.44 + 0 * u); return np.stack([np.sin(th) * (R[..., 0] + o), y - .010 * ss(.5, 1, u), np.where(np.cos(th) > 0, np.cos(th) * (R[..., 1] + o), np.cos(th) * (R[..., 2] + o))], -1)
def tr(p): return lambda u, v, P: p(v, u, P)
AT.want("jcol", 330, 66, tr(band_paint(.22, .036, VB(.22, .0125, .055, .0011))), P_jcol); M.grid("jacket collar", "jcol", AT, P_jcol, 28, 10, w_torso, mirror=True, face=TAX)

# ================================================================ sleeves. s = metres down the arm from the shoulder joint, a = angle (0 = outer side, + = front)
SH, EL, WR = JN("shoulder_r"), JN("elbow_r"), JN("hand_r"); AX = unit(WR - SH); OU = A([-AX[1], AX[0], 0.]); ZZ = A([0, 0, 1.])
def arm(s, a, r, rz=None): return SH + s[..., None] * AX + (np.cos(a) * r)[..., None] * OU + (np.sin(a) * (r if rz is None else rz))[..., None] * ZZ
RAD = curve((-.075, .001), (-.072, .020), (-.06, .044), (-.04, .058), (-.015, .0655), (.03, .0700), (.08, .0695), (.15, .066), (.22, .061), (.28, .0565), (.31, .0555), (.36, .054), (.43, .0485), (.50, .0425), (.545, .0405), (.575, .0415))
def w_arm(X, s):
    t = (A(X, float) - SH) @ AX; d = chain(t, [("clav_", -.052, .045), ("shoulder_", .095, .105), ("uarm_", .30, .048), ("elbow_", .40, .07), ("fore_", 0, 0)]); return pack_w(len(X), {k + s: v for k, v in d.items()})
def f_slv(s, a):      # the folds of the sleeve: stacked inside the elbow, spiralling down the forearm, pushed up over the cuff, dragged from the armpit
    inn = .5 - .5 * np.cos(a); return .0050 * np.sin(s * 2 * pi / .029 + 2.6 * np.sin(a * 2) + 1.3 * np.sin(s * 60 + a)) * g2(s - .30, .046) * (.10 + .90 * inn) + .0030 * fbm(np.stack([s * 9 + .5 * np.sin(a), np.cos(a) * .7, np.sin(a) * .7], -1), 2.6) + .0032 * np.sin(s * 2 * pi / .036 + 2 * a) * g2(s - .06, .038) * inn + .0021 * np.sin(s * 2 * pi / .047 + 1.0 * a + 1.5 * np.sin(2 * a)) * g2(s - .43, .060) * (.35 + .65 * inn) + .0019 * np.sin(s * 2 * pi / .048 - 1.0 * a) * g2(s - .185, .055)
def P_slv(u, v):
    s = np.interp(v, [0, .10, 1], [-.0745, -.02, .572]); a = (u - .5) * 2 * pi; r = RAD(s); return arm(s, a, r + f_slv(s, a) * ss(-.05, .0, s))
def slv_motif():
    o = [vine(.42, .021, .105, .0015) + [.06, 0, 0]]; o += [flower((.035, 0), .024, 8), spiral((.045, .030), .013, 0, 1.4, .0016), spiral((.045, -.030), .013, 0, 1.4, .0016, -1), leaf((.008, .0), pi, .035, .008, 0), leaf((.014, .015), 2.4, .032, .006), leaf((.014, -.015), -2.4, .032, .006)]; return np.concatenate(o)
SLV = slv_motif()
def paint_slv(u, v, P):
    a_, h, r = cloth(P); s = np.interp(v, [0, .10, 1], [-.0745, -.02, .572]); a = (u - .5) * 2 * pi; t = a * RAD(s); q = np.abs(np.abs(a) - 2.75) * RAD(s); fo = f_slv(s, a); a_ = a_ * np.clip(1 + 30 * fo, .70, 1.16)[..., None] * (1 - .4 * g2(q, .0016))[..., None]; h = h - .001 * g2(q, .0016); a_, h, r, m, o = gild(a_, h, r, 0 * h, 1 + 0 * h, s, t, SLV, .0013)
    ah = np.abs(s - .012 + .010 * np.cos(a)); c = ss(.0042, .0034, ah); tw = .5 + .5 * np.sin((t + s) * 2 * pi / .0075); a_ = mix(a_, mix(GOLD_D * .8, GOLD, tw), c); h = h + c * .0012; r = r * (1 - c) + .4 * c; m = np.maximum(m, .3 * c); return a_, h, r, m, o * (1 - .3 * g2(s - .30, .05) * (np.abs(a) > 1.8))          # piped armhole
AT.want("slv", 430, 800, paint_slv, P_slv); M.grid("sleeve", "slv", AT, P_slv, 32, 76, w_arm, mirror=True, vs=np.r_[np.linspace(0, .10, 11), np.linspace(.115, 1, 66)])
def P_cuf(u, v): s = .505 + .070 * v; a = (u - .5) * 2 * pi; return arm(s, a, RAD(s) + .0030 + .0035 * ss(.0, 1, v))
def paint_cuf(u, v, P):
    f = band_paint(.27, .070, np.concatenate([vine(.27, .021, .0675, .0014)])); return f(v, u, P)
AT.want("cuf", 330, 88, paint_cuf, P_cuf); M.grid("cuff", "cuf", AT, P_cuf, 36, 6, w_arm, mirror=True)
def P_cui(u, v): s = .576 - .03 * v; a = (u - .5) * 2 * pi; return arm(s, a, (RAD(s) + .0062) * (1 - .10 * ss(0, .25, v)))
AT.want("cui", 60, 12, paint_plain(DRED), P_cui); M.grid("cuff inside", "cui", AT, P_cui, 32, 3, w_arm, mirror=True, inn=True)
def P_sc(u, v): s = .555 + .036 * v; a = (u - .5) * 2 * pi; return arm(s, a, .0352 + .0015 * np.sin(v * pi) + 0 * u, .0322 + 0 * u)
def paint_sc(u, v, P): a, h, r = cloth(P, IVORY, .7); e = g2(np.abs(v - .86), .03); return a * (1 - .2 * e)[..., None], h * .4 - .0006 * e, .7 + 0 * h
AT.want("sc", 160, 40, paint_sc, P_sc); M.grid("shirt cuff", "sc", AT, P_sc, 28, 5, w_arm, mirror=True)

# ================================================================ trousers: one tube a leg; above the crotch smoothly eased into a unified pelvis saddle (no flat-wall pinch)
LEG = curve(*[(.935, .002, .160, .104, .094, 0), (.905, .003, .170, .118, .105, 0), (.89, .005, .177, .125, .112, 0), (.86, .010, .181, .126, .118, 0), (.82, .024, .172, .126, .127, 0), (.78, .048, .152, .119, .126, .0), (.74, .080, .118, .108, .118, 0), (.70, .098, .097, .101, .107, 0), (.62, .101, .092, .094, .097, 0), (.52, .100, .083, .081, .086, .001), (.44, .100, .074, .074, .072, .004), (.40, .100, .0725, .073, .071, .003), (.34, .100, .073, .067, .082, -.002), (.27, .100, .070, .062, .079, -.004), (.18, .100, .0665, .062, .067, 0), (.11, .100, .0705, .070, .070, .006), (.055, .100, .0785, .084, .078, .012)][::-1])
def P_leg(u, v):
    y = .935 - (.935 - .055) * v; k = LEG(y); a = (u - .5) * 2 * pi; sx, cz = sup(a + pi / 2, 2.15); x = k[..., 0] + k[..., 1] * sx; butt = .012 * g2(x - .088, .058) * g2(y - .835, .058) * (cz < 0); z = np.where(cz > 0, cz * k[..., 2], cz * (k[..., 3] + butt)) + k[..., 4]
    # Smoothly clamp inner seam so the mirrored halves meet tangent at x=0 above y=0.73 without a harsh flat crease
    xm = np.where(y > .730, .0002, .0018); x = xm + .5 * ((x - xm) + np.sqrt((x - xm) ** 2 + (np.where(y > .730, .00018, .00002))))
    bk = cz < 0
    f = .0050 * np.sin(y * 2 * pi / .034 + 1.2 * np.sin(a)) * g2(y - .425, .040) * np.where(bk, 1, .30) + .0045 * np.sin(y * 2 * pi / .030 + 1.5 * np.sin(a + .7)) * g2(y - .125, .045) + .0022 * np.sin((y + .5 * np.abs(x)) * 2 * pi / .036) * g2(y - .765, .035) * g2(x - .06, .05) + .0028 * fbm(np.stack([y * 7, np.cos(a) * .8, np.sin(a) * .8], -1), 2.4); crease = .0045 * g2(np.abs(x - k[..., 0]), .010) * ss(.80, .70, y) * ss(1.0, .5, g2(y - .43, .05))
    f = f * np.where(y > .70, ss(.004, .045, x), 1); dx, dz = x - k[..., 0], z; L = np.hypot(dx, dz) + 1e-6; x2 = np.maximum(x + f * dx / L, xm); return np.stack([x2, y + 0 * x, z + f * dz / L + np.sign(cz) * crease * (np.abs(cz) > .3)], -1)
def w_leg(X, s):
    y, x = X[:, 1], np.abs(X[:, 0]); d = chain(-y, [("pelvis", -.785, .080), ("hip_", -.65, .055), ("thigh_", -.42, .045), ("knee_", -.33, .05), ("shin_", 0, 0)])
    # Keep midline crotch/seat saddle strongly pelvis-weighted so wide stances and runner slide never split/pinch the inseam
    mid = ss(.070, .006, x) * ss(.700, .785, y)
    d = {k: (v + (1.0 - v) * mid * .88 if k == "pelvis" else v * (1.0 - mid * .88)) for k, v in d.items()}
    return pack_w(len(X), {k + (s if k[-1] == "_" else ""): v for k, v in d.items()})
def paint_leg(u, v, P):
    a, h, r = cloth(P); y = P[..., 1]; an = (u - .5) * 2 * pi; k = LEG(y); kn = np.sin(y * 2 * pi / .034 + 1.2 * np.sin(an)) * g2(y - .425, .050) + np.sin(y * 2 * pi / .030 + 1.5 * np.sin(an + .7)) * g2(y - .125, .050) + np.sin((y + .6 * np.abs(P[..., 0])) * 2 * pi / .034) * g2(y - .76, .04); a = a * (1 + .13 * kn)[..., None]; h = h + .0010 * kn; q = np.abs(P[..., 0] - .002); c = g2(q, .0028) * (y > .73); a = a * (1 - .20 * c)[..., None]; h = h - .0007 * c; x = P[..., 0]; po = np.abs((y - .885) - .55 * (x - .095)) * (P[..., 2] > 0) + 9 * (P[..., 2] <= 0) + 9 * ((x < .085) | (x > .16)); s_ = g2(po, .0016); a = mix(a * (1 - .5 * s_)[..., None], GOLD, .8 * g2(np.abs(po - .005), .0009)); h = h - .001 * s_
    o = 1 - .22 * g2(y - .74, .035) * ss(.05, 0, x) - .25 * ss(.10, .055, y); return a, h, r, 0 * h, o
AT.want("leg", 420, 860, paint_leg, P_leg); M.grid("trousers", "leg", AT, P_leg, 40, 88, w_leg, mirror=True)
def P_leg_in(u, v): y = .055 + .05 * v; k = LEG(y); a = (u - .5) * 2 * pi; return np.stack([k[..., 0] + (k[..., 1] - .003 - .006 * v) * np.cos(a), y, k[..., 4] + (k[..., 2] - .003 - .006 * v) * np.sin(a)], -1)
AT.want("legin", 40, 12, paint_plain(DRED), P_leg_in); M.grid("hem inside", "legin", AT, P_leg_in, 32, 3, w_leg, mirror=True, inn=True)
LS = .80; SW = .044
def P_str(u, v): y = .872 - (.872 - .060) * v; W = SW; k = LEG(y); a = (u - .5) * W / k[..., 1]; vv = (.935 - y) / (.935 - .055); P = P_leg(.5 + a / (2 * pi), vv); return P + np.stack([.0024 + .0018 * np.cos((u - .5) * pi), 0 * u, 0 * u], -1)
AT.want("str", 72, 860, band_paint(LS, SW, vine(LS, .0145, .0667, .0012), BLK * 1.3), P_str); M.grid("side stripe", "str", AT, P_str, 6, 96, w_leg, mirror=True, face=(1, 0, 0))

# ================================================================ rosettes: one texture, many places
def P_ros(u, v): a = u * 2 * pi; r = v; pet = 1 + .10 * np.cos(8 * a) * ss(.45, 1, v); z = .42 * (1 - r ** 2.2) + .10 * g2(r - .62, .10) + .16 * g2(r, .28); return np.stack([np.cos(a) * r * pet, np.sin(a) * r * pet, z * ss(1.02, .96, v) + 0 * a], -1)
def paint_ros(u, v, P): a = u * 2 * pi; g = np.abs(np.cos(4 * a)) * ss(.40, .55, v); d = np.clip(1.0 - .75 * (1 - g) * ss(.40, .5, v) - .55 * g2(v - .40, .035) - .5 * ss(.93, 1, v), .1, 1); return mix(SIL * .28, SIL * 1.08, d), .02 * d, .22 + .2 * (1 - d), .30 + 0 * u, d
AT.want("ros", 128, 48, paint_ros, lambda u, v: P_ros(u, v) * .009)
def paint_rog(u, v, P): r = paint_ros(u, v, P); return (mix(GOLD_D * .7, GOLD * 1.08, r[4]),) + r[1:]
AT.want("rog", 128, 48, paint_rog, lambda u, v: P_ros(u, v) * .009)
def rosette(name, c, n, R, w, key="ros", nu=16, nv=5, mir=True, up=(0, 1, 0)):
    n = unit(A(n, float)); t = unit(np.cross(up, n)); b = np.cross(n, t); B = np.stack([t, b, n], 0); M.grid(name, key, AT, lambda u, v: A(c) + (P_ros(u, v) * R) @ B, nu, nv, w, mirror=mir, face=n, vs=A([0, .30, .42, .62, .92, 1.]) if nv == 5 else None)
def on(P, u, v, e=4e-3): p = P(A(u), A(v)); n = np.cross(P(A(u), A(v + e)) - P(A(u), A(v - e)), P(A(u + e), A(v)) - P(A(u - e), A(v))); return p, unit(n)
for i in range(15):
    y = .845 - i * .0535; v = (.872 - y) / (.872 - .060); p, n = on(P_str, .5, v); n = n * np.sign(n[0]); rosette("trouser buttons", p + n * .0005, n, .0118, lambda X, s, y=y: w_leg(np.tile([[.18, y, 0]], (len(X), 1)), s))
for i in range(6): s = A(.375 + i * .031); a = A(-1.9); r = RAD(s) + .0015; p = arm(s, a, r); rosette("sleeve buttons", p, np.cos(a) * OU + np.sin(a) * ZZ, .0072, lambda X, sd, s=s: w_arm(np.tile(SH + s * AX, (len(X), 1)), sd), nu=12)
for i, y in enumerate((1.27, 1.205, 1.14, 1.075, 1.01)): v = (1.436 - y) / (1.436 - .930); p, n = on(P_lap, .5, v); n = n * np.sign(n[2]); rosette("jacket buttons", p + n * .001, n, .0125, lambda X, s, p=p: w_torso(np.tile(p, (len(X), 1)), s))
# the chains that hold the jacket: two links each side of a hanging bar
def tube(C, r): 
    def P(u, v): a = u * 2 * pi; c = C(v); e = 1e-3; t = unit(C(np.clip(v + e, 0, 1)) - C(np.clip(v - e, 0, 1))); s = unit(np.cross(t, A([.01, 1, .02]))); b = np.cross(t, s); rr = (r(v) if callable(r) else r + 0 * v); return c + (np.cos(a) * rr)[..., None] * s + (np.sin(a) * rr)[..., None] * b
    return P
for y in (1.205, 1.075):
    v = (1.436 - y) / (1.436 - .930); p, n = on(P_lap, .5, v)
    C = lambda t, p=p: np.stack([p[0] * (1 - 2 * t), p[1] - .020 * np.sin(pi * t), p[2] + .008 + .010 * np.sin(pi * t)], -1)
    for d in (0, .007): M.grid("jacket chains", "chain", AT, tube(lambda t, C=C, d=d: C(t) - np.stack([0 * t, d * np.sin(pi * t), 0 * t], -1), .0024), 6, 40, w_torso)
AT.want("chain", 20, 300, rope_paint(.13, .0085, .003, SIL * 1.05, SIL * .35), tube(C, .0024))

# ================================================================ bow tie (mono): two loops, a knot, two tails
def pillow(c, L, h0, h1, d, ang, sag=0., tail=False):
    def P(u, v): a = u * 2 * pi; x = v * L; h = (h0 + (h1 - h0) * ss(0, .9, v) + (.010 * np.cos(v * 9) if not tail else 0)) * .5; n = 1.0 if tail else 1; dz = d * (np.sin(np.clip(v, 0, 1) * pi) ** .6 + .10) * (.35 if tail else 1); cx, cy = np.cos(a), np.sin(a); y = np.sign(cy) * np.abs(cy) ** .7 * h; z = np.sign(cx) * np.abs(cx) ** .9 * dz + .0030 * np.sin(y * 330) * ss(.75, .0, v); s, c_ = np.sin(ang), np.cos(ang); return A(c) + np.stack([x * c_ - y * s, x * s + y * c_ - sag * v * v, z], -1)
    return P
BOW = A([.010, 1.392, .1035]); LOOP = pillow(BOW, .082, .026, .062, .014, .10, .010); T0 = pillow(BOW + [.002, -.010, -.004], .118, .022, .050, .006, -1.22, .0, True)
def TAIL(u, v): P = T0(u, v); return P + np.stack([0 * u, 0 * u, np.maximum(TOR(P[..., 1])[..., 1] + .013 - BOW[2] - .004, 0)], -1)
BOWM = mirror(np.concatenate([vine(.075, .020, .050, .0016) + [.004, 0, 0], leaf((.070, .016), .7, .016, .004), leaf((.070, -.016), -.7, .016, .004)]))
def paint_bow(L, h1):
    def p(u, v, P): a = u * 2 * pi; y = np.sin(a) * h1 * .5; al, h, r = cloth(P, DRED * .9); X = np.where(np.cos(a) > -.1, v * L, 9); al, h, r, m, o = gild(al, h, r * .6, 0 * h, 1 + 0 * h, X, y, BOWM * [L / .080, h1 / .056, 1], .0010); e = ss(.0040, .0028, np.abs(np.abs(y) - h1 * .5 + .004)) + ss(.95, .965, v); e = np.clip(e, 0, 1); return mix(al, GOLD, e), h + .0006 * e, r * (1 - e) + .4 * e, np.maximum(m, .3 * e), o * (.45 + .55 * ss(0, .30, v))
    return p
AT.want("loop", 200, 190, paint_bow(.082, .060), LOOP); AT.want("tail", 160, 230, paint_bow(.112, .044), TAIL)
for n_, P_, k in (("bow loops", LOOP, "loop"), ("bow tails", TAIL, "tail")): M.grid(n_, k, AT, P_, 22, 16, rigid("chest"), mirror=True)
def P_knot(u, v): a = u * 2 * pi; p = v * pi; return BOW * [0, 1, 1] + np.stack([.0165 * np.sin(p) ** .7 * np.cos(a), .0185 * np.cos(p), .0165 * np.sin(p) ** .7 * np.sin(a) + .004], -1)
AT.want("knot", 120, 60, lambda u, v, P: gild(*cloth(P, DRED)[:3], 0 * u, 1 + 0 * u, (u - .25) * .10, (v - .5) * .035, flower((0, 0), .013, 6), .001), P_knot); M.grid("bow knot", "knot", AT, P_knot, 20, 10, rigid("chest"))

# ================================================================ belt and buckle
def P_belt(u, v): th = u * 2 * pi; y = .912 - .052 * v; b = .0035 * (1 - np.abs(2 * v - 1) ** 6); return torso(th, y, .0085 + b)
BV = np.concatenate([vine(1.02, .0150, .068, .0013)])
def paint_belt(u, v, P):
    n = fbm(P, 30); a = mix(np.broadcast_to(LEA, P.shape), LEA * .55, .5 + .8 * n); X, Y = u * 1.02, (v - .5) * .052; a, h, r, m, o = gild(a, .0002 * noise(P, 600), .48 + .1 * n, 0 * u, 1 + 0 * u, X, Y, BV, .0011, srgb("f0dfb8"), .00035)
    for e in (-1, 1): d = np.abs(Y - e * .0212); s_ = ss(.0011, .0007, d) * (np.sin(X * 2 * pi / .0058) > -.3); a = mix(a * (1 - .5 * ss(.0022, .0012, d))[..., None], srgb("f0dfb8"), s_); h = h - .0006 * ss(.0022, .0012, d) + .0005 * s_
    return a, h, r, m * 0, o
AT.want("belt", 1020, 60, paint_belt, P_belt); M.grid("belt", "belt", AT, P_belt, 88, 8, lambda X, s: pack_w(len(X), {"pelvis": .5, "spine": .5}))
BC = A([0, .886, torso(A(0.), A(.886), 0.)[2] + .0145])
def P_buc(u, v): a = u * 2 * pi; r = v; ex = 2.6; cx, cy = np.cos(a), np.sin(a); q = (np.abs(cx) ** ex + np.abs(cy) ** ex) ** (-1 / ex); z = .0050 * (1 - r ** 4) + .0030 * g2(r - .90, .045); z = np.where(v > .985, -.006, z); return BC + np.stack([.050 * q * r * cx, .0345 * q * r * cy, z - .014 * (.05 * q * r * cx / .05) ** 2 * .6], -1)
def buc_motif(): a = np.linspace(-.80 * pi, .80 * pi, 60) + pi / 2; return np.concatenate([np.c_[.0165 * np.cos(a), .0165 * np.sin(a) - .001, 0 * a + .0034], flower((0, 0), .0095, 5, pi / 2)] + [np.concatenate([spiral((s * .030, .006), .0075, pi / 2 - s * pi / 2, 1.3, .0011, s), spiral((s * .030, -.0095), .0065, pi / 2 - s * pi / 2, 1.3, .0011, -s), leaf((s * .036, -.002), 0 if s > 0 else pi, .009, .0022, 0)]) for s in (-1, 1)])
BM = buc_motif()
def paint_buc(u, v, P):
    X, Y = P[..., 0], P[..., 1] - BC[1]; en = .5 + .5 * np.sin((X + Y) * 2 * pi / .0021) * np.sin((X - Y) * 2 * pi / .0021); a = np.broadcast_to(SIL, P.shape) * (.55 + .35 * en)[..., None]; a, h, r, m, o = gild(a, .0001 * en, .25 + 0 * u, .3 + 0 * u, 1 + 0 * u, X, Y, BM, .0018, soft=.0003); rm = g2(v - .90, .055); tw = .5 + .5 * np.sin(u * 2 * pi * 44 + v * 22); return mix(a, mix(GOLD_D * .6, GOLD * 1.1, tw), rm * 1.4), h + .0010 * rm * tw, r, m, o * (1 - .5 * g2(v - .80, .03))
def P_bucq(u, v):                                                                                                     # the same plaque on a square grid: better texels
    x, y = 2 * u - 1, 1 - 2 * v; r = np.maximum(np.abs(x), np.abs(y)); a = np.arctan2(y, x); return P_buc((a / (2 * pi)) % 1, r)
AT.want("buc", 230, 170, lambda u, v, P: paint_buc((np.arctan2(1 - 2 * v, 2 * u - 1) / (2 * pi)) % 1, np.maximum(np.abs(2 * u - 1), np.abs(2 * v - 1)), P), P_bucq); M.grid("buckle", "buc", AT, P_bucq, 40, 40, face=(0, 0, 1), weights= lambda X, s: pack_w(len(X), {"pelvis": .5, "spine": .5}))
exec(open(HERE + "/build2.py").read())

"""Skin sheet (head, eyes, mouth, hands, neck): the 2-5 Jake's painted face where it was seen from the front, skin grown from it elsewhere."""
import cv2, numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from kit import *
from texture import *
import head as H
import hair as HR

SZ = 2048
RECT = {"eye": (.725, .075, .070), "cav": (.82, .005, .16, .125), "sock": (.65, .16, .15, .04), "tongue": (.82, .14, .07, .06), "teeth_l": (.90, .14, .08, .028), "teeth_u": (.90, .172, .08, .028), "hand": (.64, .215, .355, .51), "neck": (.64, .735, .355, .26)}
FU = PchipInterpolator([0, .005, .20, .60, .62, .63], [0, .004, .075, .60, .622, .63]); FV = PchipInterpolator([0, .005, .27, .73, .995, 1], [0, .004, .10, .90, .996, 1])
HAIR_D = np.array([.17, .092, .050])


def layout(h, comp, isl, ec):
    """new uv for the head: the face gets most of the sheet"""
    uv = h["UV"].astype(np.float64).copy(); o = uv.copy(); s = isl == 0; o[s] = np.c_[FU(uv[s, 0]), FV(uv[s, 1])]
    def put(i, r): q = uv[i]; lo, hi = q.min(0), q.max(0); o[i] = np.array(r[:2]) + .003 + (q - lo) / (hi - lo) * (np.array(r[2:]) - .006)
    put(isl == 1, RECT["cav"]); put((isl == 2), RECT["sock"][:2] + (.07, .04)); put(isl == 3, (RECT["sock"][0] + .075, RECT["sock"][1], .07, .04)); put(comp == 5, RECT["tongue"]); put(comp == 3, RECT["teeth_l"]); put(comp == 4, RECT["teeth_u"])
    for k, c in ((-1, 2), (1, 6)):
        i = comp == c; d = h["P"][i] - ec[k]; d /= np.linalg.norm(d, axis=1, keepdims=True); th = np.arccos(np.clip(d[:, 2], -1, 1)); a = np.arctan2(d[:, 1], d[:, 0]); r = np.minimum(th / np.radians(95), 1) * RECT["eye"][2]; o[i] = np.c_[RECT["eye"][0] + r * np.cos(a), RECT["eye"][1] - r * np.sin(a)]
    return o.astype(np.float32)


def bake(P, N, uv, F, W=SZ, Hh=SZ):      # texel -> position, normal
    q = np.c_[uv[:, 0] * W, uv[:, 1] * Hh, np.zeros(len(uv))]; _, i, w = raster(q, F, W, Hh); ok = i >= 0; fi = F[i[ok]]; ww = w[ok][..., None]; n = (N[fi] * ww).sum(1); return ok, (P[fi] * ww).sum(1), n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9), fi, ww


def occl(b, p, n, dist=.05, rays=48, seed=1):      # how open each point is (0..1)
    rng = np.random.default_rng(seed); o = np.zeros(len(p), np.float32); t1 = np.cross(n, np.where(np.abs(n[:, :1]) < .8, [[1., 0, 0]], [[0, 1., 0]])); t1 /= np.linalg.norm(t1, axis=1, keepdims=True); t2 = np.cross(n, t1)
    for k in range(rays):
        r = np.sqrt((k + .5) / rays); a = 2.39996 * k + rng.random(len(p)) * .8; d = t1 * (r * np.cos(a))[:, None] + t2 * (r * np.sin(a))[:, None] + n * np.sqrt(1 - r * r); x, _, _ = b.ray(p + n * .0008, d, dist); o += np.where(x < 0, 1, np.clip(x / dist, 0, 1) ** .7)
    return o / rays


def face_mask(xy):      # in the painting's coordinates: 1 = trust it
    x, y = xy[:, 0] + .0013, xy[:, 1]; ax = np.abs(x)
    side = np.interp(y, [1.4305, 1.4385, 1.452, 1.470, 1.49, 1.51, 1.55, 1.566, 1.572, 1.600, 1.625, 1.640], [.040, .052, .062, .070, .073, .075, .076, .077, .0815, .0815, .078, .074]); top = np.full(len(x), 1.660)
    return smooth(0, .010, side - ax) * smooth(0, .009, top - y) 


def paint(h, comp, isl, ec, fl, old_alb, extra=(), cover=None):
    """returns albedo, roughness; extra: more meshes drawn on the same sheet: (P, N, uv, F, kind)"""
    uv = h["uv2"]; P, N, F = h["P"], h["N"], h["F"]; alb = np.zeros((SZ, SZ, 3), np.float32); rgh = np.full((SZ, SZ), .62, np.float32); done = np.zeros((SZ, SZ), bool)
    src = cv2.medianBlur((fl["c"] * 255).astype(np.uint8), 13).astype(np.float32) / 255; hs = cv2.cvtColor(src, cv2.COLOR_RGB2HSV); gy = fl['cy'] + fl['px'] / 2 / fl['s'] - np.arange(fl['px']) / fl['s']; strand = ((hs[..., 1] > .47) | (hs[..., 2] < .55)) & (gy > 1.6015)[:, None]; strand = cv2.dilate(strand.astype(np.uint8), np.ones((19, 19), np.uint8)); small = cv2.resize(src, None, fx=.2, fy=.2, interpolation=cv2.INTER_AREA); sm = cv2.resize(strand, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST); grown = cv2.resize(cv2.inpaint((small * 255).astype(np.uint8), sm, 7, cv2.INPAINT_TELEA), (src.shape[1], src.shape[0]), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255; sw = cv2.GaussianBlur(strand.astype(np.float32), (0, 0), 5)[..., None]; src = src * (1 - sw) + grown * sw; src = src * .8 + .2 * cv2.bilateralFilter(src, 9, .1, 5); fl = dict(fl, c=src)
    sk = isl[F[:, 0]] == 0; ok, p, n, fi, ww = bake(P, N, uv, F[sk]); xy = H.T2i(p[:, :2]); c = H.at(fl, "c", xy); m = face_mask(xy) * np.maximum(smooth(.012, .006, np.abs(fl['Tz'](H.at(fl, 'z', xy)) - p[:, 2])), smooth(1.452, 1.464, xy[:, 1])) * np.maximum(smooth(.03, .07, c.mean(1)), smooth(1.448, 1.456, xy[:, 1])) * (H.at(fl, 'n', xy)[:, 2] > .15) * smooth(.12, .42, n[:, 2]) * (p[:, 2] > .06)
    # inside the lids and behind the lips: no painted eye there
    rim, inkU, inkL = np.zeros(len(p), bool), np.zeros(len(p)), np.zeros(len(p))
    for k in (-1, 1):
        r = p - ec[k]; l = np.linalg.norm(r, axis=1); rim |= (l < .0245) & ((n * r).sum(1) < l * .05) & (r[:, 2] > -.004)
        L_ = H.LID[k]; box = np.ones(len(p), bool)
        for part, s in (("up", -1), ("lo", 1)):      # the painted eyeball just past the rim: take the lid's own colour a step outward instead
            q = np.array(L_[part]); o = np.argsort(q[:, 0]); yr = np.interp(xy[:, 0], q[o, 0], q[o, 1]); gap = (xy[:, 1] - yr) * s; near = (l < .03) & (xy[:, 0] > q[:, 0].min()) & (xy[:, 0] < q[:, 0].max()) & (gap > -.0009) & (gap < .006)
            mid = np.interp(xy[:, 0], q[o, 0], np.array([np.interp(t, np.array(L_["lo"])[np.argsort(np.array(L_["lo"])[:, 0]), 0], np.array(L_["lo"])[np.argsort(np.array(L_["lo"])[:, 0]), 1]) for t in q[o, 0]]) * .5 + q[o, 1] * .5); near &= (xy[:, 1] > mid) if part == "up" else (xy[:, 1] < mid)
            u = np.clip((xy[:, 0] - q[:, 0].min()) / np.ptp(q[:, 0]), 0, 1); u = u if k > 0 else 1 - u; fr = (l < .034) * smooth(-.0042 if k < 0 else -.0012, 0, xy[:, 0] - q[:, 0].min()) * smooth(-.0042 if k > 0 else -.0012, 0, q[:, 0].max() - xy[:, 0]) * (r[:, 2] > 0)
            if part == "up": th = .0013 + .0014 * smooth(.05, .75, u); inkU = np.maximum(inkU, smooth(-th - .0006, -th, gap) * fr * (xy[:, 1] > mid - .001))      # lashes: thicker toward the outer corner
            else: inkL = np.maximum(inkL, smooth(-.0011, -.0003, gap) * smooth(.15, .7, u) * fr * (xy[:, 1] < mid + .001))
            box &= (gap > (-.0035 if part == 'up' else -.0012)) & (xy[:, 0] > q[:, 0].min() - .0006) & (xy[:, 0] < q[:, 0].max() + .0006)
            if near.any(): c[near] = H.at(fl, "c", np.c_[xy[near, 0], np.full(near.sum(), 0) + yr[near] - s * .0011])
        rim &= box | (l > .034)
    # skin beyond the painting: grown from its edge, colour by place, texture by shape
    img = np.zeros((SZ, SZ, 3), np.float32); w = np.zeros((SZ, SZ), bool); tone = np.zeros((SZ, SZ, 3), np.float32); lum = c.mean(1); trust = (m > .75) & (lum > .52) & (c[:, 0] > c[:, 2] * 1.25); t_ = np.zeros((SZ, SZ), bool); t_[ok] = trust; tone[ok] = c * trust[:, None]
    base = np.median(c[trust], axis=0); g = fill(tone, t_)[ok]; far = smooth(.055, .10, np.abs(p[:, 0])) * .5 + smooth(.09, .03, p[:, 2]) * .5; g = g * (1 - .75 * far[:, None]) + base * np.array([.93, .88, .84]) * (.75 * far[:, None])
    b = Bvh(P, F[np.isin(comp[F[:, 0]], (0, 3, 4, 5))]); ao = occl(b, p, n, .035); wide = smooth(.2, .95, ao); ear = smooth(.084, .090, np.abs(p[:, 0])) * smooth(.066, .056, p[:, 2]) * smooth(1.618, 1.628, p[:, 1]) * smooth(1.735, 1.720, p[:, 1]) * smooth(-.040, -.030, p[:, 2]); fine = occl(b, p, n, .011, 40); g = g * (1 - .75 * ear * (1 - smooth(.25, .95, fine)))[:, None]; g = g * (1 - np.minimum(1 - wide, .62)[:, None] * np.array([.32, .46, .50])); red = smooth(.018, 0, np.abs(np.linalg.norm((p - [0, 1.676, .018]) * [0, 1, .8], axis=1) - .028)) * (np.abs(p[:, 0]) > .088); g *= 1 - red[:, None] * np.array([.0, .05, .05])
    v = noise(p, .0045, 3) * .5 + noise(p, .0016, 4) * .5 - .5; g *= 1 + v[:, None] * np.array([.05, .07, .07])
    sd = np.interp(xy[:, 1], [1.4305, 1.4385, 1.452, 1.470, 1.49], [.040, .052, .062, .070, .073]) - np.abs(xy[:, 0] + .0013); rimd = np.maximum(smooth(.024, .012, sd) * smooth(1.495, 1.480, xy[:, 1]), smooth(1.452, 1.446, xy[:, 1])); m = m * (1 - rimd * smooth(.56, .44, c.mean(1)))      # the painting's own dark outline round the jaw is not skin
    nose = smooth(.034, .024, np.abs(p[:, 0])) * smooth(1.602, 1.614, p[:, 1]) * smooth(1.668, 1.650, p[:, 1]) * smooth(.140, .152, p[:, 2]); lm = c.mean(1, keepdims=True); c = c + (base / base.mean() * lm * np.array([1.03, .985, .97]) - c) * .68 * nose[:, None] + .10 * (base - c) * nose[:, None] * smooth(.30, .45, lm[:, 0])[:, None]      # a nose, not a cold
    o = c * m[:, None] + g * (1 - m[:, None]); shade = 1 - (1 - smooth(.15, .9, ao)) * .30 * m; o *= shade[:, None]
    # scalp: hair colour under the hair, with a soft hairline
    ou = (h["UV"][fi] * ww).sum(1); d = samp(old_alb, ou); hl = cv2.GaussianBlur; dm = np.zeros((SZ, SZ), np.float32); dm[ok] = (Bvh(*cover[:2]).ray(p + n * .0002, n, .03)[0] > 0) * smooth(.004, .011, cKDTree(cover[2]).query(p)[0]) * (1 - smooth(1.660, 1.652, xy[:, 1]) * smooth(.135, .142, p[:, 2])) if cover else 0; ps = np.c_[xy, (p[:, 2] - fl['Tz'](0.)) / H.S]; kf = smooth(.074, .080, ps[:, 2]); dm[ok] = dm[ok] * kf + HR.stubble(ps) * (1 - kf) * (1 - ear); dm = (hl(dm, (0, 0), 2.2) / np.maximum(hl(ok.astype(np.float32), (0, 0), 2.2), .05))[ok] ; st = .8 + .4 * noise(p * [6, 1, 3], .006, 7); o = o * (1 - dm[:, None]) + (HAIR_D * 1.5) * st[:, None] * dm[:, None]
    # brows: strokes along the hair; lids' rim
    bx = np.abs(xy[:, 0] + .0013); dark = smooth(.42, .22, lum) * m * (xy[:, 1] > 1.571) * (xy[:, 1] < 1.601); sv = np.sin((xy[:, 1] - bx * .35) * 5200 + noise(p, .004, 9) * 7); o *= (1 + .02 * sv * dark)[:, None]
    for k, sh in ((-1, "blink_R"), (1, "blink_L")):      # the upper lid folds away when the eye is open: skin on it, lashes only at its edge
        dy = -(h["S"][sh][fi] * ww).sum(1)[:, 1]; near = np.linalg.norm(p - ec[k], axis=1) < .034; bn = np.clip(((p[:, 0] - ec[k][0]) / .024 * 20 + 20).astype(int), 0, 40); mx = np.zeros(41); np.maximum.at(mx, bn[near], dy[near]); mx = cv2.GaussianBlur(np.maximum(mx, .0012).astype(np.float32)[None], (0, 0), 2.4)[0]
        t = np.clip(dy / np.interp((p[:, 0] - ec[k][0]) / .024 * 20 + 20, np.arange(41) + .5, mx), 0, 1) ; wide_ = smooth(.0015, .0045, mx[bn]) * near; lid = smooth(.04, .16, t) * wide_; lash = smooth(.84, .92, t) * wide_; inkU *= 1 - wide_ * smooth(.02, .06, t) * (1 - smooth(.80, .90, t))
        o = o * (1 - lid[:, None]) + (np.array([.62, .445, .365]) * (1 - .40 * smooth(.30, .84, t))[:, None]) * lid[:, None]; o = o * (1 - lash[:, None]) + np.array([.10, .055, .04]) * lash[:, None]
    o = o * (1 - .60 * inkL[:, None]) + np.array([.30, .15, .11]) * .60 * inkL[:, None]; o = o * (1 - inkU[:, None]) + np.array([.115, .065, .048]) * inkU[:, None]
    hi_ = (p[:, 1] > np.where(p[:, 0] > 0, ec[1][1], ec[-1][1]) + .001)[:, None]; o[rim] = np.where(hi_, [.17, .09, .07], [.66, .40, .34])[rim]; alb[ok] = o; done |= ok; r = .60 - .10 * smooth(.02, .0, np.abs(xy[:, 0])) * (np.abs(xy[:, 1] - 1.53) < .05) + .1 * dm; lips = (np.abs(xy[:, 1] - 1.479) < .009) & (np.abs(xy[:, 0]) < .03) & (c[:, 0] > c[:, 1] * 1.35); r[lips] = .42; rgh[ok] = r
    # eyes
    yy, xx = np.mgrid[0:SZ, 0:SZ]; ex, ey, er = RECT["eye"]; dx = ((xx + .5) / SZ - ex) / er; dy = -((yy + .5) / SZ - ey) / er; q = np.hypot(dx, dy); e = q < 1.03; th = q[e] * 95; a = np.arctan2(dy[e], dx[e]); IR, PU = 25.5, 8.4
    wht = np.array([.925, .895, .86]) * (1 - .32 * smooth(28, 62, th))[:, None] * np.array([1, 1, 1]); wht[:, 1:] *= (1 - .06 * smooth(35, 60, th))[:, None]
    f = .5 + .5 * np.sin(a * 37 + 2.1 * np.sin(a * 9)); f2 = .5 + .5 * np.sin(a * 83 + 3 * np.sin(a * 5)); k = np.clip((th - PU) / (IR - PU), 0, 1); iris = np.array([.275, .195, .148])[None] * (1 + .85 * smooth(.95, .15, k) * (.55 + .45 * f) + .25 * f2 * k)[:, None]; iris *= (1 + .55 * np.clip(-np.sin(a), 0, 1) * smooth(.05, .5, k))[:, None]; iris *= (1 - .72 * smooth(.72, 1.0, k))[:, None]; iris *= smooth(PU - 1.6, PU + 2.4, th)[:, None] * .97 + .03
    col = np.where((th < IR)[:, None], iris, wht); bl = smooth(IR - 1.2, IR + 1.4, th)[:, None]; col = iris * (1 - bl) + wht * bl
    col = col * (1 - .50 * smooth(3, 21, th * np.sin(a)) * smooth(75, 45, th))[:, None]      # the upper lid's shade
    for hx, hy, hr, hs in ((-7.5, 8.0, 4.0, .95), (8.0, -9.0, 2.6, .28)): gl = smooth(hr, hr - 1.6, np.hypot(th * np.cos(a) - hx, th * np.sin(a) - hy)) * hs; col = col * (1 - gl[:, None]) + gl[:, None]
    alb[e] = col; rgh[e] = .16; done |= e
    # mouth lining, teeth, tongue, socket: from the old sheet
    for sel, tint, ro in ((isl == 1, 1., .45), (comp == 5, .72, .4), (comp == 3, 1.02, .25), (comp == 4, 1.02, .25)):
        fs = F[sel[F[:, 0]]]; ok2, _, _, fi2, w2 = bake(P, N, uv, fs); alb[ok2] = samp(old_alb, (h["UV"][fi2] * w2).sum(1)) * tint; rgh[ok2] = ro; done |= ok2
    fs = F[np.isin(isl[F[:, 0]], (2, 3))]; ok2 = bake(P, N, uv, fs)[0]; alb[ok2] = [.16, .06, .05]; done |= ok2
    for Pe, Ne, ue, Fe, fn in extra:
        ok2, p2, n2, _, _ = bake(Pe, Ne, ue, Fe); a2, r2 = fn(p2, n2, base); alb[ok2] = a2; rgh[ok2] = r2; done |= ok2
    return bleed(alb, done, 20), bleed(rgh, done, 20), base

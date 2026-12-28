"""Paints his head's textures from the user's picture.   python3 skin.py PICTURE GEO.npz BARE.npz TEXDIR
Skin: both views of the picture thrown onto the head; where hair, beard, brows or an eye cover it there, clean skin is filled in (smooth over the surface, pores on top).
The beard gets its own sheet on the same layout (colour from the picture, alpha = how long the hair is at that spot), hair and lashes a strand sheet.
Also writes fields.npz: per head point, where hair and beard grow and how thick the beard stands."""
import sys, os, math
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd, sparse
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trace as tr

PHOTO, GEO, BARE, OUT = sys.argv[1:5]; os.makedirs(OUT, exist_ok=True); N = 2048
S_ = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
pic = np.asarray(Image.open(PHOTO).convert("RGB"), float) / 255; H, W = pic.shape[:2]; lum = pic @ [.3, .6, .1]; CX = tr.CX


# ------------------------------------------------------------------ regions of the picture
def poly(pts):
    im = Image.new("L", (W * 2, H * 2), 0); ImageDraw.Draw(im).polygon([(2 * x, 2 * y) for x, y in pts], fill=255); return np.asarray(im.resize((W, H), Image.BOX)) > 127


def both(half):
    """a front outline given for one side, from the middle outwards -> closed on both sides"""
    return [(CX + d, y) for d, y in half] + [(CX - d, y) for d, y in half[::-1]]


def ribbon(line):
    return [(x, y - t - 2) for x, y, t in line] + [(x, y + t + 2) for x, y, t in line[::-1]]


face_f = poly(both(tr.HAIRLINE_FRONT + [(184, 410), (184, 485), (162, 505), (158, 668), (0, 668)]))
lips_f = poly(both(tr.LIP_TOP[::-1] + tr.LIP_LOW))
beard_f = poly(both(tr.BEARD_FRONT + tr.BEARD_OUTLINE)) & ~lips_f
brow_f = poly([(CX + x, y) for x, y in ribbon(tr.BROW)]) | poly([(CX - x, y) for x, y in ribbon(tr.BROW)])
eyes_f = poly([(CX + d, y) for d, y in tr.LID_UP + tr.LID_LO[::-1]]) | poly([(CX - d, y) for d, y in tr.LID_UP + tr.LID_LO[::-1]])
hair_s = poly([(150, 0), (700, 0), (700, 546)] + tr.HAIRLINE_SIDE[::-1] + [(150, 285)])
lips_s = poly(tr.LIPS_SIDE); beard_s = poly(tr.BEARD_SIDE_AREA) & ~lips_s; brow_s = poly(ribbon(tr.BROW_SIDE)); eyes_s = poly(tr.EYE_SIDE)
grey = (np.abs(pic[..., 0] - pic[..., 1]) < .035) & (np.abs(pic[..., 1] - pic[..., 2]) < .035) & (pic[..., 0] > .40) & (pic[..., 0] < .66); grey = nd.binary_opening(grey, iterations=1)
yy, xx = np.mgrid[0:H, 0:W]
def strays(box):                                    # loose locks over the forehead, which the outlines don't catch
    r = box & (yy < 322); return nd.binary_opening(r & (lum < np.median(lum[r & (yy > 270)]) - .13), iterations=1)
stray = strays(face_f & (np.abs(xx - CX) < 150) & (yy > 225)) | strays(~hair_s & (xx > 190) & (xx < 390) & (yy > 275))
grow = lambda m, k: nd.binary_dilation(m, iterations=k)
soft = lambda m, s: nd.gaussian_filter(m.astype(float), s)
shirt = grow((pic[..., 0] > pic[..., 1] * 1.9) & (yy > 600), 9)      # the collar must not be painted on the neck
bad_f = shirt | grow(~face_f | grey | (stray & ~grow(brow_f, 3)), 4) | (grow(beard_f, 4) & ~lips_f & ~((yy < 473) & (np.abs(xx - CX) < 50))) | grow(eyes_f, 1) | (xx < 1085) | (xx > 1492) | (yy > 548)      # below the jaw the front photo only has the beard's shadow
bad_s = shirt | grow(hair_s | grey | (stray & ~grow(brow_s, 3)), 4) | (grow(beard_s, 4) & ~lips_s) | grow(eyes_s, 2) | (xx > 700)
clean_f = np.clip(1 - 2 * soft(bad_f, 2.5), 0, 1); clean_s = np.clip(1 - 2 * soft(bad_s, 2.5), 0, 1)
bclean_f = np.clip(1 - 2 * soft(~nd.binary_erosion(beard_f & ~grey, iterations=3), 2), 0, 1); bclean_s = np.clip(1 - 2 * soft(~nd.binary_erosion(beard_s & ~grey, iterations=3), 2), 0, 1)


def sample(img, p):
    c = [p[..., 1], p[..., 0]]
    if img.ndim == 2: return nd.map_coordinates(img, c, order=1, mode="nearest")
    return np.stack([nd.map_coordinates(img[..., i], c, order=1, mode="nearest") for i in range(img.shape[2])], -1)


front_px = lambda P: np.stack([P[..., 0] / tr.PX + CX, (tr.EYE_Z - P[..., 2]) / tr.PX + tr.EYE_PX], -1)
side_px = lambda P: np.stack([(P[..., 1] - tr.Y0) / tr.PX + tr.X0, (tr.EYE_Z - P[..., 2]) / tr.PX + tr.EYE_PX + tr.DY], -1)      # his other side is the mirror, as in the picture
GAIN = np.ones(3)


def project(P, Nn, vf, vs, cf, cs, full=.10):
    """-> colour from the picture, how far to trust it"""
    a = vf * np.clip(-Nn[..., 1], 0, 1) ** 4 * sample(cf, front_px(P)); b = vs * np.abs(Nn[..., 0]) ** 4 * sample(cs, side_px(P))
    q = front_px(P); nose = (1 - S_(34, 50, np.abs(q[..., 0] - CX))) * S_(372, 395, q[..., 1]) * (1 - S_(462, 474, q[..., 1])) * (P[..., 1] < -.135) * (-Nn[..., 1] > -.05) * (1 - S_(430, 446, q[..., 1]) * S_(27, 33, np.abs(q[..., 0] - CX)))
    a = a * (1 - nose) + nose * vf * np.clip(-Nn[..., 1] + .45, 0, 1) * sample(cf, q); b = b * (1 - nose)
    col = (a[..., None] * sample(pic, front_px(P)) + b[..., None] * sample(pic, side_px(P)) * GAIN) / np.maximum(a + b, 1e-9)[..., None]
    return col, np.clip(np.maximum(a, b) / full, 0, 1)


# ------------------------------------------------------------------ the head
g = np.load(GEO); V, VN, T, TUV, ear, vf, vs, outer = [g[k] for k in ("V", "VN", "T", "TUV", "ear", "vis_f", "vis_s", "outer")]; n = len(V)
E = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1), axis=0)
A = sparse.coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), (n, n)); A = (A + A.T).tocsr(); deg = np.asarray(A.sum(1)).ravel(); LAP = sparse.diags(deg) - A
def spread(val, k):
    """smooth a per-point value over the surface"""
    for _ in range(k): val = .4 * val + .6 * (A @ val) / np.maximum(deg, 1).reshape((-1,) + (1,) * (val.ndim - 1))
    return val
def harmonic(col, w, base):
    """colour known where w is high, filled smoothly everywhere else"""
    W_ = 3 * w ** 3; M = (LAP + sparse.diags(W_ + 2e-4)).tocsc(); return np.stack([spsolve(M, W_ * col[:, i] + 2e-4 * base[i]) for i in range(3)], 1)


a = vf * np.clip(-VN[:, 1], 0, 1) ** 4 * sample(clean_f, front_px(V)); b = vs * np.abs(VN[:, 0]) ** 4 * sample(clean_s, side_px(V)); m = (a > .15) & (b > .15)
if m.sum() > 50: GAIN = np.clip(np.median(sample(pic, front_px(V[m])) / np.maximum(sample(pic, side_px(V[m])), .05), axis=0), .85, 1.15)
print("side picture gain", GAIN.round(3), "from", int(m.sum()), "points")
vcol, vconf = project(V, VN, vf, vs, clean_f, clean_s); SKIN = np.median(vcol[vconf > .9], axis=0); vconf = np.where(np.abs(vcol - SKIN).sum(1) > .55, 0, vconf); vfill = harmonic(vcol, vconf, SKIN)
print("skin tone", (SKIN * 255).astype(int), "points seen clean", int((vconf > .5).sum()), "of", n)

front_on = S_(.45, .85, -VN[:, 1]) * (V[:, 1] < -.085); pf, ps = front_px(V), side_px(V)
hf = sample(soft(~face_f & (yy < 432), 2), pf); hs = sample(soft(hair_s, 2), ps); scalp = hs * (1 - front_on) + hf * front_on; scalp[ear > .3] = 0; scalp = np.where(V[:, 2] < 1.53, 0, scalp); scalp = spread(scalp, 2)
face_on = S_(.35, .8, -VN[:, 1]); lip = np.maximum(sample(soft(lips_f, 1.5), pf) * S_(.1, .5, -VN[:, 1]) * (V[:, 1] < -.14), 0)
den = sample(soft(beard_f, 5), pf) * face_on + sample(soft(beard_s, 5), ps) * (1 - face_on); den *= sample(soft(grow(beard_s | lips_s, 7), 4), ps)
den = den * (V[:, 2] < tr.fz(362)) * (V[:, 2] > tr.fz(690)) * (V[:, 1] < -.035) * (1 - S_(.2, .6, lip)) * (ear < .3) * (np.load(sys.argv[2])["nos"] < .2) * outer; den = spread(den, 2) * (1 - S_(.25, .7, lip)); den = den * (1 - (1 - S_(462, 474, pf[:, 1])) * (1 - S_(34, 46, np.abs(pf[:, 0] - CX))) * (pf[:, 1] < 490)); upper = S_(tr.fz(555), tr.fz(520), V[:, 2]) * (1 - (np.abs(V[:, 0]) < 70 * tr.PX)) * (1 - S_(366, 384, ps[:, 0])); den = den * (1 - upper) + spread(den, 9) * upper; strip = sample(soft(poly(tr.SIDEBURN), 2.5), ps) * (1 - face_on) * (np.abs(V[:, 0]) > .05) * (ear < .3); den = np.maximum(den, strip)
low_ = np.interp(np.abs(pf[:, 0] - CX), [0, 30, 62, 98, 125], [626, 624, 616, 597, 578]); den = den * (1 - S_(low_ - 6, low_ + 10, pf[:, 1]) * (np.abs(V[:, 0]) < .062) * face_on)
den = den * (1 - S_(low_ + 3, low_ + 15, pf[:, 1]) * (np.abs(V[:, 0]) < .062))
sxy = side_px(V); edge = np.interp(sxy[:, 1], [394, 414, 442, 466, 482, 500, 520, 528, 552], [429, 421, 420, 422, 426, 432, 440, 444, 440]); den = den * (1 - S_(edge + 1, edge + 8, sxy[:, 0]) * (np.abs(V[:, 0]) > .05))      # nothing strays behind the beard's back edge
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
on_ = den > .05; E_ = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); E_ = E_[on_[E_[:, 0]] & on_[E_[:, 1]]]; lab = connected_components(coo_matrix((np.ones(len(E_)), (E_[:, 0], E_[:, 1])), (len(V), len(V))), directed=False)[1]
size_ = np.bincount(lab[on_], minlength=lab.max() + 1); den[on_ & (size_[lab] < 400)] = 0; print("beard islands removed:", int((on_ & (size_[lab] < 400)).sum()), "points")      # no little patches on their own
ypx = pf[:, 1]; thick = np.interp(ypx, [368, 420, 450, 480, 505, 540, 575, 610, 640, 680], [1.3, 1.7, 1.9, 2.5, 3.2, 4.6, 6.4, 7.2, 6.0, 3.0]) * .001
mous = (np.abs(V[:, 0]) < 75 * tr.PX) & (ypx < 506) & (V[:, 1] < -.14); thick = np.where(mous, .0034, thick); thick = spread(thick * S_(.15, .95, den), 4) * .80
np.savez(os.path.join(OUT, "fields.npz"), scalp=scalp, beard=den, thick=thick, skin=vfill)


# ------------------------------------------------------------------ the sheets: every texel knows its place on the head
def raster(vals, uv=None, only=None):
    uv = TUV if uv is None else uv; buf = [np.zeros((N, N) + v.shape[1:], np.float32) for v in vals]; on = np.zeros((N, N), bool)
    for k in (range(len(T)) if only is None else np.nonzero(only)[0]):
        p = np.stack([uv[k, :, 0] * N - .5, (1 - uv[k, :, 1]) * N - .5], 1); lo = np.maximum(np.floor(p.min(0)).astype(int), 0); hi = np.minimum(np.ceil(p.max(0)).astype(int) + 1, N)
        if (hi <= lo).any(): continue
        a_, b_, c_ = p; det = (b_[0] - a_[0]) * (c_[1] - a_[1]) - (c_[0] - a_[0]) * (b_[1] - a_[1])
        if abs(det) < 1e-9: continue
        X, Y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1])); w1 = ((X - a_[0]) * (c_[1] - a_[1]) - (c_[0] - a_[0]) * (Y - a_[1])) / det; w2 = ((b_[0] - a_[0]) * (Y - a_[1]) - (X - a_[0]) * (b_[1] - a_[1])) / det; w0 = 1 - w1 - w2; m = (w0 > -.02) & (w1 > -.02) & (w2 > -.02)
        if not m.any(): continue
        y, x = Y[m], X[m]; Wt = np.stack([w0[m], w1[m], w2[m]], 1); on[y, x] = True
        for B_, v in zip(buf, vals): B_[y, x] = Wt @ v[T[k]] if v.ndim == 2 else (Wt @ v[T[k]][:, None])[:, 0]
    return buf, on


(P, Nn, tvf, tvs, fill_c, sc, dn), on = raster([V, VN, vf, vs, vfill, scalp, den])
idx = nd.distance_transform_edt(~on, return_distances=False, return_indices=True)
pad = lambda img: img[tuple(idx)]
P, Nn, tvf, tvs, fill_c, sc, dn = [pad(q).astype(float) for q in (P, Nn, tvf, tvs, fill_c, sc, dn)]; Nn /= np.maximum(np.linalg.norm(Nn, axis=2, keepdims=True), 1e-9)
print("sheet covered", round(float(on.mean()), 3))

VOL = np.random.default_rng(3).normal(size=(24, 24, 24))
def noise(Q, f, o=0): f = np.broadcast_to(f, 3); return nd.map_coordinates(VOL, [(Q[..., i] * f[i] + 7.3 * i + o) % 24 for i in range(3)], order=1, mode="grid-wrap")
def mix(a, b, w): w = np.clip(np.asarray(w, float), 0, 1)[..., None]; return a * (1 - w) + np.asarray(b) * w
def save(name, img): Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, name + ".png"))


# hair colours, straight from the picture
hp = pic[nd.binary_erosion(hair_s & ~grey & (xx < 640) & (yy > 140) & (yy < 500), iterations=6)]; hl = hp @ [.3, .6, .1]
HDARK, HMID, HLIGHT = [np.median(hp[(hl >= np.percentile(hl, lo)) & (hl <= np.percentile(hl, hi))], axis=0) for lo, hi in ((5, 30), (40, 60), (80, 96))]
print("hair", (HDARK * 255).astype(int), (HMID * 255).astype(int), (HLIGHT * 255).astype(int))

# ---- skin
col, conf = project(P, Nn, tvf, tvs, clean_f, clean_s); ear_t = pad(raster([ear[:, None] * np.ones((1, 3))])[0][0])[..., 0]; conf = np.where((ear_t > .5) & (col @ [.3, .6, .1] < np.where(P[..., 2] > tr.fz(402), .42, .31)), 0, conf); brow_t = pad(raster([sample(soft(grow(brow_f, 6), 2), front_px(V))[:, None] * np.ones((1, 3))])[0][0])[..., 0]; conf = np.where((((fill_c - col).sum(2) > .55) | ((col - fill_c).sum(2) > 1.0)) & (brow_t < .3) & ~((np.abs(front_px(P)[..., 0] - CX) < 52) & (front_px(P)[..., 1] > 436) & (front_px(P)[..., 1] < 480)), 0, conf)      # outliers, but never the brow hairs
pores = noise(P, 900) * .5 + noise(P, 2100, 5) * .5; blotch = noise(P, 110, 2) * .6 + noise(P, 260, 8) * .4
synth = fill_c * (1 + .035 * pores + .030 * blotch)[..., None] + np.array([.022, -.004, -.008]) * np.clip(noise(P, 70, 11), -1, 1)[..., None]
def pushpull(img, w):
    """known where w is 1, filled smoothly from the surroundings elsewhere"""
    if img.shape[0] <= 2: return np.broadcast_to((img * w[..., None]).sum((0, 1)) / max(w.sum(), 1e-9), img.shape)
    h_ = img.shape[0] // 2; q = lambda a_: a_.reshape((h_, 2, h_, 2) + a_.shape[2:]).sum((1, 3)); sw = q(w); small = q(img * w[..., None]) / np.maximum(sw, 1e-9)[..., None]
    up = pushpull(small, np.clip(sw, 0, 1)); up = nd.zoom(up, (2, 2, 1), order=1, mode="nearest", grid_mode=True); return img * w[..., None] + up * (1 - w[..., None])
trust = S_(.6, 1, conf) * on * (1 - S_(.05, .4, sc)); delta = pushpull(np.clip(col - fill_c, -.25, .25), trust)
synth = synth + nd.gaussian_filter(delta, (14, 14, 0)); alb = mix(synth, col, conf)
spots = [(0, 300, 235, 196, 179), (65, 300, 222, 171, 151), (115, 322, 196, 149, 128), (0, 345, 212, 160, 139), (140, 372, 188, 143, 124), (75, 430, 224, 167, 147), (112, 455, 196, 144, 122), (30, 418, 200, 145, 125), (0, 392, 226, 174, 156), (160, 440, 188, 142, 122), (71, 349, 196, 145, 127), (71, 401, 200, 150, 133), (38, 396, 214, 167, 147), (100, 378, 190, 143, 126)]
mean_ = np.mean([c[2:] for c in spots], axis=0); acc = np.zeros((N, N, 3), np.float32); tot = np.full((N, N), 1e-6, np.float32); acc += (mean_ * 1e-6).astype(np.float32)
for d_, y_, r_, g_, b__ in spots:
    for s_ in ((1,) if d_ == 0 else (1, -1)):
        w = np.exp(-((P[..., 0] - s_ * d_ * tr.PX) ** 2 + (P[..., 2] - tr.fz(y_)) ** 2) / (2 * .019 ** 2)).astype(np.float32); acc += w[..., None] * (mean_ + .55 * (np.array([r_, g_, b__]) - mean_)).astype(np.float32); tot += w
even = acc / tot[..., None] / 255 * (1 + .030 * pores + .022 * blotch)[..., None] + np.array([.018, -.003, -.006]) * np.clip(noise(P, 70, 11), -1, 1)[..., None]
fp = front_px(P); d_ = np.abs(fp[..., 0] - CX); y_ = fp[..., 1]
lid_ = np.load(BARE); lp_ = np.vstack([lid_['S'][lid_['rim']], lid_['S'][lid_['rimr']]]); far_ = cKDTree(lp_).query(P.reshape(-1, 3), distance_upper_bound=.02)[0].reshape(N, N); keep_ = (1 - S_(.0008, .0032, far_)) * S_(27, 40, d_); keep_ = np.maximum(keep_, sample(soft(grow(brow_f, 2), 3), fp)); keep_ = np.maximum(keep_, np.clip(ear_t, 0, 1))
plain = (1 - np.clip(keep_, 0, 1)) * (1 - S_(505, 530, y_)) * (1 - S_(-.055, -.030, P[..., 1])) * S_(150, 175, y_)
detail = .60 * noise(P, 1500, 71) + .40 * noise(P, 800, 72); red_ = np.clip(noise(P, 170, 73) + .6 * noise(P, 380, 74), -.15, 1); fleck = np.clip((noise(P, 640, 75) * .7 + noise(P, 1250, 76) * .5 - .55) * 3.0, 0, 1)
even = even * (1 + .014 * np.clip(detail * 1.6, -1, 1))[..., None] + np.array([.014, -.006, -.006]) * red_[..., None]; even = even * (1 - fleck[..., None] * np.array([.02, .04, .045]))
alb = mix(alb, even, plain); print("even skin", int((plain > .5).sum()), "texels")
# where the lamps alone fall flatter than the picture's light: warmer, deeper sides to the nose
for d0, y0, sd, sy, mult in ((24, 410, 9, 22, (.966, .905, .878)), (40, 452, 9, 10, (.935, .895, .872))):
    g_ = np.exp(-(((d_ - d0) / sd) ** 2 + ((y_ - y0) / sy) ** 2)) * (P[..., 1] < -.13)
    alb = alb * (1 + (np.array(mult) - 1) * g_[..., None])
# the skin's own light and shade from the picture (eye bags, folds, blotches, pores): each view's pixels over their local average, so the colour stays ours
def relief(img, pts, sig, strength):
    img = np.asarray(img, float)[..., :3]; img = img / 255 if img.max() > 2 else img
    lum = img @ [.3, .6, .1]; r_, g_, b_ = img[..., 0], img[..., 1], img[..., 2]
    skin_ = ((r_ > g_ * 1.08) & (g_ > b_ * .96) & (lum > .42) & (lum < .93)).astype(float); skin_ = nd.binary_opening(skin_ > 0, iterations=2).astype(float)
    low = nd.gaussian_filter(img * skin_[..., None], (sig, sig, 0)) / np.maximum(nd.gaussian_filter(skin_, sig), 1e-4)[..., None]
    ratio = img / np.maximum(low, .05); lr = (ratio @ [.3, .6, .1])[..., None]; ratio = np.clip(lr, .80, 1.14) * np.clip(ratio / np.maximum(lr, .05), .975, 1.025); ok = nd.gaussian_filter(nd.binary_erosion(skin_ > 0, iterations=3).astype(float), 2)[..., None]
    out = 1 + (ratio - 1) * ok * strength
    return nd.map_coordinates(out[..., 0], [pts[..., 1], pts[..., 0]], order=1, mode="nearest"), nd.map_coordinates(out[..., 1], [pts[..., 1], pts[..., 0]], order=1, mode="nearest"), nd.map_coordinates(out[..., 2], [pts[..., 1], pts[..., 0]], order=1, mode="nearest")
pic_ = np.asarray(Image.open(PHOTO).convert("RGB"), float) / 255
rf = np.stack(relief(pic_, front_px(P), 11, 1.0), -1); rs = np.stack(relief(pic_, side_px(P), 9, .8), -1)
clear_ = S_(296, 328, front_px(P)[..., 1]); wf_ = S_(.30, .80, -Nn[..., 1]) * clear_; ws_ = S_(.45, .90, np.abs(Nn[..., 0])) * (1 - S_(.30, .80, -Nn[..., 1])) * clear_      # only where that view looks straight at the skin, or it streaks
alb = np.clip(alb * (1 + (rf - 1) * (wf_ * plain)[..., None] + (rs - 1) * (ws_ * plain)[..., None]), 0, 1)
alb = mix(alb, (HDARK * .45 + HMID * .55) * 1.18 * np.array([1.08, 1.0, .92]) * (1 + .16 * np.clip(noise(P, (1500, 500, 420), 61), -1, 1))[..., None], .80 * S_(.45, .98, sc))
rim = np.load(BARE); S_all = rim["S"]; pts = np.vstack([S_all[rim["rim"]], S_all[rim["rimr"]]]); dist = cKDTree(pts).query(P.reshape(-1, 3), distance_upper_bound=.01)[0].reshape(N, N)
upm = rim["rimup"].astype(bool)      # upper lid: the darker lash margin. Lower lid: a soft pale pink edge, never a dark ring round the eye
near_lid = lambda m: cKDTree(np.vstack([S_all[rim["rim"]][m], S_all[rim["rimr"]][m]])).query(P.reshape(-1, 3), distance_upper_bound=.01)[0].reshape(N, N)
alb = mix(alb, (.40, .24, .21), .45 * (1 - S_(.0003, .0012, near_lid(upm)))); alb = mix(alb, (.70, .50, .46), .6 * (1 - S_(.0005, .0017, near_lid(~upm))))
save("head_albedo", alb)
if os.environ.get("SKIN_DEBUG"): save("dbg_col", col); save("dbg_conf", np.repeat(conf[..., None], 3, 2)); save("dbg_synth", synth); save("dbg_fill", fill_c)
k_ = (np.load(sys.argv[2])["nos"] > .9) & (V[:, 0] > 0); nc = V[k_].mean(0); e_ = np.sqrt(((np.abs(P[..., 0]) - nc[0]) / .0040) ** 2 + ((P[..., 1] - nc[1]) / .0062) ** 2 + ((P[..., 2] - nc[2] - .001) / .0050) ** 2)
nq = front_px(P); nos_t = (1 - S_(.75, 1.2, e_)) * (1 - S_(.15, .6, Nn[..., 2])) * (1 - S_(459, 463, nq[..., 1]));
sl = np.array(tr.SILL, float)[::-1]; rim_t = (1 - S_(1.5, 4.2, np.abs(nq[..., 1] - np.interp(np.abs(nq[..., 0] - CX), sl[:, 0], sl[:, 1])))) * S_(8, 13, np.abs(nq[..., 0] - CX)) * (1 - S_(29, 35, np.abs(nq[..., 0] - CX))) * (P[..., 1] < -.150); alb = mix(alb, np.array([.68, .43, .38]), .55 * rim_t); alb = mix(alb, np.array([.25, .08, .06]), .9 * nos_t)      # up inside the nostrils
eq = front_px(P); ed = np.abs(eq[..., 0] - CX); eye_t = np.clip(sample(soft(grow(eyes_f, 2), .7), eq), 0, 1) * (P[..., 1] < -.12) * S_(36, 39, ed) * (1 - S_(60, 63, ed))      # the corner pocket behind the lids
scl = np.array([.65, .555, .515]) * (1 + .05 * np.clip(noise(P, 900, 51), -1, 1))[..., None]; car = np.array([.68, .40, .37]) * (1 + .12 * np.clip(noise(P, 1500, 53), -1, 1))[..., None]; alb = mix(alb, mix(car, tr.eye_white(ed, eq[..., 1]) * np.array([.87, .86, .86]), S_(44.5, 46.5, ed)), eye_t)
lu = np.array(sorted(tr.LID_UP), float); lid_y = np.interp(ed, lu[:, 0], lu[:, 1]); line_t = (1 - S_(.6, 2.8, np.abs(eq[..., 1] - (lid_y - .7)))) * S_(40, 48, ed) * (1 - S_(97, 102, ed)) * (P[..., 1] < -.12); alb = mix(alb, np.array([.30, .18, .15]), .42 * line_t)
cr = np.array([(38, 370), (41, 366), (45, 362), (51, 359), (58, 356.5), (65, 355.5), (72, 355.5), (80, 356.5), (88, 359), (95, 362.5), (100, 366), (104, 371)], float)      # the fold of the upper lid
crease = (1 - S_(.4, 2.4, np.abs(eq[..., 1] - np.interp(ed, cr[:, 0], cr[:, 1])))) * S_(39, 46, ed) * (1 - S_(99, 105, ed)) * (P[..., 1] < -.12); alb = mix(alb, np.array([.36, .19, .16]), .55 * crease)
ll = np.array(sorted(tr.LID_LO), float); water = (1 - S_(.5, 2.0, np.abs(eq[..., 1] - np.interp(ed, ll[:, 0], ll[:, 1]) - .8))) * S_(42, 50, ed) * (1 - S_(92, 99, ed)) * (P[..., 1] < -.12); alb = mix(alb, np.array([.72, .50, .47]), .45 * water)
lm = np.array(sorted((a, y) for a, y in tr.LIP_MID), float); seam = (1 - S_(.6, 3.0, np.abs(eq[..., 1] - np.interp(ed, lm[:, 0], lm[:, 1])))) * (1 - S_(54, 62, ed)) * (P[..., 1] < -.14); alb = mix(alb, np.array([.40, .17, .16]), .45 * seam)
here_ = os.path.dirname(os.path.abspath(__file__)); gains = []
for name_, px_ in (("man_calib_skin.png", front_px(P)), ("man_calib_skin_side.png", side_px(P))):
    f_ = os.path.join(here_, name_); gains.append(sample(np.asarray(Image.open(f_).convert("RGB"), float) / 255 * 1.8 + .4, px_) if os.path.exists(f_) else np.ones((N, N, 3)))
wf = Nn[..., 1] ** 2 + .35 * Nn[..., 2] ** 2; ws = Nn[..., 0] ** 2; wf = (wf / np.maximum(wf + ws, 1e-6))[..., None]; sg = gains[0] * wf + gains[1] * (1 - wf)
brow_w = sample(soft(grow(brow_f, 9), 4), front_px(P)) * (P[..., 1] < -.12) * (1 - sample(soft(grow(brow_f, 1), 2), front_px(P)) * .7)      # the skin among and round the brows too, or it showed as pale spots
alb = (np.clip(alb, 0, 1) ** 2.2 * (1 + (sg - 1) * np.maximum(plain, brow_w)[..., None])) ** (1 / 2.2)
cal = os.path.join(os.path.dirname(os.path.abspath(__file__)), "man_calib.png")
if os.path.exists(cal):      # lids and lips as measured against the render (calib.py)
    gain = sample(np.asarray(Image.open(cal).convert("RGB"), float) / 255 * 1.8 + .4, eq); seen = S_(-.15, .2, -Nn[..., 1]) * (P[..., 1] < -.12); alb = (np.clip(alb, 0, 1) ** 2.2 * (1 + (gain - 1) * seen[..., None])) ** (1 / 2.2)
thr = S_(-.122, -.095, P[..., 1]) * (1 - S_(.030, .058, np.abs(P[..., 0]))) * (1 - S_(tr.fz(610), tr.fz(585), P[..., 2])) * S_(1.45, 1.47, P[..., 2])
ref_ = (np.abs(P[..., 0]) > .042) & (np.abs(P[..., 0]) < .058) & (P[..., 1] < -.04) & (P[..., 1] > -.12) & (P[..., 2] < tr.fz(645)) & (P[..., 2] > tr.fz(690))
if ref_.any(): alb = mix(alb, np.median(np.clip(alb, 0, 1)[ref_], 0) * (1 + .03 * np.clip(noise(P, 900, 7), -1, 1))[..., None], .9 * thr); print("throat smoothed", int((thr > .5).sum()), "texels")
save("head_albedo", alb)
lipt = sample(soft(grow(lips_f, 4), 2.0), front_px(P)) * (P[..., 1] < -.14)
rough = .53 + .03 * noise(P, 300) + .05 * noise(P, 1500, 81) + .42 * nos_t - .12 * eye_t + .14 * lipt + .13 * np.exp(-((np.abs(nq[..., 0] - CX) / 17) ** 2 + ((nq[..., 1] - 440) / 14) ** 2)) * (P[..., 1] < -.15) - .10 * (1 - S_(.0003, .0015, dist)); save("head_orm", np.stack([np.ones((N, N)), rough, np.zeros((N, N))], -1))

# ---- the beard, on a sheet of its own so single hairs have room
keep = den[T].max(1) > .04; lo = TUV[keep].min((0, 1)) - .003; hi = TUV[keep].max((0, 1)) + .003; BUV = (TUV - lo) / (hi - lo); np.save(os.path.join(OUT, "beard_uv.npy"), np.array([lo, hi]))
a = vf * np.clip(-VN[:, 1], 0, 1) ** 4 * sample(bclean_f, front_px(V)); b = vs * np.abs(VN[:, 0]) ** 4 * sample(bclean_s, side_px(V)); bv, bw = project(V, VN, vf, vs, bclean_f, bclean_s); BEARD = np.median(bv[bw > .9], axis=0); bv = harmonic(bv, bw * (den > .5), BEARD)
print("beard tone", (BEARD * 255).astype(int))
(P, Nn, tvf, tvs, dn, bfull), on = raster([V, VN, vf, vs, den, bv], BUV, keep); idx = nd.distance_transform_edt(~on, return_distances=False, return_indices=True)
P, Nn, tvf, tvs, dn, bfull = [q[tuple(idx)].astype(float) for q in (P, Nn, tvf, tvs, dn, bfull)]; Nn /= np.maximum(np.linalg.norm(Nn, axis=2, keepdims=True), 1e-9)
ang = np.arctan2(P[..., 0], -(P[..., 1] + .075)); u = ang * .085 + .30 * np.sign(P[..., 0]) * (P[..., 2] - tr.fz(505)) * S_(tr.fz(575), tr.fz(535), P[..., 2])      # hairs run down, a little out from the middle
u = u + .0010 * noise(P, 300, 21) + .0005 * noise(P, 800, 23); Q = np.stack([u, P[..., 2] * .13 + .02 * ang, P[..., 1] * .10], -1); st = noise(Q, 3400) * .60 + noise(Q + 3, 5600) * .46 + noise(P, 2600, 31) * .12
order = np.argsort(st[on]); rank = np.empty(len(order)); rank[order] = np.linspace(0, 1, len(order)); h = np.zeros((N, N)); h[on] = rank; h = h[tuple(idx)]
bcol, bconf = project(P, Nn, tvf, tvs, bclean_f, bclean_s); beard = mix(bfull, bcol, bconf)
beard = np.maximum(beard * 1.10, BEARD * .66) * (.95 + .11 * np.clip(noise(Q + 9, 3400), -1.4, 1.4))[..., None]      # hair to hair
bcal = os.path.join(os.path.dirname(os.path.abspath(__file__)), "man_calib_beard.png")
if os.path.exists(bcal):      # as measured against the render (calib.py)
    gain = sample(np.asarray(Image.open(bcal).convert("RGB"), float) / 255 * 1.8 + .4, front_px(P)); beard = (np.clip(beard, 0, 1) ** 2.2 * (1 + (gain - 1) * (S_(.35, .85, -Nn[..., 1]) * (1 - S_(.048, .062, np.abs(P[..., 0]))))[..., None])) ** (1 / 2.2)
thin = np.clip((SKIN @ [.3, .6, .1] - beard @ [.3, .6, .1]) / .14, .45, 1); thin = 1 - (1 - thin) * S_(tr.fz(545), tr.fz(505), P[..., 2])      # sparser up the cheeks, as the picture shows
ragged = dn + .22 * np.clip(noise(P, 420, 41), -1, 1) * S_(.02, .3, dn) * (1 - S_(.7, 1, dn)); alpha = np.clip((h - (1 - S_(.08, .95, ragged) * thin)) * 1.0, 0, 1); alpha *= S_(.45, .68, dn); save("beard", np.dstack([beard, alpha]))

# ------------------------------------------------------------------ strand sheets
def strands(wide, high, cols, hairs, tones, width, jag, conv, curl, root, seed):
    """each column: tapering hairs leaving one end together and closing to a few points. RGBA, root at the top"""
    rng = np.random.default_rng(seed); K = 2; W_, H_ = wide * K, high * K; C = np.zeros((H_, W_, 3)); Al = np.zeros((H_, W_)); cw = W_ // cols
    for c in range(cols):
        tips = np.sort(rng.uniform(.18, .82, conv))
        for i in rng.permutation(hairs):
            r = .5 + (i / (hairs - 1) - .5) * .90; tip = tips[np.argmin(np.abs(tips - r))]; end = rng.uniform(1 - jag, .99); t = np.linspace(0, end, 70); k = t / end
            xs = np.clip(r * (1 - k ** 1.5 * .75) + tip * k ** 1.5 * .75 + rng.normal() * curl * k * (1 - k) + .03 * np.sin(k * 5 + i) * k, .02, .98) * cw + c * cw; ys = t * (H_ - 2)
            q = rng.random(); tone = tones[0] + (tones[1] - tones[0]) * min(q * 2, 1) if q < .75 else tones[1] + (tones[2] - tones[1]) * (q - .75) * 4; wd = width * cw * (1 - k ** 2) + .6
            for j in range(len(t)):
                x, y, w = xs[j], ys[j], wd[j]; x0, x1, y0, y1 = int(max(x - w, c * cw)), int(min(x + w + 1, (c + 1) * cw - 1)), int(y), int(min(y + H_ / 60 + 2, H_))
                if x1 < x0: continue
                cov = np.clip(w + .5 - np.abs(np.arange(x0, x1 + 1) - x), 0, 1); shade = (root + (1 - root) * S_(0, .3, k[j])) * (1 + .22 * math.exp(-((k[j] - .38) / .13) ** 2)); m = cov[None, :]; sl = (slice(y0, y1), slice(x0, x1 + 1))
                C[sl] = C[sl] * (1 - m[..., None]) + tone * shade * m[..., None]; Al[sl] = np.maximum(Al[sl], m)
    al = Al.reshape(high, K, wide, K).mean((1, 3)); pc = (C * Al[..., None]).reshape(high, K, wide, K, 3).mean((1, 3)) / np.maximum(al, 1e-4)[..., None]
    i_ = nd.distance_transform_edt(al < .05, return_distances=False, return_indices=True); return np.dstack([pc[tuple(i_)], np.clip(al * 1.15, 0, 1)])


def sprigs(wide, high, cols, hairs, seed):
    """beard tufts: a few thin hairs per column that start at different heights near the middle and fan out, so no card shows a straight edge"""
    rng = np.random.default_rng(seed); K = 3; W_, H_ = wide * K, high * K; al = np.zeros((H_, W_)); C = np.ones((H_, W_)) * .82; cw = W_ // cols
    for c in range(cols):
        for i in range(hairs):
            x0, x1 = rng.uniform(.34, .66), rng.uniform(.07, .93); t0 = rng.uniform(0, .28); t1 = rng.uniform(max(.6, t0 + .45), .99); bend = rng.uniform(-.16, .16); tone = rng.uniform(.70, .96)
            for k in np.linspace(0, 1, 500):
                x = c * cw + np.clip(x0 + (x1 - x0) * k + bend * np.sin(np.pi * k), .03, .97) * cw; y = int((t0 + (t1 - t0) * k) * (H_ - 2)); w = max(.6, .050 * cw * np.sin(np.pi * (.12 + .88 * k)) ** .7)
                a, b = int(max(x - w, c * cw)), int(min(x + w + 1, (c + 1) * cw - 1)); cov = np.clip(w + .5 - np.abs(np.arange(a, b + 1) - x), 0, 1)
                C[y:y + 4, a:b + 1] = np.where(cov > 0, tone, C[y:y + 4, a:b + 1]); al[y:y + 4, a:b + 1] = np.maximum(al[y:y + 4, a:b + 1], cov)
    a_ = al.reshape(high, K, wide, K).mean((1, 3)); c_ = (C * al).reshape(high, K, wide, K).mean((1, 3)) / np.maximum(a_, 1e-4)
    i_ = nd.distance_transform_edt(a_ < .05, return_distances=False, return_indices=True); return np.dstack([np.repeat(c_[tuple(i_)][..., None], 3, 2), np.clip(a_ * 1.25, 0, 1)])


warm = np.array([1.07, 1.0, .93]); tones = (HDARK * 1.22 * warm, HMID * 1.20 * warm, HLIGHT * 1.02 * warm)
save("hair", strands(1024, 1024, 8, 135, tones, .019, .44, 4, .2, .82, 5))
save("tuft", sprigs(512, 256, 8, 6, 13))
save("white", np.ones((8, 8, 3)))
save("lash", strands(256, 64, 1, 46, (np.array([.19, .13, .10]), np.array([.24, .16, .12]), np.array([.32, .22, .17])), .006, .45, 14, .05, 1.0, 9))
np.save(os.path.join(OUT, "tones.npy"), np.array([HDARK, HMID, HLIGHT, BEARD, SKIN]))

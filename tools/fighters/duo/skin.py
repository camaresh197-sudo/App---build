"""Paints his head's textures from the user's picture.   python3 skin.py PICTURE GEO.npz BARE.npz TEXDIR
Skin: both views of the picture thrown onto the head; where hair, beard, brows or an eye cover it there, clean skin is filled in (smooth over the surface, pores on top).
The beard gets its own sheet on the same layout (colour from the picture, alpha = how long the hair is at that spot), hair and lashes a strand sheet.
Also writes fields.npz: per head point, where hair and beard grow and how thick the beard stands."""
import sys, os, hashlib, inspect, math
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
hollow_f = ((np.abs(xx - CX) - 51) / 17.0) ** 2 + ((yy - 530) / 10.0) ** 2 < 1      # under each mouth corner his skin shows
bad_f = ((np.abs(np.abs(xx - CX) - 126) < 28) & (yy > 436) & (yy < 520)) | shirt | grow(~face_f | grey | (stray & ~grow(brow_f, 3)), 4) | (grow(beard_f, 11) & (np.abs(np.abs(xx - CX) - 66) < 36) & (yy > 462) & (yy < 514) & ~lips_f) | (grow(beard_f, 4) & ~hollow_f & ~lips_f & ~((yy < 473) & (np.abs(xx - CX) < 50))) | grow(eyes_f, 1) | np.roll(eyes_f, -2, 0) | np.roll(eyes_f, -4, 0) | (xx < 1085) | (xx > 1492) | (yy > 548)      # below the jaw the front photo only has the beard's shadow
neck_s = poly([(300, 650), (345, 641), (385, 621), (411, 599), (429, 575), (437, 552), (441, 520), (434, 490), (429, 466), (446, 470), (466, 505), (478, 600), (480, 660), (300, 660)])      # loose hairs on the neck: he wants none there
stub_s = poly([(281, 524), (284, 462), (326, 434), (370, 416), (381, 380), (394, 380), (394, 470), (305, 526)])      # painted stubble above the cheek line: a clean shave has none
bad_s = shirt | neck_s | stub_s | grow(hair_s | grey | (stray & ~grow(brow_s, 3)), 4) | (grow(beard_s, 9) & (xx > 232) & (xx < 300) & (yy > 466) & (yy < 512) & ~lips_s) | (grow(beard_s, 4) & ~lips_s) | grow(eyes_s, 2) | (xx > 700)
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
den = den * (V[:, 2] < tr.fz(362)) * (V[:, 2] > tr.fz(690)) * (V[:, 1] < -.035) * (1 - S_(.2, .6, lip)) * (ear < .3) * (np.load(sys.argv[2])["nos"] < .2) * outer; den = spread(den, 2) * (1 - S_(.25, .7, lip)); den = den * (1 - (1 - S_(458, 468, pf[:, 1]) * ((ps[:, 0] > 209) | (pf[:, 1] > 473))) * (1 - S_(34, 46, np.abs(pf[:, 0] - CX))) * (pf[:, 1] < 490)); upper = S_(tr.fz(555), tr.fz(520), V[:, 2]) * (1 - (np.abs(V[:, 0]) < 70 * tr.PX)) * (1 - S_(366, 384, ps[:, 0])); den = den * (1 - upper) + spread(den, 9) * upper; strip = sample(soft(poly(tr.SIDEBURN), 2.5), ps) * (1 - face_on) * (np.abs(V[:, 0]) > .05) * (ear < .3); den = np.maximum(den, strip)
low_ = np.interp(np.abs(pf[:, 0] - CX), [0, 30, 62, 98, 125], [626, 624, 616, 597, 578]); den = den * (1 - S_(low_ - 6, low_ + 10, pf[:, 1]) * (np.abs(V[:, 0]) < .062) * face_on)
den = den * (1 - S_(low_ + 3, low_ + 15, pf[:, 1]) * (np.abs(V[:, 0]) < .062))
sxy = side_px(V); edge = np.interp(sxy[:, 1], [394, 414, 442, 466, 482, 500, 520, 528, 552], [429, 421, 420, 422, 426, 432, 440, 444, 440]); den = den * (1 - S_(edge + 1, edge + 8, sxy[:, 0]) * (np.abs(V[:, 0]) > .05))      # nothing strays behind the beard's back edge
dn_ = np.abs(V[:, 0]) / tr.PX; cl_ = np.array(tr.CREASE_LOW, float); below_ = sxy[:, 1] - np.interp(dn_, cl_[:, 0], cl_[:, 1]); jaw_ = (dn_ < 116) & (sxy[:, 0] < 452) & (V[:, 1] < -.035)
den = np.maximum(den, S_(.25, .6, -VN[:, 2]) * jaw_ * (sxy[:, 0] > 225) * (sxy[:, 1] > 572) * (below_ < 9) * outer); den = spread(den, 2); den = den * (1 - S_(3, 9, below_) * jaw_)      # all of the underside of the jaw, and nothing on the neck: his own line
den = den * (1 - .74 * tr.bare_strip(V))      # thin hair from under each mouth corner to beside the tuft, as in his picture
den = den * (1 - .38 * np.exp(-(dn_ / 15) ** 2 - ((pf[:, 1] - 570) / 13) ** 2) * (V[:, 1] < -.12)); den = np.maximum(den, .95 * np.exp(-((dn_ / np.interp(pf[:, 1], [534, 552], [31, 15])) ** 4) - ((pf[:, 1] - 541) / 11) ** 4) * (V[:, 1] < -.12) * (1 - S_(.25, .7, lip)))      # the dark tuft under the lower lip
in_line = tr.shave(V); den = np.maximum(den, S_(0, 4, in_line) * ((dn_ > 92) | ((VN[:, 2] < -.45) & (sxy[:, 1] > 572))) * (sxy[:, 1] > 392) * (sxy[:, 0] > 225) * (sxy[:, 1] < 660) * (ear < .3) * outer); den = den * S_(-6, 0, in_line)      # one clean outline (the exact line is cut per hair and per texel)
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
on_ = den > .05; E_ = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); E_ = E_[on_[E_[:, 0]] & on_[E_[:, 1]]]; lab = connected_components(coo_matrix((np.ones(len(E_)), (E_[:, 0], E_[:, 1])), (len(V), len(V))), directed=False)[1]
size_ = np.bincount(lab[on_], minlength=lab.max() + 1); den[on_ & (size_[lab] < 400)] = 0; print("beard islands removed:", int((on_ & (size_[lab] < 400)).sum()), "points")      # no little patches on their own
ypx = pf[:, 1]; thick = np.interp(ypx, [368, 420, 450, 480, 505, 540, 575, 610, 640, 680], [1.3, 1.7, 1.9, 2.5, 3.2, 4.6, 6.4, 7.2, 6.0, 3.0]) * .001
mous = (np.abs(V[:, 0]) < 75 * tr.PX) & (ypx < 506) & (V[:, 1] < -.14); thick = np.where(mous, .0034, thick); thick = spread(thick * S_(.15, .95, den), 4) * .80
def hair_flow(im, area, keepoff):
    """which way the hairs run in the picture (from its fine stripes) and how sure that is"""
    a = im.mean(2); gx, gy = nd.gaussian_filter(a, 1.0, order=(0, 1)), nd.gaussian_filter(a, 1.0, order=(1, 0)); xx_, yy_, xy_ = [nd.gaussian_filter(q, 6) for q in (gx * gx, gy * gy, gx * gy)]
    t = .5 * np.arctan2(2 * xy_, xx_ - yy_) + np.pi / 2; return np.dstack([np.cos(t), np.sin(t)]), np.hypot(xx_ - yy_, 2 * xy_) / (xx_ + yy_ + 1e-9), soft(nd.binary_erosion(area, iterations=6) & ~grow(keepoff, 5), 2)
vcol_b, wb_ = project(V, VN, vf, vs, bclean_f, bclean_s)
sgn_ = np.where(V[:, 0] >= 0, 1.0, -1.0); (ff, cf_, mf_), (fs, cs_, ms_) = hair_flow(pic, beard_f, lips_f), hair_flow(pic, beard_s, lips_s)
near_ = lambda im, p: im[np.clip(np.rint(p[:, 1]).astype(int), 0, im.shape[0] - 1), np.clip(np.rint(p[:, 0]).astype(int), 0, im.shape[1] - 1)]
a = near_(ff, pf); a = a * np.where(a[:, 0] * sgn_ * .5 + a[:, 1] < 0, -1, 1)[:, None]; b = near_(fs, ps); b = b * np.where(b[:, 0] * .5 + b[:, 1] < 0, -1, 1)[:, None]
Fa = np.stack([a[:, 0], np.zeros(n), -a[:, 1]], 1); Fa[:, 1] = -(Fa * VN).sum(1) / np.where(np.abs(VN[:, 1]) < .25, -.25, VN[:, 1]); Fb = np.stack([np.zeros(n), b[:, 0], -b[:, 1]], 1); Fb[:, 0] = -(Fb * VN).sum(1) / np.where(np.abs(VN[:, 0]) < .25, .25 * sgn_, VN[:, 0])
unit_ = lambda q: q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9); wa = vf * np.clip(-VN[:, 1], 0, 1) ** 3 * near_(mf_, pf) * S_(.12, .4, near_(cf_, pf)); wb = vs * np.abs(VN[:, 0]) ** 3 * near_(ms_, ps) * S_(.12, .4, near_(cs_, ps)); wu = S_(.55, .85, -VN[:, 2]) * (sxy[:, 1] > 560)
Fu = np.stack([.18 * sgn_, np.ones(n), np.zeros(n)], 1); flow = unit_(Fa) * wa[:, None] + unit_(Fb) * wb[:, None] + Fu * wu[:, None]; mid_ = np.maximum(np.exp(-(dn_ / 30) ** 4 - ((pf[:, 1] - 540) / 24) ** 4), np.exp(-(dn_ / 13) ** 4 - ((pf[:, 1] - 480) / 14) ** 4)) * (V[:, 1] < -.12); flow = unit_(flow) * (1 - mid_)[:, None] + mid_[:, None] * unit_(np.stack([V[:, 0] / tr.PX / 24, np.zeros(n), -np.ones(n)], 1)); flow = harmonic(unit_(flow), np.clip(wa + wb + wu + mid_, 0, 1), np.array([0, 0, -1.0])); flow = unit_(flow - VN * (flow * VN).sum(1)[:, None])
wide_ = lambda area: nd.gaussian_filter(pic * soft(nd.binary_erosion(area, iterations=2), .6)[..., None], (4, 4, 0)) / np.maximum(nd.gaussian_filter(soft(nd.binary_erosion(area, iterations=2), .6), 4), 1e-3)[..., None]
ta, tb = sample(wide_(beard_f & ~grey), pf), sample(wide_(beard_s & ~grey), ps); wa = vf * np.clip(-VN[:, 1], 0, 1) ** 3 * sample(bclean_f, pf); wb = vs * np.abs(VN[:, 0]) ** 3 * sample(bclean_s, ps); wu = S_(.6, .9, -VN[:, 2]) * (sxy[:, 1] > 585)
tone_ = (ta * wa[:, None] + tb * wb[:, None] + np.array([.36, .245, .18]) * wu[:, None]) / np.maximum(wa + wb + wu, 1e-6)[:, None]; tone_ = harmonic(tone_, np.clip((wa + wb + wu) * 3, 0, 1) * (den > .3), np.array([.40, .28, .21]))
lin_ = lambda q: (np.clip(q, .02, 1) ** 2.2) @ [.3, .6, .1]; SKL = float(lin_(SKIN)); HRL = .062; see_ = lambda q: np.clip((SKL - lin_(q)) / (SKL - HRL), .35, 1)      # on the cheeks the picture is dark hairs with skin between: how much of it is hair
cover = 1 - (1 - see_(tone_)) * S_(66, 128, dn_) * (1 - wu); TB = wide_(beard_s & ~grey)
def brow_map(area, box, away):
    """from one view of the picture: how much brow hair stands at each pixel, its run (always outwards) and its colour"""
    x0, y0, x1, y1 = box; soft_ = lambda k: np.stack([nd.gaussian_filter(pic[..., i], k) for i in range(3)], -1); a = pic @ [.3, .6, .1]; near = grow(area, 3); ring = grow(area, 14) & ~grow(area, 5); base = np.median(a[ring & (a > .5)]) if (ring & (a > .5)).any() else .66
    thick_ = np.clip((base - nd.gaussian_filter(a, 1.1)) / .26, 0, 1) * soft(near, 1.2); gx, gy = nd.gaussian_filter(a, .8, order=(0, 1)), nd.gaussian_filter(a, .8, order=(1, 0)); xx_, yy_, xy_ = [nd.gaussian_filter(q, 2.6) for q in (gx * gx, gy * gy, gx * gy)]; t = .5 * np.arctan2(2 * xy_, xx_ - yy_) + np.pi / 2
    f_ = np.dstack([np.cos(t), np.sin(t)]); f_ = f_ * np.where(f_[..., 0] * away - .35 * f_[..., 1] < 0, -1, 1)[..., None]; cut_ = (slice(y0, y1), slice(x0, x1)); return thick_[cut_], f_[cut_], soft_(.7)[cut_]


bmf, bms = brow_map(brow_f, (1140, 300, 1436, 380), np.where(xx < CX, -1, 1)), brow_map(brow_s, (190, 310, 340, 380), 1)
np.savez(os.path.join(OUT, "brow.npz"), dens=bmf[0], run=bmf[1], tone=bmf[2], at=(1140, 300), dens_s=bms[0], run_s=bms[1], tone_s=bms[2], at_s=(190, 310))
np.savez(os.path.join(OUT, "fields.npz"), scalp=scalp, beard=den, thick=thick, skin=vfill, flow=flow, tone=np.clip(tone_, .02, 1), cover=cover)


# ------------------------------------------------------------------ the sheets: every texel knows its place on the head
def raster(vals, uv=None, only=None):
    """values given per head point -> sheets; kept beside the sheets, so repainting the same head skips it"""
    import hashlib
    key = hashlib.md5(b"".join(np.ascontiguousarray(a).tobytes() for a in [T, TUV if uv is None else uv, *vals] + ([] if only is None else [only]))).hexdigest(); f_ = os.path.join(OUT, "raster_%d_%d_%d.npz" % (len(vals), vals[0].size, T.size if only is None else int(np.sum(only))))
    if os.path.exists(f_):
        z = np.load(f_)
        if str(z["key"]) == key: return [z["b%d" % i] for i in range(len(vals))], z["on"]
    buf, on = raster_(vals, uv, only); np.savez(f_, key=key, on=on, **{"b%d" % i: b for i, b in enumerate(buf)}); return buf, on


def raster_(vals, uv=None, only=None):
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
BROW_AWAY = nd.distance_transform_edt(~poly(tr.FOREHEAD)).astype(float)      # pixels from the bare forehead: the scalp only darkens well inside the hair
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
    ratio = img / np.maximum(low, .05); lr = (ratio @ [.3, .6, .1])[..., None]; ratio = np.clip(lr, .72, 1.14) * np.clip(ratio / np.maximum(lr, .05), .975, 1.025); ok = nd.gaussian_filter(nd.binary_erosion(skin_ > 0, iterations=3).astype(float), 2)[..., None]
    out = 1 + (ratio - 1) * ok * strength
    return nd.map_coordinates(out[..., 0], [pts[..., 1], pts[..., 0]], order=1, mode="nearest"), nd.map_coordinates(out[..., 1], [pts[..., 1], pts[..., 0]], order=1, mode="nearest"), nd.map_coordinates(out[..., 2], [pts[..., 1], pts[..., 0]], order=1, mode="nearest")
pic_ = np.asarray(Image.open(PHOTO).convert("RGB"), float) / 255
rf = np.stack(relief(pic_, front_px(P), 11, 1.0), -1); rs = np.stack(relief(pic_, side_px(P), 9, .8), -1)
clear_ = S_(296, 328, front_px(P)[..., 1]); wf_ = S_(.30, .80, -Nn[..., 1]) * clear_; ws_ = S_(.45, .90, np.abs(Nn[..., 0])) * (1 - S_(.30, .80, -Nn[..., 1])) * clear_      # only where that view looks straight at the skin, or it streaks
alb = np.clip(alb * (1 + (rf - 1) * (wf_ * plain)[..., None] + (rs - 1) * (ws_ * plain)[..., None]), 0, 1)
alb = mix(alb, (HDARK * .45 + HMID * .55) * 1.18 * np.array([1.08, 1.0, .92]) * (1 + .16 * np.clip(noise(P, (1500, 500, 420), 61), -1, 1))[..., None], .80 * S_(.66, 1.0, sc) * np.where((P[..., 1] < -.075) & (np.abs(P[..., 0]) < .066), S_(np.interp(np.abs(P[..., 0]), [.036, .048], [10, 3]), np.interp(np.abs(P[..., 0]), [.036, .048], [34, 12]), sample(BROW_AWAY, front_px(P))), 1) * np.clip(.8 + .45 * noise(P, (1500, 500, 420), 63), 0, 1))


def temple_paint():
    """the soft start of his temple hair as the picture has it (how much darker than bare skin), with fine single hairs drawn in; side-view pixels"""
    dark = np.clip(pic / (np.array([222, 177, 158]) / 255), .05, 1.0); K, x0, y0, w_, h_ = 10, 320, 256, 136, 160; im = Image.new("L", (w_ * K, h_ * K), 255); dr = ImageDraw.Draw(im); rng = np.random.default_rng(11)
    for _ in range(5200):
        x, y = rng.uniform(x0 + 6, x0 + w_ - 14), rng.uniform(y0 + 6, y0 + h_ - 24); here = 1 - dark[int(y), int(x)].mean()
        if rng.random() > here * 1.5 - .05: continue
        a = math.radians(np.interp(y, [290, 325, 372], [36, 52, 80]) + rng.normal(0, 6)); bend = rng.normal(.012, .012); long_ = rng.uniform(9, 20) * (.6 + .6 * here); pts = [(x, y)]
        for _ in range(8): x += math.cos(a) * long_ / 8; y += math.sin(a) * long_ / 8; a += bend * long_ / 8; pts.append((x, y))
        for i in range(8): dr.line([((pts[i][0] - x0) * K, (pts[i][1] - y0) * K), ((pts[i + 1][0] - x0) * K, (pts[i + 1][1] - y0) * K)], fill=int(rng.uniform(70, 150) + 60 * abs(i / 7 - .4)), width=max(2, int(K * rng.uniform(.28, .5) * (1 - i / 10))))
    fine = np.asarray(im, float) / 255; q = side_px(P); f = nd.map_coordinates(nd.gaussian_filter(fine, 1.2), [(q[..., 1] - y0) * K, (q[..., 0] - x0) * K], order=1, mode="constant", cval=1.0); s, h = q[..., 0], q[..., 1]; edge = np.interp(h, [262, 290, 300, 320, 350, 374, 400, 430], [352, 340, 345, 372, 386, 389, 384, 382])
    # further up and forward the picture shows fringe tips, not temple hair: painted on, they look like a birthmark
    w = S_(-22, -9, s - edge) * (1 - S_(424, 446, s)) * S_(0, 12, h - np.interp(s, [350, 392], [297, 268])) * (1 - S_(396, 412, h)) * S_(.15, .45, np.abs(Nn[..., 0])) * (np.abs(P[..., 0]) > .035)
    k = sample(np.stack([nd.gaussian_filter(dark[..., i], .6) for i in range(3)], -1), q) * (.45 + .55 * f)[..., None]; return k * (1 + np.array([.10, .03, -.05]) * S_(.85, .45, k.mean(-1))[..., None]), w      # a little warmer only where hair darkens it, or the skin beside it turned yellow


def beard_strokes(count=42000, K=3):
    """fine hairs over the whole beard, drawn straight into the sheet along the way his beard runs: 1 = as the skin tone there, below darker, above paler"""
    rng = np.random.default_rng(23); A = V[T]; area = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1) * den[T].mean(1) * (den[T].min(1) > .05); k = rng.choice(len(T), count, p=area / area.sum()); b = rng.dirichlet([1, 1, 1], count); at = lambda q: (q[T[k]] * (b[:, :, None] if q.ndim == 2 else b)).sum(1)
    R, d, nrm = at(V), at(flow), at(VN); side = np.cross(nrm, d); turn = rng.normal(0, .26, count); d = d * np.cos(turn)[:, None] + side * np.sin(turn)[:, None]; L = rng.uniform(.0028, .0062, count); tip = tr.shave(R + d * L[:, None]); root = tr.shave(R); ok = (root > .4) & (tip > -.5)
    E1, E2 = A[k, 1] - A[k, 0], A[k, 2] - A[k, 0]; a11, a12, a22 = (E1 * E1).sum(1), (E1 * E2).sum(1), (E2 * E2).sum(1); det = np.maximum(a11 * a22 - a12 * a12, 1e-18); UV = np.stack([TUV[..., 0], 1 - TUV[..., 1]], -1)[k] * N * K; uv0 = (UV * b[:, :, None]).sum(1)
    def step(v): p, q = (v * E1).sum(1), (v * E2).sum(1); return ((a22 * p - a12 * q) / det)[:, None] * (UV[:, 1] - UV[:, 0]) + ((a11 * q - a12 * p) / det)[:, None] * (UV[:, 2] - UV[:, 0])
    s1 = step(d * L[:, None]); bend = np.stack([-s1[:, 1], s1[:, 0]], 1) * rng.normal(0, .12, count)[:, None]; long_ = np.linalg.norm(s1, axis=1); ok &= (long_ < 60 * K) & (long_ > K); im = Image.new("L", (N * K, N * K), 128); dr = ImageDraw.Draw(im); tone = np.where(rng.random(count) < .70, rng.uniform(52, 108, count), rng.uniform(140, 186, count)).astype(int)
    for i in np.nonzero(ok)[0]:
        q = [tuple(uv0[i] + s1[i] * t + bend[i] * 4 * t * (1 - t)) for t in (0, .33, .66, 1)]; dr.line(q[:3], fill=int(tone[i]), width=2); dr.line(q[2:], fill=int(tone[i]), width=1)
    return np.asarray(im.resize((N, N), Image.BOX), float) / 128


tp_, tw_ = temple_paint(); bare_ = np.median(alb[(side_px(P)[..., 0] > 318) & (side_px(P)[..., 0] < 345) & (side_px(P)[..., 1] > 315) & (side_px(P)[..., 1] < 350) & (np.abs(Nn[..., 0]) > .4)], axis=0); print("temple paint", int((tw_ > .5).sum()), bare_.round(2)); alb = mix(alb, bare_ * np.clip(tp_, .04, 1), tw_)
rim = np.load(BARE); S_all = rim["S"]; pts = np.vstack([S_all[rim["rim"]], S_all[rim["rimr"]]]); dist = cKDTree(pts).query(P.reshape(-1, 3), distance_upper_bound=.01)[0].reshape(N, N)
upm = rim["rimup"].astype(bool)      # upper lid: the darker lash margin. Lower lid: a soft pale pink edge, never a dark ring round the eye
near_lid = lambda m: cKDTree(np.vstack([S_all[rim["rim"]][m], S_all[rim["rimr"]][m]])).query(P.reshape(-1, 3), distance_upper_bound=.01)[0].reshape(N, N)
alb = mix(alb, (.40, .24, .21), .45 * (1 - S_(.0003, .0012, near_lid(upm)))); alb = mix(alb, (.70, .50, .46), .6 * (1 - S_(.0005, .0017, near_lid(~upm))))
save("head_albedo", alb)
if os.environ.get("SKIN_DEBUG"): save("dbg_col", col); save("dbg_conf", np.repeat(conf[..., None], 3, 2)); save("dbg_synth", synth); save("dbg_fill", fill_c)
k_ = (np.load(sys.argv[2])["nos"] > .9) & (V[:, 0] > 0); nc = V[k_].mean(0); e_ = np.sqrt(((np.abs(P[..., 0]) - nc[0]) / .0040) ** 2 + ((P[..., 1] - nc[1]) / .0062) ** 2 + ((P[..., 2] - nc[2] - .001) / .0050) ** 2)
nq = front_px(P); 
ns, nh = np.moveaxis(side_px(P), -1, 0); nd_ = np.abs(P[..., 0]) / tr.PX; (d0_, s0_), (d1_, s1_) = tr.NOSTRIL_AXIS; nc_ = d0_ + (d1_ - d0_) * np.clip((ns - s0_) / (s1_ - s0_), 0, 1); arch_ = np.interp(ns, *zip(*tr.NOSTRIL_ARCH))
out_ = Nn[..., 0] * np.sign(P[..., 0]); wall_ = S_(.2, .6, out_) * (nd_ < nc_ + 2)      # wall_: the middle wall, the part of the inside one sees from the side
in_ = (1 - S_(4.0, 6.4, np.abs(nd_ - nc_))) * S_(189.5, 193.5, ns) * (1 - S_(225, 231, ns)) * S_(438, 442, nh) * np.where(nd_ < nc_ + 2, np.maximum(S_(-1.5, .5, nh - arch_), S_(194, 199, ns)), np.where((out_ < 0) | (Nn[..., 2] < -.35), np.maximum(S_(-1.5, .5, nh - arch_), S_(195, 200, ns)), S_(-1.5, .5, nh - arch_)))
in_ = np.maximum(in_, S_(5, 8, nd_) * wall_ * S_(191, 195, ns) * (1 - S_(222, 228, ns)) * S_(-1.5, .5, nh - arch_))
dark_ = (1 - S_(460.5, 465.5, nh)) * (1 - wall_) + (1 - S_(1.5 + 2.5 * S_(192, 200, ns), 4.5 + 3 * S_(192, 200, ns), nh - arch_)) * wall_; nos_t = in_ * dark_; sill_t = in_ * (1 - dark_) * (1 - S_(471, 477, nh))      # black only along the top of the arch, shaded brown below it, as in his picture
def along_(q, line, r0, r1):
    far = np.full(q.shape[:2], 99.0); line = np.array(line, float)
    for p0, p1 in zip(line[:-1], line[1:]): t_ = np.clip(((q - p0) @ (p1 - p0)) / ((p1 - p0) @ (p1 - p0)), 0, 1); far = np.minimum(far, np.linalg.norm(q - p0 - t_[..., None] * (p1 - p0), axis=-1))
    return 1 - S_(r0, r1, far)
lobe_ = np.maximum(along_(np.stack([nd_, nh - tr.DY], -1), tr.LOBE_FRONT, .4, 3.2) * S_(.1, .4, -Nn[..., 1]), along_(np.stack([ns, nh], -1), tr.LOBE_SIDE, .4, 3.6) * S_(.25, .6, out_)) * (P[..., 1] < -.150) * (nd_ > 20) * (1 - S_(37, 39.5, nd_))
under_ = S_(.1, .7, -Nn[..., 2]) * S_(454, 461, nh) * (1 - S_(470, 477, nh)) * (1 - S_(37, 43, nd_)) * (1 - S_(232, 240, ns)) * S_(176, 192, ns); alb = alb * (1 - (1 - np.array([.74, .62, .59])) * under_[..., None])      # and so is the underside round it

sl = np.array(tr.SILL, float)[::-1]; rim_t = (1 - S_(1.5, 4.2, np.abs(nq[..., 1] - np.interp(np.abs(nq[..., 0] - CX), sl[:, 0], sl[:, 1])))) * S_(8, 13, np.abs(nq[..., 0] - CX)) * (1 - S_(29, 35, np.abs(nq[..., 0] - CX))) * (P[..., 1] < -.150); alb = mix(alb, np.array([.68, .43, .38]), .12 * rim_t); alb = mix(alb, np.array([.25, .08, .06]), .9 * nos_t)      # up inside the nostrils
eq = front_px(P); ed = np.abs(eq[..., 0] - CX); eye_t = np.clip(sample(soft(grow(eyes_f, 2), .7), eq), 0, 1) * (P[..., 1] < -.12) * S_(36, 39, ed) * (1 - S_(60, 63, ed)); off_ = np.linalg.norm(np.stack([np.abs(P[..., 0]) - tr.BALL[0] * tr.PX, P[..., 1] - tr.py(tr.BALL[2]) - tr.BALL[3], P[..., 2] - tr.fz(tr.BALL[1])], -1), axis=-1) - tr.BALL[3]; lim_ = np.interp(ed, [42, 47], [.0030, .0008]); eye_t = eye_t * (1 - S_(lim_, lim_ + .0006, off_))      # never the outside of a lid; the corner pocket behind the lids
scl = np.array([.65, .555, .515]) * (1 + .05 * np.clip(noise(P, 900, 51), -1, 1))[..., None]; car = np.array([.68, .40, .37]) * (1 + .12 * np.clip(noise(P, 1500, 53), -1, 1))[..., None]; alb = mix(alb, mix(mix(car, np.array([.74, .52, .47]), S_(43, 47, ed)), tr.eye_white(ed, eq[..., 1]) * np.array([.87, .86, .86]), S_(44.5, 46.5, ed) * (1 - S_(.0002, .0007, off_))), eye_t)
lu = np.array(sorted(tr.LID_UP), float); lid_y = np.interp(ed, lu[:, 0], lu[:, 1]); line_t = (1 - S_(.4, 3.4, np.abs(eq[..., 1] - (lid_y - .5)))) * S_(40, 48, ed) * (1 - S_(97, 102, ed)) * (P[..., 1] < -.12); alb = mix(alb, np.array([.30, .20, .16]), .52 * line_t)
cr = np.array([(38, 370), (41, 366), (45, 362), (51, 359), (58, 356.5), (65, 355.5), (72, 355.5), (80, 356.5), (88, 359), (95, 362.5), (100, 366), (104, 371)], float)      # the fold of the upper lid
crease = (1 - S_(.2, 1.5, np.abs(eq[..., 1] - np.interp(ed, cr[:, 0], cr[:, 1])))) * S_(39, 46, ed) * (1 - S_(99, 105, ed)) * (P[..., 1] < -.12); alb = mix(alb, np.array([.30, .14, .10]), .78 * crease * (.35 + .65 * S_(48, 64, ed)))
ll = np.array(sorted(tr.LID_LO), float); water = (1 - S_(.5, 2.0, np.abs(eq[..., 1] - np.interp(ed, ll[:, 0], ll[:, 1]) - .8))) * S_(42, 50, ed) * (1 - S_(92, 99, ed)) * (P[..., 1] < -.12); alb = mix(alb, np.array([.70, .48, .44]), .45 * water)
lm = np.array(sorted((a, y) for a, y in tr.LIP_MID), float); seam = (1 - S_(.6, 3.0, np.abs(eq[..., 1] - np.interp(ed, lm[:, 0], lm[:, 1])))) * (1 - S_(54, 62, ed)) * (P[..., 1] < -.14); alb = mix(alb, np.array([.40, .17, .16]), .45 * seam)
here_ = os.path.dirname(os.path.abspath(__file__)); gains = []
for name_, px_ in (("man_calib_skin.png", front_px(P)), ("man_calib_skin_side.png", side_px(P))):
    f_ = os.path.join(here_, name_); gains.append(sample(np.asarray(Image.open(f_).convert("RGB"), float) / 255 * 1.8 + .4, px_) if os.path.exists(f_) else np.ones((N, N, 3)))
wf = np.maximum(S_(.05, .50, -Nn[..., 1]), S_(.45, .85, np.abs(Nn[..., 2])) * S_(-.2, .1, -Nn[..., 1]))
wf = np.maximum(wf, (1 - S_(.046, .062, np.abs(P[..., 0]))) * (1 - S_(405, 440, front_px(P)[..., 1])) * (P[..., 1] < -.05))[..., None]      # sockets: only the front view sees them
sg = gains[0] * wf + gains[1] * (1 - wf)
brow_w = sample(soft(grow(brow_f, 9), 4), front_px(P)) * (P[..., 1] < -.12) * (1 - sample(soft(grow(brow_f, 1), 2), front_px(P)) * .7)      # the skin among and round the brows too, or it showed as pale spots
wt_ = np.maximum(plain, brow_w); sm = nd.gaussian_filter(sg * wt_[..., None], (13, 13, 0)) / np.maximum(nd.gaussian_filter(wt_, 13), 1e-4)[..., None]; sg = mix(sg, sm, np.clip(nd.gaussian_filter(S_(.05, .4, 4 * wf[..., 0] * (1 - wf[..., 0])), 18) * 1.4, 0, 1))
alb = (np.clip(alb, 0, 1) ** 2.2 * (1 + (sg - 1) * wt_[..., None])) ** (1 / 2.2)
fold_ = np.interp(ed, cr[:, 0], cr[:, 1]); near_ = P[..., 1] < -.11
alb = alb * (1 - np.array([.10, .20, .27]) * (S_(1.0, -3.0, eq[..., 1] - np.where(ed < 38, 370 + (38 - ed) * 1.2, fold_)) * S_(22, 32, ed) * (1 - S_(58, 86, ed)) * S_(328, 340, eq[..., 1]) * near_)[..., None])      # the deep shade between brow and eye is warmer than the correction maps may go
alb = alb * (1 - np.array([.13, .20, .26]) * (S_(337, 344, eq[..., 1]) * (1 - S_(349, 356, eq[..., 1])) * S_(38, 48, ed) * (1 - S_(70, 88, ed)) * near_)[..., None])
tail_ = np.array([(280, 371.5), (286, 374.2), (292, 377.2), (298, 380.4), (304, 384)], float); tq_ = side_px(P); tl_ = np.full((N, N), 99.0)
for p0, p1 in zip(tail_[:-1], tail_[1:]): t_ = np.clip(((tq_ - p0) @ (p1 - p0)) / ((p1 - p0) @ (p1 - p0)), 0, 1); tl_ = np.minimum(tl_, np.linalg.norm(tq_ - p0 - t_[..., None] * (p1 - p0), axis=-1))
alb = alb * (1 - np.array([.20, .29, .32]) * ((1 - S_(.3, 2.8, tl_)) * S_(278, 283, tq_[..., 0]) * (1 - S_(286, 303, tq_[..., 0])) * (np.abs(P[..., 0]) > .044))[..., None])
alb = alb * (1 + np.array([.07, .10, .12]) * (S_(.8, 2.6, eq[..., 1] - fold_) * S_(1.6, 3.4, lid_y - eq[..., 1]) * S_(50, 60, ed) * (1 - S_(84, 96, ed)) * near_)[..., None])      # the upper lid catches the light
alb = alb * (1 - np.array([.10, .13, .12]) * (np.exp(-((d_ - 33) / 9) ** 2 - ((y_ - 319) / 7) ** 2) * (P[..., 1] < -.13))[..., None])      # pink spots over the inner ends of the brows
alb = alb * (1 - (1 - np.array([1.0, .965, .95])) * (S_(548, 590, y_) * (P[..., 1] > -.16))[..., None]) * (1 - .04 * S_(548, 600, y_) * S_(.55, .9, np.abs(Nn[..., 0])))[..., None]      # the neck sits in the chin's shade in the picture
# the crease over and behind each nostril wing, along the traced line (the dent alone hardly shows)
sq_ = side_px(P); line_px = np.array(tr.ALA_CREASE, float); far_px = np.full((N, N), 99.0)
for p0, p1 in zip(line_px[:-1], line_px[1:]):
    t_ = np.clip(((sq_ - p0) @ (p1 - p0)) / ((p1 - p0) @ (p1 - p0)), 0, 1); far_px = np.minimum(far_px, np.linalg.norm(sq_ - p0 - t_[..., None] * (p1 - p0), axis=-1))
cw_ = (1 - S_(.6, 5.5, far_px)) * S_(.008, .011, np.abs(P[..., 0])) * (1 - S_(.023, .027, np.abs(P[..., 0]))) * (P[..., 1] < -.148) * (.45 + .55 * S_(211, 220, sq_[..., 0])) * .4
alb = alb * (1 - (1 - np.array([.87, .80, .78])) * cw_[..., None])
# and from the front: the soft shadow that rounds off each wing
fq_ = front_px(P); wing = np.array([(33, 430), (38.5, 438), (40.5, 448), (39, 457), (34, 464)], float); q_ = np.stack([np.abs(fq_[..., 0] - CX), fq_[..., 1]], -1); far_w = np.full((N, N), 99.0)
for p0, p1 in zip(wing[:-1], wing[1:]):
    t_ = np.clip(((q_ - p0) @ (p1 - p0)) / ((p1 - p0) @ (p1 - p0)), 0, 1); far_w = np.minimum(far_w, np.linalg.norm(q_ - p0 - t_[..., None] * (p1 - p0), axis=-1))
ww_ = (1 - S_(.6, 3.4, far_w)) * (P[..., 1] < -.145) * .4
alb = alb * (1 - (1 - np.array([.86, .79, .77])) * ww_[..., None])
# just outside the moustache the picture's beard edge left a bright spot and a grey smudge: even it out from the skin round it
sh_ = tr.shave(P); m_ = ((sh_ < 1) & (P[..., 1] < -.10) & (d_ > 36) & (d_ < 112) & (y_ > 440) & (y_ < 530)).astype(float); ev_ = nd.gaussian_filter(alb * m_[..., None], (16, 16, 0)) / np.maximum(nd.gaussian_filter(m_, 16), 1e-3)[..., None]
alb = mix(alb, ev_ * (1 + .02 * np.clip(noise(P, 900, 91), -1, 1))[..., None], .85 * m_ * S_(-15, -8, sh_) * S_(42, 50, d_) * (1 - S_(98, 110, d_)) * S_(462, 470, y_))
# under the beard cards: the picture's own tone with thousands of fine hairs drawn in, so a gap between cards shows more hair, not flat skin
hue_ = lambda f: np.where(f[..., None] < 1, np.clip(f, .05, 1)[..., None] ** np.array([.86, 1.04, 1.12]), 1 + (f[..., None] - 1) * np.array([.62, .52, .40]))      # dark hairs reddish brown, pale ones golden
tone_t = pad(raster([np.clip(tone_, .02, 1)], only=(den[T] > .02).any(1))[0][0]); under_ = np.maximum(S_(.35, .7, -Nn[..., 2]), S_(tr.fz(596), tr.fz(618), P[..., 2]))
bw_ = S_(.04, .55, dn) * (1 - sample(soft(grow(lips_f, 5), 2), front_px(P)) * (P[..., 1] < -.12)) * S_(0, 2.5, tr.shave(P)) * S_(-.035, -.06, P[..., 1]); base_ = np.clip(tone_t / SKIN, .16, 1.02) ** (.58 - .20 * S_(70, 95, nd_) * (1 - under_))[..., None] * np.array([1.035, .985, .945]) * (1 - np.array([.20, .24, .25]) * under_[..., None]) * hue_(beard_strokes()) * (1 - .34 * np.exp(-(nd_ / 9) ** 4 - ((nh - tr.DY - 481) / 9) ** 4))[..., None]
lipshade_ = (S_(44, 34, nd_) * S_(524, 528, nh - tr.DY) * S_(548, 541, nh - tr.DY) * (P[..., 1] < -.12))[..., None]; base_ = base_ * (1 - lipshade_) + np.maximum(base_, np.array([.80, .74, .70])) * lipshade_      # the shadow under the lip is not dark hair
alb = alb * (1 + (base_ - 1) * bw_[..., None])
hol_ = np.exp(-(((nd_ - 51) / 19) ** 4) - ((nh - tr.DY - 530) / 11) ** 4) * (P[..., 1] < -.12); alb = alb * (1 - np.array([.04, .09, .13]) * hol_[..., None]); bow_ = np.exp(-(nd_ / 10) ** 2 - ((nh - tr.DY - 498) / 5) ** 2) * (P[..., 1] < -.14); alb = alb * (1 - .22 * bow_[..., None]); alb = alb * (1 - (1 - np.array([.70, .54, .51])) * (lobe_ * (1 - in_))[..., None]); alb = mix(alb, np.array([.52, .31, .26]), .85 * sill_t); alb = mix(alb, np.array([.20, .06, .045]) + (np.array([.44, .22, .18]) - np.array([.20, .06, .045])) * S_(459.5, 465, nh)[..., None], .95 * nos_t)      # again on top: the colour correction must not lighten it
cal = os.path.join(os.path.dirname(os.path.abspath(__file__)), "man_calib.png")
if os.path.exists(cal):      # lids and lips as measured against the render (calib.py)
    gain = sample(np.asarray(Image.open(cal).convert("RGB"), float) / 255 * 1.8 + .4, eq); gl_ = (gain @ [.3, .6, .1])[..., None]; cw2 = (S_(34, 42, ed) * (1 - S_(64, 70, ed)) * S_(496, 501, eq[..., 1]) * (1 - S_(521, 526, eq[..., 1])))[..., None]; gain = gain * (1 - cw2) + gl_ * cw2; seen = S_(-.15, .2, -Nn[..., 1]) * (P[..., 1] < -.12); alb = (np.clip(alb, 0, 1) ** 2.2 * (1 + (gain - 1) * seen[..., None])) ** (1 / 2.2)
thr = S_(-.122, -.095, P[..., 1]) * (1 - S_(.030, .058, np.abs(P[..., 0]))) * (1 - S_(tr.fz(610), tr.fz(585), P[..., 2])) * S_(1.45, 1.47, P[..., 2])
ref_ = (np.abs(P[..., 0]) > .042) & (np.abs(P[..., 0]) < .058) & (P[..., 1] < -.04) & (P[..., 1] > -.12) & (P[..., 2] < tr.fz(645)) & (P[..., 2] > tr.fz(690))
if ref_.any(): alb = mix(alb, np.median(np.clip(alb, 0, 1)[ref_], 0) * (1 + .03 * np.clip(noise(P, 900, 7), -1, 1))[..., None], .9 * thr); print("throat smoothed", int((thr > .5).sum()), "texels")
# the lips last, straight from the picture (the corrections had left grey ends and red lines on them): both halves averaged, softened along the lip; near the mouth line lighter than the picture, because the fold there makes its own shade
xf_ = np.clip(2 * CX - np.arange(pic.shape[1]), 0, pic.shape[1] - 1).astype(int); lp_ = np.stack([nd.gaussian_filter((pic[..., i] + pic[:, xf_, i]) / 2, (1.3, 4)) for i in range(3)], -1); lq_ = front_px(P); lm_ = sample(soft(grow(lips_f, 3), 1.6), lq_) * (P[..., 1] < -.135) * S_(.0, .35, -Nn[..., 1]); lc_ = sample(lp_, lq_); ll_ = (lc_ @ [.3, .6, .1])[..., None]
want_ = np.maximum(ll_, (.405 + .075 * S_(512, 517, lq_[..., 1]) - .05 * S_(30, 55, np.abs(lq_[..., 0] - CX)))[..., None]); want_ = np.minimum(want_, .53 + .25 * (want_ - .53)); lc_ = lc_ * want_ / np.maximum(ll_, .02); lc_ = lc_ + (np.array([.60, .355, .325]) * want_ / .428 - lc_) * np.clip((want_ - ll_) / .12, 0, 1) * .75 * (want_ > ll_); alb = mix(alb, lc_ * (1 + .02 * np.clip(noise(P, 1400, 23), -1, 1))[..., None], lm_)      # the dark line's own hue is too red to be brightened
save("head_albedo", alb)
lipt = sample(soft(grow(lips_f, 4), 2.0), front_px(P)) * (P[..., 1] < -.14)
rough = .53 + .28 * bow_ + .03 * noise(P, 300) + .05 * noise(P, 1500, 81) + .42 * nos_t - .12 * eye_t + .14 * lipt + .13 * np.exp(-((np.abs(nq[..., 0] - CX) / 17) ** 2 + ((nq[..., 1] - 440) / 14) ** 2)) * (P[..., 1] < -.15) - .10 * (1 - S_(.0003, .0015, dist)); save("head_orm", np.stack([np.ones((N, N)), rough, np.zeros((N, N))], -1))

BEARD = np.median(vcol_b[wb_ > .9], axis=0) if (wb_ > .9).any() else SKIN * .6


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


def sprigs(wide, high, cols, seed, calm=False):
    """beard cards: long thin hairs, each with its own root, bend and length; the last two columns hold only a few, for the edges and the pale ones; calm = hairs closer in tone, for the chin and moustache (his contrast there is half that of the cheeks)"""
    rng = np.random.default_rng(seed); K = 3; W_, H_ = wide * K, high * K; al = np.zeros((H_, W_)); C = np.ones((H_, W_)) * .82; cw = W_ // cols
    for c in range(cols):
        few = c >= cols - 2; n_ = 7 if few else 18
        for i in range(n_):
            x0 = rng.uniform(.10, .90); x1 = x0 + rng.normal(0, .06) + (.5 - x0) * .25; t0 = rng.uniform(0, .10) if i % 3 else rng.uniform(.05, .30); t1 = min(.995, t0 + rng.uniform(.55, .95)); bend = rng.normal(0, .024); sway = rng.normal(0, .004); tone = rng.choice([rng.uniform(.34, .62), rng.uniform(.55, .82), rng.uniform(.82, 1.0)], p=[.46, .35, .19]); tone = .70 + .30 * tone if calm else tone; thick_ = rng.uniform(.75, 1.2)
            for k in np.linspace(0, 1, 2 * high):
                x = c * cw + np.clip(x0 + (x1 - x0) * k * k + bend * np.sin(np.pi * k * .8) + sway * np.sin(2.2 * np.pi * k), .025, .975) * cw; y = int((t0 + (t1 - t0) * k) * (H_ - 4)); w = max(.6, .0098 * thick_ * cw * min(1, (1.02 - k) * 2.6) ** .8)
                a, b = int(max(x - w - 1, c * cw)), int(min(x + w + 2, (c + 1) * cw - 1)); cov = np.clip(w + .5 - np.abs(np.arange(a, b + 1) - x), 0, 1)
                C[y:y + 3, a:b + 1] = np.where(cov > 0, tone * (.86 + .2 * k), C[y:y + 3, a:b + 1]); al[y:y + 3, a:b + 1] = np.maximum(al[y:y + 3, a:b + 1], cov)
    a_ = al.reshape(high, K, wide, K).mean((1, 3)); c_ = (C * al).reshape(high, K, wide, K).mean((1, 3)) / np.maximum(a_, 1e-4)
    i_ = nd.distance_transform_edt(a_ < .05, return_distances=False, return_indices=True); c_ = c_[tuple(i_)]; warm_ = S_(.55, .95, c_)[..., None]; return np.dstack([np.clip(c_[..., None] * (np.array([1.0, .985, .97]) * (1 - warm_) + np.array([1.0, .985, .945]) * warm_), 0, 1), np.clip(a_ * 1.25, 0, 1)])


warm = np.array([1.07, 1.0, .93]); tones = (HDARK * 1.22 * warm, HMID * 1.20 * warm, HLIGHT * 1.02 * warm)
for name_, seed_, calm_ in (("tuft", 13, False), ("tuft_calm", 29, True)):      # drawn once: they do not depend on the head
    src_ = inspect.getsource(sprigs) + str((seed_, calm_)); mark_ = os.path.join(OUT, name_ + "_" + hashlib.md5(src_.encode()).hexdigest()[:10])
    if not (os.path.exists(mark_) and os.path.exists(os.path.join(OUT, name_ + ".png"))): save(name_, sprigs(1024, 512, 8, seed_, calm_)); open(mark_, "w").close()
save("white", np.ones((8, 8, 3)))
save("lash", strands(256, 64, 1, 46, (np.array([.19, .13, .10]), np.array([.24, .16, .12]), np.array([.32, .22, .17])), .006, .45, 14, .05, 1.0, 9))
np.save(os.path.join(OUT, "tones.npy"), np.array([HDARK, HMID, HLIGHT, BEARD, SKIN]))

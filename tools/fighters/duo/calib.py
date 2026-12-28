"""Match lids and lips to the picture as they come out in the render: compare a front render with the photo and fold the ratio into man_calib.png,
a gain map in picture pixels that skin.py applies.      python3 calib.py PHOTO FRONT_RENDER"""
import os, sys
import numpy as np, scipy.ndimage as nd
from PIL import Image, ImageDraw
import trace as tr

PHOTO, RENDER = sys.argv[1:3]; SIDE = sys.argv[3] if len(sys.argv) > 3 else None; HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "man_calib.png")
BOX = (1085, 40, 1490, 660)                                                     # what head_look's front view shows
lin = lambda a: (a / 255.0) ** 2.2
pic = np.asarray(Image.open(PHOTO).convert("RGB"), float); H, W = pic.shape[:2]; pic = lin(pic); CX = tr.CX
ren = np.zeros_like(pic); ren[BOX[1]:BOX[3], BOX[0]:BOX[2]] = np.asarray(Image.open(RENDER).convert("RGB").resize((BOX[2] - BOX[0], BOX[3] - BOX[1]), Image.BOX), float); ren = lin(ren)
yy, xx = np.mgrid[0:H, 0:W]; d = np.abs(xx - CX)


def poly(pts):
    im = Image.new("L", (W * 2, H * 2), 0); ImageDraw.Draw(im).polygon([(2 * x, 2 * y) for x, y in pts], fill=255); return np.asarray(im.resize((W, H), Image.BOX)) > 127


both = lambda half: [(CX + a, y) for a, y in half] + [(CX - a, y) for a, y in half[::-1]]
lips = poly(both(tr.LIP_TOP[::-1] + tr.LIP_LOW)); mid = np.interp(d, *zip(*sorted((a, y) for a, y in tr.LIP_MID)))
eyes = poly([(CX + a, y) for a, y in tr.LID_UP + tr.LID_LO[::-1]]) | poly([(CX - a, y) for a, y in tr.LID_UP + tr.LID_LO[::-1]])
lids = nd.binary_dilation(eyes, iterations=8) & ~nd.binary_dilation(eyes, iterations=1) & (d > 33)
gain = np.ones_like(pic)
for m in (lips & (yy < mid), lips & (yy >= mid)):      # not the lid rims: per-pixel correction ran away there into orange and cyan specks
    m = m.astype(float); w = np.maximum(nd.gaussian_filter(m, 1.5), 1e-6)[..., None]
    nc = lambda a: nd.gaussian_filter(a * m[..., None], (1.5, 1.5, 0)) / w
    g = np.clip(nc(pic) / np.maximum(nc(ren), .004), .55, 1.8); s = np.clip(nd.gaussian_filter(m, 2.2), 0, 1)[..., None]; gain = gain * (1 - s) + g * s
prev = np.asarray(Image.open(OUT).convert("RGB"), float) / 255 * 1.8 + .4 if os.path.exists(OUT) else np.ones_like(pic)
new = np.clip(prev * gain ** .85, .4, 2.2); Image.fromarray(((new - .4) / 1.8 * 255 + .5).astype(np.uint8)).save(OUT, optimize=True)
grey = (np.ptp(pic, axis=2) < .03) & (pic[..., 0] > .14) & (pic[..., 0] < .42)
beard = poly(both(tr.BEARD_FRONT + tr.BEARD_OUTLINE)) & ~nd.binary_dilation(lips, iterations=2) & ~grey
m = beard.astype(float); w = np.maximum(nd.gaussian_filter(m, 6), 1e-6)[..., None]; nc = lambda a: nd.gaussian_filter(a * m[..., None], (6, 6, 0)) / w
g = np.clip(nc(pic) / np.maximum(nc(ren), .004), .6, 1.4); s = np.clip(nd.gaussian_filter(m, 3), 0, 1)[..., None]; BOUT = os.path.join(HERE, "man_calib_beard.png")
prev = np.asarray(Image.open(BOUT).convert("RGB"), float) / 255 * 1.8 + .4 if os.path.exists(BOUT) else np.ones_like(pic)
new = np.clip(prev * (1 + (g ** .85 - 1) * s), .5, 1.6); Image.fromarray(((new - .4) / 1.8 * 255 + .5).astype(np.uint8)).save(BOUT, optimize=True)
show = lambda m: (np.round(pic[m].mean(0) ** (1 / 2.2) * 255).astype(int).tolist(), np.round(ren[m].mean(0) ** (1 / 2.2) * 255).astype(int).tolist())
ir = tr.IRIS[2]; rr = np.hypot(d - tr.IRIS[0], yy - tr.IRIS[1])
for name, m in (("upper lip", lips & (yy < mid - 2)), ("lower lip", lips & (yy > mid + 3)), ("lids", lids),
                ("iris", (rr > .5 * ir) & (rr < .85 * ir) & (yy > tr.IRIS[1]) & eyes), ("pupil", (rr < .25 * ir) & (yy > tr.IRIS[1])),
                ("chin beard", beard & (yy > 560) & (yy < 600) & (d < 45)), ("under chin", beard & (yy > 606) & (yy < 628) & (d < 40)), ("moustache", beard & (yy < 494) & (d > 8) & (d < 40)),
                ("white", (((d > 52) & (d < 56)) | ((d > 87) & (d < 91))) & (np.abs(yy - 376) < 4))):
    p, r = show(m); print(f"{name:10s} photo {p}  render {r}")


def skin_gain(ren_, area, out):
    """smooth colour correction for bare skin, in picture pixels; counted only where both the picture and the render show skin"""
    isskin = lambda a: (a[..., 0] ** (1 / 2.2) > .52) & ((a[..., 0] ** (1 / 2.2) - a[..., 2] ** (1 / 2.2)) > .09) & (a[..., 0] > a[..., 1])
    m = (area & nd.binary_erosion(isskin(pic), iterations=2) & isskin(ren_)).astype(float)
    nc = lambda a, s_: nd.gaussian_filter(a * m[..., None], (s_, s_, 0)) / np.maximum(nd.gaussian_filter(m, s_), 1e-9)[..., None]
    g = np.clip(nc(pic, 4.5) / np.maximum(nc(ren_, 4.5), .004), .65, 1.5); lg = (g @ [.3, .6, .1])[..., None]; g = lg * np.clip(g / lg, .9, 1.1)      # mostly brightness: a free colour ratio turned patches grey
    w = np.clip(nd.gaussian_filter(m, 3) * 1.3, 0, 1)[..., None] * m[..., None]
    prev = np.asarray(Image.open(out).convert("RGB"), float) / 255 * 1.8 + .4 if os.path.exists(out) else np.ones_like(pic)
    cur = np.clip(prev * (1 + (g ** .8 - 1) * w), .65, 1.5)                        # only measured skin accumulates; the rest is filled from it, so nothing runs away
    mid = np.median(cur[m > 0], axis=0); far = np.clip(nd.gaussian_filter(m, 20) * 8, 0, 1)[..., None]; fill = nc(cur, 20) * far + mid * (1 - far)
    near = np.clip(nd.gaussian_filter(m, 4) * 4, 0, 1)[..., None]; fill = nc(cur, 4) * near + fill * (1 - near); w2 = np.clip(nd.gaussian_filter(m, 2) * 2 - .2, 0, 1)[..., None] * m[..., None]; new = cur * w2 + fill * (1 - w2)
    Image.fromarray(((new - .4) / 1.8 * 255 + .5).astype(np.uint8)).save(out, optimize=True)
    mm = m > 0; a_, b_ = pic[mm].mean(0) ** (1 / 2.2) * 255, ren_[mm].mean(0) ** (1 / 2.2) * 255
    print("skin", os.path.basename(out), "photo", a_.astype(int).tolist(), "render", b_.astype(int).tolist(), "typical miss", round(float(np.abs(pic[mm] ** (1 / 2.2) - ren_[mm] ** (1 / 2.2)).mean() * 255), 1))


grow_ = lambda m, k: nd.binary_dilation(m, iterations=k)
brows = poly([(CX + a, y - t) for a, y, t in tr.BROW] + [(CX + a, y + t) for a, y, t in tr.BROW[::-1]]) | poly([(CX - a, y - t) for a, y, t in tr.BROW] + [(CX - a, y + t) for a, y, t in tr.BROW[::-1]])
face = poly(both([(0, 255), (80, 262), (130, 300), (150, 380), (146, 450), (128, 520), (0, 525)]))
nose_ = poly([(CX - 62, 415), (CX + 62, 415), (CX + 70, 480), (CX - 70, 480)])
skin_gain(ren, face & ~grow_(brows, 6) & ~grow_(eyes, 8) & ~grow_(lips, 3) & ~grow_(poly(both(tr.BEARD_FRONT + tr.BEARD_OUTLINE)), 2), os.path.join(HERE, "man_calib_skin.png"))
if SIDE:
    box = (150, 40, 680, 660); side = np.zeros((H, W, 3)); side[box[1]:box[3], box[0]:box[2]] = np.asarray(Image.open(SIDE).convert("RGB").resize((box[2] - box[0], box[3] - box[1]), Image.BOX), float); side = lin(side)
    b_side = poly([(a, y - t) for a, y, t in tr.BROW_SIDE] + [(a, y + t) for a, y, t in tr.BROW_SIDE[::-1]])
    area = poly([(150, 240), (300, 250), (380, 330), (440, 370), (520, 520), (470, 640), (330, 700), (330, 560), (250, 520), (200, 500), (150, 470)])
    skin_gain(side, area & ~poly([(400, 340), (520, 340), (520, 500), (400, 500)]) & ~grow_(b_side, 6) & ~grow_(poly(tr.EYE_SIDE), 8) & ~grow_(poly(tr.LIPS_SIDE), 3) & ~grow_(poly(tr.BEARD_SIDE_AREA), 2), os.path.join(HERE, "man_calib_skin_side.png"))

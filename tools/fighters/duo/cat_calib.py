"""Brings the brightness of the cat's fur to the sheet's: blurred drawing over blurred picture, front and side, kept in cat_calib.npz and used by cat_coat.py.  python3 cat_calib.py SHEET.png DIR"""
import sys, os
import numpy as np
from PIL import Image
from scipy import ndimage as nd
import cat_trace as ct, cat_coat as cc, cat_skull as cs
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cat_calib.npz"); pic = np.asarray(Image.open(sys.argv[1]).convert("RGB")); old = dict(np.load(OUT)) if os.path.exists(OUT) else {}
WINS = {"front": ct.FRONT, "side": ct.SIDE, "bside": ct.BS, "bfront": ct.BFRONT}; new = {k: old[k] for k in WINS if k in old}
for v in sys.argv[3:] or ("front", "side"):
    b = WINS[v]; full = ct.BSIDE if v == "bside" else b
    w, h = b[2] - b[0], b[3] - b[1]; want = cc.clean(pic, b, v != "front"); got = np.asarray(Image.open(sys.argv[2] + f"/look_{v}.png").convert("RGB").resize((full[2] - full[0], h), Image.BOX)).astype(float)[:, :w]; raw = pic[b[1]:b[3], b[0]:b[2]].astype(float)
    inside = lambda a: nd.binary_erosion(nd.binary_opening(~((a.max(2) > 104) & (a.max(2) - a.min(2) < 16)), iterations=2), iterations=2); ok = inside(got) & inside(raw)
    if v == "front":
        y, x = np.mgrid[b[1]:b[3], b[0]:b[2]] + .5; q = np.stack([np.abs(x - ct.CX), y], -1); eye = np.vstack([cs.smooth_line(ct.EYE_UP), cs.smooth_line(ct.EYE_LOW)[::-1]]); ok &= ~(cs.inside(eye, q) | (cs.off(np.vstack([eye, eye[:1]]), q) < 3))
        L = raw.max(2); ok &= ~nd.binary_dilation(L - nd.grey_opening(L, size=(9, 9)) > 24, iterations=2)
    else: y, x = np.mgrid[b[1]:b[3], b[0]:b[2]] + .5; ok &= (np.hypot(x - 70, y - 169.5) > 8) if v != "bfront" else (y > 205)
    s = {"front": 9.0, "side": 5.0}.get(v, 6.0); m = nd.gaussian_filter(ok.astype(float), s); bl = lambda a: np.dstack([nd.gaussian_filter(a[..., c] * ok, s) for c in range(3)]); k = bl(cc.lin(want)).mean(2, keepdims=True) / np.maximum(bl(cc.lin(got)).mean(2, keepdims=True), 1e-5); g = np.where(m[..., None] > .10, k, 0); i = nd.distance_transform_edt(m <= .10, return_distances=False, return_indices=True); g = g[tuple(i)]
    if v in ("front", "bfront"): g = np.sqrt(g * g[:, ::-1])
    g = np.clip((old[v] if v in old else 1.0) * g ** .8, .5, 6.0 if v == "front" else 3.0 if v == "side" else 8.0 if v == "bfront" else 4.0); new[v] = g.astype(np.float32); d = (np.abs(want - got).mean(2))[ok]; print("CAT colour", v, "typical miss %.1f" % np.median(d), "gain", g.min().round(2), np.median(g).round(2), g.max().round(2))
np.savez_compressed(OUT, **new)

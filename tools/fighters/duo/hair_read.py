"""What the picture says about his hair, for scalp_hair.py: which way it runs, its colour, where it is; and the see-through hair texture.
usage: hair_read.py PICTURE TEXDIR"""
import os
import sys
import numpy as np
import scipy.ndimage as nd
from PIL import Image, ImageDraw
import trace as tr

PIC, OUT = sys.argv[1:3]
im = np.asarray(Image.open(PIC).convert("RGB"), float)[:, :1500] / 255; H, W = im.shape[:2]; lum = im @ [.3, .6, .1]


def poly(pts):
    m = Image.new("L", (W * 2, H * 2), 0); ImageDraw.Draw(m).polygon([(x * 2, y * 2) for x, y in pts], fill=255); return np.asarray(m.resize((W, H), Image.BOX), float) / 255 > .5


front = poly([(tr.CX + d, y) for y, d in tr.HAIR_FRONT] + [(tr.CX - d, y) for y, d in tr.HAIR_FRONT[::-1]]) & ~poly(tr.FOREHEAD)
side = poly(tr.HAIR_SIDE + tr.HAIRLINE_SIDE[::-1])
hair = nd.binary_dilation(front | side, iterations=5) & (lum < .47) & ~((np.ptp(im, axis=2) < .035) & (lum > .33)) & ~((im[..., 0] - im[..., 2] > .24) & (lum > .36)); hair = nd.binary_opening(hair, iterations=1)

a = lum; gx, gy = nd.gaussian_filter(a, 1.1, order=(0, 1)), nd.gaussian_filter(a, 1.1, order=(1, 0)); w = nd.gaussian_filter(nd.binary_erosion(hair, iterations=2).astype(float), 1)      # only stripes inside the hair count, not its outline
xx, yy, xy = [nd.gaussian_filter(q * w, 5) for q in (gx * gx, gy * gy, gx * gy)]; t = .5 * np.arctan2(2 * xy, xx - yy) + np.pi / 2; sure = np.hypot(xx - yy, 2 * xy) / (xx + yy + 1e-7) * np.clip(nd.gaussian_filter(w, 5) * 2.5, 0, 1)

lin = im ** 2.2; m = nd.binary_erosion(hair, iterations=3).astype(float); s = np.maximum(nd.gaussian_filter(m, 1.3), 1e-4)[..., None]; col = nd.gaussian_filter(lin * m[..., None], (1.3, 1.3, 0)) / s
g_ = (col @ [.3, .6, .1])[..., None]; mid_ = np.median(lin[hair], axis=0); red = np.clip((col[..., :1] / np.maximum(col[..., 2:], 1e-4) - 3.2) / 2.5, 0, 1); col = col * (1 - red) + g_ * mid_ / (mid_ @ [.3, .6, .1]) * red      # thin hair over skin reads red: keep its lightness, take the hair's own hue
rim = np.clip(1 - (nd.distance_transform_edt(hair) - 5) / 14, 0, 1)[..., None]; rim[380:, :600] *= np.linspace(1, .35, 50).clip(.35)[np.minimum(np.arange(H - 380), 49)][:, None, None]; g_ = (col @ [.3, .6, .1])[..., None]; mg = mid_ @ [.3, .6, .1]; col = col * (1 - rim) + rim * mid_ / mg * np.minimum(g_, mg * .85)      # at the edge the picture mixes in skin or backdrop
g_ = (col @ [.3, .6, .1])[..., None]; col = .5 * col + .5 * g_ * mid_ / mg      # grey, green and pink casts out
i = nd.distance_transform_edt(m < .5, return_distances=False, return_indices=True); col = col[tuple(i)]
inner = np.clip((nd.distance_transform_edt(hair) - 3) / 24, 0, 1); inner[395:, :600] = np.maximum(inner[395:, :600], .6 * hair[395:, :600])      # the sideburn is narrow but its colour is real
np.savez(os.path.join(OUT, "hair_photo.npz"), dir=np.dstack([np.cos(t), np.sin(t)]).astype(np.float32), sure=sure.astype(np.float32), col=col.astype(np.float32), inner=inner.astype(np.float32),
         mid=np.median(lin[hair], axis=0), dark=np.percentile(lin[hair], 15, axis=0))
Image.fromarray((np.where(hair[..., None], im, im * .25 + .5) * 255).astype(np.uint8)[60:470, 140:]).save(os.path.join(OUT, "hair_mask.png"))


def cards(wide, high, cols, seed):
    """each column one lock seen flat: hairs that bend together and close to a few points; the later columns hold fewer, the last two only stray ones"""
    rng = np.random.default_rng(seed); K = 3; W_, H_ = wide * K, high * K; al = np.zeros((H_, W_)); C = np.full((H_, W_), .7); cw = W_ // cols; y = np.arange(H_)
    for c in range(cols):
        n, full = ((64, .40), (64, .40), (52, .34), (52, .34), (30, .34), (30, .34), (9, .40), (7, .40))[c]; sway = rng.normal(0, .05, 2); tips = np.sort(rng.uniform(.22, .78, 4 if n > 20 else n)); lo = rng.uniform(.66, 1.0, 9); fine = np.repeat(rng.uniform(.62, 1.22, n // 3 + 2), 3)      # hairs lie in threes and fours: light and dark side by side
        for j in rng.permutation(n):
            u_ = 2 * (j + rng.uniform(-.5, .5) + .5) / n - 1; r = .5 + .46 * np.sign(u_) * abs(u_) ** (1.45 if n > 20 else 1); tip = tips[np.argmin(np.abs(tips - r))] + rng.normal(0, .035); t0 = rng.uniform(0, .07 if n > 40 else .34 if n > 20 else .42); end = rng.uniform(.62, .995) if j % 3 else rng.uniform(.86, .995); k = np.clip((y / H_ - t0) / (end - t0), 0, 1); on = (y / H_ >= t0) & (y / H_ <= end)
            x = r + (tip - r) * k ** 1.6 * .82 + sway[0] * np.sin(np.pi * k) + sway[1] * np.sin(2 * np.pi * k) + rng.normal(0, .016) * np.sin(np.pi * k) + rng.normal(0, .010) * np.sin(2.6 * np.pi * k); x = c * cw + np.clip(x, .02, .98) * cw
            half = cw * rng.uniform(.0085, .0145) * np.minimum(1, (1.02 - k) * 2.4) ** .8; half = np.maximum(half, .8); tone = np.interp(r * 8, np.arange(9), lo) * fine[j] * rng.uniform(.86, 1.12) * (.90 + .14 * np.sin(np.pi * k))
            for o in range(-6, 8):
                p = np.floor(x).astype(int) + o; ok = on & (p > c * cw) & (p < (c + 1) * cw - 1); cov = np.clip(half + .5 - np.abs(p - x), 0, 1); ok &= cov > 0; C[y[ok], p[ok]] = C[y[ok], p[ok]] * (1 - cov[ok]) + tone[ok] * cov[ok]; al[y[ok], p[ok]] = np.maximum(al[y[ok], p[ok]], cov[ok])
    a_ = al.reshape(high, K, wide, K).mean((1, 3)); c_ = (C * al).reshape(high, K, wide, K).mean((1, 3)) / np.maximum(a_, 1e-4); i_ = nd.distance_transform_edt(a_ < .05, return_distances=False, return_indices=True)
    return np.dstack([np.repeat(c_[tuple(i_)][..., None], 3, 2), np.clip(a_ * 1.25, 0, 1)])


n_ = np.random.default_rng(3).normal(size=(256, 512)); st_ = nd.gaussian_filter(n_, (26, .8), mode="wrap"); lk_ = nd.gaussian_filter(n_[::-1], (30, 7), mode="wrap"); st_ = np.clip(.72 + .13 * st_ / st_.std() + .12 * lk_ / lk_.std(), .25, 1.1); Image.fromarray((np.repeat(np.clip(st_, 0, 1)[..., None], 3, 2) * 255).astype(np.uint8)).save(os.path.join(OUT, "hair_under.png"))      # inner layer: combed strands, tiles
tex = cards(1024, 1024, 8, 5); Image.fromarray((np.clip(tex, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, "hair.png")); print("hair texture mean", tex[..., :3][tex[..., 3] > .5].mean().round(3), "covered by column", [round(float((tex[:, q * 128:(q + 1) * 128, 3] > .34).mean()), 2) for q in range(8)])

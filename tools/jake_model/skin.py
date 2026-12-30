"""Hands and neck on the skin sheet, painted to match the face."""
import cv2, numpy as np
from kit import *
from texture import *
from paint_head import occl
import paint_head as PH, body as B, hair as HR

HL, HR_, NK = (.64, .215, .355, .35), (.64, .57, .355, .35), (.64, .925, .355, .07)


def into(uv, r, pad=.003): lo, hi = uv.min(0), uv.max(0); return (np.array(r[:2]) + pad + (uv - lo) / (hi - lo) * (np.array(r[2:]) - 2 * pad)).astype(np.float32)


def hand(bd, comp, k, target, rect):
    m = keep(bd, bd["F"][comp[bd["F"][:, 0]] == k]); m["N"] = HR.normals_split(m); m["OUV"] = m["UV"]; m = decimate(m, target); m, at = B.unwrap(m, None, 720, 4); m["UV"] = into(m["UV"], rect); print("hand: %d triangles, %d charts" % (len(m["F"]), at.chart_count)); return m


def neck_uv(m, rect):      # one band round the neck, opened at the back
    m = dict(m); m["OUV"] = m["UV"]; P = m["P"]; a = np.arctan2(P[:, 0], P[:, 2] - .02) / (2 * np.pi) + .5; F = m["F"].copy(); lap = (a[F].max(1) - a[F].min(1)) > .5; low = np.unique(F[lap][a[F[lap]] < .5]); mp = {v: len(P) + i for i, v in enumerate(low)}
    for i in np.where(lap)[0]: F[i] = [mp.get(v, v) for v in F[i]]
    for k, v in list(m.items()):
        if isinstance(v, np.ndarray) and len(v) == len(P) and k != "F": m[k] = np.concatenate([v, v[low]])
    m["S"] = {}; a = np.concatenate([a, a[low] + 1]); y = m["P"][:, 1]; m["F"] = F; m["UV"] = into(np.c_[a, -y], rect); return m


def edge_tone(P, uv, alb, r=.016):      # skin tone along the head's lower edge, without the painted outline
    c = samp(alb, uv); w = smooth(.40, .52, c.mean(1)) + 1e-3; g = np.exp(-(((P[:, None] - P[None]) ** 2).sum(-1)) / (2 * r * r)) * w[None]; return (g @ c) / g.sum(1)[:, None]


def painter(m, old_alb, around, head=None, fl=None):      # returns the paint function for one part (used by paint_head.paint's `extra`)
    med = np.median(samp(old_alb, m["OUV"]), axis=0); mean = samp(old_alb, m["OUV"]).mean(0) * .5 + med * .5; bv = Bvh(m["P"], m["F"]); bo = Bvh(*around)
    def fn(p, n, base):
        t, w, _ = bv.near(p, n, .2); bad = t < 0
        if bad.any(): t[bad], w[bad], _ = bv.near(p[bad])
        d = np.clip(samp(old_alb, bv.at(m["OUV"], t, w)) / np.maximum(mean, .05), .55, 1.35); ao = occl(bo, p, n, .03, 40); o = base * np.array([.95, .90, .865]) * (d ** .85 if head is None else 1); o = o * (1 - (1 - smooth(.15, .9, ao))[:, None] * np.array([.34, .52, .56])); v = noise(p, .0045, 3) * .5 + noise(p, .0016, 4) * .5 - .5; o *= 1 + v[:, None] * np.array([.05, .07, .07])
        if head is not None:
            tr, col = head; dd, i = tr.query(p, k=12); g_ = 1 / (dd + .004) ** 2; c = (col[i] * g_[..., None]).sum(1) / g_.sum(1)[:, None]; k = smooth(.034, .001, dd[:, 0])[:, None]; o = o * (1 - k) + c * k      # the tone of the jaw's edge, melting away down the neck
        if fl is not None:      # the throat as painted, where the scan shows it
            import head as H
            xy = H.T2i(p[:, :2]); c = H.at(fl, "c", xy); hs = cv2.cvtColor(c[None].astype(np.float32), cv2.COLOR_RGB2HSV)[0]; k = smooth(.034, .020, np.abs(fl["Tz"](H.at(fl, "z", xy)) - p[:, 2])) * smooth(.22, .50, n[:, 2]) * smooth(1.358, 1.366, xy[:, 1]) * (hs[:, 0] > 8) * (hs[:, 0] < 40) * smooth(.058, .046, np.abs(xy[:, 0] + .0013)); o = o * (1 - k[:, None]) + c * k[:, None]
            k = HR.stubble(np.c_[xy, (p[:, 2] - fl["Tz"](0.)) / H.S])[:, None]; o = o * (1 - k) + np.array([.255, .138, .075]) * (.8 + .4 * noise(p * [6, 1, 3], .006, 7))[:, None] * k
        return np.clip(o, 0, 1), np.full(len(p), .58)
    return fn

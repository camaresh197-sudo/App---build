"""Texture helpers for build_jake.py."""
import cv2, numpy as np


def load(p): return cv2.imread(p)[..., ::-1].astype(np.float32) / 255


def save(p, a, q=92):
    a = (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8); a = a[..., ::-1] if a.ndim == 3 else a
    cv2.imwrite(p, a, [cv2.IMWRITE_JPEG_QUALITY, q] if p.endswith("jpg") else [cv2.IMWRITE_PNG_COMPRESSION, 9])


def samp(t, uv):      # bilinear lookup, any shape of uv
    H, W = t.shape[:2]; q = uv.reshape(-1, 2); n = len(q); r = -(-n // 4096); z = np.zeros((r * 4096, 2), np.float32); z[:n] = q; z %= 1; z = z.reshape(r, 4096, 2); o = []
    for i in range(0, r, 16000): o.append(cv2.remap(t, z[i:i + 16000, :, 0] * W - .5, z[i:i + 16000, :, 1] * H - .5, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE))
    o = np.concatenate(o); return o.reshape(r * 4096, -1)[:n].reshape(uv.shape[:-1] + ((t.shape[2],) if t.ndim == 3 else ()))


def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def bleed(img, ok, n=24):      # grow the painted texels outward so no seam shows the gaps
    img = img.copy(); ok = ok.copy(); k = np.ones((3, 3), np.float32)
    for _ in range(n):
        w = cv2.filter2D(ok.astype(np.float32), -1, k); s = cv2.filter2D(np.where(ok[..., None] if img.ndim == 3 else ok, img, 0).astype(np.float32), -1, k); g = (w > 0) & ~ok
        if not g.any(): break
        img[g] = s[g] / (w[g][:, None] if img.ndim == 3 else w[g]); ok |= g
    return img


def fill(img, ok, it=9):      # smooth fill of the holes from what is around them (pyramid)
    if it == 0 or min(img.shape[:2]) < 4: 
        m = img[ok].mean(0) if ok.any() else 0; o = img.copy(); o[~ok] = m; return o
    h, w = img.shape[:2]; a = ok.astype(np.float32); s = cv2.resize(np.where(ok[..., None], img, 0).astype(np.float32), (max(w // 2, 1), max(h // 2, 1)), interpolation=cv2.INTER_AREA); c = cv2.resize(a, (max(w // 2, 1), max(h // 2, 1)), interpolation=cv2.INTER_AREA)
    lo = fill(np.where(c[..., None] > 1e-3, s / np.maximum(c, 1e-3)[..., None], 0), c > 1e-3, it - 1); up = cv2.GaussianBlur(cv2.resize(lo, (w, h), interpolation=cv2.INTER_LINEAR), (0, 0), 1.0); o = img.copy(); o[~ok] = up[~ok]; return o


def noise(p, scale, seed=0):      # value noise on 3D points
    q = p / scale + seed * 17.3; i = np.floor(q).astype(np.int64); f = q - i; f = f * f * (3 - 2 * f); o = np.zeros(len(p), np.float32)
    for c in range(8):
        d = np.array([c & 1, c >> 1 & 1, c >> 2 & 1]); k = i + d; h = (k[:, 0] * 73856093 ^ k[:, 1] * 19349663 ^ k[:, 2] * 83492791 ^ seed * 2654435) & 0x7fffffff; h = ((h * 1103515245 + 12345) >> 8 & 0xffff) / 65535.; o += h * np.prod(np.where(d, f, 1 - f), axis=1)
    return o

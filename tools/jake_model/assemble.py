"""Last step: the head cut to size with its face shapes, hair on its bones, relief for the skin, everything into one file."""
import numpy as np, cv2
from kit import *
from texture import smooth, bleed
import paint_body as PB, hair as HR, glb


def zip_up(h, s, uv="uv2"):
    """points that sat loose on a longer edge are built into the triangle beside it, so there is nothing left to crack open"""
    w, _, j, _ = s; n0 = len(w); F = [tuple(x) for x in h["F"]]; ww = list(w) + [-1] * (len(h["P"]) - n0); by = {}
    def add(k, sign=1):
        f = F[k]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            e = tuple(sorted((ww[f[a]], ww[f[b]]))); by.setdefault(e, set()); (by[e].add if sign > 0 else by[e].discard)(k)
    for k, f in enumerate(F):
        if max(f) < n0: add(k)
    at = {}
    for i, v in enumerate(w): at.setdefault(v, []).append(i)
    U = h[uv]; new = []; todo = [tuple(x) for x in j]; made = 0
    for _ in range(6):
        left = []
        for v, a, b in todo:
            k = [k for k in by.get(tuple(sorted((a, b))), ())]
            if len(k) != 1: left.append((v, a, b)); continue
            k = k[0]; f = F[k]; t = next(t for t in range(3) if {ww[f[t]], ww[f[(t + 1) % 3]]} == {a, b}); p, q, r = f[t], f[(t + 1) % 3], f[(t + 2) % 3]; src = lambda i: i if i < n0 else None; want = .5 * (np.asarray(U[p] if p < len(U) else new[p - len(U)][2]) + np.asarray(U[q] if q < len(U) else new[q - len(U)][2])); c = min(at[v], key=lambda i: np.abs(U[i] - want).sum())
            if np.abs(U[c] - want).sum() > .003: new.append((c, None, want)); c = len(U) + len(new) - 1; ww.append(v); made += 1
            add(k, -1); F[k] = (p, c, r); add(k); F.append((c, q, r)); add(len(F) - 1)
        todo = left
        if not left: break
    src = np.array([c for c, _, _ in new], int); m = dict(h, F=np.array(F, np.int32)); n = len(h["P"])
    if len(src):
        for k, x in h.items():
            if isinstance(x, np.ndarray) and len(x) == n and k != "F": m[k] = np.r_[x, x[src]]
        m["S"] = {k: np.r_[x, x[src]] for k, x in h["S"].items()}; m[uv][n:] = np.array([u for _, _, u in new])
    print("loose points built in %d, left %d, new corners %d" % (len(j) - len(todo), len(todo), made)); return m, np.r_[np.arange(n), src]


def bend(P, F, S, w, n):      # how sharply any face shape bends the skin around each point (mm)
    import body
    A, d = body.graph(w[F], n); fst = np.zeros(n, int); fst[w[::-1]] = np.arange(len(w))[::-1]; out = np.zeros(n)
    for x in S.values(): q = x[fst]; out = np.maximum(out, np.linalg.norm(q - (A @ q) / np.maximum(d, 1)[:, None], axis=1))
    return 1000 * out[w]


def cut_head(h, comp, target, ec=None):
    w, n = weld(h["P"]); k = bend(h["P"], h["F"], h["S"], w, n); imp = 1 + 4.5 * np.minimum(k, 2.2); y, z = h["P"][:, 1], h["P"][:, 2]; imp *= np.where(np.isin(comp, (3, 4)), 9, np.where(np.isin(comp, (2, 6)), 2.2, np.where(comp == 5, .8, 1.))); face = (comp == 0) & (z > .05) & (y > 1.57) & (y < 1.74); imp[face] *= 1.5; ear = (comp == 0) & (np.abs(h["P"][:, 0]) > .082) & (z < .08); imp[ear] *= 1.35; imp[np.unique(h["F"][np.isin(h["F"], h["hem"]).any(1)])] *= 3
    if ec:      # lids keep nearly every point: they have to slide over the eyeball
        b = np.maximum(*[np.linalg.norm(h["S"][q], axis=1) for q in ("blink_L", "blink_R")]); imp[(comp == 0) & (b > .0008)] = 40; r = np.minimum(*[np.linalg.norm(h["P"] - ec[q], axis=1) for q in ec]); imp[(comp == 0) & (r < .024) & (z > .12)] *= 3
    m = {a: v for a, v in h.items() if a not in ("hem", "mat")}; m["comp"] = comp; m = mend(decimate(m, target, imp)); print("head %d -> %d triangles, %d corners" % (len(h["F"]), len(m["F"]), len(m["P"]))); return m


def meet(hd, neck):      # the light runs on from the head into the neck: the lowest strip of the head takes the neck's own directions
    t, w, d = Bvh(neck["P"], neck["F"]).near(hd["P"]); n = Bvh(neck["P"], neck["F"]).at(neck["N"], t, w); k = (smooth(.012, .003, d) * (hd["comp"] == 0) * (hd["P"][:, 1] < 1.60) * ((n * hd["N"]).sum(1) > .2))[:, None]; m = hd["N"] * (1 - k) + n * k; hd["N"] = (m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)).astype(np.float32); return hd


def shape_normals(m):      # how the light on the skin turns with every face shape (points that share a place at rest stay one)
    w, n = weld(m["P"]); f = m["F"]; m["SN"] = {}
    def nor(P):
        P = P.astype(np.float64); q = np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]]); o = np.zeros((n, 3))
        for k in range(3): np.add.at(o, w[f[:, k]], q)
        return (o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-20))[w]
    N0 = nor(m["P"]); near = np.zeros(n)
    for k, x in m["S"].items():
        near[:] = 0; np.maximum.at(near, w[f.ravel()], np.repeat(np.linalg.norm(x, axis=1)[f].max(1), 3)); m["SN"][k] = ((nor(m["P"] + x) - N0) * smooth(.0003, .0012, near)[w][:, None]).astype(np.float32)
    return m


def mouth_bones(m, names):      # the face shapes already open the mouth: the jaw bone would push teeth and tongue through the chin a second time
    k = np.isin(m["comp"], (3, 5)); m["W"][k] = 0; m["W"][k, names.index("head")] = 1


def hair_weights(hr, names):      # the quiff swings on its own bone, the rest is fixed to the head
    P = hr["P"]; W = np.zeros((len(P), len(names)), np.float32); f = smooth(.105, .185, P[:, 2]) * smooth(1.690, 1.790, P[:, 1]) * smooth(.012, .045, hr["off"]) * .85; W[:, names.index("hair_front")] = f; W[:, names.index("head")] = 1 - f; return W


def relief(alb, r, ok, k=2.2):      # fine strokes of the paint as light relief; r: roughness
    g = alb.mean(2); lum = cv2.GaussianBlur(g, (0, 0), 1.3) - cv2.GaussianBlur(g, (0, 0), 6); lum = np.clip(lum, -.12, .12); lum[~cv2.erode(ok.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)] = 0; x, y = cv2.Sobel(lum, cv2.CV_32F, 1, 0, scale=.25), cv2.Sobel(lum, cv2.CV_32F, 0, 1, scale=.25); n = np.dstack([-np.clip(x * k, -.3, .3), np.clip(y * k, -.3, .3), np.ones_like(x)]); return n / np.linalg.norm(n, axis=2, keepdims=True) * .5 + .5


def coat_mask(lo, SZ=1024):      # white = not jacket: left alone by tools/jake_fight/dye.py
    ok, g, _ = PB.texels(lo, SZ); m = np.ones((SZ, SZ), np.float32); m[ok] = 1 - ((g((lo["mat"] == 0)[:, None].astype(np.float32))[:, 0] > .5) & (g(lo["back"][:, None])[:, 0] < .5)); b = ok.copy(); return bleed(m[..., None].repeat(3, 2), b, 8)[..., 0]


def small(im, n): return cv2.resize(im, (n, n), interpolation=cv2.INTER_AREA)

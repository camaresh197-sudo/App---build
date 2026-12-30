"""The cat's bare head under the fur, fitted to the traced lines.  python3 cat_skull.py OUT.npz
Rounded shapes melted together, the middle line moved onto the traced profile, eyes opened along the traced lids, nose, nostrils and mouth line cut in; the ears are their own two-sided sheets."""
import sys
import numpy as np
from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import cat_trace as ct
H = .00085; HALF = 78; LO, HI = np.array([-HALF * H, -.226, .213]), np.array([HALF * H, .000, .402])
EYE = np.array([.0249, float(ct.sy(ct.EYE_SIDE_FRONT)) + .0126, float(ct.fz(ct.EYE_MID[1]))]); EYE_R = .0126
S_ = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


from cat_frame import smin, bar, trunk
def ball(P, c, r): q = (P - np.array(c)) / np.array(r); n = np.linalg.norm(q, axis=-1); return (n - 1) * n / np.maximum(np.linalg.norm(q / np.array(r), axis=-1), 1e-6)


def skull(P):
    """signed distance of the head without ears; P holds the left half (x >= 0) mirrored"""
    D = ball(P, (0, -.140, .3475), (.0480, .052, .0405))                                  # braincase
    D = smin(D, ball(P, (.0235, -.1420, .3680), (.0170, .0200, .0185)), .014)             # flat top between the ears
    D = smin(D, ball(P, (0, -.171, .3500), (.0330, .0290, .0290)), .014)                  # forehead
    D = smin(D, ball(P, (.0340, -.1290, .3560), (.0205, .0220, .0190)), .024)             # the mound each ear stands on
    D = smin(D, bar(P, (0, -.182, .3420), (0, -.2015, .3235), .0145, .0098), .012)        # bridge of the nose
    D = smin(D, ball(P, (.0325, -.1640, .3230), (.0195, .0255, .0195)), .026)             # cheekbone
    D = smin(D, ball(P, (.0155, -.1935, .3078), (.0185, .0135, .0125)), .013)             # whisker pads
    D = smin(D, ball(P, (0, -.1895, .2935), (.0155, .0125, .0100)), .005)                 # chin
    D = smin(D, ball(P, (0, -.2070, .3180), (.0112, .0082, .0070)), .005)                 # the ball of the nose
    D = smin(D, bar(P, (.0080, -.186, .2960), (.0240, -.150, .3040), .0120, .0190), .012)  # jaw
    D = smin(D, bar(P, (.0140, -.1885, .3560), (.0360, -.1690, .3575), .0060, .0050), .016)      # brow
    D = smin(D, bar(P, (0, -.128, .337), (0, -.086, .274), .0450, .0485), .022)           # neck: the coat on it is as deep as in the side view, so it stands well inside that outline
    D = smin(D, bar(P, (0, -.082, .262), (0, .030, .250), .0480, .0500), .030)            # withers
    D = smin(D, bar(P, (0, -.119, .290), (0, -.103, .215), .0395, .0430), .022)           # throat and chest
    D = smin(D, ball(P, (.0300, -.1230, .3060), (.0275, .0270, .0370)), .016)             # the ruff's own bulk behind the jaw
    D = smin(D, ball(P, (.0180, -.1130, .2560), (.0390, .0450, .0420)), .020)
    w = (P[..., 1] > -.170) & (P[..., 2] < .345); D[w] = smin(D[w], trunk(P[w]), .022); return D                                                       # the rest of her


def inside(poly, q):
    x, y = q[..., 0], q[..., 1]; r = np.zeros(x.shape, bool); p = np.array(poly, float)
    for a, b in zip(p, np.roll(p, -1, 0)): r ^= ((a[1] > y) != (b[1] > y)) & (x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
    return r


def off(line, q):
    """distance of picture points from a polyline"""
    p = np.array(line, float); best = np.full(q.shape[:-1], 1e9)
    for a, b in zip(p[:-1], p[1:]): t = np.clip(((q - a) @ (b - a)) / max((b - a) @ (b - a), 1e-9), 0, 1); best = np.minimum(best, np.linalg.norm(q - a - t[..., None] * (b - a), axis=-1))
    return best


def smooth_line(p, n=60):
    p = np.array(p, float); t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; t /= t[-1]
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator(t, p)(np.linspace(0, 1, n))


def build():
    n = np.ceil((HI - LO) / H).astype(int); n[0] = HALF + 1; LO_ = LO * [0, 1, 1]; ax = [LO_[i] + H * np.arange(n[i]) for i in range(3)]; P = np.stack(np.meshgrid(*ax, indexing="ij"), -1); M = P      # her left half; the other is its mirror image
    # middle line onto the traced profile: where the surface is pushed, the sampling point is pulled the other way
    tp = np.array(ct.PROFILE); y, z = ct.sy(tp[:, 0]), ct.sz(tp[:, 1]); t = np.gradient(np.stack([y, z], 1), axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); out = np.stack([-t[:, 1], t[:, 0]], 1); out *= np.where((out * (np.stack([y, z], 1) - [-.150, .335])).sum(1) < 0, -1, 1)[:, None]; goal = np.stack([y, z], 1) - out * tp[:, 2:3]
    mid = lambda q: np.stack([np.zeros(len(q)), q[:, 0], q[:, 1]], 1); shift = np.zeros_like(goal); sig = .0085

    def warp(Q):
        g = np.exp(-((Q[..., None, 1:] - goal) ** 2).sum(-1) / (2 * sig ** 2)); w = g / np.maximum(g.sum(-1, keepdims=True), .55); return Q - np.concatenate([np.zeros(Q.shape[:-1] + (1,)), (w @ shift)], -1) * np.exp(-(Q[..., :1] / .017) ** 2)

    for _ in range(14): shift = shift + out * skull(warp(mid(goal)))[:, None] * .8
    print("CAT profile: left over", (np.abs(skull(warp(mid(goal)))) * 1000).round(2).max(), "mm, moved up to", (np.linalg.norm(shift, axis=1) * 1000).max().round(1), "mm")
    D = np.empty(tuple(n), np.float32)
    from concurrent.futures import ThreadPoolExecutor

    def part(i): D[i:i + 6] = skull(warp(P[i:i + 6]))
    with ThreadPoolExecutor(4) as ex: list(ex.map(part, range(0, n[0], 6)))
    q = ct.front_px(M); q = np.stack([q[..., 0] - ct.CX, q[..., 1]], -1); fore = S_(-.150, -.165, P[..., 1])
    # eyes: the hollow for the ball, then the almond opening. Towards the nose the opening is read straight from the front, towards the temple it wraps round the ball
    v = M - EYE; e = np.linalg.norm(v, axis=-1); D = smin(D, (e - EYE_R - .0022).astype(np.float32), .008); D = np.maximum(D, EYE_R + .0003 - e)
    eye = np.vstack([smooth_line(ct.EYE_UP), smooth_line(ct.EYE_LOW)[::-1]]); near = e < .050; vn, en = v[near], np.maximum(e[near], 1e-5); k = 1 + S_(0, .006, vn[:, 0]) * (EYE_R / np.maximum(en, EYE_R) - 1); w = ct.front_px(EYE + vn * np.stack([k, np.ones_like(k), k], 1)) - [ct.CX, 0]
    in_ = inside(eye, w) & (vn[:, 1] < .0005); flat = off(np.vstack([eye, eye[:1]]), w) * ct.PX + np.maximum(vn[:, 1], 0) * 1.5
    ring = np.stack([ct.fx(eye[:, 0]) - EYE[0], np.zeros(len(eye)), ct.fz(eye[:, 1]) - EYE[2]], 1); ring[:, 1] = -np.sqrt(np.maximum(EYE_R ** 2 - (ring ** 2).sum(1), 0)); ring /= np.linalg.norm(ring, axis=1, keepdims=True)
    from scipy.spatial import cKDTree
    arc = 2 * np.arcsin(np.clip(cKDTree(ring).query(vn / en[:, None], workers=-1)[0] / 2, 0, 1)) * EYE_R; t = S_(-.006, .006, vn[:, 0]); far = np.where(in_, 0, flat * (1 - t) + arc * t); rim = np.where(in_, flat, -far)
    let = EYE_R + .0015 + (1.15 + .5 * (1 - t)) * far + (260 - 80 * (1 - t)) * far ** 2 + .06 * S_(.034, .046, en); Dn = D[near]; Dn = -smin(-Dn, let - en, .003); D[near] = np.maximum(Dn, np.minimum(rim, .004))
    for c, r in shell(): D = -smin(-D, ball(P, c, (r, r, r)), .005)                        # the hollow the ear opens from
    # nose leather a little proud, nostrils, the groove under it and the mouth line
    d0 = D.copy(); f = P[..., 1] < -.170; ns = np.full(D.shape, 9.0, np.float32); nose = smooth_line(ct.NOSE); ns[f] = off(nose, q[f]) * np.where(inside(np.vstack([nose, [[0, 217.5]]]), q[f]), -1, 1); D = D - .0009 * (S_(1.0, -2.0, ns) * (P[..., 1] < -.195)).astype(np.float32)
    ho = np.array(ct.NOSTRIL, float); hd = np.full(D.shape, 9.0, np.float32); g = P[..., 1] < -.200; hd[g] = off(np.vstack([ho, ho[:1]]), q[g]) * np.where(inside(ho, q[g]), -1, 1); D = D + .0034 * (S_(1.0, -1.6, hd)).astype(np.float32)
    mo = np.full(D.shape, 99.0, np.float32); mo[f] = off(smooth_line(ct.MOUTH), q[f]); D = D + ((.0017 * np.exp(-(mo / 1.4) ** 2) + .0006 * np.exp(-(mo / 4.0) ** 2)) * (1 - .8 * S_(14, 26, q[..., 0]))).astype(np.float32) * (d0 > -.006)
    from skimage.measure import marching_cubes
    V, F, _, _ = marching_cubes(np.concatenate([D[:0:-1], D]), 0, spacing=(H,) * 3); V = V + LO; E = np.vstack([F[:, [0, 1]], F[:, [1, 2]]]); lab = connected_components(coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), (len(V),) * 2))[1]; big = np.bincount(lab).argmax(); F = F[lab[F[:, 0]] == big]; u, i = np.unique(F, return_inverse=True); V, F = V[u], i.reshape(-1, 3)
    F = F[:, ::-1] if np.einsum("ij,ij->i", np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), V[F].mean(1) - [0, -.14, .335]).mean() < 0 else F
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); A = coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), (len(V),) * 2).tocsr(); dg = np.asarray(A.sum(1));
    for k in (.5, -.52, .5, -.52): V = V + k * (A @ V / dg - V)      # takes the stair steps of the grid out without shrinking
    # the soft parts once more, so that no crease is left round the eye hollows; nose, mouth and lids keep their edges
    q = ct.front_px(V * np.where(V[:, :1] < 0, -1, 1) ** np.array([1, 0, 0])) - [ct.CX, 0]; q[:, 0] = np.abs(q[:, 0]); w = S_(1.5, 7, off(np.vstack([eye, eye[:1]]), q)) * ~(inside(eye, q) & (V[:, 1] < EYE[1])) * np.where(V[:, 1] < -.180, S_(6, 13, np.minimum(off(smooth_line(ct.MOUTH), q), off(nose, q))), 1); w = np.clip(w, 0, 1)[:, None]
    for _ in range(170): V = V + .6 * w * (A @ V / dg - V)
    return V, F


BACK = np.array([-.86, .51, 0.0])


def ear(n=26, m=22, low=6):
    """one ear (her left) as a cupped sheet: rows from the bottom of the hollow to the tip, inner edge to outer edge; the inside faces forward and out. Returns front and back surface points"""
    a, b = smooth_line(ct.EAR_IN, n), smooth_line(ct.EAR_OUT, n); ya, yb = np.interp(a[:, 1], [69, 79, 107], [float(ct.sy(91.5)), float(ct.sy(88)), float(ct.sy(86.5))]), np.interp(b[:, 1], [69, 79, 95, 152], [float(ct.sy(92.5)), float(ct.sy(97.5)), float(ct.sy(102)), float(ct.sy(107))])
    A, B = np.stack([ct.fx(a[:, 0]), ya, ct.fz(a[:, 1])], 1), np.stack([ct.fx(b[:, 0]), yb, ct.fz(b[:, 1])], 1); u = np.linspace(0, 1, m); s = np.linspace(0, 1, n)
    G = A[:, None] * (1 - u)[None, :, None] + B[:, None] * u[None, :, None]; w = B - A; wide = np.linalg.norm(w, axis=1); arch = np.sin(np.pi * u)      # the middle is hollowed backwards and in, deepest low down
    cup = (.40 * wide * (1 - .35 * s))[:, None] * (arch ** .85)[None]; G = G + cup[..., None] * BACK
    k = np.arange(low, 0, -1) / low; drop = G[0] + (arch ** .7)[:, None] * np.array([.006, -.006, -.0135]); lower = [G[0] * (1 - q) + drop * q + np.array([0, 0, -.0035]) * q ** 2 for q in k]; G = np.concatenate([np.array(lower), G]); s = np.r_[np.zeros(low), s]      # below the slanting base line the opening bulges down towards the cheek
    t = (.0011 * arch ** .5)[None, :, None]; return G - BACK * t * .5, G + BACK * t * (1 + 1.2 * (1 - s))[:, None, None]


def shell():
    """balls that clear the skull out of the ear's opening: they roll over the sheet's hollow side and shrink towards its border"""
    G = ear()[0]; e = np.concatenate([G[0], G[:, 0], G[:, -1]]); out = []
    for r in (1, 3, 5, 7, 10, 13):
        for c in range(3, 20, 3): rad = min(.0115, np.linalg.norm(e - G[r, c], axis=1).min() + .0015); out.append((G[r, c] - BACK * (rad - .0022), rad))
    return out


if __name__ == "__main__":
    V, F = build(); a, b = ear(); print("CAT head", len(V), "points", len(F), "triangles; min", V.min(0).round(4), "max", V.max(0).round(4), "eye", EYE.round(4)); np.savez(sys.argv[1], V=V.astype(np.float32), F=F.astype(np.int32), ear_in=a, ear_back=b, eye=EYE, eye_r=EYE_R)

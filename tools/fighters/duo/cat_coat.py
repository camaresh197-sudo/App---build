"""The cat's coat, eyes, ears and whiskers, coloured from her sheet.  python3 cat_coat.py SHEET.png SKULL.npz OUTDIR
The drawing is cleaned of its arrows and whiskers, laid on the head from the front and the side, and every tuft takes the colour it has there. Fur runs away from the nose, as the arrows on the sheet show, and hangs once it is long."""
import sys, os
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree
import cat_trace as ct, cat_skull as cs, cat_body as cb, cat_frame as cf
S_ = cs.S_; unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9); lin = lambda c: np.where(np.asarray(c, float) <= .04045 * 255, np.asarray(c, float) / 255 / 12.92, ((np.asarray(c, float) / 255 + .055) / 1.055) ** 2.4)
NOSE_TIP = np.array([0, -.2150, .3185]); EARG = cs.ear(40, 40)[0]; EARS = cKDTree(EARG.reshape(-1, 3)); EDGE = np.zeros(EARG.shape[:2], bool); EDGE[0] = EDGE[:, :2] = EDGE[:, -2:] = True


def in_ear(P):
    """true where a skull point (left half) lies on the ear's hollow side, hidden behind or inside the opening"""
    d, i = EARS.query(P); return (d < .0016) | ((d < .016) & ~EDGE.reshape(-1)[i] & (((P - EARG.reshape(-1, 3)[i]) @ cs.BACK) < .0015))


def clean(pic, box, lines=True):
    """the window without background, arrows or whiskers; every pixel outside the cat takes the nearest colour inside"""
    x0, y0, x1, y1 = box; a = pic[y0:y1, x0:x1].astype(float); L = a.max(2); sat = L - a.min(2); bg = nd.binary_opening((L > 104) & (sat < 16), iterations=2); lab, n = nd.label(bg); keep = np.unique(np.r_[lab[0], lab[:, 0], lab[:, -1]]); bg = nd.binary_dilation(np.isin(lab, keep[keep > 0]), iterations=4)
    bad = bg.copy()
    if lines: bad |= nd.binary_dilation(L - nd.grey_opening(L, size=(9, 9)) > 11, iterations=1)
    i = nd.distance_transform_edt(bad, return_distances=False, return_indices=True); f = a[tuple(i)]; soft = np.dstack([nd.gaussian_filter(f[..., c], 2.0) for c in range(3)]); w = nd.gaussian_filter(bad.astype(float), 1.0)[..., None]; return f * (1 - w) + soft * w


def look(img, box, q):
    return np.stack([nd.map_coordinates(img[..., c], [np.clip(q[:, 1] - box[1] - .5, 0, img.shape[0] - 1), np.clip(q[:, 0] - box[0] - .5, 0, img.shape[1] - 1)], order=1) for c in range(img.shape[2])], 1)


def front_share(P, n):
    """how much of the front picture counts at a point, the rest is the side one: none below its lower edge, less on the cheek ruff's flank, which the side view draws dark"""
    flank = S_(.034, .050, np.abs(P[:, 0])) * S_(.325, .305, P[:, 2]); return ((S_(-.30, .35, -n[:, 1]) * (1 - flank) + S_(-.28, .37, -n[:, 1]) * flank) * S_(.250, .272, P[:, 2]))[:, None]


def fields(P, n):
    """flow, length, lift of the coat at surface points, and how much of it is the long soft coat"""
    x, y, z = P.T; ax = np.abs(x); r = np.linalg.norm((P - NOSE_TIP) * [1, .8, 1], axis=1); nz = n[:, 2]
    L = np.interp(r, [0, .012, .022, .034, .048, .062, .078, .100, .130], [.0016, .0040, .0066, .0088, .0125, .0220, .0350, .0400, .0400]); L = np.where(z > .3185, L * (1 - .50 * S_(.013, .008, ax) * S_(.345, .335, z)), L)
    top = S_(.350, .372, z) * S_(.052, .036, ax) * S_(-.100, -.118, y); L = L * (1 - .40 * top); eye = np.linalg.norm(np.c_[ax, y, z] - cs.EYE, axis=1); L = np.minimum(L, .0022 + .55 * np.maximum(eye - cs.EYE_R - .002, 0)); L = np.minimum(L, .0034 + 1.0 * np.maximum(EARS.query(np.c_[ax, y, z])[0] - .003, 0) + .05 * S_(-.118, -.106, y) + .05 * S_(.036, .028, ax))
    chin = S_(.3065, .3010, z) * S_(-.176, -.184, y) * S_(.284, .290, z); L = L * (1 - chin) + np.minimum(L, .0042) * chin; throat = S_(.292, .276, z) * S_(-.196, -.178, y); L = np.maximum(L, .030 * throat); L = L * (1 - .38 * S_(.330, .352, z) * S_(.036, .050, ax) * S_(-.105, -.125, y))
    long = S_(.046, .074, r) * (1 - .8 * top); neck = np.maximum(S_(-.128, -.102, y) * S_(.372, .350, z), S_(-.158, -.125, y) * S_(.318, .298, z)); nape = S_(.05, .45, nz) * S_(-.135, -.110, y); chest = S_(.300, .282, z) * S_(.2, .6, -n[:, 1])
    D = P - NOSE_TIP; D = unit(D - n * (D * n).sum(1, keepdims=True)); hang = long[:, None]; side = np.sign(x) * S_(.012, .05, ax)
    fall = np.stack([(.18 + .16 * S_(.300, .325, z)) * side, .10 + 0 * x, -1.0 + 0 * x], 1); fall = fall * (1 - neck[:, None]) + np.stack([.10 * side, -.90 + 0 * x, -1.0 + 0 * x], 1) * neck[:, None]; fall = fall * (1 - nape[:, None]) + np.stack([.25 * side, .95 + 0 * x, -.55 + 0 * x], 1) * nape[:, None]      # the neck's coat sweeps forward and down, along the nape it runs back
    D = D * (1 - .75 * neck * long)[:, None] + fall * 1.05 * hang; D = unit(D - n * (D * n).sum(1, keepdims=True)); ruff = frame(P); L = np.maximum(L, .0285 * ruff); long = np.maximum(long * S_(.009, .018, L), ruff)      # the ruff starts right behind the cheek and frames the face
    lift = .12 + (.30 + .16 * S_(.45, .85, np.abs(n[:, 0])) * S_(.290, .320, z) + .30 * chest) * long
    fl = ruff * S_(-.095, -.110, y); D = unit(D * (1 - .75 * fl)[:, None] + unit(np.stack([.15 * np.sign(x), .55 + 0 * x, -.62 + 0 * x], 1)) * (.75 * fl)[:, None]); D = unit(D - n * (D * n).sum(1, keepdims=True)); return D, L, lift * (1 - fl) + .66 * fl, long      # one direction for the ruff beside her face: where forward and backward hair met, stray locks stood out


def tufts(P, n, D, L, lift, wide, col, rng, cols, seg=3, sag=.22, taper=.30, grade=(1, 1), up=1):
    """curved strips with their roots just under the skin; grade = brightness at root and tip"""
    m = len(P); t = np.linspace(0, 1, seg + 1); s = unit(np.cross(D, n)); start = n * (np.where(L < .012, .0003, -.0004) if up else np.full(m, -.0007))[:, None]; T = t[None, :, None]
    c = P[:, None] + start[:, None] + (n * .0003)[:, None] * T + (D * L[:, None])[:, None] * (T - .10 * T ** 2) + (n * (L * lift)[:, None])[:, None] * (1.5 * T - .75 * T ** 2) + np.array([0, 0, -1.0]) * (sag * L * np.minimum(L / .025, 1))[:, None, None] * T ** 2
    h = s[:, None] * (wide * .5)[:, None, None] * (1 - taper * T); V = np.stack([c - h, c + h], 2).reshape(-1, 3); u = cols[:, None, None] + np.array([0, 1.0]); U = np.stack([np.broadcast_to(u, (m, seg + 1, 2)) / 8, np.broadcast_to(1 - t[None, :, None], (m, seg + 1, 2))], -1).reshape(-1, 2)
    b = (np.arange(m) * 2 * (seg + 1))[:, None] + 2 * np.arange(seg)[None]; F = np.stack([b, b + 1, b + 3, b + 2], -1).reshape(-1, 4); k = 2 * (seg + 1); g = np.repeat(np.interp(t, [0, 1], grade), 2)
    return V, F, U, np.repeat(col, k, 0) * np.tile(g, m)[:, None], np.repeat(unit(n + D * .12), k, 0)


def even(P, r, rng):
    """picks points that keep their own distance r from each other"""
    keep, cell, g = [], {}, .008
    for i in rng.permutation(len(P)):
        k = tuple((P[i] // g).astype(int)); near = [j for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) for j in cell.get((k[0] + a, k[1] + b, k[2] + c), ())]
        if not near or (np.linalg.norm(P[near] - P[i], axis=1) > r[i]).all(): keep.append(i); cell.setdefault(k, []).append(i)
    return np.array(keep)


def iris(N=512):
    """the eye as drawn: gold, paler towards the bottom, brown at the rim, a pointed slit; the picture covers the front of the ball, her left eye"""
    y, x = np.mgrid[0:N, 0:N]; x, y = (x + .5) / N * 2 - 1, 1 - (y + .5) / N * 2; r = np.hypot(x, y); a = np.arctan2(y, x); rng = np.random.default_rng(5); k = np.zeros((N, N))
    for f, w in ((23, .5), (41, .35), (67, .3), (97, .25)): k += w * np.sin(a * f + rng.uniform(0, 6) + 2.0 * np.sin(r * 5 + rng.uniform(0, 6)))
    low = S_(.45, -.55, y)[..., None]; c = np.array([200, 154, 64]) * (1 - low) + np.array([236, 200, 106]) * low; c = c * (1 + .028 * k * S_(.15, .5, r))[..., None]; edge = S_(.48, .92, r)[..., None]; c = c * (1 - edge) + np.array([122, 82, 26]) * edge; ring = S_(.90, .985, r)[..., None]; c = c * (1 - ring) + np.array([22, 15, 10]) * ring
    hw, hh = ct.PUPIL_HALF[0] * ct.PX / cs.EYE_R, ct.PUPIL_HALF[1] * ct.PX / cs.EYE_R; q = np.abs(x) / (hw * np.maximum(1 - np.clip(np.abs(y) / hh, 0, 1) ** 2.2, 1e-3)); d = np.where(np.abs(y) < hh, (q - 1) * hw * np.maximum(1 - np.clip(np.abs(y) / hh, 0, 1) ** 2.2, .06), np.hypot(x, np.abs(y) - hh)); halo = np.exp(-(np.maximum(d, 0) / .05) ** 2)[..., None]; c = c * (1 - .22 * halo) * (1 - .50 * S_(.12, .66, y))[..., None]; p = S_(.010, -.010, d)[..., None]; return np.clip(c * (1 - p) + np.array([9, 8, 8]) * p, 0, 255).astype(np.uint8)


def locks(wide=2048, high=1024, seed=41):
    """eight strips of coat seen flat, root at the top. 0-3 soft: very many fine hairs that hardly close and end at all lengths; 4-5 a lock that closes to a few points; 6 velvet for the short fur of the face; 7 loose hairs only"""
    rng = np.random.default_rng(seed); al = np.zeros((high, wide)); C = np.full((high, wide), .8); cw = wide // 8; yy = np.arange(high); y = yy / high
    for c in range(8):
        n, pull, k_ = ((150, .34, 6), (150, .34, 6), (140, .42, 5), (140, .42, 5), (110, .78, 3), (110, .78, 3), (64, .12, 12), (22, .30, 10))[c]; tips = np.sort(rng.uniform(.12, .88, k_)); sway = rng.normal(0, .045, 2); lo = np.interp(np.linspace(0, 8, 10), np.arange(9), rng.uniform(.80, 1.10, 9))
        for i in rng.permutation(n):
            q = 2 * i / (n - 1) - 1; r = .5 + .45 * np.sign(q) * abs(q) ** 1.15; tip = tips[np.abs(tips - r).argmin()]; end = rng.uniform(.55, .99) * (1 - .22 * abs(q) ** 2); t0 = rng.uniform(0, (.34, .50, .45)[max(c - 5, 0)]); k = np.clip((y - t0) / (end - t0), 0, 1); on = (y >= t0) & (y <= end)
            x = r + (tip + rng.normal(0, .02) - r) * k ** 1.5 * pull + sway[0] * np.sin(np.pi * k) + sway[1] * np.sin(2 * np.pi * k) + rng.normal(0, .012) * np.sin(2.2 * np.pi * k); x = (c + np.clip(x, .015, .985)) * cw; half = cw * rng.uniform(.0040, .0075) * (1.9 if c == 6 else 1) * np.minimum(1, (1.02 - k) * 1.5) ** .9; tone = np.interp(r * 9, np.arange(10), lo) * (rng.uniform(.55, 1.50) if c == 6 else rng.uniform(.78, 1.20))
            for o in range(-3, 5):
                p = np.floor(x).astype(int) + o; cov = np.clip(half + .5 - np.abs(p - x), 0, 1) * np.minimum(1, half * 2) * on; ok = (cov > 0) & (p > c * cw) & (p < (c + 1) * cw - 1); C[yy[ok], p[ok]] = C[yy[ok], p[ok]] * (1 - cov[ok]) + tone * cov[ok]; al[yy[ok], p[ok]] = 1 - (1 - al[yy[ok], p[ok]]) * (1 - cov[ok])
    ragged = np.interp(np.arange(wide), np.arange(0, wide + 32, 32), rng.uniform(-.26, .02, wide // 32 + 1)); al = al * S_(0, .24, y[:, None] + ragged[None])      # no straight edge at the roots: outer wisps start on top of lighter locks, where a dark square root shows
    i = nd.distance_transform_edt(al < .05, return_distances=False, return_indices=True); return (np.clip(np.dstack([np.repeat(C[tuple(i)][..., None], 3, 2) * .74, al]), 0, 1) * 255).astype(np.uint8)


def rear(P, n):
    """where neither the front nor the side picture shows the coat: the nape and the line of the back"""
    return (S_(.05, .55, np.maximum(n[:, 1], .9 * n[:, 2])) * S_(.80, .45, np.abs(n[:, 0])) * S_(-.128, -.108, P[:, 1]))[:, None]


def tiles(P, n):
    """her bib: here the tufts lie over each other in order, like roof tiles; lifted at random the wide ones cut through each other in straight lines"""
    return S_(.05, .45, -n[:, 1]) * S_(.304, .290, P[:, 2]) * S_(.150, .180, P[:, 2]) * (P[:, 1] < -.05) * S_(-.186, -.178, P[:, 1])


def frame(P):
    """the ruff that starts right behind the cheek and flares out beside her face, up to the outer foot of the ear"""
    return S_(-.148, -.134, P[:, 1]) * S_(.296, .312, P[:, 2]) * S_(.370, .358, P[:, 2]) * S_(.040, .048, np.abs(P[:, 0])) * S_(-.080, -.100, P[:, 1])


def temple(P):
    """the short fur beside her eye, seen flat from the side: every bump and tone jump shows there"""
    return S_(.030, .040, np.abs(P[:, 0])) * S_(.290, .302, P[:, 2]) * S_(-.190, -.182, P[:, 1])


def strands(P, n, D, L, lift, long, c, g, rng, V, vn, broad=1.0, seg=3, wisps=2):
    """the layers of the coat over given roots: solid short, velvet, the long coat, loose hairs, narrow outer wisps. Returns the strips, the brightness of each of their points, and which layers are short fur"""
    skin_ = cKDTree(V); m = len(P); parts, gains = [], []

    tls = tailness(P)

    def lay(w, L_, lift_, wide, cols, seg, **kw):
        if not w.any(): w = np.arange(m) < 1
        q = tufts(P[w], n[w], D[w], L_[w], lift_[w], wide[w], c[w], rng, cols[w], seg=seg, **kw); t = np.tile(np.repeat(np.linspace(0, 1, seg + 1), 2), w.sum()); j = skin_.query(q[0], k=1)[1]; h = ((q[0] - V[j]) * vn[j]).sum(1); up = np.maximum((np.repeat(.0006 + .0007 * temple(P[w]), 2 * (seg + 1)) + .0045 * t * np.repeat(long[w], 2 * (seg + 1))) * (t > 0) - h, 0) * (t > 0); q[0][:] += vn[j] * up[:, None]      # no tip dives under the next bulge
        parts.append(q); gains.append(np.repeat(g[w], 2 * (seg + 1), 0))
    pick = rng.random(m); far = long > .25; tile = np.maximum(tiles(P, n), .8 * frame(P)); wild = lift * (rng.uniform(.6, 1.5, m) * (1 - tile) + rng.uniform(.96, 1.04, m) * tile); slim = 1 - .35 * tile; solid = ~far & (pick < .85 * S_(.0060, .0090, L)); flat = lift * (rng.uniform(.5, 1.0, m) * (1 - temple(P)) + rng.uniform(.70, .76, m) * temple(P))
    for w_, sg in ((temple(P) < .5, 2), (temple(P) >= .5, 4)):      # by the eye the strips bend with the skull: straight ones dive under it and the bare skin shows in slits
        lay(solid & w_, L * 1.7, flat * .8, (.0014 + .16 * L) * broad, rng.integers(0, 4, m), sg, taper=.5, grade=(.97, 1.05))
        lay(~far & w_, L * 1.45, (flat * 1.2 + .0008 / np.maximum(L, .004)) * (1 if broad == 1 else .35), (.0022 + .30 * L) * broad, np.full(m, 6), sg, taper=.1, grade=(.95, 1.12))      # velvet over coloured skin: solid cards on the shortest fur look like cracked paint
    lay(far, L, wild, (.0030 + .42 * np.minimum(L, .030)) * broad * slim, np.where(pick < .80, rng.integers(0, 4, m), rng.integers(4, 6, m)), seg, sag=.34, taper=.15, grade=(.52, 1.40)); lay(far & (rng.random(m) < .45), np.minimum(L * 1.18, .052 + .010 * tls), np.minimum(wild * 1.35, .85), (.0050 + .42 * np.minimum(L, .030)) * broad * slim, np.full(m, 7), seg, sag=.40, taper=.05, grade=(.80, 1.55))
    edge = far & (np.abs(n[:, 0]) + .5 * np.maximum(-n[:, 1], 0) > .55) & (rng.random(m) < .40)
    for _ in range(wisps): lay(edge & (rng.random(m) < .8), np.minimum(L * rng.uniform(.95, 1.25, m) * (1.1 - .2 * broad), .054 - .004 * tls), np.minimum(wild * rng.uniform(1.2, 1.7, m) * (1.3 - .3 * broad), .95 - .20 * tls), (.0018 + .10 * np.minimum(L, .030)) * broad, rng.integers(4, 6, m), seg, sag=.30, taper=.55, grade=(.85, 1.40))      # outer wisps stay narrow: wide strips that cross each other end in straight cuts
    return parts, gains, [True] * 4 + [False] * (len(parts) - 4)


def bibs(P, n):
    """where the coat falls in big pointed locks: chest, front and sides of the neck down to the shoulder"""
    return S_(0, -.030, P[:, 1] - np.interp(P[:, 2], [.215, .285], [-.122, -.050])) * S_(.312, .296, P[:, 2]) * S_(.165, .195, P[:, 2]) * S_(-.184, -.174, P[:, 1]) * np.maximum(S_(-.1, .3, -n[:, 1]), .8 * S_(.2, .6, np.abs(n[:, 0])))


def trim(parts, V, over=.0025, top=.044):
    """no strip stands clear of the ones round it: its tip stays at the height off the skin that its neighbours reach (loose hairs hung 7-10 cm out when she moved)"""
    A = [np.stack([q[0][:: 1]]).reshape(-1, 2 * (len(q[0]) // max(len(q[1]) // SEG(q), 1) // 2), 3) for q in parts]; root = [a[:, :2].mean(1) for a in A]; tip = [a[:, -2:].mean(1) for a in A]; off = cKDTree(V).query(np.concatenate(tip))[0]; R_ = np.concatenate(root); lim = np.minimum(np.percentile(off[cKDTree(R_).query(R_, k=28)[1]], 72, axis=1) + over, top); k = np.where((off > lim) & (tailness(R_) < .5), lim / np.maximum(off, 1e-6), 1.0); o = 0
    for a, r in zip(A, root): m = len(a); a[:] = r[:, None] + (a - r[:, None]) * k[o:o + m, None, None]; o += m
    print("CAT trimmed", int((k < 1).sum()), "of", len(k), "strips"); return [(a.reshape(-1, 3),) + tuple(q[1:]) for a, q in zip(A, parts)]


def SEG(q):
    """pieces per strip: the strip's texture runs from 1 at the root down to 0 at the tip"""
    return int(np.argmax(q[2][:, 1] < 1e-6)) // 2


def under(P, n, g): return g * (1 - .32 * bibs(P, n))[:, None]


def locks_on(q, rng):
    """her bib as in the drawing: rows of pointed locks, dark where they start and light at the tips, upper rows over lower ones"""
    P, n, D, L, long, c, g = q; ok = (bibs(P, n) > .35) & (long > .6); P, n, D, L, c, g = (a[ok] for a in (P, n, D, L, c, g)); i = even(P, np.full(len(P), .0098), rng); t = cKDTree(P); g = np.minimum(g, np.median(g[bibs(P, n) > .7], axis=0) * 1.25); near = t.query(P[i], k=14)[1]; mean = lambda a: a[near].mean(1); p0, n0, d0 = P[i], unit(mean(n)), unit(mean(D)); m = len(i); f = bibs(P[i], n0)
    s0 = np.cross(d0, n0); size = rng.uniform(.80, 1.22, m); tone = rng.uniform(.72, 1.22, m); lum = c.max(1, keepdims=True); col = (lum[near].mean(1) * .6 + np.percentile(lum[near][..., 0], 80, axis=1)[:, None] * .4) ; own = mean(c / np.maximum(lum, 1)); wf = S_(.35, .75, -n0[:, 1])[:, None]; col = col * (own * (1 - wf) * .80 + np.clip(own, [1, .66, .53], [1, .78, .68]) * wf * 1.35); tone = 1 + (tone - 1) * (.45 + .55 * wf[:, 0]); parts, gains = [], []; sway = rng.normal(0, .17, m)
    for turn, len_, wide, cols, k in ((0, 1.0, .0190, (4, 6), 1.0), (.10, .90, .0120, (4, 6), .90), (-.10, .94, .0120, (4, 6), 1.08), (0, 1.08, .0070, (4, 6), 1.16)):
        d_ = unit(d0 + s0 * (turn + sway + rng.normal(0, .04, m))[:, None]); l_ = np.minimum(.043 * size * len_ * (.75 + .25 * f), .054); a = tufts(p0 + s0 * (turn * .016), n0, d_, l_, np.full(m, .50) * rng.uniform(.96, 1.04, m), wide * size, col * (tone * k)[:, None], rng, rng.integers(*cols, m), seg=4, sag=.24, taper=.86, grade=(.26, 2.15)); parts.append(a); gains.append(np.repeat(mean(g), 10, 0))
    return parts, gains


def lean(P, n, D, L, lift, long, rng, close=.0060):
    """broad soft streaks: neighbours lean together a little and share a tone; the hair itself stays loose"""
    ce = even(P, close + .0070 * long, rng); own = ce[cKDTree(P[ce]).query(P)[1]]; tip = P[own] + D[own] * (L[own] * 1.05)[:, None] + n[own] * (L[own] * lift[own] * .7)[:, None]; D = unit(D * (1 - .42 * long)[:, None] + unit(tip - P) * (.42 * long)[:, None]); tone = np.ones(len(P)); tone[ce] = rng.uniform(.64, 1.34, len(ce)); return D, 1 + (tone[own] - 1) * long


def on_tail(P):
    """distance to the tail's line, its direction there, and how many joints along it"""
    m = len(P)
    T = np.array(cf.TAIL); best = np.full(m, 9.0); td = np.zeros((m, 3)); tt = np.zeros(m)
    for i in range(8): d = T[i + 1] - T[i]; t = np.clip(((P - T[i]) @ d) / (d @ d), 0, 1); q = np.linalg.norm(P - T[i] - t[:, None] * d, axis=1); w = q < best; best[w] = q[w]; td[w] = d / np.linalg.norm(d); tt[w] = i + t[w]
    return best, td, tt


def tailness(P): best, _, tt = on_tail(P); return S_(.030, .022, best) * S_(.4, 1.3, tt)


def body_fields(P, n):
    """flow, length, lift of the coat behind the neck, and how much of it is long coat"""
    x, y, z = P.T; sx = np.sign(x); ax = np.abs(x); m = len(P); o = np.zeros(m); S = lambda a, b, v: S_(a, b, v)[:, None]
    D = np.stack([.10 * sx, o + .90, -.18 - .95 * S_(.29, .20, z)], 1); L = .024 + .012 * S_(.29, .24, z) + .010 * S_(.22, .18, z); lift = .30 - .15 * S_(.45, .85, np.abs(n[:, 0])); long = 1 + o      # back and flanks: backwards, then down
    bel = S_(-.35, -.8, n[:, 2]) * S_(.13, .16, z); L += .016 * bel; lift += .14 * bel; D = D * (1 - bel[:, None]) + np.array([0, .45, -1.0]) * bel[:, None]
    ch = S_(-.055, -.100, y) * S_(.135, .165, z); D = D * (1 - ch[:, None]) + np.stack([.30 * sx * S_(0, .03, ax), o - .25, o - 1], 1) * ch[:, None]; L = L * (1 - ch) + .044 * ch; lift += .16 * ch                 # the bib
    rear = S_(.155, .195, y) * S_(.11, .15, z); D = D * (1 - .7 * rear[:, None]) + np.array([0, .35, -1.0]) * .7 * rear[:, None]; L += .002 * rear                                                                      # breeches
    best, td, tt = on_tail(P)
    tl = S_(.030, .022, best) * S_(.4, 1.3, tt); fr = (z < .20) & (y < .05); leg = np.where(fr, S_(.155, .120, z), S_(.135, .095, z)) * (1 - tl); back = S_(.1, .7, n[:, 1])
    l = .0085 + .010 * back * S_(.03, .07, z) + .012 * S_(.09, .15, z); D = D * (1 - leg[:, None]) + np.stack([o, .22 + .25 * back, o - 1], 1) * leg[:, None]; L = L * (1 - leg) + l * leg; lift = lift * (1 - leg) + .16 * leg; long = long * (1 - S_(.35, .8, leg))
    feet = S_(.018, .006, z) * (1 - tl); D = D * (1 - feet[:, None]) + np.array([0, -.8, -.6]) * feet[:, None]; L = L * (1 - feet) + .0040 * feet; lift *= 1 - .7 * feet; toe = S_(-.0085, -.0110, z); L *= 1 - .5 * toe
    D = D * (1 - tl[:, None]) + (td + [0, 0, -.14]) * tl[:, None]; L = L * (1 - tl) + (.044 + .014 * S_(.8, 3, tt)) * tl; L += .012 * S_(.6, 1.2, tt) * S_(2.6, 1.6, tt) * S_(.040, .026, best); lift = lift * (1 - tl) + .46 * tl; long = np.maximum(long, tl); end = S(.25, .8, (n * td).sum(1)) * tl[:, None] * S(6.5, 7.6, tt); D = unit(D - n * (D * n).sum(1, keepdims=True)); D = unit(D * (1 - end) + td * end); lift = lift * (1 - end[:, 0])      # the brush closes over the tail's tip
    near = S_(-.055, -.005, cb.cut(P)) * (1 - leg); h = fields(P, n); D = unit(D * (1 - near[:, None]) + h[0] * near[:, None]); return D, L * (1 - near) + h[1] * near, lift * (1 - near) + h[2] * near, long, leg, feet, tl


def trunk_coat(d, pic, cal, rng, colour, gain, calm):
    """the coat behind the neck, coloured from her standing pictures; also gives the skin its undercoat colour"""
    V, F = d["BV"].astype(float), d["BF"]; A, AF = d["AV"].astype(float), d["AF"]; an = cb.normals(A, AF); vn = an[cKDTree(A).query(V)[1]]; BS, BF = ct.BS, ct.BFRONT; bs, bf = clean(pic, BS), clean(pic, BF); mir = np.roll(bf[:, ::-1], int(round(2 * (ct.BFX - BF[0]) - bf.shape[1])), 1); bf = (bf + mir) / 2; soft = lambda a, s: np.dstack([nd.gaussian_filter(a[..., k], s) for k in range(3)]); bs, bf = soft(bs, 2.4), soft(bf, 1.0)
    share = lambda P, n: (S_(.35, .80, -n[:, 1]) * S_(-.02, -.07, P[:, 1]))[:, None]; spx = lambda P: np.minimum(ct.side_px(P), [BS[2] - 14, 999]); at = lambda P: S_(-.045, -.004, cb.cut(P))[:, None]

    def col(P, n):      # tinted near the head like the head's own coat, browner further back
        w = np.maximum(share(P, n), 0); a = np.clip(look(bs, BS, spx(P)) * 1.30, 0, 120) * (1 - w) + np.clip(look(bf, BF, ct.bfront_px(P)) * 1.30, 0, 140) * w; _, _, _, _, leg, feet, tl = body_fields(P, n); lw = (leg * S_(.150, .100, P[:, 2]))[:, None]; a = a * (1 - lw) + (np.array([50, 41, 37.]) * (1 - feet[:, None]) + np.array([43, 36, 33.]) * feet[:, None]) * lw; t = (S_(.20, .27, P[:, 1]) * tl)[:, None]; a = a * (1 - t) + np.array([60, 47, 42.]) * t; b = rear(P, n); a = a * (1 - b) + np.array([58, 47, 43.]) * b; a = a * (1 - .72 * cf.crease(P))[:, None]; h = at(P); return a * (1 - h) + colour(P, n) * h      # her tail fades out in the drawing: its own colour instead

    def gn(P, n):
        if cal is None or "bside" not in cal: b = np.ones((len(P), 3))
        else: w = share(P, n); b = look(cal["bside"], BS, spx(P)) * (1 - w) + look(cal["bfront"], BF, ct.bfront_px(P)) * w
        t = np.maximum(rear(P, n), S_(.20, .27, P[:, 1])[:, None]); b = b * (1 - t) + np.minimum(b, 1.25) * t; _, _, _, _, leg, _, _ = body_fields(P, n); lw = (leg * S_(.150, .100, P[:, 2]))[:, None]; b = b * (1 - lw) + np.clip(b, .9, 2.0) * lw; h = at(P); return b * (1 - h) + gain(P, n) * h
    cr = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); ar = np.linalg.norm(cr, axis=1); N = 70000; k = rng.choice(len(F), N, p=ar / ar.sum()); b = rng.dirichlet([1, 1, 1], N)[..., None]; P = (V[F[k]] * b).sum(1); n = unit((vn[F[k]] * b).sum(1)); ok = (cb.cut(P) <= 0) & ~((P[:, 2] < cf.FLOOR + .004) & (n[:, 2] < -.5)); ok &= cf.crease(P) < .35; P, n = P[ok], n[ok]; D, L, lift, long, leg, feet, tl = body_fields(P, n)
    i = even(P, .0046 + .0030 * long - .0014 * feet - .0012 * S_(-.06, 0, cb.cut(P)), rng); P, n, D, L, lift, long = P[i], n[i], D[i], L[i], lift[i], long[i]; m = len(P); D, tone = lean(P, n, D, L, lift, long, rng, .0090); side = np.cross(D, n); tile = tiles(P, n); D = unit(D + side * (rng.normal(0, 1, m) * (.07 + .09 * long) * (1 - .6 * tile))[:, None]); L = np.minimum(L * (rng.uniform(.75, 1.25, m) * (1 - tile) + rng.uniform(.92, 1.10, m) * tile), .056 + .008 * tl[i])
    mid = P + D * (L * .55)[:, None]; c = col(mid, unit(n + D * .2)) * (tone * (1 + rng.uniform(-1, 1, m) * (.09 + .12 * long)))[:, None]; lum = c.max(1, keepdims=True); brown = np.clip(c / np.maximum(lum, 1), [1, .66, .52], [1, .82, .75]); grey = np.clip((.95 - c[:, 1:2] / np.maximum(c[:, :1], 1)) / .15, 0, 1); head_ = np.concatenate([np.ones_like(grey), .935 - .105 * grey, .895 - .125 * grey], 1); h = at(P); c = lum * (brown * (1 - h) + head_ * h); g = gn(mid, unit(n + D * .2)); g = calm(P, c, g, n, long, lin(np.clip(look(bs, BS, spx(P)) * 1.30, 0, 110)).mean(1) * (gn(P, n).mean(1))); g = calm(P, c, g, n, long * (1 - at(P)[:, 0]), np.full(m, 1.0), 160); d["bib"] = [P, n, D, L, long, c, g]; g = under(P, n, g); parts, gains, short = strands(P, n, D, L, lift, long, c, g, rng, A, an, 1.45, 3, 1)
    d["bskin"] = np.clip(lin(np.clip(col(V, vn) * .80, 0, 255)) * gn(V, vn), 0, .8); return parts, gains, short


def main(sheet, skull, out):
    os.makedirs(out, exist_ok=True); rng = np.random.default_rng(12); pic = np.asarray(Image.open(sheet).convert("RGB")); d = dict(np.load(skull)); whole = "BV" in d; V, F = d["V"].astype(float), d["F"]; fr = clean(pic, ct.FRONT); si = clean(pic, ct.SIDE); raw = clean(pic, ct.FRONT, False); mir = fr[:, ::-1]      # her two halves are drawn alike; the window is centred to a pixel or so
    shift = int(round(2 * (ct.CX - ct.FRONT[0]) - fr.shape[1])); mir = np.roll(mir, shift, 1); soft = lambda a, s: np.dstack([nd.gaussian_filter(a[..., c], s) for c in range(3)]); dark = (mir.sum(2) < fr.sum(2))[..., None]; fr = soft(np.where(dark, mir, fr), 1.3); Image.fromarray(np.hstack([fr, raw]).astype(np.uint8)).save(out + "/clean_front.png"); Image.fromarray(si.astype(np.uint8)).save(out + "/clean_side.png")

    cal = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cat_calib.npz"); cal = np.load(cal) if os.path.exists(cal) else None

    def gain(P, n):
        if cal is None: return np.ones((len(P), 3))
        w = front_share(P, n); g = look(cal["front"], ct.FRONT, ct.front_px(P)) * w + look(cal["side"], ct.SIDE, ct.side_px(P)) * (1 - w); b = rear(P, n); g = g * (1 - b) + np.minimum(g, 1.25) * b; return g + np.zeros((1, 3))

    bib_pic = clean(pic, ct.BFRONT); bib_pic = soft((bib_pic + np.roll(bib_pic[:, ::-1], int(round(2 * (ct.BFX - ct.BFRONT[0]) - bib_pic.shape[1])), 1)) / 2, .8); bib = lambda P, n: (S_(.290, .262, P[:, 2]) * S_(.0, .5, -n[:, 1]))[:, None]      # the standing picture shows her bib rusty brown
    tint = lambda a: (lambda w: a.max(1, keepdims=True) * np.concatenate([np.ones_like(w), .935 - .105 * w, .895 - .125 * w], 1))(np.clip((.95 - a[:, 1:2] / np.maximum(a[:, :1], 1)) / .15, 0, 1))      # black-brown fur only: the drawing's reds and blues stay out of it

    def calm(P, c, g, n, long, sd, k=24):
        """evens out the long coat: a tuft may not stand out from its neighbours by much, and the flanks stay near what the side picture shows"""
        lum = lin(np.clip(c, 0, 255)).mean(1) * g.mean(1) + 1e-5; j = cKDTree(P).query(P, k=k)[1]; near = np.exp(np.log(lum)[j].mean(1)); q = lum / near; ti = tiles(P, n); want = near * (np.clip(q ** .55, .62, 1.6) * (1 - ti) + np.clip(q ** .40, .80, 1.24) * ti); te = temple(P) * (1 - long); want = want * (1 - te) + near * np.clip(q ** .5, .86, 1.16) * te; long = np.maximum(long, te); lip = S_(.309, .305, P[:, 2]) * S_(-.172, -.180, P[:, 1]); want = np.where(lip > 0, np.minimum(want * (1 - lip) + near * q * lip, near * (1.12 + 2 * (1 - lip))), want); long = np.maximum(long, np.maximum(lip, S_(.293, .287, P[:, 2]) * (n[:, 1] < 0)))      # no pale flecks on the lower lip
        sd = np.exp(np.log(sd + 1e-5)[j].mean(1)); fl = S_(.25, .6, np.abs(n[:, 0])) * S_(.335, .315, P[:, 2]); want = np.where(want > 2.8 * sd, want * (1 - fl) + 2.8 * sd * fl, want); return g * (1 + (want / lum - 1) * long)[:, None]

    def colour(P, n, img=fr):
        a = look(img, ct.FRONT, ct.front_px(P)); b = np.minimum(look(si, ct.SIDE, ct.side_px(P)) * 1.30, 110); w = front_share(P, n); f = np.abs(ct.front_px(P) - [ct.CX, 0]); ear = (S_(158, 146, f[:, 1]) * S_(32, 42, f[:, 0]) * (P[:, 2] > .3))[:, None]; a = a * (1 - ear) + np.array([46, 40, 38.]) * ear; t = ct.side_px(P); ear = (S_(162, 152, t[:, 1]) * S_(80, 86, t[:, 0]) * S_(114, 108, t[:, 0]))[:, None]; b = b * (1 - ear) + np.array([46, 40, 38.]) * ear; dim = (S_(.10, .45, np.abs(n[:, 0])) * (P[:, 1] < -.160) * S_(.346, .334, P[:, 2]))[:, None]; a = np.maximum(a, np.minimum(b, 60) * .85 * dim); c = a * w + b * (1 - w); w = rear(P, n); return c * (1 - w) + np.array([58, 48, 44.]) * w

    cr = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); vn = np.zeros_like(V); [np.add.at(vn, F[:, i], cr) for i in range(3)]; vn = unit(vn); ar = np.linalg.norm(cr, axis=1); M = np.abs(V) * [1, 0, 0] + V * [0, 1, 1]
    # skin: undercoat, and the bare parts straight from the drawing
    q = ct.front_px(M) - [ct.CX, 0]; fore = V[:, 1] < -.165; nose = cs.smooth_line(ct.NOSE); eye = np.vstack([cs.smooth_line(ct.EYE_UP), cs.smooth_line(ct.EYE_LOW)[::-1]]); dn = np.where(fore, cs.off(nose, q) * np.where(cs.inside(np.vstack([nose, [[0, 217.5]]]), q), -1, 1), 99); dm = np.where(fore, cs.off(cs.smooth_line(ct.MOUTH), q), 99); ball = np.linalg.norm(M - cs.EYE, axis=1); de = np.where(V[:, 1] < cs.EYE[1] + .006, cs.off(np.vstack([eye, eye[:1]]), q), 99)
    bare = np.maximum(S_(7, 2, dn), S_(5, 2, dm) * .9)[:, None]; leather = 1 + S_(2, -1, dn)[:, None] * np.array([.20, .07, .02]); line = (.80 * np.exp(-(np.minimum(np.abs(dn), 9) / 1.25) ** 2))[:, None]; sk = colour(V, vn) * .80 * (1 - bare) + look(raw, ct.FRONT, ct.front_px(V)) * leather * bare; sk = sk * (1 - line) + np.array([17, 12, 11]) * line; pale = (S_(1.5, 2.6, de) * S_(6.5, 4.0, de) * S_(47, 53, q[:, 0]) * S_(170, 176, q[:, 1]) * S_(cs.EYE_R + .011, cs.EYE_R + .006, ball) * .6)[:, None]; sk = sk * (1 - pale) + np.array([104, 95, 92]) * pale; lid = (S_(4.4, 2.8, de) * S_(cs.EYE_R + .013, cs.EYE_R + .009, ball))[:, None]; sk = sk * (1 - lid) + np.array([15, 11, 10]) * lid
    # fur roots
    N = 150000; k = rng.choice(len(F), N, p=ar / ar.sum()); b = rng.dirichlet([1, 1, 1], N)[..., None]; P = (V[F[k]] * b).sum(1); n = unit((vn[F[k]] * b).sum(1)); W = lambda a: (a[F[k]] * b[..., 0]).sum(1)
    ok = (W(dn) > 1.0) & (W(dm) > 1.2) & (W(de) > 3.3) & (W(ball) > cs.EYE_R + .0010) & (P[:, 2] > cs.LO[2] + .003) & (P[:, 1] < cs.HI[1] - .003) & ((cb.cut(P) > 0) | (not whole)) & ~in_ear(np.abs(P) * [1, 0, 0] + P * [0, 1, 1]); P, n = P[ok], n[ok]; D, L, lift, long = fields(P, n)
    i = even(P, .0008 + .108 * np.minimum(L, .022) + .0008 * long, rng); P, n, D, L, lift, long = P[i], n[i], D[i], L[i], lift[i], long[i]; m = len(P); r0 = np.linalg.norm(P - NOSE_TIP, axis=1)
    D, tone = lean(P, n, D, L, lift, long, rng)
    side = np.cross(D, n); tile = np.maximum(tiles(P, n), temple(P) * (1 - long)); D = unit(D + side * (rng.normal(0, 1, m) * (.06 + .10 * long) * (1 - .6 * tile))[:, None]); L = L * (rng.uniform(.72, 1.25, m) * (1 - tile) + rng.uniform(.92, 1.10, m) * tile); mid = P + D * (L * .55)[:, None]; c = colour(mid, unit(n + D * .2)); c = c * (tone * (1 + rng.uniform(-1, 1, m) * (.11 + .12 * long)))[:, None]; warm = S_(.055, .100, r0) * rng.uniform(0, 1, m) ** 2; c = c * (1 + np.stack([.16 * warm, .01 * warm, -.03 * warm], 1))
    sp = np.abs(ct.front_px(P + D * (L * .4)[:, None]) - [ct.CX, 0]); sp = np.where(P[:, 1] < -.180, cKDTree(np.array(ct.SPOT)).query(sp)[0], 9); c = c * (1 - .55 * S_(1.9, .7, sp))[:, None]; b_ = bib(mid, n); q_ = np.clip(look(bib_pic, ct.BFRONT, ct.bfront_px(mid)) * 1.35, 0, 150); lum = np.maximum(q_.max(1, keepdims=True), 1); c = tint(c) * (1 - b_) + lum * np.clip(q_ / lum, [1, .62, .46], [1, .82, .75]) * tone[:, None] * b_; g = gain(mid, unit(n + D * .2)); g = calm(P, c, g, n, long, lin(np.clip(look(si, ct.SIDE, ct.side_px(P)) * 1.30, 0, 110)).mean(1) * (1 if cal is None else look(cal["side"], ct.SIDE, ct.side_px(P)).mean(1)))

    head_bib = [P, n, D, L, long, c, g]
    if whole: g = under(P, n, g)
    parts, gains, short = strands(P, n, D, L, lift, long, c, g, rng, np.vstack([V, d["BV"]]) if whole else V, np.vstack([vn, cb.normals(d["BV"].astype(float), d["BF"])]) if whole else vn); print("CAT fur", m, "roots", [len(q[1]) for q in parts])
    nh = nb = len(parts)
    if whole: q = trunk_coat(d, pic, cal, rng, colour, gain, calm); parts += trim(q[0], d["BV"]); gains += q[1]; short += q[2]; q = locks_on([np.concatenate(z) for z in zip(head_bib, d["bib"])], rng); parts += q[0]; gains += q[1]; short += [False] * len(q[0]); print("CAT locks", len(q[0][0][1]) // 4); nb = len(parts); print("CAT fur on the body", [len(x[1]) for x in q[0]])
    short += [False] * 99
    # ears: skin colours, a dark edge, hair fanning from the inner edge over the hollow, short fur behind, pointed tufts on the tips
    EI, EB = d["ear_in"], d["ear_back"]; nr, nc = EI.shape[:2]; low = 6; u = np.linspace(0, 1, nc)[None]; rim = np.maximum(S_(.10, .03, u), S_(.93, .985, u)); rim = np.maximum(np.broadcast_to(rim, (nr, nc)), S_(nr - 2.5, nr - 1, np.arange(nr))[:, None])[..., None]; ei = look(fr, ct.FRONT, ct.front_px(EI.reshape(-1, 3))).reshape(nr, nc, 3); ei = np.clip(ei * [1.70, 1.58, 1.54], 0, 255); warm_ = (.70 * np.sin(np.pi * np.clip(u, 0, 1)) ** .5)[..., None]; ei = ei * (1 - warm_) + np.array([124, 95, 87.]) * warm_; ei = ei * (1 - .80 * np.exp(-((np.arange(nr)[:, None] - 3.5) / 3.0) ** 2 - ((u - .62) / .13) ** 2))[..., None]; ei = ei * (1 - rim) + np.array([24, 18, 16]) * rim; eb = np.full((nr, nc, 3), (34, 29, 27.0))
    gn = lambda G: unit(np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0))); NI = gn(EI); NI *= np.where((NI * [.4, -1, 0]).sum(-1, keepdims=True) < 0, -1, 1); NB = -NI
    for sx in (1, -1):
        X = np.array([sx, 1, 1]); at = lambda G, r_, u_: np.stack([nd.map_coordinates(G[..., c_], [np.clip(r_, 0, nr - 1), np.clip(u_, 0, 1) * (nc - 1)], order=1) for c_ in range(3)], 1)
        m = 210; r_ = .3 + (nr - 7) * rng.uniform(0, 1, m) ** 1.2; u_ = rng.uniform(.02, .30, m); p = at(EI, r_, u_); go = at(EI, np.clip(r_ + 1.0 + rng.normal(0, 1.0, m), 0, nr - 2), np.minimum(u_ + rng.uniform(.25, .60, m), .92)) - p; ln = np.linalg.norm(go, axis=1); D_ = go / ln[:, None]; nn = unit(at(NI, r_, u_)); nn = unit(nn - D_ * (D_ * nn).sum(1, keepdims=True)); cc = np.where(rng.random(m)[:, None] < .62, [[118, 88, 79.]], [[50, 35, 31.]]) * rng.uniform(.8, 1.2, m)[:, None]; parts.append(tufts((p + nn * .0008) * X, nn * X, D_ * X, ln, np.full(m, .16), .0010 + ln * .07, cc, rng, rng.integers(4, 7, m), sag=0, taper=.5))
        m = 190; r_ = rng.uniform(low, nr - 1.2, m); e_ = np.zeros(m, bool); k_ = np.where(e_, 1.0, 0.0); p = at(EI, r_, k_); up = unit(at(EI, np.minimum(r_ + 1, nr - 1.0), k_) - p + 1e-7); D_ = unit(up + np.stack([np.where(e_, .22, -.10), rng.normal(-.05, .10, m), np.where(e_, 0, .16)], 1)); nn = np.where(e_[:, None], unit(np.array([.75, -.65, .1])), unit(np.array([.10, -1.0, .30]))); nn = unit(nn - D_ * (D_ * nn).sum(1, keepdims=True)); parts.append(tufts(p * X, nn * X, D_ * X, np.interp(r_, [low, low + 5, nr], [.0080, .0060, .0038]) * rng.uniform(.8, 1.25, m), np.full(m, .05), np.full(m, .0024), np.where(e_[:, None], [[26, 21, 19.]], [[54, 48, 46.]]) * rng.uniform(.7, 1.3, m)[:, None], rng, rng.integers(0, 6, m), sag=0, taper=.5, up=0))
        m = 420; r_ = rng.uniform(low + 1, nr - 1.5, m); u_ = rng.uniform(.06, .90, m); p = at(EB, r_, u_); nn = unit(at(NB, r_, u_)); D_ = np.tile([.15, .1, 1.0], (m, 1)); D_ = unit(D_ - nn * (D_ * nn).sum(1, keepdims=True)); ln = np.interp(r_, [low, low + 6, nr], [.0110, .0060, .0034]) * rng.uniform(.8, 1.25, m); parts.append(tufts(p * X, nn * X, D_ * X, ln, np.full(m, .16), ln * .8, np.array([44, 38, 36.]) * rng.uniform(.7, 1.3, m)[:, None], rng, rng.integers(0, 6, m), sag=0))
        m = 26; e_ = rng.random(m) < .5; p = at(EI, rng.uniform(nr - 3.5, nr + 1.9, m), np.where(e_, .97, .03)); D_ = unit(np.stack([np.where(e_, 1, -1) * rng.uniform(.0, .42, m), rng.normal(.05, .12, m), np.ones(m)], 1)); p = p - D_ * .0030; parts.append(tufts(p * X, unit(np.stack([np.zeros(m), -np.ones(m), .8 * np.ones(m)], 1)), D_ * X, rng.uniform(.0075, .0140, m), np.full(m, .05), np.full(m, .0015), np.tile([20, 16, 15.], (m, 1)), rng, rng.integers(0, 4, m), sag=0, taper=.8))
        m = 60; t = rng.uniform(.05, .95, m); p = at(EI, np.full(m, .6), t); D_ = unit(np.stack([.25 + .3 * t + rng.normal(0, .2, m), np.full(m, -.10), np.full(m, 1.0)], 1)); nn = unit(np.array([.7, -.7, .1])); parts.append(tufts(p * X, np.tile(nn, (m, 1)) * X, D_ * X, rng.uniform(.005, .010, m), np.full(m, .15), rng.uniform(.0025, .004, m), np.array([62, 46, 41.]) * rng.uniform(.6, 1.3, m)[:, None], rng, rng.integers(0, 6, m), sag=0, taper=.5))
    parts = [q if i < nb else (q[0], q[1], q[2], tint(q[3]), q[4]) for i, q in enumerate(parts)]; sk = np.where(bare > .3, sk, tint(sk)); sp = np.where(M[:, 1] < -.180, cKDTree(np.array(ct.SPOT)).query(np.abs(ct.front_px(M) - [ct.CX, 0]))[0], 9); sk = sk * (1 - .50 * S_(1.9, .7, sp))[:, None]; hol = in_ear(M).astype(float)[:, None]; sk = sk * (1 - hol) + np.array([92, 60, 53.]) * hol; vs, fs, us, cs_, ns, o = [], [], [], [], [], 0
    for a, f, uv, c_, n_ in parts: vs.append(a); fs.append(f + o); us.append(uv); cs_.append(c_); ns.append(n_); o += len(a)
    # whiskers: root on the skin, tip carried back as in the side view
    tree = cKDTree(np.c_[ct.front_px(V)][V[:, 1] < -.150]); FV = V[V[:, 1] < -.150]; wk = []
    for sx in (1, -1):
        for grp, back, rad in ((ct.WHISKER, .55, .00019), (ct.BROW, .35, .00013)):
            for w in grp:
                w = np.array(w, float) * [[.90, 1], [1, 1], [1, 1]] + rng.normal(0, .8, (3, 2)) * [[.3], [1], [2]]; j = tree.query([[ct.CX + sx * w[0, 0], w[0, 1]]], k=12)[1][0]; j = j[FV[j, 1].argmin()]; y0 = FV[j, 1]; t = np.linspace(0, 1, 13)[:, None]; mid = 2 * w[1] - .5 * (w[0] + w[2]); c_ = (1 - t) ** 2 * w[0] + 2 * t * (1 - t) * mid + t ** 2 * w[2]; far = np.linalg.norm((c_ - c_[0]) * ct.PX, axis=1); wk.append(np.c_[sx * ct.fx(c_[:, 0]), y0 + .0030 * (1 - t[:, 0]) ** 6 - .0035 * np.sin(np.pi * t[:, 0]) + back * far, ct.fz(c_[:, 1]), rad * (1 - .86 * t[:, 0])])
    Image.fromarray(locks()).save(out + "/fur.png"); Image.fromarray(iris()).save(out + "/iris.png")
    C = np.clip(lin(np.clip(np.vstack(cs_), 0, 255)) * np.vstack(gains + [np.ones((len(np.vstack(vs)) - sum(map(len, gains)), 3))]), 0, .8); skin = np.clip(lin(np.clip(sk, 0, 255)) * (gain(V, vn) * (1 - lid) + lid), 0, .8)
    tx = np.asarray(Image.open(out + "/fur.png")).astype(float) / 255; tx = (tx[..., 0] * tx[..., 3]).sum() / tx[..., 3].sum(); fv, fc = np.vstack([q[0] for q in parts[:4]]), C[:sum(len(q[0]) for q in parts[:4])]; te = temple(V)[:, None] * (1 - lid) * (1 - hol); w = te[:, 0] > 0; skin[w] = skin[w] * (1 - te[w]) + fc[cKDTree(fv).query(V[w], k=40)[1]].mean(1) * tx * te[w]      # the skin by the eye has the colour of the fur on it
    np.savez(out + "/coat.npz", short=np.concatenate([np.full(len(f), s_) for f, s_ in zip(fs, short)]), **({"bskin": d["bskin"]} if whole else {}), earfrom=np.array(sum(len(v_) for v_ in vs[:nb])), V=np.vstack(vs), F=np.vstack(fs), U=np.vstack(us), C=C, N=np.vstack(ns), skin=skin, ear_in=lin(ei), ear_back=lin(eb), whisk=np.array(wk), lid=np.vstack([cs.smooth_line(ct.EYE_UP, 40), cs.smooth_line(ct.EYE_LOW, 40)[::-1][1:-1]])); print("CAT coat", sum(len(f) for f in fs) * 2, "triangles,", len(wk), "whiskers")


if __name__ == "__main__": main(*sys.argv[1:4])

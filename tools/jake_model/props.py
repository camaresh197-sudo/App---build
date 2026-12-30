"""Jake's things from the old model, seated on the new clothes: sling, belt, phones, chili dogs, pouch, console, lanyard. Same bones as before."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from kit import *
from texture import smooth


def ring(P, X, F, centre, axis, gap, reach=.085, bins=240, soft=5, N=None):
    """lays a strap (points P, a loop round `centre` about `axis`) on the surface X, F: every point keeps its height above the strap's own inner side"""
    a = axis / np.linalg.norm(axis); u = np.cross(a, [0, 0, 1.] if abs(a[2]) < .8 else [0, 1., 0]); u /= np.linalg.norm(u); v = np.cross(a, u); d = P - centre; h = d @ a; x, y = d @ u, d @ v; r = np.hypot(x, y); t = np.arctan2(y, x); b = Bvh(X, F); k = np.floor((t / (2 * np.pi) + .5) * bins).astype(int) % bins
    g = (np.arange(bins) + .5) / bins * 2 * np.pi - np.pi; inner = np.full(bins, np.nan); lo_, hi_ = np.full(bins, np.nan), np.full(bins, np.nan)
    for i in range(bins):
        m = np.abs((t - g[i] + np.pi) % (2 * np.pi) - np.pi) < 2.6 * np.pi / bins
        if m.any(): inner[i], lo_[i], hi_[i] = r[m].min(), h[m].min(), h[m].max()
    has = ~np.isnan(inner); wrap = lambda q: np.interp(g, np.r_[g[has] - 2 * np.pi, g[has], g[has] + 2 * np.pi], np.tile(q[has], 3)); inner, lo_, hi_ = wrap(inner), wrap(lo_), wrap(hi_); surf = np.zeros(bins)
    for f in (0., .25, .5, .75, 1.):      # outermost cloth under the strap's width
        e = np.cos(g)[:, None] * u + np.sin(g)[:, None] * v; far = inner + reach; o = centre + a * (lo_ + (hi_ - lo_) * f)[:, None] + e * far[:, None]; q, _, _ = b.ray(o, -e, .5); surf = np.maximum(surf, np.where(q > 0, far - q, 0))
    s3 = np.tile(surf, 3); n = 2 * soft + 1; w = np.array([np.max(s3[i - soft:i + soft + 1]) for i in range(bins, 2 * bins)]); w = np.convolve(np.tile(w, 3), np.hanning(n + 2)[1:-1] / np.hanning(n + 2)[1:-1].sum(), "same")[bins:2 * bins]      # taut over hollows
    at = lambda q: np.interp(t, np.r_[g - 2 * np.pi, g, g + 2 * np.pi], np.tile(q, 3)); n_ = at(w) + gap + (r - at(inner)); put = lambda n_: centre + a * h[:, None] + (np.cos(t) * n_)[:, None] * u + (np.sin(t) * n_)[:, None] * v
    N = normals(X, F) if N is None else N; far = np.digitize(h, np.quantile(h, [0, 1]))
    for _ in range(8):      # pulled tight: the nearest point of every stretch ends `gap` off the cloth
        q = put(n_); i, ww, _d = b.near(q); s = ((q - b.at(X, i, ww)) * b.at(N, i, ww)).sum(1); lo = np.full(bins, np.nan)
        for j in range(bins):
            m = np.abs((t - g[j] + np.pi) % (2 * np.pi) - np.pi) < 3.2 * np.pi / bins * 2
            if m.any(): lo[j] = s[m].min()
        has = ~np.isnan(lo); lo = np.convolve(np.tile(wrap(lo), 3), np.ones(7) / 7, "same")[bins:2 * bins]; n_ = n_ - (at(lo) - gap) * .8
    return put(n_)


def seat(acc, names, body, want=6800):
    """acc: old Acc mesh; body: new clothes. Returns the props, ready to join."""
    top = np.array(names)[acc["W"].argmax(1)]; F = acc["F"]; F = F[~np.isin(top, ["foot_l", "foot_r", "ball_l", "ball_r"])[F[:, 0]]]; P = acc["P"].astype(np.float64).copy(); w, n = weld(acc["P"]); g = w[F]; lab = connected_components(coo_matrix((np.ones(2 * len(g)), (np.r_[g[:, 0], g[:, 1]], np.r_[g[:, 1], g[:, 2]])), (n, n)), False)[1][w]; fl = lab[F[:, 0]]; W = acc["W"].copy(); X, XF = body["P"], body["F"]; b = Bvh(X, XF); used = np.unique(F)
    cnt = {k: (fl == k).sum() for k in np.unique(fl)}; vs = lambda k: np.unique(F[fl == k]); kind = {k: top[vs(k)][0] for k in cnt}; big = lambda names_, c: [k for k in cnt if cnt[k] == c and set(top[vs(k)]) & set(names_)]
    def on_cloth(v):      # follow the cloth underneath
        t, q, _ = b.near(P[v]); W[v] = b.at(body["W"], t, q)
    sling = big(["spine_03"], 912)[0]; v = vs(sling); q = P[v]; c = q.mean(0); a = np.linalg.svd(q - c, full_matrices=False)[2][2]; P[v] = ring(q, X, XF, c, a, .0015); on_cloth(v); print("sling round", c.round(2), "axis", a.round(2))
    # the old belt hid its front under the jacket; the new one shows, so a stretch of the back closes it
    belt = big(["thigh_r"], 604)[0]; bf = F[fl == belt]; bt = np.degrees(np.arctan2(P[:, 0], P[:, 2])); arc = (bt[bf] % 360 > 178).all(1) & (bt[bf] % 360 < 322).all(1); sf = bf[arc]; sv, inv = np.unique(sf, return_inverse=True); r_ = np.hypot(P[sv, 0], P[sv, 2]); th = np.radians(-41 + (bt[sv] % 360 - 180) / 140 * 122); n0 = len(P); P = np.r_[P, np.c_[np.sin(th) * r_, P[sv, 1], np.cos(th) * r_]]; W = np.r_[W, W[sv]]; top = np.r_[top, top[sv]]; lab = np.r_[lab, lab[sv]]; acc = {k: (np.r_[acc[k], acc[k][sv]] if isinstance(acc[k], np.ndarray) and len(acc[k]) == n0 and k != "F" else acc[k]) for k in acc}; F = np.r_[F, inv.reshape(-1, 3).astype(F.dtype) + n0]; fl = np.r_[fl, fl[fl == belt][arc]]; acc["P"] = P.copy(); used = np.unique(F)
    v = vs(belt); q = P[v]; c = np.array([0, q[:, 1].mean(), .5 * (q[:, 2].min() + q[:, 2].max())]); P[v] = ring(q, X, XF, c, np.array([0, 1., 0]), .0015); on_cloth(v); moved = P[v] - acc["P"][v]
    from scipy.spatial import cKDTree
    tb = cKDTree(acc["P"][v])
    for k in cnt:      # what hangs on the belt goes with it
        if kind[k] in ("thigh_l", "pelvis", "belly") and k != belt: i = vs(k); _, j = tb.query(P[i].mean(0), k=12); P[i] += moved[j].mean(0); W[i] = W[v][j].mean(0)
    move = {"prop_chest_pistol": .013, "prop_phones": .008, "prop_pocket_dog": .048}
    for name, d in move.items():      # rigid pieces: straight out of the cloth
        i = used[top[used] == name]; t, q, _ = b.near(P[i]); nn = b.at(body["N"], t, q); nn = nn.mean(0) * [1, .25, 1]; P[i] += nn / np.linalg.norm(nn) * d
    i = used[(top[used] == "prop_pocket_dog")]; P[i] += [0, .030, 0]
    for k in cnt:      # the little pouch on the back of the sling
        if kind[k] == "spine_03" and k != sling: i = vs(k); P[i] += [0, 0, -.012]
    m = keep(dict(acc, P=P, W=W, S={}), F); m["N"] = split_normals(m); imp = np.full(len(m["P"]), 1., np.float32); tp = np.array(names)[m["W"].argmax(1)]; imp[tp == "prop_chili_dog"] = .55; imp[tp == "prop_pocket_dog"] = .40; imp[np.isin(tp, ["prop_phones", "prop_fanny_pack", "prop_chest_pistol"])] = 1.5; out = decimate(m, want, imp); print("props %d -> %d triangles" % (len(F), len(out["F"]))); return out


def split_normals(m):
    import hair
    return hair.normals_split(m)

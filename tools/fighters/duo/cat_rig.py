"""Her bones and the weights of everything on her: skin, ears, every strip of the coat (it moves with its root).  python3 cat_rig.py DIR   (reads whole.npz and coat.npz, writes rig.npz)
Weights are made once on one coarse skin of the whole cat and read from there by all other points, so the head, the body and the coat move alike at the neck."""
import sys
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
import cat_frame as cf, cat_body as cb, cat_skull as cs
from cat_skull import S_
HINGE = np.array([0, -.158, .312])


def seg(P, a, b): d = b - a; t = np.clip(((P - a) @ d) / max(d @ d, 1e-12), 0, 1); return np.linalg.norm(P - a - t[:, None] * d, axis=1)


LF, LH, NP = (.036, .032, .010, .125, .160), (.048, .082, .046, .110, .136), (400, 90)      # leg column: place across, radius out and in, height from and to; passes of spreading


def loose(P, A, B, ix, M):
    """the skin of chest, armpit and groin stays with the trunk and only the column round each leg goes with it (all of the lower chest went with the upper arm: 11 times stretched at full reach); the change is spread over some 2 cm"""
    body = ["cat_pelvis", "cat_spine_1", "cat_spine_2", "cat_spine_3", "cat_chest", "cat_belly", "cat_ruff", "cat_neck_1"]; T = np.zeros_like(A); y, z = P[:, 1], P[:, 2]; ax = np.abs(P[:, 0])
    for n, _, h, t, r in B:
        if n in body and r > 0: T[:, ix[n]] = np.exp(-(seg(P, np.array(h), np.array(t)) / r) ** 2 * 1.2)
    T /= np.maximum(T.sum(1, keepdims=True), 1e-12)
    for names, zs, ys, x, r0, r1, lo, hi in ((("upperarm", "forearm"), (.142, .205), (-.047, -.095), *LF), (("thigh", "shin"), (.152, .238), (.135, .170), *LH)):
        far = 1 - S_(r0, r1, np.hypot(ax - x, y - np.interp(z, zs, ys))); far = far * S_(lo, hi, z); j = [ix["cat_%s_%s" % (n, q)] for n in names for q in "lr"]; cut = A[:, j] * far[:, None]; A[:, j] -= cut; A += T * cut.sum(1, keepdims=True)
    for q, N in ((S_(-.150, -.110, y) * S_(.075, .045, y), NP[0]), (S_(.045, .075, y), NP[1])):
        q = q * S_(.095, .125, z) * S_(.225, .185, z); w = np.nonzero(q > 0)[0]; m = M[w]; c = np.nonzero(A[w].max(0) > 1e-3)[0]; U = A[:, c].copy()
        for _ in range(N): U[w] = .3 * U[w] + .7 * (m @ U)
        A[:, c] = A[:, c] * (1 - q)[:, None] + U * q[:, None]
    return A


def coarse(P, F, B):
    ix = {b[0]: i for i, b in enumerate(B)}; A = np.zeros((len(P), len(B)))
    for n, _, h, t, r in B:
        if r <= 0 or n == "cat_head": continue
        side = S_(-.002, .010, P[:, 0]) if n.endswith("_l") else S_(.002, -.010, P[:, 0]) if n.endswith("_r") else 1.0; A[:, ix[n]] = np.exp(-(seg(P, np.array(h), np.array(t)) / r) ** 2 * 4.2) * side
    A /= np.maximum(A.sum(1, keepdims=True), 1e-12); E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); M = coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), (len(P),) * 2); M = ((M + M.T) > 0).astype(float).tocsr(); M = diags(1 / np.maximum(np.asarray(M.sum(1)).ravel(), 1)) @ M
    A = loose(P, A, B, ix, M)
    for _ in range(12): A = .4 * A + .6 * (M @ A)
    for n, c, r, k in (("cat_belly", (0, .045, .175), (.075, .11, .045), .45), ("cat_ruff", (0, -.150, .230), (.060, .045, .050), .40)): g = k * (1 - S_(.3, 1.1, np.linalg.norm((P - c) / r, axis=1))); A *= (1 - g)[:, None]; A[:, ix[n]] += g
    q = S_(.170, .200, P[:, 1]) * (P[:, 2] > .17); T = A.copy()
    for _ in range(40): T = M @ T
    A = A * (1 - q)[:, None] + T * q[:, None]                       # the tail's root bends over a longer stretch
    h = S_(.018, .052, cb.cut(P)); A *= (1 - h)[:, None]; A[:, ix["cat_head"]] += h; return A / A.sum(1, keepdims=True)


def four(A): i = np.argsort(-A, axis=1)[:, :4]; w = np.take_along_axis(A, i, 1); return i.astype(np.int16), (w / w.sum(1, keepdims=True)).astype(np.float32)


def rot(ax, a): a = np.radians(a); u, s = np.cos(a), np.sin(a); return np.array({"x": [[1, 0, 0], [0, u, -s], [0, s, u]], "y": [[u, 0, s], [0, 1, 0], [-s, 0, u]], "z": [[u, -s, 0], [s, u, 0], [0, 0, 1]]}[ax])


def mats(o, pose):
    """the 4x4 of every bone for a list of (bone, axis or "loc", value), each on top of its parent's"""
    M, q, L = {}, {}, {}
    for n, ax, a in pose:
        if ax == "loc": L[n] = np.array(a, float)
        else: q[n] = rot(ax, a) @ q.get(n, np.eye(3))
    for b, p, h in zip(map(str, o["bn"]), map(str, o["bp"]), o["bh"]): T = np.eye(4); T[:3, :3] = q.get(b, np.eye(3)); T[:3, 3] = h - T[:3, :3] @ h + L.get(b, 0); M[b] = M[p] @ T if p in M else T
    return np.array([M[str(b)] for b in o["bn"]])


def skin(P, I, W, M): return np.einsum("ij,ijkl,il->ik", W.astype(float), M[I], np.c_[P, np.ones(len(P))])[:, :3]


def settle(D, d, c, o):
    """in eight moments of walk and gallop no body strip stands further off the skin than the ones round it: the few that do are shortened in the coat file"""
    import cat_gait
    V, F = (c["V0"] if "V0" in c else c["V"]).astype(float), c["F"]; E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]]]); n, lab = connected_components(coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), (len(V),) * 2)); a = np.full(n, len(V)); np.minimum.at(a, lab, np.arange(len(V))); b = np.zeros(n, int); np.maximum.at(b, lab, np.arange(len(V))); k = np.ones(n); root = (V[a] + V[a + 1]) / 2; tail = np.array([str(x).startswith("cat_tail") for x in o["bn"]])[o["i_coat"][a, 0]]; use = np.nonzero((cb.cut(root) < 0) & (a < int(c["earfrom"])) & (root[:, 2] > .09) & ~tail)[0]; BP, BF = d["BV"].astype(float), d["BF"]; e = np.vstack([BF[:, [0, 1]], BF[:, [1, 2]]]); e = e[(BP[e[:, 0], 2] > .09) & (BP[e[:, 0], 2] < .20)]; el = np.linalg.norm(BP[e[:, 0]] - BP[e[:, 1]], axis=1); et = cKDTree(BP[e[:, 0]]).query(root[use], k=6, distance_upper_bound=.012); ok = np.isfinite(et[0]); near = cKDTree(root[use]).query(root[use], k=30)[1]; S = np.vstack([d["V"][::5], d["BV"]]).astype(float); SI, SW = np.vstack([o["i_V"][::5], o["i_BV"]]), np.vstack([o["w_V"][::5], o["w_BV"]]); tips = np.stack([b[use] - 1, b[use]], 1).ravel()
    for g in [("walk", t) for t in (.05, .3, .55, .8)] + [("run", t) for t in (.1, .33, .5, .75)]:
        M = mats(o, getattr(cat_gait, g[0])(g[1])); t = skin(V[tips], o["i_coat"][tips], o["w_coat"][tips], M).reshape(-1, 2, 3).mean(1); h = cKDTree(skin(S, SI, SW, M)).query(t)[0]; lim = np.minimum(np.percentile(h[near], 75, axis=1) + .003, .042); k[use] = np.minimum(k[use], np.where(h > lim, lim / np.maximum(h, 1e-6), 1)); q = skin(BP, o["i_BV"], o["w_BV"], M); pull = np.append(np.linalg.norm(q[e[:, 0]] - q[e[:, 1]], axis=1) / el, 1)[np.where(ok, et[1], len(e))].max(1); k[use] = np.minimum(k[use], 1 - .85 * S_(2.0, 3.2, pull) * S_(.050, .030, root[use, 1]))      # hair on skin that is pulled out between leg and chest lies close
    V = root[lab] + (V - root[lab]) * k[lab][:, None]; z = dict(c); z["V0"] = c["V0"] if "V0" in c else c["V"]; z["V"] = V.astype(c["V"].dtype); np.savez(D + "/coat.npz", **z); print("CAT settled", int((k < .97).sum()), "strips, shortest to", k.min().round(2))


if __name__ == "__main__":
    D = sys.argv[1]; d = np.load(D + "/whole.npz"); c = np.load(D + "/coat.npz"); B = cf.bones(d["eye"], HINGE); ix = {b[0]: i for i, b in enumerate(B)}; P = d["AV"].astype(float); A = coarse(P, d["AF"], B); tree = cKDTree(P)

    def read(Q): dd, j = tree.query(Q, k=4); w = 1 / (dd + 5e-4) ** 2; w /= w.sum(1, keepdims=True); return (A[j] * w[..., None]).sum(1)
    out = dict(bn=[b[0] for b in B], bp=[b[1] for b in B], bh=np.array([b[2] for b in B], float), bt=np.array([b[3] for b in B], float))
    for k in ("V", "BV"): out["i_" + k], out["w_" + k] = four(read(d[k].astype(float)))
    G = d["ear_in"].astype(float); nr = len(G); t = np.repeat(np.arange(nr) / (nr - 1), G.shape[1]); EW = np.zeros((len(t), len(B))); e, p = S_(.25, .60, t), S_(.60, .95, t); EW[:, ix["cat_head"]] = 1 - e; EW[:, ix["cat_ear_l"]] = e - p * e; EW[:, ix["cat_eartip_l"]] = p * e; flip = [ix[b[0][:-1] + {"l": "r", "r": "l"}[b[0][-1]]] if b[0][-2:] in ("_l", "_r") else i for i, b in enumerate(B)]; ER = np.zeros_like(EW); ER[:, flip] = EW
    out["i_ear_l"], out["w_ear_l"] = four(EW); out["i_ear_r"], out["w_ear_r"] = four(ER)
    V, F = c["V"].astype(float), c["F"]; E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]]]); lab = connected_components(coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), (len(V),) * 2))[1]; first = np.full(lab.max() + 1, len(V)); np.minimum.at(first, lab, np.arange(len(V))); root = (V[first] + V[first + 1]) / 2; W = read(root); q = first >= int(c["earfrom"]); et = cKDTree(G.reshape(-1, 3)); r = root[q]; j = et.query(np.abs(r) * [1, 0, 0] + r * [0, 1, 1])[1]; W[q] = np.where(r[:, :1] > 0, EW[j], ER[j]); i, w = four(W); out["i_coat"], out["w_coat"] = i[lab], w[lab]
    settle(D, d, c, out);  np.savez(D + "/rig.npz", **out); print("CAT rig", len(B), "bones;", len(first), "strips; most even point", out["w_BV"].max(1).min().round(2))

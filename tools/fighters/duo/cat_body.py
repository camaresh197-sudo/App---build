"""Her whole surface: the head's own skull() already melts into the trunk, so one coarse skin is made for all of her, the fine head is cut at the neck and laid exactly onto it.  python3 cat_body.py SKULL.npz OUT.npz"""
import sys
import numpy as np
import cat_skull as cs, cat_frame as cf
from cat_skull import S_
H = .0021
CUT = np.array([0, -.100, .290]); CUTN = np.array([0, -.80, .60])      # plane through the neck, pointing to the head
cut = lambda P: (np.asarray(P, float) - CUT) @ CUTN


def skin():
    from skimage.measure import marching_cubes
    lo = np.array([0, -.226, cf.FLOOR - .008]); hi = np.array([.104, .440, .402]); n = np.ceil((hi - lo) / H).astype(int); ax = [lo[i] + H * np.arange(n[i]) for i in range(3)]; D = np.empty(tuple(n), np.float32)
    from concurrent.futures import ThreadPoolExecutor
    def part(i): P = np.stack(np.meshgrid(ax[0][i:i + 4], ax[1], ax[2], indexing="ij"), -1); D[i:i + 4] = cs.skull(P)
    with ThreadPoolExecutor(4) as ex: list(ex.map(part, range(0, n[0], 4)))
    D = np.concatenate([D[:0:-1], D]); V, F, _, _ = marching_cubes(D, 0, spacing=(H,) * 3); V = V + lo - [(n[0] - 1) * H, 0, 0]
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); deg = np.bincount(E.ravel(), minlength=len(V))[:, None]
    for k in range(16):                                                                  # there and back, so nothing shrinks
        s = np.zeros_like(V); np.add.at(s, E[:, 0], V[E[:, 1]]); np.add.at(s, E[:, 1], V[E[:, 0]]); V = V + (.5 if k % 2 == 0 else -.52) * (s / deg - V) * (1 if k < 4 else S_(.004, .014, V[:, 2:]))      # her toes keep their grooves
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    lab = connected_components(coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), (len(V),) * 2))[1]; return keep(V, F, lab == np.bincount(lab).argmax())[:2]      # stray crumbs away


def normals(V, F): c = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); n = np.zeros_like(V); [np.add.at(n, F[:, i], c) for i in range(3)]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
def keep(V, F, ok): F = F[ok[F].all(1)]; u, i = np.unique(F, return_inverse=True); return V[u], i.reshape(-1, 3), u


if __name__ == "__main__":
    from scipy.spatial import cKDTree
    d = dict(np.load(sys.argv[1])); V, F = skin(); n = normals(V, F)
    if (n * (V - V.mean(0))).sum() < 0: F = F[:, ::-1]; n = -n
    hv, hf = d["V"].astype(float), d["F"]; s = cut(hv); near = s < .016; j = cKDTree(V).query(hv[near])[1]; gap = ((V[j] - hv[near]) * n[j]).sum(1); print("CAT neck: head and body skin differ by up to %.2f mm before laying on" % (np.abs(gap[s[near] < .004]).max() * 1000)); hv[near] += n[j] * (gap * S_(.016, .004, s[near]))[:, None]
    HV, HF, hu = keep(hv, hf, cut(hv) > -.004); BV, BF, _ = keep(V, F, cut(V) < .004); print("CAT body", len(BV), "points", len(BF), "triangles; head", len(HF), "; whole", V.min(0).round(3), V.max(0).round(3))
    d.update(V=HV.astype(np.float32), F=HF, AV=V.astype(np.float32), AF=F, BV=BV.astype(np.float32), BF=BF); np.savez(sys.argv[2], **d)

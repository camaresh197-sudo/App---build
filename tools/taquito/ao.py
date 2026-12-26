"""Stage 3 (inside Blender, for its ray caster): blender -b --factory-startup -P ao.py -- g.npz ao_K.npy K N   per-vertex ambient occlusion, share K of N. The hat never shades the body, so it can be hidden."""
import sys, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
src, dst, k, n = sys.argv[sys.argv.index("--") + 1:]; k, n = int(k), int(n); d = np.load(src); P = range(int(d["n"])); hat = [str(d[f"{i}_m"][0]) == "Taquito_hat" for i in P]
def tree(ids):
    V, F, o = [], [], 0
    for i in ids: V.append(d[f"{i}_V"]); F.append(d[f"{i}_F"] + o); o += len(V[-1])
    return BVHTree.FromPolygons(np.vstack(V).tolist(), np.vstack(F).tolist())
A, B = tree([i for i in P if not hat[i]]), tree(list(P)); m = 28; g = (np.arange(m) + .5) / m; r = np.sqrt(g); ph = np.arange(m) * 2.399963; D = np.stack([r * np.cos(ph), r * np.sin(ph), np.sqrt(1 - g)], 1); MAX = .22; out = []
for i in P:
    V, N = d[f"{i}_V"], d[f"{i}_N"]; T = B if hat[i] else A; a = np.ones(len(V)); ids = np.arange(k, len(V), n); X = np.cross(N, np.where(np.abs(N[:, 1:2]) < .9, (0, 1.0, 0), (1.0, 0, 0))); X /= np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9); Y = np.cross(N, X)
    for j in ids:
        o = Vector(V[j] + N[j] * .0016); s = 0.0
        for q in D[:, :1] * X[j] + D[:, 1:2] * Y[j] + D[:, 2:] * N[j]:
            h = T.ray_cast(o, Vector(q), MAX)[3]
            if h is not None: s += 1 - (h / MAX) ** .7
        a[j] = 1 - s / m
    out.append(a)
np.save(dst, np.concatenate(out))

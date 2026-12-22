"""Jeff's fingers bend where fingers bend. The first model's finger joints sat bunched at the knuckles (all three pinky joints within 1 mm), so no clip could make a fist or point (2026-12-22).
FJ = joints and fingertip of the left hand in the rest pose, glTF metres, measured on the mesh; the right hand is the mirror image. fluid.py moves the joints, and
  python3 hands.py mesh.glb OUT.glb     (after export.py, before splice.py) gives the hand, rings and nails the matching weights."""
import json, struct, sys
import numpy as np
FJ = {"index": ((.702, .838, .079), (.700, .803, .081), (.687, .781, .077), (.681, .757, .073)), "middle": ((.715, .844, .048), (.706, .799, .044), (.688, .777, .034), (.678, .755, .029)),
      "ring": ((.720, .842, .022), (.712, .811, .015), (.690, .798, .005), (.679, .777, -.004)), "pinky": ((.715, .851, -.004), (.718, .826, -.018), (.706, .814, -.025), (.697, .800, -.031))}
TIP = dict({k: v[3] for k, v in FJ.items()}, thumb=(.630, .803, .101))
def joints():
    return {"%s.%d.%s" % (f, k + 1, s): np.array(v[k]) * [1 if s == "L" else -1, 1, 1] for f, v in FJ.items() for k in range(3) for s in "LR"}


def main(src, out):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra, connected_components
    d = open(src, "rb").read(); n = struct.unpack("<I", d[12:16])[0]; G = json.loads(d[20:20 + n]); B = bytearray(d); o0 = 28 + n
    def acc(i):
        a = G["accessors"][i]; v = G["bufferViews"][a["bufferView"]]; k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]; t = {5126: "f4", 5123: "u2", 5121: "u1", 5125: "u4"}[a["componentType"]]
        assert not v.get("byteStride"); return np.frombuffer(B, t, a["count"] * k, o0 + v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)           # writable view on the file
    JN = [G["nodes"][j]["name"] for j in G["skins"][0]["joints"]]; JI = {x: i for i, x in enumerate(JN)}; NJ = len(JN); ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    me = [m for m in G["meshes"] if m["name"] == "Jeff"][0]
    for p in me["primitives"]:
        mat = G["materials"][p["material"]]["name"]
        if mat not in ("jeff_body", "jeff_cloth"): continue
        P = acc(p["attributes"]["POSITION"]); T = acc(p["indices"]).reshape(-1, 3); JA, WA = acc(p["attributes"]["JOINTS_0"]), acc(p["attributes"]["WEIGHTS_0"]); full = {5126: 1., 5123: 65535., 5121: 255.}[G["accessors"][p["attributes"]["WEIGHTS_0"]]["componentType"]]
        _, first, inv = np.unique(np.round(P, 5), axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); V = P[first].astype(float); F = inv[T]; E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E = E[E[:, 0] != E[:, 1]]
        L = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1) + 1e-9; g = coo_matrix((L, (E[:, 0], E[:, 1])), (len(V),) * 2).tocsr(); g = g.maximum(g.T); _, lab = connected_components(g)
        W = np.zeros((len(V), NJ))
        for k in range(4): np.add.at(W, (np.arange(len(V)), JA[first, k]), WA[first, k] / full)
        done = np.zeros(len(V), bool)
        for s, sx in (("L", 1), ("R", -1)):
            M = V * [sx, 1, 1]
            if mat == "jeff_cloth":                                                                 # rings ride on the first bone of their finger
                for c in np.unique(lab[(M[:, 0] > .68) & (M[:, 1] < .84) & (M[:, 1] > .8)]):
                    q = np.where(lab == c)[0]; ce = M[q].mean(0)
                    if len(q) not in (48, 70): continue
                    f = min(FJ, key=lambda f: np.linalg.norm(ce - (np.array(FJ[f][0]) * .7 + np.array(FJ[f][1]) * .3))); W[q] = 0; W[q, JI["%s.1.%s" % (f, s)]] = 1; done[q] = True; print("ring", f, s)
                continue
            c = lab[np.argmin(np.linalg.norm(M - TIP["middle"], axis=1))]; H = np.where(lab == c)[0]; seeds = [H[np.argmin(np.linalg.norm(M[H] - t, axis=1))] for t in TIP.values()]; own = dijkstra(g, indices=seeds)[:, H].argmin(0); names = list(TIP)
            FI = [JI["%s.%d.%s" % (f, k, s)] for f in FJ for k in (1, 2, 3)]; rest = W[H].copy(); rest[:, FI] = 0; lost = 1 - rest.sum(1); rest[:, JI["hand." + s]] += lost; N = rest.copy()             # the thumb and palm keep what they had
            for f, C in FJ.items():
                q = np.where(own == names.index(f))[0]; x = M[H[q]]; C = [np.array(C[0]) * 1.6 - np.array(C[1]) * .6] + [np.array(k) for k in C]; ln = [np.linalg.norm(b - a) for a, b in zip(C, C[1:])]; at = np.cumsum([-ln[0], ln[0], ln[1], ln[2]]); best = np.full(len(q), 9.); t = np.zeros(len(q))
                for k in range(4): u = (C[k + 1] - C[k]) / ln[k]; z = np.clip((x - C[k]) @ u, 0 if k else -.2, ln[k]); dd = np.linalg.norm(x - C[k] - z[:, None] * u, axis=1); m = dd < best; best[m] = dd[m]; t[m] = at[k] + z[m]
                a1, a2, a3 = ss(-.011, .011, t), ss(at[2] - .008, at[2] + .008, t), ss(at[3] - .007, at[3] + .007, t); N[q] = rest[q] * (1 - a1)[:, None]
                for k, a in ((1, a1 * (1 - a2)), (2, a1 * a2 * (1 - a3)), (3, a1 * a2 * a3)): N[q, JI["%s.%d.%s" % (f, k, s)]] += a
            sub = (g[H][:, H] > 0).astype(float); sub = sub.multiply(1 / np.maximum(sub.sum(1), 1)).tocsr()
            for _ in range(2): N = N * .55 + (sub @ N) * .45
            W[H] = N; done[H] = True
        W4 = np.argsort(-W, 1)[:, :4]; w4 = np.take_along_axis(W, W4, 1); w4 /= w4.sum(1, keepdims=True); k = done[inv]; w = w4[inv][k]
        if full > 1: w = np.round(w * full); w[:, 0] += full - w.sum(1)
        JA[k] = W4[inv][k]; WA[k] = w; print(mat, int(k.sum()), "vertices")
    open(out, "wb").write(B)


if __name__ == "__main__": main(sys.argv[1], sys.argv[2])

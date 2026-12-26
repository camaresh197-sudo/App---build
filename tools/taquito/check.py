"""python3 check.py MODEL.glb: rig, weights, uv, normals, every face shape and joint; prints faults only as numbers"""
import json, struct, sys, numpy as np
d = open(sys.argv[1], "rb").read(); n = struct.unpack("<I", d[12:16])[0]; G = json.loads(d[20:20 + n]); B = d[28 + n:]
DT = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}; NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
def raw(v, ct, c, k): o = G["bufferViews"][v]["byteOffset"]; return np.frombuffer(B, DT[ct], c * k, o).reshape(c, k)
def acc(i):
    a = G["accessors"][i]; k = NC[a["type"]]; x = raw(a["bufferView"], a["componentType"], a["count"], k).astype(float) if "bufferView" in a else np.zeros((a["count"], k))
    if "sparse" in a: s = a["sparse"]; x[raw(s["indices"]["bufferView"], 5125, s["count"], 1).ravel()] = raw(s["values"]["bufferView"], 5126, s["count"], k)
    return x / np.iinfo(DT[a["componentType"]]).max if a.get("normalized") else x
names = [G["nodes"][j]["name"] for j in G["skins"][0]["joints"]]; use = np.zeros(len(names))
for m in G["meshes"]:
    for p in m["primitives"]:
        at = p["attributes"]; V, N, W, J, U = (acc(at[k]) for k in ("POSITION", "NORMAL", "WEIGHTS_0", "JOINTS_0", "TEXCOORD_0")); F = acc(p["indices"]).astype(int).reshape(-1, 3); np.add.at(use, J.astype(int).ravel(), W.ravel())
        print(m["name"], G["materials"][p["material"]]["name"], "tris", len(F), "| weight sum err", round(abs(W.sum(1) - 1).max(), 5), "| normal length", round(np.linalg.norm(N, axis=1).min(), 3), "| uv", U.min().round(3), U.max().round(3), "| max index ok", F.max() < len(V))
        fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); ar = np.linalg.norm(fn, axis=1); fl = np.einsum("ij,ij->i", fn, N[F].mean(1)) < 0; print("   tiny tris", int((ar < 2e-9).sum()), "tris facing against their normals", int((fl & (ar > 1e-8)).sum()))
        for k, t in enumerate(p.get("targets", [])):
            P, Q = V + acc(t["POSITION"]), N + acc(t["NORMAL"]); l = np.linalg.norm(Q, axis=1); f2 = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); turn = np.einsum("ij,ij->i", f2, fn) < 0; big = ar > 1e-8; b = (np.einsum("ij,ij->i", f2, Q[F].mean(1)) < 0) & big & ~fl
            if (l < .5).any() or (turn & big).any() or b.any(): i = np.where(turn & big)[0]; print("   ", m["extras"]["targetNames"][k], "short normals", int((l < .5).sum()), "faces turned over", len(i), "against normal", int(b.sum()), "at", V[F[i]].mean((0, 1)).round(3) if len(i) else "")
print("bones", len(names), "without skin:", [n for n, u in zip(names, use) if u < 1])

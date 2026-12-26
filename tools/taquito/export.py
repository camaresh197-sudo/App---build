"""Stage 4: python3 export.py g.npz TEXDIR OUT.glb [ao_0.npy ...]"""
import sys, io, json, struct, numpy as np
from PIL import Image
from rig import *
g, tex, dst = np.load(sys.argv[1]), sys.argv[2], sys.argv[3]; ao = [np.load(p) for p in sys.argv[4:]]; n = int(g["n"]); BIN = bytearray(); acc, views = [], []
def view(raw, target=None):
    while len(BIN) % 4: BIN.append(0)
    views.append(dict(buffer=0, byteOffset=len(BIN), byteLength=len(raw), **({"target": target} if target else {}))); BIN.extend(raw); return len(views) - 1
CT = {"f": 5126, "I": 5125, "H": 5123, "B": 5121}
def A(x, ty, t, target=None, norm=False, mm=False):
    x = np.ascontiguousarray(x, dtype={"f": "<f4", "I": "<u4", "H": "<u2", "B": "u1"}[t]); acc.append(dict(bufferView=view(x.tobytes(), target), componentType=CT[t], count=len(x) if ty != "SCALAR" else x.size, type=ty, **({"normalized": True} if norm else {}), **({"min": x.min(0).tolist(), "max": x.max(0).tolist()} if mm else {}))); return len(acc) - 1
def sparse(x):
    i = np.where(np.abs(x).max(1) > 1e-6)[0]; q = dict(componentType=5126, count=len(x), type="VEC3", min=np.minimum(x.min(0), 0).astype("<f4").tolist(), max=np.maximum(x.max(0), 0).astype("<f4").tolist())
    if len(i): q["sparse"] = dict(count=len(i), indices=dict(bufferView=view(i.astype("<u4").tobytes()), componentType=5125), values=dict(bufferView=view(x[i].astype("<f4").tobytes())))
    acc.append(q); return len(acc) - 1
off = np.r_[0, np.cumsum([len(g[f"{i}_V"]) for i in range(n)])]; full = np.ones(off[-1])
for a in ao: full = np.minimum(full, a)
def nrm(V, F, w, nw):
    f = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); q = np.zeros((nw, 3))
    for k in range(3): np.add.at(q, w[F[:, k]], f)
    return (q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-12))[w]
keys = {k.split("_", 2)[2] for k in g.files if "_K_" in k}; ORDER = ["browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight", "cheekSquintLeft", "cheekSquintRight", "jawOpen", "mouthClose", "mouthDimpleLeft", "mouthDimpleRight", "mouthFrownLeft", "mouthFrownRight", "mouthFunnel", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthPressLeft", "mouthPressRight", "mouthPucker", "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper", "mouthSmileLeft", "mouthSmileRight", "mouthStretchLeft", "mouthStretchRight", "mouthUpperUpLeft", "mouthUpperUpRight", "noseSneerLeft", "noseSneerRight"]
assert keys == set(ORDER), keys ^ set(ORDER)
nodes = [dict(name="TaquitoRig", children=[1])] + [dict(name=b, translation=[float(v) for v in POS[b] - (POS[PAR[b]] if PAR[b] else 0)], children=[1 + BI[c] for c in BN if PAR[c] == b]) for b in BN]; nodes = [{k: v for k, v in q.items() if v != []} for q in nodes]
ibm = np.tile(np.eye(4), (NB, 1, 1)); ibm[:, 3, :3] = [-POS[b] for b in BN]; skin = dict(name="TaquitoRig", joints=[1 + i for i in range(NB)], skeleton=1, inverseBindMatrices=A(ibm.reshape(-1, 16), "MAT4", "f")); meshes = []; rep = []
for m in ("Taquito", "Taquito_face", "Taquito_hat"):
    pr = []; face = m == "Taquito_face"
    for mat in (0, 1):
        ids = [i for i in range(n) if str(g[f"{i}_m"][0]) == m and (str(g[f"{i}_m"][1]) == "BODY") == (mat == 0)]
        if not ids: continue
        o = np.r_[0, np.cumsum([len(g[f"{i}_V"]) for i in ids])]; cat = lambda k: np.concatenate([g[f"{i}_{k}"] for i in ids]); V, N, W, J_ = cat("V"), cat("N"), cat("W"), cat("J"); F = np.concatenate([g[f"{i}_F"] + o[k] for k, i in enumerate(ids)]); UV = []
        for i in ids:
            u, r = g[f"{i}_UV"].copy(), str(g[f"{i}_m"][1])
            if r == "BODY": u[:, 1] = 1 - u[:, 1]
            else: u = np.abs((u + 1) % 2 - 1) if (u > 1.01).any() else np.clip(u, 0, 1); x0, y0, x1, y1 = RECT[r]; u = np.c_[x0 + 6 + u[:, 0] * (x1 - x0 - 12), y0 + 6 + (1 - u[:, 1]) * (y1 - y0 - 12)] / 2048
            UV.append(u)
        c = np.concatenate([np.maximum(full[off[i]:off[i + 1]], dict(eye=1, teeth=.85, tongue=.80, mouth=.55).get(str(g[f'{i}_m'][1]), 1 if g[f'{i}_W'][:, 0].min() == 1 and BN[g[f'{i}_J'][0, 0]].startswith('lid') else 0)) for i in ids]); c = np.maximum(c, .84 * (np.minimum(np.linalg.norm(V - EYEC, axis=1), np.linalg.norm(V - EYEC * (-1, 1, 1), axis=1)) < .085)) if face and mat == 0 else c; c = np.clip(.22 + .78 * c ** 1.15, 0, 1); C4 = np.c_[c ** .92, c, c ** 1.06, np.ones(len(c))]; w16 = np.round(W * 65535).astype(int); w16[:, 0] += 65535 - w16.sum(1); used = np.where(w16 > 0, J_, 0)
        p = dict(attributes=dict(POSITION=A(V, "VEC3", "f", 34962, mm=True), NORMAL=A(N, "VEC3", "f", 34962), TEXCOORD_0=A(np.vstack(UV), "VEC2", "f", 34962), COLOR_0=A(np.round(C4 * 65535), "VEC4", "H", 34962, True), JOINTS_0=A(used, "VEC4", "B", 34962), WEIGHTS_0=A(w16, "VEC4", "H", 34962, True)), indices=A(F.ravel(), "SCALAR", "I", 34963), material=mat)
        if face:
            key = np.concatenate([np.full(len(g[f"{i}_V"]), k) for k, i in enumerate(ids)]); ex = np.concatenate([(np.round(g[f"{i}_V"] / 2e-5)) for i in ids]); d = {k: np.concatenate([g[f"{i}_K_{k}"] if f"{i}_K_{k}" in g.files else np.zeros((len(g[f"{i}_V"]), 3)) for i in ids]) for k in ORDER}; sig = np.c_[key, ex, np.round(d["jawOpen"] / 1e-4)]; _, w = np.unique(sig, axis=0, return_inverse=True); w = w.ravel(); nw = w.max() + 1; n0 = nrm(V, F, w, nw); p["targets"] = []
            for k in ORDER: dn = nrm(V + d[k], F, w, nw) - n0; dn[np.abs(dn).max(1) < .004] = 0; p["targets"].append(dict(POSITION=sparse(d[k]), NORMAL=sparse(dn)))
        pr.append(p); rep.append((m, "body" if mat == 0 else "cloth", len(F), len(V)))
    meshes.append(dict(name=m, primitives=pr, **(dict(weights=[0.0] * len(ORDER), extras=dict(targetNames=ORDER)) if face else {}))); nodes.append(dict(name=m, mesh=len(meshes) - 1, skin=0)); nodes[0]["children"].append(len(nodes) - 1)
imgs = []
for nme in ("body_albedo", "body_normal", "body_orm", "cloth_albedo", "cloth_normal", "cloth_orm"): b = io.BytesIO(); Image.open(f"{tex}/{nme}.png").convert("RGB").save(b, "JPEG", quality=95, subsampling=0); imgs.append(dict(name=nme, mimeType="image/jpeg", bufferView=view(b.getvalue())))
mt = lambda nme, k, ds: dict(name=nme, doubleSided=ds, normalTexture=dict(index=k + 1), occlusionTexture=dict(index=k + 2), pbrMetallicRoughness=dict(baseColorTexture=dict(index=k), metallicRoughnessTexture=dict(index=k + 2)))
G = dict(asset=dict(version="2.0", generator="tools/taquito"), scene=0, scenes=[dict(name="Scene", nodes=[0])], nodes=nodes, meshes=meshes, skins=[skin], accessors=acc, bufferViews=views, images=imgs, samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=33071)], textures=[dict(source=i, sampler=0) for i in range(6)], materials=[mt("taquito_body", 0, False), mt("taquito_cloth", 3, True)], buffers=[dict(byteLength=len(BIN) + (-len(BIN) % 4))])
j = json.dumps(G, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4); BIN += b"\0" * (-len(BIN) % 4); open(dst, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(BIN)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(BIN), b"BIN\0") + bytes(BIN))
for r in rep: print(*r)
print("tris", sum(r[2] for r in rep), "bones", NB, "MB", round((28 + len(j) + len(BIN)) / 1e6, 1))

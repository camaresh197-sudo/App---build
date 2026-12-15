"""Splice Blender-decimated hair arrays back into the original boss GLB (preserving everything else).
Usage: python splice_hair.py <orig.glb> <dec_prefix> <out.glb>
dec_prefix is the prefix passed to blender_decimate.py.
"""
import sys, os, copy, json, struct
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PRUNE = os.path.join(HERE, "prune_glb_morphs.py")
ns = {"__file__": PRUNE, "__name__": "prune_glb_morphs"}
exec(compile(open(PRUNE, encoding="utf-8").read(), PRUNE, "exec"), ns)
read_glb, write_glb, compact = ns["read_glb"], ns["write_glb"], ns["compact"]

TARGETS = {"Jeff_14_hair_blond2", "Jeff_15_hair_blond"}
orig, dec_prefix, outp = sys.argv[1], sys.argv[2], sys.argv[3]
doc, blob, rest = read_glb(orig)
blob = bytearray(blob)
skin = doc["skins"][0]
joint_nodes = skin["joints"]
name_to_joint = {}
for ji, ni in enumerate(joint_nodes):
    name_to_joint.setdefault(doc["nodes"][ni].get("name", ""), ji)


def add_view(data, target):
    while len(blob) % 4:
        blob.append(0)
    off = len(blob)
    blob.extend(data)
    doc["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(data), "target": target})
    return len(doc["bufferViews"]) - 1


def add_acc(arr, comp, typ, target, minmax=False):
    a = {"bufferView": add_view(arr.tobytes(), target), "componentType": comp, "count": len(arr), "type": typ}
    if minmax:
        a["min"] = [float(x) for x in arr.min(axis=0)]
        a["max"] = [float(x) for x in arr.max(axis=0)]
    doc["accessors"].append(a)
    return len(doc["accessors"]) - 1

stats = {}
for node in doc["nodes"]:
    if "mesh" not in node:
        continue
    mname = doc["meshes"][node["mesh"]].get("name", "")
    if mname not in TARGETS:
        continue
    prim = doc["meshes"][node["mesh"]]["primitives"][0]
    d = np.load(os.path.join(os.path.dirname(dec_prefix), os.path.basename(dec_prefix) + "_" + mname + ".npz"), allow_pickle=False)
    pos, ji, jw, tri_v, tri_n, tri_uv = d["pos"], d["ji"], d["jw"], d["tri_v"], d["tri_n"], d["tri_uv"]
    vg_names = [str(x) for x in d["vg_names"]]
    # map blender vertex-group index -> original skin joint index
    g2j = np.zeros(len(vg_names), np.int32)
    missing = []
    for g, nm in enumerate(vg_names):
        if nm in name_to_joint:
            g2j[g] = name_to_joint[nm]
        else:
            missing.append(nm); g2j[g] = 0
    if missing:
        raise RuntimeError("unmapped bones: %s" % missing)
    ji_orig = g2j[ji]
    # corner dedupe
    ncorner = len(tri_v)
    vbytes = tri_v.astype(np.int64)
    key = np.concatenate([vbytes[:, None], tri_n.view(np.uint32), tri_uv.view(np.uint32)], axis=1)  # (C, 7)
    _, first_idx, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    # np.unique sorts; first_idx maps unique->corner. Stable order not needed.
    inv = inv.reshape(-1)
    src_v = tri_v[first_idx]
    # Blender Z-up -> glTF Y-up: (x, y, z)_blender -> (x, z, -y)_gltf
    def b2g(a):
        out = np.empty_like(a)
        out[:, 0] = a[:, 0]; out[:, 1] = a[:, 2]; out[:, 2] = -a[:, 1]
        return out
    out_pos = b2g(pos[src_v]).astype(np.float32)
    out_nrm = b2g(tri_n[first_idx]).astype(np.float32)
    out_uv = tri_uv[first_idx].astype(np.float32)
    out_j = ji_orig[src_v].astype(np.uint16)
    out_w = jw[src_v].astype(np.float32)
    # renormalize weights after dedupe (they were normalized per source vertex)
    s = out_w.sum(axis=1, keepdims=True); s[s == 0] = 1.0
    out_w = out_w / s
    # drop degenerate tris
    tri = inv.reshape(-1, 3)
    ok = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])
    tri = tri[ok]
    # normals to unit
    nl = np.linalg.norm(out_nrm, axis=1, keepdims=True); nl[nl == 0] = 1.0
    out_nrm = (out_nrm / nl).astype(np.float32)
    nv = len(out_pos)
    idx_dtype = np.uint16 if nv <= 65535 else np.uint32
    idx_arr = tri.astype(idx_dtype).reshape(-1)
    ai_pos = add_acc(out_pos, 5126, "VEC3", 34962, minmax=True)
    ai_nrm = add_acc(out_nrm, 5126, "VEC3", 34962)
    ai_uv = add_acc(out_uv, 5126, "VEC2", 34962)
    ai_j = add_acc(out_j, 5123, "VEC4", 34962)
    ai_w = add_acc(out_w, 5126, "VEC4", 34962)
    ai_i = add_acc(idx_arr, 5123 if idx_dtype == np.uint16 else 5125, "SCALAR", 34963)
    prim["attributes"] = {"POSITION": ai_pos, "NORMAL": ai_nrm, "TEXCOORD_0": ai_uv, "JOINTS_0": ai_j, "WEIGHTS_0": ai_w}
    prim["indices"] = ai_i
    stats[mname] = {"verts": nv, "tris": len(tri), "corners": ncorner, "idx_dtype": str(idx_dtype)}
    print(mname, stats[mname], "bounds", out_pos.min(axis=0), out_pos.max(axis=0))

blob = compact(doc, blob, print)
# fix buffer byte length in doc
doc["buffers"][0]["byteLength"] = len(blob)
write_glb(outp, doc, blob, rest)
print("wrote", outp, os.path.getsize(outp), "bytes")

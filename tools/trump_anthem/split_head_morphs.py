"""Speed up the Trump model in Godot's GL Compatibility vertex shader: split the big morph-targeted head skin
primitive into buckets of triangles that only carry the blend shapes that actually move them (static
skull/hairline bucket carries none, mouth bucket ~8 shapes, eyes 3, brows 3, cheeks 2 ...). Same
geometry/materials/skin, extra MeshInstance nodes named `head_0_skin_b*`; Godot's anthem.gd face driver maps
blend shapes by name so it picks them up automatically. K=32 buckets since the 2026-12-18 1M-tri model
(was 12 for the 511k-tri model).
Usage: python tools/trump_anthem/split_head_morphs.py <trump_anthem.glb>"""
import os, sys, json, struct, collections, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "boss_duet")))
import prune_glb_morphs as P

def log(*a): print(*a, flush=True)

EPS = 0.0002
K_BUCKETS = 32
MIN_WORK = 3000            # verts * targets: split every head material primitive that does real morph work
                           # (was 300000, which left head_4_skin_crease/lips/mouth_inner/shadow/age_spot unsplit:
                           #  2026-12-18 merged v2 model carried 768k vertex-target work -> intro 166 fps)

CT_NP = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8, 5120: np.int8, 5122: np.int16}
CT_GL = {np.float32: 5126, np.uint16: 5123, np.uint32: 5125, np.uint8: 5121}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

def read_acc(doc, blob, ai):
    a = doc["accessors"][ai]
    n = a["count"]; comps = NCOMP[a["type"]]; dt = np.dtype(CT_NP[a["componentType"]])
    if "bufferView" in a:
        bv = doc["bufferViews"][a["bufferView"]]
        off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = bv.get("byteStride", 0) or (dt.itemsize * comps)
        raw = np.frombuffer(blob, dtype=np.uint8, count=n * stride, offset=off).reshape(n, stride)
        arr = raw[:, : dt.itemsize * comps].copy().view(dt).reshape(n, comps).astype(dt, copy=True)
    else:
        arr = np.zeros((n, comps), dtype=dt)
    sp = a.get("sparse")
    if sp:
        cnt = sp["count"]
        ib = doc["bufferViews"][sp["indices"]["bufferView"]]
        idt = np.dtype(CT_NP[sp["indices"]["componentType"]])
        idx = np.frombuffer(blob, dtype=idt, count=cnt, offset=ib.get("byteOffset", 0)).astype(np.int64)
        vb = doc["bufferViews"][sp["values"]["bufferView"]]
        vals = np.frombuffer(blob, dtype=dt, count=cnt * comps, offset=vb.get("byteOffset", 0)).reshape(cnt, comps)
        arr[idx] = vals
    return arr

class Builder:
    def __init__(self, doc, blob):
        self.doc = doc; self.buf = bytearray(blob)
    def add_view(self, data, target=None):
        while len(self.buf) % 4: self.buf.append(0)
        off = len(self.buf); self.buf.extend(data)
        bv = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target is not None: bv["target"] = target
        self.doc["bufferViews"].append(bv)
        return len(self.doc["bufferViews"]) - 1
    def add_acc(self, arr, atype, gltype=None, normalized=None, minmax=False, target=None):
        arr = np.ascontiguousarray(arr)
        if gltype is None: gltype = CT_GL[arr.dtype.type]
        data = arr.astype(arr.dtype.newbyteorder("<"), copy=False).tobytes()
        view = self.add_view(data, target)
        acc = {"bufferView": view, "componentType": gltype, "count": int(arr.shape[0]), "type": atype}
        if normalized is not None: acc["normalized"] = bool(normalized)
        if minmax:
            acc["min"] = [float(x) for x in arr.min(axis=0)]
            acc["max"] = [float(x) for x in arr.max(axis=0)]
        self.doc["accessors"].append(acc)
        return len(self.doc["accessors"]) - 1

def split_mesh(doc, blob, builder, mi):
    m = doc["meshes"][mi]; p = m["primitives"][0]
    names = m.get("extras", {}).get("targetNames", [])
    targets = p.get("targets", [])
    if not targets or len(m["primitives"]) != 1: return []
    pos = read_acc(doc, blob, p["attributes"]["POSITION"])
    nv = len(pos)
    if nv * len(targets) < MIN_WORK: return []
    tpos = [read_acc(doc, blob, t["POSITION"]) for t in targets]
    vmask = np.zeros(nv, dtype=np.int64)
    for ti, tp in enumerate(tpos):
        mag = np.linalg.norm(tp, axis=1)
        vmask |= ((mag > EPS).astype(np.int64) << ti)
    idx = read_acc(doc, blob, p["indices"]).reshape(-1, 3).astype(np.int64)
    raw_idx_type = idx.dtype
    tmask = vmask[idx[:, 0]] | vmask[idx[:, 1]] | vmask[idx[:, 2]]
    counts = collections.Counter(tmask.tolist())
    total_tris = len(tmask)
    # buckets: static first, then the most frequent triangle masks
    buckets = []         # [mask]
    if 0 in counts: buckets.append(0)
    # adaptive bucket count: small primitives (lips, creases, inner mouth) need fewer buckets than the big skin
    k_use = max(3, min(K_BUCKETS, nv // 90))
    top = [mask for mask, _ in counts.most_common() if mask != 0][:k_use]
    # avoid creating a bucket whose mask is a subset of an already chosen one? keep simple, all top
    for mk in top:
        if mk not in buckets: buckets.append(mk)
    tri_bucket = np.full(total_tris, -1, dtype=np.int32)
    bcount = [0] * len(buckets)
    exact = {mk: bi for bi, mk in enumerate(buckets)}
    for mk, bi in exact.items():
        sel = (tmask == mk); tri_bucket[sel] = bi; bcount[bi] = int(sel.sum())
    # assign remaining masks to the cheapest bucket (extra bits weighed by how many tris they would slow down)
    for mk, c in counts.most_common():
        if mk in exact: continue
        best = 0; best_cost = None
        for bi, bm in enumerate(buckets):
            add = bin(mk & ~bm).count("1")
            cost = add * (bcount[bi] + c) * 1000 + bin(bm | mk).count("1") * c
            if best_cost is None or cost < best_cost:
                best_cost = cost; best = bi
        buckets[best] |= mk
        sel = (tmask == mk); tri_bucket[sel] = best; bcount[best] += int(sel.sum())
    # build the new primitives / meshes
    out_meshes = []
    total_v = 0; work_old = nv * len(targets); work_new = 0
    for bi, bm in enumerate(buckets):
        tris = idx[tri_bucket == bi]
        if len(tris) == 0: continue
        used = np.unique(tris)
        remap = np.full(nv, -1, dtype=np.int64); remap[used] = np.arange(len(used))
        attrs = {}
        for k, ai in p["attributes"].items():
            a = doc["accessors"][ai]; arr = read_acc(doc, blob, ai)[used]
            attrs[k] = builder.add_acc(arr, a["type"], gltype=a["componentType"], normalized=a.get("normalized"), minmax=(k == "POSITION"))
        lids = remap[tris]
        if len(used) <= 65535:
            ind_arr = lids.astype(np.uint16); ictype = 5123
        else:
            ind_arr = lids.astype(np.uint32); ictype = 5125
        ind_ai = builder.add_acc(ind_arr.reshape(-1, 1), "SCALAR", gltype=ictype)
        # target bits in this bucket
        bits = [ti for ti in range(len(targets)) if (bm >> ti) & 1]
        new_targets = []; tnames = []
        for ti in bits:
            arr = tpos[ti][used]
            new_targets.append({"POSITION": builder.add_acc(arr, "VEC3")})
            tnames.append(names[ti] if ti < len(names) else "shape_%d" % ti)
        prim = {"attributes": attrs, "indices": ind_ai, "material": p["material"]}
        if p.get("mode") is not None: prim["mode"] = p["mode"]
        if new_targets: prim["targets"] = new_targets
        nm = {"name": m["name"] + ("_b%d" % bi if bi > 0 else ""), "primitives": [prim]}
        if "extras" not in nm:
            nm["extras"] = {}
        nm["extras"]["targetNames"] = tnames
        out_meshes.append((bi, nm, len(used), len(tris), len(bits)))
        total_v += len(used); work_new += len(used) * len(bits)
    # replace mesh and clone the node for extra buckets
    node_i = next(i for i, nd in enumerate(doc["nodes"]) if nd.get("mesh") == mi)
    parent_i = next(i for i, nd in enumerate(doc["nodes"]) if node_i in nd.get("children", []))
    node0 = doc["nodes"][node_i]
    bi0, nm0, *_ = out_meshes[0]
    doc["meshes"][mi] = nm0
    for (bi, nm, nvert, ntri, ntgt) in out_meshes[1:]:
        doc["meshes"].append(nm); new_mi = len(doc["meshes"]) - 1
        nn = dict(node0); nn["mesh"] = new_mi; nn["name"] = node0["name"] + "_b%d" % bi
        doc["nodes"].append(nn); new_ni = len(doc["nodes"]) - 1
        doc["nodes"][parent_i].setdefault("children", []).append(new_ni)
    log("SPLIT mesh %d %s: %d verts x %d targets (%d work) -> %d buckets, %d verts, %d work (%.1fx less); tris %d" % (
        mi, m["name"], nv, len(targets), work_old, len(out_meshes), total_v, work_new, work_old / max(1, work_new), total_tris))
    for (bi, nm, nvert, ntri, ntgt) in out_meshes:
        log("   bucket %s: %d verts, %d tris, %d targets %s" % (nm["name"], nvert, ntri, ntgt, nm["extras"]["targetNames"][:8]))

def main(path):
    doc, blob, rest = P.read_glb(path)
    builder = Builder(doc, blob)
    for mi in range(len(doc["meshes"])):
        split_mesh(doc, blob, builder, mi)
    doc["buffers"][0]["byteLength"] = len(builder.buf)
    out_blob = P.compact(doc, bytes(builder.buf), log)
    P.write_glb(path, doc, out_blob, rest)
    log("wrote", path, round(os.path.getsize(path) / 1e6, 2), "MB")

if __name__ == "__main__":
    for p in sys.argv[1:]:
        main(p)

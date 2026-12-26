#!/usr/bin/env python3
"""Roll back the 71c5966 face/hair regression while keeping the audit fixes.

Input:  OLD = 6e971f0 v5 trump_anthem.glb (natural MakeHuman vertex-colour
              face, white-material brows tinted by COLOR_0, BLEND hair cards)
        NEW = 71c5966 trump_anthem.glb (welded head, tie spring, jaw/brow, perf)
Output: NEW with the v5 look restored:
  - head_skin / brow / eye primitives get the v5 COLOR_0 vertex colours back
    (nearest-vertex transfer; head_face exact, decimated head_static nearest)
  - head_skin drops the flat procedural orange albedo/ORM texture
  - brow material back to white/rough 0.70/doubleSided (COLOR_0 tints it)
  - hair_cards back to BLEND with the v5 hair texture; hair_under v5 colour,
    roughness and doubleSided
  - keeps suit/tie normal+ORM textures, tie spring skinning, jaw/brow anim
    boosts, quaternion fixes, welded head meshes, smoothed weights, perf trims
  - compacts the GLB buffer and declares extensionsUsed properly

Usage: python restore_v5_look.py OLD.glb NEW.glb OUT.glb
"""
import json
import struct
import sys

import numpy as np
from scipy.spatial import cKDTree

COLOR_MATS = ("head_skin", "brow", "eye")


def load_glb(path):
    b = open(path, "rb").read()
    magic, ver, total = struct.unpack_from("<4sII", b, 0)
    assert magic == b"glTF" and ver == 2
    jl, jtype = struct.unpack_from("<II", b, 12)
    j = json.loads(b[20:20 + jl])
    off = 20 + jl
    bl, btype = struct.unpack_from("<II", b, off)
    blob = b[off + 8:off + 8 + bl]
    return j, blob


def img_bytes(j, blob, img_index):
    bv = j["bufferViews"][j["images"][img_index]["bufferView"]]
    o = bv.get("byteOffset", 0)
    return blob[o:o + bv["byteLength"]]


def read_acc(j, blob, idx):
    a = j["accessors"][idx]
    assert "bufferView" in a, "sparse accessor unsupported"
    bv = j["bufferViews"][a["bufferView"]]
    o = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    ct = a["componentType"]
    ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    dt = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16,
          5125: np.uint32, 5126: np.float32}[ct]
    stride = bv.get("byteStride")
    itemsize = np.dtype(dt).itemsize * ncomp
    cnt = a["count"]
    if stride and stride != itemsize:
        out = np.empty((cnt, ncomp), dtype=np.float32)
        for i in range(cnt):
            out[i] = np.frombuffer(blob, dtype=dt, count=ncomp, offset=o + i * stride)
    else:
        out = np.frombuffer(blob, dtype=dt, count=cnt * ncomp, offset=o).reshape(cnt, ncomp)
    out = out.astype(np.float32) if dt != np.float32 else out.copy()
    if a.get("normalized"):
        out /= float(np.iinfo(dt).max)
    return out, a["type"]


def collect_old_colors(jo, bo):
    clouds = {}
    for me in jo["meshes"]:
        for pr in me["primitives"]:
            mat = jo["materials"][pr["material"]]["name"]
            if mat not in COLOR_MATS or "COLOR_0" not in pr["attributes"]:
                continue
            pos, _ = read_acc(jo, bo, pr["attributes"]["POSITION"])
            col, ctype = read_acc(jo, bo, pr["attributes"]["COLOR_0"])
            assert ctype == "VEC3"
            c = clouds.setdefault(mat, ([], []))
            c[0].append(pos)
            c[1].append(col[:, :3])
    return {m: (np.concatenate(ps), np.concatenate(cs)) for m, (ps, cs) in clouds.items()}


def main():
    old_path, new_path, out_path = sys.argv[1:4]
    jo, bo = load_glb(old_path)
    jn, bn = load_glb(new_path)
    blob = bytearray(bn)
    bvs = [dict(bv) for bv in jn["bufferViews"]]
    accs = list(jn["accessors"])

    def add_bv(data, target=None):
        while len(blob) % 4:
            blob.append(0)
        off = len(blob)
        blob.extend(data)
        bv = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target is not None:
            bv["target"] = target
        bvs.append(bv)
        return len(bvs) - 1

    def add_color_acc(col):
        bv = add_bv(np.ascontiguousarray(col.astype("<f4")).tobytes())
        accs.append({"bufferView": bv, "componentType": 5126, "count": int(len(col)), "type": "VEC3"})
        return len(accs) - 1

    # ---- 1. vertex colour transfer from v5 --------------------------------
    clouds = collect_old_colors(jo, bo)
    trees = {m: cKDTree(p) for m, (p, c) in clouds.items()}
    for me in jn["meshes"]:
        for pr in me["primitives"]:
            mat = jn["materials"][pr["material"]]["name"]
            if mat not in clouds:
                continue
            pos, _ = read_acc(jn, bn, pr["attributes"]["POSITION"])
            dist, idx = trees[mat].query(pos)
            col = clouds[mat][1][idx]
            pr["attributes"]["COLOR_0"] = add_color_acc(col)
            print("COLOR_0 %-9s %-24s verts=%6d max_d=%.5f mean_d=%.6f"
                  % (mat, me.get("name", ""), len(pos), float(dist.max()), float(dist.mean())))
            if mat in ("brow", "eye"):
                assert dist.max() < 1e-4, (mat, float(dist.max()))

    # ---- 2. materials: v5 face/brow/hair look -----------------------------
    for m in jn["materials"]:
        n = m["name"]
        pbr = m.setdefault("pbrMetallicRoughness", {})
        if n == "head_skin":
            m.pop("normalTexture", None)
            m.pop("occlusionTexture", None)
            m["pbrMetallicRoughness"] = {
                "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                "metallicFactor": 0.0,
                "roughnessFactor": 0.6499999761581421,
            }
            m["doubleSided"] = False
        elif n == "brow":
            m["pbrMetallicRoughness"] = {
                "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                "metallicFactor": 0.0,
                "roughnessFactor": 0.699999988079071,
            }
            m["doubleSided"] = True
        elif n == "hair_cards":
            m["alphaMode"] = "BLEND"
            m.pop("alphaCutoff", None)
            m["doubleSided"] = True
            pbr["roughnessFactor"] = 0.6800000071525574
        elif n == "hair_under":
            pbr["baseColorFactor"] = [0.4755528758689457, 0.3089740699358306, 0.1250634546049409, 1.0]
            pbr["roughnessFactor"] = 0.7200000286102295
            m["doubleSided"] = True

    # ---- 3. images/textures: v5 hair + suit/tie maps; drop head maps ------
    images = []
    textures = []
    old_new_tex = {}

    def add_image(name, data):
        bv = add_bv(data)
        images.append({"name": name, "mimeType": "image/png", "bufferView": bv})
        textures.append({"sampler": 0, "source": len(images) - 1})
        return len(images) - 1

    old_new_tex[0] = add_image("hair_cards_tex_final", img_bytes(jo, bo, 0))
    for tex_idx, name in ((3, "trump_suit_normal"), (4, "trump_suit_orm"),
                          (5, "trump_tie_normal"), (6, "trump_tie_orm")):
        old_new_tex[tex_idx] = add_image(name, img_bytes(jn, bn, tex_idx))

    for m in jn["materials"]:
        for key in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            if key in m and "index" in m[key]:
                m[key]["index"] = old_new_tex[m[key]["index"]]
        pbr = m.get("pbrMetallicRoughness", {})
        for key in ("baseColorTexture", "metallicRoughnessTexture"):
            t = pbr.get(key)
            if t and "index" in t:
                t["index"] = old_new_tex[t["index"]]

    # ---- 4. extensionsUsed ------------------------------------------------
    used_ext = set()
    for m in jn["materials"]:
        for e in m.get("extensions", {}):
            used_ext.add(e)
    if used_ext:
        jn["extensionsUsed"] = sorted(used_ext)
    else:
        jn.pop("extensionsUsed", None)

    # ---- 5. compact bufferViews ------------------------------------------
    used = set()
    for a in accs:
        if "bufferView" in a:
            used.add(a["bufferView"])
        if "sparse" in a:
            used.add(a["sparse"]["indices"]["bufferView"])
            used.add(a["sparse"]["values"]["bufferView"])
    for im in images:
        used.add(im["bufferView"])
    new_blob = bytearray()
    new_bvs = []
    remap = {}
    for i, bv in enumerate(bvs):
        if i not in used:
            continue
        o = bv.get("byteOffset", 0)
        data = blob[o:o + bv["byteLength"]]
        while len(new_blob) % 4:
            new_blob.append(0)
        nb = dict(bv)
        nb["buffer"] = 0
        nb["byteOffset"] = len(new_blob)
        remap[i] = len(new_bvs)
        new_bvs.append(nb)
        new_blob.extend(data)
    for a in accs:
        if "bufferView" in a:
            a["bufferView"] = remap[a["bufferView"]]
        if "sparse" in a:
            a["sparse"]["indices"]["bufferView"] = remap[a["sparse"]["indices"]["bufferView"]]
            a["sparse"]["values"]["bufferView"] = remap[a["sparse"]["values"]["bufferView"]]
    for im in images:
        im["bufferView"] = remap[im["bufferView"]]
    jn["accessors"] = accs
    jn["bufferViews"] = new_bvs
    jn["images"] = images
    jn["textures"] = textures
    jn["buffers"] = [{"byteLength": len(new_blob)}]

    # ---- 6. write GLB -----------------------------------------------------
    jbytes = json.dumps(jn, separators=(",", ":")).encode("utf-8")
    while len(jbytes) % 4:
        jbytes += b" "
    while len(new_blob) % 4:
        new_blob.append(0)
    total = 12 + 8 + len(jbytes) + 8 + len(new_blob)
    with open(out_path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<II", len(jbytes), 0x4E4F534A))
        f.write(jbytes)
        f.write(struct.pack("<II", len(new_blob), 0x004E4942))
        f.write(new_blob)
    print("wrote", out_path, total, "bytes")


if __name__ == "__main__":
    main()

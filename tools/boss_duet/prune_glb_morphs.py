"""Prune dead morph targets from the boss GLBs, split primitives, and compact the binary.

Godot's GL Compatibility renderer evaluates every morph target of a surface in the vertex
shader, even targets that are all zeros on that primitive. Blender exports every shape key
of the source mesh onto every primitive:

  Jeff     main   231k tris, 26 prims, 2 shapes: only 7 prims have any real delta (the rest,
                  including 173k tris of hair, carry zero 'drool'/'spread' deltas)
  Jeff     face    53k tris, 10 prims, 53 shapes: teeth/gums have 3 real shapes, brow 5,
                  hair 18, lash 14, lips/mouth 30, blush 9 ...
  Jeff     stain   13k tris,  2 prims, 2 shapes
  Patrick  body   140k tris, 20 prims, 52 shapes: only the skin prim has real deltas (8 of 52);
                  the other 19 prims (lips, mouth, teeth, clothes, hair ...) carry all-zero
                  targets

Splitting a primitive into its own mesh lets that mesh declare only the shapes that really
move it, so the shader loops over a fraction of the targets.  Displacements below the
threshold are float noise (Blender writes ~1e-7 m zero keys), about 0.01 mm at the default
1e-5 m threshold: geometry, skin weights, materials, skeleton, nodes' transforms and all
animations are unchanged.

DEAD_SHAPES are the ARKit shapes boss.gd never drives for that character (derived from its
AK_J / AK_P maps, the lipsync JSONs' `shapes` lists and `_face()` calls).  They have no
visible effect today; if boss.gd starts driving a new shape, remove it from that set and
rebuild.  Pass --keep-unused to skip this step.

Finally unused bufferViews/accessors (the pruned sparse morph data and old meshes) are
dropped and the BIN chunk compacted; no imported resource changes.

Usage: python tools/boss_duet/prune_glb_morphs.py [glb ...] [--threshold 1e-5] [--keep-unused]
(no files = the two boss GLBs next to the repo root).
"""
import copy
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DEFAULT = [os.path.join(ROOT, "godot", "hula", "art", "jeff_boss.glb"),
           os.path.join(ROOT, "godot", "hula", "art", "patrick.glb")]
CT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

DEAD_SHAPES = {
    "jeff": {"eyeLookDownLeft", "eyeLookDownRight", "eyeLookUpLeft", "eyeLookUpRight",
             "jawForward", "jawLeft", "jawRight", "mouthLeft", "mouthRight",
             "cheekPuff", "tongueOut"},
    "patrick": {"cheekPuff", "jawForward", "jawLeft", "jawRight", "mouthLeft",
                "mouthRight", "noseSneerRight"},
}


def read_glb(path):
    with open(path, "rb") as f:
        magic, ver, total = struct.unpack("<4sII", f.read(12))
        if magic != b"glTF" or ver != 2:
            raise ValueError("%s: not a glTF 2 binary" % path)
        jlen, jtype = struct.unpack("<II", f.read(8))
        if jtype != 0x4E4F534A:
            raise ValueError("%s: first chunk is not JSON" % path)
        doc = json.loads(f.read(jlen))
        blen, btype = struct.unpack("<II", f.read(8))
        if btype != 0x004E4942:
            raise ValueError("%s: second chunk is not BIN" % path)
        blob = f.read(blen)
        rest = f.read()
    return doc, blob, rest


def write_glb(path, doc, blob, rest=b""):
    payload = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    payload += b" " * ((4 - len(payload) % 4) % 4)
    binpad = blob + b"\x00" * ((4 - len(blob) % 4) % 4)
    total = 12 + 8 + len(payload) + 8 + len(binpad) + len(rest)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<II", len(payload), 0x4E4F534A))
        f.write(payload)
        f.write(struct.pack("<II", len(binpad), 0x004E4942))
        f.write(binpad)
        f.write(rest)
    os.replace(tmp, path)


def accessor_maxabs(doc, blob, ai, cache):
    """Largest absolute component in an accessor (sparse or dense), cached per accessor."""
    if ai in cache:
        return cache[ai]
    a = doc["accessors"][ai]
    ct = a["componentType"]
    fmt, sz = CT[ct]
    nc = NC[a["type"]]
    mx = 0.0

    def scan(view_i, off, count, stride):
        nonlocal mx
        v = doc["bufferViews"][view_i]
        base = v.get("byteOffset", 0) + off
        for i in range(count):
            vals = struct.unpack_from("<" + fmt * nc, blob, base + i * stride)
            for x in vals:
                ax = abs(x)
                if ax > mx:
                    mx = ax

    elem = sz * nc
    if "bufferView" in a:
        v = doc["bufferViews"][a["bufferView"]]
        scan(a["bufferView"], a.get("byteOffset", 0), a["count"], v.get("byteStride", elem) or elem)
    sp = a.get("sparse")
    if sp:
        bv = sp["values"]
        scan(bv["bufferView"], bv.get("byteOffset", 0), sp["count"], elem)
    cache[ai] = mx
    return mx


def target_maxabs(doc, blob, target, cache):
    return max(accessor_maxabs(doc, blob, ai, cache) for ai in target.values())


def sanitize(name):
    keep = "".join(c if (c.isalnum() or c in "_-. ") else "_" for c in str(name))
    return keep.strip() or "part"


def compact(doc, blob, log):
    """Drop unreferenced accessors/bufferViews and rebuild the BIN chunk tight."""
    used_acc = set()

    def add(ai):
        used_acc.add(ai)

    for m in doc.get("meshes", []):
        for p in m.get("primitives", []):
            for a in p.get("attributes", {}).values():
                add(a)
            if "indices" in p:
                add(p["indices"])
            for t in p.get("targets", []):
                for a in t.values():
                    add(a)
    for s in doc.get("skins", []):
        if "inverseBindMatrices" in s:
            add(s["inverseBindMatrices"])
    for an in doc.get("animations", []):
        for sm in an.get("samplers", []):
            add(sm["input"])
            add(sm["output"])

    used_bv = set()

    def walk_refs(node):
        # every bufferView reference outside the accessors table (images etc.)
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "bufferView" and isinstance(v, int):
                    used_bv.add(v)
                else:
                    walk_refs(v)
        elif isinstance(node, list):
            for x in node:
                walk_refs(x)

    for ai in used_acc:
        a = doc["accessors"][ai]
        if "bufferView" in a:
            used_bv.add(a["bufferView"])
        sp = a.get("sparse")
        if sp:
            used_bv.add(sp["indices"]["bufferView"])
            used_bv.add(sp["values"]["bufferView"])
    other = {k: v for k, v in doc.items() if k != "accessors"}
    walk_refs(other)

    bvs = doc["bufferViews"]
    new_blob = bytearray()
    bv_map = {}
    new_bvs = []
    for old_i in sorted(used_bv):
        v = copy.deepcopy(bvs[old_i])
        b = v.get("buffer", 0)
        if b != 0:
            raise ValueError("multi-buffer GLB not supported")
        off = v.get("byteOffset", 0)
        ln = v["byteLength"]
        while len(new_blob) % 4:
            new_blob.append(0)
        v["byteOffset"] = len(new_blob)
        v["buffer"] = 0
        new_blob += blob[off:off + ln]
        bv_map[old_i] = len(new_bvs)
        new_bvs.append(v)

    acc_map = {}
    new_accs = []
    for old_i in sorted(used_acc):
        a = copy.deepcopy(doc["accessors"][old_i])
        if "bufferView" in a:
            a["bufferView"] = bv_map[a["bufferView"]]
        sp = a.get("sparse")
        if sp:
            sp["indices"]["bufferView"] = bv_map[sp["indices"]["bufferView"]]
            sp["values"]["bufferView"] = bv_map[sp["values"]["bufferView"]]
        acc_map[old_i] = len(new_accs)
        new_accs.append(a)

    # remap accessor references in meshes / skins / animations
    for m in doc.get("meshes", []):
        for p in m.get("primitives", []):
            p["attributes"] = {k: acc_map[a] for k, a in p.get("attributes", {}).items()}
            if "indices" in p:
                p["indices"] = acc_map[p["indices"]]
            if "targets" in p:
                for t in p["targets"]:
                    for k in list(t.keys()):
                        t[k] = acc_map[t[k]]
    for s in doc.get("skins", []):
        if "inverseBindMatrices" in s:
            s["inverseBindMatrices"] = acc_map[s["inverseBindMatrices"]]
    for an in doc.get("animations", []):
        for sm in an.get("samplers", []):
            sm["input"] = acc_map[sm["input"]]
            sm["output"] = acc_map[sm["output"]]

    def remap_bv(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "bufferView" and isinstance(v, int):
                    node[k] = bv_map[v]
                else:
                    remap_bv(v)
        elif isinstance(node, list):
            for x in node:
                remap_bv(x)

    for k in list(doc.keys()):
        if k not in ("accessors", "bufferViews"):
            remap_bv(doc[k])
    doc["accessors"] = new_accs
    doc["bufferViews"] = new_bvs
    doc["buffers"] = [{"byteLength": len(new_blob)}]
    log("    compact: accessors %d -> %d, bufferViews %d -> %d, BIN %d -> %d bytes" % (
        len(acc_map), len(new_accs), len(bv_map), len(new_bvs), len(blob), len(new_blob)))
    return bytes(new_blob)


def prune_file(path, threshold, keep_unused, log=print):
    doc, blob, rest = read_glb(path)
    base = os.path.basename(path).lower()
    who = "jeff" if "jeff" in base else ("patrick" if "patrick" in base else ("trump" if "trump" in base else ""))
    dead = set() if keep_unused else DEAD_SHAPES.get(who, set())
    cache = {}
    old_meshes = doc.get("meshes", [])
    old_nodes = doc.get("nodes", [])
    new_meshes = []
    mesh_map = {}
    dropped = 0
    dropped_dead = 0
    total_shapes_before = 0
    total_shapes_after = 0
    shape_verts_before = 0
    shape_verts_after = 0
    for mi, m in enumerate(old_meshes):
        tnames = list((m.get("extras") or {}).get("targetNames") or [])
        weights = list(m.get("weights") or [])
        out_ids = []
        for pi, prim in enumerate(m.get("primitives", [])):
            np = copy.deepcopy(prim)
            targets = prim.get("targets") or []
            kept = []
            for ti, t in enumerate(targets):
                nm = tnames[ti] if ti < len(tnames) else "shape%d" % ti
                if nm in dead:
                    dropped_dead += 1
                    continue
                if target_maxabs(doc, blob, t, cache) > threshold:
                    kept.append(ti)
                else:
                    dropped += 1
            if kept:
                np["targets"] = [targets[i] for i in kept]
            else:
                np.pop("targets", None)
            matname = ""
            if "material" in prim:
                matname = doc["materials"][prim["material"]].get("name", str(prim["material"]))
            nm_mesh = {"name": "%s_%d_%s" % (sanitize(m.get("name", "mesh")), pi, sanitize(matname))}
            if kept:
                nm_mesh["weights"] = [weights[i] if i < len(weights) else 0.0 for i in kept]
                ex = dict(m.get("extras") or {})
                ex["targetNames"] = [tnames[i] if i < len(tnames) else "shape%d" % i for i in kept]
                nm_mesh["extras"] = ex
            nm_mesh["primitives"] = [np]
            out_ids.append(len(new_meshes))
            new_meshes.append(nm_mesh)
            vc = doc["accessors"][prim["attributes"]["POSITION"]]["count"]
            total_shapes_before += len(targets)
            total_shapes_after += len(kept)
            shape_verts_before += vc * len(targets)
            shape_verts_after += vc * len(kept)
        mesh_map[mi] = out_ids

    # replace every node carrying a mesh with one node per new single-primitive mesh
    nodes = [copy.deepcopy(n) for n in old_nodes]
    replace = {}
    for ni, n in enumerate(old_nodes):
        if "mesh" not in n:
            continue
        ids = mesh_map.get(n["mesh"])
        if not ids:
            continue
        new_ids = []
        for new_mi in ids:
            nn = copy.deepcopy(n)
            nn["mesh"] = new_mi
            nn["name"] = new_meshes[new_mi]["name"]
            new_ids.append(len(nodes))
            nodes.append(nn)
        replace[ni] = new_ids

    def fix_children(lst):
        out = []
        for c in lst:
            if c in replace:
                out.extend(replace[c])
            else:
                out.append(c)
        return out

    for n in nodes:
        if "children" in n:
            n["children"] = fix_children(n["children"])
    for sc in doc.get("scenes", []):
        if "nodes" in sc:
            sc["nodes"] = fix_children(sc["nodes"])
    for ni in replace:
        nodes[ni].pop("mesh", None)
        nodes[ni].pop("skin", None)
        nodes[ni]["name"] = str(nodes[ni].get("name", "old")) + "_old"
        nodes[ni]["extras"] = {"unused": True}
    doc["nodes"] = nodes
    doc["meshes"] = new_meshes
    before = os.path.getsize(path)
    blob = compact(doc, blob, log)
    write_glb(path, doc, blob, rest)
    after = os.path.getsize(path)
    log("%s: meshes %d -> %d, shapes %d -> %d (dropped %d zero + %d unused), shape-vertex work %d -> %d (%.1f%%), file %.2f -> %.2f MB" % (
        os.path.relpath(path, ROOT), len(old_meshes), len(new_meshes), total_shapes_before, total_shapes_after,
        dropped, dropped_dead, shape_verts_before, shape_verts_after,
        (100.0 * shape_verts_after / shape_verts_before) if shape_verts_before else 100.0,
        before / 1048576.0, after / 1048576.0))


def main(argv):
    threshold = 1e-5
    keep_unused = False
    paths = []
    i = 0
    while i < len(argv):
        if argv[i] == "--threshold":
            threshold = float(argv[i + 1]); i += 2; continue
        if argv[i] == "--keep-unused":
            keep_unused = True; i += 1; continue
        paths.append(argv[i]); i += 1
    if not paths:
        paths = DEFAULT
    for p in paths:
        prune_file(os.path.abspath(p), threshold, keep_unused)


if __name__ == "__main__":
    main(sys.argv[1:])

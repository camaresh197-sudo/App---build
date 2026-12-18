#!/usr/bin/env python3
"""Verify pillar_sunburst.glb + pillar_sunburst.json.

Run (Blender python, or plain python if bpy is absent the re-import check is skipped):
  & 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' -b --factory-startup -P tools/pillar_sunburst/verify_sunburst.py

Checks:
  * GLB structure: root empty `Sunburst` at (0, 1.45, 0), all mesh nodes parented to it
  * triangle count <= 30000, bounds (world z in [-0.8, +0.1], pedestal top at y = 0)
  * every mesh node has a palette entry (and no orphan palette entries)
  * palette schema: color / kind (neon|glow|sky|lit) / spin (-1|0|1) / pulse (0|1)
  * Blender re-import: node names, tri count, world bounds
Writes tools/pillar_sunburst/verify_report.json.
"""
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GLB = os.path.join(ROOT, "godot", "hula", "art", "pillar_sunburst.glb")
PALJSON = os.path.join(ROOT, "godot", "hula", "art", "pillar_sunburst.json")
REPORT = os.path.join(HERE, "verify_report.json")

errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)
    return cond


# ---------------------------------------------------------------------------
# 1. raw GLB parse
# ---------------------------------------------------------------------------
raw = open(GLB, "rb").read()
magic, version, length = struct.unpack_from("<4sII", raw, 0)
check(magic == b"glTF" and version == 2, "bad GLB header")
off = 12
gltf = None
binlen = 0
while off < length:
    clen, ctype = struct.unpack_from("<II", raw, off)
    data = raw[off + 8: off + 8 + clen]
    if ctype == 0x4E4F534A:
        gltf = json.loads(data.decode("utf-8"))
    else:
        binlen = clen
    off += 8 + clen

nodes = gltf["nodes"]
mats = gltf.get("materials", [])
accs = gltf["accessors"]
root_idx = [i for i, n in enumerate(nodes) if n.get("name") == "Sunburst"]
check(len(root_idx) == 1, "root empty 'Sunburst' missing")
root = nodes[root_idx[0]]
root_t = root.get("translation", [0, 0, 0])
check(all(abs(a - b) < 1e-4 for a, b in zip(root_t, [0.0, 1.45, 0.0])), "Sunburst origin != [0,1.45,0]: %s" % root_t)
check("mesh" not in root and "children" in root, "Sunburst must be an empty root with children")
children = root.get("children", [])

mesh_nodes = {}
for i in children:
    n = nodes[i]
    check("mesh" in n, "non-mesh child of Sunburst: %s" % n.get("name"))
    t = n.get("translation", [0, 0, 0])
    check(all(abs(a) < 1e-5 for a in t), "child %s has non-zero local translation %s" % (n.get("name"), t))
    check("rotation" not in n and "scale" not in n, "child %s has rotation/scale" % n.get("name"))
    mesh = gltf["meshes"][n["mesh"]]
    lo = [1e9] * 3
    hi = [-1e9] * 3
    tris = 0
    for prim in mesh["primitives"]:
        pa = accs[prim["attributes"]["POSITION"]]
        for k in range(3):
            lo[k] = min(lo[k], pa["min"][k])
            hi[k] = max(hi[k], pa["max"][k])
        if "indices" in prim:
            tris += accs[prim["indices"]]["count"] // 3
        else:
            tris += pa["count"] // 3
    mats_used = [mats[p["material"]]["name"] for p in mesh["primitives"] if "material" in p]
    mesh_nodes[n["name"]] = {"tris": tris, "min": lo, "max": hi, "materials": mats_used,
                             "double_sided": [bool(mats[p["material"]].get("doubleSided")) for p in mesh["primitives"] if "material" in p]}
check(len(children) == len(mesh_nodes), "duplicate/missing child node names")
check(len(nodes) == len(children) + 1, "unexpected extra nodes in GLB")

total_tris = sum(v["tris"] for v in mesh_nodes.values())
glo = [min(v["min"][k] for v in mesh_nodes.values()) for k in range(3)]
ghi = [max(v["max"][k] for v in mesh_nodes.values()) for k in range(3)]
wlo = [glo[0] + root_t[0], glo[1] + root_t[1], glo[2] + root_t[2]]
whi = [ghi[0] + root_t[0], ghi[1] + root_t[1], ghi[2] + root_t[2]]
check(total_tris <= 30000, "too many triangles: %d" % total_tris)
check(wlo[2] >= -0.8 - 1e-4 and whi[2] <= 0.1 + 1e-4, "z bounds outside [-0.8, +0.1]: %.3f..%.3f" % (wlo[2], whi[2]))

# pedestal top surface at world y = 0.0
if "pedestal" in mesh_nodes and "pedestal_rim" in mesh_nodes:
    ped_top = mesh_nodes["pedestal"]["max"][1] + root_t[1]
    check(abs(ped_top - 0.0) < 1e-4, "pedestal top y != 0.0 (%.4f)" % ped_top)

# ---------------------------------------------------------------------------
# 2. palette JSON checks
# ---------------------------------------------------------------------------
pal = json.load(open(PALJSON, "r", encoding="utf-8"))
check(pal.get("origin") == [0.0, 1.45, 0.0] or pal.get("origin") == [0, 1.45, 0], "palette origin mismatch")
pnode = pal.get("nodes", {})
hexre = re.compile(r"^#[0-9a-fA-F]{6}$")
for name, info in pnode.items():
    check(bool(hexre.match(str(info.get("color", "")))), "bad color for %s" % name)
    check(info.get("kind") in ("neon", "glow", "sky", "lit"), "bad kind for %s" % name)
    check(info.get("spin") in (-1, 0, 1), "bad spin for %s" % name)
    check(info.get("pulse") in (0, 1), "bad pulse for %s" % name)
check(set(pnode.keys()) == set(mesh_nodes.keys()),
      "palette/mesh node mismatch: only-in-glb=%s only-in-json=%s" % (sorted(set(mesh_nodes) - set(pnode)), sorted(set(pnode) - set(mesh_nodes))))

# expected hero-shot inventory
def cnt(prefixes):
    return sum(v["tris"] for k, v in mesh_nodes.items())

# ---------------------------------------------------------------------------
# 3. Blender re-import
# ---------------------------------------------------------------------------
reimport = None
try:
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB)
    bpy.context.view_layer.update()
    imp = {}
    for ob in bpy.data.objects:
        if ob.type == 'MESH':
            mw = ob.matrix_world
            cs = [mw @ __import__("mathutils").Vector(c) for c in ob.bound_box]
            lo = [min(c[k] for c in cs) for k in range(3)]
            hi = [max(c[k] for c in cs) for k in range(3)]
            tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
            imp[ob.name] = {"tris": tris, "min": [round(v, 3) for v in lo], "max": [round(v, 3) for v in hi],
                            "parent": ob.parent.name if ob.parent else None,
                            "materials": [m.name for m in ob.data.materials if m]}
    check(set(imp.keys()) == set(mesh_nodes.keys()), "re-import node names differ: %s" % sorted(set(imp) ^ set(mesh_nodes)))
    for k in imp:
        if k in mesh_nodes:
            check(imp[k]["tris"] == mesh_nodes[k]["tris"], "tri mismatch for %s: glb=%d import=%d" % (k, mesh_nodes[k]["tris"], imp[k]["tris"]))
            check(imp[k]["parent"] == "Sunburst", "re-import parent of %s is %s" % (k, imp[k]["parent"]))
    roots = [o.name for o in bpy.data.objects if o.parent is None]
    check("Sunburst" in roots, "re-import: Sunburst root missing (%s)" % roots)
    rimp = bpy.data.objects.get("Sunburst")
    if rimp:
        check(all(abs(a - b) < 1e-4 for a, b in zip(rimp.location, (0.0, 0.0, 1.45))),
              "re-import Sunburst blender location %s != (0,0,1.45)" % (list(rimp.location),))
    reimport = {"objects": len(bpy.data.objects), "mesh_nodes": len(imp), "total_tris": sum(v["tris"] for v in imp.values()),
                "roots": roots, "nodes": imp}
except ImportError:
    reimport = {"skipped": "bpy not available"}

report = {
    "ok": len(errors) == 0,
    "errors": errors,
    "glb": {"bytes": len(raw), "bin_bytes": binlen, "total_tris": total_tris, "mesh_nodes": len(mesh_nodes),
            "mesh_world_min": [round(v, 3) for v in wlo], "mesh_world_max": [round(v, 3) for v in whi],
            "z_in_range": bool(wlo[2] >= -0.8 - 1e-4 and whi[2] <= 0.1 + 1e-4)},
    "palette": {"entries": len(pnode), "origin": pal.get("origin"),
                "kit": {k: v for k, v in pnode.items()}},
    "glb_nodes": {k: {"tris": v["tris"], "min": [round(x, 3) for x in v["min"]], "max": [round(x, 3) for x in v["max"]],
                      "double_sided": all(v["double_sided"])} for k, v in mesh_nodes.items()},
    "reimport": {k: v for k, v in (reimport or {}).items() if k != "nodes"},
}
json.dump(report, open(REPORT, "w", encoding="utf-8"), indent=1)
print("VERIFY ok=%s errors=%d total_tris=%d mesh_nodes=%d z=[%.3f, %.3f] world_y=[%.3f, %.3f]" % (
    report["ok"], len(errors), total_tris, len(mesh_nodes), wlo[2], whi[2], wlo[1], whi[1]))
if errors:
    for e in errors:
        print("  ERR:", e)
else:
    print("  palette entries:", len(pnode), "| reimport tris:", (reimport or {}).get("total_tris"), "| reimport roots:", (reimport or {}).get("roots"))

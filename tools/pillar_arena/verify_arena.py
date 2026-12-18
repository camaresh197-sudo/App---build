"""Standalone GLB + palette verifier for pillar_arena (no Blender, no Godot needed).

Run: python3 tools/pillar_arena/verify_arena.py
Reads godot/hula/art/pillar_arena.glb (raw glTF binary) and pillar_arena.json, then checks:
  - every palette key is a mesh node in the GLB and vice versa
  - triangle / vertex counts, bounds (Godot +Y up)
  - centre clearance: no vertex with r < 21 m and y > 0.3 m
  - all non-floor structures stay outside r >= 32 m
  - floor pieces inside r < 21 m stay at or below y = 0.08 m
Writes tools/pillar_arena/verify_report.json.
"""
import json
import math
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GLB = os.path.join(ROOT, "godot", "hula", "art", "pillar_arena.glb")
PAL = os.path.join(ROOT, "godot", "hula", "art", "pillar_arena.json")
REPORT = os.path.join(HERE, "verify_report.json")

FLOOR_OK = {"floor_field", "floor_rings", "floor_emblem", "pit_hazard", "floor_markings", "plaza_ground"}
VALID_KINDS = {"neon", "glow", "sky", "lit"}


def load_glb(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise RuntimeError("not a glTF 2 binary")
    off = 12
    chunks = []
    while off < length:
        clen, ctype = struct.unpack_from("<II", data, off)
        chunks.append((ctype, data[off + 8: off + 8 + clen]))
        off += 8 + clen
    j = json.loads(chunks[0][1].decode("utf-8"))
    binc = b""
    for ctype, payload in chunks[1:]:
        if ctype == 0x004E4942:
            binc = payload
            break
    return j, binc


COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def accessor(g, binc, idx):
    acc = g["accessors"][idx]
    bv = g["bufferViews"][acc["bufferView"]]
    fmt, size = COMP[acc["componentType"]]
    n = NCOMP[acc["type"]]
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", size * n)
    out = []
    for i in range(acc["count"]):
        vals = struct.unpack_from("<" + fmt * n, binc, start + i * stride)
        out.append(vals)
    return out


def main():
    g, binc = load_glb(GLB)
    with open(PAL, "r", encoding="utf-8") as f:
        pal = json.load(f)
    nodes_pal = pal.get("nodes", {})
    node_names = [n.get("name", "") for n in g.get("nodes", [])]
    mesh_nodes = [n for n in g.get("nodes", []) if "mesh" in n]
    mesh_names = [n.get("name", "") for n in mesh_nodes]

    report = {"glb": GLB, "glb_bytes": os.path.getsize(GLB), "palette": PAL}
    report["node_count"] = len(g.get("nodes", []))
    report["mesh_node_count"] = len(mesh_nodes)
    report["material_count"] = len(g.get("materials", []))
    report["palette_keys"] = len(nodes_pal)
    report["missing_in_palette"] = sorted(set(mesh_names) - set(nodes_pal))
    report["missing_in_glb"] = sorted(set(nodes_pal) - set(mesh_names))
    bad_pal = []
    for k, v in nodes_pal.items():
        c = str(v.get("color", ""))
        if not (len(c) == 7 and c.startswith("#") and all(ch in "0123456789abcdefABCDEF" for ch in c[1:])):
            bad_pal.append((k, "color", c))
        if v.get("kind") not in VALID_KINDS:
            bad_pal.append((k, "kind", v.get("kind")))
    report["bad_palette_entries"] = bad_pal

    total_tris = 0
    total_verts = 0
    per_node = {}
    gmin = [1e18, 1e18, 1e18]
    gmax = [-1e18, -1e18, -1e18]
    high_in_center = []          # vertices at r < 21 with y > 0.3
    high_under_32 = []           # non-floor vertices at r < 32 with y > 0.3
    floor_over_008 = []          # floor piece vertices inside r<21 with y > 0.08+eps
    center_pit_floor_max_y = -1e18
    min_r_above_03 = 1e18
    min_r_nonfloor_above_03 = 1e18
    mesa_min_r = 1e18
    mesa_max_r = 0.0

    for n in mesh_nodes:
        name = n.get("name", "")
        mesh = g["meshes"][n["mesh"]]
        tris = 0
        verts = 0
        nmin = [1e18, 1e18, 1e18]
        nmax = [-1e18, -1e18, -1e18]
        for prim in mesh.get("primitives", []):
            pos = accessor(g, binc, prim["attributes"]["POSITION"])
            verts += len(pos)
            if "indices" in prim:
                idx = accessor(g, binc, prim["indices"])
                tris += len(idx) // 3
            else:
                tris += len(pos) // 3
            for x, y, z in pos:
                # only identity node transforms are used; assert if not
                if any(k in n for k in ("translation", "rotation", "scale", "matrix")):
                    raise RuntimeError("unexpected node transform on " + name)
                nmin[0] = min(nmin[0], x); nmin[1] = min(nmin[1], y); nmin[2] = min(nmin[2], z)
                nmax[0] = max(nmax[0], x); nmax[1] = max(nmax[1], y); nmax[2] = max(nmax[2], z)
                gmin[0] = min(gmin[0], x); gmin[1] = min(gmin[1], y); gmin[2] = min(gmin[2], z)
                gmax[0] = max(gmax[0], x); gmax[1] = max(gmax[1], y); gmax[2] = max(gmax[2], z)
                r = math.hypot(x, z)
                if r < 21.0:
                    center_pit_floor_max_y = max(center_pit_floor_max_y, y)
                    if y > 0.3:
                        high_in_center.append((name, round(r, 3), round(y, 3)))
                    if name in FLOOR_OK and y > 0.0800005:
                        floor_over_008.append((name, round(r, 3), round(y, 4)))
                if y > 0.3:
                    min_r_above_03 = min(min_r_above_03, r)
                    if name not in FLOOR_OK:
                        if r < 32.0:
                            high_under_32.append((name, round(r, 3), round(y, 3)))
                        min_r_nonfloor_above_03 = min(min_r_nonfloor_above_03, r)
                if name in ("mesas_far", "mesas_near"):
                    mesa_min_r = min(mesa_min_r, r)
                    mesa_max_r = max(mesa_max_r, r)
        total_tris += tris
        total_verts += verts
        per_node[name] = {
            "tris": tris, "verts": verts,
            "bounds_min": [round(v, 3) for v in nmin],
            "bounds_max": [round(v, 3) for v in nmax],
            "palette": nodes_pal.get(name, {}),
        }

    report["total_tris"] = total_tris
    report["total_verts"] = total_verts
    report["bounds_min"] = [round(v, 3) for v in gmin]
    report["bounds_max"] = [round(v, 3) for v in gmax]
    report["center_clearance"] = {
        "rule": "no vertex with r < 21 m may have y > 0.3 m",
        "violations": len(high_in_center),
        "examples": high_in_center[:10],
        "max_y_inside_r21": round(center_pit_floor_max_y, 4),
    }
    report["floor_top_limit"] = {
        "rule": "floor pieces inside r < 21 m must have y <= 0.08 m",
        "violations": len(floor_over_008),
        "examples": floor_over_008[:10],
    }
    report["ring_clearance"] = {
        "rule": "non-floor structure starts at r >= 32 m",
        "min_r_nonfloor_above_03": round(min_r_nonfloor_above_03, 3),
        "min_r_any_above_03": round(min_r_above_03, 3),
        "violations": len(high_under_32),
        "examples": high_under_32[:10],
    }
    report["mesas_radial_span"] = {"min": round(mesa_min_r, 3), "max": round(mesa_max_r, 3)}
    report["nodes"] = per_node
    report["ok"] = (
        not report["missing_in_palette"] and not report["missing_in_glb"] and not bad_pal
        and not high_in_center and not high_under_32 and not floor_over_008
        and total_tris <= 60000 and 90.0 <= mesa_min_r and mesa_max_r <= 150.001
    )
    with open(REPORT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print("VERIFY ok=%s nodes=%d tris=%d verts=%d" % (report["ok"], report["mesh_node_count"], total_tris, total_verts))
    print("  palette missing_in_palette=%s missing_in_glb=%s bad=%s" % (
        report["missing_in_palette"], report["missing_in_glb"], bad_pal))
    print("  bounds min=%s max=%s" % (report["bounds_min"], report["bounds_max"]))
    print("  center violations=%d max_y_inside_r21=%.4f" % (len(high_in_center), center_pit_floor_max_y))
    print("  floor>0.08 inside r21=%d  non-floor y>0.3 under r32=%d  min_r_nonfloor_above_0.3=%.3f" % (
        len(floor_over_008), len(high_under_32), min_r_nonfloor_above_03))
    print("  mesas radial span [%.2f, %.2f]" % (mesa_min_r, mesa_max_r))
    # top 8 nodes by tris
    top = sorted(per_node.items(), key=lambda kv: -kv[1]["tris"])[:8]
    print("  heaviest: " + ", ".join("%s=%d" % (k, v["tris"]) for k, v in top))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

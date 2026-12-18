"""Re-import the exported GLB into a fresh Blender scene and verify hierarchy,
pivots, axes, materials and triangle count.  Also dumps the raw GLB node table.

Run:
  & 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' -b --factory-startup -P tools/pillar_suit/verify_import.py
"""
import bpy
import json
import os
import struct
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GLB = os.path.join(ROOT, "godot", "hula", "art", "robot_suit.glb")
REPORT = os.path.join(HERE, "verify_report.json")


def glb_json(path):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:4] == b"glTF"
    ln = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + ln].decode("utf-8"))


def to_godot(v):
    """Blender world (x, y, z) -> Godot (x, z, -y)."""
    return (v.x, v.z, -v.y)


def main():
    # fresh scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for d in list(coll):
            coll.remove(d)

    bpy.ops.import_scene.gltf(filepath=GLB)
    bpy.context.view_layer.update()

    objs = list(bpy.data.objects)
    by_name = {o.name: o for o in objs}
    print("=== GLB RAW NODE TABLE ===")
    js = glb_json(GLB)
    acc = js["accessors"]
    meshes = js.get("meshes", [])
    for i, n in enumerate(js["nodes"]):
        mesh_name = meshes[n["mesh"]]["name"] if "mesh" in n else None
        child_names = [js["nodes"][c]["name"] for c in n.get("children", [])]
        print("  [%02d] %-16s mesh=%-16s trans=%s children=%s" % (
            i, n.get("name"), mesh_name,
            [round(x, 4) for x in n.get("translation", [0, 0, 0])], child_names))
    print("materials:", [m["name"] for m in js.get("materials", [])])
    for m in js.get("materials", []):
        print("  mat %-14s emissive=%s ext=%s" % (
            m["name"], m.get("emissiveFactor"), m.get("extensions", {})))

    print("=== FRESH IMPORT: HIERARCHY / PIVOTS (Godot coords) ===")
    total_tris = 0
    report = []
    deps = bpy.context.evaluated_depsgraph_get()
    for o in sorted(objs, key=lambda x: (x.name != "Suit", x.name)):
        wpos = to_godot(o.matrix_world.translation)
        parent = o.parent.name if o.parent else "-"
        ntri = 0
        gmin = [1e9] * 3
        gmax = [-1e9] * 3
        if o.type == "MESH":
            me = o.data
            me.calc_loop_triangles()
            ntri = len(me.loop_triangles)
            total_tris += ntri
            M = o.matrix_world
            for v in me.vertices:
                gw = to_godot(M @ v.co)
                for k in range(3):
                    gmin[k] = min(gmin[k], gw[k])
                    gmax[k] = max(gmax[k], gw[k])
        else:
            gmin = gmax = [0.0, 0.0, 0.0]
        rot_identity = all(abs(o.rotation_euler[i]) < 1e-5 for i in range(3))
        scale_identity = all(abs(o.scale[i] - 1.0) < 1e-5 for i in range(3))
        report.append({
            "name": o.name, "type": o.type, "parent": parent,
            "mesh": o.data.name if o.type == "MESH" else None,
            "world_godot": [round(v, 4) for v in wpos],
            "tris": ntri, "rot_identity": rot_identity, "scale_identity": scale_identity,
        })
        print("  %-17s %-5s parent=%-12s mesh=%-17s world=(% .4f,%.4f,%.4f) tris=%4d rotI=%s" % (
            o.name, o.type, parent, (o.data.name if o.type == "MESH" else "-"),
            wpos[0], wpos[1], wpos[2], ntri, rot_identity))

    # overall bounds in Godot coords
    gmin = [1e9] * 3
    gmax = [-1e9] * 3
    for o in objs:
        if o.type != "MESH":
            continue
        M = o.matrix_world
        for v in o.data.vertices:
            gw = to_godot(M @ v.co)
            for k in range(3):
                gmin[k] = min(gmin[k], gw[k])
                gmax[k] = max(gmax[k], gw[k])
    print("=== CHECKS ===")
    print("total tris:", total_tris, "(limit 15000)")
    print("bounds min:", [round(v, 4) for v in gmin], "max:", [round(v, 4) for v in gmax])
    print("size:", [round(gmax[k] - gmin[k], 4) for k in range(3)])
    visor_pos = to_godot(by_name["visor"].matrix_world.translation)
    print("visor world:", [round(v, 4) for v in visor_pos], "-> front is -Z (negative):", visor_pos[2] < 0)
    print("fist_L x > 0:", to_godot(by_name["fist_L"].matrix_world.translation)[0] > 0,
          " fist_R x < 0:", to_godot(by_name["fist_R"].matrix_world.translation)[0] < 0)
    print("sole min Y:", round(gmin[1], 5))
    print("mesh objects:", sum(1 for o in objs if o.type == "MESH"), "total objects:", len(objs))

    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump({
            "total_tris": total_tris, "bounds_min": gmin, "bounds_max": gmax,
            "objects": report, "materials": [m.name for m in bpy.data.materials],
        }, f, indent=2)
    print("report ->", REPORT)


if __name__ == "__main__":
    main()

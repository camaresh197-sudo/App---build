"""Score quickrig's joint detection against characters that are already rigged.

Each model is stripped to a bare one-mesh scan (no bones, weights or part names),
detect.py guesses the joints, and the guesses are compared with the real bones.

  blender --background --python tools/quickrig/bench.py -- [--shots DIR] [model.glb ...]

With no models it runs the project's own characters. Error = distance as % of body height.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import detect  # noqa: E402

ART = os.path.join(HERE, "..", "..", "godot", "hula", "art")
JAKE = "../../../tools/jake_model/src/"      # the two models today's Jake was made of
MODELS = [JAKE + "jake_i2m_apose", JAKE + "jake_old", "jake_model", "jeff_boss", "patrick", "patrick_undead",
          "hero_outfit", "robot_jeff", "pillar_mama", "jp_hybrid"]
# joint -> bone names across the project's three naming schemes
TRUTH = {"shoulder": ("upperarm",), "elbow": ("forearm", "lowerarm"), "wrist": ("hand",),
         "hip": ("thigh",), "knee": ("shin", "calf"), "ankle": ("foot",), "eye": ("eye",), "head": ()}


def truth_joints(arm):
    out = {}
    for b in arm.data.bones:
        low = b.name.lower()
        if low == "head":
            out["head_base"] = arm.matrix_world @ b.head_local
        for joint, words in TRUTH.items():
            for w in words:
                if low in (w + ".l", w + ".r", w + "_l", w + "_r"):
                    p = arm.matrix_world @ b.head_local
                    out[joint + ("_l" if p.x > 0 else "_r")] = p
    return out


def load_scan(path):
    """Import, remember the real joints, and leave one plain mesh behind."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
    if arm is None:
        return None, None
    truth = truth_joints(arm)
    for o in bpy.data.objects:          # the bind pose, not frame 1 of a dance
        if o.type == "ARMATURE":
            o.data.pose_position = "REST"
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    verts, faces = [], []
    for o in bpy.data.objects:
        if o.type != "MESH" or o.name.startswith("Icosphere") or o.hide_get():
            continue
        ev = o.evaluated_get(deps)
        me = ev.to_mesh()
        base = len(verts)
        verts += [o.matrix_world @ v.co for v in me.vertices]
        faces += [[base + i for i in p.vertices] for p in me.polygons]
        ev.to_mesh_clear()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    me = bpy.data.meshes.new("scan")
    me.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new("scan", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj, truth


def guess(obj):
    n = len(obj.data.vertices)
    arr = np.empty(n * 3)
    obj.data.vertices.foreach_get("co", arr)
    return detect.detect_landmarks([detect.Part(obj, arr.reshape(n, 3))])


def shot(obj, truth, J, path):
    """Front view with the real joints green and the guessed ones red."""
    co = [v.co for v in obj.data.vertices]
    lo = Vector([min(c[i] for c in co) for i in range(3)])
    hi = Vector([max(c[i] for c in co) for i in range(3)])
    H = hi.z - lo.z
    sc = bpy.context.scene

    def mat(name, rgb):
        m = bpy.data.materials.new(name)
        m.diffuse_color = rgb + (1.0,)
        return m

    obj.data.materials.append(mat("grey", (0.55, 0.55, 0.58)))
    for colour, pts, r in (((0.0, 0.8, 0.1), truth, 0.016), ((0.9, 0.05, 0.05), {k: J.get(k) for k in truth}, 0.010)):
        m = mat("m%d" % int(r * 1000), colour)
        for p in pts.values():
            if p is None:
                continue
            me = bpy.data.meshes.new("dot")
            import bmesh
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r * H)
            bm.to_mesh(me)
            bm.free()
            me.materials.append(m)
            d = bpy.data.objects.new("dot", me)
            d.location = (p[0], lo.y - 0.1 - r, p[2])
            sc.collection.objects.link(d)
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    cam.ortho_scale = max(H, hi.x - lo.x) * 1.04
    c = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(c)
    sc.camera = c
    c.location = (0.5 * (lo.x + hi.x), lo.y - 5.0, 0.5 * (lo.z + hi.z))
    c.rotation_euler = (1.5707963, 0.0, 0.0)
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"
    sc.render.resolution_x = sc.render.resolution_y = 500
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    shots = None
    if "--shots" in argv:
        i = argv.index("--shots")
        shots = argv[i + 1]
        del argv[i:i + 2]
        os.makedirs(shots, exist_ok=True)
    paths = argv or [os.path.join(ART, m + ".glb") for m in MODELS]
    totals = {k: [] for k in TRUTH}
    for path in paths:
        name = os.path.splitext(os.path.basename(path))[0]
        obj, truth = load_scan(path)
        if obj is None or not truth:
            print("BENCH %-16s no rig to compare with" % name)
            continue
        zs = [v.co.z for v in obj.data.vertices]
        H = max(zs) - min(zs)
        J = guess(obj)
        row = []
        for joint in TRUTH:
            keys = ("head_base",) if joint == "head" else (joint + "_l", joint + "_r")
            errs = [100.0 * (Vector((J[k].x, 0, J[k].z)) - Vector((truth[k].x, 0, truth[k].z))).length / H
                    for k in keys if k in truth and k in J]
            if errs:
                totals[joint].append(max(errs))
                row.append("%s %4.1f" % (joint[:5], max(errs)))
        print("BENCH %-16s %s" % (name, "  ".join(row)))
        if shots:
            shot(obj, truth, J, os.path.join(shots, name + ".png"))
    print("BENCH %-16s %s" % ("MEAN", "  ".join("%s %4.1f" % (j[:5], np.mean(v)) for j, v in totals.items() if v)))


if __name__ == "__main__":
    main()

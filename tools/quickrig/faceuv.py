"""UV triangles of a rigged fighter's face, by material name.  blender -b --python faceuv.py -- fighter.glb out.json"""
import json
import sys

import bpy

glb, out = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
head_z = (arm.matrix_world @ arm.data.bones["head"].head_local).z
meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.vertex_groups]
height = max((o.matrix_world @ v.co).z for o in meshes for v in o.data.vertices)
# chin to brow: low enough to leave a hat to be dyed, high enough to leave the collar
low, high = head_z - 0.015 * height, head_z + 0.12 * height
polys = {}
for o in meshes:
    idx = {g.index for g in o.vertex_groups if g.name in ("head", "neck", "jaw")}
    uv = o.data.uv_layers.active
    if uv is None:
        continue
    M = o.matrix_world
    held = [sum(g.weight for g in v.groups if g.group in idx) for v in o.data.vertices]
    for p in o.data.polygons:
        z = sum((M @ o.data.vertices[i].co).z for i in p.vertices) / len(p.vertices)
        if not (low <= z <= high) or sum(held[i] for i in p.vertices) < 0.5 * len(p.vertices):
            continue
        mat = o.data.materials[p.material_index]
        if mat is None or mat.name.startswith("hand_skin"):
            continue
        polys.setdefault(mat.name, []).append([[round(uv.data[i].uv.x, 5), round(uv.data[i].uv.y, 5)] for i in p.loop_indices])
with open(out, "w", encoding="utf-8") as fh:
    json.dump(polys, fh)

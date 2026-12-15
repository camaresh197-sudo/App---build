"""Decimate the two big hair meshes in a hair-only GLB and dump raw arrays for splicing.
Usage: blender --background --factory-startup --python blender_decimate.py -- <in.glb> <out_prefix> <ratio>
"""
import bpy, sys, os
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
inp, out_prefix, ratio = argv[0], argv[1], float(argv[2])
TARGETS = ["Jeff_14_hair_blond2", "Jeff_15_hair_blond"]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=inp, merge_vertices=True, import_shading='NORMALS')
print("imported objects:", [(o.name, o.type, len(o.data.vertices) if o.type == 'MESH' else None) for o in bpy.data.objects])

for name in TARGETS:
    obj = bpy.data.objects.get(name)
    if obj is None or obj.type != 'MESH':
        raise RuntimeError("object %s not found (have %s)" % (name, [o.name for o in bpy.data.objects]))
    me = obj.data
    before_v, before_f = len(me.vertices), len(me.polygons)
    # weld glTF seam-split vertices (UVs/normals live on loops) so collapse can cross seams
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bm.to_mesh(me)
    bm.free()
    me.update()
    print(name, "welded verts %d -> %d, faces %d" % (before_v, len(me.vertices), len(me.polygons)))
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    # put decimate before any armature modifier
    mod = obj.modifiers.new("dec", 'DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    if len(obj.modifiers) > 1:
        bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)
    me = obj.data
    print(name, "verts %d -> %d, faces %d -> %d, vgroups %d" % (before_v, len(me.vertices), before_f, len(me.polygons), len(obj.vertex_groups)))

    me.calc_loop_triangles()
    nv = len(me.vertices)
    nl = len(me.loops)
    nt = len(me.loop_triangles)
    pos = np.empty(nv * 3, np.float32); me.vertices.foreach_get("co", pos); pos = pos.reshape(nv, 3)
    vg_names = [g.name for g in obj.vertex_groups]
    # weights per vertex
    jw = np.zeros((nv, 4), np.float32)
    ji = np.zeros((nv, 4), np.int32)
    for v in me.vertices:
        ws = sorted(((g.weight, g.group) for g in v.groups if g.weight > 0.0), reverse=True)[:4]
        s = sum(w for w, _ in ws)
        for k, (w, g) in enumerate(ws):
            ji[v.index, k] = g
            jw[v.index, k] = (w / s) if s > 0 else 0.0
    # loops
    tri_loops = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get("loops", tri_loops); tri_loops = tri_loops.reshape(nt, 3)
    tri_verts = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get("vertices", tri_verts); tri_verts = tri_verts.reshape(nt, 3)
    ln = np.empty(nl * 3, np.float32); me.corner_normals.foreach_get("vector", ln); ln = ln.reshape(nl, 3)
    uv_layer = me.uv_layers.active
    uv = np.empty(nl * 2, np.float32); uv_layer.data.foreach_get("uv", uv); uv = uv.reshape(nl, 2)
    # per-tri-corner normals + uv
    tn = ln[tri_loops].reshape(-1, 3)
    tuv = uv[tri_loops].reshape(-1, 2)
    tv = tri_verts.reshape(-1)
    np.savez(os.path.join(os.path.dirname(out_prefix), os.path.basename(out_prefix) + "_" + name + ".npz"),
             pos=pos, ji=ji, jw=jw, vg_names=np.array(vg_names), tri_v=tv, tri_n=tn, tri_uv=tuv, ratio=ratio)
    print("dumped", name, "verts", nv, "tris", nt)

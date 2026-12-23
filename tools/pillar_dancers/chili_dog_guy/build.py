"""Stage 3 - Assign 2048px PBR materials, bake all 10 character animations on the ~91-bone ChiliRig,
split Head/Body cleanly preserving seamless neck normals & all 34 blendshapes, pack images, export chili_dog_guy.glb.
Usage: python3 build.py g.blend TEXDIR OUT.blend OUT.glb"""
import os
import sys
import time
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
G_BLEND, TEXDIR, OUT_BLEND, OUT_GLB = argv[0], argv[1], argv[2], argv[3]

bpy.ops.wm.open_mainfile(filepath=G_BLEND)
import mats
import moves

mats.assign(TEXDIR)

ao = bpy.data.objects["ChiliRig"]
B = list(ao.data.bones)
nm = [b.name for b in B]
sk = bpy.data.objects["Skin"].data
bv = BVHTree.FromPolygons([v.co[:] for v in sk.vertices], [tuple(p.vertices) for p in sk.polygons])
C = moves.C


def surf(o, d):
    h = bv.ray_cast(Vector(C @ o), Vector(C @ d))
    if h[0] is None:
        h = bv.find_nearest(Vector(C @ o))
    q = np.array(h[0]) @ C
    n = np.array(h[1]) @ C
    s = -np.sign(n @ d)
    return q, n * (s if s != 0 else 1.0)


rig = moves.Rig(
    nm,
    [nm.index(b.parent.name) if b.parent else -1 for b in B],
    np.array([b.head_local for b in B]),
    np.array([b.tail_local for b in B]),
    np.array([np.array(b.matrix_local.to_3x3()) for b in B]),
    surf,
)

# Split Skin into Body (mat 0) and Head (mat 1, preserves all 34 facial expression shape keys!), keeping seamless neck normals
so = bpy.data.objects["Skin"]
me = so.data
vn = np.zeros(len(me.vertices) * 3)
me.vertices.foreach_get("normal", vn)
at = me.attributes.new("keepn", "FLOAT_VECTOR", "POINT")
at.data.foreach_set("vector", vn)

bd = so.copy()
bd.data = me.copy()
bd.name = "Body"
bpy.context.scene.collection.objects.link(bd)
so.name = "Head"

for o, m in ((bd, 0), (so, 1)):
    b = bmesh.new()
    b.from_mesh(o.data)
    bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index != m], context="FACES")
    b.to_mesh(o.data)
    b.free()

bd.shape_key_clear()
for o, m in ((bd, 0), (so, 1)):
    me = o.data
    mt = me.materials[m]
    me.materials.clear()
    me.materials.append(mt)
    me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), int))
    vn = np.zeros(len(me.vertices) * 3)
    me.attributes["keepn"].data.foreach_get("vector", vn)
    me.normals_split_custom_set_from_vertices(vn.reshape(-1, 3))
    me.attributes.remove(me.attributes["keepn"])
    me.name = o.name

for pb in ao.pose.bones:
    pb.rotation_mode = "QUATERNION"
bpy.context.scene.render.fps = moves.FPS
ao.animation_data_create()
want = list(moves.CLIPS.keys())
t0 = time.time()

for name in want:
    q, l, QX = moves.bake(rig, moves.CLIPS[name])
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    slot = act.slots.new(id_type="OBJECT", name="ChiliRig")
    st = act.layers.new("L").strips.new(type="KEYFRAME")
    bag = st.channelbag(slot, ensure=True)
    fr = np.arange(moves.FR + 1, dtype=float)
    for k, n in enumerate(nm):
        for path, arr in (("rotation_quaternion", q[:, k]), ("location", l[:, k])):
            if path == "location" and np.abs(arr).max() < 1e-5:
                continue
            const = np.ptp(arr, axis=0).max() < 1e-5
            fs = fr[[0, -1]] if const else fr
            a = arr[[0, -1]] if const else arr
            for i in range(a.shape[1]):
                fc = bag.fcurves.new(f'pose.bones["{n}"].{path}', index=i)
                fc.keyframe_points.add(len(fs))
                fc.keyframe_points.foreach_set("co", np.stack([fs, a[:, i]], 1).ravel())
                fc.keyframe_points.foreach_set("interpolation", np.ones(len(fs), int))
                fc.update()

    I = rig.i
    F_pts = np.array([[x[1][I["foot_" + s]] for s in "lr"] for x in QX])
    step_max = max(float(np.abs(np.diff(q, axis=0)).max()), 0.0)
    print(f"CLIP {name:<18s} foot_min={F_pts[..., 1].min() - rig.H[I['foot_l']][1]:+.3f}  max_qstep={step_max:.2f}  {time.time()-t0:.1f}s")

ao.animation_data.action = bpy.data.actions[want[0]]
ao.animation_data.action_slot = bpy.data.actions[want[0]].slots[0]
bpy.context.scene.frame_end = moves.FR

bpy.ops.file.pack_all()
os.makedirs(os.path.dirname(os.path.abspath(OUT_BLEND)), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)

for o in bpy.data.objects:
    o.select_set(True)
    if o.type == "MESH":
        for a in [a.name for a in o.data.attributes if a.name in ("tag", "orig", "mat", "m_lip", "m_lid")]:
            o.data.attributes.remove(o.data.attributes[a])

os.makedirs(os.path.dirname(os.path.abspath(OUT_GLB)), exist_ok=True)
bpy.ops.export_scene.gltf(
    filepath=OUT_GLB,
    export_format="GLB",
    use_selection=True,
    export_animation_mode="ACTIONS",
    export_force_sampling=False,
    export_optimize_animation_size=True,
    export_morph=True,
    export_morph_normal=False,
    export_morph_tangent=False,
    export_tangents=False,
    export_yup=True,
    export_def_bones=False,
    export_image_format="AUTO",
    export_all_influences=False,
    export_extras=False,
)

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
n_shapes = len(so.data.shape_keys.key_blocks) - 1 if so.data.shape_keys else 0
print(f"EXPORTED {OUT_GLB}: {len(meshes)} meshes, {len(ao.data.bones)} bones, {n_shapes} blendshapes, {len(want)} clips, {tris} tris, {os.path.getsize(OUT_GLB)} bytes")

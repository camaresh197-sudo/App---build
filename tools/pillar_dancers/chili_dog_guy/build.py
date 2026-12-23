"""Stage 3: materials, the 10 clips baked on ChiliRig, OUT.blend (editable, textures packed) and OUT.glb.
Usage: blender -b --factory-startup -P build.py -- g.blend TEXDIR OUT.blend OUT.glb"""
import os
import sys
import time
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
G_BLEND, TEXDIR, OUT_BLEND, OUT_GLB = argv[:4]

bpy.ops.wm.open_mainfile(filepath=G_BLEND)
import mats
import moves

mats.assign(TEXDIR)
ao = bpy.data.objects["ChiliRig"]
rig = moves.make_rig(ao, [bpy.data.objects[n] for n in ("Body", "Coat", "Head")])
nm = rig.n

for pb in ao.pose.bones:
    pb.rotation_mode = "QUATERNION"
bpy.context.scene.render.fps = moves.FPS
ao.animation_data_create()
keys = bpy.data.objects["Head"].data.shape_keys
keys.animation_data_create()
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

    s2 = act.slots.new(id_type="KEY", name="ChiliFace")
    bag = st.channelbag(s2, ensure=True)
    X = np.array([moves.face(moves.CLIPS[name], f / moves.FR * moves.NB) for f in range(moves.FR + 1)])
    X[-1] = X[0]
    for k, n in enumerate(moves.FACE):
        const = np.ptp(X[:, k]) < 1e-4
        fs, a = (fr[[0, -1]], X[[0, -1], k]) if const else (fr, X[:, k])
        fc = bag.fcurves.new(f'key_blocks["{n}"].value')
        fc.keyframe_points.add(len(fs))
        fc.keyframe_points.foreach_set("co", np.stack([fs, a], 1).ravel())
        fc.keyframe_points.foreach_set("interpolation", np.ones(len(fs), int))
        fc.update()

    I = rig.i
    F_pts = np.array([[x[1][I["foot_" + s]] for s in "lr"] for x in QX])
    step_max = max(float(np.abs(np.diff(q, axis=0)).max()), 0.0)
    print(f"CLIP {name:<18s} foot_min={F_pts[..., 1].min() - rig.H[I['foot_l']][1]:+.3f}  max_qstep={step_max:.2f}  {time.time()-t0:.1f}s")

ao.animation_data.action = bpy.data.actions[want[0]]
ao.animation_data.action_slot = bpy.data.actions[want[0]].slots[0]
for name in want:      # the glTF exporter finds the acting of the face only on NLA strips (one track per clip); muted, so they do not play on top of each other in Blender
    act = bpy.data.actions[name]
    tr = keys.animation_data.nla_tracks.new()
    tr.name = name
    sp = tr.strips.new(name, 0, act)
    sp.action_slot = act.slots[1]
    tr.mute = True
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
n_shapes = len(bpy.data.objects["Head"].data.shape_keys.key_blocks) - 1
print(f"EXPORTED {OUT_GLB}: {len(meshes)} meshes, {len(ao.data.bones)} bones, {n_shapes} blendshapes, {len(want)} clips, {tris} tris, {os.path.getsize(OUT_GLB)} bytes")

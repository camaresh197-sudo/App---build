"""Stage 3 - blender -b --factory-startup -P build.py -- g.blend TEXDIR OUT.blend [OUT.glb] [--clips a,b]
Materials, all dance clips as actions, eye look, export."""
import bpy, sys, os, time
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[sys.argv.index("--") + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0])
import mats, moves
mats.assign(A[1]); ao = bpy.data.objects["MamaRig"]; B = list(ao.data.bones); nm = [b.name for b in B]
sk = bpy.data.objects["Skin"].data; bv = BVHTree.FromPolygons([v.co[:] for v in sk.vertices], [tuple(p.vertices) for p in sk.polygons]); C = moves.C
def surf(o, d):
    h = bv.ray_cast(Vector(C @ o), Vector(C @ d)); q, n = np.array(h[0]) @ C, np.array(h[1]) @ C; return q, n * -np.sign(n @ d)
rig = moves.Rig(nm, [nm.index(b.parent.name) if b.parent else -1 for b in B], np.array([b.head_local for b in B]), np.array([b.tail_local for b in B]), np.array([np.array(b.matrix_local.to_3x3()) for b in B]), surf)
# torso and legs for the hands to collide with
vn_ = {g.index: g.name for g in bpy.data.objects["Skin"].vertex_groups}; w_ = np.zeros((len(sk.vertices), len(nm)))
for v in sk.vertices:
    for g in v.groups: w_[v.index, nm.index(vn_[g.group])] = g.weight
w_ /= np.maximum(w_.sum(1, keepdims=True), 1e-9); top_ = [nm[i] for i in w_.argmax(1)]; ok_ = np.array([n.split("_")[0] in ("pelvis", "spine", "belly", "breast", "butt", "thigh", "calf") for n in top_])
fc_ = [tuple(p.vertices) for p in sk.polygons if all(ok_[i] for i in p.vertices)]; us_ = sorted({i for f in fc_ for i in f}); ix_ = {i: k for k, i in enumerate(us_)}; W_ = w_[us_]
rig.body = (np.array([sk.vertices[i].co[:] for i in us_]) @ C, {k: (np.nonzero(W_[:, k] > 1e-3)[0], W_[W_[:, k] > 1e-3, k]) for k in range(len(nm)) if (W_[:, k] > 1e-3).any()}, [tuple(ix_[i] for i in f) for f in fc_])
# head and body part company (only the head carries face shapes); normals are kept from the one-piece mesh so the neck stays seamless
so = bpy.data.objects["Skin"]; me = so.data; mi = np.zeros(len(me.polygons), int); me.polygons.foreach_get("material_index", mi); vn = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("normal", vn); at = me.attributes.new("keepn", "FLOAT_VECTOR", "POINT"); at.data.foreach_set("vector", vn)
bd = so.copy(); bd.data = me.copy(); bd.name = "Body"; bpy.context.scene.collection.objects.link(bd); so.name = "Head"; import bmesh
for o, m in ((bd, 0), (so, 1)):
    b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index != m], context="FACES"); b.to_mesh(o.data); b.free()
bd.shape_key_clear()
for o, m in ((bd, 0), (so, 1)):
    me = o.data; mt = me.materials[m]; me.materials.clear(); me.materials.append(mt); me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), int)); vn = np.zeros(len(me.vertices) * 3); me.attributes["keepn"].data.foreach_get("vector", vn); me.normals_split_custom_set_from_vertices(vn.reshape(-1, 3)); me.attributes.remove(me.attributes["keepn"]); me.name = o.name
for pb in ao.pose.bones: pb.rotation_mode = "QUATERNION"
bpy.context.scene.render.fps = 30; ao.animation_data_create(); want = A[A.index("--clips") + 1].split(",") if "--clips" in A else list(moves.CLIPS); t0 = time.time()
for name in want:
    q, l, QX = moves.bake(rig, moves.CLIPS[name]); act = bpy.data.actions.new(name); act.use_fake_user = True; slot = act.slots.new(id_type="OBJECT", name="MamaRig"); st = act.layers.new("L").strips.new(type="KEYFRAME"); bag = st.channelbag(slot, ensure=True); fr = np.arange(moves.FR + 1, dtype=float)
    for k, n in enumerate(nm):
        for path, arr, rest in (("rotation_quaternion", q[:, k], (1, 0, 0, 0)), ("location", l[:, k], (0, 0, 0))):
            if path == "location" and np.abs(arr).max() < 1e-5: continue
            const = np.ptp(arr, axis=0).max() < 1e-5; fs = fr[[0, -1]] if const else fr; a = arr[[0, -1]] if const else arr
            for i in range(a.shape[1]):
                fc = bag.fcurves.new('pose.bones["%s"].%s' % (n, path), index=i); fc.keyframe_points.add(len(fs)); fc.keyframe_points.foreach_set("co", np.stack([fs, a[:, i]], 1).ravel()); fc.keyframe_points.foreach_set("interpolation", np.ones(len(fs), int)); fc.update()
    # checks: feet slide / penetrate, wrists inside the belly
    I = rig.i; F = np.array([[x[1][I["foot_" + s]] for s in "lr"] for x in QX]); W = np.array([[x[0][I["spine_01"]].T @ (x[1][I["hand_" + s]] - x[1][I["spine_01"]]) + rig.H[I["spine_01"]] for s in "lr"] for x in QX]); e = (W - [0, 1.08, .10]) / [.20, .20, .24]; step = max(np.abs(np.diff(q, axis=0)).max(), 0)
    print("CLIP %-13s foot min %.3f  wrist-belly %.2f  max quat step %.2f  %.1fs" % (name, F[..., 1].min() - rig.H[I["foot_l"]][1], np.linalg.norm(e, axis=-1).min(), step, time.time() - t0))
ao.animation_data.action = bpy.data.actions[want[0]]; ao.animation_data.action_slot = bpy.data.actions[want[0]].slots[0]; bpy.context.scene.frame_end = moves.FR
bpy.ops.wm.save_as_mainfile(filepath=A[2], compress=True)
if len(A) > 3 and A[3].endswith(".glb"):
    for o in bpy.data.objects: o.select_set(True)
    for o in bpy.data.objects:
        if o.type == "MESH":
            for a in [a.name for a in o.data.attributes if a.name in ("tag", "orig", "mat", "m_lip", "m_lid")]: o.data.attributes.remove(o.data.attributes[a])
    bpy.ops.export_scene.gltf(filepath=A[3], export_format="GLB", use_selection=True, export_animation_mode="ACTIONS", export_force_sampling=False, export_optimize_animation_size=True, export_morph=True, export_morph_normal=True, export_morph_tangent=False, export_tangents=False, export_yup=True, export_def_bones=False, export_image_format="AUTO", export_all_influences=False, export_extras=False)
    print("GLB", os.path.getsize(A[3]))

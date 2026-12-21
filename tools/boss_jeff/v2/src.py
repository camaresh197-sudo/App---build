"""One-off: keep what v2 reuses from the v57 GLB (rig, face with its 41 shapes, hands, stain, drool, eyes).
blender -b --factory-startup -P src.py -- jeff_old.glb src.blend"""
import bpy, sys
A = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=A[0])
KEEP = ("Jeff_0_skin", "Jeff_11_eye", "Jeff_12_iris", "Jeff_18_lens", "Jeff_19", "Jeff_5_gold", "Jeff_25_drool", "Jeff_face_0", "Jeff_face_1", "Jeff_face_2", "Jeff_face_3", "Jeff_face_4", "Jeff_face_5", "Jeff_face_6", "Jeff_face_7", "Jeff_face_8", "Jeff_face_9", "Jeff_stain", "Jeff_4_", "Jeff_9_", "Jeff_10_", "Jeff_21", "Jeff_22", "Jeff_23", "Jeff_3_", "Jeff_8_", "Jeff_1_", "Jeff_2_")
for o in list(bpy.data.objects):
    if o.type != "ARMATURE" and not o.name.startswith(KEEP): bpy.data.objects.remove(o)
for a in list(bpy.data.actions): bpy.data.actions.remove(a)
for o in bpy.data.objects: o.animation_data_clear()
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=A[1], compress=True)

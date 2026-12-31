"""Export the baked actions of tools/fighters/Cam.blend (walk, run, idle, ...) to a temporary GLB, which
tools/fighters/bake_cam_gait.gd then bakes into art/cam_walk.res and art/cam_run.res for rig_cam.gd.

    blender -b tools/fighters/Cam.blend --python tools/fighters/export_cam_gait.py
    godot --headless --path godot/hula --import
    godot --headless --path godot/hula -s res://../tools/fighters/bake_cam_gait.gd   (see bake_cam_gait.gd)
    then delete godot/hula/art/cam_gait_tmp.glb and re-run --import

Only the armature and its actions are exported (no meshes, no materials), so the file is small.
"""
import bpy, os
out = os.path.join(os.getcwd(), "godot", "hula", "art", "cam_gait_tmp.glb")
if not os.path.isdir(os.path.dirname(out)):
    out = r"E:\wt_autori_push\godot\hula\art\cam_gait_tmp.glb"
for o in list(bpy.data.objects):
    if o.type != "ARMATURE":
        bpy.data.objects.remove(o, do_unlink=True)
rig = bpy.data.objects["DuoRig"]
bpy.context.view_layer.objects.active = rig
for o in bpy.data.objects:
    o.select_set(o == rig)
rig.animation_data_create()
rig.animation_data.action = None
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=True, export_animations=True,
    export_animation_mode='ACTIONS', export_frame_range=False, export_force_sampling=True,
    export_anim_single_armature=True, export_skins=False, export_morph=False, export_yup=True,
    export_apply=False, export_optimize_animation_size=False, export_optimize_animation_keep_anim_armature=True)
print("EXPORTED", out)

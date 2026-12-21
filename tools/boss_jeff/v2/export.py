"""Stage 3: blender -b --factory-startup -P export.py -- g.blend TEXDIR OUT.blend MESH.glb   (meshes only; splice.py puts them on Jeff's rig + clips)"""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mats
A = sys.argv[sys.argv.index("--") + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0]); mats.assign(os.path.abspath(A[1])); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A[2]), compress=True)
for o in bpy.data.objects:
    o.select_set(True)
    if o.type == "MESH": [o.data.attributes.remove(o.data.attributes[a]) for a in [a.name for a in o.data.attributes if a.name in ("tag", "mat", "orig")]]
bpy.ops.export_scene.gltf(filepath=os.path.abspath(A[3]), export_format="GLB", use_selection=True, export_animations=False, export_morph=True, export_morph_normal=False, export_tangents=False, export_apply=False, export_all_influences=False, export_extras=False)

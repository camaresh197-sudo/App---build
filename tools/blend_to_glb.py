"""Export the rigged .blend back out as a skinned glTF (.glb).

blender/character_rigged.blend is the MASTER for the character's mesh: edit it
in Blender and run this to publish. Do not regenerate the mesh from code (the
shotter "glb" export is frozen) - that would clobber the Blender edits.

The .blend lives outside the Godot project (see rig_to_armature.py): a .blend
inside res:// makes Godot's import abort when Blender is unavailable, which
leaves the game with no audio and no textures.

    blender --background --factory-startup --python blend_to_glb.py -- <in.blend> <out.glb>
"""
import sys
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SRC, DST = argv[0], argv[1]

bpy.ops.wm.open_mainfile(filepath=SRC)

# export every object except the reference collection: game_face_ref holds the face the game draws from code
# (captured by tools/wb/gameface.gd) for viewing in Blender only; exported, the phone would draw it twice.
# The archive_unused_in_game collection IS exported: the game still reads some of those parts (teeth, head_12).
SKIP = "game_face_ref"
if SKIP in bpy.data.collections:
    ref = bpy.data.collections[SKIP]
    for o in list(ref.all_objects):
        bpy.data.objects.remove(o)   # in memory only; the .blend is not saved
    print("GLB: left out %s" % SKIP)
# hidden collections are skipped by the depsgraph, and their skinned meshes then export in local space (wrong):
# show every collection for the export, in memory only
for c in bpy.data.collections:
    c.hide_viewport = False; c.hide_render = False
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
bpy.context.view_layer.objects.active = arm

bpy.ops.export_scene.gltf(
    filepath=DST,
    export_format="GLB",
    use_selection=False,
    export_apply=False,
    export_skins=True,
    export_yup=True,
    export_animations=False,
    export_texcoords=True,   # keep UVMap on the face: without it the albedo is mis-mapped in Godot
)
print("GLB: wrote", DST)

"""Put the game's code-drawn face into a .blend as a reference, and archive the parts the game no longer draws.

    python3.13 -I tools/wb/gameface_merge.py -- IN.blend GAMEFACE.glb OUT.blend

GAMEFACE.glb comes from tools/wb/gameface.gd (run it after any face change in scripts/hero3d.gd).
- game_face_ref: the captured face, parented to the head bone. View-only: tools/blend_to_glb.py (CI) and
  wb.py export leave it out, so the phone never draws it twice. Edits to it do NOT reach the game; the face
  is changed in hero3d.gd. Re-running replaces this collection's contents.
- archive_unused_in_game: file parts the game hides (HEAD_FROM_CODE, TEETH off, HAIR_ON off). Hidden in
  Blender, still exported (the game reads some of them), so the exported .glb stays byte-identical.
"""
import sys
import bpy

SRC, GLB, DST = sys.argv[sys.argv.index("--") + 1:]
# measured 2026-12-03 from the running game (layers 0 or not visible), minus hoop_0 (the game shows its own copy)
ARCHIVE = ("brow_l_0,brow_l_1,brow_l_2,brow_r_0,brow_r_1,brow_r_2,hair_l_0,hair_r_0,head_118,head_12,head_21,head_27,"
           "iris_l_1,iris_r_1,lidl_l_0,lidl_r_0,lidu_l_0,lidu_r_0,mouth_cav_0,mustm_l,mustm_r,neck_1,neck_2,pupil_l_0,"
           "pupil_r_0,shine2_l_0,shine2_r_0,shine_l_0,shine_r_0,teeth_l,teeth_u,white_l_1,white_r_1").split(",")

bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == "ARMATURE")


def coll(name, tag):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name); sc.collection.children.link(c)
    c.color_tag = tag
    return c


ref = coll("game_face_ref", "COLOR_05")
for o in list(ref.all_objects):
    bpy.data.objects.remove(o)
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=GLB)
new = [o for o in bpy.data.objects if o not in before]
n = 0
for o in new:
    if o.type != "MESH":
        continue
    mw = o.matrix_world.copy()
    for c in list(o.users_collection):
        c.objects.unlink(o)
    ref.objects.link(o)
    o.parent = arm; o.parent_type = "BONE"; o.parent_bone = "head"
    o.matrix_world = mw
    n += 1
for o in new:
    if o.type != "MESH":
        bpy.data.objects.remove(o)
arc = coll("archive_unused_in_game", "COLOR_07")
for name in ARCHIVE:
    o = bpy.data.objects.get(name)
    if o is not None and arc not in o.users_collection:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        arc.objects.link(o)
arc.hide_viewport = True; arc.hide_render = True
print(f"gameface_merge: {n} game face meshes in game_face_ref; {len(arc.objects)} parts in archive_unused_in_game")
bpy.ops.wm.save_as_mainfile(filepath=DST)

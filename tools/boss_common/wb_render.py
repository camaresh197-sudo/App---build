# wb_render.py: quick Workbench views of named objects in a .blend (for checking geometry by eye; v46).
# blender -b FILE.blend --python tools/boss_common/wb_render.py -- OUT.png "obj1,obj2" [views=front,side,34,back,top,bottom] [size=500]
#   [--mr N] multires level  [--zoom K] tighter framing  [--xray] see-through
import bpy, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
OUT, NAMES = a[0], a[1].split(",")
VIEWS = (a[2] if len(a) > 2 and not a[2].startswith("--") else "front,side,34").split(",")
SIZE = int(a[3]) if len(a) > 3 and not a[3].startswith("--") else 500
opt = lambda k, d: a[a.index(k) + 1] if k in a else d
MR = int(opt("--mr", "-1")); ZOOM = float(opt("--zoom", "1.0"))
scn = bpy.context.scene
objs = [bpy.data.objects[n] for n in NAMES]
for o in scn.objects: o.hide_render = o not in objs
for o in objs:
    for m in o.modifiers:
        if m.type == "MULTIRES" and MR >= 0: m.render_levels = MR
scn.render.engine = "BLENDER_WORKBENCH"
for m in bpy.data.materials:                       # --mat: show each material's base colour
    bsdf = m.node_tree.nodes.get("Principled BSDF") if m.use_nodes and m.node_tree else None
    if bsdf: m.diffuse_color = tuple(bsdf.inputs["Base Color"].default_value)
sh = scn.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL" if "--mat" in a else "OBJECT"; sh.show_cavity = True
sh.cavity_type = "BOTH"; sh.show_xray = "--xray" in a
scn.render.resolution_x = scn.render.resolution_y = SIZE; scn.render.film_transparent = False
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
c = (mn + mx) / 2; r = (mx - mn).length / 2 / ZOOM
cam = bpy.data.objects.new("wbcam", bpy.data.cameras.new("wbcam")); scn.collection.objects.link(cam); scn.camera = cam
cam.data.type = "ORTHO"; cam.data.ortho_scale = r * 2.1
dirs = {"front": (0, -1, 0), "back": (0, 1, 0), "side": (1, 0, 0), "sideR": (-1, 0, 0), "34": (0.7, -0.7, 0.15), "top": (0, -0.01, 1), "bottom": (0, -0.01, -1)}
from PIL import Image
tiles = []
for v in VIEWS:
    d = Vector(dirs[v]).normalized()
    cam.location = c + d * r * 4; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = r * 10
    scn.render.filepath = OUT + ".%s.png" % v
    bpy.ops.render.render(write_still=True)
    tiles.append(Image.open(scn.render.filepath))
W = Image.new("RGB", (SIZE * len(tiles), SIZE), "white")
for i, t in enumerate(tiles): W.paste(t.convert("RGB"), (i * SIZE, 0))
W.save(OUT)
import os
for v in VIEWS: os.remove(OUT + ".%s.png" % v)
print("WB saved", OUT)

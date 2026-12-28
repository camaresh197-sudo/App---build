"""Contact sheet: blender -b FILE.blend|- --factory-startup -P view.py -- file out.png [views] [--clay] [--res WxH] [--action NAME --frames a,b,c] [--keys name=v,...]"""
import bpy, math, sys, os
from mathutils import Vector
A = sys.argv[sys.argv.index("--") + 1:]
def opt(k, d=None): return A[A.index(k) + 1] if k in A else d
src, out = A[0], os.path.abspath(A[1])
if src.endswith(".blend"): bpy.ops.wm.open_mainfile(filepath=src)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=src)
HZ = float(opt("--hz", "1.66")); V = {"front": (0, 0, 6.2, .90, 19), "q": (35, 5, 6.2, .93, 20), "side": (90, 0, 6.2, .93, 20), "back": (180, 0, 6.2, .93, 20), "bq": (145, 10, 6.2, .93, 20),
     "head": (0, 0, 2.2, HZ, 11), "headq": (35, 0, 2.2, HZ, 11), "heads": (90, 0, 2.2, HZ, 11), "headb": (180, 5, 2.2, HZ, 11), "headt": (30, 45, 2.2, HZ + .03, 12), "face": (0, 0, 2.2, HZ - .03, 6), "faceq": (40, -5, 2.2, HZ - .03, 6), "torso": (20, 0, 3, 1.25, 16), "pack": (155, 10, 3, 1.25, 13),
     "feet": (35, 15, 3, .10, 9), "feets": (90, 3, 3, .10, 9), "legs": (15, 0, 4, .55, 17), "legb": (180, 0, 4, .55, 17), "hand": (60, 10, 2.2, .9, 11), "wide": (0, 3, 7.5, 1.0, 22),
     "duo": (20, 6, 6.4, .92, 23), "cat": (90, 2, 3.2, .24, 15), "catq": (35, 12, 3.2, .24, 14), "catf": (0, 3, 3.2, .24, 12), "catb": (180, 8, 3.2, .24, 13), "cath": (0, 2, 2.2, .36, 6.5), "cathq": (40, 5, 2.2, .36, 6.5)}
CX = [float(q) for q in opt("--cat", ".52,.02").split(",")]
views = (opt("--views") or "front,q,side,back,head,headq").split(",")
w, h = [int(x) for x in opt("--res", "360x520").split("x")]
S = bpy.context.scene; S.render.engine = "CYCLES"; S.cycles.device = "CPU"; S.cycles.samples = int(opt("--spp", "12")); S.cycles.use_denoising = True; S.cycles.max_bounces = 3
S.render.resolution_x, S.render.resolution_y = w, h; S.render.resolution_percentage = 100; S.render.use_persistent_data = True
S.view_settings.view_transform = "Standard"
W = bpy.data.worlds.new("vw"); S.world = W; W.use_nodes = True; bg = W.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.42, .38, .5, 1); bg.inputs[1].default_value = .75
for o in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA")]: bpy.data.objects.remove(o)
for n, e, x, z in (("k", 2.6, 50, -35), ("f", .8, 65, 60), ("r", 1.6, 60, 200)):
    o = bpy.data.objects.new(n, bpy.data.lights.new(n, "SUN")); S.collection.objects.link(o); o.data.energy = e; o.data.angle = .15; o.rotation_euler = (math.radians(x), 0, math.radians(z))
if "--clay" in A:
    m = bpy.data.materials.new("clay"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.7, .5, .42, 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .5
    S.view_layers[0].material_override = m
c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); S.collection.objects.link(c); S.camera = c
arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
if opt("--action"):
    ac = bpy.data.actions[opt("--action")]; arm.animation_data_create()
    for t in list(arm.animation_data.nla_tracks): arm.animation_data.nla_tracks.remove(t)
    arm.animation_data.action = ac
    try: arm.animation_data.action_slot = ac.slots[0]
    except Exception as e: print(e)
for kv in (opt("--keys") or "").split(","):
    if kv:
        k, v = kv.split("=")
        for o in bpy.data.objects:
            if o.type == "MESH" and o.data.shape_keys and k in o.data.shape_keys.key_blocks: o.data.shape_keys.key_blocks[k].value = float(v)
frames = [int(x) for x in (opt("--frames") or "0").split(",")]
import numpy as np
rows = []
for fr in frames:
    S.frame_set(fr); row = []
    for v in views:
        yaw, pit, d, z, fov = V[v]; a, p = math.radians(yaw), math.radians(pit)
        T = Vector((CX[0], CX[1] - (.20 if v.startswith('cath') else 0), z)) if v.startswith('cat') else Vector((.22 if v == 'duo' else 0, 0, z)); c.location = T + Vector((math.sin(a) * math.cos(p), -math.cos(a) * math.cos(p), math.sin(p))) * d
        c.data.angle = math.radians(fov); c.rotation_euler = (T - c.location).to_track_quat("-Z", "Y").to_euler()
        f = out + "_%s.png" % v; S.render.filepath = f; bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(f); row.append(np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]); bpy.data.images.remove(im); os.remove(f)
    rows.append(row)
flat = [x for r in rows for x in r]; n = int(opt("--cols", str(len(views) if len(frames) > 1 else min(4, len(flat)))))
while len(flat) % n: flat.append(np.ones_like(flat[0]) * .2)
sh = np.concatenate([np.concatenate(flat[i:i + n], 1) for i in range(0, len(flat), n)], 0)
im = bpy.data.images.new("s", sh.shape[1], sh.shape[0]); im.pixels = sh[::-1].ravel(); im.filepath_raw = out; im.file_format = "PNG"; im.save(); print("SHEET", out)

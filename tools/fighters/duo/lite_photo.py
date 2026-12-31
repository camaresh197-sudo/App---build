"""Photographs of the dense cat, evenly lit, from all round: the light cat is painted from them (lite_cat.project), so she keeps the coat she had.
blender -b Cam_full.blend --python lite_photo.py -- DIR part parts"""
import bpy, sys, os, numpy as np
from mathutils import Vector
DIR, PART, PARTS = sys.argv[sys.argv.index("--") + 1:][:3]; os.makedirs(DIR, exist_ok=True); O = bpy.data.objects; S = bpy.context.scene; A = O["DuoRig"]
if A.animation_data: A.animation_data.action = None
for b in A.pose.bones: b.matrix_basis.identity()
KEEP = ("Cat_head", "Cat_body", "Cat_fur", "Cat_fur_short")
for o in O: o.hide_render = o.name not in KEEP
for m in {s.material for n in KEEP for s in O[n].material_slots}:
    b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"); b.inputs["Specular IOR Level"].default_value = 0
w = bpy.data.worlds.new("even"); w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1; S.world = w
r = S.render; r.engine = "CYCLES"; S.cycles.samples = 24; S.cycles.use_denoising = True; S.cycles.max_bounces = 10; S.cycles.diffuse_bounces = 1; S.cycles.transparent_max_bounces = 24; r.film_transparent = True; r.resolution_percentage = 100; S.view_settings.view_transform = "Raw"; r.image_settings.file_format = "OPEN_EXR"; r.image_settings.color_mode = "RGBA"; r.threads_mode = "FIXED"; r.threads = max(1, 4 // int(PARTS))
HEAD = [(0, 0), (45, 0), (-45, 0), (90, 5), (-90, 5), (0, 40), (0, 82), (40, 38), (-40, 38), (0, -35), (45, -30), (-45, -30)]; BODY = [(0, 0), (90, 0), (-90, 0), (45, 10), (-45, 10), (135, 10), (-135, 10), (180, 10), (0, 88), (90, 42), (-90, 42), (90, -40), (-90, -40), (180, -30)]
V = [("h", a, e, (.52, -.115, .325), .25, 1100) for a, e in HEAD] + [("b", a, e, (.52, .15, .19), .68, 1100) for a, e in BODY]
c = O.new("cam", bpy.data.cameras.new("cam")); c.data.type = "ORTHO"; S.collection.objects.link(c); S.camera = c
for i, (k, az, el, at, size, px) in enumerate(V):
    if i % int(PARTS) != int(PART): continue
    a, e = np.radians(az), np.radians(el); d = Vector((np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e))); c.location = Vector(at) + d * 2; c.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); c.data.ortho_scale = size; r.resolution_x = r.resolution_y = px; r.filepath = f"{DIR}/{k}{i:02d}.exr"; bpy.context.view_layer.update(); bpy.ops.render.render(write_still=True); m = np.array(c.matrix_world); im = bpy.data.images.load(r.filepath); im.colorspace_settings.name = "Non-Color"; q = np.empty(px * px * 4, np.float32); im.pixels.foreach_get(q); np.savez_compressed(f"{DIR}/{k}{i:02d}.npz", im=q.reshape(px, px, 4).astype(np.float16), m=m, size=size, d=np.array(d), kind=k); os.remove(r.filepath); bpy.data.images.remove(im); print("PHOTO", k, i, flush=True)

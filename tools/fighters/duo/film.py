"""Frames of a baked clip on moving ground.  blender -b CLIPS.blend -P film.py -- OUTDIR clip view part parts   (30 pictures a second; view: side = from her side, q = front quarter, from her side)"""
import bpy, sys, os, math
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.modules.setdefault("posing", __import__("posing")); import man_gait
D, KIND, VIEW, PART, PARTS = sys.argv[sys.argv.index("--") + 1:][:5]; rig = bpy.data.objects["DuoRig"]; act = bpy.data.actions[KIND]; rig.animation_data_create(); rig.animation_data.action = act; rig.animation_data.action_slot = act.slots[0]
s = bpy.context.scene; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; b = w.node_tree.nodes["Background"]; b.inputs[0].default_value = (.30, .31, .33, 1); b.inputs[1].default_value = .85
GAIT = KIND in man_gait.SPEED; speed = man_gait.SPEED[KIND] if GAIT else 0; per = man_gait.SECONDS[KIND] if GAIT else act.frame_end / 60; gap = speed * per / (2 if KIND == "walk" else 4) if GAIT else .5; P, F, M = [], [], []      # stripes: whole numbers of them pass in one loop
N, WIDE = (12, 9) if VIEW == "side" else (int(30 / gap), 30)            # the floor fills the slanting view
for i in range(-N, N + 1):
    for a, c, m in ((0, .5, 0), (.5, 1, 1)): k = len(P); y0, y1 = (i + a) * gap, (i + c) * gap; P += [(-WIDE, y0, 0), (WIDE, y0, 0), (WIDE, y1, 0), (-WIDE, y1, 0)]; F.append((k, k + 1, k + 2, k + 3)); M.append(m)
me = bpy.data.meshes.new("ground"); me.from_pydata(P, [], F); g = bpy.data.objects.new("ground", me); s.collection.objects.link(g)
for v in (.25, .20):
    m = bpy.data.materials.new("g"); m.use_nodes = True; p = m.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (v, v, v * 1.03, 1); p.inputs["Roughness"].default_value = 1; p.inputs["Specular IOR Level"].default_value = 0; me.materials.append(m)
me.polygons.foreach_set("material_index", M)
yaw, pit, c = dict(side=(90, 5, (.2, .02, .90)), q=(32, 9, (.24, 0, .88)))[VIEW]; HIGH = 3.62 if KIND == "hop" else 2.12; c = (c[0], c[1], HIGH / 2 - .17) if KIND == "hop" else c; big = HIGH / 2.12; c = Vector(c); y, p = math.radians(yaw), math.radians(pit); v = Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))); side = Vector((math.cos(y), math.sin(y), 0))
cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; cam.ortho_scale = HIGH; co = bpy.data.objects.new("c", cam); co.location = c + v * 9; co.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler(); s.collection.objects.link(co); s.camera = co
for a, d, h, size, e in ((-.45, 1.5, .95, .7, 27), (1.3, 1.4, .1, .9, 8), (-1.5, 1.0, 0, .9, 6), (.4, -1.4, 1.0, .6, 14)):
    q = bpy.data.lights.new("l", "AREA"); q.shape = "DISK"; q.size = size * 2.9 * big; q.energy = e * 8.2 * big ** 2; o = bpy.data.objects.new("l", q); o.location = c + (side * a + v * d + Vector((0, 0, h))) * 2.9 * big; o.rotation_euler = (c - o.location).to_track_quat("-Z", "Y").to_euler(); s.collection.objects.link(o)
s.render.engine = "CYCLES"; s.cycles.use_denoising = True; s.cycles.samples = 10; s.cycles.max_bounces = 3; s.cycles.transparent_max_bounces = 48; s.render.use_persistent_data = True; s.view_settings.view_transform = "Standard"; s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 720, 760, 100; s.render.fps = 60
n = round(per * 30) + (KIND == "hop"); KB = [b_ for k in bpy.data.shape_keys for b_ in k.key_blocks if b_.name in ("blink_L", "blink_R")]; BL = {"idle": (.95, 3.35), "hop": (1.22,)}.get(KIND, ())
for i in range(int(PART), n, int(PARTS)):
    s.frame_set(i * 2); shut = max([0] + [max(0, 1 - abs(i / 30 - b_ - .06) / .085) for b_ in BL])      # he blinks (the game does this itself)
    for k in KB: k.value = min(shut * 1.4, 1)
    g.location.y = (speed * i / 30) % gap; s.render.filepath = os.path.join(D, "%s_%s_%02d.png" % (KIND, VIEW, i)); bpy.ops.render.render(write_still=True)

# Dance test: open the built patrick.blend, play an action, render frames, and report any
# mesh that does not move (an unskinned part is a "miss" you only see by measuring).
import bpy, math, os, sys
from mathutils import Vector
OUTD = os.environ.get("OUTD", "/tmp/patrick_d"); os.makedirs(OUTD, exist_ok=True)
WANT = os.environ.get("ACT", "dance")
bpy.ops.wm.open_mainfile(filepath=os.environ.get("BLEND", "/tmp/patrick_build/patrick.blend"))
scn = bpy.context.scene
rig = bpy.data.objects["PatrickRig"]
acts = [a.name for a in bpy.data.actions]
print("ACTIONS", len(acts), acts[:12])
name = WANT if WANT in acts else next((a for a in acts if WANT.lower() in a.lower()), acts[0])
act = bpy.data.actions[name]
print("PLAY", name, "range", act.frame_range[:])
rig.animation_data_create()
rig.animation_data.action = act
if hasattr(act, "slots") and len(act.slots) and hasattr(rig.animation_data, "action_slot"):
    rig.animation_data.action_slot = act.slots[0]
f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])

def sample(frame):
    scn.frame_set(frame)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in scn.objects:
        if o.type != "MESH": continue
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        out[o.name] = [me.vertices[i].co.copy() for i in range(len(me.vertices))]
        ev.to_mesh_clear()
    return out

a = sample(f0)
still = []
frames_probe = [int(f0 + (f1 - f0) * t) for t in (0.1, 0.25, 0.4, 0.55, 0.7, 0.85)]
best = {nm: 0.0 for nm in a}
for f in frames_probe:
    bb = sample(f)
    for nm, va in a.items():
        vb = bb.get(nm)
        if not vb: continue
        mv = max(((va[i] - vb[i]).length for i in range(min(len(va), len(vb)))), default=0.0)
        best[nm] = max(best[nm], mv)
still = [(nm, round(v, 4)) for nm, v in best.items() if v < 0.002]
print("STILL %d parts under 2 mm: %s" % (len(still), still[:14]))

from PIL import Image
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = 12
scn.cycles.use_denoising = True
scn.view_settings.view_transform = "Standard"
if not scn.world:
    scn.world = bpy.data.worlds.new("w")
scn.world.use_nodes = True
scn.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.30, 0.28, 0.36, 1)
for nm, en, rx, rz in (("sun2", 3.2, 50, -30), ("fill2", 1.2, 70, 150)):
    o = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); scn.collection.objects.link(o)
    o.data.energy = en; o.rotation_euler = (math.radians(rx), 0, math.radians(rz))
cam = bpy.data.objects.new("dcam", bpy.data.cameras.new("dcam")); scn.collection.objects.link(cam); scn.camera = cam
C = Vector((0, 0, 0.95))
cam.location = Vector((0, -4.4, 0.95)); cam.data.lens = 60
cam.rotation_euler = (C - cam.location).to_track_quat("-Z", "Y").to_euler()
scn.render.resolution_x, scn.render.resolution_y = 600, 800
frames = [f0 + int((f1 - f0) * t) for t in (0.0, 0.2, 0.4, 0.6, 0.8, 0.99)]
ims = []
for k, f in enumerate(frames):
    scn.frame_set(f)
    scn.render.filepath = os.path.join(OUTD, "d_%d.png" % k)
    bpy.ops.render.render(write_still=True)
    ims.append(Image.open(scn.render.filepath).convert("RGB"))
sh = Image.new("RGB", (1800, 1600))
for i, im in enumerate(ims): sh.paste(im, ((i % 3) * 600, (i // 3) * 800))
sh.save(os.path.join(OUTD, "dance_sheet.png"))
print("WROTE dance_sheet.png")

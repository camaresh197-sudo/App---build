# preview_actions.py: a contact sheet of Patrick's animations (Wren v36, 2026-12-09): each action's frames in a row.
# Cycles on the CPU at low samples (no GPU in the cloud container).
# Run:  <python with bpy> tools/boss_starfish/preview_actions.py --blend DIR/patrick.blend --out DIR/patrick_actions.png
import bpy, math, os, sys
from mathutils import Vector
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
arg = lambda k, d=None: args[args.index(k) + 1] if k in args else d
bpy.ops.wm.open_mainfile(filepath=arg("--blend"))
scn = bpy.context.scene
rig = bpy.data.objects["PatrickRig"]
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = int(arg("--samples", 10)); scn.cycles.use_denoising = False
T = 300
scn.render.resolution_x = scn.render.resolution_y = T
w = bpy.data.worlds.new("w"); scn.world = w
if not w.node_tree: w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.26, 0.38, 1)
cam = scn.camera
cam.data.type = "PERSP"; cam.data.lens = 40
def look(loc, tgt):
    cam.location = loc; cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
ROWS = [("idle", (0, 15, 30, 45)), ("walk", (0, 3, 6, 9, 12, 18)), ("dance", (0, 6, 13, 19, 25, 38)),
        ("sing", (0, 13, 25, 38)), ("wave", (0, 8, 14, 20, 32)), ("hit", (0, 3, 8, 18)), ("knockout", (4, 14, 22, 38, 46))]
cols = max(len(f) for _, f in ROWS)
from PIL import Image, ImageDraw
sheet = Image.new("RGB", (T * cols, T * len(ROWS)), (30, 24, 36))
rig.animation_data_create()
for r, (name, frames) in enumerate(ROWS):
    rig.animation_data.action = bpy.data.actions[name]
    if name == "knockout": look((-3.2, -1.2, 1.7), (0, 0.5, 0.35))
    else: look((-1.6, -3.4, 1.3), (0, 0, 0.82))
    for c, f in enumerate(frames):
        scn.frame_set(f)
        path = os.path.join(os.path.dirname(arg("--out")), "_act_%s_%d.png" % (name, f))
        scn.render.filepath = path
        bpy.ops.render.render(write_still=True)
        im = Image.open(path).convert("RGB")
        ImageDraw.Draw(im).text((6, 4), "%s f%d" % (name, f), fill=(255, 255, 255))
        sheet.paste(im, (c * T, r * T)); os.remove(path)
sheet.save(arg("--out"))
print("SHEET", arg("--out"))

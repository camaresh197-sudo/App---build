# render_sheets.py: still contact sheets of Jeff for checking a build by eye (v42, 2026-12-13).
# Run: blender -b --python tools/boss_jeff/render_sheets.py -- <jeff_boss.blend> <out dir> [--what body,face,shapes,poses]
#        [--samples N] [--shapes name1,name2]
#   body   jeff_body.png: full body front, 3/4, side, back (rest pose)
#   face   jeff_face.png: the head close up, front and 3/4, neutral, and the shades slid down (peek) to show the eyes
#   shapes jeff_shapes.png: one small face tile per shape key of Jeff_face (ARKit 52 + extras), each at weight 1.0;
#          jawOpen / mouthClose are shown with the jaw bone open as the game drives them (FB_J jaw 20 deg)
#   poses  jeff_poses.png: frames of idle, dance, sing, slapped (3/4) to check deformation
import bpy, math, os, sys
from mathutils import Vector, Quaternion
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
BLEND, OUT = args[0], args[1]
arg = lambda k, d=None: args[args.index(k) + 1] if k in args else d
WHAT = arg("--what", "body,face,shapes,poses").split(",")
SAMPLES = int(arg("--samples", "24"))
ONLY = arg("--shapes", None)
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=BLEND)
scn = bpy.context.scene
rig = bpy.data.objects["JeffRig"]
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = SAMPLES
scn.cycles.use_denoising = True; scn.render.use_persistent_data = False   # True turned the skin black after ~27 shape-key changes (v46)
scn.cycles.sample_clamp_direct = 3.0; scn.cycles.sample_clamp_indirect = 1.0
w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.26, 0.38, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
for nm, en, rx, rz in (("sun", 3.2, 50, -30), ("fill", 1.1, 70, 150), ("rim", 1.4, 60, 200)):
    o = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); scn.collection.objects.link(o)
    o.data.energy = en; o.rotation_euler = (math.radians(rx), 0, math.radians(rz))
import bmesh
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=4)
me = bpy.data.meshes.new("floor"); bm.to_mesh(me); fl = bpy.data.objects.new("floor", me); scn.collection.objects.link(fl)
fm = bpy.data.materials.new("floor"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.045, 0.016, 0.065, 1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
me.materials.append(fm)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam); scn.camera = cam
def look(eye, target, lens):
    cam.location = Vector(eye); cam.data.lens = lens
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
def shot(path, rx, ry):
    scn.render.resolution_x, scn.render.resolution_y = rx, ry
    scn.render.filepath = path; bpy.ops.render.render(write_still=True)
from PIL import Image, ImageDraw
def sheet(tiles, cols, name, label=True):
    W, H = tiles[0][1].size
    rows = (len(tiles) + cols - 1) // cols
    sh = Image.new("RGB", (W * cols, H * rows), (20, 16, 26))
    for i, (lab, im) in enumerate(tiles):
        if label: ImageDraw.Draw(im).text((4, 3), lab, fill=(255, 255, 255))
        sh.paste(im, ((i % cols) * W, (i // cols) * H))
    p = os.path.join(OUT, name); sh.save(p); print("wrote", p, flush=True)
def tile(path, lab):
    return (lab, Image.open(path).convert("RGB"))
keys = {}
for o in bpy.data.objects:
    if o.type == "MESH" and o.data.shape_keys:
        for k in o.data.shape_keys.key_blocks[1:]: keys.setdefault(k.name, []).append(k); k.value = 0.0
def reset_pose():
    for b in rig.pose.bones:
        b.rotation_mode = "QUATERNION"; b.rotation_quaternion = Quaternion(); b.location = Vector()
rig.animation_data_create(); rig.animation_data.action = None
reset_pose()
T = os.path.join(OUT, "_t.png")
HEAD_C = (0.0, -0.05, 1.80)
if "body" in WHAT:
    tl = []
    for lab, yaw in (("front", 0), ("3/4", -35), ("side", -90), ("back", 180)):
        a = math.radians(yaw); d = 6.4
        look((-math.sin(a) * d, -math.cos(a) * d, 1.25), (0, 0, 1.12), 50); shot(T, 420, 640); tl.append(tile(T, lab))
    sheet(tl, 4, "jeff_body.png")
def jaw_open(deg):
    pb = rig.pose.bones.get("jaw")
    if pb: pb.rotation_quaternion = Quaternion((1, 0, 0), math.radians(deg))
def shades(pk):
    pb = rig.pose.bones.get("shades")
    if pb:      # the shades bone's local axes: X right, Y up the head, Z forward (it hangs off the head bone)
        pb.location = Vector((0, -0.04 * pk, 0.012 * pk))
if "face" in WHAT:
    tl = []
    for lab, yaw, pk in (("front", 0, 0), ("3/4", -35, 0), ("side", -90, 0), ("peek front", 0, 1), ("peek 3/4", -30, 1)):
        shades(pk)
        a = math.radians(yaw); d = 1.25
        look((HEAD_C[0] - math.sin(a) * d, HEAD_C[1] - math.cos(a) * d, HEAD_C[2] + 0.03), HEAD_C, 85); shot(T, 420, 480); tl.append(tile(T, lab))
    shades(0)
    sheet(tl, 5, "jeff_face.png")
if "shapes" in WHAT:
    fo = bpy.data.objects.get("Jeff_face")
    names = [k.name for k in fo.data.shape_keys.key_blocks[1:]] if fo else []
    if ONLY: names = ONLY.split(",")
    tl = []
    shades(1.0)                                   # shades down so the eyes and brows show
    look((HEAD_C[0] + 0.2, HEAD_C[1] - 0.6, HEAD_C[2] - 0.03), (0, -0.06, 1.76), 90)
    for nm in ["neutral"] + names:
        for k in keys.get(nm, []): k.value = 1.0
        if nm in ("jawOpen", "mouthClose"): jaw_open(20)
        if nm == "tongueOut": jaw_open(12)
        shot(T, 220, 240); tl.append(tile(T, nm))
        for k in keys.get(nm, []): k.value = 0.0
        jaw_open(0)
    shades(0)
    sheet(tl, 9, "jeff_shapes.png")
if "poses" in WHAT:
    tl = []
    for an, fr in (("idle", (0, 30)), ("dance", (0, 13, 31)), ("sing", (0, 25)), ("slapped", (3, 10)), ("wave", (14,)), ("groin_hit", (22,))):
        act = bpy.data.actions.get(an)
        if not act: continue
        rig.animation_data.action = act
        for f in fr:
            scn.frame_set(f)
            look((3.4 * math.sin(math.radians(35)), -3.4 * math.cos(math.radians(35)) - 0.2, 1.3), (0, 0, 1.0), 40)
            shot(T, 320, 420); tl.append(tile(T, "%s f%d" % (an, f)))
    rig.animation_data.action = None; reset_pose()
    sheet(tl, 6, "jeff_poses.png")

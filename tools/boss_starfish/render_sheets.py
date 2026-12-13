# render_sheets.py: still contact sheets of Patrick for checking a build by eye (v46, 2026-12-13; after
# tools/boss_jeff/render_sheets.py).
# Run: blender -b --python tools/boss_starfish/render_sheets.py -- <patrick.blend> <out dir> [--what body,face,shapes,visemes,poses]
#        [--samples N] [--shapes name1,name2]
#   body     patrick_body.png: full body front, 3/4, side, back (rest pose)
#   face     patrick_face.png: the head close up, front, 3/4, side, a blink and a look (face bones posed as the game does)
#   shapes   patrick_shapes.png: one small face tile per shape key of Patrick_face, each at weight 1.0 (jawOpen /
#            mouthClose with the jaw bone open as the game drives them, FB_P jaw 28 deg)
#   visemes  patrick_visemes.png: the old lip-sync names (open, wide, round, closed, fv ... derp) through boss.gd's AK_P
#            weights + jaw / eye / lid bone angles, front and 3/4, at the game's distance-ish framing and close up
#   poses    patrick_poses.png: frames of idle, walk, dance, sing, slap, slapped, wave (3/4) to check deformation
import bpy, math, os, sys
from mathutils import Vector, Quaternion
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
BLEND, OUT = args[0], args[1]
arg = lambda k, d=None: args[args.index(k) + 1] if k in args else d
WHAT = arg("--what", "body,face,shapes,visemes,poses").split(",")
SAMPLES = int(arg("--samples", "20"))
ONLY = arg("--shapes", None)
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=BLEND)
scn = bpy.context.scene
rig = bpy.data.objects["PatrickRig"]
for o in list(scn.objects):
    if o.type in ("LIGHT", "CAMERA") or o.name == "floor": bpy.data.objects.remove(o)
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = SAMPLES
scn.cycles.use_denoising = True; scn.render.use_persistent_data = False   # True turned skin black after ~27 shape changes (W287)
scn.cycles.sample_clamp_direct = 3.0; scn.cycles.sample_clamp_indirect = 1.0
scn.view_settings.view_transform = "Standard"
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
eb = rig.data.bones.get("eye.L"), rig.data.bones.get("eye.R")
HEAD_C = ((eb[0].head_local + eb[1].head_local) / 2 + Vector((0, 0, -0.05))) if eb[0] else Vector((0, -0.1, 1.42))

# ---- the face bones exactly as boss.gd drives them (FB_P; quaternions composed on the bone's rest in its local frame).
# Godot's local axes for these bones = Blender's bone axes (all point straight up, roll 0): local X = world X,
# local Y = up the bone (world Z), local Z = world -Y; boss.gd's Vector3.FORWARD (0,0,-1) is local -Z (world +Y).
FB_P = {"jaw": 28.0, "eye_yaw": 28.0, "eye_pitch": 22.0, "lid": 88.0}
def q(ax, deg): return Quaternion(Vector(ax), math.radians(deg))
def face_bones(o):
    """o: ARKit weights (dict) -> pose the face bones like boss.gd _ak_apply"""
    pb = rig.pose.bones
    if "jaw" not in pb: return
    jaw = max(0.0, min(1.0, o.get("jawOpen", 0.0)))
    pb["jaw"].rotation_quaternion = q((1, 0, 0), FB_P["jaw"] * jaw)
    for sd, b in (("Left", ".L"), ("Right", ".R")):
        yaw = (o.get("eyeLookOut" + sd, 0) - o.get("eyeLookIn" + sd, 0)) * (1 if sd == "Left" else -1) * FB_P["eye_yaw"]
        pitch = (o.get("eyeLookDown" + sd, 0) - o.get("eyeLookUp" + sd, 0)) * FB_P["eye_pitch"]
        pb["eye" + b].rotation_quaternion = q((0, 0, -1), yaw) @ q((1, 0, 0), pitch)
        blink = max(0.0, min(1.0, o.get("eyeBlink" + sd, 0))); wide = max(0.0, min(1.0, o.get("eyeWide" + sd, 0)))
        if "lidU" + b in pb: pb["lidU" + b].rotation_quaternion = q((1, 0, 0), FB_P["lid"] * blink - 8 * wide + pitch * 0.5)
        if "lidL" + b in pb: pb["lidL" + b].rotation_quaternion = q((1, 0, 0), -6 * o.get("eyeSquint" + sd, 0) + pitch * 0.2)
    tu = o.get("@tongue_up", 0.0)
    if "tongue.2" in pb: pb["tongue.2"].rotation_quaternion = q((1, 0, 0), -20 * tu)
    if "tongue.3" in pb: pb["tongue.3"].rotation_quaternion = q((1, 0, 0), -35 * tu)
AK_P = {
    "open": {"jawOpen": 1.0, "mouthLowerDown_LR": .30, "mouthUpperUp_LR": .15},
    "wide": {"jawOpen": .35, "mouthStretch_LR": .70, "mouthSmile_LR": .20},
    "round": {"jawOpen": .60, "mouthFunnel": .85, "mouthPucker": .35},
    "closed": {"mouthPress_LR": .60, "mouthRollLower": .05},
    "fv": {"jawOpen": .10, "mouthRollLower": .50, "mouthPress_LR": .20, "teethDown": .5},
    "blink": {"eyeBlink_LR": 1.0},
    "look_left": {"eyeLookOutLeft": 1.0, "eyeLookInRight": 1.0}, "look_right": {"eyeLookInLeft": 1.0, "eyeLookOutRight": 1.0},
    "look_up": {"eyeLookUp_LR": 1.0}, "look_down": {"eyeLookDown_LR": 1.0},
    "smile": {"mouthSmile_LR": 1.0, "cheekSquint_LR": .40}, "frown": {"mouthFrown_LR": 1.0},
    "surprised": {"eyeWide_LR": 1.0, "browInnerUp": .6, "browOuterUp_LR": .5, "jawOpen": .25, "eyePop": .5},
    "tongue_out": {"tongueOut": 1.0},
    "derp": {"eyeLookIn_LR": .9, "eyeBlinkLeft": .5, "tongueOut": 1.0},
}
if os.environ.get("AK_P_JSON"):                      # tuning: override the matrix from a file
    import json; AK_P.update(json.load(open(os.environ["AK_P_JSON"])))
def ak(src):
    """old weights {name: w} -> ARKit weights, as boss.gd (incl. the mouthClose cross-term)"""
    o = {}
    for k, v in src.items():
        if k in AK_P:
            for a, x in AK_P[k].items():
                for nm in ((a[:-3] + "Left", a[:-3] + "Right") if a.endswith("_LR") else (a,)): o[nm] = o.get(nm, 0) + v * x
        else: o[k] = max(o.get(k, 0), v)
    seal = max(src.get("MBP", 0), src.get("closed", 0))
    if seal > 0: o["mouthClose"] = min(1.0, o.get("jawOpen", 0) * 0.9) * seal
    return o
def set_face(o):
    for nm, ks in keys.items():
        for k in ks: k.value = max(0.0, min(1.0, o.get(nm, 0.0)))
    reset_pose(); face_bones(o)
    bpy.context.view_layer.update()

if "body" in WHAT:
    tl = []
    for lab, yaw in (("front", 0), ("3/4", -35), ("side", -90), ("back", 180)):
        a = math.radians(yaw); d = 5.6
        look((-math.sin(a) * d, -math.cos(a) * d, 1.05), (0, 0, 0.92), 50); shot(T, 420, 640); tl.append(tile(T, lab))
    sheet(tl, 4, "patrick_body.png")
    tl = []
    for lab, yaw, tz in (("upper front", 0, 1.05), ("upper 3/4", -35, 1.05), ("legs 3/4", -30, 0.38), ("legs back", 160, 0.38)):
        a = math.radians(yaw); d = 2.2
        look((-math.sin(a) * d, -math.cos(a) * d, tz + 0.15), (0, 0, tz), 50); shot(T, 480, 560); tl.append(tile(T, lab))
    sheet(tl, 4, "patrick_detail.png")
if "face" in WHAT:
    tl = []
    for lab, yaw, o in (("front", 0, {}), ("3/4", -35, {}), ("side", -90, {}), ("blink", 0, ak({"blink": 1})),
                        ("look_left", 0, ak({"look_left": 1})), ("look_up", 0, ak({"look_up": 1}))):
        set_face(o)
        a = math.radians(yaw); d = 1.6
        look((HEAD_C[0] - math.sin(a) * d, HEAD_C[1] - math.cos(a) * d, HEAD_C[2] + 0.05), HEAD_C + Vector((0, 0, 0.03)), 70)
        shot(T, 420, 440); tl.append(tile(T, lab))
    set_face({})
    sheet(tl, 6, "patrick_face.png")
if "shapes" in WHAT:
    fo = bpy.data.objects.get("Patrick_face")
    names = [k.name for k in fo.data.shape_keys.key_blocks[1:]] if fo and fo.data.shape_keys else []
    if ONLY: names = ONLY.split(",")
    tl = []
    for nm in ["neutral"] + names:
        o = {nm: 1.0}
        if nm == "mouthClose": o["jawOpen"] = 1.0
        set_face(o)
        if nm == "mouthClose":
            for k in keys.get("jawOpen", []): k.value = 1.0
        look((HEAD_C[0] + 0.25, HEAD_C[1] - 0.95, HEAD_C[2] + 0.02), HEAD_C + Vector((0, 0, -0.02)), 85)
        shot(T, 220, 240); tl.append(tile(T, nm))
    set_face({})
    sheet(tl, 9, "patrick_shapes.png")
if "visemes" in WHAT:
    tl = []
    names = ["rest", "open", "wide", "round", "closed", "fv", "smile", "frown", "surprised", "tongue_out", "derp", "blink"]
    for nm in names:
        set_face(ak({} if nm == "rest" else {nm: 1.0}))
        look((HEAD_C[0] + 0.3, HEAD_C[1] - 1.1, HEAD_C[2] + 0.02), HEAD_C + Vector((0, 0, -0.03)), 85)
        shot(T, 260, 280); tl.append(tile(T, nm))
    for nm in names:                                  # small: about how big he is in the game's first-person view
        set_face(ak({} if nm == "rest" else {nm: 1.0}))
        look((0.6, -3.6, 1.3), (0, 0, 1.25), 50)
        shot(T, 260, 280); tl.append(tile(T, nm + " (far)"))
    set_face({})
    sheet(tl, 12, "patrick_visemes.png")
if "poses" in WHAT:
    tl = []
    for an, fr in (("idle", (0, 30)), ("walk", (0, 6)), ("dance", (0, 6, 13)), ("sing", (0, 25)), ("slap", (6, 12)),
                   ("slapped", (3,)), ("wave", (14,)), ("knockout", (30,)), ("punch", (12,)), ("throw", (10, 20, 30))):
        act = bpy.data.actions.get(an)
        if not act: continue
        rig.animation_data.action = act
        for f in fr:
            scn.frame_set(f)
            look((3.2 * math.sin(math.radians(35)), -3.2 * math.cos(math.radians(35)) - 0.2, 1.1), (0, 0, 0.85), 40)
            shot(T, 300, 400); tl.append(tile(T, "%s f%d" % (an, f)))
    rig.animation_data.action = None; reset_pose()
    sheet(tl, 7, "patrick_poses.png")
if os.path.exists(T): os.remove(T)

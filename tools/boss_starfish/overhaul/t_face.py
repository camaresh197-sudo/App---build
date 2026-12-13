# Face shape sheet: build the head, build patrick_face.py keys, render each at 1.0.
import bpy, bmesh, math, os
from mathutils import Vector, Matrix, Quaternion
D = os.environ.get("PATRICK_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTD = os.environ.get("OUTD", "/tmp/patrick_f"); os.makedirs(OUTD, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
MATS = {}
def mat(name, hexcol, rough=0.6, metal=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = tuple((int(hexcol[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)) + (1.0,)
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    MATS[name] = m; return m
SKIN = mat("skin_magenta", "9c1f86", 0.5); SPOT = mat("spot_yellow", "ffe36b", 0.5); SHADOW = mat("eyeshadow", "2e0c33", 0.35)
WHITE = mat("eye_white", "fbfbf4", 0.2); PUPIL = mat("pupil", "1b2a3a", 0.3); MOUTH = mat("mouth", "3a0a16", 0.6)
TONGUE = mat("tongue", "ff6f91", 0.4); METAL = mat("studs", "d8dce4", 0.2, 1.0); MOHAWK = mat("mohawk", "a8ff3e", 0.5)
LIPS = mat("lips", "6e0f5c", 0.3); TAPE = mat("clear_tape", "f2f6fb", 0.12)
exec(open(os.path.join(D, "patrick_geom.py")).read())
exec(open(os.path.join(D, "patrick_head.py")).read())
exec(open(os.path.join(D, "patrick_face.py")).read())
head = bpy.data.objects["head"]
names = [k.name for k in head.data.shape_keys.key_blocks]
print("SHAPES", len(names), names)
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = 16; scn.cycles.use_denoising = True
scn.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.26, 0.38, 1)
for nm, en, rx, rz in (("sun", 3.2, 50, -30), ("fill", 1.1, 70, 150), ("rim", 1.4, 60, 200)):
    o = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); scn.collection.objects.link(o)
    o.data.energy = en; o.rotation_euler = (math.radians(rx), 0, math.radians(rz))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam); scn.camera = cam
from PIL import Image
def shot(nm, eye, tgt, lens, rx=700, ry=500):
    cam.location = Vector(eye); cam.data.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scn.render.resolution_x, scn.render.resolution_y = rx, ry
    scn.render.filepath = os.path.join(OUTD, nm + ".png"); bpy.ops.render.render(write_still=True)
    return Image.open(scn.render.filepath).convert("RGB")
def clear():
    for k in head.data.shape_keys.key_blocks:
        if k.name != "Basis": k.value = 0.0
pick = ["mouthSmileLeft", "mouthSmileRight", "mouthPucker", "jawOpen", "eyePop_L"]
ims = []
clear(); ims.append(shot("f_rest", Vector((0.02, -0.42, 1.74)), Vector((0.015, 0, 1.73)), 85))
for n in pick:
    clear(); head.data.shape_keys.key_blocks[n].value = 1.0
    ims.append(shot("f_" + n, Vector((0.02, -0.42, 1.74)), Vector((0.015, 0, 1.73)), 85))
sh = Image.new("RGB", (1400, 1500))
for i, im in enumerate(ims): sh.paste(im, ((i % 2) * 700, (i // 2) * 500))
sh.save(os.path.join(OUTD, "face_sheet.png"))
print("WROTE face_sheet.png")

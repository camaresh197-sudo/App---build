# Body harness: builds patrick_body.py alone and renders the character sheet.
# OUTD=/scratch  blender -b -P overhaul/t_body.py
import bpy, bmesh, math, os, time
from mathutils import Vector, Matrix, Quaternion
D = os.environ.get("PATRICK_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTD = os.environ.get("OUTD", "/tmp/patrick_b"); os.makedirs(OUTD, exist_ok=True)
WITH_HEAD = os.environ.get("WITH_HEAD", "0") == "1"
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
t0 = time.time()
exec(open(os.path.join(D, "patrick_geom.py")).read())
if WITH_HEAD:
    exec(open(os.path.join(D, "patrick_head.py")).read())
    # The head module is authored around z 1.586..2.053; the old character is 1.75 tall
    # with the hip at 0.80, so the head drops onto the body's neck instead of floating.
    hz = min((o.matrix_world @ v.co).z for o in scn.objects if o.type == "MESH" for v in o.data.vertices)
    drop = hz - 1.264
    for o in scn.objects:
        if o.type == "MESH": o.data.transform(Matrix.Translation((0, 0, -drop)))
    print("HEAD dropped %.3f m" % drop)
exec(open(os.path.join(D, "patrick_body.py")).read())
if os.environ.get("RIG") == "1":
    exec(open(os.path.join(D, "patrick_rig.py")).read())
print("BODY built in %.1f s" % (time.time() - t0))
tot = 0
for o in sorted(scn.objects, key=lambda o: o.name):
    if o.type == "MESH":
        sharpen(o, soft_pairs=[("tee_white", "vest_pink"), ("skin_magenta", "jeans_pink")], hard=("studs",))
        n = tris_of(o); tot += n
        print("PART %-16s %6d" % (o.name, n))
print("TOTAL", tot)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUTD, "body.blend"))
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = 16; scn.cycles.use_denoising = True
scn.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.30, 0.28, 0.36, 1)
for nm, en, rx, rz in (("sun", 3.2, 50, -30), ("fill", 1.2, 70, 150), ("rim", 1.4, 60, 200)):
    o = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); scn.collection.objects.link(o)
    o.data.energy = en; o.rotation_euler = (math.radians(rx), 0, math.radians(rz))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam); scn.camera = cam
from PIL import Image
def shot(nm, eye, tgt, lens, rx=500, ry=1000):
    cam.location = Vector(eye); cam.data.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scn.render.resolution_x, scn.render.resolution_y = rx, ry
    scn.render.filepath = os.path.join(OUTD, nm + ".png"); bpy.ops.render.render(write_still=True)
    return Image.open(scn.render.filepath).convert("RGB")
C = Vector((0, 0, 0.95))
ims = [shot("b_front", C + Vector((0, -4.4, 0.05)), C, 60),
       shot("b_34", C + Vector((-2.6, -3.4, 0.15)), C, 60),
       shot("b_side", C + Vector((-4.4, 0, 0.05)), C, 60),
       shot("b_back", C + Vector((0.4, 4.4, 0.1)), C, 60)]
sh = Image.new("RGB", (2000, 2000))
for i, im in enumerate(ims): sh.paste(im, ((i % 2) * 1000, (i // 2) * 1000))
sh.save(os.path.join(OUTD, "body_sheet.png"))
print("WROTE", os.path.join(OUTD, "body_sheet.png"))

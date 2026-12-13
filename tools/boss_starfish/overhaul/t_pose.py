# Pose test: build head + body + rig + weights, rotate a few bones, render.
# Proves the weights deform instead of the mesh staying rigid.
import bpy, bmesh, math, os, time
from mathutils import Vector, Matrix, Quaternion
D = os.environ.get("PATRICK_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTD = os.environ.get("OUTD", "/tmp/patrick_p"); os.makedirs(OUTD, exist_ok=True)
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
hz = min((o.matrix_world @ v.co).z for o in scn.objects if o.type == "MESH" for v in o.data.vertices)
drop = hz - 1.264
for o in scn.objects:
    if o.type == "MESH": o.data.transform(Matrix.Translation((0, 0, -drop)))
exec(open(os.path.join(D, "patrick_body.py")).read())
exec(open(os.path.join(D, "patrick_rig.py")).read())
exec(open(os.path.join(D, "patrick_weights.py")).read())

def turn(bone, axis, deg):
    pb = RIG.pose.bones[bone]
    pb.rotation_mode = "QUATERNION"
    ax = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}[axis]
    local = (pb.bone.matrix_local.to_3x3().inverted() @ ax).normalized()
    pb.rotation_quaternion = pb.rotation_quaternion @ Quaternion(local, math.radians(deg))

turn("upperarm.L", "Y", -55)          # raise his left arm sideways
turn("forearm.L", "Y", -25)
turn("thigh.R", "X", 30)              # step
turn("shin.R", "X", -45)
turn("jaw", "X", 18)
turn("head", "Y", 12)
turn("chest", "Y", -8)
for f in ("index", "middle", "ring", "pinky"):
    for j in (1, 2, 3):
        turn("%s_%d.L" % (f, j), "X", 25)
turn("thumb_1.L", "X", 15)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
for nm in ("upperarm_L", "forearm_L", "hand_L", "thigh_L", "shin_L", "boot_L", "teeth_low", "tongue", "head"):
    o = bpy.data.objects.get(nm)
    if not o: continue
    ev = o.evaluated_get(dg); me = ev.to_mesh()
    mv = max((me.vertices[i].co - o.data.vertices[i].co).length for i in range(len(me.vertices)))
    print("MOVE %-12s %.3f" % (nm, mv))
    ev.to_mesh_clear()

tot = 0
for o in list(scn.objects):
    if o.type == "MESH":
        sharpen(o, soft_pairs=[("tee_white", "vest_pink"), ("skin_magenta", "jeans_pink")], hard=("studs",))
        tot += tris_of(o)
print("POSE TOTAL", tot)
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = 16; scn.cycles.use_denoising = True
scn.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.30, 0.28, 0.36, 1)
for nm, en, rx, rz in (("sun", 3.2, 50, -30), ("fill", 1.2, 70, 150), ("rim", 1.4, 60, 200)):
    o = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); scn.collection.objects.link(o)
    o.data.energy = en; o.rotation_euler = (math.radians(rx), 0, math.radians(rz))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam); scn.camera = cam
from PIL import Image
def shot(nm, eye, tgt, lens, rx=700, ry=1000):
    cam.location = Vector(eye); cam.data.lens = lens
    cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scn.render.resolution_x, scn.render.resolution_y = rx, ry
    scn.render.filepath = os.path.join(OUTD, nm + ".png"); bpy.ops.render.render(write_still=True)
    return Image.open(scn.render.filepath).convert("RGB")
C = Vector((0, 0, 0.95))
ims = [shot("p_front", C + Vector((0, -4.4, 0.05)), C, 60),
       shot("p_34", C + Vector((-2.6, -3.4, 0.15)), C, 60)]
sh = Image.new("RGB", (1400, 1000))
for i, im in enumerate(ims): sh.paste(im, (i * 700, 0))
sh.save(os.path.join(OUTD, "pose_sheet.png"))
print("WROTE pose_sheet.png")

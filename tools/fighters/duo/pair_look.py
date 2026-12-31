"""Pictures of the pair.  blender -b DUO.blend -P pair_look.py -- OUT_PREFIX "pose@view,pose@view..." [draft]
poses: rest, stand, or walk:T / run:T (both walk or run: his from here, hers from cat_gait.py); pet = he crouches to stroke her"""
import bpy, sys, os, math
import numpy as np
from mathutils import Vector, Quaternion, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cat_gait, man_gait, pair_moves, posing
from posing import *
A = sys.argv[sys.argv.index("--") + 1:]; OUT = os.path.abspath(A[0]); DRAFT = "draft" in A; arm = bpy.data.objects["DuoRig"]; bones = arm.data.bones; posing.use(arm)
VIEW = dict(front=(0, 3, (.22, 0, .90), 2.05), q=(28, 6, (.22, 0, .90), 2.05), side=(90, 3, (.26, 0, .90), 2.05), back=(180, 4, (.22, 0, .90), 2.05), bq=(150, 8, (.22, 0, .90), 2.05), air=(28, 4, (.22, 0, 1.70), 3.7), airl=(90, 2, (.22, 0, 1.70), 3.7), hemz=(32, 9, (.032, 0, .985), .06), hem=(32, 9, (.08, 0, .985), .42), belly=(20, 6, (0, 0, .80), .9), bellyu=(20, 6, (0, 0, 2.3), .9), nick=(0, 20, (0, 0, 1.485), .16), upe=(200, 30, (-.14, 0, 2.27), .40), upf=(60, 12, (-.16, 0, 2.27), .2), upc=(20, 2, (-.16, 0, 2.27), .34), upd=(-20, 25, (-.16, 0, 2.27), .34), up=(20, 2, (0, 0, 2.25), 1.25), upr=(-70, 2, (0, 0, 2.25), 1.25), upb=(200, 2, (0, 0, 2.25), 1.25), side2=(-90, 2, (.2, 0, .90), 2.05), left=(60, 5, (.26, 0, .90), 2.05), right=(-90, 3, (.2, 0, .90), 2.05), head=(20, 0, (0, -.03, 1.62), .52), headf=(0, 0, (0, -.03, 1.62), .52), heads=(90, 0, (0, -.03, 1.62), .52), headb=(160, 5, (0, -.03, 1.62), .56), torso=(20, 3, (0, 0, 1.25), .95), cat=(35, 10, (.52, .06, .22), .70), feet=(35, 14, (.25, 0, .15), .95), hand=(50, 5, (.27, -.05, .80), .36), handin=(-60, 5, (.27, -.05, .80), .36), nape=(140, 12, (0, .02, 1.50), .42), collar=(12, 18, (0, 0, 1.44), .42))
CAT_STAND = [("cat_neck_1", "z", -10), ("cat_head", "z", -14), ("cat_head", "x", -10)] + [("cat_tail_%d" % i, "x", v) for i, v in zip(range(1, 9), (34, 30, 24, 14, 4, -6, -12, -16))]


def take(name):
    clear()
    if name == "stand":
        turn("neck_01", "z", 5); turn("head", "z", 7); [turn(*p) for p in CAT_STAND]; [(leg(s, 0, 0, 0, x=-.062 * k, yaw=5 * k), arm_down(s, 2, 16, .15), curl(s, 12, 0)) for s, k in (("l", 1), ("r", -1))]
    elif name == "pet":
        turn("pelvis", "loc", (.10, .06, -.46)); turn("pelvis", "x", 10); turn("spine_01", "x", 14); turn("spine_01", "y", 10); turn("spine_02", "x", 12); turn("spine_02", "y", 10); leg("l", .24, 0, 0, x=.0, yaw=8, knee=(.35, -1, .2)); leg("r", -.34, .055, 62, x=.05, knee=(-.2, -1, -.6)); turn("neck_01", "z", 12); turn("head", "z", 26); turn("head", "x", 10)
        turn("cat_root", "loc", (-.06, -.14, 0)); [turn(*p) for p in [("cat_neck_1", "x", -12), ("cat_neck_2", "x", -10), ("cat_head", "x", -10), ("cat_head", "z", -20), ("cat_head", "y", -8)] + CAT_STAND[3:]]; limb("upperarm_l", "lowerarm_l", "hand_l", (.452, -.075, .400), (.6, .5, .3)); aim("hand_l", "middle_01_l", (.05, .32, -.085)); curl("l", 7, .4); arm_down("r", 30, 60, .2); limb("upperarm_r", "lowerarm_r", "hand_r", (.02, -.36, .56), (-1, .3, -.2))
    elif name.split(":")[0] in ("idle", "jump", "fall"):
        pair_moves.pose(name)
        if name[0] == "j": turn("Root", "loc", (0, 0, pair_moves.lift(float(name[5:]))))
    elif name != "rest": g, t = name.split(":"); man_gait.pose(name); [turn(*p) for p in cat_gait.pose("%s:%.5f" % (man_gait.HER[g], float(t) * man_gait.HERS[g] % 1))]
    up_()


s = bpy.context.scene; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.24, .24, .24, 1); bg.inputs[1].default_value = .8; cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; co = bpy.data.objects.new("c", cam); s.collection.objects.link(co); s.camera = co
fl = bpy.data.meshes.new("floor"); fl.from_pydata([(-4, -4, 0), (4, -4, 0), (4, 4, 0), (-4, 4, 0)], [], [(0, 1, 2, 3)]); fo = bpy.data.objects.new("floor", fl); s.collection.objects.link(fo); m = bpy.data.materials.new("floor"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.27, .27, .27, 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1; m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0; fl.materials.append(m); lamps = []
s.render.engine = "CYCLES"; s.cycles.use_denoising = True; s.cycles.samples = 12 if DRAFT else 28; s.cycles.transparent_max_bounces = 64; s.cycles.max_bounces = 4; s.render.use_persistent_data = True; s.view_settings.view_transform = "Standard"
for shot in A[1].split(","):
    name, view = shot.split("@"); take(name); yaw, pit, c, high = VIEW[view]; c = Vector(c); y, p = math.radians(yaw), math.radians(pit); v = Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))); side = Vector((math.cos(y), math.sin(y), 0)); big = high / .72
    for l in lamps: bpy.data.objects.remove(l)
    lamps = []
    for a, b, h, size, e in ((-.45, 1.5, .95, .7, 27), (1.3, 1.4, .1, .9, 8), (-1.5, 1.0, 0, .9, 6), (.4, -1.4, 1.0, .6, 14)):      # lamps go with the camera, as in the sheets
        q = bpy.data.lights.new("l", "AREA"); q.shape = "DISK"; q.size = size * big; q.energy = e * big ** 2; o = bpy.data.objects.new("l", q); o.location = c + (side * a + v * b + Vector((0, 0, h))) * big; o.rotation_euler = (c - o.location).to_track_quat("-Z", "Y").to_euler(); s.collection.objects.link(o); lamps.append(o)
    fo.hide_render = high < .6; co.location = c + v * 6; co.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler(); wide = high * (1.0 if high < .6 else .92); cam.ortho_scale = max(high, wide); s.render.resolution_y = 1500 if high > 1.5 else 1100; s.render.resolution_x = int(s.render.resolution_y * wide / high); s.render.resolution_percentage = 50 if DRAFT else 100; s.render.filepath = OUT + "_%s_%s.png" % (name.replace(":", ""), view); bpy.ops.render.render(write_still=True)

# Patrick rig: the 79-bone layout from overhaul/research/body_rig.md, in final units.
# Bones only for now (no weights): fingers (30) wait for the hands, which the body
# module does not have yet. Every mesh gets an Armature modifier so weighting can be
# added without re-parenting.
import bpy
from mathutils import Vector

def _t(a, b, t): return Vector(a).lerp(Vector(b), t)

SH = {s: Vector((0.220 * (1 if s == "L" else -1), 0.0, 1.152)) for s in ("L", "R")}
EL = {s: Vector((0.360 * (1 if s == "L" else -1), 0.0, 0.950)) for s in ("L", "R")}
WR = {s: Vector((0.480 * (1 if s == "L" else -1), -0.030, 0.756)) for s in ("L", "R")}
TP = {s: Vector((0.520 * (1 if s == "L" else -1), -0.040, 0.684)) for s in ("L", "R")}
HIP = {s: Vector((0.100 * (1 if s == "L" else -1), 0.0, 0.800)) for s in ("L", "R")}
KNE = {s: Vector((0.110 * (1 if s == "L" else -1), -0.020, 0.444)) for s in ("L", "R")}
ANK = {s: Vector((0.120 * (1 if s == "L" else -1), 0.0, 0.142)) for s in ("L", "R")}

BONES = {
    "Root": ((0, 0, 0.0), (0, 0, 0.10), None),
    "hips": ((0, 0, 0.80), (0, 0, 0.86), "Root"),
    "spine": ((0, 0, 0.86), (0, 0, 1.03), "hips"),
    "chest": ((0, 0, 1.03), (0, 0, 1.10), "spine"),
    "chest_up": ((0, 0, 1.10), (0, 0, 1.17), "chest"),
    "neck": ((0, 0, 1.17), (0, 0, 1.26), "chest_up"),
    "head": ((0, 0, 1.30), (0, 0, 1.78), "neck"),
    # v49 (user: "Patrick's mouth barely even moves... his teeth clipping to the left"): the jaw pointed down and 1.5 cm
    # to the side, so its X axis (the game turns it about X, as on Jeff) was tilted 26 deg and the lower teeth swung
    # sideways. It now points straight up from the same hinge (16 cm behind the lips, at the parting), like Jeff's jaw:
    # rest axes = the head's, +X opens it
    "jaw": ((0, 0.0, 1.423), (0, 0.0, 1.478), "head"),
    "eye.L": ((0.064, -0.090, 1.523), (0.064, -0.160, 1.523), "head"),
    "eye.R": ((-0.062, -0.090, 1.526), (-0.062, -0.160, 1.526), "head"),
    "lidU.L": ((0.064, -0.090, 1.523), (0.064, -0.090, 1.575), "head"),
    "lidL.L": ((0.064, -0.090, 1.523), (0.064, -0.090, 1.492), "head"),
    "lidU.R": ((-0.062, -0.090, 1.526), (-0.062, -0.090, 1.571), "head"),
    "lidL.R": ((-0.062, -0.090, 1.526), (-0.062, -0.090, 1.500), "head"),
    "belly": ((0, -0.030, 0.900), (0, -0.160, 0.880), "hips"),
    "butt.L": ((0.060, 0.050, 0.840), (0.060, 0.120, 0.820), "hips"),
    "butt.R": ((-0.060, 0.050, 0.840), (-0.060, 0.120, 0.820), "hips"),
    "mohawk_1": ((0.0, -0.030, 1.700), (0.0, -0.020, 1.740), "head"),
    "mohawk_2": ((0.0, -0.020, 1.740), (0.0, -0.010, 1.780), "mohawk_1"),
    "mohawk_3": ((0.0, -0.010, 1.780), (0.0, 0.000, 1.820), "mohawk_2"),
}
for s in ("L", "R"):
    BONES["shoulder." + s] = ((0.050 * (1 if s == "L" else -1), 0, 1.165), tuple(SH[s]), "chest_up")
    BONES["upperarm." + s] = (tuple(SH[s]), tuple(EL[s]), "shoulder." + s)
    BONES["forearm." + s] = (tuple(EL[s]), tuple(WR[s]), "upperarm." + s)
    BONES["hand." + s] = (tuple(WR[s]), tuple(TP[s]), "forearm." + s)
    BONES["upperarm_twist." + s] = (tuple(_t(SH[s], EL[s], 0.45)), tuple(_t(SH[s], EL[s], 0.60)), "upperarm." + s)
    BONES["forearm_twist." + s] = (tuple(_t(EL[s], WR[s], 0.45)), tuple(_t(EL[s], WR[s], 0.60)), "forearm." + s)
    BONES["thigh." + s] = (tuple(HIP[s]), tuple(KNE[s]), "hips")
    BONES["shin." + s] = (tuple(KNE[s]), tuple(ANK[s]), "thigh." + s)
    BONES["foot." + s] = (tuple(ANK[s]), (ANK[s].x, -0.100, 0.060), "shin." + s)
    BONES["toe." + s] = ((ANK[s].x, -0.100, 0.060), (ANK[s].x, -0.200, 0.050), "foot." + s)
    BONES["thigh_twist." + s] = (tuple(_t(HIP[s], KNE[s], 0.45)), tuple(_t(HIP[s], KNE[s], 0.60)), "thigh." + s)
    BONES["shin_twist." + s] = (tuple(_t(KNE[s], ANK[s], 0.45)), tuple(_t(KNE[s], ANK[s], 0.60)), "shin." + s)
TAIL_PTS = [(0.000, 0.150, 0.820), (0.045, 0.225, 0.850), (0.085, 0.280, 0.930),
            (0.100, 0.300, 1.030), (0.095, 0.285, 1.110)]
BONES["tail"] = (TAIL_PTS[0], TAIL_PTS[1], "hips")
BONES["tail_2"] = (TAIL_PTS[1], TAIL_PTS[2], "tail")
BONES["tail_tip"] = (TAIL_PTS[2], TAIL_PTS[3], "tail_2")
BONES["tail_end"] = (TAIL_PTS[3], TAIL_PTS[4], "tail_tip")

# 30 finger bones, laid on the hand joints the body module records in HAND_JOINTS
FINGERS = ("index", "middle", "ring", "pinky")
HJ = globals().get("HAND_JOINTS") or {}
for s in ("L", "R"):
    if not HJ: break
    for k, fname in enumerate(FINGERS):
        pts = HJ.get((s, k))
        if not pts: continue
        parent = "hand." + s
        for j in range(3):
            nm = "%s_%d.%s" % (fname, j + 1, s)
            h = pts[j]
            t = pts[j + 1] if j < 2 else Vector(pts[2]) + (Vector(pts[2]) - Vector(pts[1])) * 0.35
            BONES[nm] = (tuple(h), tuple(t), parent)
            parent = nm
    tp = HJ.get((s, "thumb"))
    if tp:
        parent = "hand." + s
        for j in range(3):
            nm = "thumb_%d.%s" % (j + 1, s)
            h = tp[j]
            t = tp[j + 1] if j < 2 else Vector(tp[2]) + (Vector(tp[2]) - Vector(tp[1])) * 0.35
            BONES[nm] = (tuple(h), tuple(t), parent)
            parent = nm

# Tongue chain: 3 bones along the tongue mesh, parented to jaw so it follows the mouth.
_tg = bpy.data.objects.get("tongue")
if _tg and len(_tg.data.vertices):
    _p = [_tg.matrix_world @ v.co for v in _tg.data.vertices]
    _ymin = min(q.y for q in _p); _ymax = max(q.y for q in _p)
    _z = sum(q.z for q in _p) / len(_p); _x = sum(q.x for q in _p) / len(_p)
    _pts = [Vector((_x, _ymax - (_ymax - _ymin) * t, _z)) for t in (0.0, 0.33, 0.66, 1.0)]
    for _i in range(3):
        BONES["tongue_%d" % (_i + 1)] = (tuple(_pts[_i]), tuple(_pts[_i + 1]),
                                         "jaw" if _i == 0 else "tongue_%d" % _i)
    print("TONGUE bones from y %.3f..%.3f z %.3f" % (_ymin, _ymax, _z))
# Control rig: IK targets and pole vectors for hands and feet, plus a master root. All of them
# have use_deform=False, so export_def_bones drops them from the glb; they exist only to animate
# in Blender. IK chains are 2 bones (forearm/shin), targets sit exactly on the rest joints so the
# rest pose does not move.
CTRL = {}
for _s in ("L", "R"):
    _sg = 1 if _s == "L" else -1
    CTRL["hand_ik." + _s] = (tuple(WR[_s]), (WR[_s].x, WR[_s].y - 0.14, WR[_s].z), None)
    CTRL["elbow_pole." + _s] = ((0.46 * _sg, 0.34, 0.95), (0.46 * _sg, 0.34, 1.02), None)
    CTRL["foot_ik." + _s] = (tuple(ANK[_s]), (ANK[_s].x, -0.22, 0.03), None)
    CTRL["knee_pole." + _s] = ((0.13 * _sg, -0.42, 0.44), (0.13 * _sg, -0.42, 0.51), None)
CTRL["root_ctrl"] = ((0, 0, 0.0), (0, -0.35, 0.0), None)
def build_rig():
    arm = bpy.data.armatures.new("PatrickRig")
    rig = bpy.data.objects.new("PatrickRig", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    for name, (h, t, parent) in BONES.items():
        b = eb.new(name)
        b.head = Vector(h); b.tail = Vector(t); b.roll = 0.0
        b.use_connect = False
        if parent:
            b.parent = eb[parent]
    for _n, (_h, _t, _p) in CTRL.items():
        _cb = eb.new(_n); _cb.head = Vector(_h); _cb.tail = Vector(_t)
        _cb.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    # control bones: no deform, no parent in the deform chain
    for _n, (_h, _t, _p) in CTRL.items():
        _cb = arm.bones.get(_n)
        if _cb: _cb.use_deform = False
    for _s in ("L", "R"):
        _ik = rig.pose.bones["forearm." + _s].constraints.new("IK")
        _ik.target = rig; _ik.subtarget = "hand_ik." + _s; _ik.chain_count = 2
        _ik.pole_target = rig; _ik.pole_subtarget = "elbow_pole." + _s; _ik.pole_angle = 0.0
        _ik.mute = True   # the keyed FK animations must win; unmute to animate by hand
        _fk = rig.pose.bones["shin." + _s].constraints.new("IK")
        _fk.target = rig; _fk.subtarget = "foot_ik." + _s; _fk.chain_count = 2
        _fk.pole_target = rig; _fk.pole_subtarget = "knee_pole." + _s; _fk.pole_angle = 0.0
        _fk.mute = True
    for o in list(bpy.context.scene.objects):
        if o.type == "MESH":
            o.parent = rig
            m = o.modifiers.new("Armature", "ARMATURE")
            m.object = rig
    print("RIG bones=%d meshes=%d" % (len(arm.bones), sum(1 for o in bpy.context.scene.objects if o.type == "MESH")))
    return rig

RIG = build_rig()

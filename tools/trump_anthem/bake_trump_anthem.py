"""Bake the Trump anthem level's GLB: the aged/bloated character + ear/neck skinned blobs + named animations.
Clips: stand (2 s idle), sing (full 78.74 s song, ear shot at 17.44 s, 'Fuck you! You missed!', salute/flip),
thanks (spoken 'Make America great again and fuck the fake news!' lip envelope), wave (two waves), stumble (backward stumble -> fall into the cabin, supine),
death (body topples backward at the face shot).
Run: blender --background --factory-startup --python bake_trump_anthem.py -- <blend> <out_glb>
Animation data is pushed to NLA tracks (same track name for the rig action and the shape-key action) and exported
with export_animation_mode='NLA_TRACKS' so Godot gets one merged clip per name."""
import bpy, bmesh, math, os, sys, json, random, time
import numpy as np
from mathutils import Vector, Quaternion, Matrix, Euler

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
T = os.path.join(os.environ["TEMP"], "opencode")
BLEND = args[0] if len(args) > 0 else os.path.join(T, "trump_char", "out", "trump_character.blend")
OUT_GLB = args[1] if len(args) > 1 else os.path.join(T, "anthem_voice", "trump_anthem.glb")
OUT_FACE = args[2] if len(args) > 2 else os.path.join(T, "anthem_voice", "anthem_face.json")
FPS = 24
# the 26 ARKit shape keys the level actually drives (the rest are dead weight in GL Compatibility's vertex shader):
# mouth visemes + jaw (9), brows (5), eyes (4), cheeks/nose (4), smile/frown (4)
KEEP = ["jawOpen", "viseme_AA", "viseme_E", "viseme_I", "viseme_O", "viseme_U", "viseme_MBP", "viseme_FV", "viseme_L",
        "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight",
        "eyeSquintLeft", "eyeSquintRight", "eyeBlinkLeft", "eyeBlinkRight",
        "cheekSquintLeft", "cheekSquintRight", "noseSneerLeft", "noseSneerRight",
        "mouthSmileLeft", "mouthSmileRight", "mouthFrownLeft", "mouthFrownRight"]
FACE_OUT = {}
t0 = time.time()
def log(*a): print("[%6.1fs]" % (time.time() - t0), *a, flush=True)

bpy.ops.wm.open_mainfile(filepath=BLEND)
scn = bpy.context.scene
scn.render.fps = FPS; scn.render.fps_base = 1.0
rig = bpy.data.objects["TrumpRig"]; head = bpy.data.objects["TrumpHead"]
sk = head.data.shape_keys; kb = sk.key_blocks
H = 1.90
# the base head mesh came in flat-shaded (every polygon use_smooth = False): glTF split every triangle corner, 258k verts.
# Smooth shading makes the exporter share vertices: ~4x fewer skinning/shape vertices (the GL Compatibility bottleneck).
for p_ in head.data.polygons: p_.use_smooth = True
log("head smoothed; verts", len(head.data.vertices), "polys", len(head.data.polygons))

# ---------------- song timing (from the SoulX full-anthem score metadata)
timing = json.load(open(os.path.join(T, "soulx_try", "full_timing.json")))
target = json.load(open(os.path.join(T, "soulx_try", "full_target.json"), encoding="utf-8"))
L = timing["line_times"]
SHOT1 = L["L2"][1] + 0.03            # the ear shot: 17.443 s
SPEECH1, SPEECH1_END = 18.79, 21.37  # "Fuck you! You missed!"
L3_START = L["L3"][0]                # 22.063
SONG_END = timing["total"]           # 78.739
VIRT_END = SONG_END + 0.10
f1 = int(round(SHOT1 * FPS))
log("timing shot1", round(SHOT1, 3), "l3", round(L3_START, 3), "end", round(SONG_END, 3))

# ---------------- materials
def mat(name, hexcol, rough=0.6, metal=0.0):
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    c = tuple((int(hexcol[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)) + (1.0,)
    b.inputs["Base Color"].default_value = c; b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m
BLOOD = mat("anthem_blood", "8E0C10", 0.28); BLOOD_D = mat("anthem_blood_dark", "350508", 0.45); BLOOD_B = mat("anthem_blood_bright", "C2161A", 0.25)

# ---------------- skinned blobs (ear wound / blood streaks / neck stump)
from mathutils.bvhtree import BVHTree
def make_bvh(ob):
    me_ = ob.data
    return BVHTree.FromPolygons([tuple(v.co) for v in me_.vertices], [tuple(p.vertices) for p in me_.polygons])
head_bvh = make_bvh(head); body_bvh = make_bvh(bpy.data.objects["TrumpBody"])
def head_side_x(y, z):
    hit = head_bvh.ray_cast(Vector((0.35, y, z)), Vector((-1, 0, 0)), 1.0)
    return hit[0].x if hit[0] is not None else 0.070
def body_front_y(x, z):
    hit = body_bvh.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)), 1.5)
    return hit[0].y if hit[0] is not None else -0.10

def blob(name, mat_, center, scale, bone, subdiv=2, rough=0.0):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    for v in bm.verts:
        v.co.x *= scale[0]; v.co.y *= scale[1]; v.co.z *= scale[2]
        if rough > 0: v.co *= 1.0 + rough * (random.random() - 0.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(mat_)
    for v in me.vertices: v.co += Vector(center)
    ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob)
    vg = ob.vertex_groups.new(name=bone); vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
    md = ob.modifiers.new("Armature", "ARMATURE"); md.object = rig
    ob.parent = rig
    return ob

ear_names = []
def skin_patch(name, y, z, ry, rz, depth, mat_, out=0.0016):
    sx = head_side_x(y, z)
    blob(name, mat_, (sx + out - depth, y, z), (depth, ry, rz), "head"); ear_names.append(name)
def suit_patch(name, x, z, rx, rz, depth, mat_, out=0.0014):
    sy = body_front_y(x, z)
    blob(name, mat_, (x, sy - out + depth, z), (rx, depth, rz), "chest"); ear_names.append(name)

skin_patch("EarWound", -0.020, 1.772, 0.030, 0.035, 0.010, BLOOD_B, out=0.0045)
skin_patch("EarClot", -0.024, 1.768, 0.014, 0.018, 0.006, BLOOD_D, out=0.0060)
skin_patch("EarStreak1", -0.033, 1.737, 0.010, 0.023, 0.006, BLOOD_B, out=0.0018)
skin_patch("EarStreak2", -0.041, 1.704, 0.009, 0.023, 0.006, BLOOD, out=0.0018)
skin_patch("EarStreak3", -0.048, 1.672, 0.008, 0.021, 0.006, BLOOD_B, out=0.0018)
skin_patch("EarStreak4", -0.052, 1.644, 0.007, 0.016, 0.006, BLOOD, out=0.0016)
suit_patch("EarSuitStain", 0.120, 1.590, 0.013, 0.022, 0.006, BLOOD)
suit_patch("EarSuitStain2", 0.112, 1.556, 0.009, 0.018, 0.005, BLOOD_B)
neck_names = []
blob("NeckStump", BLOOD, (0.0, 0.006, 1.652), (0.080, 0.074, 0.032), "chest"); neck_names.append("NeckStump")
blob("NeckCore", BLOOD_D, (0.0, 0.006, 1.664), (0.050, 0.046, 0.020), "chest", subdiv=1); neck_names.append("NeckCore")
for i in range(6):
    a = 2 * math.pi * i / 6 + 0.4; r = 0.058
    blob(f"NeckChunk_{i}", BLOOD_B if i % 2 else BLOOD, (math.cos(a) * r, 0.006 + math.sin(a) * r * 0.9, 1.668),
         (0.013, 0.011, 0.016), "chest", subdiv=1); neck_names.append(f"NeckChunk_{i}")
log("blobs ear", len(ear_names), "neck", len(neck_names))

# ---------------- arms: analytic two-bone IK (same solver as animate_anthem.py / the rendered film)
def sstep(a, b, x):
    if b == a: return 1.0 if x >= b else 0.0
    u = max(0.0, min(1.0, (x - a) / (b - a))); return u * u * (3 - 2 * u)
def lerp(a, b, w): return a + (b - a) * w
def smooth_keys(t_, keys):
    if t_ <= keys[0][0]: return keys[0][1]
    for (ta, va), (tb, vb) in zip(keys, keys[1:]):
        if t_ <= tb:
            return va if vb == va else lerp(va, vb, sstep(ta, tb, t_))
    return keys[-1][1]

BONE0 = {b_.name: b_.matrix_local.to_3x3() for b_ in rig.data.bones}
REST_Q = {b_.name: b_.matrix_local.to_quaternion() for b_ in rig.data.bones}
def wq(bn, axis, ang):
    rq = REST_Q[bn]; return rq.inverted() @ Quaternion(axis, ang) @ rq
# ---------------- v2 rich rig (99 bones): spine/neck split, clavicle + arm-twist, toes, face bones, cloth/gut/hair springs
CLAV_HEAD = {s: Vector(rig.data.bones[f"clavicle.{s}"].head_local) for s in ("L", "R")}
CL_FRAC = 0.38                       # share of the shoulder-girdle lift taken by the clavicle (rest by 'shoulder')
HEART_POLE_R = Vector((-0.86, -0.52, 1.00))   # elbow-down pole for the hand-on-heart gesture (keeps the sleeve off the chest)
TAUQ = 2.0 * math.pi
QSTAT = {}                           # per-clip max local rotation angle per bone (reporting / sanity)
SPR = {}                             # secondary-motion springs: name -> [x, v]
REST_M3 = {bn: rig.data.bones[bn].matrix_local.to_3x3().inverted() for bn in ("mouth.corner.L", "mouth.corner.R")}
JAW_BONE_SCALE = 0.42                # the jaw bone now also drives the chin/jawline skin (jaw weights), so it shares the drop
                                     # with the jawOpen/viseme blend shapes instead of adding a full extra rotation
def _cl(v, lim): return max(-lim, min(lim, v))
def _spr(name, k, c, target):
    s = SPR.get(name)
    if s is None: s = SPR[name] = [0.0, 0.0]
    h = (1.0 / FPS) / 2.0
    for _ in range(2):
        s[1] += (k * (target - s[0]) - c * s[1]) * h
        s[0] += s[1] * h
    return s[0]
class ChestAccel:
    """Chest proxy point (rig object euler+loc, plus torso lean) -> second difference = acceleration in g."""
    def __init__(self): self.p = []
    def step(self, rx, ry, rz, lx, ly, lz, bend=0.0):
        v = Euler((rx + bend, ry, rz), "XYZ").to_matrix() @ Vector((0.0, 0.0, 1.55))
        self.p.append((lx + v.x, ly + v.y, lz + v.z))
        if len(self.p) < 3: return (0.0, 0.0, 0.0)
        p0, p1, p2 = self.p[-3], self.p[-2], self.p[-1]
        f = FPS * FPS / 9.81
        return ((p2[0] - 2 * p1[0] + p0[0]) * f, (p2[1] - 2 * p1[1] + p0[1]) * f, (p2[2] - 2 * p1[2] + p0[2]) * f)
def bvec(side, bn):
    b_ = rig.data.bones[bn]; return Vector(b_.tail_local) - Vector(b_.head_local)
S0 = {s: Vector(rig.data.bones[f"upper_arm.{s}"].head_local) for s in ("L", "R")}
SH_HEAD = {s: Vector(rig.data.bones[f"shoulder.{s}"].head_local) for s in ("L", "R")}
L1 = {s: bvec(s, f"upper_arm.{s}").length for s in ("L", "R")}
L2 = {s: bvec(s, f"forearm.{s}").length for s in ("L", "R")}
DUA = {s: bvec(s, f"upper_arm.{s}").normalized() for s in ("L", "R")}
DFA = {s: bvec(s, f"forearm.{s}").normalized() for s in ("L", "R")}
REST_W = {s: Vector(rig.data.bones[f"forearm.{s}"].tail_local) for s in ("L", "R")}
REST_ELB = {s: Vector(rig.data.bones[f"forearm.{s}"].head_local) for s in ("L", "R")}
def _pole_rest(side):
    S = S0[side]; W = REST_W[side]; E = REST_ELB[side]
    dr = (W - S).normalized(); return ((E - S) - dr * (E - S).dot(dr)).normalized()
POLE_REST = {s: _pole_rest(s) for s in ("L", "R")}
POLE_ACT_PT = {"R": Vector((-0.95, -0.20, 1.22)), "L": Vector((0.95, -0.22, 1.28))}
def pole_act(side, dr):
    p_ = POLE_ACT_PT[side] - S0[side]; return (p_ - dr * p_.dot(dr)).normalized()
def solve_arm(side, W, w, S=None, pole=None):
    S = S0[side] if S is None else S
    l1, l2 = L1[side], L2[side]
    d = W - S; dist = max(0.03, min(d.length, l1 + l2 - 0.002)); dr = d.normalized()
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    if pole is None:
        Bp = pole_act(side, dr)
    else:
        p_ = Vector(pole) - S0[side]; Bp = (p_ - dr * p_.dot(dr)).normalized()
    B = (POLE_REST[side] * (1.0 - w) + Bp * w).normalized()
    E = S + dr * a + B * h
    return DUA[side].rotation_difference((E - S).normalized()), DFA[side].rotation_difference((W - E).normalized())
def hand_quat(side, f, p_):
    f = Vector(f).normalized(); p_ = Vector(p_); p_ = (p_ - f * p_.dot(f)).normalized()
    f0 = Vector((0, 0, -1)); p0 = Vector((-1, 0, 0)) if side == "L" else Vector((1, 0, 0))
    B0 = Matrix((f0, p0, f0.cross(p0))).transposed(); Bn = Matrix((f, p_, f.cross(p_))).transposed()
    return (Bn @ B0.transposed()).to_quaternion()
def set_arm_pose(side, W, w_raise, q_hand_pose, S=None, q_parent=None, pole=None):
    q_ua, q_fa = solve_arm(side, W, w_raise, S, pole)
    qh = Quaternion().slerp(q_hand_pose, w_raise)
    if q_parent is not None:
        # cancel the shoulder-girdle parent rotation on the IK chain so the hand still hits W while the cap lifts
        qi = q_parent.inverted()
        q_ua = qi @ q_ua; q_fa = qi @ q_fa; qh = qi @ qh
    R0ua, R0fa, R0h, R0t = BONE0[f"upper_arm.{side}"], BONE0[f"forearm.{side}"], BONE0[f"hand.{side}"], BONE0[f"upper_arm.twist.{side}"]
    qu = q_ua.to_matrix(); qf = q_fa.to_matrix(); qhm = qh.to_matrix()
    Rl_ua = R0ua.inverted() @ qu @ R0ua
    Rl_fa = R0fa.inverted() @ qu.inverted() @ qf @ R0fa
    Rl_h = R0h.inverted() @ qf.inverted() @ qhm @ R0h
    dt = Quaternion().slerp(q_ua.inverted() @ q_fa, 0.40)      # twist bone takes 40% of the elbow bend
    Rl_tw = R0t.inverted() @ dt.to_matrix() @ R0t
    return Rl_ua.to_quaternion(), Rl_fa.to_quaternion(), Rl_h.to_quaternion(), Rl_tw.to_quaternion()

# Gesture targets checked for clearance against the head/jacket (posecheck): salute hand stays ~3.8 cm in front of the
# right brow corner (x <= -0.060, clear of the eye), heart hand sits ~4 cm proud of the jacket (was buried behind the cuff)
SALUTE_W = Vector((-0.116, -0.162, 1.778)); SALUTE_F = Vector((0.80, 0.07, 0.60)); SALUTE_P = Vector((0.0, 0.39, -0.92))
FLIP_W = Vector((0.412, -0.300, 1.780)); FLIP_F = Vector((0.0, 0.0, 1.0)); FLIP_P = Vector((-0.12, 0.99, 0.0))
Q_SALUTE = hand_quat("R", SALUTE_F, SALUTE_P); Q_FLIP = hand_quat("L", FLIP_F, FLIP_P)
# the ear-shot flip: right arm out to his right (world -X), middle finger aimed toward his right where he looks
FLIP_W_R = Vector((-0.600, -0.200, 1.800)); FLIP_F_R = Vector((-1.0, -0.12, 0.35)); FLIP_P_R = Vector((0.0, -1.0, 0.0))
Q_FLIP_R = hand_quat("R", FLIP_F_R, FLIP_P_R)

RELAX = {"index": (0.16, 0.22, 0.14), "middle": (0.20, 0.26, 0.16), "ring": (0.24, 0.30, 0.18),
         "pinky": (0.28, 0.34, 0.20), "thumb": (0.20, 0.16, 0.12)}
SALUTE_FING = {"index": [(0, 0, 0.02), (0, 0, 0.03), (0, 0, 0.03)], "middle": [(0, 0, 0.0)] * 3,
               "ring": [(0, 0, 0.03), (0, 0, 0.04), (0, 0, 0.03)], "pinky": [(0, 0, 0.05), (0, 0, 0.06), (0, 0, 0.04)],
               "thumb": [(0, 0, 0.16), (0, 0, 0.12), (0, 0, 0.08)]}
FLIP_FING = {"index": [(0.25, 0, 0.75), (0, 0, 0.85), (0, 0, 0.50)], "middle": [(0, 0, 0.0)] * 3,
             "ring": [(0.25, 0, 0.80), (0, 0, 0.90), (0, 0, 0.55)], "pinky": [(0.25, 0, 0.85), (0, 0, 0.95), (0, 0, 0.60)],
             "thumb": [(0.55, 0, 0.85), (0.25, 0, 0.70), (0, 0, 0.45)]}
FING = []
for s, sgn in (("L", 1.0), ("R", -1.0)):
    for dg in ("thumb", "index", "middle", "ring", "pinky"):
        for j in (1, 2, 3): FING.append((s, dg, j - 1, sgn, f"{dg}.{j:02d}.{s}"))

# ---------------- mouth viseme schedule
VOW = {"AA": "AA", "AE": "AA", "AH": "AA", "AO": "O", "AW": "O", "AY": "AA", "EH": "E", "ER": "E", "EY": "E",
       "IH": "I", "IY": "I", "OW": "O", "OY": "O", "UH": "U", "UW": "U"}
CONS = {"M": "MBP", "B": "MBP", "P": "MBP", "F": "FV", "V": "FV", "W": "U", "L": "L", "R": "REST", "Y": "I"}
POSE = {
    "AA": {"viseme_AA": 0.97, "jawOpen": 0.10}, "E": {"viseme_E": 0.95}, "I": {"viseme_I": 0.95},
    "O": {"viseme_O": 0.95}, "U": {"viseme_U": 0.95}, "MBP": {"viseme_MBP": 0.95},
    "FV": {"viseme_FV": 0.92, "jawOpen": 0.04}, "L": {"viseme_L": 0.95}, "REST": {"viseme_I": 0.10, "jawOpen": 0.01},
}
JAWB = {"viseme_AA": 5.0, "viseme_E": 2.8, "viseme_I": 1.3, "viseme_O": 3.0, "viseme_U": 1.8,
        "viseme_MBP": 0.0, "viseme_FV": 0.8, "viseme_L": 2.6, "jawOpen": 5.5}
def phone_vis(ph):
    p = "".join(c for c in ph if not c.isdigit())
    return VOW[p] if p in VOW else CONS.get(p, "REST")
notes = []
for seg in target:
    tt = seg["time"][0] / 1000.0
    durs = [float(x) for x in seg["duration"].split()]
    for d, tx, ph in zip(durs, seg["text"].split(), seg["phoneme"].split()):
        notes.append((tt, tt + d, tx, ph)); tt += d
groups = []
for (a, b, tx, ph) in notes:
    if b <= a + 1e-4: continue
    if groups and groups[-1]["text"] == tx and abs(groups[-1]["t1"] - a) < 0.03: groups[-1]["t1"] = b
    else: groups.append({"text": tx, "phon": ph, "t0": a, "t1": b})
events = []
for g in groups:
    phs = g["phon"][3:].split("-") if g["phon"].startswith("en_") else []
    ws = []
    for ph in phs:
        c = "".join(ch for ch in ph if not ch.isdigit()); w_ = 1.35 if c in VOW else 0.62
        if c in ("S", "Z", "SH", "CH", "JH", "T", "D", "K", "G", "P", "B", "TH", "DH"): w_ = 0.5
        ws.append(w_)
    tot = sum(ws); tt = g["t0"]
    for ph, w_ in zip(phs, ws):
        d = (g["t1"] - g["t0"]) * w_ / tot; events.append((tt, tt + d, phone_vis(ph))); tt += d
# spoken "Fuck you! You missed!" in the interlude
for (a, b, v) in [(18.80, 18.90, "FV"), (18.90, 19.08, "U"), (19.08, 19.22, "REST"), (19.26, 19.34, "I"), (19.34, 19.56, "U"),
                  (19.60, 19.90, "REST"), (20.02, 20.10, "I"), (20.10, 20.34, "U"), (20.40, 20.50, "MBP"),
                  (20.50, 20.66, "I"), (20.66, 20.82, "REST"), (20.82, 21.30, "REST")]:
    events.append((a, b, v))
events.sort()
log("mouth events", len(events), "groups", len(groups))
def mouth_target_song(t):
    if SHOT1 + 0.02 < t < SPEECH1 - 0.10: return {"jawOpen": 0.34, "viseme_AA": 0.25}
    if SPEECH1_END + 0.02 < t < L3_START - 0.02: return {}
    if t >= SONG_END - 0.06: return {}
    for (a, b, v) in events:
        if a <= t < b: return POSE[v]
    return {}

# ---------------- emotion schedule for the song
def hl(t, a, b, pad=0.22):
    return sstep(a - pad, a + pad, t) * (1.0 - sstep(b - pad, b + pad, t))
def emotion_song(t):
    e = dict(smile=0.0, browD=0.0, browI=0.0, browO=0.0, squint=0.0, wide=0.0, sneer=0.0, frown=0.0, press=0.0, cheekSq=0.0, stretch=0.0)
    if t < SHOT1:
        morph = 0.44 + 0.18 * sstep(8.9, 9.8, t) + 0.20 * sstep(12.8, 13.8, t)
        emph = hl(t, 1.8, 3.0) + hl(t, 6.8, 8.6) + hl(t, 10.8, 12.0) + hl(t, 13.2, 14.8) + hl(t, 16.2, 17.3)
        e["smile"] = min(1.0, morph + 0.16 * emph); e["cheekSq"] = min(1.0, 0.35 + 0.48 * e["smile"])
        e["squint"] = 0.20 + 0.10 * emph; e["browI"] = 0.18 + 0.30 * emph; e["browO"] = 0.20 + 0.30 * emph
    elif t < L3_START:
        pain = 1.0 - sstep(SHOT1 + 0.55, SHOT1 + 0.95, t); ang = sstep(SHOT1 + 0.55, SHOT1 + 0.95, t)
        e["wide"] = 0.92 * pain; e["browI"] = 0.88 * pain + 0.18 * ang; e["browO"] = 0.62 * pain
        e["browD"] = 1.00 * ang; e["sneer"] = 0.45 * pain + 0.95 * ang; e["frown"] = 0.65 * ang
        e["press"] = 0.40 * ang; e["squint"] = 0.62 * ang
        e["sneer"] = max(e["sneer"], 0.95 * hl(t, 18.84, 19.10)); e["browD"] = max(e["browD"], 0.95 * ang)
    elif t < SONG_END - 0.05:
        base = sstep(L3_START - 0.05, L3_START + 0.45, t)
        pul = hl(t, 29.8, 31.4) + hl(t, 38.4, 39.2) + hl(t, 47.1, 47.9) + hl(t, 55.8, 56.6) + hl(t, 65.4, 66.4)
        pul2 = hl(t, 27.6, 29.5) + hl(t, 36.2, 38.0) + hl(t, 44.8, 46.8) + hl(t, 53.4, 55.4) + hl(t, 63.0, 65.0)
        e["browD"] = base * (0.56 + 0.20 * hl(t, 26.0, 27.3))
        e["browI"] = base * 0.14
        e["browO"] = base * (0.15 + 0.30 * pul + 0.10 * pul2)
        e["sneer"] = base * (0.24 + 0.44 * hl(t, 26.0, 27.3) + 0.20 * pul)
        e["frown"] = base * (0.14 + 0.20 * hl(t, 26.0, 27.3))
        e["press"] = base * 0.26 * hl(t, 26.0, 27.3)
        e["squint"] = base * (0.27 + 0.22 * pul)
        e["smile"] = base * (0.14 + 0.30 * pul2 + 0.46 * pul)
        e["cheekSq"] = base * (0.22 + 0.30 * pul2 + 0.40 * pul)
        e["wide"] = base * 0.22 * hl(t, 24.1, 25.5)
        fade = sstep(SONG_END - 0.85, SONG_END - 0.25, t)
        if fade > 0.0:
            for k in e: e[k] *= (1.0 - fade)
            e["smile"] = max(e["smile"], 0.55 * fade); e["cheekSq"] = max(e["cheekSq"], 0.32 * fade)
            e["browO"] = max(e["browO"], 0.20 * fade); e["browI"] = max(e["browI"], 0.10 * fade)
    else:
        e["smile"] = 0.55; e["cheekSq"] = 0.32; e["browO"] = 0.20; e["browI"] = 0.10
    for k in e: e[k] = max(0.0, min(1.0, e[k]))
    return e

def blink_at(t, times):
    bl = 0.0
    for bt in times:
        if abs(t - bt) < 0.065: bl = max(bl, 0.94 * (1.0 - abs(t - bt) / 0.065))
    return bl
BLINKS = [2.7, 5.7, 8.9, 11.7, 14.0, 15.6, 23.6, 26.7, 28.4, 30.6, 33.4, 36.5, 39.1, 41.9, 44.6, 47.2,
          50.0, 52.7, 55.4, 58.3, 61.0, 63.8, 67.1, 69.9, 72.8, 75.5]
def glance(t):
    if 17.46 <= t < 18.62: return (-0.24, 0.03)     # eyes snap toward his right (the shot) for ~1 s
    if SHOT1 + 0.04 < t < 18.25: return (0.03, -0.02)
    if 18.25 <= t < 22.02: return (0.0, 0.03)
    seq_y = [0.0, 0.07, -0.05, 0.04, 0.09, -0.07, 0.0, 0.06, -0.06, 0.03, 0.08, -0.04, 0.0, 0.06, -0.05, 0.03, 0.0, 0.04, -0.04, 0.0]
    seq_p = [0.05, 0.03, 0.06, 0.04, 0.02, 0.05, 0.04, 0.06, 0.03, 0.05, 0.04, 0.06, 0.05, 0.03, 0.06, 0.04, 0.05, 0.03, 0.06, 0.05]
    idx = int(t // 1.15) % len(seq_y)
    return (seq_y[idx], seq_p[idx])

# ---------------- keying plumbing
rig.animation_data_create(); rig.animation_data.action = None
sk.animation_data_create(); sk.animation_data.action = None
CUR = {}; LAST = {}; PREVQ = {}; FORCE = {0}
def begin(name):
    global LAST, PREVQ
    a = bpy.data.actions.new(name); rig.animation_data.action = a
    CUR["rig"] = a; CUR["w"] = {}; CUR["frames"] = []; CUR["name"] = name; LAST = {}; PREVQ = {}
    SPR.clear(); QSTAT[name] = {}
def end(name):
    # only the rig action goes to NLA: the face blend-shape weights are recorded to JSON and driven in GDScript
    tr = rig.animation_data.nla_tracks.new(); tr.name = name
    tr.strips.new(name, 0, CUR["rig"])
    rig.animation_data.action = None
    FACE_OUT[name] = {"fps": FPS, "keys": KEEP, "frames": CUR["frames"]}
    log("CLIP", name, "frames", tuple(round(x, 1) for x in CUR["rig"].frame_range), "face rows", len(CUR["frames"]))

def key_quat(pb, f, q):
    q = q.normalized()
    last = PREVQ.get(pb.name)
    if last is not None and last.dot(q) < 0: q.negate()
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = q; pb.keyframe_insert("rotation_quaternion", frame=f); PREVQ[pb.name] = q.copy()
    st_ = QSTAT.setdefault(CUR["name"], {})
    ang_ = 2.0 * math.acos(min(1.0, abs(q.w)))
    if ang_ > st_.get(pb.name, 0.0): st_[pb.name] = ang_

def kbv(name, f, val, thr=0.015):
    # record the blend-shape weight for the JSON face track (no Blender shape animation is exported)
    if name in KB_SET: CUR["w"][name] = float(max(0.0, min(1.0, val)))
KB_SET = set(KEEP)
def snap(f):
    CUR["frames"].append([round(CUR["w"].get(k, 0.0), 4) for k in KEEP])

REST_M = {bn: rig.data.bones[bn].matrix_local.copy() for bn in ("brow.L", "brow.R", "eye.L", "eye.R")}
def key_brow(bn, f, dz, dx):
    pb = rig.pose.bones[bn]
    m3 = REST_M[bn].to_3x3().inverted()
    pb.location = m3 @ Vector((dx, 0.0, dz)); pb.keyframe_insert("location", frame=f)
def key_eye(bn, f, yaw, pitch):
    pb = rig.pose.bones[bn]
    qr = REST_M[bn].to_quaternion()
    qw = Quaternion((0, 0, 1), yaw) @ Quaternion((1, 0, 0), pitch)
    key_quat(pb, f, qr.inverted() @ qw @ qr)

mouth_keys = ["viseme_AA", "viseme_E", "viseme_I", "viseme_O", "viseme_U", "viseme_MBP", "viseme_FV", "viseme_L", "jawOpen"]
EXPR_KEYS = ["smile", "browD", "browI", "browO", "squint", "wide", "sneer", "frown", "press", "cheekSq", "stretch"]
stairs = 1.0 - math.exp(-(1.0 / FPS) / 0.022)
alpha_m = 1.0 - math.exp(-(1.0 / FPS) / 0.022)
alpha_e = 1.0 - math.exp(-(1.0 / FPS) / 0.060)
def new_state():
    return {"m": {k: 0.0 for k in mouth_keys}, "e": {k: 0.0 for k in EXPR_KEYS}, "jaw": 0.0}
jaw_pb = rig.pose.bones["jaw"]
def do_face(st, f, t, mt, et, bl, ear, gaze=(0.0, 0.04), jaw_scale=1.0):
    for k in mouth_keys:
        st["m"][k] += alpha_m * (mt.get(k, 0.0) - st["m"][k]); kbv(k, f, st["m"][k], 0.020)
    jt = sum(mt.get(k, 0.0) * d_ for k, d_ in JAWB.items()) * jaw_scale
    st["jaw"] += alpha_m * (jt - st["jaw"])
    key_quat(jaw_pb, f, Quaternion((1, 0, 0), math.radians(st["jaw"] * JAW_BONE_SCALE)))
    for k in EXPR_KEYS: st["e"][k] += alpha_e * (et.get(k, 0.0) - st["e"][k])
    e = st["e"]
    kbv("browDownLeft", f, e["browD"]); kbv("browDownRight", f, e["browD"])
    kbv("browInnerUp", f, e["browI"])
    kbv("browOuterUpLeft", f, e["browO"]); kbv("browOuterUpRight", f, e["browO"])
    kbv("eyeWideLeft", f, e["wide"]); kbv("eyeWideRight", f, e["wide"])
    kbv("eyeSquintLeft", f, e["squint"]); kbv("eyeSquintRight", f, e["squint"])
    kbv("cheekSquintLeft", f, 1.05 * e["cheekSq"]); kbv("cheekSquintRight", f, 1.05 * e["cheekSq"])
    kbv("noseSneerLeft", f, e["sneer"]); kbv("noseSneerRight", f, e["sneer"])
    kbv("mouthSmileLeft", f, 0.95 * e["smile"]); kbv("mouthSmileRight", f, 0.95 * e["smile"])
    kbv("mouthDimpleLeft", f, 0.4 * e["smile"]); kbv("mouthDimpleRight", f, 0.4 * e["smile"])
    kbv("mouthFrownLeft", f, 0.8 * e["frown"]); kbv("mouthFrownRight", f, 0.8 * e["frown"])
    kbv("mouthPressLeft", f, 0.9 * e["press"]); kbv("mouthPressRight", f, 0.9 * e["press"])
    kbv("eyeBlinkLeft", f, bl, 0.04); kbv("eyeBlinkRight", f, bl, 0.04)
    kbv("earBlownL", f, 1.0 if ear else 0.0, 0.5)
    dz = -0.013 * e["browD"] + 0.0090 * e["browI"] + 0.0060 * e["browO"]
    key_brow("brow.L", f, dz, -0.0060 * e["browD"] - 0.0020 * e["browI"])
    key_brow("brow.R", f, dz, 0.0060 * e["browD"] + 0.0020 * e["browI"])
    # eye gaze: glance/look targets + micro-saccade jitter; eyes roll up slightly through a blink (Bell's phenomenon)
    ms_y = 0.014 * math.sin(t * 11.3 + 0.7) * math.sin(t * 2.9 + 0.2)
    ms_p = 0.010 * math.sin(t * 8.7 + 1.9) * math.sin(t * 3.7)
    gy = gaze[0] + ms_y; gp = gaze[1] + ms_p - 0.07 * bl
    key_eye("eye.L", f, gy, gp); key_eye("eye.R", f, gy, gp)
    # ---------------- v2 facial bones: ride on top of the blend shapes with modest amplitudes (shapes keep doing the
    # heavy lifting; bones add lids/lip-corner/cheek/nose/tongue secondary life that the JSON shape keys cannot)
    m = st["m"]
    def fq(bn, x=0.0, y=0.0, z=0.0): return wq(bn, (1, 0, 0), x) @ wq(bn, (0, 1, 0), y) @ wq(bn, (0, 0, 1), z)
    def fl(bn, dx=0.0, dy=0.0, dz=0.0):
        pb = rig.pose.bones[bn]; v_ = Vector((dx, dy, dz)); pb.location = REST_M3[bn] @ v_; pb.keyframe_insert("location", frame=f)
        st_ = QSTAT.setdefault(CUR["name"], {}); ang_ = 2.0 * math.asin(min(1.0, v_.length / 2.0))
        if ang_ > st_.get(bn, 0.0): st_[bn] = ang_
    # eyelids (pivot on the eyeball centre: +X rotation slides the upper lid down, negative raises the lower lid)
    eu = 0.50 * bl + 0.20 * e["squint"] + 0.06 * e["smile"] + 0.05 * e["cheekSq"] - 0.12 * e["wide"]
    el = -(0.16 * e["squint"] + 0.12 * e["cheekSq"] + 0.08 * e["smile"] + 0.10 * bl) + 0.10 * e["wide"]
    for sd in ("L", "R"):
        key_quat(rig.pose.bones[f"eyelid.upper.{sd}"], f, wq(f"eyelid.upper.{sd}", (1, 0, 0), eu))
        key_quat(rig.pose.bones[f"eyelid.lower.{sd}"], f, wq(f"eyelid.lower.{sd}", (1, 0, 0), el))
    # lips: raise/lower each half about the armature Y axis at the lip line, pucker about Z; follow sneer/smile/frown/visemes
    vAA, vE, vI, vO, vU = m["viseme_AA"], m["viseme_E"], m["viseme_I"], m["viseme_O"], m["viseme_U"]
    vMB, vFV, vL, vJ = m["viseme_MBP"], m["viseme_FV"], m["viseme_L"], m["jawOpen"]
    lip_up_raise = 0.20 * e["sneer"] + 0.09 * e["smile"] - 0.09 * e["frown"] + 0.04 * e["press"] + 0.05 * (vAA + vE) - 0.05 * vFV
    lip_lo_drop = 0.07 * e["smile"] + 0.07 * e["sneer"] - 0.05 * e["press"] + 0.10 * vFV + 0.06 * vAA + 0.03 * vL
    pucker = 0.13 * vO + 0.19 * vU + 0.05 * vMB
    lip_lo_tuck = 0.10 * vMB + 0.08 * vI
    for sd, sx_ in (("L", 1.0), ("R", -1.0)):
        key_quat(rig.pose.bones[f"lip.upper.{sd}"], f, fq(f"lip.upper.{sd}", y=-sx_ * lip_up_raise, z=-sx_ * pucker))
        key_quat(rig.pose.bones[f"lip.lower.{sd}"], f, fq(f"lip.lower.{sd}", y=-sx_ * (lip_lo_drop - lip_lo_tuck), z=-sx_ * pucker * 0.8))
    # mouth corners: lift with smile / snarl, drop on frown, pinch inward with pucker (small translation, armature axes)
    for sd, sx_ in (("L", 1.0), ("R", -1.0)):
        dx = sx_ * (0.0014 * e["smile"] - 0.0006 * e["frown"] + 0.0007 * e["sneer"] - 0.0018 * pucker)
        dz = 0.0026 * e["smile"] + 0.0014 * e["sneer"] - 0.0022 * e["frown"] - 0.0012 * e["press"]
        dy = -0.0010 * e["smile"] - 0.0014 * e["press"] + 0.0008 * e["frown"] + 0.0018 * pucker
        fl(f"mouth.corner.{sd}", dx, dy, dz)
    # cheeks (lift with squint/smile, open on wide), nose tip + nostrils (snarl), tongue (lift/curl during speech)
    ck = -0.30 * e["cheekSq"] - 0.20 * e["smile"] - 0.08 * e["squint"] + 0.10 * e["wide"] + 0.10 * e["press"]
    for sd in ("L", "R"):
        key_quat(rig.pose.bones[f"cheek.{sd}"], f, wq(f"cheek.{sd}", (1, 0, 0), ck))
        key_quat(rig.pose.bones[f"nostril.{sd}"], f, wq(f"nostril.{sd}", (0, 1, 0), (-1.0 if sd == "L" else 1.0) * (0.20 * e["sneer"] + 0.08 * e["wide"])))
    key_quat(rig.pose.bones["nose.tip"], f, wq("nose.tip", (1, 0, 0), -0.11 * e["sneer"] + 0.05 * e["wide"] - 0.03 * e["press"]))
    speech = min(1.0, vAA + vE + vI + vO + vU + vL + vFV + vMB + 0.5 * vJ)
    t_raise = 0.11 * vAA + 0.06 * vE + 0.10 * vL + 0.06 * vJ + 0.05 * vI
    t_curl = 0.10 * vAA + 0.08 * vFV + 0.06 * vL + 0.05 * vE
    t_sway = 0.05 * math.sin(TAUQ * t * 2.3) * speech
    key_quat(rig.pose.bones["tongue.01"], f, wq("tongue.01", (1, 0, 0), -t_raise) @ wq("tongue.01", (0, 0, 1), t_sway))
    key_quat(rig.pose.bones["tongue.02"], f, wq("tongue.02", (1, 0, 0), -t_curl - 0.5 * t_raise) @ wq("tongue.02", (0, 0, 1), 0.8 * t_sway))
    snap(f)

def key_arm(side, W, w, q_hand_pose, fblend, ftgt, f, sh_ang=0.0, pole=None):
    # Raising the arm lifts the shoulder girdle: the clavicle takes CL_FRAC of the lift about its head near the sternum,
    # the shoulder bone the rest about the shoulder joint, so the whole trapezius / jacket cap follows the arm.
    dz = W.z - REST_W[side].z
    lift = 0.28 * max(0.0, min(1.0, dz / 0.86))
    signed = (sh_ang + lift) if side == "R" else -(sh_ang + lift)
    reach = max(0.0, min(1.0, (REST_W[side].y - W.y) / 0.25))          # wrist reaching forward -> clavicle protracts
    cl_z = (0.14 * reach) if side == "R" else -(0.14 * reach)
    D1 = Quaternion((0, 0, 1), cl_z) @ Quaternion((0, 1, 0), signed * CL_FRAC)
    D2 = Quaternion((0, 1, 0), signed * (1.0 - CL_FRAC))
    S = CLAV_HEAD[side] + D1 @ (SH_HEAD[side] + D2 @ (S0[side] - SH_HEAD[side]) - CLAV_HEAD[side])
    q_ua, q_fa, q_h, q_tw = set_arm_pose(side, W, w, q_hand_pose, S, D1 @ D2, pole)
    key_quat(rig.pose.bones[f"clavicle.{side}"], f, wq(f"clavicle.{side}", (0, 0, 1), cl_z) @ wq(f"clavicle.{side}", (0, 1, 0), signed * CL_FRAC))
    key_quat(rig.pose.bones[f"shoulder.{side}"], f, wq(f"shoulder.{side}", (0, 1, 0), signed * (1.0 - CL_FRAC)))
    key_quat(rig.pose.bones[f"upper_arm.{side}"], f, q_ua)
    key_quat(rig.pose.bones[f"upper_arm.twist.{side}"], f, q_tw)
    key_quat(rig.pose.bones[f"forearm.{side}"], f, q_fa)
    key_quat(rig.pose.bones[f"hand.{side}"], f, q_h)
    for (s, dg, j, sgn, bn) in FING:
        if s != side: continue
        rx, ry, rz = ftgt[dg][j]
        x = sgn * fblend * rx; z = sgn * lerp(RELAX[dg][j], rz, fblend)
        key_quat(rig.pose.bones[bn], f, Euler((x, sgn * fblend * ry, z), "XYZ").to_quaternion())
def key_rest_arms(f):
    key_arm("R", REST_W["R"], 0.0, Q_SALUTE, 0.0, SALUTE_FING, f)
    key_arm("L", REST_W["L"], 0.0, Q_FLIP, 0.0, FLIP_FING, f)

def key_spine(f, x, y, z):
    """Bend spread over 'spine' (lower back) + 'spine.01' (upper back); total rotation unchanged."""
    k0 = 0.48
    key_quat(rig.pose.bones["spine"], f, wq("spine", (1, 0, 0), k0 * x) @ wq("spine", (0, 1, 0), k0 * y) @ wq("spine", (0, 0, 1), k0 * z))
    x1, y1, z1 = (1.0 - k0) * x, (1.0 - k0) * y, (1.0 - k0) * z
    key_quat(rig.pose.bones["spine.01"], f, wq("spine.01", (1, 0, 0), x1) @ wq("spine.01", (0, 1, 0), y1) @ wq("spine.01", (0, 0, 1), z1))

def key_neck_head(f, nk_x, nk_y, nk_z, hd_x, hd_y, hd_z):
    """Neck turn/nod/tilt spread over neck (lower) + neck.01 (upper, with a lagged counter-swing spring so the head
    leads and the neck settles); the head keeps its own rotation on top. Total static rotation is unchanged."""
    lx = _cl(_spr("neck.lag.x", 150.0, 13.0, -0.24 * hd_x + 0.10 * nk_x), 0.10)
    ly = _cl(_spr("neck.lag.y", 150.0, 13.0, -0.24 * hd_y + 0.10 * nk_y), 0.10)
    lz = _cl(_spr("neck.lag.z", 120.0, 12.0, -0.20 * hd_z + 0.10 * nk_z), 0.10)
    k0 = 0.42
    key_quat(rig.pose.bones["neck"], f, wq("neck", (1, 0, 0), k0 * nk_x) @ wq("neck", (0, 1, 0), k0 * nk_y) @ wq("neck", (0, 0, 1), k0 * nk_z))
    key_quat(rig.pose.bones["neck.01"], f, wq("neck.01", (1, 0, 0), (1.0 - k0) * nk_x + lx) @ wq("neck.01", (0, 1, 0), (1.0 - k0) * nk_y + ly) @ wq("neck.01", (0, 0, 1), (1.0 - k0) * nk_z + lz))
    key_quat(rig.pose.bones["head"], f, wq("head", (0, 0, 1), hd_z) @ wq("head", (1, 0, 0), hd_x) @ wq("head", (0, 1, 0), hd_y))

def key_legs(f, thL, shL, ftL, thR, shR, ftR, toe_k=0.55):
    for bn, ang in (("thigh.L", thL), ("shin.L", shL), ("foot.L", ftL), ("thigh.R", thR), ("shin.R", shR), ("foot.R", ftR)):
        key_quat(rig.pose.bones[bn], f, wq(bn, (1, 0, 0), ang))
    # toes counter-flex against the foot roll (toe-off / stumble kicks), clamped so the shoe never folds over
    for bn, ft in (("toe.L", ftL), ("toe.R", ftR)):
        key_quat(rig.pose.bones[bn], f, wq(bn, (1, 0, 0), _cl(-toe_k * ft, 0.30)))
def key_rest_legs(f):
    key_legs(f, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

def key_secondary(f, ax, ay, az, t=0.0, gain=1.0, hd=(0.0, 0.0, 0.0)):
    """Cloth / gut / jowl / hair secondary motion driven by the chest acceleration proxy (g: +X left, +Y back, +Z up)
    and the current head angles (hx nod, hy roll, hz yaw)."""
    hx, hy, hz = hd
    def K(bn, x=0.0, y=0.0, z=0.0):
        key_quat(rig.pose.bones[bn], f, wq(bn, (1, 0, 0), x) @ wq(bn, (0, 1, 0), y) @ wq(bn, (0, 0, 1), z))
    # tie chain: 3 segments with increasing swing toward the tip (floats forward/up when the body drops or is thrown back)
    for bn, (k_, c_, kp_, kl_, kv_) in (
            ("tie.01", (120.0, 11.0, 0.040, 0.026, 0.026)),
            ("tie.02", (82.0, 8.2, 0.062, 0.042, 0.044)),
            ("tie.03", (54.0, 6.4, 0.085, 0.058, 0.066))):
        bias = 0.010 * math.sin(TAUQ * t / 1.9 + 0.4)
        tx = _spr(bn + ".x", k_, c_, _cl(-(kp_ * ay + kv_ * az) * gain + bias, 0.50))
        ty = _spr(bn + ".y", k_ * 1.2, c_, _cl(kl_ * ax * gain, 0.45))
        K(bn, x=tx, y=ty)
    K("tie.knot", x=0.35 * SPR["tie.01.x"][0], y=0.35 * SPR["tie.01.y"][0])
    # lapels: small flaps off the chest
    for sd in ("L", "R"):
        bn = f"lapel.{sd}"
        tx = _spr(bn + ".x", 90.0, 10.0, _cl(-(0.034 * ay + 0.020 * az) * gain, 0.26))
        ty = _spr(bn + ".y", 100.0, 10.5, _cl(0.036 * ax * gain, 0.24))
        K(bn, x=tx, y=ty)
    # jacket hem: front/back panels flare on vertical accel, all panels trail horizontal accel + side flare
    for qd, sgn_x, sgn_f in (("F.L", 1.0, 1.0), ("F.R", -1.0, 1.0), ("B.L", 1.0, -1.0), ("B.R", -1.0, -1.0)):
        bn = f"hem.{qd}"
        tx = _spr(bn + ".x", 66.0, 7.6, _cl((sgn_f * 0.040 * az - 0.032 * ay) * gain, 0.40))
        ty = _spr(bn + ".y", 76.0, 8.4, _cl((0.042 * ax - sgn_x * 0.012 * az) * gain, 0.36))
        K(bn, x=tx, y=ty)
    # gut (belly bone, under-damped wobble on the beat / impacts)
    bz = _spr("belly.x", 130.0, 8.2, _cl((0.060 * az - 0.030 * ay) * gain, 0.20))
    by = _spr("belly.y", 140.0, 9.0, _cl(0.050 * ax * gain, 0.16))
    K("belly", x=bz, y=by)
    # jowls (children of jaw): flesh jiggle from accel + lag behind head nods / rolls
    for sd in ("L", "R"):
        bn = f"jowl.{sd}"
        tx = _spr(bn + ".x", 165.0, 9.5, _cl((0.050 * az - 0.028 * ay) * gain - 0.28 * hx, 0.24))
        ty = _spr(bn + ".y", 175.0, 10.0, _cl(0.042 * ax * gain - 0.26 * hy, 0.22))
        K(bn, x=tx, y=ty)
    # hair: quiff lifts on head nods / floats on drops, sides sway laterally, back trails nods
    qx = _spr("hair.quiff.x", 130.0, 9.5, _cl((-0.040 * ay + 0.026 * az) * gain - 0.22 * hx + 0.008 * math.sin(TAUQ * t / 2.3), 0.20))
    qy = _spr("hair.quiff.y", 140.0, 10.0, _cl(0.044 * ax * gain - 0.18 * hy, 0.20))
    K("hair.quiff", x=qx, y=qy)
    for sd, sx_ in (("L", 1.0), ("R", -1.0)):
        bn = f"hair.side.{sd}"
        tx = _spr(bn + ".x", 120.0, 9.2, _cl((-0.034 * ay + 0.020 * az) * gain - 0.16 * hx, 0.18))
        ty = _spr(bn + ".y", 125.0, 9.4, _cl((0.036 * ax + sx_ * 0.010 * az) * gain - 0.16 * hy, 0.18))
        K(bn, x=tx, y=ty)
    bx = _spr("hair.back.x", 112.0, 8.8, _cl((-0.046 * ay + 0.030 * az) * gain + 0.24 * hx, 0.22))
    by2 = _spr("hair.back.y", 118.0, 9.0, _cl(0.040 * ax * gain + 0.18 * hy, 0.20))
    K("hair.back", x=bx, y=by2)
    # ears: right ear twitches on accents; blown left ear moves half as much so the ear blobs stay put
    K("ear.R", x=_spr("ear.R.x", 190.0, 7.5, _cl((0.022 * az + 0.016 * ax) * gain, 0.09)), z=_spr("ear.R.z", 180.0, 7.5, _cl(0.016 * ay * gain, 0.07)))
    K("ear.L", x=_spr("ear.L.x", 190.0, 8.0, _cl(0.010 * az * gain, 0.045)), z=_spr("ear.L.z", 180.0, 8.0, _cl(0.010 * ay * gain, 0.04)))
def key_rig_obj(f, rot, loc):
    rig.rotation_mode = "XYZ"
    rig.rotation_euler = rot; rig.location = loc
    rig.keyframe_insert("rotation_euler", frame=f); rig.keyframe_insert("location", frame=f)

# ================================================================ CLIP: stand (2 s idle loop)
NAME = "stand"; begin(NAME); n = 48; FORCE = {0, n}
st = new_state(); _acc = ChestAccel()
for f in range(n + 1):
    t = f / FPS; ph = t / 2.0 * math.pi
    key_rest_arms(f); key_rest_legs(f)
    key_quat(rig.pose.bones["chest"], f, wq("chest", (1, 0, 0), 0.010 * math.sin(ph)))
    sp_x = 0.007 * math.sin(ph)
    key_spine(f, sp_x, 0.003 * math.sin(ph + 0.6), 0.0)
    hd_z = 0.020 * math.sin(ph)
    key_neck_head(f, 0.0, 0.0, 0.004 * math.sin(ph), 0.0, 0.0, hd_z)
    key_rig_obj(f, (0, 0, 0), (0, 0, 0))
    ax_, ay_, az_ = _acc.step(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, bend=sp_x + 0.5 * 0.010 * math.sin(ph))
    key_secondary(f, ax_, ay_, az_, t, gain=4.5, hd=(0.0, 0.0, hd_z))
    do_face(st, f, t, {}, {"smile": 0.35, "cheekSq": 0.15, "browO": 0.12}, blink_at(t, [1.15]), False)
end(NAME)

# ================================================================ CLIP: sing (full song)
NAME = "sing"; begin(NAME); n = int(round(VIRT_END * FPS)); FORCE = {0, n, f1 - 1, f1, f1 + 1}
# expressive singing poses + finger sets (Blender armature space: +X his left, -Y front, +Z up)
FIST_FING = {"index": [(0.25, 0, 0.80), (0, 0, 0.90), (0, 0, 0.55)], "middle": [(0.25, 0, 0.85), (0, 0, 0.95), (0, 0, 0.60)],
             "ring": [(0.25, 0, 0.85), (0, 0, 0.95), (0, 0, 0.60)], "pinky": [(0.25, 0, 0.90), (0, 0, 1.0), (0, 0, 0.65)],
             "thumb": [(0.55, 0, 0.85), (0.25, 0, 0.70), (0, 0, 0.45)]}
OPEN_W_R = Vector((-0.560, -0.270, 1.680)); OPEN_W_L = Vector((0.560, -0.270, 1.680))
Q_OPEN_R = hand_quat("R", Vector((-0.60, -0.50, 0.55)), Vector((0.0, 0.0, 1.0)))
Q_OPEN_L = hand_quat("L", Vector((0.60, -0.50, 0.55)), Vector((0.0, 0.0, 1.0)))
HEART_W_R = Vector((-0.048, -0.226, 1.386)); Q_HEART_R = hand_quat("R", Vector((0.34, 0.02, 1.0)), Vector((0.04, 1.0, 0.0)))
FIST_W_R = Vector((-0.400, -0.240, 1.730)); Q_FIST_R = hand_quat("R", Vector((0.0, -0.25, 1.0)), Vector((0.0, -1.0, 0.0)))
HIGH_W_R = Vector((-0.500, -0.170, 1.900)); HIGH_W_L = Vector((0.500, -0.170, 1.900))
Q_HIGH_R = hand_quat("R", Vector((-0.38, -0.18, 0.92)), Vector((0.0, -1.0, 0.0)))
Q_HIGH_L = hand_quat("L", Vector((0.38, -0.18, 0.92)), Vector((0.0, -1.0, 0.0)))
HIP_W_L = Vector((0.360, -0.100, 1.150)); Q_HIP_L = hand_quat("L", Vector((0.12, -0.35, -0.93)), Vector((-1.0, 0.0, 0.0)))

LOOK_KEYS = [(17.46, 0.0), (17.60, 1.0), (18.34, 1.0), (18.62, 0.0)]   # turn his head to his right for ~1 s
TAU = 2.0 * math.pi


def wseg(t, segs):
    # (a, b, c, d): ramp in a..b, hold b..c, ramp out c..d
    w = 0.0
    for (a, b, c, d) in segs:
        if a < t < d:
            if t < b: w = max(w, sstep(a, b, t))
            elif t <= c: w = max(w, 1.0)
            else: w = max(w, 1.0 - sstep(c, d, t))
    return w


# right arm gesture schedule across the lyric phrases (disjoint; rest between)
RG = {
    "heart": (HEART_W_R, Q_HEART_R, SALUTE_FING, [(0.20, 0.95, 4.05, 4.50), (9.00, 9.50, 12.55, 13.00),
              (30.90, 31.45, 34.55, 35.00), (48.20, 48.75, 52.05, 52.45), (56.95, 57.45, 60.85, 61.25)]),
    "open": (OPEN_W_R, Q_OPEN_R, SALUTE_FING, [(4.80, 5.40, 8.20, 8.75), (35.15, 35.75, 38.75, 39.35),
             (43.95, 44.50, 47.45, 48.05), (66.85, 67.45, 69.40, 69.90)]),
    "salute": (SALUTE_W, Q_SALUTE, SALUTE_FING, [(13.15, 13.85, 17.50, 17.82), (22.35, 22.95, 26.10, 26.45)]),
    "flip": (FLIP_W_R, Q_FLIP_R, FLIP_FING, [(17.88, 18.30, 21.72, 22.04)]),
    "fist": (FIST_W_R, Q_FIST_R, FIST_FING, [(26.55, 27.15, 30.45, 30.80), (39.55, 40.15, 43.55, 43.95)]),
    "high": (HIGH_W_R, Q_HIGH_R, SALUTE_FING, [(52.55, 53.15, 56.35, 56.75), (69.98, 70.90, 77.05, 78.15)]),
    "wave": (HIGH_W_R, Q_HIGH_R, SALUTE_FING, [(61.42, 62.05, 66.20, 66.65)]),
}
LG = {
    "open": (OPEN_W_L, Q_OPEN_L, SALUTE_FING, [(35.15, 35.75, 38.75, 39.35), (66.85, 67.45, 69.40, 69.90)]),
    "high": (HIGH_W_L, Q_HIGH_L, SALUTE_FING, [(69.98, 70.90, 77.05, 78.15)]),
    "hip": (HIP_W_L, Q_HIP_L, SALUTE_FING, [(26.55, 27.15, 30.45, 30.80), (39.55, 40.15, 47.45, 48.05),
            (56.95, 57.45, 60.85, 61.25)]),
}


def pick_gesture(t, gdict):
    best = None; bw = 0.0
    for nm, (Wg, Qg, Fg, segs) in gdict.items():
        w = wseg(t, segs)
        if w > bw:
            bw = w; best = (nm, Wg, Qg, Fg)
    return best, bw


def sing_accent(t):
    # head-nod accent around the start of each lyric segment
    a = 0.0
    for seg in target:
        dt = t - seg["time"][0] / 1000.0
        if 0.0 <= dt < 1.4:
            a = max(a, math.exp(-((dt - 0.22) / 0.30) ** 2))
    return a


st = new_state(); _acc = ChestAccel()
log("sing frames", n)
for f in range(n + 1):
    t = f / FPS
    lk = smooth_keys(t, LOOK_KEYS)
    inter = SHOT1 <= t < L3_START
    dm = 0.35 if inter else 1.0
    gp = math.sin(TAU * t / 1.42)                    # slow 2-beat groove sway
    bp = math.sin(TAU * t / 0.71 + 0.4)              # quarter-note pulse
    acc = sing_accent(t)
    sh = dm * 0.022 * (0.5 + 0.5 * bp)               # shoulder pulse (key_arm also adds raise lift)
    # --- legs: rhythmic knee bounce, feet planted flat (thigh -a, shin +2a, foot -a), rig drops by the leg shortening
    ga = dm * (0.045 + 0.085 * (0.5 + 0.5 * math.sin(TAU * t / 1.42 + 0.25)) + 0.045 * (0.5 + 0.5 * math.sin(TAU * t / 0.71 + 0.9)))
    key_legs(f, -ga, 2.0 * ga, -ga, -ga, 2.0 * ga, -ga)
    drop = 0.8703 * (1.0 - math.cos(ga))
    # --- arms: relaxed swinging rest + phrase gestures (rest target blends into the gesture while its weight ramps)
    restR = REST_W["R"] + Vector((0.012 * math.sin(TAU * t / 3.3 + 0.4),
                                  -0.050 * (0.5 + 0.5 * math.sin(TAU * t / 1.42 + 0.5)) - 0.015 * math.sin(TAU * t / 0.71 + 0.8),
                                  0.022 * math.sin(TAU * t / 1.42 + 1.0))) * dm
    restL = REST_W["L"] + Vector((-0.012 * math.sin(TAU * t / 3.3 + 0.4),
                                  -0.050 * (0.5 + 0.5 * math.sin(TAU * t / 1.42 + 0.5 + 2.8)) - 0.015 * math.sin(TAU * t / 0.71 + 0.8 + 2.8),
                                  0.022 * math.sin(TAU * t / 1.42 + 1.0 + 2.8))) * dm
    gR, wR = pick_gesture(t, RG)
    if gR is not None and wR > 0.0:
        nm, Wg, Qg, Fg = gR
        Wt = Wg.copy()
        if nm == "fist":
            pump = 0.5 + 0.5 * math.sin(TAU * t / 0.714 + 0.2)
            Wt += Vector((0.0, -0.020 * pump, 0.045 * pump))
        elif nm == "wave":
            Wt += Vector((0.080 * math.sin(TAU * t / 0.75), 0.025 * math.sin(TAU * t / 1.5), 0.045 * math.sin(TAU * t / 0.75 + 0.6)))
        elif nm == "high":
            Wt += Vector((0.0, 0.0, 0.022 * math.sin(TAU * t / 2.2)))
        key_arm("R", restR.lerp(Wt, wR), wR, Qg, wR, Fg, f, sh, pole=(HEART_POLE_R if nm == "heart" else None))
    else:
        key_arm("R", restR, 0.0, Q_SALUTE, 0.0, SALUTE_FING, f, sh)
    gL, wL = pick_gesture(t, LG)
    if gL is not None and wL > 0.0:
        nm, Wg, Qg, Fg = gL
        Wt = Wg.copy()
        if nm == "high":
            Wt += Vector((0.0, 0.0, 0.022 * math.sin(TAU * t / 2.2)))
        key_arm("L", restL.lerp(Wt, wL), wL, Qg, wL, Fg, f, sh)
    else:
        key_arm("L", restL, 0.0, Q_SALUTE, 0.0, SALUTE_FING, f, sh)
    # --- spine + chest: beat sway, phrase leans, chest twist; shoulders ride the pulse
    sp_x = dm * (0.020 + 0.018 * math.sin(TAU * t / 3.3 + 0.2) + 0.010 * bp)
    sp_y = dm * (0.028 * gp + 0.010 * math.sin(TAU * t / 2.6 + 1.1))
    sp_z = dm * (0.030 * math.sin(TAU * t / 4.1 + 0.5) + 0.012 * gp)
    ch_x = dm * (0.018 + 0.022 * math.sin(TAU * t / 2.9 + 0.8) + 0.012 * bp) + (0.045 if inter else 0.0)
    ch_y = dm * (0.036 * gp + 0.012 * math.sin(TAU * t / 1.90 + 0.2))
    ch_z = dm * (0.040 * math.sin(TAU * t / 4.1 + 0.9) - 0.014 * gp)
    key_spine(f, sp_x, sp_y, sp_z)
    key_quat(rig.pose.bones["chest"], f, wq("chest", (1, 0, 0), ch_x) @ wq("chest", (0, 1, 0), ch_y) @ wq("chest", (0, 0, 1), ch_z))
    # --- neck + head: groove nod/roll + phrase accents + crowd glances; look-right and post-shot look kept
    nk_x = dm * 0.010 * math.sin(TAU * t / 2.3 + 0.4)
    nk_y = dm * 0.020 * gp
    nk_z = -0.26 * lk + dm * 0.035 * math.sin(TAU * t / 5.1 + 1.2)
    hd_x = dm * (0.020 * math.sin(TAU * t / 1.42 + 0.5) + 0.016 * math.sin(TAU * t / 0.71 + 1.1) + 0.022 * acc)
    hd_y = dm * (0.050 * math.sin(TAU * t / 2.84 + 0.7))
    hd_z = 0.022 * math.sin(t * 0.62) + (0.05 if 18.25 <= t < L3_START else 0.0) - 0.42 * lk + dm * (0.085 * math.sin(TAU * t / 4.8 + 1.4) + 0.025 * math.sin(TAU * t / 2.6))
    key_neck_head(f, nk_x, nk_y, nk_z, hd_x, hd_y, hd_z)
    # --- whole body: weight shift left/right around the feet + groove drop; ear-shot flinch added on top
    fl = 0.0; tilt = 0.0
    if SHOT1 <= t < SHOT1 + 0.9:
        dt = t - SHOT1; fl = math.exp(-dt / 0.18) * math.sin(dt * 22.0); tilt = -0.050 * math.exp(-dt / 0.24) * math.sin(dt * 17.0)
    rr_x = dm * 0.008 * math.sin(TAU * t / 3.3 + 0.5)
    rr_y = dm * 0.016 * math.sin(TAU * t / 1.42 + 0.1) + tilt
    rr_z = dm * 0.022 * math.sin(TAU * t / 4.1 + 0.5)
    rl_x = dm * 0.012 * math.sin(TAU * t / 1.42 + 0.5) + 0.006 * fl
    key_rig_obj(f, (rr_x, rr_y, rr_z), (rl_x, 0.0, -drop))
    # --- secondary springs (tie, lapels, hem, belly, jowls, hair, ears) from the chest acceleration proxy
    ax_, ay_, az_ = _acc.step(rr_x, rr_y, rr_z, rl_x, 0.0, -drop, bend=0.5 * (sp_x + ch_x))
    key_secondary(f, ax_, ay_, az_, t, gain=6.0, hd=(hd_x, hd_y, hd_z))
    mt = mouth_target_song(t); et = emotion_song(t)
    bl = 0.0
    if (SHOT1 < t < L3_START) or et["wide"] >= 0.4: bl = 0.0
    else: bl = blink_at(t, BLINKS)
    do_face(st, f, t, mt, et, bl, t >= SHOT1, gaze=glance(t))
end(NAME)

# ================================================================ CLIP: thanks (spoken line, mouth by envelope)
NAME = "thanks"; begin(NAME)
d = json.load(open(os.path.join(T, "anthem_voice", "thanks_env.json")))
env = d["env"]; dth = float(d["dur"])
n = int(round((dth + 0.45) * FPS)); FORCE = {0, n}
st = new_state(); _acc = ChestAccel()
for f in range(n + 1):
    t = f / FPS
    e = float(env[min(f, len(env) - 1)]) if f < len(env) else 0.0
    key_rest_arms(f); key_rest_legs(f)
    nod = 0.030 * math.sin(t * 2.1) * e
    sp_x = 0.008 * math.sin(t * 1.6); ch_x = 0.012 * math.sin(t * 1.6) + 0.5 * nod
    key_spine(f, sp_x, 0.004 * math.sin(t * 0.9), 0.0)
    key_quat(rig.pose.bones["chest"], f, wq("chest", (1, 0, 0), ch_x))
    yaw_e = 0.020 * math.sin(t * 0.8) * e
    key_neck_head(f, 0.22 * nod, 0.0, 0.50 * yaw_e, 0.78 * nod, 0.0, 0.50 * yaw_e)
    key_rig_obj(f, (0.35 * nod, 0, 0), (0, 0, 0))
    ax_, ay_, az_ = _acc.step(0.35 * nod, 0.0, 0.0, 0.0, 0.0, 0.0, bend=0.5 * (sp_x + ch_x))
    key_secondary(f, ax_, ay_, az_, t, gain=5.5, hd=(nod, 0.0, yaw_e))
    mt = {"viseme_AA": 0.60 * e, "viseme_E": 0.20 * e, "viseme_O": 0.12 * e * (0.5 + 0.5 * math.sin(t * 7.3)),
          "viseme_MBP": 0.35 * max(0.0, 1.0 - 3.0 * e) * (0.5 + 0.5 * math.sin(t * 4.0)), "jawOpen": 0.22 * e}
    # proud smirk for "Make America great again" -> hard sneer/anger for "and fuck the fake news"
    w2 = sstep(0.50 * dth - 0.08, 0.50 * dth + 0.18, t)
    et = {"smile": 0.42 * (1.0 - w2), "cheekSq": 0.25 * (1.0 - w2), "browO": 0.22 * (1.0 - 0.4 * w2) + 0.08 * w2,
          "browI": 0.10 * (1.0 - w2), "browD": 0.88 * w2, "sneer": 0.92 * w2, "frown": 0.55 * w2,
          "press": 0.30 * w2, "squint": 0.46 * w2}
    do_face(st, f, t, mt, et, blink_at(t, [0.50, 0.44 * dth, 0.80 * dth]), True)
end(NAME)

# ================================================================ CLIP: wave (two waves)
NAME = "wave"; begin(NAME); n = int(round(5.45 * FPS)); FORCE = {0, n}
WKEYS = [(0.0, 0.0), (0.45, 1.0), (2.08, 1.0), (2.52, 0.0), (2.86, 0.0), (3.30, 1.0), (4.93, 1.0), (5.36, 0.0)]
WAVE_C = Vector((-0.41, -0.14, 1.90))
def wave_sw(t):
    for (s0, s1) in ((0.48, 2.08), (3.33, 4.93)):
        if s0 <= t <= s1: return 0.50 * math.sin(2.0 * math.pi * (t - s0) / 0.78)
    return 0.0
st = new_state(); _acc = ChestAccel()
for f in range(n + 1):
    t = f / FPS
    w = smooth_keys(t, WKEYS); sw_ = wave_sw(t)
    Wt = WAVE_C + Vector((0.10 * math.sin(sw_), 0.0, 0.02 * math.cos(sw_)))
    WR = REST_W["R"].lerp(Wt, w)
    qh = hand_quat("R", Vector((math.sin(sw_), 0.0, math.cos(sw_))).normalized(), Vector((0.0, -1.0, 0.0)))
    key_arm("R", WR, w, qh, w, SALUTE_FING, f)
    key_arm("L", REST_W["L"], 0.0, Q_FLIP, 0.0, FLIP_FING, f)
    key_rest_legs(f)
    sway = w * math.sin(sw_ * 0.5)
    sp_x = 0.006 * math.sin(t * 1.3); ch_x = 0.010 * math.sin(t * 1.3)
    key_spine(f, sp_x, 0.004 * sway, 0.0)
    key_quat(rig.pose.bones["chest"], f, wq("chest", (1, 0, 0), ch_x) @ wq("chest", (0, 1, 0), -0.010 * sway))
    hd_z = 0.05 * sway + 0.015 * math.sin(t * 0.8)
    key_neck_head(f, 0.0, 0.0, 0.55 * hd_z, 0.0, 0.0, 0.45 * hd_z)
    rx_, ry_, rz_ = (0.0, 0.012 * sway, 0.0); lx_ = 0.010 * w * math.sin(sw_ * 0.5 + 0.4)
    key_rig_obj(f, (rx_, ry_, rz_), (lx_, 0, 0))
    ax_, ay_, az_ = _acc.step(rx_, ry_, rz_, lx_, 0.0, 0.0, bend=0.5 * (sp_x + ch_x))
    key_secondary(f, ax_, ay_, az_, t, gain=6.0, hd=(0.0, 0.0, hd_z))
    et = {"smile": 0.72, "cheekSq": 0.42, "browO": 0.30, "browI": 0.08}
    do_face(st, f, t, {}, et, blink_at(t, [0.7, 2.65, 3.95, 5.15]), True)
end(NAME)

# ================================================================ CLIP: stumble (backward stumble -> trips -> falls backward into the helicopter, lands on his back, feet kick)
NAME = "stumble"; begin(NAME); T_TRIP = 1.50; T_HIT = 2.38; T_TOTAL = 3.85
n = int(round(T_TOTAL * FPS)); FORCE = {0, n}
st = new_state(); _acc = ChestAccel()
TAU_ = 2.0 * math.pi
STEPS = [(0.00, 0.44, 1), (0.44, 0.92, -1), (0.92, 1.40, 1)]   # backward lurches: right, left, right
def clamp01(x): return max(0.0, min(1.0, x))
def sm(x): return x * x * (3.0 - 2.0 * x)
for f in range(n + 1):
    t = f / FPS
    # ---- whole-body pitch (rig X: negative = backwards), roll and lift
    if t < T_TRIP:
        ang = smooth_keys(t, [(0.0, 0.0), (0.35, 0.05), (0.75, -0.05), (1.10, -0.21), (1.36, -0.34), (T_TRIP, -0.40)])
        roll = 0.10 * math.sin(TAU_ * t / 0.92) * smooth_keys(t, [(0.0, 0.0), (0.20, 1.0), (1.35, 1.0), (T_TRIP, 0.35)])
    elif t < T_HIT:
        u = (t - T_TRIP) / (T_HIT - T_TRIP)
        ang = -0.40 - 1.10 * (u ** 2.25)
        roll = lerp(0.035, 0.0, u)
    else:
        bt = t - T_HIT
        ang = -1.50 + 0.055 * math.exp(-bt / 0.14) * math.sin(TAU_ * bt / 0.30)
        ang += 0.004 * math.exp(-bt / 1.2) * math.sin(TAU_ * bt / 0.9)
        roll = 0.03 * math.exp(-bt / 0.18) * math.sin(TAU_ * bt / 0.42)
    fr = clamp01(max(0.0, -ang - 0.30) / 1.20)
    lift = 0.22 * (fr ** 1.25)
    if t >= T_HIT:
        bt = t - T_HIT
        lift += 0.055 * math.exp(-bt / 0.12) * abs(math.sin(TAU_ * bt / 0.26))
    key_rig_obj(f, (ang, roll, 0.0), (0.0, 0.0, lift))

    # ---- legs
    thL = 0.0; shL = 0.0; ftL = 0.0; thR = 0.0; shR = 0.0; ftR = 0.0
    if t < T_TRIP:
        if t >= 1.40:
            thR, shR, ftR = 0.10, 0.22, -0.05
            thL, shL, ftL = 0.0, 0.20, -0.05
        else:
            done = False
            for i, (a_, b_, sgn) in enumerate(STEPS):
                if a_ <= t < b_:
                    u = (t - a_) / (b_ - a_)
                    sw = math.sin(math.pi * u)
                    thigh = 0.60 * (sw ** 0.85)      # leg reaches backwards
                    shin = 1.05 * (sw ** 1.25)       # knee bends through the swing
                    foot = 0.28 * sw
                    st_th = -0.06 * math.sin(TAU_ * u)
                    st_sh = 0.18 + 0.10 * math.sin(TAU_ * u)
                    if i % 2 == 0:
                        thR, shR, ftR = thigh, shin, foot
                        thL, shL, ftL = st_th, st_sh, -0.06
                    else:
                        thL, shL, ftL = thigh, shin, foot
                        thR, shR, ftR = st_th, st_sh, -0.06
                    done = True; break
            if not done:
                thL = thR = 0.0; shL = shR = 0.16
    elif t < T_HIT:
        u = (t - T_TRIP) / (T_HIT - T_TRIP)
        thR = lerp(0.10, -0.62, sm(clamp01(u * 1.35)))
        shR = lerp(0.22, 0.28, u * u)
        thL = lerp(0.0, -0.28, sm(clamp01(u * 1.25)))
        shL = lerp(0.20, 0.72, sm(clamp01(u * 1.2)))
        ftL = 0.25 * math.sin(math.pi * u); ftR = 0.18 * math.sin(math.pi * u)
    else:
        bt = t - T_HIT
        thR = -0.50 * math.exp(-bt / 0.22) * abs(math.sin(TAU_ * bt / 0.34)) - 0.05
        shR = 0.42 * math.exp(-bt / 0.25) * abs(math.sin(TAU_ * bt / 0.34 + 0.4)) + 0.08
        thL = -0.38 * math.exp(-bt / 0.20) * abs(math.sin(TAU_ * bt / 0.31 + 0.5)) - 0.03
        shL = 0.55 * math.exp(-bt / 0.22) * abs(math.sin(TAU_ * bt / 0.31 + 0.9)) + 0.12
        if bt > 0.85:                           # late comedic kick while lying in the cabin
            kt = bt - 0.85
            kk = math.exp(-kt / 0.7) * math.sin(TAU_ * kt / 0.48)
            thL += -0.22 * max(0.0, kk); shL += 0.25 * abs(kk)
            thR += 0.10 * max(0.0, kk)
        ftL = 0.15 * math.exp(-bt / 0.25) * math.cos(TAU_ * bt / 0.36)
        ftR = 0.12 * math.exp(-bt / 0.25) * math.cos(TAU_ * bt / 0.36)
    key_legs(f, thL, shL, ftL, thR, shR, ftR)

    # ---- arms: fly up and windmill backwards, then flop out onto the floor at the impact
    rad = 0.36; cyy = -0.06; czz = 1.86
    def wind(ph):
        WRt = Vector((-0.40 + 0.10 * math.cos(ph), cyy + rad * math.sin(ph), czz + rad * 0.92 * math.cos(ph)))
        WLt = Vector((0.40 - 0.10 * math.cos(ph + math.pi), cyy + rad * math.sin(ph + math.pi), czz + rad * 0.92 * math.cos(ph + math.pi)))
        return WRt, WLt
    ph_hit = TAU_ * (0.85 * T_TRIP + 1.35 * (T_HIT - T_TRIP))
    if t < T_HIT:
        raise_w = smooth_keys(t, [(0.0, 0.0), (0.24, 1.0), (T_HIT, 1.0)])
        tt = min(t, T_TRIP); extra = max(0.0, min(t, T_HIT) - T_TRIP)
        ph = TAU_ * (0.85 * tt + 1.35 * extra)
        WRt, WLt = wind(ph)
        WR = REST_W["R"].lerp(WRt, raise_w)
        WL = REST_W["L"].lerp(WLt, raise_w)
        key_arm("R", WR, raise_w, Q_SALUTE, raise_w, SALUTE_FING, f)
        key_arm("L", WL, raise_w, Q_SALUTE, raise_w, SALUTE_FING, f)
    else:
        bt = t - T_HIT
        flop = smooth_keys(bt, [(0.0, 0.0), (0.16, 1.0)])
        WRt, WLt = wind(ph_hit)
        bounce = 0.07 * math.exp(-bt / 0.18) * abs(math.sin(TAU_ * bt / 0.30))
        WR = WRt.lerp(Vector((-0.58, 0.06, 1.12 + bounce)), flop)
        WL = WLt.lerp(Vector((0.58, 0.06, 1.12 + bounce)), flop)
        key_arm("R", WR, 1.0, Q_SALUTE, 1.0, SALUTE_FING, f)
        key_arm("L", WL, 1.0, Q_SALUTE, 1.0, SALUTE_FING, f)

    # ---- torso & head: hunch and wobble during the stumble, tuck the chin in the fall, head flops back on impact
    if t < T_TRIP:
        wA_ = smooth_keys(t, [(0.0, 0.0), (0.24, 1.0)])
        wob = math.sin(TAU_ * t / 0.92)
        sp_ang = 0.045 * wA_ + 0.02 * wob
        ch_ang = 0.055 * wA_ - 0.02 * wob
        hd_ang = -0.16 * wA_ + 0.06 * wob
    elif t < T_HIT:
        u = (t - T_TRIP) / (T_HIT - T_TRIP)
        su = sm(u)
        sp_ang = lerp(0.045, 0.10, su); ch_ang = lerp(0.055, 0.12, su); hd_ang = lerp(-0.16, 0.22, su)
    else:
        bt = t - T_HIT
        sp_ang = 0.10 * math.exp(-bt / 0.30) + 0.012 * math.sin(bt * 2.0) * math.exp(-bt / 1.5)
        ch_ang = 0.12 * math.exp(-bt / 0.30) + 0.015 * math.sin(bt * 2.0 + 0.4) * math.exp(-bt / 1.5)
        hd_ang = -0.10 + 0.30 * math.exp(-bt / 0.22) * abs(math.sin(TAU_ * bt / 0.45))
    key_spine(f, sp_ang, 0.25 * roll, 0.0)
    key_quat(rig.pose.bones["chest"], f, wq("chest", (1, 0, 0), ch_ang) @ wq("chest", (0, 1, 0), 0.20 * roll))
    key_neck_head(f, 0.25 * hd_ang, 0.0, 0.10 * roll, 0.75 * hd_ang, 0.0, 0.15 * roll)
    ax_, ay_, az_ = _acc.step(ang, roll, 0.0, 0.0, 0.0, lift, bend=0.5 * (sp_ang + ch_ang))
    key_secondary(f, ax_, ay_, az_, t, gain=1.1, hd=(hd_ang, 0.0, 0.0))
    mt = {"viseme_AA": 0.55, "jawOpen": 0.35}
    et = {"wide": 0.95, "browI": 1.0, "browO": 0.85, "sneer": 0.2}
    do_face(st, f, t, mt, et, 0.0, True)
end(NAME)

# ================================================================ CLIP: death (face shot: topples backward)
NAME = "death"; begin(NAME); n = int(round(2.8 * FPS)); FORCE = {0, n}
st = new_state(); _acc = ChestAccel()
for f in range(n + 1):
    t = f / FPS; tau = t
    ang = 0.0
    if tau > 0.10:
        p = min(1.0, (tau - 0.10) / 0.58); ang = -1.50 * (p ** 1.9)
        if tau > 0.68:
            bt = tau - 0.68; ang += 0.035 * math.exp(-bt / 0.08) * math.sin(2.0 * math.pi * bt / 0.16)
    lift = 0.17 * min(1.0, max(0.0, ang / -1.50))
    key_rig_obj(f, (ang, 0.0, 0.0), (0.0, 0.0, lift))
    wA = smooth_keys(t, [(0.0, 0.0), (0.14, 1.0), (0.42, 1.0), (0.85, 0.0)])
    WRp = REST_W["R"].lerp(Vector((-0.46, -0.22, 1.72)), wA)
    WLp = REST_W["L"].lerp(Vector((0.46, -0.22, 1.72)), wA)
    key_arm("R", WRp, wA, Quaternion(), wA, SALUTE_FING, f)
    key_arm("L", WLp, wA, Quaternion(), wA, SALUTE_FING, f)
    key_rest_legs(f)
    key_spine(f, 0.0, 0.0, 0.0)
    key_quat(rig.pose.bones["chest"], f, Quaternion())
    key_neck_head(f, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    ax_, ay_, az_ = _acc.step(ang, 0.0, 0.0, 0.0, 0.0, lift)
    key_secondary(f, ax_, ay_, az_, t, gain=1.0, hd=(0.0, 0.0, 0.0))
    mt = {"viseme_AA": 0.55, "jawOpen": 0.25}
    et = {"wide": 1.0, "browI": 1.0, "browO": 0.92, "sneer": 0.2}
    do_face(st, f, t, mt, et, 0.0, True)
end(NAME)

# ---------------- rig animation report: max local rotation per bone per clip (degrees), written next to the outputs
NEW_RIG_BONES = ["spine.01", "neck.01", "clavicle.L", "clavicle.R", "upper_arm.twist.L", "upper_arm.twist.R", "toe.L", "toe.R",
                 "belly", "tie.knot", "tie.01", "tie.02", "tie.03", "lapel.L", "lapel.R", "hem.F.L", "hem.F.R", "hem.B.L", "hem.B.R",
                 "hair.quiff", "hair.side.L", "hair.side.R", "hair.back", "jowl.L", "jowl.R", "cheek.L", "cheek.R",
                 "eyelid.upper.L", "eyelid.upper.R", "eyelid.lower.L", "eyelid.lower.R", "lip.upper.L", "lip.upper.R",
                 "lip.lower.L", "lip.lower.R", "mouth.corner.L", "mouth.corner.R", "nose.tip", "nostril.L", "nostril.R",
                 "tongue.01", "tongue.02", "ear.L", "ear.R"]
log("RIG QSTAT max local rotation deg  [stand sing thanks wave stumble death]:")
for bn in NEW_RIG_BONES:
    log("  %-19s %s" % (bn, " ".join("%5.1f" % math.degrees(QSTAT.get(nm, {}).get(bn, 0.0)) for nm in ("stand", "sing", "thanks", "wave", "stumble", "death"))))
try:
    json.dump({c: {b: round(math.degrees(a), 2) for b, a in d.items()} for c, d in QSTAT.items()}, open(os.path.join(os.path.dirname(os.path.abspath(OUT_GLB)), "rig_qstat.json"), "w"), indent=1)
except Exception as e_:
    log("qstat json skipped", e_)

# ---------------- reset & export
rig.animation_data.action = None; sk.animation_data.action = None
for ob in bpy.data.objects:
    if ob.animation_data: ob.animation_data.action = None
bpy.context.scene.frame_set(0)
log("exporting", OUT_GLB)
bpy.ops.object.select_all(action="DESELECT")
bpy.ops.export_scene.gltf(
    filepath=OUT_GLB, export_format="GLB", use_selection=False, export_apply=False,
    export_skins=True, export_yup=True, export_texcoords=True, export_morph=True, export_morph_normal=False,
    export_animations=True, export_animation_mode="NLA_TRACKS", export_optimize_animation_size=True,
    export_anim_single_armature=True, export_def_bones=True,
)
import struct
raw = open(OUT_GLB, "rb").read(); jl = struct.unpack_from("<I", raw, 12)[0]; gj = json.loads(raw[20:20 + jl])
for a in gj.get("animations", []):
    tg = {}
    for c in a["channels"]:
        tg[c["target"]["path"]] = tg.get(c["target"]["path"], 0) + 1
    smp = a["samplers"]; mx = 0.0
    for s in smp:
        acc = gj["accessors"][s["input"]]
        mx = max(mx, float(acc.get("max", [0])[0]))
    log("ANIM", a.get("name"), "channels", len(a["channels"]), tg, "dur %.2f" % mx)
log("GLB", round(len(raw) / 1e6, 2), "MB; meshes", len(gj.get("meshes", [])), "nodes", len(gj.get("nodes", [])),
    "weights_ch", [sum(1 for c in a["channels"] if c["target"]["path"] == "weights") for a in gj.get("animations", [])])
json.dump(FACE_OUT, open(OUT_FACE, "w"), separators=(",", ":"))
log("FACE JSON", OUT_FACE, os.path.getsize(OUT_FACE), "bytes; clips", list(FACE_OUT.keys()))

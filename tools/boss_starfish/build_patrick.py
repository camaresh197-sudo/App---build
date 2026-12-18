# build_patrick.py: Patrick, the victory song's starfish, as a humanoid (Wren v36, 2026-12-09).
# Original design (user: "go ahead with the original starfish", then "Make him humanoid. He should look really derpy.
# Pink punk gay clothing with a shirt that has himself on it"). A lanky, slouching human body with a five-point
# starfish HEAD; mint skin with yellow starfish spots (the colours of the first, flat version, build_starfish.py).
# Derpy: one huge half-lidded eye and one tiny one looking different ways, buck teeth, tongue out the side, a belly
# hanging out under a short tee. Punk: hot-pink studded open vest with shoulder spikes, spiked choker, pink mohawk up
# the top point, ripped pink skinny jeans, studded belt, black boots with pink laces. Gay by style, not by symbols
# (user: "Gay look doesn't mean he has to have a pride flag": the rainbow patch and pink-triangle pin are gone).
# The tee is printed with his own head: the script renders the head first and puts that picture on the shirt.
# "About 20% less humanoid and more starfish": a bigger head on a shorter neck, and tapered starfish arms with
# pointed tips and spots instead of human forearms and hands. Then "50% more starfish": spiny bumps on the back of
# the head and the outside of the arms, suction-cup tube feet down the inside of the arms, longer star points, a
# stockier torso, tapering legs, and a stubby fifth starfish arm curling up from his lower back (five limbs).
# Still not a star-shaped body: that silhouette belongs to an existing cartoon character.
# v4 (user: "make him pink and more derpy", "And shorter"): coral-pink skin, black jeans (pink skin, pink vest and
# pink jeans read as one blob), lime mohawk; the body below the neck squashed to 72% height under a full-size head
# (about 1.65 m); bigger droopy eye, smaller other eye, slack mouth, longer tongue, a drool drip, knock knees,
# pigeon-toed boots, bigger belly.
# v5 (user: "Face a little less derpy because his eyes and mouth need to be animated to his lines", legs straight,
# "rig him up"): centred eyes, only a little mismatched, with upper lids that blink; pupils that turn for looks;
# a closed slit mouth with buck teeth at rest (the speech shapes open it); the tongue tucked in. The derp moved into
# animatable keys: tongue_out, and derp (cross-eyed, one lid droops, tongue out). Straight legs. Punk face of his own:
# thin magenta eyeshadow lids (pink skin lids read as heavy brows), two eyebrow studs and a silver lip ring.
# v7 (user: "I want the old head back", then "make him blue"): the v5 star head is back and his skin is blue, after the
# blue sea star (Linckia laevigata); the vest, eyeshadow and mohawk keep their colours.
# v8 (Wren v38, the user's STARBOT concept sheet: "Here is improvements to Patrick"): long lanky legs under a short boxy
# torso (zmap), hands with four fingers and a thumb instead of pointed arm tips, tall platform boots with pink straps and
# buckles, a studded choker with an O-ring. The fifth arm stays.
# v41 (user: "Add faces to Jeff and Patrick, but keep them under 15k each", and for fluid movement "Add bones if
# needed"): ~4.4k -> ~14k triangles. The limbs, neck, pelvis, belt and boot shafts go from 7-8 sides to 16 (radii shrunk
# so they fit inside the old prisms, which the duet's touches were solved against) with rings along their length so
# knees, elbows and the seat bend round loops; subd-3 joint balls, eyes, lids, mouth and belly; a finer star head (same
# outline, domed faces); soles cut along the foot. The tee and vest stay 8-sided: the printed sheet and the open vest
# front sit on their flat front faces. Names of objects, materials, groups and shape keys are unchanged. 24 bones:
# toe.L/R (ball of the foot to the sole's tip) carry the front of each boot, so a heel lift keeps the toes flat.
# Flat-shaded, one colour per material, A-pose arms. Z up, metres, about 2.05 m to the top point.
#
# Run:  <python with bpy> tools/boss_starfish/build_patrick.py [--out DIR] [--render]
#   writes DIR/patrick.blend, DIR/patrick.glb, DIR/patrick_shirt_print.png and, with --render,
#   DIR/patrick_{front,34,back,shirt,pose}.png
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix, Quaternion

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
OUT = os.path.abspath(args[args.index("--out") + 1] if "--out" in args else ".")
RENDER = "--render" in args
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.view_settings.view_transform = "Standard"      # a white background renders white (the shirt print needs it)
MATS = {}
def mat(name, hexcol, rough=0.6, metal=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"] if m.node_tree else None
    if b is None:
        m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    c = tuple((int(hexcol[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)) + (1.0,)
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    MATS[name] = m
    return m

SKIN = mat("skin_magenta", "9c1f86", 0.5)  # deep magenta, after the purple ochre sea star (not a light pink)
SPOT = mat("spot_yellow", "ffe36b", 0.5)
SUCKER = mat("tube_feet", "fff0e0", 0.45)
SHADOW = mat("eyeshadow", "2e0c33", 0.35)   # dark plum: magenta lids vanished on magenta skin
WHITE = mat("eye_white", "fbfbf4", 0.3)
PUPIL = mat("pupil", "1b2a3a", 0.3)
MOUTH = mat("mouth", "5a1424", 0.5)
TEETH = mat("teeth", "fffbe6", 0.3)
TONGUE = mat("tongue", "ff6f91", 0.4)
TEE = mat("tee", "ffffff", 0.8)
VEST = mat("vest_pink", "ff2d95", 0.45)
JEANS = mat("jeans_black", "2a2530", 0.75)
MOHAWK = mat("mohawk", "a8ff3e", 0.5)
# clear tape: see-through (glTF alphaMode BLEND); he tapes everything (user: "Add as much more as you feel like")
TAPE = mat("clear_tape", "f2f6fb", 0.12)
TAPE.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.38
if hasattr(TAPE, "surface_render_method"): TAPE.surface_render_method = "BLENDED"
if hasattr(TAPE, "blend_method"): TAPE.blend_method = "BLEND"
BLACK = mat("black", "17141a", 0.5)
METAL = mat("studs", "d8dce4", 0.2, 1.0)
LACE = mat("laces", "ff4fae", 0.5)

def obj_from_bm(name, bm, m):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = False
    o = bpy.data.objects.new(name, me)
    scn.collection.objects.link(o)
    o.data.materials.append(m)
    return o

# ---------------------------------------------------------------- v42 geometry: the new modules
# Head (patrick_head.py), body (patrick_body.py), the 79-bone plan (patrick_rig.py), weights
# (patrick_weights.py) and the 52 ARKit shapes (patrick_face.py). All in final units.
D = os.path.dirname(os.path.abspath(__file__))
def _exec(name):
    exec(open(os.path.join(D, name)).read(), globals())

_exec("patrick_geom.py")
# palette the head module expects (same values as the harnesses)
SKIN = mat("skin_magenta", "9c1f86", 0.5); SPOT = mat("spot_yellow", "ffe36b", 0.5); SHADOW = mat("eyeshadow", "2e0c33", 0.35)
WHITE = mat("eye_white", "fbfbf4", 0.2); PUPIL = mat("pupil", "1b2a3a", 0.3); MOUTH = mat("mouth", "3a0a16", 0.6)
TONGUE = mat("tongue", "ff6f91", 0.4); METAL = mat("studs", "d8dce4", 0.2, 1.0); MOHAWK = mat("mohawk", "a8ff3e", 0.5)
LIPS = mat("lips", "6e0f5c", 0.3); TAPE = mat("clear_tape", "f2f6fb", 0.12)
_exec("patrick_head.py")
# the head module is authored 0.322 m above the body's neck; drop it so the height stays 1.75
hz = min((o.matrix_world @ v.co).z for o in scn.objects if o.type == "MESH" for v in o.data.vertices)
HEAD_DROP = hz - 1.264
for o in scn.objects:
    if o.type == "MESH": o.data.transform(Matrix.Translation((0, 0, -HEAD_DROP)), shape_keys=True)
print("HEAD_DROP %.3f" % HEAD_DROP)
# mohawk tape sits inside the mohawk cones (y -0.097..-0.035 vs the cones' -0.156..0): bring it
# out onto the front of the cones so the tape actually reads
_mt = bpy.data.objects.get("mohawk_tape")
if _mt: _mt.data.transform(Matrix.Translation((0, -0.055, 0)))
_exec("patrick_body.py")
_exec("patrick_print.py")
OUT = os.path.abspath(args[args.index("--out") + 1] if "--out" in args else ".")   # a module shadows OUT with an array
build_print(bpy.data.objects["head"], OUT)
_exec("patrick_rig.py")        # sets RIG, parents every mesh, adds the Armature modifier
_exec("patrick_weights.py")    # uses RIG
_exec("patrick_face.py")       # shapes on the head, teethDown, tongueOut

# Parts stay separate meshes under one rig: joining would drop the shape keys that live on
# teeth_low and tongue (Blender keeps only the active object's keys). glTF and Godot both
# take several skinned meshes on one skeleton. `pat` is the mesh the report counts.
# join into one skinned mesh named Patrick (build_duet.py loads "PatrickRig" + "Patrick", and its
# reach solve needs one mesh). Head is active so the 52 morph targets survive the join.
_parts = [o for o in scn.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for _o in _parts: _o.select_set(True)
bpy.context.view_layer.objects.active = bpy.data.objects["head"]
bpy.ops.object.join()
pat = bpy.context.view_layer.objects.active
pat.name = "Patrick"; pat.data.name = "Patrick"
print("JOINED parts=%d keys=%d" % (len(_parts), len(pat.data.shape_keys.key_blocks) if pat.data.shape_keys else 0))
# v50: teethDown / tongueOut used to be created on the separate teeth_low / tongue objects before join(); Blender keeps
# only the active object's shape keys, so both were silently lost. Recreate them on the joined mesh, using material +
# height to pick the lower teeth/gums and the tongue.
_pm = [m.name if m else "" for m in pat.data.materials]
_vmat = {}
for _p in pat.data.polygons:
    for _vi in _p.vertices: _vmat[_vi] = _pm[_p.material_index]
_tongue_v = [i for i, mn in _vmat.items() if mn == "tongue"]
# lower teeth/gums = the vertices weighted to the jaw (the upper buck teeth also dip below M_Z, so a height cut caught them)
_jg = pat.vertex_groups["jaw"].index if "jaw" in pat.vertex_groups else -1
_jaw_v = set()
if _jg >= 0:
    for _v in pat.data.vertices:
        for _g in _v.groups:
            if _g.group == _jg and _g.weight > 0.5: _jaw_v.add(_v.index)
_lower_v = [i for i, mn in _vmat.items() if mn in ("teeth", "gums") and i in _jaw_v]
for _nm, _idx, _dv in (("teethDown", _lower_v, Vector((0, 0, -0.004))), ("tongueOut", _tongue_v, Vector((0, -0.014, 0)))):
    _k = pat.shape_key_add(name=_nm, from_mix=False); _k.value = 0.0; _k.slider_min = 0.0; _k.slider_max = 1.0
    for _i in _idx: _k.data[_i].co = pat.data.vertices[_i].co + _dv
    print("POST KEY %-10s verts=%d" % (_nm, len(_idx)))
rig = RIG
REST_LIFT = -min((o.matrix_world @ v.co).z for o in scn.objects if o.type == "MESH" for v in o.data.vertices)
for o in scn.objects:
    if o.type == "MESH": o.data.transform(Matrix.Translation((0, 0, REST_LIFT)), shape_keys=True)
print("REST_LIFT %.3f" % REST_LIFT)
BONES = {b.name: (tuple(b.head_local), tuple(b.tail_local), b.parent.name if b.parent else None) for b in rig.data.bones}
OUT = os.path.abspath(args[args.index("--out") + 1] if "--out" in args else ".")   # a module shadows OUT with an array

# ---------------------------------------------------------------- animations (Wren v36), one action each, exported as glTF animations
# References: walk = four key poses per step (contact, down, passing, up), 12 frames a step, 24 a cycle; the body is
# lowest at "down" and highest at "up". Godot: a Root bone above Hips, each animation its own action. The fifth arm moves
# like a real starfish arm (slow sways and curls; it levers when he is down). Rotations are about world axes from the
# rest pose: X+ swings a limb's tip backward (front is -Y), Y+ swings it toward his right (-X), Z twists.
# Dance and sing loop on the victory song's beat (4 steps of 0.105 s = 0.42 s, 12.6 frames at 30 fps).
FPS_A = 30
# v41 (the spank investigation): the scene was never set to 30 fps, so the .blend and the glTF ran at Blender's default
# 24 and every action played 1.25x slow in game beside Jeff (build_jeff.py sets 30). Set before any action is made.
scn.render.fps = FPS_A; scn.render.fps_base = 1.0
def pose_reset():
    for b in rig.pose.bones:
        b.rotation_mode = "QUATERNION"; b.rotation_quaternion = Quaternion(); b.location = Vector()
def turn(bone, axis, deg):
    pbn = rig.pose.bones[bone]
    local = rig.data.bones[bone].matrix_local.to_3x3().inverted() @ Vector(axis)
    pbn.rotation_quaternion = Quaternion(local, math.radians(deg)) @ pbn.rotation_quaternion
AX = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}
def mirror(pose):
    """left-right mirror of a pose dict {bone: [(axis, deg)], "_root": (dx, dz, dback)}"""
    out = {}
    for b, v in pose.items():
        if b == "_root":
            out[b] = (-v[0], v[1], v[2]); continue
        nb = b[:-1] + ("R" if b.endswith(".L") else "L") if b.endswith((".L", ".R")) else b
        out[nb] = [(a, d if a == "X" else -d) for a, d in v]
    return out
def blend(p, k):
    """a pose scaled toward rest by k (0 = rest)"""
    return {b: ((v[0] * k, v[1] * k, v[2] * k) if b == "_root" else [(a, d * k) for a, d in v]) for b, v in p.items()}
def lowest_z():
    # every mesh, not just pat: the ground pass bakes Root from this, and pat is only the
    # head in the v42 build, which sank the legs 1.26 m below the floor.
    dg = bpy.context.evaluated_depsgraph_get()
    z = 1e9
    for o in bpy.data.objects:
        if o.type != "MESH" or not len(o.data.vertices): continue
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        z = min(z, min((o.matrix_world @ v.co).z for v in me.vertices)); ev.to_mesh_clear()
    return z
def ground(act, lift=None):
    """Ground pass: measure the skinned mesh's lowest point on every frame and bake Root's height so it touches the floor
    (plus lift(frame), for hops and bounces). Keeps planted feet and a downed body on the floor whatever the poses do."""
    s, e = map(int, act.frame_range)
    fix = {}
    for f in range(s, e + 1):
        scn.frame_set(f)
        fix[f] = rig.pose.bones["Root"].location.y - lowest_z() + (lift(f) if lift else 0.0)
    cb = act.layers[0].strips[0].channelbag(act.slots[0])   # Blender 4.4+ layered actions
    fc = next(c for c in cb.fcurves if c.data_path == 'pose.bones["Root"].location' and c.array_index == 1)
    for f, v in fix.items(): fc.keyframe_points.insert(f, v, options={"FAST"})
    fc.update()
    scn.frame_set(s)
    print("GROUND %-9s root dz %+.3f..%+.3f" % (act.name, min(fix.values()), max(fix.values())))
# Smoothing (Wren v38, user: "animation clean up"; same as build_jeff.py smooth_action): loops get a Cycles modifier on
# every curve so the seam keys get cyclic handles (they stopped dead at the seam), and the fifth arm trails the body by a
# few frames (follow-through), more at its tip.
LOOP_ACTS = {"idle", "walk", "dance", "sing"}
LAG = {"tail": 2, "tail_tip": 4}
def smooth_action(act, name, s, e):
    act.use_frame_range = True; act.frame_start = s; act.frame_end = e; act.use_cyclic = name in LOOP_ACTS
    cb = act.layers[0].strips[0].channelbag(act.slots[0])
    for fc in cb.fcurves:
        bone = fc.data_path.split('"')[1] if fc.data_path.startswith("pose.bones") else ""
        d = LAG.get(bone, 0)
        if d:
            for kp in fc.keyframe_points:
                kp.co.x += d; kp.handle_left.x += d; kp.handle_right.x += d
        if name in LOOP_ACTS:
            fc.modifiers.new("CYCLES")
        fc.update()
def make_action(name, keys, ground_opts=None):
    """keys: [(frame, pose)]; every bone is keyed at every key frame"""
    rig.animation_data_create()
    act = bpy.data.actions.new(name); act.use_fake_user = True
    rig.animation_data.action = act
    used = sorted(BONES)   # every bone keyed in every action, so no pose leaks in from the previous animation
    # v49: except the face bones, which the game drives (a key at rest made the AnimationPlayer reset the jaw, eyes and
    # lids every frame, over the lip sync: build_duet.py leaves them out the same way)
    used = [b for b in used if not b.startswith(("jaw", "tongue_", "eye.", "lidU.", "lidL."))]
    for f, pose in keys:
        pose_reset()
        for b, rots in pose.items():
            if b == "_root": continue
            for a, d in rots: turn(b, AX[a], d)
        dx, dz, dback = pose.get("_root", (0, 0, 0))
        rig.pose.bones["Root"].location = Vector((dx, dz, -dback))   # Root's local axes: X = world X, Y = up, Z = forward
        for b in used:
            rig.pose.bones[b].keyframe_insert("rotation_quaternion", frame=f)
        rig.pose.bones["Root"].keyframe_insert("location", frame=f)
    smooth_action(act, name, keys[0][0], keys[-1][0])
    ground(act, **(ground_opts or {}))
    rig.animation_data.action = None
    pose_reset()
    print("ACTION %-9s frames %3d-%-3d keys %2d bones %d" % (name, keys[0][0], keys[-1][0], len(keys), len(used)))
    return act

# ==== Choreo v1 (2026-12-13): idle / dance / sing with real leg action. Replaces the block from "# idle: slow breath"
# to the sing make_action, minus the walk section in between (keep walk as it is). merge() is defined further down this
# file, so these use {**a, **b} like the old sing did. Leg angles were solved against the rig so a planted foot sits where
# it stands at rest (nothing for the foot-planting pass to drag) and checked on the skinned mesh: planted soles < 5 mm off
# the floor, the toe-tap heel 10 cm up (pitched 24 deg, past plant.py's TIP1 = 20), lifted feet 14-15 cm clear (past its
# LIFT_T = 0.12). His legs are short under a big body, so the knees bend further than Jeff's for the same read (hips
# drop 5 cm on a dance beat, the knee-up takes the thigh to -45 and the shin to 88).

# idle (2 s loop): he can't keep still: a little bob into his knees with his weight going left (frame 0), up through
# centre (15), down again with his weight to the right (30), up (45); breath, head tilt, arms swinging a touch with the
# weight, the fifth arm swaying and curling. The bobs sit on frames 0 and 30, in phase with plant.py's idle dip.
# frames 0/60: bob down, weight on the left leg (frame 30 is its mirror)
P_IDLE_L = {"hips": [("Y", -4), ("Z", 2)], "spine": [("Z", -2)], "chest": [("X", 1), ("Y", 2)], "neck": [("X", 1)],
            "head": [("Y", -3)], "upperarm.L": [("X", -4), ("Y", -3)], "upperarm.R": [("X", 4), ("Y", -2)],
            "thigh.L": [("Z", -2), ("X", -11), ("Y", 7)], "shin.L": [("X", 24)], "foot.L": [("X", -12), ("Z", 1)],
            "thigh.R": [("Z", 4), ("X", -14), ("Y", 5)], "shin.R": [("X", 32)], "foot.R": [("X", -19), ("Z", -4)],
            "tail": [("Z", 14)], "tail_tip": [("X", -12)], "_root": (0.025, -0.03, 0)}
# frame 15: up, a breath in, head tilt (frame 45 tilts the other way)
P_IDLE_UP = {"chest": [("X", -2.5)], "neck": [("X", -2)], "head": [("Y", 4)], "thigh.L": [("X", -4)], "shin.L": [("X", 8)],
             "foot.L": [("X", -4)], "thigh.R": [("X", -4)], "shin.R": [("X", 8)], "foot.R": [("X", -4)],
             "tail": [("Z", 2)], "tail_tip": [("X", 4)], "_root": (0, -0.004, 0)}
make_action("idle", [(0, P_IDLE_L), (15, P_IDLE_UP), (30, mirror(P_IDLE_L)), (45, {**P_IDLE_UP, "head": [("Y", -3)], "tail": [("Z", -2)]}),
                     (60, P_IDLE_L)])

# walk: 24-frame cycle, right foot forward at frame 0; arms swing against the legs; a derpy head bob on each "down"
CONTACT = {"thigh.R": [("X", -24)], "shin.R": [("X", 6)], "foot.R": [("X", -14)],
           "thigh.L": [("X", 20)], "shin.L": [("X", 12)], "foot.L": [("X", 16)],
           "upperarm.L": [("X", -22)], "upperarm.R": [("X", 22)], "forearm.L": [("X", -12)],
           "spine": [("Z", -5)], "tail": [("Z", 14)], "neck": [("X", 2)], "_root": (0, -0.005, 0)}
DOWN = {"thigh.R": [("X", -16)], "shin.R": [("X", 20)], "foot.R": [("X", -4)],
        "thigh.L": [("X", 12)], "shin.L": [("X", 34)], "foot.L": [("X", 12)],
        "upperarm.L": [("X", -14)], "upperarm.R": [("X", 14)], "forearm.L": [("X", -10)],
        "spine": [("Z", -3)], "tail": [("Z", 8)], "tail_tip": [("X", 10)], "neck": [("X", 8)], "_root": (0, -0.035, 0)}
PASSING = {"thigh.R": [("X", 0)], "shin.R": [("X", 4)], "foot.R": [("X", 0)],
           "thigh.L": [("X", -16)], "shin.L": [("X", 58)], "foot.L": [("X", -6)],
           "upperarm.L": [("X", 0)], "upperarm.R": [("X", 0)], "tail": [("Z", 0)], "neck": [("X", 3)], "_root": (0, 0.0, 0)}
UP = {"thigh.R": [("X", 14)], "shin.R": [("X", 2)], "foot.R": [("X", 18)],
      "thigh.L": [("X", -26)], "shin.L": [("X", 30)], "foot.L": [("X", -10)],
      "upperarm.L": [("X", 12)], "upperarm.R": [("X", -12)], "forearm.R": [("X", -10)],
      "spine": [("Z", 3)], "tail": [("Z", -8)], "tail_tip": [("X", -6)], "neck": [("X", 0)], "_root": (0, 0.022, 0)}
make_action("walk", [(0, CONTACT), (3, DOWN), (6, PASSING), (9, UP),
                     (12, mirror(CONTACT)), (15, mirror(DOWN)), (18, mirror(PASSING)), (21, mirror(UP)), (24, CONTACT)])


# dance: the "pony" / step-knee, excited. Every beat he lands on a foot with both knees bent (hips DOWN, hip popped out over
# that foot, pelvis turned, chest back the other way), one arm up waving and the other pumping a fist (as before); on the
# "&" he springs up on that leg and the other knee comes up (foot 15 cm off the floor) with the pumping elbow dropping to
# meet it, chin up; the lifted foot is the one that lands on the next beat. The fifth arm swings against the hips.
#   beat 1 STEP (on the left)  & KNEE (right knee up)  beat 2 mirror(STEP)  & mirror(KNEE)  ... x2, seam = STEP
P_STEP = {"hips": [("Y", -9), ("Z", 6)], "spine": [("Z", -4)], "chest": [("Y", 7)], "neck": [("Y", -4)], "head": [("Y", -7)],
         "upperarm.L": [("Y", -75)], "forearm.L": [("Y", -35)], "upperarm.R": [("X", -35)],
         "forearm.R": [("X", -65)], "thigh.L": [("Z", -6), ("X", -16), ("Y", 15)], "shin.L": [("X", 33)],
         "foot.L": [("X", -16), ("Z", 2)], "thigh.R": [("Z", 4), ("X", -19), ("Y", 12)], "shin.R": [("X", 46)],
         "foot.R": [("X", -28), ("Z", -6)], "tail": [("Z", 25)], "tail_tip": [("X", -14)], "_root": (0.05, -0.055, 0)}
P_KNEE = {"hips": [("Y", -6), ("Z", 4)], "spine": [("Z", -2), ("X", -3)], "chest": [("Y", 4), ("X", -4)], "neck": [("Y", -2)],
         "head": [("Y", -4), ("X", -6)], "upperarm.L": [("Y", -100)], "forearm.L": [("Y", -15)],
         "upperarm.R": [("X", -12), ("Y", 8)], "forearm.R": [("X", -100)],
         "thigh.L": [("Z", -4), ("X", -6), ("Y", 11)], "shin.L": [("X", 13)], "foot.L": [("X", -5), ("Z", 3)],
         "thigh.R": [("Z", 4), ("X", -45), ("Y", 10)], "shin.R": [("X", 88)], "foot.R": [("X", -26), ("Z", 2)],
         "tail": [("Z", 10)], "tail_tip": [("X", 8)], "_root": (0.05, -0.02, 0)}
make_action("dance", [(0, P_STEP), (6, P_KNEE), (13, mirror(P_STEP)), (19, mirror(P_KNEE)),
                      (25, P_STEP), (31, P_KNEE), (38, mirror(P_STEP)), (44, mirror(P_KNEE)), (50, P_STEP)])

# sing: the nod on every beat, head tilts alternating, an open-hand gesture that swaps hands at the half, the other hand on
# the belly (as before). New: a backing singer's step-touch in place under it:
#   beat 1 STEP_R  weight onto the right foot, knees bent (down)
#   &      LIFT_L  up on the right leg, the left foot lifts 14 cm
#   beat 2 TOUCH_L the left toe taps down beside it (heel up, no weight), knees bent (down)
#   &      SHIFT   up through centre, both feet flat
#   beats 3-4 the mirror, starting on the left foot; the gesture swaps to the left hand on beat 3 with the weight.
# The leg dicts only hold hips, spine, legs and _root, so they never overwrite SING_R's bones.
SING_R = {"neck": [("X", 7)], "head": [("Y", 6)], "chest": [("X", -3)],
          "upperarm.R": [("Y", 38)], "forearm.R": [("X", -50)], "hand.R": [("Y", 20)],
          "upperarm.L": [("X", -18)], "forearm.L": [("X", -75), ("Z", -20)], "tail": [("Z", 10)]}
SING_UP = {"neck": [("X", -2)], "head": [("Y", 0)], "chest": [("X", -1)]}
SING_L = mirror(SING_R)
STEP_R = {"hips": [("Y", 7), ("Z", -4)], "spine": [("Z", 4)], "thigh.L": [("Z", -4), ("X", -16), ("Y", -10)],
          "shin.L": [("X", 38)], "foot.L": [("X", -23), ("Z", 4)], "thigh.R": [("Z", 4), ("X", -13), ("Y", -12)],
          "shin.R": [("X", 27)], "foot.R": [("X", -13), ("Z", -2)], "_root": (-0.045, -0.04, 0)}
LIFT_L = {"hips": [("Y", 5), ("Z", -3)], "spine": [("Z", 3)], "thigh.L": [("Z", -4), ("X", -42), ("Y", -8)],
          "shin.L": [("X", 84)], "foot.L": [("X", -30)], "thigh.R": [("Z", 3), ("X", -5), ("Y", -9)],
          "shin.R": [("X", 10)], "foot.R": [("X", -4), ("Z", -2)], "_root": (-0.045, -0.015, 0)}
TOUCH_L = {"hips": [("Y", 6), ("Z", -5)], "spine": [("Z", 5)], "thigh.L": [("Z", -6), ("X", -31), ("Y", -8)],
           "shin.L": [("X", 57)], "foot.L": [("X", -4), ("Z", 2)], "thigh.R": [("Z", 5), ("X", -13), ("Y", -10)],
           "shin.R": [("X", 28)], "foot.R": [("X", -14), ("Z", -2)], "_root": (-0.035, -0.04, 0)}
SHIFT = {"hips": [("Y", 0)], "spine": [("Z", 0)], "thigh.L": [("X", -7)], "shin.L": [("X", 14)], "foot.L": [("X", -8)],
         "thigh.R": [("X", -7)], "shin.R": [("X", 14)], "foot.R": [("X", -8)], "_root": (0, -0.01, 0)}
make_action("sing", [(0, {**SING_R, **STEP_R}), (6, {**SING_R, **SING_UP, **LIFT_L}), (13, {**SING_R, "head": [("Y", -6)], **TOUCH_L}),
                     (19, {**SING_R, **SING_UP, **SHIFT}), (25, {**SING_L, **mirror(STEP_R)}), (31, {**SING_L, **SING_UP, **mirror(LIFT_L)}),
                     (38, {**SING_L, "head": [("Y", 6)], **mirror(TOUCH_L)}), (44, {**SING_L, **SING_UP, **SHIFT}), (50, {**SING_R, **STEP_R})])


# wave: right arm up and waving from the elbow, the fifth arm waving along out of time, head tilted; back to rest
ARM_UP = {"upperarm.R": [("Y", 100)], "forearm.R": [("Y", 12)], "head": [("Y", -8)], "neck": [("X", -3)],
          "tail": [("Z", -25)], "tail_tip": [("X", -25)]}
WAVE_OUT = {**ARM_UP, "forearm.R": [("Y", 52)], "tail": [("Z", 25)], "tail_tip": [("X", 10)]}
make_action("wave", [(0, {"upperarm.R": [], "forearm.R": [], "head": [], "neck": [], "tail": [], "tail_tip": []}),
                     (8, ARM_UP), (14, WAVE_OUT), (20, ARM_UP), (26, WAVE_OUT), (32, ARM_UP),
                     (40, {"upperarm.R": [], "forearm.R": [], "head": [], "neck": [], "tail": [], "tail_tip": []})])

# hit: knocked back (snap at frame 3), arms fling out, recovers by frame 18
HIT = {"spine": [("X", -14)], "chest": [("X", -10)], "neck": [("X", -16)], "head": [("Y", 12)],
       "upperarm.L": [("Y", -45)], "upperarm.R": [("Y", 45)], "forearm.L": [("Y", -20)], "forearm.R": [("Y", 20)],
       "thigh.L": [("X", -8)], "shin.L": [("X", 14)], "tail": [("Z", 20)], "_root": (0, -0.01, 0.07)}
make_action("hit", [(0, blend(HIT, 0)), (3, HIT), (8, blend(HIT, 0.45)), (18, blend(HIT, 0))])

# knockout: the hit, a fall onto his back (Root pivots at the feet, lifted so the body lands on the floor), a bounce,
# arms and legs flop; then the fifth arm levers like a starfish righting itself, and gives up
FALL = {**HIT, "Root": [("X", -55)], "upperarm.L": [("Y", -120)], "upperarm.R": [("Y", 120)],
        "thigh.L": [("X", -35)], "thigh.R": [("X", -30)], "_root": (0, 0.06, 0.1)}
DOWNED = {"Root": [("X", -90)], "neck": [("X", -10)], "head": [("Y", 22)],
          "upperarm.L": [("Y", -95)], "upperarm.R": [("Y", 100)], "forearm.L": [("Y", -20)], "forearm.R": [("Y", 30)],
          "thigh.L": [("X", -12)], "thigh.R": [("X", -8)], "shin.L": [("X", 20)],
          "tail": [("Z", 80), ("X", 15)], "tail_tip": [("X", 10)], "_root": (0, 0.15, 0.12)}
make_action("knockout", [(0, blend(HIT, 0)), (4, HIT), (14, FALL), (22, DOWNED),
                         (26, {**DOWNED, "Root": [("X", -84)], "_root": (0, 0.17, 0.12)}), (30, DOWNED),
                         (38, {**DOWNED, "tail": [("Z", 70), ("X", -55)], "tail_tip": [("X", -40)]}),
                         (46, {**DOWNED, "tail": [("Z", 75), ("X", -45)], "tail_tip": [("X", -30)]}), (56, DOWNED)],
            ground_opts={"lift": lambda f: 0.05 * max(0.0, 1 - abs(f - 26) / 4)})   # the bounce off the floor


# ---------------------------------------------------------------- duet moves for the boss fight (Wren v37)
# In the fight Patrick stands on the screen's right, so Jeff is on Patrick's RIGHT (-X), DUET_GAP metres away for a slap;
# for the finale punch the game turns Patrick to face Jeff. Targets are Jeff's body (tools/boss_jeff/build_jeff.py: butt
# z 0.92, 0.13 behind; crotch z 0.9). Hands that reach a point are solved by grid search on the bones, never typed.
DUET_GAP = 0.55
def apply_pose(pose):
    pose_reset()
    for b, rots in pose.items():
        if b == "_root": continue
        for a, d in rots: turn(b, AX[a], d)
    dx, dz, dback = pose.get("_root", (0, 0, 0))
    rig.pose.bones["Root"].location = Vector((dx, dz, -dback))
    bpy.context.view_layer.update()
def merge(*ps):
    out = {}
    for p in ps: out.update(p)
    return out
def posed(bone, p_rest):
    return rig.pose.bones[bone].matrix @ rig.data.bones[bone].matrix_local.inverted() @ Vector(p_rest)
HAND_PT = {s: tuple(BONES["hand." + s][1]) for s in ("L", "R")}     # the starfish arm's tip
def solve_reach(base, side, target_bone, target_pt, sign_y, out=0.12, front=0.5, low=True):
    """grid search upper arm (Y, X) and forearm (Y, X) so the arm tip lands on a point carried by target_bone"""
    def err(uy, ux, fy, fx):
        apply_pose(merge(base, {"upperarm." + side: [("Y", uy * sign_y), ("X", ux)], "forearm." + side: [("Y", fy * sign_y), ("X", fx)]}))
        e = (posed("hand." + side, HAND_PT[side]) - posed(target_bone, target_pt)).length
        el = rig.pose.bones["forearm." + side].head
        el = rig.data.bones["chest"].matrix_local @ rig.pose.bones["chest"].matrix.inverted() @ el
        e += 4 * max(0.0, out - el.x * (1 if side == "L" else -1)) + 4 * max(0.0, -front - el.y)
        return e
    best = None
    for uy in range(-45 if low else 30, 181, 15):
        for ux in range(-90, 46, 15):
            for fy in range(-30, 151, 15):
                for fx in range(-135, 46, 15):
                    e = err(uy, ux, fy, fx)
                    if best is None or e < best[0]: best = (e, uy, ux, fy, fx)
    for step in (5, 2):
        e0, a0, b0, c0, d0 = best
        for uy in (a0 - step, a0, a0 + step):
            for ux in (b0 - step, b0, b0 + step):
                for fy in (c0 - step, c0, c0 + step):
                    for fx in (d0 - step, d0, d0 + step):
                        e = err(uy, ux, fy, fx)
                        if e < best[0]: best = (e, uy, ux, fy, fx)
    e, uy, ux, fy, fx = best
    print("REACH hand.%s -> %s: miss %.3f m" % (side, target_bone, e))
    return merge(base, {"upperarm." + side: [("Y", uy * sign_y), ("X", ux)], "forearm." + side: [("Y", fy * sign_y), ("X", fx)]})
REST = {"tail": [], "tail_tip": []}

# point: right arm straight out at Jeff, head turned to him, the fifth arm pointing too
POINT = {"upperarm.R": [("Y", 82), ("X", -10)], "forearm.R": [("Y", 6)], "head": [("Z", -25)], "chest": [("Z", -8)], "tail": [("Z", -30)]}
make_action("point", [(0, REST), (7, POINT), (24, merge(POINT, {"head": [("Z", -30), ("Y", -5)]})), (34, REST)])

# blow_kiss: right arm tip to his lips (solved), thrown open toward Jeff
MOUTH_PT = tuple(MOUTH_C + Vector((0, -0.04, 0)))
KISS_BASE = {"head": [("Z", -18), ("X", 4)], "chest": [("Z", -6)]}
KISS_MOUTH = solve_reach(KISS_BASE, "R", "head", MOUTH_PT, 1, out=0.1, front=0.4, low=False)
KISS_THROW = merge(KISS_BASE, {"upperarm.R": [("Y", 105), ("X", -25)], "forearm.R": [("Y", 8)], "head": [("Z", -28), ("Y", -6)],
                               "chest": [("Z", -10)], "tail": [("Z", -25), ("X", -20)]})
make_action("blow_kiss", [(0, REST), (8, KISS_MOUTH), (13, KISS_MOUTH), (19, KISS_THROW), (32, KISS_THROW), (42, REST)])

# slap: winds up and swats Jeff's butt (solved), follows through, the fifth arm wagging
SLAP_TGT = (-DUET_GAP, 0.13, 0.92)
SLAP_BASE = {"spine": [("Y", -8)], "chest": [("Y", -8), ("Z", -14)], "head": [("Z", -35)], "thigh.L": [("Y", 8)], "_root": (-0.04, 0, 0)}
SLAP_HIT = solve_reach(SLAP_BASE, "R", "Root", SLAP_TGT, 1)
SLAP_WIND = merge(SLAP_BASE, {"upperarm.R": [("Y", 95), ("X", -30)], "forearm.R": [("Y", 60)], "tail": [("Z", 30)]})
make_action("slap", [(0, REST), (6, SLAP_WIND), (9, merge(SLAP_HIT, {"tail": [("Z", -30)]})), (12, SLAP_HIT),
                     (20, blend(SLAP_HIT, 0.5)), (30, REST)])

# slapped: Jeff swats his butt from his right: hips jolt forward, arms fling up, heel pops, he looks back over his right
# shoulder, the fifth arm shoots straight up
SLAPPED = {"spine": [("X", -10)], "chest": [("X", -6)], "head": [("Z", -40), ("X", -6)], "_root": (0, 0, -0.04),
           "upperarm.L": [("Y", -120)], "forearm.L": [("Y", -40)], "upperarm.R": [("Y", 120)], "forearm.R": [("Y", 40)],
           "shin.R": [("X", 55)], "foot.R": [("X", 30)], "thigh.R": [("X", -10)], "tail": [("X", -60)], "tail_tip": [("X", -30)]}
make_action("slapped", [(0, REST), (3, SLAPPED), (10, merge(SLAPPED, {"head": [("Z", -46), ("Y", -8)]})), (18, blend(SLAPPED, 0.6)), (28, REST)])

# punch (the finale): the game turns him to face Jeff; he winds up, lunges and drives his fist into Jeff's crotch
# (solved: Jeff's crotch sits DUET_GAP ahead, minus Jeff's 0.17 belly), holds, then straightens up, smug
PUNCH_BASE = {"spine": [("X", 10)], "chest": [("X", 6), ("Z", 15)], "thigh.R": [("X", -25)], "shin.R": [("X", 20)],
              "thigh.L": [("X", 15)], "foot.L": [("X", 20)], "tail": [("Z", 40)], "_root": (0, 0, -0.1)}
PUNCH = solve_reach(PUNCH_BASE, "R", "Root", (-0.02, -(DUET_GAP - 0.17), 0.9), 1, out=0.05, front=0.8)
WIND = {"chest": [("Z", -25), ("X", -4)], "upperarm.R": [("X", 45), ("Y", 25)], "forearm.R": [("X", -100)], "upperarm.L": [("X", -30), ("Y", -30)],
        "tail": [("Z", -30)], "head": [("X", 6)]}
make_action("punch", [(0, REST), (8, WIND), (12, PUNCH), (22, PUNCH), (34, merge(REST, {"chest": [("X", -6)], "head": [("Y", 8)]})), (44, REST)])

# self_punch (the finale): turns back to face front, punches his own crotch (solved), jolts, folds, drops to his knees
# and falls on his face; the game fades him out from here
CROTCH_SELF = (-0.02, -0.13, 0.6)
SP_BASE = {"hips": [("X", -10)], "spine": [("X", 22)], "chest": [("X", 18)], "neck": [("X", -14)],
           "thigh.L": [("Y", 10), ("X", -10)], "thigh.R": [("Y", -10), ("X", -10)], "shin.L": [("X", 20)], "shin.R": [("X", 20)],
           "tail": [("X", -40)], "_root": (0, 0, 0.05)}
SP = solve_reach(SP_BASE, "R", "hips", CROTCH_SELF, 1, out=0.08, front=0.5)
SP_WIND = merge(REST, {"upperarm.R": [("Y", 70), ("X", -40)], "forearm.R": [("Y", 80)], "chest": [("X", -6)], "head": [("X", 8)]})
SP_JOLT = merge(SP, {"neck": [("X", -24)], "tail": [("X", -70)], "_root": (0, 0, 0.08)})
SP_KNEEL = merge(SP, {"thigh.L": [("Y", 6), ("X", -55)], "thigh.R": [("Y", -6), ("X", -55)], "shin.L": [("X", 120)], "shin.R": [("X", 120)],
                      "foot.L": [("X", 40)], "foot.R": [("X", 40)], "spine": [("X", 30)]})
SP_DOWN = merge(SP_KNEEL, {"Root": [("X", 75)], "neck": [("X", -30)], "head": [("Z", 60)], "tail": [("X", 30), ("Z", 40)], "_root": (0, 0, -0.1)})
make_action("self_punch", [(0, REST), (8, SP_WIND), (12, SP), (14, SP_JOLT), (22, SP), (34, SP_KNEEL),
                           (46, SP_DOWN), (52, merge(SP_DOWN, {"Root": [("X", 72)]})), (64, SP_DOWN)])

tris = sum(len(p.vertices) - 2 for p in pat.data.polygons)
unweighted = sum(1 for v in pat.data.vertices if not v.groups)
top = max(v.co.z for v in pat.data.vertices)
print("PATRICK tris %d verts %d mats %d bones %d unweighted %d height %.3f" % (tris, len(pat.data.vertices), len(pat.data.materials), len(BONES), unweighted, top))

_exec("patrick_dance.py")
# shape keys export with their current values as default morph weights (eyePop_L/R were 1.0 in rest)
if pat.data.shape_keys:
    for _kb in pat.data.shape_keys.key_blocks: _kb.value = 0.0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "patrick.blend"))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "patrick.glb"), export_format="GLB", use_selection=False,
                          export_animation_mode="ACTIONS",
                          export_def_bones=True, export_optimize_animation_size=True,
                          export_morph_normal=False)   # 4 influences; control bones and dead channels stay out

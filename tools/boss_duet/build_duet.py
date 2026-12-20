"""Paired and new solo boss moves for Jeff and Patrick (Wren v37).

User: "The animations for the boss fight need some work... lots of clipping, like the spanking their hands go through each
other... have them touch each other's groins more... But not in a painful punch way. Have them match the song better.
"I suck on dick all day" make Jeff start drooling... Make Patrick look extra excited... "Jeff shit his pants today" have
Jeff actually shit".

Why a third script: the old duet moves were solved inside each character's own build against FIXED points where the
other one was guessed to stand, so hands met air or sank into bodies. Here both characters stand in one scene exactly
as the game places them (GAP apart, Jeff on the left), every touch is solved against the partner's POSED mesh (a ray
finds the surface, the hand lands just on it, the arm is kept out of both bodies), and every frame of every paired move
is checked for overlap between the two meshes; the log lists what touches what.

  bpy: python build_duet.py -- --jeff JEFF.blend --patrick PATRICK.blend --out DIR
       [--art godot/hula/art] [--data godot/hula/data/data_boss_moves.json] [--render] [--only name,name]
JEFF.blend comes from tools/boss_jeff/build_jeff.py, PATRICK.blend from tools/boss_starfish/build_patrick.py (or the
tracked tools/boss_starfish/model/patrick.blend). Writes DIR/duet.blend, contact sheets with --render, and with --art
each character's GLB (its own blend plus the new actions, renamed from "J__x"/"P__x" to "x").

References (web, 2026-12-10): anticipation, follow-through and overlapping action (the twelve principles); an excited
jump = crouch, stretch at take-off, squash on landing; holding it in = clenched seat, knees together, up on the toes;
letting go = knees apart in a half squat, shoulders drop; partner-dance holds put the hand flat on the partner's body.
"""
import bpy, math, sys, os, json
from collections import Counter
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plant                    # Wren v41: foot planting (knees bend, feet stay put while the hips sway)

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
def arg(k, d=None): return args[args.index(k) + 1] if k in args else d
JEFF_BLEND, PAT_BLEND, OUT = arg("--jeff"), arg("--patrick"), arg("--out", ".")
ART, DATA, RENDER = arg("--art"), arg("--data"), "--render" in args
ONLY = set((arg("--only") or "").split(",")) - {""}
CACHE_DIR = None if "--no-cache" in args else arg("--cache-dir")      # speedA: contact-check cache (see pair)
FAST_CHECK = "--fast-check" in args       # speedA, opt-in: overlap test on every 2nd frame (+ hit frames, first/last 8); default off
os.makedirs(OUT, exist_ok=True)

GAP = 0.75                      # boss.gd GAP: the game stands them this far apart for every paired move. Measured
                                # (all frames, both meshes): idle loops clear at 0.75 m, but the dance loops' swinging arms
                                # clip up to 1.35 m and sing up to 1.05 m, so up close they groove together (duo_groove)
FPS = 30
AX = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}

bpy.ops.wm.open_mainfile(filepath=JEFF_BLEND)
scn = bpy.context.scene
scn.render.fps = FPS
with bpy.data.libraries.load(PAT_BLEND) as (src, dst):
    dst.objects = ["PatrickRig", "Patrick"]
for o in dst.objects: scn.collection.objects.link(o)
def upd(): bpy.context.view_layer.update()

class Char:
    def __init__(s, tag, rig, mesh, x, hand_pt, hand_off, arm_r, extra=()):
        s.tag, s.rig, s.mesh = tag, rig, mesh
        s.meshes = [mesh, *extra]          # every skinned mesh of the body (Jeff's stain is its own mesh, W253)
        rig.location = (x, 0, 0)
        # v46: face bones (jaw, tongue, eyes, lids, shades) are driven by the game, never keyed: a key at rest would make the
        # AnimationPlayer reset them every frame
        FACE_BONES = ("jaw", "tongue.", "tongue_", "eye.", "lidU.", "lidL.", "shades")      # v49: Patrick's tongue is tongue_N
        s.bones = [b.name for b in rig.data.bones if not b.name.startswith(FACE_BONES)]
        s.hand_pt, s.hand_off, s.arm_r = hand_pt, hand_off, arm_r
        s.poly_bone = []                     # each polygon's main bone: overlaps are reported by body part
        for m in s.meshes:
            names = {g.index: g.name for g in m.vertex_groups}
            for p in m.data.polygons:
                w = Counter()
                for vi in p.vertices:
                    for g in m.data.vertices[vi].groups:
                        if names.get(g.group) in s.bones: w[names[g.group]] += g.weight
                b = w.most_common(1)[0][0] if w else "?"
                s.poly_bone.append("hips" if b.startswith("butt.") else b)     # v49: Jeff's cheeks count as his hips
        s.acts = {}
    def reset(s):
        for b in s.rig.pose.bones:
            b.rotation_mode = "QUATERNION"; b.rotation_quaternion = Quaternion(); b.location = Vector()
    def turn(s, bone, axis, deg):
        pb = s.rig.pose.bones[bone]
        if axis.startswith("t"):                      # v49: ("tx", m) slides the bone along the rig's X (mirror flips it)
            pb.location = pb.location + s.rig.data.bones[bone].matrix_local.to_3x3().inverted() @ (AX[axis[1].upper()] * deg)
            return
        local = s.rig.data.bones[bone].matrix_local.to_3x3().inverted() @ AX[axis]
        pb.rotation_quaternion = Quaternion(local, math.radians(deg)) @ pb.rotation_quaternion
    def apply(s, pose, update=True):
        s.reset()
        for b, rots in pose.items():
            if b.startswith("_"): continue
            for a, d in rots: s.turn(b, a, d)
        dx, dz, db = pose.get("_root", (0, 0, 0))
        s.rig.pose.bones["Root"].location = Vector((dx, dz, -db))   # Root's local axes: X = world X, Y = up, Z = forward
        for b, q in pose.get("_q", {}).items():                     # planted legs (grounded): set outright, last
            if not b.startswith("_"): s.rig.pose.bones[b].rotation_quaternion = q
        if update: upd()
    def posed(s, bone, p_rest):
        """where a rest-pose point (rig space) carried by `bone` is now, in world space"""
        return s.rig.matrix_world @ s.rig.pose.bones[bone].matrix @ s.rig.data.bones[bone].matrix_local.inverted() @ Vector(p_rest)
    def mesh_world(s):
        dg = bpy.context.evaluated_depsgraph_get(); vs = []; ps = []
        for m in s.meshes:                   # polygons in the order poly_bone lists them
            ev = m.evaluated_get(dg); me = ev.to_mesh(); off = len(vs)
            mw = m.matrix_world
            vs += [mw @ v.co for v in me.vertices]; ps += [tuple(i + off for i in p.vertices) for p in me.polygons]
            ev.to_mesh_clear()
        return vs, ps
    def bvh(s, keep=None):
        """BVH of the posed mesh in world space; keep(bone) picks polygons by their main bone. Returns (tree, index map)"""
        vs, ps = s.mesh_world()
        idx = [i for i in range(len(ps)) if keep is None or keep(s.poly_bone[i])]
        return BVHTree.FromPolygons(vs, [ps[i] for i in idx]), idx
    def lowest(s):
        return min(v.z for v in s.mesh_world()[0])

jb = bpy.data.objects["JeffRig"].data.bones
pbn = bpy.data.objects["PatrickRig"].data.bones
J = Char("J", bpy.data.objects["JeffRig"], bpy.data.objects["Jeff"], -GAP / 2,
         {"L": (0.68, -0.035, 0.93), "R": (-0.68, -0.035, 0.93)}, 0.032, 0.06,          # middle of the mitten
         extra=[bpy.data.objects["Jeff_stain"], bpy.data.objects["Jeff_face"]])
P = Char("P", bpy.data.objects["PatrickRig"], bpy.data.objects["Patrick"], GAP / 2,
         {s: tuple(pbn["hand." + s].head_local.lerp(pbn["hand." + s].tail_local, 0.60)) for s in "LR"}, 0.024, 0.07)
                                                    # middle of the palm (Wren v38: hands with fingers, was the arm's tip)
print("DUET Jeff %d polys, Patrick %d polys" % (len(J.poly_bone), len(P.poly_bone)))
def rest_lowest(C):
    C.rig.animation_data_create(); C.rig.animation_data.action = None
    C.reset(); upd()
    return C.lowest()
for C in (J, P):                # the floor height of each rest sole, then its leg rig for plant.py
    C.legs = plant.Legs(C.rig, rest_lowest(C), C.meshes)

# Wren v41: a grounded pose carries its planted legs as "_q" ({bone: basis quaternion}, "_drop": how far planting
# lowered Root). They hold only for that exact pose: anything that changes what the legs hang from (Root, hips, the
# legs, or a mirror or blend of the whole pose) gets the FK pose back first (unplant) and is grounded again
LEG_KEYS = ("Root", "hips", "thigh.", "shin.", "foot.", "toe.")
def unplant(p):
    """p as FK posed it: without "_q", Root back up by the plant's drop"""
    if "_q" not in p: return p
    out = {k: v for k, v in p.items() if k != "_q"}
    if "_root" in out or p["_q"].get("_drop"):
        dx, dz, db = out.get("_root", (0, 0, 0)); out["_root"] = (dx, dz + p["_q"].get("_drop", 0.0), db)
    return out
def merge(*ps):
    out = {}
    for p in ps:
        if "_q" in out and "_q" not in p and any(k.startswith(LEG_KEYS) for k in p): out = unplant(out)
        out.update(p)
    return out
def mirror(pose):
    out = {}
    for b, v in unplant(pose).items():
        if b == "_root": out[b] = (-v[0], v[1], v[2]); continue
        nb = b[:-1] + ("R" if b.endswith(".L") else "L") if b.endswith((".L", ".R")) else b
        out[nb] = [(a, d if a == "X" else -d) for a, d in v]
    return out
def blend(p, k):
    return {b: ((v[0] * k, v[1] * k, v[2] * k) if b == "_root" else [(a, d * k) for a, d in v]) for b, v in unplant(p).items()}
def add(p, extra):
    """p with extra rotations appended (not replaced) per bone; _root offsets add. Planted legs stay when extra leaves
    what they hang from alone (a hand, the head, the tail: those poses are not grounded again)"""
    if any(k.startswith(LEG_KEYS) for k in extra): p = unplant(p)
    out = {b: (list(v) if b != "_q" else v) if b != "_root" else v for b, v in p.items()}
    for b, v in extra.items():
        if b == "_root":
            r = out.get("_root", (0, 0, 0)); out["_root"] = (r[0] + v[0], r[1] + v[1], r[2] + v[2])
        else: out[b] = out.get(b, []) + list(v)
    return out

def grounded(C, pose, lift=0.0):
    """pose with Root's height set so the posed mesh's lowest point is on the floor (plus lift), then its feet planted
    (plant.py: soles on the floor where FK has them, Root down so the knees bend instead of a foot floating): touches
    are solved on the pose as it will play, after the ground pass"""
    pose = {k: v for k, v in pose.items() if k != "_q"}
    C.apply(pose)
    z = C.lowest()
    dx, dz, db = pose.get("_root", (0, 0, 0))
    q = dict(pose); q["_root"] = (dx, dz - z + lift, db)
    C.apply(q)
    legs, drop = plant.plant_pose(C.legs)
    if legs:
        legs["_drop"] = drop
        q["_q"] = legs; q["_root"] = (dx, dz - z + lift - drop, db)
        C.apply(q)
        z2 = C.lowest() - lift                  # the planted pose's own lowest point (a sole sample can miss a vertex
        if abs(z2) > 0.0005:                    # by a few mm): ground it again, as ground_action will
            legs["_drop"] = drop + z2; q["_root"] = (dx, dz - z + lift - drop - z2, db)
            C.apply(q)
    return q

def touch(T, bone, p_rest, d, off):
    """a ray along world direction d toward a point carried by T's bone first meets T's posed mesh: returns the hand
    target (that point pushed off the surface along its normal by off) and the surface point"""
    tree, _ = T.bvh()
    c = T.posed(bone, p_rest); d = Vector(d).normalized()
    loc, n, _, _ = tree.ray_cast(c - d * 0.9, d, 1.8)
    if loc is None:                          # the point is outside the body: take the nearest surface instead
        loc, n, _, _ = tree.find_nearest(c)
        print("   touch ray missed %s %s at %s: nearest surface %s" % (T.tag, bone, tuple(round(x, 3) for x in c), tuple(round(x, 3) for x in loc)))
    if n.dot(d) > 0: n = -n
    if T is J and bone == "hips": off += J_TIGHT     # Wren v38: Jeff's shorts are skin-tight now (about 2.5 cm in at the
    return loc + n * off, loc                        # crotch); a hand on them keeps clear so the arm stays out of his body

def with_curl(pose, side, deg=26):
    """Curl the 15 finger bones of one hand toward its palm (the v42 rig has real fingers;
    without this the grips poke straight through the partner). Fingers hang -Z with the palm
    normal on +-X, so the hinge is world Y: +Y for L, -Y for R."""
    s = 1 if side == "L" else -1
    d = dict(pose)
    for f in ("index", "middle", "ring", "pinky"):
        d["%s_1.%s" % (f, side)] = [("Y", s * deg * 0.5)]
        d["%s_2.%s" % (f, side)] = [("Y", s * deg)]
        d["%s_3.%s" % (f, side)] = [("Y", s * deg * 1.2)]
    d["thumb_1.%s" % side] = [("Y", s * deg * 0.4)]
    d["thumb_2.%s" % side] = [("Y", s * deg * 0.8)]
    d["thumb_3.%s" % side] = [("Y", s * deg * 0.9)]
    return d
def solve_arm(C, base, side, target, avoid=(), near=None, out=None, front=None, back=None, elbow_z=None, wide=False, grid=None):
    """grid search the upper arm (Y, X) and forearm (Y, X) of C so its hand point lands on world point `target`
    (a Vector, or a function of nothing called after the base pose is set: for touches on the character's own body),
    keeping the arm out of the BVH trees in `avoid`. Y is mirrored for the right arm, so + raises either arm out to the
    side. out / front: the elbow at least `out` m out to the side and not more than `front` m ahead, in the chest's frame.
    near: an earlier solution to stay within 30 deg of. Returns (pose, solution, miss)."""
    sy = -1 if side == "L" else 1
    ua, fa = "upperarm." + side, "forearm." + side
    base = {k: v for k, v in base.items() if k not in (ua, fa)}     # the search sets these two outright
    C.apply(base)
    tgt = Vector(target() if callable(target) else target)
    pb = C.rig.pose.bones
    q_u0, q_f0 = pb[ua].rotation_quaternion.copy(), pb[fa].rotation_quaternion.copy()
    Lu = C.rig.data.bones[ua].matrix_local.to_3x3().inverted(); Lf = C.rig.data.bones[fa].matrix_local.to_3x3().inverted()
    chest_inv = C.rig.data.bones["chest"].matrix_local @ pb["chest"].matrix.inverted()
    mw = C.rig.matrix_world
    hand_pt = Vector(C.hand_pt[side])
    hb = C.rig.data.bones["hand." + side].matrix_local.inverted()
    def q(L, a, deg): return Quaternion(L @ AX[a], math.radians(deg))
    def err(uy, ux, fy, fx):
        pb[ua].rotation_quaternion = q(Lu, "X", ux) @ q(Lu, "Y", uy * sy) @ q_u0
        pb[fa].rotation_quaternion = q(Lf, "X", fx) @ q(Lf, "Y", fy * sy) @ q_f0
        upd()
        e = (mw @ pb["hand." + side].matrix @ hb @ hand_pt - tgt).length
        a0, a1 = mw @ pb[ua].head, mw @ pb[ua].tail
        f1 = mw @ pb[fa].tail
        for tree in avoid:
            for k in (a0.lerp(a1, 0.6), a1, a1.lerp(f1, 0.35), a1.lerp(f1, 0.7)):
                loc, n, _, dist = tree.find_nearest(k, C.arm_r + 0.04)
                if loc is not None:
                    d = dist if (k - loc).dot(n) >= 0 else -dist
                    e += 6 * max(0.0, C.arm_r + 0.015 - d)
        el = chest_inv @ pb[fa].head
        if out is not None: e += 4 * max(0.0, out - el.x * (1 if side == "L" else -1))
        if front is not None: e += 4 * max(0.0, -front - el.y)
        if back is not None: e += 4 * max(0.0, el.y - back)          # elbow not behind his back (+Y is back)
        if elbow_z is not None: e += 4 * max(0.0, a1.z - elbow_z)    # elbow low: the hand comes up from below
        return e
    cands = []
    if near:
        grid = [range(near[i] - 30, near[i] + 31, 10) for i in range(4)]
    elif grid is not None:                     # v49: a caller's own search box (upperarm Y, X, forearm Y, X)
        pass
    else:
        grid = [range(-45, 181, 20), range(-110 if wide else -90, 61 if wide else 41, 20), range(-30, 151, 20), range(-135, 46, 20)]
    for uy in grid[0]:
        for ux in grid[1]:
            for fy in grid[2]:
                for fx in grid[3]:
                    cands.append((err(uy, ux, fy, fx), uy, ux, fy, fx))
    cands.sort()
    def refine(best):
        for step in (10, 5, 2):
            e0, a, b, c, d = best
            for uy in (a - step, a, a + step):
                for ux in (b - step, b, b + step):
                    for fy in (c - step, c, c + step):
                        for fx in (d - step, d, d + step):
                            e = err(uy, ux, fy, fx)
                            if e < best[0]: best = (e, uy, ux, fy, fx)
        return best
    best = refine(cands[0])
    # Wren v41: planted legs shift the bodies a few cm (Root comes down so the knees bend), and the coarse grid's best
    # cell then sometimes refines into a poorer pocket (misses up 3-6 cm): when the result is poor, refine the next
    # best grid cells too (at least 30 deg from the first) and keep the best
    if best[0] > 0.015:
        far = [c for c in cands[1:60] if max(abs(c[i] - cands[0][i]) for i in range(1, 5)) >= 30][:3]
        for c in far:
            b2 = refine(c)
            if b2[0] < best[0] - 1e-4: best = b2
    e, uy, ux, fy, fx = best
    pose = merge(base, {ua: [("Y", uy * sy), ("X", ux)], fa: [("Y", fy * sy), ("X", fx)]})
    C.apply(pose)
    miss = (C.posed("hand." + side, C.hand_pt[side]) - tgt).length
    print("REACH %s hand.%s miss %.3f m (cost %.3f) upperarm Y %d X %d forearm Y %d X %d" % (C.tag, side, miss, e, uy * sy, ux, fy * sy, fx))
    return pose, best[1:], miss

def pull_in(C, pose, sol, side, dest, avoid, steps=2):
    """the hand drawn straight from where `pose` has it to world point dest (in `steps` solved poses, each near the last),
    the rest of the body held: letting go of a touch without the arm unbending through the partner"""
    C.apply(pose)
    h0 = C.posed("hand." + side, C.hand_pt[side])
    out = []
    for i in range(1, steps + 1):
        tgt = h0.lerp(Vector(dest), i / steps)
        p, sol, _ = solve_arm(C, pose, side, tgt, avoid, near=sol)
        out.append(p)
    pull_in.sol = sol
    return out

def body(side=None):
    """polygon filter: everything but the arms (or but one arm)"""
    arms = ("upperarm.", "forearm.", "hand.", "shoulder.", "index_", "middle_", "ring_", "pinky_", "thumb_")
    return lambda b: not (b.startswith(arms) and (side is None or b.endswith(side)))

def avoid_of(*items):
    """BVH trees in the current pose: (character, side) = its body without that arm (the arm being solved);
    (character, None) = all of it (the partner, arms included: arms must not pass through arms either)"""
    return [C.bvh(body(sd) if sd else None)[0] for C, sd in items]
def knee_touch(C, side, off, z=0.7):
    """front of C's own thigh (z 0.7) or knee (z 0.54), for hands-on-knees poses"""
    return touch(C, "thigh." + side if z > (0.6 if C is J else pz(0.6)) else "shin." + side, (0.12 if side == "L" else -0.12, 0.0, z), (0, 1, -0.35), off)[0]

# ---------------------------------------------------------------- actions
MOVES = {}                                    # name -> {"len": s, "hit": [s], "who": "J"/"P"/"JP"}
J_LOOPS = {"duo_groove", "wilt"}             # the duet loops (boss.gd LOOPS), both characters
def jh(*v):
    """a point on Jeff's head from before it was scaled 0.86 about his chin (Wren v38, build_jeff.py HEAD_K, HEAD_PIV)"""
    k = 1.0                                   # keep equal to build_jeff.py HEAD_K
    return (v[0] * k, v[1] * k, 1.655 + (v[2] - 1.655) * k)
def pz(z):
    """a height on Patrick's body from the v37 build (one 72% squash below the neck) in the current one (Wren v38,
    build_patrick.py zmap: legs to HIP_F/HIP_Z, torso to TORSO_K; keep the constants equal)"""
    HIP_Z, HIP_F, TORSO_K = 0.9, 0.8, 0.64
    z = z / 0.72
    return z * HIP_F / HIP_Z if z <= HIP_Z else HIP_F + (z - HIP_Z) * TORSO_K
P_HEAD_UP = pz(1.62 * 0.72) - 1.62 * 0.72             # his head sits this much higher than in v37 (it keeps its size)
def pat_pt(bone, x, y, z):
    """a v37 rest point on Patrick carried by bone, in the current build"""
    return (x, y, z + P_HEAD_UP if bone == "head" else pz(z))
J_TIGHT = 0.015                               # extra clearance for a hand on Jeff's hips (see touch)
# the cheek bones that slide (used by key_action, so defined above it)
SLIDE_BONES = ("butt.L", "butt.R")

def key_action(C, name, keys):
    rig = C.rig; rig.animation_data_create()
    full = C.tag + "__" + name
    if full in bpy.data.actions: bpy.data.actions.remove(bpy.data.actions[full])
    act = bpy.data.actions.new(full); act.use_fake_user = True
    rig.animation_data.action = act
    prev = {}
    for f, pose in keys:
        C.apply(pose)
        for b in C.bones:
            pb = rig.pose.bones[b]
            if b in prev and pb.rotation_quaternion.dot(prev[b]) < 0:      # v52: same rotation, the nearer sign (a backflip turns 360)
                pb.rotation_quaternion = -pb.rotation_quaternion
            prev[b] = pb.rotation_quaternion.copy()
            pb.keyframe_insert("rotation_quaternion", frame=f)
        rig.pose.bones["Root"].keyframe_insert("location", frame=f)
        for b in SLIDE_BONES:                     # v49: bones that slide (the cheeks) keep a location track too
            if b in rig.pose.bones: rig.pose.bones[b].keyframe_insert("location", frame=f)
    act.use_frame_range = True; act.frame_start = keys[0][0]; act.frame_end = keys[-1][0]
    if name in J_LOOPS:                           # Wren v38: cyclic handles, no stop at the loop seam (build_jeff smooth_action)
        act.use_cyclic = True
        for fc in act.layers[0].strips[0].channelbag(act.slots[0]).fcurves:
            fc.modifiers.new("CYCLES"); fc.update()
    C.acts[name] = act
    return act
def ground_action(C, act, lift=None):
    """bake Root's height per frame so the skinned mesh's lowest point touches the floor (plus lift(frame))"""
    C.rig.animation_data.action = act
    s, e = map(int, act.frame_range)
    fix = {}
    for f in range(s, e + 1):
        scn.frame_set(f)
        fix[f] = C.rig.pose.bones["Root"].location.y - C.lowest() + (lift(f) if lift else 0.0)
    cb = act.layers[0].strips[0].channelbag(act.slots[0])
    fc = next(c for c in cb.fcurves if c.data_path == 'pose.bones["Root"].location' and c.array_index == 1)
    for f, v in fix.items(): fc.keyframe_points.insert(f, v, options={"FAST"})
    fc.update()
def air_arc(C, act, f0, f1, peak):
    """v52: frames f0..f1 are airborne (a flip turns about the hips, so "lowest point on the floor" would pin the head to the
    floor when he is upside down): Root rides a parabola of height `peak` over the standing height at f0 instead"""
    cb = act.layers[0].strips[0].channelbag(act.slots[0])
    fc = next(c for c in cb.fcurves if c.data_path == 'pose.bones["Root"].location' and c.array_index == 1)
    base = fc.evaluate(f0)
    for f in range(f0, f1 + 1):
        u = (f - f0) / float(f1 - f0)
        fc.keyframe_points.insert(f, base + peak * 4.0 * u * (1.0 - u), options={"FAST"})
    fc.update()
def finish(C):
    C.rig.animation_data.action = None; C.reset(); upd()
# Wren v41: planting per action (plant.py plant_action), after the ground pass: in-between frames keep their feet on
# their anchors (keys interpolate the legs, so a planted foot would drift), feet step when FK moves them on, and
# duo_groove bends the knees on every beat. Paired moves start and end with the feet where duo_groove has them
# duo_groove: a little extra down on each beat (small: the loop keys its own bounce); the feet stay where groove A
# (frame 0) has them, so frame 0 is the grounded GJ / GP every touch of every paired move was solved on (but for the
# beat's dip, which the paired moves share at their ends: edge_dip), and the moves cut in on it
GROOVE_DIP = 0.01
PLANT_OPTS = {"duo_groove": {"dip": (GROOVE_DIP, 12.5, 0), "hold": True}}
GROOVE_PIN, PAIR_NAMES = {}, set()
def plant_act(C, name, act):
    opts = dict(PLANT_OPTS.get(name, {}))
    if name != "duo_groove" and C.tag in GROOVE_PIN: opts["pin"] = GROOVE_PIN[C.tag]
    if C.tag + name in PAIR_NAMES: opts["edge_dip"] = GROOVE_DIP
    st = plant.plant_action(C.rig, act, C.legs, scn, C.meshes, opts, name=C.tag + "__" + name)
    if name == "duo_groove": GROOVE_PIN[C.tag] = {x: Vector(v) for x, v in st["t0"].items() if v is not None}
    return st

def solo(C, name, keys, hits=(), lift=None):
    act = key_action(C, name, keys)
    ground_action(C, act, lift)
    plant_act(C, name, act)
    finish(C)
    MOVES[name] = {"who": C.tag, "len": round(keys[-1][0] / FPS, 3), "hit": [round(h / FPS, 3) for h in hits]}
    print("ACTION %s %-12s frames 0-%d" % (C.tag, name, keys[-1][0]))

# ---- speedA: contact-check cache. The overlap check is a pure function of the two finished actions (keys, handles,
# modifiers), the rigs' placement, the `allow` list, the frame set and the character/mesh code + .blend inputs, so it is
# keyed on exactly those. (Per-move caching of the arm solves / fcurves is not safe: moves share GJ/GP, groove pins and
# helper state, so a move's keys can't be restored without re-running everything before it.)
import hashlib
def _file_sig(path):
    st = os.stat(path); return "%s|%d|%d" % (os.path.basename(path), int(st.st_mtime), st.st_size)
def _char_src_hash():
    src = open(os.path.abspath(__file__)).read()
    a, b = src.index("class Char:"), src.index('jb = bpy.data.objects["JeffRig"]')
    return hashlib.sha256(src[a:b].encode()).hexdigest()
def _act_sig(h, act):
    h.update(repr((act.name, act.use_cyclic, tuple(act.frame_range))).encode())
    for fc in act.layers[0].strips[0].channelbag(act.slots[0]).fcurves:
        h.update(repr((fc.data_path, fc.array_index, [m.type for m in fc.modifiers])).encode())
        h.update(repr([(tuple(k.co), tuple(k.handle_left), tuple(k.handle_right), k.interpolation) for k in fc.keyframe_points]).encode())
def _check_key(aj, ap, allow, frames):
    h = hashlib.sha256()
    h.update(repr((_file_sig(JEFF_BLEND), _file_sig(PAT_BLEND), _char_src_hash(), tuple(allow), tuple(frames),
                   tuple(J.rig.location), tuple(P.rig.location), tuple(J.rig.rotation_euler), tuple(P.rig.rotation_euler))).encode())
    _act_sig(h, aj); _act_sig(h, ap)
    return h.hexdigest()

def pair(name, jkeys, pkeys, hits=(), allow=(), jlift=None, plift=None, jair=None):
    """both rigs' actions of one paired move (same length), grounded, then checked frame by frame for overlap"""
    if name != "duo_groove": PAIR_NAMES.update({"J" + name, "P" + name})
    aj = key_action(J, name, jkeys); ap = key_action(P, name, pkeys)
    ground_action(J, aj, jlift); ground_action(P, ap, plift)
    if jair: air_arc(J, aj, *jair)
    plant_act(J, name, aj); plant_act(P, name, ap)                   # before the overlap check: it sees the final legs
    for C, a in ((J, aj), (P, ap)):
        C.rig.animation_data.action = a; C.rig.animation_data.action_slot = a.slots[0]
    end = max(jkeys[-1][0], pkeys[-1][0])
    worst = []
    frames = range(0, end + 1)
    if FAST_CHECK:                                # opt-in dev speed-up: every 2nd frame, but hit frames and first/last 8 always
        keep = {int(h) for h in hits}
        frames = [f for f in frames if f % 2 == 0 or f < 8 or f > end - 8 or f in keep]
    ckey = cpath = None
    if CACHE_DIR:
        ckey = _check_key(aj, ap, allow, frames); cpath = os.path.join(CACHE_DIR, "check_%s_%s.json" % (name, ckey[:24]))
        if os.path.exists(cpath):
            worst = [(f, n, {tuple(k.split("\t")): v for k, v in parts.items()}) for f, n, parts in json.load(open(cpath))]
            frames = (); scn.frame_set(end)      # same scene frame as after a real check
            print("   (contact check cached: %s)" % os.path.basename(cpath))
    for f in frames:
        scn.frame_set(f)
        tj, ij = J.bvh(); tp, ip = P.bvh()
        c = Counter()
        for a, b in tj.overlap(tp):
            pa, pq = J.poly_bone[ij[a]], P.poly_bone[ip[b]]
            if any(pa.startswith(x) and pq.startswith(y) for x, y in allow): continue
            c[(pa, pq)] += 1
        if c: worst.append((f, sum(c.values()), dict(c.most_common(4))))
    if cpath and frames != ():
        os.makedirs(CACHE_DIR, exist_ok=True)
        json.dump([(f, n, {"\t".join(k): v for k, v in parts.items()}) for f, n, parts in worst], open(cpath, "w"))
    finish(J); finish(P)
    MOVES[name] = {"who": "JP", "len": round(end / FPS, 3), "hit": [round(h / FPS, 3) for h in hits]}
    print("ACTION JP %-12s frames 0-%d  clipping frames %d" % (name, end, len(worst)))
    for f, n, parts in worst: print("   CLIP f%-3d %3d tris %s" % (f, n, parts))
    CLIPS[name] = worst

CLIPS = {}
def want(name): return not ONLY or name in ONLY

# rest poses with every bone that any key moves, so the interpolation starts and ends at rest
J0 = {"cape.0": [], "cape.1": [], "cape.2": []}
P0 = {"tail": [], "tail_tip": []}
J_HIP_L = {"upperarm.L": [("Y", -10), ("X", -15)], "forearm.L": [("Y", 75)]}     # left fist on the hip (build_jeff.py)
J_HIP_R = mirror(J_HIP_L)
J_SIDE_L = {"upperarm.L": [("Y", 25), ("X", 25)], "forearm.L": [("Y", 5), ("X", 10)]}     # Jeff's near arm down at his side
P_HIP_R = {"upperarm.R": [("Y", -22), ("X", 10)], "forearm.R": [("Y", -14)]}      # Patrick's stub arms down and a little out, hands by his hips
P_HIP_L = {"upperarm.L": [("Y", 22), ("X", 10)], "forearm.L": [("Y", 14)]}

# ================================================================ duo_groove: the chorus loop up close (4 beats, 50 frames)
# Arm in arm: Jeff's left arm round Patrick's back, Patrick's right arm round Jeff's waist with the hand on his
# hip; Jeff's free hand on his hip, Patrick's free arm up and waving. Every paired move starts and ends on groove A, so the
# game can cut between them without a jump.
# Choreo v1 (2026-12-13): the sway is now a weight transfer through the legs, down on every beat, up on the "&".
#   k = +1 (beats 1, 3) toward each other: each puts his weight on the leg nearer the other (Jeff's left, Patrick's
#          right; soft knee, hips DOWN), that hip pops out toward the partner and the outside knee pops forward and in,
#          heel up and toe on the floor; the pelvis turns toward the popped knee and the spine turns back, so the chests
#          (and the hold) stay where they were
#   k =  0 (every "&") passing: both feet flat, knees nearly straight, hips UP and centred over the stance
#   k = -1 (beats 2, 4) apart: the mirror image on the legs
# Leg angles were solved against each rig (Root turned 14 / -12 deg as here) so planted feet stay on their rest spots
# (Patrick's stance moves with his -5 cm _root offset). Patrick's hip tilt changed sign (was -8k: his far hip rose as he
# swayed toward Jeff, now +6k with the spine -9k back, so his chest tilts -3k, about as before).
J_GROOVE = {
     1: {"hips": [("Y", -7), ("Z", 5)], "spine": [("Y", 4), ("Z", -5)], "thigh.L": [("Z", -5), ("X", -12), ("Y", 11)],
        "shin.L": [("X", 26)], "foot.L": [("X", -14), ("Z", 1)], "thigh.R": [("Z", 5), ("X", -31), ("Y", 8)],
        "shin.R": [("X", 59)], "foot.R": [("X", -5), ("Z", -3)], "_root": (0.04, -0.036, 0)},   # toward
     0: {"hips": [], "spine": [], "thigh.L": [("X", -7)], "shin.L": [("X", 14)], "foot.L": [("X", -7)],
        "thigh.R": [("X", -7)], "shin.R": [("X", 14)], "foot.R": [("X", -7)], "_root": (0, -0.006, 0)},   # passing, up
    -1: {"hips": [("Y", 7), ("Z", -5)], "spine": [("Y", -4), ("Z", 5)], "thigh.L": [("Z", -5), ("X", -33), ("Y", -8)],
        "shin.L": [("X", 58)], "foot.L": [("X", -3), ("Z", 3)], "thigh.R": [("Z", 5), ("X", -14), ("Y", -11)],
        "shin.R": [("X", 26)], "foot.R": [("X", -12), ("Z", -1)], "_root": (-0.04, -0.036, 0)},   # apart
}
P_GROOVE = {
     1: {"hips": [("Y", 6), ("Z", -5)], "spine": [("Y", -9), ("Z", 5)], "thigh.L": [("Z", -6), ("X", -30), ("Y", -8)],
        "shin.L": [("X", 57)], "foot.L": [("X", -7), ("Z", 2)], "thigh.R": [("Z", 5), ("X", -13), ("Y", -11)],
        "shin.R": [("X", 30)], "foot.R": [("X", -15), ("Z", -2)], "_root": (-0.09, -0.043, 0)},   # toward
     0: {"hips": [], "spine": [], "thigh.L": [("X", -6)], "shin.L": [("X", 12)], "foot.L": [("X", -7)],
        "thigh.R": [("X", -6)], "shin.R": [("X", 12)], "foot.R": [("X", -7)], "_root": (-0.05, -0.008, 0)},   # passing, up
    -1: {"hips": [("Y", -6), ("Z", 5)], "spine": [("Y", 9), ("Z", -5)], "thigh.L": [("Z", -5), ("X", -15), ("Y", 11)],
        "shin.L": [("X", 30)], "foot.L": [("X", -14), ("Z", 2)], "thigh.R": [("Z", 6), ("X", -31), ("Y", 8)],
        "shin.R": [("X", 56)], "foot.R": [("X", -5), ("Z", -2)], "_root": (-0.01, -0.043, 0)},   # apart
}
def groove(k, near=(None, None)):
    """groove pose for sway k (+1 toward each other, 0 passing, -1 apart): (Jeff pose, Patrick pose), touches solved.
    near: (Jeff's, Patrick's) arm solutions to stay within 30 deg of (B and the passing pose keep A's arm shapes)"""
    jb_ = grounded(J, merge(J_HIP_R, {"Root": [("Z", 14)], "chest": [("Y", 3 * k)],
                                     "head": [("Y", -6 * k), ("Z", 12)], "neck": [("Z", 6)],
                                     "cape.0": [("Y", -4 * k)], "cape.1": [("Z", 6 * k)]}, J_GROOVE[k]))
    pb_ = grounded(P, merge({"Root": [("Z", -12)], "head": [("Y", 12 + 6 * k), ("Z", -14)],
                             "upperarm.L": [("Y", -135 - 10 * k), ("X", -10)], "forearm.L": [("Y", -30 + 25 * k)],
                             "tail": [("Z", 20 * k)], "tail_tip": [("Z", 15 * k)]}, P_GROOVE[k]))
    # v52 (user: "I don't like the move where Patrick has his arm on Jeff's waist. It's bent in a weird way and it just
    # doesn't really add much. Change all instances"): the arm-in-arm hold is gone. The base stance (every paired move
    # starts and ends on it) is side by side, no contact, fists on hips; the chorus loop's own arm choreography is keyed
    # on top of it (duo_groove below)
    jb_ = merge(jb_, J_SIDE_L)
    pb_ = merge(pb_, P_HIP_L, P_HIP_R)
    return jb_, pb_, None, None, None, None
# the groove hold is the anchor for every paired clip; skip solving it on solo-only --only builds so dance loops iterate fast
if not ONLY or "duo_groove" in ONLY or any(n.startswith("duo_") for n in ONLY):
    GJ, GP, GJ_SOL, GP_SOL, GJ_TGT, GP_TGT = groove(1)
    GJ_B, GP_B = groove(-1)[:2]
    GJ_M, GP_M = groove(0)[:2]
    J.apply(GJ); P.apply(GP)
    def no_arm(p, side): return {k: v for k, v in p.items() if not (k.startswith(("upperarm.", "forearm.")) and k.endswith(side))}
    # the ways in and out of the stance (v52: its hands are on the hips now): Patrick's near hand rises from his hip to
    # his chest in two steps, and Jeff's near arm opens from his hip to his side through GJ_OUT
    P_DOWN = grounded(P, merge(no_arm(GP, "R"), {"upperarm.R": [("Y", -14), ("X", 12)], "forearm.R": [("Y", -8)]}))
    # v52: Patrick's near arm only goes from his hip to his side on the way in (lifting the hand to his chest swept the
    # elbow through Jeff's spine and hips in every paired move); GP_PULL and P_LIFT keep their names and now mean "at his side"
    GP_PULL = [P_DOWN, P_DOWN]
    J.apply(GJ)
    GJ_OUT = merge(no_arm(GJ, "L"), J_SIDE_L)                      # v52: his near arm is at his side already (the swing out hit Patrick's arm)
    GJ_SIDE = merge(no_arm(GJ, "L"), {"upperarm.L": [("Y", 25), ("X", 25)], "forearm.L": [("Y", 5), ("X", 10)]})
    P_LIFT = P_DOWN
    P_ARM_DN = {"upperarm.R": [("Y", -14), ("X", 12)], "forearm.R": [("Y", -8)]}   # Patrick's near arm at his side
    # Patrick's near arm down at his side and a little back, still in the hold's stance: where it waits while Jeff's arm
    # swings past (a hand held at his chest leaves the elbow out in Jeff's way)
if want("duo_groove"):
    # v52 chorus dance, no contact (user: "have subagents help you make a better sequence"; research: disco point, the
    # cross-over point, the Y / T answer, hands on hips; Patrick's arms are stubs: arms up or out only, never across
    # the chest). Four counts on the weight shifts (frames 0, 13, 25, 38); each hit is reached on the "&" before it:
    #   1 (0)  Jeff's far fist on his hip, the near arm down; Patrick's arms down and out; knees pop toward each other        (the stance every paired move starts from)
    #      (v52: Jeff's near fist on his hip put his elbow into Patrick's star points)
    #   2 (13) the OUT arm up and out, a disco point; the IN fist stays on the hip
    #   3 (25) the cross-over: Jeff's IN arm up toward the other; Patrick's OUT arm straight out
    #   4 (38) the answer: Jeff a Y (both arms up), Patrick one arm straight up, the same beat
    def jsolve(p, side, tgt):
        q, _, miss = solve_arm(J, p, side, lambda: J.posed("chest", tgt), avoid_of((J, side)))
        return q
    def jcount(k, n):
        p = groove(k)[0]
        if n == 2: p = jsolve(p, "R", (-0.62, -0.06, 1.95))
        if n == 3: p = jsolve(merge(p, J_HIP_R), "L", (0.30, -0.06, 2.15))
        if n == 4: p = jsolve(jsolve(p, "L", (0.30, -0.06, 2.12)), "R", (-0.50, -0.06, 2.05))
        return p
    P_UP_L = {"upperarm.L": [("Y", -135), ("X", -10)], "forearm.L": [("Y", -30)]}
    P_UPV_L = {"upperarm.L": [("Y", -175), ("X", -10)], "forearm.L": [("Y", 0)]}
    P_OUT_L = {"upperarm.L": [("Y", -85)], "forearm.L": [("Y", 0)]}
    def pcount(k, n):                      # his IN arm (R) stays down: raised, it swept through Jeff's chest and shoulder
        p = groove(k)[1]
        if n == 2: p = merge(p, P_UP_L)
        if n == 3: p = merge(p, P_OUT_L)
        if n == 4: p = merge(p, P_UPV_L)
        return p
    J2, J3, J4 = jcount(-1, 2), jcount(1, 3), jcount(-1, 4)
    JM2, JM3, JM4 = jcount(0, 2), jcount(0, 3), jcount(0, 4)
    P2, P3, P4 = pcount(-1, 2), pcount(1, 3), pcount(-1, 4)
    PM2, PM3, PM4 = pcount(0, 2), pcount(0, 3), pcount(0, 4)
    # v54 (user: "now they just awkwardly stand next to each other"): style on top of the counts, all upper body (the feet
    # stay on the groove's plant): the chest rolls, heads answer each other, shoulders pop, the tails wag, and the count-4
    # answer leans back with the chest out. Nothing here reaches toward the other, so no new contact
    def sty(p, who, **ex): return add(p, ex)
    # v54b (user: "new choreography, not reused"): the routine is a dance-off in the Hot Honey Rag / comic-duo mould (one-ups
    # and answers, no touching). Count 2 Jeff doffs the hat with a flourish (hat_tip's verified arm: straight up beside the
    # brim, never in the mesh) and Patrick answers with his star-arm up; count 3 Jeff's far arm sweeps out wide in a
    # "ta-da" while both give each other the side-eye (heads turned across the gap); count 4 the unison finish
    HAT_R = {"upperarm.R": [("Y", 133), ("X", -14)], "forearm.R": [("Y", 6)], "hand.R": [("Y", 16)]}
    J2, JM2 = [add(merge(x, HAT_R), {"neck": [("X", 8)], "head": [("X", 8), ("Z", 10)], "hat": [("X", 16)], "chest": [("Z", 6)]}) for x in (J2, JM2)]
    SWEEP_R = {"upperarm.R": [("Y", 95), ("X", -8)], "forearm.R": [("Y", 4)], "hand.R": [("Y", 10)]}
    J3, JM3 = [add(merge(x, SWEEP_R), {"chest": [("Y", -14), ("Z", -8)], "head": [("Z", -12), ("Y", -22)], "spine": [("X", 4)]}) for x in (J3, JM3)]
    # v55 (user: "too close, shoulder to shoulder... the hands-up doesn't add anything"; research: 143 bpm, one loop = one bar,
    # accents on 1 and the backbeat): the loop is a "telephone" call and answer that USES the space between them: they
    # step apart to ~1.2 m on count 2 (Jeff's hat-tip call), Patrick answers on 3 (star arm up, tail whip) as Jeff sweeps,
    # and both throw the arms out and open to ~1.3 m on count 4 (the kick-out), then glide back to the stance
    TADA_J = {"upperarm.R": [("Y", 95), ("X", -8)], "forearm.R": [("Y", 4)], "hand.R": [("Y", 10)],
              "upperarm.L": [("Y", -95), ("X", -8)], "forearm.L": [("Y", -4)], "hand.L": [("Y", -10)]}
    TADA_P = {"upperarm.L": [("Y", -85)], "forearm.L": [("Y", 0)], "upperarm.R": [("Y", 85)], "forearm.R": [("Y", 0)]}
    J4, JM4 = [add(merge(x, TADA_J), {"chest": [("X", -8), ("Z", 5)], "head": [("X", -10), ("Z", 10)], "neck": [("X", -5)]}) for x in (J4, JM4)]
    P4, PM4 = [add(merge(x, TADA_P), {"chest": [("X", -8), ("Z", -5)], "head": [("X", -10), ("Z", -10)], "tail": [("X", 25)], "tail_tip": [("X", 20)]}) for x in (P4, PM4)]
    JA = add(JM2, {"chest": [("Z", -10)], "hips": [("Z", 6)]}); PA = add(PM2, {"chest": [("Z", 10)], "hips": [("Z", -6)]})
    JB = add(JM4, {"chest": [("Z", 10)], "hips": [("Z", -6)]}); PB = add(PM4, {"chest": [("Z", -10)], "hips": [("Z", 6)]})
    WJ = lambda p, w: add(p, {"_root": (-w, 0, 0)})      # slide apart, away from the partner (Jeff's -x)
    WP = lambda p, w: add(p, {"_root": (w, 0, 0)})
    pair("duo_groove",
         [(0, GJ), (6, WJ(GJ_M, .12)), (13, WJ(J2, .24)), (19, WJ(JM2, .24)), (22, WJ(JA, .24)), (25, WJ(J3, .20)), (31, WJ(JM3, .24)),
          (38, WJ(J4, .30)), (44, WJ(JM4, .20)), (47, WJ(GJ_M, .06)), (50, GJ)],
         [(0, GP), (6, WP(GP_M, .12)), (13, WP(P2, .24)), (19, WP(PM2, .24)), (22, WP(PA, .24)), (25, WP(P3, .20)), (31, WP(PM3, .24)),
          (38, WP(P4, .30)), (44, WP(merge(PM4, P_ARM_DN), .20)), (47, WP(GP_M, .06)), (50, GP)])

# ================================================================ PAIRED MOVES (Jeff on the left, Patrick on the right)

# ---- duo_spank_pj (E0 "gay", D2 "ass"): Jeff turns side-on, bends over with his hands on his knees and his cape flipped
# up, butt out to Patrick; Patrick steps in, winds up high and spanks his left cheek flat-handed (seen in profile from
# the front); Jeff jolts up, squeals, wiggles; Patrick does it again; then pumps his fist. Contacts on frames 14 and 38.
if want("duo_spank_pj"):
    # v41: bent right over (hips X 22 -> 40, spine 10 -> 18): in game the old half-bend read as a hand at his side. Turning
    # him further to the camera (Root Z -85/-95) cost his right hand its knee (miss 0.15 m), so Root Z stays -68
    J_POP = {"Root": [("Z", -68)], "hips": [("X", 40)], "spine": [("X", 18)], "chest": [("X", -6)], "neck": [("X", -14), ("Z", 12)],
             "head": [("Z", 50), ("X", -6)], "hat": [("X", -6)],
             "thigh.L": [("X", -40)], "thigh.R": [("X", -40)], "shin.L": [("X", 30)], "shin.R": [("X", 30)], "foot.L": [("X", -8)], "foot.R": [("X", -8)],
             "cape.0": [("Y", 110)], "cape.1": [("Y", 25)], "cape.2": [("Y", 15)]}   # flung over to his right: Patrick is behind him now
    J_POP = grounded(J, J_POP)
    J_POP, _, _ = solve_arm(J, J_POP, "L", lambda: knee_touch(J, "L", J.hand_off), out=0.08)
    J_POP, _, _ = solve_arm(J, J_POP, "R", lambda: knee_touch(J, "R", J.hand_off), out=0.08)
    J_JOLT = grounded(J, add(J_POP, {"hips": [("X", -14)], "spine": [("X", -8)], "chest": [("X", -8)], "head": [("X", -14)], "neck": [("X", -6)],
                                     "shin.R": [("X", 45)], "cape.1": [("Y", 10)]}))
    J_WIG_A = grounded(J, add(J_POP, {"hips": [("Y", 10)], "spine": [("Y", -6)], "cape.2": [("Y", 12)]}))
    J_WIG_B = grounded(J, add(J_POP, {"hips": [("Y", -10)], "spine": [("Y", 6)], "cape.2": [("Y", -8)]}))
    J.apply(J_POP)
    tgt, surf = touch(J, "hips", (0.1, 0.1, 0.89), (-1, -0.25, -0.15), P.hand_off + 0.012)      # v41: the cheek facing the camera (v52: +1.2 cm, the thumbs sank in)
    print("   spank_pj target", tuple(round(x, 3) for x in surf))
    P_BASE = grounded(P, {"_root": (-0.14, 0, 0), "Root": [("Z", -40)], "chest": [("Z", -15)], "spine": [("X", 8)], "head": [("Z", -20), ("X", 6)],
                          "thigh.R": [("X", -18)], "shin.R": [("X", 20)], "tail": [("Z", 25)], "tail_tip": [("X", -15)],
                          "upperarm.L": [("Y", -25), ("X", 10)], "forearm.L": [("Y", -50)]})
    P_HIT, sol, _ = solve_arm(P, P_BASE, "R", tgt, avoid_of((J, None), (P, "R")))
    J.apply(J_JOLT)
    tgt2, _ = touch(J, "hips", (0.1, 0.1, 0.84), (-1, -0.25, -0.15), P.hand_off + 0.042)
    # v41 (W279): the follow-through draws the palm straight off the cheek (was solved free: the forearm flipped and the hand
    # flew 12 cm off for a frame, then came back sunk into Jeff)
    P_FOLLOW = pull_in(P, P_HIT, sol, "R", tgt + Vector((0.16, -0.12, 0.06)), avoid_of((J, None), (P, "R")))[-1]   # off and away as Jeff jolts
    # v41 (W279): the wind-up was behind both heads and the downswing dived through Jeff. Now a pre-hit pose just above and
    # in front of the cheek (frame 13) and a wind-up high in front of the body plane, each solved near the next, so the
    # palm comes down on the cheek in the screen plane where the front camera sees it
    J.apply(J_POP)
    P_PRE, pre_sol, _ = solve_arm(P, P_BASE, "R", tgt + Vector((0.18, -0.05, 0.22)), avoid_of((J, None), (P, "R")), near=sol)
    P_WIND = grounded(P, merge(P_BASE, {"chest": [("Z", 12)], "spine": [("X", -8)], "upperarm.R": [("Y", 155), ("X", -10)],
                                        "forearm.R": [("Y", 30)], "tail": [("Z", -10)]}))     # up high (a solved wind-up in front swung through his own spine)
    P_YES = grounded(P, merge({k: v for k, v in P_BASE.items() if not k.endswith(".L")},
                              {"_root": (-0.05, 0, 0), "Root": [("Z", -25)], "chest": [("Z", 6), ("X", -6)], "head": [("Z", -10), ("X", -8)],
                               "upperarm.L": [("Y", -75), ("X", -30)], "forearm.L": [("Y", -100)],       # far fist pumped up
                               "tail": [("Z", -25)], "thigh.L": [("X", -30)], "shin.L": [("X", 60)]}))
    P_YES, _, _ = solve_arm(P, P_YES, "R", lambda: touch(P, "head", pat_pt("head", 0, 0, 1.28), (0, 1, 0.1), P.hand_off + 0.02)[0],
                            avoid_of((J, None)))                                                          # giggling into his hand
    # v48 (the hit audit): a second spank 24 frames after the first. The chorus line "Jeff is gay so gay" fired a second
    # BOOTY SLAP on the second "gay" (0.81 s after the first) while the move had one swing, so nothing touched him then.
    # Jeff wiggles and presents again; Patrick winds up again, holds it (anticipation) and slaps the same cheek
    pair("duo_spank_pj",
         [(0, GJ), (3, GJ_OUT), (6, GJ_SIDE), (8, merge(J_POP, {"upperarm.L": [("Y", 35), ("X", -25)], "forearm.L": [("Y", 5), ("X", -10)]})), (11, J_POP), (14, J_POP), (16, J_JOLT), (20, J_WIG_A), (24, J_WIG_B), (28, J_WIG_A),
          (33, J_POP), (38, J_POP), (40, J_JOLT), (44, J_WIG_A), (48, J_WIG_B), (52, J_WIG_A), (58, J_POP), (62, GJ_SIDE), (64, GJ_OUT), (66, GJ)],
         [(0, GP), (2, GP_PULL[0]), (4, GP_PULL[1]), (7, P_DOWN), (9, P_DOWN), (12, P_WIND), (13, P_PRE), (14, P_HIT), (15, P_HIT), (17, P_FOLLOW),
          (25, P_WIND), (34, P_WIND), (37, P_PRE), (38, P_HIT), (39, P_HIT), (41, P_FOLLOW), (48, P_YES), (54, P_YES), (57, P_DOWN),
          (61, GP_PULL[1]), (63, GP_PULL[0]), (66, GP)],
         hits=[14, 38], allow=[("hips", "hand.R"), ("thigh", "hand.R"), ("hips", "forearm.R")])

# ---- shared ways in and out of the hold (learnt on the spank): Jeff's arm comes off Patrick's back and down to his side;
# Patrick pulls his hand in to his own chest before lifting it, so no arm unbends or swings through the other
def j_in(f=0): return [(f, GJ), (f + 3, GJ_OUT), (f + 6, GJ_SIDE)]
def j_out(e): return [(e - 6, GJ_SIDE), (e - 3, GJ_OUT), (e, GJ)]
def p_in(f=0): return [(f, GP), (f + 2, GP_PULL[0]), (f + 4, GP_PULL[1]), (f + 6, P_LIFT)]
def p_out(e): return [(e - 6, P_LIFT), (e - 4, GP_PULL[1]), (e - 2, GP_PULL[0]), (e, GP)]     # v39: the exact mirror of p_in (was a frame earlier, his arm met Jeff's rounder shoulder at e-4)
def jarm(p): return {k: v for k, v in GJ_SIDE.items() if k.endswith(".L") and k.startswith(("upperarm", "forearm"))} | p

# ---- duo_spank_jp: Patrick turns his back to Jeff, bends over with his hands on his knees and wags his butt and tail;
# Jeff steps in, winds up and spanks his right cheek; Patrick jolts upright, tail shooting up; Jeff bites a finger.
if want("duo_spank_jp"):
    PS_POP = grounded(P, {"Root": [("Z", 62)], "hips": [("X", 22)], "spine": [("X", 16)], "chest": [("X", 4)], "neck": [("X", -18)],
                          "head": [("Z", -55), ("X", -8)], "thigh.L": [("X", -30)], "thigh.R": [("X", -30)], "shin.L": [("X", 34)], "shin.R": [("X", 34)],
                          "tail": [("X", 50), ("Z", -70)], "tail_tip": [("X", 30), ("Z", -20)]})   # tail up and to his far side: his back faces Jeff
    PS_POP, _, _ = solve_arm(P, PS_POP, "L", lambda: knee_touch(P, "L", P.hand_off, z=pz(0.42)))
    PS_POP, _, _ = solve_arm(P, PS_POP, "R", lambda: knee_touch(P, "R", P.hand_off, z=pz(0.42)))
    PS_WAG_A = grounded(P, add(PS_POP, {"hips": [("Y", 10)], "tail_tip": [("Z", 25)]}))
    PS_WAG_B = grounded(P, add(PS_POP, {"hips": [("Y", -10)], "tail_tip": [("Z", -25)]}))
    PS_JOLT = grounded(P, add(PS_POP, {"hips": [("X", -14)], "spine": [("X", -12)], "neck": [("X", -10)], "tail": [("X", 20)], "tail_tip": [("X", 20)]}))
    P.apply(PS_POP)
    JS_BASE = grounded(J, merge(J_HIP_R, {"_root": (0.1, 0, 0), "Root": [("Z", 25)], "spine": [("Y", 10), ("X", 8)], "chest": [("Y", 8)],
                                          "head": [("Z", 20), ("X", 10)], "thigh.L": [("X", -20)], "shin.L": [("X", 30)], "thigh.R": [("X", -10)], "shin.R": [("X", 15)],
                                          "cape.0": [("Y", -6)]}))
    # v41 (W279): aimed at the cheek facing the camera, a little higher (was (1, 0.25, 0) at z 0.58: the palm hid behind his
    # hip and landed low on the back of his thigh)
    tgt, surf = touch(P, "hips", pat_pt("hips", -0.1, 0.1, 0.64), (1, -0.3, -0.1), J.hand_off + 0.06)
    JS_HIT, jsol, _ = solve_arm(J, JS_BASE, "L", tgt, avoid_of((P, None), (J, "L")))
    JS_WIND, _, _ = solve_arm(J, JS_BASE, "L", lambda: J.posed("chest", (0.42, 0.12, 1.62)), avoid_of((P, None), (J, "L")))   # back and out: a sideways swing
    P.apply(PS_JOLT)
    J.apply(JS_BASE)
    JS_FOLLOW = pull_in(J, JS_HIT, jsol, "L", J.posed("hips", (0.3, -0.12, 0.98)), avoid_of((P, None), (J, "L")))
    JS_PROUD = grounded(J, merge(JS_BASE, J_HIP_L, {"head": [("Z", 10), ("X", -8), ("Y", -8)], "chest": [("X", -4)]}))   # fist on his hip, chin up
    pair("duo_spank_jp",
         j_in() + [(10, JS_WIND), (14, JS_HIT), (17, JS_FOLLOW[0]), (20, JS_FOLLOW[1]), (25, JS_PROUD), (30, JS_PROUD)] + j_out(42) + [(44, GJ)],
         p_in() + [(10, PS_POP), (14, PS_POP), (16, PS_JOLT), (21, PS_WAG_A), (25, PS_WAG_B), (29, PS_WAG_A), (33, PS_JOLT)] + p_out(44),
         hits=[14], allow=[("hand.L", "hips"), ("hand.L", "thigh"), ("forearm.L", "hips")])

# ---- duo_grope_pj ("plays with Jeff"): Patrick steps round in front, cups Jeff's crotch and gives it a playful squeeze or
# three; Jeff arches back delighted, knees together, one hand over his mouth, the other patting Patrick's head.
def p_grope_base(extra=None):
    return grounded(P, merge({"_root": (-0.2, 0, -0.14), "Root": [("Z", -25)], "spine": [("X", 6)], "head": [("Z", -8), ("X", -12)],
                              "tail": [("Z", 30)], "tail_tip": [("Z", 20)], "upperarm.L": [("Y", -20), ("X", 15)], "forearm.L": [("Y", -40)]}, extra or {}))
if want("duo_grope_pj"):
    JG = grounded(J, merge({"Root": [("Z", 22)], "chest": [("X", -9)], "neck": [("X", 4)], "head": [("Z", 22), ("X", 14)],
                            "thigh.L": [("Y", 6)], "thigh.R": [("Y", -6)], "shin.L": [("Y", -8)], "shin.R": [("Y", 8)], "foot.L": [("X", 10)], "foot.R": [("X", 10)],
                            "upperarm.L": [("Y", -70), ("X", -10)], "forearm.L": [("Y", -30)], "cape.0": [("Y", -5)]}))
    JG, _, _ = solve_arm(J, JG, "R", lambda: J.posed("head", jh(-0.0, -0.17, 1.705)), out=0.12, front=0.4)      # hand over his mouth
    J.apply(JG)
    PG = p_grope_base()
    tgt, surf = touch(J, "hips", (0.0, -0.08, 0.88), (0.35, 1, -0.15), P.hand_off + 0.012)
    PG_CUP, psol, _ = solve_arm(P, PG, "R", tgt, avoid_of((J, None), (P, "R")), back=0.1)
    PG_CUP = with_curl(PG_CUP, "R", 28)
    PG_NEAR, nsol, _ = solve_arm(P, PG, "R", tgt + Vector((0.04, -0.07, 0)), avoid_of((J, None), (P, "R")), near=psol)
    P.apply(PG)
    PG_BACK = pull_in(P, PG_NEAR, nsol, "R", P.posed("chest", pat_pt("chest", -0.12, -0.3, 0.9)), avoid_of((J, None), (P, "R")))   # v38: 0.9, was 1.0 (his chest is higher)
    PG_SQ = add(PG_CUP, {"hand.R": [("X", -18)], "tail": [("Z", -20)]})
    PG_STEP, _, _ = solve_arm(P, PG, "R", lambda: P.posed("chest", pat_pt("chest", -0.12, -0.3, 0.9)), avoid_of((J, None), (P, "R")))   # hand in, stepping round
    P.apply(PG_CUP)
    JG_PAT, jsol, _ = solve_arm(J, JG, "L", touch(P, "head", pat_pt("head", 0, 0, 1.5), (0.1, 0.1, -1), J.hand_off + 0.04)[0], avoid_of((P, None), (J, "L")))
    P.apply(PG_SQ)
    JG_PAT2, _, _ = solve_arm(J, JG, "L", touch(P, "head", pat_pt("head", 0, 0, 1.5), (0.1, 0.1, -1), J.hand_off + 0.10)[0], avoid_of((P, None), (J, "L")), near=jsol)
    JG_GASP = add(JG_PAT, {"chest": [("X", -5)], "head": [("X", -10)], "neck": [("X", -6)]})
    pair("duo_grope_pj",
         j_in() + [(9, JG), (15, JG_GASP), (19, JG_PAT), (23, JG_PAT2), (27, JG_PAT), (31, JG_PAT2), (35, JG_PAT), (39, JG)] + j_out(46),
         p_in() + [(9, PG_STEP), (11, PG_NEAR), (14, PG_CUP), (18, PG_SQ), (22, PG_CUP), (26, PG_SQ), (30, PG_CUP), (33, PG_NEAR), (35, PG_BACK[0]), (37, PG_BACK[1])] + p_out(46),
         hits=[14, 22, 30], allow=[("hips", "hand.R"), ("thigh", "hand.R"), ("hand.L", "head"), ("forearm.L", "head")])

# ---- duo_makeout (v54, user: "Jeff and Patrick are aggressively making out and groping each other"): they turn to face
# each other (Jeff at -x faces +x), Jeff bends and Patrick tips his head up until their lips meet; they work their
# mouths (the heads rock side to side on a beat), Jeff holds Patrick's head in both hands and Patrick clutches Jeff's chest. Used by the pre-roll in boss.gd (the loop is 3 s, chained twice).
if want("duo_makeout"):
    JMOUTH, PMOUTH = jh(0.0, -0.17, 1.70), (0.017, -0.16, 1.413)
    def face_dir(C, yaw, mouth):
        """+1 when yawing C's root by `yaw` turns its mouth toward +x"""
        C.apply(grounded(C, {"Root": [("Z", yaw)]}))
        return C.posed("head", mouth).x - C.posed("head", (0, 0, mouth[2])).x
    J.apply({}); P.apply({})
    JY = 78 if face_dir(J, 78, JMOUTH) > 0 else -78                 # Jeff (left) faces +x
    PY = -78 if face_dir(P, -78, PMOUTH) < 0 else 78                # Patrick (right) faces -x
    print("   makeout yaws J %d P %d" % (JY, PY))
    def mk_j(s, tilt=0.0, extra=None):
        k = s / 60.0
        return grounded(J, merge({"Root": [("Z", JY)], "hips": [("X", s * 0.55)], "spine": [("X", s * 0.25)], "chest": [("X", s * 0.1)],
                                  "neck": [("X", -s * 0.18)], "head": [("X", -s * 0.2), ("Z", tilt)],
                                  "thigh.L": [("X", -34 * k)], "thigh.R": [("X", -34 * k)], "shin.L": [("X", 52 * k)], "shin.R": [("X", 52 * k)],
                                  "foot.L": [("X", -10 * k)], "foot.R": [("X", -10 * k)], "cape.0": [("Y", 20)]}, extra or {}))
    def mk_p(tilt=0.0, up=0.0, extra=None):
        return grounded(P, merge({"Root": [("Z", PY)], "spine": [("X", -4 - up * 0.3)], "neck": [("X", -14 - up)], "head": [("X", -10 - up * 0.6), ("Z", tilt)],
                                  "tail": [("Z", 25)], "tail_tip": [("Z", 15)]}, extra or {}))
    # Patrick's kissing pose first; Jeff bends until his mouth is at Patrick's mouth height, then Patrick steps in on x
    PK0 = mk_p(-10)
    pm = P.apply(PK0) or P.posed("head", PMOUTH)
    best = None
    for sj in range(10, 64, 2):
        q = mk_j(sj, 10)
        J.apply(q); jm = J.posed("head", JMOUTH)
        if best is None or abs(jm.z - pm.z) < best[0]: best = (abs(jm.z - pm.z), sj)
    SJ = best[1]
    print("   makeout Jeff bend %d miss z %.3f" % (SJ, best[0]))
    JK = mk_j(SJ, 10)
    J.apply(JK); jm = J.posed("head", JMOUTH)
    P.apply(PK0); pm = P.posed("head", PMOUTH)
    r = PK0["_root"] if "_root" in PK0 else (0, 0, 0)
    LIPS_GAP = 0.012
    PK = dict(PK0); PK["_root"] = (r[0] + jm.x - pm.x + LIPS_GAP, r[1], r[2] + (jm.y - pm.y))      # _root[2] is world +Y (Char.apply)
    PK = grounded(P, PK)
    P.apply(PK); pm = P.posed("head", PMOUTH)
    print("   makeout lips Jeff", tuple(round(v, 3) for v in jm), "Patrick", tuple(round(v, 3) for v in pm))
    # the rock: heads tip the other way and press, a beat later
    JK2 = grounded(J, add(JK, {"head": [("Z", -22), ("X", 3)], "neck": [("Z", -6)]}))
    PK2 = grounded(P, add(PK, {"head": [("Z", 22), ("X", 3)], "neck": [("Z", 6)]}))
    # hands: Jeff's both on the sides of Patrick's head, both of Patrick's hands clutching Jeff's ribs
    J.apply(JK); P.apply(PK)
    def jh_on(pose, side, x):
        return solve_arm(J, pose, side, lambda: touch(P, "chest", pat_pt("chest", x, 0.0, 1.22), (0, 0, -1), J.hand_off + 0.01)[0],
                         avoid_of((J, side)), out=0.06)
    JKH, _, jm1 = jh_on(JK, "L", 0.15)
    JKH, _, jm2 = jh_on(JKH, "R", -0.15)
    print("   makeout Jeff hands miss L %.3f R %.3f" % (jm1, jm2))
    J.apply(JKH)
    PKH, _, pm1 = solve_arm(P, PK, "L", lambda: touch(J, "chest", (-0.14, -0.10, 1.40), (-1, 0, 0), P.hand_off)[0], avoid_of((P, "L")))
    PKH, _, pm2 = solve_arm(P, PKH, "R", lambda: touch(J, "chest", (0.14, -0.10, 1.40), (-1, 0, 0), P.hand_off)[0], avoid_of((P, "R")))
    print("   makeout Patrick hands miss L %.3f R %.3f" % (pm1, pm2))
    JKH2 = grounded(J, add(JKH, {"head": [("Z", -22), ("X", 3)], "neck": [("Z", -6)]}))
    PKH2 = grounded(P, add(PKH, {"head": [("Z", 22), ("X", 3)], "neck": [("Z", 6)]}))
    JKH_APP = grounded(J, merge(JKH, {"hips": [("X", SJ * 0.55 * 0.4)], "spine": [("X", SJ * 0.25 * 0.4)]}))
    PKH_APP = add(PKH, {"_root": (0.10, 0, 0), "head": [("X", 6)]})
    HANDS = ("hand", "forearm", "thumb", "index", "middle", "ring", "pinky")
    MK_ALLOW = [(a, b) for a in HANDS for b in ("chest", "shoulder", "upperarm", "neck", "head", "spine") + HANDS] + \
               [(a, b) for a in ("chest", "shoulder", "upperarm", "spine", "hips", "neck", "head") for b in HANDS] + \
               [("forearm", "?"), ("upperarm", "?"), ("upperarm", "head")]
    pair("duo_makeout",
         j_in() + [(14, JKH_APP), (20, JKH), (27, JKH2), (34, JKH), (41, JKH2), (48, JKH), (55, JKH2), (62, JKH), (69, JKH2), (76, JKH), (80, JKH_APP)] + j_out(90),
         p_in() + [(14, PKH_APP), (20, PKH), (27, PKH2), (34, PKH), (41, PKH2), (48, PKH), (55, PKH2), (62, PKH), (69, PKH2), (76, PKH), (80, PKH_APP)] + p_out(90),
         hits=[20, 34, 48, 62, 76],
         allow=[("head", "head"), ("neck", "head"), ("head", "neck"), ("hat", "head"), ("head", "hat")] + MK_ALLOW)

# ---- duo_pat_pj (D0 "dick ... balls"): Jeff wilts; Patrick tilts his head in sympathy and pats his crotch gently, twice
if want("duo_pat_pj"):
    WILT = grounded(J, {"Root": [("Z", 25)], "spine": [("X", 10)], "chest": [("X", 12)], "neck": [("X", 18)], "head": [("X", 8), ("Y", -6)],
                        "shoulder.L": [("Y", 10)], "shoulder.R": [("Y", -10)], "upperarm.L": [("Y", 12), ("X", 12)], "upperarm.R": [("Y", -12), ("X", 12)],
                        "forearm.L": [("X", -5)], "forearm.R": [("X", -5)], "thigh.L": [("X", -10)], "thigh.R": [("X", -10)], "shin.L": [("X", 18)], "shin.R": [("X", 18)],
                        "hat": [("X", 14)], "cape.0": [("X", -4)]})
    WILT_SIGH = grounded(J, add(WILT, {"neck": [("X", 6)], "chest": [("X", 4)]}))
    J.apply(WILT)
    PP = p_grope_base({"_root": (-0.08, 0, -0.26), "Root": [("Z", -12)], "head": [("Y", -14), ("Z", -12), ("X", -8)], "upperarm.L": [("Y", -40), ("X", -40)], "forearm.L": [("Y", -70)]})
    tgt, _ = touch(J, "hips", (0.0, -0.08, 0.86), (0.1, 1, -0.1), P.hand_off + 0.03)
    PP_ON, psol, _ = solve_arm(P, PP, "R", tgt, avoid_of((J, None), (P, "R")), back=0.1)
    PP_ON = with_curl(PP_ON, "R", 30)
    PP_UP, usol, _ = solve_arm(P, PP, "R", tgt + Vector((0.02, -0.06, 0.07)), avoid_of((J, None), (P, "R")), near=psol)
    P.apply(PP)
    PP_BACK = pull_in(P, PP_UP, usol, "R", P.posed("chest", pat_pt("chest", -0.12, -0.3, 0.9)), avoid_of((J, None), (P, "R")))   # v38: 0.9, was 1.0
    PP_STEP, _, _ = solve_arm(P, PP, "R", lambda: P.posed("chest", pat_pt("chest", -0.12, -0.3, 0.9)), avoid_of((J, None), (P, "R")))
    pair("duo_pat_pj",
         j_in() + [(10, WILT), (30, WILT_SIGH), (50, WILT), (58, WILT)] + j_out(70),   # 58: 6 frames to rise out of WILT (was a 2-frame snap at 62->64)
         p_in() + [(8, merge(PP_STEP, P_ARM_DN)), (10, PP_STEP), (11, PP_UP), (14, PP_ON), (19, PP_UP), (25, PP_UP), (39, PP_ON), (44, PP_UP), (56, PP_UP), (58, PP_BACK[0]), (61, PP_BACK[1]), (63, GP_PULL[1]), (66, GP_PULL[0]), (70, GP)],
         hits=[14, 39], allow=[("hips", "hand.R"), ("thigh", "hand.R")])

# ---- duo_hipbump (E3 "Gay gay gay"): hands in the air, three bumps on the beat; Jeff bends his knees to meet Patrick's hip.
# Jeff's hands go up first and come down last, so their near arms never pass each other
if want("duo_hipbump"):
    # v40 (user: "the hip bump does not land"): each bump now has a wind-up (hips swing away, k < 0), a fast snap in to
    # hip-on-hip contact, and a recoil (they bounce apart a little, heads jolt), and both lean their upper bodies well
    # away from each other so only the hips meet (reference: line-dance bumps scoop the knees, then the hip pushes out
    # sideways; keep the chest quiet; a bump on the thighs or belly reads as a miss)
    def bump(k, u=None):
        """k = 1 at a bump, 0 between, < 0 wind-up (legs swing the hips away); u = upper-body lean away (default k: in a
        wind-up the chest stays leaning away, or Jeff's raised arm swings into Patrick's head)"""
        u = k if u is None else u
        jp = grounded(J, {"thigh.L": [("Y", 22 * k), ("X", -30 - 10 * k)], "thigh.R": [("Y", 16 * k), ("X", -30 - 10 * k)], "shin.L": [("X", 50 + 15 * k)], "shin.R": [("X", 50 + 15 * k)],
                          "foot.L": [("X", -10)], "foot.R": [("X", -10)], "hips": [("Y", -18 * u)], "spine": [("Y", -16 * u)], "chest": [("Y", -10 * u)],
                          "head": [("Z", 25), ("Y", 10 * u)], "upperarm.L": [("X", -165)], "forearm.L": [("Y", -20)], "upperarm.R": [("Y", 150)], "forearm.R": [("Y", 20)],
                          "cape.0": [("Y", 30)], "cape.1": [("Y", 15)], "cape.2": [("Y", 15)], "_root": (0.1 * k, 0, 0)})
        pp = grounded(P, {"hips": [("Y", 18 * u)], "spine": [("Y", 18 * u)], "chest": [("Y", 8 * u)], "head": [("Z", -25), ("Y", -12 * u)],
                          "thigh.L": [("Y", -16 * k), ("X", -10)], "shin.L": [("X", 15)], "thigh.R": [("Y", -22 * k)],
                          "upperarm.L": [("Y", -150)], "forearm.L": [("Y", -25)], "upperarm.R": [("Y", 172), ("X", -20)], "forearm.R": [("Y", 15)],
                          "tail": [("Z", 30 * k)], "_root": (-0.1 * k, 0, 0)})
        if k > 0:                               # slide them together until the hips just touch
            for i in range(40):
                J.apply(jp); P.apply(pp)
                hip = lambda b: b in ("hips", "spine", "chest") or b.startswith("thigh")   # v38: + chest (Jeff's thigh met it)
                hit = J.bvh(hip)[0].overlap(P.bvh(hip)[0])
                if len(hit) > 0:
                    if i:                       # v38: back off the step that overlapped, so they just touch
                        jp["_root"] = (jp["_root"][0] - 0.005, jp["_root"][1], jp["_root"][2])
                        pp["_root"] = (pp["_root"][0] + 0.005, pp["_root"][1], pp["_root"][2])
                    break
                jp["_root"] = (jp["_root"][0] + 0.005, jp["_root"][1], jp["_root"][2])
                pp["_root"] = (pp["_root"][0] - 0.005, pp["_root"][1], pp["_root"][2])
            print("   hipbump contact after", i * 0.5, "cm each")
        return jp, pp
    JB1, PB1 = bump(1)
    JB0, PB0 = bump(0)
    JBW, PBW = bump(-0.6, 0.15)                 # wind-up
    JBR, PBR = bump(0.6)                        # recoil: part way back, bounced 3 cm further apart, heads jolt
    JBR["_root"] = (JB1["_root"][0] * 0.6 - 0.03, JB1["_root"][1], JB1["_root"][2])
    PBR["_root"] = (PB1["_root"][0] * 0.6 + 0.03, PB1["_root"][1], PB1["_root"][2])
    JBR = add(JBR, {"head": [("Y", -8)], "forearm.L": [("Y", -10)], "forearm.R": [("Y", 10)]})
    PBR = add(PBR, {"head": [("Y", 8)], "forearm.L": [("Y", -12)], "forearm.R": [("Y", 12)]})
    # Patrick's near arm goes up (and comes down) through the front, after Jeff's arms are up: from P_DOWN straight to
    # PB0 the shortest turn swings it back through Jeff's cape
    P_RAISE = grounded(P, merge(PB0, {"upperarm.R": [("Y", -25), ("X", -125)], "forearm.R": [("Y", 10)]}))
    # and Jeff's: from down-and-back to straight up is a 190 deg turn, whose short way round goes up behind him and
    # sideways through Patrick, so it passes forward first. Both pass across their own chests, away from each other
    J_RAISE = grounded(J, merge(JB0, {"upperarm.L": [("Y", 30), ("X", -80)], "forearm.L": [("Y", -10)]}))
    def bumps(B0, BW, B1, BR):
        out = []
        for h in (18, 31, 43): out += [(h - 3, BW), (h, B1), (h + 2, BR)]
        return out
    pair("duo_hipbump",
         j_in() + [(8, GJ_SIDE), (10, J_RAISE), (12, JB0)] + bumps(JB0, JBW, JB1, JBR) + [(49, JB0), (54, JB0), (56, J_RAISE), (58, GJ_SIDE), (61, GJ_OUT), (64, GJ)],
         [(0, GP), (2, GP_PULL[0]), (4, GP_PULL[1]), (8, P_DOWN), (11, P_DOWN), (13, P_RAISE)] + bumps(PB0, PBW, PB1, PBR) +
         [(49, PB0), (51, P_RAISE), (53, P_DOWN), (60, P_DOWN), (62, GP_PULL[1]), (63, GP_PULL[0]), (64, GP)],
         hits=[18, 31, 43], allow=[("hips", "hips"), ("hips", "thigh"), ("thigh", "hips"), ("thigh", "thigh"), ("hips", "spine"), ("thigh", "spine")])

# ---- duo_grope_jp ("fuck"): Jeff leans over and honks Patrick's crotch with a long arm from the side; Patrick throws his
# far hand in the air (the near one tucked back against his side, out from under Jeff), squeals, tail straight up, and wiggles
if want("duo_grope_jp"):
    PQ = grounded(P, {"_root": (-0.05, 0, -0.06), "Root": [("Z", -40)], "neck": [("X", -10)], "head": [("Z", -10), ("X", -12)],
                      "spine": [("Y", 10)], "chest": [("Y", 6)],            # v38: leans away; his head is higher now, under Jeff's arm
                      "thigh.L": [("Y", 6)], "thigh.R": [("Y", -6)], "tail": [("X", 50)], "tail_tip": [("X", 30)],
                      "upperarm.L": [("Y", -150)], "forearm.L": [("Y", -25)], "upperarm.R": [("Y", -28), ("X", 35)], "forearm.R": [("Y", -10), ("X", 10)]})
    PQ_WIG = grounded(P, add(PQ, {"hips": [("Y", 8)], "tail_tip": [("Z", 25)], "upperarm.L": [("Y", -10)]}))   # far arm up, near arm swept back
    # his hand leaves Jeff's hip by his own chest, then tucks back at his side (P_DOWN) before he turns (straight down
    # from the hip it swept through Jeff's thigh)
    P.apply(PQ)
    JQ = grounded(J, merge(J_HIP_R, {"_root": (0.04, 0, -0.08), "Root": [("Z", 20)], "spine": [("Y", 18), ("X", 6)], "chest": [("Y", 8)],
                                     "neck": [("Y", -10)], "head": [("Z", 15), ("X", 14), ("Y", -8)],
                                     "thigh.L": [("X", -20)], "shin.L": [("X", 35)], "thigh.R": [("X", -20)], "shin.R": [("X", 35)], "cape.0": [("Y", -10)]}))
    # v49 (user: "Jeff isn't grabbing it anymore"): the v37 point mapped by pat_pt lands at z 0.83, on the belt; the
    # v42 body's bulge is its own ball at (0, -0.095, 0.706) (patrick_body.py build_body), so aim at that directly
    tgt, _ = touch(P, "hips", (0.0, -0.10, 0.706), (0.6, 1, -0.35), J.hand_off + 0.03)
    JQ_CUP, jsol, _ = solve_arm(J, JQ, "L", tgt, avoid_of((P, None), (J, "L")))
    # v49: no with_curl here: Jeff's fingers are index.1.L (not index_1.L) on axes nobody has checked; the line sat
    # unindented (a syntax error) from bf727a5 until v49, so it never ran in a shipped build
    JQ_NEAR, _, _ = solve_arm(J, JQ, "L", tgt + Vector((-0.05, -0.08, 0.04)), avoid_of((P, None), (J, "L")), near=jsol)
    JQ_SQ = add(JQ_CUP, {"hand.L": [("X", -15)], "head": [("Y", 6)]})
    pair("duo_grope_jp",
         j_in() + [(9, GJ_SIDE), (13, JQ_NEAR), (16, JQ_CUP), (20, JQ_SQ), (24, JQ_CUP), (28, JQ_SQ), (32, JQ_CUP), (36, JQ_NEAR),
                   (40, GJ_SIDE), (45, GJ_OUT), (48, GJ)],
         [(0, GP), (2, GP_PULL[0]), (4, GP_PULL[1]), (8, P_DOWN), (11, PQ), (17, PQ), (21, PQ_WIG), (25, PQ), (29, PQ_WIG), (33, PQ),
          (42, PQ), (44, P_DOWN), (46, GP_PULL[1]), (47, GP_PULL[0]), (48, GP)],
         hits=[16, 24, 32], allow=[("hand.L", "hips"), ("hand.L", "thigh"), ("forearm.L", "hips"), ("hand.L", "spine"), ("forearm.L", "spine")])

# ---- duo_console (D4 "Oh woah is me"; was duo_cuddle). v52 (user: "I don't like the move where Patrick has his arm on
# Jeff's waist. It's bent in a weird way and it just doesn't really add much"): Jeff swoons, back of his hand to his
# forehead, shoulders sagging; Patrick takes his other hand in his and swings it gently, like a child comforting a tall
# friend, his head tipped toward him (the clasp is the hold's one touch; no arm round anyone's body). Both hands meet
# at one point between them, a little below Patrick's chest, so both arms hang nearly straight.
HAND_PARTS_J = ("hand.", "forearm.", "index.", "middle.", "ring.", "pinky.", "thumb.")      # Jeff's finger bones have dots, Patrick's underscores
HAND_PARTS_P = ("hand.", "forearm.", "index_", "middle_", "ring_", "pinky_", "thumb_")
if want("duo_console"):
    JX = P.rig.location.x - J.rig.location.x                 # Patrick's distance from Jeff (the game stands them GAP apart)
    def hold_pt(dx, dz): return (0.60 + dx, -0.14, 0.92 + dz)           # in Jeff's frame
    JW = grounded(J, merge(no_arm(no_arm(GJ, "R"), "L"), {"spine": [("Y", 8), ("X", -6)], "chest": [("Y", 4), ("X", -6)], "neck": [("X", -10)],
                                                          "head": [("Z", 10), ("X", -10), ("Y", 6)], "cape.0": [("Y", 18)], "cape.1": [("Y", 6)]}))
    JW, _, _ = solve_arm(J, JW, "R", lambda: J.posed("head", jh(-0.04, -0.15, 1.87)), avoid_of((J, "R")), out=0.15, front=0.4)      # woe: hand to forehead
    JW_SIDE = merge(JW, {"upperarm.L": [("Y", 25), ("X", 25)], "forearm.L": [("Y", 5), ("X", 10)]})
    STEP = 0.24                                              # Patrick stands this much further off (the arms then hang clear of the legs)
    PW = grounded(P, merge(no_arm(GP, "R"), {"_root": (STEP, 0, 0), "upperarm.R": [("Y", -28), ("X", 12)], "forearm.R": [("Y", -10)], "head": [("Y", -6), ("Z", -20)], "neck": [("Y", -4)]}))
    PW_HOME = grounded(P, merge(no_arm(GP, "R"), {"upperarm.R": [("Y", -28), ("X", 12)], "forearm.R": [("Y", -10)], "head": [("Y", -6), ("Z", -20)], "neck": [("Y", -4)]}))   # at his spot, hand down
    SOLS = {}
    def hold(dx, dz, sigh=False):
        pj = add(JW, {"chest": [("X", -4)], "head": [("X", -5)]}) if sigh else JW
        pj, sj, mj = solve_arm(J, grounded(J, pj) if sigh else pj, "L", lambda: J.posed("chest", (hold_pt(dx, dz)[0] - 0.03, hold_pt(dx, dz)[1], hold_pt(dx, dz)[2])), avoid_of((J, "L")), out=0.1, near=SOLS.get("J"))
        px, sp, mp = solve_arm(P, PW, "R", lambda: P.posed("chest", (hold_pt(dx, dz)[0] + 0.03 - JX - STEP, -0.14, hold_pt(dx, dz)[2])), avoid_of((P, "R")), near=SOLS.get("P"))
        SOLS.setdefault("J", sj); SOLS.setdefault("P", sp)         # the first solution is the model for the rest: one elbow shape all through the swing
        return pj, px
    JH_A, PH_A = hold(0.0, 0.0)
    JH_B, PH_B = hold(-0.05, -0.07, True)
    JH_C, PH_C = hold(0.04, 0.03)
    pair("duo_console",
         j_in() + [(10, JW_SIDE), (15, JH_A), (28, JH_B), (42, JH_C), (56, JH_B), (70, JH_C), (82, JH_A), (88, JW_SIDE)] + j_out(100),
         [(0, GP), (6, PW_HOME), (10, PW), (15, PH_A), (28, PH_B), (42, PH_C), (56, PH_B), (70, PH_C), (82, PH_A), (88, PW), (94, PW_HOME), (100, GP)],
         hits=[15], allow=[(a, b) for a in HAND_PARTS_J for b in HAND_PARTS_P])

# ================================================================ LINE MOVES: both at once, each doing his own thing, still
# checked as a pair (they stand GAP apart while they do it)

# ---- duo_shit (E1, Patrick sings "Jeff shit his pants today"; frames from the clip's start: Jeff 5, shit 22, his 32,
# pants 38, today 48). v39 (user: "It should come out of where his anus would be like a normal shit. Patrick should be
# spreading his ass cheeks as he shits and then slap his ass once when Jeff is done shitting and then kiss his butt"):
# Jeff clutches his belly, then turns his back to Patrick (side-on to us) and bends over, hands on his knees; he pushes
# on "shit", "his" and "pants" (the game drops a turd from his seat, MOVES["duo_shit"]["anus"], on each) while Patrick,
# behind him, holds his cheeks and pulls them apart; done by "today", Patrick slaps the near cheek (hit 1) and kisses
# the middle of his seat (hit 2), then steps back as Jeff turns round, embarrassed.
KISS_OFF, KISS_HZ = 0.08, 0.94
FACE_OFF = 0.02                  # v54: face in the cleft (the kiss kept 0.08 off)   # v40: 0.08 (was 0.05) with the seat turned, or his head met Jeff's back
ANUS = (0.0, 0.075, 0.87)                     # Jeff's rest rig space: the underside of the seat, between the cheeks
# v49: Patrick's spread. Turning weighted cheek bones (25 deg about the vertical) flattened them into one slab and tore
# the seat in the bent-over pose. Now butt.L / butt.R carry no weights: they slide out by BUTT_SLIDE (Patrick's hands
# are aimed at points on them) and the game sets Jeff's "spread" shape key (build_jeff.py) from that slide
BUTT_OPEN, BUTT_SLIDE = 0, 0.032          # = SPREAD_SLIDE in build_jeff.py: the game reads the slide as the "spread" shape
if want("duo_shit"):
    import math as _m
    def jhands(p, l=None, r=None, **kw):
        if l is not None: p, _, _ = solve_arm(J, p, "L", l, **kw)
        if r is not None: p, _, _ = solve_arm(J, p, "R", r, **kw)
        return p
    J.apply(GJ)
    J_CLENCH = grounded(J, {"hips": [("X", -8)], "spine": [("X", -4)], "chest": [("X", -4)], "neck": [("X", -6)], "head": [("X", -6), ("Z", 12)],
                            "thigh.L": [("Y", 7)], "thigh.R": [("Y", -7)], "shin.L": [("Y", -5)], "shin.R": [("Y", 5)],
                            "foot.L": [("X", 28)], "foot.R": [("X", 28)], "cape.0": [("X", -4)]})
    J_CLENCH = jhands(J_CLENCH, l=lambda: touch(J, "spine", (0.06, 0, 1.12), (0, 1, 0), J.hand_off)[0],
                      r=lambda: J.posed("head", jh(-0.0, -0.17, 1.705)), out=0.1, front=0.45)
    J_CLENCH2 = grounded(J, add(J_CLENCH, {"thigh.L": [("Y", 3)], "thigh.R": [("Y", -3)], "hips": [("Y", 4)], "head": [("Y", 5)]}))
    # back to Patrick, side-on to us (turned 100 deg clockwise: his seat a little toward us), bent over, hands on his
    # knees, head turned to look at us over his left shoulder; the cape flung forward over his right shoulder, off the seat
    # v40 (user: "You can barely see Patrick spreading Jeff's butt cheeks apart"): at Root Z -100 the cheeks spread along
    # the camera's depth axis, so his hands only moved toward and away from us. The seat now turns 16 deg toward the
    # camera, Jeff's right foot comes in under him (_TR 0, was 10: it met Patrick's) and Patrick stands 5 cm further back
    SEAT_Z, _TR, _PX = -116, 0, -0.15
    JB = {"Root": [("Z", SEAT_Z)], "hips": [("X", 30)], "spine": [("X", 14)], "chest": [("X", 4), ("Z", -14)], "neck": [("X", -10), ("Z", -24)],
          "head": [("Z", -36), ("X", -10)], "thigh.L": [("X", -42), ("Y", -10)], "thigh.R": [("X", -42), ("Y", _TR)], "shin.L": [("X", 48)], "shin.R": [("X", 48)],
          "foot.L": [("X", -10)], "foot.R": [("X", -10)], "cape.0": [("Y", 105), ("X", 40)], "cape.1": [("Y", 20)], "cape.2": [("Y", 15)]}
    def jbent(extra=None, root=None):
        p = add(JB, extra or {})
        if root is not None: p = merge(p, {"Root": [("Z", root)]})
        p = grounded(J, p)
        return jhands(p, l=lambda: knee_touch(J, "L", J.hand_off), r=lambda: knee_touch(J, "R", J.hand_off), out=0.08)
    J_T50 = jbent({"hips": [("X", -16)], "spine": [("X", -6)], "cape.0": [("Y", -50)]}, root=SEAT_Z / 2)     # on the way round, half bent
    J_BENT = jbent()
    J_PUSH = jbent({"hips": [("X", 4)], "chest": [("X", 6)], "neck": [("X", 6)], "head": [("X", 10)], "shin.L": [("X", 6)], "shin.R": [("X", 6)]})   # straining
    # v49 (user: "it just looks like he's pulling on air"): Jeff's cheeks are on butt.L / butt.R (build_jeff.py); on each
    # push Patrick's hands hold them and they open with the hands
    J_SPREAD = add(J_PUSH, {"butt.L": [("tx", BUTT_SLIDE), ("Z", -BUTT_OPEN)], "butt.R": [("tx", -BUTT_SLIDE), ("Z", BUTT_OPEN)]})
    J_SPREAD2 = add(J_SPREAD, {"hips": [("X", 5)], "chest": [("X", 3)], "head": [("X", 6)], "shin.L": [("X", 3)], "shin.R": [("X", 3)]})   # v54: the next push
    J_DONE = jbent({"hips": [("X", -6)], "chest": [("X", -4)], "head": [("X", -12), ("Z", -6)]})         # relief, head up
    J_JOLT = jbent({"hips": [("X", -14)], "spine": [("X", -8)], "chest": [("X", -6)], "head": [("X", -16)], "shin.R": [("X", 14)]})   # slapped
    J_KISSED = jbent({"hips": [("X", -4)], "head": [("X", -14), ("Z", -14)], "neck": [("Z", -8)]})        # looking back, wide-eyed
    J_TURN_BACK = grounded(J, {"Root": [("Z", -40)], "thigh.L": [("Y", 6)], "thigh.R": [("Y", -6)], "hips": [("X", -4)], "head": [("Z", 20), ("X", 10)]})
    J_TURN_BACK = jhands(J_TURN_BACK, r=lambda: J.posed("hips", (-0.1, 0.26, 0.86)), out=0.1, wide=True)
    # front again, knees together, a hand over the front of his shorts and one over his eyes, head hung toward Patrick
    J_EMB = grounded(J, {"Root": [("Z", 10)], "thigh.L": [("Y", 7)], "thigh.R": [("Y", -7)], "shin.L": [("Y", -5)], "shin.R": [("Y", 5)],
                         "spine": [("X", 6)], "chest": [("X", 6)], "neck": [("X", 12)], "head": [("X", 10), ("Z", 18), ("Y", 8)]})
    J_EMB = jhands(J_EMB, l=lambda: J.posed("head", jh(0.02, -0.17, 1.8)), r=lambda: touch(J, "hips", (-0.03, 0, 0.88), (0, 1, 0), J.hand_off)[0], out=0.08)

    # Patrick behind him, facing his seat (turned 80 deg: his face a little toward us), leaning in, knees soft
    P.apply({}); P_MOUTH = (0.017, -0.16, 1.413)               # front of his lips, rest rig space (build_patrick.py MOUTH_C)
    J.apply(J_BENT)
    D_IN = Vector((_m.sin(_m.radians(SEAT_Z)), -_m.cos(_m.radians(SEAT_Z)), -0.15))   # from Patrick toward Jeff's seat
    def cheek(x, z=0.92, off=0.0, bone="hips"):
        return touch(J, bone, (x, 0.12, z), D_IN, P.hand_off + off)
    print("   shit cheeks", tuple(round(v, 3) for v in cheek(0.06)[1]), tuple(round(v, 3) for v in cheek(-0.06)[1]),
          "anus", tuple(round(v, 3) for v in J.posed("hips", ANUS)))
    PB = {"_root": (_PX, 0, 0.0), "Root": [("Z", -80)], "spine": [("X", 14)], "chest": [("X", 8)], "neck": [("X", -4)], "head": [("X", -8)],
          "thigh.L": [("X", -18)], "thigh.R": [("X", -18)], "shin.L": [("X", 28)], "shin.R": [("X", 28)], "tail": [("Z", 20)]}
    CHEEK_GRID = [range(85, 186, 15), range(-20, 131, 15), range(-150, 181, 30), range(-150, 91, 30)]
    def phands(base, xl, xr, z=0.92, near=(None, None), zr=None):
        """both hands on Jeff's cheeks: Patrick's left (our side) on Jeff's left cheek, his right on the far one"""
        P.apply(base)
        p, sl, ml = solve_arm(P, base, "L", cheek(xl, z)[0], avoid_of((J, None), (P, "L")), near=near[0], grid=CHEEK_GRID)
        P.apply(p)
        p, sr, mr = solve_arm(P, p, "R", cheek(-xr, z if zr is None else zr)[0], avoid_of((J, None), (P, "R")), near=near[1], grid=CHEEK_GRID)
        phands.miss = max(ml, mr)
        return p, (sl, sr)
    # v49 ("he's pulling on air"): his hands stopped 5-11 cm short of the cheeks: the default search box ends at
    # upperarm X 40 and every grab solve sat on that edge, so they search a box round the forward reach (CHEEK_GRID).
    # Then (user: "Fix Patrick's far hand so it reaches the cheek") the far hand was still 5-9 cm short at every stance:
    # Jeff's far cheek was out of his arm's length. So the stance is chosen by reach first: for each step-in, facing,
    # chest twist and lean, the shoulder-to-cheek distance over the arm's length (cheap, no solve), for both hands and
    # a few grip points on the far cheek; the best few are solved and the best solve kept
    def arm_len(sd):
        bs = P.rig.data.bones
        return bs["upperarm." + sd].length + bs["forearm." + sd].length + (Vector(P.hand_pt[sd]) - bs["hand." + sd].head_local).length
    RL, RR = arm_len("L"), arm_len("R")
    XR_OPTS = [(0.05, 0.92), (0.08, 0.92), (0.11, 0.92), (0.08, 0.88), (0.11, 0.88)]       # far-cheek grips (x out, z)
    tl = cheek(0.05, 0.92)[0]; trs = [cheek(-x, z)[0] for x, z in XR_OPTS]
    cand = []
    P_BASE0 = grounded(P, PB)
    for yaw in (-65, -80, -95):
        for px in (-0.15, -0.20, -0.25, -0.30, -0.35):
            for tw in (-20, -10, 0, 10, 20):
                for lean in (0, 8, 16):
                    q = add(merge(P_BASE0, {"_root": (px, P_BASE0["_root"][1], 0.0), "Root": [("Z", yaw)]}), {"chest": [("Z", tw)], "spine": [("X", lean)]})
                    P.apply(q)                       # not grounded (a full-mesh pass each): its height is the base stance's
                    shl = P.posed("upperarm.L", P.rig.data.bones["upperarm.L"].head_local)
                    shr = P.posed("upperarm.R", P.rig.data.bones["upperarm.R"].head_local)
                    kl = (tl - shl).length / RL
                    ki = min(range(len(trs)), key=lambda i: (trs[i] - shr).length)
                    kr = (trs[ki] - shr).length / RR
                    cand.append((max(abs(kl - 0.82), abs(kr - 0.82)), kl, kr, ki, px, yaw, tw, lean))
    cand.sort()
    print("   shit reach: arm L %.3f R %.3f m; best stances %s" % (RL, RR, [tuple(round(v, 2) for v in c) for c in cand[:4]]))
    best = None
    for c in cand[:4]:
        _, kl, kr, ki, px, yaw, tw, lean = c
        q = grounded(P, add(merge(PB, {"_root": (px, 0, 0.0), "Root": [("Z", yaw)]}), {"chest": [("Z", tw)], "spine": [("X", lean)]}))
        phands(q, 0.05, XR_OPTS[ki][0], zr=XR_OPTS[ki][1])
        print("   shit stance _PX %.2f Root Z %d chest Z %d lean %d grip %s grab miss %.3f" % (px, yaw, tw, lean, XR_OPTS[ki], phands.miss))
        if best is None or phands.miss < best[0] - 0.003: best = (phands.miss, px, yaw, tw, lean, ki)
        if phands.miss < 0.012: break
    _, px, yaw, tw, lean, ki = best
    R_X, R_Z = XR_OPTS[ki]
    PB = add(merge(PB, {"_root": (px, 0, 0.0), "Root": [("Z", yaw)]}), {"chest": [("Z", tw)], "spine": [("X", lean)]})
    P_BASE = grounded(P, PB)
    P_GRAB, GSOL = phands(P_BASE, 0.05, R_X, zr=R_Z)
    # v49: solved on Jeff's spread pose, each hand on a point its cheek carries (the cheek opens under the hand)
    J.apply(J_SPREAD)
    def phands_on(base, x, z, xr, zr, near):
        P.apply(base)
        p, sl, ml = solve_arm(P, base, "L", cheek(x, z, bone="butt.L")[0], avoid_of((J, None), (P, "L")), near=near[0], grid=CHEEK_GRID)
        P.apply(p)
        p, sr, mr = solve_arm(P, p, "R", cheek(-xr, zr, bone="butt.R")[0], avoid_of((J, None), (P, "R")), near=near[1], grid=CHEEK_GRID)
        print("   shit spread miss L %.3f R %.3f" % (ml, mr))
        return p
    P_SPREAD = phands_on(grounded(P, add(PB, {"chest": [("X", 3)]})), 0.07, 0.91, R_X + 0.02, R_Z - 0.01, GSOL)
    J.apply(J_BENT)
    P_BACK = grounded(P, add(GP_PULL[1], {"_root": (0.08, 0, 0)}))                                   # out of the way of Jeff's arms first
    P_STEP = grounded(P, merge(P_DOWN, {"_root": (-0.06, 0, 0.0), "Root": [("Z", -45)], "spine": [("X", 6)], "chest": [("X", 2)],
                                        "thigh.L": [("X", -25)], "shin.L": [("X", 30)]}))
    # the slap: his near (left) hand up and back, then flat on Jeff's left cheek, then a little lower
    J.apply(J_DONE)
    P_GRAB2, _ = phands(P_BASE, 0.05, R_X, near=GSOL, zr=R_Z)
    # v41 (W279): the slap came in along the depth axis from in front of Patrick's face (invisible from the front camera)
    # and the follow-through lifted the palm 10 cm off. Now: the hit solved first, the wind-up up and out to the side in
    # the screen plane solved near it, a pre-hit pose 12 cm straight above the cheek, and the follow-through stays on it
    J.apply(J_JOLT)
    P_SLAP, ssol, _ = solve_arm(P, P_GRAB2, "L", cheek(0.07, 0.93)[0], avoid_of((J, None), (P, "L")))
    P_SLAP2, _, _ = solve_arm(P, P_GRAB2, "L", cheek(0.07, 0.89, 0.0)[0], avoid_of((J, None), (P, "L")), near=ssol)
    J.apply(J_DONE)
    up = cheek(0.06)[1] + Vector((0.30, 0.0, 0.30))
    P_WIND, _, _ = solve_arm(P, P_GRAB2, "L", up, avoid_of((J, None), (P, "L")), near=ssol)
    P_SLAP_PRE, _, _ = solve_arm(P, P_GRAB2, "L", cheek(0.07, 0.93)[0] + Vector((0, 0, 0.12)), avoid_of((J, None), (P, "L")), near=ssol)
    # the kiss: bend and crouch until his lips are at the middle of the seat's height, then step in to it; hands on the cheeks
    J.apply(J_SPREAD)
    def kiss_bend(off, ly):
        lips_at = touch(J, "hips", (0.0, ly, 0.895), D_IN, off)[0]
        best = None
        for s in range(10, 62, 2):
            k = s / 60.0
            q = add(PB, {"spine": [("X", s * 0.6)], "chest": [("X", s * 0.4)], "neck": [("X", -s * 0.3)], "head": [("X", -s * 0.35)],
                         "thigh.L": [("X", -30 * k)], "thigh.R": [("X", -30 * k)], "shin.L": [("X", 50 * k)], "shin.R": [("X", 50 * k)]})
            q = grounded(P, q)
            mz = P.posed("head", P_MOUTH).z
            if best is None or abs(mz - lips_at.z) < best[0]: best = (abs(mz - lips_at.z), s, q)
        q = best[2]
        m = P.apply(q) or P.posed("head", P_MOUTH)
        r = q["_root"]; q["_root"] = (r[0] + lips_at.x - m.x, r[1], r[2] + (lips_at.y - m.y))     # _root[2] is world +Y (Char.apply)
        print("   shit face-in bend", best[1], "miss z %.3f" % best[0])
        return grounded(P, q)
    # v54 (user: "Patrick spreads his ass and shoves his head between his ass cheeks so he is joyfully getting shit on"):
    # the slap and the kiss are gone; he leans in on the spread cheeks and holds his face in the cleft while Jeff keeps pushing
    P_KISS_B = kiss_bend(FACE_OFF, 0.10)
    J.apply(J_SPREAD)
    P_KISS, _ = phands(P_KISS_B, 0.07, 0.07, z=KISS_HZ, near=GSOL)
    P_LEAN, _ = phands(grounded(P, add(P_KISS_B, {"_root": (0.06, 0, 0), "head": [("X", -6)]})), 0.07, 0.07, z=KISS_HZ, near=GSOL)
    P_KISS2 = add(P_KISS, {"head": [("X", 4), ("Z", 9)], "neck": [("X", 2)]})                           # nuzzling in, one way
    P_KISS3 = add(P_KISS, {"head": [("X", 3), ("Z", -9)], "neck": [("X", 2)]})                          # and the other
    # stepped well back, arms down, before Jeff turns round (his seat and hand swing past where Patrick was)
    P_BACKOFF = grounded(P, merge(P_DOWN, {"_root": (0.14, 0, 0), "Root": [("Z", -20)], "head": [("Z", -10), ("X", -6)], "tail": [("Z", 25)]}))
    P_BACKOFF2 = grounded(P, merge(P_DOWN, {"_root": (0.14, 0, 0), "head": [("Z", -10), ("X", -6)], "tail": [("Z", 25)]}))     # facing front again,
    P_BACKOFF2, _, _ = solve_arm(P, P_BACKOFF2, "R", lambda: touch(P, "spine", pat_pt("spine", -0.06, 0, 0.84), (0, 1, 0), P.hand_off)[0], out=0.1)   # hand on his belly
    J.apply(GJ)
    pair("duo_shit",
         j_in() + [(10, J_CLENCH), (13, J_CLENCH2), (16, J_T50), (20, J_BENT), (22, J_SPREAD), (26, J_BENT), (32, J_SPREAD), (35, J_BENT), (38, J_SPREAD),
                   (43, J_SPREAD), (49, J_SPREAD2), (55, J_SPREAD), (61, J_SPREAD2), (67, J_SPREAD), (72, J_SPREAD2), (75, J_DONE), (78, J_KISSED), (81, J_DONE),
                   (85, J_TURN_BACK), (90, J_EMB)] + j_out(100),
         [(0, GP), (2, GP_PULL[0]), (4, GP_PULL[1]), (9, P_BACK), (15, P_STEP), (20, P_GRAB), (22, P_SPREAD), (26, P_GRAB), (32, P_SPREAD), (35, P_GRAB), (38, P_SPREAD), (43, P_SPREAD),
                   (47, P_LEAN), (53, P_KISS), (58, P_KISS2), (63, P_KISS3), (68, P_KISS2), (72, P_KISS), (77, P_LEAN), (81, P_BACKOFF), (87, P_BACKOFF2), (92, P_BACKOFF2),
                   (95, P_LIFT), (97, GP_PULL[1]), (98, GP_PULL[0]), (100, GP)],     # back in once Jeff's hand is off his eyes (as before v39)
         hits=[22, 53, 68], allow=[("hips", "hand"), ("hips", "forearm"), ("thigh", "hand"), ("hips", "head")])   # v48: the kiss lands on 68 (1.5 cm off on 66)
    # where his seat is on every frame (m from his rig origin, which is the game's J.pos): the turds drop from here
    act = bpy.data.actions["J__duo_shit"]
    J.rig.animation_data.action = act; J.rig.animation_data.action_slot = act.slots[0]
    track = []
    for f in range(0, 101):
        scn.frame_set(f); a = J.posed("hips", ANUS)
        track.append([round(a.x + GAP / 2, 3), round(a.z, 3)])
    MOVES["duo_shit"]["anus"] = track
    print("   shit anus f22", track[22], "f32", track[32], "f38", track[38])
    finish(J)

# ---- duo_dream (E2, Jeff sings "I suck on dick all day"; suck 17, dick 42, all 55, day 67, the beats 4 + 12.6 n). Jeff
# daydreams: hands clasped under his chin, head tilted, one heel popped, swaying on the beat; a shiver and knees together
# on "dick"; swoons, hands to his heart, on "day" (the game grows his "drool" shape key from "suck"). Patrick bounces up
# and down beside him: a jump on each of those words (crouch, stretch, arms in a V, squash on landing), a clap between
mid_jumps = (17, 42, 67)
def dream_lift(f):
    for p in mid_jumps:
        if p - 4 <= f <= p + 5: return 0.24 * math.sin(math.pi * (f - (p - 4)) / 9.0)
    return 0.0
if want("duo_dream"):
    JD = grounded(J, {"Root": [("Z", -8)], "hips": [("Y", -6)], "spine": [("Y", 4)], "neck": [("Y", 8)], "head": [("Y", 12), ("X", -10), ("Z", 14)],
                      "thigh.R": [("X", -12)], "shin.R": [("X", 65)], "foot.R": [("X", 25)], "cape.0": [("Y", 14)], "cape.1": [("Y", 6)]})
    # v49 (user: "his arms move in very weird motions and kind of break"): each clasp and heart key was solved on its own,
    # with no body to keep out of and no elbow limit, so the solver chose a different arm shape every key (crossed over
    # the face, behind the head, flung wide) and the blends between them swung the arms through his head. Now every key
    # keeps out of his body, the elbows stay down and out (hands come up from below), and each solve starts from the
    # first clasp's arms; the hands rise in front of his chest on the way in (JD_RISE)
    SOL = {}
    def arms(p, tl, tr, key, drop=None, **kw):
        sols = SOL.get(key, (None, None)); out_s = []
        for side, t, nr in (("L", tl, sols[0]), ("R", tr, sols[1])):
            J.apply(p)
            if drop is not None: kw["elbow_z"] = t().z - drop          # the elbow this far below the hand
            p, sl, _ = solve_arm(J, p, side, t, avoid_of((J, side)), near=nr, **kw)
            out_s.append(sl)
        SOL.setdefault(key, tuple(out_s))
        return p
    def clasp(p):
        return arms(p, lambda: J.posed("head", jh(0.045, -0.19, 1.57)), lambda: J.posed("head", jh(-0.045, -0.19, 1.57)),
                    "clasp", drop=0.14, out=0.12, front=0.3)
    clasp(JD)                                       # the seed: alone it can stall in a poor pocket (17-21 cm off)
    JD_A = clasp(JD)                                # so the keyed one is solved again near it, like the rest
    JD_B = clasp(grounded(J, add(JD, {"hips": [("Y", 12)], "spine": [("Y", -6)], "head": [("Y", -6)], "cape.0": [("Y", 6)]})))
    JD_BITE = clasp(grounded(J, merge(JD, {"thigh.L": [("Y", 7)], "thigh.R": [("Y", -7)], "shin.R": [("X", 10)], "foot.L": [("X", 22)], "foot.R": [("X", 22)],
                                           "chest": [("X", -5)], "head": [("Y", 16), ("X", -14)]})))
    JD_BITE2 = clasp(grounded(J, add(JD_BITE, {"hips": [("Y", 5)], "head": [("Y", -4)]})))
    JD_RISE = arms(JD, lambda: J.posed("chest", (0.07, -0.30, 1.30)), lambda: J.posed("chest", (-0.07, -0.30, 1.30)), "clasp", out=0.12)
    JS = grounded(J, merge(JD, {"neck": [("X", -10)], "head": [("X", -22), ("Y", 10)], "chest": [("X", -6)]}))
    def heart(p):
        return arms(p, lambda: touch(J, "chest", (0.07, 0, 1.33), (0, 1, 0), J.hand_off)[0],          # right hand over the left,
                    lambda: touch(J, "chest", (0.05, 0, 1.44), (0, 1, 0), J.hand_off + 0.03)[0], "heart", out=0.05)   # not across it
    SOL["heart"] = SOL["clasp"]                     # the hands slide down from the chin to his heart: start from the clasp
    JD_SWOON = heart(JS)
    JD_SWOON_B = heart(grounded(J, add(JS, {"hips": [("Y", -8)], "spine": [("Y", 5)]})))     # v49: sways away (toward Patrick his elbow met Patrick's landing arm, f74)
    JD_LOW = arms(JS, lambda: J.posed("hips", (0.10, -0.22, 1.02)), lambda: J.posed("hips", (-0.10, -0.22, 1.02)), "low", out=0.1)   # arms drop, limp
    J.apply(JD_A)
    PX = {"_root": (0.22, 0, 0), "Root": [("Z", -10)], "head": [("X", -10), ("Z", -12)], "tail": [("X", 30)], "tail_tip": [("X", 20)]}   # v38: 0.22, was 0.14
    PX_CROUCH = grounded(P, merge(PX, {"thigh.L": [("X", -28)], "thigh.R": [("X", -28)], "shin.L": [("X", 50)], "shin.R": [("X", 50)], "spine": [("X", 12)],
                                       "upperarm.L": [("X", 35)], "upperarm.R": [("Y", -25), ("X", 25)], "tail": [("X", 10)]}))
    PX_UP = grounded(P, merge(PX, {"upperarm.L": [("Y", -122), ("X", -15)], "upperarm.R": [("Y", 152), ("X", -15)], "forearm.L": [("Y", -15)], "forearm.R": [("Y", 10)],
                                   "foot.L": [("X", 30)], "foot.R": [("X", 30)], "head": [("X", -18), ("Z", -10)], "tail": [("X", 55)], "tail_tip": [("X", 30)]}))
    PX_LAND = grounded(P, merge(PX, {"thigh.L": [("X", -22)], "thigh.R": [("X", -22)], "shin.L": [("X", 40)], "shin.R": [("X", 40)],
                                     "upperarm.L": [("Y", -95)], "upperarm.R": [("Y", 8)], "tail": [("X", 20)]}))   # v49: near arm down (swung forward it hit Jeff's elbow, f74)
    def clap(gap):
        p = grounded(P, merge(PX, {"thigh.L": [("X", -8)], "thigh.R": [("X", -8)], "shin.L": [("X", 14)], "shin.R": [("X", 14)], "tail_tip": [("Z", 25)]}))
        p, _, _ = solve_arm(P, p, "L", lambda: P.posed("chest", pat_pt("chest", gap, -0.32, 1.06)), out=0.12)
        p, _, _ = solve_arm(P, p, "R", lambda: P.posed("chest", pat_pt("chest", -gap, -0.32, 1.06)), out=0.12)
        return p
    PX_CLAP, PX_OPEN = clap(0.03), clap(0.16)
    jumps = []
    for pk in mid_jumps:
        jumps += [(pk - 7, PX_CROUCH), (pk - 3, PX_UP), (pk + 4, PX_UP), (pk + 6, PX_LAND), (pk + 10, PX_OPEN), (pk + 12, PX_CLAP), (pk + 15, PX_OPEN)]
    # v52 (user: "the move where it appears Jeff floats, replace it with a backflip"; on "day" he fell backwards): hands to
    # his heart, he crouches, springs and turns a full backflip about his hips (tucked, knees up), lands in a crouch and
    # stands up with a flourish. Root rides a parabola (pair jair); the turn is hips X, negative = head back
    FL_BASE = {k: v for k, v in JD_SWOON.items() if k not in ("_q", "_root") and not k.startswith(("hips", "thigh.", "shin.", "foot.", "toe."))}
    FL_LEGS = {"crouch": {"thigh.L": [("X", -50)], "thigh.R": [("X", -50)], "shin.L": [("X", 85)], "shin.R": [("X", 85)], "foot.L": [("X", -30)], "foot.R": [("X", -30)]},
               "spring": {"thigh.L": [("X", -4)], "thigh.R": [("X", -4)], "shin.L": [("X", 6)], "shin.R": [("X", 6)], "foot.L": [("X", 35)], "foot.R": [("X", 35)]},
               "tuck": {"thigh.L": [("X", -115)], "thigh.R": [("X", -115)], "shin.L": [("X", 125)], "shin.R": [("X", 125)], "foot.L": [("X", 20)], "foot.R": [("X", 20)]},
               "open": {"thigh.L": [("X", -45)], "thigh.R": [("X", -45)], "shin.L": [("X", 60)], "shin.R": [("X", 60)], "foot.L": [("X", 25)], "foot.R": [("X", 25)]}}
    def flip(ang, legs, away=-0.2):                      # away: sideways, off Patrick's jumping arms
        return merge(FL_BASE, {"hips": [("X", ang)]} if ang else {}, FL_LEGS[legs], {"_root": (away, 0, 0)})
    FL = [(64, flip(0, "crouch", -0.04)), (67, flip(0, "spring")), (70, flip(-75, "tuck")), (73, flip(-150, "tuck")), (76, flip(-225, "tuck")),
          (79, flip(-295, "tuck")), (82, flip(-340, "open")), (85, flip(-360, "crouch", -0.08)), (89, flip(-360, "spring", -0.03))]
    pair("duo_dream",
         j_in() + [(9, JD_RISE), (12, JD_A), (17, JD_B), (23, JD_A), (29, JD_B), (35, JD_A), (42, JD_BITE), (46, JD_BITE2), (50, JD_BITE), (55, JD_B), (61, JD_A)]
                  + FL + [(91, merge(flip(-360, "spring", -0.03), J_SIDE_L)), (93, GJ_SIDE)] + j_out(100),
         # v38: Patrick steps off to his spot by frame 9, before Jeff's left arm swings up past his head to the clasp
         [(0, GP), (2, GP_PULL[0]), (4, GP_PULL[1]), (6, P_DOWN), (9, grounded(P, PX))] + jumps + [(86, PX_OPEN), (90, P_DOWN)] + p_out(100),   # v38: the shared way back (90: 4 frames for the 0.31 m planted step back)
         hits=list(mid_jumps), plift=dream_lift, jair=(67, 85, 0.5))

# ---- duo_punch (the finale, "I'm dead from DICK on this day"): the old solo punch had Patrick turn side-on and step in
# to 0.55 m, where his star head sank into Jeff's chest and Jeff's arm went through his head (172 of 198 checked frame
# pairs clipped). Now from the hold like every paired move: Patrick steps round toward Jeff, cocks his fist low at his
# hip, lunges and drives it into Jeff's crotch (solved on Jeff's posed mesh, contact frame 18), pulls the arm straight
# back and steps away to his spot, smug. Jeff stands until the hit, jolts, clamps both hands to his crotch only once the
# fist has gone, drops to his knees and falls on his face (build_jeff.py groin_hit's poses); the game holds the end.
if want("duo_punch"):
    H = 18
    # Jeff waits for what he thinks is another grope, pin-up style: turned to Patrick, heel popped, far fist on his hip,
    # near hand behind his head, its elbow up above where Patrick's head comes in on the lunge (at his side it was hit)
    P.apply(P_DOWN)
    JP_PIN = grounded(J, merge(J_HIP_R, {"Root": [("Z", 16)], "hips": [("Y", -8)], "spine": [("Y", 4)], "head": [("Z", 14), ("Y", 10), ("X", -6)],
                                         "thigh.R": [("X", -4)], "shin.R": [("X", 50)], "foot.R": [("X", 25)], "cape.0": [("Y", -6)]}))
    JP_PIN, _, _ = solve_arm(J, JP_PIN, "L", lambda: J.posed("head", jh(0.09, 0.13, 1.8)), avoid_of((P, None), (J, "L")), out=0.32)
    # v38: his hand comes up in front of his chest first (swung out sideways it went through Patrick, taller now)
    JP_MID, _, _ = solve_arm(J, JP_PIN, "L", lambda: J.posed("chest", (0.08, -0.3, 1.4)), avoid_of((P, None), (J, "L")), out=0.1, front=0.6)
    J.apply(JP_PIN)
    tgt, surf = touch(J, "hips", (0.0, -0.08, 0.88), (0.15, 1, -0.1), P.hand_off + 0.035)  # the front of his crotch (v38: +2 cm)
    print("   punch target", tuple(round(x, 3) for x in surf))
    # the fist is solved clear of Jeff; clear of Patrick's own body too left no room (each alone did), so his own legs,
    # head and tail are measured instead: the shallowest lunge whose fist lands without the arm through them
    own = lambda b: b.startswith(("head", "hips", "thigh", "shin", "foot", "tail"))
    arm = lambda b: b in ("upperarm.R", "forearm.R", "hand.R")
    best = None
    for dx, db in ((-0.2, -0.14), (-0.24, -0.17), (-0.27, -0.2), (-0.3, -0.22)):
        base = p_grope_base({"_root": (dx, 0, db), "chest": [("Z", -12)], "thigh.R": [("X", -22)], "shin.R": [("X", 18)], "thigh.L": [("X", 10)],
                             "upperarm.L": [("Y", -25), ("X", 10)], "forearm.L": [("Y", -50)]})
        pose, sol, miss = solve_arm(P, base, "R", tgt, avoid_of((J, None)), back=0.1)
        P.apply(pose)
        self_hit = len(P.bvh(arm)[0].overlap(P.bvh(own)[0]))
        print("   punch lunge %.2f %.2f miss %.3f own-body tris %d" % (dx, db, miss, self_hit))
        score = miss + 0.002 * self_hit
        if best is None or score < best[0] - 0.005: best = (score, base, pose, sol)
        if miss < 0.025 and self_hit == 0: break
    _, PU_HIT_B, PU_HIT, psol = best
    # v38: the fist comes in straight from the front for the last 2 frames (the swing from the hip crossed his thigh)
    PU_PRE, _, _ = solve_arm(P, PU_HIT_B, "R", touch(J, "hips", (0.0, -0.08, 0.88), (0.15, 1, -0.1), P.hand_off + 0.1)[0], avoid_of((J, None)), back=0.1)
    PU_WIND_B = grounded(P, merge(PU_HIT_B, {"_root": (-0.04, 0, -0.06), "Root": [("Z", -10)], "chest": [("Z", 18)], "spine": [("X", 2)],
                                             "thigh.R": [("X", -10)], "shin.R": [("X", 12)], "tail": [("Z", -15)]}))   # winds up on the spot, then lunges
    PU_WIND, _, _ = solve_arm(P, PU_WIND_B, "R", lambda: P.posed("hips", pat_pt("hips", -0.14, -0.2, 0.8)), avoid_of((J, None)))   # fist drawn in front of his hip
    # Jeff's fall, from build_jeff.py groin_hit (same pose convention): the jolt keeps his arms where they were and his
    # fold small until Patrick has hopped back; then his hands come down his front (chest, then crotch) and clamp
    JH_BASE = grounded(J, {"hips": [("X", -10)], "spine": [("X", 22)], "chest": [("X", 18)], "neck": [("X", -14)], "head": [("X", -8)],
                           "thigh.L": [("Y", 10), ("X", -10)], "thigh.R": [("Y", -10), ("X", -10)], "shin.L": [("X", 20)], "shin.R": [("X", 20)],
                           "hat": [("X", -16)], "cape.0": [("X", 14)], "_root": (0, 0, 0.05)})
    pin_arms = {k: v for k, v in JP_PIN.items() if k.startswith(("upperarm.", "forearm."))}
    JH_JOLT = grounded(J, merge(JH_BASE, {"spine": [("X", 10)], "chest": [("X", 8)], "neck": [("X", -20)], "_root": (0, 0, 0.08)}, pin_arms))
    JH_DROP, dl, _ = solve_arm(J, JH_BASE, "L", lambda: J.posed("chest", (0.07, -0.24, 1.2)), out=0.1, front=0.5)
    JH_DROP, dr, _ = solve_arm(J, JH_DROP, "R", lambda: J.posed("chest", (-0.07, -0.24, 1.2)), out=0.1, front=0.5)
    JH, _, _ = solve_arm(J, JH_BASE, "L", lambda: J.posed("hips", (0.04, -0.17, 0.92)), out=0.12, front=0.5, near=dl)
    JH, _, _ = solve_arm(J, JH, "R", lambda: J.posed("hips", (-0.04, -0.17, 0.92)), out=0.12, front=0.5, near=dr)
    JH_KNEEL = grounded(J, merge(JH, {"thigh.L": [("Y", 6), ("X", -55)], "thigh.R": [("Y", -6), ("X", -55)], "shin.L": [("X", 120)], "shin.R": [("X", 120)],
                                      "foot.L": [("X", 40)], "foot.R": [("X", 40)], "spine": [("X", 30)], "chest": [("X", 20)]}))
    JH_KNEEL2 = grounded(J, merge(JH_KNEEL, {"spine": [("X", 36)]}))
    JH_DOWN = grounded(J, merge(JH_KNEEL, {"Root": [("X", 75)], "neck": [("X", -30)], "head": [("Z", 60)], "hat": [("X", 40), ("Y", 20)],
                                           "cape.0": [("X", -15)], "cape.1": [("X", -12)], "_root": (0, 0, -0.1)}))
    JH_DOWN2 = grounded(J, merge(JH_DOWN, {"Root": [("X", 72)]}))
    J.apply(JH_JOLT)
    PU_SMUG = grounded(P, {"_root": (0.06, 0, 0.02), "Root": [("Z", -10)], "chest": [("X", -8)], "head": [("Z", -25), ("X", 14)],
                           "upperarm.R": [("Y", -28), ("X", 12)], "forearm.R": [("Y", -10)], "upperarm.L": [("Y", -25), ("X", 10)], "forearm.L": [("Y", -50)],
                           "tail": [("Z", 15)], "tail_tip": [("Z", 10)]})
    PU_HOP, _, _ = solve_arm(P, PU_SMUG, "R", lambda: P.posed("chest", pat_pt("chest", -0.12, -0.3, 0.9)), avoid_of((J, None)))   # v38: 0.9, was 1.0
    P_OFF = grounded(P, merge(P_DOWN, {"_root": (0.04, 0, 0)}))       # v38: a step off the hold, clear of Jeff's rising arm   # hops back, fist to his chest
    E = H + 59
    pair("duo_punch",
         j_in() + [(9, JP_MID), (12, JP_PIN), (H, JP_PIN), (H + 3, JH_JOLT), (H + 10, JH_DROP), (H + 14, JH), (H + 22, JH_KNEEL), (H + 30, JH_KNEEL2), (H + 42, JH_DOWN), (H + 48, JH_DOWN2), (E, JH_DOWN)],
         [(0, GP), (2, GP_PULL[0]), (4, GP_PULL[1]), (7, P_OFF), (12, PU_WIND), (14, PU_WIND), (H - 2, PU_PRE), (H, PU_HIT), (H + 1, PU_HIT), (H + 3, PU_WIND), (H + 7, PU_HOP), (H + 12, PU_SMUG), (E, PU_SMUG)],   # v38: out before Jeff's jolt
         hits=[H], allow=[("hips", "hand.R"), ("thigh", "hand.R")])

# ---- Jeff alone (no partner near): vogue (A0 "gay") and thrust (C0 "wants to bate")
if want("vogue"):
    V_HANDS = grounded(J, {"hips": [("Y", 8)], "spine": [("Y", -4)], "thigh.R": [("Y", -6)], "shin.R": [("X", 25)], "head": [("Z", -15), ("X", -8)]})
    V_HANDS, _, _ = solve_arm(J, V_HANDS, "L", lambda: J.posed("head", jh(0.17, -0.06, 1.76)), out=0.2)        # framing his face
    V_HANDS, _, _ = solve_arm(J, V_HANDS, "R", lambda: J.posed("head", jh(-0.03, -0.17, 1.58)), out=0.15)      # under his chin
    V_HANDS2 = grounded(J, add(V_HANDS, {"head": [("Z", 25)], "hips": [("Y", -14)], "spine": [("Y", 8)]}))
    V_STRIKE = grounded(J, merge(J_HIP_R, {"upperarm.L": [("Y", -165)], "forearm.L": [("Y", -10)], "head": [("Z", 22), ("X", -10)],
                                           "hips": [("Y", -10)], "spine": [("Y", 6)], "thigh.R": [("Y", -10), ("X", -8)], "shin.R": [("X", 40)], "foot.R": [("X", 25)],
                                           "cape.0": [("Y", 18)], "cape.1": [("Y", 10)]}))
    V_DIP = grounded(J, {"spine": [("X", -10)], "chest": [("X", -10)], "neck": [("X", -6)], "head": [("X", -14), ("Z", 10)],
                         "upperarm.L": [("Y", -85), ("X", -10)], "upperarm.R": [("Y", 85), ("X", -10)], "forearm.L": [("Y", -20)], "forearm.R": [("Y", 20)],
                         "thigh.L": [("X", -32)], "thigh.R": [("X", -32)], "shin.L": [("X", 55)], "shin.R": [("X", 55)], "cape.0": [("X", 25)]})
    solo(J, "vogue", [(0, J0), (6, V_HANDS), (11, V_HANDS2), (16, V_STRIKE), (26, V_STRIKE), (31, V_DIP), (38, V_DIP), (46, J0)], hits=[16])
if want("thrust"):
    T_BASE = grounded(J, {"thigh.L": [("X", -15), ("Y", -6)], "thigh.R": [("X", -15), ("Y", 6)], "shin.L": [("X", 25)], "shin.R": [("X", 25)],
                          "head": [("X", -8)], "cape.0": [("X", 6)]})
    T_BASE, _, _ = solve_arm(J, T_BASE, "L", lambda: J.posed("head", jh(0.09, 0.13, 1.8)), out=0.32)          # hands behind his head
    T_BASE, _, _ = solve_arm(J, T_BASE, "R", lambda: J.posed("head", jh(-0.09, 0.13, 1.8)), out=0.32)
    T_IN = grounded(J, add(T_BASE, {"_root": (0, 0, -0.09), "hips": [("X", -10)], "spine": [("X", -8)], "chest": [("X", -5)], "thigh.L": [("X", 8)], "thigh.R": [("X", 8)],
                                    "cape.0": [("X", 14)]}))
    T_OUT = grounded(J, add(T_BASE, {"_root": (0, 0, 0.03), "hips": [("X", 8)], "spine": [("X", 4)]}))
    solo(J, "thrust", [(0, J0), (6, T_BASE), (9, T_IN), (12, T_OUT), (15, T_IN), (18, T_OUT), (21, T_IN), (24, T_OUT), (27, T_IN), (32, T_BASE), (40, J0)],
         hits=[9, 15, 21, 27])

# ---- v52 (Greg, user: "It also would not give the glute bones justice if he doesn't do a twerk"; "Jeff is also more
# reckless and should do some crazy moves to match"): two solo showcase clips for Jeff's verse C break.
# twerk (50 frames = 4 beats at 110 step grid): turns his back to us, flings the cape aside (it would otherwise hide
# the whole seat), fists on his hips, wide squat, four hard hip bounces (down on the beat, up on the "&", alternating
# a little side sway so it is not a piston), then peels back round.
# spin_drop (66 frames): wind-up, helicopter spin with arms out and one knee up, tips over flat onto his back (death-drop
# beat), then rolls up through a crouch with a ta-da. Both are single solos, no partner near (verse C keeps them apart).
if want("twerk"):
    # v52a: his rainbow cape hangs straight down the back and hides the whole seat, so the cape is flung hard over to
    # his right (as in duo_spank_pj's J_POP) and the hands are planted on his hips (J_HIP_L/R): fists on the hips keep
    # the arms off the silhouette and let the glutes read. Straight back to camera (Root Z 180), wide squat, hips hinge
    # and bounce while shoulders stay fairly quiet; alternating side tilt keeps it from looking like a piston.
    TW_CAPE = {"cape.0": [("Y", 125), ("X", 8)], "cape.1": [("Y", 24)], "cape.2": [("Y", 16)]}
    TW_BASE = merge(J_HIP_L, J_HIP_R, TW_CAPE, {"Root": [("Z", 180)], "hips": [("X", 30)], "spine": [("X", 10)],
                  "chest": [("X", -2)], "neck": [("X", -8)], "head": [("X", -12)], "hat": [("X", -4)]})
    TW_DOWN = grounded(J, merge(TW_BASE, {"hips": [("X", 46)], "spine": [("X", 14)], "chest": [("X", -2)],
                                           "thigh.L": [("X", -58), ("Y", -10)], "thigh.R": [("X", -58), ("Y", 10)],
                                           "shin.L": [("X", 86)], "shin.R": [("X", 86)], "foot.L": [("X", -22)], "foot.R": [("X", -22)],
                                           "neck": [("X", -10)], "head": [("X", -18)], "hat": [("X", 12)]}))
    TW_UP = grounded(J, merge(TW_BASE, {"hips": [("X", 30), ("Y", -10)], "spine": [("X", 6), ("Y", 8)], "chest": [("X", -2), ("Y", 5)],
                                         "thigh.L": [("X", -38), ("Y", -8)], "thigh.R": [("X", -42), ("Y", 12)],
                                         "shin.L": [("X", 56)], "shin.R": [("X", 62)], "foot.L": [("X", -14)], "foot.R": [("X", -16)],
                                         "head": [("X", -10), ("Z", -12), ("Y", 6)]}))
    TW_UP2 = merge(mirror(TW_UP), TW_CAPE)        # mirror flips the cape side; keep it flung to the same side
    TW_DEEP = add(TW_DOWN, {"hips": [("X", 5)], "spine": [("X", 3)], "chest": [("X", 2)],
                            "thigh.L": [("X", -6)], "thigh.R": [("X", -6)], "shin.L": [("X", 10)], "shin.R": [("X", 10)],
                            "foot.L": [("X", -4)], "foot.R": [("X", -4)], "head": [("X", -4)], "hat": [("X", 4)]})
    TW_PRE = grounded(J, merge(J0, {"Root": [("Z", 90)], "hips": [("X", 12)], "spine": [("X", 4)], "thigh.L": [("X", -22), ("Y", -6)],
                                     "thigh.R": [("X", -22), ("Y", 6)], "shin.L": [("X", 36)], "shin.R": [("X", 36)],
                                     "foot.L": [("X", -12)], "foot.R": [("X", -12)], "upperarm.L": [("Y", -72)], "upperarm.R": [("Y", 72)],
                                     "forearm.L": [("Y", -8)], "forearm.R": [("Y", 8)], "cape.0": [("Y", 10)]}))
    TW_OUT = grounded(J, merge(TW_PRE, {"Root": [("Z", 270)]}))
    TW_END = grounded(J, merge(J0, {"Root": [("Z", 360)]}))
    PLANT_OPTS["twerk"] = {"exempt": True}     # the spin-in/out turns the Root, so world foot anchors would twist the legs
    solo(J, "twerk", [(0, J0), (4, TW_PRE), (8, TW_UP), (12, TW_DOWN), (17, TW_UP2), (21, TW_DOWN),
                      (26, TW_UP), (30, TW_DOWN), (35, TW_UP2), (39, TW_DEEP), (43, TW_UP2),
                      (46, TW_OUT), (50, TW_END)], hits=[12, 21, 30, 39])
if want("spin_drop"):
    # v53a: raw poses (no grounded()/plant_pose _q). grounded() planted the legs of the lying-back pose, which lifted
    # the hips/torso into a bridge above the deck; ground_action alone grounds the lowest vertex every frame.
    def sd(extra, lift=0.0): return merge({"Root": [("Z", 0)]}, extra)
    SD_WIND = sd({"Root": [("Z", -35)], "hips": [("X", 18)], "spine": [("X", 16)], "chest": [("X", 8)], "neck": [("X", -8)],
                  "head": [("X", -6), ("Z", 20)], "thigh.L": [("X", -28), ("Y", -4)], "thigh.R": [("X", -28), ("Y", 4)],
                  "shin.L": [("X", 46)], "shin.R": [("X", 46)], "foot.L": [("X", -18)], "foot.R": [("X", -18)],
                  "upperarm.L": [("X", -25), ("Y", -20)], "forearm.L": [("X", -80)], "upperarm.R": [("X", 25), ("Y", 20)],
                  "forearm.R": [("X", -80)], "cape.0": [("X", 12)], "hat": [("X", -6)]})
    SD_SPIN = {"Root": [("X", -6)], "hips": [("X", 4)], "spine": [("X", -4)], "chest": [("X", -4)], "neck": [("X", 4)],
               "head": [("X", -6), ("Z", 18)], "thigh.L": [("X", -8)], "shin.L": [("X", 10)], "foot.L": [("X", 4)],
               "thigh.R": [("X", -52), ("Y", 6)], "shin.R": [("X", 72)], "foot.R": [("X", 18)],
               "upperarm.L": [("Y", -88)], "upperarm.R": [("Y", 88)], "forearm.L": [("Y", -8)], "forearm.R": [("Y", 8)],
               # v53a: the old Y-twists (18/14/18) wrapped the cape through the waist/knees while the Root spun;
               # a plain trailing X billow keeps it as one clean cloth behind him through the turn.
               "cape.0": [("X", 16)], "cape.1": [("X", 9)], "cape.2": [("X", 5)], "hat": [("X", -8), ("Y", 6)]}
    def sd_spin(z): return merge(SD_SPIN, {"Root": [("X", -6), ("Z", z)]})
    SD_TIP = sd({"Root": [("X", -30)], "hips": [("X", 10)], "spine": [("X", -8)], "chest": [("X", -6)], "neck": [("X", 6)],
                 "head": [("X", -10)], "thigh.L": [("X", -40), ("Y", -6)], "thigh.R": [("X", -46), ("Y", 8)],
                 "shin.L": [("X", 66)], "shin.R": [("X", 72)], "foot.L": [("X", -10)], "foot.R": [("X", -10)],
                 "upperarm.L": [("Y", -135)], "upperarm.R": [("Y", 135)], "forearm.L": [("Y", -12)], "forearm.R": [("Y", 12)],
                 "cape.0": [("X", -10)], "hat": [("X", -12)]}, lift=0.03)
    SD_BACK = sd({"Root": [("X", -90)], "hips": [("X", -8)], "spine": [("X", -4)], "chest": [("X", -4)], "neck": [("X", -8)],
                  "head": [("X", -6)], "thigh.L": [("X", 14), ("Y", -14)], "thigh.R": [("X", -30), ("Y", 10)], "shin.L": [("X", 10)],
                  "shin.R": [("X", 58)], "foot.L": [("X", 8)], "foot.R": [("X", 6)],
                  "upperarm.L": [("Y", -68), ("X", -35)], "forearm.L": [("Y", -30)], "upperarm.R": [("Y", 76), ("X", 30)],
                  "forearm.R": [("Y", 24)], "cape.0": [("Y", 80), ("X", 10)], "cape.1": [("Y", 28)], "cape.2": [("Y", 16)],
                  "hat": [("X", -20)]}, lift=0.015)
    SD_BACK2 = add(SD_BACK, {"thigh.L": [("X", 8)], "thigh.R": [("X", 10)], "shin.R": [("X", -12)], "head": [("X", 8)],
                             "upperarm.L": [("Y", 8)], "upperarm.R": [("Y", -8)]})     # a little ground squash after the slam
    SD_KNEES = sd({"Root": [("X", -40)], "hips": [("X", 18)], "spine": [("X", 30)], "chest": [("X", 18)], "neck": [("X", -18)],
                   "head": [("X", 10)], "thigh.L": [("X", -96), ("Y", -8)], "thigh.R": [("X", -96), ("Y", 8)],
                   "shin.L": [("X", 116)], "shin.R": [("X", 116)], "foot.L": [("X", 30)], "foot.R": [("X", 30)],
                   "upperarm.L": [("X", -55), ("Y", -18)], "upperarm.R": [("X", -55), ("Y", 18)],
                   "forearm.L": [("X", -20)], "forearm.R": [("X", -20)], "cape.0": [("X", 30)]})
    SD_CROUCH = sd({"hips": [("X", 10)], "spine": [("X", 34)], "chest": [("X", 22)], "neck": [("X", -18)], "head": [("X", 14)],
                    "thigh.L": [("X", -70), ("Y", -10)], "thigh.R": [("X", -70), ("Y", 10)], "shin.L": [("X", 108)],
                    "shin.R": [("X", 108)], "foot.L": [("X", -34)], "foot.R": [("X", -34)],
                    "upperarm.L": [("X", -40), ("Y", -22)], "upperarm.R": [("X", -40), ("Y", 22)],
                    "forearm.L": [("X", -25)], "forearm.R": [("X", -25)], "cape.0": [("X", 22)]})
    SD_TADA = {"Root": [("Z", 0)], "hips": [("Y", 8), ("Z", -8)], "spine": [("X", -6), ("Y", -6)],
                           "chest": [("X", -8), ("Z", 8)], "neck": [("X", 4)], "head": [("X", -8), ("Z", 16)],
                           "thigh.L": [("X", -8), ("Y", -4)], "thigh.R": [("X", -4), ("Y", 8)], "shin.L": [("X", 10)],
                           "shin.R": [("X", 18)], "foot.R": [("X", 16)],
                           "upperarm.L": [("Y", -150), ("X", -10)], "upperarm.R": [("Y", 125), ("X", 10)],
                           "forearm.L": [("Y", -14)], "forearm.R": [("Y", 18)],
                           "cape.0": [("Y", -14), ("X", 6)], "cape.1": [("Y", -8)], "hat": [("X", -10)]}
    PLANT_OPTS["spin_drop"] = {"exempt": True}
    # v54 (user: "the one where he falls backwards ... replace it with a backflip"; it was still the old fall in game):
    # after the spin he crouches, springs and turns a full backflip about his hips (tucked), lands in a crouch and stands
    # into SD_CROUCH -> tada. Root rides a parabola (air_arc), the turn is hips X (negative = head back)
    SDF_ARMS = {k: v for k, v in SD_SPIN.items() if k.startswith(("upperarm", "forearm", "cape", "hat"))}
    SDF_LEGS = {"crouch": {"thigh.L": [("X", -50)], "thigh.R": [("X", -50)], "shin.L": [("X", 85)], "shin.R": [("X", 85)], "foot.L": [("X", -30)], "foot.R": [("X", -30)]},
                "spring": {"thigh.L": [("X", -4)], "thigh.R": [("X", -4)], "shin.L": [("X", 6)], "shin.R": [("X", 6)], "foot.L": [("X", 35)], "foot.R": [("X", 35)]},
                "tuck": {"thigh.L": [("X", -115)], "thigh.R": [("X", -115)], "shin.L": [("X", 125)], "shin.R": [("X", 125)], "foot.L": [("X", 20)], "foot.R": [("X", 20)]},
                "open": {"thigh.L": [("X", -45)], "thigh.R": [("X", -45)], "shin.L": [("X", 60)], "shin.R": [("X", 60)], "foot.L": [("X", 25)], "foot.R": [("X", 25)]}}
    def sda(x, y, fx, fy=8):    # both arms: upperarm X (negative = forward), Y (+/- = out/up), forearm elbow bend
        return {"upperarm.L": [("X", x), ("Y", -y)], "upperarm.R": [("X", x), ("Y", y)],
                "forearm.L": [("X", fx), ("Y", -fy)], "forearm.R": [("X", fx), ("Y", fy)]}
    SDF_A = {"crouch": sda(55, 14, -15), "spring": sda(-18, 140, -6), "reach": sda(-30, 118, -10),
             "grab": sda(-72, 14, -35, 4), "out": sda(-5, 88, -6), "land": sda(-52, 16, -28)}
    def sdf(ang, legs, arms): return merge({"Root": [("Z", 0)]}, SDF_ARMS, SDF_A[arms], SDF_LEGS[legs], {"hips": [("X", ang)]} if ang else {})
    SDF = [(19, sd_spin(360)), (22, sdf(0, "crouch", "crouch")), (25, sdf(0, "spring", "spring")), (27, sdf(-75, "tuck", "reach")), (29, sdf(-150, "tuck", "grab")),
           (31, sdf(-225, "tuck", "grab")), (33, sdf(-295, "tuck", "grab")), (35, sdf(-340, "open", "out")), (37, sdf(-360, "crouch", "land")), (41, sdf(-360, "crouch", "land")),
           (48, SD_CROUCH), (56, SD_TADA), (66, J0)]
    act = key_action(J, "spin_drop", [(0, J0), (4, SD_WIND), (8, sd_spin(55)), (11, sd_spin(145)), (14, sd_spin(235)), (17, sd_spin(325))] + SDF)
    ground_action(J, act, None); air_arc(J, act, 25, 37, 0.5); plant_act(J, "spin_drop", act); finish(J)
    MOVES["spin_drop"] = {"who": "J", "len": round(66 / FPS, 3), "hit": [round(37 / FPS, 3)]}
    print("ACTION J spin_drop    frames 0-66")

# ---- Patrick alone: TURD TOSS (Wren v47, user: "Jeff shits should land on the stage, and Patrick throws the turds at
# the hero"). Research (docs/research/boss_hall.md): a stoop pick-up (hip hinge, knees soft) at arm's length with his
# head turned away in disgust, a hover and the pinch; up with the turd held out; then an underhand lob, which reads from
# the front (an overhand cock and release are foreshortened toward the camera): a slow wind-up swinging the arm back
# behind the hip with the knees bent (the telegraph), a fast swing through (passing pose, then the release, the hand
# forward and up), a follow-through up on his toes, and settle. Touches: the pinch (frame 21) and the release (57).
# His right hand is on -X (he faces -Y); the turd lies 0.4 m out to his right, 0.42 m ahead (boss.gd _pile_spot).
if want("throw"):
    px = P.rig.location.x
    def sa(base, tgt, **kw):
        """Patrick's right hand to tgt, the arm kept out of his own body as this base pose bends it"""
        P.apply(base)
        return solve_arm(P, base, "R", Vector(tgt), avoid_of((P, "R")), **kw)
    PT_RECOIL = grounded(P, {"chest": [("X", -8)], "head": [("X", -14)], "upperarm.R": [("Y", -10)]})
    # his shoulder is 1.15 m up and his arm reaches 0.56 m: a pure stoop leaves the hand at his knees, so he sinks into a
    # squat as he hinges (knees out, trunk past level), the free arm out for balance, head still turned away
    PT_REACH = grounded(P, {"Root": [("X", 30)], "spine": [("X", 42)], "chest": [("X", 30)], "neck": [("Z", 10), ("X", -20)], "head": [("Z", 55), ("X", -30)],
                            "thigh.L": [("X", -78), ("Z", -12)], "thigh.R": [("X", -74), ("Z", 12)], "shin.L": [("X", 112)], "shin.R": [("X", 108)],
                            "foot.L": [("X", -32)], "foot.R": [("X", -32)],
                            "upperarm.L": [("Y", -55), ("X", -20)], "forearm.L": [("Y", -40)], "tail": [("X", -15)]})
    PT_REACH, s_r, _ = sa(PT_REACH, (px - 0.4, -0.42, 0.11), out=0.12)
    PT_PINCH, s_p, _ = sa(PT_REACH, (px - 0.4, -0.43, 0.08), near=s_r)
    PT_UP = grounded(P, {"chest": [("X", -6)], "neck": [("Z", 10)], "head": [("Z", 55), ("X", -8)],
                         "upperarm.L": [("Y", -40)], "forearm.L": [("Y", -60)], "tail": [("Z", -10)]})
    PT_UP, s_u, _ = sa(PT_UP, (px - 0.45, -0.32, 0.9), out=0.15)          # held out at arm's length
    PT_UP2, _, _ = sa(add(PT_UP, {"chest": [("Z", 4)]}), (px - 0.47, -0.33, 0.93), near=s_u)   # a shudder
    # v51 (user: "He throws it like a girl. Have him throw it as a 115 mph fastball... don't make the wind up super realistic in
    # timing, just the motion"): an overhand pitch, in 9 frames from the held turd to the release. Haiku research (Chalmers 2017
    # review; Fleisig): leg lift with the trunk leaning back and the glove arm tucked, a stride onto a braced front leg, the
    # arm cocked with the elbow at shoulder height and the hand back and up (layback ~170 deg), the pelvis then the trunk open
    # and the arm whips through to a release over the front shoulder, the trunk flexed forward, then the arm sweeps across the
    # body to the opposite hip and the back leg swings up behind. His right arm is on -X, he faces -Y.
    PT_LIFT = grounded(P, {"spine": [("X", -8)], "chest": [("Z", -10)], "head": [("X", 4)],
                           "thigh.L": [("X", -72)], "shin.L": [("X", 85)], "thigh.R": [("X", -8)], "shin.R": [("X", 10)],
                           "upperarm.L": [("Y", -50)], "forearm.L": [("Y", -60)], "tail": [("Z", -20)]})
    PT_LIFT, s_li, _ = sa(PT_LIFT, (px - 0.14, -0.16, 1.12))               # the turd comes to his chest
    PT_COCK = grounded(P, {"spine": [("X", 4)], "chest": [("Z", -20), ("X", -8)], "head": [("X", 0)],
                           "thigh.L": [("X", -38)], "shin.L": [("X", 45)], "thigh.R": [("X", 10)], "shin.R": [("X", 16)],
                           "upperarm.L": [("Y", -75), ("X", -30)], "forearm.L": [("Y", -15)], "tail": [("Z", -30)]})
    PT_COCK, s_co, _ = sa(PT_COCK, (px - 0.52, 0.2, 1.38), near=s_li)        # elbow high, hand back and up: the layback
    PT_REL = grounded(P, {"spine": [("X", 28)], "chest": [("Z", 12), ("X", 8)], "head": [("X", -6)],
                          "thigh.L": [("X", -22)], "shin.L": [("X", 35)], "thigh.R": [("X", 10)], "shin.R": [("X", 18)],
                          "upperarm.L": [("Y", -30)], "forearm.L": [("Y", -100)], "tail": [("Z", 28)]}, lift=0.02)
    PT_REL, s_rl, _ = sa(PT_REL, (px - 0.3, -0.46, 1.5), near=s_co)         # let go over the front shoulder
    PT_FOL = grounded(P, {"spine": [("X", 40)], "chest": [("Z", 16), ("X", 8)], "head": [("X", -14)],
                          "thigh.L": [("X", -22)], "shin.L": [("X", 16)], "thigh.R": [("X", 8)], "shin.R": [("X", 22)],
                          "upperarm.L": [("Y", -30)], "forearm.L": [("Y", -90)], "tail": [("Z", 35)]}, lift=0.03)
    PT_FOL, _, _ = sa(PT_FOL, (px - 0.2, -0.4, 0.9), near=s_rl)          # across the body to the far hip
    PT_FOL2, _, _ = sa(add(PT_FOL, {"spine": [("X", -4)]}), (px - 0.2, -0.38, 0.92), near=s_rl)
    solo(P, "throw", [(0, P0), (6, PT_RECOIL), (16, PT_REACH), (19, PT_REACH), (21, PT_PINCH), (24, PT_PINCH), (33, PT_UP), (37, PT_UP2),
                      (41, PT_UP), (45, PT_LIFT), (48, PT_COCK), (50, PT_REL), (54, PT_FOL), (62, PT_FOL2), (72, P0)], hits=[21, 50])

# ---- v51 (user: "Jeff... should be frolicking around the stage... They don't just need to stay in the middle"; "I want it to
# look good"): travelling loops for the free stretches of the song, played while boss.gd slides them across the stage (the
# feet are not planted: walk is exempt the same way). All 32 frames = two beats at 110 bpm, one step a beat, key every 8 frames, the
# second half the mirror of the first. Haiku/Sonnet research found few sourced angles for these (walk and rope-skipping
# baselines only), so the numbers are estimates tuned by eye on the contact sheet: frolic (a skip: contact, compress, push
# off with the other knee driving up, air; arms opposite, head tossed, cape and hat lagging), sashay (crossover catwalk,
# hip sway, one arm flowing), waddle and stomp (Patrick: weight rolling side to side; knee-high flat-footed stomps)
for _n in ("frolic", "sashay", "waddle", "stomp"): PLANT_OPTS[_n] = {"exempt": True}
J_LOOPS.update({"frolic", "sashay", "waddle", "stomp"})
if want("frolic"):
    def sk(base, lift=0.0): return grounded(J, base, lift=lift)
    SK0 = sk({"thigh.R": [("X", -34)], "shin.R": [("X", 8)], "foot.R": [("X", -10)],
              "thigh.L": [("X", 22)], "shin.L": [("X", 42)], "foot.L": [("X", 30)],
              "upperarm.L": [("X", -45)], "forearm.L": [("X", -55)], "upperarm.R": [("X", 38)], "forearm.R": [("X", -30)],
              "hips": [("Z", 6)], "chest": [("Z", -8)], "spine": [("Z", -3)], "head": [("X", -3), ("Y", 4)],
              "cape.0": [("X", 14)], "cape.1": [("X", 10)], "cape.2": [("X", 6)], "hat": [("X", 2)]})
    SK4 = sk({"thigh.R": [("X", -26)], "shin.R": [("X", 40)], "foot.R": [("X", 0)],
              "thigh.L": [("X", 14)], "shin.L": [("X", 60)], "foot.L": [("X", 28)],
              "upperarm.L": [("X", -30)], "forearm.L": [("X", -50)], "upperarm.R": [("X", 24)], "forearm.R": [("X", -26)],
              "hips": [("Z", 4)], "chest": [("Z", -5), ("X", 6)], "spine": [("X", 6)], "head": [("X", 4)],
              "cape.0": [("X", 20)], "cape.1": [("X", 14)], "cape.2": [("X", 10)], "hat": [("X", 4)], "_root": (0, -0.03, 0)})
    SK8 = sk({"thigh.R": [("X", 8)], "shin.R": [("X", 6)], "foot.R": [("X", 34)],
              "thigh.L": [("X", -58)], "shin.L": [("X", 85)], "foot.L": [("X", 10)],
              "upperarm.L": [("X", 22)], "forearm.L": [("X", -22)], "upperarm.R": [("X", -42)], "forearm.R": [("X", -52)],
              "hips": [("Z", -2)], "chest": [("Z", 4), ("X", -4)], "spine": [("Z", 3)], "head": [("X", -8), ("Y", -3)],
              "cape.0": [("X", 4)], "cape.1": [("X", 8)], "cape.2": [("X", 12)], "hat": [("X", -6)]}, lift=0.05)
    SK12 = sk({"thigh.R": [("X", 18)], "shin.R": [("X", 38)], "foot.R": [("X", 25)],
               "thigh.L": [("X", -68)], "shin.L": [("X", 72)], "foot.L": [("X", 14)],
               "upperarm.L": [("X", 32)], "forearm.L": [("X", -25)], "upperarm.R": [("X", -55)], "forearm.R": [("X", -60)],
               "hips": [("Z", -6)], "chest": [("Z", 8), ("X", -6)], "spine": [("Z", 4)], "head": [("X", -10), ("Y", -4)],
               "cape.0": [("X", -8)], "cape.1": [("X", -4)], "cape.2": [("X", 6)], "hat": [("X", -8)]}, lift=0.08)
    solo(J, "frolic", [(0, SK0), (4, SK4), (8, SK8), (12, SK12), (16, mirror(SK0)), (20, mirror(SK4)), (24, mirror(SK8)),
                       (28, mirror(SK12)), (32, SK0)],
         lift=lambda f: 0.10 * math.sin(math.pi * ((f % 16) - 7) / 8.0) if 7 <= (f % 16) <= 15 else 0.0)
if want("sashay"):
    SA0 = grounded(J, {"thigh.R": [("X", -26), ("Y", -10)], "shin.R": [("X", 4)], "foot.R": [("X", -8)],
                       "thigh.L": [("X", 14), ("Y", -6)], "shin.L": [("X", 20)], "foot.L": [("X", 26)],
                       "upperarm.L": [("X", -22), ("Y", 20)], "forearm.L": [("X", -50)], "upperarm.R": [("X", 18), ("Y", -25)], "forearm.R": [("X", -30)],
                       "hips": [("Y", 8), ("Z", 8)], "chest": [("Z", -10), ("Y", -6)], "spine": [("Z", -4)], "head": [("Y", -5), ("X", -4)],
                       "cape.0": [("X", 12)], "cape.1": [("X", 8)], "cape.2": [("X", 2)]})
    SA4 = grounded(J, {"thigh.R": [("X", -18), ("Y", -8)], "shin.R": [("X", 22)], "foot.R": [("X", 0)],
                       "thigh.L": [("X", 6), ("Y", -4)], "shin.L": [("X", 40)], "foot.L": [("X", 28)],
                       "upperarm.L": [("X", -16), ("Y", 18)], "forearm.L": [("X", -48)], "upperarm.R": [("X", 10), ("Y", -22)], "forearm.R": [("X", -26)],
                       "hips": [("Y", 5), ("Z", 5)], "chest": [("Z", -6), ("Y", -4)], "head": [("X", 2)],
                       "cape.0": [("X", 16)], "cape.1": [("X", 10)], "cape.2": [("X", 6)], "_root": (0, -0.02, 0)})
    SA8 = grounded(J, {"thigh.R": [("X", -2), ("Y", -6)], "shin.R": [("X", 6)], "foot.R": [("X", 4)],
                       "thigh.L": [("X", -20), ("Y", 0)], "shin.L": [("X", 58)], "foot.L": [("X", 10)],
                       "upperarm.L": [("X", -4), ("Y", 22)], "forearm.L": [("X", -46)], "upperarm.R": [("X", 0), ("Y", -26)], "forearm.R": [("X", -24)],
                       "hips": [("Y", -4), ("Z", 0)], "chest": [("Z", 0), ("X", -3)], "head": [("Y", 0)],
                       "cape.0": [("X", 18)], "cape.1": [("X", 8)], "cape.2": [("X", 10)]})
    SA12 = grounded(J, {"thigh.R": [("X", 10), ("Y", -4)], "shin.R": [("X", 6)], "foot.R": [("X", 22)],
                        "thigh.L": [("X", -32), ("Y", 4)], "shin.L": [("X", 22)], "foot.L": [("X", -4)],
                        "upperarm.L": [("X", 10), ("Y", 20)], "forearm.L": [("X", -46)], "upperarm.R": [("X", -12), ("Y", -24)], "forearm.R": [("X", -28)],
                        "hips": [("Y", -8), ("Z", -4)], "chest": [("Z", 6), ("Y", 4)], "head": [("Y", 5), ("X", -5)],
                        "cape.0": [("X", 10)], "cape.1": [("X", 12)], "cape.2": [("X", 4)], "_root": (0, -0.01, 0)})
    solo(J, "sashay", [(0, SA0), (8, SA4), (16, mirror(SA0)), (24, mirror(SA4)), (32, SA0)])
if want("waddle"):
    WA0 = grounded(P, {"hips": [("Z", -18)], "spine": [("Z", 14)], "chest": [("Z", 8)], "head": [("Z", -12), ("X", 3)],
                       "thigh.L": [("X", -8), ("Z", -14)], "shin.L": [("X", 20)], "foot.L": [("X", -6)],
                       "thigh.R": [("X", -26), ("Z", 20)], "shin.R": [("X", 54)], "foot.R": [("X", -10)],
                       "upperarm.L": [("X", 14)], "upperarm.R": [("X", -18)], "tail": [("Z", 22)], "tail_tip": [("X", -8)],
                       "_root": (-0.05, 0, 0)}, lift=0.01)
    WA8 = grounded(P, {"hips": [("Z", 0)], "spine": [("Z", 0)], "head": [("X", 8)],
                       "thigh.L": [("X", 0), ("Z", -6)], "shin.L": [("X", 8)], "foot.L": [("X", 0)],
                       "thigh.R": [("X", -14), ("Z", 10)], "shin.R": [("X", 34)], "foot.R": [("X", -6)],
                       "upperarm.L": [("X", 0)], "upperarm.R": [("X", 0)], "tail": [("Z", 0)], "tail_tip": [("X", 4)], "_root": (0, 0.02, 0)})
    solo(P, "waddle", [(0, WA0), (8, WA8), (16, mirror(WA0)), (24, mirror(WA8)), (32, WA0)])
if want("stomp"):
    SM0 = grounded(P, {"hips": [("Z", -4)], "spine": [("X", 6)], "head": [("X", 4)],
                       "thigh.R": [("X", -20)], "shin.R": [("X", 8)], "foot.R": [("X", -4)],
                       "thigh.L": [("X", 12)], "shin.L": [("X", 26)], "foot.L": [("X", 10)],
                       "upperarm.L": [("X", -40)], "forearm.L": [("X", -50)], "upperarm.R": [("X", 30)], "forearm.R": [("X", -20)],
                       "tail": [("Z", 10)], "_root": (0, -0.02, 0)})
    SM8 = grounded(P, {"hips": [("Z", 4)], "spine": [("X", 2)], "head": [("X", 0)],
                       "thigh.R": [("X", 4)], "shin.R": [("X", 10)], "foot.R": [("X", 14)],
                       "thigh.L": [("X", -85)], "shin.L": [("X", 100)], "foot.L": [("X", 20)],
                       "upperarm.L": [("X", 30)], "forearm.L": [("X", -20)], "upperarm.R": [("X", -40)], "forearm.R": [("X", -50)],
                       "tail": [("Z", -8)]})
    solo(P, "stomp", [(0, SM0), (8, SM8), (16, mirror(SM0)), (24, mirror(SM8)), (32, SM0)])

# ================================================================ DANCE LOOP LIBRARY (v53, Greg)
# Research (docs/research/boss_dance.md): walking reads as walking because the body stays upright, parallel-footed and
# swings its arms naturally; dance travel reads when the facing stays front while the feet step-touch/cross/kick on the
# beat, arms make shapes above the waist, hips counter the torso and the body dips/rises. These loops are the vocabulary
# used by boss.gd's dance-travel system and solo breaks. All are 50 frames = four 0.42 s beats (the same beat grid as
# duo_groove); feet are exempt from world pinning because the loop travels (Root x is only the weight-shift sway).
def _dk(who, items):
    """Add each character's secondary motion (Jeff's cape/hat, Patrick's fifth arm/tail) to a list of (frame, pose, sway)."""
    out = []
    for f, p, sw in items:
        q = dict(p)
        if who == "J":
            q["cape.0"] = [("X", 6 + 4 * abs(sw)), ("Y", 4 * sw)]
            q["cape.1"] = [("X", 4), ("Y", 2 * sw)]
            q["hat"] = [("X", -3), ("Y", -2 * sw)]
        else:
            q["tail"] = [("Z", 18 * sw), ("X", -5)]
            q["tail_tip"] = [("X", 6), ("Z", 8 * sw)]
        out.append((f, q))
    return out

# ---- grapevine: a 4-count side-step/cross/touch facing front. Arm punches alternate with a hip pop, a dip on the "&",
# a "both arms up" V on the touch count, then a small knee dip into the next step. Mirrored clip travels the other way.
GV_R = {"hips": [("Y", -9), ("Z", 7)], "spine": [("Z", -5), ("X", 2)], "chest": [("Y", 6), ("Z", 2)],
        "neck": [("Y", -3)], "head": [("Y", -6), ("Z", 5)],
        "thigh.L": [("Z", -6), ("X", -16), ("Y", 14)], "shin.L": [("X", 33)], "foot.L": [("X", -16), ("Z", 2)],
        "thigh.R": [("Z", 4), ("X", -19), ("Y", 10)], "shin.R": [("X", 46)], "foot.R": [("X", -28), ("Z", -6)],
        "upperarm.L": [("Y", -138), ("X", -6)], "forearm.L": [("Y", -8)], "hand.L": [("Y", -6)],
        "upperarm.R": [("Y", 10), ("X", -15)], "forearm.R": [("Y", -75)], "_root": (0.05, 0, 0)}
GV_DIP = {"hips": [("Y", -8), ("Z", 5), ("X", 3)], "spine": [("Z", -4), ("X", 5)], "chest": [("Y", 5), ("X", 2)],
          "neck": [("X", 2)], "head": [("Y", -4), ("X", 2)],
          "thigh.L": [("Z", -5), ("X", -26), ("Y", 12)], "shin.L": [("X", 48)], "foot.L": [("X", -22), ("Z", 2)],
          "thigh.R": [("Z", 3), ("X", -30), ("Y", 9)], "shin.R": [("X", 62)], "foot.R": [("X", -30), ("Z", -4)],
          "upperarm.L": [("Y", -115), ("X", -8)], "forearm.L": [("Y", -35)], "hand.L": [("Y", -6)],
          "upperarm.R": [("Y", 12), ("X", -18)], "forearm.R": [("Y", -70)], "_root": (0.055, 0, 0)}
GV_UP = {"hips": [], "spine": [("X", 2)], "chest": [("X", -1)], "head": [("X", -4)],
         "thigh.L": [("Z", -2), ("X", -22), ("Y", 8)], "shin.L": [("X", 44)], "foot.L": [("X", -20)],
         "thigh.R": [("Z", 2), ("X", -22), ("Y", 8)], "shin.R": [("X", 44)], "foot.R": [("X", -20)],
         "upperarm.L": [("Y", -136), ("X", -8)], "forearm.L": [("Y", -8)], "hand.L": [("Y", -6)],
         "upperarm.R": [("Y", 136), ("X", -8)], "forearm.R": [("Y", 8)], "hand.R": [("Y", 6)], "_root": (0, 0, 0)}
GV_DOWN = {"hips": [("X", 4)], "spine": [("X", 5)], "chest": [("X", 2)], "head": [("X", 3)],
           "thigh.L": [("Z", -4), ("X", -32), ("Y", 10)], "shin.L": [("X", 58)], "foot.L": [("X", -26)],
           "thigh.R": [("Z", 4), ("X", -32), ("Y", 10)], "shin.R": [("X", 58)], "foot.R": [("X", -26)],
           "upperarm.L": [("Y", -132), ("X", -8)], "forearm.L": [("Y", -26)], "upperarm.R": [("Y", 132), ("X", -8)],
           "forearm.R": [("Y", 26)], "_root": (0, 0, 0)}
def _gv_keys(start_right=True):
    A, AD = (GV_R, GV_DIP) if start_right else (mirror(GV_R), mirror(GV_DIP))
    B, BD = (mirror(GV_R), mirror(GV_DIP)) if start_right else (GV_R, GV_DIP)
    return [(0, A, -1), (6, AD, -0.6), (13, B, 1), (19, BD, 0.6), (25, A, -1), (31, AD, -0.6),
            (38, GV_UP, 0), (44, GV_DOWN, 0.2), (50, A, -1)]
for _nm, _sr in (("grapevine_r", True), ("grapevine_l", False)):
    if want(_nm):
        PLANT_OPTS[_nm] = {"exempt": True}
        J_LOOPS.add(_nm)
        for _C in (J, P):
            solo(_C, _nm, _dk(_C.tag, _gv_keys(_sr)))

# ---- run_man: the running man, half-time at song tempo (one knee lift per beat). Weight is on the planted leg, the
# other knee lifts to the chest while the opposite fist punches forward; the down beat lands the lifted foot under the
# body with the other leg sliding back. Loops on four lifts; used for fast, playful travel facing front.
def _rm_keys(who):
    kj, sj = (-72, 94) if who == "J" else (-52, 92)
    up = {"hips": [("X", -6), ("Z", -10), ("Y", 4)], "spine": [("X", 8), ("Z", 8)], "chest": [("X", 2), ("Z", 5)],
          "neck": [("Z", -4)], "head": [("X", 2), ("Z", -7)],
          "thigh.L": [("X", kj), ("Y", 4)], "shin.L": [("X", sj)], "foot.L": [("X", -16)],
          "thigh.R": [("X", 12), ("Y", 4)], "shin.R": [("X", 18)], "foot.R": [("X", 10)],
          "upperarm.R": [("X", -56), ("Y", 14)], "forearm.R": [("X", -74)], "hand.R": [("X", -10)],
          "upperarm.L": [("X", 40), ("Y", -12)], "forearm.L": [("X", -26)], "_root": (0, 0, 0)}
    down = {"hips": [("X", 2), ("Z", -4), ("Y", 2)], "spine": [("X", 3), ("Z", 3)], "chest": [("X", 1), ("Z", 2)],
            "head": [("Z", -3)], "thigh.L": [("X", kj * 0.42), ("Y", 2)], "shin.L": [("X", sj * 0.54)], "foot.L": [("X", -8)],
            "thigh.R": [("X", -12), ("Y", 2)], "shin.R": [("X", 26)], "foot.R": [("X", -4)],
            "upperarm.R": [("X", -34), ("Y", 10)], "forearm.R": [("X", -78)], "hand.R": [("X", -6)],
            "upperarm.L": [("X", 20), ("Y", -8)], "forearm.L": [("X", -48)], "_root": (0, 0, 0)}
    return [(0, up, 0.8), (6, down, 0.4), (13, mirror(up), -0.8), (19, mirror(down), -0.4), (25, up, 0.8),
            (31, down, 0.4), (38, mirror(up), -0.8), (44, mirror(down), -0.4), (50, up, 0.8)]
if want("run_man"):
    PLANT_OPTS["run_man"] = {"exempt": True}
    J_LOOPS.add("run_man")
    for _C in (J, P):
        solo(_C, "run_man", _dk(_C.tag, _rm_keys(_C.tag)))

# v53a (fix after playtest: "odd movements or floating legs"): floss and disco_point are in-place loops, so their feet
# are PLANTED (not exempt) in one symmetric soft-knee stance; the dance lives in hips, torso, shoulders, head and arms,
# never in a hidden/lifted leg. Both boots stay visible and on the floor. (The old asymmetric legs + free FK let one
# foot drift/hover and cross behind the other at hall distance.)
STANCE = {"thigh.L": [("X", -18), ("Y", 8)], "shin.L": [("X", 34)], "foot.L": [("X", -15)],
          "thigh.R": [("X", -18), ("Y", 8)], "shin.R": [("X", 34)], "foot.R": [("X", -15)]}
STANCE_DIP = {"thigh.L": [("X", -28), ("Y", 8)], "shin.L": [("X", 50)], "foot.L": [("X", -22)],
              "thigh.R": [("X", -28), ("Y", 8)], "shin.R": [("X", 50)], "foot.R": [("X", -22)]}
STANCE_TALL = {"thigh.L": [("X", -8), ("Y", 8)], "shin.L": [("X", 16)], "foot.L": [("X", -7)],
               "thigh.R": [("X", -8), ("Y", 8)], "shin.R": [("X", 16)], "foot.R": [("X", -7)]}

# ---- floss: straight arms swing low across the hips while the hips punch the opposite way; two swings per bar.
# Self-contained arms (each dancer's own sagittal plane) so both can floss side by side; legs stay on STANCE.
FL_L = merge(STANCE, {"hips": [("Y", 12), ("Z", -8)], "spine": [("Y", -8), ("Z", 8)], "chest": [("Y", -6), ("Z", 6)],
                      "neck": [("Y", 4)], "head": [("Y", 8), ("Z", -4), ("X", -3)],
                      "upperarm.L": [("X", -40), ("Y", -16)], "forearm.L": [("X", -16)], "hand.L": [("Y", -8)],
                      "upperarm.R": [("X", 32), ("Y", 16)], "forearm.R": [("X", -10)]})
FL_LD = merge(STANCE_DIP, {"hips": [("Y", 10), ("Z", -6), ("X", 3)], "spine": [("Y", -6), ("Z", 6), ("X", 4)], "chest": [("Y", -5), ("Z", 4)],
                           "head": [("Y", 6), ("X", 2)],
                           "upperarm.L": [("X", -34), ("Y", -14)], "forearm.L": [("X", -20)], "upperarm.R": [("X", 26), ("Y", 14)],
                           "forearm.R": [("X", -12)]})
if want("floss"):
    J_LOOPS.add("floss")
    _fl = [(0, FL_L, -1), (6, FL_LD, -0.7), (13, mirror(FL_L), 1), (19, mirror(FL_LD), 0.7),
           (25, FL_L, -1), (31, FL_LD, -0.7), (38, mirror(FL_L), 1), (44, mirror(FL_LD), 0.7), (50, FL_L, -1)]
    for _C in (J, P):
        solo(_C, "floss", _dk(_C.tag, _fl))

# ---- disco_point: a four-count diva phrase (Travolta point up with a hip pop, slice across the body, the same to the
# other side, both arms open in a V, two quick shoulder shimmies, home). Fingers do not read at hall distance, so the
# point is a straight arm and the wrist snaps at the top. Both boots stay planted; hips + torso + arms tell the story.
DP_HOME = merge(STANCE, {"hips": [("Y", -3)], "spine": [("X", 2)], "chest": [("X", -1)], "head": [("X", -2)],
                         "upperarm.L": [("Y", -12), ("X", -15)], "forearm.L": [("Y", 75)],
                         "upperarm.R": [("Y", 12), ("X", -15)], "forearm.R": [("Y", -75)]})
DP_POINT = merge(STANCE, {"hips": [("Y", -10), ("Z", 7)], "spine": [("Y", 4), ("Z", -5), ("X", -2)], "chest": [("Y", 5), ("Z", -2)],
                          "neck": [("Y", -2)], "head": [("Y", -7), ("Z", 9)],
                          "upperarm.L": [("Y", -133), ("X", -14)], "forearm.L": [("Y", -6)], "hand.L": [("Y", -16)],
                          "upperarm.R": [("Y", 10), ("X", -15)], "forearm.R": [("Y", -75)]})
DP_SLICE = merge(STANCE, {"hips": [("Y", 8), ("Z", -6)], "spine": [("Y", -6), ("Z", 5), ("X", 4)], "chest": [("Y", -4), ("Z", 3)],
                          "head": [("Y", 6), ("X", 5), ("Z", -4)],
                          "upperarm.L": [("X", -50), ("Y", 24)], "forearm.L": [("X", -12)], "hand.L": [("Y", 10)],
                          "upperarm.R": [("Y", 12), ("X", -15)], "forearm.R": [("Y", -75)]})
DP_V = merge(STANCE_DIP, {"hips": [("Y", 2)], "spine": [("X", -3)], "chest": [("X", -4)], "neck": [("X", 2)], "head": [("X", -4)],
                          "upperarm.L": [("Y", -110), ("X", -12)], "forearm.L": [("Y", -18)], "hand.L": [("Y", -8)],
                          "upperarm.R": [("Y", 110), ("X", -12)], "forearm.R": [("Y", 18)], "hand.R": [("Y", 8)]})
DP_SHY = merge(STANCE, {"hips": [("Y", -4)], "spine": [("Z", 10), ("X", 3)], "chest": [("Z", 8), ("X", -2)], "neck": [("Z", -4)],
                        "head": [("Z", -8), ("X", -2)],
                        "upperarm.L": [("Y", -55)], "forearm.L": [("Y", -100)], "upperarm.R": [("Y", 55)], "forearm.R": [("Y", 100)]})
if want("disco_point"):
    J_LOOPS.add("disco_point")
    _dp = [(0, DP_HOME, 0), (5, DP_POINT, -1), (9, DP_POINT, -1), (14, DP_SLICE, 0.6), (18, DP_HOME, 0),
           (23, mirror(DP_POINT), 1), (27, mirror(DP_POINT), 1), (32, mirror(DP_SLICE), -0.6), (36, DP_V, 0),
           (40, DP_V, 0), (43, DP_SHY, 1), (47, mirror(DP_SHY), -1), (50, DP_HOME, 0)]
    for _C in (J, P):
        solo(_C, "disco_point", _dk(_C.tag, _dp))

# ---- clean crooner loop (Jeff-only override of his old `sing`, whose wide airplane arms and arm-through-hat frame
# showed up in the A-section screenshots). Soft-knee two-foot stance, weight rocking side to side, one hand on the hip
# and the other open low, head nodding on the beat; the arms never rise near the hat.
if want("sing"):
    SG_A = merge(STANCE, {"hips": [("Y", -8), ("Z", 5)], "spine": [("X", 2), ("Y", 4), ("Z", -4)], "chest": [("Y", 5), ("Z", -2)],
                          "neck": [("Y", -2), ("X", 2)], "head": [("Y", -6), ("Z", 4), ("X", -2)],
                          "upperarm.L": [("Y", -10), ("X", -15)], "forearm.L": [("Y", 75)],
                          "upperarm.R": [("Y", 10), ("X", -12)], "forearm.R": [("X", -70)], "hand.R": [("Y", 15)]})
    SG_AD = merge(STANCE_DIP, {"hips": [("Y", -7), ("Z", 4)], "spine": [("X", 3), ("Y", 3), ("Z", -3)], "chest": [("Y", 4), ("Z", -2)],
                               "neck": [("X", 3)], "head": [("Y", -5), ("Z", 3)],
                               "upperarm.L": [("Y", -10), ("X", -15)], "forearm.L": [("Y", 75)],
                               "upperarm.R": [("Y", 14), ("X", -14)], "forearm.R": [("X", -62)], "hand.R": [("Y", 18)]})
    SG_B = merge(mirror(SG_A), STANCE)
    SG_BD = merge(mirror(SG_AD), STANCE_DIP)
    _sg = [(0, SG_A, 1), (6, SG_AD, 0.7), (13, SG_B, -1), (19, SG_BD, -0.7), (25, SG_A, 1), (31, SG_AD, 0.7),
           (38, SG_B, -1), (44, SG_BD, -0.7), (50, SG_A, 1)]
    solo(J, "sing", _dk("J", _sg))

# ---- clean daydream for FP: Jeff stands on both feet (no heel-pop or knee-crossing leg), sways dreamily, one hand on
# his heart and the other floating open; the game still grows his drool, brows and lip bite on top. 100 f = duo_dream len.
if want("daydream"):
    DR_A = merge(STANCE, J_HIP_R, {"hips": [("Y", -6), ("Z", 4)], "spine": [("X", 2), ("Y", 3), ("Z", -3)], "chest": [("X", -1), ("Y", 4)],
                          "neck": [("X", 3), ("Y", 3)], "head": [("X", -6), ("Y", 8), ("Z", 8)],
                          "upperarm.L": [("X", -18), ("Y", -8)], "forearm.L": [("X", -75), ("Z", -20)], "hand.L": [("Y", -6)]})
    DR_AD = merge(STANCE_DIP, J_HIP_R, {"hips": [("Y", -5), ("Z", 3)], "spine": [("X", 3), ("Y", 3), ("Z", -2)], "chest": [("X", -1), ("Y", 3)],
                               "neck": [("X", 3)], "head": [("X", -5), ("Y", 6), ("Z", 5)],
                               "upperarm.L": [("X", -18), ("Y", -8)], "forearm.L": [("X", -75), ("Z", -20)], "hand.L": [("Y", -6)]})
    DR_B = merge(STANCE, J_HIP_R, {"hips": [("Y", 3), ("Z", -2)], "spine": [("X", 1), ("Y", -2), ("Z", 2)], "chest": [("X", -2), ("Y", -2)],
                          "neck": [("X", 2), ("Y", -3)], "head": [("X", -8), ("Y", -4), ("Z", -5)],
                          "upperarm.L": [("X", -18), ("Y", -8)], "forearm.L": [("X", -75), ("Z", -20)], "hand.L": [("Y", -6)]})
    DR_BD = merge(STANCE_DIP, J_HIP_R, {"hips": [("Y", 3), ("Z", -2)], "spine": [("X", 3), ("Y", -2), ("Z", 2)], "chest": [("X", -1), ("Y", -2)],
                               "neck": [("X", 3), ("Y", -2)], "head": [("X", -6), ("Y", -3), ("Z", -4)],
                               "upperarm.L": [("X", -18), ("Y", -8)], "forearm.L": [("X", -75), ("Z", -20)], "hand.L": [("Y", -6)]})
    _dr = [(0, DR_A, 1), (12, DR_AD, 0.7), (25, DR_B, -1), (37, DR_BD, -0.7), (50, DR_A, 1),
           (62, DR_AD, 0.7), (75, DR_B, -1), (87, DR_BD, -0.7), (100, DR_B, -0.3)]
    solo(J, "daydream", _dk("J", _dr), hits=[17, 42, 67])

# ---- clean hat_tip override: the old hurt hand solved onto the hat mesh and sank through the crown at 1.7-2.3 s and
# 6.75-7.5 s (user circled it). The hand now shoots straight up in a sassy flourish BESIDE the hat (same straight-up
# angle that clears the hat in disco_point) while his head bows and the hat itself tips forward; never touches the mesh.
if want("hat_tip"):
    HT_BASE = merge(STANCE_TALL, J_HIP_L)
    HT_LOW = merge(STANCE_TALL, J_HIP_L, {"upperarm.R": [("Y", 62), ("X", -10)], "forearm.R": [("Y", 14)], "hand.R": [("Y", 8)],
                                          "chest": [("X", -2)]})
    HT_ARM = merge(STANCE_TALL, J_HIP_L, {"upperarm.R": [("Y", 133), ("X", -14)], "forearm.R": [("Y", 6)], "hand.R": [("Y", 16)],
                                          "chest": [("X", -3)]})
    HT_BOW = merge(HT_ARM, {"neck": [("X", 10)], "head": [("X", 8), ("Y", -5)], "hat": [("X", 18)], "chest": [("X", 4)]})
    HT_DOWN = merge(STANCE_TALL, J_HIP_L, {"upperarm.R": [("Y", 42), ("X", -8)], "forearm.R": [("Y", 10)], "chest": [("X", -1)]})
    solo(J, "hat_tip", [(0, HT_BASE), (5, HT_LOW), (10, HT_ARM), (16, HT_BOW), (28, HT_BOW), (36, HT_ARM), (41, HT_DOWN), (46, HT_BASE)])

# ---- PAIRED DANCE BREAKS (start and end in the groove hold so they cut in and out of duo_groove cleanly)
# Both face front at GAP. Floss arms stay in each dancer's own plane; the outward "disco point" always uses the arm
# away from the partner (Jeff's right, Patrick's left) so their silhouettes open symmetrically and nothing crosses the gap.
def _psec(who, p, sw=0.0, dx=0.0):
    q = _dk(who, [(0, p, sw)])[0][1]
    if abs(dx) > 1e-6: q = add(q, {"_root": (dx, 0, 0)})
    return q
# arms straight up parallel (+-136 deg is vertical in this rig; past ~150 goes over the top and drops back to a T-pose,
# which the first pass did at +-172). The formation also opens while both arms are up so Patrick's wide star head clears.
PAIR_UP = dict(GV_UP)
PAIR_UP.update({"upperarm.L": [("Y", -136), ("X", -6)], "forearm.L": [("Y", -6)], "hand.L": [("Y", -4)],
                "upperarm.R": [("Y", 136), ("X", -6)], "forearm.R": [("Y", 6)], "hand.R": [("Y", 4)]})
if want("duo_pop"):
    # the two-beat pop opens the formation ~0.5 m (Jeff left, Patrick right) so their arms clear, then snaps home
    J_OUT0 = _psec("J", mirror(DP_POINT), -1, -0.26)
    P_OUT0 = _psec("P", DP_POINT, 1, 0.26)
    J_HM = _psec("J", DP_HOME, 0, -0.16)
    P_HM = _psec("P", DP_HOME, 0.0, 0.16)
    pair("duo_pop",
         j_in() + [(9, J_OUT0), (12, J_OUT0), (15, J_HM)] + j_out(25),
         p_in() + [(9, P_OUT0), (12, P_OUT0), (15, P_HM)] + p_out(25),
         hits=[9])
if want("duo_line"):
    E = 100
    def _jl(p, sw=0.0): return _psec("J", p, sw, -0.42)      # open the paired line-up to ~1.4 m for the dance
    def _pl(p, sw=0.0): return _psec("P", p, sw, 0.42)       # Patrick opens to +X (away from Jeff at -GAP/2)
    jkeys = j_in() + [(10, _jl(FL_L, -1)), (16, _jl(FL_LD, -0.7)), (22, _jl(mirror(FL_L), 1)), (28, _jl(mirror(FL_LD), 0.7)),
                      (34, _jl(FL_L, -1)), (40, _jl(FL_LD, -0.7)), (46, _jl(mirror(FL_L), 1)), (52, _jl(mirror(FL_LD), 0.7)),
                      (58, _jl(DP_HOME, 0)), (64, _jl(mirror(DP_POINT), -1)), (70, _jl(mirror(DP_POINT), -1)),
                      (76, _jl(PAIR_UP, 0)), (82, _jl(DP_HOME, 0)), (88, _jl(mirror(DP_POINT), -1))] + j_out(E)
    pkeys = p_in() + [(10, _pl(FL_L, -1)), (16, _pl(FL_LD, -0.7)), (22, _pl(mirror(FL_L), 1)), (28, _pl(mirror(FL_LD), 0.7)),
                      (34, _pl(FL_L, -1)), (40, _pl(FL_LD, -0.7)), (46, _pl(mirror(FL_L), 1)), (52, _pl(mirror(FL_LD), 0.7)),
                      (58, _pl(DP_HOME, 0)), (64, _pl(DP_POINT, 1)), (70, _pl(DP_POINT, 1)),
                      (76, _pl(PAIR_UP, 0)), (82, _pl(DP_HOME, 0)), (88, _pl(DP_POINT, 1))] + p_out(E)
    pair("duo_line", jkeys, pkeys, hits=[10, 22, 34, 46, 64, 70, 76, 88])

# ================================================================ OUTPUT
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "duet.blend"))
print("CLIP SUMMARY", {k: len(v) for k, v in CLIPS.items()})
def plant_log():
    json.dump(plant.LOG, open(os.path.join(OUT, "plant_stats.json"), "w"), indent=None)

if RENDER:                     # contact sheets: each move at a few frames, from the game's side (front) and from above
    import math as _m
    scn.render.engine = "CYCLES"; scn.cycles.samples = 10; scn.cycles.device = "CPU"; scn.render.use_persistent_data = True
    scn.render.resolution_x, scn.render.resolution_y = 300, 340
    w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.42, 0.38, 0.48, 1)
    sun = bpy.data.objects.new("rsun", bpy.data.lights.new("rsun", "SUN")); scn.collection.objects.link(sun)
    sun.data.energy = 3.5; sun.rotation_euler = (_m.radians(45), 0, _m.radians(-25))
    cam = bpy.data.objects.new("rcam", bpy.data.cameras.new("rcam")); scn.collection.objects.link(cam); scn.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = 2.4
    VIEWS = {"front": ((0, -6, 1.0), (_m.radians(90), 0, 0)), "top": ((0, -0.05, 6), (0, 0, 0)),
             "side": ((6, -1.5, 1.0), (_m.radians(90), 0, _m.radians(76)))}
    from PIL import Image, ImageDraw
    for name, m in MOVES.items():
        if name not in J.acts and name not in P.acts: continue
        for C in (J, P):              # bind the slot too: a re-assigned layered action can come back without one
            C.reset()
            if C.tag + "__" + name in bpy.data.actions:
                act = bpy.data.actions[C.tag + "__" + name]
                C.rig.animation_data_create(); C.rig.animation_data.action = act; C.rig.animation_data.action_slot = act.slots[0]
        end = int(m["len"] * FPS)
        frames = sorted(set([round(h * FPS) for h in m["hit"]] + [round(end * k / 5) for k in range(1, 5)]))[:6]
        if arg("--frames") and name in ONLY: frames = [int(x) for x in arg("--frames").split(",")]
        tiles = []
        for f in frames:
            scn.frame_set(f)
            for vn in ("front", "top", "side"):
                cam.location, cam.rotation_euler = VIEWS[vn]
                fp = os.path.join(OUT, "_t.png"); scn.render.filepath = fp
                bpy.ops.render.render(write_still=True)
                im = Image.open(fp).convert("RGB"); ImageDraw.Draw(im).text((6, 4), "%s f%d %s" % (name, f, vn), fill=(255, 255, 255))
                tiles.append(im)
        sheet = Image.new("RGB", (300 * 3, 340 * len(frames)))
        for i, im in enumerate(tiles): sheet.paste(im, ((i % 3) * 300, (i // 3) * 340))
        sheet.save(os.path.join(OUT, "sheet_%s.png" % name)); print("SHEET", name)
        J.rig.animation_data.action = None; P.rig.animation_data.action = None

if DATA:
    old = json.load(open(DATA)) if os.path.exists(DATA) else {}
    old.update(MOVES)
    old["_note"] = ("Boss moves from tools/boss_duet/build_duet.py: who plays it (J, P, or JP = both at once, standing GAP "
                    "apart), its length and the times of its touches, in seconds from its start.")
    json.dump(old, open(DATA, "w"), indent=1, sort_keys=True)
    print("WROTE", DATA)

# Wren v41: each character's own solo actions get planted here too (the duet ones already are). Exempt: walk (its feet
# are the step cycle), and the falls (knockout, groin_hit, self_punch: on the floor, knees down); plant.py also leaves
# any frame alone where a knee or a hand is near the floor or both feet are up. Dips: the knees bend on the beat
SOLO_PLANT = {"walk": {"exempt": True}, "knockout": {"exempt": True}, "groin_hit": {"exempt": True}, "self_punch": {"exempt": True},
              "dance": {"dip": (0.015, 12.5, 0)}, "sing": {"dip": (0.01, 12.5, 0)}}     # small: the loops key their own
SOLO_DIP_P = {}                                                                      # bounce (3-5 cm); idle none
plant_log()
if ART:                        # each character's own blend plus its new actions, renamed, exported as the game's GLB
    DUET = os.path.join(OUT, "duet.blend")
    for tag, blend_in, glb in (("J", JEFF_BLEND, "jeff_boss.glb"), ("P", PAT_BLEND, "patrick.glb")):
        bpy.ops.wm.open_mainfile(filepath=blend_in)
        scn = bpy.context.scene
        scn.render.fps = FPS; scn.render.fps_base = 1.0      # patrick.blend is 24 fps: his GLB actions ran 1.25x slow
        own = [a.name for a in bpy.data.actions]
        with bpy.data.libraries.load(DUET) as (src, dst):
            dst.actions = [a for a in src.actions if a.startswith(tag + "__")]
        duet_names = {a.name[len(tag) + 2:] for a in dst.actions}
        for a in dst.actions:
            nm = a.name[len(tag) + 2:]
            if nm in bpy.data.actions: bpy.data.actions.remove(bpy.data.actions[nm])
            a.name = nm; a.use_fake_user = True
        rig = bpy.data.objects["JeffRig" if tag == "J" else "PatrickRig"]
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
        rig.animation_data_create(); rig.animation_data.action = None
        for b in rig.pose.bones: b.rotation_mode = "QUATERNION"; b.rotation_quaternion = Quaternion(); b.location = Vector()
        upd()
        dg = bpy.context.evaluated_depsgraph_get(); low = 1e9
        for m in meshes:
            ev = m.evaluated_get(dg); me = ev.to_mesh(); low = min([low] + [(m.matrix_world @ v.co).z for v in me.vertices]); ev.to_mesh_clear()
        legs = plant.Legs(rig, low, meshes)
        solos = sorted(n for n in own if n not in duet_names and n in bpy.data.actions)
        print("PLANT SOLO", tag, solos, "toes" if any(legs.toe.values()) else "no toes")
        for nm in solos:
            opts = dict(SOLO_PLANT.get(nm, {}))
            if tag == "P" and nm in SOLO_DIP_P: opts["dip"] = SOLO_DIP_P[nm]
            plant.plant_action(rig, bpy.data.actions[nm], legs, scn, meshes, opts, name=tag + ":" + nm)
        rig.animation_data.action = None
        for b in rig.pose.bones: b.rotation_quaternion = Quaternion(); b.location = Vector()
        plant_log()
        print("EXPORT", glb, sorted(a.name for a in bpy.data.actions))
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, glb.replace(".glb", ".blend")))
        bpy.ops.export_scene.gltf(filepath=os.path.join(ART, glb), export_format="GLB", use_selection=False,
                                  export_animation_mode="ACTIONS")

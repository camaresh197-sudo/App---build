"""Posing DuoRig by code: turns about world axes, two-bone limbs, planted feet, relaxed hands. use(arm) first."""
import math
import bpy
from mathutils import Vector, Quaternion, Matrix
arm = bones = REST = None


def use(a):
    global arm, bones, REST
    arm = a; bones = a.data.bones; REST = {b.name: b.matrix_local.copy() for b in bones}


def clear():
    for pb in arm.pose.bones: pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)      # setting pb.matrix leaves a little scale behind, and it piles up


W = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}


H = lambda n: arm.pose.bones[n].matrix.translation.copy()
up_ = lambda: bpy.context.view_layer.update()


def turn(n, ax, a):
    """degrees about a world axis as it lies at rest, on top of the parent's turn; "loc" = metres"""
    pb = arm.pose.bones[n]; b = bones[n]
    if ax == "loc": pb.location = b.matrix_local.to_3x3().inverted() @ Vector(a); return
    q = b.matrix_local.to_quaternion(); pb.rotation_quaternion = (q.inverted() @ Quaternion(W[ax], math.radians(a)) @ q) @ pb.rotation_quaternion


def swing(n, Q):
    """turn a posed bone about its own joint, in the world"""
    up_(); pb = arm.pose.bones[n]; M = pb.matrix.copy(); h = Matrix.Translation(M.translation); pb.matrix = h @ Q.to_matrix().to_4x4() @ h.inverted() @ M; up_()


def aim(n, child, d): up_(); swing(n, (H(child) - H(n)).rotation_difference(Vector(d)))


def limb(a, b, c, target, pole):
    """two bones and the joint after them: the end goes to target, the middle joint towards pole"""
    up_(); h = H(a); t = Vector(target); l1 = (bones[b].head_local - bones[a].head_local).length; l2 = (bones[c].head_local - bones[b].head_local).length; d = t - h; n = min(d.length, (l1 + l2) * .998); u = d.normalized(); p = Vector(pole); p = (p - u * p.dot(u)).normalized(); k = (l1 * l1 + n * n - l2 * l2) / (2 * l1 * n); m = h + u * (l1 * k) + p * (l1 * math.sqrt(max(1 - k * k, 0))); aim(a, b, m - h); aim(b, c, h + u * n - H(b))


def level(n, pitch, yaw=0):
    """a foot or hand keeps its rest direction in the world, tipped by pitch (heel up > 0)"""
    up_(); pb = arm.pose.bones[n]; M = (Quaternion((0, 0, 1), math.radians(yaw)) @ Quaternion((1, 0, 0), math.radians(pitch))).to_matrix() @ REST[n].to_3x3(); pb.matrix = Matrix.Translation(pb.matrix.translation) @ M.to_4x4(); up_()


def leg(s, fwd, up, pitch, x=0, yaw=0, knee=(0, -1, 0)):
    """foot forward of its rest place, lifted, tipped; whatever is lowest of heel and ball sits at that height"""
    a0 = REST["foot_" + s].translation; b0 = REST["ball_" + s].translation; heel = Vector((0, .055, .035 - a0.z)); ball = Vector((0, b0.y - a0.y, .035 - a0.z)); R = Quaternion((1, 0, 0), math.radians(pitch)); low = min((R @ heel).z, (R @ ball).z) - (.035 - a0.z); limb("thigh_" + s, "calf_" + s, "foot_" + s, a0 + Vector((x, -fwd, up - low)), knee); level("foot_" + s, pitch, yaw)
    if pitch > 0 and up < .02: turn("ball_" + s, "x", -pitch * .9)


def arm_down(s, fwd=0, bend=12, out=.13):
    k = 1 if s == "l" else -1; f = math.radians(fwd); g = math.radians(fwd + bend); swing("clavicle_" + s, Quaternion((0, 1, 0), math.radians(7 * k))); aim("upperarm_" + s, "lowerarm_" + s, (out * k, -math.sin(f), -math.cos(f))); aim("lowerarm_" + s, "hand_" + s, (.02 * k, -math.sin(g), -math.cos(g))); curl(s, 16)


def curl(s, a, close=.7):
    """relaxed fingers: closed up beside the middle one, then bent towards the palm (a = degrees at the first knuckles)"""
    k = 1 if s == "l" else -1; up_(); mid = (H("middle_02_" + s) - H("middle_01_" + s)).normalized(); side = (H("index_01_" + s) - H("pinky_01_" + s)); side = (side - mid * side.dot(mid)).normalized(); palm = mid.cross(side) * k
    for f in ("index", "ring", "pinky"): d = (H(f + "_02_" + s) - H(f + "_01_" + s)).normalized(); flat = (d - palm * d.dot(palm)).normalized(); swing(f + "_01_" + s, Quaternion().slerp(flat.rotation_difference(mid), close))
    for f, m in (("index", .75), ("middle", 1), ("ring", 1.15), ("pinky", 1.25)):
        for j, q in (("01", 1), ("02", 1.5), ("03", .9)): swing("%s_%s_%s" % (f, j, s), Quaternion(mid.cross(palm), math.radians(a * m * q)))
    d = (H("thumb_02_" + s) - H("thumb_01_" + s)).normalized(); swing("thumb_01_" + s, Quaternion().slerp(d.rotation_difference((mid + side * .35 + palm * .25).normalized()), .5))

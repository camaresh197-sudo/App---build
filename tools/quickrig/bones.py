"""The hero's kind of layered rig for a quick-rigged fighter: 32 more bones on top of the 56 the fight moves,
88 in all (scripts/fight/hybrid.gd drives them). Nothing in the main chain changes: each new bone is a leaf that
takes a share of the weights round it.
  twist     upper arm, forearm, thigh, shin x2: the skin turns gradually along the limb
  joints    shoulder, chest, elbow, wrist, hip, knee x2 and the neck: turned half way, so a bend does not pinch
  soft      belly (springs)
  face      brows, upper and lower lids x2, lower lip
  loose     hat and two hair bones (spring behind him)"""
import bpy
import numpy as np
from mathutils import Vector

import detect

KEEP = 4


def _layout(J, P, H):
    """name -> (parent, position). P = detect.find_details points."""
    out = {}

    def mix(a, b, t):
        return J[a] * (1.0 - t) + J[b] * t

    def pt(name, fallback):
        return np.array(P[name]) if name in P else fallback

    for S in ("L", "R"):
        s = S.lower()
        out["upperarm_twist." + S] = ("upperarm." + S, mix("upperarm." + S, "forearm." + S, 0.25))
        out["forearm_twist." + S] = ("forearm." + S, mix("forearm." + S, "hand." + S, 0.7))
        out["thigh_twist." + S] = ("thigh." + S, mix("thigh." + S, "shin." + S, 0.25))
        out["shin_twist." + S] = ("shin." + S, mix("shin." + S, "foot." + S, 0.7))
        out["shoulder_mus." + S] = ("shoulder." + S, J["upperarm." + S].copy())
        out["chest_mus." + S] = ("chest_up", pt("chest_" + s, J["upperarm." + S] - (0, 0, 0.055 * H)))
        out["elbow_mus." + S] = ("upperarm." + S, J["forearm." + S].copy())
        out["wrist_mus." + S] = ("forearm." + S, J["hand." + S].copy())
        out["hip_mus." + S] = ("hips", J["thigh." + S].copy())
        out["knee_mus." + S] = ("thigh." + S, J["shin." + S].copy())
        eye = J.get("eye." + S, J["head"])
        out["brow." + S] = ("head", pt("brow_" + s, eye + (0, 0, 0.016 * H)))
        out["lid_up." + S] = ("head", pt("lid_up_" + s, eye + (0, 0, 0.007 * H)))
        out["lid_low." + S] = ("head", pt("lid_low_" + s, eye - (0, 0, 0.007 * H)))
        out["hair." + S] = ("head", pt("hair_" + s, J["head"] + (0.035 * H * (1 if S == "L" else -1), 0.05 * H, 0)))
    out["neck_up"] = ("neck", J["head"].copy())
    out["belly_mus"] = ("spine", pt("belly_front", mix("hips", "chest", 0.5)))
    out["lip.low"] = ("head", pt("mouth", J["head"] + (0, -0.05 * H, 0.02 * H)))
    out["hat"] = ("head", pt("hat_brim", J["head"] + (0, 0, 0.09 * H)))
    return out


def add(arm, meshes, log=print):
    """Add the helper bones to a dot-named, rigged fighter and weight them. Returns the finder's detail points."""
    J = {b.name: np.array(arm.matrix_world @ b.head_local) for b in arm.data.bones}
    cos = []
    for o in meshes:
        n = len(o.data.vertices)
        a = np.empty(n * 3)
        o.data.vertices.foreach_get("co", a)
        M = np.array(o.matrix_world)
        cos.append(a.reshape(n, 3) @ M[:3, :3].T + M[:3, 3])
    V = np.concatenate(cos)
    H = float(V[:, 2].max() - V[:, 2].min())
    P = detect.find_details(V, J)
    layout = _layout(J, P, H)

    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    inv = arm.matrix_world.inverted()
    for name, (parent, pos) in layout.items():
        if name in arm.data.edit_bones:
            continue
        eb = arm.data.edit_bones.new(name)
        eb.head = inv @ Vector(pos)
        eb.tail = eb.head + Vector((0, 0, 0.03 * H))
        eb.parent = arm.data.edit_bones[parent]
        eb.use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")

    for o, co in zip(meshes, cos):
        _weigh(o, co, J, P, H)
    weighted = set()
    for o in meshes:
        names = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            weighted.update(names[g.group] for g in v.groups if g.weight > 0 and names[g.group] in layout)
    log("bones: %d in all, %d helpers weighted (idle on this mesh: %s)" %
        (len(arm.data.bones), len(weighted), ", ".join(sorted(set(layout) - weighted)) or "none"))
    return P


def _weigh(obj, co, J, P, H):
    n = len(co)
    names = [g.name for g in obj.vertex_groups]
    W = {}

    def col(name):
        if name not in W:
            W[name] = np.zeros(n)
        return W[name]

    for v in obj.data.vertices:
        for g in v.groups:
            col(names[g.group])[v.index] = g.weight

    def move(src, dst, amount):
        """Hand part of src's weight to dst; amount is per vertex."""
        take = np.minimum(col(src), amount)
        W[src] -= take
        col(dst)
        W[dst] += take

    def along(a, b):
        d = J[b] - J[a]
        return np.clip((co - J[a]) @ d / max(d @ d, 1e-9), 0.0, 1.0)

    def ball(p, r):
        return np.clip(1.0 - np.linalg.norm(co - np.asarray(p), axis=1) / r, 0.0, 1.0)

    # joints: where two bones share a vertex, that share goes to the half-way bone
    def half(a, b, helper, gain=1.0):
        s = np.minimum(np.minimum(col(a), col(b)) * 2.0 * gain, col(a) + col(b))
        both = np.maximum(col(a) + col(b), 1e-9)
        ta, tb = s * col(a) / both, s * col(b) / both
        W[a] -= ta
        W[b] -= tb
        col(helper)
        W[helper] += s

    for S in ("L", "R"):
        half("shoulder." + S, "upperarm." + S, "shoulder_mus." + S)
        half("chest_up", "upperarm." + S, "chest_mus." + S)
        half("upperarm." + S, "forearm." + S, "elbow_mus." + S)
        half("forearm." + S, "hand." + S, "wrist_mus." + S, 0.8)
        half("hips", "thigh." + S, "hip_mus." + S)
        half("thigh." + S, "shin." + S, "knee_mus." + S)
    half("neck", "head", "neck_up")

    for S in ("L", "R"):
        move("upperarm." + S, "upperarm_twist." + S, col("upperarm." + S) * np.clip((0.6 - along("upperarm." + S, "forearm." + S)) / 0.5, 0, 1))
        move("forearm." + S, "forearm_twist." + S, col("forearm." + S) * np.clip((along("forearm." + S, "hand." + S) - 0.4) / 0.5, 0, 1))
        move("thigh." + S, "thigh_twist." + S, col("thigh." + S) * np.clip((0.6 - along("thigh." + S, "shin." + S)) / 0.5, 0, 1))
        move("shin." + S, "shin_twist." + S, col("shin." + S) * np.clip((along("shin." + S, "foot." + S) - 0.4) / 0.5, 0, 1))

    # a belly that stands out past the chest is soft
    if "belly_front" in P and "chest_front" in P:
        out_by = P["chest_front"][1] - P["belly_front"][1]      # it looks down -Y
        if out_by > 0.012 * H:
            k = ball(P["belly_front"], 0.11 * H) * 0.7
            for src in ("spine", "hips", "chest"):
                move(src, "belly_mus", col(src) * k)

    # face: small patches round each landmark, taken off the head
    for S in ("L", "R"):
        s = S.lower()
        for bone, key, r, gain in (("brow.", "brow_", 0.014, 0.8), ("lid_up.", "lid_up_", 0.008, 0.7), ("lid_low.", "lid_low_", 0.008, 0.5)):
            if key + s in P:
                move("head", bone + S, col("head") * np.minimum(ball(P[key + s], r * H) * 2.0, 1.0) * gain)
    if "mouth" in P:
        move("head", "lip.low", col("head") * ball((P["mouth"][0], P["mouth"][1], P["mouth"][2] - 0.008 * H), 0.018 * H))

    head = col("head").copy()
    if "hat_brim" in P:
        z, r = P["hat_brim"][2], P["hat_radius"]
        axis = np.hypot(co[:, 0] - P["hat_brim"][0], co[:, 1] - P["hat_brim"][1])
        # the brim and everything above it; under the brim only what is far out, so the face stays put
        high = np.clip((co[:, 2] - (z - 0.01 * H)) / (0.02 * H), 0, 1)
        rim = np.clip((axis - 0.6 * r) / (0.1 * r), 0, 1) * (co[:, 2] > z - 0.045 * H)
        move("head", "hat", head * np.maximum(high, rim))
    back = co[:, 1] - J["head"][1]      # +Y is behind him
    low = np.clip((J.get("eye.L", J["head"])[2] + 0.01 * H - co[:, 2]) / (0.03 * H), 0, 1)
    hair = np.clip((back - 0.025 * H) / (0.025 * H), 0, 1) * low * (co[:, 2] > J["neck"][2])
    for S, sg in (("L", 1.0), ("R", -1.0)):
        side = np.clip(0.5 + sg * (co[:, 0] - J["head"][0]) / (0.04 * H), 0, 1)
        move("head", "hair." + S, col("head") * hair * side * 0.8)

    # four influences at most, summing to one
    keys = [k for k in W if W[k].any()]
    if not keys:
        return
    M = np.stack([W[k] for k in keys], axis=1)
    if M.shape[1] > KEEP:
        drop = np.argsort(M, axis=1)[:, :-KEEP]
        np.put_along_axis(M, drop, 0.0, axis=1)
    total = M.sum(axis=1, keepdims=True)
    M = np.divide(M, total, out=np.zeros_like(M), where=total > 1e-9)
    M[M < 0.004] = 0.0
    obj.vertex_groups.clear()
    groups = {k: obj.vertex_groups.new(name=k) for k in keys}
    for j, k in enumerate(keys):
        for i in np.nonzero(M[:, j])[0]:
            groups[k].add([int(i)], float(M[i, j]), "REPLACE")

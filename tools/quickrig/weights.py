"""Skin weighting for the quick-rig engine.

Per-part strategy:
  - named rigid parts (armor, metal, eyes, teeth, ...) -> 100% one bone
  - named joint balls -> 50/50 blend of the two adjacent bones
  - torso / chest shells -> soft inverse-distance weights across the spine chain
  - organic meshes -> Blender bone-heat (ARMATURE_AUTO), validated; on failure or
    >2% unweighted verts falls back to inverse-distance^4 top-4 (patrick_weights.py)
  - small unnamed parts -> rigid to the nearest bone segment
All weights end up limited to 4 influences, positive, and summing to exactly 1.0
(quantised to 1/1024, the project's convention).
"""
import math

import bpy
import numpy as np
from mathutils import Vector

from rigdef import BODY_BONES, NON_BODY_BONES, DEFORM_BONES

QUANT = 1024
MAX_INF = 4
POWER = 4.0


# --------------------------------------------------------------------------
# name -> weight spec
# --------------------------------------------------------------------------
def _s(side):
    return "Left" if side == "l" else "Right"


def classify_part(part, H):
    """Return (kind, spec) where kind is 'rigid' (spec: {bone: w}), 'soft'
    (spec: list of candidate bones), 'organic' or 'nearest' (spec: None)."""
    t, j = set(part.tokens), part.joined
    sd = part.side
    side = _s(sd) if sd else None

    def on_side(fmt):
        return fmt.format(side)

    def has(*words):
        return any(w in t or w == j for w in words)

    # fingers / hand accessories (no finger detection in part names: rigid to Hand)
    if has("fg", "fh", "thumb", "finger") or "finger" in j:
        return ("rigid", {on_side("{}Hand"): 1.0} if side else {"Hips": 0.5, "Chest": 0.5})
    # face: lids / brows ride the head; eyes ride their eye bones
    if has("lid", "lidu", "lidl", "brow", "lash", "eyelid"):
        return ("rigid", {"Head": 1.0})
    if has("iris", "pupil", "eyeball", "white", "eye"):
        if side:
            return ("rigid", {side + "Eye": 1.0})
        return ("rigid", {"Head": 1.0})
    if has("jaw", "chin", "tongue", "liplm", "mouth") or (("lip" in t) and ("lm" in t)):
        return ("rigid", {"Jaw": 1.0})
    if "lipum" in j or (("lip" in t) and ("um" in t)) or has("must", "mustm", "mustache"):
        return ("rigid", {"Head": 1.0})
    if has("corner", "fold"):
        return ("rigid", {"Jaw": 0.5, "Head": 0.5})
    if has("tooth", "teeth"):
        return ("rigid", {"Jaw": 1.0} if "low" in t or "lower" in j else {"Head": 1.0})
    if has("head", "skull", "face", "hat", "hair", "ear", "visor", "crest", "cheek",
           "nose", "mask", "puff", "shine", "mass", "forehead"):
        return ("rigid", {"Head": 1.0})
    if has("neck"):
        return ("rigid", {"Neck": 1.0})
    if has("pelvis", "hips"):
        return ("rigid", {"Hips": 1.0})
    if has("torso") or j == "body":
        if part.diag > 0.6 * H:
            return ("organic", None)      # whole-body mesh named "Body"
        return ("soft", ["Hips", "Spine", "Chest", "UpperChest"])
    if has("chest"):
        if "core" in t or "core" in j:
            return ("rigid", {"UpperChest": 1.0})
        if part.diag > 0.6 * H:
            return ("organic", None)
        return ("soft", ["Spine", "Chest", "UpperChest"])
    if has("spine"):
        if part.diag > 0.6 * H:
            return ("organic", None)
        return ("soft", ["Hips", "Spine", "Chest", "UpperChest"])
    if has("backpack", "bead", "beads", "cape"):
        return ("rigid", {"UpperChest": 1.0})
    if has("thruster"):
        if has("foot"):
            return ("rigid", {on_side("{}Foot"): 1.0} if side else {"UpperChest": 1.0})
        return ("rigid", {"UpperChest": 1.0})
    if has("hoop"):
        return ("rigid", {"Hips": 1.0})
    if has("tail"):
        return ("rigid", {"Hips": 1.0})
    # joints (ball / filler parts) -> blend of the two adjacent bones
    if has("shoulder", "clav", "clavicle"):
        if side:
            return ("rigid", {side + "Shoulder": 0.5, side + "UpperArm": 0.5})
        return ("rigid", {"UpperChest": 1.0})
    if has("knee"):
        return ("rigid", {on_side("{}UpperLeg"): 0.5, on_side("{}LowerLeg"): 0.5})
    if has("elbow"):
        return ("rigid", {on_side("{}UpperArm"): 0.5, on_side("{}LowerArm"): 0.5})
    if has("ankle"):
        return ("rigid", {on_side("{}LowerLeg"): 0.5, on_side("{}Foot"): 0.5})
    if has("hip"):
        return ("rigid", {"Hips": 0.5, on_side("{}UpperLeg"): 0.5})
    if has("upperarm", "uarm"):
        return ("rigid", {on_side("{}UpperArm"): 1.0})
    if has("forearm", "lowerarm", "fore"):
        return ("rigid", {on_side("{}LowerArm"): 1.0})
    if has("hand", "fist", "palm"):
        return ("rigid", {on_side("{}Hand"): 1.0})
    if has("thigh", "upleg"):
        return ("rigid", {on_side("{}UpperLeg"): 1.0})
    if has("shin", "calf", "lowerleg"):
        return ("rigid", {on_side("{}LowerLeg"): 1.0})
    if has("foot", "feet"):
        return ("rigid", {on_side("{}Foot"): 1.0})
    if has("toe", "toes"):
        return ("rigid", {on_side("{}Toes"): 1.0})
    # unknown part: small -> rigid to nearest bone, large -> organic solve
    if part.diag < 0.28 * H or part.nverts < 1500:
        return ("nearest", None)
    return ("organic", None)


# --------------------------------------------------------------------------
# quantitative helpers
# --------------------------------------------------------------------------
def seg_dist(P, a, b):
    """Vectorised point (N,3) to segment a-b distance."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    ab = b - a
    L2 = float(ab @ ab)
    if L2 < 1e-14:
        return np.linalg.norm(P - a, axis=1)
    t = np.clip(((P - a) @ ab) / L2, 0.0, 1.0)
    proj = a[None, :] + t[:, None] * ab[None, :]
    return np.linalg.norm(P - proj, axis=1)


def quantize_weights(lst):
    """Normalise one vertex's [(bone, w)] -> [(bone, qint)] with qints summing to 1024."""
    lst = [(b, float(w)) for b, w in lst if w > 1e-6]
    if not lst:
        return [("Hips", QUANT)]
    lst.sort(key=lambda x: -x[1])
    lst = lst[:MAX_INF]
    s = sum(w for _, w in lst)
    if s <= 0:
        return [("Hips", QUANT)]
    qs = []
    for b, w in lst:
        qs.append([b, max(1, int(round(w / s * QUANT)))])
    diff = QUANT - sum(q for _, q in qs)
    qs[0][1] += diff
    if qs[0][1] <= 0:
        # extremely degenerate rounding; fall back to single influence
        return [(lst[0][0], QUANT)]
    # drop zero entries (shouldn't happen)
    return [(b, q) for b, q in qs if q > 0]


def _group(obj, cache, name):
    g = cache.get(name)
    if g is None:
        g = obj.vertex_groups.get(name)
        if g is None:
            g = obj.vertex_groups.new(name=name)
        cache[name] = g
    return g


def write_quantized(obj, per_vertex_q):
    """per_vertex_q: list (per vertex) of [(bone, qint)] summing to 1024.
    Writes batches grouped by (bone, qint) for speed."""
    obj.vertex_groups.clear()
    buckets = {}
    for i, qlist in enumerate(per_vertex_q):
        for b, q in qlist:
            buckets.setdefault((b, q), []).append(i)
    cache = {}
    for (b, q), idxs in buckets.items():
        _group(obj, cache, b).add(idxs, q / float(QUANT), "REPLACE")


def ensure_bound(obj, arm):
    """Exactly one Armature modifier pointing at arm; parented to arm."""
    for m in list(obj.modifiers):
        if m.type == "ARMATURE":
            obj.modifiers.remove(m)
    obj.parent = arm
    obj.matrix_parent_inverse = arm.matrix_world.inverted()
    m = obj.modifiers.new("Armature", "ARMATURE")
    m.object = arm
    return m


def _dense_distance_weights(P, cand_names, segs, eps, power=POWER):
    """Return dense (n, k) weights array for candidates."""
    W = np.zeros((len(cand_names), len(P)), dtype=np.float64)
    for k, name in enumerate(cand_names):
        a, b = segs[name]
        d = seg_dist(P, a, b)
        W[k] = 1.0 / np.power(d + eps, power)
    return W


def _dense_to_qlists(W, names, power_top=True, max_inf=MAX_INF):
    """Dense (k, n) weights -> per-vertex [(bone, qint)] normalised via top influences."""
    k, n = W.shape
    if k <= max_inf:
        top = W
    else:
        idx = np.argpartition(-W, max_inf - 1, axis=0)[:max_inf]
        top = np.take_along_axis(W, idx, axis=0)
    totals = top.sum(axis=0)
    out = []
    # iterate in chunks for speed
    for i in range(n):
        col_total = totals[i]
        if col_total <= 0:
            out.append([("Hips", QUANT)])
            continue
        lst = []
        for row in range(top.shape[0]):
            w = top[row, i]
            if w <= 0:
                continue
            if k <= max_inf:
                lst.append((names[row], w))
            else:
                lst.append((names[int(idx[row, i])], w))
        out.append(quantize_weights(lst))
    return out


def distance_weights_for_part(P, cand_names, segs, eps, power=POWER):
    W = _dense_distance_weights(P, cand_names, segs, eps, power)
    # zero out tiny weights relative to max to keep quantize stable
    return _dense_to_qlists(W, cand_names)


# --------------------------------------------------------------------------
# main entry
# --------------------------------------------------------------------------
def assign_all_weights(arm, parts, J, opts=None):
    opts = opts or {}
    H = float(J.get("body_height", 2.0))
    eps = max(0.004 * (H / 1.75), 1e-4)
    segs = {b.name: (np.array(b.head_local, dtype=np.float64),
                     np.array(b.tail_local, dtype=np.float64)) for b in arm.data.bones}
    body_bones = [b for b in BODY_BONES if b in segs]
    report = {"rigid": [], "blend": [], "soft": [], "nearest": [],
              "heat_ok": [], "heat_fallback": [], "unmatched": []}

    for part in parts:
        obj = part.obj
        P = part.verts
        n = len(P)
        kind, spec = classify_part(part, H)
        if kind == "rigid":
            # normalise weights and check they are 50/50 or 100%
            tot = sum(spec.values())
            items = [(b, w / tot) for b, w in spec.items() if b in segs]
            if not items:
                kind, spec = "nearest", None
            else:
                # batch by quantised value
                cache = {}
                obj.vertex_groups.clear()
                per_q = quantize_weights(items)
                for b, q in per_q:
                    _group(obj, cache, b).add(list(range(n)), q / float(QUANT), "REPLACE")
                ensure_bound(obj, arm)
                if len(per_q) == 1:
                    report["rigid"].append((obj.name, per_q[0][0]))
                else:
                    report["blend"].append((obj.name, ["%s:%d" % (b, q) for b, q in per_q]))
                continue
        if kind == "soft":
            cands = [b for b in spec if b in segs]
            qlists = distance_weights_for_part(P, cands, segs, eps, power=4.0)
            write_quantized(obj, qlists)
            ensure_bound(obj, arm)
            report["soft"].append((obj.name, cands))
            continue
        if kind == "nearest":
            c = part.centroid
            best, bd = None, 1e30
            for b in body_bones:
                a1, b1 = segs[b]
                ab = b1 - a1
                L2 = float(ab @ ab)
                t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, float((c - a1) @ ab) / L2))
                d = float(np.linalg.norm(c - (a1 + t * ab)))
                if d < bd:
                    bd, best = d, b
            obj.vertex_groups.clear()
            _group(obj, {}, best).add(list(range(n)), 1.0, "REPLACE")
            ensure_bound(obj, arm)
            report["nearest"].append((obj.name, best, round(bd, 4)))
            continue
        if kind == "organic":
            if opts.get("organic", "auto") == "distance":
                used = _organic_distance(obj, arm, P, body_bones, segs, eps, report)
            else:
                ok = _try_heat(arm, obj)
                if ok:
                    ok2 = _cleanup_existing(obj, segs, H)
                else:
                    ok2 = False
                if ok and ok2:
                    report["heat_ok"].append(obj.name)
                    continue
                # heat failed or left unweighted verts -> deterministic fallback
                used = _organic_distance(obj, arm, P, body_bones, segs, eps, report)
            continue
        report["unmatched"].append(obj.name)

    # final validation/normalisation pass over every part
    stats = finalize_all(arm, parts)
    return report, stats


def _organic_distance(obj, arm, P, body_bones, segs, eps, report):
    qlists = distance_weights_for_part(P, body_bones, segs, eps, power=POWER)
    write_quantized(obj, qlists)
    ensure_bound(obj, arm)
    report["heat_fallback"].append(obj.name)
    return qlists


def _run_heat(arm, obj):
    """Parent-with-automatic-weights on obj. Returns unweighted fraction or None."""
    # Parent-set operator is picky: armature active, mesh selected, object mode.
    try:
        bpy.ops.object.mode_set(mode="OBJECT")
    except Exception:
        pass
    for m in list(obj.modifiers):
        if m.type == "ARMATURE":
            obj.modifiers.remove(m)
    obj.vertex_groups.clear()
    obj.parent = None
    # exclude helper bones from the heat solve
    hidden = []
    for n in NON_BODY_BONES:
        b = arm.data.bones.get(n)
        if b is not None and b.use_deform:
            b.use_deform = False
            hidden.append(b)
    try:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        res = bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        ok = "FINISHED" in res
    except Exception as exc:
        print("QUICKRIG heat error on %s: %s" % (obj.name, exc))
        ok = False
    finally:
        for b in hidden:
            b.use_deform = True
    if not ok:
        return None
    # Check coverage
    groups = {g.index: g.name for g in obj.vertex_groups}
    valid = set(groups.values())
    if not valid:
        return None
    unweighted = 0
    for v in obj.data.vertices:
        s = sum(g.weight for g in v.groups if groups.get(g.group) in valid and g.weight > 0)
        if s <= 1e-5:
            unweighted += 1
    frac = unweighted / max(len(obj.data.vertices), 1)
    print("QUICKRIG heat %s: unweighted %.1f%% (%d)" % (obj.name, frac * 100.0, unweighted))
    return frac


def _try_heat(arm, obj):
    """Run Blender bone-heat (ARMATURE_AUTO). Returns True if it produced weights.
    If the direct solve fails (typical for scan meshes split into thousands of open
    shells at UV seams), retry on a watertight voxel-remesh proxy and transfer the
    weights back by nearest-surface interpolation."""
    frac = _run_heat(arm, obj)
    if frac is not None and frac <= 0.02:
        ensure_bound(obj, arm)
        return True
    if _heat_proxy(arm, obj):
        return True
    return False


def _heat_proxy(arm, obj):
    """Bone-heat on a voxel-remeshed watertight copy, transferred back to obj.
    Retries with a few voxel sizes: heat can fail on one tessellation and solve
    on the next (seen on a 1.8 m scan: 0.006*H failed, other sizes work)."""
    for mul in (0.006, 0.0075, 0.009, 0.005, 0.0045, 0.012):
        if _heat_proxy_once(arm, obj, mul):
            return True
    return False


def _heat_proxy_once(arm, obj, voxel_mul=0.006):
    """One voxel-remesh proxy attempt for _heat_proxy."""
    proxy = obj.copy()
    proxy.data = obj.data.copy()
    proxy.name = obj.name + "__heatproxy"
    proxy.data.name = proxy.name
    coll = obj.users_collection[0] if obj.users_collection else bpy.context.scene.collection
    coll.objects.link(proxy)
    proxy.parent = None
    proxy.matrix_parent_inverse.identity()
    proxy.matrix_world = obj.matrix_world.copy()
    for m in list(proxy.modifiers):
        proxy.modifiers.remove(m)
    proxy.vertex_groups.clear()
    try:
        bpy.ops.object.mode_set(mode="OBJECT")
    except Exception:
        pass
    zs = [v.co.z for v in proxy.data.vertices]
    h = (max(zs) - min(zs)) if zs else 1.0
    proxy.data.remesh_voxel_size = max(h * voxel_mul, 1e-5)
    proxy.data.remesh_voxel_adaptivity = 0.0
    bpy.ops.object.select_all(action="DESELECT")
    proxy.select_set(True)
    bpy.context.view_layer.objects.active = proxy
    try:
        res = bpy.ops.object.voxel_remesh()
    except Exception as exc:
        print("QUICKRIG heat proxy remesh failed on %s: %s" % (obj.name, exc))
        res = set()
    if "FINISHED" not in res or len(proxy.data.vertices) < 100:
        bpy.data.objects.remove(proxy, do_unlink=True)
        return False
    mod = proxy.modifiers.new("qh_smooth", "SMOOTH")
    mod.factor = 0.5
    mod.iterations = 2
    try:
        bpy.ops.object.modifier_apply(modifier=mod.name)
    except Exception:
        proxy.modifiers.remove(mod)
    print("QUICKRIG heat proxy %s: voxel %.4f -> %d verts" % (
        obj.name, proxy.data.remesh_voxel_size, len(proxy.data.vertices)))
    frac = _run_heat(arm, proxy)
    if frac is None or frac > 0.02:
        bpy.data.objects.remove(proxy, do_unlink=True)
        return False
    # transfer proxy weights to the original mesh (nearest face, interpolated)
    obj.vertex_groups.clear()
    for g in proxy.vertex_groups:
        if obj.vertex_groups.get(g.name) is None:
            obj.vertex_groups.new(name=g.name)
    for m in list(obj.modifiers):
        if m.type == "ARMATURE":
            obj.modifiers.remove(m)
    mod = obj.modifiers.new("qh_transfer", "DATA_TRANSFER")
    mod.object = proxy
    mod.use_vert_data = True
    mod.data_types_verts = {"VGROUP_WEIGHTS"}
    mod.vert_mapping = "POLYINTERP_NEAREST"
    mod.layers_vgroup_select_src = "ALL"
    mod.layers_vgroup_select_dst = "NAME"
    try:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        res = bpy.ops.object.modifier_apply(modifier=mod.name)
    except Exception as exc:
        print("QUICKRIG heat proxy transfer failed on %s: %s" % (obj.name, exc))
        res = set()
    bpy.data.objects.remove(proxy, do_unlink=True)
    if "FINISHED" not in res:
        obj.vertex_groups.clear()
        return False
    groups = {g.index: g.name for g in obj.vertex_groups}
    valid = set(groups.values())
    unweighted = 0
    for v in obj.data.vertices:
        s = sum(g.weight for g in v.groups if groups.get(g.group) in valid and g.weight > 0)
        if s <= 1e-5:
            unweighted += 1
    frac2 = unweighted / max(len(obj.data.vertices), 1)
    print("QUICKRIG heat proxy %s: transferred unweighted %.1f%% (%d)" % (
        obj.name, frac2 * 100.0, unweighted))
    if frac2 > 0.02:
        obj.vertex_groups.clear()
        return False
    ensure_bound(obj, arm)
    return True


def _cleanup_existing(obj, segs, H=1.0):
    """Read existing (heat) weights, drop long-range leakage (a bone can only
    influence verts within 0.06*H of the nearest bone segment), limit/normalise
    and rewrite quantised. Returns False if there is nothing usable."""
    group_names = [g.name for g in obj.vertex_groups]
    gidx_to_name = {i: n for i, n in enumerate(group_names)}
    valid = set(segs.keys())
    # heat only solves for body bones (Jaw/Eyes/Root are helper bones); locality
    # must be judged against the same set or faces collapse onto helper bones
    all_bones = [nm for nm in BODY_BONES if nm in valid]
    col = {nm: i for i, nm in enumerate(all_bones)}
    n = len(obj.data.vertices)
    P = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", P)
    P = P.reshape(n, 3)
    D = np.stack([seg_dist(P, segs[nm][0], segs[nm][1]) for nm in all_bones], axis=1)
    dmin = D.min(axis=1)
    margin = 0.06 * max(float(H), 1e-6)
    per = []
    any_w = False
    dropped = 0
    for v in obj.data.vertices:
        i = v.index
        lst = []
        for g in v.groups:
            nm = gidx_to_name.get(g.group)
            if nm in valid and g.weight > 1e-6:
                if nm == "Root" or D[i, col[nm]] > dmin[i] + margin:
                    dropped += 1
                    continue
                lst.append((nm, g.weight))
        if lst:
            any_w = True
        else:
            lst = [(all_bones[int(np.argmin(D[i]))], 1.0)]
        per.append(quantize_weights(lst))
    if dropped:
        print("QUICKRIG weight cleanup %s: dropped %d far weights" % (obj.name, dropped))
    if not any_w:
        return False
    write_quantized(obj, per)
    return True


def finalize_all(arm, parts):
    """Validate + normalise every mesh; fill any empty vertices with nearest bone."""
    segs = {b.name: (np.array(b.head_local, dtype=np.float64),
                     np.array(b.tail_local, dtype=np.float64)) for b in arm.data.bones}
    body = [b for b in BODY_BONES if b in segs]
    stats = {"verts": 0, "filled": 0, "weighted_parts": 0}
    for part in parts:
        obj = part.obj
        gnames = [g.name for g in obj.vertex_groups]
        gmap = {i: n for i, n in enumerate(gnames)}
        per = []
        filled = 0
        for i, v in enumerate(obj.data.vertices):
            lst = []
            for g in v.groups:
                nm = gmap.get(g.group)
                if nm in segs and g.weight > 0:
                    lst.append((nm, g.weight))
            if not lst:
                filled += 1
                P = np.array([part.verts[i]], dtype=np.float64)
                best, bd = "Hips", 1e30
                for b in body:
                    a1, b1 = segs[b]
                    ab = b1 - a1
                    L2 = float(ab @ ab)
                    t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, float((P[0] - a1) @ ab) / L2))
                    d = float(np.linalg.norm(P[0] - (a1 + t * ab)))
                    if d < bd:
                        bd, best = d, b
                per.append([(best, QUANT)])
            else:
                # enforce top-4 + threshold 1% of max then normalise
                mx = max(w for _, w in lst)
                lst = [(b, w) for b, w in lst if w >= 0.01 * mx]
                per.append(quantize_weights(lst))
        write_quantized(obj, per)
        stats["verts"] += len(per)
        stats["filled"] += filled
        stats["weighted_parts"] += 1
    return stats

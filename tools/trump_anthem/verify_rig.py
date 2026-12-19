"""Audit the Trump rich rig (99 bones) in a built trump_character.blend and write a JSON report.
Run: blender --background --factory-startup --python tools/trump_anthem/verify_rig.py -- <trump_character.blend> <report.json>
Checks: bone hierarchy, per-mesh weights (unweighted / sums / max influences), per-bone coverage, unused deform bones,
and the anthem.gd blood-stream skinning contract (front-right suit strip locked to 'chest', head/ear region and legs)."""
import bpy, sys, json, math
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
BLEND = args[0]; OUT = args[1] if len(args) > 1 else None
bpy.ops.wm.open_mainfile(filepath=BLEND)
rig = bpy.data.objects["TrumpRig"]; bones = rig.data.bones
bone_names = [b.name for b in bones]
bset = set(bone_names)
rep = {"blend": BLEND, "bone_count": len(bone_names), "bones": {}, "meshes": {}, "bone_use": {}}

def wdict(ob, v, idx2name=None):
    return {ob.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > 0.0 and ob.vertex_groups[g.group].name in bset}

# ---- hierarchy
def chain(b):
    c = []
    while b is not None: c.append(b.name); b = b.parent
    return c[::-1]
children = {bn: [] for bn in bone_names}
for b in bones:
    if b.parent: children[b.parent.name].append(b.name)
for b in bones:
    rep["bones"][b.name] = {"parent": b.parent.name if b.parent else None, "head": [round(x, 4) for x in b.head_local], "tail": [round(x, 4) for x in b.tail_local],
                            "use_deform": bool(b.use_deform), "children": children[b.name]}

# ---- meshes (skinned only: those parented to the rig)
use = {bn: [0, 0.0, 0.0] for bn in bone_names}
tot_unw = 0; tot_bad = 0; max_inf = 0
for ob in bpy.data.objects:
    if ob.type != "MESH" or ob.parent != rig: continue
    me = ob.data; hist = {}; unw = 0; bad = 0; mx = 0; nan = 0
    for v in me.vertices:
        if not all(math.isfinite(c) for c in v.co): nan += 1
        ws = [(ob.vertex_groups[g.group].name, g.weight) for g in v.groups if g.weight > 0.0 and ob.vertex_groups[g.group].name in bset]
        k = len(ws); hist[k] = hist.get(k, 0) + 1
        if k == 0: unw += 1; continue
        s = sum(w for _, w in ws)
        if abs(s - 1.0) > 0.004: bad += 1
        for gn, gw in ws:
            u = use[gn]; u[0] += 1; u[2] += gw
            if gw > u[1]: u[1] = gw
        if k > mx: mx = k
    rep["meshes"][ob.name] = {"verts": len(me.vertices), "polys": len(me.polygons), "max_inf": mx, "unweighted": unw, "bad_sum": bad,
                              "inf_hist": {str(k): v for k, v in sorted(hist.items())}, "group_count": len(ob.vertex_groups), "nan_co": nan}
    tot_unw += unw; tot_bad += bad; max_inf = max(max_inf, mx)
rep["summary"] = {"unweighted": tot_unw, "bad_sum": tot_bad, "max_inf": max_inf}
# descendant sets (for "follows head rotation" checks: any bone in the head subtree moves rigidly with head)
def subtree(bn):
    out_ = [bn]
    for c in children[bn]: out_ += subtree(c)
    return out_
HEAD_SUB = set(subtree("head"))
rep["bone_use"] = {bn: {"verts": u[0], "max_w": round(u[1], 4), "sum_w": round(u[2], 2)} for bn, u in sorted(use.items())}
rep["unused_deform_bones"] = sorted([bn for bn, u in use.items() if u[0] == 0])

# ---- blood-stream skinning contract (godot/hula/scripts/anthem.gd _suit_skin: rest heights 0.752..1.655 -> "chest")
def pos(ob):
    me = ob.data; P = np.empty(len(me.vertices) * 3, dtype=np.float32); me.vertices.foreach_get("co", P); return P.reshape(-1, 3)
body = bpy.data.objects["TrumpBody"]; Pb = pos(body)
rows = []
for v in body.data.vertices:
    x, y, z = v.co
    if 0.76 <= z <= 1.650 and y < -0.05:
        rows.append((x, y, z, v.index))
strip = {"x0": 0.094, "x1": 0.122}
lock_verts = [r for r in rows if strip["x0"] <= r[0] <= strip["x1"]]
max_other = 0.0; min_chest = 1.0; n_lock = 0; worst = None
for (x, y, z, vi) in lock_verts:
    w = wdict(body, body.data.vertices[vi])
    chest = w.get("chest", 0.0)
    if chest > 0.0:
        n_lock += 1
        other = 1.0 - chest
        if other > max_other: max_other = other; worst = [round(x, 4), round(y, 4), round(z, 4), {k: round(v, 3) for k, v in w.items()}]
        min_chest = min(min_chest, chest)
wide = []
for (x, y, z, vi) in rows:
    if 0.080 <= x <= 0.136:
        w = wdict(body, body.data.vertices[vi]); other = 1.0 - w.get("chest", 0.0)
        wide.append((other, x, y, z))
wide.sort(reverse=True)
rep["blood_contract"] = {
    "strip_x": strip, "strip_verts_with_chest": n_lock, "strip_max_non_chest_weight": round(max_other, 4), "strip_worst": worst,
    "strip_median_non_chest": round(float(np.median([1.0 - wdict(body, body.data.vertices[vi]).get("chest", 0.0) for (_, _, _, vi) in lock_verts])), 4) if lock_verts else None,
    "wide_band_0.080_0.136_max_non_chest": [[round(o, 3), round(x, 3), round(y, 3), round(z, 3)] for (o, x, y, z) in wide[:6]],
}
# head/ear region: BLOOD_PATH points above z=1.655 (converted from godot (x,y,z) -> blender (x,-z,y)); nearest skin vertex weights
BLOOD_TOP = [(0.086, 1.775, 0.040), (0.085, 1.735, 0.040), (0.078, 1.700, 0.068), (0.064, 1.668, 0.082), (0.062, 1.642, 0.096),
             (0.078, 1.620, 0.112), (0.098, 1.600, 0.132), (0.104, 1.565, 0.145)]
head = bpy.data.objects["TrumpHead"]; Ph = pos(head)
rep["blood_contract"]["head_points"] = []
for (gx, gy, gz) in BLOOD_TOP:
    q = np.array([gx, -gz, gy]); d = np.linalg.norm(Ph - q, axis=1); vi = int(d.argmin())
    w = wdict(head, head.data.vertices[vi]); hsub = sum(v for k, v in w.items() if k in HEAD_SUB)
    rep["blood_contract"]["head_points"].append({"godot": [gx, gy, gz], "nearest_vert_dist": round(float(d[vi]), 4), "head_subtree_w": round(hsub, 3),
                                                 "weights": {k: round(v, 3) for k, v in w.items()}})
byw = {}
for v in body.data.vertices:
    x, y, z = v.co
    if 0.085 <= x <= 0.135 and y < -0.03:
        w = wdict(body, v)
        if "thigh.L" in w or "shin.L" in w:            # trouser leg verts (leg strip of the blood path)
            if z > 0.60: byw.setdefault("thigh.L", []).append(w.get("thigh.L", 0.0))
            elif z < 0.50: byw.setdefault("shin.L", []).append(w.get("shin.L", 0.0))
rep["blood_contract"]["legs_min_expected_weight"] = {k: round(min(v), 3) for k, v in byw.items()}
rep["blood_contract"]["legs_counts"] = {k: len(v) for k, v in byw.items()}

if OUT:
    json.dump(rep, open(OUT, "w"), indent=1)
print("VERIFY bones=%d meshes=%d unweighted=%d bad_sum=%d max_inf=%d unused=%s" % (len(bone_names), len(rep["meshes"]), tot_unw, tot_bad, max_inf, rep["unused_deform_bones"]))
bc = rep["blood_contract"]
print("VERIFY blood strip verts=%d max_non_chest=%.4f median_non_chest=%s wide_max=%s" % (bc["strip_verts_with_chest"], bc["strip_max_non_chest_weight"], bc["strip_median_non_chest"], bc["wide_band_0.080_0.136_max_non_chest"][:2]))
for hp in bc["head_points"]: print("VERIFY head pt", hp["godot"], "d=%.3f head_subtree=%.3f" % (hp["nearest_vert_dist"], hp["head_subtree_w"]), hp["weights"])
print("VERIFY legs", bc["legs_min_expected_weight"], bc["legs_counts"])

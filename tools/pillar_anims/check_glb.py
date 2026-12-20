"""Structural + numeric checks of a (edited) jeff_boss.glb against a clean source.

  py tools/pillar_anims/check_glb.py --src <clean.glb> --out <edited.glb> [--preview]
Checks: old animations byte-identical (accessors/bufferViews), new pillar_* clips present with expected
durations, loop clips have first key == last key, channel union complete, per-clip skinned bounds
(min Y, max |x|, z range, pelvis/head positions) and file size.
"""
import os, sys, json, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from glb_io import *
from anims import Studio
import clips as C

args = sys.argv[1:]
def arg(k, d=None):
    return args[args.index(k) + 1] if k in args else d

src = arg("--src"); out = arg("--out")
EXPECT = {"pillar_point": (2.4, True), "pillar_beckon": (2.0, True), "pillar_clap_sing": (2.0, True),
          "pillar_cast": (1.0, False), "pillar_throw": (1.3, False), "pillar_stagger": (1.0, False),
          "pillar_defeat": (3.5, False), "pillar_shit": (2.8, False)}

g0 = GLB(src); g1 = GLB(out)
a0, a1 = g0.js, g1.js
ok = True
def check(cond, msg):
    global ok
    print(("  OK   " if cond else "  FAIL ") + msg)
    if not cond: ok = False

print("== structure")
n0 = [a["name"] for a in a0["animations"]]; n1 = [a["name"] for a in a1["animations"]]
check(n1[:len(n0)] == n0, "old %d animations unchanged in order/name" % len(n0))
want = [k for k in EXPECT if k in n1]
check(all(k in n1 for k in EXPECT), "all new clips present: %s" % want)
check(len(n1) == len(n0) + len(EXPECT), "animation count %d -> %d" % (len(n0), len(n1)))
# old animation JSON identical
check(a1["animations"][:len(n0)] == a0["animations"], "old animation definitions identical (json)")
# every old accessor / bufferView / node / mesh / material identical
for key in ("accessors", "bufferViews", "nodes", "meshes", "materials", "skins", "scenes"):
    check(a1[key][:len(a0[key])] == a0[key], "%s[0:%d] identical" % (key, len(a0[key])))
# old BIN prefix identical
check(bytes(g1.bin[:len(g0.bin)]) == bytes(g0.bin), "BIN prefix (%d bytes) identical" % len(g0.bin))
check(g1.js["buffers"][0]["byteLength"] == len(g1.bin), "buffer byteLength matches BIN")
# new bufferViews in bounds
for bv in a1["bufferViews"][len(a0["bufferViews"]):]:
    if bv.get("byteOffset", 0) + bv["byteLength"] > len(g1.bin):
        check(False, "bufferView out of range"); break
else:
    check(True, "new bufferViews within BIN")

rig = Rig(g1)
# old clips re-sampled identical
for n in n0:
    c0 = Clip(rig, g0.js["animations"][n0.index(n)]); c1 = Clip(rig, g1.js["animations"][n1.index(n)])
    t = 0.37 * c0.dur
    s0, s1 = c0.sample(t), c1.sample(t)
    md = max(float(np.abs(s0[k] - s1[k]).max()) for k in s0)
    if md > 1e-6:
        check(False, "old clip %s differs (%.2g)" % (n, md)); break
else:
    check(True, "old clips sample identically")

print("== new clips")
rig.prep_bounds(9)
for a in a1["animations"][len(n0):]:
    name = a["name"]; chs = a["channels"]
    tg = [(c["target"]["node"], c["target"]["path"]) for c in chs]
    full = len(set(tg)) == 189 and all(0 <= nd < 63 for nd, _ in tg) and len(tg) == 189
    c = Clip(rig, a); dur = c.dur
    exp_dur, loop = EXPECT.get(name, (None, False))
    s0 = c.sample(0.0); s1 = c.sample(dur)
    seam = 0.0
    for k in s0:
        if k[1] == "rotation":
            seam = max(seam, float(1.0 - abs(np.dot(s0[k], s1[k]))))
        else:
            seam = max(seam, float(np.abs(s0[k] - s1[k]).max()))
    # bounds over keys
    lo = np.array([1e9] * 3); hi = -lo; miny = 1e9; pelvis = []; 
    nk = max(len(rig.glb.acc(s["input"])) for s in a["samplers"])
    for i in range(0, nk, max(1, nk // 24)):
        p = rig.clip_pose(c, dur * i / (nk - 1))
        l, h = rig.skin_bounds(p)
        if l[1] < miny:
            miny = l[1]; worst_t = dur * i / (nk - 1)
        lo = np.minimum(lo, l); hi = np.maximum(hi, h)
    pf = rig.clip_pose(c, dur)
    M = rig.pose_world(pf)
    hp = M[rig.ki("hips"), :3, 3]; hd = M[rig.ki("head"), :3, 3]; hL = M[rig.ki("hand.L"), :3, 3]; hR = M[rig.ki("hand.R"), :3, 3]
    print("%-16s dur %.4fs (want %s) loop=%s seam=%.2e full189=%s keys=%d  minY=%.3f@%.2fs  x[%.2f,%.2f] z[%.2f,%.2f]  final: hips(%.2f,%.2f,%.2f) head(%.2f,%.2f,%.2f) hands L(%.2f,%.2f,%.2f) R(%.2f,%.2f,%.2f)" % (
        name, dur, exp_dur, loop, seam, full, nk, miny, worst_t, lo[0], hi[0], lo[2], hi[2], *hp, *hd, *hL, *hR))
    check(abs(dur - (exp_dur or dur)) < 2e-3, "%s duration" % name)
    check(full, "%s covers all 189 (node, path) targets" % name)
    if loop:
        check(seam < 1e-5, "%s loop seam pose equal (%.2e)" % (name, seam))
    check(miny > -0.02 and miny < 0.05, "%s stays on the floor (minY %.3f)" % (name, miny))
print("== special checks")
clips_new = {a["name"]: Clip(rig, a) for a in a1["animations"][len(n0):]}
if "pillar_defeat" in clips_new:
    c = clips_new["pillar_defeat"]; D = c.dur
    rig.prep_bounds(3)
    pa = c.sample(D - 0.70); pb = c.sample(D)
    hold = 0.0
    for k in pa:
        if k[1] == "rotation":
            hold = max(hold, float(1 - abs(np.dot(pa[k], pb[k]))))
        else:
            hold = max(hold, float(np.abs(pa[k] - pb[k]).max()))
    check(hold < 1e-5, "pillar_defeat holds pose over the last 0.70 s (max change %.2e)" % hold)
    pf = rig.clip_pose(c, D)
    M = rig.pose_world(pf)
    lo, hi = rig.skin_bounds(pf)
    R = float(max(np.hypot(x, z) for x in (lo[0], hi[0]) for z in (lo[2], hi[2])))
    hp = M[rig.ki("hips"), :3, 3]; hd = M[rig.ki("head"), :3, 3]
    check(R < 1.5, "pillar_defeat final pose within 1.5 m of origin (max radius %.2f m, x[%.2f,%.2f] z[%.2f,%.2f])" % (R, lo[0], hi[0], lo[2], hi[2]))
    check(lo[1] > -0.02, "pillar_defeat final pose above floor (minY %.3f)" % lo[1])
    print("  final KO: pelvis(hips) at (%.2f, %.2f, %.2f), head at (%.2f, %.2f, %.2f), bbox y[%.2f, %.2f]" % (*hp, *hd, lo[1], hi[1]))
if "pillar_shit" in clips_new:
    c = clips_new["pillar_shit"]; D = c.dur
    def facing(t):
        M = rig.pose_world(rig.clip_pose(c, t))
        v = M[rig.ki("chest"), :3, :3] @ rig.W0[rig.ki("chest")].T @ np.array([0, 0, 1.0])
        return float(np.degrees(np.arctan2(v[0], v[2])))
    print("  pillar_shit chest facing yaw (deg, 0 = at camera, 180 = back to camera): t=0 %.0f, t=0.5 %.0f, t=1.0 %.0f, t=1.7 %.0f, t=2.1 %.0f, t=2.8 %.0f" % (
        facing(0.0), facing(0.5), facing(1.0), facing(1.7), facing(2.1), facing(D)))
    check(abs(facing(0.0)) < 15 and abs(abs(facing(0.55)) - 180) < 25 and abs(facing(D)) < 15, "pillar_shit turns away and back")
print("file size src %d -> out %d bytes (%.2f MB)" % (os.path.getsize(src), os.path.getsize(out), os.path.getsize(out) / 1048576.0))
print("RESULT:", "ALL OK" if ok else "PROBLEMS")

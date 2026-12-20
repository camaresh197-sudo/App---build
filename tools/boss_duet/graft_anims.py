#!/usr/bin/env python3
"""graft_anims.py: copy named animations from one GLB into another at the glTF level (Wren v40, 2026-12-20).

For when a move was authored against a different build of the same rig (the dev loop's own .blend inputs differ from the
ones the installed GLBs came from): everything in DST (meshes, shape keys, hair, the other clips) stays byte-identical,
SRC's clips replace/extend it. Nodes are matched by name; the two rigs' joint rest poses are compared first.
  python3 tools/boss_duet/graft_anims.py --src A.glb --dst B.glb --out B.glb --anims duo_shit,duo_makeout
"""
import argparse, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pillar_anims"))
from glb_io import GLB, Rig

ap = argparse.ArgumentParser(); ap.add_argument("--src", required=True); ap.add_argument("--dst", required=True)
ap.add_argument("--out", required=True); ap.add_argument("--anims", required=True); ap.add_argument("--max-rest-diff", type=float, default=0.02)
a = ap.parse_args()
S, D = GLB(a.src), GLB(a.dst)
rs, rd = Rig(S), Rig(D)
common = [n for n in rs.jname if n in rd.jidx]
dt = max(float(np.abs(rs.rest_t[rs.jidx[n]] - rd.rest_t[rd.jidx[n]]).max()) for n in common)
dr = max(float(np.abs(rs.rest_r[rs.jidx[n]] - rd.rest_r[rd.jidx[n]]).max()) for n in common)
print("joints: src %d dst %d common %d; rest diff max translation %.4f rotation %.4f" % (len(rs.jname), len(rd.jname), len(common), dt, dr))
assert dt <= a.max_rest_diff and dr <= a.max_rest_diff, "the rigs' rest poses differ: a grafted clip would pose a different skeleton"
dnode = {n.get("name"): i for i, n in enumerate(D.js["nodes"])}
snode = {i: n.get("name") for i, n in enumerate(S.js["nodes"])}
for nm in a.anims.split(","):
    src = next((x for x in S.js["animations"] if x.get("name") == nm), None)
    assert src is not None, "%s not in src" % nm
    D.js["animations"] = [x for x in D.js["animations"] if x.get("name") != nm]
    smp, ch, cache = [], [], {}
    for c in src["channels"]:
        tn = snode[c["target"]["node"]]
        if tn not in dnode: print("  skip channel on missing node", tn); continue
        sp = src["samplers"][c["sampler"]]
        key = c["sampler"]
        if key not in cache:
            tin = S.acc(sp["input"]).astype(float).reshape(-1)
            out = S.acc(sp["output"]).astype(float)
            typ = S.js["accessors"][sp["output"]]["type"]
            ia = D.append_acc_f32(tin, "SCALAR", minmax=True)
            oa = D.append_acc_f32(out, typ)
            smp.append({"input": ia, "output": oa, "interpolation": sp.get("interpolation", "LINEAR")}); cache[key] = len(smp) - 1
        ch.append({"sampler": cache[key], "target": {"node": dnode[tn], "path": c["target"]["path"]}})
    D.js["animations"].append({"name": nm, "samplers": smp, "channels": ch})
    print("grafted %-14s %d channels" % (nm, len(ch)))
print("WROTE", a.out, D.save(a.out), "bytes,", len(D.js["animations"]), "animations")

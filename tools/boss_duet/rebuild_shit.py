#!/usr/bin/env python3
"""duo_shit v55: back to the v48 hold-cheeks-open / slap / kiss beat (6d6c8b7^) on the current Jeff v3 + Patrick v2 rigs.

User (2026-12-22): "put the shitting back to Patrick holding his buttcheeks open again. He also spins toward the crowd, but
Patrick doesn't also. Just have him turn his butt toward Patrick because he ends up doing way too much turning when he
faces the crowd." -> the pair is turned rigidly 26 deg (SEAT_Z -116 -> -90) so Jeff's butt points straight at Patrick
(side-on to the camera) for the whole beat, and both turn back to the front together (frames 78-96).

Pipeline (verified: fluid(old_J) == shipped jeff_boss.glb for every channel):
  1. git show 6d6c8b7^:jeff_boss.glb / patrick.glb -> the v48 duo_shit clip (old rigs)
  2. copy duo_shit onto the v2/v3 fluid input rigs (070793ca: jeff_boss.glb / patrick.glb), matching nodes by name
     (old rig-only bones butt.L/R are replaced below by the current rig's glute.L/R translation = cheek spread)
  3. rigid pair yaw about the pair centre on Root rotation+translation (J marker -GAP/2, P marker +GAP/2), frames 10-20 in,
     hold, 78-96 back to front
  4. tools/boss_jeff/v2/fluid.py (J) and tools/boss_starfish/v2/fluid.py (P) -> same rigs as the shipped GLBs
  5. add butt.L slide track (v48 spread, +-0.032 m) to glute.L/R translation in the Jeff output
  6. graft_anims.py duo_shit onto godot/hula/art/{jeff_boss,patrick}.glb
  7. data_boss_moves.json: duo_shit.anus track from the new Jeff clip, hit = v48 [0.733, 1.8, 2.267]

  python3 tools/boss_duet/rebuild_shit.py [--work DIR] [--no-install]
"""
import argparse, json, os, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "pillar_anims"))
from glb_io import GLB, Rig, Clip

GAP = 0.75
V48 = "6d6c8b7^"
INPUTS = "070793ca"


def sh(cmd):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("failed: %s\n%s\n%s" % (" ".join(cmd), r.stdout[-2000:], r.stderr[-2000:]))
    return r.stdout


def replace_anim(dst, src, name="duo_shit"):
    dnode = {n.get("name"): i for i, n in enumerate(dst.js["nodes"])}
    snode = {i: n.get("name") for i, n in enumerate(src.js["nodes"])}
    src_an = next(x for x in src.js["animations"] if x.get("name") == name)
    dst.js["animations"] = [x for x in dst.js["animations"] if x.get("name") != name]
    smp, ch, cache, skipped = [], [], {}, []
    for c in src_an["channels"]:
        tn = snode[c["target"]["node"]]
        if tn not in dnode:
            skipped.append(tn); continue
        sp = src_an["samplers"][c["sampler"]]; key = c["sampler"]
        if key not in cache:
            tin = src.acc(sp["input"]).astype(float).reshape(-1)
            out = src.acc(sp["output"]).astype(float)
            typ = src.js["accessors"][sp["output"]]["type"]
            ia = dst.append_acc_f32(tin, "SCALAR", minmax=True); oa = dst.append_acc_f32(out, typ)
            smp.append({"input": ia, "output": oa, "interpolation": sp.get("interpolation", "LINEAR")}); cache[key] = len(smp) - 1
        ch.append({"sampler": cache[key], "target": {"node": dnode[tn], "path": c["target"]["path"]}})
    dst.js["animations"].append({"name": name, "samplers": smp, "channels": ch})
    print("  replaced %s: %d channels, skipped %s" % (name, len(ch), sorted(set(skipped))))


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def delta_deg(f):
    return 26.0 * ss(10, 20, f) * (1.0 - ss(78, 96, f))


def yaw_pair(glb, marker_x, name="duo_shit"):
    a = next(x for x in glb.js["animations"] if x.get("name") == name)
    root = next(i for i, n in enumerate(glb.js["nodes"]) if n.get("name") == "Root")
    marker = np.array([marker_x, 0.0, 0.0])
    for c in a["channels"]:
        if c["target"]["node"] != root: continue
        sp = a["samplers"][c["sampler"]]; path = c["target"]["path"]
        tin = glb.acc(sp["input"]).astype(float).reshape(-1); out = glb.acc(sp["output"]).astype(float).copy()
        deg = np.array([delta_deg(round(t * 30.0)) for t in tin])
        if path == "rotation":
            ang = np.radians(deg); qd = np.stack([np.zeros_like(ang), np.sin(ang / 2), np.zeros_like(ang), np.cos(ang / 2)], 1)
            x1, y1, z1, w1 = qd.T; x2, y2, z2, w2 = out.T
            out = np.stack([w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2], 1)
        elif path == "translation":
            for i in range(len(out)):
                an = np.radians(deg[i]); cc, sn = np.cos(an), np.sin(an); v = out[i] + marker
                out[i] = np.array([cc * v[0] + sn * v[2], v[1], -sn * v[0] + cc * v[2]]) - marker
        sp["input"] = glb.append_acc_f32(tin, "SCALAR", minmax=True)
        sp["output"] = glb.append_acc_f32(out, "VEC4" if path == "rotation" else "VEC3")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--work"); ap.add_argument("--no-install", action="store_true")
    a = ap.parse_args()
    w = a.work or os.path.join(os.environ.get("TEMP", "/tmp"), "opencode", "shit_rebuild")
    os.makedirs(w, exist_ok=True)
    for rev, path, fn in ((V48, "godot/hula/art/jeff_boss.glb", "j48.glb"), (V48, "godot/hula/art/patrick.glb", "p48.glb"),
                          (INPUTS, "godot/hula/art/jeff_boss.glb", "old_J.glb"), (INPUTS, "godot/hula/art/patrick.glb", "old_P.glb")):
        open(os.path.join(w, fn), "wb").write(subprocess.check_output(["git", "show", rev + ":" + path], cwd=ROOT))
    # 1-3: clip from v48 + 26 deg pair turn on the fluid input rigs
    J48 = GLB(os.path.join(w, "j48.glb")); OJ = GLB(os.path.join(w, "old_J.glb"))
    replace_anim(OJ, J48); yaw_pair(OJ, -GAP / 2); OJ.save(os.path.join(w, "rig_J_new.glb"))
    P48 = GLB(os.path.join(w, "p48.glb")); OP = GLB(os.path.join(w, "old_P.glb"))
    replace_anim(OP, P48); yaw_pair(OP, GAP / 2); OP.save(os.path.join(w, "rig_P_new.glb"))
    # 4: fluid
    sh([sys.executable, "tools/boss_jeff/v2/fluid.py", os.path.join(w, "rig_J_new.glb"), os.path.join(w, "tmp_J.glb")])
    sh([sys.executable, "tools/boss_starfish/v2/fluid.py", os.path.join(w, "rig_P_new.glb"), os.path.join(w, "tmp_P.glb")])
    # 5: cheek spread (v48 butt.L slide) on the current rig's glute bones
    src = next(x for x in J48.js["animations"] if x.get("name") == "duo_shit")
    ns = {i: n.get("name") for i, n in enumerate(J48.js["nodes"])}
    c6 = next(c for c in src["channels"] if ns[c["target"]["node"]] == "butt.L" and c["target"]["path"] == "translation")
    o6 = J48.acc(src["samplers"][c6["sampler"]]["output"]).astype(float)
    delta = o6[:, 0] - o6[0, 0]
    G = GLB(os.path.join(w, "tmp_J.glb")); R = Rig(G)
    Mrest = R.local_to_world(R.rest_t, R.rest_r)
    pname = R.names[R.parent[R.idx["glute.L"]]]; pj = R.jidx.get(pname)
    Pw = Mrest[pj][:3, :3] if pj is not None else np.eye(3)
    an = next(x for x in G.js["animations"] if x.get("name") == "duo_shit")
    ns = {i: n.get("name") for i, n in enumerate(G.js["nodes"])}
    for nm, wdir in (("glute.L", np.array([1.0, 0, 0])), ("glute.R", np.array([-1.0, 0, 0]))):
        c = next(c for c in an["channels"] if ns[c["target"]["node"]] == nm and c["target"]["path"] == "translation")
        sp = an["samplers"][c["sampler"]]
        tin = G.acc(sp["input"]).astype(float).reshape(-1); out = G.acc(sp["output"]).astype(float).copy()
        assert len(tin) == len(delta)
        out = out + delta[:, None] * (Pw.T @ wdir)[None, :]
        sp["input"] = G.append_acc_f32(tin, "SCALAR", minmax=True); sp["output"] = G.append_acc_f32(out, "VEC3")
    G.save(os.path.join(w, "tmp_J2.glb"))
    # 6: graft onto shipped GLBs
    out = os.path.join(w, "out"); os.makedirs(out, exist_ok=True)
    print(sh([sys.executable, "tools/boss_duet/graft_anims.py", "--src", os.path.join(w, "tmp_J2.glb"), "--dst",
              "godot/hula/art/jeff_boss.glb", "--out", os.path.join(out, "jeff_boss.glb"), "--anims", "duo_shit"]))
    print(sh([sys.executable, "tools/boss_duet/graft_anims.py", "--src", os.path.join(w, "tmp_P.glb"), "--dst",
              "godot/hula/art/patrick.glb", "--out", os.path.join(out, "patrick.glb"), "--anims", "duo_shit"]))
    # 7: anus track for the data json
    RJ = Rig(GLB(os.path.join(out, "jeff_boss.glb")))
    an = next(x for x in RJ.glb.js["animations"] if x.get("name") == "duo_shit"); C = Clip(RJ, an)
    MM = RJ.local_to_world(RJ.rest_t, RJ.rest_r); hk = RJ.jidx["hips"]; ANUS = np.array([0.0, 0.87, -0.075])
    track = []
    for f in range(101):
        ch = C.sample(f / 30.0); Jn = RJ.J
        rot = np.array([ch.get((k, "rotation"), RJ.rest_r[k]) for k in range(Jn)])
        tr = np.array([ch.get((k, "translation"), RJ.rest_t[k]) for k in range(Jn)])
        T = RJ.local_to_world(tr, rot)[hk] @ np.linalg.inv(MM[hk])
        p = T[:3, :3] @ ANUS + T[:3, 3]
        track.append([round(float(p[0]), 3), round(float(p[1]), 3)])
    print("anus f22", track[22], "f32", track[32], "f38", track[38])
    if a.no_install:
        json.dump(track, open(os.path.join(w, "anus_track.json"), "w")); return
    dp = os.path.join(ROOT, "godot/hula/data/data_boss_moves.json")
    d = json.load(open(dp, encoding="utf-8"))
    d["duo_shit"]["anus"] = track; d["duo_shit"]["hit"] = [0.733, 1.8, 2.267]
    json.dump(d, open(dp, "w", encoding="utf-8"), indent=1, sort_keys=True)
    for g in ("jeff_boss.glb", "patrick.glb"):
        open(os.path.join(ROOT, "godot/hula/art", g), "wb").write(open(os.path.join(out, g), "rb").read())
    print("installed; now run Godot --import + smoke test")


if __name__ == "__main__":
    main()

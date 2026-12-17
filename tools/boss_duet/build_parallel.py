#!/usr/bin/env python3
"""Parallel front end for build_duet.py: same outputs as one full `blender -b -P build_duet.py -- ...` run, N processes.

  python3 build_parallel.py --jeff JEFF.blend --patrick PAT.blend --out OUT [--art ART] [--data DATA.json]
        [--shards 3] [--moves a,b,c] [--costs name=minutes,...] [--blender blender]

1. splits the move list (default: every want("...") name found in build_duet.py) into N shards balanced by rough cost,
   and runs `blender -b -P build_duet.py -- --only <shard> --out OUT/shard_i --data OUT/shard_i/moves.json` for each
   (never --art: a shard GLB would lack the other shards' moves). Every shard also runs duo_groove: its planted foot
   positions (GROOVE_PIN) are applied to every later move of a full run, so each shard must compute them; only the
   shard that owns duo_groove contributes its actions/moves/plant stats/CLIPs to the result.
2. merge step (merge_export.py, one blender process): opens shard 0's duet.blend, appends every other shard's J__/P__
   actions, saves OUT/duet.blend, then execs the tail of build_duet.py (from the "Wren v41: each character's own solo
   actions get planted" comment to the end: solo re-planting + per-character GLB export), read from the file itself, so
   the export is the very same code. Also writes the merged DATA json, OUT/log.txt (all shard logs incl. CLIP lines)
   and OUT/plant_stats.json.
"""
import sys, os, re, json, subprocess, time, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--jeff", required=True); ap.add_argument("--patrick", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--art"); ap.add_argument("--data"); ap.add_argument("--shards", type=int, default=3)
ap.add_argument("--moves"); ap.add_argument("--costs", default=""); ap.add_argument("--blender", default="blender")
a = ap.parse_args()
OUT = os.path.abspath(a.out); os.makedirs(OUT, exist_ok=True)
src = open(os.path.join(HERE, "build_duet.py")).read()
order = []
for n in re.findall(r'want\("([A-Za-z0-9_]+)"\)', src) + re.findall(r'\("(grapevine_[rl])", (?:True|False)\)', src):
    if n not in order: order.append(n)
moves = [m for m in (a.moves.split(",") if a.moves else order) if m]
unknown = [m for m in moves if m not in order]
if unknown: sys.exit("unknown moves (not in build_duet.py): %s" % unknown)
# rough minutes per move: paired moves ~4, a few heavier, solos (two characters) ~1
COST = {m: (4.0 if m.startswith("duo_") else 1.0) for m in order}
COST.update({"duo_shit": 5, "duo_dream": 5, "duo_line": 5, "duo_groove": 3, "spin_drop": 1.5, "throw": 1.5})
for kv in filter(None, a.costs.split(",")): COST[kv.split("=")[0]] = float(kv.split("=")[1])
GROOVE = "duo_groove"
n = max(1, min(a.shards, len(moves)))
shards = [[] for _ in range(n)]
load = [COST[GROOVE] + 2.0] * n          # every shard runs the groove move (pin) and the pose block
for m in sorted([m for m in moves if m != GROOVE], key=lambda m: -COST[m]):
    i = load.index(min(load)); shards[i].append(m); load[i] += COST[m]
owner = load.index(min(load)) if GROOVE in moves else -1       # -1: nobody keeps the groove's own action
print("shards (est. min): " + "; ".join("%d: %s ~%.0f" % (i, ",".join(s), load[i]) for i, s in enumerate(shards)),
      "| groove owner:", owner, flush=True)
t0 = time.time(); procs = []
for i, s in enumerate(shards):
    d = os.path.join(OUT, "shard_%d" % i); os.makedirs(d, exist_ok=True)
    mv = os.path.join(d, "moves.json")
    if os.path.exists(mv): os.remove(mv)
    cmd = [a.blender, "-b", "-P", os.path.join(HERE, "build_duet.py"), "--", "--jeff", os.path.abspath(a.jeff),
           "--patrick", os.path.abspath(a.patrick), "--out", d, "--data", mv, "--only", ",".join([GROOVE] + s)]
    procs.append((i, subprocess.Popen(cmd, stdout=open(os.path.join(d, "log.txt"), "w"), stderr=subprocess.STDOUT)))
bad = []
for i, p in procs:
    rc = p.wait(); print("shard %d done rc=%d after %.0fs" % (i, rc, time.time() - t0), flush=True)
    if rc != 0 or not os.path.exists(os.path.join(OUT, "shard_%d" % i, "moves.json")): bad.append(i)
if bad: sys.exit("shard(s) failed: %s (see OUT/shard_i/log.txt)" % bad)
spec = {"jeff": os.path.abspath(a.jeff), "patrick": os.path.abspath(a.patrick), "out": OUT, "art": a.art and os.path.abspath(a.art),
        "data": a.data and os.path.abspath(a.data), "shards": [os.path.join(OUT, "shard_%d" % i) for i in range(n)],
        "owner": owner, "groove": GROOVE, "src": os.path.join(HERE, "build_duet.py")}
json.dump(spec, open(os.path.join(OUT, "merge_spec.json"), "w"))
if a.art: os.makedirs(a.art, exist_ok=True)
rc = subprocess.call([a.blender, "-b", "-P", os.path.join(HERE, "merge_export.py"), "--", os.path.join(OUT, "merge_spec.json")],
                     stdout=open(os.path.join(OUT, "merge_log.txt"), "w"), stderr=subprocess.STDOUT)
print("merge rc=%d, total %.0fs" % (rc, time.time() - t0)); sys.exit(rc)

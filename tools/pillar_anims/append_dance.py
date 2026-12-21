"""Append the pillar_dance_* clips (dance.py) to a GLB at the glTF level (testing / final).
  python3 tools/pillar_anims/append_dance.py --src IN.glb --out OUT.glb [--only a,b]"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from glb_io import GLB, Rig
from bake import add_clip
import clips as C, dance as D
args = sys.argv[1:]
arg = lambda k, d=None: args[args.index(k) + 1] if k in args else d
src = os.path.abspath(arg("--src")); out = os.path.abspath(arg("--out")); only = arg("--only"); only = only.split(",") if only else None
glb = GLB(src); rig = Rig(glb)
C.register(rig, {})
CL = []
D.register_dance(CL)
names = {n for n, _, _ in CL}
glb.js['animations'] = [a for a in glb.js['animations'] if a.get('name') not in names]   # replace older same-named clips (their data stays in BIN until compact)
for name, dur, fn in CL:
    if only and name not in only: continue
    add_clip(glb, rig, name, fn, dur)
glb.save(out); print("WROTE", out, os.path.getsize(out))

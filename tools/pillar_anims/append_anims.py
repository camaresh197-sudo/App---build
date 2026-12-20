"""Append the seven Pillar of Jeff clips to jeff_boss.glb at the glTF level.

  py tools/pillar_anims/append_anims.py [--src IN.glb] [--out OUT.glb] [--only a,b] [--fps 30]
Default: src = out = godot/hula/art/jeff_boss.glb.  Source must not already contain any pillar_* clip
(use the backup, or --src <clean glb>); existing accessors / bufferViews / bytes are never modified:
new BIN bytes and JSON entries are appended after the existing ones.
"""
import os, sys, shutil, hashlib, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from glb_io import GLB, Rig, Clip
from bake import add_clip
import clips as C

ROOT = os.path.dirname(os.path.dirname(HERE))
DEF_GLB = os.path.join(ROOT, "godot", "hula", "art", "jeff_boss.glb")


def main():
    args = sys.argv[1:]
    def arg(k, d=None):
        return args[args.index(k) + 1] if k in args else d
    src = os.path.abspath(arg("--src", DEF_GLB)); out = os.path.abspath(arg("--out", DEF_GLB))
    only = arg("--only"); only = only.split(",") if only else None
    fps = int(arg("--fps", "30"))
    glb = GLB(src)
    rig = Rig(glb)
    names = [a.get("name") for a in glb.js.get("animations", [])]
    assert len(names) == len(set(names))
    have_pillar = [n for n in names if n.startswith("pillar_")]
    assert not have_pillar, "source already contains %s; use a clean source GLB" % have_pillar
    clips = {n: Clip(rig, a) for n, a in zip(names, glb.js["animations"])}
    C.register(rig, clips)
    for name, dur, fn in C.CLIPS:
        if only and name not in only:
            continue
        add_clip(glb, rig, name, fn, dur, fps=fps)
    glb.save(out)
    print("WROTE", out, os.path.getsize(out), "bytes, animations:", len(glb.js["animations"]))


if __name__ == "__main__":
    main()

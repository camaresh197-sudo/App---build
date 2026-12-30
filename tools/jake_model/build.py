"""Builds godot/hula/art/jake_model.glb: the 2-5 Jake (src/jake_i2m_apose.glb, a scan without a working face or fingers) on the first Jake's
skeleton, clips and face shapes (src/jake_old.glb), repainted and cut from 128 000 triangles to 38 000. About 4 minutes.
python3 tools/jake_model/build.py WORK_FOLDER [first step]      WORK_FOLDER takes 1.3 GB (use /dev/shm/...)
then: godot --headless --path godot/hula --import; python3 tools/jake_fight/dye.py jake
steps in brackets run side by side; every step can be run again alone from the work folder: python3 .../steps/hair_paint.py 2048"""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); work = os.path.abspath(sys.argv[1]); first = sys.argv[2] if len(sys.argv) > 2 else "unpack"
STEPS = [["unpack"], ["head_shape first"], ["body_fit"], ["head_shape"], ["body_cut"], ["body_paint 2048", "hair_paint 2048"], ["skin_paint", "props_seat"], ["model"]]      # the head is shaped twice: the neck it sits on needs the first one
os.makedirs(work, exist_ok=True); names = [[x.split()[0] for x in s] for s in STEPS]; at = max(i for i, s in enumerate(names) if first in s) if first != "unpack" else 0
for s in STEPS[at:]:
    t = time.time(); run = [(x, subprocess.Popen([sys.executable, os.path.join(HERE, "steps", x.split()[0] + ".py")] + x.split()[1:], cwd=work, stdout=open(os.path.join(work, x.split()[0] + ".log"), "w"), stderr=subprocess.STDOUT)) for x in s]
    for x, p in run:
        if p.wait(): print(open(os.path.join(work, x.split()[0] + ".log")).read()[-1500:]); sys.exit("step %s failed" % x)
    print("%-28s %5.1f s" % (" + ".join(s), time.time() - t), flush=True)
print(open(os.path.join(work, "model.log")).read())

"""Merge step of build_parallel.py (runs inside blender): see that file."""
import bpy, sys, os, json, ast, re, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plant
from mathutils import Vector, Quaternion
spec = json.load(open(sys.argv[sys.argv.index("--") + 1]))
JEFF_BLEND, PAT_BLEND, OUT, ART, DATA = spec["jeff"], spec["patrick"], spec["out"], spec["art"], spec["data"]
FPS = 30
G = spec["groove"]; sh = spec["shards"]; owner = spec["owner"]
def skip(i, name):       # non-owner shards also ran the groove (for its pin) but do not contribute it
    return name.split("__")[-1] == G and i != owner
bpy.ops.wm.open_mainfile(filepath=os.path.join(sh[0], "duet.blend"))
for a in list(bpy.data.actions):
    if skip(0, a.name): bpy.data.actions.remove(a)
for i in range(1, len(sh)):
    with bpy.data.libraries.load(os.path.join(sh[i], "duet.blend")) as (src, dst):
        dst.actions = [x for x in src.actions if x[1:3] == "__" and not skip(i, x)]
    for a in dst.actions: a.use_fake_user = True
names = [a.name for a in bpy.data.actions]
assert len(names) == len(set(names)) and not any(re.search(r"\.\d{3}$", x) for x in names), names
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "duet.blend"))
MOVES, LOG, CL, logs = {}, {}, {}, []
for i, d in enumerate(sh):
    m = json.load(open(os.path.join(d, "moves.json"))); m.pop("_note", None)
    MOVES.update({k: v for k, v in m.items() if not (k == G and i != owner)})
    ps = os.path.join(d, "plant_stats.json")
    if os.path.exists(ps): LOG.update({k: v for k, v in json.load(open(ps)).items() if not skip(i, k)})
    txt = open(os.path.join(d, "log.txt"), errors="replace").read()
    for line in txt.splitlines():
        mm = re.match(r"CLIP SUMMARY (\{.*\})", line)
        if mm: CL.update({k: v for k, v in ast.literal_eval(mm.group(1)).items() if not (k == G and i != owner)})
    logs.append("===== shard %d =====\n" % i + txt)
plant.LOG.update(LOG)
open(os.path.join(OUT, "log.txt"), "w").write("\n".join(logs) + "\nCLIP SUMMARY %s\n" % CL)
print("CLIP SUMMARY", CL)
if DATA:
    old = json.load(open(DATA)) if os.path.exists(DATA) else {}
    old.update(MOVES)
    old["_note"] = ("Boss moves from tools/boss_duet/build_duet.py: who plays it (J, P, or JP = both at once, standing GAP "
                    "apart), its length and the times of its touches, in seconds from its start.")
    json.dump(old, open(DATA, "w"), indent=1, sort_keys=True)
    print("WROTE", DATA)
def plant_log():
    json.dump(plant.LOG, open(os.path.join(OUT, "plant_stats.json"), "w"), indent=None)
# the tail of build_duet.py, verbatim: solo re-planting + each character's GLB export
text = open(spec["src"]).read()
i0 = text.index("# Wren v41: each character's own solo actions get planted here too")
assert "SOLO_PLANT = {" in text[i0:] and "bpy.ops.export_scene.gltf" in text[i0:]
scn = bpy.context.scene
def upd(): bpy.context.view_layer.update()
exec(compile(text[i0:], spec["src"], "exec"), globals())

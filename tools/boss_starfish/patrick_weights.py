# Patrick weights: inverse-distance^4 to bone segments, top 4 influences (Godot's limit).
# Per-part candidate bones keep the cheap method from tying across joints it should not
# (e.g. the tee never grabs a thigh). Runs after patrick_rig.py has parented the meshes.
import bpy, math
from mathutils import Vector

def seg_dist(p, a, b):
    ab = b - a
    L2 = ab.length_squared
    t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, (p - a).dot(ab) / L2))
    return (p - (a + ab * t)).length

# part-name prefix -> candidate bones; %s is the side suffix (L/R)
CAND = {
    "pelvis": ["hips", "spine"], "belt": ["hips", "spine"], "belly": ["hips", "spine", "belly"],
    "tee": ["hips", "spine", "chest", "chest_up"], "shirt_paper": ["chest", "chest_up", "spine"], "vest": ["spine", "chest", "chest_up", "neck"],
    "choker": ["neck", "chest_up"], "neck": ["neck", "head", "chest_up"],
    "thigh_%s": ["thigh.%s", "hips", "shin.%s"], "shin_%s": ["shin.%s", "thigh.%s", "foot.%s"],
    "knee_rip_%s": ["shin.%s", "thigh.%s"], "boot_%s": ["foot.%s", "toe.%s", "shin.%s"],
    "sleeve_%s": ["upperarm.%s", "shoulder.%s"],
    "upperarm_%s": ["upperarm.%s", "forearm.%s", "shoulder.%s"],
    "forearm_%s": ["forearm.%s", "upperarm.%s", "hand.%s"],
    "armjoint_%s": ["upperarm.%s", "forearm.%s"],
    "wristband_%s": ["forearm.%s", "hand.%s"],
    "armspots_%s": ["upperarm.%s", "forearm.%s"], "suckers_%s": ["upperarm.%s", "forearm.%s"],
    "hand_%s": ["hand.%s"] + ["%s_%d.%s" % (f, j, s) for f in ("index", "middle", "ring", "pinky", "thumb") for j in (1, 2, 3)],
    "tail": ["tail", "tail_2", "tail_tip", "tail_end"],
    "head": ["head"], "head_spots": ["head"], "head_tubercles": ["head"], "face_tape": ["head"],
    "brow_studs": ["head"], "socket_L": ["head"], "socket_R": ["head"], "teeth": ["head"],
    "mohawk": ["mohawk_1", "mohawk_2", "mohawk_3", "head"], "mohawk_tape": ["mohawk_1", "head"],
    "teeth_low": ["jaw"], "tongue": ["tongue_1", "tongue_2", "tongue_3", "jaw"], "lipring": ["jaw"],
    "eye_L": ["eye.L"], "eye_R": ["eye.R"], "lidU_L": ["lidU.L"], "lidL_L": ["lidL.L"],
    "lidU_R": ["lidU.R"], "lidL_R": ["lidL.R"],
}

def cand_for(name):
    for key, bones in CAND.items():
        if "%s" in key:
            for side in ("L", "R"):
                if name.startswith(key.replace("%s", side)):
                    return [b.replace("%s", side) for b in bones]
        elif name.startswith(key):
            return list(bones)
    return ["hips"]

def apply_weights(rig, max_inf=4, power=4.0):
    segs = {}
    for b in rig.data.bones:
        segs[b.name] = (b.head_local.copy(), b.tail_local.copy())
    missing = set()
    total_v = 0
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.name == "PatrickRig":
            continue
        cands = [c for c in cand_for(o.name) if c in segs]
        if not cands:
            cands = ["hips"]
        for c in cand_for(o.name):
            if c not in segs: missing.add(c)
        groups = {c: (o.vertex_groups.get(c) or o.vertex_groups.new(name=c)) for c in cands}
        for v in o.data.vertices:
            p = v.co
            ws = []
            for c in cands:
                a, b = segs[c]
                d = seg_dist(p, a, b)
                ws.append((1.0 / ((d + 0.004) ** power), c))
            ws.sort(reverse=True)
            ws = ws[:max_inf]
            tot = sum(w for w, _ in ws)
            if tot <= 0:
                continue
            for w, c in ws:
                groups[c].add([v.index], w / tot, "REPLACE")
        total_v += len(o.data.vertices)
    print("WEIGHTS verts=%d missing_bones=%s" % (total_v, sorted(missing) if missing else "none"))

apply_weights(RIG)

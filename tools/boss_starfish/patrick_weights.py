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
    "tee": ["hips", "spine", "chest", "chest_up"], "shirt_paper": ["hips", "spine", "chest", "chest_up"], "vest": ["spine", "chest", "chest_up", "neck"],
    "choker": ["neck", "chest_up"], "neck": ["neck", "head", "chest_up"],
    "thigh_%s": ["thigh.%s", "hips", "shin.%s"], "shin_%s": ["shin.%s", "thigh.%s", "foot.%s"],
    "knee_rip_%s": ["shin.%s", "thigh.%s"], "boot_%s": ["foot.%s", "toe.%s", "shin.%s"],
    "sleeve_%s": ["upperarm.%s", "shoulder.%s"],
    "upperarm_%s": ["upperarm.%s", "forearm.%s", "shoulder.%s"],
    "forearm_%s": ["forearm.%s", "upperarm.%s", "hand.%s"],
    "elbowjoint_%s": ["upperarm.%s"], "wristjoint_%s": ["forearm.%s"],
    "shoulderjoint_%s": ["upperarm.%s"], "kneejoint_%s": ["thigh.%s"], "hipjoint_%s": ["thigh.%s"],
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
    # exact names first: "tee" is a prefix of "teeth" and "teeth_low", which must ride the head / jaw, not the torso
    if name in CAND:
        return list(CAND[name])
    for key in sorted(CAND, key=len, reverse=True):
        if key == name: continue
        if "%s" in key:
            for side in ("L", "R"):
                if name.startswith(key.replace("%s", side)):
                    return [b.replace("%s", side) for b in CAND[key]]
        elif name.startswith(key):
            return list(CAND[key])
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

# v49 (user: "Patrick's mouth barely even moves"): the lower lip, the mouth bag's floor and the chin skin were all on
# "head", so turning the jaw moved only the lower teeth, tongue and lip ring (they flew off the face) and the lip-sync
# opened nothing. They now ride the jaw: lips and mouth bag below the parting fully (a 3 mm blend across it), the skin
# under the mouth fully down to 4 cm below it, fading out to 10 cm below, past the corners and toward the back.
PART_Z, MOUTH_XC = 1.4135, 0.015            # the lips' parting at the middle (build_duet P_MOUTH), the mouth's centre x
def _sm(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def jaw_weights(rig):
    o = bpy.data.objects.get("head")
    if o is None or "jaw" not in rig.data.bones: return
    mats = [m.name if m else "" for m in o.data.materials]
    inner = set()
    for p in o.data.polygons:
        if mats[p.material_index] in ("lips", "mouth"): inner.update(p.vertices)
    gj = o.vertex_groups.get("jaw") or o.vertex_groups.new(name="jaw")
    gh = o.vertex_groups["head"]
    n = 0
    for v in o.data.vertices:
        c = v.co
        below = _sm((PART_Z + 0.0015 - c.z) / 0.003)                       # 0 above the parting, 1 from 1.5 mm under it
        if v.index in inner:
            w = below
        else:
            side = 1.0 - _sm((abs(c.x - MOUTH_XC) - 0.06) / 0.05)          # full to the corners, gone 5 cm past them
            chin = 1.0 - _sm((PART_Z - 0.04 - c.z) / 0.06)                 # full to 4 cm under the mouth, gone at 10
            front = 1.0 - _sm((c.y + 0.06) / 0.06)                         # the face side only (front is -y)
            w = below * side * chin * front
        if w < 0.002: continue
        gj.add([v.index], w, "REPLACE"); gh.add([v.index], 1.0 - w, "REPLACE"); n += 1
    print("JAW weights: %d head verts on the jaw" % n)
jaw_weights(RIG)

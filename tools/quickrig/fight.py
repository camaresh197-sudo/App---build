"""Fight ("smash test level") profile for quickrig.

Makes a quick-rigged humanoid a drop-in playable fighter for the game's fight
system (`scripts/fight/rig_glb.gd`, SCHEME = "dot", Godot 4 SkeletonProfileHumanoid
bone names replaced by the dot scheme, A/T rest as modelled, facing +Z in Godot =
-Y in Blender, origin on the ground between the feet).

What this module does:
  * rename the 56 Godot-profile bones to the `dot` names rig_glb.gd looks up
  * normalise the scene: face -Y (Blender) / +Z (Godot), centre hips over the
    origin, feet on z=0, rescale only if the model is not in human metres
  * keep the elbow hinge non-degenerate (`d0 x d1`) for rig_glb's rest-space arm IK
  * verify the exported GLB statically (dot bone names, hierarchy, rest facing,
    hinge, ground/centre, skin attributes)
  * compute the rig constants rig_<key>.gd needs: MID = height / 2, K = height / 1.75,
    roster display scale = 1.93 / height
  * optional `install_fighter()`: writes art/<key>.glb, scripts/fight/rig_<key>.gd,
    moves_<key>.gd (cloned from Jeff's moveset), frames_<key>.tres,
    attacks/<key>/*.tres and appends the roster.gd entry so the fighter shows up
    in the smash test level lobby.
"""
import json
import math
import os
import re
import shutil
import struct

import numpy as np
try:  # Blender's python has mathutils; host python (make_fighter.py) only uses the install helpers
    from mathutils import Matrix, Vector
except ImportError:
    Matrix = None
    Vector = None

# ---------------------------------------------------------------------------
# bone names: Godot SkeletonProfileHumanoid -> rig_glb.gd dot scheme
# ---------------------------------------------------------------------------
_FINGER_LONG = {
    "Thumb": ("thumb", ("Metacarpal", "Proximal", "Distal")),
    "Index": ("index", ("Proximal", "Intermediate", "Distal")),
    "Middle": ("middle", ("Proximal", "Intermediate", "Distal")),
    "Ring": ("ring", ("Proximal", "Intermediate", "Distal")),
    "Little": ("pinky", ("Proximal", "Intermediate", "Distal")),
}


def build_name_map():
    m = {
        "Root": "Root", "Hips": "hips", "Spine": "spine", "Chest": "chest",
        "UpperChest": "chest_up", "Neck": "neck", "Head": "head", "Jaw": "jaw",
        "LeftEye": "eye.L", "RightEye": "eye.R",
    }
    for side_word, s in (("Left", "l"), ("Right", "r")):
        m[side_word + "Shoulder"] = "shoulder." + s.upper()
        m[side_word + "UpperArm"] = "upperarm." + s.upper()
        m[side_word + "LowerArm"] = "forearm." + s.upper()
        m[side_word + "Hand"] = "hand." + s.upper()
        m[side_word + "UpperLeg"] = "thigh." + s.upper()
        m[side_word + "LowerLeg"] = "shin." + s.upper()
        m[side_word + "Foot"] = "foot." + s.upper()
        m[side_word + "Toes"] = "toe." + s.upper()
        for fname, (short, segs) in _FINGER_LONG.items():
            for i, seg in enumerate(segs, 1):
                m[side_word + fname + seg] = "%s.%d.%s" % (short, i, s.upper())
    return m


FIGHT_BONE_MAP = build_name_map()

# bones rig_glb.gd (dot scheme) actually reads (eye optional but emitted)
FIGHT_TORSO = ["Root", "hips", "spine", "chest", "chest_up", "neck", "head", "jaw",
               "eye.L", "eye.R"]
FIGHT_LIMBS = ["shoulder", "upperarm", "forearm", "hand", "thigh", "shin", "foot", "toe"]
FIGHT_FINGERS = ["thumb", "index", "middle", "ring", "pinky"]
FIGHT_FINGER_JOINTS = ["%s.%d.%s" % (f, i, s) for s in ("L", "R")
                       for f in FIGHT_FINGERS for i in (1, 2, 3)]
FIGHT_REQUIRED = (FIGHT_TORSO
                  + ["%s.%s" % (b, s) for s in ("L", "R") for b in FIGHT_LIMBS]
                  + FIGHT_FINGER_JOINTS)

FIGHT_PARENTS = {
    "Root": None, "hips": "Root", "spine": "hips", "chest": "spine", "chest_up": "chest",
    "neck": "chest_up", "head": "neck", "jaw": "head", "eye.L": "head", "eye.R": "head",
}


def _finger_parent(name):
    short, n, s = name.split(".")
    if n == "1":
        return "hand." + s
    return "%s.%d.%s" % (short, int(n) - 1, s)


for _s in ("L", "R"):
    for _b in ("shoulder", "upperarm", "forearm", "hand", "thigh", "shin", "foot", "toe"):
        FIGHT_PARENTS["%s.%s" % (_b, _s)] = {
            "shoulder": "chest_up", "upperarm": "shoulder." + _s,
            "forearm": "upperarm." + _s, "hand": "forearm." + _s,
            "thigh": "hips", "shin": "thigh." + _s, "foot": "shin." + _s,
            "toe": "foot." + _s,
        }[_b]
for _f in FIGHT_FINGER_JOINTS:
    FIGHT_PARENTS[_f] = _finger_parent(_f)


# ---------------------------------------------------------------------------
# scene normalisation (facing -Y Blender = +Z Godot, feet on ground, centred)
# ---------------------------------------------------------------------------
def normalize_scene(J, parts, log=None, scale_override=None):
    """Rotate/translate (and only if non-human units, or scale_override: scale) the
    parts + landmarks into the fight frame. Returns an info dict. Mutates parts
    (verts/side/...) and their mesh data, and J."""
    fwd = Vector((float(J.get("forward", Vector((0, -1, 0))).x),
                  float(J.get("forward", Vector((0, -1, 0))).y), 0.0))
    ang = 0.0
    if fwd.length > 1e-6:
        ang = -math.pi * 0.5 - math.atan2(fwd.y, fwd.x)
        ang = (ang + math.pi) % (2.0 * math.pi) - math.pi
    R = Matrix.Rotation(ang, 3, "Z")
    H0 = float(J.get("body_height", 1.8))
    scale = 1.0
    if scale_override:
        scale = float(scale_override)
        if log:
            log("fight normalize: --fight-scale %.3f -> height %.3f -> %.3f m" % (
                scale, H0, H0 * scale))
    elif H0 < 0.6 or H0 > 3.2:
        scale = 1.8 / H0
        if log:
            log("fight normalize: height %.3f not human metres -> scaled x%.3f" % (H0, scale))

    hips_r = (R @ J["hips"]) * scale
    ground_s = float(J.get("ground", 0.0)) * scale
    t = Vector((-hips_r.x, -hips_r.y, -ground_s))
    R3 = np.array(R, dtype=np.float64) * scale        # 3x3 rotation * uniform scale
    tnp = np.array([t.x, t.y, t.z], dtype=np.float64)
    M = Matrix.Translation(t) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Scale(scale, 4)

    for p in parts:
        P2 = p.verts @ R3.T + tnp
        p.verts = P2
        p.centroid = P2.mean(axis=0)
        p.bmin = P2.min(axis=0)
        p.bmax = P2.max(axis=0)
        p.diag = float(np.linalg.norm(p.bmax - p.bmin))
        p.obj.data.transform(M)
        p.obj.data.update()

    # transform landmark vectors
    for k, v in list(J.items()):
        if isinstance(v, Vector):
            J[k] = (R @ v) * scale + t
    old_c = Vector((float(J.get("cx", 0.0)), float(J.get("cy", 0.0)), 0.0))
    c2 = (R @ old_c) * scale + t
    J["cx"] = float(c2.x)
    J["cy"] = float(c2.y)
    J["height"] = float(J.get("height", 0.0)) * scale
    J["body_height"] = H0 * scale
    J["ground"] = float(J.get("ground", 0.0)) * scale + t.z
    J["top"] = float(J.get("top", 0.0)) * scale + t.z
    J["forward"] = Vector((0.0, -1.0, 0.0))

    swapped = math.cos(ang) < 0.0      # 180 deg turn: old +X is now -X -> swap L/R
    if swapped:
        for base in ("shoulder_", "elbow_", "wrist_", "hand_end_", "hip_", "knee_",
                     "ankle_", "ball_", "toe_", "eye_"):
            a, b = base + "l", base + "r"
            if a in J or b in J:
                va, vb = J.get(a), J.get(b)
                if vb is not None:
                    J[a] = vb
                else:
                    J.pop(a, None)
                if va is not None:
                    J[b] = va
                else:
                    J.pop(b, None)

    # recompute part side labels from geometry in the new frame
    Hn = float(J["body_height"])
    cx = float(J["cx"])
    side_eps = 0.012 * Hn
    for p in parts:
        dx = float(p.centroid[0]) - cx
        p.side = "l" if dx > side_eps else ("r" if dx < -side_eps else "")

    info = {
        "rot_deg": round(math.degrees(ang), 2),
        "scale": round(scale, 5),
        "translation": [round(float(c), 5) for c in t],
        "swapped_sides": bool(swapped),
        "height": round(Hn, 4),
    }
    if log:
        log("fight normalize: rot=%.1f deg scale=%.3f swapped_sides=%s height=%.3f" % (
            info["rot_deg"], info["scale"], info["swapped_sides"], info["height"]))
    return info


# ---------------------------------------------------------------------------
# rest pose guards
# ---------------------------------------------------------------------------
def fix_elbows(J, log=None):
    """rig_glb.gd uses hin0 = d0.cross(d1) as the rest elbow hinge; a perfectly
    straight T-pose arm makes it zero. Nudge the elbow joint (skeleton only, the
    mesh is untouched) slightly backwards (+Y) so the arm has a natural small
    forward bend."""
    for s in ("l", "r"):
        sh, el, wr = J["shoulder_" + s], J["elbow_" + s], J["wrist_" + s]
        d0 = el - sh
        d1 = wr - el
        c = d0.cross(d1)
        L0, L1 = d0.length, d1.length
        if L0 < 1e-6 or L1 < 1e-6:
            continue
        if c.length < 0.03 * L0 * L1:
            axis = (wr - sh)
            axis = axis.normalized() if axis.length > 1e-6 else Vector((1, 0, 0))
            back = Vector((0.0, 1.0, 0.0))
            perp = back - axis * back.dot(axis)
            if perp.length < 0.2:
                perp = Vector((0.0, 0.0, 1.0)) - axis * axis.z
            perp.normalize()
            delta = 0.035 * L0
            J["elbow_" + s] = el + perp * delta
            if log:
                log("fight guard: elbow_%s nearly straight (hinge %.4f) -> nudged %.3f m back" % (
                    s, c.length / (L0 * L1), delta))


def apply_fight_names(arm, parts):
    """Rename armature bones and every mesh vertex group to the dot scheme."""
    missing = []
    for b in arm.data.bones:
        if b.name not in FIGHT_BONE_MAP:
            missing.append(b.name)
    if missing:
        raise RuntimeError("fight rename: unmapped bones %s" % missing)
    for b in arm.data.bones:
        b.name = FIGHT_BONE_MAP[b.name]
    for p in parts:
        for vg in p.obj.vertex_groups:
            if vg.name in FIGHT_BONE_MAP:
                vg.name = FIGHT_BONE_MAP[vg.name]
    actual = set(b.name for b in arm.data.bones)
    lack = [n for n in FIGHT_REQUIRED if n not in actual]
    if lack:
        raise RuntimeError("fight rename: result missing %s" % lack)
    # Godot's glTF importer de-duplicates node names: a MESH node called "head" or
    # "neck" makes it rename the joint bone to head_2 / neck_2 and rig_glb.gd then
    # reads the wrong bone. Rename any mesh colliding with a bone name.
    bone_lower = {n.lower() for n in actual}
    renamed_meshes = []
    for p in parts:
        if p.obj.name.lower() in bone_lower or p.obj.name.lower() in ("skeleton3d",):
            old = p.obj.name
            p.obj.name = old + "_mesh"
            renamed_meshes.append([old, p.obj.name])
    return {"renamed": len(FIGHT_BONE_MAP), "bones": len(actual),
            "renamed_meshes": renamed_meshes}


def fight_meta(J):
    """Constants for rig_<key>.gd and the roster entry."""
    H = float(J.get("body_height", 0.0))
    if H <= 1e-6:
        H = float(J.get("height", 1.8))
    return {
        "height": round(H, 4),
        "mid": round(H * 0.5, 4),
        "k": round(max(0.7, min(1.5, H / 1.75)), 4),
        "roster_scale": round(max(0.6, min(1.6, 1.93 / H)), 4),
        "hips": [round(float(c), 4) for c in J["hips"]],
        "forward": [-0.0, -1.0, 0.0],
    }


# ---------------------------------------------------------------------------
# static GLB verification for the fight rig
# ---------------------------------------------------------------------------
def _mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _node_local(n):
    if "matrix" in n:
        m = n["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]  # column-major -> rows
    t = n.get("translation", [0.0, 0.0, 0.0])
    q = n.get("rotation", [0.0, 0.0, 0.0, 1.0])
    s = n.get("scale", [1.0, 1.0, 1.0])
    x, y, z, w = q
    r = [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]
    return [
        [r[0][0] * s[0], r[0][1] * s[1], r[0][2] * s[2], t[0]],
        [r[1][0] * s[0], r[1][1] * s[1], r[1][2] * s[2], t[1]],
        [r[2][0] * s[0], r[2][1] * s[1], r[2][2] * s[2], t[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _node_pos(glob):
    return Vector((glob[0][3], glob[1][3], glob[2][3]))


def _vsub(a, b):
    return Vector((a.x - b.x, a.y - b.y, a.z - b.z))


def verify_fight_glb(path):
    res = {"path": path, "ok": False}
    try:
        with open(path, "rb") as fh:
            data = fh.read()
        magic, _ver, _length = struct.unpack("<4sII", data[:12])
        if magic != b"glTF":
            res["error"] = "bad magic"
            return res
        chunk_len, _ctype = struct.unpack("<II", data[12:20])
        js = json.loads(data[20:20 + chunk_len].decode("utf-8"))
    except Exception as exc:
        res["error"] = str(exc)
        return res

    nodes = js.get("nodes", [])
    names = [n.get("name", "") for n in nodes]
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i
    skins = js.get("skins", [])
    joint_ids = set()
    for s in skins:
        joint_ids.update(s.get("joints", []))
    joint_names = set(names[i] for i in joint_ids if i < len(names))
    # map names only among skin joints: mesh nodes can share a bone's name
    by_name = {names[i]: i for i in sorted(joint_ids) if i < len(names) and names[i]}

    missing = [n for n in FIGHT_REQUIRED if n not in joint_names]
    bad_parent = []
    for name, par in FIGHT_PARENTS.items():
        if name not in by_name:
            continue
        i = by_name[name]
        actual = names[parent[i]] if i in parent else None
        if actual != par:
            bad_parent.append("%s<-%s (want %s)" % (name, actual, par))

    # global rest transforms
    glob = {}

    def _g(i):
        if i in glob:
            return glob[i]
        loc = _node_local(nodes[i])
        if i in parent:
            g = _mat_mul(_g(parent[i]), loc)
        else:
            g = loc
        glob[i] = g
        return g

    pos = {}
    for n in FIGHT_REQUIRED:
        i = by_name.get(n)
        if i is not None:
            p = _node_pos(_g(i))
            pos[n] = [round(float(p.x), 4), round(float(p.y), 4), round(float(p.z), 4)]

    checks = {}
    if "eye.L" in pos and "eye.R" in pos and "head" in pos:
        checks["eyes_in_front"] = (pos["eye.L"][2] > pos["head"][2] + 0.005
                                   and pos["eye.R"][2] > pos["head"][2] + 0.005)
        checks["left_is_plus_x"] = pos["eye.L"][0] > pos["eye.R"][0]
    if "toe.L" in pos and "foot.L" in pos:
        checks["toes_forward"] = pos["toe.L"][2] > pos["foot.L"][2] + 0.005
        checks["left_foot_plus_x"] = pos["toe.L"][0] > pos["toe.R"][0]
    hinges = {}
    for s in ("L", "R"):
        a, b, c = pos.get("upperarm." + s), pos.get("forearm." + s), pos.get("hand." + s)
        if a and b and c:
            A, B, C = Vector(a), Vector(b), Vector(c)
            d0, d1 = _vsub(B, A), _vsub(C, B)
            cr = d0.cross(d1)
            hinges[s] = round(float(cr.length / max(d0.length * d1.length, 1e-9)), 5)
    checks["elbow_hinge_ok"] = all(v > 0.02 for v in hinges.values()) if hinges else False
    # bounds from POSITION accessors (glTF Y up, +Z forward)
    mins = [1e9, 1e9, 1e9]
    maxs = [-1e9, -1e9, -1e9]
    for m in js.get("meshes", []):
        for p in m.get("primitives", []):
            ai = p.get("attributes", {}).get("POSITION")
            if ai is None or ai >= len(js.get("accessors", [])):
                continue
            acc = js["accessors"][ai]
            for k in range(3):
                if "min" in acc and "max" in acc:
                    mins[k] = min(mins[k], acc["min"][k])
                    maxs[k] = max(maxs[k], acc["max"][k])
    height = round(maxs[1] - mins[1], 4) if maxs[0] > -1e8 else None
    checks["feet_on_ground"] = bool(mins[1] > -1e8 and abs(mins[1]) < 0.05)
    cx = 0.5 * (mins[0] + maxs[0]) if maxs[0] > -1e8 else 0.0
    checks["centred_x"] = bool(abs(cx) < 0.12 * (height or 1.0))

    res.update({
        "joints": len(joint_names),
        "missing_bones": missing,
        "bad_parents": bad_parent,
        "rest": pos,
        "hinge_sin": hinges,
        "bounds_min": [round(float(v), 4) for v in mins] if maxs[0] > -1e8 else None,
        "bounds_max": [round(float(v), 4) for v in maxs] if maxs[0] > -1e8 else None,
        "height": height,
        "checks": checks,
    })
    res["ok"] = bool(not missing and not bad_parent and all(checks.values())
                     and len(skins) >= 1)
    return res


# ---------------------------------------------------------------------------
# playable fighter installation into a Godot project (godot/hula)
# ---------------------------------------------------------------------------
FIGHT_RESERVED = {"hero", "jake", "patrick", "jeff", "mama", "cannon"}
FIGHT_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,15}$")
FIGHT_TEMPLATE = "jeff"


def valid_key(key):
    key = str(key or "").strip().lower()
    if not FIGHT_KEY_RE.match(key):
        raise SystemExit("fight key must be lowercase letters/digits/_, 2-16 chars: %r" % key)
    if key in FIGHT_RESERVED:
        raise SystemExit("fight key %r is an existing fighter; pick a new key" % key)
    return key


def dyed_block(key, dyed):
    """DYED const + outfit() override for rig_<key>.gd (Roster.dye recolours his clothes)."""
    if not dyed:
        return ""
    pairs = ", ".join('"%s": [%s]' % (k, ", ".join('"%s"' % n for n in ns))
                      for k, ns in dyed.items())
    return (
        '\nconst DYED := {%s}\n'
        'func outfit(skin: int = 0) -> void:\n'
        '\tpreload("res://scripts/fight/roster.gd").dye("%s", skin, meshes(), DYED)\n'
    ) % (pairs, key)


def rig_script_text(key, meta, dyed=None):
    return (
        'extends "res://scripts/fight/rig_glb.gd"\n'
        '# %s on a quick-rigged GLB (tools/quickrig/fight.py): %.2f m, SCHEME dot.\n'
        '\n'
        'func _init() -> void:\n'
        '\twho = "%s"; MODEL = "res://art/%s.glb"; SCHEME = "dot"; MID = %.3f; K = %.3f; HAS_BELLY = false\n'
        '\tSWAY = []\n'
        '\tHIDE = []\n'
        '\tCLEAR = true\n'
        '\tHYBRID = true\n'
    ) % (key.upper(), meta["height"], key, key, meta["mid"], meta["k"]) + dyed_block(key, dyed)


def roster_entry_line(key, meta, display_name=None):
    nm = display_name or key.upper()
    # a lobby tile colour of his own: the same for the same key, none of the hand-picked ones
    col = ("2fd6c3", "ff9a2e", "4ea8ff", "c8e635", "ff5cd0", "f2f2f2")[sum(map(ord, key)) % 6]
    return ('\t"%s": {"name": "%s", "col": "%s", "scale": %.3f, "body": 1.0, "gap": .43, "out": .82, '
            '"head": .95, "size": {"w": .235, "ch": .21, "th": .11, "kn": .09}, '
            '"tube": [.24, .22, .20], "coop": true},'
            % (key, nm.replace('"', '\\"'), col, meta["roster_scale"]))


def _split_top(s):
    """Split a python literal list body on top-level commas (nested parens/brackets/quotes aware)."""
    parts, cur, depth, q = [], [], 0, None
    i = 0
    while i < len(s):
        ch = s[i]
        if q:
            cur.append(ch)
            if ch == "\\" and i + 1 < len(s):
                cur.append(s[i + 1]); i += 2; continue
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch; cur.append(ch)
        elif ch in "([{":
            depth += 1; cur.append(ch)
        elif ch in ")]}":
            depth -= 1; cur.append(ch)
        elif ch == "," and depth == 0:
            if "".join(cur).strip(): parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    if "".join(cur).strip(): parts.append("".join(cur).strip())
    return parts


def dye_job_line(job):
    who, key, src, hue, smin, light = job
    lo, hi = hue
    return '("%s", "%s", "%s", (%s, %s), %s, %s)' % (who, key, src, lo, hi, smin, light)


def dye_py_path(game_dir):
    """Locate the game repo's tools/jake_fight/dye.py from the hula project dir."""
    for c in (os.path.join(game_dir, "..", "..", "tools", "jake_fight", "dye.py"),
              os.path.join(game_dir, "tools", "jake_fight", "dye.py")):
        c = os.path.normpath(c)
        if os.path.isfile(c):
            return c
    return os.path.normpath(os.path.join(game_dir, "..", "..", "tools", "jake_fight", "dye.py"))


def patch_dye_py(dye_path, jobs, log=None):
    """Add/replace JOBS lines in the game's tools/jake_fight/dye.py for new fighters."""
    if not jobs:
        return False
    if not os.path.isfile(dye_path):
        if log:
            log("dye.py not found (%s); skipping colour jobs" % dye_path)
        return False
    with open(dye_path, "r", encoding="utf-8", newline="") as fh:
        txt = fh.read()
    m = re.search(r"JOBS\s*=\s*\[(.*?)\][ \t]*(?:\r?\n)", txt, re.S)
    if not m:
        raise RuntimeError("dye.py: JOBS = [...] not found")
    nl = "\r\n" if "\r\n" in txt else "\n"
    entries = _split_top(m.group(1))
    new = {}
    for j in jobs:
        new[(j[0], j[1])] = dye_job_line(j)
    out_entries, seen = [], set()
    for e in entries:
        mm = re.match(r'^\(\s*"([^"]+)"\s*,\s*"([^"]+)"', e)
        k = (mm.group(1), mm.group(2)) if mm else None
        if k in new:
            out_entries.append(new[k]); seen.add(k)
        else:
            out_entries.append(e)
    for k, line in new.items():
        if k not in seen:
            out_entries.append(line)
    body = ("," + nl + "        ").join(out_entries)
    block = "JOBS = [" + body + "]" + nl
    txt2 = txt[:m.start()] + block + txt[m.end():]
    with open(dye_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(txt2)
    if log:
        log("dye.py: %d colour job(s) for %s" % (len(new), ", ".join(sorted({j[0] for j in jobs}))))
    return True


def patch_roster(text, key, entry, force=False):
    m = re.search(r"(const LIST := \{\r?\n)(.*?)(\r?\n\})", text, re.S)
    if not m:
        raise RuntimeError("roster.gd: const LIST := { ... } not found")
    nl = "\r\n" if "\r\n" in text else "\n"
    body = m.group(2)
    pat = re.compile(r'^\t"%s"\s*:[^\r\n]*' % re.escape(key), re.M)
    if pat.search(body):
        if not force:
            raise RuntimeError("fighter '%s' already in roster.gd (use --force)" % key)
        body = pat.sub(lambda _m: entry, body)
    else:
        stripped = body.rstrip("\r\n")
        if not stripped.rstrip().endswith(","):
            stripped = stripped.rstrip() + ","
        body = stripped + nl + entry
    return text[:m.start()] + m.group(1) + body + m.group(3) + text[m.end():]


CJAB_TRES = """[gd_resource type="Resource" format=3]

[ext_resource type="Script" path="res://scripts/fight/attack_data.gd" id="1_cj"]

[resource]
script = ExtResource("1_cj")
damage = 2.6
base_knockback = 12.0
knockback_growth = 18.0
launch_angle = 60.0
min_stun = 12.0
radius = 0.36
bone = "RH"
effect = "l"
"""


def add_crouch_jab(game_dir, key):
    """Give an installed fighter the tool's duck (hands on knees, sized to its
    own height) and crouch jab: duck.gd in scripts/fight, the two clips in
    moves_<key>.gd, the jab's hit frames in frames_<key>.tres and
    attacks/<key>/cjab.tres. Safe to run again. Returns the files it changed."""
    fight_dir = os.path.join(os.path.abspath(game_dir), "scripts", "fight")
    changed = []
    duck_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "duck.gd")
    duck_dst = os.path.join(fight_dir, "duck.gd")
    with open(duck_src, "rb") as fh:
        duck = fh.read()
    if not os.path.isfile(duck_dst) or open(duck_dst, "rb").read() != duck:
        with open(duck_dst, "wb") as fh:
            fh.write(duck)
        changed.append(duck_dst)

    def edit(path, pattern, repl):
        with open(path, "r", encoding="utf-8", newline="") as fh:
            text = fh.read()
        if "cjab" in text:
            return
        new, n = re.subn(pattern, repl, text, count=1, flags=re.M)
        if n != 1:
            raise RuntimeError("no place for the crouch jab in " + path)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(new)
        changed.append(path)

    edit(os.path.join(fight_dir, "moves_%s.gd" % key), r"^\tfor m in o:",
         '\to.crouch = preload("res://scripts/fight/duck.gd").crouch(S)\n'
         '\to.cjab = preload("res://scripts/fight/duck.gd").jab(S)\n\tfor m in o:')
    edit(os.path.join(fight_dir, "frames_%s.tres" % key),
         r'^&"jab1": (SubResource\("[^"]+"\)),(\r?\n)', r'&"cjab": \1,\2&"jab1": \1,\2')
    data = os.path.join(fight_dir, "attacks", key, "cjab.tres")
    if not os.path.isfile(data):
        with open(data, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(CJAB_TRES)
        changed.append(data)
    return changed


def add_gait(game_dir, key):
    """Give an installed fighter the hero's walk and run at the hero's speeds:
    gait.gd in scripts/fight, and moves_<key>.gd pointed at it. Safe to run
    again. Returns the files it changed."""
    fight_dir = os.path.join(os.path.abspath(game_dir), "scripts", "fight")
    changed = []
    dst = os.path.join(fight_dir, "gait.gd")
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gait.gd"), "rb") as fh:
        gait = fh.read()
    if not os.path.isfile(dst) or open(dst, "rb").read() != gait:
        with open(dst, "wb") as fh:
            fh.write(gait)
        changed.append(dst)
    path = os.path.join(fight_dir, "moves_%s.gd" % key)
    with open(path, "r", encoding="utf-8", newline="") as fh:
        text = fh.read()
    if "gait.gd" in text:
        return changed
    new, a = re.subn(r"^const STATS := (\{[^}]*\})",
                     r'static var STATS: Dictionary = preload("res://scripts/fight/gait.gd").pace(\1)', text, count=1, flags=re.M)
    new, b = re.subn(r"^\tfor m in o:", '\tpreload("res://scripts/fight/gait.gd").clips(o)\n\tfor m in o:', new, count=1, flags=re.M)
    if a != 1 or b != 1:
        raise RuntimeError("no place for the hero's walk and run in " + path)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(new)
    changed.append(path)
    return changed


def install_fighter(game_dir, key, glb_path, meta, force=False, log=None, display_name=None,
                    dyed=None, dye_jobs=None):
    """Copy the rigged glb + generated fighter files into a Godot project that
    has scripts/fight/rig_glb.gd, and register the fighter in roster.gd. Optional
    dyed + dye_jobs add his clothes to tools/jake_fight/dye.py and rig DYED."""
    game_dir = os.path.abspath(game_dir)
    fight_dir = os.path.join(game_dir, "scripts", "fight")
    if not os.path.isfile(os.path.join(fight_dir, "rig_glb.gd")):
        raise SystemExit("not a fight game project (no scripts/fight/rig_glb.gd): " + game_dir)
    key = valid_key(key)
    roster_path = os.path.join(fight_dir, "roster.gd")
    with open(roster_path, "r", encoding="utf-8", newline="") as fh:
        roster_txt = fh.read()
    already = re.search(r'^\t"%s"\s*:' % re.escape(key), roster_txt, re.M) is not None
    if already and not force:
        raise SystemExit("fighter '%s' already installed in %s (use --force)" % (key, game_dir))
    written = []

    # 1. art glb
    art_dir = os.path.join(game_dir, "art")
    os.makedirs(art_dir, exist_ok=True)
    dst_glb = os.path.join(art_dir, key + ".glb")
    shutil.copyfile(glb_path, dst_glb)
    written.append(dst_glb)

    # 2. rig_<key>.gd
    rig_path = os.path.join(fight_dir, "rig_%s.gd" % key)
    with open(rig_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(rig_script_text(key, meta, dyed=dyed))
    written.append(rig_path)

    # 3. moves_<key>.gd cloned from the template fighter
    src_moves = os.path.join(fight_dir, "moves_%s.gd" % FIGHT_TEMPLATE)
    with open(src_moves, "r", encoding="utf-8") as fh:
        mv = fh.read()
    mv2 = mv.replace('AttackData.of("%s", m)' % FIGHT_TEMPLATE,
                     'AttackData.of("%s", m)' % key)
    if mv2 == mv:
        raise RuntimeError("moves template %s did not contain AttackData.of" % src_moves)
    mv2 = mv2.replace("# Jeff's unique moveset", "# %s's moveset (cloned from Jeff by tools/quickrig)" % key.upper(), 1)
    moves_path = os.path.join(fight_dir, "moves_%s.gd" % key)
    with open(moves_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(mv2)
    written.append(moves_path)

    # 4. frames_<key>.tres (template fallback; rebuilt from moves_<key>.gd below) + attacks/<key>/*.tres
    src_frames = os.path.join(fight_dir, "frames_%s.tres" % FIGHT_TEMPLATE)
    dst_frames = os.path.join(fight_dir, "frames_%s.tres" % key)
    shutil.copyfile(src_frames, dst_frames)
    written.append(dst_frames)
    src_atk = os.path.join(fight_dir, "attacks", FIGHT_TEMPLATE)
    dst_atk = os.path.join(fight_dir, "attacks", key)
    os.makedirs(dst_atk, exist_ok=True)
    for fn in sorted(os.listdir(src_atk)):
        if fn.endswith(".tres"):
            shutil.copyfile(os.path.join(src_atk, fn), os.path.join(dst_atk, fn))
            written.append(os.path.join(dst_atk, fn))
    written += [p for p in add_crouch_jab(game_dir, key) if p not in written]
    written += [p for p in add_gait(game_dir, key) if p not in written]

    # 5. roster.gd entry (kept at the end of LIST so existing tile indexes stay)
    roster_new = patch_roster(roster_txt, key, roster_entry_line(key, meta, display_name), force=force)
    with open(roster_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(roster_new)
    # 5b. frames_<key>.tres is generated from moves_<key>.gd (timing lives only in the moves file)
    try:
        import frames as frames_tool
        if frames_tool.build(game_dir, [key], verbose=bool(log)) != 0 and log:
            log("fight install: WARNING frames_%s.tres not rebuilt; run python tools/quickrig/frames.py %s" % (key, key))
    except Exception as e:
        if log:
            log("fight install: WARNING frames_%s.tres left as template (%s); run python tools/quickrig/frames.py %s" % (key, e, key))
    result = {"key": key, "game_dir": game_dir, "files": written, "roster": roster_path}
    # 6. optional clothes colour jobs (tools/jake_fight/dye.py)
    if dye_jobs:
        dye_path = dye_py_path(game_dir)
        if patch_dye_py(dye_path, dye_jobs, log=log):
            result["dye_py"] = dye_path
    if log:
        log("fight install: '%s' -> %s (%d files + roster.gd entry)" % (key, game_dir, len(written)))
        log("fight install: run godot --headless --path %s --import before playing" % game_dir)
    return result

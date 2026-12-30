"""Canonical humanoid skeleton definition (Godot SkeletonProfileHumanoid / VRM 1.0, 56 bones).

Naming follows Godot's humanoid profile so a quick-rigged GLB auto-maps in Godot:
  Root, Hips, Spine, Chest, UpperChest, Neck, Head, Jaw, LeftEye, RightEye,
  Left/RightShoulder, UpperArm, LowerArm, Hand,
  Left/RightUpperLeg, LowerLeg, Foot, Toes,
  30 finger bones (Thumb Metacarpal/Proximal/Distal, Index/Middle/Ring/Little
  Proximal/Intermediate/Distal).

Blender space: Z up, character faces -Y, anatomical Left = +X. Units metres.
"""
from mathutils import Vector

SIDES = (("Left", "l"), ("Right", "r"))
FINGERS = ("Index", "Middle", "Ring", "Little")
THUMB = "Thumb"

# Finger proportions relative to hand length L (wrist -> knuckle line / hand end).
FINGER_LEN = {"Index": 0.92, "Middle": 1.0, "Ring": 0.92, "Little": 0.78}
FINGER_SPREAD = {"Index": 0.32, "Middle": 0.11, "Ring": -0.10, "Little": -0.31}
FINGER_SEG = (0.42, 0.33, 0.25)
THUMB_SEG = (0.38, 0.34, 0.28)
FINGER_TOTAL = 0.52      # finger length / hand length
THUMB_TOTAL = 0.42
HAND_WIDTH = 0.50        # palm width / hand length


def _v(p):
    return p if isinstance(p, Vector) else Vector(p)


def _hand_frame(J, s):
    """Return (d, spread, ts) for side s ('l'/'r'). d = wrist->hand_end unit vector,
    spread = unit palm-width axis, ts = sign of the thumb side along spread."""
    wrist = _v(J["wrist_" + s])
    end = _v(J["hand_end_" + s])
    d = end - wrist
    if d.length < 1e-6:
        d = Vector((1.0 if s == "l" else -1.0, 0.0, 0.0))
    d.normalize()
    up = _v(J.get("up", (0.0, 0.0, 1.0)))
    spread = up.cross(d)
    if spread.length < 0.15:
        spread = _v(J.get("forward", (0.0, -1.0, 0.0))).cross(d)
        if spread.length < 1e-3:
            spread = Vector((0.0, 1.0, 0.0))
    spread.normalize()
    # Thumb sits on the forward side of the palm (-Y in Blender, forward vector in J).
    fwd = _v(J.get("forward", (0.0, -1.0, 0.0)))
    ts = 1.0 if spread.dot(fwd) >= 0.0 else -1.0
    return d, spread, ts


def finger_joints(J, s):
    """Synthesize finger joint chains for one side. Returns dict
    {bone_name: (head, tail, parent)} with parent chain included."""
    side = "Left" if s == "l" else "Right"
    wrist = _v(J["wrist_" + s])
    end = _v(J["hand_end_" + s])
    L = max((end - wrist).length, 1e-4)
    d, spread, ts = _hand_frame(J, s)
    palm_n = d.cross(spread).normalized() if d.cross(spread).length > 1e-6 else Vector((0, 0, 1))
    w = HAND_WIDTH * L
    out = {}
    # Four fingers, from index (thumb side) to little.
    for fname in FINGERS:
        base = wrist + d * (0.92 * L) + spread * (ts * FINGER_SPREAD[fname] * w)
        flen = FINGER_TOTAL * L * FINGER_LEN[fname]
        # Slight fan: outer fingers splay away from the middle.
        splay = FINGER_SPREAD[fname] * 0.35 * spread
        fdir = (d + splay).normalized()
        p = base
        parent = side + "Hand"
        segs = ("Proximal", "Intermediate", "Distal")
        for seg, frac in zip(segs, FINGER_SEG):
            q = p + fdir * (flen * frac)
            name = side + fname + seg
            out[name] = (p.copy(), q.copy(), parent)
            parent = name
            p = q
    # Thumb: from the heel of the palm, angled forward and slightly down.
    tbase = wrist + d * (0.22 * L) + spread * (ts * 0.42 * w) - palm_n * (0.08 * L)
    tdir = (d * 0.55 + spread * (ts * 0.80) - palm_n * 0.10).normalized()
    tlen = THUMB_TOTAL * L
    p = tbase
    parent = side + "Hand"
    for seg, frac in zip(("Metacarpal", "Proximal", "Distal"), THUMB_SEG):
        q = p + tdir * (tlen * frac)
        name = side + "Thumb" + seg
        out[name] = (p.copy(), q.copy(), parent)
        parent = name
        p = q
    return out


def build_bones(J):
    """Build the 56-bone table. Returns an ordered list of
    (name, head Vector, tail Vector, parent_name or None), parents first."""
    fwd = _v(J.get("forward", (0.0, -1.0, 0.0)))
    bones = []
    hips = _v(J["hips"])
    neck = _v(J["neck_base"])
    head_base = _v(J["head_base"])
    head_top = _v(J["head_top"])
    cx = J.get("cx", hips.x)
    cy = J.get("cy", hips.y)

    def add(name, head, tail, parent):
        bones.append((name, _v(head).copy(), _v(tail).copy(), parent))

    add("Root", Vector((cx, cy, J.get("ground", 0.0))),
        Vector((cx, cy, J.get("ground", 0.0))) + fwd * (0.08 * J["height"]), None)
    add("Hips", hips, Vector((cx, cy, _lerp(hips.z, neck.z, 0.28))), "Root")
    spine = Vector((cx, cy, _lerp(hips.z, neck.z, 0.28)))
    chest = Vector((cx, cy, _lerp(hips.z, neck.z, 0.52)))
    upper = Vector((cx, cy, _lerp(hips.z, neck.z, 0.76)))
    add("Spine", spine, chest, "Hips")
    add("Chest", chest, upper, "Spine")
    add("UpperChest", upper, neck, "Chest")
    add("Neck", neck, head_base, "UpperChest")
    add("Head", head_base, head_top, "Neck")
    add("Jaw", _v(J["jaw_hinge"]), _v(J["jaw_tip"]), "Head")
    for s, name in (("l", "Left"), ("r", "Right")):
        eye = _v(J.get("eye_" + s, J["eye_r" if s == "r" else "eye_l"]))
        add(name + "Eye", eye, eye + fwd * (0.035 * J["height"]), "Head")

    for s, side in (("l", "Left"), ("r", "Right")):
        sh = _v(J["shoulder_" + s])
        el = _v(J["elbow_" + s])
        wr = _v(J["wrist_" + s])
        he = _v(J["hand_end_" + s])
        # Shoulder (clavicle) starts near the top of the chest, slightly off-centre.
        cl_head = Vector((_lerp(cx, sh.x, 0.22), cy, _lerp(upper.z, neck.z, 0.55)))
        add(side + "Shoulder", cl_head, sh, "UpperChest")
        add(side + "UpperArm", sh, el, side + "Shoulder")
        add(side + "LowerArm", el, wr, side + "UpperArm")
        add(side + "Hand", wr, he, side + "LowerArm")
        for bone, (head, tail, parent) in finger_joints(J, s).items():
            bones.append((bone, head, tail, parent))
        hip = _v(J["hip_" + s])
        knee = _v(J["knee_" + s])
        ankle = _v(J["ankle_" + s])
        ball = _v(J["ball_" + s])
        toe = _v(J["toe_" + s])
        add(side + "UpperLeg", hip, knee, "Hips")
        add(side + "LowerLeg", knee, ankle, side + "UpperLeg")
        add(side + "Foot", ankle, ball, side + "LowerLeg")
        add(side + "Toes", ball, toe, side + "Foot")
    return bones


def _lerp(a, b, t):
    return a + (b - a) * t


def finger_bone_names():
    names = []
    for side in ("Left", "Right"):
        for seg in ("Metacarpal", "Proximal", "Distal"):
            names.append("%sThumb%s" % (side, seg))
        for f in FINGERS:
            for seg in ("Proximal", "Intermediate", "Distal"):
                names.append("%s%s%s" % (side, f, seg))
    return names


DEFORM_BONES = (
    ["Hips", "Spine", "Chest", "UpperChest", "Neck", "Head", "Jaw", "LeftEye", "RightEye"]
    + [s + n for s in ("Left", "Right") for n in ("Shoulder", "UpperArm", "LowerArm", "Hand")]
    + [s + n for s in ("Left", "Right") for n in ("UpperLeg", "LowerLeg", "Foot", "Toes")]
    + finger_bone_names()
)
# Bones excluded from generic distance/auto weighting candidates (root + face helpers).
NON_BODY_BONES = {"Root", "Jaw", "LeftEye", "RightEye"}
BODY_BONES = [b for b in DEFORM_BONES if b not in NON_BODY_BONES]


if __name__ == "__main__":
    # Self-test with a neutral T-pose humanoid, 1.75 m.
    H = 1.75
    J = {
        "height": H, "ground": 0.0, "cx": 0.0, "cy": 0.0,
        "hips": (0, 0, 0.53 * H), "neck_base": (0, 0, 0.83 * H),
        "head_base": (0, 0, 0.88 * H), "head_top": (0, 0, H),
        "jaw_hinge": (0, 0.01, 0.85 * H), "jaw_tip": (0, -0.07, 0.80 * H),
        "eye_l": (0.03, -0.07, 0.92 * H), "eye_r": (-0.03, -0.07, 0.92 * H),
        "forward": (0, -1, 0),
    }
    for s, sg in (("l", 1), ("r", -1)):
        J["shoulder_" + s] = (sg * 0.12 * H, 0, 0.818 * H)
        J["elbow_" + s] = (sg * (0.12 + 0.186) * H, 0, 0.818 * H)
        J["wrist_" + s] = (sg * (0.12 + 0.186 + 0.146) * H, 0, 0.818 * H)
        J["hand_end_" + s] = (sg * (0.12 + 0.186 + 0.146 + 0.108) * H, 0, 0.818 * H)
        J["hip_" + s] = (sg * 0.06 * H, 0, 0.53 * H)
        J["knee_" + s] = (sg * 0.06 * H, 0, 0.285 * H)
        J["ankle_" + s] = (sg * 0.06 * H, 0.01, 0.039 * H)
        J["ball_" + s] = (sg * 0.06 * H, -0.08, 0.02 * H)
        J["toe_" + s] = (sg * 0.06 * H, -0.13, 0.02 * H)
    table = build_bones(J)
    names = [b[0] for b in table]
    assert len(table) == 56, len(table)
    assert len(set(names)) == 56
    for n, h, t, p in table:
        assert (t - h).length > 1e-6, n
        if p is not None:
            assert p in names and names.index(p) < names.index(n), (n, p)
    print("rigdef self-test OK: %d bones" % len(table))

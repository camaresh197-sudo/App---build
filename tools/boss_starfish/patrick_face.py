# Patrick face shapes: all 52 ARKit names on the head mesh, plus eyePop_L/R (custom),
# teethDown (lower teeth) and tongueOut (tongue). Geometry masks only, so they work on the
# star head with no human brows or nose. Recipes follow overhaul/research/face_rig.md 1.1.
import bpy, math
from mathutils import Vector

M_X, M_Z = 0.015, 1.735
MW = 0.062
LIP_MATS = ("lips", "mouth")
EYES = {"L": (0.064, 1.845, 0.058), "R": (-0.062, 1.848, 0.050)}
# v50: build_patrick.py drops the head by HEAD_DROP (~0.322 m) BEFORE this file runs, so the head-space landmarks above
# were ~32 cm above the mesh: 44 of the 52 ARKit keys were all-zero and the few live deltas landed on the top star point.
# Shift every landmark by the actual drop, measured from the lip vertices of the dropped head (works even if the drop changes).
_h0 = bpy.data.objects.get("head")
if _h0 is not None:
    _m0 = [m.name if m else "" for m in _h0.data.materials]
    _lip0 = set()
    for _p in _h0.data.polygons:
        if _m0[_p.material_index] in LIP_MATS: _lip0.update(_p.vertices)
    if _lip0:
        _DZ = sum(_h0.data.vertices[i].co.z for i in _lip0) / len(_lip0) - M_Z
        M_Z += _DZ
        EYES = {k: (v[0], v[1] + _DZ, v[2]) for k, v in EYES.items()}
        print("FACE landmarks shifted by %+.4f (M_Z %.4f, eyes %.4f/%.4f)" % (_DZ, M_Z, EYES["L"][1], EYES["R"][1]))

def sm(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

def fall(d, r):
    return 0.0 if d >= r else 1.0 - sm(d / r)

def build_face(head):
    me = head.data
    basis = [v.co.copy() for v in me.vertices]
    mats = [m.name if m else "" for m in me.materials]
    lip = set()
    for p in me.polygons:
        if mats[p.material_index] in LIP_MATS:
            lip.update(p.vertices)
    pts = [basis[i] for i in lip]
    CL = max(pts, key=lambda p: p.x); CR = min(pts, key=lambda p: p.x)
    CORN = {"L": Vector((CL.x, 0, M_Z)), "R": Vector((CR.x, 0, M_Z))}
    print("CORNERS L %.3f R %.3f" % (CL.x, CR.x))

    def key(name, fn, obj=None):
        ob = obj or head
        k = ob.shape_key_add(name=name, from_mix=False)
        k.value = 0.0; k.slider_min = 0.0; k.slider_max = 1.0
        src = basis if ob is head else [v.co.copy() for v in ob.data.vertices]
        n = 0
        for i, p in enumerate(src):
            d = fn(p, i in lip) if ob is head else fn(p, False)
            if d.length > 1e-6:
                k.data[i].co = p + d; n += 1
            else:
                k.data[i].co = p
        print("KEY %-20s verts=%d" % (name, n))
        return k

    def corner(side, up=0.0, out=0.0, back=0.0, r=0.030, skin=0.55):
        c = CORN[side]; s = 1 if side == "L" else -1
        def f(p, is_lip):
            w = fall(math.hypot(p.x - c.x, p.z - c.z), r)
            if w <= 0: return Vector((0, 0, 0))
            w *= 1.0 if is_lip else skin
            return Vector((out * w * s, -back * w, up * w))
        return f

    def lips(scale=1.0, fwd=0.0, rim=0.0, lower_only=False, upper_only=False, r=0.045):
        def f(p, is_lip):
            if not is_lip: return Vector((0, 0, 0))
            if lower_only and p.z > M_Z: return Vector((0, 0, 0))
            if upper_only and p.z < M_Z: return Vector((0, 0, 0))
            u = p.x - M_X; dz = p.z - M_Z
            w = fall(math.hypot(u, dz * 1.6), r)
            if w <= 0: return Vector((0, 0, 0))
            sgn = 1 if dz > 0 else -1
            return Vector((-u * (1.0 - scale) * w, -fwd * w, rim * w * sgn))
        return f

    def around(cx, cz, radius, vec, skin_w=1.0):
        def f(p, is_lip):
            w = fall(math.hypot(p.x - cx, p.z - cz), radius)
            if w <= 0: return Vector((0, 0, 0))
            return vec * (w * (1.0 if is_lip else skin_w))
        return f

    def eye_zone(side, vec, r_mult=1.3, upper=True):
        ex, ez, er = EYES[side]; s = 1 if side == "L" else -1
        def f(p, is_lip):
            if upper and p.z < ez - er * 0.2: return Vector((0, 0, 0))
            w = fall(math.hypot(p.x - ex, p.z - ez), er * r_mult)
            if w <= 0: return Vector((0, 0, 0))
            return Vector((vec[0] * w * s, vec[1] * w, vec[2] * w))
        return f

    def below_eye(side, vec, r_mult=1.2):
        ex, ez, er = EYES[side]
        def f(p, is_lip):
            if p.z > ez: return Vector((0, 0, 0))
            w = fall(math.hypot(p.x - ex, p.z - ez), er * r_mult)
            return Vector((0, 0, 0)) if w <= 0 else Vector((vec[0] * w, vec[1] * w, vec[2] * w))
        return f

    def brow(side, vec, r_mult=1.35, inner=0.0):
        ex, ez, er = EYES[side]; s = 1 if side == "L" else -1
        def f(p, is_lip):
            if p.z < ez + er * 0.55: return Vector((0, 0, 0))
            d = math.hypot(p.x - ex, p.z - (ez + er * 0.95))
            t = max(0.0, min(1.0, 0.5 + 0.5 * s * (p.x - ex) / (er * 1.4)))
            w = fall(d, er * r_mult) * (1 - t if inner else t)
            return Vector((0, 0, 0)) if w <= 0 else Vector((vec[0] * w, vec[1] * w, vec[2] * w))
        return f

    def jaw_shift(vec):
        def f(p, is_lip):
            if p.z > M_Z + 0.005: return Vector((0, 0, 0))
            w = fall(math.hypot(p.x - M_X, p.z - M_Z), 0.055)
            return Vector((0, 0, 0)) if w <= 0 else vec * w
        return f

    # ---- brows (no brow geometry on the star head: the skin above each eye acts as one)
    key("browDownLeft", brow("L", (0, -0.003, -0.009)))
    key("browDownRight", brow("R", (0, -0.003, -0.009)))
    key("browInnerUp", brow("L", (0, -0.001, 0.012), inner=1))
    key("browOuterUpLeft", brow("L", (0, 0, 0.012)))
    key("browOuterUpRight", brow("R", (0, 0, 0.012)))
    # ---- cheeks
    key("cheekPuff", around(M_X, M_Z + 0.03, 0.070, Vector((0, 0, 0.004))))
    key("cheekSquintLeft", below_eye("L", (0, -0.001, 0.005)))
    key("cheekSquintRight", below_eye("R", (0, -0.001, 0.005)))
    # ---- eyes: lids and skin only (the balls are bones at runtime)
    for s in ("L", "R"):
        key("eyeBlink%s" % ("Left" if s == "L" else "Right"), eye_zone(s, (0, 0.001, -0.006), 1.35))
        key("eyeWide%s" % ("Left" if s == "L" else "Right"), eye_zone(s, (0, 0, 0.005), 1.30))
        key("eyeSquint%s" % ("Left" if s == "L" else "Right"), below_eye(s, (0, 0, 0.004)))
        key("eyeLookDown%s" % ("Left" if s == "L" else "Right"), eye_zone(s, (0, 0, -0.005), 1.30))
        key("eyeLookUp%s" % ("Left" if s == "L" else "Right"), eye_zone(s, (0, 0, 0.005), 1.30))
        key("eyeLookIn%s" % ("Left" if s == "L" else "Right"), eye_zone(s, (0.005, 0, 0), 1.30))
        key("eyeLookOut%s" % ("Left" if s == "L" else "Right"), eye_zone(s, (-0.005, 0, 0), 1.30))
    # ---- jaw (skin only; the bone carries the real open)
    key("jawOpen", jaw_shift(Vector((0, 0, -0.004))))
    key("jawForward", jaw_shift(Vector((0, -0.004, 0))))
    key("jawLeft", jaw_shift(Vector((0.004, 0, 0))))
    key("jawRight", jaw_shift(Vector((-0.004, 0, 0))))
    # ---- mouth
    key("mouthSmileLeft", corner("L", 0.013, 0.004, 0.002))
    key("mouthSmileRight", corner("R", 0.013, 0.004, 0.002))
    key("mouthFrownLeft", corner("L", -0.015, -0.001))
    key("mouthFrownRight", corner("R", -0.015, -0.001))
    key("mouthStretchLeft", corner("L", -0.002, 0.010))
    key("mouthStretchRight", corner("R", -0.002, 0.010))
    key("mouthDimpleLeft", corner("L", 0.002, 0.003, 0.006, r=0.018))
    key("mouthDimpleRight", corner("R", 0.002, 0.003, 0.006, r=0.018))
    key("mouthLowerDownLeft", corner("L", -0.006, 0.002, r=0.026))
    key("mouthLowerDownRight", corner("R", -0.006, 0.002, r=0.026))
    key("mouthUpperUpLeft", corner("L", 0.005, 0.001, r=0.026))
    key("mouthUpperUpRight", corner("R", 0.005, 0.001, r=0.026))
    key("mouthPucker", lips(0.55, 0.006))
    key("mouthFunnel", lips(0.75, 0.005, 0.003))
    key("mouthPressLeft", lips(0.96, 0.0, -0.0045, r=0.035))
    key("mouthPressRight", lips(0.96, 0.0, -0.0045, r=0.035))
    key("mouthClose", lips(1.0, 0.0, 0.006, lower_only=True, r=0.040))
    key("mouthRollLower", lips(1.0, 0.0035, -0.001, lower_only=True, r=0.030))
    key("mouthRollUpper", lips(1.0, 0.0035, -0.001, upper_only=True, r=0.030))
    key("mouthShrugLower", lips(1.0, 0.0, 0.003, lower_only=True))
    key("mouthShrugUpper", lips(1.0, 0.0, 0.003, upper_only=True))
    key("mouthLeft", around(M_X, M_Z, 0.055, Vector((0.010, 0, 0)), 0.4))
    key("mouthRight", around(M_X, M_Z, 0.055, Vector((-0.010, 0, 0)), 0.4))
    key("noseSneerLeft", corner("L", 0.0055, 0.0, r=0.042, skin=0.85))
    key("noseSneerRight", corner("R", 0.0055, 0.0, r=0.042, skin=0.85))
    # ---- custom keys the game already uses
    # eyePop proper: scale the eye-zone skin outward from the eye centre
    for s in ("L", "R"):
        head.shape_key_add(name="eyePop_" + s, from_mix=False)
    for s, nm in (("L", "eyePop_L"), ("R", "eyePop_R")):
        ex, ez, er = EYES[s]
        kk = head.data.shape_keys.key_blocks[nm]
        kk.value = 0.0; kk.slider_min = 0.0; kk.slider_max = 1.0     # shape_key_add defaults to 1.0; that exported a popped eye in rest
        for i, p in enumerate(basis):
            d = math.hypot(p.x - ex, p.z - ez)
            w = fall(d, er * 1.6)
            kk.data[i].co = p + Vector(((p.x - ex) * 0.12 * w, 0, (p.z - ez) * 0.12 * w))
    return head

build_face(bpy.data.objects["head"])

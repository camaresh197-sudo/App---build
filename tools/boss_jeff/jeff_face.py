# jeff_face.py (v46): Jeff's hybrid face rig, exec'd into build_jeff.py's globals (user: "Hybrid Rig ... 65-80 bones + 52
# Blend Shapes. Uses bones for jaw/tongue/eye arcs and 52 ARKit blend shapes for crisp lip-sync and facial micro-expressions").
# Three parts, each a function build_jeff calls at its place:
#   FB_BONES            face bones (jaw, tongue.1-3, eye.L/R, shades), parented under head; NOT in BONES, so no action keys
#                       them (the game drives them; a keyed bone would be reset every frame by the AnimationPlayer)
#   face_weights()      after the body weights: the head skin split head / jaw / neck, lower teeth on the jaw, the tongue on its
#                       chain, the eyes on their bones, goatee and blush copied from the skin under them
#   face_shapes(ob)     on the joined Jeff_face: the 52 ARKit shapes (exact Apple names) + blush, from landmarks, authored in
#                       the rest pose (shapes apply before skinning). Recipes: research/face_rig.md section 1.1 (Apple's
#                       ARFaceAnchor.BlendShapeLocation docs; FACS), exaggerated x1.25 to read at the game camera.
# Every bone points straight up (+Z) with no roll, so in Godot its local X is world X (jaw, lids and tongue pitch about it)
# and its local -Z is the bone's length: boss.gd's yaw about FORWARD then turns about the vertical.
from mathutils.kdtree import KDTree as _KDT
J_HINGE = Vector((0, 0.012, 1.782))                 # the jaw's hinge, just in front of the ears (TMJ)
JAW_DEG = 20.0                                      # boss.gd FB_J.jaw: the jaw's rotation at jawOpen 1
MZ, MY, MM = HQ["mouth"].z, HQ["mouth"].y, HQ["mouth_hw"]      # lips' parting, front, half-width ("M" in the recipes)
EU = 0.022                                          # "E": the eye unit of the recipes, stylised
G = 1.25                                            # exaggeration for the game camera
FB_BONES = {
    "jaw": (tuple(J_HINGE), tuple(J_HINGE + Vector((0, 0, 0.05))), "head"),
    "tongue.1": (tuple(HQ["tongue"][0]), tuple(HQ["tongue"][0] + Vector((0, 0, 0.02))), "jaw"),
    "tongue.2": (tuple(HQ["tongue"][1]), tuple(HQ["tongue"][1] + Vector((0, 0, 0.02))), "tongue.1"),
    "tongue.3": (tuple(HQ["tongue"][2]), tuple(HQ["tongue"][2] + Vector((0, 0, 0.02))), "tongue.2"),
    "eye.L": (tuple(HQ["eye_L"]), tuple(HQ["eye_L"] + Vector((0, 0, 0.03))), "head"),
    "eye.R": (tuple(HQ["eye_R"]), tuple(HQ["eye_R"] + Vector((0, 0, 0.03))), "head"),
    "shades": ((0, SH_Y - 0.004, 1.853), (0, SH_Y - 0.004, 1.903), "head"),
}
ALLB = dict(BONES); ALLB.update(FB_BONES)

def _sm(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def _fall(d, r): return 0.0 if d >= r else 1.0 - _sm(d / r)
def _side(x, s, w=0.008): return _sm(0.5 + s * x / (2.0 * w))

# ---- which head vertices are lip / mouth, upper or lower (the two lips meet on coincident rows; their normals tell them apart)
def lip_zone(p):
    return abs(p.x) < MM * 1.5 and abs(p.z - MZ) < 0.03 and -0.16 < p.y < 0.01
def lip_verts(me, faces_mat=None):
    """vertices of the vermilion and the mouth bag (materials "lips" and "mouth"): these split hard into upper / lower"""
    names = [m.name for m in me.materials]
    out = set()
    for pg in me.polygons:
        if names[pg.material_index] in ("lips", "mouth"): out.update(pg.vertices)
    return out
def is_lower(p, n):
    if abs(p.z - MZ) > 0.0035: return p.z < MZ
    return n.z > 0
def lip_amt(p):
    """1 on the vermilion and inside, fading over the skin round the mouth"""
    d = math.hypot(p.x / (MM * 1.05), (p.z - MZ) / 0.019)
    return 1.0 if d < 1 else _fall(d - 1, 0.9)

def jaw_weight(p, n, lip):
    """how much of a head vertex the jaw carries (rest of it: head, then neck blended in by neck_amt)"""
    if lip:
        w = 1.0 if is_lower(p, n) else 0.0
        if abs(p.x) > MM * 0.8: w = w + (0.5 - w) * _sm((abs(p.x) - MM * 0.8) / (MM * 0.45))   # the corners stretch between
        return w
    # the skin: below a line from the mouth corners back to the jaw's angle under the ear, fading over 2.5 cm
    zb = MZ - 0.004 + max(0.0, p.y - MY - 0.02) * 0.42
    w = _sm((zb - p.z) / 0.03 + 0.5)
    w *= 1 - _sm((p.y - 0.035) / 0.02)                                # nothing behind the ear
    return w

def neck_amt(p):
    """0 on the head, 1 on the neck below the jaw's underside (those take the torso's own weights)"""
    zu = (1.632 + (p.y + 0.11) * 0.33) if p.y < 0.02 else 1.675
    return _sm((zu - p.z) / 0.03 + 0.5)

# ---- weights (called after the body weights loop, before the joins) ----
def face_weights():
    bpy.context.view_layer.update()
    head = bpy.data.objects["head"]
    torso_src = skin_source(("torso",))
    for g in list(head.vertex_groups):
        if not g.name.startswith(("tag_", "fw_")): head.vertex_groups.remove(g)
    G_ = {}
    def grp(o, n):
        return o.vertex_groups.get(n) or o.vertex_groups.new(name=n)
    hb = bmesh.new(); hb.from_mesh(head.data); hb.normal_update(); hb.verts.ensure_lookup_table()
    LV = lip_verts(head.data)
    lipv = [v.index in LV for v in hb.verts]
    raw = [jaw_weight(v.co, v.normal, lipv[v.index]) for v in hb.verts]
    # smooth the jaw weight over the skin (never across the lips: they keep their hard split)
    for _ in range(4):
        nw = list(raw)
        for v in hb.verts:
            if lipv[v.index]: continue
            nb = [raw[e.other_vert(v).index] for e in v.link_edges]
            nw[v.index] = 0.5 * raw[v.index] + 0.5 * sum(nb) / len(nb)
        raw = nw
    HW = []
    for v in hb.verts:
        nk = neck_amt(v.co)
        ws = {"head": (1 - raw[v.index]) * (1 - nk), "jaw": raw[v.index] * (1 - nk)}
        if nk > 0:
            _, tw, _ = skin_weights_at(torso_src, v.co)
            for b, x in tw.items(): ws[b] = ws.get(b, 0.0) + x * nk
        tot = sum(ws.values())
        ws = {b: x / tot for b, x in ws.items() if x / tot > 0.01}
        HW.append(ws)
        for b, x in ws.items(): grp(head, b).add([v.index], x, "REPLACE")
    hb.free()
    for bm_, _, _ in torso_src: bm_.free()
    kd = _KDT(len(head.data.vertices))
    for v in head.data.vertices: kd.insert(v.co, v.index)
    kd.balance()
    def copy_from_head(o):
        for g in [g for g in o.vertex_groups if not g.name.startswith(("tag_", "fw_"))]: o.vertex_groups.remove(g)
        mw = o.matrix_world
        for v in o.data.vertices:
            ws = {}
            hits = kd.find_n(mw @ v.co, 3); tot = 0.0
            for _, i, d in hits:
                k = 1.0 / (d + 1e-4); tot += k
                for b, x in HW[i].items(): ws[b] = ws.get(b, 0.0) + k * x
            for b, x in ws.items():
                if x / tot > 0.01: grp(o, b).add([v.index], x / tot, "REPLACE")
    for n in ("goatee", "goatee_hair", "cheek_L", "cheek_R", "lash_L", "lash_R"): copy_from_head(bpy.data.objects[n])
    def rigid(o, b):
        for g in [g for g in o.vertex_groups if not g.name.startswith(("tag_", "fw_"))]: o.vertex_groups.remove(g)
        grp(o, b).add([v.index for v in o.data.vertices], 1.0, "REPLACE")
    rigid(bpy.data.objects["teeth_low"], "jaw")
    rigid(bpy.data.objects["teeth"], "head")
    for s_ in ("L", "R"):
        for n in ("eye_", "pupil_", "pupildot_"): rigid(bpy.data.objects[n + s_], "eye." + s_)
    for o in scn.objects:
        if o.type == "MESH" and o.name.startswith("shade_"): rigid(o, "shades")
    # the tongue: along its chain by y (root on tongue.1 and the jaw)
    t = bpy.data.objects["tongue"]
    for g in [g for g in t.vertex_groups if not g.name.startswith(("tag_", "fw_"))]: t.vertex_groups.remove(g)
    ys = [HQ["tongue"][i].y for i in range(4)]
    for v in t.data.vertices:
        y = v.co.y
        a = _sm((ys[0] - y) / (ys[0] - ys[1]))               # 0 at the root, 1 at tongue.2's head
        b = _sm((ys[1] - y) / (ys[1] - ys[2]))               # 1 past tongue.3's head
        ws = {"jaw": 0.4 * (1 - a), "tongue.1": 0.6 * (1 - a) + a * (1 - b), "tongue.2": a * (1 - b) * 0.0 + (a - a * b) * 0.0, "tongue.3": b}
        ws["tongue.2"] = a * (1 - b) * 0.5; ws["tongue.1"] = 0.6 * (1 - a) + a * (1 - b) * 0.5
        tot = sum(ws.values())
        for bn, x in ws.items():
            if x / tot > 0.01: grp(t, bn).add([v.index], x / tot, "REPLACE")
    print("FACE weights: head %d verts (jaw share %.0f%%)" % (len(HW), 100 * sum(w.get("jaw", 0) for w in HW) / len(HW)))

# ---- the 52 ARKit shapes ----
ARKIT = ["eyeBlinkLeft", "eyeLookDownLeft", "eyeLookInLeft", "eyeLookOutLeft", "eyeLookUpLeft", "eyeSquintLeft", "eyeWideLeft",
         "eyeBlinkRight", "eyeLookDownRight", "eyeLookInRight", "eyeLookOutRight", "eyeLookUpRight", "eyeSquintRight", "eyeWideRight",
         "jawForward", "jawLeft", "jawRight", "jawOpen", "mouthClose", "mouthFunnel", "mouthPucker", "mouthLeft", "mouthRight",
         "mouthSmileLeft", "mouthSmileRight", "mouthFrownLeft", "mouthFrownRight", "mouthDimpleLeft", "mouthDimpleRight",
         "mouthStretchLeft", "mouthStretchRight", "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper",
         "mouthPressLeft", "mouthPressRight", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthUpperUpLeft", "mouthUpperUpRight",
         "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight", "cheekPuff", "cheekSquintLeft",
         "cheekSquintRight", "noseSneerLeft", "noseSneerRight", "tongueOut"]
assert len(ARKIT) == 52 and len(set(ARKIT)) == 52

def _rot_about(p, c, axis, deg):
    return c + Matrix.Rotation(math.radians(deg), 3, axis) @ (p - c)

def face_shapes(ob):
    """ob: the joined Jeff_face (rest pose, object transform applied). Adds Basis, the 52 ARKit keys and blush."""
    me = ob.data
    gidx = {g.index: g.name[4:] for g in ob.vertex_groups if g.name.startswith("tag_")}
    jg = ob.vertex_groups.get("jaw").index
    part, wj = {}, {}
    for v in me.vertices:
        for g in v.groups:
            if g.group in gidx: part[v.index] = gidx[g.group]
            if g.group == jg: wj[v.index] = g.weight
    me.calc_normals_split() if hasattr(me, "calc_normals_split") else None
    nrm = {v.index: v.normal.copy() for v in me.vertices}
    head_v = [i for i, pt in part.items() if pt == "head"]
    P = {i: me.vertices[i].co.copy() for i in range(len(me.vertices))}
    lower = {i: is_lower(P[i], nrm[i]) for i in head_v}
    lipv = lip_verts(me) & set(head_v)
    cornerL, cornerR = Vector((MM * 1.04, MY + 0.016, MZ)), Vector((-MM * 1.04, MY + 0.016, MZ))
    cheekL = Vector((0.055, -0.097, 1.735))
    # the lids: head vertices round each eyeball, above (upper) or below (lower) its centre
    eyes = {"Left": HQ["eye_L"], "Right": HQ["eye_R"]}
    ER = HQ["eye_r"]
    def lid(p, c):
        """(upper amount, lower amount) of a head vertex for the eye at c"""
        d = p - c
        if d.y > ER * 0.3: return 0.0, 0.0
        r = math.hypot(d.x / 1.25, d.z)
        if r > ER * 1.9: return 0.0, 0.0
        k = _fall(max(0.0, r - ER * 0.95), ER * 0.95)
        return (k if d.z > -ER * 0.15 else 0.0), (k if d.z < -ER * 0.15 else 0.0)
    BROW_C = [(x, z) for x, z, _ in _BC]
    def brow_t(p, s):
        """(distance from the brow line, t inner 0 .. outer 1) for the brow on side s (+1 his left)"""
        x = p.x * s
        if x < BROW_C[0][0] - 0.02 or x > BROW_C[-1][0] + 0.02: return 9.0, 0.0
        xc = max(BROW_C[0][0], min(BROW_C[-1][0], x))
        for (x0, z0), (x1, z1) in zip(BROW_C, BROW_C[1:]):
            if xc <= x1:
                zc = z0 + (z1 - z0) * (xc - x0) / (x1 - x0); break
        t = (xc - BROW_C[0][0]) / (BROW_C[-1][0] - BROW_C[0][0])
        return math.hypot(x - xc, p.z - zc), t

    def head_delta(key, i):
        p = P[i]; n = nrm[i]
        d = Vector()
        x, y, z = p
        lo = lower[i]
        L = lip_amt(p)
        rim = _sm(1 - abs(z - MZ) / 0.016) if i in lipv else 0.0       # 1 where the lips meet, 0 at their outer edge
        for sname, s in (("Left", 1), ("Right", -1)):
            if not key.endswith(sname) and key not in ("browInnerUp", "cheekPuff"): continue
            cn = cornerL if s > 0 else cornerR
            dc = (p - cn).length
            sd = _side(x, s)
            if key.startswith("mouthSmile"):
                k = _fall(dc, MM * 1.1)
                d += Vector((s * 0.3 * MM, 0.15 * MM, 0.5 * MM)) * k
                d += Vector((s * 0.05 * MM, -0.06 * MM, 0.25 * MM)) * _fall((p - (cheekL * Vector((s, 1, 1)))).length, MM * 1.8) * G
            elif key.startswith("mouthFrown"):
                k = _fall(dc, MM * 1.0)
                d += Vector((-s * 0.1 * MM, 0, -0.5 * MM)) * k * G
            elif key.startswith("mouthDimple"):
                d += Vector((s * 0.15 * MM, 0.25 * MM, 0.05 * MM)) * _fall(dc, MM * 0.6) * G
            elif key.startswith("mouthStretch"):
                k = _fall(dc, MM * 1.2)
                d += Vector((s * 0.45 * MM, 0.1 * MM, -0.1 * MM)) * k * G
                d.z += (MZ - z) * 0.1 * L * sd
            elif key.startswith("mouthPress") and i in lipv:
                d.z += (0.2 * MM if lo else -0.1 * MM) * rim * sd * G * (1 - _sm((abs(x) - MM * 0.9) / (MM * 0.4)))
            elif key.startswith("mouthLowerDown") and lo:
                ramp = _sm(x * s / (MM * 0.5) + 0.5) * (1 - _sm((x * s - MM) / (MM * 0.4)))
                d += Vector((s * 0.05 * MM, 0, -0.45 * MM)) * ramp * _fall(max(0.0, MZ - z - 0.012), MM * 1.0) * G * (1.0 if i in lipv else 0.6)
            elif key.startswith("mouthUpperUp") and not lo and z > MZ - 0.004:
                ramp = _sm(x * s / (MM * 0.5) + 0.5) * (1 - _sm((x * s - MM) / (MM * 0.4)))
                k = 1.0 if i in lipv else _fall(z - MZ - 0.012, 0.022)
                d.z += 0.4 * MM * ramp * k * G
                d.y -= 0.05 * MM * ramp * k * G
            elif key.startswith("noseSneer"):
                ala = Vector((0.026 * s, -0.122, 1.763))
                k = _fall((p - ala).length, 0.022)
                d += Vector((s * 0.1, -0.05, 0.35)) * 0.03 * k * G
                if not lo and z > MZ: d.z += 0.1 * MM * _fall((p - ala).length, 0.04) * G
            elif key.startswith("cheekSquint"):
                c = eyes[sname] + Vector((0.004 * s, -0.012, -0.022))
                k = _fall((p - c).length, 1.2 * EU)
                d += Vector((0, -0.1 * MM, 0.3 * MM)) * k * G
            elif key.startswith("browDown"):
                dist, t = brow_t(p, s)
                if z > eyes[sname].z + ER * 0.6:
                    k = _fall(dist, 1.3 * EU)
                    d += Vector((-s * 0.04 * EU, -0.05 * EU, -(0.10 + 0.15 * _sm((t - 0.2) / 0.6)) * EU)) * k * G
            elif key.startswith("browOuterUp"):
                dist, t = brow_t(p, s)
                if z > eyes[sname].z + ER * 0.6:
                    d.z += 0.5 * EU * t ** 1.2 * _fall(dist, 1.3 * EU) * G
            elif key == "browInnerUp":
                dist, t = brow_t(p, s)
                if z > eyes[sname].z + ER * 0.6:
                    k = _fall(dist, 1.2 * EU) * (1 - t) ** 1.5
                    d += Vector((-s * 0.1 * EU, -0.05 * EU, 0.45 * EU)) * k * G
            elif key == "cheekPuff":
                k = _fall((p - cheekL * Vector((s, 1, 1))).length, MM * 1.4)
                d += n * 0.45 * MM * k * G
            elif key.startswith("eye"):
                c = eyes[sname]
                up, low = lid(p, c)
                if up == 0 and low == 0: continue
                if key.startswith("eyeBlink"):
                    if up:
                        q = _rot_about(p, c, "X", 40 * up)                  # rolls down over the ball (front is -Y)
                        r0 = (p - c).length
                        q = c + (q - c).normalized() * max(r0, ER * 1.04)
                        d += q - p
                    d.z += 0.15 * EU * low
                elif key.startswith("eyeSquint"):
                    d.z += 0.25 * EU * low - 0.10 * EU * up
                elif key.startswith("eyeWide"):
                    if up: d += _rot_about(p, c, "X", -10 * up) - p
                    d.z -= 0.08 * EU * low
                elif key.startswith("eyeLookDown"):
                    if up: d += _rot_about(p, c, "X", 14 * up) - p
                    d.z -= 0.1 * EU * low
                elif key.startswith("eyeLookUp"):
                    if up: d += _rot_about(p, c, "X", -10 * up) - p
                    d.z += 0.1 * EU * low
                elif key.startswith("eyeLookIn"):
                    d.x -= s * 0.1 * EU * (up + low)
                elif key.startswith("eyeLookOut"):
                    d.x += s * 0.1 * EU * (up + low)
        # the symmetric mouth shapes
        if key == "mouthFunnel":
            k = L if i in lipv else 0.6 * _fall(math.hypot(x / MM, (z - MZ) / MM) - 0.9, 0.9)
            d.x += -x * 0.4 * k
            d += Vector((0, -0.5 * MM, (-0.15 if lo else 0.15) * MM)) * k * G * (0.4 + 0.6 * rim if i in lipv else 1.0)
        elif key == "mouthPucker":
            k = L if i in lipv else 0.6 * _fall(math.hypot(x / MM, (z - MZ) / MM) - 0.9, 1.0)
            d.x += -x * 0.45 * k
            d.y -= 0.6 * MM * k * G
            if i in lipv: d.z += (MZ - z) * 0.2
            d.y -= 0.2 * MM * _fall(math.hypot(x / MM, (z - MZ) / MM), 2.0) * G
        elif key in ("mouthLeft", "mouthRight"):
            s = 1 if key == "mouthLeft" else -1
            k = _fall(math.hypot(x / MM, (z - MZ) / MM), 1.8)
            d.x += s * 0.5 * MM * k * G
        elif key == "mouthRollLower" and lo and i in lipv:
            d += Vector((0, 0.45 * MM, 0.2 * MM)) * rim * G * (1 - _sm((abs(x) - MM * 0.8) / (MM * 0.4)))
        elif key == "mouthRollUpper" and not lo and i in lipv:
            d += Vector((0, 0.4 * MM, -0.2 * MM)) * rim * G * (1 - _sm((abs(x) - MM * 0.8) / (MM * 0.4)))
        elif key == "mouthShrugLower" and lo:
            k = 1.0 if i in lipv else _fall(math.hypot(x / MM, (MZ - z) / MM) - 0.6, 1.0)
            d += Vector((0, -0.3 * MM, 0.2 * MM)) * k * G
        elif key == "mouthShrugUpper" and not lo and z < MZ + 0.026 and (i in lipv or z > MZ):
            k = 1.0 if i in lipv else _fall(math.hypot(x / MM, (z - MZ) / MM) - 0.6, 0.8) * (1 - _sm((z - MZ) / 0.016))
            d += Vector((0, -0.25 * MM, 0.1 * MM)) * k * G
        elif key == "mouthClose" and (lo or i not in lipv):
            # the lower lip sealed back up (inverse jaw); the skin follows by its own smooth jaw weight, over the mouth only
            w = wj.get(i, 0.0) * (1.0 if i in lipv else _fall(MZ - z - 0.01, 0.015) * (1 - _sm((abs(x) - MM * 0.9) / (MM * 0.7))))
            if w > 0: d += (_rot_about(p, J_HINGE, "X", -JAW_DEG) - p) * w
        elif key == "mouthClose" and i in lipv and not lo:
            d.z -= 0.15 * MM * rim
        elif key == "jawOpen":
            for cn in (cornerL, cornerR):
                k = _fall((p - cn).length, MM * 0.9)
                d.x -= math.copysign(0.08 * MM, x) * k
                if lo: d.z -= 0.1 * MM * k
            if wj.get(i, 0) > 0.5 and z < MZ - 0.02: d.y -= 0.05 * MM * wj[i]
        elif key == "jawForward":
            d.y -= 0.15 * MM * wj.get(i, 0.0)
        elif key in ("jawLeft", "jawRight"):
            d.x += (1 if key == "jawLeft" else -1) * 0.2 * MM * wj.get(i, 0.0)
        return d

    # parts bound to the skin under them follow its deltas (goatee, brows, blush discs)
    kd = _KDT(len(head_v))
    for k, i in enumerate(head_v): kd.insert(P[i], k)
    kd.balance()
    bound = {}
    # lashes ride on the lid margin (their tips would otherwise bind to the brow skin above them)
    lidv = [i for i in head_v if any(lid(P[i], c)[0] > 0.6 for c in eyes.values())]
    kdl = _KDT(len(lidv))
    for k, i in enumerate(lidv): kdl.insert(P[i], k)
    kdl.balance()
    for i, pt in part.items():
        if pt == "lash":
            _, k, _ = kdl.find(P[i] + Vector((0, 0.006, -0.004)))
            bound[i] = [(lidv[k], 1.0)]
        if pt in ("goatee", "goatee_hair", "brow_L", "brow_R", "cheek_L", "cheek_R"):
            hits = kd.find_n(P[i], 4)
            ws = [(head_v[k], 1.0 / (d + 1e-4)) for _, k, d in hits]
            tot = sum(w for _, w in ws)
            bound[i] = [(j, w / tot) for j, w in ws]
    # blush: full discs kept for the key, shrunk under the skin in the basis
    blush_full = {}
    cen = {}
    for i, pt in part.items():
        if pt.startswith("cheek_"): cen.setdefault(pt, []).append(P[i])
    cen = {k: sum(v, Vector()) / len(v) for k, v in cen.items()}
    ob.shape_key_add(name="Basis", from_mix=False)
    basis = me.shape_keys.key_blocks["Basis"]
    for i, pt in part.items():
        if pt.startswith("cheek_"):
            blush_full[i] = P[i].copy()
            hid = cen[pt] - BLUSH_N[pt] * 0.008
            me.vertices[i].co = hid; basis.data[i].co = hid
    tz = HQ["tongue"]
    nz = 0
    for key in ARKIT:
        sk = ob.shape_key_add(name=key, from_mix=False)
        D = {}
        for i in head_v:
            dv = head_delta(key, i)
            if dv.length > 1e-6: D[i] = dv
        for i, lst in bound.items():
            dv = sum((D.get(j, Vector()) * w for j, w in lst), Vector())
            if dv.length > 1e-6: D[i] = dv
        for i, pt in part.items():
            if pt == "teeth_low" and key in ("jawForward", "jawLeft", "jawRight"):
                D[i] = Vector((0.2 * MM * (1 if key == "jawLeft" else -1) if key != "jawForward" else 0, -0.15 * MM if key == "jawForward" else 0, 0))
            if pt == "tongue" and key == "tongueOut":
                q = P[i]
                t = _sm((tz[0].y - q.y) / (tz[0].y - tz[3].y))           # 0 at the root, 1 at the tip
                D[i] = Vector((q.x * 0.1 * t, -0.042 * t, (q.z - tz[3].z) * -0.2 * t - 0.006 * t * t))
            if pt == "tongue" and key in ("jawForward", "jawLeft", "jawRight"):
                D[i] = Vector((0.2 * MM * (1 if key == "jawLeft" else -1) if key != "jawForward" else 0, -0.15 * MM if key == "jawForward" else 0, 0))
        for i, dv in D.items(): sk.data[i].co = basis.data[i].co + dv
        sk.value = 0.0; sk.slider_min = 0.0; sk.slider_max = 1.0
        nz += len(D)
    sk = ob.shape_key_add(name="blush", from_mix=False)
    for i, full in blush_full.items(): sk.data[i].co = full
    sk.value = 0.0
    for g in [g for g in ob.vertex_groups if g.name.startswith(("tag_", "fw_"))]: ob.vertex_groups.remove(g)
    print("FACE shapes: %d ARKit + blush on %s, %d moved verts in all (%.0f per key)" % (len(ARKIT), ob.name, nz, nz / 52.0))

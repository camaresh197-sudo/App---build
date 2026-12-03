"""Wren v23: rebuild the hero's suit as two continuous meshes (jacket, trousers) in place of ~25 rigid primitives.

The old suit was capsules and spheres, each bound 100% to one bone (uarm, elbow, fore, shoulder, chest, spine, pelvis,
hip, thigh, knee, shin): sausage limbs, a pinch at the hips, no V-taper. The user's references (back view, front view;
2026-12-02) set the proportions, measured as fractions of body height H (1.80 m here):
    shoulders across the deltoids 0.27 H, chest 0.19 H, waist 0.15 H at 0.36 H from the top, hips 0.19 H.

Pipeline (Blender, headless):  python3 -I build_suit.py -- <pre-v23 master.blend> <out.blend>
(input: git show f2b5fef:blender/character_rigged.blend, the master before this suit; the script refuses a built one)
 1. loft closed tubes in the rig's rest pose: torso along the spine axis (superellipse rings), sleeves along uarm/fore,
    trouser legs along thigh/shin; round caps at the shoulders, elbows and knees
 2. voxel-remesh each garment into one surface, smooth it, decimate it to the phone budget
 3. automatic weights from the armature, limited to the body bones and normalised
 4. UVs for the jacket's embroidery texture are copied from the old pieces (nearest face)
 5. the old pieces are deleted; buttons are moved onto the new chest front
The armature is not touched, so character_rig.json and rigref stay valid.
"""
import sys, math
import bpy, bmesh
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, DST = argv[0], argv[1]
bpy.ops.wm.open_mainfile(filepath=SRC)
if "suit_jacket" in bpy.data.objects:
    sys.exit("build_suit: input already has the v23 suit. Build from the pre-v23 master: "
             "git show f2b5fef:blender/character_rigged.blend > old_master.blend")
ARM = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
B = ARM.data.bones
MW = ARM.matrix_world
def hd(n): return MW @ B[n].head_local
def tl(n): return MW @ B[n].tail_local

AX = Vector((0.0895, -0.020, 0.0))       # torso axis (x, y): midway between the clavicle roots; front is -y
# torso rings: z, half-width, half-depth, front offset (+ = toward the front)
# v2: the reference's shape at this character's girth. The game head is ~1.5x a real head (0.23 m skull), and the
# first pass at real-person girth read as thin under it (limbs were 0.70 of the old pieces' radii). Widths: chest 0.40 m,
# waist 0.32 m, hips 0.38 m: the reference's taper (waist/chest 0.80, hips/chest 0.95) on the old suit's bulk.
TORSO = [
    (0.70, 0.110, 0.095, 0.000),   # v5: the bottom tapers inside the thighs (a full-width ring and flat cap here stood out
    (0.76, 0.150, 0.116, 0.000),   #     as a flap over the upper thigh); the hips' width is carried by the thigh tops
    (0.80, 0.172, 0.124, 0.000),   # hips (v7: 0.185 overhung the right thigh, which slants inward, as a ledge)
    (0.88, 0.174, 0.120, 0.000),
    (0.98, 0.160, 0.112, 0.004),   # waist
    (1.06, 0.166, 0.118, 0.008),
    (1.14, 0.182, 0.128, 0.010),   # lats
    (1.22, 0.198, 0.134, 0.010),   # chest
    (1.29, 0.200, 0.128, 0.006),
    (1.35, 0.178, 0.106, 0.000),   # under the shoulder caps
    (1.40, 0.115, 0.080, 0.000),   # trapezius slope
    (1.45, 0.068, 0.062, 0.000),   # neck base, inside the collar
]
E = 2.0 / 2.6                             # superellipse exponent: a rounded box, flatter front and back


def ring_pts(c, u, v, a, b, n=40):
    pts = []
    for i in range(n):
        t = math.tau * i / n
        ca, sa = math.cos(t), math.sin(t)
        pts.append(c + u * (a * math.copysign(abs(ca) ** E, ca)) + v * (b * math.copysign(abs(sa) ** E, sa)))
    return pts


def tube(name, rings):
    """rings: list of point lists (same count); returns a closed mesh object"""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    for k in range(len(vs) - 1):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((vs[k][i], vs[k][j], vs[k + 1][j], vs[k + 1][i]))
    bm.faces.new(vs[0][::-1]); bm.faces.new(vs[-1])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    return ob


def torso(z0, z1):
    rings = []
    for z, a, b, f in TORSO:
        if z0 - 1e-6 <= z <= z1 + 1e-6:
            c = Vector((AX.x, AX.y - f, z))
            rings.append(ring_pts(c, Vector((1, 0, 0)), Vector((0, 1, 0)), a, b))
    return rings


def limb(p0, p1, prof, n=28):
    """rings along p0->p1; prof: list of (t, radius)"""
    d = (p1 - p0).normalized()
    u = d.cross(Vector((0, 0, 1)))
    if u.length < 1e-3: u = d.cross(Vector((1, 0, 0)))
    u.normalize(); v = d.cross(u).normalized()
    out = []
    for t, r in prof:
        c = p0.lerp(p1, t)
        out.append([c + (u * math.cos(math.tau * i / n) + v * math.sin(math.tau * i / n)) * r for i in range(n)])
    return out


def ball(name, c, r):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=c, segments=24, ring_count=12)
    o = bpy.context.active_object; o.name = name
    return o


GIRTH = 1.3                       # limbs at this character's bulk (old pieces: uarm 0.094-0.061, thigh 0.104-0.080)
UARM = [(-0.10, 0.058 * GIRTH), (0.0, 0.062 * GIRTH), (0.25, 0.056 * GIRTH), (0.55, 0.051 * GIRTH), (0.85, 0.044 * GIRTH), (1.0, 0.042 * GIRTH)]
FORE = [(0.0, 0.044 * GIRTH), (0.2, 0.047 * GIRTH), (0.5, 0.041 * 1.2), (0.8, 0.037), (1.02, 0.034)]   # the wrist stays 0.034: the cuffs fit it
# the thigh's top tapers into the hip: a full-size flat cap poked 5 cm out of the left hip (its joint is 12 cm off-centre)
THIGH = [(-0.06, 0.050), (-0.02, 0.085), (0.05, 0.104), (0.25, 0.100), (0.6, 0.088), (0.9, 0.074), (1.0, 0.070)]   # v6: top at the old 0.104 (0.122 stood out of the hips as a drum)
SHIN = [(0.0, 0.056 * GIRTH), (0.25, 0.060 * GIRTH), (0.6, 0.048 * GIRTH), (0.9, 0.040 * 1.2), (1.03, 0.040)]

parts_j, parts_t = [], []
STRIPES = []
parts_j.append(tube("j_torso", torso(0.88, 1.45)))    # the jacket ends at the belt (a charro jacket is short)
parts_t.append(tube("t_torso", torso(0.70, 1.06)))    # the trousers run up under it
for s in ("l", "r"):
    parts_j.append(tube("j_uarm_" + s, limb(hd("uarm_" + s), tl("uarm_" + s), UARM)))
    parts_j.append(tube("j_fore_" + s, limb(hd("fore_" + s), tl("fore_" + s), FORE)))
    parts_j.append(ball("j_delt_" + s, hd("uarm_" + s) + (hd("uarm_" + s) - Vector((AX.x, AX.y, hd("uarm_" + s).z))).normalized() * 0.012, 0.064 * GIRTH))
    parts_j.append(ball("j_elb_" + s, hd("fore_" + s), 0.043 * GIRTH))
    parts_t.append(tube("t_thigh_" + s, limb(hd("thigh_" + s), tl("thigh_" + s), THIGH)))
    parts_t.append(tube("t_shin_" + s, limb(hd("shin_" + s), tl("shin_" + s), SHIN)))
    parts_t.append(ball("t_knee_" + s, hd("shin_" + s), 0.057 * GIRTH))


def merge(name, parts, voxel, target):
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts: p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    o = bpy.context.active_object; o.name = name; o.data.name = name
    m = o.modifiers.new("remesh", "REMESH"); m.mode = "VOXEL"; m.voxel_size = voxel; m.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier="remesh")
    m = o.modifiers.new("smooth", "LAPLACIANSMOOTH"); m.iterations = 6; m.lambda_factor = 0.6
    bpy.ops.object.modifier_apply(modifier="smooth")
    n = len(o.data.vertices)
    if n > target:
        m = o.modifiers.new("dec", "DECIMATE"); m.ratio = target / n
        bpy.ops.object.modifier_apply(modifier="dec")
    for p in o.data.polygons: p.use_smooth = True
    return o


jacket = merge("suit_jacket", parts_j, 0.006, 9000)
trousers = merge("suit_trousers", parts_t, 0.006, 7000)
# the hip band (z 0.62-0.90) gets extra smoothing: the torso rings and the thigh tops meet there at different slants
hipg = trousers.vertex_groups.new(name="_hipband")
for v in trousers.data.vertices:
    w = max(0.0, 1.0 - abs(v.co.z - 0.76) / 0.14)
    if w > 0: hipg.add([v.index], w, "REPLACE")
m = trousers.modifiers.new("hipsmooth", "LAPLACIANSMOOTH"); m.iterations = 20; m.lambda_factor = 0.8; m.vertex_group = "_hipband"
bpy.context.view_layer.objects.active = trousers
bpy.ops.object.modifier_apply(modifier="hipsmooth")
trousers.vertex_groups.remove(trousers.vertex_groups["_hipband"])   # by name: the handle goes stale after the apply

# materials: the jacket keeps the embroidered red, the trousers the flat dark red
jacket.data.materials.append(bpy.data.materials["Material_17"])
trousers.data.materials.append(bpy.data.materials["Material_23"])

OLD_J = ["chest_3", "chest_5", "chest_6", "spine_1", "shoulder_l_1", "shoulder_l_2", "shoulder_r_1", "shoulder_r_2",
         "uarm_l_1", "uarm_r_1", "elbow_l_1", "elbow_r_1", "fore_l_1", "fore_r_1"]
OLD_T = ["pelvis_3", "hip_l_1", "hip_r_1", "thigh_l_1", "thigh_r_1", "knee_l_1", "knee_r_1", "shin_l_1", "shin_r_1"]

# jacket UVs: the embroidery texture (_albedo3) is a tiling strip of vertical vines made to wrap around a tube, so each
# region gets a cylindrical wrap: the torso around its axis (seam at the centre back, so the two vine pairs land on the
# sides of the chest and the front stays clear for the buttons), each sleeve around its upper-arm/forearm line (seam at
# the back of the arm). v2 copied UVs from the overlapping old pieces, which dotted the back with stray vine bits.
def _uv_frames():
    fr = {}
    for s_ in ("l", "r"):
        a0, a1, a2 = hd("uarm_" + s_), hd("fore_" + s_), tl("fore_" + s_)
        fr["uarm_" + s_] = (a0, a1); fr["fore_" + s_] = (a1, a2)
    return fr
UVF = _uv_frames()
SLEEVE_R = 0.15        # v24: a face farther than this from every limb line is torso (sleeves: <=0.10 m)
def _region(co):
    # the nearest limb segment within its radius band, else the torso
    best = None; bd = 1e9
    for k, (p0, p1) in UVF.items():
        q, f = intersect_point_line(co, p0, p1)
        if -0.15 <= f <= 1.1:
            d = (co - q).length
            # v24: the band was never enforced. With no upper-arm candidate in range, 377 upper-chest faces (0.36-0.68 m
            # off the line) fell to the forearm wrap, which skips the sleeve test, and drew its vine from the collar to
            # the shoulder (the "sash"). Real sleeve faces sit within 0.10 m of their line.
            if d < bd and d <= SLEEVE_R: bd, best = d, (k, p0, p1, max(0.0, min(1.0, f)))
    # a vertex is on a sleeve if it lies past the shoulder joint, away from the torso axis
    if best is not None:
        k, p0, p1, f = best
        s_ = k[-1]; sh = hd("uarm_" + s_)
        out = (sh - Vector((AX.x, AX.y, sh.z))).normalized()
        if (co - sh).dot(out) > -0.01 or k.startswith("fore"):
            return best
    return None
from mathutils.geometry import intersect_point_line
jacket.data.uv_layers.new(name="UVMap")
uvl = jacket.data.uv_layers["UVMap"].data
TORSO_C = 1.10         # torso circumference the texture spans once (m)
YOKE_Z = 1.34          # v24: shoulder joints sit at z 1.341-1.349 in the rest pose
YOKE_U = 0.52          # a clear red column of _albedo3 (vines occupy u 0.15-0.40 and 0.65-0.90)
for poly in jacket.data.polygons:
    cen = poly.center
    reg = _region(cen)
    us, vs = [], []
    for li in poly.loop_indices:
        co = jacket.data.vertices[jacket.data.loops[li].vertex_index].co
        if reg is None:
            ang = math.atan2(co.x - AX.x, co.y - AX.y)          # 0 at the centre back (+y), pi at the centre front
            us.append((ang / math.tau) % 1.0); vs.append(co.z / TORSO_C)
        else:
            k, p0, p1, _f = reg
            d = (p1 - p0); L = d.length; d = d / L
            ref = Vector((0, 1, 0)) - d * d.y
            if ref.length < 1e-3: ref = Vector((1, 0, 0)) - d * d.x
            ref.normalize(); side = d.cross(ref)
            r = co - p0; ax = r.dot(d)
            pr = r - d * ax
            ang = math.atan2(pr.dot(side), pr.dot(ref))
            us.append((ang / math.tau) % 1.0); vs.append(ax / 0.55 + (0.37 if k.startswith("fore") else 0.0))
    if max(us) - min(us) > 0.5:                                # the face straddles the wrap seam
        us = [u + 1.0 if u < 0.5 else u for u in us]
    if reg is None and cen.z > YOKE_Z:
        # v24 yoke: above the shoulder joints the torso turns flat, and a vertical vine column of the around-the-axis
        # wrap lay across the shoulder top as a straight stripe. The side vines stop at the shoulder line.
        us = [YOKE_U] * len(us)
    for li, u, v in zip(poly.loop_indices, us, vs):
        uvl[li].uv = (u, v)
trousers.data.uv_layers.new(name="UVMap")

# buttons: onto the new chest front (front = -y). A ray from in front of the chest finds the surface; the v1 search
# window over the decimated mesh sometimes caught only back vertices and moved a button to the back.
for n in ["spine_2", "spine_3", "spine_4", "spine_5"]:
    if n not in bpy.data.objects: continue
    o = bpy.data.objects[n]
    vs = [o.matrix_world @ v.co for v in o.data.vertices]
    c = sum(vs, Vector()) / len(vs); depth = max(v.y for v in vs) - min(v.y for v in vs)
    ok, hit, nrm, _ = jacket.ray_cast(Vector((c.x, -1.0, c.z)), Vector((0, 1, 0)))
    if ok:
        dy = (hit.y - depth * 0.6) - min(v.y for v in vs)      # 40% of the button sits in the cloth
        o.matrix_world.translation.y += dy
        print(n, "button front at y %.3f" % hit.y)

# the gold trouser stripes (thigh_*_2) were 8-vertex boxes on the old legs; shrink-wrapped onto a curved leg they became
# flat slabs across the hip. Each is rebuilt as a strip traced down the outer seam of the new trousers (hip to knee),
# 9 mm wide, 1.5 mm proud, with the trousers' weights copied onto it.
for s_, out in (("l", -1.0), ("r", 1.0)):
    n = "thigh_%s_2" % s_
    if n not in bpy.data.objects: continue
    old = bpy.data.objects[n]; mat = old.material_slots[0].material if old.material_slots else None
    bpy.data.objects.remove(old)
    h0, h1 = hd("thigh_" + s_), tl("thigh_" + s_)
    bm = bmesh.new(); rows = []
    for k in range(25):
        c = h0.lerp(h1, 0.10 + 0.85 * k / 24)
        org = Vector((c.x + out * 0.6, c.y, c.z))
        ok, hit, nrm, _ = trousers.ray_cast(org, (c - org).normalized())
        if not ok: continue
        side = nrm.cross(Vector((0, 0, 1))).normalized() * 0.0045
        p = hit + nrm * 0.0015
        rows.append((bm.verts.new(p - side), bm.verts.new(p + side)))
    for k in range(len(rows) - 1):
        bm.faces.new((rows[k][0], rows[k][1], rows[k + 1][1], rows[k + 1][0]))
    me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(n, me); bpy.context.collection.objects.link(ob)
    if mat: me.materials.append(mat)
    for pg in me.polygons: pg.use_smooth = True
    STRIPES.append(ob)

# belt and buckle: rebuilt after the trouser weights (see BELT below)

# delete the old pieces
for n in OLD_J + OLD_T:
    if n in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[n])

# weights: automatic, limited to the body bones, normalised
KEEP = {"pelvis", "spine", "spine2", "chest", "neck", "hip_l", "hip_r", "thigh_l", "thigh_r", "knee_l", "knee_r",
        "shin_l", "shin_r", "ankle_l", "ankle_r", "clav_l", "clav_r", "shoulder_l", "shoulder_r", "uarm_l", "uarm_r",
        "elbow_l", "elbow_r", "fore_l", "fore_r", "hand_l", "hand_r"}
for o in (jacket, trousers):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True); ARM.select_set(True); bpy.context.view_layer.objects.active = ARM
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    for g in list(o.vertex_groups):
        if g.name not in KEEP: o.vertex_groups.remove(g)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    if o is trousers:
        # softer hip blend: the heat solve left a sharp thigh/pelvis split, which showed as a corner when the thigh lifts
        bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.5, repeat=6)
        bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.vertex_group_limit_total(limit=4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    # a vertex the heat solve missed takes its nearest weighted neighbour's weights (it would collapse to the origin)
    from mathutils.kdtree import KDTree
    good = [v for v in o.data.vertices if v.groups]
    kd = KDTree(len(good))
    for i, v in enumerate(good): kd.insert(v.co, i)
    kd.balance()
    for v in o.data.vertices:
        if not v.groups:
            src_v = good[kd.find(v.co)[1]]
            for g in src_v.groups: o.vertex_groups[g.group].add([v.index], g.weight, "REPLACE")
    empty = sum(1 for v in o.data.vertices if not v.groups)
    print(o.name, "verts", len(o.data.vertices), "groups", len(o.vertex_groups), "unweighted", empty)

# belt and buckle (v24). v23 shrink-wrapped the old belt (a flattened ellipsoid, rigid on `spine`) to the nearest
# trouser point with a 4 mm offset. The shell started inside the new trousers, so it kept that side: all 194 vertices
# ended 4 mm UNDER the cloth, inner and outer faces collapsed onto one surface, and the buckle sat half in. And being
# rigid on `spine` while the cloth rides pelvis/hip/thigh, any hip move cut the two apart. Now the band is traced round
# the trouser waist by ray casts (outer face BELT_OUT proud, inner face BELT_IN proud, closed top and bottom), and every
# belt vertex takes the trousers' weights interpolated over the face under it, so it moves with the cloth. The buckle
# keeps its size and x, is centred on the band and seated on its front, and takes one weight set (the cloth under its centre) so it
# moves as a rigid plate with the belt.
from mathutils.interpolate import poly_3d_calc
from mathutils.kdtree import KDTree
BELT_OUT, BELT_IN = 0.005, 0.0015
BUCKLE = ["spine_7", "spine_8"]
_bk = [bpy.data.objects[n] for n in BUCKLE if n in bpy.data.objects]
_bkv = [o.matrix_world @ v.co for o in _bk for v in o.data.vertices]
BELT_H = 0.044
# the band hangs just under the jacket hem: v24 first centred it on the buckle (z 0.865-0.909), and the hem, which
# rides the spine while the belt rides the trousers, cut red flecks through its top half in the dance
BELT_TOP = min((jacket.matrix_world @ v.co).z for v in jacket.data.vertices) - 0.002
BELT_ZC = BELT_TOP - BELT_H / 2
_tm = trousers.data
_tinv = trousers.matrix_world.inverted()


def _cloth_weights(p):
    """trouser bone weights at world point p, interpolated over the closest face"""
    ok, loc, nrm, fi = trousers.closest_point_on_mesh(_tinv @ p)
    poly = _tm.polygons[fi]
    cos = [_tm.vertices[i].co for i in poly.vertices]
    bw = poly_3d_calc(cos, loc)
    acc = {}
    for i, b in zip(poly.vertices, bw):
        for g in _tm.vertices[i].groups:
            n = trousers.vertex_groups[g.group].name
            acc[n] = acc.get(n, 0.0) + b * g.weight
    top = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
    t = sum(w for _, w in top) or 1.0
    return {n: w / t for n, w in top}


def _skin(ob, weights_of):
    for v in ob.data.vertices:
        for n, w in weights_of(v).items():
            (ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)).add([v.index], w, "REPLACE")
    ob.parent = ARM
    ob.matrix_parent_inverse = ARM.matrix_world.inverted()
    for m in list(ob.modifiers):
        if m.type == "ARMATURE": ob.modifiers.remove(m)
    am = ob.modifiers.new("Armature", "ARMATURE"); am.object = ARM


if "spine_6" in bpy.data.objects:
    old = bpy.data.objects["spine_6"]; bmat = old.material_slots[0].material if old.material_slots else None
    bpy.data.objects.remove(old)
    NA = 96; zs = [BELT_ZC - BELT_H / 2, BELT_ZC + BELT_H / 2]
    bm = bmesh.new(); rings = {}
    for zi, z in enumerate(zs):
        for k in range(NA):
            t = math.tau * k / NA
            d = Vector((math.sin(t), math.cos(t), 0.0))
            org = Vector((AX.x, AX.y, z)) + d * 0.6
            ok, hit, nrm, _ = trousers.ray_cast(_tinv @ org, -d)
            hit = trousers.matrix_world @ hit
            nh = Vector((nrm.x, nrm.y, 0.0)).normalized() if Vector((nrm.x, nrm.y)).length > 0.2 else d
            rings[(zi, k, 1)] = bm.verts.new(hit + nh * BELT_OUT)
            rings[(zi, k, 0)] = bm.verts.new(hit + nh * BELT_IN)
    for k in range(NA):
        j = (k + 1) % NA
        lo, hi = 0, 1
        bm.faces.new((rings[(lo, k, 1)], rings[(lo, j, 1)], rings[(hi, j, 1)], rings[(hi, k, 1)]))   # outer
        bm.faces.new((rings[(hi, k, 0)], rings[(hi, j, 0)], rings[(lo, j, 0)], rings[(lo, k, 0)]))   # inner
        bm.faces.new((rings[(hi, k, 1)], rings[(hi, j, 1)], rings[(hi, j, 0)], rings[(hi, k, 0)]))   # top
        bm.faces.new((rings[(lo, k, 0)], rings[(lo, j, 0)], rings[(lo, j, 1)], rings[(lo, k, 1)]))   # bottom
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("spine_6"); bm.to_mesh(me); bm.free()
    belt = bpy.data.objects.new("spine_6", me); bpy.context.collection.objects.link(belt)
    if bmat: me.materials.append(bmat)
    for pg in me.polygons: pg.use_smooth = False
    me.uv_layers.new(name="UVMap")
    _skin(belt, lambda v: _cloth_weights(v.co))
    print("belt verts", len(me.vertices), "z %.3f-%.3f" % (zs[0], zs[1]))
    # buckle: one rigid plate on the band's front, in front of the cloth under its centre
    if _bkv:
        c = sum(_bkv, Vector()) / len(_bkv)
        ok, hit, nrm, _ = belt.ray_cast(Vector((c.x, -1.0, BELT_ZC)) - belt.location, Vector((0, 1, 0)))
        cw = _cloth_weights(Vector((c.x, hit.y if ok else c.y, BELT_ZC)))
        front = hit.y if ok else c.y
        # one shift for frame and plate, so the plate keeps its place in front of the frame
        _fr = bpy.data.objects.get("spine_7") or _bk[0]
        dy = (front - 0.0005) - max((_fr.matrix_world @ v.co).y for v in _fr.data.vertices)
        dz = BELT_ZC - c.z
        for o in _bk:
            o.matrix_world.translation += Vector((0.0, dy, dz))
            for g in list(o.vertex_groups): o.vertex_groups.remove(g)
            _skin(o, lambda v, cw=cw: cw)
            print(o.name, "buckle moved dy %.4f dz %.4f" % (dy, dz), "weights", {k: round(w, 2) for k, w in cw.items()})

for ob in STRIPES:
    # each strip vertex takes the nearest trouser vertex's weights (the data-transfer modifier left them empty)
    from mathutils.kdtree import KDTree
    kd = KDTree(len(trousers.data.vertices))
    for v in trousers.data.vertices: kd.insert(v.co, v.index)
    kd.balance()
    for v in ob.data.vertices:
        tv = trousers.data.vertices[kd.find(v.co)[1]]
        for g in tv.groups:
            gn = trousers.vertex_groups[g.group].name
            (ob.vertex_groups.get(gn) or ob.vertex_groups.new(name=gn)).add([v.index], g.weight, "REPLACE")
    ob.parent = ARM
    am = ob.modifiers.new("Armature", "ARMATURE"); am.object = ARM
    print(ob.name, "stripe verts", len(ob.data.vertices), "weighted", sum(1 for v in ob.data.vertices if v.groups))

bpy.ops.wm.save_as_mainfile(filepath=DST)
print("SUIT: wrote", DST)

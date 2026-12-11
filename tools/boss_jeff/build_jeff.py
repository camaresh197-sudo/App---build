# build_jeff.py: low-poly Jeff, the future boss (Wren v35, 2026-12-09).
# Jeff from the victory song: "I am Jeff and I'm so gay", "To make Jeff feel proud and gay".
# Proud, loud, fabulous: pink cowboy hat with a rainbow band, heart shades, pride cape, heart buckle.
# Flat-shaded, one colour per material, A-pose arms. Z up, metres. 6'6" (1.98 m) to the top of his hair (measured from the
# built mesh, Wren v37; the old "~2.1 m" here was wrong), 2.25 m to the top of the hat: a head taller than the hero.
# Rig (Wren v37): 24 bones (Root, hat, a 3-bone cape chain added), joint balls at elbows, wrists and knees, and
# 16 actions exported as glTF animations: idle, walk, dance, sing, wave, hat_tip, double_take, hit, knockout, and for
# the boss fight duet: point, blow_kiss, slap, slapped, wilt, woe, groin_hit.
#
# Run:  <python with bpy> tools/boss_jeff/build_jeff.py [--out DIR] [--render]
#   writes DIR/jeff_boss.blend, DIR/jeff_boss.glb and, with --render, DIR/jeff_{front,34,back}.png
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix, Quaternion

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
OUT = args[args.index("--out") + 1] if "--out" in args else "."
RENDER = "--render" in args
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

MATS = {}
def mat(name, hexcol, rough=0.6, metal=0.0, emit=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    c = tuple(int(hexcol[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    c = tuple(x ** 2.2 for x in c) + (1.0,)          # sRGB hex -> linear
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit > 0:
        b.inputs["Emission Color"].default_value = c
        b.inputs["Emission Strength"].default_value = emit
    MATS[name] = m
    return m

SKIN = mat("skin", "e8b48f")
TOP = mat("crop_top", "ff1f8e", 0.18, 0.75)   # hot pink sequin crop top (metallic sheen)
SHORTS = mat("hot_pants", "ffd24a", 0.2, 0.85)  # gold lame hot pants
BOOT = mat("boots", "ff3fa4", 0.12)            # pink patent knee-high platform boots
BOOT_TRIM = mat("boot_trim", "fdf6ff", 0.3)     # white platform soles and heels
LIPS = mat("lips", "ff2d8a", 0.15)
BLOND = mat("hair_blond", "f6ecc8", 0.45)      # platinum
TIPS = mat("hair_tips", "ff3fa4", 0.4)         # hot pink tips
BLUSH = mat("blush", "ff5c9a", 0.6)
LASH = mat("lash", "120812", 0.6)
HAT = mat("hat", "ff5fb4", 0.5)
GOLD = mat("gold", "ffcc33", 0.25, 1.0)
LENS = mat("lens", "ff2d8a", 0.1)
HAIR = mat("hair", "5a3a22", 0.8)
MOUTH = mat("mouth", "7a1030", 0.5)
TEETH = mat("teeth", "ffffff", 0.3)
PRIDE = [mat("pride_%d" % i, h, 0.55) for i, h in enumerate(["e40303", "ff8c00", "ffed00", "008026", "004dff", "750787"])]

def obj_from_bm(name, bm, m):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = False
    o = bpy.data.objects.new(name, me)
    scn.collection.objects.link(o)
    o.data.materials.append(m)
    return o

def frustum(name, m, z0, z1, r0, r1, sides=8, sy=1.0, x=0.0, y=0.0, cap=True, was=None):
    """tapered prism from z0 (radius r0) to z1 (radius r1), squashed in y by sy. was = the side count the radii were
    tuned for (Wren v38 added sides): the radii shrink so the new corners sit on the old prism's flat faces, so the
    rounder part fits inside the old one (the duet's touches and clip checks were solved against the old size; keeping
    only the faces in place let the extra corners clip Patrick in 10 of 11 paired moves)"""
    if was:
        k = math.cos(math.pi / was); r0 *= k; r1 *= k
    bm = bmesh.new()
    lo, hi = [], []
    for k in range(sides):
        a = 2 * math.pi * k / sides + math.pi / sides
        lo.append(bm.verts.new((x + math.cos(a) * r0, y + math.sin(a) * r0 * sy, z0)))
        hi.append(bm.verts.new((x + math.cos(a) * r1, y + math.sin(a) * r1 * sy, z1)))
    for k in range(sides):
        n = (k + 1) % sides
        bm.faces.new((lo[k], lo[n], hi[n], hi[k]))
    if cap:
        bm.faces.new(list(reversed(lo))); bm.faces.new(hi)
    return obj_from_bm(name, bm, m)

def limb(name, m, p0, p1, r0, r1, sides=10, was=6):
    """a frustum laid along p0 -> p1"""
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    o = frustum(name, m, 0.0, L, r0, r1, sides, was=was)
    o.matrix_world = Matrix.Translation(p0) @ (p1 - p0).to_track_quat("Z", "Y").to_matrix().to_4x4()
    return o

def loft(name, m, rings, sides=12, x=0.0, y=0.0):
    """a shaped tube (Wren v38, user: "Jeff's figure is terrible ... keeping it low poly"): rings = [(z, rx, ryf, ryb)],
    each an ellipse rx wide with ryf to the front (-Y) and ryb to the back, so a calf, a bicep or a pec bulges one way"""
    bm = bmesh.new()
    rs = []
    for z, rx, ryf, ryb in rings:
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides + math.pi / sides
            sa = math.sin(a)
            ring.append(bm.verts.new((x + math.cos(a) * rx, y + sa * (ryb if sa > 0 else ryf), z)))
        rs.append(ring)
    for lo, hi in zip(rs, rs[1:]):
        for k in range(sides):
            n = (k + 1) % sides
            bm.faces.new((lo[k], lo[n], hi[n], hi[k]))
    bm.faces.new(list(reversed(rs[0]))); bm.faces.new(rs[-1])
    return obj_from_bm(name, bm, m)

def ring_at(rings, z, i):
    """rings[...][i] interpolated at height z"""
    for a, b in zip(rings, rings[1:]):
        if a[0] <= z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0]); return a[i] + (b[i] - a[i]) * t
    return rings[0][i] if z < rings[0][0] else rings[-1][i]

def limb_loft(name, m, p0, p1, rings, sides=10):
    """a loft laid along p0 -> p1; ring z is a fraction of the length. Local -Y stays near world front."""
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    o = loft(name, m, [(t * L, rx, rf, rb) for t, rx, rf, rb in rings], sides)
    o.matrix_world = Matrix.Translation(p0) @ (p1 - p0).to_track_quat("Z", "Y").to_matrix().to_4x4()
    return o

def ico(name, m, loc, scale, subd=1):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subd, radius=1.0)
    o = obj_from_bm(name, bm, m)
    o.location = loc; o.scale = scale
    return o

def box(name, m, loc, size, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    o = obj_from_bm(name, bm, m)
    o.location = loc; o.scale = size; o.rotation_euler = rot
    return o

def lip(name, upper, cols=17, ring=10):
    """a sculpted lip (user: "Make his lips higher quality so you can see the expressions more"): a smooth tube along
    the mouth line, full in the middle and tapering to the corners; the top lip has a cupid's bow. More columns than
    the old icosphere so the smile, frown, bite and pucker shapes bend it smoothly."""
    W = 0.05                                          # half-width, corner to centre
    bm = bmesh.new()
    rings = []
    for c in range(cols):
        u = -1 + 2 * c / (cols - 1)
        x = u * W
        full = max(0.0, 1 - abs(u) ** 2.2) ** 0.45    # thickness profile: full centre, rounded (not needle) corners
        if upper:
            t = 0.0125 * full + 0.0026
            bow = -0.0028 * math.exp(-(u / 0.13) ** 2) + 0.0018 * math.exp(-((abs(u) - 0.3) / 0.13) ** 2)
            lo = 1.7195 + 0.0035 * u * u              # the parting line lifts a touch at the corners
            zc, rz = lo + (t + bow) / 2, (t + bow) / 2
        else:
            t = 0.0155 * full + 0.0026
            hi = 1.7125 + 0.0035 * u * u
            zc, rz = hi - t / 2, t / 2
        yc = face_y(x * 0.98, 1.716) + 0.0015         # seated on the face: about half the lip stands proud of it
        ry = 0.0085 * (0.35 + 0.65 * full)
        rings.append([bm.verts.new((x, yc - math.cos(2 * math.pi * k / ring) * ry, zc + math.sin(2 * math.pi * k / ring) * max(rz, 0.0008)))
                      for k in range(ring)])
    for c in range(cols - 1):
        for k in range(ring):
            n = (k + 1) % ring
            bm.faces.new((rings[c][k], rings[c][n], rings[c + 1][n], rings[c + 1][k]))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from_bm(name, bm, LIPS)
    for pg in o.data.polygons: pg.use_smooth = True   # smooth, glossy lips on the flat-shaded head
    return o

def heart(name, m, loc, size, depth, rot=(math.pi / 2, 0, 0), n=14):
    """flat low-poly heart, extruded; faces +z before rot"""
    bm = bmesh.new()
    pts = []
    for k in range(n):
        t = 2 * math.pi * k / n
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((x / 17.0 * size, y / 17.0 * size))
    f = bm.faces.new([bm.verts.new((x, y, 0)) for x, y in pts])
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0, depth), verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from_bm(name, bm, m)
    o.location = loc; o.rotation_euler = rot
    return o

# ---- body (Wren v38 rebuild; user: "Jeff's figure is terrible", then "His upper and lower body shape, his neck, his
# boots, his arms, his legs"). The old body was a stack of straight tubes with balls at the joints. Now each limb is ONE
# continuous shaped tube along its bones (path_loft), and the torso one tube from the crotch up through the trapezius
# into the neck, each ring an ellipse with its own inner/outer half-widths and front/back depths, so the calves, biceps,
# forearms, pecs, glutes and traps bulge the way muscles do. Clothes are tight shells over that skin. Rings come from a
# 7.5-8 head canon (Proko, lifedrawing.academy via a Haiku web search): shoulder span ~2 heads, hips 1.5, waist
# narrower than both, knee slimmer than the calf, calf widest half a head below the knee, chest depth ~0.6 of width.
def path_loft(name, m, pts, rings, sides=12, fwd=(0, -1, 0), sx=1, off=0.0, bend=0.03):
    """a closed tube along the polyline pts; rings = [(s, r_out, r_in, r_front, r_back)] with s the distance along
    the path; 'out' is the side away from the body's centre (+X for sx=1), 'front' is fwd. off grows every radius."""
    pts = [Vector(q) for q in pts]; fwd = Vector(fwd)
    segs = [(pts[i], pts[i + 1], (pts[i + 1] - pts[i]).length) for i in range(len(pts) - 1)]
    def where(u):
        for p0, p1, L in segs:
            if u <= L or (p0, p1, L) == segs[-1]:
                return p0 + (p1 - p0) * (u / L), (p1 - p0).normalized()
            u -= L
    bm = bmesh.new(); rs = []
    for s_, ro, ri, rf, rb in rings:
        c, _ = where(s_)
        t = (where(max(0.0, s_ - bend))[1] + where(s_ + bend)[1]).normalized()   # bend: how far round a corner rings turn
        f = (fwd - t * fwd.dot(t)).normalized()
        side = f.cross(t).normalized()
        if side.x * sx < 0: side = -side
        ring = []
        for k in range(sides):
            ang = 2 * math.pi * k / sides + math.pi / sides
            ca, sa = math.cos(ang), math.sin(ang)
            ring.append(bm.verts.new(c + side * ca * ((ro if ca > 0 else ri) + off) + f * sa * ((rf if sa > 0 else rb) + off)))
        rs.append(ring)
    for lo, hi in zip(rs, rs[1:]):
        for k in range(sides):
            n = (k + 1) % sides
            bm.faces.new((lo[k], lo[n], hi[n], hi[k]))
    bm.faces.new(list(reversed(rs[0]))); bm.faces.new(rs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # recalc can still pick inward on a thin bent tube (the collarbones came out inside out, Wren v38): check the
    # signed volume and reverse the whole tube if it faces in
    if sum(f.calc_center_median().dot(f.normal) * f.calc_area() for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return obj_from_bm(name, bm, m)

def vloft(name, m, rings, sides, x=0.0, sx=1, off=0.0, z0=-9.0, z1=9.0):
    """a vertical path_loft from rings by height [(z, r_out, r_in, r_front, r_back)], cut to z0..z1"""
    rr = [r for r in rings if z0 < r[0] < z1]
    zs = sorted({max(z0, rings[0][0]), min(z1, rings[-1][0])} | {r[0] for r in rr})
    rr = [(z,) + tuple(ring_at(rings, z, i) for i in range(1, 5)) for z in zs]
    top = zs[-1]
    return path_loft(name, m, [(x, 0, top), (x, 0, zs[0])], [(top - z, ro, ri, rf, rb) for z, ro, ri, rf, rb in reversed(rr)],
                     sides, sx=sx, off=off)

def front_y(rings, z, sides, off=0.0):
    """y of a vloft's flat front face (at x = 0 / the loft's centre line)"""
    return -(ring_at(rings, z, 3) + off) * math.cos(math.pi / sides)

# legs, hip to ankle: (z, outer, inner, front, back). The inner thigh fills toward the crotch, the quad leads at the
# front, the knee is slim, the calf bulges back and inward, the ankle is slim.
LEG = [(0.16, 0.034, 0.034, 0.04, 0.042), (0.21, 0.039, 0.04, 0.042, 0.046), (0.28, 0.049, 0.051, 0.045, 0.058),
       (0.36, 0.056, 0.061, 0.048, 0.07), (0.42, 0.058, 0.061, 0.05, 0.072), (0.48, 0.054, 0.053, 0.05, 0.06),
       (0.53, 0.05, 0.05, 0.055, 0.05), (0.59, 0.056, 0.055, 0.061, 0.054), (0.66, 0.066, 0.064, 0.072, 0.063),
       (0.74, 0.079, 0.077, 0.084, 0.075), (0.82, 0.086, 0.086, 0.089, 0.083), (0.9, 0.089, 0.094, 0.09, 0.09),
       (0.97, 0.089, 0.097, 0.09, 0.094)]
BOOT_OFF = 0.007
for s, sx in (("L", 1), ("R", -1)):
    x = 0.12 * sx
    vloft("leg_" + s, SKIN, LEG, 12, x=x, sx=sx, z0=0.5)
    vloft("boot_" + s, BOOT, LEG, 16, x=x, sx=sx, off=BOOT_OFF, z1=0.565)            # knee-high, skin-tight shaft
    vloft("boot_cuff_" + s, BOOT_TRIM, LEG, 16, x=x, sx=sx, off=BOOT_OFF + 0.005, z0=0.545, z1=0.572)
    # the foot: heel over the stiletto, down the arch to the ball on the platform, a rounded toe (fwd = up: the top)
    path_loft("boot_toe_" + s, BOOT, [(x, 0.045, 0.17), (x, -0.105, 0.072), (x, -0.185, 0.058)],
              [(0.0, 0.036, 0.036, 0.03, 0.03), (0.04, 0.043, 0.043, 0.045, 0.034), (0.11, 0.046, 0.046, 0.038, 0.024),
               (0.18, 0.047, 0.047, 0.03, 0.02), (0.215, 0.043, 0.043, 0.026, 0.018), (0.24, 0.033, 0.033, 0.02, 0.015),
               (0.257, 0.02, 0.02, 0.013, 0.01), (0.264, 0.008, 0.008, 0.006, 0.005)],
              14, fwd=(0, 0, 1), sx=sx)
    # the platform: a rounded sole under the ball and toe, its front edge rounded up (was a box)
    path_loft("boot_platform_" + s, BOOT_TRIM, [(x, -0.07, 0.028), (x, -0.2, 0.03)],
              [(0.0, 0.03, 0.03, 0.02, 0.02), (0.012, 0.044, 0.044, 0.027, 0.027), (0.06, 0.05, 0.05, 0.028, 0.028),
               (0.1, 0.048, 0.048, 0.028, 0.028), (0.118, 0.038, 0.038, 0.026, 0.024), (0.13, 0.016, 0.016, 0.014, 0.012)],
              12, fwd=(0, 0, 1), sx=sx)
    frustum("boot_stiletto_" + s, BOOT_TRIM, 0.0, 0.15, 0.011, 0.026, 10, x=x, y=0.05)  # tall heel
    heart("boot_heart_" + s, BOOT_TRIM, (x, front_y(LEG, 0.36, 12, BOOT_OFF) - 0.004, 0.36), 0.045, 0.006)

# torso, crotch to the base of the skull: (z, half-width, half-width, front, back). Glutes and hips, a waist narrower
# than both, the ribcage widening into pecs (front) and lats (sides), the trapezius sloping up into a solid neck (raised
# v38, user: "Gap" between the neck and the deltoids, where the slope dipped). The
# top narrows inside the deltoids (a wider top poked out at the armpit as a corner).
TORSO = [(0.86, 0.15, 0.15, 0.08, 0.09), (0.92, 0.19, 0.19, 0.104, 0.13), (0.99, 0.188, 0.188, 0.104, 0.118),
         (1.05, 0.174, 0.174, 0.104, 0.104), (1.12, 0.18, 0.18, 0.11, 0.104), (1.2, 0.203, 0.203, 0.124, 0.113),
         (1.28, 0.224, 0.224, 0.143, 0.12), (1.36, 0.236, 0.236, 0.152, 0.125), (1.43, 0.232, 0.232, 0.143, 0.13),
         (1.48, 0.21, 0.21, 0.128, 0.128), (1.52, 0.19, 0.19, 0.106, 0.116), (1.56, 0.148, 0.148, 0.086, 0.1),
         (1.595, 0.1, 0.1, 0.074, 0.085), (1.63, 0.066, 0.066, 0.06, 0.068), (1.7, 0.06, 0.06, 0.054, 0.062)]   # neck ~0.6 of the head's width
vloft("torso", SKIN, TORSO, 16)
# collarbones (user: "The shoulders don't look right. I think you need a collar bone to connect them"): a ridge from
# the pit of the neck out and up over the top of the chest to the shoulder point, where the deltoid rounds over
def torso_front(x, z, out=0.0):
    rx, rf = ring_at(TORSO, z, 1), ring_at(TORSO, z, 3)
    return -(rf * math.sqrt(max(0.0, 1 - (x / rx) ** 2)) + out) * math.cos(math.pi / 16)
for s, sx in (("L", 1), ("R", -1)):
    cl = [(0.02, 1.5), (0.06, 1.512), (0.1, 1.522), (0.14, 1.527), (0.18, 1.53)]
    pts = [(x * sx, torso_front(x, z, 0.002), z) for x, z in cl] + [(0.2 * sx, -0.056, 1.526)]   # the tip tucks into the deltoid
    path_loft("clavicle_" + s, SKIN, pts, [(0.0, 0.006, 0.006, 0.007, 0.006), (0.05, 0.009, 0.009, 0.01, 0.008),
              (0.13, 0.01, 0.01, 0.011, 0.009), (0.2, 0.012, 0.012, 0.012, 0.01), (0.235, 0.01, 0.01, 0.01, 0.01)],
              6, fwd=(0, -0.5, 1), sx=sx)

# ---- gold hot pants, slim belt with heart buckle ----
# skin-tight (Wren v38; user: "his pants should be super tight but only show a very very small bulge"): shells 4 mm
# over the hips and the tops of the thighs, and a tiny smooth bulge at the front
SH_Z0, SH_Z1, SH_OFF = 0.88, 1.0, 0.004
vloft("shorts", SHORTS, TORSO, 16, off=SH_OFF, z0=SH_Z0, z1=SH_Z1)
for s_, sx in (("L", 1), ("R", -1)):
    vloft("shorts_leg_" + s_, SHORTS, LEG, 12, x=0.12 * sx, sx=sx, off=SH_OFF, z0=0.865, z1=0.95)   # hem 4 mm over the thigh
_bz = 0.918
_by = front_y(TORSO, _bz, 16, SH_OFF)
for pg in ico("shorts_bulge", SHORTS, (0, _by + 0.0075, _bz), (0.026, 0.0115, 0.024), 2).data.polygons:
    pg.use_smooth = True                                 # stands 4 mm proud of the front
vloft("belt", PRIDE[5], TORSO, 16, off=0.009, z0=0.985, z1=1.012)
heart("buckle", GOLD, (0, front_y(TORSO, 0.997, 16, 0.009) - 0.004, 0.997), 0.05, 0.012)

# ---- bare midriff with abs, sequin tube top, gold heart ----
# abs (Wren v38; user: "His abs look stupid and like Legos", on six boxes; round pads then read as six bubbles): no
# bumps, drawn lines instead, the cartoon way: a groove down the middle and two shallow V lines across, in a shade a
# little darker than the skin, flush with the torso's flat front face
ABS_LINE = mat("abs_line", "d6a07e", 0.7)
def mid_y(z): return front_y(TORSO, z, 16)
def ab_line(name, p0, p1, w=0.0055):
    """a thin flat strip from p0 to p1 (x, z) on the midriff's front, standing 0.6 mm proud"""
    (x0, z0), (x1, z1) = p0, p1
    c = Vector(((x0 + x1) / 2, 0, (z0 + z1) / 2)); L = math.hypot(x1 - x0, z1 - z0)
    o = box(name, ABS_LINE, (c.x, mid_y(c.z) - 0.0006, c.z), (L, 0.0016, w), (0, -math.atan2(z1 - z0, x1 - x0), 0))
    return o
ab_line("ab_mid", (0, 1.035), (0, 1.15))
for i, z in enumerate((1.062, 1.108)):
    for c in (-1, 1):
        ab_line("ab_%d_%d" % (i, c), (0.006 * c, z - 0.002), (0.046 * c, z + 0.001))
ico("navel", LASH, (0, mid_y(1.02) + 0.002, 1.02), (0.006, 0.004, 0.008), 1)
vloft("torso_top", TOP, TORSO, 16, off=0.005, z0=1.19, z1=1.465)             # skin-tight over the pecs
heart("chest_heart", GOLD, (0, front_y(TORSO, 1.34, 16, 0.005) - 0.008, 1.34), 0.075, 0.01, rot=(math.pi / 2 - 0.1, 0, 0))

# ---- arms, A-pose (about 35 degrees down), hands ----
# one tube from inside the chest out through a round deltoid cap, the bicep forward, a slim elbow, the forearm
# swelling just below it on the outside, flattening to a slim wrist: (s along the arm, outer, inner, front, back)
# Where the tube runs sideways into the chest its 'out' side is the TOP, so it stays low there (the trap slope shows)
# and rounds over into the deltoid cap; a flat-topped start read as a shoulder pad.
ARM = [(0.0, 0.05, 0.055, 0.06, 0.06), (0.05, 0.06, 0.064, 0.072, 0.07), (0.1, 0.064, 0.07, 0.078, 0.076),
       (0.15, 0.076, 0.068, 0.078, 0.076), (0.2, 0.072, 0.062, 0.072, 0.07), (0.26, 0.062, 0.059, 0.07, 0.064),
       (0.33, 0.059, 0.058, 0.072, 0.063), (0.395, 0.054, 0.053, 0.06, 0.059), (0.445, 0.05, 0.05, 0.05, 0.055),
       (0.49, 0.057, 0.054, 0.054, 0.054), (0.55, 0.059, 0.053, 0.052, 0.05), (0.63, 0.05, 0.045, 0.043, 0.043),
       (0.71, 0.04, 0.038, 0.033, 0.033), (0.749, 0.036, 0.035, 0.028, 0.028), (0.775, 0.034, 0.034, 0.027, 0.027)]
for s, sx in (("L", 1), ("R", -1)):
    sh = (0.27 * sx, 0.0, 1.5)
    el = (0.47 * sx, 0.0, 1.22)
    wr = (0.64 * sx, -0.03, 0.97)
    # bend 0.09: the rings turn gradually through the shoulder (a 54 deg corner); at 0.03 they crossed there, pinching
    # a dark fold and a stepped block on top of the shoulder (seen in the presentation renders, Wren v38)
    path_loft("arm_" + s, SKIN, [(0.16 * sx, 0, 1.49), sh, el, wr, (0.7 * sx, -0.04, 0.85)], ARM, 12, sx=sx, bend=0.09)
    ico("hand_" + s, SKIN, (0.68 * sx, -0.035, 0.91), (0.041, 0.028, 0.055), 2)   # the palm; fingers below
    frustum("wristband_" + s, PRIDE[4 if sx > 0 else 1], 0.0, 0.04, 0.046, 0.046, 10).matrix_world = \
        Matrix.Translation(Vector(wr) - (Vector(wr) - Vector(el)).normalized() * 0.06) @ (Vector(wr) - Vector(el)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    # fingers (user, Wren v38: "Make Jeff more detailed"): four relaxed fingers and a thumb, each a tapered tube in two
    # segments with a slight curl toward the palm; weighted to the hand bone. The palm is flat in y (faces back).
    d = (Vector((0.7 * sx, -0.04, 0.85)) - Vector(wr)).normalized()            # along the hand bone
    w = d.cross(Vector((0, 1, 0))).normalized()                                 # across the palm, in the hand's plane
    curl = Vector((0, 0.6, 0))                                                  # bend toward the palm (+y)
    pc = Vector((0.68 * sx, -0.035, 0.91)) + d * 0.03                          # tips end about where the old hand blob did
    for i, ln in enumerate((0.032, 0.038, 0.036, 0.029)):
        b0 = pc + w * (i - 1.5) * 0.0155
        b1 = b0 + d * ln * 0.55
        b2 = b1 + (d + curl).normalized() * ln * 0.5
        limb("hand_f%d_a_%s" % (i, s), SKIN, b0, b1, 0.0095, 0.0085, 6)
        limb("hand_f%d_b_%s" % (i, s), SKIN, b1, b2, 0.0085, 0.006, 6)
    t0 = Vector((0.68 * sx - 0.02 * sx, -0.042, 0.91))                       # the thumb: front, inner edge of the palm
    t1 = t0 + (d * 0.7 + Vector((-0.45 * sx, -0.25, 0))).normalized() * 0.026
    t2 = t1 + (d + Vector((-0.2 * sx, -0.2, 0))).normalized() * 0.025
    limb("hand_th_a_" + s, SKIN, t0, t1, 0.011, 0.0095, 6)
    limb("hand_th_b_" + s, SKIN, t1, t2, 0.0095, 0.0065, 6)

_pre_head = set(scn.objects)                     # everything made from here to the hair is scaled as the head (HEAD_K)
# ---- head: face, grin, goatee, sideburns, heart shades ----
HEAD = ico("head", SKIN, (0, 0, 1.8), (0.13, 0.135, 0.16), 3)   # 1280 facets (Wren v38; was 320. User: "add more surfaces to the head. Everything floats")
# a jaw (Wren v38, user: "Jeff's figure is terrible"): below the cheekbones the egg narrows to a jawline and chin, and
# the back of the skull tucks in to the neck; a touch wider at the cheekbones. Face parts are cast on afterwards.
for v in HEAD.data.vertices:
    lz = v.co.z
    t = min(1.0, max(0.0, (-0.2 - lz) / 0.8))
    v.co.x *= (1 - 0.26 * t) * (1 + 0.035 * max(0.0, 1 - abs(lz + 0.1) / 0.25))
    if v.co.y > 0: v.co.y *= 1 - 0.14 * t
def face_y(x, z):
    """y of the faceted head's front surface at (x, z): parts sit on this, not on the ideal ellipsoid"""
    inv = HEAD.matrix_world.inverted()
    ok, loc, _, _ = HEAD.ray_cast(inv @ Vector((x, -0.5, z)), (inv.to_3x3() @ Vector((0, 1, 0))).normalized())
    assert ok, "face ray missed at %.3f %.3f" % (x, z)
    return (HEAD.matrix_world @ loc).y
# blush: a disc on each cheek, sunk just under the skin; the "blush" shape pushes it out (cast onto the faceted head
# so it sits on the real low-poly surface, not the ideal ellipsoid)
BLUSH_N = {}
bpy.context.view_layer.update()
for s_, sx in (("L", 1), ("R", -1)):
    hit, loc, nrm, _, _, _ = scn.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector((0.088 * sx, -0.5, 1.738)), Vector((0, 1, 0)))
    assert hit, "blush ray missed the head"
    o = ico("cheek_" + s_, BLUSH, loc + nrm * 0.0015, (0.03, 0.004, 0.018), 1)
    o.rotation_euler = (0, 0, math.atan2(nrm.x, -nrm.y))
    BLUSH_N["cheek_" + s_] = nrm.copy()
FACE_Y0 = face_y(0.0, 1.716)              # the face at the middle of the mouth (measured, ~2.5 cm behind the old guess)
mouth_in = ico("mouth", MOUTH, (0, FACE_Y0 + 0.004, 1.716), (0.044, 0.011, 0.0075), 2)   # rounded, set back: the inside of the mouth
for pg in mouth_in.data.polygons: pg.use_smooth = True
lip("lip_top", True)
lip("lip_bottom", False)
box("teeth", TEETH, (0, FACE_Y0 + 0.003, 1.7215), (0.042, 0.011, 0.007), (0.25, 0, 0))   # behind the lips' front, seen in the parting
ico("goatee", HAIR, (0, face_y(0.0, 1.668) - 0.006, 1.668), (0.033, 0.022, 0.038), 1)   # on the chin, not in front of it
# a nose: the shades' bridge rests on it (they hovered over a flat face)
bm = bmesh.new()
ny = face_y(0.0, 1.835)
v_top = bm.verts.new((0, ny - 0.002, 1.838))
v_tip = bm.verts.new((0, ny - 0.034, 1.768))
v_bl = bm.verts.new((0.017, face_y(0.017, 1.757) + 0.002, 1.757))
v_br = bm.verts.new((-0.017, face_y(-0.017, 1.757) + 0.002, 1.757))
v_sl = bm.verts.new((0.011, face_y(0.011, 1.8) + 0.002, 1.8))
v_sr = bm.verts.new((-0.011, face_y(-0.011, 1.8) + 0.002, 1.8))
v_under = bm.verts.new((0, face_y(0.0, 1.752) - 0.006, 1.752))
for f in ((v_top, v_sl, v_tip), (v_top, v_tip, v_sr), (v_sl, v_bl, v_tip), (v_sr, v_tip, v_br),
          (v_bl, v_under, v_tip), (v_br, v_tip, v_under)):
    bm.faces.new(f)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
obj_from_bm("nose", bm, SKIN)
for s, sx in (("L", 1), ("R", -1)):
    box("sideburn_" + s, BLOND, (0.122 * sx, -0.01, 1.8), (0.018, 0.04, 0.06))
    heart("shade_" + s, LENS, (0.055 * sx, -0.128, 1.83), 0.05, 0.012)
    ico("ear_" + s, SKIN, (0.132 * sx, 0.0, 1.79), (0.02, 0.03, 0.04), 1)
box("shade_bridge", GOLD, (0, -0.13, 1.84), (0.02, 0.006, 0.006))
for s, sx in (("L", 1), ("R", -1)):
    for k in range(4):                                       # long lashes fanned over the heart shades
        bx = 0.055 * sx + (k - 1.5) * 0.017 * sx
        limb("lash_%s%d" % (s, k), LASH, (bx, -0.124, 1.86), (bx + (k - 1.5) * 0.009 * sx, -0.136, 1.879), 0.004, 0.002, 4)
    ico("eye_" + s, TEETH, (0.055 * sx, -0.114, 1.834), (0.02, 0.012, 0.016), 1)      # inside the lens until he peeks
    ico("pupil_" + s, LASH, (0.052 * sx, -0.125, 1.832), (0.009, 0.004, 0.009), 1)
    # dark, thick: they carry the mood. On the brow ridge (Wren v38; user: "Eyebrow look like they are floating in the
    # hair": they stood 2.5 cm off the forehead, up in the quiff)
    limb("brow_" + s, LASH, (0.02 * sx, face_y(0.02, 1.888) - 0.004, 1.888), (0.094 * sx, face_y(0.094, 1.896) - 0.003, 1.896), 0.008, 0.0055, 4)
    hoop = Vector((0.138 * sx, -0.005, 1.72))                # gold hoop earrings
    pts = [hoop + Vector((0, math.sin(2 * math.pi * k / 8) * 0.032, -math.cos(2 * math.pi * k / 8) * 0.032 + 0.032)) for k in range(8)]
    for k in range(8):
        limb("hoop_%s%d" % (s, k), GOLD, pts[k], pts[(k + 1) % 8], 0.005, 0.005, 4)
for s, sx in (("L", 1), ("R", -1)):
    limb("shade_arm_" + s, GOLD, (0.1 * sx, -0.125, 1.84), (0.128 * sx, 0.04, 1.82), 0.005, 0.005, 4)

# ---- pink cowboy hat with a rainbow band ----
hat_z = 1.885                             # Wren v38 (user: "Bring down the hat. The hair pushed it up and makes it float"): on the skull at the brow line, was 1.92
brim = frustum("hat_brim", HAT, hat_z, hat_z + 0.02, 0.27, 0.26, 12, sy=0.85)
hc = Vector((0, 0, hat_z))                # tip it back a touch about the hat's own centre, not the world origin: proud
brim.matrix_world = Matrix.Translation(hc) @ Matrix.Rotation(0.12, 4, "X") @ Matrix.Translation(-hc)
frustum("hat_crown", HAT, hat_z + 0.02, hat_z + 0.17, 0.13, 0.105, 10, sy=0.9)
for i, pm in enumerate(PRIDE):
    frustum("hat_band_%d" % i, pm, hat_z + 0.02 + i * 0.008, hat_z + 0.028 + i * 0.008, 0.133 - i * 0.0015, 0.133 - i * 0.0015, 10, sy=0.9)

ico("hat_plume", HAT, (0.115, 0.04, hat_z + 0.2), (0.025, 0.02, 0.13), 1).rotation_euler = (0.3, -0.5, 0)   # big pink feather off the band
for k in range(5):
    ico("hat_gem_%d" % k, TEETH, (math.sin(-0.8 + k * 0.4) * 0.135, -math.cos(-0.8 + k * 0.4) * 0.122, hat_z + 0.06), (0.009, 0.009, 0.009), 1)

# ---- hair: platinum swoop with hot pink tips, out from under the brim ----
def clump(name, pts, r0, tip_from=2):
    """a tapered lock along a polyline; the last segments are the pink tips"""
    n = len(pts) - 1
    for k in range(n):
        ra = r0 * (1.0 - k / n); rb = r0 * max(0.12, 1.0 - (k + 1) / n)
        limb("%s_%d" % (name, k), TIPS if k >= tip_from else BLOND, pts[k], pts[k + 1], ra, rb, 5)
# back shell: the half of a dome behind the ears, under the hat
bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < -0.15 or v.co.z < -0.55], context="VERTS")
shell = obj_from_bm("hair_back", bm, BLOND); shell.location = (0, 0.012, 1.81); shell.scale = (0.142, 0.15, 0.15)
# the pompadour, rising off the forehead and rolling forward, pink at the roll; the hat is tipped back to show it
HAT_TIP = -0.12                    # radians about X at the back of the head: front of the brim up (was -0.35: it floated)
hat_pivot = Vector((0, 0.1, 1.895))
bpy.context.view_layer.update()   # else the plume and gems still hold a stale identity matrix_world and collapse to unit spheres at the origin
for o in [o for o in scn.objects if o.name.startswith("hat_")]:
    o.matrix_world = Matrix.Translation(hat_pivot) @ Matrix.Rotation(HAT_TIP, 4, "X") @ Matrix.Translation(-hat_pivot) @ o.matrix_world
# One solid swept mass, not separate strands (user, on the strand version: "What is that. It looks bad": seven thin
# locks read as a row of pegs). A side profile of the roll is swept across the forehead; toward the temples it
# shrinks, drops and tucks back into the head, and the front of the roll is pink.
# Wren v38 (user: "Hair isn't that strong"): 1.5-3 cm over the skull, a small roll over the forehead under the brim
# (it stood 7 cm proud and held the hat up off his head)
PROFILE = [(0.05, 1.972), (-0.02, 1.976), (-0.06, 1.963), (-0.095, 1.945), (-0.122, 1.93),   # over the top, from the crown
           (-0.14, 1.922), (-0.142, 1.912), (-0.133, 1.905),                                  # the roll, under the brim
           (-0.12, 1.904), (-0.108, 1.908), (-0.095, 1.916),                                  # underside, above the brows
           (-0.07, 1.932), (-0.03, 1.95), (0.03, 1.954)]                                      # on the scalp (hidden)
PINK_EDGES = {5, 6}                # pink only at the tips of the roll; the rest is platinum
def pompadour(cols=11, half=0.115):
    bm = bmesh.new()
    rings = []
    for c in range(cols):
        u = -1 + 2 * c / (cols - 1)
        k = max(0.3, (1 - u * u) ** 0.5)                             # profile size: full at the middle, small at the temples
        ay, az = -0.06, 1.91                                         # shrink toward a point inside the head
        sweep = 0.014 * (1 - u * u)                                  # the roll leans a touch to his left
        ring = []
        for py, pz in PROFILE:
            y = ay + (py - ay) * k + 0.045 * u * u                   # sides tuck back round the head
            z = az + (pz - az) * k - 0.006 * u * u
            ring.append(bm.verts.new((u * half + sweep * max(0.0, (ay - py) / 0.155), y, z)))
        rings.append(ring)
    n = len(PROFILE)
    pink = []
    for c in range(cols - 1):
        for e in range(n):
            f = bm.faces.new((rings[c][e], rings[c][(e + 1) % n], rings[c + 1][(e + 1) % n], rings[c + 1][e]))
            if e in PINK_EDGES: pink.append(f)
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in pink: f.material_index = 1
    o = obj_from_bm("hair_pompadour", bm, BLOND)
    o.data.materials.append(TIPS)
    return o
pompadour()
# the hem: one solid flared band round the back of the head, flicking out at a jagged pink edge (it replaced five
# separate pink-tipped sticks that floated off the head, the same fault as the strand quiff)
def hem(cols=17):
    bm = bmesh.new()
    rows = []
    for c in range(cols):
        a = math.radians(-92 + 184 * c / (cols - 1))           # round the back (+Y), stopping behind the ears
        jag = 0.012 if c % 2 else 0.0                           # alternate flicks are longer
        ring = []
        for r, z in ((0.125, 1.81), (0.142, 1.765), (0.165 + jag * 0.6, 1.732 - jag), (0.182 + jag, 1.722 - jag * 1.4)):
            ring.append(bm.verts.new((math.sin(a) * r, 0.012 + math.cos(a) * r * 1.05, z)))
        rows.append(ring)
    for c in range(cols - 1):
        for k in range(3):
            f = bm.faces.new((rows[c][k], rows[c + 1][k], rows[c + 1][k + 1], rows[c][k + 1]))
            if k == 2: f.material_index = 1                      # the flicked-out ends are pink
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from_bm("hair_hem", bm, BLOND)
    o.data.materials.append(TIPS)
    o.modifiers.new("thick", "SOLIDIFY").thickness = 0.012
hem()

# ---- head size (Wren v38; user: "Fix the head proportions"): the head was a third of a metre tall, ~6 heads to his
# 1.98 m; a heroic figure is 8-9 heads (Haiku web research: Wikipedia "Body proportion", makingcomics). Everything
# built above for the head (face, hair, shades, hat) is scaled about the chin by HEAD_K, and every head point the
# rest of the build names is mapped with hs(), so the drool, the mouth shapes, the hat bone and the solved reaches follow.
HEAD_K = 1.0                     # user, on 0.86: "Head too small. You won't be able to see the lips moving in the boss battle"
HEAD_PIV = Vector((0, 0, 1.655))
def hs(v): return HEAD_PIV + (Vector(v) - HEAD_PIV) * HEAD_K
bpy.context.view_layer.update()
for o in [o for o in scn.objects if o.type == "MESH" and o not in _pre_head]:
    o.matrix_world = Matrix.Translation(HEAD_PIV) @ Matrix.Scale(HEAD_K, 4) @ Matrix.Translation(-HEAD_PIV) @ o.matrix_world
hat_pivot = hs(hat_pivot)
bpy.context.view_layer.update()

# ---- pride cape: six vertical stripes hanging from the shoulders down the back ----
def cape():
    cols, rows = 12, 5
    a0, a1 = math.radians(-72), math.radians(72)    # arc behind him (+Y); v38: was 80, its front edges poked out past the deltoids
    for i, pm in enumerate(PRIDE):
        bm = bmesh.new()
        grid = []
        for r in range(rows + 1):
            v = r / rows
            z = 1.52 - v * 1.05
            rad = 0.26 + v * 0.22                      # flares out toward the hem
            row = []
            for c in range(3):
                u = (i * 2 + c) / cols
                a = a0 + (a1 - a0) * u
                wave = 0.022 * math.sin(u * math.pi * 6 + 0.7) * v ** 1.3    # soft folds, none at the shoulders (v38: was linear in v)
                row.append(bm.verts.new((math.sin(a) * (rad + wave), 0.05 + math.cos(a) * (rad + wave) * 0.8, z)))
            grid.append(row)
        for r in range(rows):
            for c in range(2):
                bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
        o = obj_from_bm("cape_%d" % i, bm, pm)
        sol = o.modifiers.new("thick", "SOLIDIFY"); sol.thickness = 0.012
cape()
ico("cape_clasp_L", GOLD, (0.17, -0.088, 1.49), (0.025, 0.012, 0.025), 1)   # v38: on the reshaped chest's slope
ico("cape_clasp_R", GOLD, (-0.17, -0.088, 1.49), (0.025, 0.012, 0.025), 1)

# ---- drool and a load in his pants (Wren v37; user: '"I suck on dick all day" make Jeff start drooling', '"Jeff shit his
# pants today" have Jeff actually shit'). Hidden at rest: each part collapses onto a point (HIDE_AT) where it vanishes,
# and its shape key ("drool", "stain") grows it back out. The drool runs from his left mouth corner past the goatee to a
# drop in front of his chest. The stain is a brown seat (the cape hides it until he turns or it blows up), a patch under
# the shorts the low game camera sees, and drips that run down the inside of his thighs from the hem as the key grows.
DROOL_M = mat("drool", "d8f4ff", 0.04)
POO = mat("poo", "4a2608", 0.85)              # dark and matte: a lighter, shinier brown read as olive on the gold shorts under the stage light
HIDE_AT = {}                                   # part name -> function(rest point) -> collapsed point
DX0, DZ0 = 0.042 * HEAD_K, hs((0, 0, 1.703)).z
DY0 = face_y(DX0, DZ0) - 0.003
DROOL_PTS = [Vector((DX0, DY0, DZ0)), Vector((DX0 + 0.004, DY0 - 0.024, hs((0, 0, 1.672)).z)), Vector((DX0 + 0.006, -0.172, 1.6)),
             Vector((DX0 + 0.007, -0.182, 1.53))]
for k in range(3):
    limb("drool_%d" % k, DROOL_M, DROOL_PTS[k], DROOL_PTS[k + 1], 0.0065 - 0.0012 * k, 0.0055 - 0.0012 * k, 5)
    HIDE_AT["drool_%d" % k] = lambda p: Vector((DX0 * 0.7, DY0 + 0.012, DZ0))
ico("drool_drop", DROOL_M, DROOL_PTS[3] + Vector((0, 0, -0.012)), (0.011, 0.011, 0.016), 1)
HIDE_AT["drool_drop"] = lambda p: Vector((DX0 * 0.7, DY0 + 0.012, DZ0))
def shorts_xy(a, z, out=0.0):
    """a point on the shorts' back half at angle a (radians from +X round the back), height z"""
    k = math.cos(math.pi / 16)
    return (math.cos(a) * (ring_at(TORSO, z, 1) + SH_OFF + out) * k, math.sin(a) * (ring_at(TORSO, z, 4) + SH_OFF + out) * k)
def seat_sag(a, z):
    """the load: how far the seat of the shorts sags back and down at frustum angle a (radians), height z"""
    k = max(0.0, math.sin(a)) ** 2 * max(0.0, min(1.0, (1.0 - z) / 0.1))
    return Vector((0, 0.03 * k, -0.012 * k))
bm = bmesh.new()                               # the seat: a curved patch over the back of the shorts
grid = []
for i in range(7):
    z = SH_Z0 + 0.002 + 0.085 * i / 6
    row = []
    for j in range(9):
        a = math.radians(32 + 116 * j / 8)
        row.append(bm.verts.new(shorts_xy(a, z, 0.004) + (z,)))
    grid.append(row)
for i in range(6):
    for j in range(8):
        bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
obj_from_bm("stain_seat", bm, POO)
HIDE_AT["stain_seat"] = lambda p: Vector((0, 0.11, 0.93))
bm = bmesh.new()                               # under the shorts, back half: the low camera sees it between his legs
ring = [bm.verts.new((math.cos(math.radians(a)) * 0.18, 0.01 + math.sin(math.radians(a)) * 0.11, SH_Z0 - 0.003)) for a in range(0, 181, 20)]
bm.faces.new(list(reversed(ring)))
obj_from_bm("stain_under", bm, POO)
HIDE_AT["stain_under"] = lambda p: Vector((0, 0.05, SH_Z0 - 0.002))
def leg_pt(sx, a, z, out):
    """a point on the thigh's surface at angle a (cos a > 0 toward +X), height z, out metres proud"""
    ca, sa = math.cos(a), math.sin(a)
    rx = ring_at(LEG, z, 1 if ca * sx > 0 else 2) + out
    ry = ring_at(LEG, z, 4 if sa > 0 else 3) + out
    k = math.cos(math.pi / 12)
    return Vector((0.12 * sx + ca * rx * k, sa * ry * k, z))
for s, sx in (("L", 1), ("R", -1)):
    # inside-front drips, then three down the back of the thigh (negative a_in: round the inside to the back), seen
    # when he turns his seat to us
    for k, (a_in, z_end, w) in enumerate(((0.55, 0.63, 0.045), (0.95, 0.71, 0.036), (0.2, 0.68, 0.04),
                                          (-0.6, 0.6, 0.05), (-1.2, 0.66, 0.044), (-1.9, 0.62, 0.05))):
        a = math.pi - a_in if sx > 0 else a_in          # from the inside of the leg (toward the other leg) round to the front
        a = -a                                          # front is -Y
        bm = bmesh.new()
        rows, top = 8, 0.875
        vs = []
        for i in range(rows + 1):
            z = top + (z_end - top) * i / rows
            ww = w * (1 - 0.45 * i / rows) / ring_at(LEG, z, 2)
            vs.append([bm.verts.new(leg_pt(sx, a + d, z, 0.004)) for d in (-ww / 2, ww / 2)])
        for i in range(rows):                       # wound so the faces point out of the leg
            bm.faces.new((vs[i][1], vs[i][0], vs[i + 1][0], vs[i + 1][1]))
        name = "stain_drip_%s%d" % (s, k)
        obj_from_bm(name, bm, POO)
        ico(name + "_blob", POO, leg_pt(sx, a, z_end - 0.01, 0.006), (0.017, 0.017, 0.022), 1)
        top_pt = leg_pt(sx, a, top, 0.004)
        HIDE_AT[name] = HIDE_AT[name + "_blob"] = (lambda tp: (lambda p: tp.copy()))(top_pt)

# ---- skeleton (Wren v35): 19 bones, a simple humanoid chain; .L is his left (+X) ----
HAT_UP = Matrix.Rotation(HAT_TIP, 3, "X") @ Vector((0, 0, 0.2))
CAPE_CHAIN = [Vector((0, 0.24, 1.52)), Vector((0, 0.31, 1.17)), Vector((0, 0.37, 0.82)), Vector((0, 0.43, 0.47))]
BONES = {   # name: (head, tail, parent)
    "Root": ((0, 0, 0), (0, 0, 0.2), None),        # Wren v37: Godot's humanoid profile wants Root above Hips; carries bounce and falls
    "hips": ((0, 0, 0.93), (0, 0, 1.06), "Root"),
    "spine": ((0, 0, 1.06), (0, 0, 1.26), "hips"),
    "chest": ((0, 0, 1.26), (0, 0, 1.5), "spine"),
    "neck": ((0, 0, 1.5), (0, 0, 1.66), "chest"),
    "head": ((0, 0, 1.66), (0, 0, 2.0), "neck"),
    "hat": (tuple(hat_pivot), tuple(hat_pivot + HAT_UP), "head"),      # tips, wobbles and gets knocked crooked
}
for i in range(3):   # the cape swings and trails on its own chain down his back
    BONES["cape.%d" % i] = (tuple(CAPE_CHAIN[i]), tuple(CAPE_CHAIN[i + 1]), "chest" if i == 0 else "cape.%d" % (i - 1))
for s_, sx in (("L", 1), ("R", -1)):
    BONES["shoulder." + s_] = ((0.05 * sx, 0, 1.47), (0.27 * sx, 0, 1.5), "chest")
    BONES["upperarm." + s_] = ((0.27 * sx, 0, 1.5), (0.47 * sx, 0, 1.22), "shoulder." + s_)
    BONES["forearm." + s_] = ((0.47 * sx, 0, 1.22), (0.64 * sx, -0.03, 0.97), "upperarm." + s_)
    BONES["hand." + s_] = ((0.64 * sx, -0.03, 0.97), (0.7 * sx, -0.04, 0.85), "forearm." + s_)
    BONES["thigh." + s_] = ((0.12 * sx, 0, 0.93), (0.12 * sx, 0, 0.52), "hips")
    BONES["shin." + s_] = ((0.12 * sx, 0, 0.52), (0.12 * sx, 0, 0.14), "thigh." + s_)
    BONES["foot." + s_] = ((0.12 * sx, 0, 0.14), (0.12 * sx, -0.17, 0.05), "shin." + s_)

def part_bones(name):
    """which bones may move a part; the weights blend between them by distance"""
    side = "L" if name.endswith("_L") or "_L" in name[-4:] else ("R" if name.endswith("_R") or "_R" in name[-4:] else "")
    if name.startswith("stain_drip_"): return ["thigh." + name[11], "shin." + name[11]]
    if name.startswith("stain_"): return ["hips", "thigh.L", "thigh.R"]
    if name.startswith(("boot_platform", "boot_stiletto")): return ["foot." + side]
    if name == "boot_" + side: return ["thigh." + side, "shin." + side, "foot." + side]
    if name.startswith("boot_toe"): return ["foot." + side, "shin." + side]
    if name.startswith(("boot_", "boot")): return ["shin." + side]
    if name.startswith("leg_"): return ["thigh." + side, "shin." + side]
    if name == "shorts_bulge": return ["hips"]
    if name.startswith("shorts_leg_"): return ["thigh." + name[-1], "hips"]
    if name.startswith("shorts"): return ["hips", "thigh.L", "thigh.R"]
    if name.startswith(("belt", "buckle")): return ["hips"]
    if name.startswith(("midriff", "ab_", "navel")): return ["hips", "spine"]
    if name in ("torso", "torso_top"): return ["hips", "spine", "chest", "neck"]   # by height, see torso_w; no arm bones
    if name.startswith("chest_heart"): return ["spine", "chest"]
    if name.startswith("clavicle_"): return ["chest", "shoulder." + side]
    if name.startswith("arm_"): return ["shoulder." + side, "upperarm." + side, "forearm." + side, "hand." + side]
    if name.startswith("shoulders"): return ["chest"]
    if name.startswith("deltoid_"): return ["upperarm." + side]
    if name.startswith("cape_clasp"): return ["chest"]
    if name.startswith("cape_"): return ["cape.0", "cape.1", "cape.2"]   # weighted by height, see cape_weights
    if name.startswith("hat_"): return ["hat"]
    if name.startswith("elbow_"): return ["forearm." + side]
    if name.startswith("wristball_"): return ["hand." + side]
    if name.startswith("knee_"): return ["shin." + side]
    if name.startswith("neck"): return ["neck"]
    if name.startswith("upperarm_"): return ["upperarm." + side, "forearm." + side]
    if name.startswith("forearm_"): return ["forearm." + side, "upperarm." + side]
    if name.startswith("wristband_"): return ["forearm." + side]
    if name.startswith("hand_"): return ["hand." + side]
    return ["head"]   # head, face, shades, lashes, hoops, hat

def torso_w(p):
    """hips, spine, chest, neck weights for the torso tube by height; only the neck itself (not the traps) is neck"""
    def ramp(z, z0, z1): return max(0.0, min(1.0, (z - z0) / (z1 - z0)))
    sp, ch = ramp(p.z, 1.01, 1.11), ramp(p.z, 1.2, 1.32)
    nk = ramp(p.z, 1.55, 1.62) * ramp(-math.hypot(p.x, p.y), -0.12, -0.085)
    w = [1 - sp, sp * (1 - ch), ch, 0.0]
    return [x * (1 - nk) for x in w[:3]] + [nk]

def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length

# ---- lip sync (Wren v35): five mouth shapes, exported as glTF morph targets for tools/boss_jeff/lipsync.py ----
MOUTH_PARTS = ("lip_top", "lip_bottom", "mouth", "teeth", "goatee")
MOUTH_C = hs((0, -0.12, 1.715))                    # the middle of the lips
# per shape, per part: (move xyz in metres, scale xyz about the lip centre)
VISEMES = {
    "open":   {"lip_top": ((0, 0, 0.004), (1, 1, 1)), "lip_bottom": ((0, 0.004, -0.03), (0.95, 1, 1)),
               "mouth": ((0, 0, -0.013), (1, 1, 3.2)), "goatee": ((0, 0.004, -0.026), (1, 1, 1))},
    "wide":   {"lip_top": ((0, 0, 0.002), (1.3, 1, 1)), "lip_bottom": ((0, 0, -0.008), (1.3, 1, 1)),
               "mouth": ((0, 0, -0.003), (1.3, 1, 1.5)), "teeth": ((0, 0, 0), (1.2, 1, 1)), "goatee": ((0, 0, -0.006), (1, 1, 1))},
    "round":  {"lip_top": ((0, -0.014, 0.002), (0.6, 1, 1.2)), "lip_bottom": ((0, -0.014, -0.012), (0.6, 1, 1.2)),
               "mouth": ((0, -0.004, -0.006), (0.5, 1, 1.9)), "teeth": ((0, 0.01, 0), (0.6, 1, 1)), "goatee": ((0, -0.004, -0.01), (1, 1, 1))},
    "closed": {"lip_top": ((0, 0, -0.004), (1, 1, 1)), "lip_bottom": ((0, 0, 0.012), (1, 1, 1)),
               "mouth": ((0, 0.01, 0), (1, 1, 0.05)), "teeth": ((0, 0.012, 0), (1, 1, 0.3))},
    "fv":     {"lip_bottom": ((0, 0.008, 0.009), (1, 1, 0.8)), "mouth": ((0, 0.006, 0), (1, 1, 0.5))},
}

# ---- expressions (Wren v35, user: "add more expression to his face"): eight shapes on top of the mouth ones ----
def face_tag(name):
    if name in MOUTH_PARTS: return name
    if name.startswith(("drool", "stain_")) or name == "shorts": return name   # the hidden parts and the seat that sags
    if name.startswith(("brow_", "eye_", "pupil_", "cheek_")): return name
    if name.startswith("shade_"): return "shades"
    if name.startswith("lash_"): return "lash"
    return None

def expression(key, tag, co, cen):
    """the moved position of a vertex of part `tag` (centroid cen) in shape `key`, or None if it stays"""
    ax = abs(co.x)
    corner = (ax / 0.05) ** 2                                    # 0 at the middle of the mouth, 1 at its corners
    inner = max(0.0, min(1.0, 1 - (ax - 0.022) / 0.07))           # 1 at the inner end of a brow, 0 at the outer
    if key in ("smile", "frown") and tag in ("lip_top", "lip_bottom", "mouth", "teeth"):
        up = 0.02 if key == "smile" else -0.017
        return Vector((co.x * (1.08 if key == "smile" else 0.95), co.y, co.z + up * corner))
    if key in ("brow_up_L", "brow_up_R") and tag == "brow_" + key[-1]:
        return co + Vector((0, 0, 0.014 + 0.005 * (1 - inner)))  # the outer end lifts most: an arch
    if key == "brow_angry" and tag.startswith("brow_"):
        return co + Vector((-0.004 * inner * (1 if co.x > 0 else -1), -0.003 * inner, -0.012 * inner + 0.004 * (1 - inner)))
    if key == "brow_sad" and tag.startswith("brow_"):
        return co + Vector((0, 0, 0.012 * inner - 0.004 * (1 - inner)))
    if key == "peek" and tag == "shades":
        return co + Vector((0, -0.012, -0.04))                   # shades slide down his nose: eyes over the top
    if key == "bite":                                             # lower lip drawn up under the top teeth, corners up a touch
        if tag == "lip_bottom": return Vector((co.x * 0.9, co.y + 0.007, co.z + 0.012 + 0.004 * corner))
        if tag == "teeth": return co + Vector((0, -0.003, -0.005))
        if tag == "mouth": return Vector((co.x, co.y + 0.006, MOUTH_C.z + (co.z - MOUTH_C.z) * 0.3))
        if tag == "lip_top": return co + Vector((0, 0, 0.004 * corner))
    if key == "blink":
        if tag.startswith(("eye_", "pupil_")): return Vector((co.x, co.y, cen.z + (co.z - cen.z) * 0.08))
        if tag == "lash": return co + Vector((0, 0, -0.006))
    return None

# Godot's Compatibility renderer applies only a mesh's first 16 blend shapes (W253): the body mesh keeps the 5 mouth
# shapes and these 11 (16 in all); "stain" lives on its own mesh, Jeff_stain, with the seat and the shorts.
EXPRESSIONS = ["smile", "frown", "brow_up_L", "brow_up_R", "brow_angry", "brow_sad", "peek", "blink", "bite", "blush", "drool"]
STAIN_EXPRESSIONS = ["stain"]

def add_visemes(ob, visemes=True, expressions=EXPRESSIONS):
    ob.shape_key_add(name="Basis", from_mix=False)
    gidx = {g.index: g.name[4:] for g in ob.vertex_groups if g.name.startswith("tag_")}
    part_of = {}
    for v in ob.data.vertices:
        for g in v.groups:
            if g.group in gidx: part_of[v.index] = gidx[g.group]
    cen = {}
    for vi, part in part_of.items(): cen.setdefault(part, []).append(ob.data.vertices[vi].co.copy())
    cen = {k: sum(v, Vector()) / len(v) for k, v in cen.items()}
    # blush discs: keep their full shape for the blush key, then shrink them to a point under the skin in the basis
    blush_full = {}
    for vi, part in part_of.items():
        if part.startswith("cheek_"):
            blush_full[vi] = ob.data.vertices[vi].co.copy()
            hidden = cen[part] - BLUSH_N[part] * 0.008
            ob.data.vertices[vi].co = hidden
            ob.data.shape_keys.key_blocks["Basis"].data[vi].co = hidden
    # drool and stain parts: the same, collapsed onto their HIDE_AT points in the basis; the seat of the shorts sags in "stain"
    hide_full = {}
    for vi, part in part_of.items():
        if part in HIDE_AT:
            full = ob.data.vertices[vi].co.copy()
            if part == "stain_seat": full += seat_sag(math.atan2(full.y / 0.7, full.x), full.z)
            hide_full[vi] = full
            hidden = HIDE_AT[part](ob.data.vertices[vi].co)
            ob.data.vertices[vi].co = hidden
            ob.data.shape_keys.key_blocks["Basis"].data[vi].co = hidden
    for key, parts in (VISEMES.items() if visemes else []):
        sk = ob.shape_key_add(name=key, from_mix=False)
        for vi, part in part_of.items():
            if part not in parts: continue
            mv, sc = parts[part]
            co = sk.data[vi].co - MOUTH_C
            sk.data[vi].co = MOUTH_C + Vector((co.x * sc[0], co.y * sc[1], co.z * sc[2])) + Vector(mv)
    for key in expressions:
        sk = ob.shape_key_add(name=key, from_mix=False)
        for vi, part in part_of.items():
            co = sk.data[vi].co.copy()
            if key == "blush" and vi in blush_full: new = blush_full[vi]
            elif key in ("drool", "stain"):
                new = hide_full[vi] if (vi in hide_full and part.startswith(key)) else None
                if key == "stain" and part == "shorts": new = co + seat_sag(math.atan2(co.y / 0.65, co.x), co.z)
            else: new = expression(key, part, co, cen[part])
            if new is not None: sk.data[vi].co = new
    for g in [g for g in ob.vertex_groups if g.name.startswith("tag_")]: ob.vertex_groups.remove(g)
    for k in ob.data.shape_keys.key_blocks[1:]: k.value = 0.0   # new keys come in at 1.0: all 15 were on at once, also in the GLB
    print("JEFF shape keys", [k.name for k in ob.data.shape_keys.key_blocks])

# ---- weight every part, then join into one mesh (materials and vertex groups kept) ----
parts = [o for o in scn.objects if o.type == "MESH"]
for o in parts:
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    names = part_bones(o.name)
    groups = {n: o.vertex_groups.new(name=n) for n in names}
    tag = face_tag(o.name)
    if tag:                                         # tag the face parts for the shape keys (not a bone: glTF skips it)
        o.vertex_groups.new(name="tag_" + tag).add([v.index for v in o.data.vertices], 1.0, "REPLACE")
    mw = o.matrix_world
    for v in o.data.vertices:
        p = mw @ v.co
        if o.name in ("torso", "torso_top"):   # v38: one tube crotch to skull, weighted by height (by distance the
            ws = torso_w(p)                      # traps would follow the neck and the glutes a thigh)
        elif names[0] == "cape.0":   # by height down the chain, not by distance: the cape's sides are far from its centre line
            t = min(2.5, max(0.5, (1.52 - p.z) / 1.05 * 3))
            ws = [max(0.0, 1 - abs(t - (i + 0.5))) for i in range(3)]
        else:
            ws = [1.0 / (seg_dist(p, Vector(BONES[n][0]), Vector(BONES[n][1])) ** 4 + 1e-6) for n in names]
        tot = sum(ws)
        for n, w in zip(names, ws):
            if w / tot > 0.02: groups[n].add([v.index], w / tot, "REPLACE")
# two skinned meshes (W253): the stain parts and the shorts it sits on are joined apart from the body
STAIN_PARTS = [o for o in parts if o.name.startswith("stain_") or o.name == "shorts"]
BODY_PARTS = [o for o in parts if o not in STAIN_PARTS]
bpy.ops.object.select_all(action="DESELECT")
for o in STAIN_PARTS: o.select_set(True)
bpy.context.view_layer.objects.active = STAIN_PARTS[0]
bpy.ops.object.join()
stain = bpy.context.view_layer.objects.active
stain.name = "Jeff_stain"; stain.data.name = "Jeff_stain"
bpy.ops.object.select_all(action="DESELECT")
for o in BODY_PARTS: o.select_set(True)
bpy.context.view_layer.objects.active = bpy.data.objects["torso"]
bpy.ops.object.join()
jeff = bpy.context.view_layer.objects.active
jeff.name = "Jeff"; jeff.data.name = "Jeff"
for o in (jeff, stain):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
# smooth shading (Wren v38; user: "rely on clever shading ... Shade Auto Smooth"): skin, hair, cloth, boots and hat
# shade smooth, creases over 40 deg stay sharp; the glasses, gold, white boot trim, abs lines, lashes and teeth stay
# flat. No faces added (glTF exports the split normals)
SMOOTH_MATS = {"skin", "lips", "blush", "mouth", "drool", "hair", "hair_blond", "hair_tips", "boots", "crop_top",
               "hot_pants", "hat", "poo"} | {"pride_%d" % i for i in range(6)}
for o in (jeff, stain):
    for p in o.data.polygons:
        p.use_smooth = o.data.materials[p.material_index].name in SMOOTH_MATS
    o.data.set_sharp_from_angle(angle=math.radians(40))

arm_data = bpy.data.armatures.new("JeffRig")
rig = bpy.data.objects.new("JeffRig", arm_data); scn.collection.objects.link(rig)
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for n, (h, t, par) in BONES.items():
    eb = arm_data.edit_bones.new(n); eb.head = h; eb.tail = t
for n, (h, t, par) in BONES.items():
    if par: arm_data.edit_bones[n].parent = arm_data.edit_bones[par]; arm_data.edit_bones[n].use_connect = False
bpy.ops.object.mode_set(mode="OBJECT")
add_visemes(jeff)
jeff.parent = rig
jeff.modifiers.new("rig", "ARMATURE").object = rig
add_visemes(stain, visemes=False, expressions=STAIN_EXPRESSIONS)
stain.parent = rig
stain.modifiers.new("rig", "ARMATURE").object = rig

# ---------------------------------------------------------------- animations (Wren v37), one action each, exported as glTF animations
# Same machinery as tools/boss_starfish/build_patrick.py so the game can drive both bosses alike. Rotations are about world
# axes from the rest pose: for a bone hanging down, X+ swings its tip backward (front is -Y) and Y+ toward his right (-X);
# for a bone pointing up (Root, hips, spine, chest, neck, head), X+ tips it FORWARD and Y+ toward his left. Z twists.
# References (web, 2026-12-10): walk = contact, down, passing, up (Williams' Animator's Survival Kit; Wikipedia "Walk
# cycle"); gait ranges: hip ~30 deg flexion / ~10 extension, knee ~20 in stance and ~60 in swing, ankle +-10 (Wikipedia
# "Lower-limb walking pattern"; PMC555760 table 3). Catwalk: feet cross onto one line, hips sway, light arm swing, gaze
# level. Hands that must reach a point (hat brim, ear) are solved by search against that point, never typed.
# Dance and sing loop on the victory song's beat (0.42 s = 12.6 frames at 30 fps; 4 beats = 50 frames).
FPS_A = 30
scn.render.fps = FPS_A
AX = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}
def pose_reset():
    for b in rig.pose.bones:
        b.rotation_mode = "QUATERNION"; b.rotation_quaternion = Quaternion(); b.location = Vector()
def turn(bone, axis, deg):
    pbn = rig.pose.bones[bone]
    local = rig.data.bones[bone].matrix_local.to_3x3().inverted() @ Vector(axis)
    pbn.rotation_quaternion = Quaternion(local, math.radians(deg)) @ pbn.rotation_quaternion
def apply_pose(pose):
    pose_reset()
    for b, rots in pose.items():
        if b == "_root": continue
        for a, d in rots: turn(b, AX[a], d)
    dx, dz, dback = pose.get("_root", (0, 0, 0))
    rig.pose.bones["Root"].location = Vector((dx, dz, -dback))   # Root's local axes: X = world X, Y = up
    bpy.context.view_layer.update()
def mirror(pose):
    """left-right mirror of a pose dict {bone: [(axis, deg)], "_root": (dx, dz, dback)}"""
    out = {}
    for b, v in pose.items():
        if b == "_root":
            out[b] = (-v[0], v[1], v[2]); continue
        nb = b[:-1] + ("R" if b.endswith(".L") else "L") if b.endswith((".L", ".R")) else b
        out[nb] = [(a, d if a == "X" else -d) for a, d in v]
    return out
def blend(p, k):
    """a pose scaled toward rest by k (0 = rest)"""
    return {b: ((v[0] * k, v[1] * k, v[2] * k) if b == "_root" else [(a, d * k) for a, d in v]) for b, v in p.items()}
def merge(*ps):
    out = {}
    for p in ps: out.update(p)
    return out
def posed(bone, p_rest):
    """where a rest-pose point carried by `bone` is now (armature space = world: the rig sits at the origin)"""
    return rig.pose.bones[bone].matrix @ rig.data.bones[bone].matrix_local.inverted() @ Vector(p_rest)
def solve_reach(base, side, hand_pt, target_bone, target_pt, sign_y, near=None, low_elbow=None, out=0.3, front=0.05, low=False):
    """grid search the upper arm (Y, X) and forearm (Y, X) so the hand's point lands on a point carried by target_bone;
    the elbow and the forearm keep 0.2 m clear of the head's centre; the elbow stays 0.3 m out to the side and not
    more than 5 cm in front of the body. near = an earlier solution (uy, ux, fy, fx) to stay
    within 30 deg of, (+-40 deg) so two keys of one move don't flip between different arm shapes. Returns (pose, solution)."""
    def err(uy, ux, fy, fx):
        p = merge(base, {"upperarm." + side: [("Y", uy * sign_y), ("X", ux)], "forearm." + side: [("Y", fy * sign_y), ("X", fx)]})
        apply_pose(p)
        tgt = posed(target_bone, target_pt)
        e = (posed("hand." + side, hand_pt) - tgt).length
        hc = posed("head", (0, 0, 1.8))
        for q in (rig.pose.bones["forearm." + side].head, (rig.pose.bones["forearm." + side].head + rig.pose.bones["forearm." + side].tail) / 2):
            e += 4 * max(0.0, 0.2 - (q - hc).length)
        el = rig.pose.bones["forearm." + side].head                 # elbow out to his side and not in front of the face,
        el = rig.data.bones["chest"].matrix_local @ rig.pose.bones["chest"].matrix.inverted() @ el   # in the chest's frame (he leans)
        e += 4 * max(0.0, out - el.x * (1 if side == "L" else -1))  # a forearm across the mouth read as wiping it (v37 render)
        e += 4 * max(0.0, -front - el.y)
        if low_elbow: e += 4 * max(0.0, el.z - low_elbow)   # forearm upright (ear cup): a level one hid his face
        return e
    best = None
    rng = lambda lo, hi, k: range(near[k] - 40, near[k] + 41, 10) if near else range(lo, hi + 1, 15)
    for uy in rng(-45 if low else 30, 180, 0):           # low = the hand goes down (a slap, a crotch): the arm may hang
        for ux in rng(-90 if low else -75, 45 if low else 15, 1):
            for fy in rng(-30 if low else 0, 150, 2):
                for fx in rng(-135, 45, 3):
                    e = err(uy, ux, fy, fx)
                    if best is None or e < best[0]: best = (e, uy, ux, fy, fx)
    for step in (5, 2):                     # refine around the best
        e0, uy0, ux0, fy0, fx0 = best
        for uy in (uy0 - step, uy0, uy0 + step):
            for ux in (ux0 - step, ux0, ux0 + step):
                for fy in (fy0 - step, fy0, fy0 + step):
                    for fx in (fx0 - step, fx0, fx0 + step):
                        e = err(uy, ux, fy, fx)
                        if e < best[0]: best = (e, uy, ux, fy, fx)
    e, uy, ux, fy, fx = best
    print("REACH hand.%s -> %s: miss %.3f m (upperarm Y %d X %d, forearm Y %d X %d)" % (side, target_bone, e, uy * sign_y, ux, fy * sign_y, fx))
    return merge(base, {"upperarm." + side: [("Y", uy * sign_y), ("X", ux)], "forearm." + side: [("Y", fy * sign_y), ("X", fx)]}), best[1:]
def lowest_z():
    dg = bpy.context.evaluated_depsgraph_get(); ev = jeff.evaluated_get(dg); me = ev.to_mesh()
    z = min((jeff.matrix_world @ v.co).z for v in me.vertices); ev.to_mesh_clear(); return z
def ground(act, lift=None):
    """bake Root's height per frame so the skinned mesh's lowest point touches the floor (plus lift(frame))"""
    s, e = map(int, act.frame_range)
    fix = {}
    for f in range(s, e + 1):
        scn.frame_set(f)
        fix[f] = rig.pose.bones["Root"].location.y - lowest_z() + (lift(f) if lift else 0.0)
    cb = act.layers[0].strips[0].channelbag(act.slots[0])   # Blender 4.4+ layered actions
    fc = next(c for c in cb.fcurves if c.data_path == 'pose.bones["Root"].location' and c.array_index == 1)
    for f, v in fix.items(): fc.keyframe_points.insert(f, v, options={"FAST"})
    fc.update()
    scn.frame_set(s)
    print("GROUND %-11s root dz %+.3f..%+.3f" % (act.name, min(fix.values()), max(fix.values())))
# Smoothing (Wren v38, user: "have smoother animations"):
# - loops get a Cycles modifier on every curve, so Blender computes the end keys' handles cyclically: no ease-out and
#   ease-in (a stop) at the loop seam. The glTF export samples every frame, so the modifier is baked in.
# - follow-through: the cape chain and the hat trail the body by a few frames (overlapping action), more down the chain.
LOOP_ACTS = {"idle", "walk", "dance", "sing"}
LAG = {"cape.0": 2, "cape.1": 3, "cape.2": 4, "hat": 2}
NO_LAG = {"hat_tip": {"hat"}}                      # the hand holds the brim: the hat must not trail it
def smooth_action(act, name, s, e):
    act.use_frame_range = True; act.frame_start = s; act.frame_end = e; act.use_cyclic = name in LOOP_ACTS
    cb = act.layers[0].strips[0].channelbag(act.slots[0])
    for fc in cb.fcurves:
        bone = fc.data_path.split('"')[1] if fc.data_path.startswith("pose.bones") else ""
        d = 0 if bone in NO_LAG.get(name, ()) else LAG.get(bone, 0)
        if d:
            for kp in fc.keyframe_points:
                kp.co.x += d; kp.handle_left.x += d; kp.handle_right.x += d
        if name in LOOP_ACTS:
            fc.modifiers.new("CYCLES")
        fc.update()
def make_action(name, keys, ground_opts=None):
    """keys: [(frame, pose)]; every bone keyed at every key, so no pose leaks in from the previous animation"""
    rig.animation_data_create()
    act = bpy.data.actions.new(name); act.use_fake_user = True
    rig.animation_data.action = act
    for f, pose in keys:
        apply_pose(pose)
        for b in BONES:
            rig.pose.bones[b].keyframe_insert("rotation_quaternion", frame=f)
        rig.pose.bones["Root"].keyframe_insert("location", frame=f)
    smooth_action(act, name, keys[0][0], keys[-1][0])
    ground(act, **(ground_opts or {}))
    rig.animation_data.action = None
    pose_reset()
    print("ACTION %-11s frames %3d-%-3d keys %2d" % (name, keys[0][0], keys[-1][0], len(keys)))
    return act

HAND_PT = {"L": (0.68, -0.035, 0.93), "R": (-0.68, -0.035, 0.93)}        # middle of each hand, rest pose
HIP_HAND_L = {"upperarm.L": [("Y", -10), ("X", -15)], "forearm.L": [("Y", 75)]}   # left fist on the hip (v35 test pose)
CAPE0 = {"cape.0": [], "cape.1": [], "cape.2": []}

# idle (2 s loop): weight shifts onto one hip and back, breath, left hand on the hip, a slow hat and cape drift
IDLE_A = merge(HIP_HAND_L, {"hips": [("Y", -5)], "thigh.L": [("Y", 5)], "thigh.R": [("Y", 5)], "chest": [("Y", 3), ("X", -2)],
                            "head": [("Y", 4)], "hat": [("Y", 2)], "cape.0": [("Y", -3)], "cape.1": [("X", 3)], "_root": (0.02, 0, 0)})
IDLE_B = merge(HIP_HAND_L, {"hips": [("Y", -2)], "thigh.L": [("Y", 2)], "thigh.R": [("Y", 2)], "chest": [("Y", 1), ("X", 1)],
                            "head": [("Y", -2), ("X", 2)], "hat": [("Y", -1)], "cape.0": [("Y", 2)], "cape.2": [("X", -3)], "_root": (0.008, 0, 0)})
make_action("idle", [(0, IDLE_A), (15, IDLE_B), (30, merge(IDLE_A, {"head": [("Y", 6), ("Z", -8)]})), (45, IDLE_B), (60, IDLE_A)])

# walk: 24-frame catwalk cycle, right foot forward at frame 0. Leg angles from the gait ranges above; each foot lands on
# the centre line (net leg roll +-4 deg after undoing the hip tilt), the pelvis drops on the swing side and twists with
# the forward leg, the chest twists against it, the head stays level, the cape trails and flutters.
def walk_pose(p, H, T):
    """add hip tilt H (deg, + drops his left hip) and pelvis twist T; legs roll to cross the centre line"""
    q = dict(p)
    q["hips"] = [("Y", H), ("Z", T)]
    q["thigh.R"] = p.get("thigh.R", []) + [("Y", -4 - H)]
    q["thigh.L"] = p.get("thigh.L", []) + [("Y", 4 - H)]
    q["chest"] = [("Z", -1.4 * T), ("Y", -0.7 * H)]
    q["neck"] = [("Z", 0.4 * T), ("Y", -0.3 * H)]
    return q
CONTACT = walk_pose({"thigh.R": [("X", -28)], "shin.R": [("X", 4)], "foot.R": [("X", -8)],
                     "thigh.L": [("X", 12)], "shin.L": [("X", 18)], "foot.L": [("X", 28)],
                     "upperarm.L": [("X", -18)], "forearm.L": [("X", -15)], "upperarm.R": [("X", 14)], "forearm.R": [("X", -8)],
                     "hand.L": [("X", 15)], "cape.0": [("X", 12)], "cape.1": [("X", 6)], "cape.2": [("X", -4)], "_root": (0, 0, 0)}, 0, 6)
DOWN = walk_pose({"thigh.R": [("X", -20)], "shin.R": [("X", 18)], "foot.R": [("X", 0)],
                  "thigh.L": [("X", 6)], "shin.L": [("X", 40)], "foot.L": [("X", 30)],
                  "upperarm.L": [("X", -12)], "forearm.L": [("X", -15)], "upperarm.R": [("X", 10)], "forearm.R": [("X", -8)],
                  "cape.0": [("X", 15)], "cape.1": [("X", 10)], "cape.2": [("X", 6)], "hat": [("X", 3)], "_root": (-0.02, 0, 0)}, 5, 4)
PASSING = walk_pose({"thigh.R": [("X", -2)], "shin.R": [("X", 6)], "foot.R": [("X", 4)],
                     "thigh.L": [("X", -20)], "shin.L": [("X", 60)], "foot.L": [("X", 10)],
                     "upperarm.L": [("X", -2)], "forearm.L": [("X", -12)], "upperarm.R": [("X", 2)], "forearm.R": [("X", -10)],
                     "cape.0": [("X", 16)], "cape.1": [("X", 8)], "cape.2": [("X", 10)], "_root": (-0.035, 0, 0)}, 8, 0)
UP = walk_pose({"thigh.R": [("X", 10)], "shin.R": [("X", 6)], "foot.R": [("X", 22)],
                "thigh.L": [("X", -32)], "shin.L": [("X", 22)], "foot.L": [("X", -4)],
                "upperarm.L": [("X", 12)], "forearm.L": [("X", -10)], "upperarm.R": [("X", -12)], "forearm.R": [("X", -15)],
                "cape.0": [("X", 10)], "cape.1": [("X", 12)], "cape.2": [("X", 4)], "hat": [("X", -2)], "_root": (-0.02, 0, 0)}, 4, -3)
make_action("walk", [(0, CONTACT), (3, DOWN), (6, PASSING), (9, UP),
                     (12, mirror(CONTACT)), (15, mirror(DOWN)), (18, mirror(PASSING)), (21, mirror(UP)), (24, CONTACT)])

# dance: vogue hip pops on each beat. Hip out to one side, the arm on that side framing the face over the head, the
# other fist on the hip, the free knee popped onto its toe, the cape swinging the other way; mirrored on the next beat.
POP = {"hips": [("Y", -10)], "thigh.L": [("Y", 10)], "chest": [("Y", 8)], "neck": [("Y", -3)], "head": [("Y", 6), ("Z", -12)],
       "upperarm.L": [("Y", -130)], "forearm.L": [("Y", -70)], "hand.L": [("X", -30)],
       "upperarm.R": [("Y", 10), ("X", -15)], "forearm.R": [("Y", -75)],
       "thigh.R": [("X", -14), ("Y", 10)], "shin.R": [("X", 30)], "foot.R": [("X", 25)],
       "cape.0": [("Y", 14)], "cape.1": [("Y", 6)], "cape.2": [("X", 8)], "hat": [("Y", -5)], "_root": (0.05, 0, 0)}
make_action("dance", [(0, POP), (6, blend(POP, 0.3)), (13, mirror(POP)), (19, blend(mirror(POP), 0.3)),
                      (25, POP), (31, blend(POP, 0.3)), (38, mirror(POP)), (44, blend(mirror(POP), 0.3)), (50, POP)])

# sing: a nod on every beat, head tilts alternating, an open-hand gesture out to the side, the other hand on his heart;
# hands swap at the half
SING_R = {"neck": [("X", 7)], "head": [("Y", -6)], "chest": [("X", -3)],
          "upperarm.R": [("Y", 38)], "forearm.R": [("X", -50)], "hand.R": [("Y", 20)],
          "upperarm.L": [("X", -18)], "forearm.L": [("X", -75), ("Z", -20)], "cape.0": [("X", 4)]}
SING_UP = {"neck": [("X", -2)], "head": [("Y", 0)], "chest": [("X", -1)]}
make_action("sing", [(0, SING_R), (6, merge(SING_R, SING_UP)), (13, merge(SING_R, {"head": [("Y", 6)]})),
                     (19, merge(SING_R, SING_UP)), (25, mirror(SING_R)), (31, merge(mirror(SING_R), SING_UP)),
                     (38, merge(mirror(SING_R), {"head": [("Y", -6)]})), (44, merge(mirror(SING_R), SING_UP)), (50, SING_R)])

# wave: right arm up, waving from the elbow, left fist on the hip, head tilted; back to rest
REST_WAVE = merge(CAPE0, {"upperarm.R": [], "forearm.R": [], "head": [], "neck": []})
ARM_UP = merge(HIP_HAND_L, {"upperarm.R": [("Y", 100)], "forearm.R": [("Y", 12)], "head": [("Y", 8)], "neck": [("X", -3)], "cape.0": [("Y", -4)]})
WAVE_OUT = merge(ARM_UP, {"forearm.R": [("Y", 52)], "hand.R": [("Y", 15)], "cape.0": [("Y", 3)]})
make_action("wave", [(0, REST_WAVE), (8, ARM_UP), (14, WAVE_OUT), (20, ARM_UP), (26, WAVE_OUT), (32, ARM_UP), (40, REST_WAVE)])

# hat_tip: the right hand goes to the front of the brim (solved), tips the hat forward with a slow nod, sets it back
BRIM_FR = Matrix.Translation(hat_pivot) @ Matrix.Rotation(HAT_TIP, 4, "X") @ Matrix.Translation(-hat_pivot) @ hs((-0.13, -0.19, hat_z - 0.02))
TIP_BASE = merge(HIP_HAND_L, {"chest": [("X", 2)]})
TIP_REACH, tip_sol = solve_reach(TIP_BASE, "R", HAND_PT["R"], "hat", BRIM_FR, 1)
TIP_DOWN_BASE = merge(TIP_BASE, {"neck": [("X", 10)], "head": [("X", 8), ("Y", -5)], "hat": [("X", 18)], "chest": [("X", 6)]})
TIP_DOWN, _ = solve_reach(TIP_DOWN_BASE, "R", HAND_PT["R"], "hat", BRIM_FR, 1, near=tip_sol)
make_action("hat_tip", [(0, merge(HIP_HAND_L, CAPE0)), (10, TIP_REACH), (18, TIP_DOWN),
                        (28, merge(TIP_DOWN, {"cape.0": [("X", 4)]})), (36, TIP_REACH), (46, merge(HIP_HAND_L, CAPE0))])

# double_take ("6'6"? Did you say 6'6"?"): he half hears it, leans in with his left hand cupped to his ear (solved),
# gets it, snaps upright with both hands up and the hat jumping, then settles, flattered, a hand on his chest
LEAN = {"spine": [("X", 8)], "chest": [("X", 6)], "neck": [("X", 6)], "head": [("Z", -25), ("Y", 10)], "cape.0": [("X", -6)],
        "hips": [("Y", 4)], "thigh.R": [("Y", -4)], "thigh.L": [("Y", -4)], "_root": (0, 0, 0)}
EAR_L = tuple(hs((0.17, -0.01, 1.74)))                 # just off his left ear, rest pose, carried by the head
CUP, _ = solve_reach(LEAN, "L", HAND_PT["L"], "head", EAR_L, -1, low_elbow=1.6, out=0.2, front=0.3)
CUP_HOLD = merge(CUP, {"head": [("Z", -28), ("Y", 14)], "neck": [("X", 8)]})
SNAP = {"spine": [("X", -10)], "chest": [("X", -8)], "neck": [("X", -10)], "head": [("Y", 4)],
        "upperarm.L": [("Y", -70), ("X", -30)], "forearm.L": [("X", -70)], "hand.L": [("X", -40)],
        "upperarm.R": [("Y", 70), ("X", -30)], "forearm.R": [("X", -70)], "hand.R": [("X", -40)],
        "hat": [("X", -14)], "cape.0": [("X", 18)], "cape.1": [("X", 10)], "_root": (0, 0, 0.03)}
FLATTERED = merge(HIP_HAND_L, {"upperarm.R": [("X", -25), ("Y", -10)], "forearm.R": [("X", -95), ("Z", -25)],
                               "head": [("Y", -8)], "chest": [("X", -2)], "hips": [("Y", -6)], "thigh.L": [("Y", 6)], "thigh.R": [("Y", 6)]})
make_action("double_take", [(0, merge(CAPE0, {"head": []})), (5, {"head": [("Z", -8)], "neck": [("X", 2)]}),
                            (14, CUP), (24, CUP_HOLD), (28, CUP), (32, SNAP), (36, merge(SNAP, {"hat": [("X", -6)]})),
                            (44, blend(SNAP, 0.5)), (54, FLATTERED), (66, FLATTERED)])

# hit: knocked back (snap at frame 3), arms fling out, hat knocked crooked, recovers by frame 18
HIT = {"spine": [("X", -14)], "chest": [("X", -10)], "neck": [("X", -16)], "head": [("Y", -12)],
       "upperarm.L": [("Y", -45)], "upperarm.R": [("Y", 45)], "forearm.L": [("Y", -20)], "forearm.R": [("Y", 20)],
       "thigh.L": [("X", -8)], "shin.L": [("X", 14)], "hat": [("Y", 12), ("X", -8)], "cape.0": [("X", -12)], "cape.1": [("X", -8)],
       "_root": (0, 0, 0.07)}
make_action("hit", [(0, blend(HIT, 0)), (3, HIT), (8, blend(HIT, 0.45)), (18, blend(HIT, 0))])

# knockout: the hit, then he topples FORWARD (Root pivots at his feet) so the cape drapes over his back instead of
# propping him off the floor; face turned to one side, a bounce, one heel kicks up and drops, the hat slides askew
FALL = merge(HIT, {"Root": [("X", 50)], "spine": [("X", 10)], "neck": [("X", -10)],
                   "upperarm.L": [("X", -70), ("Y", -20)], "upperarm.R": [("X", -70), ("Y", 20)], "forearm.L": [("X", -30)], "forearm.R": [("X", -30)],
                   "thigh.L": [("X", -10)], "thigh.R": [("X", 5)], "hat": [("X", 20)], "cape.0": [("X", -10)], "_root": (0, 0, -0.1)})
DOWNED = {"Root": [("X", 90)], "neck": [("X", -20)], "head": [("Z", 70)],
          "upperarm.L": [("Y", -85)], "upperarm.R": [("Y", 90)], "forearm.L": [("Y", -20)], "forearm.R": [("Y", 35)],
          "thigh.L": [("Y", 12)], "thigh.R": [("Y", -8)], "shin.L": [("X", 25)],
          "hat": [("X", 35), ("Y", 15)], "cape.0": [("X", -14)], "cape.1": [("X", -12)], "cape.2": [("X", -10)], "_root": (0, 0, -0.12)}
make_action("knockout", [(0, blend(HIT, 0)), (4, HIT), (14, FALL), (22, DOWNED),
                         (26, merge(DOWNED, {"Root": [("X", 86)]})), (30, DOWNED),
                         (38, merge(DOWNED, {"shin.R": [("X", 95)]})), (46, DOWNED), (56, DOWNED)],
            ground_opts={"lift": lambda f: 0.05 * max(0.0, 1 - abs(f - 26) / 4)})   # the bounce off the floor

# ---------------------------------------------------------------- duet moves for the boss fight (Wren v37)
# In the fight Jeff stands on the screen's left and Patrick on the right, so Patrick is on Jeff's LEFT (+X). Slap targets
# are Patrick's body: his butt is at about z 0.62, 0.1 behind his centre (build_patrick.py: hips 0.648 after the 0.72
# squash); the game puts the two DUET_GAP metres apart for a slap or a punch. The face (blush, surprise, pain) is driven by
# the game through shape keys; these actions move bones only.
DUET_GAP = 0.55
MOUTH_PT = tuple(hs((0.0, -0.15, 1.715)))                       # in front of his lips, carried by the head
FOREHEAD = tuple(hs((-0.04, -0.15, 1.87)))
CROTCH = (0.0, -0.17, 0.9)                           # in front of the shorts, carried by the hips

# point: left arm straight out at Patrick, head turned to him
POINT = merge({"upperarm.L": [("Y", -82), ("X", -12)], "forearm.L": [("Y", -6)], "hand.L": [("Y", -8)], "head": [("Z", 25)],
               "chest": [("Z", 8)], "cape.0": [("Y", -4)]})
make_action("point", [(0, CAPE0), (7, POINT), (24, merge(POINT, {"head": [("Z", 30), ("Y", 5)]})), (34, CAPE0)])

# blow_kiss: left hand to his lips (solved), then thrown open toward Patrick
KISS_BASE = {"head": [("Z", 18), ("X", 4)], "chest": [("Z", 6)]}
KISS_MOUTH, _ = solve_reach(KISS_BASE, "L", HAND_PT["L"], "head", MOUTH_PT, -1, out=0.12, front=0.4)
KISS_THROW = merge(KISS_BASE, {"upperarm.L": [("Y", -105), ("X", -25)], "forearm.L": [("Y", -8)], "hand.L": [("X", 25)],
                               "head": [("Z", 28), ("Y", 6)], "chest": [("Z", 10)], "cape.0": [("Y", -8)]})
make_action("blow_kiss", [(0, CAPE0), (8, KISS_MOUTH), (13, KISS_MOUTH), (19, KISS_THROW), (32, KISS_THROW), (42, CAPE0)])

# slap: leans to his left, winds up, swats Patrick's butt (solved to the point), follows through
SLAP_TGT = (DUET_GAP, 0.1, 0.62)                    # Patrick's butt, in Jeff's rest space (target bone Root: the floor)
SLAP_BASE = {"spine": [("Y", 18), ("X", 8)], "chest": [("Y", 16), ("Z", 14)], "neck": [("Y", -14)], "head": [("Z", 35), ("Y", -10)],
             "thigh.R": [("X", -24), ("Y", -6)], "shin.R": [("X", 44)], "foot.R": [("X", -18)],
             "thigh.L": [("X", -24), ("Y", -14)], "shin.L": [("X", 44)], "foot.L": [("X", -18)], "_root": (0.08, 0, 0)}   # crouch and lean: he is a head taller
SLAP_HIT, _ = solve_reach(SLAP_BASE, "L", HAND_PT["L"], "Root", SLAP_TGT, -1, out=0.15, front=0.6, low=True)
SLAP_WIND = merge(SLAP_BASE, {"upperarm.L": [("Y", -95), ("X", -30)], "forearm.L": [("Y", -60)], "hand.L": [("X", -20)]})
make_action("slap", [(0, CAPE0), (6, SLAP_WIND), (9, SLAP_HIT), (12, merge(SLAP_HIT, {"hand.L": [("X", 30)]})),
                     (20, blend(SLAP_HIT, 0.5)), (30, CAPE0)])

# slapped: Patrick swats his butt from his left: hips jolt forward, back arches, hands fly to his cheeks, heel pops up,
# he looks back over his left shoulder, delighted
CHEEKS_BASE = {"Root": [], "spine": [("X", -8)], "chest": [("X", -6)], "head": [("Z", 40), ("X", -6)], "_root": (0, 0, -0.04),
               "shin.L": [("X", 55)], "foot.L": [("X", 30)], "thigh.L": [("X", -10)], "cape.0": [("X", 10)], "cape.1": [("X", 6)], "hat": [("X", -8)]}
CHEEK_L, cheek_sol = solve_reach(CHEEKS_BASE, "L", HAND_PT["L"], "head", tuple(hs((0.12, -0.11, 1.74))), -1, out=0.12, front=0.4)
CHEEKS, _ = solve_reach(CHEEK_L, "R", HAND_PT["R"], "head", tuple(hs((-0.12, -0.11, 1.74))), 1, out=0.12, front=0.4)
make_action("slapped", [(0, CAPE0), (3, CHEEKS), (10, merge(CHEEKS, {"head": [("Z", 46), ("Y", 8)]})), (18, blend(CHEEKS, 0.6)), (28, CAPE0)])

# wilt ("I lost my limp dick and balls"): everything droops, a long sigh, then he straightens
WILT = {"spine": [("X", 10)], "chest": [("X", 12)], "neck": [("X", 18)], "head": [("X", 8), ("Y", -6)],
        "shoulder.L": [("Y", 10)], "shoulder.R": [("Y", -10)], "upperarm.L": [("Y", 18), ("X", -8)], "upperarm.R": [("Y", -18), ("X", -8)],
        "forearm.L": [("X", -10)], "forearm.R": [("X", -10)], "thigh.L": [("X", -10)], "thigh.R": [("X", -10)], "shin.L": [("X", 18)], "shin.R": [("X", 18)],
        "hat": [("X", 14)], "cape.0": [("X", -4)], "_root": (0, 0, 0)}
make_action("wilt", [(0, CAPE0), (14, WILT), (40, merge(WILT, {"neck": [("X", 24)], "chest": [("X", 16)]})), (70, WILT), (90, WILT), (100, CAPE0)])

# woe ("Oh woah is me"): back of the right hand to his forehead (solved), leaning back, the other arm flung out
WOE_BASE = {"spine": [("X", -8)], "chest": [("X", -6)], "neck": [("X", -8)], "head": [("Z", -15), ("X", -6)],
            "upperarm.L": [("Y", -55), ("X", -20)], "forearm.L": [("Y", -25)], "hand.L": [("X", -30)], "hips": [("Y", -4)], "thigh.R": [("X", -12)], "shin.R": [("X", 20)], "foot.R": [("X", 25)]}
WOE, _ = solve_reach(WOE_BASE, "R", HAND_PT["R"], "head", FOREHEAD, 1, out=0.15, front=0.4)
make_action("woe", [(0, CAPE0), (12, WOE), (50, merge(WOE, {"spine": [("X", -11)], "head": [("Z", -20), ("X", -9)]})), (80, WOE), (100, CAPE0)])

# groin_hit (the finale): Patrick's punch lands, he jolts, hands clamp to his crotch (solved), knees in, folds over,
# drops to his knees and falls on his face; the game fades him out from here
GH_BASE = {"hips": [("X", -10)], "spine": [("X", 22)], "chest": [("X", 18)], "neck": [("X", -14)], "head": [("X", -8)],
           "thigh.L": [("Y", 10), ("X", -10)], "thigh.R": [("Y", -10), ("X", -10)], "shin.L": [("X", 20)], "shin.R": [("X", 20)],
           "hat": [("X", -16)], "cape.0": [("X", 14)], "_root": (0, 0, 0.05)}
GH_L, _ = solve_reach(GH_BASE, "L", HAND_PT["L"], "hips", (0.04, -0.17, 0.92), -1, out=0.12, front=0.5, low=True)
GH, _ = solve_reach(GH_L, "R", HAND_PT["R"], "hips", (-0.04, -0.17, 0.92), 1, out=0.12, front=0.5, low=True)
GH_JOLT = merge(GH, {"spine": [("X", 8)], "chest": [("X", 6)], "neck": [("X", -22)], "_root": (0, 0, 0.08)})
KNEEL = merge(GH, {"thigh.L": [("Y", 6), ("X", -55)], "thigh.R": [("Y", -6), ("X", -55)], "shin.L": [("X", 120)], "shin.R": [("X", 120)],
                   "foot.L": [("X", 40)], "foot.R": [("X", 40)], "spine": [("X", 30)], "chest": [("X", 20)]})
FACEDOWN = merge(KNEEL, {"Root": [("X", 75)], "neck": [("X", -30)], "head": [("Z", 60)], "hat": [("X", 40), ("Y", 20)],
                         "cape.0": [("X", -15)], "cape.1": [("X", -12)], "_root": (0, 0, -0.1)})
make_action("groin_hit", [(0, CAPE0), (3, GH_JOLT), (10, GH), (22, KNEEL), (30, merge(KNEEL, {"spine": [("X", 36)]})),
                          (42, FACEDOWN), (48, merge(FACEDOWN, {"Root": [("X", 72)]})), (60, FACEDOWN)])

tris = sum(len(p.vertices) - 2 for p in jeff.data.polygons)
unweighted = sum(1 for v in jeff.data.vertices if not v.groups)
print("JEFF tris %d verts %d mats %d bones %d unweighted %d" % (tris, len(jeff.data.vertices), len(jeff.data.materials), len(BONES), unweighted))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "jeff_boss.blend"))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "jeff_boss.glb"), export_format="GLB", use_selection=False,
                          export_animation_mode="ACTIONS")

if RENDER:
    scn.render.engine = "CYCLES"
    scn.cycles.samples = 48
    scn.cycles.device = "CPU"; scn.render.use_persistent_data = True
    scn.render.resolution_x, scn.render.resolution_y = 760, 860
    scn.render.film_transparent = False
    w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.26, 0.38, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); scn.collection.objects.link(sun)
    sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
    fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "SUN")); scn.collection.objects.link(fill)
    fill.data.energy = 1.2; fill.rotation_euler = (math.radians(70), 0, math.radians(150))
    # floor
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=3)
    floor = obj_from_bm("floor", bm, mat("floor", "3a2147", 0.9))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam)
    cam.data.lens = 70; scn.camera = cam
    for tag, yaw in (("front", 0), ("back", 180)):
        a = math.radians(yaw)
        d = 6.0
        cam.location = (-math.sin(a) * d, -math.cos(a) * d, 1.3)
        cam.rotation_euler = (math.radians(88), 0, -a)
        scn.render.filepath = os.path.join(OUT, "jeff_%s.png" % tag)
        bpy.ops.render.render(write_still=True)
        print("rendered", scn.render.filepath)
    # a sassy test pose to prove the skinning: left hand on the hip, right arm up, hip popped, head tilted
    def turn(bone, axis, deg):
        pb = rig.pose.bones[bone]; pb.rotation_mode = "QUATERNION"
        local = rig.data.bones[bone].matrix_local.to_3x3().inverted() @ Vector(axis)
        pb.rotation_quaternion = Quaternion(local, math.radians(deg)) @ pb.rotation_quaternion
    turn("hips", (0, 1, 0), 7); turn("chest", (0, 1, 0), -10); turn("head", (0, 1, 0), 12); turn("head", (0, 0, 1), -10)
    turn("upperarm.R", (0, 1, 0), 100); turn("forearm.R", (0, 1, 0), 25); turn("hand.R", (1, 0, 0), -40)
    turn("upperarm.L", (0, 1, 0), -10); turn("upperarm.L", (1, 0, 0), -15); turn("forearm.L", (0, 1, 0), 75)
    turn("thigh.L", (0, 1, 0), -7)                                  # undo the hip pop: standing leg vertical
    turn("thigh.R", (0, 1, 0), -4)
    dg = bpy.context.evaluated_depsgraph_get()
    def lowest(sx):
        dg.update()
        em = jeff.evaluated_get(dg).to_mesh()
        z = min(v.co.z for v in em.vertices if v.co.x * sx > 0.04 and v.co.z < 0.5)
        jeff.evaluated_get(dg).to_mesh_clear()
        return z
    # bent leg, solved: knee forward and in, lower leg back, heel up; search the knee bend and foot point so its toe
    # lands at the standing foot's height (typing the angles left it 6 cm in the air)
    rest_q = {b: rig.pose.bones[b].rotation_quaternion.copy() for b in ("thigh.R", "shin.R", "foot.R")}
    target = lowest(1)
    best = None
    for th in (-12, -16, -20, -24):                                  # (+X turns on the foot point the toe down)
        for sk in (24, 30, 36, 42):
            for ft in (10, 20, 30, 40, 50, 60):
                for b in rest_q: rig.pose.bones[b].rotation_quaternion = rest_q[b].copy()
                turn("thigh.R", (1, 0, 0), th); turn("shin.R", (1, 0, 0), sk); turn("foot.R", (1, 0, 0), ft)
                err = abs(lowest(-1) - target) + 0.0002 * abs(sk - 36)          # prefer a clear knee bend
                if best is None or err < best[0]: best = (err, th, sk, ft)
    for b in rest_q: rig.pose.bones[b].rotation_quaternion = rest_q[b].copy()
    turn("thigh.R", (1, 0, 0), best[1]); turn("shin.R", (1, 0, 0), best[2]); turn("foot.R", (1, 0, 0), best[3])
    print("POSE solved thigh %d shin %d foot %d" % best[1:])
    rig.location.z -= lowest(1)                                       # both soles on the floor
    dg = bpy.context.evaluated_depsgraph_get()
    em = jeff.evaluated_get(dg).to_mesh()
    for side, sx in (("L", 1), ("R", -1)):
        zs = [v.co.z for v in em.vertices if v.co.x * sx > 0.04 and v.co.z < 0.4]
        print("POSE foot.%s lowest z %.3f (world)" % (side, min(zs) + rig.location.z))
    jeff.evaluated_get(dg).to_mesh_clear()
    for tag, yaw in (("pose_front", 0), ("pose_34", -35)):
        a = math.radians(yaw)
        cam.location = (-math.sin(a) * 6.0, -math.cos(a) * 6.0, 1.2)
        cam.rotation_euler = (math.radians(88), 0, -a)
        scn.render.filepath = os.path.join(OUT, "jeff_%s.png" % tag)
        bpy.ops.render.render(write_still=True)
        print("rendered", scn.render.filepath)

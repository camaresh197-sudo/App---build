# build_jeff.py: low-poly Jeff, the future boss (Wren v35, 2026-12-09).
# Jeff from the victory song: "I am Jeff and I'm so gay", "To make Jeff feel proud and gay".
# Proud, loud, fabulous: pink cowboy hat with a rainbow band, heart shades, pride cape, heart buckle.
# v39: a mouth cavity with lip loops, 7 visemes on a separate Jeff_face mesh, smooth shading with marked sharp edges,
# matched shoulder weights, a folded one-piece cape. One colour per material, A-pose arms. Z up, metres. 6'6" (1.98 m) to the top of his hair (measured from the
# built mesh, Wren v37; the old "~2.1 m" here was wrong), 2.25 m to the top of the hat: a head taller than the hero.
# Rig (Wren v37): 24 bones (Root, hat, a 3-bone cape chain added), joint balls at elbows, wrists and knees, and
# 16 actions exported as glTF animations: idle, walk, dance, sing, wave, hat_tip, double_take, hit, knockout, and for
# the boss fight duet: point, blow_kiss, slap, slapped, wilt, woe, groin_hit.
# v41 (user: "Add faces to Jeff and Patrick, but keep them under 15k each", and for fluid movement "Add bones if
# needed"): ~9.2k -> ~14k triangles (body + face + stain), spent where the silhouette and the bends show: more sides and
# rings on the legs and boots (the knee bends inside the boot), the torso and its shells (the seat stretches in the spanks
# and bend-overs), the arms (elbows), a subd-4 head and finer lips; the lofts now curve smoothly between their tuned
# rings (ring_at). Names of objects, materials, groups and shape keys are unchanged. 26 bones: toe.L/R (ball of the
# foot to the platform's tip) carry the front of each boot and platform, so a heel lift keeps the toes flat.
#
# Run:  <python with bpy> tools/boss_jeff/build_jeff.py [--out DIR] [--render]
#   writes DIR/jeff_boss.blend, DIR/jeff_boss.glb and, with --render, DIR/jeff_{front,34,back}.png
import bpy, bmesh, math, sys, os, json
from mathutils import Vector, Matrix, Quaternion

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
OUT = args[args.index("--out") + 1] if "--out" in args else "."
RENDER = "--render" in args
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
JEFF_DIR = os.path.dirname(os.path.abspath(__file__))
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
BOOT = mat("boots", "ff3fa4", 0.15)            # pink patent knee-high platform boots (user: glossy, roughness 0.15)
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
MOUTH = mat("mouth", "3e0716", 0.7)          # v39: the inside of the mouth cavity, dark so it reads as depth
TEETH = mat("teeth", "ffffff", 0.3)
TONGUE = mat("tongue", "e8607e", 0.35)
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
    """rings[...][i] interpolated at height z. v41: a monotone cubic (PCHIP, Fritsch-Carlson) through the same rings,
    not straight lines: the denser lofts curve smoothly between the tuned rings (a calf, a knee, a glute reads round
    lengthwise, not as a stack of cones) and never overshoot them, so no new bulge appears between two rings. Every
    helper that seats a part on a loft (front_y, on_torso, shorts_xy, leg_pt) reads this, so the parts follow."""
    zs = [r[0] for r in rings]
    if z <= zs[0]: return rings[0][i]
    if z >= zs[-1]: return rings[-1][i]
    n = len(rings)
    k = next(j for j in range(n - 1) if zs[j] <= z <= zs[j + 1])
    h = [zs[j + 1] - zs[j] for j in range(n - 1)]
    d = [(rings[j + 1][i] - rings[j][i]) / h[j] for j in range(n - 1)]
    def slope(j):
        if j == 0 or j == n - 1: return d[0] if j == 0 else d[-1]
        if d[j - 1] * d[j] <= 0: return 0.0                       # a turning ring: flat there, no overshoot
        w1, w2 = 2 * h[j] + h[j - 1], h[j] + 2 * h[j - 1]
        return (w1 + w2) / (w1 / d[j - 1] + w2 / d[j])
    t = (z - zs[k]) / h[k]
    y0, y1, m0, m1 = rings[k][i], rings[k + 1][i], slope(k) * h[k], slope(k + 1) * h[k]
    return (2 * t ** 3 - 3 * t ** 2 + 1) * y0 + (t ** 3 - 2 * t ** 2 + t) * m0 + (-2 * t ** 3 + 3 * t ** 2) * y1 + (t ** 3 - t ** 2) * m1

def dense(rings, spacing, keep=None):
    """the extra ring heights (v41) that split each gap between two tuned rings into pieces about `spacing` long;
    keep(z_lo, z_hi) False leaves a gap whole (the collarbone ring is reshaped in place and must not get neighbours)"""
    out = []
    for a, b in zip(rings, rings[1:]):
        if keep and not keep(a[0], b[0]): continue
        n = max(1, round((b[0] - a[0]) / spacing))
        out += [a[0] + (b[0] - a[0]) * j / n for j in range(1, n)]
    return out

def dense_rows(rings, spacing, at=()):
    """rings with extra rows put in by ring_at, for a path_loft (the first column is the distance along the path);
    at = more distances to put a row at (a joint's crease)"""
    out = []
    for a, b in zip(rings, rings[1:]):
        n = max(1, round((b[0] - a[0]) / spacing))
        for j in range(n):
            s_ = a[0] + (b[0] - a[0]) * j / n
            out.append(a if j == 0 else (s_,) + tuple(ring_at(rings, s_, c) for c in range(1, len(a))))
    out += [(s_,) + tuple(ring_at(rings, s_, c) for c in range(1, len(rings[0]))) for s_ in at
            if all(abs(s_ - r[0]) > 0.004 for r in out)]
    return sorted(out + [rings[-1]])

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

def lip(name, upper, cols=23, ring=12):
    """a sculpted lip (user: "Make his lips higher quality so you can see the expressions more"): a smooth tube along
    the mouth line, full in the middle and tapering to the corners; the top lip has a cupid's bow. More columns than
    the old icosphere so the smile, frown, bite and pucker shapes bend it smoothly. v41: 17 x 10 -> 23 x 12."""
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

def vloft(name, m, rings, sides, x=0.0, sx=1, off=0.0, z0=-9.0, z1=9.0, extra=()):
    """a vertical path_loft from rings by height [(z, r_out, r_in, r_front, r_back)], cut to z0..z1; extra = more
    ring heights (v41, from dense()), shared by a skin and its shells so they keep the same rings and never cross"""
    rr = [r for r in rings if z0 < r[0] < z1]
    zs = sorted({max(z0, rings[0][0]), min(z1, rings[-1][0])} | {r[0] for r in rr} | {z for z in extra if z0 + 1e-4 < z < z1 - 1e-4})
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
# v41 density (user: "Add faces to Jeff and Patrick, but keep them under 15k each"): the legs are the longest lines in
# his silhouette and bend at the knee inside the boot, so they get more sides (12 / 16 -> LEG_N) and a ring every ~3.5 cm
# (LEG_X, shared by the skin, the boot, the cuff and the shorts' leg bands so the shells keep the skin's rings)
LEG_N = 16
LEG_X = dense(LEG, 0.035)
# the ball of the foot (v41, user: "Add bones if needed", for fluid movement): toe.L/R bend here, ~70% of the way from
# the back of the heel (y 0.07) to the tip of the platform (y -0.2); the boot's toe and the platform carry a ring
# either side of it so a heel lift with the toes flat folds over the ball instead of shearing the toe box
BALL_Y, TOE_TIP_Y = -0.12, -0.2
for s, sx in (("L", 1), ("R", -1)):
    x = 0.12 * sx
    vloft("leg_" + s, SKIN, LEG, LEG_N, x=x, sx=sx, z0=0.5, extra=LEG_X)
    vloft("boot_" + s, BOOT, LEG, LEG_N, x=x, sx=sx, off=BOOT_OFF, z1=0.565, extra=LEG_X)            # knee-high, skin-tight shaft
    vloft("boot_cuff_" + s, BOOT_TRIM, LEG, LEG_N, x=x, sx=sx, off=BOOT_OFF + 0.005, z0=0.545, z1=0.572)
    # the foot: heel over the stiletto, down the arch to the ball on the platform, a rounded toe (fwd = up: the top)
    path_loft("boot_toe_" + s, BOOT, [(x, 0.045, 0.17), (x, -0.105, 0.072), (x, -0.185, 0.058)],
              dense_rows([(0.0, 0.036, 0.036, 0.03, 0.03), (0.04, 0.043, 0.043, 0.045, 0.034), (0.11, 0.046, 0.046, 0.038, 0.024),
                          (0.18, 0.047, 0.047, 0.03, 0.02), (0.215, 0.043, 0.043, 0.026, 0.018), (0.24, 0.033, 0.033, 0.02, 0.015),
                          (0.257, 0.02, 0.02, 0.013, 0.01), (0.264, 0.008, 0.008, 0.006, 0.005)], 0.03, at=(0.1975,)),
              14, fwd=(0, 0, 1), sx=sx)
    # the platform: a rounded sole under the ball and toe, its front edge rounded up (was a box)
    path_loft("boot_platform_" + s, BOOT_TRIM, [(x, -0.07, 0.028), (x, -0.2, 0.03)],
              dense_rows([(0.0, 0.03, 0.03, 0.02, 0.02), (0.012, 0.044, 0.044, 0.027, 0.027), (0.06, 0.05, 0.05, 0.028, 0.028),
                          (0.1, 0.048, 0.048, 0.028, 0.028), (0.118, 0.038, 0.038, 0.026, 0.024), (0.13, 0.016, 0.016, 0.014, 0.012)], 0.025, at=(0.036,)),
              14, fwd=(0, 0, 1), sx=sx)
    frustum("boot_stiletto_" + s, BOOT_TRIM, 0.0, 0.15, 0.011, 0.026, 10, x=x, y=0.05)  # tall heel
    heart("boot_heart_" + s, BOOT_TRIM, (x, front_y(LEG, 0.36, 12, BOOT_OFF) - 0.004, 0.36), 0.045, 0.006)

# torso, crotch to the base of the skull: (z, half-width, half-width, front, back). Glutes and hips, a waist narrower
# than both, the ribcage widening into pecs (front) and lats (sides), the trapezius sloping up into a solid neck (raised
# v38, user: "Gap" between the neck and the deltoids, where the slope dipped). The
# top narrows inside the deltoids (a wider top poked out at the armpit as a corner).
TORSO = [(0.86, 0.15, 0.15, 0.08, 0.09), (0.92, 0.19, 0.19, 0.104, 0.13), (0.99, 0.188, 0.188, 0.104, 0.118),
         (1.05, 0.174, 0.174, 0.104, 0.104), (1.12, 0.18, 0.18, 0.11, 0.104), (1.2, 0.203, 0.203, 0.124, 0.113),
         (1.28, 0.224, 0.224, 0.143, 0.12), (1.36, 0.236, 0.236, 0.152, 0.125), (1.43, 0.232, 0.232, 0.143, 0.13),
         (1.5, 0.215, 0.215, 0.12, 0.126), (1.517, 0.2077, 0.2077, 0.1113, 0.1211), (1.535, 0.2, 0.2, 0.102, 0.116), (1.55, 0.17, 0.17, 0.094, 0.11),
         (1.565, 0.125, 0.125, 0.086, 0.104), (1.58, 0.094, 0.094, 0.078, 0.092), (1.6, 0.075, 0.075, 0.068, 0.078),
         (1.64, 0.066, 0.066, 0.06, 0.068), (1.7, 0.06, 0.06, 0.054, 0.062)]   # neck ~half the head's width
# v39 (user circled the neck, collarbones, shoulders and top: "It looks really odd"; Haiku research, bank W272): the
# neck-to-shoulder line was one straight cone (a tent from the jaw to the arms) that met the deltoids below their top,
# a notch. Now it is concave like a real trapezius: the neck rises near-vertical to ~1.58, then the traps flare out
# nearly flat (~25 deg) and reach the shoulder at the arm tube's top (~1.54 at x 0.2), so neck, traps and deltoids
# read as one line.
# v41 density: more sides round the body (16 -> TORSO_N) and a ring every ~3.5 cm from the crotch to the chest (the seat
# and hips stretch in the spanks and bend-overs, the waist twists in the walk) and up the neck; the gap round the
# collarbone ring (1.5-1.535, reshaped in place below) and the crop top's neckline (1.43-1.5: its top ring dips to 1.42
# under the arms) stay whole so no new ring crosses them. Shared by the torso and every shell over it.
TORSO_N = 24
TORSO_X = dense(TORSO, 0.035, keep=lambda a, b: b <= 1.43 or a >= 1.535)
TORSO_OBJ = vloft("torso", SKIN, TORSO, TORSO_N, extra=TORSO_X)
# collarbones (user: "The shoulders don't look right. I think you need a collar bone to connect them"). v39 (research:
# separate bars laid on the skin read as stuck-on sticks, with a seam line along each): shaped into the torso itself.
# The ring at 1.517 (added for this; it changes nothing else) rises from the pit of the neck toward each shoulder and
# its front vertices over the collarbones stand 5 mm forward, a soft ridge; the middle pair sinks back, the pit.
def torso_front(x, z, out=0.0):
    rx, rf = ring_at(TORSO, z, 1), ring_at(TORSO, z, 3)
    return -(rf * math.sqrt(max(0.0, 1 - (x / rx) ** 2)) + out) * math.cos(math.pi / TORSO_N)
for v in TORSO_OBJ.data.vertices:
    if abs(v.co.z - 1.517) > 1e-4 or v.co.y >= 0: continue
    ax = abs(v.co.x)
    v.co.z = 1.509 + 0.022 * min(1.0, ax / 0.18)
    if ax < 0.06: v.co.y += 0.003                                              # the pit of the neck
    else: v.co.y -= 0.005 * max(0.0, min(1.0, (0.205 - ax) / 0.04))          # the collarbone, fading out at the shoulder

# ---- gold hot pants, slim belt with heart buckle ----
# skin-tight (Wren v38; user: "his pants should be super tight but only show a very very small bulge"): shells 4 mm
# over the hips and the tops of the thighs, and a tiny smooth bulge at the front
# v39 (user: "his pants come completely off"): the shorts began at 0.88 and their leg bands stopped at 0.95, so the
# torso's bottom (crotch, 0.86) and the tops of the thigh tubes (to 0.97, wider than the hips) showed through as skin
# even at rest; now they cover the torso from its bottom and the thighs to their tops, 6 mm over the skin
SH_Z0, SH_Z1, SH_OFF = 0.86, 1.0, 0.006
vloft("shorts", SHORTS, TORSO, TORSO_N, off=SH_OFF, z0=SH_Z0, z1=SH_Z1, extra=TORSO_X)
for s_, sx in (("L", 1), ("R", -1)):
    vloft("shorts_leg_" + s_, SHORTS, LEG, LEG_N, x=0.12 * sx, sx=sx, off=SH_OFF, z0=0.865, z1=0.99, extra=LEG_X)   # hem over the thigh, up to its top
_bz = 0.918
_by = front_y(TORSO, _bz, TORSO_N, SH_OFF)
for pg in ico("shorts_bulge", SHORTS, (0, _by + 0.0075, _bz), (0.026, 0.0115, 0.024), 2).data.polygons:
    pg.use_smooth = True                                 # stands 4 mm proud of the front
vloft("belt", PRIDE[5], TORSO, TORSO_N, off=0.009, z0=0.985, z1=1.012)
heart("buckle", GOLD, (0, front_y(TORSO, 0.997, TORSO_N, 0.009) - 0.004, 0.997), 0.05, 0.012)

# ---- bare midriff with abs, sequin tube top, gold heart ----
# abs (Wren v38; user: "His abs look stupid and like Legos", on six boxes; round pads then read as six bubbles): no
# bumps, drawn lines instead, the cartoon way: a groove down the middle and two shallow V lines across, in a shade a
# little darker than the skin, flush with the torso's flat front face
ABS_LINE = mat("abs_line", "d6a07e", 0.7)
def mid_y(z): return front_y(TORSO, z, TORSO_N)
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
top = vloft("torso_top", TOP, TORSO, TORSO_N, off=0.005, z0=1.19, z1=1.465, extra=TORSO_X)       # skin-tight over the pecs
# v39 (research: a strapless top cut straight round a cylinder reads as a tube): a sweetheart neckline, low between
# the pecs, swelling up over each one, dropping under the arms and across the back; the top ring is moved to
# those heights and set back on the skin there. A rolled hem (a thin closed tube) along the edge gives it thickness.
def neckline_z(u):
    """the top edge's height at angle u round the body (0 = centre front, +-pi = centre back)"""
    a = abs(u)
    front = -0.024 * math.exp(-(a / 0.3) ** 2) + 0.008 * math.exp(-((a - 0.62) / 0.25) ** 2)   # the dip, the pec swell
    # v39: low under the arms (1.42) and across the back: an edge high under the arm sat in the welded armpit, and the
    # skin folded through it when an arm went up; across the back it showed past the cape's edge
    return 1.455 + front - 0.035 * math.sin(min(a, math.pi / 2)) ** 4 + 0.015 * max(0.0, -math.cos(a))
TOP_OFF = 0.005
def on_torso(ca, sa, z, off):
    return Vector((ca * (ring_at(TORSO, z, 1) + off), -sa * (ring_at(TORSO, z, 3 if sa > 0 else 4) + off), z))
edge = []
for v in top.data.vertices:
    if abs(v.co.z - 1.465) > 1e-4 or math.hypot(v.co.x, v.co.y) < 0.05: continue    # the top ring (not its cap's middle)
    ca = v.co.x / (ring_at(TORSO, 1.465, 1) + TOP_OFF)
    sa = -v.co.y / (ring_at(TORSO, 1.465, 3 if v.co.y < 0 else 4) + TOP_OFF)
    u = math.atan2(v.co.x, -v.co.y)
    v.co = on_torso(ca, sa, neckline_z(u), TOP_OFF)
    edge.append((u, ca, sa))
edge.sort()
bm = bmesh.new()                                   # the rolled hem: 32 points round the edge, a 6-sided tube
HN, HS, HR = 32, 6, 0.0045
ring_pts = []
for i in range(HN):
    ang = 2 * math.pi * (i + 0.5) / HN               # loft angle: x = cos(ang), front (-y) = sin(ang)
    p_ = on_torso(math.cos(ang), math.sin(ang), 1.465, TOP_OFF + 0.001)
    u = math.atan2(p_.x, -p_.y)                       # its real angle round the body, as the top ring used
    ring_pts.append(on_torso(math.cos(ang), math.sin(ang), neckline_z(u) - 0.001, TOP_OFF + 0.001))
rings = []
for i, c in enumerate(ring_pts):
    t = (ring_pts[(i + 1) % HN] - ring_pts[i - 1]).normalized()
    out = Vector((c.x, c.y, 0)).normalized()
    out = (out - t * out.dot(t)).normalized()
    up = t.cross(out).normalized()
    rings.append([bm.verts.new(c + out * math.cos(2 * math.pi * k / HS) * HR + up * math.sin(2 * math.pi * k / HS) * HR)
                  for k in range(HS)])
for i in range(HN):
    for k in range(HS):
        bm.faces.new((rings[i][k], rings[i][(k + 1) % HS], rings[(i + 1) % HN][(k + 1) % HS], rings[(i + 1) % HN][k]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
obj_from_bm("torso_top_hem", bm, TOP)
heart("chest_heart", GOLD, (0, front_y(TORSO, 1.34, TORSO_N, 0.005) - 0.008, 1.34), 0.075, 0.01, rot=(math.pi / 2 - 0.1, 0, 0))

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
ARM_N = 14
ARM_D = dense_rows(ARM, 0.034)
for s, sx in (("L", 1), ("R", -1)):
    sh = (0.27 * sx, 0.0, 1.5)
    el = (0.47 * sx, 0.0, 1.22)
    wr = (0.64 * sx, -0.03, 0.97)
    # bend 0.09: the rings turn gradually through the shoulder (a 54 deg corner); at 0.03 they crossed there, pinching
    # a dark fold and a stepped block on top of the shoulder (seen in the presentation renders, Wren v38)
    # v39: the path rounds the shoulder in three small turns, not one 54 deg corner at sh (the deltoid's top-outer
    # edge came to a point, a shoulder pad, in every front view)
    # v41 density: 12 -> ARM_N sides and a ring every ~3.4 cm (ARM_D), so the deltoid, bicep and forearm curve
    # smoothly and the elbow has loops to fold over
    path_loft("arm_" + s, SKIN, [(0.16 * sx, 0, 1.49), (0.23 * sx, 0, 1.505), (0.27 * sx, 0, 1.495), (0.3 * sx, 0, 1.46), el, wr,
                                 (0.7 * sx, -0.04, 0.85)], ARM_D, ARM_N, sx=sx, bend=0.09)
    frustum("wristband_" + s, PRIDE[4 if sx > 0 else 1], 0.0, 0.04, 0.046, 0.046, 10).matrix_world = \
        Matrix.Translation(Vector(wr) - (Vector(wr) - Vector(el)).normalized() * 0.06) @ (Vector(wr) - Vector(el)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    exec(open(os.path.join(JEFF_DIR, "jeff_hands.py")).read())   # v46: the CC0 hand, 15 finger bones a side, relaxed curl, nails

_pre_head = set(scn.objects)                     # everything made from here to the hair is scaled as the head (HEAD_K)
# ---- head: face, grin, goatee, sideburns, heart shades ----
# Wren v38 (user: "add more surfaces to the head. Everything floats"): subd 3, 320 facets. v41 density: subd 4, 1280
# facets, so the skull, jaw and cheeks are round in silhouette and the skin round the mouth is finer for the visemes
# v46: the CC0-based high-quality head, eyes, teeth, gums and tongue (jeff_head.py); the old icosphere head, nose, ears,
# tube lips, box teeth and eyes are gone
JEFF_DIR = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(JEFF_DIR, "jeff_head.py")).read())
exec(open(os.path.join(JEFF_DIR, "jeff_hair.py")).read())   # v46: hair, goatee, brows, lashes, shades, hoops, hat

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
if os.environ.get("JEFF_STOP") == "head":          # dev: just the head, hair and hat (fast)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "jeff_head.blend")); sys.exit(0)

# ---- pride cape: six vertical stripes hanging from the shoulders down the back ----
# v39 (user: "Select every other vertical edge loop ... move them slightly backward ... Shade Smooth"): one connected
# sheet (it was six loose strips, so the smooth shading broke at every stripe edge), a material per stripe; the stripe
# middles sit back and the stripe edges forward, a fold per stripe that deepens toward the hem. No faces added.
CLASP_XY = (0.205, 0.045)          # v39: the gold studs on top of the shoulders; the cape's top corners tuck in behind them
def down_z(x, y, objs):
    """the highest skin under (x, y), from the given objects (the torso and arms: not the hair or hat)"""
    for k in range(12):                       # in the notch behind a shoulder nothing may be under it: step inward
        zs = []
        for ob in objs:
            hit, loc, _, _ = ob.ray_cast(Vector((x, y * (1 - 0.06 * k), 2.2)), Vector((0, 0, -1)))
            if hit: zs.append(loc.z)
        if zs: return max(zs)
    raise AssertionError("nothing under %.3f %.3f" % (x, y))
def cape():
    """v39 (user: "Cape isn't attached": its top hung 14 cm behind his back, the clasps on his chest): the top edge
    now lies across the upper back on the skin, from the back of one shoulder to the other, under the studs; below it
    the cape hangs close behind him and widens to the hem, its sides behind the arms (an extra row 9 cm down carries
    the edge round the back of each deltoid). Rows: (v, corner x, corner y, centre-back y); z = 1.52 - 1.05 v."""
    ROWS = [(0.0, 0.205, 0.06, None), (0.08, 0.24, 0.13, 0.155), (0.22, 0.275, 0.13, 0.163), (0.4, 0.33, 0.135, 0.172),
            (0.6, 0.38, 0.14, 0.18), (0.8, 0.42, 0.148, 0.19), (1.0, 0.46, 0.155, 0.2)]   # clears the top's back and hem
    cols = 12
    skin = [bpy.data.objects[n] for n in ("torso", "arm_L", "arm_R")]
    bpy.context.view_layer.update()                       # ray_cast reads the evaluated meshes
    bm = bmesh.new()
    grid = []
    for r, (v, xe, ye, yc) in enumerate(ROWS):
        fold = 0.022 * v                                   # none on the shoulders, deepening to the hem
        row = []
        for c in range(cols + 1):
            u = -1 + 2 * c / cols
            if r == 0:                                     # on the skin: an arc over the upper back, cast down
                x, y = xe * math.sin(u * math.pi / 2), ye + (0.111 - ye) * math.cos(u * math.pi / 2)
                row.append(bm.verts.new((x, y, down_z(x, y, skin) + 0.01)))
                continue
            x, y = xe * math.sin(u * math.pi / 2), ye + (yc - ye) * math.cos(u * math.pi / 2)
            n = Vector((x, y - 0.02, 0)).normalized()        # out from the body: the stripe middles back, edges forward
            p = Vector((x, y, 1.52 - 1.05 * v)) + n * fold * (1.0 if c % 2 else -0.4)
            row.append(bm.verts.new(p))
        grid.append(row)
    for r in range(len(ROWS) - 1):
        for c in range(cols):
            f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
            f.material_index = c // 2
    o = obj_from_bm("cape_cloth", bm, PRIDE[0])
    for pm in PRIDE[1:]: o.data.materials.append(pm)
    sol = o.modifiers.new("thick", "SOLIDIFY"); sol.thickness = 0.01; sol.offset = 0.0
cape()
# v39 (research: clasps sitting on no particular surface confuse the shoulder): a gold stud seated on top of each
# shoulder where the trap meets the deltoid, cast down onto the skin, the cape hanging behind it
for s_, sx in (("L", 1), ("R", -1)):
    cx, cy = CLASP_XY[0] * sx, CLASP_XY[1]
    ico("cape_clasp_" + s_, GOLD, (cx, cy, down_z(cx, cy, [bpy.data.objects["torso"], bpy.data.objects["arm_" + s_]]) + 0.004),
        (0.022, 0.022, 0.009), 1)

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

# ---- mouth cavity and lip loops (Wren v39; user: "Select the faces where the lips meet ... extrude ... inward ... a
# mouth bag", "at least two circular edge loops radiating around the lips"). The head's facets over the mouth are cut
# away and the hole is rebuilt as rings welded to its edge: the cut edge, two loops round the lips (ring 1 halfway, ring 2
# hugging the lips' outline) and a rim in the lips' parting; from the rim a dark pocket runs back into the head and closes.
# Each new vertex carries how far it follows the lips (fw_mouth), whether it is upper or lower (fw_up) and how far it
# follows the jaw (fw_jaw); add_visemes reads them, so the skin round the mouth stretches with every shape and the
# pocket opens when the jaw drops. ~130 faces.
from mathutils.bvhtree import BVHTree
def mouth_cavity():
    K = HEAD_K
    cz = hs((0, 0, 1.716)).z
    HEAD.data.transform(HEAD.matrix_world); HEAD.matrix_world = Matrix.Identity(4)
    HEAD.data.materials.append(MOUTH)
    g_fw, g_up, g_jaw = (HEAD.vertex_groups.new(name=n) for n in ("fw_mouth", "fw_up", "fw_jaw"))
    bm = bmesh.new(); bm.from_mesh(HEAD.data)
    dl = bm.verts.layers.deform.verify()               # first: adding a layer later would invalidate the vertex refs
    bvh = BVHTree.FromBMesh(bm)
    def surf_y(x, z):
        hit = bvh.ray_cast(Vector((x, -0.5, z)), Vector((0, 1, 0)))
        assert hit[0] is not None, "mouth ray missed at %.3f %.3f" % (x, z)
        return hit[0].y
    RX, RZ = 0.072 * K, 0.036 * K                      # the cut: facets whose middle falls inside this front ellipse
    cut = [f for f in bm.faces if f.calc_center_median().y < 0
           and (f.calc_center_median().x / RX) ** 2 + ((f.calc_center_median().z - cz) / RZ) ** 2 < 1]
    bmesh.ops.delete(bm, geom=cut, context="FACES")
    def ang(p): return math.atan2((p.z - cz) / RZ, p.x / RX)
    def rad(p): return math.hypot(p.x / RX, (p.z - cz) / RZ)
    # the cut's edge zigzags along the facets: split each edge once (more vertices round the mouth: 28, not 14) and set
    # every edge vertex on one ellipse, cast back onto the face, so the rings inside it are clean concentric loops
    # v41: the finer head (subd 4) already gives the cut ~30 edge vertices: split only a coarser one
    if sum(1 for e in bm.edges if e.is_boundary) < 24:
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.is_boundary], cuts=1)
    edge_vs = [v for v in bm.verts if v.is_boundary]
    rr = [rad(v.co) for v in edge_vs]
    RB = sum(rr) / len(rr)
    for v in edge_vs:
        t = ang(v.co)
        x, z = RX * RB * math.cos(t), cz + RZ * RB * math.sin(t)
        v.co = Vector((x, surf_y(x, z), z))
    print("MOUTH cut edge radius %.2f..%.2f, set to %.2f" % (min(rr), max(rr), RB))
    bnd = [min((v for v in bm.verts if v.is_boundary), key=lambda v: abs(ang(v.co)))]   # walk the cut's edge as a loop
    prev = None
    while True:
        nxt = [e.other_vert(bnd[-1]) for e in bnd[-1].link_edges if e.is_boundary and e.other_vert(bnd[-1]) is not prev]
        prev = bnd[-1]
        if nxt[0] is bnd[0]: break
        bnd.append(nxt[0])
    assert len(bnd) == sum(1 for v in bm.verts if v.is_boundary), "the cut is not one loop"
    if ang(bnd[1].co) < ang(bnd[0].co): bnd = [bnd[0]] + bnd[:0:-1]  # counter-clockwise, like the angles
    N = len(bnd)
    def ell(t, rx, rzt, rzb, lift=0.0):              # a point on an ellipse round the mouth, taller above or below
        x = rx * math.cos(t) * K
        z = cz + (rzt if math.sin(t) > 0 else rzb) * math.sin(t) * K + lift * (math.cos(t) ** 2) * K
        return x, z
    def put(v, fw, up, jaw):
        if fw > 0: v[dl][g_fw.index] = fw
        if up > 0: v[dl][g_up.index] = up
        if jaw > 0: v[dl][g_jaw.index] = jaw
    def upness(t): return max(0.0, min(1.0, 0.5 + math.sin(t) / 0.5))   # 1 above the parting, 0 below, blended at the corners
    rings = [bnd]
    for v in bnd: put(v, 0.0, upness(ang(v.co)), 0.0)
    ts = [ang(v.co) for v in bnd]
    lip_ring = [ell(t, 0.058, 0.021, 0.024) for t in ts]           # ring 2: just outside the lips' outline
    for k, (fw, mix) in enumerate(((0.28, 0.5), (0.8, 1.0))):      # ring 1 halfway from the cut, ring 2 on the outline
        ring = []
        for i, v in enumerate(bnd):
            x = v.co.x + (lip_ring[i][0] - v.co.x) * mix
            z = v.co.z + (lip_ring[i][1] - v.co.z) * mix
            nv = bm.verts.new((x, surf_y(x, z) + 0.0005 * k, z)); put(nv, fw, upness(ts[i]), 0.0)
            ring.append(nv)
        rings.append(ring)
    y0 = FACE_Y0
    ring = []                                                      # the rim, in the parting behind the lips
    for i, t in enumerate(ts):
        x, z = ell(t, 0.047, 0.0025, 0.0025, lift=0.003)
        nv = bm.verts.new((x, y0 + 0.007 * K, z)); put(nv, 1.0, upness(t), 0.0)
        ring.append(nv)
    rings.append(ring)
    # the pocket narrows with the lips (a pucker pulled the rim in past it, and its sides showed past the lip corners)
    for k, (rx, rzt, rzb, dy, fw, jaw) in enumerate(((0.044, 0.006, 0.012, 0.016, 0.6, 0.4), (0.036, 0.011, 0.018, 0.03, 0.3, 0.7))):
        ring = []                                                  # the pocket, back into the head
        for i, t in enumerate(ts):
            x, z = ell(t, rx, rzt, rzb)
            up = upness(t)
            nv = bm.verts.new((x, y0 + dy * K, z)); put(nv, fw, up, jaw * (1 - up))
            ring.append(nv)
        rings.append(ring)
    back = bm.verts.new((0, y0 + 0.038 * K, cz - 0.004 * K)); put(back, 0.0, 0.0, 0.5)
    new_faces = []
    for r in range(len(rings) - 1):
        for i in range(N):
            j = (i + 1) % N
            f = bm.faces.new((rings[r][i], rings[r][j], rings[r + 1][j], rings[r + 1][i]))
            f.material_index = 1 if r >= 3 else 0                  # skin to the rim, dark mouth inside
            new_faces.append(f)
    for i in range(N):
        f = bm.faces.new((rings[-1][i], rings[-1][(i + 1) % N], back)); f.material_index = 1
        new_faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    holes = [e for e in bm.edges if e.is_boundary]
    assert not holes, "mouth cavity left %d open edges" % len(holes)
    bm.to_mesh(HEAD.data); bm.free()
    print("MOUTH cut %d facets, %d-vertex rings, %d new faces" % (len(cut), N, len(new_faces)))
# v46: no mouth_cavity(): the CC0 head has its own mouth bag behind separate lips
def shorts_xy(a, z, out=0.0):
    """a point on the shorts' back half at angle a (radians from +X round the back), height z"""
    k = math.cos(math.pi / TORSO_N)
    return (math.cos(a) * (ring_at(TORSO, z, 1) + SH_OFF + out) * k, math.sin(a) * (ring_at(TORSO, z, 4) + SH_OFF + out) * k)
def seat_sag(a, z):
    """the load: how far the seat of the shorts sags back and down at frustum angle a (radians), height z"""
    k = max(0.0, math.sin(a)) ** 2 * max(0.0, min(1.0, (1.0 - z) / 0.1))
    return Vector((0, 0.03 * k, -0.012 * k))
bm = bmesh.new()                               # the seat: a curved patch over the back of the shorts
grid = []
SEAT_R, SEAT_C = 13, 25                         # v41: 7 x 9 -> 9 x 13 points, to follow the denser seat as it sags and stretches
for i in range(SEAT_R):
    z = SH_Z0 + 0.002 + 0.085 * i / (SEAT_R - 1)
    row = []
    for j in range(SEAT_C):
        a = math.radians(32 + 116 * j / (SEAT_C - 1))
        row.append(bm.verts.new(shorts_xy(a, z, 0.004) + (z,)))
    grid.append(row)
for i in range(SEAT_R - 1):
    for j in range(SEAT_C - 1):
        bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
obj_from_bm("stain_seat", bm, POO)
HIDE_AT["stain_seat"] = lambda p: Vector((0, 0.11, 0.93))
# stain_under (under the shorts, back half: the low camera sees it between his legs) is made from the shorts' rounded
# underside, after round_bottom below
HIDE_AT["stain_under"] = lambda p: Vector((0, 0.05, SH_Z0 - 0.002))
# v49 (user: "make an ass for Jeff. When Patrick spreads his ass it looks like he is spreading a paper"; "Butts are part
# of the legs. It blends with the legs. Not stands out as a completely separate thing"; "use haiku to find you references
# from real blender models online"): the seat is one surface, a hull, taken from a real model: the back of the hips,
# buttocks and upper thighs of Blender Studio's CC0 stylized male body (base/seat_ref.json, from base/extract_seat.py),
# a height field fitted to Jeff (wider: his thighs stand apart; the fold just under his torso's bottom; the lower back on
# his own back at the belt; a little deeper, cartoon). Every back-facing point of the hips, the thigh tops, the shorts,
# their leg bands and the seat stain inside it is pushed out onto it (each shell at its own offset), with a soft max so
# it joins what lies outside it without an edge, and the hull fades out down the thigh, at the hip's side and at the
# belt. Where it comes over the thighs the thigh tops become the cheeks' undersides. The shorts bridge a little of the
# crease (tight cloth). (Hand-made egg shapes before this read as a pillow; bank W301-W307.) The seat gets more faces first
SEAT_REF = json.load(open(os.path.join(JEFF_DIR, "base", "seat_ref.json")))
SR_HW = SEAT_REF["hip_half_width_m"]
SR_SX, SR_SZ, SR_SY = 1.4, 1.15, 1.3              # Jeff / reference: width, height, depth
SR_FOLD_V, SR_FOLD_Z = 0.42, 0.84                 # the reference's gluteal fold (v) lands at Jeff's z
SR_BACK_V, SR_BACK_W = 1.26, 0.39                 # the reference's lower back on the midline (v, w) ...
SR_BACK_Y = ring_at(TORSO, 0.99, 4)               # ... sits on Jeff's back at the belt
def _sm0(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def _smax(a, b, k):
    h = max(k - abs(a - b), 0.0) / k
    return max(a, b) + h * h * k * 0.25
def _seat_w(u, v):
    """the reference's back depth at (u, v), bilinear; None off the body (between the legs, past the hip)"""
    U, V, W = SEAT_REF["u"], SEAT_REF["v"], SEAT_REF["w"]
    fi = (u - U[0]) / (U[1] - U[0]); fj = (v - V[0]) / (V[1] - V[0])
    i0, j0 = int(math.floor(fi)), int(math.floor(fj))
    if not (0 <= i0 < len(U) - 1 and 0 <= j0 < len(V) - 1): return None
    a, b = fi - i0, fj - j0
    c = [W[j0][i0], W[j0][i0 + 1], W[j0 + 1][i0], W[j0 + 1][i0 + 1]]
    if any(x is None for x in c): return None
    return (c[0] * (1 - a) + c[1] * a) * (1 - b) + (c[2] * (1 - a) + c[3] * a) * b
def glute_mask(x, z):
    """1 over the seat, fading to 0 down the thigh, at the hip's side and at the belt"""
    return _sm0((z - 0.76) / 0.06) * (1.0 - _sm0((z - 0.985) / 0.035)) * (1.0 - _sm0((abs(x) - 0.17) / 0.06))
def _hull_raw(x, z):
    u = x / (SR_HW * SR_SX); v = SR_FOLD_V + (z - SR_FOLD_Z) / (SR_HW * SR_SZ)
    w = _seat_w(u, v)
    if w is None: return None
    return SR_BACK_Y + (w - SR_BACK_W) * SR_HW * SR_SY
def glute_hull(x, z, crease):
    """the seat's back surface y at (x, z), sunk away where the mask fades; crease > 0.014: the shorts, which bridge
    part of the crease between the cheeks"""
    m = glute_mask(x, z)
    if m <= 0.0: return None
    h = _hull_raw(x, z)
    if h is None: return None
    if crease > 0.014:
        a, b = _hull_raw(x - 0.025, z), _hull_raw(x + 0.025, z)
        if a is not None and b is not None: h = max(h, 0.5 * (a + b) - 0.01)
    return h - (1.0 - m) * 0.12
def sculpt_seat(name, off, cuts=0, crease=0.012, tube=False):
    o = bpy.data.objects[name]
    bm = bmesh.new(); bm.from_mesh(o.data)
    bm.normal_update()
    def inside(v): return v.co.y > 0.0 and 0.77 < v.co.z < 1.005 and abs(v.co.x) < 0.2 and v.normal.y > 0.1
    if cuts:
        fs = [f for f in bm.faces if len(f.verts) == 4 and any(inside(v) for v in f.verts)]
        bmesh.ops.subdivide_edges(bm, edges=list({e for f in fs for e in f.edges}), cuts=cuts, use_grid_fill=True)
        bm.normal_update()
    n = 0
    for v in bm.verts:
        if not inside(v): continue
        h = glute_hull(v.co.x, v.co.z, crease)
        if h is None: continue
        y = _smax(v.co.y, h + off, 0.015)
        y = v.co.y + (y - v.co.y) * _sm0((v.normal.y - 0.1) / 0.4)   # only what faces back (a tube's sides keep)
        if y - v.co.y < 1e-5: continue
        v.co.y = y; n += 1
    bm.to_mesh(o.data); bm.free(); o.data.update()
    print("GLUTES %s: %d verts onto the seat, %d faces" % (name, n, len(o.data.polygons)))
sculpt_seat("torso", -0.004, cuts=3)                    # the skin under the shorts sits just inside the seat
sculpt_seat("shorts", SH_OFF, cuts=3, crease=0.016)
sculpt_seat("belt", 0.009, crease=0.035)
sculpt_seat("stain_seat", SH_OFF + 0.004, crease=0.016)
for s_ in ("L", "R"):
    sculpt_seat("leg_" + s_, -0.004, cuts=2)
    sculpt_seat("shorts_leg_" + s_, SH_OFF - 0.003, cuts=2, crease=0.035)   # the leg band just under the shorts' seat
# v49 (user: "Fix the bottom panel"): the torso and the shorts ended in one flat cap at the crotch (z 0.86), which showed
# as a grey plate under the cheeks, between the thighs and in the spread's gap. Each cap is now a rounded underside: an
# even triangle mesh inside the rim (Delaunay over a 1.5 cm grid), dropping on a quarter ellipse with the distance in
# from the rim (straight down at the rim, so it carries on from the side wall; flat past BOTTOM_R), so the cheeks curve
# under into the thighs with a soft crotch between them. (Rings shrunk toward the middle met in a 63-way point and drew
# the crease's notch in as a groove: a puckered star, user markup.) The shorts' one is 6 mm lower, so they cover it.
BOTTOM_DROP, BOTTOM_R, BOTTOM_STEP = 0.03, 0.05, 0.015
from mathutils.geometry import delaunay_2d_cdt
def round_bottom(name, drop):
    o = bpy.data.objects[name]
    bm = bmesh.new(); bm.from_mesh(o.data)
    ls = bm.verts.layers.float.new("bot_s"); lr = bm.verts.layers.float_vector.new("bot_rp")   # before any vertex is held
    lm = bm.verts.layers.float.new("bot_rim")
    bm.normal_update()
    cap = max((f for f in bm.faces if f.normal.z < -0.95 and f.calc_center_median().z < SH_Z0 + 0.01),
              key=lambda f: f.calc_area())
    rim = list(cap.verts); mi = cap.material_index; z0 = sum(v.co.z for v in rim) / len(rim)
    bm.faces.remove(cap)
    n = len(rim)
    segs = [(rim[i].co.to_2d(), rim[(i + 1) % n].co.to_2d()) for i in range(n)]
    def rim_d(q):
        d = 9.0
        for a, b in segs:
            ab = b - a; t = max(0.0, min(1.0, (q - a).dot(ab) / max(ab.length_squared, 1e-12)))
            d = min(d, (q - (a + ab * t)).length)
        return d
    def inside(q):
        w = False
        for a, b in segs:
            if (a.y > q.y) != (b.y > q.y) and q.x < a.x + (q.y - a.y) * (b.x - a.x) / (b.y - a.y): w = not w
        return w
    xs = [v.co.x for v in rim]; ys = [v.co.y for v in rim]
    pts = [v.co.to_2d() for v in rim]
    y = min(ys) + BOTTOM_STEP * 0.5
    while y < max(ys):
        x = min(xs) + BOTTOM_STEP * 0.5
        while x < max(xs):
            q = Vector((x, y))
            if inside(q) and rim_d(q) > BOTTOM_STEP * 0.45: pts.append(q)
            x += BOTTOM_STEP
        y += BOTTOM_STEP
    vs, _, fs, ov, _, _ = delaunay_2d_cdt(pts, [], [list(range(n))], 1, 1e-6)
    out = {}
    for i, q in enumerate(vs):
        src = ov[i][0] if ov[i] else -1
        if 0 <= src < n: out[i] = rim[src]; continue
        t = min(1.0, rim_d(q) / BOTTOM_R)
        v = bm.verts.new((q.x, q.y, z0 - drop * math.sqrt(max(0.0, 1 - (1 - t) ** 2))))
        # each inner point remembers how far in it is (1 + s, s = 1 at the rim to 0 past BOTTOM_R; 0 = not on an
        # underside) and where it was made, so after the join its weights and its spread can follow the rim smoothly
        # (smooth_bottom, spread_key): with its own weights, points inside a thigh tube took the thigh and the rest the
        # hips, and the underside crumpled when he bent over
        v[ls] = 2.0 - t; v[lr] = v.co.copy()
        out[i] = v
    for v in rim: v[lm] = 1.0; v[lr] = v.co.copy()
    new = []
    for f in fs:
        try: new.append(bm.faces.new([out[i] for i in f]))
        except ValueError: pass
    ctr = Vector((0, 0, 1))
    for f in new:
        f.material_index = mi
        f.normal_update()
        if f.normal.z > 0: f.normal_flip()                 # every face looks down/out
    bm.to_mesh(o.data); bm.free(); o.data.update()
    print("BOTTOM %s: %d-vertex rim, %d faces inside, %.3f m down" % (name, n, len(new), drop))
round_bottom("torso", BOTTOM_DROP)
# v49 (user, on the layered shorts: "It's so jagged ... that isn't how cloths work"; Haiku research, bank W313): tight
# clothes are ONE surface taken from the body and offset a few mm (shrinkwrap / solidify), with clean hem loops; the skin
# they always cover is deleted so nothing pokes through; dirt goes on the garment's own faces, not on a floating patch.
# The shorts were three closed tube shells (seat, two leg bands) over three skin tubes, plus a stain grid floating over
# them; every place those layers crossed showed a ragged polygon line. Now: the skin under the belt (torso with its
# rounded underside, the thigh tops), each grown 1 cm, is merged into one solid (voxel remesh, the union), smoothed and
# shrunk back 6 mm (net 4 mm out; offsetting the union outward folded it over itself where the cheeks meet the thighs,
# shrinking spreads there, so the cloth bridges the fold as cloth does), and cut by smooth functions: the waist under the belt and a hem round each thigh (high at the side, low at the
# back under the cheek, at the crotch on the inside), each edge split exactly on the cut so the hem is a clean loop; the
# edge turns in 4 mm (a hem with thickness); the seat sculpt then bridges part of the crease (tight cloth).
SHORTS_VOXEL, SHORTS_OFF, SHORTS_CLOSE, SHORTS_WAIST = 0.009, 0.004, 0.006, 0.996
def hem_z(p, sx):
    """the leg opening's height round the thigh centred at x = 0.12 * sx: side 0.858, front 0.855, back 0.793, inside 0.79,
    lowest (0.778) at the inner back. v49 (user: "Ripping in Jeff's shorts"): at 0.82 the back and inside ran along the
    fold under the cheek (the rounded underside, 0.83-0.86), where the cloth lies nearly flat, so a level cut tore it into
    slivers and fins; real shorts' back hem sits on the thigh under the gluteal fold, where the cloth hangs straight down"""
    c = (p.x * sx - 0.12) / max(1e-6, math.hypot(p.x * sx - 0.12, p.y)); sn = p.y / max(1e-6, math.hypot(p.x * sx - 0.12, p.y))
    return 0.824 + 0.034 * c - 0.031 * sn
def shorts_f(p):
    """> 0 on the shorts: under the waist and above the hem of the leg on p's side"""
    sx = 1 if p.x >= 0 else -1
    return min(SHORTS_WAIST - p.z, p.z - hem_z(p, sx))
def cut_by(bm, f, eps=1e-5):
    """split every edge where f changes sign exactly on f = 0, join the splits across each face, drop what has f < 0"""
    val = {v: f(v.co) for v in bm.verts}
    for v, x in val.items():
        if abs(x) < eps: val[v] = eps
    cross = [e for e in bm.edges if (val[e.verts[0]] > 0) != (val[e.verts[1]] > 0)]
    made = []
    for e in cross:
        v0, v1 = e.verts
        t = val[v0] / (val[v0] - val[v1])
        _, nv = bmesh.utils.edge_split(e, v0, t)
        val[nv] = eps; made.append(nv)
    bmesh.ops.connect_verts(bm, verts=made)
    bmesh.ops.delete(bm, geom=[fc for fc in bm.faces if any(val.get(v, eps) < 0 for v in fc.verts)], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
def make_shorts():
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for n in ("torso", "leg_L", "leg_R"):
        tmp = bmesh.new(); tmp.from_mesh(bpy.data.objects[n].data); tmp.normal_update()
        for v in tmp.verts: v.co += v.normal * (SHORTS_OFF + SHORTS_CLOSE)   # grown first (each piece is near convex)
        me = bpy.data.meshes.new("_tmp"); tmp.to_mesh(me); tmp.free()
        bm.from_mesh(me); bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new("_union"); bm.to_mesh(me); bm.free()
    un = bpy.data.objects.new("_union", me); scn.collection.objects.link(un)
    rm = un.modifiers.new("remesh", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = SHORTS_VOXEL; rm.adaptivity = 0.0
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(un.evaluated_get(dg))
    bpy.data.objects.remove(un, do_unlink=True); bpy.data.meshes.remove(me)
    bm = bmesh.new(); bm.from_mesh(me2); bpy.data.meshes.remove(me2)
    # only the outer skin: pockets shut in between the pieces (under the cheeks, between the thigh tops) come out of the
    # remesh as shells of their own inside the solid, and the leg openings cut them open as fins
    bm.faces.ensure_lookup_table()
    seen, parts_ = set(), []
    for f0 in bm.faces:
        if f0.index in seen: continue
        comp, stack = [], [f0]; seen.add(f0.index)
        while stack:
            f = stack.pop(); comp.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); stack.append(g)
        parts_.append(comp)
    parts_.sort(key=lambda c: -sum(f.calc_area() for f in c))
    inner = [f for c in parts_[1:] for f in c]
    bmesh.ops.delete(bm, geom=inner, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    print("SHORTS union: %d shells, %d inner faces dropped" % (len(parts_), len(inner)))
    # only the region round the shorts (with a margin) before smoothing, so the rest costs nothing
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(v.co.z > SHORTS_WAIST + 0.03 or v.co.z < 0.76 for v in f.verts)], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    for _ in range(3): bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # then shrunk back in small steps, smoothed after each (W321): one 6 mm step crossed itself in the concave fold under
    # each cheek (pleated fins and a torn-looking seam across the back); a smoothing pass between 1 mm steps lets the fold
    # bridge out instead, as cloth does
    for _ in range(6):
        bm.normal_update()
        for v in bm.verts: v.co -= v.normal * (SHORTS_CLOSE / 6)
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    cut_by(bm, shorts_f)
    edge = [e for e in bm.edges if e.is_boundary]
    bm.normal_update()
    inn = {v: -v.normal.copy() for e in edge for v in e.verts}
    ex = bmesh.ops.extrude_edge_only(bm, edges=edge)
    for v in [g for g in ex["geom"] if isinstance(g, bmesh.types.BMVert)]:
        src = next((e.other_vert(v) for e in v.link_edges if e.other_vert(v) in inn), None)
        if src is not None: v.co = src.co + inn[src] * SHORTS_OFF
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum(f.calc_center_median().dot(f.normal) * f.calc_area() for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    for n in ("shorts", "shorts_leg_L", "shorts_leg_R", "stain_seat"):
        if n in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[n], do_unlink=True)
    for f in bm.faces: f.material_index = 0     # one slot (the remesh may carry the skin pieces' indices)
    o = obj_from_bm("shorts", bm, SHORTS)
    if not os.environ.get("NO_SH_SCULPT"): sculpt_seat("shorts", 0.002, crease=0.016)
    for pg in o.data.polygons: pg.use_smooth = True
    print("SHORTS: one surface, %d faces, %d hem edges" % (len(o.data.polygons), len(edge)))
    return o
SHORTS_OBJ = make_shorts()
# the seat stain (hidden until stained): the shorts' own faces over the seat and the back half of the underside, cut on
# an irregular line (a few slow waves), 2.5 mm out; it sags with the load in the "stain" key (seat_sag)
def stain_f(p):
    ax = abs(p.x)
    return min(0.142 + 0.012 * math.sin(31 * p.z + 2.0) + 0.006 * math.sin(57 * p.y) - ax,
               0.952 + 0.010 * math.sin(29 * p.x + 1.0) + 0.005 * math.sin(71 * p.x) - p.z,
               p.y + 0.012 + 0.008 * math.sin(40 * p.x))
bm = bmesh.new(); bm.from_mesh(SHORTS_OBJ.data)
cut_by(bm, stain_f)
bm.normal_update()
for v in bm.verts: v.co += v.normal * 0.0025
obj_from_bm("stain_seat", bm, POO)
def leg_pt(sx, a, z, out):
    """a point on the thigh's surface at angle a (cos a > 0 toward +X), height z, out metres proud"""
    ca, sa = math.cos(a), math.sin(a)
    rx = ring_at(LEG, z, 1 if ca * sx > 0 else 2) + out
    ry = ring_at(LEG, z, 4 if sa > 0 else 3) + out
    k = math.cos(math.pi / LEG_N)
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
CAPE_CHAIN = [Vector((0, 0.13, 1.5)), Vector((0, 0.16, 1.17)), Vector((0, 0.185, 0.82)), Vector((0, 0.205, 0.47))]   # v39: on the cape, which now hangs close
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
    # v41 (user: "Add bones if needed", for fluid movement): a toe bone from the ball of the foot to the tip of the
    # platform, so a step can roll off the toes (heel up, toes flat) instead of tipping the whole rigid boot. The foot
    # now ends at the ball (its tail was out at the toe; the head stays at the ankle). Turns are about world axes from
    # rest (turn()), so every existing action poses the foot exactly as before; the toes key at rest unless asked.
    BONES["foot." + s_] = ((0.12 * sx, 0, 0.14), (0.12 * sx, BALL_Y, 0.04), "shin." + s_)
    BONES["toe." + s_] = ((0.12 * sx, BALL_Y, 0.04), (0.12 * sx, TOE_TIP_Y, 0.035), "foot." + s_)
    BONES.update(HAND_BONES[s_])    # v46: thumb/index/middle/ring/pinky .1-.3 (jeff_hands.py); keyed at rest = relaxed curl

# v49 (user: "Add weights to Jeff's butt so that when Jake spreads it, you can tell, because it just looks like he's pulling
# on air right now"): a bone per cheek from inside the pelvis back to the cheek's middle. build_duet.py turns them out
# (about the vertical) while Patrick's hands pull the cheeks apart in duo_shit
for s_, sx in (("L", 1), ("R", -1)):
    # the pivot at the outer hip, well forward (research W299: a cheek turns out about its outer side): from there a
    # turn carries the cheek's inside out sideways more than back, so the crease opens. Same direction as before, so
    # the duet's turns (-Z on L, +Z on R = out) still hold
    BONES["butt." + s_] = ((0.15 * sx, -0.04, 0.92), (0.165 * sx, 0.04, 0.845), "hips")
exec(open(os.path.join(JEFF_DIR, "jeff_face.py")).read())   # v46: face bones (FB_BONES, ALLB), face_weights, face_shapes

def toe_w(p):
    """how much of a foot vertex the toe bone carries: 0 behind the ball, 1 in front, a smoothstep 4 cm wide across it"""
    t = max(0.0, min(1.0, (BALL_Y + 0.02 - p.y) / 0.04))
    return t * t * (3 - 2 * t)

def part_bones(name):
    """which bones may move a part; the weights blend between them by distance"""
    side = "L" if name.endswith("_L") or "_L" in name[-4:] else ("R" if name.endswith("_R") or "_R" in name[-4:] else "")
    if name.startswith("stain_drip_"): return ["thigh." + name[11], "shin." + name[11]]
    if name.startswith("stain_"): return ["hips", "thigh.L", "thigh.R"]
    if name.startswith("boot_platform"): return ["foot." + side, "toe." + side]    # v41: the front of the platform bends with the toes
    if name.startswith("boot_stiletto"): return ["foot." + side]
    if name == "boot_" + side: return ["thigh." + side, "shin." + side, "foot." + side]
    if name.startswith("boot_toe"): return ["foot." + side, "shin." + side, "toe." + side]
    if name.startswith(("boot_", "boot")): return ["shin." + side]
    if name.startswith("leg_"): return ["thigh." + side, "shin." + side]
    if name == "shorts_bulge": return ["hips"]
    if name.startswith("shorts_leg_"): return ["thigh." + name[-1], "hips"]
    if name.startswith("shorts"): return ["hips", "thigh.L", "thigh.R"]
    if name.startswith(("belt", "buckle")): return ["hips"]
    if name.startswith(("midriff", "ab_", "navel")): return ["hips", "spine"]
    if name in ("torso", "torso_top", "torso_top_hem"): return ["hips", "spine", "chest", "neck"]   # by height, see torso_w; no arm bones
    if name.startswith("chest_heart"): return ["spine", "chest"]
    if name.startswith("clavicle_"): return ["chest", "shoulder." + side]
    if name.startswith("arm_"): return ["shoulder." + side, "upperarm." + side, "forearm." + side, "hand." + side]
    if name.startswith("shoulders"): return ["chest"]
    if name.startswith("deltoid_"): return ["upperarm." + side]
    if name.startswith("cape_clasp"): return ["chest", "shoulder." + side]   # v39: they sit on the shoulder tops
    if name.startswith("cape_"): return ["cape.0", "cape.1", "cape.2", "chest"]   # by height; the top edge stays on the chest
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

# ---- lip sync (Wren v35; v39 seven visemes, user: "A/I, E, O, U, M/B/P (closed lips), F/V (lip bite), and L/N"),
# exported as glTF morph targets for tools/boss_jeff/lipsync.py ----
MOUTH_PARTS = ("lip_top", "lip_bottom", "teeth", "teeth_low", "tongue", "goatee")
MOUTH_C = hs((0, -0.12, 1.715))                    # the middle of the lips
# per shape, per part: (move xyz in metres, scale xyz about the lip centre)
VISEMES = {
    "AI":  {"lip_top": ((0, 0, 0.004), (1, 1, 1)), "lip_bottom": ((0, 0.004, -0.03), (0.95, 1, 1)),
            "goatee": ((0, 0.004, -0.026), (1, 1, 1))},
    "E":   {"lip_top": ((0, 0.003, 0.002), (1.2, 1, 1)), "lip_bottom": ((0, 0.003, -0.008), (1.2, 1, 1)),   # v39: 1.3 wide
            "teeth": ((0, 0, 0), (1.15, 1, 1)), "teeth_low": ((0, 0, 0), (1.15, 1, 1)), "goatee": ((0, 0, -0.006), (1, 1, 1))},  # poked out past the cheeks
    "O":   {"lip_top": ((0, -0.014, 0.003), (0.6, 1, 1.2)), "lip_bottom": ((0, -0.014, -0.016), (0.6, 1, 1.2)),
            "teeth": ((0, 0.01, 0), (0.6, 1, 1)), "teeth_low": ((0, 0.006, 0), (0.7, 1, 1)), "goatee": ((0, -0.004, -0.014), (1, 1, 1))},
    "U":   {"lip_top": ((0, -0.02, 0.0), (0.42, 1, 1.35)), "lip_bottom": ((0, -0.02, -0.004), (0.42, 1, 1.35)),
            "teeth": ((0, 0.01, 0), (0.5, 1, 1)), "teeth_low": ((0, 0.008, 0), (0.6, 1, 1)), "goatee": ((0, -0.006, -0.005), (1, 1, 1))},
    "MBP": {"lip_top": ((0, 0, -0.004), (1, 1, 1)), "lip_bottom": ((0, 0, 0.012), (1, 1, 1)),
            "teeth": ((0, 0.012, 0), (1, 1, 0.3)), "teeth_low": ((0, 0.008, 0), (1, 1, 1))},
    "FV":  {"lip_bottom": ((0, 0.008, 0.009), (1, 1, 0.8)), "teeth": ((0, -0.002, -0.001), (1, 1, 1)),
            "teeth_low": ((0, 0.012, 0), (1, 1, 1)), "tongue": ((0, 0.01, -0.003), (1, 1, 1))},   # lower lip tucked: teeth, tongue back
    "LN":  {"lip_top": ((0, 0, 0.002), (1.05, 1, 1)), "lip_bottom": ((0, 0.002, -0.014), (1.05, 1, 1)),
            "goatee": ((0, 0.002, -0.012), (1, 1, 1))},
}
VISEME_NAMES = list(VISEMES)
JAW = {"AI": -0.026, "E": -0.006, "O": -0.014, "U": -0.005, "MBP": 0.006, "FV": 0.0, "LN": -0.012}   # lower teeth, tongue, pocket floor

def part_move(tab, part, co):
    """where a vertex of `part` at co goes under a (move, scale) table entry"""
    if part not in tab: return co.copy()
    mv, sc = tab[part]
    r = co - MOUTH_C
    return MOUTH_C + Vector((r.x * sc[0], r.y * sc[1], r.z * sc[2])) + Vector(mv)

def viseme_pos(key, part, co):
    if part in ("teeth_low", "tongue"):
        new = part_move(VISEMES[key], part, co) + Vector((0, 0, JAW[key]))
        if part == "tongue" and key == "LN":                       # the tip curls up behind the top teeth
            front = max(0.0, min(1.0, (FACE_Y0 + 0.03 - co.y) / 0.03))
            new += Vector((0, 0.004 * front, (0.012 - JAW[key]) * front ** 1.5))
        return new
    return part_move(VISEMES[key], part, co)

def skin_follow(pos_fn, co, fw, up, jaw, jaw_dz):
    """the move of a vertex of the skin round the mouth (or of the cavity): it follows the top lip above the parting and
    the bottom lip below, by fw, and the jaw by jaw; pos_fn(part, co) gives a lip's rule at co (None: no move)"""
    d = Vector()
    if fw > 0:
        c = Vector((max(-0.055, min(0.055, co.x)), co.y, co.z))    # corner-based rules: no runaway beyond the lips' ends
        for part, k in (("lip_top", up), ("lip_bottom", 1 - up)):
            if k <= 0: continue
            n = pos_fn(part, c)
            if n is not None: d += (n - c) * k * fw
    if jaw > 0: d += Vector((0, 0, jaw_dz * jaw))
    return d

# ---- expressions (Wren v35, user: "add more expression to his face"): eight shapes on top of the mouth ones ----
def face_tag(name):
    if name in MOUTH_PARTS or name in ("head", "goatee_hair"): return name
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
        if tag == "teeth_low": return co + Vector((0, 0.012, 0))     # v39: they showed in front of the tucked lip
        if tag == "tongue": return co + Vector((0, 0.01, -0.004))
        if tag == "mouth": return Vector((co.x, co.y + 0.006, MOUTH_C.z + (co.z - MOUTH_C.z) * 0.3))
        if tag == "lip_top": return co + Vector((0, 0, 0.004 * corner))
    if key == "blink":
        if tag.startswith(("eye_", "pupil_")): return Vector((co.x, co.y, cen.z + (co.z - cen.z) * 0.08))
        if tag == "lash": return co + Vector((0, 0, -0.006))
    return None

# Godot's Compatibility renderer applies only a mesh's first 16 blend shapes (W253). v39: 7 visemes + 11 expressions is
# 18, so the face is its own mesh, Jeff_face (head, lips, teeth, tongue, goatee, cheeks): the 7 visemes and the 4
# expressions that move the mouth or cheeks (11). The body mesh keeps the brows, shades, eyes and drool (7); "stain"
# lives on Jeff_stain with the seat and the shorts. The game sets a shape by name on every mesh that has it.
FACE_EXPRESSIONS = ["smile", "frown", "bite", "blush"]
EXPRESSIONS = ["brow_up_L", "brow_up_R", "brow_angry", "brow_sad", "peek", "blink", "drool"]
STAIN_EXPRESSIONS = ["stain"]
FACE_PARTS = ("head", "teeth", "teeth_low", "tongue", "goatee", "goatee_hair", "cheek_L", "cheek_R", "brow_L", "brow_R", "lash_L", "lash_R")   # v46: the shape-keyed parts only

def add_visemes(ob, visemes=True, expressions=EXPRESSIONS):
    ob.shape_key_add(name="Basis", from_mix=False)
    fgi = {g.name: g.index for g in ob.vertex_groups if g.name.startswith("fw_")}
    fwv = {}                                                   # vertex -> (follow lips, upper, follow jaw), the mouth's skin
    for v in ob.data.vertices:
        ws = {g.group: g.weight for g in v.groups}
        f = tuple(ws.get(fgi.get(n, -1), 0.0) for n in ("fw_mouth", "fw_up", "fw_jaw"))
        if f[0] > 0 or f[2] > 0: fwv[v.index] = f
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
    for key in (VISEME_NAMES if visemes else []):
        sk = ob.shape_key_add(name=key, from_mix=False)
        for vi, part in part_of.items():
            co = sk.data[vi].co.copy()
            if part == "head":
                if vi in fwv:
                    sk.data[vi].co = co + skin_follow(lambda pt, c: viseme_pos(key, pt, c), co, *fwv[vi], JAW[key])
            elif part in MOUTH_PARTS:
                sk.data[vi].co = viseme_pos(key, part, co)
    for key in expressions:
        sk = ob.shape_key_add(name=key, from_mix=False)
        for vi, part in part_of.items():
            co = sk.data[vi].co.copy()
            if part == "head":
                if vi in fwv:
                    sk.data[vi].co = co + skin_follow(lambda pt, c: expression(key, pt, c, cen[pt]) if pt in cen else None,
                                                      co, fwv[vi][0], fwv[vi][1], 0.0, 0.0)
                continue
            if key == "blush" and vi in blush_full: new = blush_full[vi]
            elif key in ("drool", "stain"):
                new = hide_full[vi] if (vi in hide_full and part.startswith(key)) else None
                if key == "stain" and part == "shorts": new = co + seat_sag(math.atan2(co.y / 0.65, co.x), co.z)
            else: new = expression(key, part, co, cen[part])
            if new is not None: sk.data[vi].co = new
    for g in [g for g in ob.vertex_groups if g.name.startswith(("tag_", "fw_"))]: ob.vertex_groups.remove(g)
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
        if o.name in ("torso", "torso_top", "torso_top_hem"):   # v38: one tube crotch to skull, weighted by height (by distance the
            ws = torso_w(p)                      # traps would follow the neck and the glutes a thigh)
        elif names[0] == "cape.0":   # by height down the chain, not by distance: the cape's sides are far from its centre line
            t = min(2.5, max(0.5, (1.52 - p.z) / 1.05 * 3))
            ws = [max(0.0, 1 - abs(t - (i + 0.5))) for i in range(3)]
            c = max(0.0, min(1.0, (p.z - 1.4) / 0.1))   # v39: the top edge lies on his back: it moves with the chest
            ws = [w * (1 - c) for w in ws] + [c]
        elif names[-1].startswith("toe."):   # v41: by distance between foot and shin, then the toe takes its smooth share across the ball
            ws = [1.0 / (seg_dist(p, Vector(ALLB[n][0]), Vector(ALLB[n][1])) ** 4 + 1e-6) for n in names[:-1]]
            wt = toe_w(p)
            ws = [w / sum(ws) * (1 - wt) for w in ws] + [wt]
        else:
            ws = [1.0 / (seg_dist(p, Vector(ALLB[n][0]), Vector(ALLB[n][1])) ** 4 + 1e-6) for n in names]
        tot = sum(ws)
        for n, w in zip(names, ws):
            if w / tot > 0.02: groups[n].add([v.index], w / tot, "REPLACE")
# ---- matched weights where the arm tube and the torso overlap (v39, user: "The vertices on the arm and the vertices on
# the torso that occupy the exact same space must have the exact same weight values"): like a Data Transfer modifier,
# each torso, crop-top and deltoid vertex inside or within 3.5 cm of an arm tube takes that tube's weights there (blended
# out with distance, and below the armpit so the flanks stay on the spine), so raising an arm moves both alike.
def match_arm_weights():
    bpy.context.view_layer.update()
    for s_ in ("L", "R"):
        arm = bpy.data.objects["arm_" + s_]
        mw = arm.matrix_world
        bm = bmesh.new(); bm.from_mesh(arm.data); bm.transform(mw)
        bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
        bvh = BVHTree.FromBMesh(bm)
        aw = {}                                                   # arm vertex -> {bone: weight}
        gn = {g.index: g.name for g in arm.vertex_groups}
        for v in arm.data.vertices: aw[v.index] = {gn[g.group]: g.weight for g in v.groups}
        moved = 0
        for name in ("torso", "torso_top", "torso_top_hem", "deltoid_" + s_):
            o = bpy.data.objects.get(name)
            if o is None: continue
            omw = o.matrix_world
            for v in o.data.vertices:
                p = omw @ v.co
                if p.x * (1 if s_ == "L" else -1) < 0.05: continue
                loc, nrm, fi, d = bvh.find_nearest(p)
                if loc is None: continue
                inside = (p - loc).dot(nrm) < 0
                t = 1.0 if inside else max(0.0, 1 - d / 0.035)
                t *= max(0.0, min(1.0, (p.z - 1.24) / 0.1)) if not name.startswith("deltoid") else 1.0
                if t <= 0: continue
                f = bm.faces[fi]
                vs = sorted(f.verts, key=lambda q: (q.co - loc).length)
                tw = aw[vs[0].index]
                cur = {o.vertex_groups[g.group].name: g.weight for g in v.groups}
                tot = sum(cur.values()) or 1.0
                mix = {}
                for k in set(cur) | set(tw):
                    mix[k] = (1 - t) * cur.get(k, 0.0) / tot + t * tw.get(k, 0.0)
                for k, w in mix.items():
                    g = o.vertex_groups.get(k) or o.vertex_groups.new(name=k)
                    if w > 0.01: g.add([v.index], w, "REPLACE")
                    else: g.remove([v.index])
                moved += 1
        bm.free()
        print("ARM WEIGHTS %s: %d torso/deltoid vertices matched to the arm tube" % (s_, moved))
match_arm_weights()

# ---- the arms welded to the torso (v39; user: "Why cant you seem to get his arms right?"). Each arm was a loose tube
# pushed into the torso: whatever the shoulder's shape, the joint showed as a seam with a corner on top, and its buried
# inner end folded out of the armpit when the arm went up (research, bank W272: weld the arm to the torso at one seam).
# An exact boolean union makes torso and arms one surface; the buried part of each arm is gone. Both sides already
# carry matched weights (match_arm_weights), so the seam deforms as one. The seam and the skin within 2.5 cm of it are
# relaxed into a soft fillet and kept smooth-shaded (vertex group "seam_soft", read by the shading pass).
def weld_arms():
    torso = bpy.data.objects["torso"]
    bpy.context.view_layer.update()
    bm0 = bmesh.new(); bm0.from_mesh(torso.data); bvh_t = BVHTree.FromBMesh(bm0)
    arm_bvh = []
    # the exact boolean carries the arm's vertex groups over by slot, not by name (the wrists came out weighted to
    # "chest", Wren v39): snapshot every vertex's weights by name, torso and arms, and put them back after the union
    from mathutils.kdtree import KDTree
    snap = []                                             # (position, {bone: weight})
    for ob in [torso] + [bpy.data.objects["arm_" + s_] for s_ in ("L", "R")]:
        gn = {g.index: g.name for g in ob.vertex_groups}
        snap += [(v.co.copy(), {gn[g.group]: g.weight for g in v.groups}) for v in ob.data.vertices]
    kd = KDTree(len(snap))
    for i, (co, _) in enumerate(snap): kd.insert(co, i)
    kd.balance()
    for s_ in ("L", "R"):
        arm = bpy.data.objects["arm_" + s_]
        b = bmesh.new(); b.from_mesh(arm.data); arm_bvh.append(BVHTree.FromBMesh(b)); b.free()
        for g in arm.vertex_groups:
            if torso.vertex_groups.get(g.name) is None: torso.vertex_groups.new(name=g.name)
        mod = torso.modifiers.new("weld_" + s_, "BOOLEAN")
        mod.operation, mod.solver, mod.object = "UNION", "EXACT", arm
        mod.use_self, mod.use_hole_tolerant = True, True  # the arm tube's bent shoulder rings touch: a plain union came out empty
        bpy.ops.object.select_all(action="DESELECT"); torso.select_set(True)
        bpy.context.view_layer.objects.active = torso
        n0 = len(torso.data.polygons)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        print("WELD %s: torso %d -> %d faces" % (s_, n0, len(torso.data.polygons)))
        bpy.data.objects.remove(arm)
    bm0.free()
    me = torso.data
    gi = {g.name: g.index for g in torso.vertex_groups}
    W = []
    for v in me.vertices:
        co, i, d = kd.find(v.co)
        W.append({gi[k]: x for k, x in snap[i][1].items()} if d < 1e-5 else {})
        for g in list(v.groups): torso.vertex_groups[g.group].remove([v.index])
        for k, x in W[-1].items(): torso.vertex_groups[k].add([v.index], x, "REPLACE")
    # the boolean's new seam vertices: give each the mean of its weighted neighbours, ring by ring
    adj = [[] for _ in me.vertices]
    for e in me.edges:
        a_, b_ = e.vertices; adj[a_].append(b_); adj[b_].append(a_)
    todo = [i for i, w in enumerate(W) if not w]
    n_fill = len(todo)
    for _ in range(20):
        left, new = [], {}
        for i in todo:
            nb = [W[j] for j in adj[i] if W[j]]
            if not nb: left.append(i); continue
            acc = {}
            for w in nb:
                for k, x in w.items(): acc[k] = acc.get(k, 0.0) + x / len(nb)
            new[i] = acc
        for i, w in new.items():
            W[i] = w
            for k, x in w.items(): torso.vertex_groups[k].add([i], x, "REPLACE")
        todo = left
        if not todo: break
    assert not todo, "%d welded vertices left without weights" % len(todo)
    soft = torso.vertex_groups.new(name="seam_soft")
    bm = bmesh.new(); bm.from_mesh(torso.data)
    dd = [(bvh_t.find_nearest(v.co)[3], min(b.find_nearest(v.co)[3] for b in arm_bvh)) for v in bm.verts]
    print("WELD dist stats: min torso-and-arm max(dt,da) = %.6f" % min(max(a_, b_) for a_, b_ in dd))
    seam = [v for v, (dt, da) in zip(bm.verts, dd) if dt < 1e-4 and da < 1e-4]
    near = set()
    for v in bm.verts:
        if min((v.co - q.co).length for q in seam) < 0.025: near.add(v)
    for _ in range(3):
        bmesh.ops.smooth_vert(bm, verts=list(near), factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    near_i = [v.index for v in near]
    bm.to_mesh(torso.data); bm.free()
    soft.add(near_i, 1.0, "REPLACE")
    # v41: the collarbone ridge (the reshaped 1.517 ring and the skin up to the 1.535 ring) shades smooth too: with
    # 24 sides its outer vertices sit 4-6 mm under the next ring where the arm tube meets it, and the 40 deg rule
    # marked two 45 deg folds there sharp, a dark notch at the front of each shoulder
    soft.add([v.index for v in torso.data.vertices if v.co.y < 0 and 0.06 < abs(v.co.x) < 0.24 and 1.495 < v.co.z < 1.545],
             1.0, "REPLACE")
    print("WELD arms into the torso: %d seam vertices (%d weighted from neighbours), %d relaxed; torso now %d faces"
          % (len(seam), n_fill, len(near), len(torso.data.polygons)))
weld_arms()
parts = [o for o in scn.objects if o.type == "MESH"]

# ---- shells take the welded skin's weights (v39): the crop top, its hem and the shoulder studs copy, per vertex, the
# weights of the nearest point of the torso-and-arms skin under them (a Data Transfer), so they ride it exactly when an
# arm goes up (with their own weights the top's edge peeled off the raised shoulder and the stud floated above it)
def skin_source(names):
    """BVHs and per-vertex weights (by bone name) of the skin objects given"""
    out = []
    bpy.context.view_layer.update()
    for n in names:
        o = bpy.data.objects[n]
        bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world); bm.faces.ensure_lookup_table()
        gname = {g.index: g.name for g in o.vertex_groups}
        out.append((bm, BVHTree.FromBMesh(bm),
                    [{gname[g.group]: g.weight for g in v.groups if gname[g.group] != "seam_soft"} for v in o.data.vertices]))
    return out

def skin_weights_at(src, p):
    """(distance, {bone: weight}, inside) of the nearest skin point to p, blended over that face's corners"""
    best = None
    for bm, bvh, TW in src:
        loc, nrm, fi, d = bvh.find_nearest(p)
        if loc is not None and (best is None or d < best[0]): best = (d, bm, fi, loc, nrm, TW)
    d, bm, fi, loc, nrm, TW = best
    ws, tot = {}, 0.0
    for q in bm.faces[fi].verts:
        k = 1.0 / ((q.co - loc).length + 1e-5); tot += k
        for g, x in TW[q.index].items(): ws[g] = ws.get(g, 0.0) + k * x
    return d, {g: x / tot for g, x in ws.items()}, (p - loc).dot(nrm) < 0

def copy_skin_weights(names, skin=("torso",)):
    src = skin_source(skin)
    for n in names:
        o = bpy.data.objects[n]
        for g in [g for g in o.vertex_groups if not g.name.startswith(("tag_", "fw_"))]: o.vertex_groups.remove(g)
        mw = o.matrix_world
        for v in o.data.vertices:
            _, ws, _ = skin_weights_at(src, mw @ v.co)
            for g, x in ws.items():
                if x > 0.01: (o.vertex_groups.get(g) or o.vertex_groups.new(name=g)).add([v.index], x, "REPLACE")
    for bm, _, _ in src: bm.free()

# ---- the hips (v39, user: "In a lot of animations his pants come completely off and he's naked on his bottom half"):
# the torso's bottom followed only the hips while the thigh tubes swung inside it, and the shorts had weights of their
# own, so thigh and crotch skin pushed out through them. Torso vertices inside or within 3 cm of a thigh tube now take
# that tube's weights (below the belt), and the shorts, belt, buckle and stain pieces copy the skin under them.
def match_leg_weights():
    src_by_side = {s_: skin_source(["leg_" + s_]) for s_ in ("L", "R")}
    torso = bpy.data.objects["torso"]
    moved = 0
    for v in torso.data.vertices:
        p = v.co
        if p.z > 1.02: continue
        s_ = "L" if p.x > 0 else "R"
        d, tw, inside = skin_weights_at(src_by_side[s_], p)
        t = 1.0 if inside else max(0.0, 1 - d / 0.03)
        t *= max(0.0, min(1.0, (1.0 - p.z) / 0.08))
        if t <= 0: continue
        cur = {torso.vertex_groups[g.group].name: g.weight for g in v.groups if torso.vertex_groups[g.group].name != "seam_soft"}
        tot = sum(cur.values()) or 1.0
        mix = {k: (1 - t) * cur.get(k, 0.0) / tot + t * tw.get(k, 0.0) for k in set(cur) | set(tw)}
        for k, w in mix.items():
            g = torso.vertex_groups.get(k) or torso.vertex_groups.new(name=k)
            if w > 0.01: g.add([v.index], w, "REPLACE")
            else: g.remove([v.index])
        moved += 1
    for src in src_by_side.values():
        for bm, _, _ in src: bm.free()
    print("LEG WEIGHTS: %d torso vertices matched to the thigh tubes" % moved)
match_leg_weights()
copy_skin_weights(["torso_top", "torso_top_hem", "cape_clasp_L", "cape_clasp_R"])
copy_skin_weights([o.name for o in parts if o.name.startswith(("shorts", "belt", "buckle", "stain_"))], ("torso", "leg_L", "leg_R"))
# v49: the skin the shorts always cover goes (Haiku research: delete the body under tight clothes, so nothing pokes
# through when he bends); faces more than 1.2 cm inside the shorts' edges, after the shorts copied their weights from it
def cut_covered_skin():
    for n in ("torso", "leg_L", "leg_R"):
        o = bpy.data.objects[n]
        bm = bmesh.new(); bm.from_mesh(o.data)
        dead = [f for f in bm.faces if all(shorts_f(v.co) > 0.012 for v in f.verts)]
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(o.data); bm.free(); o.data.update()
        print("UNDER SHORTS: %s lost %d faces" % (n, len(dead)))
cut_covered_skin()
for s_ in ("L", "R"):                               # v46: the CC0 hands' own weights (hand bone + finger chains)
    o = bpy.data.objects["hand_" + s_]
    for g in [g for g in o.vertex_groups if not g.name.startswith(("tag_", "fw_"))]: o.vertex_groups.remove(g)
    for vi, ws in enumerate(HAND_W[s_]):
        for n, x in ws.items(): (o.vertex_groups.get(n) or o.vertex_groups.new(name=n)).add([vi], x, "REPLACE")
face_weights()                                     # v46: head / jaw / neck, teeth, tongue, eyes, shades (jeff_face.py)

# three skinned meshes (W253): the stain parts and the shorts it sits on, the face (v39) and the body
STAIN_PARTS = [o for o in parts if o.name.startswith("stain_") or o.name == "shorts"]
FACE_OBJS = [o for o in parts if o.name in FACE_PARTS]
BODY_PARTS = [o for o in parts if o not in STAIN_PARTS and o not in FACE_OBJS]
bpy.ops.object.select_all(action="DESELECT")
for o in FACE_OBJS: o.select_set(True)
bpy.context.view_layer.objects.active = HEAD
bpy.ops.object.join()
face = bpy.context.view_layer.objects.active
face.name = "Jeff_face"; face.data.name = "Jeff_face"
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
for o in (jeff, stain, face):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
def cut_neck_cap(o, z0=1.645):
    """v49: the body's neck ran up to z 1.70, inside Jeff_face's head (whose skin reaches down to 1.56): with the jaw
    open its pale top filled the mouth. Its skin faces wholly above z0 go (the face's neck covers the cut)."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    skin = [i for i, m in enumerate(o.data.materials) if m and m.name == "skin"]
    dead = [f for f in bm.faces if f.material_index in skin and all(v.co.z > z0 and abs(v.co.x) < 0.09 and abs(v.co.y) < 0.09 for v in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(o.data); bm.free(); o.data.update()
    print("NECK CAP: %d body faces cut above z %.3f" % (len(dead), z0))
cut_neck_cap(jeff)
# v49: the cheeks on butt.L / butt.R, on the body (the skin under the shorts) and the stain mesh (the shorts) alike: full
# over each cheek's middle, fading to its edge, to nothing at the crack (so it opens) and toward the hips' front
def _sm(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def butt_weights(o):
    n = 0
    for s_, sx in (("L", 1), ("R", -1)):
        g = o.vertex_groups.get("butt." + s_) or o.vertex_groups.new(name="butt." + s_)
        names = {gg.index: gg.name for gg in o.vertex_groups}
        for v in o.data.vertices:
            p = v.co
            if sx * p.x < -0.004: continue
            d = math.hypot((p.x - 0.085 * sx) / 0.095, (p.z - 0.9) / 0.10)
            w = 0.9 * _sm((sx * p.x + 0.004) / 0.016) * _sm(p.y / 0.05) * (1.0 - _sm((d - 0.55) / 0.45))
            # v49 glutes: the inside of the cheek parts, its outside (by the pivot) barely moves; the whole cheek turns,
            # its underside on the thigh tops too (pinned there, the cheek lifted off it), fading out down the thigh
            w *= (1.0 - 0.6 * _sm((sx * p.x - 0.06) / 0.09)) * _sm((p.z - 0.78) / 0.07)
            if w < 0.005: continue
            cur = {names[e.group]: e.weight for e in v.groups if names[e.group] != "butt." + s_ and e.weight > 0}
            tot = sum(cur.values()) or 1.0
            new = {k: x / tot * (1.0 - w) for k, x in cur.items()}; new["butt." + s_] = w
            keep = dict(sorted(new.items(), key=lambda kv: -kv[1])[:4]); kt = sum(keep.values())
            for k in cur: o.vertex_groups[k].remove([v.index])
            for k, x in keep.items(): (o.vertex_groups.get(k) or o.vertex_groups.new(name=k)).add([v.index], x / kt, "REPLACE")
            n += 1
    print("BUTT weights %s: %d verts" % (o.name, n))
# v49: one weight field over the whole seat, every layer alike: the thigh tops now form the cheeks' undersides, and with
# their own thigh weights the underside bent away with the leg when he bends over while the cheek stayed on the hips (it
# tore). On and near the seat hull a point goes from all thigh at z 0.78 to all hips at 0.88, faded in at the hull's rim
def seat_weights(o):
    n = 0
    names = {g.index: g.name for g in o.vertex_groups}
    for v in o.data.vertices:
        p = v.co
        if p.y <= 0.02 or not 0.74 < p.z < 1.0: continue
        h = glute_hull(p.x, p.z, 0.035)
        if h is None or p.y < h - 0.03: continue
        k = glute_mask(p.x, p.z) * _sm((p.y - (h - 0.03)) / 0.015)
        if k <= 0.0: continue
        s_ = "L" if p.x > 0 else "R"
        t = _sm((p.z - 0.78) / 0.1)
        field = {"thigh." + s_: 1.0 - t, "hips": t}
        # bone weights only: the tag_ groups (W323: mixed in here, the stain_seat's tag was renormalised away or dropped
        # from the top 4 on the cheeks, so 983 of its 1606 vertices never collapsed and the stain showed at rest)
        cur = {names[e.group]: e.weight for e in v.groups if e.weight > 0 and not names[e.group].startswith(("tag_", "fw_"))}
        tot = sum(cur.values()) or 1.0
        mix = {g: (1 - k) * cur.get(g, 0.0) / tot + k * field.get(g, 0.0) for g in set(cur) | set(field)}
        keep = dict(sorted(mix.items(), key=lambda kv: -kv[1])[:4]); kt = sum(keep.values())
        for g in cur: o.vertex_groups[g].remove([v.index])
        for g, x in keep.items():
            if x > 0.001: (o.vertex_groups.get(g) or o.vertex_groups.new(name=g)).add([v.index], x / kt, "REPLACE")
        n += 1
    print("SEAT weights %s: %d verts" % (o.name, n))
for o in (jeff, stain): seat_weights(o)
from mathutils.kdtree import KDTree
def _bottom(o):
    """[(vertex index, s, [(rim vertex index, weight)])] of o's rounded undersides (round_bottom): the 4 rim points
    nearest where it was made, by inverse distance"""
    a, b, m = (o.data.attributes.get(k) for k in ("bot_s", "bot_rp", "bot_rim"))
    if a is None or b is None or m is None: return []
    rim = [v.index for v in o.data.vertices if m.data[v.index].value > 0.5]
    if not rim: return []                               # the skin's underside went with the skin under the shorts
    kd = KDTree(len(rim))
    for i in rim: kd.insert(Vector(b.data[i].vector).to_2d().to_3d(), i)
    kd.balance()
    out = []
    for v in o.data.vertices:
        sv = a.data[v.index].value
        if sv == 0.0: continue
        near = kd.find_n(Vector(b.data[v.index].vector).to_2d().to_3d(), 4)
        ws = [(ri, 1.0 / (d + 0.004) ** 2) for _, ri, d in near]
        tot = sum(w for _, w in ws)
        out.append((v.index, sv - 1.0, [(ri, w / tot) for ri, w in ws]))
    return out
def smooth_bottom(o):
    """v49: an underside's weights run from its rim's (at each point's own rim point) to the rim's average at its middle"""
    dome = _bottom(o)
    if not dome: return
    names = {g.index: g.name for g in o.vertex_groups}
    def bw(i): return {names[e.group]: e.weight for e in o.data.vertices[i].groups if names[e.group] in ALLB and e.weight > 0}
    rims = {ri for _, _, rw in dome for ri, _ in rw}
    wc = {}
    for ri in rims:
        for g, x in bw(ri).items(): wc[g] = wc.get(g, 0.0) + x / len(rims)
    for vi, s, rw in dome:
        wr = {}
        for ri, k in rw:
            for g, x in bw(ri).items(): wr[g] = wr.get(g, 0.0) + k * x
        mix = {g: s * wr.get(g, 0.0) + (1 - s) * wc.get(g, 0.0) for g in set(wr) | set(wc)}
        keep = dict(sorted(mix.items(), key=lambda kv: -kv[1])[:4]); kt = sum(keep.values())
        for g in bw(vi): o.vertex_groups[g].remove([vi])
        for g, x in keep.items():
            if x > 0.001: (o.vertex_groups.get(g) or o.vertex_groups.new(name=g)).add([vi], x / kt, "REPLACE")
    print("BOTTOM weights %s: %d underside verts from %d rim verts" % (o.name, len(dome), len(rims)))
for o in (jeff, stain): smooth_bottom(o)
# v49: the spread is a shape key, not cheek weights. Weighting the cheeks to butt.L / butt.R and sliding or turning them
# flattened both into one slab (their weights are broad) and could not sink the crease. "spread" moves every layer of
# the seat by one field of its rest position: each cheek slides out sideways (full from 3 cm off the crease, fading out
# toward the hip's side, down the thigh and up at the waist) and the crease between them sinks, so it opens into a
# valley. butt.L / butt.R stay as bones with no weights: build_duet slides them by SPREAD_SLIDE and the game sets
# "spread" from that slide (boss.gd), so Patrick's hands (aimed at points on those bones) move with the cheeks.
SPREAD_SLIDE, SPREAD_SINK = 0.032, 0.024
def spread_key(o):
    """after add_visemes: relative to the basis, where the hidden stain parts are collapsed (a key made before it
    brought the seat stain back as a dark sheet); the field is read at each vertex's own place"""
    base = o.data.shape_keys.key_blocks["Basis"]
    k = o.shape_key_add(name="spread", from_mix=False)
    k.value = 0.0; k.slider_min = 0.0; k.slider_max = 1.0     # v57: default 1.0 exported the butt spread + stain shown in rest
    def field(p):
        if p.y <= 0.0 or not 0.76 < p.z < 1.02: return None
        h = glute_hull(p.x, p.z, 0.035)
        if h is None: return None
        near = _sm((p.y - (h - 0.04)) / 0.02)
        vz = _sm((p.z - 0.78) / 0.06) * (1.0 - _sm((p.z - 0.96) / 0.05))
        ax = abs(p.x)
        lat = _sm((ax - 0.003) / 0.03) * (1.0 - _sm((ax - 0.15) / 0.08))   # the whole cheek moves (a fade inside it boxed it)
        return Vector((math.copysign(SPREAD_SLIDE * lat, p.x) * vz * near, -SPREAD_SINK * math.exp(-(ax / 0.03) ** 2) * vz * near, 0.0))
    dome = {vi: (sv, rw) for vi, sv, rw in _bottom(o)}   # an underside moves with its rim, less toward its middle
    dd = {}
    for i, v in enumerate(o.data.vertices):
        if i in dome:
            sv, rw = dome[i]; d = Vector()
            for ri, wk in rw:
                f = field(o.data.vertices[ri].co)
                if f is not None: d += f * wk
            d = d * sv
        else:
            d = field(v.co)
        if d is not None: dd[i] = d
    # v49: the move smoothed over the mesh (neighbours average, 8 passes): the one-surface shorts bridge the crease, and
    # read point by point the narrow sink in its middle (3 cm wide) against the cheeks sliding apart folded their
    # underside over itself in dark spikes; smoothed, the cloth stretches across instead
    nb = {}
    for e in o.data.edges:
        a_, b_ = e.vertices
        if a_ in dd or b_ in dd: nb.setdefault(a_, []).append(b_); nb.setdefault(b_, []).append(a_)
    for _ in range(8):
        new_ = {}
        for i, js in nb.items():
            avg = sum((dd.get(j, Vector()) for j in js), Vector()) / len(js)
            new_[i] = dd.get(i, Vector()) * 0.5 + avg * 0.5
        dd = new_
    n = 0
    for i, d in dd.items():
        if abs(d.x) + abs(d.y) < 1e-5: continue
        k.data[i].co = base.data[i].co + d; n += 1
    print("SPREAD key %s: %d verts" % (o.name, n))

# shading (Wren v38 smooth by angle; v39, user: "Mark Sharp ... the organic parts look high-poly and smooth, while the
# accessories retain their crisp, stylized geometric edges"): every face shades smooth, and an edge is marked sharp where
# two materials meet or where it bends more than 40 deg (skin, cloth, hair) or 30 deg (the hard parts: gold hearts and
# trim, the heart shades, the white boot cuffs, platforms and hearts, teeth, lashes). No faces added (glTF exports the
# split normals). No seams: Jeff has no textures, one colour per material.
HARD_MATS = {"gold", "lens", "boot_trim", "teeth", "lash", "abs_line"}
for o in (jeff, stain, face):
    for p in o.data.polygons: p.use_smooth = True
    hard = [m.name in HARD_MATS for m in o.data.materials]
    sg = o.vertex_groups.get("seam_soft")
    soft = {v.index for v in o.data.vertices if sg and any(g.group == sg.index for g in v.groups)}
    bm = bmesh.new(); bm.from_mesh(o.data)
    n_sharp = 0
    for e in bm.edges:
        if len(e.link_faces) != 2: continue
        if e.verts[0].index in soft and e.verts[1].index in soft:
            e.smooth = True; continue                      # the welded shoulder seam: always smooth
        f0, f1 = e.link_faces
        lim = math.radians(30 if (hard[f0.material_index] or hard[f1.material_index]) else 40)
        e.smooth = not (f0.material_index != f1.material_index or e.calc_face_angle(0.0) > lim)
        n_sharp += not e.smooth
    bm.to_mesh(o.data); bm.free()
    if sg: o.vertex_groups.remove(sg)
    print("SHADE %s: %d sharp edges" % (o.name, n_sharp))

arm_data = bpy.data.armatures.new("JeffRig")
rig = bpy.data.objects.new("JeffRig", arm_data); scn.collection.objects.link(rig)
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for n, (h, t, par) in ALLB.items():
    eb = arm_data.edit_bones.new(n); eb.head = h; eb.tail = t
for n, (h, t, par) in ALLB.items():
    if par: arm_data.edit_bones[n].parent = arm_data.edit_bones[par]; arm_data.edit_bones[n].use_connect = False
bpy.ops.object.mode_set(mode="OBJECT")
add_visemes(jeff, visemes=False, expressions=["drool"])   # v46: brows, blink and peek moved to the face shapes and bones
jeff.parent = rig
jeff.modifiers.new("rig", "ARMATURE").object = rig
add_visemes(stain, visemes=False, expressions=STAIN_EXPRESSIONS)
stain.parent = rig
stain.modifiers.new("rig", "ARMATURE").object = rig
for o in (jeff, stain):
    spread_key(o)
    for nm in ("bot_s", "bot_rp", "bot_rim"):            # build-only tags
        if nm in o.data.attributes: o.data.attributes.remove(o.data.attributes[nm])
face_shapes(face)                                  # v46: the 52 ARKit shapes + blush (jeff_face.py)
face.parent = rig
face.modifiers.new("rig", "ARMATURE").object = rig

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

HAND_PT = {"L": tuple(HAND_PALM["L"]), "R": tuple(HAND_PALM["R"])}        # v46: middle of each palm (jeff_hands.py), rest pose
HIP_HAND_L = {"upperarm.L": [("Y", -10), ("X", -15)], "forearm.L": [("Y", 75)]}   # left fist on the hip (v35 test pose)
CAPE0 = {"cape.0": [], "cape.1": [], "cape.2": []}

# ==== Choreo v1 (2026-12-13): idle / dance / sing with real leg action. Replaces the block from "# idle (2 s loop)" to the
# sing make_action, minus the walk section in between (keep walk as it is). Leg angles were solved against the rig so a
# planted foot sits exactly where it stands at rest (the foot-planting pass then has nothing to drag) and checked on the
# skinned mesh: planted soles < 5 mm off the floor, popped heels 8-9 cm up (foot pitched 22-24 deg, past plant.py's
# TIP1 = 20, so the planting pass keeps them on their toes), lifted feet 15 cm clear (past its LIFT_T = 0.12).
# Dance vocabulary ("weight transfer", "knee pop", "step-touch", "groove bounce"): weight goes over the standing
# foot (root dx), whose knee stays soft; the free knee pops forward and in (thigh -X, shin +X, thigh Z in) with the heel
# up and the toe on the floor; hips down on the beat (bent knees: the ground pass lowers him), up on the "&"; the pelvis
# turns toward the popped knee and the chest turns back (counter-rotation); cape and hat already trail (LAG).

# idle (2 s loop): contrapposto. His weight settles onto the left leg (left hip up, right knee eases forward with the
# foot flat), drifts through centre, onto the right leg while he looks round, and back; left fist on the hip throughout.
# frame 0/60: weight on the left leg, right hip drops, right knee soft (foot flat)
IDLE_A = merge(HIP_HAND_L, {"hips": [("Y", -5), ("Z", 3)], "spine": [("Z", -3)], "chest": [("Y", 3), ("X", -2)], "head": [("Y", 4)],
                            "hat": [("Y", 2)], "thigh.L": [("Z", -3), ("X", -4), ("Y", 7)], "shin.L": [("X", 7)],
                            "foot.L": [("X", -3), ("Z", 1)], "thigh.R": [("Z", 6), ("X", -12), ("Y", 6)],
                            "shin.R": [("X", 27)], "foot.R": [("X", -14), ("Z", -7)], "cape.0": [("Y", -3)],
                            "cape.1": [("X", 3)], "_root": (0.03, -0.012, 0)})
# frames 15/45: passing through centre, a breath in
IDLE_B = merge(HIP_HAND_L, {"hips": [("Y", -1)], "chest": [("Y", 1), ("X", 1)], "head": [("Y", -2), ("X", 2)], "hat": [("Y", -1)],
                            "thigh.L": [("X", -4), ("Y", 1)], "shin.L": [("X", 9)], "foot.L": [("X", -4)],
                            "thigh.R": [("X", -7), ("Y", 1)], "shin.R": [("X", 14)], "foot.R": [("X", -7)],
                            "cape.0": [("Y", 2)], "cape.2": [("X", -3)], "_root": (0.004, -0.004, 0)})
# frame 30: weight on the right leg, left knee soft, a look to his right
IDLE_C = merge(HIP_HAND_L, {"hips": [("Y", 4), ("Z", -3)], "spine": [("Z", 3)], "chest": [("Y", -2), ("X", -1)], "head": [("Y", 6), ("Z", -8)],
                            "hat": [("Y", -2)], "thigh.L": [("Z", -6), ("X", -12), ("Y", -5)], "shin.L": [("X", 26)],
                            "foot.L": [("X", -14), ("Z", 7)], "thigh.R": [("Z", 3), ("X", -5), ("Y", -6)],
                            "shin.R": [("X", 10)], "foot.R": [("X", -5), ("Z", -1)], "cape.0": [("Y", 3)],
                            "cape.1": [("X", 2)], "_root": (-0.025, -0.012, 0)})
make_action("idle", [(0, IDLE_A), (15, IDLE_B), (30, IDLE_C), (45, IDLE_B), (60, IDLE_A)])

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


# dance: vogue hip pops that travel through the legs. Bar = "pop, pop, step, step":
#   beat 1 POP     weight slams onto the LEFT leg (soft knee), left hip pops out and up, the right knee snaps forward
#                  and in onto its toe, pelvis turned toward that knee, chest turned back; left arm frames the face over
#                  the head, right fist on the hip; hips DOWN
#   &      PASS    up through centre, both feet flat, arms passing (the left one coming down, the right lifting)
#   beat 2 mirror(POP)
#   &      mirror(PASS)
#   beat 3 POP
#   &      KNEE    up on the left leg, the right knee lifts the foot 15 cm (a vogue knee-up), head snaps the other way,
#                  chest proud ...
#   beat 4 mirror(POP)  ... and the right foot steps down into the next pop: a real weight change, not a lean
#   &      mirror(KNEE)  the left foot lifts and steps down on the loop seam (frame 50 = POP)
POP = {"hips": [("Y", -10), ("Z", 8)], "spine": [("Z", -5)], "chest": [("Y", 8), ("Z", -7)], "neck": [("Y", -3)],
      "head": [("Y", 6), ("Z", -8)], "hat": [("Y", -5)], "upperarm.L": [("Y", -130)], "forearm.L": [("Y", -70)],
      "hand.L": [("X", -30)], "upperarm.R": [("Y", 10), ("X", -15)], "forearm.R": [("Y", -75)],
      "thigh.L": [("Z", -8), ("X", -12), ("Y", 15)], "shin.L": [("X", 24)], "foot.L": [("X", -11), ("Z", 1)],
      "thigh.R": [("Z", 6), ("X", -34), ("Y", 12)], "shin.R": [("X", 62)], "foot.R": [("X", -4), ("Z", -4)],
      "cape.0": [("Y", 14)], "cape.1": [("Y", 6)], "cape.2": [("X", 8)], "_root": (0.05, -0.04, 0)}
PASS = {"hips": [("Y", -2), ("Z", 2)], "spine": [("Z", -1)], "chest": [("Y", 3), ("Z", -2)], "neck": [("Y", -1)],
       "head": [("Y", 4), ("Z", -5)], "hat": [("Y", -2)], "upperarm.L": [("Y", -55)], "forearm.L": [("Y", -40)],
       "hand.L": [("X", -12)], "upperarm.R": [("Y", 4), ("X", -6)], "forearm.R": [("Y", -30)],
       "thigh.L": [("Z", -2), ("X", -5), ("Y", 3)], "shin.L": [("X", 11)], "foot.L": [("X", -5)],
       "thigh.R": [("X", -9), ("Y", 3)], "shin.R": [("X", 20)], "foot.R": [("X", -11), ("Z", -1)],
       "cape.0": [("Y", 6)], "cape.1": [("Y", 2)], "cape.2": [("X", 3)], "_root": (0.012, -0.008, 0)}
KNEE = {"hips": [("Y", -7), ("Z", 4)], "spine": [("Z", -2), ("X", -2)], "chest": [("Y", 5), ("Z", -4), ("X", -4)],
       "neck": [("Y", -1)], "head": [("Y", 3), ("Z", 12)], "hat": [("Y", -3)], "upperarm.L": [("Y", -140)],
       "forearm.L": [("Y", -60)], "hand.L": [("X", -40)], "upperarm.R": [("Y", 10), ("X", -15)],
       "forearm.R": [("Y", -75)], "thigh.L": [("Z", -4), ("X", -4), ("Y", 10)], "shin.L": [("X", 6)],
       "foot.L": [("X", -2), ("Z", 2)], "thigh.R": [("Z", 6), ("X", -46), ("Y", 8)], "shin.R": [("X", 89)],
       "foot.R": [("X", -24), ("Z", -2)], "cape.0": [("Y", 8), ("X", 6)], "cape.1": [("Y", 3)],
       "cape.2": [("X", 10)], "_root": (0.045, -0.016, 0)}
make_action("dance", [(0, POP), (6, PASS), (13, mirror(POP)), (19, mirror(PASS)),
                      (25, POP), (31, KNEE), (38, mirror(POP)), (44, mirror(KNEE)), (50, POP)])

# sing: the nod on every beat, head tilts alternating, an open-hand gesture out to the side and the other hand on his
# heart, hands swap at the half (as before). New: a crooner's sway underneath it. On each beat the weight rolls onto one
# foot (soft knee, hips down) and the other knee eases in onto its toe; up through centre on the "&", where the open hand
# lifts a little with the rise. The leg dicts only hold hips, spine, legs and _root, so merge() never overwrites the arms.
SING_R = {"neck": [("X", 7)], "head": [("Y", -6)], "chest": [("X", -3)],
          "upperarm.R": [("Y", 38)], "forearm.R": [("X", -50)], "hand.R": [("Y", 20)],
          "upperarm.L": [("X", -18)], "forearm.L": [("X", -75), ("Z", -20)], "cape.0": [("X", 4)]}
SING_UP = {"neck": [("X", -2)], "head": [("Y", 0)], "chest": [("X", -1)]}
SING_LIFT = {"upperarm.R": [("Y", 44)], "forearm.R": [("X", -58)], "hand.R": [("Y", 26)]}   # the open hand rises on the "&"
SWAY_R = {"hips": [("Y", 7), ("Z", -5)], "spine": [("Z", 6)], "thigh.L": [("Z", -4), ("X", -32), ("Y", -9)],
         "shin.L": [("X", 58)], "foot.L": [("X", -4), ("Z", 2)], "thigh.R": [("Z", 5), ("X", -13), ("Y", -11)],
         "shin.R": [("X", 25)], "foot.R": [("X", -12), ("Z", -1)], "_root": (-0.045, -0.035, 0)}     # beat: weight on the right foot, left knee in on its toe
SWAY_UP = {"hips": [("Y", 0)], "spine": [("Z", 0)], "thigh.L": [("X", -7)], "shin.L": [("X", 14)], "foot.L": [("X", -7)],
          "thigh.R": [("X", -7)], "shin.R": [("X", 14)], "foot.R": [("X", -7)], "_root": (0, -0.006, 0)}     # "&": centred, knees nearly straight
SWAY_L = mirror(SWAY_R)
make_action("sing", [(0, merge(SING_R, SWAY_R)), (6, merge(SING_R, SING_UP, SING_LIFT, SWAY_UP)),
                     (13, merge(SING_R, {"head": [("Y", 6)]}, SWAY_L)), (19, merge(SING_R, SING_UP, SING_LIFT, SWAY_UP)),
                     (25, merge(mirror(SING_R), SWAY_R)), (31, merge(mirror(SING_R), SING_UP, mirror(SING_LIFT), SWAY_UP)),
                     (38, merge(mirror(SING_R), {"head": [("Y", -6)]}, SWAY_L)), (44, merge(mirror(SING_R), SING_UP, mirror(SING_LIFT), SWAY_UP)),
                     (50, merge(SING_R, SWAY_R))])


# wave: right arm up, waving from the elbow, left fist on the hip, head tilted; back to rest
REST_WAVE = merge(CAPE0, {"upperarm.R": [], "forearm.R": [], "head": [], "neck": []})
# v39: the shoulder shrugs a fifth of the raise (at 100 deg in the upper arm alone the armpit folded through)
ARM_UP = merge(HIP_HAND_L, {"shoulder.R": [("Y", 18)], "upperarm.R": [("Y", 82)], "forearm.R": [("Y", 12)], "head": [("Y", 8)], "neck": [("X", -3)], "cape.0": [("Y", -4)]})
WAVE_OUT = merge(ARM_UP, {"forearm.R": [("Y", 52)], "hand.R": [("Y", 15)], "cape.0": [("Y", 3)]})
make_action("wave", [(0, REST_WAVE), (8, ARM_UP), (14, WAVE_OUT), (20, ARM_UP), (26, WAVE_OUT), (32, ARM_UP), (40, REST_WAVE)])

# hat_tip: the right hand goes to the front of the brim (solved), tips the hat forward with a slow nod, sets it back
BRIM_FR = hs(HAT_BRIM_PT)                          # v46: on the new brim, front right (jeff_hair.py)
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
EAR_L = tuple(hs(HQ["ear_L"] + Vector((0.04, -0.01, -0.01))))   # v46: the CC0 ear; just off his left ear, rest pose, carried by the head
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

tris = sum(len(p.vertices) - 2 for o in (jeff, face, stain) for p in o.data.polygons)
unweighted = sum(1 for o in (jeff, face) for v in o.data.vertices if not v.groups)
print("JEFF (body+face+stain) tris %d verts %d mats %d bones %d unweighted %d" % (tris, sum(len(o.data.vertices) for o in (jeff, face, stain)), len(jeff.data.materials), len(ALLB), unweighted))

# every shape key starts at 0: glTF exports the current values as mesh.weights (spread was 1.0 in rest, W347)
for _o in bpy.data.objects:
    if _o.type == "MESH" and _o.data.shape_keys:
        for _kb in _o.data.shape_keys.key_blocks: _kb.value = 0.0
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

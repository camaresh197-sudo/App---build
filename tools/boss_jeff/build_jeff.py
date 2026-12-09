# build_jeff.py: low-poly Jeff, the future boss (Wren v35, 2026-12-09).
# Jeff from the victory song: "I am Jeff and I'm so gay", "To make Jeff feel proud and gay".
# Proud, loud, fabulous: pink cowboy hat with a rainbow band, heart shades, pride cape, heart buckle.
# Flat-shaded, one colour per material, A-pose arms so it can be rigged later. Z up, metres, ~2.1 m tall
# (a head taller than the hero: he is a boss).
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

def frustum(name, m, z0, z1, r0, r1, sides=8, sy=1.0, x=0.0, y=0.0, cap=True):
    """tapered prism from z0 (radius r0) to z1 (radius r1), squashed in y by sy"""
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

def limb(name, m, p0, p1, r0, r1, sides=6):
    """a frustum laid along p0 -> p1"""
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    o = frustum(name, m, 0.0, L, r0, r1, sides)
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

# ---- legs and boots (front is -Y) ----
for s, sx in (("L", 1), ("R", -1)):
    x = 0.12 * sx
    frustum("leg_" + s, SKIN, 0.5, 0.9, 0.068, 0.085, 7, x=x)
    frustum("boot_" + s, BOOT, 0.12, 0.56, 0.075, 0.072, 7, x=x)            # knee-high, on a platform
    frustum("boot_cuff_" + s, BOOT_TRIM, 0.53, 0.57, 0.08, 0.08, 7, x=x)
    box("boot_toe_" + s, BOOT, (x, -0.085, 0.13), (0.075, 0.1, 0.045))
    box("boot_platform_" + s, BOOT_TRIM, (x, -0.075, 0.045), (0.085, 0.12, 0.045))   # chunky platform under the toe
    frustum("boot_stiletto_" + s, BOOT_TRIM, 0.0, 0.14, 0.014, 0.03, 6, x=x, y=0.06)  # tall heel
    heart("boot_heart_" + s, BOOT_TRIM, (x, -0.075, 0.36), 0.045, 0.006)

# ---- gold hot pants, slim belt with heart buckle ----
frustum("shorts", SHORTS, 0.86, 1.0, 0.205, 0.195, 10, sy=0.7)
frustum("belt", PRIDE[5], 0.985, 1.01, 0.198, 0.198, 10, sy=0.71)
heart("buckle", GOLD, (0, -0.145, 0.995), 0.05, 0.012)

# ---- torso: bare midriff with abs, sequin crop top, gold heart ----
frustum("midriff", SKIN, 0.99, 1.2, 0.195, 0.235, 10, sy=0.62)
for r in range(3):
    for c in (-1, 1):
        box("ab_%d_%d" % (r, c), SKIN, (0.035 * c, -0.128 - r * 0.004, 1.04 + r * 0.05), (0.03, 0.01, 0.02))
ico("navel", LASH, (0, -0.125, 1.02), (0.006, 0.004, 0.008), 1)
frustum("torso", TOP, 1.2, 1.5, 0.24, 0.27, 10, sy=0.62)
heart("chest_heart", GOLD, (0, -0.17, 1.36), 0.075, 0.01, rot=(math.pi / 2 - 0.25, 0, 0))
frustum("shoulders", SKIN, 1.5, 1.56, 0.27, 0.17, 10, sy=0.62)
frustum("neck", SKIN, 1.55, 1.66, 0.065, 0.06, 7)

# ---- arms, A-pose (about 35 degrees down), hands ----
for s, sx in (("L", 1), ("R", -1)):
    sh = (0.27 * sx, 0.0, 1.5)
    el = (0.47 * sx, 0.0, 1.22)
    wr = (0.64 * sx, -0.03, 0.97)
    limb("upperarm_" + s, SKIN, sh, el, 0.065, 0.055)
    ico("deltoid_" + s, SKIN, (0.265 * sx, 0.0, 1.495), (0.072, 0.068, 0.072), 1)   # round shoulder over the joint
    limb("forearm_" + s, SKIN, el, wr, 0.052, 0.042)
    ico("hand_" + s, SKIN, (0.68 * sx, -0.035, 0.91), (0.045, 0.03, 0.065), 1)
    frustum("wristband_" + s, PRIDE[4 if sx > 0 else 1], 0.0, 0.04, 0.048, 0.048, 6).matrix_world = \
        Matrix.Translation(Vector(wr) - (Vector(wr) - Vector(el)).normalized() * 0.06) @ (Vector(wr) - Vector(el)).to_track_quat("Z", "Y").to_matrix().to_4x4()

# ---- head: face, grin, goatee, sideburns, heart shades ----
HEAD = ico("head", SKIN, (0, 0, 1.8), (0.13, 0.135, 0.16), 2)   # 320 facets (user: "add more surfaces to the head. Everything floats")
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
        limb("lash_%s%d" % (s, k), LASH, (bx, -0.124, 1.862), (bx + (k - 1.5) * 0.01 * sx, -0.14, 1.892), 0.004, 0.002, 4)
    ico("eye_" + s, TEETH, (0.055 * sx, -0.114, 1.834), (0.02, 0.012, 0.016), 1)      # inside the lens until he peeks
    ico("pupil_" + s, LASH, (0.052 * sx, -0.125, 1.832), (0.009, 0.004, 0.009), 1)
    limb("brow_" + s, LASH, (0.02 * sx, -0.142, 1.902), (0.094 * sx, -0.128, 1.912), 0.009, 0.006, 4)   # dark, thick: they carry the mood
    hoop = Vector((0.138 * sx, -0.005, 1.72))                # gold hoop earrings
    pts = [hoop + Vector((0, math.sin(2 * math.pi * k / 8) * 0.032, -math.cos(2 * math.pi * k / 8) * 0.032 + 0.032)) for k in range(8)]
    for k in range(8):
        limb("hoop_%s%d" % (s, k), GOLD, pts[k], pts[(k + 1) % 8], 0.005, 0.005, 4)
for s, sx in (("L", 1), ("R", -1)):
    limb("shade_arm_" + s, GOLD, (0.1 * sx, -0.125, 1.84), (0.128 * sx, 0.04, 1.82), 0.005, 0.005, 4)

# ---- pink cowboy hat with a rainbow band ----
hat_z = 1.92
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
HAT_TIP = -0.35                    # radians about X at the back of the head: front of the brim up
hat_pivot = Vector((0, 0.1, 1.93))
bpy.context.view_layer.update()   # else the plume and gems still hold a stale identity matrix_world and collapse to unit spheres at the origin
for o in [o for o in scn.objects if o.name.startswith("hat_")]:
    o.matrix_world = Matrix.Translation(hat_pivot) @ Matrix.Rotation(HAT_TIP, 4, "X") @ Matrix.Translation(-hat_pivot) @ o.matrix_world
# One solid swept mass, not separate strands (user, on the strand version: "What is that. It looks bad": seven thin
# locks read as a row of pegs). A side profile of the roll is swept across the forehead; toward the temples it
# shrinks, drops and tucks back into the head, and the front of the roll is pink.
PROFILE = [(0.05, 1.97), (-0.02, 1.982), (-0.09, 1.978), (-0.15, 1.966), (-0.19, 1.952),    # over the top, from the crown
           (-0.207, 1.938), (-0.203, 1.926), (-0.186, 1.921),                                 # the roll, under the brim
           (-0.16, 1.922), (-0.13, 1.917), (-0.105, 1.906), (-0.085, 1.893),                  # underside, above the brows
           (-0.07, 1.9), (-0.03, 1.94), (0.03, 1.958)]                                        # on the scalp (hidden)
PINK_EDGES = {5, 6}                # pink only at the tips of the roll; the rest is platinum
def pompadour(cols=11, half=0.115):
    bm = bmesh.new()
    rings = []
    for c in range(cols):
        u = -1 + 2 * c / (cols - 1)
        k = max(0.3, (1 - u * u) ** 0.5)                             # profile size: full at the middle, small at the temples
        ay, az = -0.06, 1.93                                         # shrink toward a point inside the head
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

# ---- pride cape: six vertical stripes hanging from the shoulders down the back ----
def cape():
    cols, rows = 12, 5
    a0, a1 = math.radians(-80), math.radians(80)    # arc behind him (+Y)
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
                wave = 0.025 * math.sin(u * math.pi * 6) * v
                row.append(bm.verts.new((math.sin(a) * (rad + wave), 0.05 + math.cos(a) * (rad + wave) * 0.8, z)))
            grid.append(row)
        for r in range(rows):
            for c in range(2):
                bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
        o = obj_from_bm("cape_%d" % i, bm, pm)
        sol = o.modifiers.new("thick", "SOLIDIFY"); sol.thickness = 0.012
cape()
ico("cape_clasp_L", GOLD, (0.2, -0.1, 1.5), (0.025, 0.012, 0.025), 1)
ico("cape_clasp_R", GOLD, (-0.2, -0.1, 1.5), (0.025, 0.012, 0.025), 1)

# ---- skeleton (Wren v35): 19 bones, a simple humanoid chain; .L is his left (+X) ----
BONES = {   # name: (head, tail, parent)
    "hips": ((0, 0, 0.93), (0, 0, 1.06), None),
    "spine": ((0, 0, 1.06), (0, 0, 1.26), "hips"),
    "chest": ((0, 0, 1.26), (0, 0, 1.5), "spine"),
    "neck": ((0, 0, 1.5), (0, 0, 1.66), "chest"),
    "head": ((0, 0, 1.66), (0, 0, 2.0), "neck"),
}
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
    if name.startswith(("boot_toe", "boot_platform", "boot_stiletto")): return ["foot." + side]
    if name == "boot_" + side: return ["shin." + side, "foot." + side]
    if name.startswith(("boot_", "boot")): return ["shin." + side]
    if name.startswith("leg_"): return ["thigh." + side, "shin." + side]
    if name.startswith("shorts"): return ["hips", "thigh.L", "thigh.R"]
    if name.startswith(("belt", "buckle")): return ["hips"]
    if name.startswith(("midriff", "ab_", "navel")): return ["hips", "spine"]
    if name.startswith(("torso", "chest_heart")): return ["spine", "chest"]   # no arm bones: the top's edge must not follow a raised arm
    if name.startswith("shoulders"): return ["chest"]
    if name.startswith("deltoid_"): return ["upperarm." + side]
    if name.startswith("cape_clasp"): return ["chest"]
    if name.startswith("cape_"): return ["chest", "spine", "hips"]
    if name.startswith("neck"): return ["neck"]
    if name.startswith("upperarm_"): return ["upperarm." + side, "forearm." + side]
    if name.startswith("forearm_"): return ["forearm." + side, "upperarm." + side]
    if name.startswith("wristband_"): return ["forearm." + side]
    if name.startswith("hand_"): return ["hand." + side]
    return ["head"]   # head, face, shades, lashes, hoops, hat

def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length

# ---- lip sync (Wren v35): five mouth shapes, exported as glTF morph targets for tools/boss_jeff/lipsync.py ----
MOUTH_PARTS = ("lip_top", "lip_bottom", "mouth", "teeth", "goatee")
MOUTH_C = Vector((0, -0.12, 1.715))                # the middle of the lips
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

EXPRESSIONS = ["smile", "frown", "brow_up_L", "brow_up_R", "brow_angry", "brow_sad", "peek", "blink", "bite", "blush"]

def add_visemes(ob):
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
    for key, parts in VISEMES.items():
        sk = ob.shape_key_add(name=key, from_mix=False)
        for vi, part in part_of.items():
            if part not in parts: continue
            mv, sc = parts[part]
            co = sk.data[vi].co - MOUTH_C
            sk.data[vi].co = MOUTH_C + Vector((co.x * sc[0], co.y * sc[1], co.z * sc[2])) + Vector(mv)
    for key in EXPRESSIONS:
        sk = ob.shape_key_add(name=key, from_mix=False)
        for vi, part in part_of.items():
            new = blush_full[vi] if (key == "blush" and vi in blush_full) else expression(key, part, sk.data[vi].co.copy(), cen[part])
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
        ws = [1.0 / (seg_dist(p, Vector(BONES[n][0]), Vector(BONES[n][1])) ** 4 + 1e-6) for n in names]
        tot = sum(ws)
        for n, w in zip(names, ws):
            if w / tot > 0.02: groups[n].add([v.index], w / tot, "REPLACE")
bpy.ops.object.select_all(action="SELECT")
bpy.context.view_layer.objects.active = bpy.data.objects["torso"]
bpy.ops.object.join()
jeff = bpy.context.view_layer.objects.active
jeff.name = "Jeff"; jeff.data.name = "Jeff"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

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

tris = sum(len(p.vertices) - 2 for p in jeff.data.polygons)
unweighted = sum(1 for v in jeff.data.vertices if not v.groups)
print("JEFF tris %d verts %d mats %d bones %d unweighted %d" % (tris, len(jeff.data.vertices), len(jeff.data.materials), len(BONES), unweighted))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "jeff_boss.blend"))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "jeff_boss.glb"), export_format="GLB", use_selection=False)

if RENDER:
    scn.render.engine = "CYCLES"
    scn.cycles.samples = 48
    scn.cycles.device = "CPU"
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

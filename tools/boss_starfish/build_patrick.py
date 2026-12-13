# build_patrick.py: Patrick, the victory song's starfish, as a humanoid (Wren v36, 2026-12-09).
# Original design (user: "go ahead with the original starfish", then "Make him humanoid. He should look really derpy.
# Pink punk gay clothing with a shirt that has himself on it"). A lanky, slouching human body with a five-point
# starfish HEAD; mint skin with yellow starfish spots (the colours of the first, flat version, build_starfish.py).
# Derpy: one huge half-lidded eye and one tiny one looking different ways, buck teeth, tongue out the side, a belly
# hanging out under a short tee. Punk: hot-pink studded open vest with shoulder spikes, spiked choker, pink mohawk up
# the top point, ripped pink skinny jeans, studded belt, black boots with pink laces. Gay by style, not by symbols
# (user: "Gay look doesn't mean he has to have a pride flag": the rainbow patch and pink-triangle pin are gone).
# The tee is printed with his own head: the script renders the head first and puts that picture on the shirt.
# "About 20% less humanoid and more starfish": a bigger head on a shorter neck, and tapered starfish arms with
# pointed tips and spots instead of human forearms and hands. Then "50% more starfish": spiny bumps on the back of
# the head and the outside of the arms, suction-cup tube feet down the inside of the arms, longer star points, a
# stockier torso, tapering legs, and a stubby fifth starfish arm curling up from his lower back (five limbs).
# Still not a star-shaped body: that silhouette belongs to an existing cartoon character.
# v4 (user: "make him pink and more derpy", "And shorter"): coral-pink skin, black jeans (pink skin, pink vest and
# pink jeans read as one blob), lime mohawk; the body below the neck squashed to 72% height under a full-size head
# (about 1.65 m); bigger droopy eye, smaller other eye, slack mouth, longer tongue, a drool drip, knock knees,
# pigeon-toed boots, bigger belly.
# v5 (user: "Face a little less derpy because his eyes and mouth need to be animated to his lines", legs straight,
# "rig him up"): centred eyes, only a little mismatched, with upper lids that blink; pupils that turn for looks;
# a closed slit mouth with buck teeth at rest (the speech shapes open it); the tongue tucked in. The derp moved into
# animatable keys: tongue_out, and derp (cross-eyed, one lid droops, tongue out). Straight legs. Punk face of his own:
# thin magenta eyeshadow lids (pink skin lids read as heavy brows), two eyebrow studs and a silver lip ring.
# v7 (user: "I want the old head back", then "make him blue"): the v5 star head is back and his skin is blue, after the
# blue sea star (Linckia laevigata); the vest, eyeshadow and mohawk keep their colours.
# v8 (Wren v38, the user's STARBOT concept sheet: "Here is improvements to Patrick"): long lanky legs under a short boxy
# torso (zmap), hands with four fingers and a thumb instead of pointed arm tips, tall platform boots with pink straps and
# buckles, a studded choker with an O-ring. The fifth arm stays.
# v41 (user: "Add faces to Jeff and Patrick, but keep them under 15k each", and for fluid movement "Add bones if
# needed"): ~4.4k -> ~14k triangles. The limbs, neck, pelvis, belt and boot shafts go from 7-8 sides to 16 (radii shrunk
# so they fit inside the old prisms, which the duet's touches were solved against) with rings along their length so
# knees, elbows and the seat bend round loops; subd-3 joint balls, eyes, lids, mouth and belly; a finer star head (same
# outline, domed faces); soles cut along the foot. The tee and vest stay 8-sided: the printed sheet and the open vest
# front sit on their flat front faces. Names of objects, materials, groups and shape keys are unchanged. 24 bones:
# toe.L/R (ball of the foot to the sole's tip) carry the front of each boot, so a heel lift keeps the toes flat.
# Flat-shaded, one colour per material, A-pose arms. Z up, metres, about 2.05 m to the top point.
#
# Run:  <python with bpy> tools/boss_starfish/build_patrick.py [--out DIR] [--render]
#   writes DIR/patrick.blend, DIR/patrick.glb, DIR/patrick_shirt_print.png and, with --render,
#   DIR/patrick_{front,34,back,shirt,pose}.png
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix, Quaternion

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
OUT = os.path.abspath(args[args.index("--out") + 1] if "--out" in args else ".")
RENDER = "--render" in args
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.view_settings.view_transform = "Standard"      # a white background renders white (the shirt print needs it)

MATS = {}
def mat(name, hexcol, rough=0.6, metal=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"] if m.node_tree else None
    if b is None:
        m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    c = tuple((int(hexcol[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)) + (1.0,)
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    MATS[name] = m
    return m

SKIN = mat("skin_magenta", "9c1f86", 0.5)  # deep magenta, after the purple ochre sea star (not a light pink)
SPOT = mat("spot_yellow", "ffe36b", 0.5)
SUCKER = mat("tube_feet", "fff0e0", 0.45)
SHADOW = mat("eyeshadow", "2e0c33", 0.35)   # dark plum: magenta lids vanished on magenta skin
WHITE = mat("eye_white", "fbfbf4", 0.3)
PUPIL = mat("pupil", "1b2a3a", 0.3)
MOUTH = mat("mouth", "5a1424", 0.5)
TEETH = mat("teeth", "fffbe6", 0.3)
TONGUE = mat("tongue", "ff6f91", 0.4)
TEE = mat("tee", "ffffff", 0.8)
VEST = mat("vest_pink", "ff2d95", 0.45)
JEANS = mat("jeans_black", "2a2530", 0.75)
MOHAWK = mat("mohawk", "a8ff3e", 0.5)
# clear tape: see-through (glTF alphaMode BLEND); he tapes everything (user: "Add as much more as you feel like")
TAPE = mat("clear_tape", "f2f6fb", 0.12)
TAPE.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.38
if hasattr(TAPE, "surface_render_method"): TAPE.surface_render_method = "BLENDED"
if hasattr(TAPE, "blend_method"): TAPE.blend_method = "BLEND"
BLACK = mat("black", "17141a", 0.5)
METAL = mat("studs", "d8dce4", 0.2, 1.0)
LACE = mat("laces", "ff4fae", 0.5)

def obj_from_bm(name, bm, m):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = False
    o = bpy.data.objects.new(name, me)
    scn.collection.objects.link(o)
    o.data.materials.append(m)
    return o

def frustum(name, m, z0, z1, r0, r1, sides=8, sy=1.0, x=0.0, y=0.0, cap=True, skip=(), rings=1, was=None):
    """tapered prism z0 (radius r0) -> z1 (r1), squashed in y; with sides=8 a flat face looks straight at -Y (face 5).
    skip: side faces left out (an open front). v41 (user: "Add faces to Jeff and Patrick, but keep them under 15k
    each"): rings = segments along its length, so a limb bends round a joint instead of shearing one long face;
    was = the side count the radii were tuned for: the radii shrink so the new corners sit on the old prism's flat
    faces (as build_jeff.py does), so the rounder part fits inside the old one and the duet's solved touches hold"""
    if was:
        k_ = math.cos(math.pi / was); r0 *= k_; r1 *= k_
    bm = bmesh.new()
    rs = []
    for j in range(rings + 1):
        t = j / rings
        r, z = r0 + (r1 - r0) * t, z0 + (z1 - z0) * t
        rs.append([bm.verts.new((x + math.cos(a) * r, y + math.sin(a) * r * sy, z))
                   for a in (2 * math.pi * k / sides + math.pi / sides for k in range(sides))])
    for lo, hi in zip(rs, rs[1:]):
        for k in range(sides):
            if k in skip: continue
            n = (k + 1) % sides
            bm.faces.new((lo[k], lo[n], hi[n], hi[k]))
    if cap:
        bm.faces.new(list(reversed(rs[0]))); bm.faces.new(rs[-1])
    return obj_from_bm(name, bm, m)

def limb(name, m, p0, p1, r0, r1, sides=6, rings=1, was=None):
    p0, p1 = Vector(p0), Vector(p1)
    o = frustum(name, m, 0.0, (p1 - p0).length, r0, r1, sides, rings=rings, was=was)
    o.matrix_world = Matrix.Translation(p0) @ (p1 - p0).to_track_quat("Z", "Y").to_matrix().to_4x4()
    return o

K7, K8 = math.cos(math.pi / 7), math.cos(math.pi / 8)   # v41: how far the was=7 / was=8 parts shrank (corners onto the old faces)
KS = 0.956   # v41: a 16-sided was=7 tube's surface (0.884 r) over the old 7-sided one's (~0.925 r): spots and suckers sink with it

def front_hit(o, x, z):
    """y of the front surface of o at (x, z) (o still has no transform)"""
    bpy.context.view_layer.update()
    ok, loc, _, _ = o.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)))
    assert ok, "front ray missed %s at %.3f %.3f" % (o.name, x, z)
    return loc.y

def cone(name, m, base, direction, length, r, sides=5):
    d = Vector(direction).normalized()
    return limb(name, m, base, Vector(base) + d * length, r, 0.002, sides)

def ico(name, m, loc, scale, subd=1, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subd, radius=1.0)
    o = obj_from_bm(name, bm, m)
    o.location = loc; o.scale = scale; o.rotation_euler = rot
    return o


def tape_on_surface(name, objs, x, z, ang_deg, length, width, lift=0.004):
    """a flat strip of clear tape on the front of objs at (x, z), turned ang_deg from horizontal as you face him;
    lies on the front-most surface hit, tangent to it. Returns None (and makes nothing) if every ray misses."""
    hits = []
    for o in objs:                                     # ray_cast works in the object's own space: convert both ways
        mw = o.matrix_world; inv = mw.inverted()
        ok, loc, nrm, _ = o.ray_cast(inv @ Vector((x, -1.0, z)), inv.to_3x3() @ Vector((0, 1, 0)))
        if ok:
            loc = mw @ loc; nrm = (inv.to_3x3().transposed() @ nrm)
            hits.append((loc.y, loc, nrm))
    if not hits: return None
    _, loc, n = min(hits, key=lambda h: h[0])
    n = n.normalized()
    if n.y > 0: n = -n
    a = math.radians(ang_deg)
    t = Vector((-math.cos(a), 0, math.sin(a)))          # facing him, +x is on the viewer's right: x mirrored
    t = (t - n * t.dot(n)).normalized()
    b = n.cross(t).normalized()
    c = loc + n * lift
    pts = [c + t * su * length / 2 + b * sv * width / 2 for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    bm = bmesh.new(); bm.faces.new([bm.verts.new(p) for p in pts])
    o = obj_from_bm(name, bm, TAPE)
    if o.data.polygons[0].normal.dot(n) < 0: o.data.flip_normals()
    return o
def box(name, m, loc, size, rot=(0, 0, 0), cuts=(1, 1, 1)):
    """a box; cuts = (x, y, z) segments per side (v41: the boot soles are cut along the foot so they bend at the ball)"""
    bm = bmesh.new()
    if cuts == (1, 1, 1):
        bmesh.ops.create_cube(bm, size=1.0)
    else:
        vs = {}
        def vert(i, j, k):
            if (i, j, k) not in vs: vs[(i, j, k)] = bm.verts.new((i / cuts[0] - 0.5, j / cuts[1] - 0.5, k / cuts[2] - 0.5))
            return vs[(i, j, k)]
        nx, ny, nz = cuts
        for ax_, (na, nb), fix in ((0, (ny, nz), (0, nx)), (1, (nx, nz), (0, ny)), (2, (nx, ny), (0, nz))):
            for f_ in fix:
                for a_ in range(na):
                    for b_ in range(nb):
                        q = []
                        for da, db in ((0, 0), (1, 0), (1, 1), (0, 1)):
                            u, v = a_ + da, b_ + db
                            q.append(vert(*((f_, u, v) if ax_ == 0 else (u, f_, v) if ax_ == 1 else (u, v, f_))))
                        bm.faces.new(q)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from_bm(name, bm, m)
    o.location = loc; o.scale = size; o.rotation_euler = rot
    return o

def triangle(name, m, loc, size, depth, yaw):
    """flat point-down triangle facing -Y, turned about z by yaw"""
    bm = bmesh.new()
    pts = [(-size / 2, size * 0.29), (size / 2, size * 0.29), (0, -size * 0.58)]
    f = bm.faces.new([bm.verts.new((x, 0, z)) for x, z in pts])
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, depth, 0), verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from_bm(name, bm, m)
    o.location = loc; o.rotation_euler = (0, 0, yaw)
    return o

# ---------------------------------------------------------------- the head: a five-point starfish, face in the middle
# v7 (Wren v36): the v5 star head is back at the user's request, now blue (after the blue sea star, Linckia laevigata),
# on the punk humanoid body; the v6 round head with a crest behind it is dropped
HC = Vector((0.0, 0.0, 1.80))          # head centre
R_TIP, R_VAL = 0.29, 0.13              # star tip and valley radius (in the x-z plane, facing -Y)
def star_dir(i):                        # direction of rim vertex i (even = tip, odd = valley); tip 0 points up
    a = math.pi / 2 + i * math.pi / 5
    return Vector((math.cos(a), 0.0, math.sin(a)))
# v41 density: the same star outline (straight edges tip to valley, the same tip and valley radii and rim thickness)
# with STAR_M points along each edge, and STAR_K rings from the middle out to the rim front and back. Each face is a
# dome, y = rim + (centre - rim)(1 - t^2) at fraction t of the way out; the v7 head's middle ring (fmid / bmid, at
# about t 0.5) lay on this curve, so the face parts (cast onto it) stay where they were, on a rounder surface. Was 100
# triangles.
STAR_M, STAR_K = 4, 6
bm = bmesh.new()
fc = bm.verts.new(HC + Vector((0, -0.115, 0)))      # front centre (the face bulges toward the viewer)
bc = bm.verts.new(HC + Vector((0, 0.095, 0)))       # back centre
outline = []                                        # (point in x-z from HC, rim thickness)
for i in range(10):
    for mm in range(STAR_M):
        u = mm / STAR_M
        pa = star_dir(i) * (R_TIP if i % 2 == 0 else R_VAL); pb = star_dir(i + 1) * (R_TIP if (i + 1) % 2 == 0 else R_VAL)
        ta, tb = (0.018 if i % 2 == 0 else 0.05), (0.018 if (i + 1) % 2 == 0 else 0.05)   # thin tips, thick valleys
        outline.append((pa.lerp(pb, u), ta + (tb - ta) * u))
P = len(outline)
front, back = [], []
for k in range(1, STAR_K + 1):
    t = k / STAR_K
    front.append([bm.verts.new(HC + q * t + Vector((0, -(th + (0.115 - th) * (1 - t * t)), 0))) for q, th in outline])
    back.append([bm.verts.new(HC + q * t + Vector((0, th * 0.8 + (0.095 - th * 0.8) * (1 - t * t), 0))) for q, th in outline])
for i in range(P):
    n = (i + 1) % P
    bm.faces.new((fc, front[0][n], front[0][i]))
    bm.faces.new((back[0][i], back[0][n], bc))
    for k in range(STAR_K - 1):
        bm.faces.new((front[k][i], front[k][n], front[k + 1][n], front[k + 1][i]))
        bm.faces.new((back[k + 1][i], back[k + 1][n], back[k][n], back[k][i]))
    bm.faces.new((front[-1][i], front[-1][n], back[-1][n], back[-1][i]))    # the rim band
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
HEAD = obj_from_bm("head", bm, SKIN)
bpy.context.view_layer.update()

def face_y(x, z):
    """y of the head's front surface at (x, z): face parts sit on the real faceted surface"""
    ok, loc, _, _ = HEAD.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)))
    assert ok, "face ray missed at %.3f %.3f" % (x, z)
    return loc.y

# starfish spots on the points (not the top one: the mohawk runs up it)
for i in (2, 4, 6, 8):
    p = HC + star_dir(i) * (R_TIP * 0.68)
    ico("spot_%d" % i, SPOT, (p.x, face_y(p.x, p.z) + 0.004, p.z), (0.024, 0.008, 0.024), 1)
for k, (x, z) in enumerate(((0.15, 1.82), (-0.15, 1.83), (-0.09, 1.70))):
    ico("spot_small_%d" % k, SPOT, (x, face_y(x, z) + 0.003, z), (0.012, 0.006, 0.012), 1)

# (v7: no spines; user: "Get rid of the spikes too")

# eyes: a little goofy (his left a touch bigger, a slight wall-eye) but centred, so blinks and looks animate
EYES = {}
LID_UP, LID_Z = 0.86, 0.4        # the lid's rest height (x r above the eye centre) and thickness
def eye(side, x, z, r):
    c = Vector((x, face_y(x, z) + r * 0.35, z))
    ico("eyeball_" + side, WHITE, c, (r, r, r), 3)                    # v41: subd 2 -> 3
    d = Vector((0.08 * (1 if side == "L" else -1), -1.0, 0.04)).normalized()
    ico("pupil_" + side, PUPIL, c + d * r * 0.9, (r * 0.42, r * 0.42, r * 0.2), 2, rot=d.to_track_quat("Z", "Y").to_euler())
    ico("lid_" + side, SHADOW, c + Vector((0, -0.002, r * LID_UP)), (r * 1.08, r * 1.16, r * LID_Z), 3)   # thin upper lid, magenta shadow; deeper than the pupil so a blink hides it
    EYES[side] = [c, r]
    return c
EYE_L = eye("L", 0.064, 1.845, 0.058)
EYE_R = eye("R", -0.062, 1.848, 0.05)

# mouth: a closed, slightly lopsided slit at rest; two buck teeth over it; the tongue tucked in behind
MY = face_y(0.015, 1.735)
MOUTH_C = Vector((0.015, MY, 1.735))
MOUTH_W = 0.062
ico("mouth", MOUTH, (0.015, MY + 0.006, 1.733), (MOUTH_W, 0.02, 0.012), 3, rot=(0, math.radians(-4), 0))
for k, x in enumerate((0.004, 0.026)):
    box("tooth_%d" % k, TEETH, (x, MY - 0.01, 1.735), (0.018, 0.008, 0.022), rot=(0, math.radians(-4), 0))
TONGUE_C = Vector((0.02, MY + 0.012, 1.728))
ico("tongue", TONGUE, tuple(TONGUE_C), (0.03, 0.014, 0.01), 2)

# piercings: two studs over his right eye, a ring through the lower lip (it rides the mouth shapes)
for k, (x, z) in enumerate(((-0.048, 1.91), (-0.066, 1.896))):
    ico("brow_stud_%d" % k, METAL, (x, face_y(x, z) - 0.003, z), (0.008, 0.008, 0.008), 1)
bpy.ops.mesh.primitive_torus_add(major_radius=0.012, minor_radius=0.0026, major_segments=10, minor_segments=5,
                                 location=(MOUTH_C.x - 0.02, MY - 0.006, 1.714), rotation=(math.pi / 2, 0, 0))
ring = bpy.context.active_object
ring.name = "lipring"; ring.data.materials.append(METAL)
for pg in ring.data.polygons: pg.use_smooth = False

# pink mohawk up the front of the top point
for k, z in enumerate((1.9, 1.94, 1.98, 2.02)):
    cone("mohawk_%d" % k, MOHAWK, (0.0, face_y(0.0, z) + 0.01, z), (0, -0.35, 1.0), 0.075 - 0.01 * k, 0.022, 5)

# more tape: a strip across the mohawk holding it on, and a crossed pair on his right cheek like a plaster
tape_on_surface("head_tape_mohawk", [HEAD], 0.004, 1.955, 7, 0.075, 0.016, lift=0.007)
tape_on_surface("head_tape_cheek_0", [HEAD], -0.105, 1.765, -32, 0.05, 0.016)
tape_on_surface("head_tape_cheek_1", [HEAD], -0.103, 1.767, 61, 0.044, 0.015, lift=0.0048)

# more starfish: the head 12% bigger, pivoting on the top of the neck, and 4 cm lower (a shorter neck)
NECK_TOP = 1.62
HEAD_T = Matrix.Translation((0, 0, NECK_TOP - 0.04)) @ Matrix.Scale(1.12, 4) @ Matrix.Translation((0, 0, -NECK_TOP))
bpy.context.view_layer.update()   # matrix_world is stale for objects placed by location/scale until this runs
for o in list(scn.objects):
    if o.type == "MESH": o.matrix_world = HEAD_T @ o.matrix_world
EYE_L, EYE_R, MOUTH_C, HC, TONGUE_C = HEAD_T @ EYE_L, HEAD_T @ EYE_R, HEAD_T @ MOUTH_C, HEAD_T @ HC, HEAD_T @ TONGUE_C
for e in EYES.values(): e[0], e[1] = HEAD_T @ e[0], e[1] * 1.12
MOUTH_W *= 1.12
HEAD_PARTS = {o.name for o in scn.objects if o.type == "MESH"}

# ---------------------------------------------------------------- the shirt print: render his own head
def look_at(cam, loc, target):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

scn.render.engine = "CYCLES"
scn.cycles.device = "CPU"; scn.render.use_persistent_data = True
w = bpy.data.worlds.new("w"); scn.world = w
bg = w.node_tree.nodes["Background"] if w.node_tree else None
if bg is None:
    w.use_nodes = True; bg = w.node_tree.nodes["Background"]
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); scn.collection.objects.link(sun)
sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "SUN")); scn.collection.objects.link(fill)
fill.data.energy = 1.2; fill.rotation_euler = (math.radians(70), 0, math.radians(150))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam)
scn.camera = cam
cam.data.type = "ORTHO"; cam.data.ortho_scale = 0.62 * 1.12
look_at(cam, HC + Vector((0, -2.0, 0)), HC)
bg.inputs["Color"].default_value = (1, 1, 1, 1); bg.inputs["Strength"].default_value = 1.0
scn.cycles.samples = 32
scn.render.resolution_x = scn.render.resolution_y = 512
PRINT = os.path.join(OUT, "patrick_shirt_print.png")
scn.render.filepath = PRINT
bpy.ops.render.render(write_still=True)
print("rendered shirt print", PRINT)
# the print becomes a sheet of paper: cream (white x cream), portrait, his head in the upper part, a faint edge line
from PIL import Image, ImageChops, ImageDraw
PAPER_W, PAPER_H = 0.122, 0.152                     # metres on the shirt (final size, after the squash)
pw, ph = 488, 608
CREAM = (250, 244, 226)
head_img = Image.open(PRINT).convert("RGB").resize((440, 440))
sheet = Image.new("RGB", (pw, ph), (255, 255, 255)); sheet.paste(head_img, (24, 40))
sheet = ImageChops.multiply(sheet, Image.new("RGB", (pw, ph), CREAM))
ImageDraw.Draw(sheet).rectangle((0, 0, pw - 1, ph - 1), outline=(205, 198, 180), width=4)
PAPER = os.path.join(OUT, "patrick_shirt_paper.png")
sheet.save(PAPER)
cam.data.type = "PERSP"

# ---------------------------------------------------------------- body (front is -Y); .L / _L is his left (+X)
# legs: lanky, knock-kneed, ripped pink skinny jeans, black boots with pink laces
for s, sx in (("L", 1), ("R", -1)):
    hip, knee, ank = (0.1 * sx, 0, 0.9), (0.11 * sx, -0.02, 0.5), (0.12 * sx, 0, 0.16)   # straight (user picked 1)
    # v41 density: 7 -> 16 sides (was=7: inside the old prism) and 8 rings each, so the knee bends round loops
    limb("thigh_" + s, JEANS, hip, knee, 0.095, 0.068, 16, rings=8, was=7)
    limb("shin_" + s, JEANS, knee, ank, 0.066, 0.048, 16, rings=8, was=7)
    ico("knee_rip_" + s, SKIN, (knee[0], knee[1] - 0.057, knee[2]), (0.034, 0.006, 0.03), 2)   # rip shows the knee
    bpy.context.view_layer.update()
    legs = [bpy.data.objects["thigh_" + s], bpy.data.objects["shin_" + s], bpy.data.objects["knee_rip_" + s]]
    tape_on_surface("knee_tape_0_" + s, legs, knee[0] + 0.004 * sx, knee[2] + 0.004, 52 * sx, 0.06, 0.016, lift=0.005)
    tape_on_surface("knee_tape_1_" + s, legs, knee[0] - 0.003 * sx, knee[2] - 0.002, -37 * sx, 0.056, 0.015, lift=0.0058)
    # boots: built after the body remap (see "boots and hands" below)

# pelvis, studded belt
# v41 density: 8 -> 16 sides (was=8) and 5 rings: the seat stretches as the thighs swing in kicks, bows and falls
frustum("pelvis", JEANS, 0.86, 0.99, 0.175, 0.185, 16, sy=0.7, rings=5, was=8)
# the bulge (Wren v38; user: "Patrick and his massive short bulge"; Jeff's is very very small): a big smooth lump in the
# front of his jeans, low on the pelvis between the legs. Placed before the body's 72% squash, so tall here.
_py = front_hit(bpy.data.objects["pelvis"], 0.0, 0.865)           # the pelvis's front (v41: cast; it is round now)
for pg in ico("pelvis_bulge", JEANS, (0, _py + 0.012, 0.865), (0.062, 0.05, 0.085), 3).data.polygons:
    pg.use_smooth = True                                         # stands about 4 cm proud of the jeans
frustum("belt", BLACK, 0.965, 0.995, 0.188, 0.188, 16, sy=0.71, was=8)
for k in range(5):
    x = -0.06 + 0.03 * k                             # v41: seated on the round belt (4.7 mm proud, as on the old flat front)
    ico("belt_stud_%d" % k, METAL, (x, front_hit(bpy.data.objects["belt"], x, 0.98) - 0.0047, 0.98), (0.009, 0.006, 0.009), 1)

# the belly, hanging out under the short tee
ico("belly", SKIN, (0, -0.055, 1.04), (0.215, 0.18, 0.1), 3)                # v41: subd 2 -> 3
ico("navel", PUPIL, (0, -0.232, 1.03), (0.008, 0.004, 0.01), 1)

# short white tee (flat front face for the print), little sleeves
T_Z0, T_Z1, T_R0, T_R1, T_SY = 1.08, 1.47, 0.22, 0.235, 0.62
frustum("tee", TEE, T_Z0, T_Z1, T_R0, T_R1, 8, sy=T_SY)
frustum("tee_shoulders", TEE, T_Z1, 1.515, T_R1, 0.11, 8, sy=T_SY)
def tee_front_y(z):
    r = T_R0 + (T_R1 - T_R0) * (z - T_Z0) / (T_Z1 - T_Z0)
    return -r * math.cos(math.pi / 8) * T_SY

# the picture: a sheet of paper clear-taped to the tee, a little crooked (user: "look like it's a piece of paper that he
# clear taped to his shirt"); one strip of tape across each edge, each off the edge's centre by a different amount and
# at a different angle, so no two line up and none is straight. Laid out in final (post-squash) units: the body below
# the neck is remapped in z later (zmap), so z is mapped back here (zinv) and the paper and tape keep their shapes.
# Proportions (Wren v38, the user's STARBOT concept sheet, "Here is improvements to Patrick"): long lanky legs under a
# short boxy torso. Below the neck the body is remapped in z: the legs (under the hip, z 0.9) to LEG_K, the torso to
# TORSO_K, the arms about the shoulder to ARM_K. It was one 72% squash (user, v4: "And shorter").
HIP_Z, HIP_F, TORSO_K, ARM_K, SH_Z = 0.9, 0.8, 0.64, 0.72, 1.45
LEG_K = HIP_F / HIP_Z
def zmap(z): return z * LEG_K if z <= HIP_Z else HIP_F + (z - HIP_Z) * TORSO_K
def zinv(zf): return zf / LEG_K if zf <= HIP_F else HIP_Z + (zf - HIP_F) / TORSO_K
def armz(z): return zmap(SH_Z) + (z - SH_Z) * ARM_K
PAPER_C = (0.004, zmap(0.928 / 0.72))    # (x, z) of the paper's centre, final units (same place on the tee as before)
PAPER_ROT = math.radians(-4.5)           # in the shirt's plane; + turns it counter-clockwise as you face him
def on_tee(u, v, rot, lift, c=PAPER_C):
    """point (u, v) in a frame centred on c and turned by rot, on the tee front, lifted lift metres off it"""
    x = c[0] + u * math.cos(rot) - v * math.sin(rot)
    zf = c[1] + u * math.sin(rot) + v * math.cos(rot)
    z = zinv(zf)
    return Vector((x, tee_front_y(z) - lift, z))
def flat_quad(name, material, pts, uvs=None):
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    if uvs:
        uv = bm.loops.layers.uv.new("UVMap")
        for loop, t in zip(f.loops, uvs): loop[uv].uv = t
    o = obj_from_bm(name, bm, material)
    if o.data.polygons[0].normal.y > 0: o.data.flip_normals()
    return o
PRINT_MAT = bpy.data.materials.new("tee_paper")
if not PRINT_MAT.node_tree: PRINT_MAT.use_nodes = True
nt = PRINT_MAT.node_tree
tex = nt.nodes.new("ShaderNodeTexImage")
img = bpy.data.images.load(PAPER); img.pack(); tex.image = img
pb_ = nt.nodes["Principled BSDF"]
nt.links.new(tex.outputs["Color"], pb_.inputs["Base Color"])
pb_.inputs["Roughness"].default_value = 0.9
hw, hh = PAPER_W / 2, PAPER_H / 2
decal = flat_quad("tee_print", PRINT_MAT, [on_tee(u, v, PAPER_ROT, 0.003) for u, v in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))],
                  [(0, 0), (1, 0), (1, 1), (0, 1)])

TAPE_L, TAPE_W = 0.04, 0.0155            # across the edge, along the edge
# (edge, offset along the edge from its centre in metres, extra turn in degrees): all different
TAPES = (("top", 0.013, 11.0), ("right", -0.019, -16.0), ("bottom", -0.006, 7.0), ("left", 0.024, -23.0))
EDGES = {"top": ((0, hh), (1, 0)), "bottom": ((0, -hh), (1, 0)), "left": ((-hw, 0), (0, 1)), "right": ((hw, 0), (0, 1))}
for k, (edge, off, tilt) in enumerate(TAPES):
    (mu, mv), (du, dv) = EDGES[edge]
    cu, cv = mu + du * off, mv + dv * off                      # the strip's centre, on the edge, off its middle
    # the strip runs across the edge (perpendicular to it), then turns by tilt
    across = math.atan2(dv, du) + math.pi / 2 + math.radians(tilt)
    ax, az = math.cos(across), math.sin(across)                # along the strip (paper frame)
    bx, bz = -az, ax                                           # across the strip
    pts = []
    for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        u = cu + ax * su * TAPE_L / 2 + bx * sv * TAPE_W / 2
        v = cv + az * su * TAPE_L / 2 + bz * sv * TAPE_W / 2
        pts.append(on_tee(u, v, PAPER_ROT, 0.0045))
    flat_quad("tee_tape_%d" % k, TAPE, pts)
# more tape, because he doesn't trust tape: (u, v) in the paper's frame, turn in degrees, length, width
EXTRA_TAPE = ((hw - 0.006, -hh + 0.008, 38, 0.05, 0.016), (hw - 0.002, -hh + 0.003, -49, 0.046, 0.015),
              (hw - 0.009, -hh + 0.013, 84, 0.034, 0.014),                      # a pile on the bottom-right corner
              (-0.006, hh + 0.002, 2.5, 0.118, 0.016),                          # far too long, along the top edge
              (-hw + 0.005, hh - 0.007, -42, 0.04, 0.015),                      # over the top-left corner
              (-hw - 0.002, -0.031, 74, 0.03, 0.014))                           # a stub on the left edge
for k, (u0, v0, ang, ln, wd) in enumerate(EXTRA_TAPE):
    a_ = math.radians(ang)
    ax, az, bx, bz = math.cos(a_), math.sin(a_), -math.sin(a_), math.cos(a_)
    pts = [on_tee(u0 + ax * su * ln / 2 + bx * sv * wd / 2, v0 + az * su * ln / 2 + bz * sv * wd / 2, PAPER_ROT,
                  0.0052 + 0.0006 * k) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    flat_quad("tee_tape_x%d" % k, TAPE, pts)

# open hot-pink vest: no front face, studs down both front edges, shoulder spikes
V_Z0, V_Z1, V_R0, V_R1 = 1.06, 1.48, 0.232, 0.248
frustum("vest", VEST, V_Z0, V_Z1, V_R0, V_R1, 8, sy=T_SY + 0.02, cap=False, skip=(5,))
frustum("vest_shoulders", VEST, V_Z1, 1.52, V_R1, 0.12, 8, sy=T_SY + 0.02, cap=False, skip=(5,))
for a in (5 * math.pi / 4 + math.pi / 8, 7 * math.pi / 4 - math.pi / 8):       # the two front edges (247.5 and 292.5 deg)
    for k in range(5):
        z = 1.12 + 0.075 * k
        r = V_R0 + (V_R1 - V_R0) * (z - V_Z0) / (V_Z1 - V_Z0) + 0.004
        ico("vest_stud_%d_%d" % (k, int(math.degrees(a))), METAL, (math.cos(a) * r, math.sin(a) * r * (T_SY + 0.02), z), (0.011, 0.011, 0.011), 1)
for s, sx in (("L", 1), ("R", -1)):
    for k in range(3):
        cone("spike_%d_%s" % (k, s), METAL, (sx * (0.14 + 0.035 * k), -0.01 + 0.01 * k, 1.5 - 0.012 * k), (sx * 0.4, 0, 1), 0.05, 0.014, 5)

# neck, studded choker with an O-ring at the front (concept sheet; it was spiked)
frustum("neck", SKIN, 1.5, 1.62, 0.06, 0.055, 16, rings=3, was=7)       # v41: 7 -> 16 sides
frustum("choker", BLACK, 1.55, 1.585, 0.061, 0.061, 16, was=7)
for k in range(8):
    a = -math.pi / 2 + (k - 3.5) * 0.36
    if k in (3, 4): continue                          # the ring hangs there
    sr = 0.061 * K7 + 0.006                           # v41: on the rounder choker (0.063 stood on the old prism's corners)
    ico("choker_stud_%d" % k, METAL, (math.cos(a) * sr, math.sin(a) * sr, 1.567), (0.007, 0.007, 0.007), 1)
bpy.ops.mesh.primitive_torus_add(major_radius=0.012, minor_radius=0.0028, major_segments=10, minor_segments=5,
                                 location=(0, -0.066, 1.552), rotation=(math.pi / 2, 0, 0))
ring = bpy.context.active_object
ring.name = "choker_ring"; ring.data.materials.append(METAL)
for pg in ring.data.polygons: pg.use_smooth = False

# starfish arms, A-pose: thick at the shoulder, tapering to a blunt point where a hand would be (no hands), yellow
# spots down the front, a studded pink band at the wrist
for s, sx in (("L", 1), ("R", -1)):
    sh, el, wr, tip = (0.22 * sx, 0.0, 1.45), (0.36 * sx, 0.0, 1.17), (0.48 * sx, -0.03, 0.9), (0.52 * sx, -0.04, 0.8)
    # v41 density: 7 -> 16 sides (was=7) and 8 rings, so the elbow and shoulder bend round loops
    limb("sleeve_" + s, TEE, sh, (0.27 * sx, 0.0, 1.37), 0.075, 0.068, 16, rings=3, was=7)
    limb("upperarm_" + s, SKIN, sh, el, 0.062, 0.05, 16, rings=8, was=7)
    limb("forearm_" + s, SKIN, el, wr, 0.05, 0.03, 16, rings=8, was=7)
    # joint balls: the segments are separate tubes with square ends, so a bent (and z-squashed) arm opened a wedge-shaped
    # gap on the outside of each joint (user: "Why are the second parts of his arms floating?"); the spines used to hide it
    ico("elbow_" + s, SKIN, el, (0.05 * K7,) * 3, 3)        # v41: subd 3, the size of the slimmer (was=7) tubes
    ico("wrist_" + s, SKIN, wr, (0.031 * K7,) * 3, 3)
    q = (Vector(wr) - Vector(el)).normalized()
    limb("wristband_" + s, VEST, Vector(wr) - q * 0.08, Vector(wr) - q * 0.035, 0.041, 0.038, 16, was=7)
    for k, (a, b, t, r) in enumerate(((sh, el, 0.55, 0.056), (el, wr, 0.25, 0.046), (el, wr, 0.55, 0.04))):
        p = Vector(a).lerp(Vector(b), t)
        ico("armspot_%d_%s" % (k, s), SPOT, (p.x, p.y - r * 0.92 * KS, p.z), (r * 0.36, r * 0.14, r * 0.36), 1)
    # tube feet down the inside of the arm (toward the body); one bone per segment
    for g, (a, b, r0, r1, ts) in enumerate(((sh, el, 0.062, 0.05, (0.45, 0.7, 0.92)), (el, wr, 0.05, 0.03, (0.15, 0.38, 0.6, 0.82)))):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        n_in = d.cross(Vector((0, 1, 0))).normalized()
        if n_in.x * sx > 0: n_in = -n_in
        for k, t in enumerate(ts):
            r = r0 + (r1 - r0) * t
            p = a.lerp(b, t)
            for j, yo in enumerate((-0.35, 0.35)):                     # two rows of suckers
                nn = (n_in + Vector((0, yo, 0))).normalized()
                ico("sucker_%d_%d%d_%s" % (g, k, j, s), SUCKER, p + nn * r * 0.95 * KS, (r * 0.24, r * 0.24, r * 0.1), 1,
                    rot=nn.to_track_quat("Z", "Y").to_euler())

# a stubby fifth starfish arm, curling up out of his lower back, with spots and tube feet
TAIL = [Vector((0.02, 0.1, 0.98)), Vector((0.1, 0.36, 0.9)), Vector((0.2, 0.5, 1.12))]   # out the back, curling up to his left
limb("tail_0", SKIN, TAIL[0], TAIL[1], 0.062, 0.046, 16, rings=6, was=7)     # v41: 7 -> 16 sides, 6 rings
limb("tail_1", SKIN, TAIL[1], TAIL[2], 0.046, 0.008, 16, rings=6, was=7)
ico("tailjoint", SKIN, TAIL[1], (0.046 * K7,) * 3, 3)
for k, (g, t) in enumerate(((0, 0.6), (1, 0.3))):
    a, b = TAIL[g], TAIL[g + 1]; p = a.lerp(b, t); r = (0.05, 0.03)[g]
    up = (b - a).normalized().cross(Vector((1, -0.4, 0)).normalized()).normalized()
    if up.z < 0: up = -up
    ico("tail_%d_spot%d" % (g, k), SPOT, p + up * r * 0.92 * KS, (r * 0.38, r * 0.38, r * 0.14), 1, rot=up.to_track_quat("Z", "Y").to_euler())
    ico("tail_%d_sucker%d" % (g, k), SUCKER, p - up * r * 0.92 * KS, (r * 0.26, r * 0.26, r * 0.1), 1, rot=up.to_track_quat("Z", "Y").to_euler())

# below the neck remapped in z (zmap: long legs, short torso; armz: arms about the shoulder); the head keeps its size
# and drops onto the neck
ARM_PARTS = ("sleeve_", "upperarm_", "forearm_", "elbow_", "wrist_", "wristband_", "armspot_", "sucker_", "bump_")
HEAD_DROP = NECK_TOP - zmap(NECK_TOP)
def body_pt(p, arm=False): return Vector((p[0], p[1], armz(p[2]) if arm else zmap(p[2])))
def head_pt(p): return Vector((p[0], p[1], p[2] - HEAD_DROP))
bpy.context.view_layer.update()   # matrix_world is stale for objects placed by location/scale until this runs
for o in list(scn.objects):
    if o.type != "MESH": continue
    if o.name in HEAD_PARTS: o.matrix_world = Matrix.Translation((0, 0, -HEAD_DROP)) @ o.matrix_world; continue
    o.data.transform(o.matrix_world); o.matrix_world = Matrix.Identity(4)
    f = armz if o.name.startswith(ARM_PARTS) else zmap
    for v in o.data.vertices: v.co.z = f(v.co.z)

# ---------------------------------------------------------------- boots and hands, in final units (concept sheet)
# Tall black platform boots with four pink straps and a silver buckle on each; chunky hands with four fingers and a
# thumb, relaxed and a little curled, palms to the thighs (the starfish arms used to end in a point).
HAND_LEN = 0.15 * 1.3
HANDS = {}
TOES = {}                                            # v41: side -> (ball, toe tip, unit vector along the foot)
for s, sx in (("L", 1), ("R", -1)):
    ax, az = 0.12 * sx, zmap(0.16)
    # v41 density: the shaft 8 -> 16 sides (was=8) with 6 rings; the sole and toe box cut along the foot (a ring
    # every ~2 cm) and across it, so they bend at the ball with the new toe bone
    frustum("boot_" + s, BLACK, 0.06, 0.32, 0.072, 0.066, 16, x=ax, rings=6, was=8)
    box("boot_sole_" + s, BLACK, (ax - 0.008 * sx, -0.035, 0.035), (0.118, 0.25, 0.07), rot=(0, 0, -0.15 * sx), cuts=(4, 12, 2))
    box("boot_toe_" + s, BLACK, (ax - 0.014 * sx, -0.098, 0.1), (0.1, 0.13, 0.064), rot=(0, 0, -0.15 * sx), cuts=(4, 7, 3))
    # the ball (v41, user: "Add bones if needed"): the sole runs 25 cm along the pigeon-toed foot axis (turned 0.15 rad
    # inward) from the heel 9 cm behind the ankle to the tip 16 cm in front; the toes bend 70% of the way along, just in
    # front of the shaft, at mid-height of the platform
    fd = Matrix.Rotation(-0.15 * sx, 3, "Z") @ Vector((0, -1, 0))
    sc = Vector((ax - 0.008 * sx, -0.035, 0.05))
    TOES[s] = (sc + fd * (0.7 * 0.25 - 0.125), sc + fd * 0.125, fd)
    for k, z in enumerate((0.1, 0.165, 0.23, 0.295)):
        r = (0.072 + (0.066 - 0.072) * (z - 0.06) / 0.26) * K8 + 0.004
        frustum("strap_%d_%s" % (k, s), LACE, z, z + 0.017, r, r, 16, x=ax)
        box("buckle_%d_%s" % (k, s), METAL, (ax + sx * (r + 0.003), 0, z + 0.0085), (0.006, 0.02, 0.022))
    # hand frame: d down the hand, n palm normal (toward the body), a across it (toward the front, thumb side)
    w0 = Vector((0.48 * sx, -0.03, armz(0.9))); d = (Vector((0.52 * sx, -0.04, armz(0.8))) - w0).normalized()
    n = Vector((-sx, 0, 0)); n = (n - d * n.dot(d)).normalized()
    a = d.cross(n).normalized()
    if a.y > 0: a = -a
    HANDS[s] = (w0, w0 + d * HAND_LEN)
    rot = Matrix((a, n, d)).transposed().to_euler()
    ico("hand_palm_" + s, SKIN, w0 + d * 0.052, (0.044, 0.022, 0.056), 2, rot=rot)     # v41: subd 1 -> 2
    ico("hand_spot_" + s, SPOT, w0 + d * 0.055 - n * 0.02, (0.013, 0.013, 0.004), 1, rot=(-n).to_track_quat("Z", "Y").to_euler())
    for k, (off, ln) in enumerate(((0.027, 0.05), (0.009, 0.056), (-0.009, 0.053), (-0.026, 0.043))):
        p0 = w0 + d * 0.092 + a * off
        c1, c2 = math.radians(14 + 3 * k), math.radians(38 + 4 * k)       # each finger a little more curled
        d1 = (d * math.cos(c1) + n * math.sin(c1)); d2 = (d * math.cos(c2) + n * math.sin(c2))
        p1 = p0 + d1 * ln * 0.55
        limb("hand_f%da_%s" % (k, s), SKIN, p0 - d1 * 0.012, p1 + d1 * 0.004, 0.0135, 0.012, 10, rings=2, was=6)   # v41: 6 -> 10 sides
        limb("hand_f%db_%s" % (k, s), SKIN, p1 - d2 * 0.004, p1 + d2 * ln * 0.45, 0.012, 0.0095, 10, rings=2, was=6)
    tb = w0 + d * 0.035 + a * 0.027 + n * 0.008
    t1 = (d * 0.7 + a * 0.42 + n * 0.4).normalized(); t2 = (d * 0.85 + a * 0.05 + n * 0.5).normalized()
    limb("hand_t0_" + s, SKIN, tb, tb + t1 * 0.034, 0.016, 0.0135, 10, rings=2, was=6)
    limb("hand_t1_" + s, SKIN, tb + t1 * 0.03, tb + t1 * 0.03 + t2 * 0.03, 0.0135, 0.011, 10, rings=2, was=6)
    bpy.context.view_layer.update()                   # then all of it 1.3x about the wrist: chunky cartoon hands
    HS = Matrix.Translation(w0) @ Matrix.Scale(1.3, 4) @ Matrix.Translation(-w0)
    for o in scn.objects:
        if o.name.startswith("hand_") and o.name.endswith("_" + s): o.matrix_world = HS @ o.matrix_world
EYE_L, EYE_R, MOUTH_C, TONGUE_C = head_pt(EYE_L), head_pt(EYE_R), head_pt(MOUTH_C), head_pt(TONGUE_C)
for e in EYES.values(): e[0] = head_pt(e[0])

# ---------------------------------------------------------------- skeleton: Jeff's 19-bone layout, fitted to Patrick
BONES = {
    "Root": ((0, 0, 0), (0, 0, 0.2), None),        # Godot's humanoid profile: Root above Hips; carries bounce and falls
    "hips": ((0, 0, 0.9), (0, 0, 1.05), "Root"),
    "spine": ((0, 0, 1.05), (0, 0, 1.26), "hips"),
    "chest": ((0, 0, 1.26), (0, 0, 1.48), "spine"),
    "neck": ((0, 0, 1.48), (0, 0, 1.62), "chest"),
    "head": ((0, 0, 1.62), (0, 0, 2.1), "neck"),
    "tail": (tuple(TAIL[0]), tuple(TAIL[1]), "hips"),
    "tail_tip": (tuple(TAIL[1]), tuple(TAIL[2]), "tail"),
}
for s_, sx in (("L", 1), ("R", -1)):
    BONES["shoulder." + s_] = ((0.04 * sx, 0, 1.44), (0.22 * sx, 0, 1.45), "chest")
    BONES["upperarm." + s_] = ((0.22 * sx, 0, 1.45), (0.36 * sx, 0, 1.17), "shoulder." + s_)
    BONES["forearm." + s_] = ((0.36 * sx, 0, 1.17), (0.48 * sx, -0.03, 0.9), "upperarm." + s_)
    BONES["hand." + s_] = ((0.48 * sx, -0.03, 0.9), (0.52 * sx, -0.04, 0.8), "forearm." + s_)
    BONES["thigh." + s_] = ((0.1 * sx, 0, 0.9), (0.11 * sx, -0.02, 0.5), "hips")
    BONES["shin." + s_] = ((0.11 * sx, -0.02, 0.5), (0.12 * sx, 0, 0.16), "thigh." + s_)
    BONES["foot." + s_] = ((0.12 * sx, 0, 0.16), (0.07 * sx, -0.16, 0.04), "shin." + s_)

def _map(n, p):
    if n == "head": return head_pt(p)
    return body_pt(p, arm=n.startswith(("upperarm.", "forearm.", "hand.")))
BONES = {n: (tuple(_map(n, h)), tuple(_map(n, t)), par) for n, (h, t, par) in BONES.items()}
for s_ in "LR": BONES["hand." + s_] = (tuple(HANDS[s_][0]), tuple(HANDS[s_][1]), "forearm." + s_)
# v41 (user: "Add bones if needed", for fluid movement): a toe bone per foot from the ball to the tip of the sole, so a
# step can roll off the toes (heel up, toes flat) instead of tipping the whole boot box. The foot now ends at the ball
# (its tail was out at the toe; the head stays at the ankle). Poses turn bones about world axes from rest (turn()), so
# every action poses the foot as before; the toes key at rest in each (make_action keys every bone).
for s_ in "LR":
    BONES["foot." + s_] = (BONES["foot." + s_][0], tuple(TOES[s_][0]), "shin." + s_)
    BONES["toe." + s_] = (tuple(TOES[s_][0]), tuple(TOES[s_][1]), "foot." + s_)

def toe_w(p, s_):
    """how much of a boot vertex the toe bone carries: 0 behind the ball, 1 in front, a smoothstep 4 cm wide across it"""
    ball, _, fd = TOES[s_]
    t = max(0.0, min(1.0, ((p - ball).dot(fd) + 0.02) / 0.04))
    return t * t * (3 - 2 * t)

def side_of(name):
    return "L" if name.endswith("_L") else ("R" if name.endswith("_R") else "")

def part_bones(name):
    s = side_of(name)
    if name.startswith(("boot_toe", "boot_sole")): return ["foot." + s, "toe." + s]     # v41: split at the ball, see toe_w
    if name.startswith("lace_"): return ["foot." + s]
    if name.startswith(("boot_", "strap_", "buckle_")): return ["shin." + s, "foot." + s]
    if name.startswith("thigh_"): return ["thigh." + s, "shin." + s]
    if name.startswith(("shin_", "knee_rip_", "knee_tape_")): return ["shin." + s, "thigh." + s]
    if name == "pelvis_bulge": return ["hips"]
    if name.startswith(("pelvis",)): return ["hips", "thigh.L", "thigh.R"]
    if name.startswith(("belt", "belly", "navel")): return ["hips", "spine"]
    if name.startswith(("tee", "vest", "pin_", "pride_")): return ["spine", "chest"]
    if name.startswith("spike_"): return ["chest"]
    if name.startswith(("neck", "choker")): return ["neck"]
    if name.startswith("sleeve_"): return ["upperarm." + s]
    if name.startswith("upperarm_"): return ["upperarm." + s, "forearm." + s]
    if name.startswith("elbow_"): return ["upperarm." + s, "forearm." + s]
    if name.startswith("wrist_"): return ["forearm." + s, "hand." + s]
    if name.startswith("tailjoint"): return ["tail", "tail_tip"]
    if name.startswith(("forearm_", "wristband_")): return ["forearm." + s]
    if name.startswith(("sucker_", "bump_")): return [("upperarm.", "forearm.", "hand.")[int(name.split("_")[1])] + s]
    if name.startswith("tail_"): return ["tail" if name.startswith("tail_0") else "tail_tip"]
    if name.startswith("armspot_"):                  # one bone each, or the spots drift off a bent arm
        return [("upperarm.", "forearm.", "forearm.", "hand.")[int(name.split("_")[1])] + s]
    if name.startswith("hand_palm_"): return ["hand." + s, "forearm." + s]
    if name.startswith("hand_"): return ["hand." + s]
    return ["head"]

def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length

# ---------------------------------------------------------------- mouth shapes (lip sync) and a blink, as morph targets
def face_tag(name):
    if name in ("mouth", "tongue", "lipring"): return name
    if name.startswith("tooth_"): return "teeth"
    if name.startswith(("eyeball_", "pupil_", "lid_")): return name
    return None

# mouth shapes for tools/boss_starfish/lipsync_patrick.py (same five as Jeff's): per part, (move xyz, scale xyz about
# the mouth centre). The rest mouth is a slit 2.7 cm tall, so "open" scales it 3.6x.
VISEMES = {
    "open":   {"lipring": ((0, 0, -0.034), (1, 1, 1)), "mouth": ((0, 0, -0.016), (1, 1, 3.6)), "teeth": ((0, 0, 0.003), (1, 1, 1)), "tongue": ((0, -0.004, -0.014), (1, 1, 1))},
    "wide":   {"lipring": ((0, 0, -0.01), (1, 1, 1)), "mouth": ((0, 0, -0.004), (1.3, 1, 1.8)), "teeth": ((0, 0, 0.002), (1.1, 1, 1)), "tongue": ((0, 0, -0.004), (1.2, 1, 1))},
    "round":  {"lipring": ((0, -0.004, -0.022), (1, 1, 1)), "mouth": ((0, -0.006, -0.01), (0.6, 1, 2.8)), "teeth": ((0, 0.003, 0.002), (0.75, 1, 1)), "tongue": ((0, 0, -0.008), (0.7, 1, 1))},
    "closed": {"mouth": ((0, 0.004, 0.001), (1, 1, 0.35)), "teeth": ((0, 0, -0.002), (1, 1, 1))},
    "fv":     {"lipring": ((0, 0, -0.003), (1, 1, 1)), "mouth": ((0, 0.002, 0.003), (1, 1, 1.3)), "teeth": ((0, 0, -0.008), (1, 1, 1))},
}
# face shapes for the performance
FACE_KEYS = ["blink", "look_left", "look_right", "look_up", "look_down", "smile", "frown", "surprised", "tongue_out", "derp"]
LOOK = {"look_left": Matrix.Rotation(math.radians(28), 3, "Z"), "look_right": Matrix.Rotation(math.radians(-28), 3, "Z"),
        "look_up": Matrix.Rotation(math.radians(-22), 3, "X"), "look_down": Matrix.Rotation(math.radians(22), 3, "X")}

def face_key(key, part, co):
    """the moved position of a vertex of part `part` in face shape `key`, or None if it stays"""
    side = part[-1] if part[-2:] in ("_L", "_R") else None
    if side:
        c, r = EYES[side]
        lid_c = c + Vector((0, -0.002, r * LID_UP))
        def lid(top, ratio): return Vector((co.x, co.y, c.z + top * r + (co.z - lid_c.z) * ratio))
    corner = min(1.5, ((co.x - MOUTH_C.x) / MOUTH_W) ** 2)        # 0 mid-mouth, 1 at the corners
    tongue_out = MOUTH_C + Vector((0.02, -0.03, -0.034)) + (co - TONGUE_C) * Vector((1.1, 1.6, 3.4))
    if key == "blink" and part.startswith("lid_"): return lid(0.05, 1.0 / LID_Z)          # the lid slides down over the eye
    if key in LOOK and part.startswith("pupil_"): return c + LOOK[key] @ (co - c)    # turns on the eyeball
    if key in ("smile", "frown") and part in ("mouth", "teeth", "lipring"):
        up = 0.016 if key == "smile" else -0.014
        return Vector((MOUTH_C.x + (co.x - MOUTH_C.x) * (1.06 if key == "smile" else 0.96), co.y, co.z + up * corner))
    if key == "surprised":
        if part.startswith("lid_"): return lid(1.25, 0.6)
        if part.startswith(("eyeball_", "pupil_")): return c + (co - c) * 1.15
    if key == "tongue_out" and part == "tongue": return tongue_out
    if key == "derp":                                              # cross-eyed, his left lid droops, tongue out
        if part.startswith("pupil_"): return c + Matrix.Rotation(math.radians(-30 if side == "L" else 30), 3, "Z") @ (co - c)
        if part == "lid_L": return lid(0.5, 1.6)
        if part == "tongue": return tongue_out
    return None

def add_shapes(ob):
    ob.shape_key_add(name="Basis", from_mix=False)
    gidx = {g.index: g.name[4:] for g in ob.vertex_groups if g.name.startswith("tag_")}
    part_of = {}
    for v in ob.data.vertices:
        for g in v.groups:
            if g.group in gidx: part_of[v.index] = gidx[g.group]
    for key, parts in VISEMES.items():
        sk = ob.shape_key_add(name=key, from_mix=False)
        for vi, part in part_of.items():
            if part not in parts: continue
            mv, sc = parts[part]
            co = sk.data[vi].co - MOUTH_C
            sk.data[vi].co = MOUTH_C + Vector((co.x * sc[0], co.y * sc[1], co.z * sc[2])) + Vector(mv)
    for key in FACE_KEYS:
        sk = ob.shape_key_add(name=key, from_mix=False)
        moved = 0
        for vi, part in part_of.items():
            new = face_key(key, part, sk.data[vi].co.copy())
            if new is not None: sk.data[vi].co = new; moved += 1
        assert moved, "shape %s moves nothing" % key
    for g in [g for g in ob.vertex_groups if g.name.startswith("tag_")]: ob.vertex_groups.remove(g)
    for k in ob.data.shape_keys.key_blocks[1:]: k.value = 0.0
    print("PATRICK shape keys", [k.name for k in ob.data.shape_keys.key_blocks])

# ---------------------------------------------------------------- weight, join, rig, export
parts = [o for o in scn.objects if o.type == "MESH"]
for o in parts:
    bpy.context.view_layer.objects.active = o
    if "UVMap" not in o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
    names = part_bones(o.name)
    groups = {n: o.vertex_groups.new(name=n) for n in names}
    tag = face_tag(o.name)
    if tag: o.vertex_groups.new(name="tag_" + tag).add([v.index for v in o.data.vertices], 1.0, "REPLACE")
    mw = o.matrix_world
    for v in o.data.vertices:
        p = mw @ v.co
        if names[-1].startswith("toe."):
            wt = toe_w(p, names[-1][-1]); ws = [1 - wt, wt]
        else:
            ws = [1.0 / (seg_dist(p, Vector(BONES[n][0]), Vector(BONES[n][1])) ** 4 + 1e-6) for n in names]
        tot = sum(ws)
        for n, wgt in zip(names, ws):
            if wgt / tot > 0.02: groups[n].add([v.index], wgt / tot, "REPLACE")
bpy.ops.object.select_all(action="DESELECT")
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = bpy.data.objects["tee"]
bpy.ops.object.join()
pat = bpy.context.view_layer.objects.active
pat.name = "Patrick"; pat.data.name = "Patrick"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

arm_data = bpy.data.armatures.new("PatrickRig")
rig = bpy.data.objects.new("PatrickRig", arm_data); scn.collection.objects.link(rig)
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for n, (h, t, par) in BONES.items():
    eb = arm_data.edit_bones.new(n); eb.head = h; eb.tail = t
for n, (h, t, par) in BONES.items():
    if par: arm_data.edit_bones[n].parent = arm_data.edit_bones[par]; arm_data.edit_bones[n].use_connect = False
bpy.ops.object.mode_set(mode="OBJECT")
add_shapes(pat)
REST_LIFT = -min(v.co.z for v in pat.data.vertices)          # boot soles end up a little under the floor after the squash
pat.data.transform(Matrix.Translation((0, 0, REST_LIFT)), shape_keys=True)
print("REST_LIFT %.3f" % REST_LIFT)
pat.parent = rig
pat.modifiers.new("rig", "ARMATURE").object = rig

# ---------------------------------------------------------------- animations (Wren v36), one action each, exported as glTF animations
# References: walk = four key poses per step (contact, down, passing, up), 12 frames a step, 24 a cycle; the body is
# lowest at "down" and highest at "up". Godot: a Root bone above Hips, each animation its own action. The fifth arm moves
# like a real starfish arm (slow sways and curls; it levers when he is down). Rotations are about world axes from the
# rest pose: X+ swings a limb's tip backward (front is -Y), Y+ swings it toward his right (-X), Z twists.
# Dance and sing loop on the victory song's beat (4 steps of 0.105 s = 0.42 s, 12.6 frames at 30 fps).
FPS_A = 30
# v41 (the spank investigation): the scene was never set to 30 fps, so the .blend and the glTF ran at Blender's default
# 24 and every action played 1.25x slow in game beside Jeff (build_jeff.py sets 30). Set before any action is made.
scn.render.fps = FPS_A; scn.render.fps_base = 1.0
def pose_reset():
    for b in rig.pose.bones:
        b.rotation_mode = "QUATERNION"; b.rotation_quaternion = Quaternion(); b.location = Vector()
def turn(bone, axis, deg):
    pbn = rig.pose.bones[bone]
    local = rig.data.bones[bone].matrix_local.to_3x3().inverted() @ Vector(axis)
    pbn.rotation_quaternion = Quaternion(local, math.radians(deg)) @ pbn.rotation_quaternion
AX = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}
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
def lowest_z():
    dg = bpy.context.evaluated_depsgraph_get(); ev = pat.evaluated_get(dg); me = ev.to_mesh()
    z = min((pat.matrix_world @ v.co).z for v in me.vertices); ev.to_mesh_clear(); return z
def ground(act, lift=None):
    """Ground pass: measure the skinned mesh's lowest point on every frame and bake Root's height so it touches the floor
    (plus lift(frame), for hops and bounces). Keeps planted feet and a downed body on the floor whatever the poses do."""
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
    print("GROUND %-9s root dz %+.3f..%+.3f" % (act.name, min(fix.values()), max(fix.values())))
# Smoothing (Wren v38, user: "animation clean up"; same as build_jeff.py smooth_action): loops get a Cycles modifier on
# every curve so the seam keys get cyclic handles (they stopped dead at the seam), and the fifth arm trails the body by a
# few frames (follow-through), more at its tip.
LOOP_ACTS = {"idle", "walk", "dance", "sing"}
LAG = {"tail": 2, "tail_tip": 4}
def smooth_action(act, name, s, e):
    act.use_frame_range = True; act.frame_start = s; act.frame_end = e; act.use_cyclic = name in LOOP_ACTS
    cb = act.layers[0].strips[0].channelbag(act.slots[0])
    for fc in cb.fcurves:
        bone = fc.data_path.split('"')[1] if fc.data_path.startswith("pose.bones") else ""
        d = LAG.get(bone, 0)
        if d:
            for kp in fc.keyframe_points:
                kp.co.x += d; kp.handle_left.x += d; kp.handle_right.x += d
        if name in LOOP_ACTS:
            fc.modifiers.new("CYCLES")
        fc.update()
def make_action(name, keys, ground_opts=None):
    """keys: [(frame, pose)]; every bone is keyed at every key frame"""
    rig.animation_data_create()
    act = bpy.data.actions.new(name); act.use_fake_user = True
    rig.animation_data.action = act
    used = sorted(BONES)   # every bone keyed in every action, so no pose leaks in from the previous animation
    for f, pose in keys:
        pose_reset()
        for b, rots in pose.items():
            if b == "_root": continue
            for a, d in rots: turn(b, AX[a], d)
        dx, dz, dback = pose.get("_root", (0, 0, 0))
        rig.pose.bones["Root"].location = Vector((dx, dz, -dback))   # Root's local axes: X = world X, Y = up, Z = forward
        for b in used:
            rig.pose.bones[b].keyframe_insert("rotation_quaternion", frame=f)
        rig.pose.bones["Root"].keyframe_insert("location", frame=f)
    smooth_action(act, name, keys[0][0], keys[-1][0])
    ground(act, **(ground_opts or {}))
    rig.animation_data.action = None
    pose_reset()
    print("ACTION %-9s frames %3d-%-3d keys %2d bones %d" % (name, keys[0][0], keys[-1][0], len(keys), len(used)))
    return act

# ==== Choreo v1 (2026-12-13): idle / dance / sing with real leg action. Replaces the block from "# idle: slow breath"
# to the sing make_action, minus the walk section in between (keep walk as it is). merge() is defined further down this
# file, so these use {**a, **b} like the old sing did. Leg angles were solved against the rig so a planted foot sits where
# it stands at rest (nothing for the foot-planting pass to drag) and checked on the skinned mesh: planted soles < 5 mm off
# the floor, the toe-tap heel 10 cm up (pitched 24 deg, past plant.py's TIP1 = 20), lifted feet 14-15 cm clear (past its
# LIFT_T = 0.12). His legs are short under a big body, so the knees bend further than Jeff's for the same read (hips
# drop 5 cm on a dance beat, the knee-up takes the thigh to -45 and the shin to 88).

# idle (2 s loop): he can't keep still: a little bob into his knees with his weight going left (frame 0), up through
# centre (15), down again with his weight to the right (30), up (45); breath, head tilt, arms swinging a touch with the
# weight, the fifth arm swaying and curling. The bobs sit on frames 0 and 30, in phase with plant.py's idle dip.
# frames 0/60: bob down, weight on the left leg (frame 30 is its mirror)
P_IDLE_L = {"hips": [("Y", -4), ("Z", 2)], "spine": [("Z", -2)], "chest": [("X", 1), ("Y", 2)], "neck": [("X", 1)],
            "head": [("Y", -3)], "upperarm.L": [("X", -4), ("Y", -3)], "upperarm.R": [("X", 4), ("Y", -2)],
            "thigh.L": [("Z", -2), ("X", -11), ("Y", 7)], "shin.L": [("X", 24)], "foot.L": [("X", -12), ("Z", 1)],
            "thigh.R": [("Z", 4), ("X", -14), ("Y", 5)], "shin.R": [("X", 32)], "foot.R": [("X", -19), ("Z", -4)],
            "tail": [("Z", 14)], "tail_tip": [("X", -12)], "_root": (0.025, -0.03, 0)}
# frame 15: up, a breath in, head tilt (frame 45 tilts the other way)
P_IDLE_UP = {"chest": [("X", -2.5)], "neck": [("X", -2)], "head": [("Y", 4)], "thigh.L": [("X", -4)], "shin.L": [("X", 8)],
             "foot.L": [("X", -4)], "thigh.R": [("X", -4)], "shin.R": [("X", 8)], "foot.R": [("X", -4)],
             "tail": [("Z", 2)], "tail_tip": [("X", 4)], "_root": (0, -0.004, 0)}
make_action("idle", [(0, P_IDLE_L), (15, P_IDLE_UP), (30, mirror(P_IDLE_L)), (45, {**P_IDLE_UP, "head": [("Y", -3)], "tail": [("Z", -2)]}),
                     (60, P_IDLE_L)])

# walk: 24-frame cycle, right foot forward at frame 0; arms swing against the legs; a derpy head bob on each "down"
CONTACT = {"thigh.R": [("X", -24)], "shin.R": [("X", 6)], "foot.R": [("X", -14)],
           "thigh.L": [("X", 20)], "shin.L": [("X", 12)], "foot.L": [("X", 16)],
           "upperarm.L": [("X", -22)], "upperarm.R": [("X", 22)], "forearm.L": [("X", -12)],
           "spine": [("Z", -5)], "tail": [("Z", 14)], "neck": [("X", 2)], "_root": (0, -0.005, 0)}
DOWN = {"thigh.R": [("X", -16)], "shin.R": [("X", 20)], "foot.R": [("X", -4)],
        "thigh.L": [("X", 12)], "shin.L": [("X", 34)], "foot.L": [("X", 12)],
        "upperarm.L": [("X", -14)], "upperarm.R": [("X", 14)], "forearm.L": [("X", -10)],
        "spine": [("Z", -3)], "tail": [("Z", 8)], "tail_tip": [("X", 10)], "neck": [("X", 8)], "_root": (0, -0.035, 0)}
PASSING = {"thigh.R": [("X", 0)], "shin.R": [("X", 4)], "foot.R": [("X", 0)],
           "thigh.L": [("X", -16)], "shin.L": [("X", 58)], "foot.L": [("X", -6)],
           "upperarm.L": [("X", 0)], "upperarm.R": [("X", 0)], "tail": [("Z", 0)], "neck": [("X", 3)], "_root": (0, 0.0, 0)}
UP = {"thigh.R": [("X", 14)], "shin.R": [("X", 2)], "foot.R": [("X", 18)],
      "thigh.L": [("X", -26)], "shin.L": [("X", 30)], "foot.L": [("X", -10)],
      "upperarm.L": [("X", 12)], "upperarm.R": [("X", -12)], "forearm.R": [("X", -10)],
      "spine": [("Z", 3)], "tail": [("Z", -8)], "tail_tip": [("X", -6)], "neck": [("X", 0)], "_root": (0, 0.022, 0)}
make_action("walk", [(0, CONTACT), (3, DOWN), (6, PASSING), (9, UP),
                     (12, mirror(CONTACT)), (15, mirror(DOWN)), (18, mirror(PASSING)), (21, mirror(UP)), (24, CONTACT)])


# dance: the "pony" / step-knee, excited. Every beat he lands on a foot with both knees bent (hips DOWN, hip popped out over
# that foot, pelvis turned, chest back the other way), one arm up waving and the other pumping a fist (as before); on the
# "&" he springs up on that leg and the other knee comes up (foot 15 cm off the floor) with the pumping elbow dropping to
# meet it, chin up; the lifted foot is the one that lands on the next beat. The fifth arm swings against the hips.
#   beat 1 STEP (on the left)  & KNEE (right knee up)  beat 2 mirror(STEP)  & mirror(KNEE)  ... x2, seam = STEP
P_STEP = {"hips": [("Y", -9), ("Z", 6)], "spine": [("Z", -4)], "chest": [("Y", 7)], "neck": [("Y", -4)], "head": [("Y", -7)],
         "upperarm.L": [("Y", -75)], "forearm.L": [("Y", -35)], "upperarm.R": [("X", -35)],
         "forearm.R": [("X", -65)], "thigh.L": [("Z", -6), ("X", -16), ("Y", 15)], "shin.L": [("X", 33)],
         "foot.L": [("X", -16), ("Z", 2)], "thigh.R": [("Z", 4), ("X", -19), ("Y", 12)], "shin.R": [("X", 46)],
         "foot.R": [("X", -28), ("Z", -6)], "tail": [("Z", 25)], "tail_tip": [("X", -14)], "_root": (0.05, -0.055, 0)}
P_KNEE = {"hips": [("Y", -6), ("Z", 4)], "spine": [("Z", -2), ("X", -3)], "chest": [("Y", 4), ("X", -4)], "neck": [("Y", -2)],
         "head": [("Y", -4), ("X", -6)], "upperarm.L": [("Y", -100)], "forearm.L": [("Y", -15)],
         "upperarm.R": [("X", -12), ("Y", 8)], "forearm.R": [("X", -100)],
         "thigh.L": [("Z", -4), ("X", -6), ("Y", 11)], "shin.L": [("X", 13)], "foot.L": [("X", -5), ("Z", 3)],
         "thigh.R": [("Z", 4), ("X", -45), ("Y", 10)], "shin.R": [("X", 88)], "foot.R": [("X", -26), ("Z", 2)],
         "tail": [("Z", 10)], "tail_tip": [("X", 8)], "_root": (0.05, -0.02, 0)}
make_action("dance", [(0, P_STEP), (6, P_KNEE), (13, mirror(P_STEP)), (19, mirror(P_KNEE)),
                      (25, P_STEP), (31, P_KNEE), (38, mirror(P_STEP)), (44, mirror(P_KNEE)), (50, P_STEP)])

# sing: the nod on every beat, head tilts alternating, an open-hand gesture that swaps hands at the half, the other hand on
# the belly (as before). New: a backing singer's step-touch in place under it:
#   beat 1 STEP_R  weight onto the right foot, knees bent (down)
#   &      LIFT_L  up on the right leg, the left foot lifts 14 cm
#   beat 2 TOUCH_L the left toe taps down beside it (heel up, no weight), knees bent (down)
#   &      SHIFT   up through centre, both feet flat
#   beats 3-4 the mirror, starting on the left foot; the gesture swaps to the left hand on beat 3 with the weight.
# The leg dicts only hold hips, spine, legs and _root, so they never overwrite SING_R's bones.
SING_R = {"neck": [("X", 7)], "head": [("Y", 6)], "chest": [("X", -3)],
          "upperarm.R": [("Y", 38)], "forearm.R": [("X", -50)], "hand.R": [("Y", 20)],
          "upperarm.L": [("X", -18)], "forearm.L": [("X", -75), ("Z", -20)], "tail": [("Z", 10)]}
SING_UP = {"neck": [("X", -2)], "head": [("Y", 0)], "chest": [("X", -1)]}
SING_L = mirror(SING_R)
STEP_R = {"hips": [("Y", 7), ("Z", -4)], "spine": [("Z", 4)], "thigh.L": [("Z", -4), ("X", -16), ("Y", -10)],
          "shin.L": [("X", 38)], "foot.L": [("X", -23), ("Z", 4)], "thigh.R": [("Z", 4), ("X", -13), ("Y", -12)],
          "shin.R": [("X", 27)], "foot.R": [("X", -13), ("Z", -2)], "_root": (-0.045, -0.04, 0)}
LIFT_L = {"hips": [("Y", 5), ("Z", -3)], "spine": [("Z", 3)], "thigh.L": [("Z", -4), ("X", -42), ("Y", -8)],
          "shin.L": [("X", 84)], "foot.L": [("X", -30)], "thigh.R": [("Z", 3), ("X", -5), ("Y", -9)],
          "shin.R": [("X", 10)], "foot.R": [("X", -4), ("Z", -2)], "_root": (-0.045, -0.015, 0)}
TOUCH_L = {"hips": [("Y", 6), ("Z", -5)], "spine": [("Z", 5)], "thigh.L": [("Z", -6), ("X", -31), ("Y", -8)],
           "shin.L": [("X", 57)], "foot.L": [("X", -4), ("Z", 2)], "thigh.R": [("Z", 5), ("X", -13), ("Y", -10)],
           "shin.R": [("X", 28)], "foot.R": [("X", -14), ("Z", -2)], "_root": (-0.035, -0.04, 0)}
SHIFT = {"hips": [("Y", 0)], "spine": [("Z", 0)], "thigh.L": [("X", -7)], "shin.L": [("X", 14)], "foot.L": [("X", -8)],
         "thigh.R": [("X", -7)], "shin.R": [("X", 14)], "foot.R": [("X", -8)], "_root": (0, -0.01, 0)}
make_action("sing", [(0, {**SING_R, **STEP_R}), (6, {**SING_R, **SING_UP, **LIFT_L}), (13, {**SING_R, "head": [("Y", -6)], **TOUCH_L}),
                     (19, {**SING_R, **SING_UP, **SHIFT}), (25, {**SING_L, **mirror(STEP_R)}), (31, {**SING_L, **SING_UP, **mirror(LIFT_L)}),
                     (38, {**SING_L, "head": [("Y", 6)], **mirror(TOUCH_L)}), (44, {**SING_L, **SING_UP, **SHIFT}), (50, {**SING_R, **STEP_R})])


# wave: right arm up and waving from the elbow, the fifth arm waving along out of time, head tilted; back to rest
ARM_UP = {"upperarm.R": [("Y", 100)], "forearm.R": [("Y", 12)], "head": [("Y", -8)], "neck": [("X", -3)],
          "tail": [("Z", -25)], "tail_tip": [("X", -25)]}
WAVE_OUT = {**ARM_UP, "forearm.R": [("Y", 52)], "tail": [("Z", 25)], "tail_tip": [("X", 10)]}
make_action("wave", [(0, {"upperarm.R": [], "forearm.R": [], "head": [], "neck": [], "tail": [], "tail_tip": []}),
                     (8, ARM_UP), (14, WAVE_OUT), (20, ARM_UP), (26, WAVE_OUT), (32, ARM_UP),
                     (40, {"upperarm.R": [], "forearm.R": [], "head": [], "neck": [], "tail": [], "tail_tip": []})])

# hit: knocked back (snap at frame 3), arms fling out, recovers by frame 18
HIT = {"spine": [("X", -14)], "chest": [("X", -10)], "neck": [("X", -16)], "head": [("Y", 12)],
       "upperarm.L": [("Y", -45)], "upperarm.R": [("Y", 45)], "forearm.L": [("Y", -20)], "forearm.R": [("Y", 20)],
       "thigh.L": [("X", -8)], "shin.L": [("X", 14)], "tail": [("Z", 20)], "_root": (0, -0.01, 0.07)}
make_action("hit", [(0, blend(HIT, 0)), (3, HIT), (8, blend(HIT, 0.45)), (18, blend(HIT, 0))])

# knockout: the hit, a fall onto his back (Root pivots at the feet, lifted so the body lands on the floor), a bounce,
# arms and legs flop; then the fifth arm levers like a starfish righting itself, and gives up
FALL = {**HIT, "Root": [("X", -55)], "upperarm.L": [("Y", -120)], "upperarm.R": [("Y", 120)],
        "thigh.L": [("X", -35)], "thigh.R": [("X", -30)], "_root": (0, 0.06, 0.1)}
DOWNED = {"Root": [("X", -90)], "neck": [("X", -10)], "head": [("Y", 22)],
          "upperarm.L": [("Y", -95)], "upperarm.R": [("Y", 100)], "forearm.L": [("Y", -20)], "forearm.R": [("Y", 30)],
          "thigh.L": [("X", -12)], "thigh.R": [("X", -8)], "shin.L": [("X", 20)],
          "tail": [("Z", 80), ("X", 15)], "tail_tip": [("X", 10)], "_root": (0, 0.15, 0.12)}
make_action("knockout", [(0, blend(HIT, 0)), (4, HIT), (14, FALL), (22, DOWNED),
                         (26, {**DOWNED, "Root": [("X", -84)], "_root": (0, 0.17, 0.12)}), (30, DOWNED),
                         (38, {**DOWNED, "tail": [("Z", 70), ("X", -55)], "tail_tip": [("X", -40)]}),
                         (46, {**DOWNED, "tail": [("Z", 75), ("X", -45)], "tail_tip": [("X", -30)]}), (56, DOWNED)],
            ground_opts={"lift": lambda f: 0.05 * max(0.0, 1 - abs(f - 26) / 4)})   # the bounce off the floor


# ---------------------------------------------------------------- duet moves for the boss fight (Wren v37)
# In the fight Patrick stands on the screen's right, so Jeff is on Patrick's RIGHT (-X), DUET_GAP metres away for a slap;
# for the finale punch the game turns Patrick to face Jeff. Targets are Jeff's body (tools/boss_jeff/build_jeff.py: butt
# z 0.92, 0.13 behind; crotch z 0.9). Hands that reach a point are solved by grid search on the bones, never typed.
DUET_GAP = 0.55
def apply_pose(pose):
    pose_reset()
    for b, rots in pose.items():
        if b == "_root": continue
        for a, d in rots: turn(b, AX[a], d)
    dx, dz, dback = pose.get("_root", (0, 0, 0))
    rig.pose.bones["Root"].location = Vector((dx, dz, -dback))
    bpy.context.view_layer.update()
def merge(*ps):
    out = {}
    for p in ps: out.update(p)
    return out
def posed(bone, p_rest):
    return rig.pose.bones[bone].matrix @ rig.data.bones[bone].matrix_local.inverted() @ Vector(p_rest)
HAND_PT = {s: tuple(BONES["hand." + s][1]) for s in ("L", "R")}     # the starfish arm's tip
def solve_reach(base, side, target_bone, target_pt, sign_y, out=0.12, front=0.5, low=True):
    """grid search upper arm (Y, X) and forearm (Y, X) so the arm tip lands on a point carried by target_bone"""
    def err(uy, ux, fy, fx):
        apply_pose(merge(base, {"upperarm." + side: [("Y", uy * sign_y), ("X", ux)], "forearm." + side: [("Y", fy * sign_y), ("X", fx)]}))
        e = (posed("hand." + side, HAND_PT[side]) - posed(target_bone, target_pt)).length
        el = rig.pose.bones["forearm." + side].head
        el = rig.data.bones["chest"].matrix_local @ rig.pose.bones["chest"].matrix.inverted() @ el
        e += 4 * max(0.0, out - el.x * (1 if side == "L" else -1)) + 4 * max(0.0, -front - el.y)
        return e
    best = None
    for uy in range(-45 if low else 30, 181, 15):
        for ux in range(-90, 46, 15):
            for fy in range(-30, 151, 15):
                for fx in range(-135, 46, 15):
                    e = err(uy, ux, fy, fx)
                    if best is None or e < best[0]: best = (e, uy, ux, fy, fx)
    for step in (5, 2):
        e0, a0, b0, c0, d0 = best
        for uy in (a0 - step, a0, a0 + step):
            for ux in (b0 - step, b0, b0 + step):
                for fy in (c0 - step, c0, c0 + step):
                    for fx in (d0 - step, d0, d0 + step):
                        e = err(uy, ux, fy, fx)
                        if e < best[0]: best = (e, uy, ux, fy, fx)
    e, uy, ux, fy, fx = best
    print("REACH hand.%s -> %s: miss %.3f m" % (side, target_bone, e))
    return merge(base, {"upperarm." + side: [("Y", uy * sign_y), ("X", ux)], "forearm." + side: [("Y", fy * sign_y), ("X", fx)]})
REST = {"tail": [], "tail_tip": []}

# point: right arm straight out at Jeff, head turned to him, the fifth arm pointing too
POINT = {"upperarm.R": [("Y", 82), ("X", -10)], "forearm.R": [("Y", 6)], "head": [("Z", -25)], "chest": [("Z", -8)], "tail": [("Z", -30)]}
make_action("point", [(0, REST), (7, POINT), (24, merge(POINT, {"head": [("Z", -30), ("Y", -5)]})), (34, REST)])

# blow_kiss: right arm tip to his lips (solved), thrown open toward Jeff
MOUTH_PT = tuple(MOUTH_C + Vector((0, -0.04, 0)))
KISS_BASE = {"head": [("Z", -18), ("X", 4)], "chest": [("Z", -6)]}
KISS_MOUTH = solve_reach(KISS_BASE, "R", "head", MOUTH_PT, 1, out=0.1, front=0.4, low=False)
KISS_THROW = merge(KISS_BASE, {"upperarm.R": [("Y", 105), ("X", -25)], "forearm.R": [("Y", 8)], "head": [("Z", -28), ("Y", -6)],
                               "chest": [("Z", -10)], "tail": [("Z", -25), ("X", -20)]})
make_action("blow_kiss", [(0, REST), (8, KISS_MOUTH), (13, KISS_MOUTH), (19, KISS_THROW), (32, KISS_THROW), (42, REST)])

# slap: winds up and swats Jeff's butt (solved), follows through, the fifth arm wagging
SLAP_TGT = (-DUET_GAP, 0.13, 0.92)
SLAP_BASE = {"spine": [("Y", -8)], "chest": [("Y", -8), ("Z", -14)], "head": [("Z", -35)], "thigh.L": [("Y", 8)], "_root": (-0.04, 0, 0)}
SLAP_HIT = solve_reach(SLAP_BASE, "R", "Root", SLAP_TGT, 1)
SLAP_WIND = merge(SLAP_BASE, {"upperarm.R": [("Y", 95), ("X", -30)], "forearm.R": [("Y", 60)], "tail": [("Z", 30)]})
make_action("slap", [(0, REST), (6, SLAP_WIND), (9, merge(SLAP_HIT, {"tail": [("Z", -30)]})), (12, SLAP_HIT),
                     (20, blend(SLAP_HIT, 0.5)), (30, REST)])

# slapped: Jeff swats his butt from his right: hips jolt forward, arms fling up, heel pops, he looks back over his right
# shoulder, the fifth arm shoots straight up
SLAPPED = {"spine": [("X", -10)], "chest": [("X", -6)], "head": [("Z", -40), ("X", -6)], "_root": (0, 0, -0.04),
           "upperarm.L": [("Y", -120)], "forearm.L": [("Y", -40)], "upperarm.R": [("Y", 120)], "forearm.R": [("Y", 40)],
           "shin.R": [("X", 55)], "foot.R": [("X", 30)], "thigh.R": [("X", -10)], "tail": [("X", -60)], "tail_tip": [("X", -30)]}
make_action("slapped", [(0, REST), (3, SLAPPED), (10, merge(SLAPPED, {"head": [("Z", -46), ("Y", -8)]})), (18, blend(SLAPPED, 0.6)), (28, REST)])

# punch (the finale): the game turns him to face Jeff; he winds up, lunges and drives his fist into Jeff's crotch
# (solved: Jeff's crotch sits DUET_GAP ahead, minus Jeff's 0.17 belly), holds, then straightens up, smug
PUNCH_BASE = {"spine": [("X", 10)], "chest": [("X", 6), ("Z", 15)], "thigh.R": [("X", -25)], "shin.R": [("X", 20)],
              "thigh.L": [("X", 15)], "foot.L": [("X", 20)], "tail": [("Z", 40)], "_root": (0, 0, -0.1)}
PUNCH = solve_reach(PUNCH_BASE, "R", "Root", (-0.02, -(DUET_GAP - 0.17), 0.9), 1, out=0.05, front=0.8)
WIND = {"chest": [("Z", -25), ("X", -4)], "upperarm.R": [("X", 45), ("Y", 25)], "forearm.R": [("X", -100)], "upperarm.L": [("X", -30), ("Y", -30)],
        "tail": [("Z", -30)], "head": [("X", 6)]}
make_action("punch", [(0, REST), (8, WIND), (12, PUNCH), (22, PUNCH), (34, merge(REST, {"chest": [("X", -6)], "head": [("Y", 8)]})), (44, REST)])

# self_punch (the finale): turns back to face front, punches his own crotch (solved), jolts, folds, drops to his knees
# and falls on his face; the game fades him out from here
CROTCH_SELF = (-0.02, -0.13, 0.6)
SP_BASE = {"hips": [("X", -10)], "spine": [("X", 22)], "chest": [("X", 18)], "neck": [("X", -14)],
           "thigh.L": [("Y", 10), ("X", -10)], "thigh.R": [("Y", -10), ("X", -10)], "shin.L": [("X", 20)], "shin.R": [("X", 20)],
           "tail": [("X", -40)], "_root": (0, 0, 0.05)}
SP = solve_reach(SP_BASE, "R", "hips", CROTCH_SELF, 1, out=0.08, front=0.5)
SP_WIND = merge(REST, {"upperarm.R": [("Y", 70), ("X", -40)], "forearm.R": [("Y", 80)], "chest": [("X", -6)], "head": [("X", 8)]})
SP_JOLT = merge(SP, {"neck": [("X", -24)], "tail": [("X", -70)], "_root": (0, 0, 0.08)})
SP_KNEEL = merge(SP, {"thigh.L": [("Y", 6), ("X", -55)], "thigh.R": [("Y", -6), ("X", -55)], "shin.L": [("X", 120)], "shin.R": [("X", 120)],
                      "foot.L": [("X", 40)], "foot.R": [("X", 40)], "spine": [("X", 30)]})
SP_DOWN = merge(SP_KNEEL, {"Root": [("X", 75)], "neck": [("X", -30)], "head": [("Z", 60)], "tail": [("X", 30), ("Z", 40)], "_root": (0, 0, -0.1)})
make_action("self_punch", [(0, REST), (8, SP_WIND), (12, SP), (14, SP_JOLT), (22, SP), (34, SP_KNEEL),
                           (46, SP_DOWN), (52, merge(SP_DOWN, {"Root": [("X", 72)]})), (64, SP_DOWN)])

tris = sum(len(p.vertices) - 2 for p in pat.data.polygons)
unweighted = sum(1 for v in pat.data.vertices if not v.groups)
top = max(v.co.z for v in pat.data.vertices)
print("PATRICK tris %d verts %d mats %d bones %d unweighted %d height %.3f" % (tris, len(pat.data.vertices), len(pat.data.materials), len(BONES), unweighted, top))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "patrick.blend"))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "patrick.glb"), export_format="GLB", use_selection=False,
                          export_animation_mode="ACTIONS")

if RENDER:
    bg.inputs["Color"].default_value = (0.32, 0.26, 0.38, 1); bg.inputs["Strength"].default_value = 0.9
    scn.cycles.samples = 48
    scn.render.resolution_x, scn.render.resolution_y = 700, 900
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=3)
    obj_from_bm("floor", bm, mat("floor", "3a2147", 0.9))
    cam.data.lens = 60
    def shot(tag, yaw, dist=4.3, z=0.9, target_z=0.82):
        a = math.radians(yaw)
        look_at(cam, (-math.sin(a) * dist, -math.cos(a) * dist, z + 0.3), (0, 0, target_z))
        scn.render.filepath = os.path.join(OUT, "patrick_%s.png" % tag)
        bpy.ops.render.render(write_still=True)
        print("rendered", scn.render.filepath)
    shot("front", 0); shot("34", -35); shot("back", 180)
    scn.render.resolution_x, scn.render.resolution_y = 700, 700
    shot("shirt", -12, dist=1.5, z=1.05, target_z=1.02)
    # a derpy pose: head flopped to one side and pushed forward, shoulders up, knees in, one hand waving
    def turn(bone, axis, deg):
        pbn = rig.pose.bones[bone]; pbn.rotation_mode = "QUATERNION"
        local = rig.data.bones[bone].matrix_local.to_3x3().inverted() @ Vector(axis)
        pbn.rotation_quaternion = Quaternion(local, math.radians(deg)) @ pbn.rotation_quaternion
    turn("neck", (1, 0, 0), 12); turn("head", (0, 1, 0), -18)
    turn("spine", (1, 0, 0), -6); turn("chest", (1, 0, 0), 10)
    turn("upperarm.R", (0, 1, 0), 100); turn("forearm.R", (0, 1, 0), 30)
    turn("shoulder.L", (0, 1, 0), -10); turn("forearm.L", (1, 0, 0), -30)
    turn("thigh.L", (0, 1, 0), 4); turn("thigh.R", (0, 1, 0), -4)
    pat.data.shape_keys.key_blocks["open"].value = 0.6
    scn.render.resolution_x, scn.render.resolution_y = 700, 900
    shot("pose", -20)
    # face sheet: each shape key alone (a few with the mouth open), close up, tiled into one picture
    for b in rig.pose.bones: b.rotation_quaternion = Quaternion()
    keys = pat.data.shape_keys.key_blocks
    TILES = [("rest", {}), ("open", {"open": 1}), ("wide", {"wide": 1}), ("round", {"round": 1}), ("closed", {"closed": 1}),
             ("fv", {"fv": 1}), ("blink", {"blink": 1}), ("look_left", {"look_left": 1}), ("look_up", {"look_up": 1}),
             ("smile", {"smile": 1}), ("frown", {"frown": 1}), ("surprised", {"surprised": 1, "round": 0.6}),
             ("tongue_out", {"tongue_out": 1, "open": 0.7}), ("derp", {"derp": 1, "open": 0.7})]
    scn.render.resolution_x = scn.render.resolution_y = 320
    scn.cycles.samples = 24
    head_c = EYES["L"][0].lerp(EYES["R"][0], 0.5) + Vector((0, 0, -0.06))
    look_at(cam, head_c + Vector((-0.12, -1.05, 0.08)), head_c)
    tiles = []
    for name, vals in TILES:
        for k in keys[1:]: k.value = vals.get(k.name, 0.0)
        f = os.path.join(OUT, "_face_%s.png" % name)
        scn.render.filepath = f
        bpy.ops.render.render(write_still=True)
        tiles.append((name, f))
    from PIL import Image, ImageDraw
    cols = 7
    sheet = Image.new("RGB", (320 * cols, 320 * ((len(tiles) + cols - 1) // cols)), (30, 24, 36))
    for i, (name, f) in enumerate(tiles):
        im = Image.open(f).convert("RGB")
        ImageDraw.Draw(im).text((8, 6), name, fill=(255, 255, 255))
        sheet.paste(im, ((i % cols) * 320, (i // cols) * 320))
        os.remove(f)
    sheet.save(os.path.join(OUT, "patrick_face_sheet.png"))
    print("rendered", os.path.join(OUT, "patrick_face_sheet.png"))

# build_starfish.py: original humanoid starfish "Patrick" for the victory song (Wren v36, 2026-12-09).
# Original design, not a copy of any existing character. A mint-green humanoid starfish: a derpy egg head with
# five star-tipped spikes, crossed googly eyes (one bigger), a slack grin with a gap tooth, yellow spots.
# Clothes: hot pink punk jacket with silver spikes and studs, ripped pink jeans, pink boots, and a white
# T-shirt with a printed picture of himself on the front (a decal texture, drawn here).
# Flat-shaded, one colour per material. Z up, metres, about 1.3 m tall. Front is -Y.
#
# Run:  <python with bpy> tools/boss_starfish/build_starfish.py [--out DIR] [--render]
#   writes DIR/starfish_patrick.blend, DIR/starfish_patrick.glb and, with --render, DIR/starfish_{front,34,pose}.png
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix, Quaternion

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
OUT = args[args.index("--out") + 1] if "--out" in args else "."
RENDER = "--render" in args
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

MATS = {}
def mat(name, hexcol, rough=0.6, metal=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    c = tuple(int(hexcol[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    b.inputs["Base Color"].default_value = tuple(x ** 2.2 for x in c) + (1.0,)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    MATS[name] = m
    return m

SKIN = mat("starfish_mint", "7fd9b0", 0.55)
SPOT = mat("spot_yellow", "ffe36b", 0.5)
WHITE = mat("eye_white", "fbfbf4", 0.3)
PUPIL = mat("pupil", "1b2a3a", 0.3)
MOUTH = mat("mouth", "5a1424", 0.5)
TEETH = mat("teeth", "ffffff", 0.3)
PINK = mat("punk_pink", "ff2fa0", 0.35)
PINK_HAIR = mat("hair_pink", "ff4fb0", 0.4)
JEANS = mat("jeans_pink", "ff7ac6", 0.7)
BOOT = mat("boot_pink", "ff1f8e", 0.2, 0.2)
SOLE = mat("sole_black", "1a1420", 0.6)
SILVER = mat("silver", "d8d8e0", 0.25, 1.0)
SHIRT = mat("shirt_white", "f4f1ea", 0.8)

def obj_from_bm(name, bm, m):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = False
    o = bpy.data.objects.new(name, me)
    scn.collection.objects.link(o)
    o.data.materials.append(m)
    return o

def ellipsoid(name, m, loc, r, sx=1.0, sy=1.0, sz=1.0, subd=2):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subd, radius=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * r * sx, v.co.y * r * sy, v.co.z * r * sz))
    o = obj_from_bm(name, bm, m); o.location = loc
    return o

def tube(name, m, p0, p1, r0, r1, sides=7):
    """a cone-like tube from p0 (radius r0) to p1 (radius r1)"""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=sides, radius1=r0, radius2=r1, depth=d.length)
    rot = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation((p0 + p1) / 2) @ rot, verts=bm.verts)
    return obj_from_bm(name, bm, m)

def spike(name, m, base, tip, r, sides=5):
    return tube(name, m, base, tip, r, 0.001, sides)

def box(name, m, loc, size):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    o = obj_from_bm(name, bm, m); o.location = loc
    return o

# ---- skeleton (Z up, front -Y): root, spine, head, arms and legs with a forearm and shin each ----
BONES = {
    "root":     ((0, 0, 0.0), (0, 0, 0.1), None),
    "spine":    ((0, 0, 0.5), (0, 0, 0.85), "root"),
    "head":     ((0, 0, 0.85), (0, 0, 1.25), "spine"),
    "upperarm.L": ((0.2, 0, 0.8), (0.32, 0, 0.66), "spine"),
    "forearm.L":  ((0.32, 0, 0.66), (0.44, 0, 0.5), "upperarm.L"),
    "upperarm.R": ((-0.2, 0, 0.8), (-0.32, 0, 0.66), "spine"),
    "forearm.R":  ((-0.32, 0, 0.66), (-0.44, 0, 0.5), "upperarm.R"),
    "thigh.L":  ((0.09, 0, 0.5), (0.1, 0, 0.27), "root"),
    "shin.L":   ((0.1, 0, 0.27), (0.1, 0, 0.06), "thigh.L"),
    "thigh.R":  ((-0.09, 0, 0.5), (-0.1, 0, 0.27), "root"),
    "shin.R":   ((-0.1, 0, 0.27), (-0.1, 0, 0.06), "thigh.R"),
}
def seg_dist(p, a, b):
    ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length

parts = []
# ---- body: skin under everything ----
parts.append(ellipsoid("torso", SKIN, (0, 0, 0.68), 0.19, 1.05, 0.7, 0.95))
parts.append(ellipsoid("pelvis", SKIN, (0, 0, 0.5), 0.14, 1.1, 0.8, 0.7))
parts.append(ellipsoid("head_egg", SKIN, (0, 0, 1.08), 0.22, 0.92, 0.9, 1.05, subd=3))
for k, (x, ang) in enumerate([(0.0, 0), (1, 0), (-1, 0)]):
    pass
# five star-tipped spikes on the head (his star-shaped hair), pink
for k in range(5):
    a = math.radians(-90 + 72 * k)
    base = Vector((math.cos(a) * 0.12, math.sin(a) * 0.1, 1.27))
    tip = base + Vector((math.cos(a) * 0.1, math.sin(a) * 0.1, 0.16))
    parts.append(spike("hair_spike%d" % k, PINK_HAIR, base, tip, 0.05))
# spots on the body and head
for i, (p, r) in enumerate([((0.07, -0.13, 0.78), 0.035), ((-0.09, -0.12, 0.6), 0.03), ((0.0, -0.17, 0.92), 0.028),
                             ((0.14, -0.11, 0.7), 0.03), ((-0.15, 0.0, 0.8), 0.028)]):
    parts.append(ellipsoid("spot%d" % i, SPOT, p, r, 1.0, 0.3, 1.0, subd=1))
for i, (p, r) in enumerate([((0.1, -0.2, 1.12), 0.03), ((-0.13, -0.18, 1.02), 0.026), ((0.0, -0.22, 1.2), 0.022)]):
    parts.append(ellipsoid("hspot%d" % i, SPOT, p, r, 1.0, 0.3, 1.0, subd=1))

# derpy eyes: mismatched, crossed pupils (his left eye, +X, is the big one)
parts.append(ellipsoid("eyeL", WHITE, (0.085, -0.17, 1.12), 0.075, subd=2))
parts.append(ellipsoid("eyeR", WHITE, (-0.085, -0.17, 1.1), 0.058, subd=2))
parts.append(ellipsoid("pupL", PUPIL, (0.05, -0.245, 1.11), 0.034, subd=1))
parts.append(ellipsoid("pupR", PUPIL, (-0.06, -0.225, 1.11), 0.026, subd=1))
# slack grin: a wide dark ellipse under the nose, a gap tooth, and a crooked tongue-tip
parts.append(ellipsoid("mouth", MOUTH, (0.0, -0.19, 0.93), 0.11, 1.0, 0.25, 0.42, subd=2))
parts.append(ellipsoid("tooth", TEETH, (0.02, -0.205, 0.95), 0.032, 0.8, 0.3, 1.0, subd=1))
parts.append(ellipsoid("gaptooth", TEETH, (-0.05, -0.2, 0.955), 0.025, 0.8, 0.3, 1.0, subd=1))

# ---- punk: pink jacket over the shoulders, silver spikes, studded belt, ripped jeans, boots ----
parts.append(ellipsoid("jacket", PINK, (0, 0.01, 0.72), 0.205, 1.12, 0.78, 1.0, subd=2))
for k, x in enumerate([0.22, 0.0, -0.22]):
    parts.append(spike("shoulder_spike%d" % k, SILVER, Vector((x, -0.03, 0.9)), Vector((x * 1.1, -0.04, 0.99)), 0.03))
parts.append(box("belt", PINK, (0, -0.12, 0.5), (0.25, 0.05, 0.05)))
for k, x in enumerate([-0.09, 0.0, 0.09]):
    parts.append(ellipsoid("stud%d" % k, SILVER, (x, -0.16, 0.5), 0.012, subd=1))
parts.append(ellipsoid("jeansL", JEANS, (0.1, 0, 0.38), 0.075, 1.0, 1.0, 2.2, subd=2))
parts.append(ellipsoid("jeansR", JEANS, (-0.1, 0, 0.38), 0.075, 1.0, 1.0, 2.2, subd=2))
parts.append(ellipsoid("bootL", BOOT, (0.1, -0.03, 0.06), 0.09, 0.85, 1.6, 0.6, subd=2))
parts.append(ellipsoid("bootR", BOOT, (-0.1, -0.03, 0.06), 0.09, 0.85, 1.6, 0.6, subd=2))
parts.append(box("soleL", SOLE, (0.1, -0.03, 0.015), (0.13, 0.2, 0.03)))
parts.append(box("soleR", SOLE, (-0.1, -0.03, 0.015), (0.13, 0.2, 0.03)))
# arms: pink sleeves, the star hands
parts.append(tube("sleeveL", PINK, (0.2, 0, 0.8), (0.32, 0, 0.66), 0.075, 0.065))
parts.append(tube("sleeveR", PINK, (-0.2, 0, 0.8), (-0.32, 0, 0.66), 0.075, 0.065))
parts.append(tube("armL", SKIN, (0.32, 0, 0.66), (0.44, 0, 0.5), 0.05, 0.045))
parts.append(tube("armR", SKIN, (-0.32, 0, 0.66), (-0.44, 0, 0.5), 0.05, 0.045))
for k, (cx, cz) in enumerate([(0.46, 0.46), (-0.46, 0.46)]):
    parts.append(ellipsoid("hand%d" % k, SKIN, (cx, 0, cz), 0.065, subd=1))

# ---- the T-shirt with himself on it: a white shirt front with a printed decal ----
parts.append(box("shirt", SHIRT, (0, -0.135, 0.73), (0.27, 0.02, 0.22)))
decal_bm = bmesh.new()
bmesh.ops.create_grid(decal_bm, x_segments=1, y_segments=1, size=0.11)
for v in decal_bm.verts:
    v.co = Vector((v.co.x, -0.15, v.co.z + 0.73))
decal = obj_from_bm("shirt_decal", decal_bm, mat("decal_placeholder", "ffffff"))
decal_mat = bpy.data.materials.new("shirt_print")
decal_mat.use_nodes = True
decal.data.materials[0] = decal_mat
parts.append(decal)

# draw the picture of him: mint star with eyes and grin on a white ground (texture painted pixel by pixel)
SIZE = 128
img = bpy.data.images.new("shirt_print_img", SIZE, SIZE, alpha=True)
px = [0.0] * (SIZE * SIZE * 4)
def inside_star(x, y):
    a = math.atan2(y, x); r = math.hypot(x, y)
    k = (a + math.pi / 2) % (2 * math.pi / 5) / (2 * math.pi / 5)      # 0..1 across one arm
    edge = 0.27 + 0.2 * (1 - abs(2 * k - 1))                           # radius at this angle
    return r < edge
for j in range(SIZE):
    for i in range(SIZE):
        x = (i + 0.5) / SIZE * 2 - 1; y = (j + 0.5) / SIZE * 2 - 1
        c = (1.0, 1.0, 1.0, 1.0)
        if inside_star(x, y): c = (0.5, 0.85, 0.69, 1.0)                # mint body
        if math.hypot(x - 0.2, y - 0.1) < 0.12: c = (1, 1, 1, 1)        # eye whites
        if math.hypot(x - 0.2, y - 0.1) < 0.06: c = (0.1, 0.16, 0.22, 1)
        if math.hypot(x + 0.2, y - 0.1) < 0.09: c = (1, 1, 1, 1)
        if math.hypot(x + 0.2, y - 0.1) < 0.04: c = (0.1, 0.16, 0.22, 1)
        if abs(x) < 0.25 and abs(y + 0.25 - 0.5 * (x * x) * 2) < 0.04 and y < -0.05: c = (0.35, 0.08, 0.14, 1)  # grin
        o = (j * SIZE + i) * 4
        px[o:o + 4] = c
img.pixels = px
tex = decal_mat.node_tree.nodes.new("ShaderNodeTexImage"); tex.image = img
bsdf = decal_mat.node_tree.nodes["Principled BSDF"]
decal_mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
decal_mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"]) if "Emission Color" in bsdf.inputs else None
bsdf.inputs["Roughness"].default_value = 0.8
# the decal's UVs: the grid has them by default

# ---- join everything into one character, skin it to the bones ----
rig_data = bpy.data.armatures.new("StarfishRig")
rig = bpy.data.objects.new("StarfishRig", rig_data); scn.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for n, (h, t, par) in BONES.items():
    eb = rig_data.edit_bones.new(n); eb.head = Vector(h); eb.tail = Vector(t)
for n, (h, t, par) in BONES.items():
    if par: rig_data.edit_bones[n].parent = rig_data.edit_bones[par]
bpy.ops.object.mode_set(mode="OBJECT")

for o in parts:
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    names = list(BONES)
    groups = {n: o.vertex_groups.new(name=n) for n in names}
    mw = o.matrix_world
    for v in o.data.vertices:
        p = mw @ v.co
        ws = [1.0 / (seg_dist(p, Vector(BONES[n][0]), Vector(BONES[n][1])) ** 4 + 1e-6) for n in names]
        tot = sum(ws)
        for n, w in zip(names, ws):
            if w / tot > 0.02: groups[n].add([v.index], w / tot, "REPLACE")
    o.parent = rig
    mod = o.modifiers.new("rig", "ARMATURE"); mod.object = rig

bpy.ops.object.select_all(action="DESELECT")
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
star = bpy.context.view_layer.objects.active
star.name = "Starfish"; star.data.name = "Starfish"
star.parent = rig

tris = sum(len(p.vertices) - 2 for p in star.data.polygons)
unweighted = sum(1 for v in star.data.vertices if not v.groups)
print("STARFISH tris %d verts %d mats %d bones %d unweighted %d" % (tris, len(star.data.vertices), len(star.data.materials), len(BONES), unweighted))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "starfish_patrick.blend"))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "starfish_patrick.glb"), export_format="GLB", use_selection=False)

if RENDER:
    scn.render.engine = "CYCLES"
    scn.cycles.samples = 48
    scn.cycles.device = "CPU"
    scn.render.resolution_x, scn.render.resolution_y = 760, 760
    w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.2, 0.35, 0.5, 1)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); scn.collection.objects.link(sun)
    sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam)
    cam.data.lens = 50; scn.camera = cam
    for tag, yaw, pose in (("front", 0, False), ("34", -35, False), ("pose", -20, True)):
        if pose:
            for bone, axis, deg in (("upperarm.L", (1, 0, 0), -70), ("forearm.R", (1, 0, 0), 60), ("head", (0, 1, 0), 14)):
                pb = rig.pose.bones[bone]; pb.rotation_mode = "QUATERNION"
                local = rig.data.bones[bone].matrix_local.to_3x3().inverted() @ Vector(axis)
                pb.rotation_quaternion = Quaternion(local, math.radians(deg)) @ pb.rotation_quaternion
        a = math.radians(yaw)
        cam.location = (-math.sin(a) * 2.6, -math.cos(a) * 2.6, 0.9)
        cam.rotation_euler = (math.radians(84), 0, -a)
        scn.render.filepath = os.path.join(OUT, "starfish_%s.png" % tag)
        bpy.ops.render.render(write_still=True)
        print("rendered", scn.render.filepath)

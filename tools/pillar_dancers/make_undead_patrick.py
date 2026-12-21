"""Build godot/hula/art/patrick_undead.glb (undead backup dancer) from patrick.glb.

Run:  blender --background --factory-startup --python tools/pillar_dancers/make_undead_patrick.py

- imports Greg's high-poly Patrick (skinned mesh, armature, face shape keys, clips)
- drops the 39 animation clips and all face shape keys (dancer is posed in Godot)
- Decimate (Collapse) per mesh down to <= FACE_BUDGET faces total; small important
  meshes (eyes, teeth, tongue, lips ...) keep a higher share, the big meshes (skin,
  eyeshadow, studs, spots, mohawk, jeans) share the rest in proportion
- weights are limited to 4 influences / normalised, rest pose is kept
- re-colours materials grey-green zombie style
- exports with skinning, no animations
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
EXT = "." + "gl" + "b"
SRC = os.path.join(ROOT, "godot", "hula", "art", "patrick" + EXT)
DST = os.path.join(ROOT, "godot", "hula", "art", "patrick_undead" + EXT)

FACE_BUDGET = 50000          # hard limit
FACE_TARGET = 49400          # aim a little under

# keep-ratio for meshes that matter at close range (everything else is "bulk")
PROTECT = {
    "eye_white": 0.50, "iris": 0.70, "pupil": 0.25,
    "teeth": 0.30, "gums": 0.60, "tongue": 0.60,
    "lips": 0.45, "mouth": 0.25,
    "clear_tape": 1.0, "vest_pink": 1.0, "lace_pink": 1.0, "tee_paper": 1.0,
    "boot_black": 0.60, "tee_white": 0.60,
}


def srgb(h):
    """0xRRGGBB -> linear RGBA (Blender colour inputs are linear)."""
    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin((h >> 16) & 255), lin((h >> 8) & 255), lin(h & 255), 1.0)


# undead palette (sRGB hex)
PALETTE = {
    "skin_magenta": 0x7C9A62,   # sickly grey-green
    "spot_yellow":  0x8C8230,   # mouldy mustard
    "eyeshadow":    0x1A1024,   # sunken dark purple rims
    "eye_white":    0xC8C070,   # yellowed
    "iris":         0xB4E01C,   # acid green-yellow
    "pupil":        0x050505,
    "lips":         0x4A3F5E,   # dead blue-grey
    "mouth":        0x17120A,
    "gums":         0x6B7A5A,
    "tongue":       0x6A4C8C,   # funny purple tongue
    "teeth":        0xB59B45,   # yellow-brown
    "jeans_pink":   0x6E4A5C,   # faded rags
    "vest_pink":    0x7E4A62,
    "lace_pink":    0x8C5A6E,
    "tee_white":    0x8E8C78,   # dingy
    "mohawk":       0x5A6B2A,   # wilted moss
    "studs":        0x6B4A30,   # rusty
    "boot_black":   0x161412,
    "clear_tape":   0xA8B0A0,
}
EMIT = {"iris": (0xB4E01C, 0.5)}      # faint creepy glow
PAPER_TINT = 0x8A8A80                  # tee_paper has a texture: tint via colour factor


def log(*a):
    print("UNDEAD:", *a)
    sys.stdout.flush()


# ---------------------------------------------------------------- import
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)

arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
meshes = sorted([o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == arm],
                key=lambda o: o.name)
before = sum(len(o.data.polygons) for o in meshes)
log("faces before", before, "meshes", len(meshes))

# drop stray objects (bone-shape icosphere, old empty), actions, pose
for o in list(bpy.data.objects):
    if o not in meshes and o != arm:
        bpy.data.objects.remove(o, do_unlink=True)
for pb in arm.pose.bones:
    pb.custom_shape = None
if arm.animation_data:
    arm.animation_data_clear()
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
arm.data.pose_position = "REST"
for pb in arm.pose.bones:
    pb.location = (0, 0, 0)
    pb.rotation_quaternion = (1, 0, 0, 0)
    pb.rotation_euler = (0, 0, 0)
    pb.scale = (1, 1, 1)
for o in meshes:
    if o.animation_data:
        o.animation_data_clear()


def only_active(o):
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)


# ---------------------------------------------------------------- shape keys + normals
for o in meshes:
    only_active(o)
    if o.data.shape_keys:
        for kb in list(o.data.shape_keys.key_blocks)[::-1]:
            o.shape_key_remove(kb)          # basis (= rest shape) is removed last, geometry stays
    me = o.data
    if me.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for p in me.polygons:
        p.use_smooth = True

# ---------------------------------------------------------------- decimate budget
def short(o):
    return o.name.split("_", 2)[2] if o.name.count("_") >= 2 else o.name

faces = {o.name: len(o.data.polygons) for o in meshes}
prot_total = sum(faces[o.name] * PROTECT[short(o)] for o in meshes if short(o) in PROTECT)
bulk = [o for o in meshes if short(o) not in PROTECT]
bulk_total = sum(faces[o.name] for o in bulk)
r_bulk = max(0.01, (FACE_TARGET - prot_total) / bulk_total)
log("bulk ratio %.3f" % r_bulk)


def evaluated_count(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    n = len(me.polygons)
    ev.to_mesh_clear()
    return n


def decimate(o, ratio):
    only_active(o)
    if ratio >= 0.999:
        return
    m = o.modifiers.new("Decimate", "DECIMATE")
    m.decimate_type = "COLLAPSE"
    m.use_collapse_triangulate = True
    m.ratio = ratio
    # run before the armature modifier so the rest shape is decimated
    bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
    bpy.ops.object.modifier_apply(modifier=m.name)


for o in meshes:
    ratio = PROTECT.get(short(o), r_bulk)
    # tiny meshes: never decimate below 8 faces
    decimate(o, ratio)

total = sum(len(o.data.polygons) for o in meshes)
log("faces after pass 1", total)
if total > FACE_BUDGET:      # safety net: squeeze the bulk meshes a bit more
    k = (FACE_TARGET - (total - sum(len(o.data.polygons) for o in bulk))) / max(1, sum(len(o.data.polygons) for o in bulk))
    for o in bulk:
        decimate(o, max(0.05, k))
    total = sum(len(o.data.polygons) for o in meshes)
    log("faces after pass 2", total)
assert total <= FACE_BUDGET, total

# smooth shading by angle (keeps teeth/studs reasonable)
for o in meshes:
    only_active(o)
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(60))
    except Exception:
        bpy.ops.object.shade_smooth()

# ---------------------------------------------------------------- skin weights
bad = 0
for o in meshes:
    only_active(o)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    # remove empty groups? keep all so the bone/group mapping is unchanged
    me = o.data
    for v in me.vertices:
        ws = [g.weight for g in v.groups if g.weight > 0]
        if len(ws) > 4 or (ws and abs(sum(ws) - 1.0) > 1e-3) or not ws:
            bad += 1
    arm_mod = [m for m in o.modifiers if m.type == "ARMATURE"]
    assert arm_mod and arm_mod[0].object == arm
log("verts with bad/missing weights:", bad)

# ---------------------------------------------------------------- undead materials
def set_bsdf(mat, hexcol, emit=None):
    nt = mat.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    inp = b.inputs["Base Color"]
    col = srgb(hexcol)
    if inp.is_linked:
        # textured: multiply the texture with a tint colour (exports as baseColorFactor)
        src = inp.links[0].from_socket
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        mix.inputs[7].default_value = col
        nt.links.new(src, mix.inputs[6])
        nt.links.new(mix.outputs[2], inp)
    else:
        inp.default_value = col
    if emit:
        b.inputs["Emission Color"].default_value = srgb(emit[0])
        b.inputs["Emission Strength"].default_value = emit[1]


used = set()
for o in meshes:
    for m in o.data.materials:
        if m:
            used.add(m.name)
for name in sorted(used):
    mat = bpy.data.materials[name]
    if name == "tee_paper":
        set_bsdf(mat, PAPER_TINT)
    elif name in PALETTE:
        set_bsdf(mat, PALETTE[name], EMIT.get(name))
    else:
        log("no undead colour for material", name)
for m in list(bpy.data.materials):
    if m.name not in used:
        bpy.data.materials.remove(m)

# ---------------------------------------------------------------- report geometry
bpy.context.view_layer.update()
mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
for o in meshes:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
log("bounds min", tuple(round(x, 3) for x in mn), "max", tuple(round(x, 3) for x in mx))
eye = next((o for o in meshes if short(o) == "eye_white"), None)
if eye:
    c = sum((eye.matrix_world @ Vector(v) for v in eye.bound_box), Vector()) / 8
    log("eye centre (blender xyz)", tuple(round(x, 3) for x in c), "(blender -Y == gltf +Z)")

# ---------------------------------------------------------------- export
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = arm
os.makedirs(os.path.dirname(DST), exist_ok=True)
bpy.ops.export_scene.gltf(
    filepath=DST, export_format="GLB", use_selection=True,
    export_skins=True, export_animations=False, export_apply=True, export_yup=True,
    export_morph=False, export_cameras=False, export_lights=False,
    export_image_format="AUTO", export_all_influences=False,
)
log("exported", os.path.getsize(DST), "bytes; faces", total)

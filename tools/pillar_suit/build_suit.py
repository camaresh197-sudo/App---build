"""Build STEEL SUIT (hero robot suit) for the Pillar level.

Run (from anywhere):
  & 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' -b --factory-startup -P tools/pillar_suit/build_suit.py

Authoring space ("design / Godot space"): +X = character's LEFT, +Y = up,
-Z = front.  Blender authoring coords are (x, -z, y) -> Blender +Y is Godot -Z
(front).  glTF export (+Y up) maps Blender (x, y, z) back to Godot (x, z, -y),
so every exported node/mesh is already in Godot coordinates.

All node transforms are pure translations (rest pose is baked into the meshes,
all node rotations are identity).  Every mesh origin is its joint pivot.
L = character's own left (+X), R = character's own right (-X).
"""
import bpy
import bmesh
import json
import math
import os
import struct
from mathutils import Vector, Matrix

# ----------------------------------------------------------------------------
# paths
# ----------------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_GLB = os.path.join(ROOT, "godot", "hula", "art", "robot_suit.glb")
STATS_JSON = os.path.join(HERE, "build_stats.json")

# ----------------------------------------------------------------------------
# materials (9)
# ----------------------------------------------------------------------------
def srgb_to_linear(c):
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h):
    h = h.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


MAT_DEFS = [
    # name, base hex, metallic, roughness, emission hex, emission strength
    # Palette carried from the hero (hero3d.gd): red charro jacket #a3121c,
    # cream felt sombrero #efe3c3, white shirt #f4efe6, gold trim #e7b84a,
    # leather belt/trim #8a5a2b, black hair/boots #120c09, silver #d8dde6,
    # green hula hoop #1e8449 / #58d68d, hat band #b3121f (in Suit_Red).
    ("Suit_Red",       "#A3121C", 0.20, 0.42, None, 0.0),
    ("Suit_Felt",      "#EFE3C3", 0.02, 0.76, None, 0.0),
    ("Suit_Gold",      "#E7B84A", 0.80, 0.28, None, 0.0),
    ("Suit_Leather",   "#8A5A2B", 0.10, 0.55, None, 0.0),
    ("Suit_Skin",      "#A9714B", 0.06, 0.52, None, 0.0),
    ("Suit_Dark",      "#120C09", 0.25, 0.46, None, 0.0),
    ("Suit_Steel",     "#D8DDE6", 0.85, 0.30, None, 0.0),
    ("Suit_HoopDark",  "#1E8449", 0.15, 0.42, None, 0.0),
    ("Suit_HoopLight", "#58D68D", 0.15, 0.42, None, 0.0),
    ("Suit_Visor",     "#58DDF4", 0.00, 0.12, "#1FD6FF", 2.2),
    ("Suit_Core",      "#FFB43A", 0.00, 0.20, "#FF8A12", 1.6),
    ("Suit_Thruster",  "#FF5C0A", 0.00, 0.25, "#FF3600", 1.6),
]
MAT_NAMES = [m[0] for m in MAT_DEFS]
MAT_INDEX = {n: i for i, n in enumerate(MAT_NAMES)}


def make_materials():
    mats = []
    for name, base, metallic, rough, em, strength in MAT_DEFS:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        rgb = hex_lin(base)
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = rough
        if em:
            ergb = hex_lin(em)
            bsdf.inputs["Emission Color"].default_value = (*ergb, 1.0)
            bsdf.inputs["Emission Strength"].default_value = strength
            mat.diffuse_color = (*[min(1.0, c * 1.15 + 0.05) for c in rgb], 1.0)
        else:
            bsdf.inputs["Emission Strength"].default_value = 0.0
            mat.diffuse_color = (*rgb, 1.0)
        mat.metallic = metallic
        mat.roughness = rough
        mats.append(mat)
    return mats


# ----------------------------------------------------------------------------
# design-space mesh builder (all coords: X left, Y up, Z back)
# ----------------------------------------------------------------------------
class MB:
    """Accumulates convex closed primitives in one node's local design space."""

    def __init__(self):
        self.verts = []
        self.faces = []
        self.mats = []

    def add_raw(self, verts, faces, mat, recalc=True):
        verts = [tuple(float(c) for c in v) for v in verts]
        if recalc:
            bm = bmesh.new()
            bvs = [bm.verts.new(v) for v in verts]
            bm.verts.ensure_lookup_table()
            made = []
            for f in faces:
                try:
                    made.append(bm.faces.new([bvs[i] for i in f]))
                except ValueError:
                    pass
            bm.faces.ensure_lookup_table()
            bm.normal_update()
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            bm.verts.index_update()
            verts = [tuple(v.co) for v in bm.verts]
            faces = [tuple(v.index for v in f.verts) for f in bm.faces]
            bm.free()
        base = len(self.verts)
        mi = MAT_INDEX[mat]
        self.verts.extend(verts)
        for f in faces:
            self.faces.append(tuple(base + i for i in f))
            self.mats.append(mi)

    def add_bm(self, bm, mat):
        bm.verts.index_update()
        bm.faces.index_update()
        bm.normal_update()
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.verts.index_update()
        verts = [tuple(v.co) for v in bm.verts]
        faces = [tuple(v.index for v in f.verts) for f in bm.faces]
        bm.free()
        self.add_raw(verts, faces, mat, recalc=False)

    def absorb(self, other):
        base = len(self.verts)
        self.verts.extend(other.verts)
        for f, m in zip(other.faces, other.mats):
            self.faces.append(tuple(base + i for i in f))
            self.mats.append(m)

    def mirrored_x(self):
        out = MB()
        out.verts = [(-x, y, z) for (x, y, z) in self.verts]
        out.faces = [tuple(reversed(f)) for f in self.faces]
        out.mats = list(self.mats)
        return out

    def add_mirror_pair(self, sub):
        self.absorb(sub)
        self.absorb(sub.mirrored_x())

    def rotate(self, R):
        self.verts = [tuple(R @ Vector(v)) for v in self.verts]

    def transform(self, R, T):
        t = Vector(T)
        self.verts = [tuple(R @ Vector(v) + t) for v in self.verts]

    def bbox(self):
        xs = [v[0] for v in self.verts]
        ys = [v[1] for v in self.verts]
        zs = [v[2] for v in self.verts]
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, axis)


def add_box(mb, center, size, bevel, mat, R=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=list(bm.verts))
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=float(bevel), segments=1,
            affect="EDGES", clamp_overlap=True, profile=0.5,
        )
    M = Matrix.Translation(Vector(center))
    if R is not None:
        M = M @ R.to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=list(bm.verts))
    mb.add_bm(bm, mat)


def add_cyl(mb, p1, p2, r1, r2, segments, mat):
    p1 = Vector(p1)
    p2 = Vector(p2)
    axis = p2 - p1
    L = axis.length
    q = Vector((0, 0, 1)).rotation_difference(axis.normalized())
    M = Matrix.Translation((p1 + p2) * 0.5) @ q.to_matrix().to_4x4()
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=int(segments),
        radius1=float(r1), radius2=float(r2), depth=float(L), matrix=M,
    )
    mb.add_bm(bm, mat)


def add_cyl_axis(mb, center, axis, depth, r1, r2, segments, mat):
    c = Vector(center)
    a = Vector(axis).normalized()
    add_cyl(mb, c - a * depth * 0.5, c + a * depth * 0.5, r1, r2, segments, mat)


def add_ico(mb, center, radius, subdiv, mat, scale=(1, 1, 1), R=None):
    S = Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    M = Matrix.Translation(Vector(center))
    if R is not None:
        M = M @ R.to_4x4()
    M = M @ S
    bm = bmesh.new()
    bmesh.ops.create_icosphere(
        bm, subdivisions=int(subdiv), radius=float(radius), matrix=M,
    )
    mb.add_bm(bm, mat)


def add_loft(mb, rings, mat, cap_start=True, cap_end=True):
    n = len(rings)
    m = len(rings[0])
    verts = []
    for ring in rings:
        assert len(ring) == m
        verts.extend(ring)
    faces = []
    for k in range(n - 1):
        a = k * m
        b = (k + 1) * m
        for i in range(m):
            j = (i + 1) % m
            faces.append((a + i, a + j, b + j, b + i))
    if cap_start:
        faces.append(tuple(range(m)))
    if cap_end:
        faces.append(tuple((n - 1) * m + i for i in range(m)))
    mb.add_raw(verts, faces, mat)


def oct_ring_y(y, hx, hz, c, x=0.0, z=0.0):
    """Chamfered rectangle (octagon) in the XZ plane at height y."""
    return [
        (x + hx - c, y, z - hz),
        (x + hx, y, z - hz + c),
        (x + hx, y, z + hz - c),
        (x + hx - c, y, z + hz),
        (x - hx + c, y, z + hz),
        (x - hx, y, z + hz - c),
        (x - hx, y, z - hz + c),
        (x - hx + c, y, z - hz),
    ]


def oct_ring_xy(z, cx, cy, hx, hy, c):
    """Chamfered rectangle (octagon) in the XY plane at depth z."""
    return [
        (cx + hx - c, cy - hy, z),
        (cx + hx, cy - hy + c, z),
        (cx + hx, cy + hy - c, z),
        (cx + hx - c, cy + hy, z),
        (cx - hx + c, cy + hy, z),
        (cx - hx, cy + hy - c, z),
        (cx - hx, cy - hy + c, z),
        (cx - hx + c, cy - hy, z),
    ]


def loft_y(specs, mat, mb):
    """specs: (y, hx, hz, c[, zc[, xc]])"""
    rings = []
    for s in specs:
        y, hx, hz, c = s[0], s[1], s[2], s[3]
        zc = s[4] if len(s) > 4 else 0.0
        xc = s[5] if len(s) > 5 else 0.0
        rings.append(oct_ring_y(y, hx, hz, c, xc, zc))
    add_loft(mb, rings, mat)


def loft_z(specs, mat, mb):
    """specs: (z, cy, hx, hy, c[, cx])"""
    rings = []
    for s in specs:
        z, cy, hx, hy, c = s[0], s[1], s[2], s[3], s[4]
        cx = s[5] if len(s) > 5 else 0.0
        rings.append(oct_ring_xy(z, cx, cy, hx, hy, c))
    add_loft(mb, rings, mat)


def add_lathe(mb, profile, segments, mat, center=(0.0, 0.0, 0.0),
              sx=1.0, sz=1.0, closed=False, cap_bottom=True, cap_top=True,
              phase=0.0):
    """Lathe a (radius, y) profile around the Y axis.  closed=True joins the
    last profile point back to the first (no caps) for rings/brims."""
    cx, cy, cz = center
    rings = []
    for (r, y) in profile:
        ring = []
        for k in range(int(segments)):
            a = 2.0 * math.pi * k / int(segments) + phase
            ring.append((cx + r * sx * math.cos(a), cy + y,
                         cz + r * sz * math.sin(a)))
        rings.append(ring)
    if closed:
        n = len(rings)
        m = int(segments)
        verts = [p for ring in rings for p in ring]
        faces = []
        for k in range(n):
            a = k * m
            b = ((k + 1) % n) * m
            for i in range(m):
                j = (i + 1) % m
                faces.append((a + i, a + j, b + j, b + i))
        mb.add_raw(verts, faces, mat)
    else:
        add_loft(mb, rings, mat, cap_start=cap_bottom, cap_end=cap_top)


def add_torus(mb, center, R, r, maj, min_, mat, sx=1.0, sz=1.0,
              mat_alt=None, Rx=0.0, Ry=0.0, Rz=0.0):
    """Torus in the XZ plane (axis Y), optionally tilted and with alternating
    sector materials (used for the hula hoop stripes)."""
    maj = int(maj)
    min_ = int(min_)
    Rm = rot("Z", Rz) @ rot("Y", Ry) @ rot("X", Rx)
    c = Vector(center)
    rings = []
    for i in range(maj):
        a = 2.0 * math.pi * i / maj
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(min_):
            b = 2.0 * math.pi * j / min_
            rr = R + r * math.cos(b)
            p = Vector((rr * ca * sx, r * math.sin(b), rr * sa * sz))
            ring.append(tuple(c + Rm @ p))
        rings.append(ring)
    if mat_alt is None:
        verts = [p for ring in rings for p in ring]
        faces = []
        for i in range(maj):
            a = i * min_
            b = ((i + 1) % maj) * min_
            for j in range(min_):
                k = (j + 1) % min_
                faces.append((a + j, a + k, b + k, b + j))
        mb.add_raw(verts, faces, mat)
    else:
        for i in range(maj):
            r0 = rings[i]
            r1 = rings[(i + 1) % maj]
            verts = r0 + r1
            faces = []
            for j in range(min_):
                k = (j + 1) % min_
                faces.append((j, k, min_ + k, min_ + j))
            mb.add_raw(verts, faces, mat_alt if (i % 2) else mat)


def add_prism(mb, pts_xy, z0, z1, bevel, mat):
    """Extruded polygon in XY between z0 and z1, all edges chamfered."""
    bm = bmesh.new()
    v0 = [bm.verts.new((x, y, z0)) for (x, y) in pts_xy]
    v1 = [bm.verts.new((x, y, z1)) for (x, y) in pts_xy]
    n = len(pts_xy)
    bm.faces.new(list(reversed(v0)))
    bm.faces.new(v1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=float(bevel),
                        segments=1, affect="EDGES", clamp_overlap=True,
                        profile=0.5)
    mb.add_bm(bm, mat)


def add_bar(mb, p1, p2, width, depth, bevel, mat, R_post=None):
    """Chamfered bar whose long (local X) axis runs p1 -> p2 in the XY plane."""
    a = Vector(p1)
    b = Vector(p2)
    d = b - a
    L = d.length
    ang = math.degrees(math.atan2(d.y, d.x))
    Rm = rot("Z", ang)
    if R_post is not None:
        Rm = R_post @ Rm
    add_box(mb, tuple((a + b) * 0.5), (L, width, depth), bevel, mat, Rm)


def front_z(y_local):
    """Approximate front Z of the chest at torso-local height y (for trim)."""
    pts = [(0.15, -.217), (0.20, -.253), (0.27, -.280), (0.35, -.291),
           (0.43, -.276), (0.48, -.262), (0.52, -.232)]
    if y_local <= pts[0][0]:
        return pts[0][1]
    for (y0, z0), (y1, z1) in zip(pts, pts[1:]):
        if y_local <= y1:
            t = (y_local - y0) / (y1 - y0)
            return z0 + (z1 - z0) * t
    return pts[-1][1]


# ----------------------------------------------------------------------------
# pivots (world rest positions in Godot coords)
# ----------------------------------------------------------------------------
ARM_ANGLE_DEG = 20.0
ARM_ANGLE = math.radians(ARM_ANGLE_DEG)
L_UPPER = 0.36
L_FORE = 0.30

SH = Vector((0.63, 1.80, 0.0))
RZ_ARM = rot("Z", ARM_ANGLE_DEG)
ELBOW_L = SH + RZ_ARM @ Vector((0.0, -L_UPPER, 0.0))
WRIST_L = ELBOW_L + RZ_ARM @ Vector((0.0, -L_FORE, 0.0))

PIV = {
    "pelvis": Vector((0.0, 1.25, 0.0)),
    "torso": Vector((0.0, 1.45, 0.0)),
    "chest_core": Vector((0.0, 1.70, -.33)),
    "beads": Vector((0.0, 1.90, 0.0)),
    "backpack": Vector((0.0, 1.83, .285)),
    "thruster_L": Vector((0.30, 1.76, .555)),
    "thruster_R": Vector((-.30, 1.76, .555)),
    "neck": Vector((0.0, 1.985, 0.0)),
    "head": Vector((0.0, 2.065, 0.0)),
    "visor": Vector((0.0, 2.295, -.215)),
    "crest_V": Vector((0.0, 2.445, -.155)),
    "ear_L": Vector((0.232, 2.295, .015)),
    "ear_R": Vector((-.232, 2.295, .015)),
    "shoulder_L": SH.copy(),
    "shoulder_R": Vector((-SH.x, SH.y, SH.z)),
    "upperarm_L": SH.copy(),
    "upperarm_R": Vector((-SH.x, SH.y, SH.z)),
    "forearm_L": ELBOW_L.copy(),
    "forearm_R": Vector((-ELBOW_L.x, ELBOW_L.y, ELBOW_L.z)),
    "fist_L": WRIST_L.copy(),
    "fist_R": Vector((-WRIST_L.x, WRIST_L.y, WRIST_L.z)),
    "thigh_L": Vector((0.28, 1.20, 0.0)),
    "thigh_R": Vector((-.28, 1.20, 0.0)),
    "shin_L": Vector((0.28, 0.65, 0.0)),
    "shin_R": Vector((-.28, 0.65, 0.0)),
    "foot_L": Vector((0.28, 0.20, 0.0)),
    "foot_R": Vector((-.28, 0.20, 0.0)),
    "thruster_foot_L": Vector((0.28, 0.045, -.08)),
    "thruster_foot_R": Vector((-.28, 0.045, -.08)),
}


# ----------------------------------------------------------------------------
# part builders (local coords = design/world-aligned coords minus pivot)
# ----------------------------------------------------------------------------
def build_pelvis():
    # pivot world (0, 1.25, 0)
    mb = MB()
    # red charro trousers hip block
    loft_y([
        (-0.125, .250, .180, .060),
        (-0.075, .335, .222, .075),
        (0.060, .350, .230, .080),
        (0.150, .340, .225, .076),
    ], "Suit_Red", mb)
    # brown leather belt with gold piping
    loft_y([
        (0.110, .340, .228, .075),
        (0.128, .354, .239, .078),
        (0.232, .354, .239, .078),
        (0.262, .338, .228, .073),
    ], "Suit_Leather", mb)
    for yy, hx, hz, c in ((0.108, .342, .230, .075), (0.238, .344, .232, .076)):
        loft_y([(yy, hx, hz, c),
                (yy + 0.010, hx + 0.008, hz + 0.008, c + 0.003),
                (yy + 0.022, hx + 0.008, hz + 0.008, c + 0.003),
                (yy + 0.032, hx, hz, c)], "Suit_Gold", mb)
    # big silver buckle with gold centre
    add_box(mb, (0, 0.188, -.252), (.150, .128, .052), .026, "Suit_Steel")
    add_box(mb, (0, 0.188, -.282), (.090, .076, .036), .017, "Suit_Gold")
    # red front shield + pointed diamond + gold stud
    add_box(mb, (0, -0.005, -.238), (.250, .250, .072), .052, "Suit_Red")
    add_box(mb, (0, -.070, -.234), (.130, .130, .066), .036, "Suit_Red", rot("Z", 45))
    add_box(mb, (0, .008, -.280), (.075, .075, .036), .020, "Suit_Gold", rot("Z", 45))
    # red rear plate, gold bar
    add_box(mb, (0, -0.005, .236), (.240, .220, .060), .045, "Suit_Red")
    add_box(mb, (0, .050, .268), (.140, .042, .026), .011, "Suit_Gold")
    # gold hip conchos with steel centres (mirror pair)
    side = MB()
    add_cyl(side, (0.330, 0.005, 0.0), (0.390, 0.005, 0.0), .080, .080, 10, "Suit_Gold")
    add_cyl(side, (0.386, 0.005, 0.0), (0.404, 0.005, 0.0), .042, .036, 10, "Suit_Steel")
    mb.add_mirror_pair(side)
    return mb


def build_torso():
    # pivot world (0, 1.45, 0)
    mb = MB()
    # red charro jacket: abdomen + chest
    loft_y([
        (0.000, .270, .195, .058),
        (0.050, .295, .210, .064),
        (0.115, .316, .225, .070),
        (0.165, .318, .227, .070),
    ], "Suit_Red", mb)
    loft_y([
        (0.150, .305, .215, .066, -.002),
        (0.200, .365, .248, .080, -.005),
        (0.350, .428, .282, .095, -.009),
        (0.450, .420, .268, .090, -.004),
        (0.515, .342, .228, .075, .000),
        (0.550, .238, .176, .056, .004),
    ], "Suit_Red", mb)
    # gold hem piping above the belt
    loft_y([
        (0.070, .322, .232, .072),
        (0.082, .339, .244, .077),
        (0.108, .339, .244, .077),
        (0.120, .320, .230, .071),
    ], "Suit_Gold", mb)
    # gold collar
    add_cyl(mb, (0, 0.532, 0.004), (0, 0.592, 0.004), .170, .150, 12, "Suit_Gold")
    # white shirt bib + gold lapels + silver buttons (plate space -> tilted onto chest)
    plate = MB()
    add_prism(plate, [(-.170, .100), (.170, .100), (.072, -.105), (-.072, -.105)],
              -.034, .034, .022, "Suit_Felt")
    lap = MB()
    add_bar(lap, (.172, .098, -.048), (.064, -.100, -.048), .046, .056, .016, "Suit_Gold")
    plate.add_mirror_pair(lap)
    for yy in (.068, .016, -.036):
        add_cyl(plate, (0, yy, -.044), (0, yy, -.074), .022, .020, 8, "Suit_Steel")
    plate.transform(rot("X", 26), (0.0, 0.452, -0.250))
    mb.absorb(plate)
    # gold vine / scroll embroidery on both red chest panels (mirror pair)
    vine_pts = [
        (.252, .205, -.262), (.290, .245, -.280), (.272, .290, -.288),
        (.305, .335, -.291), (.280, .382, -.286), (.302, .425, -.274),
        (.270, .462, -.255),
    ]
    vine = MB()
    for a, b in zip(vine_pts, vine_pts[1:]):
        add_cyl(vine, a, b, .021, .021, 6, "Suit_Gold")
    add_cyl(vine, (.272, .290, -.288), (.225, .270, -.283), .017, .015, 6, "Suit_Gold")
    add_cyl(vine, (.305, .335, -.291), (.338, .360, -.282), .017, .015, 6, "Suit_Gold")
    add_cyl(vine, (.280, .382, -.286), (.242, .402, -.278), .016, .014, 6, "Suit_Gold")
    mb.add_mirror_pair(vine)
    # green striped hula hoop circling the waist (front dipped 5 deg)
    add_torus(mb, (0, 0.172, 0.0), .480, .046, 24, 5, "Suit_HoopDark",
              sx=1.0, sz=.97, mat_alt="Suit_HoopLight", Rx=-5.0)
    return mb


def build_chest_core():
    # gold charro brooch / sun concho with amber glowing heart; pivot world (0, 1.70, -0.33)
    mb = MB()
    add_cyl_axis(mb, (0, 0, -0.008), (0, 0, 1), .076, .144, .144, 14, "Suit_Gold")
    add_cyl_axis(mb, (0, 0, -0.046), (0, 0, 1), .022, .109, .109, 14, "Suit_Dark")
    add_cyl(mb, (0, 0, -0.052), (0, 0, -0.082), .084, .056, 12, "Suit_Core")
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        x, y = .121 * math.cos(a), .121 * math.sin(a)
        add_cyl(mb, (x, y, -0.038), (x, y, -0.062), .016, .016, 6, "Suit_Gold")
    return mb


def catmull_closed(points, t):
    """Uniform closed Catmull-Rom for points [(x,y,z)], t in [0, len)."""
    n = len(points)
    i = int(math.floor(t)) % n
    u = t - math.floor(t)
    p0 = Vector(points[(i - 1) % n])
    p1 = Vector(points[i % n])
    p2 = Vector(points[(i + 1) % n])
    p3 = Vector(points[(i + 2) % n])
    u2 = u * u
    u3 = u2 * u
    return 0.5 * ((2 * p1) + (-p0 + p2) * u +
                  (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 +
                  (-p0 + 3 * p1 - 3 * p2 + p3) * u3)


def build_beads():
    # white + gold necklace beads draped over shoulders/chest; pivot world (0, 1.90, 0)
    mb = MB()
    ctrl = [
        (0.000, -0.055, -0.370),   # front centre
        (0.240, -0.037, -0.335),
        (0.365, 0.030, -0.285),
        (0.365, 0.112, -0.060),
        (0.330, 0.118, 0.125),     # over shoulder top
        (0.245, 0.098, 0.230),
        (0.000, 0.086, 0.275),     # back centre
        (-0.245, 0.098, 0.230),
        (-0.330, 0.118, 0.125),
        (-0.365, 0.112, -0.060),
        (-0.365, 0.030, -0.285),
        (-0.240, -0.037, -0.335),
    ]
    dense = []
    steps_per_seg = 40
    total = len(ctrl)
    for k in range(total * steps_per_seg):
        dense.append(catmull_closed(ctrl, k / steps_per_seg))
    lengths = [0.0]
    for a, b in zip(dense, dense[1:] + dense[:1]):
        lengths.append(lengths[-1] + (b - a).length)
    L = lengths[-1]
    count = 24
    beads = []
    for k in range(count):
        target = k * L / count
        j = 0
        while j < len(lengths) - 1 and lengths[j + 1] < target:
            j += 1
        span = lengths[j + 1] - lengths[j]
        u = (target - lengths[j]) / span if span > 1e-9 else 0.0
        beads.append(dense[j].lerp(dense[(j + 1) % len(dense)], u))
    for k, p in enumerate(beads):
        if k == 0:
            r, mat = 0.058, "Suit_Felt"
        elif k % 3 == 0:
            r, mat = 0.048, "Suit_Gold"
        else:
            r, mat = (0.052 if k % 2 == 0 else 0.044), "Suit_Felt"
        add_ico(mb, tuple(p), r, 1, mat, scale=(1.0, 0.94, 1.0))
    return mb


def build_backpack():
    # brown leather vaquero saddle-pack + rolled serape; pivot world (0, 1.83, 0.285)
    mb = MB()
    add_box(mb, (0, -0.070, 0.150), (.540, .400, .270), .060, "Suit_Leather")
    # dark side pockets with gold clasps + thruster sockets (mirror pair)
    side = MB()
    add_box(side, (.272, -0.085, .150), (.032, .190, .160), .016, "Suit_Dark")
    add_cyl(side, (.215, -0.070, .268), (.345, -0.070, .268), .083, .083, 8, "Suit_Steel")
    mb.add_mirror_pair(side)
    # rolled serape blanket on top: cream roll with red bands + gold piping
    add_cyl(mb, (-.255, .135, .150), (.255, .135, .150), .076, .076, 10, "Suit_Felt")
    for x in (-.155, .155):
        add_cyl(mb, (x - .032, .135, .150), (x + .032, .135, .150), .081, .081, 8, "Suit_Red")
    for x in (-.112, .112, -.198, .198):
        add_cyl(mb, (x - .011, .135, .150), (x + .011, .135, .150), .083, .083, 8, "Suit_Gold")
    # red rear panel with gold grille bars
    add_box(mb, (0, -0.055, .288), (.300, .210, .050), .030, "Suit_Red")
    for y in (-.108, -.053, .002):
        add_box(mb, (0, y, .316), (.205, .028, .032), .011, "Suit_Gold")
    # lower steel exhaust pipes (mirror pair)
    pipe = MB()
    add_cyl(pipe, (.115, -.305, .205), (.115, -.235, .205), .052, .052, 8, "Suit_Steel")
    add_cyl(pipe, (.115, -.322, .205), (.115, -.298, .205), .064, .064, 8, "Suit_Dark")
    mb.add_mirror_pair(pipe)
    return mb


def build_thruster_L():
    # pivot world (0.30, 1.76, 0.555); nozzle points down, back and outward
    mb = MB()
    d = Vector((0.10, -0.92, 0.40)).normalized()

    def P(s):
        return tuple(d * s)

    add_cyl(mb, P(-0.020), P(0.040), .078, .078, 10, "Suit_Steel")
    add_cyl(mb, P(0.025), P(0.150), .094, .100, 12, "Suit_Red")
    add_cyl(mb, P(0.132), P(0.188), .108, .108, 12, "Suit_Gold")
    add_cyl(mb, P(0.175), P(0.245), .100, .108, 12, "Suit_Red")
    add_cyl(mb, P(0.238), P(0.318), .104, .144, 12, "Suit_Steel")
    add_cyl(mb, P(0.314), P(0.332), .118, .118, 12, "Suit_Dark")
    add_cyl(mb, P(0.328), P(0.350), .098, .098, 12, "Suit_Thruster")
    return mb


def build_neck():
    # pivot world (0, 1.985, 0)
    mb = MB()
    add_cyl(mb, (0, -0.030, 0), (0, 0.100, 0), .108, .102, 10, "Suit_Dark")
    add_cyl(mb, (0, 0.044, 0), (0, 0.066, 0), .124, .124, 10, "Suit_Steel")
    return mb


def build_head():
    # pivot world (0, 2.065, 0); local y = world y - 2.065
    mb = MB()
    # 1) black hair / back-of-head shell
    add_lathe(mb, [
        (.085, .010), (.180, .050), (.216, .130), (.228, .235),
        (.222, .330), (.185, .400), (.100, .435), (.020, .445),
    ], 16, "Suit_Dark", center=(0, 0.0, .012), sx=1.0, sz=.93,
        cap_bottom=True, cap_top=True)
    # 2) bronze-tan faceplate mask (Suit_Leather = hero skin/bronze tone)
    loft_y([
        (0.015, .072, .080, .028, -.080),
        (0.055, .142, .118, .044, -.092),
        (0.125, .172, .134, .050, -.094),
        (0.215, .176, .138, .052, -.091),
        (0.310, .158, .128, .046, -.084),
        (0.365, .112, .098, .034, -.072),
    ], "Suit_Skin", mb)
    # dark eye sockets (mirror pair)
    sock = MB()
    add_box(sock, (0.096, 0.232, -.198), (.170, .148, .072), .055, "Suit_Dark", rot("Y", -10))
    mb.add_mirror_pair(sock)
    # bold black eyebrows, inner ends lower (determined friendly hero), visible under the raised brim
    brow = MB()
    add_box(brow, (0.108, 0.338, -.248), (.150, .038, .060), .017, "Suit_Dark",
            rot("Y", -10) @ rot("Z", 12))
    mb.add_mirror_pair(brow)
    # forehead hair fringe / bangs under the hat brim
    add_box(mb, (-0.125, 0.360, -.195), (.112, .075, .066), .028, "Suit_Dark", rot("Z", 14))
    add_box(mb, (0.0, 0.365, -.212), (.100, .068, .068), .026, "Suit_Dark", rot("Z", -5))
    add_box(mb, (0.125, 0.360, -.195), (.112, .075, .066), .028, "Suit_Dark", rot("Z", -14))
    # temple hair + slim front sideburns framing the face, set back from the cheeks (mirror pair)
    tmp = MB()
    add_box(tmp, (0.180, 0.365, -.100), (.075, .135, .140), .034, "Suit_Dark", rot("Z", -8))
    add_box(tmp, (0.204, 0.278, -.120), (.050, .135, .075), .024, "Suit_Dark", rot("Z", -4))
    mb.add_mirror_pair(tmp)
    # long flat side locks falling from under the hat behind the ears (mirror pair)
    lock = MB()
    add_box(lock, (0.242, 0.310, 0.000), (.100, .195, .150), .038, "Suit_Dark", rot("Z", -6))
    add_box(lock, (0.266, 0.195, 0.000), (.090, .155, .140), .034, "Suit_Dark", rot("Z", -4))
    add_box(lock, (0.280, 0.090, 0.000), (.070, .145, .112), .028, "Suit_Dark", rot("Z", -2))
    mb.add_mirror_pair(lock)
    # 3) bronze nose bump
    add_ico(mb, (0, 0.192, -.238), .044, 2, "Suit_Skin", scale=(.82, 1.18, .95))
    # 4) bold charro mustache: black handlebar halves with gold curled tips
    must = MB()
    pts = [
        (0.020, 0.136, -.262), (0.086, 0.120, -.266),
        (0.152, 0.124, -.255), (0.208, 0.154, -.236),
        (0.242, 0.198, -.216),
    ]
    widths = [.066, .060, .052, .042]
    bevels = [.023, .021, .018, .015]
    for i in range(4):
        mat = "Suit_Gold" if i == 3 else "Suit_Dark"
        add_bar(must, pts[i], pts[i + 1], widths[i], .054 - i * .004, bevels[i], mat)
    mb.add_mirror_pair(must)
    add_ico(mb, (0, 0.137, -.273), .028, 1, "Suit_Gold", scale=(1.15, .9, .8))
    # 5) friendly robot smile under the mustache: dark mouth line + cream teeth
    add_box(mb, (0, 0.074, -.226), (.126, .048, .034), .016, "Suit_Dark")
    add_box(mb, (0, 0.075, -.239), (.098, .028, .030), .011, "Suit_Felt")
    add_box(mb, (0, 0.075, -.253), (.012, .028, .012), .004, "Suit_Dark")
    # 6) gold jaw-hinge rivets at the cheeks
    jaw = MB()
    add_cyl(jaw, (0.165, 0.070, -.095), (0.185, 0.070, -.095), .036, .036, 8, "Suit_Gold")
    mb.add_mirror_pair(jaw)
    return mb


def build_visor():
    # TWO BIG EXPRESSIVE HERO EYES (cyan-white glowing lenses, dark pupils, catchlights)
    # pivot world (0, 2.295, -0.215); front is -Z
    mb = MB()
    lens = MB()
    Rl = rot("Y", -10)
    c = Vector((0.096, 0.0, -0.030))
    add_ico(lens, tuple(c), 1.0, 2, "Suit_Visor", scale=(.066, .062, .026), R=Rl)
    add_ico(lens, tuple(c + Rl @ Vector((-.002, -.006, -.023))), 1.0, 2, "Suit_Dark",
            scale=(.030, .039, .018), R=Rl)
    add_ico(lens, tuple(c + Rl @ Vector((-.021, .019, -.036))), 1.0, 1, "Suit_Felt",
            scale=(.011, .013, .008), R=Rl)
    add_ico(lens, tuple(c + Rl @ Vector((.012, -.012, -.035))), 1.0, 1, "Suit_Felt",
            scale=(.006, .007, .006), R=Rl)
    mb.add_mirror_pair(lens)
    return mb


def build_crest_V():
    # THE SOMBRERO (crest_V keeps its name/pivot at the forehead: world (0, 2.445, -0.155)).
    # Hat axis sits at world (0, 2.460, -0.01), i.e. local (0, +0.015, +0.145) from the pivot.
    mb = MB()
    hat = MB()
    seg = 16
    sz = .90
    # upturned charro sombrero brim (closed lathe profile: rolled-up rim)
    brim = [
        (.225, -.025), (.390, -.058), (.560, -.050), (.655, -.016),
        (.700, .042), (.688, .090), (.642, .088), (.580, .042),
        (.390, .010), (.225, .000),
    ]
    add_lathe(hat, brim, seg, "Suit_Felt", sx=1.0, sz=sz, closed=True)
    # cream felt crown, narrower and taller like the hero's charro sombrero
    # (top at world y = 2.460 + 0.281 = 2.741 m)
    # (crown base sits 0.035 above the brim so the red hat band clears the rolled brim)
    crown = [
        (.245, .035), (.241, .075), (.228, .135), (.208, .190),
        (.175, .232), (.125, .258), (.060, .273), (.004, .281),
    ]
    add_lathe(hat, crown, seg, "Suit_Felt", sx=1.0, sz=sz, cap_bottom=True, cap_top=True)
    # red hat band
    band = [
        (.260, .056), (.257, .105), (.250, .142), (.222, .142), (.222, .056),
    ]
    add_lathe(hat, band, seg, "Suit_Red", sx=1.0, sz=sz, closed=True)
    # gold trim piping: band edges, rolled brim edge, inner brim line
    add_torus(hat, (0, .056, 0), .262, .015, seg, 4, "Suit_Gold", sz=sz)
    add_torus(hat, (0, .144, 0), .249, .014, seg, 4, "Suit_Gold", sz=sz)
    add_torus(hat, (0, .084, 0), .662, .019, seg, 4, "Suit_Gold", sz=sz)
    add_torus(hat, (0, .040, 0), .578, .012, seg, 4, "Suit_Gold", sz=sz)
    # gold diamond studs on the front of the red band
    for adeg in (-40.0, 0.0, 40.0):
        a = math.radians(adeg)
        x = math.sin(a) * .262
        z = -math.cos(a) * .262 * sz
        add_box(hat, (x, .100, z), (.048, .048, .034), .011, "Suit_Gold",
                rot("Y", -adeg) @ rot("Z", 45))
    hat.transform(Matrix.Identity(3), (0.0, 0.015, 0.145))
    mb.absorb(hat)
    return mb


def build_ear_L():
    # gold concho ear disc with steel centre + red stud; pivot world (0.232, 2.295, 0.015)
    mb = MB()
    add_cyl(mb, (-0.020, 0, 0), (0.066, 0, 0), .092, .092, 10, "Suit_Gold")
    add_cyl(mb, (0.062, 0, 0), (0.100, 0, 0), .056, .056, 8, "Suit_Steel")
    add_cyl(mb, (0.097, 0, 0), (0.116, 0, 0), .024, .024, 8, "Suit_Red")
    return mb


def build_shoulder_L():
    # big round sombrero-concho shoulder disc; pivot world (0.63, 1.80, 0)
    mb = MB()
    add_cyl(mb, (-0.200, 0, 0), (-0.060, 0, 0), .105, .105, 10, "Suit_Dark")
    add_cyl(mb, (-0.095, 0, 0), (0.160, 0, 0), .235, .235, 12, "Suit_Felt")
    # red circlet band with gold piping
    add_cyl(mb, (0.004, 0, 0), (0.070, 0, 0), .2425, .2425, 12, "Suit_Red")
    add_cyl(mb, (-0.006, 0, 0), (0.012, 0, 0), .2455, .2455, 12, "Suit_Gold")
    add_cyl(mb, (0.062, 0, 0), (0.080, 0, 0), .2455, .2455, 12, "Suit_Gold")
    add_cyl(mb, (0.085, 0, 0), (0.168, 0, 0), .244, .244, 12, "Suit_Felt")
    # outer face: red ring, gold hub, small amber jewel
    add_cyl(mb, (0.164, 0, 0), (0.198, 0, 0), .166, .166, 10, "Suit_Red")
    add_cyl(mb, (0.194, 0, 0), (0.228, 0, 0), .082, .082, 8, "Suit_Gold")
    add_cyl(mb, (0.224, 0, 0), (0.248, 0, 0), .040, .040, 8, "Suit_Core")
    # gold rivets on the felt rim
    for k in range(6):
        a = math.radians(60 * k + 30)
        y, z = 0.205 * math.sin(a), 0.205 * math.cos(a)
        add_cyl(mb, (0.162, y, z), (0.186, y, z), .022, .022, 6, "Suit_Gold")
    return mb


def build_upperarm_L():
    # local origin = shoulder joint, arm frame tilted 20 deg outward (+X)
    mb = MB()
    add_ico(mb, (0, -0.020, 0), .115, 2, "Suit_Dark")
    loft_y([
        (-0.065, .102, .108, .038),
        (-0.115, .118, .124, .043),
        (-0.280, .110, .116, .040),
        (-0.335, .094, .098, .034),
    ], "Suit_Red", mb)
    loft_y([
        (-0.330, .112, .116, .040),
        (-0.305, .123, .127, .044),
        (-0.275, .120, .124, .043),
        (-0.255, .108, .112, .039),
    ], "Suit_Gold", mb)
    # gold charro braid on the outer sleeve
    add_box(mb, (0.112, -0.190, 0.0), (.036, .150, .105), .014, "Suit_Gold")
    add_cyl(mb, (-0.105, -0.360, 0), (0.105, -0.360, 0), .098, .098, 10, "Suit_Dark")
    mb.rotate(RZ_ARM)
    return mb


def build_forearm_L():
    # local origin = elbow joint, arm frame tilted 20 deg outward (+X)
    mb = MB()
    add_cyl(mb, (-0.112, 0, 0), (0.112, 0, 0), .094, .094, 10, "Suit_Dark")
    loft_y([
        (-0.065, .128, .133, .044),
        (-0.048, .146, .150, .050),
        (-0.018, .146, .150, .050),
        (-0.004, .132, .137, .046),
    ], "Suit_Gold", mb)
    loft_y([
        (-0.070, .130, .136, .045),
        (-0.125, .160, .162, .052),
        (-0.235, .176, .172, .056),
        (-0.270, .162, .160, .050),
    ], "Suit_Red", mb)
    loft_y([
        (-0.332, .170, .166, .055),
        (-0.310, .190, .184, .062),
        (-0.262, .190, .184, .062),
        (-0.248, .170, .165, .055),
    ], "Suit_Felt", mb)
    # brown leather bracer plate with gold concho
    add_box(mb, (0.035, -0.175, -.168), (.150, .105, .036), .014, "Suit_Leather")
    add_box(mb, (0.035, -0.175, -.190), (.060, .060, .024), .012, "Suit_Gold", rot("Z", 45))
    mb.rotate(RZ_ARM)
    return mb


def build_fist_L():
    # local origin = wrist pivot, arm frame tilted 20 deg outward (+X)
    mb = MB()
    add_cyl(mb, (0, 0.020, 0), (0, -0.075, 0), .142, .142, 12, "Suit_Steel")
    add_ico(mb, (0, -0.198, 0), .265, 3, "Suit_Felt", scale=(0.95, 1.0, 0.95))
    for x in (-0.108, -0.036, 0.036, 0.108):
        add_box(mb, (x, -0.235, -.212), (.062, .230, .092), .024, "Suit_Felt")
    add_ico(mb, (-0.212, -0.155, -.105), .088, 2, "Suit_Felt", scale=(0.90, 1.25, 0.95))
    add_box(mb, (0.238, -0.198, 0.0), (.052, .190, .155), .020, "Suit_Leather")
    add_box(mb, (0.258, -0.198, 0.0), (.022, .070, .070), .010, "Suit_Gold", rot("X", 45))
    mb.rotate(RZ_ARM)
    return mb


def build_thigh_L():
    # local origin = hip joint world (0.28, 1.20, 0)
    mb = MB()
    add_cyl(mb, (-0.125, -0.005, 0), (0.125, -0.005, 0), .112, .112, 10, "Suit_Dark")
    loft_y([
        (-0.045, .120, .125, .040),
        (-0.095, .155, .155, .050),
        (-0.300, .155, .158, .050),
        (-0.430, .142, .146, .046),
        (-0.475, .118, .122, .040),
    ], "Suit_Red", mb)
    # brown leather thigh strap with steel buckle
    loft_y([
        (-0.122, .150, .152, .048),
        (-0.108, .163, .164, .052),
        (-0.072, .163, .164, .052),
        (-0.060, .150, .152, .048),
    ], "Suit_Leather", mb)
    add_box(mb, (0.162, -0.091, 0.0), (.030, .060, .075), .012, "Suit_Steel")
    # gold trouser stripe down the outside + gold diamond stud on the front
    add_box(mb, (0.156, -0.260, 0.020), (.034, .200, .070), .012, "Suit_Gold")
    add_box(mb, (0.0, -0.235, -.153), (.070, .070, .032), .014, "Suit_Gold", rot("Z", 45))
    # gold lower band above the knee
    loft_y([
        (-0.468, .138, .142, .046),
        (-0.455, .152, .155, .048),
        (-0.420, .158, .160, .050),
        (-0.405, .148, .150, .047),
    ], "Suit_Gold", mb)
    add_cyl(mb, (-0.100, -0.550, 0), (0.100, -0.550, 0), .098, .098, 10, "Suit_Dark")
    return mb


def build_shin_L():
    # local origin = knee joint world (0.28, 0.65, 0)
    mb = MB()
    add_cyl(mb, (-0.108, 0.0, 0), (0.108, 0.0, 0), .100, .100, 10, "Suit_Dark")
    loft_y([
        (-0.075, .132, .145, .045),
        (-0.130, .160, .165, .052),
        (-0.280, .168, .175, .055),
        (-0.375, .185, .190, .060),
        (-0.405, .160, .168, .050),
    ], "Suit_Red", mb)
    # brown leather knee pad + gold concho + steel pin
    add_cyl(mb, (0, -0.005, -.140), (0, -0.005, -.215), .112, .112, 10, "Suit_Leather")
    add_cyl(mb, (0, -0.005, -.210), (0, -0.005, -.240), .060, .050, 10, "Suit_Gold")
    add_cyl(mb, (0, -0.005, -.238), (0, -0.005, -.252), .022, .018, 8, "Suit_Steel")
    # brown leather front shin plate with gold bar + gold diamond
    add_box(mb, (0, -0.225, -.186), (.170, .235, .045), .024, "Suit_Leather")
    add_box(mb, (0, -0.150, -.214), (.120, .030, .026), .010, "Suit_Gold")
    add_box(mb, (0, -0.292, -.214), (.074, .074, .026), .014, "Suit_Gold", rot("Z", 45))
    add_cyl(mb, (-0.100, -0.450, 0), (0.100, -0.450, 0), .100, .100, 10, "Suit_Dark")
    return mb


def build_foot_L():
    # local origin = ankle world (0.28, 0.20, 0); world y = local y + 0.20
    mb = MB()
    # dark sole: heel plate, toe plate, two side rails leaving a centre channel for the glow disc
    add_box(mb, (0, -0.170, 0.110), (.400, .060, .180), .020, "Suit_Dark")
    add_box(mb, (0, -0.170, -.315), (.400, .060, .270), .024, "Suit_Dark")
    for x in (-0.160, 0.160):
        add_box(mb, (x, -0.170, -.080), (.090, .060, .200), .018, "Suit_Dark")
    # gold midsole strip
    add_box(mb, (0, -0.128, -.105), (.416, .034, .625), .016, "Suit_Gold")
    # black vaquero boot body: heel/ankle + instep wedge
    loft_y([
        (-0.115, .180, .152, .050, 0.035),
        (-0.050, .186, .155, .050, 0.035),
        (0.020, .170, .145, .048, 0.020),
        (0.075, .145, .130, .040, 0.006),
    ], "Suit_Dark", mb)
    loft_z([
        (-0.100, -0.025, .185, .118, .046),
        (-0.210, -0.075, .195, .066, .048),
        (-0.300, -0.098, .195, .044, .048),
    ], "Suit_Dark", mb)
    # brown leather turned-up boot cuff + gold piping
    add_cyl(mb, (0, 0.050, 0.005), (0, 0.116, 0.005), .174, .170, 12, "Suit_Leather")
    add_cyl(mb, (0, 0.106, 0.005), (0, 0.124, 0.005), .180, .176, 12, "Suit_Gold")
    # brown leather toe cap
    loft_z([
        (-0.255, -0.095, .202, .052, .052),
        (-0.350, -0.095, .202, .047, .052),
        (-0.410, -0.100, .178, .040, .050),
        (-0.445, -0.106, .120, .028, .035),
    ], "Suit_Leather", mb)
    # gold toe concho, brown leather instep strap
    add_cyl(mb, (0, -0.080, -.385), (0, -0.030, -.385), .044, .038, 8, "Suit_Gold")
    add_box(mb, (0, .012, -.155), (.320, .035, .085), .014, "Suit_Leather", rot("X", -25))
    # slightly oversized boots (chunky toy proportions): widen X 7%, lengthen Z 5%
    mb.verts = [(x * 1.07, y, z * 1.05) for (x, y, z) in mb.verts]
    return mb


def build_thruster_foot_L():
    # pivot world (0.28, 0.045, -0.08); local y -0.045..0 = world y 0..0.045
    mb = MB()
    add_cyl(mb, (0, -0.040, 0), (0, 0.006, 0), .106, .106, 12, "Suit_Dark")
    add_cyl(mb, (0, -0.030, 0), (0, -0.012, 0), .108, .108, 8, "Suit_Gold")
    add_cyl(mb, (0, -0.045, 0), (0, 0.000, 0), .086, .086, 12, "Suit_Thruster")
    return mb


def part_specs(mats):
    L = {}
    L["pelvis"] = build_pelvis()
    L["torso"] = build_torso()
    L["chest_core"] = build_chest_core()
    L["beads"] = build_beads()
    L["backpack"] = build_backpack()
    thr = build_thruster_L()
    L["thruster_L"] = thr
    L["thruster_R"] = thr.mirrored_x()
    L["neck"] = build_neck()
    L["head"] = build_head()
    L["visor"] = build_visor()
    L["crest_V"] = build_crest_V()
    ear = build_ear_L()
    L["ear_L"] = ear
    L["ear_R"] = ear.mirrored_x()
    sh = build_shoulder_L()
    L["shoulder_L"] = sh
    L["shoulder_R"] = sh.mirrored_x()
    ua = build_upperarm_L()
    L["upperarm_L"] = ua
    L["upperarm_R"] = ua.mirrored_x()
    fa = build_forearm_L()
    L["forearm_L"] = fa
    L["forearm_R"] = fa.mirrored_x()
    fi = build_fist_L()
    L["fist_L"] = fi
    L["fist_R"] = fi.mirrored_x()
    th = build_thigh_L()
    L["thigh_L"] = th
    L["thigh_R"] = th.mirrored_x()
    sn = build_shin_L()
    L["shin_L"] = sn
    L["shin_R"] = sn.mirrored_x()
    ft = build_foot_L()
    L["foot_L"] = ft
    L["foot_R"] = ft.mirrored_x()
    tf = build_thruster_foot_L()
    L["thruster_foot_L"] = tf
    L["thruster_foot_R"] = tf.mirrored_x()
    return L


HIERARCHY = [
    # name, parent, pivot key
    ("pelvis", "Suit", "pelvis"),
    ("torso", "pelvis", "torso"),
    ("chest_core", "torso", "chest_core"),
    ("beads", "torso", "beads"),
    ("backpack", "torso", "backpack"),
    ("thruster_L", "backpack", "thruster_L"),
    ("thruster_R", "backpack", "thruster_R"),
    ("neck", "torso", "neck"),
    ("head", "neck", "head"),
    ("visor", "head", "visor"),
    ("crest_V", "head", "crest_V"),
    ("ear_L", "head", "ear_L"),
    ("ear_R", "head", "ear_R"),
    ("shoulder_L", "torso", "shoulder_L"),
    ("upperarm_L", "shoulder_L", "upperarm_L"),
    ("forearm_L", "upperarm_L", "forearm_L"),
    ("fist_L", "forearm_L", "fist_L"),
    ("shoulder_R", "torso", "shoulder_R"),
    ("upperarm_R", "shoulder_R", "upperarm_R"),
    ("forearm_R", "upperarm_R", "forearm_R"),
    ("fist_R", "forearm_R", "fist_R"),
    ("thigh_L", "pelvis", "thigh_L"),
    ("shin_L", "thigh_L", "shin_L"),
    ("foot_L", "shin_L", "foot_L"),
    ("thruster_foot_L", "foot_L", "thruster_foot_L"),
    ("thigh_R", "pelvis", "thigh_R"),
    ("shin_R", "thigh_R", "shin_R"),
    ("foot_R", "shin_R", "foot_R"),
    ("thruster_foot_R", "foot_R", "thruster_foot_R"),
]


# ----------------------------------------------------------------------------
# Blender scene assembly / finalize / export
# ----------------------------------------------------------------------------
def g2b(v):
    """design/Godot coords -> Blender coords (x, -z, y)."""
    return (v[0], -v[2], v[1])


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras,
                 bpy.data.lights, bpy.data.curves):
        for d in list(coll):
            coll.remove(d)


def mb_to_mesh(name, mb, mats):
    # fan-triangulate (every source polygon is convex)
    tris = []
    tri_mats = []
    for f, mi in zip(mb.faces, mb.mats):
        for k in range(1, len(f) - 1):
            tris.append((f[0], f[k], f[k + 1]))
            tri_mats.append(mi)
    verts_b = [g2b(v) for v in mb.verts]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts_b, [], tris)
    mesh.update()
    used = sorted(set(tri_mats))
    remap = {g: i for i, g in enumerate(used)}
    for g in used:
        mesh.materials.append(mats[g])
    for poly, g in zip(mesh.polygons, tri_mats):
        poly.material_index = remap[g]
        poly.use_smooth = False
    mesh.name = name
    mesh.update()
    return mesh


def main():
    clear_scene()
    scene = bpy.context.scene
    scene.name = "PillarSuitBuild"
    coll = scene.collection
    mats = make_materials()

    # root empty
    root = bpy.data.objects.new("Suit", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.35
    coll.objects.link(root)
    root.location = (0.0, 0.0, 0.0)

    parts = part_specs(mats)
    objs = {"Suit": root}
    report = []
    total_tris = 0
    for name, parent, pivot_key in HIERARCHY:
        mb = parts[name]
        pivot = PIV[pivot_key]
        parent_pivot = Vector((0, 0, 0)) if parent == "Suit" else PIV[parent]
        mesh = mb_to_mesh(name, mb, mats)
        obj = bpy.data.objects.new(name, mesh)
        coll.objects.link(obj)
        obj.parent = objs[parent]
        obj.rotation_mode = "XYZ"
        obj.location = g2b(pivot - parent_pivot)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = (1.0, 1.0, 1.0)
        objs[name] = obj
        ntri = sum(len(p.vertices) - 2 for p in mesh.polygons)
        total_tris += ntri
        lo, hi = mb.bbox()
        report.append({
            "name": name, "parent": parent, "pivot_world_godot": list(pivot),
            "local_offset_godot": list(pivot - parent_pivot),
            "tris": ntri,
            "local_bbox_min": [round(v, 4) for v in lo],
            "local_bbox_max": [round(v, 4) for v in hi],
            "local_bbox_size": [round(hi[i] - lo[i], 4) for i in range(3)],
        })

    # scene bounds in design/Godot coords
    gmin = [1e9, 1e9, 1e9]
    gmax = [-1e9, -1e9, -1e9]
    for name, _, pivot_key in HIERARCHY:
        p = PIV[pivot_key]
        for (x, y, z) in parts[name].verts:
            w = (x + p.x, y + p.y, z + p.z)
            for i in range(3):
                gmin[i] = min(gmin[i], w[i])
                gmax[i] = max(gmax[i], w[i])

    # export
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    bpy.context.view_layer.update()
    for o in bpy.data.objects:
        o.select_set(False)
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        use_selection=False,
        export_yup=True,
        export_apply=False,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_skins=False,
        export_morph=False,
        export_extras=False,
        export_normals=True,
        export_texcoords=False,
    )

    stats = {
        "triangles": total_tris,
        "bounds_godot_min": [round(v, 4) for v in gmin],
        "bounds_godot_max": [round(v, 4) for v in gmax],
        "size_godot": [round(gmax[i] - gmin[i], 4) for i in range(3)],
        "height_m": round(gmax[1] - gmin[1], 4),
        "materials": MAT_NAMES,
        "nodes": report,
        "arm_angle_deg": ARM_ANGLE_DEG,
        "glb_bytes": os.path.getsize(OUT_GLB),
    }
    with open(STATS_JSON, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print("=== STEEL SUIT BUILD ===")
    print("tris:", total_tris, "glb bytes:", stats["glb_bytes"])
    print("bounds godot min:", stats["bounds_godot_min"], "max:", stats["bounds_godot_max"])
    print("height:", stats["height_m"], "size:", stats["size_godot"])
    for r in report:
        print("  node %-16s parent %-12s world %s tris %d" % (
            r["name"], r["parent"],
            [round(v, 4) for v in r["pivot_world_godot"]], r["tris"]))
    print("wrote", OUT_GLB)


if __name__ == "__main__":
    main()

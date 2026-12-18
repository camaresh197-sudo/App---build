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
    ("Suit_Gold",      "#E7B84A", 0.45, 0.30, None, 0.0),
    ("Suit_Leather",   "#8A5A2B", 0.10, 0.55, None, 0.0),
    ("Suit_Skin",      "#A9714B", 0.06, 0.52, None, 0.0),
    ("Suit_Dark",      "#120C09", 0.25, 0.46, None, 0.0),
    ("Suit_Steel",     "#D8DDE6", 0.55, 0.32, None, 0.0),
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
        self.smooth = []

    def add_raw(self, verts, faces, mat, recalc=True, smooth=False):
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
        self.smooth.extend([bool(smooth)] * len(faces))

    def add_bm(self, bm, mat, smooth=False):
        bm.verts.index_update()
        bm.faces.index_update()
        bm.normal_update()
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.verts.index_update()
        verts = [tuple(v.co) for v in bm.verts]
        faces = [tuple(v.index for v in f.verts) for f in bm.faces]
        bm.free()
        self.add_raw(verts, faces, mat, recalc=False, smooth=smooth)

    def absorb(self, other):
        base = len(self.verts)
        self.verts.extend(other.verts)
        for f, m in zip(other.faces, other.mats):
            self.faces.append(tuple(base + i for i in f))
            self.mats.append(m)
        self.smooth.extend(other.smooth)

    def mirrored_x(self):
        out = MB()
        out.verts = [(-x, y, z) for (x, y, z) in self.verts]
        out.faces = [tuple(reversed(f)) for f in self.faces]
        out.mats = list(self.mats)
        out.smooth = list(self.smooth)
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


# ----------------------------------------------------------------------------
# v4 global detail multipliers (300k-face pass; applied inside the helpers)
# ----------------------------------------------------------------------------
SEG_MULT_CYL = 6        # cylinders: segments x6
SEG_MULT_LATHE = 6      # lathes: segments x6 (hat 24 -> 144)
TORUS_MAJ_MULT = 4
TORUS_MIN_MULT = 2
TUBE_SEG_MULT = 3       # add_tube / add_curve_tube ring sides x3
CURVE_SAMPLE_MULT = 3   # add_curve_tube samples x3
ICO_EXTRA = 1           # icospheres: subdivisions +1 (20*4^(n+1) tris); pass extra= for overrides
RBOX_EXTRA = 3          # add_rbox bevel segments +3
BOX_BEVEL_SEGS = 2      # add_box / add_prism bevel segments
RING_CORNER_SEG = 6     # rounded-corner segments per corner of the block lofts


def add_box(mb, center, size, bevel, mat, R=None, seg=None):
    segs = BOX_BEVEL_SEGS if seg is None else int(seg)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=list(bm.verts))
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=float(bevel), segments=segs,
            affect="EDGES", clamp_overlap=True, profile=0.5,
        )
    M = Matrix.Translation(Vector(center))
    if R is not None:
        M = M @ R.to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=list(bm.verts))
    mb.add_bm(bm, mat)


def add_rbox(mb, center, size, radius, mat, R=None, seg=2, smooth=True):
    """Rounded box: cube with every edge/corner beveled `seg` segments, smooth shaded."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=list(bm.verts))
    r = min(float(radius), min(size) * 0.499)
    segs = int(seg) + RBOX_EXTRA
    if r > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=r, segments=segs,
            affect="EDGES", clamp_overlap=True, profile=0.5,
        )
    M = Matrix.Translation(Vector(center))
    if R is not None:
        M = M @ R.to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=list(bm.verts))
    mb.add_bm(bm, mat, smooth=smooth)


def add_rbox_between(mb, p1, p2, width, depth, radius, mat, up=(0.0, 0.0, -1.0),
                     pad=0.0, seg=2):
    """Rounded box / capsule whose long (local X) axis runs p1 -> p2.
    width is along local Y (= up x axis), depth along local Z (roughly `up`)."""
    a = Vector(p1)
    b = Vector(p2)
    x = b - a
    L = x.length
    x.normalize()
    z = Vector(up) - x * Vector(up).dot(x)
    if z.length < 1e-5:
        z = Vector((0.0, 1.0, 0.0))
    z.normalize()
    y = z.cross(x)
    Rm = Matrix((x, y, z)).transposed()
    add_rbox(mb, tuple((a + b) * 0.5), (L + pad, width, depth), radius, mat, Rm, seg=seg)


def add_cyl(mb, p1, p2, r1, r2, segments, mat, mult=SEG_MULT_CYL):
    p1 = Vector(p1)
    p2 = Vector(p2)
    axis = p2 - p1
    L = axis.length
    q = Vector((0, 0, 1)).rotation_difference(axis.normalized())
    M = Matrix.Translation((p1 + p2) * 0.5) @ q.to_matrix().to_4x4()
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=max(3, int(round(segments * mult))),
        radius1=float(r1), radius2=float(r2), depth=float(L), matrix=M,
    )
    mb.add_bm(bm, mat, smooth=True)


def add_cyl_axis(mb, center, axis, depth, r1, r2, segments, mat):
    c = Vector(center)
    a = Vector(axis).normalized()
    add_cyl(mb, c - a * depth * 0.5, c + a * depth * 0.5, r1, r2, segments, mat)


def add_ico(mb, center, radius, subdiv, mat, scale=(1, 1, 1), R=None, extra=None):
    S = Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    M = Matrix.Translation(Vector(center))
    if R is not None:
        M = M @ R.to_4x4()
    M = M @ S
    bm = bmesh.new()
    ex = ICO_EXTRA if extra is None else int(extra)
    bmesh.ops.create_icosphere(
        bm, subdivisions=max(1, min(6, int(subdiv) + ex)), radius=float(radius), matrix=M,
    )
    mb.add_bm(bm, mat, smooth=True)


def add_loft(mb, rings, mat, cap_start=True, cap_end=True, smooth=False):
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
    mb.add_raw(verts, faces, mat, smooth=smooth)


def oct_ring_y(y, hx, hz, c, x=0.0, z=0.0):
    """Rounded-corner rectangle in the XZ plane at height y (same bounds as the
    old octagon; each corner is a quarter arc of radius min(c, hx, hz))."""
    r = min(c, hx - 1e-5, hz - 1e-5)
    cs = RING_CORNER_SEG
    pts = []
    for (ox, oz, a0) in ((hx - r, -hz + r, -90.0), (hx - r, hz - r, 0.0),
                         (-hx + r, hz - r, 90.0), (-hx + r, -hz + r, 180.0)):
        for k in range(cs + 1):
            a = math.radians(a0 + 90.0 * k / cs)
            pts.append((x + ox + r * math.cos(a), y, z + oz + r * math.sin(a)))
    return pts


def oct_ring_xy(z, cx, cy, hx, hy, c):
    """Rounded-corner rectangle in the XY plane at depth z (see oct_ring_y)."""
    r = min(c, hx - 1e-5, hy - 1e-5)
    cs = RING_CORNER_SEG
    pts = []
    for (ox, oy, a0) in ((hx - r, -hy + r, -90.0), (hx - r, hy - r, 0.0),
                         (-hx + r, hy - r, 90.0), (-hx + r, -hy + r, 180.0)):
        for k in range(cs + 1):
            a = math.radians(a0 + 90.0 * k / cs)
            pts.append((cx + ox + r * math.cos(a), cy + oy + r * math.sin(a), z))
    return pts


def loft_y(specs, mat, mb):
    """specs: (y, hx, hz, c[, zc[, xc]])"""
    rings = []
    for s in specs:
        y, hx, hz, c = s[0], s[1], s[2], s[3]
        zc = s[4] if len(s) > 4 else 0.0
        xc = s[5] if len(s) > 5 else 0.0
        rings.append(oct_ring_y(y, hx, hz, c, xc, zc))
    add_loft(mb, rings, mat)


def oval_ring_y(y, rx, rz, seg=18, cx=0.0, cz=0.0):
    """Ellipse (oval) ring in the XZ plane at height y (for smooth round lofts)."""
    ring = []
    for k in range(int(seg)):
        a = 2.0 * math.pi * k / int(seg)
        ring.append((cx + rx * math.cos(a), y, cz + rz * math.sin(a)))
    return ring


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
    segments = max(3, int(round(segments * SEG_MULT_LATHE)))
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
        mb.add_raw(verts, faces, mat, smooth=True)
    else:
        add_loft(mb, rings, mat, cap_start=cap_bottom, cap_end=cap_top, smooth=True)


def add_torus(mb, center, R, r, maj, min_, mat, sx=1.0, sz=1.0,
              mat_alt=None, Rx=0.0, Ry=0.0, Rz=0.0, raw=False):
    """Torus in the XZ plane (axis Y), optionally tilted; mat_alt optionally
    alternates two sector materials (unused since the hula hoop was removed).
    raw=True skips the global tessellation multipliers (fine filigree rings)."""
    if not raw:
        maj = int(round(maj * TORUS_MAJ_MULT))
        min_ = int(round(min_ * TORUS_MIN_MULT))
    else:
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
        mb.add_raw(verts, faces, mat, smooth=True)
    else:
        for i in range(maj):
            r0 = rings[i]
            r1 = rings[(i + 1) % maj]
            verts = r0 + r1
            faces = []
            for j in range(min_):
                k = (j + 1) % min_
                faces.append((j, k, min_ + k, min_ + j))
            mb.add_raw(verts, faces, mat_alt if (i % 2) else mat, smooth=True)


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
                        segments=BOX_BEVEL_SEGS, affect="EDGES", clamp_overlap=True,
                        profile=0.5)
    mb.add_bm(bm, mat)


def add_tube(mb, pts, widths, depths, mat, seg=10):
    """Smooth tapered tube through pts (list of 3-tuples) with per-point half-width (in-plane) and half-depth (Z)."""
    P = [Vector(p) for p in pts]
    n = len(P)
    seg = max(3, int(round(seg * TUBE_SEG_MULT)))
    rings = []
    for i in range(n):
        if i == 0:
            t = (P[1] - P[0])
        elif i == n - 1:
            t = (P[-1] - P[-2])
        else:
            t = (P[i + 1] - P[i - 1])
        t.normalize()
        side = Vector((-t.y, t.x, 0.0))
        if side.length < 1e-5:
            side = Vector((1.0, 0.0, 0.0))
        side.normalize()
        thick = t.cross(side)
        if thick.length < 1e-5:
            thick = Vector((0.0, 0.0, 1.0))
        thick.normalize()
        w = float(widths[i]) * 0.5
        d = float(depths[i]) * 0.5
        ring = []
        for k in range(int(seg)):
            a = 2.0 * math.pi * k / int(seg)
            ring.append(tuple(P[i] + side * (math.cos(a) * w) + thick * (math.sin(a) * d)))
        rings.append(ring)
    add_loft(mb, rings, mat, cap_start=True, cap_end=True, smooth=True)


def catmull_open(ctrl, t):
    """Open Catmull-Rom spline through ctrl points [(x,y,z)], t in [0, len-1]."""
    n = len(ctrl)
    i = max(0, min(n - 2, int(math.floor(t))))
    u = t - i
    p0 = Vector(ctrl[max(i - 1, 0)])
    p1 = Vector(ctrl[i])
    p2 = Vector(ctrl[min(i + 1, n - 1)])
    p3 = Vector(ctrl[min(i + 2, n - 1)])
    u2 = u * u
    u3 = u2 * u
    return 0.5 * ((2 * p1) + (-p0 + p2) * u +
                  (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 +
                  (-p0 + 3 * p1 - 3 * p2 + p3) * u3)


def add_curve_tube(mb, ctrl, w0, w1, d0, d1, mat, seg=8, samples=None, bulge=0.0):
    """Smooth tapered tube along an open Catmull-Rom curve through ctrl points.
    Widths/depths are full sizes (add_tube halves them); `bulge` thickens the middle."""
    n = len(ctrl)
    if samples is None:
        samples = (n - 1) * 3 + 1
    samples = max(4, int(round(samples * CURVE_SAMPLE_MULT)))
    pts, ws, ds = [], [], []
    for k in range(samples):
        t = (n - 1) * k / (samples - 1)
        pts.append(tuple(catmull_open(ctrl, t)))
        u = k / (samples - 1)
        s = math.sin(math.pi * u)
        ws.append(w0 + (w1 - w0) * u + bulge * s)
        ds.append(d0 + (d1 - d0) * u + bulge * 0.8 * s)
    add_tube(mb, pts, ws, ds, mat, seg=seg)


def curve_points(ctrl, samples=None, closed=False):
    """Sample an open (Catmull-Rom) curve through ctrl into a list of 3-tuples."""
    n = len(ctrl)
    if samples is None:
        samples = (n - 1) * 6 + 1
    return [tuple(catmull_open(ctrl, (n - 1) * k / (samples - 1))) for k in range(samples)]


def add_sweep(mb, pts, radius, mat, seg=8, closed=False, radii=None, caps=True,
              smooth=True):
    """Sweep a circular cross-section along a 3D polyline (parallel-transport frame)."""
    P = [Vector(p) for p in pts]
    n = len(P)
    if n < 2:
        return
    seg = max(3, int(seg))
    tang = []
    for i in range(n):
        if closed:
            t = P[(i + 1) % n] - P[(i - 1) % n]
        else:
            t = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        if t.length < 1e-9:
            t = Vector((1.0, 0.0, 0.0))
        tang.append(t.normalized())
    t0 = tang[0]
    ref = Vector((0.0, 1.0, 0.0)) if abs(t0.y) < 0.9 else Vector((1.0, 0.0, 0.0))
    N = (ref - t0 * ref.dot(t0)).normalized()
    rings = []
    for i in range(n):
        if i > 0:
            q = tang[i - 1].rotation_difference(tang[i])
            N = q @ N
            N = N - tang[i] * N.dot(tang[i])
            if N.length < 1e-9:
                ref = Vector((0.0, 1.0, 0.0)) if abs(tang[i].y) < 0.9 else Vector((1.0, 0.0, 0.0))
                N = ref - tang[i] * ref.dot(tang[i])
            N.normalize()
        B = tang[i].cross(N).normalized()
        rad = float(radius if radii is None else radii[i])
        ring = []
        for k in range(seg):
            a = 2.0 * math.pi * k / seg
            ring.append(tuple(P[i] + (N * math.cos(a) + B * math.sin(a)) * rad))
        rings.append(ring)
    m = seg
    verts = [p for ring in rings for p in ring]
    faces = []
    rng = n if closed else n - 1
    for i in range(rng):
        a = i * m
        b = ((i + 1) % n) * m
        for k in range(m):
            j = (k + 1) % m
            faces.append((a + k, a + j, b + j, b + k))
    if not closed and caps:
        faces.append(tuple(reversed(range(m))))
        faces.append(tuple((n - 1) * m + k for k in range(m)))
    mb.add_raw(verts, faces, mat, smooth=smooth)


def add_rope(mb, center, R, r, mat, strands=3, twists=24, maj=64, seg=8,
             sx=1.0, sz=1.0, Rx=0.0, Ry=0.0, Rz=0.0):
    """Braided rope torus in the XZ plane (axis Y), like add_torus (outer radius ~R+r)."""
    Rm = rot("Z", Rz) @ rot("Y", Ry) @ rot("X", Rx)
    c = Vector(center)
    off = r * 0.56
    rs = r * 0.5
    for s in range(int(strands)):
        ph = 2.0 * math.pi * s / strands
        pts = []
        for i in range(int(maj)):
            th = 2.0 * math.pi * i / maj
            phi = twists * th + ph
            rr = R + off * math.cos(phi)
            yy = off * math.sin(phi)
            p = Vector((rr * math.cos(th) * sx, yy, rr * math.sin(th) * sz))
            pts.append(tuple(c + Rm @ p))
        add_sweep(mb, pts, rs, mat, seg=seg, closed=True)


def add_helix(mb, p0, p1, R, r, mat, turns=8, strands=2, samples=128, seg=8, phase=0.0):
    """Helical rope strands wrapped on a cylinder from p0 to p1 (radius R, strand radius r)."""
    a = Vector(p0)
    b = Vector(p1)
    ax = b - a
    L = ax.length
    ax.normalize()
    ref = Vector((0.0, 0.0, 1.0)) if abs(ax.z) < 0.9 else Vector((0.0, 1.0, 0.0))
    u = (ref - ax * ref.dot(ax)).normalized()
    v = ax.cross(u).normalized()
    for s in range(int(strands)):
        pts = []
        for i in range(int(samples)):
            t = i / (samples - 1)
            th = 2.0 * math.pi * turns * t + 2.0 * math.pi * s / strands + phase
            pts.append(tuple(a + ax * (L * t) + (u * math.cos(th) + v * math.sin(th)) * R))
        add_sweep(mb, pts, r, mat, seg=seg, closed=False)


def add_stud(mb, center, normal, radius, height, mat, seg=10, rings=4, mult=1):
    """Domed rivet / concho stud: flattened half-ellipsoid dome along `normal` (base at center)."""
    n = Vector(normal).normalized()
    c = Vector(center)
    ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    u = (ref - n * ref.dot(n)).normalized()
    v = n.cross(u).normalized()
    seg = max(4, int(round(seg * mult)))
    ring_list = []
    for k in range(int(rings) + 1):
        a = (math.pi * 0.5 * 0.94) * k / rings
        rr = radius * math.cos(a)
        hh = height * math.sin(a) / math.sin(math.pi * 0.5 * 0.94)
        ring = []
        for i in range(seg):
            t = 2.0 * math.pi * i / seg
            ring.append(tuple(c + n * hh + (u * math.cos(t) + v * math.sin(t)) * rr))
        ring_list.append(ring)
    add_loft(mb, ring_list, mat, cap_start=True, cap_end=True, smooth=True)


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
    # big charro belt buckle: gold outer plate, silver inner plate, gold diamond centre
    add_rbox(mb, (0, 0.188, -.247), (.196, .170, .046), .036, "Suit_Gold", seg=2)
    add_rbox(mb, (0, 0.188, -.262), (.152, .128, .042), .028, "Suit_Steel", seg=2)
    add_box(mb, (0, 0.188, -.286), (.084, .084, .030), .014, "Suit_Gold", rot("Z", 45))
    add_box(mb, (0, 0.188, -.296), (.042, .042, .018), .009, "Suit_Steel", rot("Z", 45))
    for sx in (-0.105, 0.105):
        add_cyl(mb, (sx, 0.188, -.252), (sx, 0.188, -.270), .020, .016, 8, "Suit_Steel")
    # v4: gold rope ring around the buckle diamond, corner studs, belt loops and a belt-top rope
    add_rope(mb, (0, 0.188, -.279), .060, .008, "Suit_Gold", strands=2, twists=18, maj=48,
             seg=6, Rx=90.0, sz=.92)
    for sx in (-0.060, 0.060):
        for sy in (-0.044, 0.044):
            add_stud(mb, (sx, 0.188 + sy, -.283), (0.0, 0.0, -1.0), .010, .007,
                     "Suit_Gold", seg=8, rings=2)
    for lx in (-0.165, 0.165):
        add_box(mb, (lx, 0.192, -.243), (.034, .095, .030), .010, "Suit_Leather")
    for lx in (-0.300, 0.300):
        add_box(mb, (lx, 0.192, -.130), (.030, .095, .050), .010, "Suit_Leather", seg=1)
    for k in range(6):
        a = -1.15 + 0.46 * k
        bx, bz = .342 * math.sin(a), -.228 * math.cos(a)
        add_stud(mb, (bx, 0.200, bz), (math.sin(a), 0.0, -math.cos(a)), .012, .008,
                 "Suit_Gold", seg=8, rings=2)
    add_rope(mb, (0, .252, 0), .338, .012, "Suit_Gold", strands=2, twists=48, maj=96,
             seg=6, sz=.228 / .338)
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
    # v4: rope ring around the gold drum + 8 beads around the steel centre
    add_rope(side, (0.393, 0.005, 0.0), R=.066, r=.007, mat="Suit_Gold", strands=2,
             twists=18, maj=48, seg=6, Rz=90.0)
    for k in range(8):
        a = 2.0 * math.pi * k / 8
        add_stud(side, (0.401, 0.005 + .033 * math.sin(a), .033 * math.cos(a)),
                 (1.0, 0.0, 0.0), .008, .006, "Suit_Gold", seg=8, rings=2)
    mb.add_mirror_pair(side)
    # gold studs on the red rear plate
    for sx in (-0.100, 0.100):
        add_stud(mb, (sx, 0.070, .262), (0.0, 0.0, 1.0), .014, .010, "Suit_Gold",
                 seg=8, rings=2)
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
    # v4: braided gold rope around the collar
    add_rope(mb, (0, 0.560, 0.004), .165, .012, "Suit_Gold", strands=2, twists=36,
             maj=80, seg=6)
    # white shirt bib + gold lapels + silver buttons (plate space -> tilted onto chest)
    plate = MB()
    add_prism(plate, [(-.170, .100), (.170, .100), (.072, -.105), (-.072, -.105)],
              -.034, .034, .022, "Suit_Felt")
    lap = MB()
    add_bar(lap, (.172, .098, -.048), (.064, -.100, -.048), .046, .056, .016, "Suit_Gold")
    plate.add_mirror_pair(lap)
    for yy in (.068, .016, -.036):
        add_cyl(plate, (0, yy, -.044), (0, yy, -.074), .022, .020, 8, "Suit_Steel")
    # v4: scalloped lace bead rows along the bib bottom and top + gold studs along both lapels
    for k in range(13):
        bx = -0.064 + 0.01067 * k
        add_stud(plate, (bx, -0.110, -0.030), (0.0, 0.0, -1.0), .011, .008,
                 "Suit_Felt", seg=8, rings=2)
    for k in range(11):
        bx = -0.080 + 0.016 * k
        add_stud(plate, (bx, 0.104, -0.030), (0.0, 0.0, -1.0), .011, .008,
                 "Suit_Felt", seg=8, rings=2)
    for k in range(5):
        u = k / 4.0
        for sx in (-1.0, 1.0):
            lx = sx * (0.152 - 0.072 * u)
            ly = 0.080 - 0.160 * u
            add_stud(plate, (lx, ly, -0.058), (0.0, 0.0, -1.0), .010, .007,
                     "Suit_Gold", seg=8, rings=2)
    plate.transform(rot("X", 26), (0.0, 0.452, -0.250))
    mb.absorb(plate)
    # gold vine / scroll embroidery on both red chest panels (mirror pair):
    # continuous smooth Catmull-Rom tubes - an S-curved main stem plus curling tendrils
    vine = MB()
    stem_ctrl = [
        (0.205, 0.202, -0.262), (0.250, 0.222, -0.268), (0.290, 0.258, -0.278),
        (0.286, 0.296, -0.286), (0.262, 0.330, -0.290), (0.284, 0.368, -0.290),
        (0.300, 0.404, -0.283), (0.278, 0.440, -0.274), (0.246, 0.468, -0.260),
        (0.256, 0.496, -0.238),
    ]
    add_curve_tube(vine, stem_ctrl, 0.036, 0.024, 0.032, 0.024, "Suit_Gold",
                   seg=10, samples=22, bulge=0.014)
    # lower outward flourish
    add_curve_tube(vine, [
        (0.256, 0.216, -0.268), (0.286, 0.204, -0.268), (0.306, 0.212, -0.268),
        (0.312, 0.232, -0.272),
    ], 0.034, 0.012, 0.030, 0.012, "Suit_Gold", seg=8, samples=9)
    # upper-inward curl (scroll) off the first bend
    add_curve_tube(vine, [
        (0.292, 0.262, -0.280), (0.262, 0.276, -0.281), (0.230, 0.268, -0.277),
        (0.212, 0.246, -0.272), (0.222, 0.226, -0.268),
    ], 0.036, 0.012, 0.032, 0.012, "Suit_Gold", seg=8, samples=11)
    # outward curl off the middle bend
    add_curve_tube(vine, [
        (0.290, 0.362, -0.289), (0.318, 0.352, -0.284), (0.330, 0.330, -0.280),
        (0.318, 0.310, -0.280), (0.300, 0.314, -0.282),
    ], 0.036, 0.012, 0.032, 0.012, "Suit_Gold", seg=8, samples=11)
    # inward curl near the top
    add_curve_tube(vine, [
        (0.282, 0.436, -0.274), (0.252, 0.420, -0.276), (0.226, 0.426, -0.272),
        (0.214, 0.448, -0.260), (0.228, 0.462, -0.254),
    ], 0.032, 0.011, 0.030, 0.011, "Suit_Gold", seg=8, samples=11)
    # v4: finer secondary tendrils + sequin beads along the stem + leaf diamonds
    add_curve_tube(vine, [
        (0.288, 0.300, -0.287), (0.320, 0.294, -0.284), (0.340, 0.270, -0.278),
        (0.334, 0.246, -0.273), (0.314, 0.236, -0.268),
    ], 0.024, 0.008, 0.022, 0.008, "Suit_Gold", seg=8, samples=10)
    add_curve_tube(vine, [
        (0.298, 0.402, -0.284), (0.328, 0.412, -0.277), (0.336, 0.434, -0.270),
        (0.320, 0.452, -0.264),
    ], 0.020, 0.008, 0.018, 0.008, "Suit_Gold", seg=8, samples=9)
    add_curve_tube(vine, [
        (0.206, 0.204, -0.262), (0.186, 0.226, -0.258), (0.190, 0.252, -0.262),
        (0.206, 0.264, -0.268),
    ], 0.020, 0.008, 0.018, 0.008, "Suit_Gold", seg=8, samples=9)
    for (lx, ly, lz, ls) in ((0.234, 0.249, -0.274, 0.042), (0.316, 0.331, -0.280, 0.032),
                             (0.235, 0.442, -0.260, 0.036), (0.328, 0.268, -0.279, 0.028),
                             (0.312, 0.440, -0.269, 0.026), (0.196, 0.244, -0.260, 0.026),
                             (0.300, 0.292, -0.286, 0.022), (0.292, 0.384, -0.288, 0.022)):
        add_box(vine, (lx, ly, lz), (ls * 0.62, ls, 0.030), .010, "Suit_Gold", rot("Y", 0) @ rot("Z", 20))
    # gold sequin beads dotted along the main stem
    for t in (0.045, 0.20, 0.34, 0.52, 0.68, 0.86):
        px, py, pz = catmull_open(stem_ctrl, (len(stem_ctrl) - 1) * t)
        add_stud(vine, (px + 0.012, py, pz - 0.016), (0.0, 0.0, -1.0), .011, .008,
                 "Suit_Gold", seg=8, rings=2)
    mb.add_mirror_pair(vine)
    # v4: braided gold rope along the jacket hem (above the belt)
    add_rope(mb, (0, .095, 0), .334, .015, "Suit_Gold", strands=2, twists=48, maj=96,
             seg=6, sz=.236 / .334)
    # (hula hoop removed per user: no hoop geometry around the waist/hips; belt,
    #  serape roll and hem trims stay intact. Hoop material defs remain unused.)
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
        add_cyl(mb, (x, y, -0.060), (x, y, -0.070), .008, .007, 6, "Suit_Steel", mult=1)
    # v4 sun-concho filigree: 16 gold beads around the bezel, inner rim ring, heart dome/ring
    for k in range(16):
        a = math.radians(22.5 * k + 11.25)
        x, y = .091 * math.cos(a), .091 * math.sin(a)
        add_stud(mb, (x, y, -0.052), (0.0, 0.0, -1.0), .010, .008, "Suit_Gold",
                 seg=8, rings=2)
    add_torus(mb, (0, 0, -0.076), .075, .006, 48, 6, "Suit_Gold", Rx=90.0, raw=True)
    add_torus(mb, (0, 0, -0.083), .040, .005, 32, 6, "Suit_Core", Rx=90.0, raw=True)
    add_stud(mb, (0.0, 0.0, -0.083), (0.0, 0.0, -1.0), .028, .012, "Suit_Core",
             seg=16, rings=4)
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
        add_ico(mb, tuple(p), r, 2, mat, scale=(1.0, 0.94, 1.0))
    # v4: dark necklace cord threaded through the beads + small gold spacer beads between them
    add_sweep(mb, [tuple(p) for p in dense[::2]], .010, "Suit_Dark", seg=6, closed=True)
    for k in range(count):
        target = (k + 0.5) * L / count
        j = 0
        while j < len(lengths) - 1 and lengths[j + 1] < target:
            j += 1
        span = lengths[j + 1] - lengths[j]
        u = (target - lengths[j]) / span if span > 1e-9 else 0.0
        sp = dense[j].lerp(dense[(j + 1) % len(dense)], u)
        add_ico(mb, tuple(sp), .020, 2, "Suit_Gold", scale=(1.0, 0.92, 1.0), extra=0)
    return mb


def build_backpack():
    # brown leather vaquero saddle-pack + rolled serape; pivot world (0, 1.83, 0.285)
    mb = MB()
    add_box(mb, (0, -0.070, 0.150), (.540, .400, .270), .060, "Suit_Leather")
    # dark side pockets with gold clasps + thruster sockets (mirror pair)
    side = MB()
    add_box(side, (.272, -0.085, .150), (.032, .190, .160), .016, "Suit_Dark")
    add_cyl(side, (.215, -0.070, .268), (.345, -0.070, .268), .083, .083, 8, "Suit_Steel")
    # v4: pocket flap rbox + gold clasp stud
    add_rbox(side, (.285, -0.020, .150), (.030, .070, .150), .012, "Suit_Leather", seg=2)
    add_stud(side, (.300, -0.020, .150), (1.0, 0.0, 0.0), .016, .010, "Suit_Gold",
             seg=10, rings=3)
    mb.add_mirror_pair(side)
    # rolled serape blanket on top: cream roll with red bands + gold piping
    add_cyl(mb, (-.255, .135, .150), (.255, .135, .150), .076, .076, 16, "Suit_Felt")
    for x in (-.155, .155):
        add_cyl(mb, (x - .032, .135, .150), (x + .032, .135, .150), .081, .081, 12, "Suit_Red")
    for x in (-.112, .112, -.198, .198):
        add_cyl(mb, (x - .011, .135, .150), (x + .011, .135, .150), .083, .083, 12, "Suit_Gold")
    # v4: twisted cream blanket braid wrapped around the roll (between the bands)
    add_helix(mb, (-.240, .135, .150), (.240, .135, .150), .0775, .009, "Suit_Felt",
              turns=7, strands=3, samples=150, seg=6)
    # soft cream fold ridges where the blanket layers wrap over each other
    for x in (-.060, .060):
        add_torus(mb, (x, .135, .150), .0765, .010, 14, 4, "Suit_Felt", Rz=90)
    # spiral roll ends: gold rim, dark recess, cream core, gold hub (mirror pair)
    end = MB()
    for (x0, x1, r, n, mat) in (
        (.250, .268, .078, 12, "Suit_Gold"), (.264, .273, .058, 10, "Suit_Dark"),
        (.270, .280, .038, 8, "Suit_Felt"), (.277, .286, .017, 6, "Suit_Gold"),
    ):
        add_cyl(end, (x0, .135, .150), (x1, .135, .150), r, r, n, mat)
    # v4: 12 small gold beads on the spiral rim + gold dome hub
    for k in range(12):
        a = 2.0 * math.pi * k / 12
        add_stud(end, (.266, .135 + .068 * math.sin(a), .150 + .068 * math.cos(a)),
                 (1.0, 0.0, 0.0), .009, .007, "Suit_Gold", seg=8, rings=2)
    mb.add_mirror_pair(end)
    # red rear panel with gold grille bars
    add_box(mb, (0, -0.055, .288), (.300, .210, .050), .030, "Suit_Red")
    for y in (-.108, -.053, .002):
        add_box(mb, (0, y, .316), (.205, .028, .032), .011, "Suit_Gold")
    # v4: steel screw studs on the grille bars + gold stitch studs around the rear panel
    for y in (-.108, -.053, .002):
        for sx in (-0.072, 0.072):
            add_stud(mb, (sx, y, .332), (0.0, 0.0, 1.0), .010, .007, "Suit_Steel",
                     seg=8, rings=2)
    for sy in (-0.130, 0.020):
        for sx in (-0.118, -0.040, 0.040, 0.118):
            add_stud(mb, (sx, sy, .313), (0.0, 0.0, 1.0), .009, .006, "Suit_Gold",
                     seg=8, rings=2)
    # lower steel exhaust pipes (mirror pair)
    pipe = MB()
    add_cyl(pipe, (.115, -.305, .205), (.115, -.235, .205), .052, .052, 8, "Suit_Steel")
    add_cyl(pipe, (.115, -.322, .205), (.115, -.298, .205), .064, .064, 8, "Suit_Dark")
    add_torus(pipe, (.115, -.300, .205), .058, .008, 40, 6, "Suit_Gold", raw=True)
    add_torus(pipe, (.115, -.240, .205), .052, .007, 40, 6, "Suit_Gold", raw=True)
    mb.add_mirror_pair(pipe)
    return mb


def build_thruster_L():
    # pivot world (0.30, 1.76, 0.555); nozzle points down, back and outward
    mb = MB()
    d = Vector((0.10, -0.92, 0.40)).normalized()

    def P(s):
        return tuple(d * s)

    add_cyl(mb, P(-0.020), P(0.040), .078, .078, 12, "Suit_Steel")
    add_cyl(mb, P(0.025), P(0.150), .094, .100, 16, "Suit_Red")
    add_cyl(mb, P(0.132), P(0.188), .108, .108, 16, "Suit_Gold")
    add_cyl(mb, P(0.175), P(0.245), .100, .108, 16, "Suit_Red")
    # flared steel bell + gold nozzle ring, dark inner ring and recessed glow disc
    add_cyl(mb, P(0.238), P(0.296), .104, .134, 16, "Suit_Steel")
    add_cyl(mb, P(0.288), P(0.326), .140, .153, 16, "Suit_Gold")
    add_cyl(mb, P(0.318), P(0.336), .124, .124, 16, "Suit_Dark")
    add_cyl(mb, P(0.330), P(0.348), .100, .100, 16, "Suit_Thruster")
    # gold rivets around the red pod's gold band
    u = Vector((0.0, 0.0, 1.0)).cross(d)
    if u.length < 1e-5:
        u = Vector((1.0, 0.0, 0.0))
    u.normalize()
    v = d.cross(u).normalized()
    for k in range(12):
        a = math.radians(30 * k + 15)
        rdir = u * math.cos(a) + v * math.sin(a)
        add_cyl(mb, tuple(d * 0.160 + rdir * 0.100), tuple(d * 0.160 + rdir * 0.120),
                .016, .013, 6, "Suit_Steel")
    # v4: 12 gold nozzle fins around the flared bell + steel bolt studs on the gold ring
    for k in range(16):
        a = math.radians(22.5 * k)
        rdir = (u * math.cos(a) + v * math.sin(a)).normalized()
        tdir = d.cross(rdir).normalized()
        Rf = Matrix((rdir, tdir, d)).transposed()
        add_box(mb, tuple(d * 0.266 + rdir * 0.132), (.052, .012, .040), .004,
                "Suit_Gold", Rf, seg=1)
    for k in range(16):
        a = math.radians(22.5 * k + 11.25)
        rdir = u * math.cos(a) + v * math.sin(a)
        add_stud(mb, tuple(d * 0.307 + rdir * 0.150), tuple(rdir), .012, .008,
                 "Suit_Steel", seg=8, rings=2)
    # v4: rope rings in gold around the red pod (above and below the gold band)
    for (s, rr) in ((0.060, 0.096), (0.215, 0.112)):
        pts = []
        base = d * s
        for i in range(56):
            th = 2.0 * math.pi * i / 56
            pts.append(tuple(base + (u * math.cos(th) + v * math.sin(th)) * rr))
        add_sweep(mb, pts, .010, "Suit_Gold", seg=6, closed=True)
    return mb


def build_neck():
    # pivot world (0, 1.985, 0)
    mb = MB()
    add_cyl(mb, (0, -0.030, 0), (0, 0.100, 0), .108, .102, 10, "Suit_Dark")
    add_cyl(mb, (0, 0.044, 0), (0, 0.066, 0), .124, .124, 10, "Suit_Steel")
    # v4: ribbed rings on the dark neck + steel collar
    add_torus(mb, (0, 0.012, 0), .110, .008, 48, 6, "Suit_Steel", raw=True)
    add_torus(mb, (0, 0.084, 0), .105, .008, 48, 6, "Suit_Steel", raw=True)
    add_torus(mb, (0, 0.056, 0), .127, .007, 48, 6, "Suit_Gold", raw=True)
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
    # 2) bronze-tan faceplate mask: smooth oval loft (18 sides) replacing the old octagon
    face_specs = [
        (0.010, .072, .078, -.084),
        (0.038, .128, .106, -.092),
        (0.080, .160, .123, -.095),
        (0.135, .176, .131, -.096),
        (0.200, .182, .136, -.094),
        (0.262, .177, .133, -.091),
        (0.318, .158, .124, -.086),
        (0.358, .124, .104, -.078),
        (0.382, .076, .066, -.072),
    ]
    add_loft(mb, [oval_ring_y(y, rx, rz, 36, cz=cz) for (y, rx, rz, cz) in face_specs],
             "Suit_Skin", smooth=True)
    # dark eye sockets: smooth flattened ellipsoids hugging the face curvature (mirror pair)
    sock = MB()
    add_ico(sock, (0.096, 0.232, -0.199), 1.0, 3, "Suit_Dark",
            scale=(.089, .085, .041), R=rot("Y", -16))
    mb.add_mirror_pair(sock)
    # bold black eyebrows as thick rounded arched tubes (inner ends lower, friendly hero)
    brow = MB()
    brow_ctrl = [
        (0.026, 0.326, -0.250), (0.066, 0.348, -0.253), (0.112, 0.360, -0.244),
        (0.154, 0.352, -0.225), (0.186, 0.334, -0.198),
    ]
    add_curve_tube(brow, brow_ctrl, 0.042, 0.026, 0.042, 0.024, "Suit_Dark", seg=10, samples=11, bulge=0.012)
    # v4: brow hair strands (relief grooves)
    for dy in (-0.011, 0.011):
        add_sweep(brow, curve_points([(x, y + dy, z - 0.016) for (x, y, z) in brow_ctrl], samples=24),
                  .0065, "Suit_Dark", seg=6)
    mb.add_mirror_pair(brow)
    # forehead hair fringe / bangs under the hat brim
    add_box(mb, (-0.125, 0.360, -.195), (.112, .075, .066), .028, "Suit_Dark", rot("Z", 14))
    add_box(mb, (0.0, 0.365, -.212), (.100, .068, .068), .026, "Suit_Dark", rot("Z", -5))
    add_box(mb, (0.125, 0.360, -.195), (.112, .075, .066), .028, "Suit_Dark", rot("Z", -14))
    # v4: extra temple fringe locks + centre wisp
    add_box(mb, (-0.186, 0.344, -.160), (.070, .068, .060), .022, "Suit_Dark", rot("Z", 24))
    add_box(mb, (0.186, 0.344, -.160), (.070, .068, .060), .022, "Suit_Dark", rot("Z", -24))
    add_box(mb, (-0.062, 0.368, -.228), (.055, .060, .050), .018, "Suit_Dark", rot("Z", 8))
    add_box(mb, (0.062, 0.368, -.228), (.055, .060, .050), .018, "Suit_Dark", rot("Z", -8))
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
    add_ico(mb, (0, 0.192, -.238), .044, 3, "Suit_Skin", scale=(.82, 1.18, .95))
    # 4) bold charro mustache: black handlebar halves with gold curled tips
    must = MB()
    pts = [
        (0.020, 0.136, -.262), (0.086, 0.120, -.266),
        (0.152, 0.124, -.255), (0.208, 0.154, -.236),
        (0.242, 0.198, -.216),
    ]
    add_tube(must, pts[0:4], [.064, .060, .052, .040], [.052, .050, .044, .036], "Suit_Dark", seg=10)
    add_tube(must, [pts[2], pts[3], pts[4]], [.048, .040, .020], [.042, .036, .020], "Suit_Dark", seg=10)
    # v4: combed hair strands along the mustache (relief grooves)
    for dy in (-0.022, -0.011, 0.0, 0.011, 0.022):
        add_sweep(must, curve_points([(x, y + dy, z - 0.020) for (x, y, z) in pts[0:4]], samples=24),
                  .0062, "Suit_Dark", seg=6)
    # gold curled tip cap over the last segment
    gold_ctrl = [pts[3], (0.226, 0.178, -.226), pts[4]]
    add_tube(must, gold_ctrl, [.044, .034, .014], [.038, .030, .014], "Suit_Gold", seg=10)
    for dy in (-0.010, 0.0, 0.010):
        add_sweep(must, curve_points([(x, y + dy, z - 0.015) for (x, y, z) in gold_ctrl], samples=18),
                  .0042, "Suit_Gold", seg=6)
    mb.add_mirror_pair(must)
    add_ico(mb, (0, 0.137, -.273), .028, 1, "Suit_Gold", scale=(1.15, .9, .8))
    add_torus(mb, (0, 0.137, -.290), .027, .006, 24, 6, "Suit_Gold", Rx=90.0, raw=True)
    # 5) friendly robot smile under the mustache: curved dark mouth arc + cream teeth
    add_curve_tube(mb, [
        (-0.088, 0.093, -0.204), (-0.052, 0.073, -0.220), (0.0, 0.064, -0.226),
        (0.052, 0.073, -0.220), (0.088, 0.093, -0.204),
    ], 0.024, 0.024, 0.030, 0.030, "Suit_Dark", seg=8, samples=11, bulge=0.024)
    # v4: smile-corner dimple creases
    for sx_ in (-1.0, 1.0):
        add_sweep(mb, curve_points([
            (sx_ * 0.086, 0.096, -0.204), (sx_ * 0.100, 0.100, -0.194),
            (sx_ * 0.110, 0.110, -0.180),
        ], samples=10), .0085, "Suit_Skin", seg=8)
    # v4: row of individual cream robot teeth along the smile arc
    for k in range(9):
        u = (k - 4) / 4.0
        tx_ = u * .060
        ty_ = .066 + .020 * u * u
        tz_ = -.250 + .014 * u * u
        add_box(mb, (tx_, ty_, tz_), (.0135, .026, .022), .005, "Suit_Felt",
                rot("Z", 33.0 * u), seg=2)
    add_box(mb, (0, 0.066, -.263), (.0045, .024, .012), .002, "Suit_Dark", seg=1)
    # 6) gold jaw-hinge conchos with steel pins + beaded rings at the cheeks
    jaw = MB()
    add_cyl(jaw, (0.158, 0.070, -.092), (0.186, 0.070, -.092), .040, .036, 10, "Suit_Gold")
    add_cyl(jaw, (0.184, 0.070, -.092), (0.196, 0.070, -.092), .019, .016, 8, "Suit_Steel")
    add_torus(jaw, (0.188, 0.070, -.092), .034, .005, 28, 6, "Suit_Gold", Rz=90.0, raw=True)
    for k in range(8):
        a = 2.0 * math.pi * k / 8 + 0.39
        add_stud(jaw, (0.186, 0.070 + .029 * math.sin(a), -.092 + .029 * math.cos(a)),
                 (1.0, 0.0, 0.0), .008, .006, "Suit_Gold", seg=8, rings=2)
    mb.add_mirror_pair(jaw)
    # 6b) v4: bronze upper eyelid arcs hugging the eye sockets (mirror pair)
    lid = MB()
    lid_pts = []
    for k in range(9):
        a = math.radians(152.0 - 130.0 * k / 8.0)
        lid_pts.append((0.096 + 0.079 * math.cos(a), 0.232 + 0.079 * math.sin(a),
                        -0.235 + 0.014 * (k / 8.0)))
    add_sweep(lid, lid_pts, .0105, "Suit_Skin", seg=8, caps=True)
    mb.add_mirror_pair(lid)
    # 6c) v4: sculpted hair strand relief following the hair shell (8 meridians)
    hair_shell = [(.085, .010), (.180, .050), (.216, .130), (.228, .235),
                  (.222, .330), (.185, .400), (.100, .435), (.020, .445)]

    def shell_r(yy):
        for (r0, y0), (r1, y1) in zip(hair_shell, hair_shell[1:]):
            if y0 <= yy <= y1:
                return r0 + (r1 - r0) * (yy - y0) / (y1 - y0)
        return hair_shell[-1][0]

    shell = MB()
    for adeg in (0.0, 19.0, 38.0, 57.0, 76.0, 95.0, 114.0, 133.0, 152.0, 171.0, 180.0,
                 -171.0, -152.0, -133.0, -114.0, -95.0, -76.0, -57.0, -38.0, -19.0):
        a = math.radians(adeg)
        pts_h = []
        for k in range(15):
            yy = 0.428 - (0.428 - 0.095) * k / 14.0
            rr = shell_r(yy) + 0.002
            pts_h.append((rr * math.cos(a), yy, 0.012 + rr * 0.93 * math.sin(a)))
        add_sweep(shell, pts_h, .011, "Suit_Dark", seg=6, caps=True)
    mb.absorb(shell)
    # 7) v4: sculpted hair strand grooves on the side locks and fringe
    hair = MB()
    add_sweep(hair, curve_points([
        (0.228, 0.392, -0.058), (0.244, 0.300, -0.070), (0.256, 0.200, -0.068),
        (0.262, 0.110, -0.058), (0.266, 0.032, -0.048),
    ], samples=26), .009, "Suit_Dark", seg=6)
    add_sweep(hair, curve_points([
        (0.280, 0.382, -0.036), (0.288, 0.290, -0.030), (0.296, 0.190, -0.028),
        (0.300, 0.100, -0.026),
    ], samples=22), .008, "Suit_Dark", seg=6)
    add_sweep(hair, curve_points([
        (0.040, 0.394, -0.246), (0.046, 0.368, -0.250), (0.052, 0.342, -0.244),
        (0.056, 0.322, -0.234),
    ], samples=16), .007, "Suit_Dark", seg=6)
    mb.add_mirror_pair(hair)
    return mb


def build_visor():
    # TWO BIG EXPRESSIVE HERO EYES (cyan-white glowing lenses, dark pupils, catchlights)
    # pivot world (0, 2.295, -0.215); front is -Z
    mb = MB()
    lens = MB()
    Rl = rot("Y", -10)
    c = Vector((0.096, 0.0, -0.030))
    # v4: high-subdivision smooth lenses (ico subdiv 5 = 5,120 tris each), subdiv-4 pupils
    add_ico(lens, tuple(c), 1.0, 2, "Suit_Visor", scale=(.066, .062, .026), R=Rl, extra=3)
    add_ico(lens, tuple(c + Rl @ Vector((-.002, -.006, -.023))), 1.0, 2, "Suit_Dark",
            scale=(.030, .039, .018), R=Rl, extra=2)
    # iris ring: thin glowing torus in front of the lens around the pupil (bright limbal ring)
    ring = MB()
    add_torus(ring, (0.0, 0.0, 0.0), 1.0, 0.007, 48, 6, "Suit_Visor", sx=.048, sz=.055,
              Rx=90.0, raw=True)
    ring.transform(Rl, tuple(c + Rl @ Vector((0.0, 0.0, -0.014))))
    lens.absorb(ring)
    add_ico(lens, tuple(c + Rl @ Vector((-.021, .019, -.036))), 1.0, 1, "Suit_Felt",
            scale=(.011, .013, .008), R=Rl, extra=2)
    add_ico(lens, tuple(c + Rl @ Vector((.012, -.012, -.035))), 1.0, 1, "Suit_Felt",
            scale=(.006, .007, .006), R=Rl, extra=1)
    add_ico(lens, tuple(c + Rl @ Vector((-.004, .034, -.032))), 1.0, 1, "Suit_Felt",
            scale=(.004, .004, .004), R=Rl, extra=1)
    mb.add_mirror_pair(lens)
    return mb


def build_crest_V():
    # THE SOMBRERO (crest_V keeps its name/pivot at the forehead: world (0, 2.445, -0.155)).
    # Hat axis sits at world (0, 2.460, -0.01), i.e. local (0, +0.015, +0.145) from the pivot.
    mb = MB()
    hat = MB()
    seg = 24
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
    # v4: braided gold ropes along the rolled brim edge and both hat-band edges
    add_rope(hat, (0, .084, 0), .662, .019, "Suit_Gold", strands=3, twists=84, maj=120,
             seg=8, sz=sz)
    add_rope(hat, (0, .056, 0), .262, .015, "Suit_Gold", strands=2, twists=64, maj=96,
             seg=6, sz=sz)
    add_rope(hat, (0, .144, 0), .249, .014, "Suit_Gold", strands=2, twists=60, maj=96,
             seg=6, sz=sz)
    # zigzag gold ribbon embroidered around the red hat band
    zz = []
    for k in range(48):
        ang = 2.0 * math.pi * k / 48
        yy = .100 + (.026 if (k % 2 == 0) else -.026)
        rr = .262 - (yy - .056) * .116
        zz.append((math.sin(ang) * rr, yy, -math.cos(ang) * rr * sz))
    add_sweep(hat, zz, .0065, "Suit_Gold", seg=8, closed=True)
    # felt weave / embossed ridge rings on the brim top and crown
    for (rr, yy) in ((.470, .022), (.540, .036), (.600, .060)):
        add_torus(hat, (0, yy, 0), rr, .0055, 96, 5, "Suit_Felt", sz=sz, raw=True)
    for (rr, yy) in ((.230, .105), (.214, .170), (.180, .225)):
        add_torus(hat, (0, yy, 0), rr, .0055, 72, 5, "Suit_Felt", sz=sz, raw=True)
    # braided rope ring along the inner brim line + gold diamond studs around the crown
    add_rope(hat, (0, .040, 0), .578, .012, "Suit_Gold", strands=2, twists=120, maj=96,
             seg=6, sz=sz)
    for k in range(8):
        a = 2.0 * math.pi * k / 8 + 0.2
        px, pz = .178 * math.sin(a), -.178 * math.cos(a) * sz
        add_box(hat, (px, .226, pz), (.030, .030, .022), .007, "Suit_Gold",
                rot("Y", -math.degrees(a)) @ rot("Z", 45), seg=1)
    for k in range(12):
        a = 2.0 * math.pi * k / 12
        px, pz = .244 * math.sin(a), -.244 * math.cos(a) * sz
        add_stud(hat, (px, .060, pz), (math.sin(a), 0.0, -math.cos(a)), .012, .008,
                 "Suit_Gold", seg=8, rings=2)
    # row of small gold beads just inside the brim edge and on the outer rolled edge
    for k in range(36):
        a = 2.0 * math.pi * k / 36
        px, pz = math.sin(a) * .578, -math.cos(a) * .578 * sz
        add_stud(hat, (px, .052, pz), (0.0, 1.0, 0.0), .011, .008, "Suit_Gold",
                 seg=8, rings=2)
    for k in range(24):
        a = 2.0 * math.pi * k / 24
        ca, sa = math.cos(a), math.sin(a)
        px, pz = .698 * ca, .698 * sz * sa
        nx, nz = ca, sa / sz
        nl = math.hypot(nx, nz)
        nx, nz = nx / nl, nz / nl
        add_stud(hat, (px, .042, pz), (nx, 0.0, nz), .017, .010, "Suit_Gold",
                 seg=8, rings=2)
    # gold diamond studs on the front of the red band
    for adeg in (-40.0, 0.0, 40.0):
        a = math.radians(adeg)
        x = math.sin(a) * .262
        z = -math.cos(a) * .262 * sz
        add_box(hat, (x, .100, z), (.048, .048, .034), .011, "Suit_Gold",
                rot("Y", -adeg) @ rot("Z", 45))
    # gold conchos with steel pins between the diamonds and around the sides/back of the band
    for adeg in (-140.0, -120.0, -100.0, -80.0, -60.0, -20.0, 20.0, 60.0, 80.0, 100.0, 120.0, 140.0):
        a = math.radians(adeg)
        add_cyl(hat, (math.sin(a) * .250, .100, -math.cos(a) * .250 * sz),
                (math.sin(a) * .282, .100, -math.cos(a) * .282 * sz),
                .028, .024, 8, "Suit_Gold")
        add_cyl(hat, (math.sin(a) * .280, .100, -math.cos(a) * .280 * sz),
                (math.sin(a) * .294, .100, -math.cos(a) * .294 * sz),
                .013, .011, 6, "Suit_Steel")
    hat.transform(Matrix.Identity(3), (0.0, 0.015, 0.145))
    mb.absorb(hat)
    return mb


def build_ear_L():
    # gold concho ear disc with steel centre + red stud; pivot world (0.232, 2.295, 0.015)
    mb = MB()
    add_cyl(mb, (-0.020, 0, 0), (0.066, 0, 0), .092, .092, 10, "Suit_Gold")
    add_cyl(mb, (0.062, 0, 0), (0.100, 0, 0), .056, .056, 8, "Suit_Steel")
    add_cyl(mb, (0.097, 0, 0), (0.116, 0, 0), .024, .024, 8, "Suit_Red")
    # v4: braided gold rope around the drum + beaded steel ring
    add_rope(mb, (0.004, 0.0, 0.0), R=.088, r=.010, mat="Suit_Gold", strands=2, twists=24,
             maj=56, seg=6, Rz=90.0)
    for k in range(10):
        a = 2.0 * math.pi * k / 10
        add_stud(mb, (0.098, 0.040 * math.sin(a), 0.040 * math.cos(a)), (1.0, 0.0, 0.0),
                 .009, .007, "Suit_Gold", seg=8, rings=2)
    return mb


def build_shoulder_L():
    # big round sombrero-concho shoulder disc; pivot world (0.63, 1.80, 0)
    mb = MB()
    add_cyl(mb, (-0.200, 0, 0), (-0.060, 0, 0), .105, .105, 12, "Suit_Dark")
    add_cyl(mb, (-0.095, 0, 0), (0.160, 0, 0), .235, .235, 16, "Suit_Felt")
    # red circlet band with gold piping
    add_cyl(mb, (0.004, 0, 0), (0.070, 0, 0), .2425, .2425, 16, "Suit_Red")
    add_cyl(mb, (-0.006, 0, 0), (0.012, 0, 0), .2455, .2455, 16, "Suit_Gold")
    add_cyl(mb, (0.062, 0, 0), (0.080, 0, 0), .2455, .2455, 16, "Suit_Gold")
    add_cyl(mb, (0.085, 0, 0), (0.168, 0, 0), .244, .244, 16, "Suit_Felt")
    # outer face: red ring, gold hub, small amber jewel
    add_cyl(mb, (0.164, 0, 0), (0.198, 0, 0), .166, .166, 14, "Suit_Red")
    add_cyl(mb, (0.194, 0, 0), (0.228, 0, 0), .082, .082, 12, "Suit_Gold")
    add_cyl(mb, (0.224, 0, 0), (0.248, 0, 0), .040, .040, 12, "Suit_Core")
    # gold concho studs around the red face ring (with steel pins)
    for k in range(8):
        a = math.radians(45 * k + 22.5)
        y, z = 0.128 * math.sin(a), 0.128 * math.cos(a)
        add_cyl(mb, (0.190, y, z), (0.210, y, z), .018, .015, 8, "Suit_Gold")
        add_cyl(mb, (0.208, y, z), (0.216, y, z), .008, .007, 6, "Suit_Steel", mult=1)
    # 12 small gold beads on the inner red face ring
    for k in range(12):
        a = math.radians(30 * k + 15)
        y, z = 0.103 * math.sin(a), 0.103 * math.cos(a)
        add_stud(mb, (0.197, y, z), (1.0, 0.0, 0.0), .010, .008, "Suit_Gold",
                 seg=8, rings=2)
    # gold rivets on the felt rim (8 around the rim)
    for k in range(8):
        a = math.radians(45 * k + 22.5)
        y, z = 0.205 * math.sin(a), 0.205 * math.cos(a)
        add_cyl(mb, (0.162, y, z), (0.190, y, z), .022, .020, 8, "Suit_Gold")
    # 32 gold beads around the felt rim outer face
    for k in range(32):
        a = math.radians(11.25 * k + 5.625)
        y, z = 0.223 * math.sin(a), 0.223 * math.cos(a)
        add_stud(mb, (0.166, y, z), (1.0, 0.0, 0.0), .011, .008, "Suit_Gold",
                 seg=8, rings=2)
    # v4: braided gold rope over the red circlet band + rope ring around the hub
    add_rope(mb, (0.038, 0.0, 0.0), R=.2445, r=.012, mat="Suit_Gold", strands=2, twists=56,
             maj=96, seg=6, Rz=90.0)
    add_rope(mb, (0.226, 0.0, 0.0), R=.084, r=.008, mat="Suit_Gold", strands=2, twists=24,
             maj=56, seg=6, Rz=90.0)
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
    # v4: gold braid dome studs on the plate + braided gold rope around the sleeve band
    for k in range(8):
        yy = -0.135 - 0.016 * k
        zz = 0.028 if (k % 2 == 0) else -0.028
        add_stud(mb, (0.132, yy, zz), (1.0, 0.0, 0.0), .010, .007, "Suit_Gold",
                 seg=8, rings=2)
    add_rope(mb, (0.0, -0.292, 0.0), R=.108, r=.011, mat="Suit_Gold", strands=2, twists=28,
             maj=80, seg=6, sz=1.05)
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
    # v4: corner gold rivets on the bracer, gold dots on the elbow ring, braided felt-cuff rope
    for sx in (-0.060, 0.060):
        for sy in (-0.038, 0.038):
            add_stud(mb, (0.035 + sx, -0.175 + sy, -0.187), (0.0, 0.0, -1.0),
                     .010, .007, "Suit_Gold", seg=8, rings=2)
    for k in range(8):
        a = math.radians(45 * k + 22.5)
        add_stud(mb, (0.134 * math.cos(a), -0.030, 0.134 * math.sin(a)),
                 (math.cos(a), 0.0, math.sin(a)), .010, .007, "Suit_Gold",
                 seg=8, rings=2)
    add_rope(mb, (0.0, -0.292, 0.0), R=.183, r=.011, mat="Suit_Gold", strands=2, twists=36,
             maj=96, seg=6, sz=.975)
    mb.rotate(RZ_ARM)
    return mb


def build_fist_L():
    # local origin = wrist pivot, arm frame tilted 20 deg outward (+X)
    # v3: chunky gauntlet fist - rounded palm block, 4 curled 3-segment fingers on the
    # front with a knuckle row + gold knuckle studs, smooth crease grooves, wrapping
    # 2-segment thumb, leather back-of-hand plate with gold diamond, gold cuff ring.
    mb = MB()
    # --- wrist: steel collar + gold cuff ring ---
    add_cyl(mb, (0, 0.020, 0), (0, -0.075, 0), .142, .142, 16, "Suit_Steel")
    add_cyl(mb, (0, -0.022, 0), (0, -0.068, 0), .154, .152, 18, "Suit_Gold")
    # --- palm / back-of-hand block ---
    add_rbox(mb, (0.005, -0.215, 0.040), (0.415, 0.375, 0.385), 0.105, "Suit_Felt", seg=4)
    # --- four curled fingers: knuckle / middle / tip segments ---
    f_ws = [0.088, 0.092, 0.088, 0.081]      # index .. pinky widths (inner -> outer)
    f_ty = [-0.095, -0.090, -0.100, -0.114]  # knuckle-row top y (pinky sits lower)
    f_s = [1.00, 1.03, 0.97, 0.88]           # finger length scale
    x = -0.1805
    for w, ty, s in zip(f_ws, f_ty, f_s):
        cx = x + w * 0.5
        x += w + 0.004
        L1, L2, L3 = 0.135 * s, 0.155 * s, 0.118 * s
        # knuckle / proximal segment (protrudes slightly forward at the top)
        ky = ty - L1 * 0.5
        add_rbox(mb, (cx, ky, -0.196), (w, L1, 0.128), 0.046, "Suit_Felt", seg=3)
        # gold knuckle stud + engraved ring base
        add_cyl(mb, (cx, ky, -0.248), (cx, ky, -0.270), .020, .016, 8, "Suit_Gold")
        add_torus(mb, (cx, ky, -0.256), .024, .005, 24, 6, "Suit_Gold", Rx=90.0, raw=True)
        # middle phalanx (separated from the knuckle by a 6 mm groove, slightly slimmer)
        my = ty - L1 - 0.006 - L2 * 0.5
        add_rbox(mb, (cx, my, -0.206), (w * 0.97, L2, 0.108), 0.046, "Suit_Felt", seg=3)
        # v4: two curved glove ribbing arcs hugging the rounded front of the middle phalanx
        for sy in (-1.0, 1.0):
            yy = my + sy * L2 * 0.20
            arc = []
            for k in range(9):
                a = math.radians(-60.0 + 15.0 * k)
                arc.append((cx + 0.0445 * math.sin(a), yy,
                            -0.206 - 0.0113 - 0.0445 * math.cos(a)))
            add_sweep(mb, arc, .0055, "Suit_Felt", seg=6)
        # fingertip segment, curled back under the palm + nail plate on its outer face
        tip_y = ty - L1 - 0.006 - L2 + 0.003
        Rt = rot("X", 105)
        tip_c = Vector((cx, tip_y, -0.200))
        add_rbox(mb, tuple(tip_c), (w * 0.94, L3, 0.100), 0.044, "Suit_Felt",
                 Rt, seg=3)
        # curved nail-fold crease arc hugging the curled tip
        nail_arc = []
        for k in range(7):
            a = math.radians(-38.0 + 76.0 * k / 6.0)
            nail_arc.append(tuple(tip_c + Rt @ Vector((0.0445 * math.sin(a),
                                                       L3 * 0.16,
                                                       0.006 + 0.0445 * math.cos(a)))))
        add_sweep(mb, nail_arc, .0045, "Suit_Felt", seg=6)
    # --- thumb: thenar bulge + 2 chunky segments wrapping over the index finger ---
    add_rbox(mb, (-0.182, -0.165, -0.078), (0.125, 0.185, 0.180), 0.060, "Suit_Felt", seg=3)
    tp0 = (-0.214, -0.120, -0.150)
    tp1 = (-0.172, -0.184, -0.236)
    tp1b = (-0.158, -0.194, -0.246)
    tp2 = (-0.082, -0.222, -0.270)
    add_rbox_between(mb, tp0, tp1, 0.114, 0.108, 0.050, "Suit_Felt", pad=0.026, seg=3)
    add_rbox_between(mb, tp1b, tp2, 0.104, 0.094, 0.045, "Suit_Felt", pad=0.042, seg=3)
    # thumbnail plate on the distal thumb segment
    td = Vector(tp2) - Vector(tp1b)
    tL = td.length
    tx = td.normalized()
    tz = (Vector((0.0, 0.0, -1.0)) - tx * Vector((0.0, 0.0, -1.0)).dot(tx)).normalized()
    ty_ = tz.cross(tx)
    Rt2 = Matrix((tx, ty_, tz)).transposed()
    thumb_mid = (Vector(tp1b) + Vector(tp2)) * 0.5
    nail_t = []
    for k in range(7):
        b = math.radians(-36.0 + 72.0 * k / 6.0)
        nail_t.append(tuple(thumb_mid + Rt2 @ Vector((tL * 0.18,
                                                      0.0465 * math.sin(b),
                                                      0.002 + 0.0465 * math.cos(b)))))
    add_sweep(mb, nail_t, .0045, "Suit_Felt", seg=6)
    # --- back-of-hand leather plate + gold diamond + 2 gold conchos ---
    add_rbox(mb, (0.212, -0.205, 0.040), (0.058, 0.230, 0.190), 0.026, "Suit_Leather", seg=3)
    add_box(mb, (0.244, -0.205, 0.040), (.026, .080, .080), .011, "Suit_Gold", rot("X", 45))
    add_box(mb, (0.258, -0.205, 0.040), (.014, .040, .040), .007, "Suit_Steel", rot("X", 45))
    for yy in (-0.288, -0.122):
        add_cyl(mb, (0.238, yy, 0.040), (0.250, yy, 0.040), .018, .015, 8, "Suit_Gold")
    # gold stitch studs around the leather plate border
    for sy, sz in ((.080, .068), (-.080, .068), (.080, -.068), (-.080, -.068),
                   (.040, .068), (0.0, .068), (-.040, .068),
                   (.040, -.068), (0.0, -.068), (-.040, -.068),
                   (.082, 0.0), (-.082, 0.0)):
        add_stud(mb, (0.240, -0.205 + sy, 0.040 + sz), (1.0, 0.0, 0.0),
                 .009, .006, "Suit_Gold", seg=8, rings=2)
    # v4: braided gold rope over the wrist cuff + ribbed steel collar rings
    add_rope(mb, (0.0, -0.048, 0.0), R=.155, r=.010, mat="Suit_Gold", strands=2, twists=30,
             maj=96, seg=6)
    add_torus(mb, (0.0, -0.004, 0.0), .145, .006, 48, 6, "Suit_Steel", raw=True)
    add_torus(mb, (0.0, -0.072, 0.0), .145, .006, 48, 6, "Suit_Steel", raw=True)
    for k in range(8):
        a = 2.0 * math.pi * k / 8 + 0.2
        add_stud(mb, (.145 * math.cos(a), -0.004, .145 * math.sin(a)),
                 (math.cos(a), 0.0, math.sin(a)), .010, .007, "Suit_Steel",
                 seg=8, rings=2)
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
    # v4: gold rope around the knee band + studs on the stripe/strap + diamond inlay
    add_rope(mb, (0, -.436, 0), .147, .011, "Suit_Gold", strands=2, twists=32, maj=88,
             seg=6, sz=1.02)
    for k in range(6):
        yy = -0.175 - 0.030 * k
        add_stud(mb, (0.174, yy, 0.020), (1.0, 0.0, 0.0), .010, .007, "Suit_Gold",
                 seg=8, rings=2)
    add_stud(mb, (0.178, -0.091, 0.0), (1.0, 0.0, 0.0), .013, .009, "Suit_Gold",
             seg=8, rings=2)
    add_box(mb, (0.0, -0.235, -.170), (.032, .032, .014), .006, "Suit_Steel", rot("Z", 45))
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
    # v4: knee-concho rings + bead ring on the leather pad, corner studs on the shin plate
    add_torus(mb, (0, -0.005, -.213), .086, .006, 40, 6, "Suit_Gold", Rx=90.0, raw=True)
    add_torus(mb, (0, -0.005, -.242), .034, .005, 28, 6, "Suit_Gold", Rx=90.0, raw=True)
    for k in range(8):
        a = 2.0 * math.pi * k / 8 + 0.39
        add_stud(mb, (.071 * math.sin(a), -0.005 + .071 * math.cos(a), -.213),
                 (0.0, 0.0, -1.0), .010, .007, "Suit_Gold", seg=8, rings=2)
    for sx in (-0.064, 0.064):
        for sy in (-0.130, -0.225, -0.320):
            add_stud(mb, (sx, sy, -.207), (0.0, 0.0, -1.0), .010, .007, "Suit_Gold",
                     seg=8, rings=2)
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
    add_torus(mb, (0, -0.056, -.385), .046, .007, 40, 6, "Suit_Steel", raw=True)
    add_stud(mb, (0, -0.026, -.385), (0.0, 1.0, 0.0), .020, .012, "Suit_Gold",
             seg=12, rings=3)
    add_box(mb, (0, .012, -.155), (.320, .035, .085), .014, "Suit_Leather", rot("X", -25))
    # v4: dark sole side lugs (tread blocks)
    for sx_ in (-0.204, 0.204):
        for zz_ in (0.150, 0.060, -0.030, -0.140):
            add_box(mb, (sx_, -0.170, zz_), (.032, .050, .060), .010, "Suit_Dark", seg=1)
    # v4: gold studs on the instep strap + braided gold rope around the boot cuff
    Rs = rot("X", -25)
    for sx_ in (-0.110, -0.040, 0.040, 0.110):
        ps = Vector((sx_, 0.012, -0.155)) + Rs @ Vector((0.0, 0.018, 0.0))
        ns = Rs @ Vector((0.0, 1.0, 0.0))
        add_stud(mb, tuple(ps), tuple(ns), .011, .008, "Suit_Gold", seg=8, rings=2)
    add_rope(mb, (0, 0.112, 0.005), .179, .011, "Suit_Gold", strands=2, twists=36,
             maj=96, seg=6, sz=.98)
    # v4: gold beads around the cuff rim
    for k in range(12):
        a = 2.0 * math.pi * k / 12
        nx_, nz_ = math.cos(a), math.sin(a)
        add_stud(mb, (.176 * nx_, 0.060, 0.005 + .170 * nz_), (nx_, 0.0, nz_),
                 .011, .008, "Suit_Gold", seg=8, rings=2)
    # gold toe guard strip across the front of the leather toe cap + toe-cap studs
    add_box(mb, (0, -0.070, -.428), (.165, .024, .072), .009, "Suit_Gold", rot("X", -24))
    for sx_ in (-0.105, 0.0, 0.105):
        add_stud(mb, (sx_, -0.046, -.300), (0.0, 1.0, 0.0), .011, .008, "Suit_Gold",
                 seg=8, rings=2)
    for sx_ in (-0.135, -0.068, 0.068, 0.135):
        add_stud(mb, (sx_, -0.050, -.345), (0.0, 1.0, 0.0), .009, .007, "Suit_Gold",
                 seg=8, rings=2)
    # heel counter beads on the spur band
    for sy_ in (-0.115, 0.115):
        add_stud(mb, (sy_, -0.048, .204), (0.0, 0.0, 1.0), .011, .008, "Suit_Steel",
                 seg=8, rings=2)
    # vaquero spur: gold heel band + neck + rowel (gold star disc with steel hub and studs)
    add_box(mb, (0, -0.048, .188), (.270, .044, .030), .012, "Suit_Gold")
    add_box(mb, (0, -0.048, .224), (.030, .028, .062), .010, "Suit_Gold")
    add_cyl(mb, (-0.011, -0.048, .264), (0.011, -0.048, .264), .050, .050, 12, "Suit_Gold")
    add_cyl(mb, (-0.018, -0.048, .264), (0.018, -0.048, .264), .020, .020, 8, "Suit_Steel")
    for k in range(6):
        a = math.radians(60 * k)
        sy, sz = -0.048 + 0.040 * math.sin(a), .264 + 0.040 * math.cos(a)
        add_cyl(mb, (-0.018, sy, sz), (0.018, sy, sz), .013, .013, 6, "Suit_Gold")
    # v4: rowel rope ring + 8 spur teeth + heel-band studs
    add_torus(mb, (0, -0.048, .264), .050, .008, 40, 6, "Suit_Gold", Rz=90.0, raw=True)
    for k in range(8):
        a = 2.0 * math.pi * k / 8 + 0.39
        ny, nz = math.sin(a), math.cos(a)
        add_stud(mb, (0.0, -0.048 + .052 * ny, .264 + .052 * nz), (0.0, ny, nz),
                 .011, .010, "Suit_Gold", seg=8, rings=2)
    for sx_ in (-0.095, 0.0, 0.095):
        add_stud(mb, (sx_, -0.048, .203), (0.0, 0.0, 1.0), .011, .008, "Suit_Gold",
                 seg=8, rings=2)
    # slightly oversized boots (chunky toy proportions): widen X 7%, lengthen Z 5%
    mb.verts = [(x * 1.07, y, z * 1.05) for (x, y, z) in mb.verts]
    return mb


def build_thruster_foot_L():
    # pivot world (0.28, 0.045, -0.08); local y -0.045..0 = world y 0..0.045
    mb = MB()
    add_cyl(mb, (0, -0.040, 0), (0, 0.006, 0), .106, .106, 12, "Suit_Dark")
    add_cyl(mb, (0, -0.030, 0), (0, -0.012, 0), .108, .108, 8, "Suit_Gold")
    add_cyl(mb, (0, -0.045, 0), (0, 0.000, 0), .086, .086, 12, "Suit_Thruster")
    # v4: gold bezel rings + 8 bezel bolts around the glow disc
    add_torus(mb, (0, -0.038, 0), .094, .006, 48, 6, "Suit_Gold", raw=True)
    add_torus(mb, (0, -0.011, 0), .096, .005, 48, 6, "Suit_Steel", raw=True)
    for k in range(8):
        a = 2.0 * math.pi * k / 8
        add_stud(mb, (.095 * math.cos(a), -0.022, .095 * math.sin(a)),
                 (math.cos(a), 0.0, math.sin(a)), .010, .007, "Suit_Gold",
                 seg=8, rings=2)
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
    tri_smooth = []
    for f, mi, sm in zip(mb.faces, mb.mats, mb.smooth):
        for k in range(1, len(f) - 1):
            tris.append((f[0], f[k], f[k + 1]))
            tri_mats.append(mi)
            tri_smooth.append(sm)
    verts_b = [g2b(v) for v in mb.verts]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts_b, [], tris)
    mesh.update()
    used = sorted(set(tri_mats))
    remap = {g: i for i, g in enumerate(used)}
    for g in used:
        mesh.materials.append(mats[g])
    for poly, g, sm in zip(mesh.polygons, tri_mats, tri_smooth):
        poly.material_index = remap[g]
        poly.use_smooth = sm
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

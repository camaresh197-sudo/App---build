"""Build the sunset stadium set piece for "The Pillar of Jeff" (deterministic).

Run headless (from the repo root):
  & 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' -b --factory-startup -P tools/pillar_arena/build_arena.py

Outputs:
  godot/hula/art/pillar_arena.glb   - one mesh node per palette key (Godot coords: +Y up, metres)
  godot/hula/art/pillar_arena.json  - palette: {"nodes": {"<mesh node>": {"color": "#rrggbb", "kind": "..."}}}
  tools/pillar_arena/build_stats.json

Authoring space in this file is already GODOT space (X, Y up, Z); every vertex list is
written as (gx, gy, gz) and then rotated +90 deg about X in Blender.  glTF export maps
that straight back to Godot (x, y, z), so an imported node has identity transform and
baked Godot-space geometry.  Nothing with Y > 0.3 exists inside radius 21 m; the big
rings start at radius >= 33.3 m.
"""
import bpy
import bmesh
import json
import math
import os
import random
import time
from mathutils import Matrix

TAU = math.tau
PI = math.pi
D2R = math.pi / 180.0

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_GLB = os.path.join(ROOT, "godot", "hula", "art", "pillar_arena.glb")
OUT_JSON = os.path.join(ROOT, "godot", "hula", "art", "pillar_arena.json")
OUT_STATS = os.path.join(HERE, "build_stats.json")

# ---------------------------------------------------------------------------
# palette (this is written verbatim to pillar_arena.json)
# ---------------------------------------------------------------------------
NODE_SPECS = [
    # name,              colour,    kind
    ("plaza_ground",    "#0f1826", "lit"),
    ("floor_field",     "#1b3440", "lit"),
    ("floor_rings",     "#2f5f70", "lit"),
    ("floor_emblem",    "#14182e", "lit"),
    ("pit_hazard",      "#ffd23a", "glow"),
    ("floor_markings",  "#3f7d8f", "lit"),
    ("stands_lower",    "#2a2150", "lit"),
    ("stands_aisles",   "#3a3a70", "lit"),
    ("stand_neon",      "#ff5fae", "neon"),
    ("stand_neon_b",    "#3bd6ff", "neon"),
    ("ad_boards",       "#ff5fae", "glow"),
    ("ad_boards_b",     "#3bd6ff", "glow"),
    ("ad_boards_c",     "#ffd23a", "glow"),
    ("crowd_a",         "#7e5bb0", "lit"),
    ("crowd_b",         "#4a7fc4", "lit"),
    ("crowd_c",         "#c26a7a", "lit"),
    ("crowd_heads",     "#f0c3a2", "lit"),
    ("stands_upper",    "#232752", "lit"),
    ("upper_rail",      "#4a4b86", "lit"),
    ("banners",         "#ff6aa8", "glow"),
    ("banners_b",       "#3bd6ff", "glow"),
    ("roof_ring",       "#1e2444", "lit"),
    ("roof_ribs",       "#343a66", "lit"),
    ("roof_neon",       "#ff4fa8", "neon"),
    ("tower_steel",     "#272d58", "lit"),
    ("light_lamps",     "#fff4c8", "sky"),
    ("tower_neon",      "#3bd6ff", "neon"),
    ("gate_arches",     "#2f2860", "lit"),
    ("gate_neon",       "#3bd6ff", "neon"),
    ("jumbotron",       "#121830", "lit"),
    ("jumbo_screen",    "#3bd6ff", "sky"),
    ("jumbo_screen_b",  "#ff5fae", "sky"),
    ("jumbo_screen_c",  "#ffd23a", "sky"),
    ("mesas_far",       "#3f316b", "lit"),
    ("mesas_near",      "#235254", "lit"),
]
NODE_COLOR = {n: c for n, c, _ in NODE_SPECS}
NODE_KIND = {n: k for n, _, k in NODE_SPECS}
PALETTE = {"nodes": {n: {"color": c, "kind": k} for n, c, k in NODE_SPECS}}

# ---------------------------------------------------------------------------
# small vector helpers (plain tuples, Godot coords)
# ---------------------------------------------------------------------------
def vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vmul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def vdot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vcross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def vlen(a):
    return math.sqrt(vdot(a, a))


def vnorm(a):
    l = vlen(a)
    return (a[0] / l, a[1] / l, a[2] / l) if l > 1e-12 else (0.0, 0.0, 0.0)


UP = (0.0, 1.0, 0.0)


def frame(a):
    """radial outward u, tangent t (left/right for someone facing the centre), up."""
    sa, ca = math.sin(a), math.cos(a)
    return (sa, 0.0, ca), (ca, 0.0, -sa), UP


def frame_point(origin, ex, ey, ez, lx, ly, lz):
    return (origin[0] + ex[0] * lx + ey[0] * ly + ez[0] * lz,
            origin[1] + ex[1] * lx + ey[1] * ly + ez[1] * lz,
            origin[2] + ex[2] * lx + ey[2] * ly + ez[2] * lz)


# ---------------------------------------------------------------------------
# mesh builder + primitives
# ---------------------------------------------------------------------------
class MB:
    __slots__ = ("name", "v", "f")

    def __init__(self, name):
        self.name = name
        self.v = []
        self.f = []


BUILDERS = {}


def get(name):
    if name not in BUILDERS:
        BUILDERS[name] = MB(name)
    return BUILDERS[name]


def add_box_axes(mb, center, sx, sy, sz, ex=(1, 0, 0), ey=(0, 1, 0), ez=(0, 0, 1)):
    cx, cy, cz = center
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    base = len(mb.v)
    for dz in (-hz, hz):
        for dy, dx in ((-hy, -hx), (-hy, hx), (hy, hx), (hy, -hx)):
            mb.v.append((cx + ex[0] * dx + ey[0] * dy + ez[0] * dz,
                         cy + ex[1] * dx + ey[1] * dy + ez[1] * dz,
                         cz + ex[2] * dx + ey[2] * dy + ez[2] * dz))
    for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)):
        mb.f.append(tuple(base + i for i in f))


def add_box(mb, center, sx, sy, sz):
    add_box_axes(mb, center, sx, sy, sz)


def add_beam(mb, p1, p2, w, d=None, up_hint=None):
    dvec = vsub(p2, p1)
    length = vlen(dvec)
    if length < 1e-9:
        return
    ez = vmul(dvec, 1.0 / length)
    hint = up_hint if up_hint is not None else UP
    if abs(vdot(ez, hint)) > 0.95:
        hint = (1.0, 0.0, 0.0) if abs(ez[0]) < 0.9 else (0.0, 0.0, 1.0)
    ex = vnorm(vcross(hint, ez))
    ey = vcross(ez, ex)
    add_box_axes(mb, vmul(vadd(p1, p2), 0.5), w, d if d is not None else w, length, ex, ey, ez)


def ring_sector(mb, profile, a0, a1, steps, closed=False):
    """Extrude a (r, y) polygon around the Y axis between a0 and a1.

    Angle convention: angle 0 = +Z, increasing toward +X.  closed=True makes a full
    closed loop (no end caps; steps are all around).  closed=False adds end-cap
    polygons, so every piece is a closed manifold for normal recalculation.
    """
    n = len(profile)
    base = len(mb.v)
    if closed:
        for j in range(steps):
            a = a0 + (a1 - a0) * j / steps
            sa, ca = math.sin(a), math.cos(a)
            for r, y in profile:
                mb.v.append((r * sa, y, r * ca))
        for j in range(steps):
            j2 = (j + 1) % steps
            for i in range(n):
                i2 = (i + 1) % n
                mb.f.append((base + j * n + i, base + j * n + i2,
                             base + j2 * n + i2, base + j2 * n + i))
    else:
        for j in range(steps + 1):
            a = a0 + (a1 - a0) * j / steps
            sa, ca = math.sin(a), math.cos(a)
            for r, y in profile:
                mb.v.append((r * sa, y, r * ca))
        for j in range(steps):
            for i in range(n):
                i2 = (i + 1) % n
                mb.f.append((base + j * n + i, base + j * n + i2,
                             base + (j + 1) * n + i2, base + (j + 1) * n + i))
        mb.f.append(tuple(base + i for i in range(n)))
        mb.f.append(tuple(base + steps * n + i for i in reversed(range(n))))


def annulus(mb, r_in, r_out, y0, y1, steps, a0=0.0, a1=TAU, arc=False):
    ring_sector(mb, [(r_in, y0), (r_out, y0), (r_out, y1), (r_in, y1)], a0, a1, steps, closed=not arc)


def disc_solid(mb, r, y0, y1, steps):
    base = len(mb.v)
    for j in range(steps):
        a = TAU * j / steps
        sa, ca = math.sin(a), math.cos(a)
        mb.v.append((r * sa, y0, r * ca))
        mb.v.append((r * sa, y1, r * ca))
    cb = len(mb.v)
    mb.v.append((0.0, y0, 0.0))
    ct = len(mb.v)
    mb.v.append((0.0, y1, 0.0))
    for j in range(steps):
        j2 = (j + 1) % steps
        b0, t0 = base + 2 * j, base + 2 * j + 1
        b1, t1 = base + 2 * j2, base + 2 * j2 + 1
        mb.f.append((ct, t0, t1))
        mb.f.append((cb, b1, b0))
        mb.f.append((b0, b1, t1, t0))


def add_bipyramid(mb, c, rx, ry, rz, sides=6, rot=0.0):
    base = len(mb.v)
    for i in range(sides):
        a = rot + TAU * i / sides
        mb.v.append((c[0] + rx * math.cos(a), c[1], c[2] + rz * math.sin(a)))
    top = len(mb.v)
    mb.v.append((c[0], c[1] + ry, c[2]))
    bot = len(mb.v)
    mb.v.append((c[0], c[1] - ry, c[2]))
    for i in range(sides):
        j = (i + 1) % sides
        mb.f.append((base + i, base + j, top))
        mb.f.append((base + j, base + i, bot))


def add_tri_prism_floor(mb, p0, p1, p2, y0, y1):
    """Flat triangular prism on the floor; p0,p1,p2 are (x,z) tuples."""
    base = len(mb.v)
    for x, z in (p0, p1, p2):
        mb.v.append((x, y0, z))
    for x, z in (p0, p1, p2):
        mb.v.append((x, y1, z))
    mb.f.append((base + 3, base + 4, base + 5))
    mb.f.append((base + 0, base + 2, base + 1))
    for i in range(3):
        j = (i + 1) % 3
        mb.f.append((base + i, base + j, base + 3 + j, base + 3 + i))


def warped_bar(mb, r0, r1, theta0, skew, half, y0, y1, r_steps=3):
    """Angled hazard-stripe slab in polar space: centre angle drifts with radius."""
    rows = r_steps + 1
    base = len(mb.v)
    for y in (y0, y1):
        for s in range(rows):
            r = r0 + (r1 - r0) * s / r_steps
            tc = theta0 + skew * (r - 0.5 * (r0 + r1))
            for side in (-1, 1):
                ang = tc + side * half
                mb.v.append((r * math.sin(ang), y, r * math.cos(ang)))

    def I(layer, s, side):
        return base + layer * rows * 2 + s * 2 + side

    for s in range(r_steps):
        mb.f.append((I(1, s, 0), I(1, s, 1), I(1, s + 1, 1), I(1, s + 1, 0)))
        mb.f.append((I(0, s, 0), I(0, s + 1, 0), I(0, s + 1, 1), I(0, s, 1)))
        mb.f.append((I(0, s, 0), I(0, s + 1, 0), I(1, s + 1, 0), I(1, s, 0)))
        mb.f.append((I(0, s, 1), I(1, s, 1), I(1, s + 1, 1), I(0, s + 1, 1)))
    last = r_steps
    mb.f.append((I(0, 0, 0), I(1, 0, 0), I(1, 0, 1), I(0, 0, 1)))
    mb.f.append((I(0, last, 0), I(0, last, 1), I(1, last, 1), I(1, last, 0)))


def arch_prism(mb, origin, ex, ey, ez, cy, r_in, r_out, z0, z1, phi0, phi1, segs=1):
    """Arc wedge in the local tangent/up plane, extruded along local radial ez."""
    prof = [(r_in, z0), (r_out, z0), (r_out, z1), (r_in, z1)]
    n = 4
    base = len(mb.v)
    for j in range(segs + 1):
        ph = phi0 + (phi1 - phi0) * j / segs
        cp, sp = math.cos(ph), math.sin(ph)
        for rr, zz in prof:
            mb.v.append(frame_point(origin, ex, ey, ez, rr * cp, cy + rr * sp, zz))
    for j in range(segs):
        for i in range(n):
            i2 = (i + 1) % n
            mb.f.append((base + j * n + i, base + j * n + i2,
                         base + (j + 1) * n + i2, base + (j + 1) * n + i))
    mb.f.append(tuple(base + i for i in range(n)))
    mb.f.append(tuple(base + segs * n + i for i in reversed(range(n))))


def add_mesa(mb, cx, cz, R, h, sx, sz, rot, seed, sides=9):
    rings = [(-0.10, 1.0), (0.22 * h, 0.80), (0.36 * h, 0.68), (h, 0.60)]
    base = len(mb.v)
    for ry, f in rings:
        for i in range(sides):
            ang = rot + TAU * i / sides
            rad = R * f * (1.0 + 0.12 * math.sin(3.0 * ang + seed * 1.7) + 0.06 * math.cos(5.0 * ang + seed * 0.9))
            mb.v.append((cx + rad * math.cos(ang) * sx, ry, cz + rad * math.sin(ang) * sz))
    nr = len(rings)
    for ri in range(nr - 1):
        for i in range(sides):
            j = (i + 1) % sides
            mb.f.append((base + ri * sides + i, base + ri * sides + j,
                         base + (ri + 1) * sides + j, base + (ri + 1) * sides + i))
    topc = len(mb.v)
    mb.v.append((cx, rings[-1][0], cz))
    botc = len(mb.v)
    mb.v.append((cx, rings[0][0], cz))
    last = base + (nr - 1) * sides
    for i in range(sides):
        j = (i + 1) % sides
        mb.f.append((topc, last + i, last + j))
        mb.f.append((botc, base + j, base + i))


def add_fan(body, head, r, y, ang, scale, rng, cheer=False):
    """One low-poly spectator: tapered shoulder block (12 tris) + 6-sided bead head (12 tris)."""
    u, t, _ = frame(ang)
    p = (r * math.sin(ang), y - 0.03, r * math.cos(ang))

    def L(lx, ly, lz):
        return (p[0] + t[0] * lx + u[0] * lz, p[1] + ly, p[2] + t[2] * lx + u[2] * lz)

    h = 0.62 * scale
    bw, tw = 0.26 * scale, 0.37 * scale
    bd, td = 0.17 * scale, 0.21 * scale
    v = [L(-bw, 0.0, -bd), L(bw, 0.0, -bd), L(bw, 0.0, bd), L(-bw, 0.0, bd),
         L(-tw, h, -td), L(tw, h, -td), L(tw, h, td), L(-tw, h, td)]
    base = len(body.v)
    body.v.extend(v)
    for f in ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        body.f.append(tuple(base + i for i in f))
    hc = L(0.0, h + 0.20 * scale, 0.02 * scale)
    add_bipyramid(head, hc, 0.205 * scale, 0.235 * scale, 0.195 * scale, sides=6, rot=rng.uniform(0.0, 0.9))
    if cheer:
        for sgn in (-1, 1):
            p1 = L(sgn * 0.33 * scale, h - 0.04 * scale, 0.0)
            p2 = L(sgn * (0.47 + 0.06 * rng.random()) * scale, h + (0.52 + 0.08 * rng.random()) * scale, -0.06 * scale)
            add_beam(body, p1, p2, 0.105 * scale, up_hint=UP)


# ---------------------------------------------------------------------------
# world pieces
# ---------------------------------------------------------------------------
LOWER_TIERS = [
    (33.90, 36.15, 1.40),
    (36.15, 38.45, 2.90),
    (38.45, 40.75, 4.40),
    (40.75, 43.15, 5.90),
]
LOWER_BACK_Y = 8.00
LOWER_PROFILE = [
    (33.30, 0.00), (44.60, 0.00), (44.60, LOWER_BACK_Y), (43.15, LOWER_BACK_Y),
    (43.15, 5.90), (40.75, 5.90), (40.75, 4.40), (38.45, 4.40),
    (38.45, 2.90), (36.15, 2.90), (36.15, 1.40), (33.90, 1.40), (33.30, 1.40),
]
AISLE_PROFILE = [
    (33.30, 0.00), (44.60, 0.00), (44.60, 7.96), (43.15, 7.96),
    (43.15, 5.86), (40.75, 5.86), (40.75, 4.36), (38.45, 4.36),
    (38.45, 2.86), (36.15, 2.86), (36.15, 1.36), (33.30, 1.36),
]
UPPER_TIERS = [
    (45.90, 49.20, 10.20),
    (49.20, 52.50, 13.00),
    (52.50, 55.80, 15.80),
]
UPPER_PROFILE = [
    (45.30, 8.00), (57.60, 8.00), (57.60, 18.00), (55.80, 18.00),
    (55.80, 15.80), (52.50, 15.80), (52.50, 13.00), (49.20, 13.00),
    (49.20, 10.20), (45.90, 10.20), (45.90, 9.80), (45.30, 9.80),
]
ROOF_PROFILE = [
    (50.00, 22.20), (50.00, 23.55), (50.40, 24.00), (65.30, 25.00),
    (66.00, 24.55), (66.00, 23.35), (64.70, 22.80), (51.20, 21.95),
]

FAN_COUNTS = {}


def build_plaza_and_floor():
    plaza = get("plaza_ground")
    disc_solid(plaza, 150.0, -0.18, -0.07, 96)

    field = get("floor_field")
    disc_solid(field, 35.2, -0.04, 0.030, 96)

    rings = get("floor_rings")
    for r_in, r_out in ((15.30, 16.10), (23.60, 24.50), (30.90, 31.80)):
        annulus(rings, r_in, r_out, 0.024, 0.060, 72)
    for k in range(48):
        a = TAU * k / 48.0
        h = 0.62 * D2R
        ring_sector(rings, [(29.85, 0.024), (30.65, 0.024), (30.65, 0.060), (29.85, 0.060)],
                    a - h, a + h, 1, closed=False)

    emblem = get("floor_emblem")
    annulus(emblem, 10.15, 12.62, 0.020, 0.055, 64)       # hazard-ring backing
    annulus(emblem, 9.40, 10.15, 0.020, 0.079, 64)        # plinth ring framing the pit

    hazard = get("pit_hazard")
    for k in range(24):
        theta0 = TAU * k / 24.0
        warped_bar(hazard, 10.42, 12.32, theta0, 0.12, 0.060, 0.050, 0.077, r_steps=3)
    annulus(hazard, 10.20, 10.32, 0.050, 0.079, 64)
    annulus(hazard, 12.42, 12.56, 0.050, 0.079, 64)

    marks = get("floor_markings")
    for k in range(8):
        a = (22.5 + 45.0 * k) * D2R
        h = 2.3 * D2R
        p0 = (13.1 * math.sin(a - h), 13.1 * math.cos(a - h))
        p1 = (13.1 * math.sin(a + h), 13.1 * math.cos(a + h))
        p2 = (29.7 * math.sin(a), 29.7 * math.cos(a))
        add_tri_prism_floor(marks, p0, p1, p2, 0.028, 0.064)
    for k in range(8):
        a = (45.0 * k) * D2R
        h = 1.35 * D2R
        p0 = (13.1 * math.sin(a - h), 13.1 * math.cos(a - h))
        p1 = (13.1 * math.sin(a + h), 13.1 * math.cos(a + h))
        p2 = (22.6 * math.sin(a), 22.6 * math.cos(a))
        add_tri_prism_floor(marks, p0, p1, p2, 0.028, 0.064)
    # four quadrant yard arcs, gaps centred on the gate axes
    for k in range(4):
        c = (45.0 + 90.0 * k) * D2R
        ring_sector(marks, [(18.30, 0.028), (18.85, 0.028), (18.85, 0.062), (18.30, 0.062)],
                    c - 35.0 * D2R, c + 35.0 * D2R, 8, closed=False)
    # four gate-axis diamonds between the compass rays
    for k in range(4):
        a = (90.0 * k) * D2R
        u, t, _ = frame(a)
        ex = vnorm(vadd(t, u))
        # ex x up = ez gives a right-handed box basis
        ez = vcross(ex, UP)
        center = (27.2 * math.sin(a), 0.048, 27.2 * math.cos(a))
        add_box_axes(marks, center, 2.25, 0.036, 2.25, ex, UP, ez)


def build_stands_lower():
    stand = get("stands_lower")
    ais = get("stands_aisles")
    neon = get("stand_neon")
    neonb = get("stand_neon_b")
    half = 4.625 * D2R
    for i in range(32):
        c = (i + 0.5) * 11.25 * D2R
        a0, a1 = c - half, c + half
        ring_sector(stand, LOWER_PROFILE, a0, a1, 2, closed=False)
        b0, b1 = a0 + 0.35 * D2R, a1 - 0.35 * D2R
        # magenta ribbon on the front wall top and the back parapet
        ring_sector(neon, [(33.20, 1.40), (33.28, 1.40), (33.28, 1.54), (33.20, 1.54)], b0, b1, 1, False)
        ring_sector(neon, [(43.12, 7.98), (43.22, 7.98), (43.22, 8.12), (43.12, 8.12)], b0, b1, 1, False)
        # cyan strips on the three upper tier risers
        for rr, yy in ((38.40, 2.96), (40.70, 4.46), (43.08, 5.96)):
            ring_sector(neonb, [(rr - 0.05, yy), (rr + 0.01, yy), (rr + 0.01, yy + 0.18), (rr - 0.05, yy + 0.18)],
                        b0, b1, 1, False)
    for i in range(32):
        gc = 11.25 * i * D2R
        g0, g1 = gc - 1.0 * D2R, gc + 1.0 * D2R
        ring_sector(ais, AISLE_PROFILE, g0, g1, 1, closed=False)


def build_ad_boards():
    targets = (get("ad_boards"), get("ad_boards_b"), get("ad_boards_c"))
    prof = [(33.07, 0.28), (33.26, 0.28), (33.26, 1.12), (33.07, 1.12)]
    n = 60
    for k in range(n):
        c = (k + 0.5) * TAU / n
        h = 0.90 * PI / n
        ring_sector(targets[k % 3], prof, c - h, c + h, 1, closed=False)


def build_stands_upper():
    upper = get("stands_upper")
    rail = get("upper_rail")
    half = 14.0 * D2R
    for k in range(8):
        c = (22.5 + 45.0 * k) * D2R
        a0, a1 = c - half, c + half
        ring_sector(upper, UPPER_PROFILE, a0, a1, 4, closed=False)
        b0, b1 = a0 + 0.25 * D2R, a1 - 0.25 * D2R
        ring_sector(rail, [(56.16, 18.94), (56.34, 18.94), (56.34, 19.08), (56.16, 19.08)], b0, b1, 6, False)
        ring_sector(rail, [(56.16, 18.46), (56.34, 18.46), (56.34, 18.56), (56.16, 18.56)], b0, b1, 6, False)
        for q in range(9):
            ang = a0 + 0.6 * D2R + (a1 - a0 - 1.2 * D2R) * q / 8.0
            add_box(rail, (56.25 * math.sin(ang), 18.52, 56.25 * math.cos(ang)), 0.14, 1.0, 0.14)
        # light cornice bands on the inner fascia and outer wall
        ring_sector(rail, [(45.22, 9.70), (45.42, 9.70), (45.42, 9.96), (45.22, 9.96)], a0, a1, 4, False)
        ring_sector(rail, [(57.58, 17.45), (57.80, 17.45), (57.80, 17.85), (57.58, 17.85)], a0, a1, 4, False)


def build_crowd():
    rng = random.Random(20261218)
    bodies = [get("crowd_a"), get("crowd_b"), get("crowd_c")]
    heads = get("crowd_heads")
    cnt = 0
    lower = 0
    upper = 0

    def add_one(r, y, ang, scale, cheer_p):
        nonlocal cnt, lower, upper
        g = bodies[cnt % 3]
        cnt += 1
        add_fan(g, heads, r, y, ang, scale, rng, cheer=(rng.random() < cheer_p))

    half = 4.625 * D2R
    for i in range(32):
        c = (i + 0.5) * 11.25 * D2R
        for r0, r1, yt in LOWER_TIERS:
            # inner row: two fans, outer row: three fans (staggered)
            for frac in (-0.42, 0.42):
                ang = c + frac * half + rng.uniform(-0.004, 0.004)
                r = r0 + 0.58 + rng.uniform(-0.05, 0.05)
                add_one(r, yt, ang, rng.uniform(0.92, 1.06), 0.075)
                lower += 1
            for frac in (-0.66, 0.0, 0.66):
                ang = c + frac * half + rng.uniform(-0.004, 0.004)
                r = r0 + 1.62 + rng.uniform(-0.05, 0.05)
                add_one(r, yt, ang, rng.uniform(0.92, 1.06), 0.075)
                lower += 1

    half_u = 13.2 * D2R
    for k in range(8):
        c = (22.5 + 45.0 * k) * D2R
        for r0, r1, yt in UPPER_TIERS:
            # two staggered rows on every upper tier (4 inside + 5 outside)
            for frac in (-0.60, -0.20, 0.20, 0.60):
                ang = c + frac * half_u + rng.uniform(-0.005, 0.005)
                r = r0 + 0.60 + rng.uniform(-0.05, 0.05)
                add_one(r, yt, ang, rng.uniform(0.96, 1.12), 0.05)
                upper += 1
            for frac in (-0.78, -0.39, 0.0, 0.39, 0.78):
                ang = c + frac * half_u + rng.uniform(-0.005, 0.005)
                r = r0 + 1.62 + rng.uniform(-0.05, 0.05)
                add_one(r, yt, ang, rng.uniform(0.96, 1.12), 0.05)
                upper += 1
    FAN_COUNTS["lower"] = lower
    FAN_COUNTS["upper"] = upper
    FAN_COUNTS["total"] = lower + upper


def build_roof_and_banners():
    roof = get("roof_ring")
    ring_sector(roof, ROOF_PROFILE, 0.0, TAU, 64, closed=True)
    ribs = get("roof_ribs")
    for k in range(32):
        a = (5.625 + 11.25 * k) * D2R
        sa, ca = math.sin(a), math.cos(a)
        # underside truss beam, following the roof soffit
        p1 = (50.7 * sa, 21.78, 50.7 * ca)
        p2 = (64.4 * sa, 22.52, 64.4 * ca)
        add_beam(ribs, p1, p2, 0.28, 0.42, up_hint=UP)
        # raised rib on the roof top so the donut is not a flat plate from above
        q1 = (51.3 * sa, 24.20, 51.3 * ca)
        q2 = (65.0 * sa, 25.10, 65.0 * ca)
        add_beam(ribs, q1, q2, 0.34, 0.26, up_hint=UP)
    neon = get("roof_neon")
    annulus(neon, 49.88, 50.02, 22.72, 23.10, 64)
    annulus(neon, 65.96, 66.10, 23.78, 24.14, 64)

    b_pink, b_cyan = get("banners"), get("banners_b")
    for k in range(24):
        a = (7.5 + 15.0 * k) * D2R
        u, t, _ = frame(a)
        r = 50.25
        cx, cz = r * math.sin(a), r * math.cos(a)
        yc = 20.53
        hl = 1.675
        tw, bw = 0.58, 0.33
        th = 0.055
        mb = b_pink if k % 2 == 0 else b_cyan
        # tapered pennant, thin prism (8 verts, 6 quads)
        local = [(-tw, hl, -th), (tw, hl, -th), (tw, hl, th), (-tw, hl, th),
                 (-bw, -hl, -th), (bw, -hl, -th), (bw, -hl, th), (-bw, -hl, th)]
        origin = (cx, yc, cz)
        base = len(mb.v)
        for lx, ly, lz in local:
            mb.v.append(frame_point(origin, t, UP, u, lx, ly, lz))
        for f in ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
            mb.f.append(tuple(base + i for i in f))


def build_light_towers():
    steel = get("tower_steel")
    lamps = get("light_lamps")
    tneon = get("tower_neon")
    tilt = 24.0 * D2R
    for k in range(8):
        a = (11.25 + 45.0 * k) * D2R
        u, t, _ = frame(a)
        C = (59.0 * math.sin(a), 0.0, 59.0 * math.cos(a))

        def P(lx, ly, lz, origin=C, ex=t, ez=u):
            return frame_point(origin, ex, UP, ez, lx, ly, lz)

        # plinth + roof collar
        add_box_axes(steel, P(0.0, 0.22, 0.0), 3.1, 0.56, 3.1, t, UP, u)
        add_box_axes(steel, P(0.0, 24.15, 0.0), 2.9, 1.5, 2.9, t, UP, u)

        y0, y1 = 0.35, 33.8
        nseg = 7
        hw0, hw1 = 1.15, 0.55
        levels = []
        for l in range(nseg + 1):
            y = y0 + (y1 - y0) * l / nseg
            hw = hw0 + (hw1 - hw0) * l / nseg
            levels.append((y, hw, [P(-hw, y, -hw), P(hw, y, -hw), P(hw, y, hw), P(-hw, y, hw)]))
        # four corner legs
        for ci in range(4):
            add_beam(steel, levels[0][2][ci], levels[-1][2][ci], 0.16, 0.16, up_hint=u)
        # horizontal rings
        for l in range(nseg + 1):
            corners = levels[l][2]
            for ci in range(4):
                add_beam(steel, corners[ci], corners[(ci + 1) % 4], 0.11, 0.11, up_hint=UP)
        # X braces on all four faces
        for l in range(nseg):
            b = levels[l][2]
            tp = levels[l + 1][2]
            for ci in range(4):
                cj = (ci + 1) % 4
                add_beam(steel, b[ci], tp[cj], 0.085, 0.085, up_hint=u)
                add_beam(steel, b[cj], tp[ci], 0.085, 0.085, up_hint=u)
        # post up to the lamp head
        H = (C[0], 35.35, C[2])
        add_beam(steel, P(0.0, y1, 0.0), P(0.0, 34.88, 0.0), 0.34, 0.34, up_hint=u)

        # lamp head frame, tilted 24 deg down toward the centre
        ex_h = t
        ey_h = (UP[0] * math.cos(tilt) - u[0] * math.sin(tilt),
                UP[1] * math.cos(tilt) - u[1] * math.sin(tilt),
                UP[2] * math.cos(tilt) - u[2] * math.sin(tilt))
        ez_h = (u[0] * math.cos(tilt) + UP[0] * math.sin(tilt),
                u[1] * math.cos(tilt) + UP[1] * math.sin(tilt),
                u[2] * math.cos(tilt) + UP[2] * math.sin(tilt))

        def HP(lx, ly, lz):
            return frame_point(H, ex_h, ey_h, ez_h, lx, ly, lz)

        add_box_axes(steel, HP(0.0, 0.0, 0.0), 6.6, 4.5, 0.62, ex_h, ey_h, ez_h)
        add_box_axes(steel, HP(0.0, 2.36, -0.24), 6.9, 0.35, 1.25, ex_h, ey_h, ez_h)
        add_box_axes(steel, HP(0.0, -2.26, -0.20), 6.9, 0.34, 1.10, ex_h, ey_h, ez_h)
        for col in range(6):
            x = (col - 2.5) * 0.98
            for row in range(4):
                y = (row - 1.5) * 0.86
                add_box_axes(lamps, HP(x, y, -0.37), 0.78, 0.68, 0.16, ex_h, ey_h, ez_h)
        # thin cyan bars on the head
        add_box_axes(tneon, HP(0.0, -2.02, -0.56), 6.15, 0.13, 0.12, ex_h, ey_h, ez_h)
        add_box_axes(tneon, HP(0.0, 2.55, -0.88), 6.5, 0.12, 0.12, ex_h, ey_h, ez_h)
        for sgn in (-1, 1):
            add_box_axes(tneon, HP(sgn * 3.34, 0.0, -0.54), 0.12, 3.9, 0.12, ex_h, ey_h, ez_h)


def build_gates():
    arches = get("gate_arches")
    neon = get("gate_neon")
    Rc = 60.6
    cy = 8.9
    for k in range(4):
        a = k * 90.0 * D2R
        u, t, _ = frame(a)
        O = (Rc * math.sin(a), 0.0, Rc * math.cos(a))

        def L(lx, ly, lz):
            return frame_point(O, t, UP, u, lx, ly, lz)

        # piers + plinths
        for sgn in (-1, 1):
            add_box_axes(arches, L(sgn * 6.1, 4.45, 0.0), 1.8, 8.9, 2.6, t, UP, u)
            add_box_axes(arches, L(sgn * 6.1, 0.45, 0.0), 2.4, 1.0, 3.2, t, UP, u)
            add_box_axes(arches, L(sgn * 6.1, 8.45, 0.0), 2.15, 0.62, 2.95, t, UP, u)
        # arch ring: 12 voussoir blocks, inner radius 5.2, outer 7.0
        for q in range(12):
            p0 = PI * q / 12.0
            p1 = PI * (q + 1) / 12.0
            arch_prism(arches, O, t, UP, u, cy, 5.2, 7.0, -1.3, 1.3, p0, p1, segs=1)
        # keystone + top finial + front step
        add_box_axes(arches, L(0.0, cy + 6.25, 0.0), 1.5, 1.7, 3.0, t, UP, u)
        add_box_axes(arches, L(0.0, 0.22, -2.25), 11.0, 0.44, 1.6, t, UP, u)

        # neon arcs on both faces, plus vertical strips on the opening edges
        for z0, z1 in ((-1.53, -1.29), (1.29, 1.53)):
            arch_prism(neon, O, t, UP, u, cy, 6.16, 6.58, z0, z1, 0.035, PI - 0.035, segs=12)
            for sgn in (-1, 1):
                add_box_axes(neon, L(sgn * 5.125, 4.52, 0.5 * (z0 + z1)), 0.17, 8.2, 0.20, t, UP, u)
        # top neon bar on both faces
        for z in (-1.42, 1.42):
            add_box_axes(neon, L(0.0, cy + 6.25, z), 1.2, 0.95, 0.14, t, UP, u)


def build_jumbotron():
    housing = get("jumbotron")
    screen = get("jumbo_screen")
    pink = get("jumbo_screen_b")
    gold = get("jumbo_screen_c")
    Rc = 59.0
    for adeg in (90.0, 270.0):
        a = adeg * D2R
        u, t, _ = frame(a)
        O = (Rc * math.sin(a), 30.8, Rc * math.cos(a))
        ground = (Rc * math.sin(a), 0.0, Rc * math.cos(a))

        def J(lx, ly, lz, origin=O):
            return frame_point(origin, t, UP, u, lx, ly, lz)

        add_box_axes(housing, O, 15.2, 8.8, 2.0, t, UP, u)
        for face in (-1, 1):
            add_box_axes(screen, J(0.0, 0.0, face * 1.04), 13.4, 6.8, 0.12, t, UP, u)
            zf = face * 1.13
            # header / footer / side bars
            add_box_axes(pink, J(0.0, 2.86, zf), 13.0, 0.50, 0.06, t, UP, u)
            add_box_axes(pink, J(0.0, -2.88, zf), 13.0, 0.42, 0.06, t, UP, u)
            for sgn in (-1, 1):
                add_box_axes(pink, J(sgn * 5.76, 0.0, zf), 0.50, 3.8, 0.06, t, UP, u)
            # rotated pink emblem
            exd = vnorm(vadd(t, UP))
            eyd = vnorm(vsub(UP, t))
            add_box_axes(pink, J(0.0, 0.35, zf), 2.25, 2.25, 0.06, exd, eyd, u)
            # gold ticker blocks
            for tx in (-3.6, -1.8, 0.0, 1.8, 3.6):
                add_box_axes(gold, J(tx, -1.98, zf), 1.05, 0.40, 0.06, t, UP, u)

        # support pylons and cross braces on the roof
        for sgn in (-1, 1):
            add_box_axes(housing, J(sgn * 4.7, 25.45, 0.0, origin=ground), 1.0, 2.3, 2.4, t, UP, u)
        for zz, flip in ((-1.26, 1), (-1.26, -1), (1.26, 1), (1.26, -1)):
            p1 = frame_point(ground, t, UP, u, -4.7 * flip, 24.55, zz)
            p2 = frame_point(ground, t, UP, u, 4.7 * flip, 26.25, zz)
            add_beam(housing, p1, p2, 0.26, 0.26, up_hint=UP)


def build_mesas():
    rng = random.Random(77123)
    far = get("mesas_far")
    near = get("mesas_near")
    far_angles = [8.0, 56.0, 105.0, 153.0, 202.0, 255.0, 309.0]
    far_h = [28.0, 22.0, 32.0, 20.5, 26.0, 30.0, 23.5]
    for idx, adeg in enumerate(far_angles):
        a = (adeg + rng.uniform(-3.5, 3.5)) * D2R
        r = 121.0 + (idx % 3) * 4.5
        R = 11.5 + 2.0 * ((idx * 3) % 4) / 3.0
        sx = rng.uniform(0.90, 1.10)
        sz = rng.uniform(0.90, 1.10)
        add_mesa(far, r * math.sin(a), r * math.cos(a), R, far_h[idx], sx, sz,
                 rng.uniform(0.0, TAU), 11 + idx * 3.1, sides=9)
    near_angles = [27.0, 87.0, 147.0, 207.0, 267.0, 327.0]
    near_h = [13.0, 16.5, 12.0, 15.0, 13.0, 17.0]
    for idx, adeg in enumerate(near_angles):
        a = (adeg + rng.uniform(-4.0, 4.0)) * D2R
        # centres 107-113 m, base radius 9.5-11.5 m: every vertex stays inside 90-150 m
        r = 107.0 + (idx % 3) * 3.0
        R = 9.5 + 2.0 * ((idx * 2) % 3) / 2.0
        sx = rng.uniform(0.88, 1.08)
        sz = rng.uniform(0.88, 1.08)
        add_mesa(near, r * math.sin(a), r * math.cos(a), R, near_h[idx], sx, sz,
                 rng.uniform(0.0, TAU), 41 + idx * 2.7, sides=8)


def build_all():
    build_plaza_and_floor()
    build_stands_lower()
    build_ad_boards()
    build_stands_upper()
    build_crowd()
    build_roof_and_banners()
    build_light_towers()
    build_gates()
    build_jumbotron()
    build_mesas()


# ---------------------------------------------------------------------------
# Blender material / object creation / export
# ---------------------------------------------------------------------------
def hex_to_linear(hexstr):
    h = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def make_material(name, color, kind):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    rgb = hex_to_linear(color)

    def set_in(names, value):
        for nm in names:
            if nm in bsdf.inputs:
                bsdf.inputs[nm].default_value = value
                return

    set_in(["Base Color"], (*rgb, 1.0))
    set_in(["Roughness"], 0.84)
    set_in(["Metallic"], 0.0)
    if kind in ("neon", "glow", "sky"):
        strength = {"neon": 2.6, "glow": 1.4, "sky": 3.0}[kind]
        set_in(["Emission Color", "Emission"], (*rgb, 1.0))
        set_in(["Emission Strength"], strength)
    else:
        set_in(["Emission Strength"], 0.0)
    return mat


def finalize(mb, mat):
    mesh = bpy.data.meshes.new(mb.name)
    mesh.from_pydata(mb.v, [], mb.f)
    mesh.validate(verbose=False)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    # authoring (gx, gy, gz) -> Blender (gx, -gz, gy); glTF exports back to (gx, gy, gz)
    mesh.transform(Matrix.Rotation(PI * 0.5, 4, "X"))
    mesh.update()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(mb.name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def main():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0

    build_all()

    # every declared node must exist; no undeclared node may sneak in
    missing = [n for n, _, _ in NODE_SPECS if n not in BUILDERS or not BUILDERS[n].v]
    extra = [n for n in BUILDERS if n not in NODE_COLOR]
    if missing or extra:
        raise RuntimeError("node mismatch missing=%s extra=%s" % (missing, extra))

    stats = {"nodes": {}, "fans": dict(FAN_COUNTS)}
    total_tris = 0
    total_verts = 0
    for name, color, kind in NODE_SPECS:
        mat = make_material(name, color, kind)
        obj = finalize(BUILDERS[name], mat)
        mesh = obj.data
        mesh.calc_loop_triangles()
        tris = len(mesh.loop_triangles)
        verts = len(mesh.vertices)
        total_tris += tris
        total_verts += verts
        # bounds in Godot coords from Blender vertex coords (x, -z, y)
        xs = [v.co.x for v in mesh.vertices]
        ys = [v.co.z for v in mesh.vertices]
        zs = [-v.co.y for v in mesh.vertices]
        stats["nodes"][name] = {
            "tris": tris, "verts": verts,
            "mat": color, "kind": kind,
            "bounds": {"min": [min(xs), min(ys), min(zs)], "max": [max(xs), max(ys), max(zs)]},
        }
        print("  %-16s %6d tris %7d verts  %s %s" % (name, tris, verts, color, kind))

    stats["total_tris"] = total_tris
    stats["total_verts"] = total_verts
    stats["node_count"] = len(NODE_SPECS)
    print("TOTAL: %d tris, %d verts, %d material nodes, crowd fans: %s" % (
        total_tris, total_verts, len(NODE_SPECS), FAN_COUNTS))

    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    os.makedirs(HERE, exist_ok=True)
    # palette json
    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(PALETTE, f, indent=2)
        f.write("\n")
    with open(OUT_STATS, "w", encoding="utf-8", newline="\n") as f:
        json.dump(stats, f, indent=2)
        f.write("\n")

    # export all mesh objects as one GLB, Y-up (Godot-native coordinates)
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_animations=False,
        export_cameras=False,
        export_lights=False,
    )
    print("WROTE", OUT_GLB, os.path.getsize(OUT_GLB), "bytes")
    print("WROTE", OUT_JSON)
    print("DONE in %.1fs" % (time.time() - t0))


if __name__ == "__main__":
    main()

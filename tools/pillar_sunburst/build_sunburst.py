#!/usr/bin/env python3
"""Build the SUNBURST hero-shot set piece for "The Pillar of Jeff".

Run:
  & 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' -b --factory-startup -P tools/pillar_sunburst/build_sunburst.py

Authoring space = GODOT / emblem-local space:
  +X right, +Y up, +Z toward camera (front).  Origin (0,0,0) is the emblem
  centre; the root empty `Sunburst` sits at world (0, 1.45, 0).  So every mesh
  vertex / world point is `emblem_local + (0, 1.45, 0)`.
Blender takes (x, -z, y) so the glTF +Y-up export lands back on (x, y, z).
Deterministic (no RNG): every angle / radius / size is an explicit table.

Outputs:
  godot/hula/art/pillar_sunburst.glb
  godot/hula/art/pillar_sunburst.json   (palette + per-node animation hints)
  tools/pillar_sunburst/build_stats.json (tri counts, bounds)
"""
import bpy
import json
import math
import os
from math import sin, cos, pi, radians, sqrt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_GLB = os.path.join(ROOT, "godot", "hula", "art", "pillar_sunburst.glb")
OUT_JSON = os.path.join(ROOT, "godot", "hula", "art", "pillar_sunburst.json")
STATS_JSON = os.path.join(HERE, "build_stats.json")
ORIGIN = (0.0, 1.45, 0.0)

# ---------------------------------------------------------------------------
# palette / node metadata (also drives GLB materials)
# name: (hex, kind, spin, pulse)
# ---------------------------------------------------------------------------
PALETTE = [
    ("disc_glow_rim",   "#8f1e3c", "glow", 0, 0),
    ("disc_glow",       "#c8324a", "glow", 0, 0),
    ("disc_core",       "#ffb52e", "glow", 0, 1),
    ("disc_core_crest", "#ffe27a", "glow", 0, 1),
    ("rays_outer_a",    "#ff7a2f", "neon", 1, 0),
    ("rays_outer_b",    "#ffcf4a", "neon", 1, 0),
    ("rays_mid_a",      "#ff9f2f", "neon", -1, 0),
    ("rays_mid_b",      "#ffc53d", "neon", -1, 0),
    ("rays_inner",      "#ffe27a", "neon", 1, 1),
    ("ring_pulse",      "#fff6c8", "neon", 0, 1),
    ("ring_dots",       "#ffd75e", "glow", 0, 1),
    ("stars",           "#fff3c4", "neon", 0, 1),
    ("cloud_L",         "#cf4f68", "glow", 0, 0),
    ("cloud_L_hi",      "#ffa27e", "glow", 0, 0),
    ("cloud_R",         "#9c4274", "glow", 0, 0),
    ("cloud_R_hi",      "#ee818c", "glow", 0, 0),
    ("pedestal",        "#232a54", "lit", 0, 0),
    ("pedestal_trim",   "#f6b51e", "lit", 0, 0),
    ("pedestal_rim",    "#3bd6ff", "neon", 0, 1),
]
PAL = {n: (c, k, s, p) for n, c, k, s, p in PALETTE}
EMISSION_STRENGTH = {"glow": 1.0, "neon": 1.25, "lit": 0.3}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h):
    return tuple(srgb_to_lin(c) for c in hex_rgb(h))


# ---------------------------------------------------------------------------
# tiny geometry kernel (Godot coords; flat faces, auto-oriented winding)
# ---------------------------------------------------------------------------
def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def centroid(pts):
    n = float(len(pts))
    return (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n, sum(p[2] for p in pts) / n)


class Buf:
    def __init__(self, name):
        self.name = name
        self.verts = []
        self.faces = []
        self.tris = 0

    def add(self, pts, hint=None):
        pts = [tuple(float(c) for c in p) for p in pts]
        if hint is not None:
            nrm = cross(sub(pts[1], pts[0]), sub(pts[2], pts[0]))
            if dot(nrm, hint) < 0:
                pts.reverse()
        i0 = len(self.verts)
        self.verts.extend(pts)
        self.faces.append(tuple(range(i0, i0 + len(pts))))
        self.tris += len(pts) - 2


BUFS = {}
ORDER = []


def buf(name):
    assert name in PAL, name
    b = Buf(name)
    BUFS[name] = b
    ORDER.append(name)
    return b


def add_wedge(b, ang_deg, r0, r1, w, zlo, zhi, peak=0.35, start=0.06, tipfrac=0.45,
              origin=(0.0, 0.0)):
    """Tapered bevelled blade: base edge L-R, ridge P0-P1, sharp tip T."""
    a = radians(ang_deg)
    ux, uy = cos(a), sin(a)
    tx, ty = -uy, ux
    ox, oy = origin

    def P(r, t, z):
        return (ox + ux * r + tx * t, oy + uy * r + ty * t, z)

    d = r1 - r0
    L = P(r0, -w, zlo)
    R = P(r0, w, zlo)
    P0 = P(r0 + start * d, 0.0, zhi)
    P1 = P(r0 + peak * d, 0.0, zhi)
    T = P(r1, 0.0, zlo + tipfrac * (zhi - zlo))
    b.add([L, T, P1, P0], (0, 0, 1))                 # left top facet
    b.add([R, P0, P1, T], (0, 0, 1))                 # right top facet
    b.add([R, L, P0], (-ux, -uy, 0.0))               # base (faces inward)
    b.add([L, R, T], (0, 0, -1))                     # underside


def ring_strip(b, n, ra, za, rb, zb, phase=0.0, hint_radial=0.0, hint_z=1.0):
    for j in range(n):
        t0 = radians(j * 360.0 / n + phase)
        t1 = radians((j + 1) * 360.0 / n + phase)
        tm = 0.5 * (t0 + t1)
        pts = [(ra * cos(t0), ra * sin(t0), za), (rb * cos(t0), rb * sin(t0), zb),
               (rb * cos(t1), rb * sin(t1), zb), (ra * cos(t1), ra * sin(t1), za)]
        b.add(pts, (cos(tm) * hint_radial, sin(tm) * hint_radial, hint_z))


def add_ellipsoid(b, c, rx, ry, rz, seg=14, rings=7, rot=0.0):
    cx, cy, cz = c
    cr, sr = cos(rot), sin(rot)

    def P(lat, lon):
        cl = cos(lat)
        x = cl * cos(lon) * rx
        y = cl * sin(lon) * ry
        z = sin(lat) * rz
        return (cx + x * cr - y * sr, cy + x * sr + y * cr, cz + z)

    step = pi / rings
    for i in range(1, rings):
        la = -pi / 2 + step * i
        lb = -pi / 2 + step * (i + 1)
        for j in range(seg):
            lo0 = 2 * pi * j / seg
            lo1 = 2 * pi * (j + 1) / seg
            if i + 1 == rings:
                pts = [P(la, lo0), P(la, lo1), P(pi / 2, 0.0)]
            else:
                pts = [P(la, lo0), P(la, lo1), P(lb, lo1), P(lb, lo0)]
            ctr = centroid(pts)
            b.add(pts, (ctr[0] - cx, ctr[1] - cy, ctr[2] - cz))
    for j in range(seg):  # bottom fan
        lo0 = 2 * pi * j / seg
        lo1 = 2 * pi * (j + 1) / seg
        pts = [P(-pi / 2, 0.0), P(-pi / 2 + step, lo1), P(-pi / 2 + step, lo0)]
        ctr = centroid(pts)
        b.add(pts, (ctr[0] - cx, ctr[1] - cy, ctr[2] - cz))


def add_tube(b, pts, rad, sides=6, closed=False, hint=(0, 0, 1), cap=True):
    n = len(pts)
    rings = []
    tangents = []
    for i, p in enumerate(pts):
        if closed:
            t = sub(pts[(i + 1) % n], pts[(i - 1) % n])
        elif i == 0:
            t = sub(pts[1], pts[0])
        elif i == n - 1:
            t = sub(pts[-1], pts[-2])
        else:
            t = sub(pts[i + 1], pts[i - 1])
        tangents.append(t)
        bn = cross(t, hint)
        ln = sqrt(dot(bn, bn)) or 1.0
        bn = (bn[0] / ln, bn[1] / ln, bn[2] / ln)
        nm = cross(bn, t)
        ln = sqrt(dot(nm, nm)) or 1.0
        nm = (nm[0] / ln, nm[1] / ln, nm[2] / ln)
        ring = []
        for k in range(sides):
            a = 2 * pi * k / sides
            ring.append((p[0] + rad * (cos(a) * nm[0] + sin(a) * bn[0]),
                         p[1] + rad * (cos(a) * nm[1] + sin(a) * bn[1]),
                         p[2] + rad * (cos(a) * nm[2] + sin(a) * bn[2])))
        rings.append(ring)
    m = n if closed else n - 1
    for i in range(m):
        i2 = (i + 1) % n
        mid = centroid([pts[i], pts[i2]])
        for k in range(sides):
            k2 = (k + 1) % sides
            quad = [rings[i][k], rings[i][k2], rings[i2][k2], rings[i2][k]]
            ctr = centroid(quad)
            b.add(quad, sub(ctr, mid))
    if not closed and cap:
        for ring, p, t, sgn in ((rings[0], pts[0], tangents[0], -1.0), (rings[-1], pts[-1], tangents[-1], 1.0)):
            for k in range(sides):
                k2 = (k + 1) % sides
                b.add([ring[k], ring[k2], p], (t[0] * sgn, t[1] * sgn, t[2] * sgn))


# ---------------------------------------------------------------------------
# 1. disc_glow_rim: 12-point crown lip, 24-gon contour, deep wine crimson
# ---------------------------------------------------------------------------
def build_disc_glow_rim():
    b = buf("disc_glow_rim")
    n = 24
    r_peak, r_valley = 3.20, 2.97
    z_back, z_lip, r_in, z_in = -0.70, -0.555, 2.87, -0.455
    B, O, I = [], [], []
    for j in range(n):
        th = radians(7.5 + j * 15.0)
        r = r_peak if j % 2 == 0 else r_valley
        B.append((r * cos(th), r * sin(th), z_back))
        O.append((r * cos(th), r * sin(th), z_lip))
        I.append((r_in * cos(th), r_in * sin(th), z_in))
    for j in range(n):
        k = (j + 1) % n
        tm = radians(7.5 + (j + 0.5) * 15.0)
        rad = (cos(tm), sin(tm), 0.0)
        b.add([B[j], B[k], O[k], O[j]], rad)                       # outer wall
        b.add([O[j], O[k], I[k], I[j]], (rad[0] * 0.45, rad[1] * 0.45, 1.0))  # crown bevel
    ctr = (0.0, 0.0, z_back)
    for j in range(n):
        k = (j + 1) % n
        b.add([ctr, B[j], B[k]], (0, 0, -1))                       # back cap


# ---------------------------------------------------------------------------
# 2. disc_glow: coral halo plate with raised inner dais (32-gon)
# ---------------------------------------------------------------------------
def build_disc_glow():
    b = buf("disc_glow")
    n = 32
    ring_strip(b, n, 2.90, -0.56, 2.90, -0.46, hint_radial=1.0, hint_z=0.0)   # outer wall
    ring_strip(b, n, 2.90, -0.46, 2.46, -0.46, hint_radial=0.0, hint_z=1.0)   # plate
    ring_strip(b, n, 2.46, -0.46, 2.40, -0.385, hint_radial=0.5, hint_z=1.0)  # bevel step
    ring_strip(b, n, 2.40, -0.385, 2.04, -0.385, hint_radial=0.0, hint_z=1.0)  # inner dais
    # engraved radial ticks: 32 slim raised lozenges on the plate (r 2.52..2.84)
    for j in range(32):
        add_wedge(b, 90.0 + (j + 0.5) * 360.0 / 32.0, 2.70, 2.88, 0.035, -0.46, -0.425,
                  peak=0.45, start=0.05, tipfrac=0.5)
    # (wedges are rooted on the disc plane r0=2.70: radial lozenge pointing out; inward half
    #  is supplied by the mirrored wedge below)
    for j in range(32):
        add_wedge(b, 90.0 + (j + 0.5) * 360.0 / 32.0, 2.70, 2.52, 0.035, -0.46, -0.425,
                  peak=0.45, start=0.05, tipfrac=0.5)


# ---------------------------------------------------------------------------
# 3. disc_core: stepped golden sun medal (32-gon)
# ---------------------------------------------------------------------------
def build_disc_core():
    b = buf("disc_core")
    n = 32
    ring_strip(b, n, 2.10, -0.47, 2.10, -0.375, hint_radial=1.0, hint_z=0.0)
    ring_strip(b, n, 2.10, -0.375, 2.03, -0.295, hint_radial=0.6, hint_z=1.0)
    ring_strip(b, n, 2.03, -0.295, 1.88, -0.295, hint_radial=0.0, hint_z=1.0)
    ring_strip(b, n, 1.88, -0.295, 1.83, -0.225, hint_radial=0.45, hint_z=1.0)
    ring_strip(b, n, 1.83, -0.225, 1.72, -0.225, hint_radial=0.0, hint_z=1.0)
    ring_strip(b, n, 1.72, -0.225, 1.67, -0.155, hint_radial=0.45, hint_z=1.0)
    ring_strip(b, n, 1.67, -0.155, 1.02, -0.155, hint_radial=0.0, hint_z=1.0)
    # hammered coin facets on the raised plateau: 24 alternating low/high kite plates
    for j in range(24):
        ang = 90.0 + (j + 0.5) * 15.0
        a = radians(ang)
        ux, uy = cos(a), sin(a)
        tx, ty = -uy, ux
        r0, r1 = 1.12, 1.62
        P = lambda r, t, z: (ux * r + tx * t, uy * r + ty * t, z)
        apex_z = -0.118 if j % 2 == 0 else -0.135
        A = P(r0 + 0.10, 0, -0.155)
        Bp = P(r1 - 0.10, 0, -0.155)
        Lf = P((r0 + r1) * 0.5, -0.11, -0.155)
        Rt = P((r0 + r1) * 0.5, 0.11, -0.155)
        Tp = P((r0 + r1) * 0.5, 0.0, apex_z)
        b.add([A, Lf, Tp], (0, 0, 1))
        b.add([Lf, Bp, Tp], (0, 0, 1))
        b.add([Bp, Rt, Tp], (0, 0, 1))
        b.add([Rt, A, Tp], (0, 0, 1))
    # beaded inner bezel: 24 small faceted studs on the plateau at r = 1.555
    for j in range(24):
        ang = radians(90.0 + (j + 0.5) * 15.0)
        cx_, cy_, cz_ = 1.555 * cos(ang), 1.555 * sin(ang), -0.152
        ux, uy = cos(ang), sin(ang)
        tx, ty = -uy, ux

        def Q(a, b_, z):
            return (cx_ + ux * a + tx * b_, cy_ + uy * a + ty * b_, cz_ + z)

        F = Q(0, 0, 0.042)
        Bk = Q(0, 0, -0.012)
        Tp, Tm = Q(0, 0.055, 0), Q(0, -0.055, 0)
        Rp, Rm = Q(0.050, 0, 0), Q(-0.050, 0, 0)
        for p, q, hx, hy in ((Tp, Rp, 1, 1), (Rp, Tm, 1, -1), (Tm, Rm, -1, -1), (Rm, Tp, -1, 1)):
            b.add([p, q, F], (ux * hx + tx * hy, uy * hx + ty * hy, 0.5))
            b.add([q, p, Bk], (ux * hx + tx * hy, uy * hx + ty * hy, -0.5))


# ---------------------------------------------------------------------------
# 4. disc_core_crest: cream-gold 12-point inner sun + boss
# ---------------------------------------------------------------------------
def build_disc_core_crest():
    b = buf("disc_core_crest")
    n = 24
    r_peak, r_valley = 1.40, 1.14
    z0, z1 = -0.17, -0.075
    base, top = [], []
    for j in range(n):
        th = radians(-82.5 + j * 15.0)
        r = r_peak if j % 2 == 0 else r_valley
        base.append((r * cos(th), r * sin(th), z0))
        top.append((r * cos(th), r * sin(th), z1))
    for j in range(n):
        k = (j + 1) % n
        tm = radians(-82.5 + (j + 0.5) * 15.0)
        rad = (cos(tm), sin(tm), 0.0)
        b.add([base[j], base[k], top[k], top[j]], (rad[0] * 0.3, rad[1] * 0.3, 1.0))
    # bevel from scalloped top contour to inner circle r=1.04 @ z=-0.02
    r_in, z_in = 1.04, -0.02
    for j in range(n):
        k = (j + 1) % n
        tm = radians(-82.5 + (j + 0.5) * 15.0)
        rad = (cos(tm), sin(tm), 0.0)
        Ij = (r_in * cos(radians(-82.5 + j * 15.0)), r_in * sin(radians(-82.5 + j * 15.0)), z_in)
        Ik = (r_in * cos(radians(-82.5 + k * 15.0)), r_in * sin(radians(-82.5 + k * 15.0)), z_in)
        b.add([top[j], top[k], Ik, Ij], (rad[0] * 0.45, rad[1] * 0.45, 1.0))
    # flat inner field to r=0.56
    ring_strip(b, 24, r_in, z_in, 0.56, z_in, phase=-82.5, hint_radial=0.0, hint_z=1.0)
    # raised boss: wall + dome rings
    ring_strip(b, 24, 0.56, z_in, 0.52, 0.03, phase=-82.5, hint_radial=0.6, hint_z=1.0)
    ring_strip(b, 24, 0.52, 0.03, 0.30, 0.052, phase=-82.5, hint_radial=0.4, hint_z=1.0)
    ctr = (0.0, 0.0, 0.060)
    for j in range(24):
        t0 = radians(-82.5 + j * 15.0)
        t1 = radians(-82.5 + (j + 1) * 15.0)
        b.add([ctr, (0.30 * cos(t0), 0.30 * sin(t0), 0.052), (0.30 * cos(t1), 0.30 * sin(t1), 0.052)], (0, 0, 1))


# ---------------------------------------------------------------------------
# 5-9. rays
# ---------------------------------------------------------------------------
def build_rays():
    # outer: 44 slimmer blades; a = long orange points, b = shorter gold points
    a = buf("rays_outer_a")
    b = buf("rays_outer_b")
    tips_a = [7.95, 7.45, 7.78, 7.30]
    tips_b = [6.38, 5.96, 6.20, 5.86]
    for k in range(44):
        ang = 90.0 - k * 360.0 / 44.0
        if k % 2 == 0:
            i = k // 2
            add_wedge(a, ang, 2.42, tips_a[i % 4], 0.165, -0.36, -0.16, peak=0.34, tipfrac=0.45)
        else:
            i = k // 2
            add_wedge(b, ang, 2.42, tips_b[i % 4], 0.155, -0.36, -0.155, peak=0.34, tipfrac=0.45)
    # mid: 26 fatter, shorter blades offset half a step
    a = buf("rays_mid_a")
    b = buf("rays_mid_b")
    tips_a = [5.98, 5.46, 5.76, 5.28]
    tips_b = [5.16, 4.78, 5.02, 4.66]
    for j in range(26):
        ang = 90.0 + (j + 0.5) * 360.0 / 26.0
        if j % 2 == 0:
            add_wedge(a, ang, 2.34, tips_a[(j // 2) % 4], 0.195, -0.305, -0.075, peak=0.36, tipfrac=0.44)
        else:
            add_wedge(b, ang, 2.34, tips_b[(j // 2) % 4], 0.185, -0.305, -0.072, peak=0.36, tipfrac=0.44)
    # inner: 18 chunky bright short blades (slimmer at the root so the coral plate shows)
    c = buf("rays_inner")
    tips = [3.62, 3.18, 3.50, 3.08, 3.56, 3.22]
    for j in range(18):
        ang = 90.0 + 10.0 + j * 20.0
        add_wedge(c, ang, 1.96, tips[j % 6], 0.158, -0.16, 0.03, peak=0.38, tipfrac=0.42)


# ---------------------------------------------------------------------------
# 10. ring_pulse: faceted torus (64 x 8)
# ---------------------------------------------------------------------------
def build_ring_pulse():
    b = buf("ring_pulse")
    n = 64
    pts = [(2.30 * cos(2 * pi * i / n), 2.30 * sin(2 * pi * i / n), -0.16) for i in range(n)]
    add_tube(b, pts, 0.062, sides=8, closed=True, hint=(0, 0, 1))


# ---------------------------------------------------------------------------
# 11. ring_dots: 28 faceted beads (alternating big / small diamonds)
# ---------------------------------------------------------------------------
def build_ring_dots():
    b = buf("ring_dots")
    n = 28
    for j in range(n):
        ang = radians(90.0 + (j + 0.5) * 360.0 / n)
        r = 2.72
        cx, cy, cz = r * cos(ang), r * sin(ang), -0.115
        ux, uy = cos(ang), sin(ang)
        tx, ty = -uy, ux
        big = (j % 2 == 0)
        t = 0.105 if big else 0.062
        s = 0.090 if big else 0.058
        ft = 0.085 if big else 0.055
        fb = 0.055 if big else 0.035

        def P(a, b_, z):
            return (cx + ux * a + tx * b_, cy + uy * a + ty * b_, cz + z)

        F = P(0, 0, ft)
        Bk = P(0, 0, -fb)
        Tp = P(0, t, 0)
        Tm = P(0, -t, 0)
        Rp = P(s, 0, 0)
        Rm = P(-s, 0, 0)
        rx, ry = cos(ang), sin(ang)
        b.add([Tp, Rp, F], (ux + tx, uy + ty, 0.4))
        b.add([Rp, Tm, F], (ux - tx, uy - ty, 0.4))
        b.add([Tm, Rm, F], (-ux - tx, -uy - ty, 0.4))
        b.add([Rm, Tp, F], (-ux + tx, -uy + ty, 0.4))
        b.add([Rp, Tp, Bk], (ux + tx, uy + ty, -0.4))
        b.add([Tm, Rp, Bk], (ux - tx, uy - ty, -0.4))
        b.add([Rm, Tm, Bk], (-ux - tx, -uy - ty, -0.4))
        b.add([Tp, Rm, Bk], (-ux + tx, -uy + ty, -0.4))


# ---------------------------------------------------------------------------
# 12. stars: 13 four-point sparkles (each a long diamond + diagonal sliver cross)
# ---------------------------------------------------------------------------
STARS = [
    # angle_deg, radius, size, rot_deg, z
    (7.0, 5.25, 0.44, 12.0, -0.035),
    (52.0, 6.70, 0.30, 30.0, -0.030),
    (97.0, 4.95, 0.22, -10.0, -0.040),
    (141.0, 6.10, 0.34, 18.0, -0.030),
    (178.0, 3.65, 0.20, 40.0, -0.045),
    (236.0, 5.55, 0.38, -8.0, -0.035),
    (264.0, 3.25, 0.16, 25.0, -0.050),
    (289.0, 6.55, 0.30, 8.0, -0.030),
    (318.0, 4.40, 0.26, -20.0, -0.035),
    (338.0, 5.90, 0.34, 15.0, -0.030),
    (22.0, 3.12, 0.15, 33.0, -0.050),
    (205.0, 4.55, 0.18, -15.0, -0.045),
    (73.0, 3.40, 0.14, 22.0, -0.050),
]


def add_sparkle(b, cx, cy, z, size, rot_deg, thick=0.045):
    """Crisp 4-point sparkle: 4 long tips + 4 pinched waist points, raised
    front / back apices, plus a small raised centre gem (24 tris)."""
    a = radians(rot_deg)
    ca, sa = cos(a), sin(a)

    def L(x, y, dz):
        return (cx + x * ca - y * sa, cy + x * sa + y * ca, z + dz)

    s = size
    tips = [(0.0, s), (s * 0.76, 0.0), (0.0, -s * 0.90), (-s * 0.82, 0.0)]
    waist = s * 0.15
    contour = []
    for i in range(4):
        tx_, ty_ = tips[i]
        nx_, ny_ = tips[(i + 1) % 4]
        contour.append((tx_, ty_))
        mx, my = tx_ + nx_, ty_ + ny_
        ml = sqrt(mx * mx + my * my)
        contour.append((mx / ml * waist, my / ml * waist))
    F = L(0.0, 0.0, thick)
    Bk = L(0.0, 0.0, -thick)
    n = len(contour)
    for i in range(n):
        p = L(*contour[i], 0.0)
        q = L(*contour[(i + 1) % n], 0.0)
        b.add([p, q, F], (0, 0, 1))
        b.add([q, p, Bk], (0, 0, -1))
    # centre gem (tiny octahedron sitting on the front apex)
    g = s * 0.17
    gf = L(0.0, 0.0, thick + g * 1.1)
    gb = L(0.0, 0.0, thick * 0.55)
    gp = [L(g, 0.0, thick * 0.8), L(0.0, g, thick * 0.8), L(-g, 0.0, thick * 0.8), L(0.0, -g, thick * 0.8)]
    for i in range(4):
        p, q = gp[i], gp[(i + 1) % 4]
        b.add([p, q, gf], (0, 0, 1))
        b.add([q, p, gb], (0, 0, -1))


def build_stars():
    b = buf("stars")
    for ang, r, size, rot, z in STARS:
        add_sparkle(b, r * cos(radians(ang)), r * sin(radians(ang)), z, size, rot)


# ---------------------------------------------------------------------------
# 13-16. Art-Deco cloud scroll clusters (emblem-local y = world y - 1.45)
# ---------------------------------------------------------------------------
CLOUD_L = [
    # cx, cy, rx, ry, rot_deg
    (-3.30, -2.58, 0.58, 0.36, 0.0),
    (-3.88, -2.62, 0.66, 0.42, 0.0),
    (-4.45, -2.72, 0.58, 0.34, -8.0),
    (-4.96, -2.84, 0.44, 0.24, -14.0),
    (-3.00, -2.84, 0.42, 0.24, 10.0),
    (-3.62, -2.93, 1.05, 0.20, 0.0),
    (-4.30, -2.98, 0.70, 0.16, 0.0),
    (-2.72, -2.93, 0.34, 0.16, 12.0),
    (-5.40, -2.92, 0.30, 0.17, -18.0),
    (-2.42, -2.98, 0.22, 0.12, 14.0),
]
CLOUD_L_HI = [
    (-3.34, -2.40, 0.34, 0.24, 0.0),
    (-3.86, -2.38, 0.40, 0.27, 0.0),
    (-4.36, -2.48, 0.32, 0.21, -8.0),
    (-3.02, -2.74, 0.22, 0.15, 10.0),
]
CLOUD_R = [
    (3.36, -2.64, 0.60, 0.38, 0.0),
    (3.96, -2.70, 0.64, 0.40, 0.0),
    (4.52, -2.80, 0.54, 0.32, 8.0),
    (5.02, -2.92, 0.40, 0.22, 14.0),
    (3.04, -2.90, 0.40, 0.22, -10.0),
    (3.66, -3.00, 1.02, 0.19, 0.0),
    (4.34, -3.05, 0.66, 0.15, 0.0),
    (2.76, -2.97, 0.32, 0.15, -12.0),
    (5.42, -3.00, 0.28, 0.16, 18.0),
    (2.46, -3.02, 0.22, 0.12, -14.0),
]
CLOUD_R_HI = [
    (3.40, -2.45, 0.36, 0.25, 0.0),
    (3.94, -2.46, 0.38, 0.25, 0.0),
    (4.44, -2.56, 0.30, 0.20, 8.0),
    (3.06, -2.80, 0.22, 0.15, -10.0),
]


def build_cloud(name, lobes, zc, hi=False):
    b = buf(name)
    for cx, cy, rx, ry, rot in lobes:
        add_ellipsoid(b, (cx, cy, zc), rx, ry, 0.135 if hi else 0.175,
                      seg=14, rings=7, rot=radians(rot))


def add_scroll(b, cx, cy, z, tube=0.056, turns=1.75, r0=0.04, r1=0.325,
               theta_end=100.0, n=26, tail_steps=6, sides=6):
    a_end = radians(theta_end)
    a_start = a_end - turns * 2 * pi
    pts = []
    for i in range(n + 1):
        t = i / float(n)
        th = a_start + (a_end - a_start) * t
        r = r0 + (r1 - r0) * (t ** 0.92)
        pts.append((cx + r * cos(th), cy + r * sin(th), z))
    px, py, _ = pts[-1]
    for i in range(1, tail_steps + 1):
        pts.append((px + 0.105 * i, py - 0.010 * i - 0.0055 * i * i, z))
    add_tube(b, pts, tube, sides=sides, closed=False, hint=(0, 0, 1), cap=True)


def build_clouds():
    build_cloud("cloud_L", CLOUD_L, -0.62, hi=False)
    build_cloud("cloud_L_hi", CLOUD_L_HI, -0.55, hi=True)
    add_scroll(BUFS["cloud_L_hi"], -4.80, -2.52, -0.42)
    build_cloud("cloud_R", CLOUD_R, -0.62, hi=False)
    build_cloud("cloud_R_hi", CLOUD_R_HI, -0.55, hi=True)
    add_scroll(BUFS["cloud_R_hi"], 4.34, -2.62, -0.42)


# ---------------------------------------------------------------------------
# 17-19. pedestal: oval Art-Deco dais, top at emblem-local y=-1.45 (world y=0)
# ---------------------------------------------------------------------------
PED_TOP = -1.45  # world y = 0.0


def add_tier(b, cz, rx, rz, y0, y1, bevel, n=40):
    def ring(ax, az, y):
        return [(ax * cos(2 * pi * i / n), y, cz + az * sin(2 * pi * i / n)) for i in range(n)]

    A = ring(rx, rz, y0)
    B = ring(rx, rz, y1 - bevel)
    C = ring(rx - bevel, rz - bevel, y1)
    D = ring(rx * 0.42, rz * 0.42, y1)
    strips = [
        (A, B, lambda tm: (rz * cos(tm), 0.0, rx * sin(tm))),
        (B, C, lambda tm: (rz * cos(tm) * 0.45, 0.8, rx * sin(tm) * 0.45)),
        (C, D, lambda tm: (0.0, 1.0, 0.0)),
    ]
    for P, Q, hf in strips:
        for i in range(n):
            k = (i + 1) % n
            tm = 2 * pi * (i + 0.5) / n
            b.add([P[i], P[k], Q[k], Q[i]], hf(tm))
    ctr = (0.0, y1, cz)
    for i in range(n):
        k = (i + 1) % n
        b.add([ctr, D[i], D[k]], (0, 1, 0))


def build_pedestal():
    b = buf("pedestal")
    add_tier(b, -0.290, 1.98, 0.340, PED_TOP - 0.25, PED_TOP - 0.165, 0.035)   # world -0.25..-0.165
    add_tier(b, -0.215, 1.70, 0.270, PED_TOP - 0.165, PED_TOP - 0.085, 0.030)  # world -0.165..-0.085
    add_tier(b, -0.140, 1.42, 0.235, PED_TOP - 0.085, PED_TOP, 0.026)          # world -0.085..0.0


def ellipse_path(cx, cz, rx, rz, y, n):
    return [(cx + rx * cos(2 * pi * i / n), y, cz + rz * sin(2 * pi * i / n)) for i in range(n)]


def build_pedestal_trim():
    b = buf("pedestal_trim")
    # gold pinstripe rings round tier 1 and tier 2 walls
    add_tube(b, ellipse_path(0.0, -0.290, 1.997, 0.357, PED_TOP - 0.208, 48), 0.024, sides=6, closed=True, hint=(0, 1, 0))
    add_tube(b, ellipse_path(0.0, -0.215, 1.715, 0.284, PED_TOP - 0.127, 48), 0.021, sides=6, closed=True, hint=(0, 1, 0))
    # gold radial studs along tier 2 top ledge (front arc)
    for i in range(15):
        ang = radians(-165.0 + i * (150.0 / 14.0))
        sx = 1.555 * cos(ang)
        sz = -0.215 + 0.228 * sin(ang)
        add_ellipsoid(b, (sx, PED_TOP - 0.086, sz), 0.056, 0.056, 0.056, seg=6, rings=4)
    # front fan crest (gold shell ornament) on the dais front rim, in the XY plane
    for i in range(-4, 5):
        ang = 90.0 + i * 13.0
        add_wedge(b, ang, 0.05, 0.37 - 0.042 * abs(i), 0.046, 0.058, 0.098,
                  peak=0.36, start=0.05, tipfrac=0.42, origin=(0.0, PED_TOP - 0.255))


def build_pedestal_rim():
    b = buf("pedestal_rim")
    add_tube(b, ellipse_path(0.0, -0.150, 1.425, 0.216, PED_TOP - 0.006, 56), 0.031, sides=8, closed=True, hint=(0, 1, 0))
    add_tube(b, ellipse_path(0.0, -0.140, 0.94, 0.118, PED_TOP + 0.006, 48), 0.022, sides=6, closed=True, hint=(0, 1, 0))


# ---------------------------------------------------------------------------
# build scene
# ---------------------------------------------------------------------------
def g2b(p):
    return (p[0], -p[2], p[1])


def make_material(name):
    hexcol, kind, _, _ = PAL[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    lin = hex_lin(hexcol)
    bsdf.inputs["Base Color"].default_value = (*lin, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.55
    bsdf.inputs["Metallic"].default_value = 0.75 if name == "pedestal_trim" else 0.0
    bsdf.inputs["Emission Color"].default_value = (*lin, 1.0)
    bsdf.inputs["Emission Strength"].default_value = EMISSION_STRENGTH[kind]
    return m


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    root = bpy.data.objects.new("Sunburst", None)
    root.empty_display_type = 'PLAIN_AXES'
    root.location = g2b(ORIGIN)
    scene.collection.objects.link(root)

    build_disc_glow_rim()
    build_disc_glow()
    build_disc_core()
    build_disc_core_crest()
    build_rays()
    build_ring_pulse()
    build_ring_dots()
    build_stars()
    build_clouds()
    build_pedestal()
    build_pedestal_trim()
    build_pedestal_rim()

    assert set(ORDER) == set(PAL), (set(ORDER) ^ set(PAL))

    stats_nodes = {}
    all_lo = [1e9, 1e9, 1e9]
    all_hi = [-1e9, -1e9, -1e9]
    total_tris = 0
    for name in ORDER:
        b = BUFS[name]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([g2b(p) for p in b.verts], [], b.faces)
        mesh.update()
        mesh.materials.append(make_material(name))
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        obj.parent = root
        obj.matrix_parent_inverse.identity()
        lo = [min(p[i] for p in b.verts) for i in range(3)]
        hi = [max(p[i] for p in b.verts) for i in range(3)]
        for i in range(3):
            all_lo[i] = min(all_lo[i], lo[i])
            all_hi[i] = max(all_hi[i], hi[i])
        stats_nodes[name] = {"tris": b.tris, "verts": len(b.verts), "local_min": [round(v, 3) for v in lo],
                             "local_max": [round(v, 3) for v in hi]}
        total_tris += b.tris

    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format='GLB', export_yup=True, export_apply=True,
                              use_selection=False, export_animations=False, export_cameras=False,
                              export_lights=False, export_materials='EXPORT')

    palette = {"origin": list(ORIGIN), "nodes": {n: {"color": PAL[n][0], "kind": PAL[n][1], "spin": PAL[n][2],
                                                     "pulse": PAL[n][3]} for n in ORDER}}
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(palette, f, indent=1)
        f.write("\n")

    world_lo = [all_lo[0] + ORIGIN[0], all_lo[1] + ORIGIN[1], all_lo[2] + ORIGIN[2]]
    world_hi = [all_hi[0] + ORIGIN[0], all_hi[1] + ORIGIN[1], all_hi[2] + ORIGIN[2]]
    stats = {
        "total_tris": total_tris,
        "mesh_nodes": len(ORDER),
        "local_bounds_min": [round(v, 3) for v in all_lo],
        "local_bounds_max": [round(v, 3) for v in all_hi],
        "world_bounds_min": [round(v, 3) for v in world_lo],
        "world_bounds_max": [round(v, 3) for v in world_hi],
        "nodes": stats_nodes,
    }
    with open(STATS_JSON, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=1)
    print("SUNBURST_BUILT total_tris=%d nodes=%d world_bounds=%s..%s" % (total_tris, len(ORDER), stats["world_bounds_min"], stats["world_bounds_max"]))
    for n in ORDER:
        print("  %-16s tris=%5d local=[%s .. %s]" % (n, stats_nodes[n]["tris"], stats_nodes[n]["local_min"], stats_nodes[n]["local_max"]))


if __name__ == "__main__":
    main()

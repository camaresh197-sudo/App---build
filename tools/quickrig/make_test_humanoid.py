"""Create a single-mesh T-pose humanoid (all part names gone) for quick-rig tests."""
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

dst = sys.argv[sys.argv.index("--") + 1]
H = 1.75
bpy.ops.wm.read_factory_settings(use_empty=True)
bm = bmesh.new()


def tube(p0, p1, r0, r1, seg=12, rings=6):
    p0 = Vector(p0); p1 = Vector(p1)
    axis = (p1 - p0).normalized()
    ref = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    ringverts = []
    for i in range(rings + 1):
        t = i / rings
        c = p0.lerp(p1, t)
        r = r0 + (r1 - r0) * t
        vs = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            vs.append(bm.verts.new(c + u * (math.cos(a) * r) + v * (math.sin(a) * r)))
        ringverts.append(vs)
    for i in range(rings):
        for k in range(seg):
            a, b = ringverts[i][k], ringverts[i][(k + 1) % seg]
            c, d = ringverts[i + 1][(k + 1) % seg], ringverts[i + 1][k]
            bm.faces.new((a, b, c, d))
    bm.faces.new(list(reversed(ringverts[0])))
    bm.faces.new(ringverts[-1])


def ball(c, rx, ry, rz, seg=16, rings=10):
    c = Vector(c)
    grid = []
    for i in range(1, rings):
        phi = math.pi * i / rings
        row = []
        for k in range(seg):
            th = 2 * math.pi * k / seg
            row.append(bm.verts.new(c + Vector((rx * math.sin(phi) * math.cos(th),
                                                ry * math.sin(phi) * math.sin(th),
                                                rz * math.cos(phi)))))
        grid.append(row)
    top = bm.verts.new(c + Vector((0, 0, rz)))
    bot = bm.verts.new(c + Vector((0, 0, -rz)))
    for k in range(seg):
        bm.faces.new((top, grid[0][k], grid[0][(k + 1) % seg]))
        bm.faces.new((bot, grid[-1][(k + 1) % seg], grid[-1][k]))
    for i in range(len(grid) - 1):
        for k in range(seg):
            bm.faces.new((grid[i][k], grid[i + 1][k], grid[i + 1][(k + 1) % seg],
                          grid[i][(k + 1) % seg]))


def P(x, y, z):
    return Vector((x * H, y * H, z * H))


# trunk + head
ball(P(0, 0, 0.72), 0.105 * H, 0.070 * H, 0.165 * H)
ball(P(0, 0, 0.56), 0.090 * H, 0.066 * H, 0.070 * H)
tube(P(0, 0, 0.80), P(0, 0, 0.875), 0.024 * H, 0.022 * H)
ball(P(0, 0, 0.935), 0.064 * H, 0.070 * H, 0.070 * H)
ball(P(0, -0.055, 0.93), 0.014 * H, 0.018 * H, 0.018 * H)   # nose (front -Y)

for sg in (1, -1):
    sh = P(sg * 0.12, 0, 0.818)
    el = P(sg * (0.12 + 0.186), 0, 0.818)
    wr = P(sg * (0.12 + 0.186 + 0.146), 0, 0.818)
    he = P(sg * (0.12 + 0.186 + 0.146 + 0.108), 0, 0.818)
    ball(sh, 0.036 * H, 0.036 * H, 0.036 * H)
    tube(sh, el, 0.028 * H, 0.024 * H)
    ball(el, 0.027 * H, 0.027 * H, 0.027 * H)
    tube(el, wr, 0.024 * H, 0.019 * H)
    ball(wr, 0.021 * H, 0.021 * H, 0.021 * H)
    tube(wr, he, 0.022 * H, 0.015 * H, seg=10, rings=3)
    hip = P(sg * 0.065, 0, 0.53)
    kn = P(sg * 0.065, 0, 0.285)
    an = P(sg * 0.065, 0.012, 0.039)
    ba = P(sg * 0.065, -0.048, 0.022)
    to = P(sg * 0.065, -0.12, 0.018)
    ball(hip, 0.045 * H, 0.045 * H, 0.045 * H)
    tube(hip, kn, 0.036 * H, 0.028 * H)
    ball(kn, 0.031 * H, 0.031 * H, 0.031 * H)
    tube(kn, an, 0.027 * H, 0.019 * H)
    ball(an, 0.022 * H, 0.022 * H, 0.022 * H)
    tube(an, ba, 0.022 * H, 0.021 * H, seg=10, rings=2)
    tube(ba, to, 0.021 * H, 0.013 * H, seg=10, rings=2)

mesh = bpy.data.meshes.new("BodyMesh")
bm.to_mesh(mesh)
bm.free()
obj = bpy.data.objects.new("Body", mesh)
bpy.context.scene.collection.objects.link(obj)
for p in mesh.polygons:
    p.use_smooth = True
bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", export_animations=False)
print("SYNTHETIC verts", len(mesh.vertices), "->", dst)

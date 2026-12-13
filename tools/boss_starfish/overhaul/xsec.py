# cross-section of every mesh at plane x = X0 (or z = Z0): draws the cut segments in y-z (or y-x) into a PNG
import bpy, sys, os
from mathutils import Vector
args = sys.argv[sys.argv.index("--") + 1:]
blend, out, axis, v0, zlo, zhi, ylo, yhi = args[0], args[1], args[2], float(args[3]), float(args[4]), float(args[5]), float(args[6]), float(args[7])
bpy.ops.wm.open_mainfile(filepath=blend)
from PIL import Image, ImageDraw
W, H = 900, 900
im = Image.new("RGB", (W, H), (250, 250, 250)); dr = ImageDraw.Draw(im)
cols = [(200, 0, 120), (0, 120, 200), (0, 160, 0), (200, 120, 0), (100, 0, 200), (0, 0, 0), (200, 0, 0), (0, 150, 150)]
def P(y, z): return ((y - ylo) / (yhi - ylo) * W, H - (z - zlo) / (zhi - zlo) * H)
ci = 0
dg = bpy.context.evaluated_depsgraph_get()
for o in bpy.data.objects:
    if o.type != "MESH": continue
    ev = o.evaluated_get(dg); me = ev.to_mesh(); mw = o.matrix_world
    vs = [mw @ v.co for v in me.vertices]
    c = cols[ci % len(cols)]; n = 0
    k = 0 if axis == "x" else 2
    for e in me.edges:
        a, b = vs[e.vertices[0]], vs[e.vertices[1]]
        if (a[k] - v0) * (b[k] - v0) < 0:
            t = (v0 - a[k]) / (b[k] - a[k]); p = a.lerp(b, t)
            q = (p.y, p.z) if axis == "x" else (p.y, p.x)
            x_, y_ = P(*q); dr.ellipse((x_ - 1, y_ - 1, x_ + 1, y_ + 1), fill=c); n += 1
    if n: dr.text((5, 5 + 12 * ci), "%s %d" % (o.name, n), fill=c); ci += 1
    ev.to_mesh_clear()
im.save(out)

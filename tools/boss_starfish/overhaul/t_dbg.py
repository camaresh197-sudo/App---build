import bpy, math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath="t/head.blend")
H = bpy.data.objects["head"]
HC = Vector((0,0,1.80))
for i in range(5):
    ph = math.pi/2 + 2*math.pi*i/5
    out = []
    for s in [0.1,0.14,0.18,0.22,0.26]:
        x, z = HC.x+math.cos(ph)*s, HC.z+math.sin(ph)*s
        okf, lf, nf, _ = H.ray_cast(Vector((x,-1,z)), Vector((0,1,0)))
        okb, lb, nb, _ = H.ray_cast(Vector((x,1,z)), Vector((0,-1,0)))
        out.append("%.2f:%s/%s" % (s, "%.3f" % lf.y if okf else "-", "%.3f" % lb.y if okb else "-"))
    print("ARM", i, " ".join(out))

# extract_seat.py (v49): the back of the hips, the buttocks and the upper thighs of Blender Studio's CC0 "Human Base
# Meshes" bundle (GEO-body_male_stylized; bundle v1.1.0, same licence and authors as extract_base.py) as a height field
# seat_ref.json next to this script: for a grid of (u, v) = ((x - centre) / hip half-width, (z - crotch) / hip
# half-width), w = how far back (+Y) the body's back surface is, in hip half-widths, from the crotch's y. build_jeff.py
# fits Jeff's seat to it (user: "make an ass for Jeff ... it looks like he is spreading a paper"; "Butts are part of the
# legs. It blends with the legs"; "use haiku to find you references from real blender models online").
# Run: blender -b BUNDLE/human_base_meshes_bundle.blend --python tools/boss_jeff/base/extract_seat.py
import bpy, json, os
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__))
o = bpy.data.objects["GEO-body_male_stylized"]
dg = bpy.context.evaluated_depsgraph_get()
me = o.evaluated_get(dg).to_mesh()
vs = [o.matrix_world @ v.co for v in me.vertices]
ps = [tuple(p.vertices) for p in me.polygons]
tree = BVHTree.FromPolygons(vs, ps)
cx = sum(v.x for v in vs) / len(vs)
# the crotch: the lowest point of the body on its midline between the knees and the chest
mid = [v for v in vs if abs(v.x - cx) < 0.012 and 0.5 < v.z < 1.2]
crotch = min(mid, key=lambda v: v.z)
cz, cy = crotch.z, crotch.y
# hip half-width: the widest the body gets in the 15 cm over the crotch (hands hang lower, so only |x| < 0.3)
hw = max(abs(v.x - cx) for v in vs if cz < v.z < cz + 0.15 and abs(v.x - cx) < 0.3)
us = [round(-1.2 + 0.05 * i, 3) for i in range(49)]
vv = [round(-0.9 + 0.04 * j, 3) for j in range(56)]
grid = []
for v_ in vv:
    row = []
    for u in us:
        x, z = cx + u * hw, cz + v_ * hw
        hit = tree.ray_cast(Vector((x, cy + 1.0, z)), Vector((0, -1, 0)), 2.0)
        row.append(None if hit[0] is None else round((hit[0].y - cy) / hw, 4))
    grid.append(row)
out = {"source": "Blender Studio Human Base Meshes v1.1.0, GEO-body_male_stylized (CC0)",
       "hip_half_width_m": round(hw, 4), "crotch_z_m": round(cz, 4), "u": us, "v": vv, "w": grid}
json.dump(out, open(os.path.join(HERE, "seat_ref.json"), "w"), separators=(",", ":"))
print("SEAT REF hip half-width %.3f m, crotch z %.3f, y %.3f, %d x %d" % (hw, cz, cy, len(us), len(vv)))
# a quick look: the back's depth along the midline and across the cheeks
for v_ in (-0.4, -0.2, 0.0, 0.2, 0.4, 0.6, 0.8):
    j = min(range(len(vv)), key=lambda k: abs(vv[k] - v_))
    print("v %+.2f " % v_ + " ".join("%5s" % ("-" if w is None else "%.2f" % w) for w in grid[j][8:41:2]))

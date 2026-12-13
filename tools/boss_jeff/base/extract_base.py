# extract_base.py (v46): pulls the parts Jeff's high-quality head and hands start from out of Blender's
# "Human Base Meshes" bundle v1.4.1 (Blender Studio; every asset's metadata says licence CC0, authors Dan Ulrich,
# Julien Kaspar, Paul Kotelevets; https://download.blender.org/demo/asset-bundles/human-base-meshes/) into a small
# human_base_parts.blend next to this script, so the build does not need the 50 MB bundle:
#   head      GEO-head_animation_realistic, multires level 1 applied (animation topology: loops round eyes and mouth,
#             a mouth bag, ears), neck kept
#   eye_sclera / eye_iris   its left eye (the build mirrors it)
#   teeth_*   Jaw - Realistic split into loose parts: each tooth, the gums; the outer mouth shell is dropped
#   hand      Hand - Realistic, multires level 0 + one Catmull-Clark subdivision (palm +Y, thumb +X, wrist up)
# Run: blender -b BUNDLE/human_base_meshes_bundle.blend --python tools/boss_jeff/base/extract_base.py
import bpy, bmesh, os
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
dg = bpy.context.evaluated_depsgraph_get()
def grab(name, new, level=None):
    o = bpy.data.objects[name]
    for m in o.modifiers:
        if m.type == "MULTIRES" and level is not None: m.levels = level
    dg.update()
    ev = o.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    me.transform(o.matrix_world)
    me.name = new
    return me
keep = {}
keep["head"] = grab("GEO-head_animation_realistic", "head", 1)
keep["eye_sclera"] = grab("GEO-head_animation_realistic.sclera.L", "eye_sclera")
keep["eye_iris"] = grab("GEO-head_animation_realistic.iris.L", "eye_iris")
_ho = bpy.data.objects["Hand  - Realistic"]    # v46: its multires level 1 is sculpted veins and knuckle creases that read
_ho.modifiers.new("smooth", "SUBSURF").levels = 1  # as lumps at this density: the clean level-0 cage, Catmull-Clark once
keep["hand"] = grab("Hand  - Realistic", "hand", 0)
jaw = grab("Jaw - Realistic", "jaw")
bm = bmesh.new(); bm.from_mesh(jaw)
parts, seen = [], set()
for f in bm.faces:
    if f in seen: continue
    st, comp = [f], []
    while st:
        x = st.pop()
        if x in seen: continue
        seen.add(x); comp.append(x)
        for e in x.edges:
            for g in e.link_faces:
                if g not in seen: st.append(g)
    parts.append(comp)
print("JAW parts", len(parts))
for i, comp in enumerate(sorted(parts, key=len, reverse=True)):
    vs = {v for f in comp for v in f.verts}
    c = sum((v.co for v in vs), Vector()) / len(vs)
    mn = Vector([min(v.co[k] for v in vs) for k in range(3)]); mx = Vector([max(v.co[k] for v in vs) for k in range(3)])
    b2 = bmesh.new(); m = {}
    for v in vs: m[v] = b2.verts.new(v.co)
    for f in comp: b2.faces.new([m[v] for v in f.verts])
    me = bpy.data.meshes.new("jawpart_%02d" % i); b2.to_mesh(me); b2.free()
    keep[me.name] = me
    print("PART", me.name, len(comp), "c", tuple(round(x, 4) for x in c), "size", tuple(round(x, 4) for x in (mx - mn)))
bm.free()
# new file with only these meshes
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
for c in list(bpy.data.collections): bpy.data.collections.remove(c)
scn = bpy.context.scene
for k, me in keep.items():
    o = bpy.data.objects.new(k, me); scn.collection.objects.link(o)
for me in list(bpy.data.meshes):
    if me.users == 0: bpy.data.meshes.remove(me)
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "human_base_parts.blend"), compress=True)
print("SAVED", len(keep))

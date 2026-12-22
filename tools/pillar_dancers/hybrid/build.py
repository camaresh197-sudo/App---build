"""Stage 3 - Assign PBR textures/materials, split Head/Body cleanly, pack images, export GLB.
Usage: python3 build.py g.blend TEXDIR OUT.blend OUT.glb"""
import os
import sys
import bpy
import bmesh
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
G_BLEND, TEXDIR, OUT_BLEND, OUT_GLB = argv[0], argv[1], argv[2], argv[3]

bpy.ops.wm.open_mainfile(filepath=G_BLEND)
import mats
mats.assign(TEXDIR)

# Split Skin into Body (mat 0) and Head (mat 1, keeps face shape keys), preserving seamless neck normals
so = bpy.data.objects["Skin"]
me = so.data
vn = np.zeros(len(me.vertices) * 3)
me.vertices.foreach_get("normal", vn)
at = me.attributes.new("keepn", "FLOAT_VECTOR", "POINT")
at.data.foreach_set("vector", vn)

bd = so.copy()
bd.data = me.copy()
bd.name = "Body"
bpy.context.scene.collection.objects.link(bd)
so.name = "Head"

for o, m in ((bd, 0), (so, 1)):
    b = bmesh.new()
    b.from_mesh(o.data)
    bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index != m], context="FACES")
    b.to_mesh(o.data)
    b.free()

bd.shape_key_clear()
for o, m in ((bd, 0), (so, 1)):
    me = o.data
    mt = me.materials[m]
    me.materials.clear()
    me.materials.append(mt)
    me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), int))
    vn = np.zeros(len(me.vertices) * 3)
    me.attributes["keepn"].data.foreach_get("vector", vn)
    me.normals_split_custom_set_from_vertices(vn.reshape(-1, 3))
    me.attributes.remove(me.attributes["keepn"])
    me.name = o.name

# Pack all textures so the blend and glb are self-contained
bpy.ops.file.pack_all()
os.makedirs(os.path.dirname(os.path.abspath(OUT_BLEND)), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)

for o in bpy.data.objects:
    o.select_set(True)
    if o.type == "MESH":
        for a in [a.name for a in o.data.attributes if a.name in ("tag", "orig", "mat", "m_lip", "m_lid")]:
            o.data.attributes.remove(o.data.attributes[a])

os.makedirs(os.path.dirname(os.path.abspath(OUT_GLB)), exist_ok=True)
bpy.ops.export_scene.gltf(
    filepath=OUT_GLB,
    export_format="GLB",
    use_selection=True,
    export_morph=True,
    export_morph_normal=True,
    export_morph_tangent=False,
    export_tangents=False,
    export_yup=True,
    export_def_bones=False,
    export_image_format="AUTO",
    export_all_influences=False,
    export_extras=False,
)

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
ao = bpy.data.objects["HybridRig"]
print(f"EXPORTED {OUT_GLB}: {len(meshes)} meshes, {len(ao.data.bones)} bones, {tris} tris, {os.path.getsize(OUT_GLB)} bytes")

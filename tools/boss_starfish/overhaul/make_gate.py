# Early gate: a skinned mesh with 40 shape keys (each lifts one bar) + vertex-colour albedo, exported as GLB.
import bpy, bmesh, sys
from mathutils import Vector
out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
N = 40
bm = bmesh.new()
for k in range(N):
    vs = [bm.verts.new((k, 0, z)) for z in (0, 0.5)] + [bm.verts.new((k + 0.8, 0, z)) for z in (0.5, 0)]
    bm.faces.new((vs[0], vs[3], vs[2], vs[1]))
me = bpy.data.meshes.new("bars"); bm.to_mesh(me)
ob = bpy.data.objects.new("bars", me); scn.collection.objects.link(ob)
# vertex colour: bars alternate red / green through a Color Attribute wired to Base Color
ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
for p in me.polygons:
    for li in p.loop_indices:
        ca.data[li].color = (1, 0.1, 0.1, 1) if p.index % 2 == 0 else (0.1, 1, 0.1, 1)
m = bpy.data.materials.new("vc")
nt = m.node_tree
bsdf = nt.nodes["Principled BSDF"]
an = nt.nodes.new("ShaderNodeVertexColor"); an.layer_name = "Col"
nt.links.new(an.outputs["Color"], bsdf.inputs["Base Color"])
me.materials.append(m)
arm = bpy.data.armatures.new("rig"); rig = bpy.data.objects.new("rig", arm); scn.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
b = arm.edit_bones.new("root"); b.head = (0, 0, 0); b.tail = (0, 0, 1)
b2 = arm.edit_bones.new("jaw"); b2.head = (0, 0, 1); b2.tail = (0, -0.5, 0.8); b2.parent = b
print("JAW roll-0 x axis", b2.x_axis, "z", b2.z_axis)
bpy.ops.object.mode_set(mode="OBJECT")
g = ob.vertex_groups.new(name="root"); g.add(list(range(len(me.vertices))), 1.0, "REPLACE")
ob.parent = rig; ob.modifiers.new("rig", "ARMATURE").object = rig
ob.shape_key_add(name="Basis", from_mix=False)
for k in range(N):
    sk = ob.shape_key_add(name="s%02d" % k, from_mix=False)
    for j in range(4):
        sk.data[k * 4 + j].co.z += 1.5
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_morph=True, export_morph_normal=True,
                          export_try_sparse_sk=True, export_skins=True, export_animation_mode="ACTIONS")
print("WROTE", out)

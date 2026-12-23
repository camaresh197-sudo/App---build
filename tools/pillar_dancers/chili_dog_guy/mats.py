"""Materials from tex.py's pictures. One per object; fur is alpha-tested, the phone glass is blended."""
import os
import bpy

OBJ = dict(Head="head_skin", Hair="head", Body="body", Coat="coat", Fur="fur", Acc="acc", FX="acc")
def assign(d):
    def img(n, data=False): i = bpy.data.images.load(os.path.join(d, n + (".jpg" if n.endswith("_albedo") else ".png")), check_existing=True); i.name = "chili_" + n; i.colorspace_settings.name = "Non-Color" if data else "sRGB"; return i
    MT = {}
    for n in dict.fromkeys(OBJ.values()):
        m = bpy.data.materials.new("chili_" + n); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; L = t.links.new; MT[n] = m
        def tex(k, data=False): x = t.nodes.new("ShaderNodeTexImage"); x.image = img(k, data); return x

        if n == "fur":
            x = tex("fur"); L(x.outputs[0], b.inputs["Base Color"]); r = t.nodes.new("ShaderNodeMath"); r.operation = "GREATER_THAN"; r.inputs[1].default_value = .42; L(x.outputs[1], r.inputs[0]); L(r.outputs[0], b.inputs["Alpha"]); b.inputs["Roughness"].default_value = .92; m.use_backface_culling = False; continue
        base = "head" if n == "head_skin" else n
        L(tex(base + "_albedo").outputs[0], b.inputs["Base Color"])
        if n != "head_skin":      # Head has 34 blendshapes; omit NormalMap so Godot 4.6.3 OpenGL3 never reads unbound blendshape tangents (mesh_storage.cpp:1441)
            q = t.nodes.new("ShaderNodeNormalMap"); L(tex(base + "_normal", True).outputs[0], q.inputs["Color"]); L(q.outputs[0], b.inputs["Normal"])
        s = t.nodes.new("ShaderNodeSeparateColor"); L(tex(base + "_orm", True).outputs[0], s.inputs[0]); L(s.outputs[1], b.inputs["Roughness"]); L(s.outputs[2], b.inputs["Metallic"]); m.use_backface_culling = False
        if n == "acc": L(tex("acc_emit").outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.
    for o, n in OBJ.items():
        if o in bpy.data.objects: me = bpy.data.objects[o].data; me.materials.clear(); me.materials.append(MT[n]); me.polygons.foreach_set("material_index", [0] * len(me.polygons))

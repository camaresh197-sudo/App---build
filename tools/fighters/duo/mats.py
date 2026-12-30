"""Materials from the painted textures. assign(TEXDIR)"""
import bpy, os
import numpy as np
def img(d, n, data=False):
    i = bpy.data.images.load(os.path.join(d, n + ".png"), check_existing=True); i.name = "duo_" + n
    if data: i.colorspace_settings.name = "Non-Color"
    return i
def mat(d, n, strand=False, two=False):
    m = bpy.data.materials.new("duo_" + n); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; L = t.links.new
    def tex(k, data=False): x = t.nodes.new("ShaderNodeTexImage"); x.image = img(d, k, data); return x
    x = tex(n + "_albedo"); L(x.outputs[0], b.inputs["Base Color"]); nm = t.nodes.new("ShaderNodeNormalMap"); L(tex(n + "_normal", True).outputs[0], nm.inputs["Color"]); L(nm.outputs[0], b.inputs["Normal"])
    if strand: r = t.nodes.new("ShaderNodeMath"); r.operation = "GREATER_THAN"; r.inputs[1].default_value = .4; L(x.outputs[1], r.inputs[0]); L(r.outputs[0], b.inputs["Alpha"]); b.inputs["Roughness"].default_value = .78; b.inputs["Specular IOR Level"].default_value = .22
    else: s = t.nodes.new("ShaderNodeSeparateColor"); L(tex(n + "_orm", True).outputs[0], s.inputs[0]); L(s.outputs[1], b.inputs["Roughness"]); L(s.outputs[2], b.inputs["Metallic"])
    m.use_backface_culling = not (strand or two); return m
def assign(d):
    M = {n: mat(d, n, n == "strand", n == "head") for n in ("body", "head", "cloth", "gear", "strand", "cat") if os.path.exists(os.path.join(d, n + "_albedo.png"))}
    for n, ms in (("Skin", ("body", "head")), ("Shirt", ("cloth",)), ("Jeans", ("cloth",)), ("Shoes", ("gear",)), ("Phones", ("gear",)), ("Backpack", ("gear",)), ("Hair", ("strand",)), ("Beard", ("strand",)), ("Fur", ("strand",)), ("Cat", ("cat",))):
        if n not in bpy.data.objects or not all(k in M for k in ms): continue
        me = bpy.data.objects[n].data; me.materials.clear(); [me.materials.append(M[k]) for k in ms]; x = np.zeros(len(me.polygons), int)
        if n == "Skin": me.attributes["mat"].data.foreach_get("value", x)
        me.polygons.foreach_set("material_index", x)
        if "cardn" in me.attributes: q = np.zeros(len(me.vertices) * 3); me.attributes["cardn"].data.foreach_get("vector", q); q = q.reshape(-1, 3); q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9); me.normals_split_custom_set_from_vertices(q.tolist())       # strands take the light of the body under them
        me.update()

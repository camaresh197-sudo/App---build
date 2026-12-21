"""Materials from the painted textures: assign(TEXDIR) on an opened g.blend"""
import bpy, os
import numpy as np
from atlas import MATS
def assign(d):
    out = {}
    for n in MATS:
        m = bpy.data.materials.new("jeff_" + n); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; L = t.links.new; out[n] = m
        def tex(k, data=False):
            x = t.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(os.path.join(d, k + ".png"), check_existing=True); x.image.name = "jeff_" + k
            if data: x.image.colorspace_settings.name = "Non-Color"
            return x
        if n in ("poo", "blush", "drool"):
            c, r = {"poo": ("3a1c06", .55), "blush": ("ff5c9a", .6), "drool": ("dff4ff", .08)}[n]; b.inputs[0].default_value = tuple((int(c[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)) + (1,); b.inputs["Roughness"].default_value = r; continue
        x = tex(n + "_albedo"); L(x.outputs[0], b.inputs["Base Color"])
        if n == "lens": L(x.outputs[1], b.inputs["Alpha"]); b.inputs["Roughness"].default_value = .05; continue
        nm = t.nodes.new("ShaderNodeNormalMap"); L(tex(n + "_normal", True).outputs[0], nm.inputs["Color"]); L(nm.outputs[0], b.inputs["Normal"])
        if n == "cards": g = t.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = .45; L(x.outputs[1], g.inputs[0]); L(g.outputs[0], b.inputs["Alpha"]); b.inputs["Roughness"].default_value = .42
        else: s = t.nodes.new("ShaderNodeSeparateColor"); L(tex(n + "_orm", True).outputs[0], s.inputs[0]); L(s.outputs[1], b.inputs["Roughness"]); L(s.outputs[2], b.inputs["Metallic"])
        m.use_backface_culling = n == "body"
    for o in bpy.data.objects:
        if o.type != "MESH" or "mat" not in o.data.attributes: continue
        me = o.data; x = np.zeros(len(me.polygons), int); me.attributes["mat"].data.foreach_get("value", x); u = list(np.unique(x)); me.materials.clear(); [me.materials.append(out[MATS[i]]) for i in u]; me.polygons.foreach_set("material_index", np.array([u.index(i) for i in x])); me.update()

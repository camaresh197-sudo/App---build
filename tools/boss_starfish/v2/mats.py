"""assign(TEXDIR): Blender materials from the painted textures"""
import bpy, os
import numpy as np
from atlas_p import MATS
def assign(d):
    out = []
    for n in MATS:
        m = bpy.data.materials.new("patrick_" + n); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; L = t.links.new; out.append(m); im = {}
        for k in ("albedo", "normal", "orm"):
            x = t.nodes.new("ShaderNodeTexImage"); x.image = bpy.data.images.load(os.path.join(d, "%s_%s.png" % (n, k))); x.image.name = "%s_%s" % (n, k); im[k] = x.outputs[0]
            if k != "albedo": x.image.colorspace_settings.name = "Non-Color"
        nm = t.nodes.new("ShaderNodeNormalMap"); s = t.nodes.new("ShaderNodeSeparateColor"); L(im["albedo"], b.inputs["Base Color"]); L(im["normal"], nm.inputs["Color"]); L(nm.outputs[0], b.inputs["Normal"]); L(im["orm"], s.inputs[0]); L(s.outputs[1], b.inputs["Roughness"]); L(s.outputs[2], b.inputs["Metallic"]); m.use_backface_culling = False
    for o in bpy.data.objects:
        if o.type != "MESH" or "mat" not in o.data.attributes: continue
        me = o.data; x = np.zeros(len(me.polygons), int); me.attributes["mat"].data.foreach_get("value", x); u = list(np.unique(x)); me.materials.clear(); [me.materials.append(out[i]) for i in u]; me.polygons.foreach_set("material_index", np.array([u.index(i) for i in x])); me.update()

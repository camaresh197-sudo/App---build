"""Materials from 2048px painted PBR textures for Wacky Chili Dog Guy:
body, head, coat (dedicated furry coat material), acc (props/shoes), glass (phone screens/console glass), lash."""
import os
import bpy
import numpy as np


def img(d, n, data=False):
    i = bpy.data.images.load(os.path.join(d, n + ".png"), check_existing=True)
    i.name = "chili_" + n
    if data:
        i.colorspace_settings.name = "Non-Color"
    return i


def mat(d, n, alpha=False, glass=False, double_sided=False, emissive=False):
    m = bpy.data.materials.new("chili_" + n)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    L = t.links.new

    def tex(k, data=False):
        x = t.nodes.new("ShaderNodeTexImage")
        x.image = img(d, k, data)
        return x

    if alpha:
        x = tex(n)
        L(x.outputs[0], b.inputs["Base Color"])
        r = t.nodes.new("ShaderNodeMath")
        r.operation = "GREATER_THAN"
        r.inputs[1].default_value = 0.40
        L(x.outputs[1], r.inputs[0])
        L(r.outputs[0], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = 0.65
        m.use_backface_culling = False
        return m

    if glass:
        x = tex(n + "_albedo")
        L(x.outputs[0], b.inputs["Base Color"])
        L(x.outputs[1], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = 0.06
        b.inputs["Metallic"].default_value = 0.14
        if "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = 0.90
        m.blend_method = "BLEND"
        m.use_backface_culling = False
        return m

    al = tex(n + "_albedo")
    L(al.outputs[0], b.inputs["Base Color"])
    nm = t.nodes.new("ShaderNodeNormalMap")
    L(tex(n + "_normal", True).outputs[0], nm.inputs["Color"])
    L(nm.outputs[0], b.inputs["Normal"])
    s = t.nodes.new("ShaderNodeSeparateColor")
    L(tex(n + "_orm", True).outputs[0], s.inputs[0])
    L(s.outputs[1], b.inputs["Roughness"])
    L(s.outputs[2], b.inputs["Metallic"])
    if emissive and os.path.exists(os.path.join(d, n + "_emit.png")):
        em = tex(n + "_emit")
        if "Emission Color" in b.inputs:
            L(em.outputs[0], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = 1.15
        elif "Emission" in b.inputs:
            L(em.outputs[0], b.inputs["Emission"])
            if "Emission Strength" in b.inputs:
                b.inputs["Emission Strength"].default_value = 1.15
    m.use_backface_culling = not double_sided
    return m


def assign(d):
    B = mat(d, "body", double_sided=False)
    H = mat(d, "head", double_sided=True)
    C = mat(d, "coat", double_sided=True)
    A = mat(d, "acc", double_sided=True, emissive=True)
    GL = mat(d, "glass", glass=True)
    L = mat(d, "lash", alpha=True)

    for n, ms in (("Skin", (B, H)), ("Hair", (H,)), ("Coat", (C,)), ("Acc", (A,)), ("Glass", (GL,)), ("Lashes", (L,))):
        if n not in bpy.data.objects:
            continue
        me = bpy.data.objects[n].data
        me.materials.clear()
        for m in ms:
            me.materials.append(m)
        if n == "Skin":
            x = np.zeros(len(me.polygons), int)
            me.attributes["mat"].data.foreach_get("value", x)
            me.polygons.foreach_set("material_index", x)
        else:
            me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), int))
        me.update()

#!/usr/bin/env python3
"""EEVEE preview renders for the Pillar sunburst set piece.

Run:
  & 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' -b --factory-startup -P tools/pillar_sunburst/render_previews.py -- [all|full|hero|mid|three]

Reads godot/hula/art/pillar_sunburst.glb + pillar_sunburst.json, re-colours every
node from the palette (emission, like the level), adds a 2.7 m blocky robot-suit
mannequin for composition checks, and writes PNGs to preview/pillar_sunburst/.
"""
import bpy
import json
import os
import sys
from math import atan, tan, radians
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GLB = os.path.join(ROOT, "godot", "hula", "art", "pillar_sunburst.glb")
PALJSON = os.path.join(ROOT, "godot", "hula", "art", "pillar_sunburst.json")
OUT = os.path.join(ROOT, "preview", "pillar_sunburst")
os.makedirs(OUT, exist_ok=True)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["all"]
SHOTS = ["full", "hero", "mid", "three"]
if ARGS and ARGS[0] != "all":
    SHOTS = [a for a in ARGS if a in SHOTS]


def hex_lin(h):
    h = h.lstrip("#")

    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(f(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def G(x, y, z):
    """Godot coords -> Blender coords."""
    return (x, -z, y)


# ---------------------------------------------------------------------------
# palette-driven preview materials
# ---------------------------------------------------------------------------
def palette_material(name, info):
    rgb = hex_lin(info["color"])
    kind = info["kind"]
    m = bpy.data.materials.new("pv_" + name)
    m.use_nodes = True
    m.use_backface_culling = False
    b = m.node_tree.nodes.get("Principled BSDF")
    if kind == "lit":
        b.inputs["Base Color"].default_value = (*rgb, 1.0)
        b.inputs["Roughness"].default_value = 0.40
        b.inputs["Metallic"].default_value = 0.55 if "trim" in name else 0.20
        b.inputs["Emission Color"].default_value = (*rgb, 1.0)
        b.inputs["Emission Strength"].default_value = 0.30 if "trim" in name else 0.42
    else:
        emit = {"glow": 0.90, "neon": 0.97}.get(kind, 0.9)
        b.inputs["Base Color"].default_value = (rgb[0] * 0.32, rgb[1] * 0.32, rgb[2] * 0.32, 1.0)
        b.inputs["Roughness"].default_value = 0.5
        b.inputs["Metallic"].default_value = 0.0
        b.inputs["Emission Color"].default_value = (*rgb, 1.0)
        b.inputs["Emission Strength"].default_value = emit
    return m


def plain_material(name, rgb, metallic=0.0, rough=0.45, emit=0.05, emit_col=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    ec = emit_col if emit_col is not None else rgb
    b.inputs["Emission Color"].default_value = (*ec, 1.0)
    b.inputs["Emission Strength"].default_value = emit
    return m


# ---------------------------------------------------------------------------
# mannequin (2.7 m robot-suit silhouette, stands with feet on y=0 at origin)
# ---------------------------------------------------------------------------
def make_mannequin():
    dark = plain_material("mq_dark", (0.035, 0.045, 0.085), 0.65, 0.36, 0.03)
    steel = plain_material("mq_steel", (0.30, 0.36, 0.48), 0.75, 0.30, 0.04)
    red = plain_material("mq_red", (0.42, 0.025, 0.03), 0.25, 0.42, 0.10)
    gold = plain_material("mq_gold", (0.80, 0.42, 0.06), 0.8, 0.3, 0.10)
    visor = plain_material("mq_visor", (0.02, 0.3, 0.4), 0.0, 0.2, 2.6, (0.05, 0.75, 1.0))
    core = plain_material("mq_core", (0.5, 0.2, 0.02), 0.0, 0.25, 2.2, (1.0, 0.5, 0.06))
    objs = []

    def box(name, size, pos, mat):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=G(*pos))
        o = bpy.context.active_object
        o.name = name
        o.scale = (size[0], size[2], size[1])  # blender (x, depth, up)
        o.data.materials.append(mat)
        objs.append(o)
        return o

    def ball(name, rad, pos, mat, scale=(1, 1, 1)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=rad, location=G(*pos))
        o = bpy.context.active_object
        o.name = name
        o.scale = (scale[0], scale[2], scale[1])
        o.data.materials.append(mat)
        for p in o.data.polygons:
            p.use_smooth = True
        objs.append(o)
        return o

    # legs / boots
    for sx in (-1, 1):
        box("boot", (0.30, 0.16, 0.46), (sx * 0.24, 0.08, 0.05), steel)
        box("shin", (0.22, 0.52, 0.24), (sx * 0.24, 0.44, 0.0), dark)
        ball("knee", 0.135, (sx * 0.24, 0.74, 0.04), gold)
        box("thigh", (0.25, 0.52, 0.27), (sx * 0.24, 1.0, 0.0), steel)
    box("pelvis", (0.66, 0.28, 0.36), (0.0, 1.33, 0.0), dark)
    box("belt", (0.72, 0.09, 0.39), (0.0, 1.44, 0.0), gold)
    # torso
    box("torso", (0.84, 0.66, 0.48), (0.0, 1.85, 0.0), red)
    box("chest_plate", (0.62, 0.30, 0.10), (0.0, 1.94, 0.24), steel)
    ball("core", 0.115, (0.0, 1.92, 0.30), core)
    box("abdomen", (0.52, 0.26, 0.38), (0.0, 1.50, 0.0), dark)
    # shoulders / arms
    for sx in (-1, 1):
        ball("pauldron", 0.25, (sx * 0.56, 2.12, 0.0), steel, (1.05, 1.0, 0.95))
        box("upper_arm", (0.19, 0.46, 0.22), (sx * 0.66, 1.84, 0.0), dark)
        ball("elbow", 0.12, (sx * 0.68, 1.58, 0.02), gold)
        box("forearm", (0.23, 0.48, 0.25), (sx * 0.70, 1.31, 0.03), red)
        ball("fist", 0.16, (sx * 0.70, 1.02, 0.05), steel)
    # head
    box("neck", (0.22, 0.14, 0.22), (0.0, 2.22, 0.0), dark)
    box("head", (0.36, 0.36, 0.34), (0.0, 2.45, 0.0), steel)
    box("visor", (0.28, 0.07, 0.05), (0.0, 2.46, 0.19), visor)
    box("crest", (0.07, 0.16, 0.16), (0.0, 2.68, 0.0), gold)
    box("ear_l", (0.07, 0.14, 0.14), (-0.21, 2.47, 0.0), gold)
    box("ear_r", (0.07, 0.14, 0.14), (0.21, 2.47, 0.0), gold)
    for o in objs:
        o["mannequin"] = True
    return objs


# ---------------------------------------------------------------------------
# scene
# ---------------------------------------------------------------------------
def setup_world():
    w = bpy.data.worlds.new("pv_world")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Y"], ramp.inputs[0])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    cr = ramp.color_ramp
    cr.elements[0].position = 0.28
    cr.elements[0].color = (0.0025, 0.0018, 0.010, 1.0)
    cr.elements[1].position = 0.74
    cr.elements[1].color = (0.030, 0.010, 0.070, 1.0)
    mid = cr.elements.new(0.52)
    mid.color = (0.014, 0.006, 0.040, 1.0)
    bg.inputs["Strength"].default_value = 1.0


def add_area(name, loc, target, energy, size, color):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.size = size
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = G(*loc)
    d = Vector(G(*target)) - Vector(G(*loc))
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return ob


def make_camera():
    cd = bpy.data.cameras.new("pv_cam")
    cd.sensor_width = 36.0
    cd.clip_start = 0.1
    cd.clip_end = 200.0
    cam = bpy.data.objects.new("pv_cam", cd)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def aim(cam, loc, target, half_extent):
    cam.location = G(*loc)
    d = Vector(G(*target)) - Vector(G(*loc))
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = 18.0 * d.length / half_extent


def try_bloom(scene):
    """Fog-glow bloom through the 5.x compositor node group (optional)."""
    scene.render.use_compositing = False
    try:
        ng = bpy.data.node_groups.new("pv_comp", "CompositorNodeTree")
        ng.interface.new_socket(name="Image", in_out='OUTPUT', socket_type='NodeSocketColor')
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        out = ng.nodes.new("NodeGroupOutput")
        gl.inputs["Type"].default_value = "Bloom"
        gl.inputs["Quality"].default_value = "High"
        gl.inputs["Threshold"].default_value = 0.80
        gl.inputs["Strength"].default_value = 0.50
        gl.inputs["Size"].default_value = 0.60
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
        ng.links.new(gl.outputs["Image"], out.inputs[0])
        scene.compositing_node_group = ng
        scene.render.use_compositing = True
        print("PV bloom enabled")
    except Exception as ex:  # pragma: no cover
        scene.render.use_compositing = False
        print("PV bloom unavailable:", ex)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 48
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.0
    scene.render.film_transparent = False

    with open(PALJSON, "r", encoding="utf-8") as f:
        pal = json.load(f)
    origin = pal["origin"]

    bpy.ops.import_scene.gltf(filepath=GLB)
    bpy.context.view_layer.update()
    pv_mats = {n: palette_material(n, info) for n, info in pal["nodes"].items()}
    for ob in list(bpy.data.objects):
        if ob.type == 'MESH' and ob.name in pv_mats:
            ob.data.materials.clear()
            ob.data.materials.append(pv_mats[ob.name])
    # glTF import does not create the empty if it has no children? it does; keep as is.

    setup_world()
    add_area("key", (-5.0, 7.0, 9.5), (0, 1.6, 0), 700.0, 5.0, (1.0, 0.93, 0.86))
    add_area("fill", (6.0, 3.2, 8.5), (0, 1.3, 0), 380.0, 5.0, (1.0, 0.80, 0.72))
    add_area("rim", (4.5, 3.4, 1.6), (0, 1.5, 0), 420.0, 3.0, (0.62, 0.78, 1.0))
    try_bloom(scene)

    mannequin = make_mannequin()
    suit_root = None
    cam = make_camera()

    def set_suit(vis):
        for o in mannequin:
            o.hide_render = not vis

    def render(name, res, loc, target, half, suit):
        set_suit(suit)
        aim(cam, loc, target, half)
        scene.render.resolution_x = res
        scene.render.resolution_y = res
        scene.render.resolution_percentage = 100
        path = os.path.join(OUT, name)
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        print("PV rendered", path)

    if "full" in SHOTS:
        render("poster_full.png", 1400, (0.0, 1.55, 17.0), (0.0, 1.55, 0.0), 8.75, False)
    if "hero" in SHOTS:
        render("poster_hero.png", 1400, (0.0, 1.55, 17.0), (0.0, 1.55, 0.0), 8.75, True)
    if "mid" in SHOTS:
        render("hero_mid.png", 1200, (0.0, 1.80, 8.4), (0.0, 1.55, 0.0), 5.3, True)
    if "three" in SHOTS:
        render("three_quarter.png", 1200, (5.9, 2.3, 10.6), (0.0, 1.35, 0.0), 6.4, True)


if __name__ == "__main__":
    main()

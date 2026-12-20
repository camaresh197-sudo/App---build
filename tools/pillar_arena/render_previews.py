"""Render EEVEE previews of pillar_arena.glb using pillar_arena.json as the preview palette.

Run (from repo root):
  & 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' -b --factory-startup -P tools/pillar_arena/render_previews.py

Writes preview/pillar_arena/arena_high.png, arena_from_floor.png, arena_from_stage.png.
Also re-imports the GLB and prints node / triangle / bounds checks (Blender re-import check).
"""
import bpy
import json
import math
import os
import sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
GLB = os.path.join(ROOT, "godot", "hula", "art", "pillar_arena.glb")
PAL_JSON = os.path.join(ROOT, "godot", "hula", "art", "pillar_arena.json")
OUT_DIR = os.path.join(ROOT, "preview", "pillar_arena")
os.makedirs(OUT_DIR, exist_ok=True)


def hexlin(h):
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def g2b(p):
    """Godot (x, y up, z) -> Blender (x, -z, y up)."""
    return Vector((p[0], -p[2], p[1]))


def make_palette_material(name, color, kind):
    """Preview look: palette driven. Unshaded kinds become emissive; lit keeps a small
    self-lit floor so the flat palette colour still reads on the dusk side."""
    lin = hexlin(color)
    mat = bpy.data.materials.new("PV_" + name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*lin, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.82
    bsdf.inputs["Metallic"].default_value = 0.0
    if kind == "neon":
        bsdf.inputs["Emission Color"].default_value = (*lin, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 3.2
        bsdf.inputs["Base Color"].default_value = (lin[0] * 0.3, lin[1] * 0.3, lin[2] * 0.3, 1.0)
    elif kind == "glow":
        bsdf.inputs["Emission Color"].default_value = (*lin, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 1.65
        bsdf.inputs["Base Color"].default_value = (lin[0] * 0.4, lin[1] * 0.4, lin[2] * 0.4, 1.0)
    elif kind == "sky":
        bsdf.inputs["Emission Color"].default_value = (*lin, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 4.2
        bsdf.inputs["Base Color"].default_value = (lin[0] * 0.25, lin[1] * 0.25, lin[2] * 0.25, 1.0)
    else:
        bsdf.inputs["Emission Color"].default_value = (*lin, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.34
    return mat


def build_world():
    w = bpy.data.worlds.new("PV_DuskWorld")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mathn = nt.nodes.new("ShaderNodeMath")
    mathn.operation = "MULTIPLY_ADD"
    mathn.inputs[1].default_value = 0.5
    mathn.inputs[2].default_value = 0.5
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "EASE"
    # remove defaults, add sunset gradient stops (view direction Z, 0.5 = horizon)
    while len(cr.elements) > 1:
        cr.elements.remove(cr.elements[-1])
    stops = [
        (0.00, "#0b0d20"),
        (0.42, "#18183a"),
        (0.49, "#4a2a62"),
        (0.505, "#d85a62"),
        (0.535, "#ff9a55"),
        (0.58, "#c85f7a"),
        (0.66, "#6a3f8a"),
        (0.80, "#2b2a66"),
        (1.00, "#101636"),
    ]
    first = cr.elements[0]
    first.position, first.color = stops[0][0], (*hexlin(stops[0][1]), 1.0)
    for pos, h in stops[1:]:
        e = cr.elements.new(pos)
        e.color = (*hexlin(h), 1.0)
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mathn.inputs[0])
    nt.links.new(mathn.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return w


def add_sun_disc():
    """Big low sun in the sky behind the far stands (same direction as the level sun)."""
    mat = bpy.data.materials.new("PV_SunDisc")
    mat.use_nodes = True
    b = mat.node_tree.nodes.get("Principled BSDF")
    col = (*hexlin("#ffd98a"), 1.0)
    b.inputs["Base Color"].default_value = col
    b.inputs["Emission Color"].default_value = col
    b.inputs["Emission Strength"].default_value = 2.2
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=18.0, location=g2b((-78.0, 40.0, -330.0)))
    obj = bpy.context.active_object
    obj.name = "PV_Sun"
    obj.data.materials.append(mat)
    obj.visible_shadow = False


def add_preview_ground():
    mat = bpy.data.materials.new("PV_FarGround")
    mat.use_nodes = True
    b = mat.node_tree.nodes.get("Principled BSDF")
    lin = hexlin("#131c2c")
    b.inputs["Base Color"].default_value = (*lin, 1.0)
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Emission Color"].default_value = (*lin, 1.0)
    b.inputs["Emission Strength"].default_value = 0.25
    bpy.ops.mesh.primitive_plane_add(size=4000.0, location=(0.0, 0.0, -0.19))
    obj = bpy.context.active_object
    obj.name = "PV_FarGround"
    obj.data.materials.append(mat)


def add_light(name, kind, energy, color, loc_g=None, target_g=None, size=20.0, sun_pos_g=None):
    data = bpy.data.lights.new(name, type=kind)
    data.energy = energy
    data.color = color
    if kind == "AREA":
        data.shape = "DISK"
        data.size = size
    elif kind == "SUN":
        data.angle = 0.06
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    if kind == "SUN":
        pb = g2b(sun_pos_g)
        target = Vector((0.0, 0.0, 5.0))
        obj.location = pb
        obj.rotation_euler = (target - pb).to_track_quat("-Z", "Y").to_euler()
    else:
        pb = g2b(loc_g)
        obj.location = pb
        if target_g is not None:
            tb = g2b(target_g)
            obj.rotation_euler = (tb - pb).to_track_quat("-Z", "Y").to_euler()
    return obj


def setup_lights():
    # low warm sunset key from behind the far stands (level sun direction)
    add_light("PV_SunKey", "SUN", 2.2, (1.0, 0.56, 0.34), sun_pos_g=(-78.0, 3.0, -330.0))
    # cool twilight fill from the camera side of the bowl
    add_light("PV_FillCool", "AREA", 13000.0, (0.52, 0.62, 1.0),
              loc_g=(55.0, 60.0, 85.0), target_g=(0.0, 12.0, 0.0), size=48.0)
    # warm bounce from the other side
    add_light("PV_FillWarm", "AREA", 11000.0, (1.0, 0.64, 0.46),
              loc_g=(-60.0, 46.0, 42.0), target_g=(0.0, 10.0, 0.0), size=42.0)
    # overhead soft violet fill to open the bowl shadows
    add_light("PV_Top", "AREA", 9000.0, (0.68, 0.58, 0.95),
              loc_g=(0.0, 96.0, 0.0), target_g=(0.0, 0.0, 0.0), size=60.0)
    # a few warm practical pools around the floodlight-side bowl
    for ang in (11.25, 101.25, 191.25, 281.25):
        a = math.radians(ang)
        add_light("PV_Pool%d" % int(ang), "POINT", 2600.0, (1.0, 0.86, 0.64),
                  loc_g=(50.0 * math.sin(a), 31.0, 50.0 * math.cos(a)))


def make_camera(name, pos_g, target_g, lens):
    cam_data = bpy.data.cameras.new("PV_Cam_" + name)
    cam_data.lens = lens
    cam_data.sensor_width = 36.0
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.clip_start = 0.2
    cam_data.clip_end = 3000.0
    cam = bpy.data.objects.new("PV_Cam_" + name, cam_data)
    bpy.context.scene.collection.objects.link(cam)
    pb = g2b(pos_g)
    tb = g2b(target_g)
    cam.location = pb
    cam.rotation_euler = (tb - pb).to_track_quat("-Z", "Y").to_euler()
    return cam


def setup_render():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    try:
        sc.eevee.taa_render_samples = 24
    except Exception:
        pass
    for attr, val in (("use_shadows", True), ("use_raytracing", True)):
        try:
            setattr(sc.eevee, attr, val)
        except Exception:
            pass
    try:
        sc.eevee.ray_tracing_method = "SCREEN"
    except Exception:
        pass
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.film_transparent = False
    sc.render.use_file_extension = True
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0


def apply_palette(palette):
    nodes = palette["nodes"]
    missing = []
    used = set()
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.name.startswith("PV_"):
            continue
        key = None
        if obj.name in nodes:
            key = obj.name
        else:
            for k in nodes:
                if obj.name.startswith(k):
                    if key is None or len(k) > len(key):
                        key = k
        if key is None:
            missing.append(obj.name)
            continue
        ent = nodes[key]
        obj.data.materials.clear()
        obj.data.materials.append(make_palette_material(key, ent["color"], ent.get("kind", "lit")))
        obj.visible_shadow = True
        used.add(key)
    unused = [k for k in nodes if k not in used]
    return missing, unused


def check_import():
    tri_total = 0
    minv = [1e9, 1e9, 1e9]
    maxv = [-1e9, -1e9, -1e9]
    bad_high = []
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    for obj in mesh_objs:
        me = obj.data
        me.calc_loop_triangles()
        tri_total += len(me.loop_triangles)
        mw = obj.matrix_world
        for v in me.vertices:
            wb = mw @ v.co
            # Blender (x, y, z) -> Godot (x, z, -y)
            gx, gy, gz = wb.x, wb.z, -wb.y
            minv[0] = min(minv[0], gx); minv[1] = min(minv[1], gy); minv[2] = min(minv[2], gz)
            maxv[0] = max(maxv[0], gx); maxv[1] = max(maxv[1], gy); maxv[2] = max(maxv[2], gz)
            if gx * gx + gz * gz < 21.0 * 21.0 and gy > 0.3:
                bad_high.append((obj.name, gy))
    names = sorted(o.name for o in mesh_objs)
    print("REIMPORT_MESH_NODES", len(names))
    print("REIMPORT_TRIS", tri_total)
    print("REIMPORT_BOUNDS_MIN", [round(x, 3) for x in minv])
    print("REIMPORT_BOUNDS_MAX", [round(x, 3) for x in maxv])
    print("REIMPORT_CENTER_CLEARANCE_VIOLATIONS", len(bad_high))
    print("REIMPORT_NODE_NAMES", ",".join(names))
    return names, tri_total, minv, maxv, len(bad_high)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with open(PAL_JSON, "r", encoding="utf-8") as f:
        palette = json.load(f)
    bpy.ops.import_scene.gltf(filepath=GLB)
    names, tri_total, minv, maxv, bad = check_import()
    missing, unused = apply_palette(palette)
    print("PALETTE_MISSING_FOR_MESHES", missing)
    print("PALETTE_UNUSED_KEYS", unused)

    setup_render()
    bpy.context.scene.world = build_world()
    add_sun_disc()
    add_preview_ground()
    setup_lights()

    views = [
        ("arena_high",        (104.0, 52.0, 26.0), (0.0, 14.0, -2.0),  20.0),
        ("arena_from_floor",  (-8.0, 1.7, 23.5),   (0.0, 9.2, -26.0),  21.0),
        ("arena_from_stage",  (0.0, 90.0, 48.0),   (0.0, 2.0, -4.0),   15.0),
    ]
    # optional filter on argv after '--': view names
    only = None
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1:]
        if args:
            only = set(args)
    for name, pos, target, lens in views:
        if only and name not in only:
            continue
        cam = make_camera(name, pos, target, lens)
        bpy.context.scene.camera = cam
        bpy.context.scene.render.filepath = os.path.join(OUT_DIR, name + ".png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", bpy.context.scene.render.filepath)


if __name__ == "__main__":
    main()

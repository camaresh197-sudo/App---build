"""Render a contact sheet of the mama model: blender -b --factory-startup -P mama_view.py -- <glb|blend> <out.png> [--vc]
--vc : force vertex colors into the base colour (raw Godot export, no texture)"""
import bpy, math, sys, os
from mathutils import Vector
args = sys.argv[sys.argv.index("--") + 1:]
src, out = args[0], os.path.abspath(args[1]); VC = "--vc" in args
RES = (320, 520)
if src.endswith(".blend"):
    bpy.ops.wm.open_mainfile(filepath=src)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
scn = bpy.context.scene
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
if VC:
    for o in meshes:
        for i, m in enumerate(o.data.materials):
            m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); ou = nt.nodes.new("ShaderNodeOutputMaterial")
            ca = nt.nodes.new("ShaderNodeVertexColor"); ca.layer_name = "Color"
            nt.links.new(ca.outputs["Color"], bsdf.inputs["Base Color"]); bsdf.inputs["Roughness"].default_value = 0.6
            nt.links.new(bsdf.outputs[0], ou.inputs[0])
scn.render.engine = "CYCLES"; scn.cycles.samples = 24; scn.cycles.use_denoising = True; scn.cycles.device = "CPU"
scn.render.resolution_x, scn.render.resolution_y = RES
w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.35, 0.3, 0.42, 1); w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
for nm, en, rx, rz in (("k", 3.0, 50, -30), ("f", 1.2, 70, 150), ("r", 1.5, 60, 200)):
    o = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); scn.collection.objects.link(o)
    o.data.energy = en; o.rotation_euler = (math.radians(rx), 0, math.radians(rz))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam); scn.camera = cam
tiles = []
views = [("front", 0, 0, 5.2, 0.95, 28), ("side", 90, 0, 5.2, 0.95, 28), ("back", 180, 0, 5.2, 0.95, 28), ("head", 0, 0, 1.5, 1.68, 20), ("torso", 0, 0, 2.4, 1.2, 26), ("legs", 25, 0, 2.6, 0.55, 26)]
d = os.path.dirname(out); os.makedirs(d, exist_ok=True)
for nm, yaw, _, dist, zc, fov in views:
    a = math.radians(yaw)
    # Godot/our model faces +Z (Y-up); after glTF import Blender is Z-up and the model faces -Y
    cam.location = (math.sin(a) * dist, -math.cos(a) * dist, zc)
    cam.data.angle = math.radians(fov)
    dirv = Vector((0, 0, zc)) - cam.location
    cam.rotation_euler = dirv.to_track_quat("-Z", "Y").to_euler()
    p = os.path.join(d, "_t_%s.png" % nm); scn.render.filepath = p; bpy.ops.render.render(write_still=True); tiles.append(p)
from PIL import Image
ims = [Image.open(t) for t in tiles]
sh = Image.new("RGB", (RES[0] * 3, RES[1] * 2))
for i, im in enumerate(ims):
    sh.paste(im, ((i % 3) * RES[0], (i // 3) * RES[1]))
sh.save(out); print("SHEET", out)

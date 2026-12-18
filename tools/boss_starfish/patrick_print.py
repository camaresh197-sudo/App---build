# The tee's paper print: render his own head orthographically, lay it on a cream sheet with a
# faint edge, and map that sheet on a flat quad on the tee's front (the v41 feature, ported to
# the v42 body). Runs after patrick_body.py so the tee exists.
import bpy, bmesh, math, os
from mathutils import Vector

PC = Vector((0.004, 0.0, 1.05))          # paper centre on the tee front
PW, PH = 0.122, 0.152                    # metres
TILT = math.radians(-4.5)

def _tee_front_y(z):
    r = 0.222 + (0.238 - 0.222) * (z - 0.96) / (1.17 - 0.96)
    return -r * math.cos(math.pi / 8) * 0.62

def build_print(head, out_dir):
    from PIL import Image, ImageChops, ImageDraw
    scn = bpy.context.scene
    # ---- render the head alone on white
    w = scn.world or bpy.data.worlds.new("w")
    scn.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    old_col = tuple(bg.inputs["Color"].default_value)
    old_str = bg.inputs["Strength"].default_value
    bg.inputs["Color"].default_value = (1, 1, 1, 1); bg.inputs["Strength"].default_value = 1.0
    cam = bpy.data.objects.new("printcam", bpy.data.cameras.new("printcam"))
    scn.collection.objects.link(cam)
    hc = sum((head.matrix_world @ v.co for v in head.data.vertices), Vector()) / len(head.data.vertices)
    cam.location = hc + Vector((0, -2.0, 0)); cam.data.type = "ORTHO"; cam.data.ortho_scale = 0.62
    cam.rotation_euler = ((hc - cam.location).to_track_quat("-Z", "Y")).to_euler()
    prev_cam = scn.camera; prev_res = (scn.render.resolution_x, scn.render.resolution_y)
    scn.camera = cam
    scn.render.resolution_x = scn.render.resolution_y = 1024
    scn.cycles.samples = 32
    png = os.path.join(out_dir, "patrick_shirt_print.png")
    scn.render.filepath = png
    bpy.ops.render.render(write_still=True)
    scn.camera = prev_cam
    scn.render.resolution_x, scn.render.resolution_y = prev_res
    bg.inputs["Color"].default_value = old_col; bg.inputs["Strength"].default_value = old_str
    bpy.data.objects.remove(cam, do_unlink=True)
    # ---- the sheet of paper
    im = Image.open(png).convert("RGB").resize((880, 880), Image.LANCZOS)
    sheet = Image.new("RGB", (976, 1216), (255, 255, 255))
    sheet.paste(im, (48, 80))
    sheet = ImageChops.multiply(sheet, Image.new("RGB", (976, 1216), (250, 244, 226)))
    ImageDraw.Draw(sheet).rectangle((0, 0, 975, 1215), outline=(205, 198, 180), width=8)
    paper = os.path.join(out_dir, "patrick_shirt_paper.png")
    sheet.save(paper)
    # ---- quad on the tee front, textured with the sheet
    mat = bpy.data.materials.new("tee_paper"); mat.use_nodes = True
    nt = mat.node_tree; bsdf = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = bpy.data.images.load(paper)
    uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "UVMap"      # explicit UV0: exporter wrote texCoord -1 without it
    nt.links.new(uvn.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    cx, cz = PC.x, PC.z
    hw, hh = PW / 2, PH / 2
    pts = []
    for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        lx, lz = u * hw, v * hh
        x = cx + lx * math.cos(TILT) - lz * math.sin(TILT)
        z = cz + lx * math.sin(TILT) + lz * math.cos(TILT)
        pts.append(Vector((x, _tee_front_y(z) - 0.004, z)))
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    f = bm.faces.new(vs)
    uv = bm.loops.layers.uv.new("UVMap")
    for loop, t in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): loop[uv].uv = t
    me = bpy.data.meshes.new("shirt_paper"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("shirt_paper", me); scn.collection.objects.link(o)
    o.data.materials.append(mat)
    if o.data.polygons[0].normal.y > 0: o.data.flip_normals()
    print("PRINT paper %.3f x %.3f at y %.3f" % (PW, PH, _tee_front_y(cz) - 0.004))
    return o

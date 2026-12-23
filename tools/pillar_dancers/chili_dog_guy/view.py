"""Quick look at any stage in Cycles. Usage: blender -b FILE.blend --factory-startup -P view.py -- OUT.png [cam=front|side|back|34|head|head34|chest|hip|feet|x,y,z,tx,ty,tz,ortho] [samples] [W] [H] [clay]
Several cams: comma-free names joined with + make one sheet."""
import bpy, sys, math, os
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]; OUT, cams, spp, W, H = a[0], a[1].split("+"), int(a[2]) if len(a) > 2 else 16, int(a[3]) if len(a) > 3 else 520, int(a[4]) if len(a) > 4 else 900; clay = len(a) > 5 and a[5] == "clay"
CAM = dict(front=(0, -6, .96, 0, 0, .96, 2.05), side=(6, 0, .96, 0, 0, .96, 2.05), back=(0, 6, .96, 0, 0, .96, 2.05), q=(-3.4, -5, 1.2, 0, 0, .96, 2.05), qb=(3.4, 5, 1.2, 0, 0, .96, 2.05),
    head=(0, -3, 1.66, 0, 0, 1.66, .46), head34=(1.35, -2.7, 1.68, 0, 0, 1.66, .46), headr=(-1.35, -2.7, 1.68, 0, 0, 1.66, .46), heads=(3, 0, 1.66, 0, .02, 1.66, .46), headb=(0, 3, 1.66, 0, 0, 1.66, .46), headt=(-.8, -1.6, 3.6, 0, .02, 1.72, .46),
    chest=(0, -4, 1.28, 0, 0, 1.28, .80), hip=(0, -4, .86, 0, 0, .86, .80), feet=(-.6, -4, 1.0, 0, -.05, .09, .60), knees=(0, -4, .5, 0, 0, .5, .6), handr=(-.9, -3, 1.4, -.62, -.05, .98, .42))
sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = spp; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3; sc.render.resolution_x = W; sc.render.resolution_y = H; sc.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.62, .62, .68, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .55
for rot, e, c in (((55, 0, 32), 2.6, (1, .97, .92)), ((70, 0, -55), .9, (1, .9, .8)), ((60, 0, 170), 1.2, (.7, .82, 1))):
    l = bpy.data.lights.new("s", "SUN"); l.energy = e; l.color = c; l.angle = .15; o = bpy.data.objects.new("s", l); o.rotation_euler = [math.radians(v) for v in rot]; sc.collection.objects.link(o)
if len(a) > 5 and a[5] == "tag":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from atlas import TAGS; import numpy as np
    CO = dict(skin="d9a184", scalp="3a2618", mouth="5a1c20", socket="a06050", teeth="f0ece0", tongue="c05a60", eye="e8e8e4", brow="2e1c12", hair="6b4a2c", jeans="35373a", thread="9a9a98", tee="e6dfcc", rib="d8d0bc", flannel="7a4454", button="4a3422", coat="7a5a38", collar="84623e", pocket="805f3b", patch="5c3f26", fur="8a683f", bun="d99a4c", sausage="a03018", chili="6e2410", cheese="f0b030", onion="f4f0dc", mustard="f0b818", gunbun="e0a040", gunred="a83020", gunchili="6e2410", steel="8a919a", wood="6a4224", metal="a0a0a0", black="1a1a1c", lens="101018", phone_case="2a2c30", phone_cracked="30343c", phone_glow="60b8e0", phone_stickers="70707c", strap="26262a", sling="6a4526", pack="b08a52", pack_f="b8925a", zip="3a3a3a", screen="101020", joy_b="28a0e0", joy_r="e84040", lan="2890d8", gold="ffd860", glass="ffffff", shoe="6a5038", shoe_sole="d8d0bc", shoe_in="2a2018", tongue_s="7a5a40", lace="e0dcd0", steam="ffffff")
    ms = [bpy.data.materials.new(t) for t in TAGS]
    for m, t in zip(ms, TAGS): m.use_nodes = True; c = [int(CO[t][i:i + 2], 16) / 255 for i in (0, 2, 4)]; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*[v ** 2.2 for v in c], 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .6
    for o in list(bpy.data.objects):
        if o.type != "MESH": continue
        if o.name in (["Glass"] + (["Fur"] if "nofur" in a else [])): bpy.data.objects.remove(o); continue
        me = o.data; t = np.zeros(len(me.polygons), np.int32); me.attributes["tag"].data.foreach_get("value", t); me.materials.clear(); [me.materials.append(m) for m in ms]; me.polygons.foreach_set("material_index", t)
if len(a) > 5 and a[5].startswith("tex="):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mats; mats.assign(a[5][4:])
if clay:
    m = bpy.data.materials.new("clay"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.55, .5, .46, 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .6; bpy.context.view_layer.material_override = m
cd = bpy.data.cameras.new("c"); cd.type = "ORTHO"; co = bpy.data.objects.new("c", cd); sc.collection.objects.link(co); sc.camera = co; fs = []
for i, c in enumerate(cams):
    v = CAM[c] if c in CAM else [float(q) for q in c.split(",")]; co.location = v[:3]; co.rotation_euler = (Vector(v[3:6]) - Vector(v[:3])).to_track_quat("-Z", "Y").to_euler(); cd.ortho_scale = v[6] * (max(W, H) / H); f = OUT.replace(".png", f"_{i}.png"); sc.render.filepath = f; bpy.ops.render.render(write_still=True); fs.append(f)
import numpy as np
ims = []
for f in fs: im = bpy.data.images.load(f); p = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(p); ims.append(p.reshape(H, W, 4)); os.remove(f)
S = np.concatenate(ims, 1); o = bpy.data.images.new("o", S.shape[1], H); o.pixels.foreach_set(S.ravel()); o.filepath_raw = OUT; o.file_format = "PNG"; o.save()

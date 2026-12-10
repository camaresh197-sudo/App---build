# render_anims.py: contact sheet (and optional video) of Jeff's actions (Wren v37).
# Run: <python with bpy> tools/boss_jeff/render_anims.py <jeff_boss.blend> <out dir> [--video] [--only a,b]
#   sheet: one row per action, 7 evenly spaced frames, 3/4 front view (walk also from the side): jeff_anim_sheet.png
#   video: every action back to back at 30 fps, 3/4 view, with its name burnt in: jeff_anims.mp4 (needs ffmpeg)
import bpy, math, os, sys, subprocess
from mathutils import Vector
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
BLEND, OUT = args[0], args[1]
VIDEO = "--video" in args
ONLY = args[args.index("--only") + 1].split(",") if "--only" in args else None
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=BLEND)
scn = bpy.context.scene
rig = bpy.data.objects["JeffRig"]
scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.render.use_persistent_data = True; scn.cycles.samples = 16; scn.cycles.use_denoising = True; scn.cycles.denoiser = "OPENIMAGEDENOISE"
scn.render.resolution_x, scn.render.resolution_y = 300, 380
w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.26, 0.38, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
for nm, en, rx, rz in (("sun", 3.5, 50, -30), ("fill", 1.2, 70, 150)):
    o = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); scn.collection.objects.link(o)
    o.data.energy = en; o.rotation_euler = (math.radians(rx), 0, math.radians(rz))
import bmesh
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=4)
me = bpy.data.meshes.new("floor"); bm.to_mesh(me); fl = bpy.data.objects.new("floor", me); scn.collection.objects.link(fl)
fm = bpy.data.materials.new("floor"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.045, 0.016, 0.065, 1); me.materials.append(fm)
# matte floor and clamped bounces: at 10 samples a glossy floor threw white speckles ("sparkles") under him
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
fm.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.0
scn.cycles.sample_clamp_direct = 3.0; scn.cycles.sample_clamp_indirect = 1.0
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam); scn.camera = cam
cam.data.lens = 50
def view(yaw, dist=5.6, z=1.3, tz=1.05, ty=0.0):
    a = math.radians(yaw)
    cam.location = (-math.sin(a) * dist, ty - math.cos(a) * dist, z)
    cam.rotation_euler = (Vector((0, ty, tz)) - cam.location).to_track_quat("-Z", "Y").to_euler()
CAMS = {"knockout": dict(yaw=70, dist=6.2, z=1.3, tz=0.7, ty=-0.8)}   # he falls forward: watch from the side
def view_for(name, yaw=-35):
    view(**CAMS.get(name, dict(yaw=yaw)))
acts = [a for a in bpy.data.actions if not ONLY or a.name in ONLY]
order = ["idle", "walk", "dance", "sing", "wave", "hat_tip", "double_take", "hit", "knockout"]
acts.sort(key=lambda a: order.index(a.name) if a.name in order else 99)
def shot(path):
    scn.render.filepath = path; bpy.ops.render.render(write_still=True)
from PIL import Image, ImageDraw
rows = []
for act in acts:
    rig.animation_data.action = act
    s, e = map(int, act.frame_range)
    for yaw in ((-35, 90) if act.name == "walk" else (-35,)):
        view_for(act.name, yaw)
        tiles = []
        for i in range(7):
            f = round(s + (e - s) * i / 6); scn.frame_set(f)
            p = os.path.join(OUT, "_t.png"); shot(p)
            im = Image.open(p).convert("RGB"); ImageDraw.Draw(im).text((6, 4), "%s f%d%s" % (act.name, f, " side" if yaw == 90 else ""), fill=(255, 255, 255))
            tiles.append(im)
        rows.append(tiles)
        print("sheet row", act.name, yaw, flush=True)
W, H = 300, 380
sheet = Image.new("RGB", (W * 7, H * len(rows)), (20, 16, 26))
for r, tiles in enumerate(rows):
    for c, im in enumerate(tiles): sheet.paste(im, (c * W, r * H))
sheet.save(os.path.join(OUT, "jeff_anim_sheet.png")); print("wrote", os.path.join(OUT, "jeff_anim_sheet.png"))
if VIDEO:
    fdir = os.path.join(OUT, "_frames"); os.makedirs(fdir, exist_ok=True)
    n = 0; view(-35)
    scn.render.resolution_x, scn.render.resolution_y = 360, 456
    for act in acts:
        rig.animation_data.action = act
        view_for(act.name)
        s, e = map(int, act.frame_range)
        loops = 2 if act.name in ("walk",) else 1
        for _ in range(loops):
            for f in range(s, e + (0 if loops > 1 else 1)):
                scn.frame_set(f); p = os.path.join(fdir, "f%05d.png" % n); shot(p)
                im = Image.open(p).convert("RGB"); ImageDraw.Draw(im).text((8, 6), act.name, fill=(255, 255, 255)); im.save(p)
                n += 1
        print("video", act.name, n, flush=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(fdir, "f%05d.png"),
                    "-pix_fmt", "yuv420p", "-vf", "scale=360:456", os.path.join(OUT, "jeff_anims.mp4")], check=True)
    print("wrote", os.path.join(OUT, "jeff_anims.mp4"))

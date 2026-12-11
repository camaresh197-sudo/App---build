# preview_sing.py: a video of Jeff mouthing his lines over the real clips (Wren v35, 2026-12-09).
# Keys the shape keys of jeff_boss.blend from data_jeff_lipsync.json, clips end to end, renders frames with
# Workbench (fast, flat studio light), then muxes the clips' audio with ffmpeg.
#
# Run:  <python with bpy> tools/boss_jeff/preview_sing.py --blend DIR/jeff_boss.blend --out DIR/sing.mp4
#       [--clips A0,E0,E1,E2,E3] [--frames N]   (--frames N renders only the first N frames, for a speed test)
import bpy, json, math, os, subprocess, sys
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
arg = lambda k, d=None: args[args.index(k) + 1] if k in args else d
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HULA = os.path.join(ROOT, "godot", "hula")
OUT = arg("--out")
LS = json.load(open(os.path.join(HULA, "data", "data_jeff_lipsync.json")))
CLIPS = arg("--clips", "A0,A2,E2,E3,D0,D4,D6,E3fin").split(",")   # Jeff's lines only, song order
FPS = LS["fps"]

bpy.ops.wm.open_mainfile(filepath=arg("--blend"))
scn = bpy.context.scene
jeff = bpy.data.objects["Jeff"]
# v39: the shapes are split over Jeff (brows, eyes, drool) and Jeff_face (visemes, mouth expressions)
keys = {k.name: k for o in ("Jeff", "Jeff_face") for k in bpy.data.objects[o].data.shape_keys.key_blocks[1:]}

# shape keys, clip after clip
f0 = 1
for c in CLIPS:
    for i, row in enumerate(LS["clips"][c]["frames"]):
        for name, w in zip(LS["shapes"], row):
            keys[name].value = w
            keys[name].keyframe_insert("value", frame=f0 + i)
    f0 += len(LS["clips"][c]["frames"])
n = f0 - 1
scn.frame_start, scn.frame_end = 1, int(arg("--frames", n))
scn.render.fps = FPS

# a little life: the head bobs on the beat (0.42 s) so it is not a frozen bust
rig = bpy.data.objects["JeffRig"]
hb = rig.pose.bones["head"]; hb.rotation_mode = "XYZ"
for f in range(1, n + 1, 3):
    t = (f - 1) / FPS
    hb.rotation_euler = (0.05 * math.sin(t * 2 * math.pi / 0.84), 0.0, 0.06 * math.sin(t * 2 * math.pi / 3.36))
    hb.keyframe_insert("rotation_euler", frame=f)

# Workbench, material colours, studio light
scn.render.engine = "BLENDER_WORKBENCH"
scn.display.shading.light = "STUDIO"
scn.display.shading.color_type = "MATERIAL"
for m in bpy.data.materials:                     # Workbench draws the viewport colour, not the node colour
    if m.use_nodes and "Principled BSDF" in m.node_tree.nodes:
        m.diffuse_color = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
scn.display.shading.show_shadows = False
scn.render.resolution_x = scn.render.resolution_y = 540
w = bpy.data.worlds.new("w"); scn.world = w
w.color = (0.32, 0.26, 0.38)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam)
cam.data.lens = 85; scn.camera = cam
target = Vector((0, -0.05, 1.76))
a = math.radians(-20)
cam.location = target + Vector((-math.sin(a) * 2.3, -math.cos(a) * 2.3, 0.02))
cam.rotation_euler = (math.radians(88), 0, -a)

frames_dir = OUT + "_frames"
os.makedirs(frames_dir, exist_ok=True)
scn.render.filepath = os.path.join(frames_dir, "f")
scn.render.image_settings.file_format = "PNG"
bpy.ops.render.render(animation=True)

if "--frames" in args:
    print("PREVIEW test frames rendered:", scn.frame_end)
    sys.exit(0)
# audio: the clips end to end, then mux
vox = json.load(open(os.path.join(HULA, "data", "data_vox.json")))
lst = OUT + "_audio.txt"
with open(lst, "w") as fh:
    for c in CLIPS: fh.write("file '%s'\n" % os.path.join(HULA, "audio", "vox", vox[c][0] + ".ogg"))
wav = OUT + "_audio.wav"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-ar", "44100", "-ac", "2", wav], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(frames_dir, "f%04d.png"),
                "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-shortest", OUT], check=True)
print("PREVIEW wrote", OUT, n, "frames")

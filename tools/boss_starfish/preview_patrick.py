# preview_patrick.py: a video of Patrick singing his lines over the real clips (Wren v36, 2026-12-09).
# Adapted from tools/boss_jeff/preview_sing.py. Keys the shape keys of patrick.blend from data_patrick_lipsync.json, clips end to end, renders frames with
# Workbench (fast, flat studio light), then muxes the clips' audio with ffmpeg.
#
# Run:  <python with bpy> tools/boss_starfish/preview_patrick.py --blend DIR/patrick.blend --out DIR/sing.mp4
#       [--clips A4,E0] [--frames N] [--samples 8] [--size 400]   (--frames N renders only the first N frames, for a speed test)
import bpy, json, math, os, subprocess, sys
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
arg = lambda k, d=None: args[args.index(k) + 1] if k in args else d
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HULA = os.path.join(ROOT, "godot", "hula")
OUT = arg("--out")
LS = json.load(open(os.path.join(HULA, "data", "data_patrick_lipsync.json")))
CLIPS = arg("--clips", "A4,A6,C0,C2,C4,C6,D2,E0,E1").split(",")   # Patrick's lines only, song order
FPS = LS["fps"]

bpy.ops.wm.open_mainfile(filepath=arg("--blend"))
scn = bpy.context.scene
jeff = bpy.data.objects["Patrick"]
keys = jeff.data.shape_keys.key_blocks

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
rig = bpy.data.objects["PatrickRig"]
hb = rig.pose.bones["head"]; hb.rotation_mode = "XYZ"
for f in range(1, n + 1, 3):
    t = (f - 1) / FPS
    hb.rotation_euler = (0.05 * math.sin(t * 2 * math.pi / 0.84), 0.0, 0.06 * math.sin(t * 2 * math.pi / 3.36))
    hb.keyframe_insert("rotation_euler", frame=f)

# Cycles on the CPU at low samples (Workbench needs a GPU/EGL, which the cloud container has no driver for);
# the sun and fill lights saved in patrick.blend light him
scn.render.engine = "CYCLES"
scn.cycles.device = "CPU"
scn.cycles.samples = int(arg("--samples", 8))
scn.cycles.use_denoising = False
scn.render.resolution_x = scn.render.resolution_y = int(arg("--size", 400))
w = bpy.data.worlds.new("w"); scn.world = w
if not w.node_tree: w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.26, 0.38, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam)
cam.data.lens = 85; cam.data.type = "PERSP"; scn.camera = cam
target = Vector((0, -0.05, 1.28))   # his face (the shorter v4 body)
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

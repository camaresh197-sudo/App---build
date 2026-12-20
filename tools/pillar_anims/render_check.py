"""Headless Blender check: import a GLB into an empty scene, render frames of chosen actions as tiles.

Run:
  blender -b --factory-startup -P tools/pillar_anims/render_check.py -- <glb> <outdir> <clip[,clip...]|ALL>
        [--frames 0,0.2,0.4,0.6,0.8,1.0] [--yaws -30,90] [--res 340,420] [--samples 16]
        [--fps 30] [--prefix check_]
Tiles land in <outdir>/_tiles/<prefix><clip>__y<yaw>__<i>.png; run make_sheets.py (system `py`, has PIL)
on the same <outdir> to assemble per-clip contact sheets.
"""
import bpy, math, os, sys, json
from mathutils import Vector
args = sys.argv[sys.argv.index("--") + 1:]
GLB, OUT, CLIPS = os.path.abspath(args[0]), os.path.abspath(args[1]), args[2]


def arg(k, d):
    return args[args.index(k) + 1] if k in args else d


TIMES = arg("--times", None)
FRACS = [float(x) for x in (TIMES if TIMES else arg("--frames", "0,0.2,0.4,0.6,0.8,1.0")).split(",")]
YAWS = [float(x) for x in arg("--yaws", "-30").split(",")]
RES = [int(x) for x in arg("--res", "340,420").split(",")]
SAMPLES = int(arg("--samples", "16"))
FPS = float(arg("--fps", "30"))
PREFIX = arg("--prefix", "check_")
os.makedirs(OUT, exist_ok=True)
TDIR = os.path.join(OUT, "_tiles")
os.makedirs(TDIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = int(FPS)
bpy.ops.import_scene.gltf(filepath=GLB)
scn = bpy.context.scene
rigs = [o for o in bpy.data.objects if o.type == "ARMATURE"]
print("IMPORTED armatures", [o.name for o in rigs], "meshes", len([o for o in bpy.data.objects if o.type == "MESH"]),
      "actions", len(bpy.data.actions), flush=True)
rig = rigs[0]
print("ACTIONS", sorted(a.name for a in bpy.data.actions), flush=True)
names = sorted(a.name for a in bpy.data.actions) if CLIPS == "ALL" else CLIPS.split(",")
if rig.animation_data is None:
    rig.animation_data_create()

scn.render.engine = "CYCLES"; scn.cycles.device = "CPU"; scn.cycles.samples = SAMPLES
scn.cycles.use_denoising = True; scn.cycles.use_adaptive_sampling = True
scn.cycles.sample_clamp_direct = 3.0; scn.cycles.sample_clamp_indirect = 1.0
scn.render.use_persistent_data = False
w = bpy.data.worlds.new("w"); scn.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.30, 0.26, 0.36, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.85
for nm, en, rx_, rz_ in (("sun", 3.2, 50, -30), ("fill", 1.2, 70, 150), ("rim", 1.4, 60, 200)):
    o = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "SUN")); scn.collection.objects.link(o)
    o.data.energy = en; o.rotation_euler = (math.radians(rx_), 0, math.radians(rz_))
import bmesh
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=6)
me = bpy.data.meshes.new("floor"); bm.to_mesh(me)
fl = bpy.data.objects.new("floor", me); scn.collection.objects.link(fl)
fmat = bpy.data.materials.new("floor"); fmat.use_nodes = True
fmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.10, 0.07, 0.13, 1)
fmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
me.materials.append(fmat)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam); scn.camera = cam


def set_action(act):
    rig.animation_data.action = act
    try:
        if act is not None and len(act.slots):
            rig.animation_data.action_slot = act.slots[0]
    except Exception as e:
        print("slot assign failed", e)


json.dump({"fps": FPS, "fracs": FRACS, "times": TIMES, "yaws": YAWS, "res": RES, "clips": names},
          open(os.path.join(OUT, "_meta_%s.json" % PREFIX.strip("_")), "w"))
for name in names:
    act = bpy.data.actions.get(name)
    if act is None:
        print("MISSING ACTION", name, flush=True); continue
    set_action(act)
    s, e = act.frame_range
    print("clip", name, "frames", s, e, flush=True)
    if TIMES:
        frames = [min(int(round(s + (e - s) * 0.5) * 0 + float(x) * FPS), int(round(e))) for x in TIMES.split(",")]
    else:
        frames = [round(s + (e - s) * f) for f in FRACS]
    import numpy as np
    import json as _json
    lo = np.array([1e9, 1e9, 1e9]); hi = -lo
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name != "floor"]
    for f in frames:
        scn.frame_set(f); bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        for o in meshes:
            oe = o.evaluated_get(dg)
            me = oe.to_mesh()
            n = len(me.vertices)
            if n:
                co = np.empty(n * 3, dtype=np.float32); me.vertices.foreach_get("co", co)
                co = co.reshape(n, 3)
                M = np.array(oe.matrix_world)
                w = co @ M[:3, :3].T + M[:3, 3]
                w = w[::5]
                lo = np.minimum(lo, w.min(0)); hi = np.maximum(hi, w.max(0))
            oe.to_mesh_clear()
    lo[2] = min(lo[2], 0.0) - 0.03
    print("  bbox", [round(float(v), 2) for v in lo], [round(float(v), 2) for v in hi], flush=True)
    ctr = Vector(((lo + hi) / 2).tolist())
    rad = float(np.linalg.norm(hi - lo) / 2)
    loB = Vector(lo.tolist()); hiB = Vector(hi.tolist())
    corners = [Vector((x, y, z)) for x in (loB.x, hiB.x) for y in (loB.y, hiB.y) for z in (loB.z, hiB.z)]
    _ms = os.path.join(OUT, "_meta_%s.json" % PREFIX.strip("_"))
    if os.path.exists(_ms):
        m = _json.load(open(_ms))
        m.setdefault("lo", {})[name] = [round(float(v), 3) for v in lo]
        m.setdefault("hi", {})[name] = [round(float(v), 3) for v in hi]
        m.setdefault("dur", {})[name] = (e - s) / FPS
        _json.dump(m, open(_ms, "w"))
    W, H = RES
    for yaw in YAWS:
        a = math.radians(yaw)
        dirv = Vector((-math.sin(a), -math.cos(a), 0.28)).normalized()
        cam.data.lens = 50
        fov = 2 * math.atan(0.5 * cam.data.sensor_width / cam.data.lens)   # sensor fit AUTO: along larger dim
        aspect = W / H
        if aspect >= 1:
            hfov = fov; vfov = 2 * math.atan(math.tan(fov / 2) / aspect)
        else:
            vfov = fov; hfov = 2 * math.atan(math.tan(fov / 2) * aspect)
        fwd = -dirv
        rightv = fwd.cross(Vector((0, 0, 1))).normalized()
        upv = rightv.cross(fwd).normalized()
        th, tv = math.tan(hfov / 2), math.tan(vfov / 2)
        tgt = ctr.copy()
        for _ in range(3):
            xs = [(c - tgt).dot(rightv) for c in corners]; ys = [(c - tgt).dot(upv) for c in corners]
            zs = [(c - tgt).dot(fwd) for c in corners]
            cx = (max(xs) + min(xs)) / 2; cy = (max(ys) + min(ys)) / 2
            tgt = tgt + rightv * cx + upv * cy
        xs = [(c - tgt).dot(rightv) for c in corners]; ys = [(c - tgt).dot(upv) for c in corners]
        zs = [(c - tgt).dot(fwd) for c in corners]
        # corners now centered: need D - z >= |x|/tan(h) and |y|/tan(v) for all corners (z = depth toward camera side)
        dist = max(max(abs(x) / th - z for x, z in zip(xs, zs)), max(abs(y) / tv - z for y, z in zip(ys, zs))) * 1.07
        cam.location = tgt + dirv * dist
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        scn.render.resolution_x, scn.render.resolution_y = W, H
        for i, f in enumerate(frames):
            scn.frame_set(f)
            scn.render.filepath = os.path.join(TDIR, "%s%s__y%+04d__%02d.png" % (PREFIX, name, int(round(yaw)), i))
            bpy.ops.render.render(write_still=True)
        print("  row yaw", yaw, "done", flush=True)
print("DONE")

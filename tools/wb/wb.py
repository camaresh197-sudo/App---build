"""wb: Wren's one Blender CLI (bpy 5.3 module, headless). Replaces the per-session
copy-paste scripts in tools/hero_rig/ for the jobs that repeat every session.

    python3.13 -I tools/wb/wb.py selftest
    python3.13 -I tools/wb/wb.py info    FILE.blend
    python3.13 -I tools/wb/wb.py render  FILE.blend [--views front,side,back,close] [--engine cycles|workbench]
                                         [--samples 16] [--res 600] [--out DIR] [--keep-lights] [--keep-keys]
                                         [--hide PREFIX,PREFIX]
    python3.13 -I tools/wb/wb.py measure FILE.blend [--bones NAME,NAME] [--objects NAME,NAME]
    python3.13 -I tools/wb/wb.py export  FILE.blend OUT.glb
    python3.13 -I tools/wb/wb.py pen     FILE.blend INNER_OBJ OUTER_OBJ

Defaults follow blender/AGENTS.md: shape keys zeroed, the file's own lights hidden
(the WIP files carry 14 stray area lights), every prop rendered (renders that hid
the hat missed the arm clip in v24), numbers in mm, left vs right printed together.
Units: Blender metres in, millimetres out. Front = camera at -Y looking +Y, Z up.
"""
import argparse, math, os, sys, time
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MM = 1000.0


def log(*a):
    print(*a, flush=True)


def open_file(path):
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(path))


def meshes(visible_render=True):
    return [o for o in bpy.context.scene.objects
            if o.type == "MESH" and (not visible_render or not o.hide_render)]


def world_bounds(objs):
    lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
    for o in objs:
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, p)); hi = Vector(map(max, hi, p))
    return lo, hi


def inward_share(o):
    """Share of faces whose normal points at the mesh centre (culled in Godot)."""
    me = o.data
    if not me.polygons:
        return 0.0
    cen = sum((p.center for p in me.polygons), Vector()) / len(me.polygons)
    bad = sum(1 for p in me.polygons if p.normal.dot(p.center - cen) < 0)
    return bad / len(me.polygons)


# ---------------------------------------------------------------- info
def cmd_info(a):
    open_file(a.file)
    sc = bpy.context.scene
    log(f"file {a.file}  scene {sc.name}  engine {sc.render.engine}  frame {sc.frame_current}")
    rows = []
    for o in sorted(sc.objects, key=lambda o: o.name):
        flags = ("H" if o.hide_get() else "-") + ("R" if o.hide_render else "-")
        extra = ""
        if o.type == "MESH":
            sk = o.data.shape_keys
            on = [k.name for k in sk.key_blocks[1:] if k.value] if sk else []
            extra = (f"faces {len(o.data.polygons):6d}  keys {len(sk.key_blocks) - 1 if sk else 0:3d}"
                     f"{'  ON:' + ','.join(on[:4]) if on else ''}  inward {inward_share(o):4.0%}"
                     f"{'  CUSTOM-NORMALS' if o.data.has_custom_normals else ''}")
        elif o.type == "ARMATURE":
            extra = f"bones {len(o.data.bones)}"
        elif o.type == "LIGHT":
            extra = f"{o.data.type} {o.data.energy:.0f}W"
        rows.append(f"{flags} {o.type:8s} {o.name:32s} {extra}")
    log("\n".join(rows))
    m = meshes()
    lo, hi = world_bounds(m)
    log(f"render-visible meshes {len(m)}  faces {sum(len(o.data.polygons) for o in m)}"
        f"  bounds mm x {lo.x*MM:.0f}..{hi.x*MM:.0f} y {lo.y*MM:.0f}..{hi.y*MM:.0f} z {lo.z*MM:.0f}..{hi.z*MM:.0f}")
    log(f"lights {sum(o.type == 'LIGHT' for o in sc.objects)}  cameras {sum(o.type == 'CAMERA' for o in sc.objects)}"
        "  flags: H hidden in viewport, R hidden in render")


# ---------------------------------------------------------------- render
VIEWS = {  # direction from target to camera
    "front": Vector((0, -1, 0)), "back": Vector((0, 1, 0)),
    "side": Vector((-1, 0, 0)), "right": Vector((1, 0, 0)),
    "three": Vector((-0.7, -0.7, 0.15)),
}


def stage(a):
    sc = bpy.context.scene
    hide = [p for p in (a.hide or "").split(",") if p]
    for o in sc.objects:
        if o.type == "LIGHT" and not a.keep_lights:
            o.hide_render = True
        if hide and o.name.startswith(tuple(hide)):
            o.hide_render = True
        if o.type == "MESH" and o.data.shape_keys and not a.keep_keys:
            for k in o.data.shape_keys.key_blocks[1:]:
                k.value = 0.0
    off = sorted(o.name for o in sc.objects if o.type == "MESH" and o.hide_render)
    if off:
        log(f"NOT RENDERED ({len(off)}): {', '.join(off[:12])}{' ...' if len(off) > 12 else ''}")
    if not a.keep_lights:
        for name, loc, e in (("wb_key", (1.5, -3, 3), 1800), ("wb_fill", (-2.5, -2, 1.5), 600),
                             ("wb_rim", (0, 3, 3), 900)):
            ld = bpy.data.lights.new(name, "AREA"); ld.energy = e; ld.size = 2.5
            lo = bpy.data.objects.new(name, ld); lo.location = loc; sc.collection.objects.link(lo)
            lo.rotation_euler = (Vector((0, 0, 1)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    w = sc.world or bpy.data.worlds.new("wb"); sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.8, 0.8, 0.8, 1)
        # dim ambient: at 0.6 the grey world lit every side evenly and flattened the shading (v25)
        bg.inputs[1].default_value = 0.1
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
    r = sc.render
    r.resolution_x = r.resolution_y = a.res; r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    if a.engine == "cycles":
        r.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = a.samples
        sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4
        r.threads_mode = "AUTO"
    else:
        r.engine = "BLENDER_WORKBENCH"
        sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "TEXTURE"
    cd = bpy.data.cameras.new("wb_cam"); cd.type = "ORTHO"
    cam = bpy.data.objects.new("wb_cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    return cam


def aim(cam, target, direction, span):
    cam.data.ortho_scale = span * 1.1
    cam.location = target + direction.normalized() * 10
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = 40


def contact_sheet(paths, out):
    import numpy as np
    tiles = []
    for p in paths:
        im = bpy.data.images.load(p)
        w, h = im.size
        tiles.append(np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4))
        bpy.data.images.remove(im)
    sheet = np.concatenate(tiles, axis=1)
    h, w = sheet.shape[:2]
    img = bpy.data.images.new("wb_sheet", w, h, alpha=True)
    img.pixels = sheet.ravel()
    img.filepath_raw = out; img.file_format = "PNG"; img.save()


def cmd_render(a):
    open_file(a.file)
    cam = stage(a)
    lo, hi = world_bounds(meshes())
    cen = (lo + hi) / 2; size = hi - lo
    os.makedirs(a.out, exist_ok=True)
    stem = os.path.splitext(os.path.basename(a.file))[0]
    done = []
    for v in a.views.split(","):
        t = time.time()
        if v == "close":  # face, from the front: framed on the "head" bone, else the top of the figure
            arm = next((o for o in bpy.context.scene.objects
                        if o.type == "ARMATURE" and "head" in o.data.bones), None)
            if arm:
                tgt = arm.matrix_world @ arm.data.bones["head"].head_local + Vector((0, 0, 0.02))
                aim(cam, tgt, VIEWS["front"], 0.36)
            else:
                tgt = Vector((cen.x, cen.y, hi.z - size.z * 0.12)); aim(cam, tgt, VIEWS["front"], size.z * 0.2)
        else:
            aim(cam, cen, VIEWS[v], max(size.z, size.x, size.y))
        path = os.path.join(a.out, f"{stem}_{v}.png")
        bpy.context.scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        done.append(path); log(f"{v:6s} {time.time() - t:5.1f}s {path}")
    if len(done) > 1:
        sheet = os.path.join(a.out, f"{stem}_sheet.png"); contact_sheet(done, sheet); log(f"sheet  {sheet}")


# ---------------------------------------------------------------- measure
def mirror(name):
    for a, b in (("_l", "_r"), ("_r", "_l"), (".L", ".R"), (".R", ".L"), ("_L", "_R"), ("_R", "_L")):
        if name.endswith(a):
            return name[: -len(a)] + b
    return None


def cmd_measure(a):
    open_file(a.file)
    f = lambda v: f"({v.x*MM:7.1f} {v.y*MM:7.1f} {v.z*MM:7.1f})"
    for arm in (o for o in bpy.context.scene.objects if o.type == "ARMATURE"):
        want = set(filter(None, (a.bones or "").split(",")))
        for b in arm.data.bones:
            if want and b.name not in want:
                continue
            h = arm.matrix_world @ b.head_local; t = arm.matrix_world @ b.tail_local
            line = f"bone {b.name:24s} head {f(h)} tail {f(t)} len {(t-h).length*MM:6.1f}"
            m = mirror(b.name)
            if m and m in arm.data.bones:
                mh = arm.matrix_world @ arm.data.bones[m].head_local
                line += f"  |L-R| mirror err {(h - Vector((-mh.x, mh.y, mh.z))).length*MM:5.1f}"
            log(line)
    want = list(filter(None, (a.objects or "").split(",")))
    for o in (bpy.data.objects[n] for n in want) if want else meshes():
        lo, hi = world_bounds([o])
        log(f"mesh {o.name:24s} min {f(lo)} max {f(hi)} size {f(hi - lo)}")


# ---------------------------------------------------------------- export (same settings as tools/blend_to_glb.py)
def cmd_export(a):
    open_file(a.file)
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if arms:
        bpy.context.view_layer.objects.active = arms[0]
    bpy.ops.export_scene.gltf(filepath=os.path.abspath(a.out_glb), export_format="GLB", use_selection=False,
                              export_apply=False, export_skins=True, export_yup=True,
                              export_animations=False, export_texcoords=True)
    log(f"GLB {a.out_glb} {os.path.getsize(a.out_glb)/1e6:.1f} MB")


# ---------------------------------------------------------------- penetration (BVH ray parity)
def bvh(o):
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new(); bm.from_object(o, dg); bm.transform(o.matrix_world)
    return BVHTree.FromBMesh(bm), [v.co.copy() for v in bm.verts]


def cmd_pen(a):
    open_file(a.file)
    _, pts = bvh(bpy.data.objects[a.inner])
    tree, _ = bvh(bpy.data.objects[a.outer])
    d = Vector((0.3141, 0.2718, 0.9))  # odd direction avoids edge hits
    d.normalize()
    inside = 0
    for p in pts:
        n, o = 0, p.copy()
        while True:
            hit = tree.ray_cast(o + d * 1e-5, d)
            if hit[0] is None:
                break
            n += 1; o = hit[0]
        inside += n % 2
    log(f"pen {a.inner} in {a.outer}: {inside}/{len(pts)} verts inside ({inside/max(1,len(pts)):.1%})")


# ---------------------------------------------------------------- selftest
def cmd_selftest(a):
    t = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_monkey_add()
    path = "/tmp/wb_selftest.blend"; bpy.ops.wm.save_as_mainfile(filepath=path)
    ns = argparse.Namespace(file=path, views="front,side", engine="cycles", samples=4, res=96, out="/tmp/wb_selftest",
                            keep_lights=False, keep_keys=False, hide="")
    cmd_render(ns)
    cmd_export(argparse.Namespace(file=path, out_glb="/tmp/wb_selftest.glb"))
    log(f"SELFTEST OK {time.time() - t:.1f}s (bpy {bpy.app.version_string})")


def main():
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    p = argparse.ArgumentParser(prog="wb"); s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("selftest")
    q = s.add_parser("info"); q.add_argument("file")
    q = s.add_parser("render"); q.add_argument("file")
    q.add_argument("--views", default="front,side,back,close"); q.add_argument("--engine", default="cycles",
                                                                           choices=["cycles", "workbench"])
    q.add_argument("--samples", type=int, default=16); q.add_argument("--res", type=int, default=600)
    q.add_argument("--out", default="/home/claude/out/wb"); q.add_argument("--keep-lights", action="store_true")
    q.add_argument("--keep-keys", action="store_true"); q.add_argument("--hide", default="")
    q = s.add_parser("measure"); q.add_argument("file"); q.add_argument("--bones"); q.add_argument("--objects")
    q = s.add_parser("export"); q.add_argument("file"); q.add_argument("out_glb")
    q = s.add_parser("pen"); q.add_argument("file"); q.add_argument("inner"); q.add_argument("outer")
    a = p.parse_args(argv)
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()

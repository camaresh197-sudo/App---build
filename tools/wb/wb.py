"""wb: Wren's one Blender CLI (bpy 5.3 module, headless). Replaces the per-session
copy-paste scripts in tools/hero_rig/ for the jobs that repeat every session.

    python3.13 -I tools/wb/wb.py selftest
    python3.13 -I tools/wb/wb.py info    FILE.blend [--full]
    python3.13 -I tools/wb/wb.py render  FILE.blend [--views front,side,back,close] [--engine cycles|workbench]
                                         [--samples 16] [--res 300 | --big] [--out DIR] [--keep-lights] [--keep-keys]
                                         [--hide PREFIX,PREFIX]
    python3.13 -I tools/wb/wb.py measure FILE.blend [--bones NAME,NAME] [--objects NAME,NAME]
    python3.13 -I tools/wb/wb.py export  FILE.blend OUT.glb
    python3.13 -I tools/wb/wb.py pen     FILE.blend INNER_OBJ OUTER_OBJ
    python3.13 -I tools/wb/wb.py edit OP IN.blend OUT.blend OBJ [--region mm box] [--falloff mm] [--by ...]
        OP: move | push | scale | smooth | mirror | shrinkwrap | decimate | weights  (shape-key safe)

Lighting and the "game" and "portrait" cameras are copied from scripts/hero3d.gd, so a
render previews the phone (Cycles, direct light only, no shadows, Standard view).
Defaults follow blender/AGENTS.md: shape keys zeroed, the file's own lights hidden
(the WIP files carry 14 stray area lights), every prop rendered (renders that hid
the hat missed the arm clip in v24), numbers in mm, left vs right printed together.
Units: Blender metres in, millimetres out. Front = camera at -Y looking +Y, Z up.
"""
import argparse, math, os, sys, time, warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MM = 1000.0


def log(*a):
    print(*a, flush=True)


class quiet:
    """Silence Blender's own C-level prints (Read blend, Saved as, ...) for one call: they cost tokens every run."""
    def __enter__(self):
        sys.stdout.flush(); self.fd = os.dup(1); nul = os.open(os.devnull, os.O_WRONLY); os.dup2(nul, 1); os.close(nul)

    def __exit__(self, *e):
        sys.stdout.flush(); os.dup2(self.fd, 1); os.close(self.fd)


def open_file(path):
    with quiet():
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
    """Short by default: totals plus only what needs a look. --full lists every object."""
    open_file(a.file)
    sc = bpy.context.scene
    objs = sorted(sc.objects, key=lambda o: o.name)
    m = meshes()
    lo, hi = world_bounds(m)
    kinds = {}
    for o in objs:
        kinds[o.type] = kinds.get(o.type, 0) + 1
    arms = [o for o in objs if o.type == "ARMATURE"]
    log(f"{os.path.basename(a.file)}: " + ", ".join(f"{n} {k.lower()}" for k, n in sorted(kinds.items()))
        + f"; {sum(len(o.data.polygons) for o in m)} faces rendered"
        + (f"; {sum(len(x.data.bones) for x in arms)} bones" if arms else "")
        + f"; height {(hi.z - lo.z) * MM:.0f} mm")

    def flag(label, names):
        if names:
            log(f"  {label} ({len(names)}): {', '.join(names[:8])}{' ...' if len(names) > 8 else ''}")
    mesh_objs = [o for o in objs if o.type == "MESH"]
    flag("not rendered", [o.name for o in mesh_objs if o.hide_render])
    flag("hidden in viewport only", [o.name for o in mesh_objs if o.hide_get() and not o.hide_render])
    flag("shape keys left on", [o.name for o in mesh_objs if o.data.shape_keys
                                and any(k.value for k in o.data.shape_keys.key_blocks[1:])])
    flag("mostly inward normals (rough; brims and dishes read high)",
         [f"{o.name} {inward_share(o):.0%}" for o in mesh_objs if inward_share(o) >= 0.5])
    flag("lights in file (hidden by render)", [o.name for o in objs if o.type == "LIGHT"])
    if not arms:
        log("  no armature")
    if not getattr(a, "full", False):
        return
    for o in objs:
        flags = ("H" if o.hide_get() else "-") + ("R" if o.hide_render else "-")
        extra = ""
        if o.type == "MESH":
            sk = o.data.shape_keys
            extra = (f"faces {len(o.data.polygons):6d}  keys {len(sk.key_blocks) - 1 if sk else 0:3d}"
                     f"  inward {inward_share(o):4.0%}{'  custom-normals' if o.data.has_custom_normals else ''}")
        elif o.type == "ARMATURE":
            extra = f"bones {len(o.data.bones)}"
        elif o.type == "LIGHT":
            extra = f"{o.data.type} {o.data.energy:.0f}W"
        log(f"{flags} {o.type:8s} {o.name:32s} {extra}")
    log("flags: H hidden in viewport, R hidden in render")


# ---------------------------------------------------------------- render
VIEWS = {  # direction from target to camera
    "front": Vector((0, -1, 0)), "back": Vector((0, 1, 0)),
    "side": Vector((-1, 0, 0)), "right": Vector((1, 0, 0)),
    "three": Vector((-0.7, -0.7, 0.15)),
}


# The game's own lighting, copied from scripts/hero3d.gd _world() (lines 33-37), so a
# render here previews the phone: sun 1.25 at rot (-38, 32, 0), no shadow; fill 0.38
# colour ffd7a8 at rot (-10, -140, 0); ambient 9fb6e8 x 0.55 (flat colour, no occlusion);
# tonemap linear (Godot default) = Blender "Standard"; no GI, no shadows anywhere.
GODOT_SUN = (1.25, (-38, 32, 0), "ffffff")
GODOT_FILL = (0.38, (-10, -140, 0), "ffd7a8")
GODOT_AMBIENT = ("9fb6e8", 0.55)
# Game cameras (Godot coords, metres): main view and the portrait inset.
GODOT_CAMS = {"game": ((0, 2.5, 5.6), (0, 0.82, 0), 26.0), "portrait": ((0, 1.61, 1.12), (0, 1.54, 0), 21.0)}


def g2b(v):
    """Godot (x, y up, z toward camera) -> Blender (x, y, z up); the glTF export uses +Y up."""
    return Vector((v[0], -v[2], v[1]))


def godot_light_dir(rot_deg):
    """Direction a Godot DirectionalLight3D shines (its -Z), Euler order YXZ, in Blender axes."""
    x, y = math.radians(rot_deg[0]), math.radians(rot_deg[1])
    d = Vector((0, math.sin(x), -math.cos(x)))              # Rx
    d = Vector((d.x * math.cos(y) + d.z * math.sin(y), d.y,  # Ry
                -d.x * math.sin(y) + d.z * math.cos(y)))
    return g2b(d).normalized()


def srgb_lin(hexs):
    c = [int(hexs[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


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
        if o.type == "MESH":
            o.visible_shadow = False  # the game draws no shadows
    off = sorted(o.name for o in sc.objects if o.type == "MESH" and o.hide_render)
    if off:
        log(f"NOT RENDERED ({len(off)}): {', '.join(off[:12])}{' ...' if len(off) > 12 else ''}")
    if not a.keep_lights:
        for name, (energy, rot, col) in (("wb_sun", GODOT_SUN), ("wb_fill", GODOT_FILL)):
            ld = bpy.data.lights.new(name, "SUN")
            ld.energy = energy * math.pi  # Godot light energy 1 = Blender sun strength pi (Lambert 1/pi)
            ld.color = srgb_lin(col); ld.angle = 0.0; ld.use_shadow = False
            lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo)
            lo.rotation_euler = godot_light_dir(rot).to_track_quat("-Z", "Y").to_euler()
    # world: lights with the game's ambient colour, but the camera sees a plain grey backdrop
    w = bpy.data.worlds.new("wb_world"); sc.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    amb = nt.nodes.new("ShaderNodeBackground"); amb.inputs[0].default_value = (*srgb_lin(GODOT_AMBIENT[0]), 1)
    amb.inputs[1].default_value = GODOT_AMBIENT[1]
    bgc = nt.nodes.new("ShaderNodeBackground"); bgc.inputs[0].default_value = (*srgb_lin("4d4d4d"), 1)
    lp = nt.nodes.new("ShaderNodeLightPath"); mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0]); nt.links.new(amb.outputs[0], mix.inputs[1])
    nt.links.new(bgc.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = 0
    r = sc.render
    r.resolution_x = r.resolution_y = a.res; r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    if a.engine == "cycles":
        r.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = a.samples
        sc.cycles.use_denoising = True
        sc.cycles.max_bounces = 0  # direct light only, like the game's forward shading
        r.threads_mode = "AUTO"
    else:
        r.engine = "BLENDER_WORKBENCH"
        sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "TEXTURE"
    cd = bpy.data.cameras.new("wb_cam"); cd.type = "ORTHO"
    cam = bpy.data.objects.new("wb_cam", cd); sc.collection.objects.link(cam); sc.camera = cam
    return cam


def aim_game(cam, which):
    pos, tgt, fov = GODOT_CAMS[which]
    cam.data.type = "PERSP"; cam.data.sensor_fit = "VERTICAL"; cam.data.angle = math.radians(fov)
    cam.location = g2b(pos); cam.rotation_euler = (g2b(tgt) - g2b(pos)).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = 40


def aim(cam, target, direction, span):
    cam.data.type = "ORTHO"; cam.data.ortho_scale = span * 1.1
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
    if getattr(a, "big", False):
        a.res = 600
    open_file(a.file)
    cam = stage(a)
    lo, hi = world_bounds(meshes())
    cen = (lo + hi) / 2; size = hi - lo
    os.makedirs(a.out, exist_ok=True)
    stem = os.path.splitext(os.path.basename(a.file))[0]
    done = []
    for v in a.views.split(","):
        t = time.time()
        if v in GODOT_CAMS:
            aim_game(cam, v)
        elif v == "close":  # face, from the front: framed on the "head" bone, else the top of the figure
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
        with quiet():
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
                line += f"  vs {m}: dy {(h.y-mh.y)*MM:+.1f} dz {(h.z-mh.z)*MM:+.1f} mid-x {(h.x+mh.x)/2*MM:.1f}"
            log(line)
    want = list(filter(None, (a.objects or "").split(",")))
    if a.bones and not want:
        return
    for o in (bpy.data.objects[n] for n in want) if want else meshes():
        lo, hi = world_bounds([o])
        log(f"mesh {o.name:24s} min {f(lo)} max {f(hi)} size {f(hi - lo)}")


# ---------------------------------------------------------------- export (same settings as tools/blend_to_glb.py)
def cmd_export(a):
    open_file(a.file)
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if arms:
        bpy.context.view_layer.objects.active = arms[0]
    with quiet():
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



# ---------------------------------------------------------------- edit (one change per call, saved to a new file)
def _region(spec):
    if not spec:
        return None
    v = [float(x) / MM for x in spec.split(",")]
    return Vector((v[0], v[2], v[4])), Vector((v[1], v[3], v[5]))


def _weight(p, reg, fall):
    """1 inside the box, easing to 0 over `fall` metres outside it."""
    if reg is None:
        return 1.0
    lo, hi = reg
    d = Vector((max(lo.x - p.x, 0, p.x - hi.x), max(lo.y - p.y, 0, p.y - hi.y), max(lo.z - p.z, 0, p.z - hi.z))).length
    if d == 0:
        return 1.0
    if fall <= 0 or d >= fall:
        return 0.0
    t = 1 - d / fall
    return t * t * (3 - 2 * t)


def _vec(spec, n=3):
    v = [float(x) for x in spec.split(",")]
    return v * n if len(v) == 1 else v


def _apply(o, new_world, w):
    """Write world positions for the weighted verts into the mesh and every shape key (keys keep their offsets)."""
    me = o.data; mw = o.matrix_world; inv = mw.inverted()
    base = [v.co.copy() for v in me.vertices]
    moved, mx = 0, 0.0
    deltas = {}
    for i, p in new_world.items():
        if w[i] <= 0:
            continue
        local = inv @ p
        d = local - base[i]
        if d.length < 1e-9:
            continue
        deltas[i] = d; moved += 1; mx = max(mx, (mw.to_3x3() @ d).length)
    for i, d in deltas.items():
        me.vertices[i].co = base[i] + d
    keys = me.shape_keys.key_blocks if me.shape_keys else []
    for kb in keys:  # Basis and every key: mesh.vertices and key_blocks are separate (blender/AGENTS.md)
        for i, d in deltas.items():
            kb.data[i].co = kb.data[i].co + d
    me.update()
    return moved, mx, len(keys)


def cmd_edit(a):
    if os.path.abspath(a.src) == os.path.abspath(a.dst):
        sys.exit("edit: write to a new file (one saved file per step); OUT must differ from IN")
    open_file(a.src)
    o = bpy.data.objects[a.obj]
    me = o.data; mw = o.matrix_world
    reg = _region(a.region); fall = (a.falloff or 0) / MM
    world = [mw @ v.co for v in me.vertices]
    w = [_weight(p, reg, fall) for p in world]
    sel = [i for i in range(len(world)) if w[i] > 0]
    if not sel:
        sys.exit(f"edit: no vertices of {a.obj} in the region")
    new = {}
    if a.op == "move":
        d = Vector(_vec(a.by)) / MM
        new = {i: world[i] + d * w[i] for i in sel}
    elif a.op == "push":
        n3 = mw.to_3x3()
        dist = float(a.by) / MM
        new = {i: world[i] + (n3 @ me.vertices[i].normal).normalized() * dist * w[i] for i in sel}
    elif a.op == "scale":
        k = Vector(_vec(a.by))
        c = sum((world[i] for i in sel), Vector()) / len(sel) if not a.pivot else Vector(_vec(a.pivot)) / MM
        new = {i: c + Vector(((world[i] - c).x * (1 + (k.x - 1) * w[i]), (world[i] - c).y * (1 + (k.y - 1) * w[i]),
                              (world[i] - c).z * (1 + (k.z - 1) * w[i]))) for i in sel}
    elif a.op == "smooth":
        nb = [[] for _ in world]
        for e in me.edges:
            i, j = e.vertices; nb[i].append(j); nb[j].append(i)
        cur = list(world)
        for _ in range(a.iter):
            nxt = list(cur)
            for i in sel:
                if nb[i]:
                    avg = sum((cur[j] for j in nb[i]), Vector()) / len(nb[i])
                    nxt[i] = cur[i].lerp(avg, a.factor * w[i])
            cur = nxt
        new = {i: cur[i] for i in sel}
    elif a.op == "mirror":
        ax = "xyz".index(a.axis)
        c = float(a.center) / MM if a.center is not None else (min(p[ax] for p in world) + max(p[ax] for p in world)) / 2
        log(f"mirror plane {a.axis} = {c * MM:.1f} mm" + ("" if a.center is not None else " (mesh centre; set --center to override)"))
        world_c = world
        world = [p.copy() for p in world_c]
        for p in world:
            p[ax] -= c
        src = [i for i in range(len(world)) if world[i][ax] * a.side > 1e-6]
        from mathutils.kdtree import KDTree
        kd = KDTree(len(src))
        for k, i in enumerate(src):
            m = world[i].copy(); m[ax] = -m[ax]; kd.insert(m, k)
        kd.balance()
        tol = a.tol / MM; miss = 0
        for i in sel:
            if world[i][ax] * a.side < -1e-6:
                co, k, dist = kd.find(world[i])
                if dist <= tol:
                    t = world[i].lerp(co, w[i]); t[ax] += c; new[i] = t
                else:
                    miss += 1
        if miss:
            log(f"mirror: {miss} verts had no partner within {a.tol} mm (left as they were)")
    elif a.op == "shrinkwrap":
        tgt = bpy.data.objects[a.target]
        tree, _ = bvh(tgt)
        off = (a.offset or 0) / MM
        for i in sel:
            hit = tree.find_nearest(world[i])
            if hit[0] is not None:
                new[i] = world[i].lerp(hit[0] + hit[1].normalized() * off, w[i])
    elif a.op == "decimate":
        if me.shape_keys:
            sys.exit("decimate: mesh has shape keys; decimating would destroy them (blender/AGENTS.md)")
        before = len(me.polygons)
        m = o.modifiers.new("wb_dec", "DECIMATE"); m.ratio = float(a.by)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
        with quiet():
            bpy.ops.object.modifier_apply(modifier=m.name)
        log(f"decimate {o.name}: {before} -> {len(o.data.polygons)} faces")
    elif a.op == "weights":
        src = bpy.data.objects[a.target]
        for x in bpy.context.selected_objects:
            x.select_set(False)
        src.select_set(True); o.select_set(True); bpy.context.view_layer.objects.active = src
        bpy.ops.object.data_transfer(use_reverse_transfer=False, data_type="VGROUP_WEIGHTS",
                                     vert_mapping="POLYINTERP_NEAREST", layers_select_src="ALL", layers_select_dst="NAME")
        log(f"weights {src.name} -> {o.name}: {len(o.vertex_groups)} groups")
    if new:
        moved, mx, nk = _apply(o, new, w)
        log(f"{a.op} {o.name}: {moved}/{len(world)} verts moved, max {mx * MM:.1f} mm"
            + (f", {nk} shape-key blocks kept in step" if nk else ""))
    with quiet():
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.dst))
    log(f"saved {a.dst}")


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
    q = s.add_parser("info"); q.add_argument("file"); q.add_argument("--full", action="store_true")
    q = s.add_parser("render"); q.add_argument("file")
    q.add_argument("--views", default="game,portrait,side,back"); q.add_argument("--engine", default="cycles",
                                                                           choices=["cycles", "workbench"])
    q.add_argument("--samples", type=int, default=16)
    q.add_argument("--res", type=int, default=300, help="300 px for my own checks; --big for pictures sent to the user")
    q.add_argument("--big", action="store_true", help="600 px")
    q.add_argument("--out", default="/home/claude/out/wb"); q.add_argument("--keep-lights", action="store_true")
    q.add_argument("--keep-keys", action="store_true"); q.add_argument("--hide", default="")
    q = s.add_parser("measure"); q.add_argument("file"); q.add_argument("--bones"); q.add_argument("--objects")
    q = s.add_parser("export"); q.add_argument("file"); q.add_argument("out_glb")
    q = s.add_parser("pen"); q.add_argument("file"); q.add_argument("inner"); q.add_argument("outer")
    q = s.add_parser("edit", help="one change, saved to a new file")
    q.add_argument("op", choices=["move", "push", "scale", "smooth", "mirror", "shrinkwrap", "decimate", "weights"])
    q.add_argument("src"); q.add_argument("dst"); q.add_argument("obj")
    q.add_argument("--region", help="xmin,xmax,ymin,ymax,zmin,zmax in mm, world; omit for the whole mesh")
    q.add_argument("--falloff", type=float, default=0, help="mm of soft edge outside the region")
    q.add_argument("--by", help="move: dx,dy,dz mm; push: mm along normals; scale: s or sx,sy,sz; decimate: ratio")
    q.add_argument("--pivot", help="scale pivot x,y,z mm (default: centre of the moved verts)")
    q.add_argument("--iter", type=int, default=5); q.add_argument("--factor", type=float, default=0.5)
    q.add_argument("--axis", default="x", choices=["x", "y", "z"])
    q.add_argument("--side", type=int, default=1, choices=[1, -1], help="mirror: copy this side onto the other")
    q.add_argument("--tol", type=float, default=2.0, help="mirror: max mm to a partner vert")
    q.add_argument("--center", type=float, help="mirror: plane position in mm (default: the mesh's centre)")
    q.add_argument("--target", help="shrinkwrap: surface object; weights: source object")
    q.add_argument("--offset", type=float, default=0, help="shrinkwrap: mm off the surface")
    a = p.parse_args(argv)
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()

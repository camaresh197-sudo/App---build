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


def renders(o):
    """Drawn in a render: not hidden itself and not in a collection hidden from render (e.g. the archive)."""
    return not o.hide_render and not any(c.hide_render for c in o.users_collection)


def meshes(visible_render=True):
    return [o for o in bpy.context.scene.objects
            if o.type == "MESH" and (not visible_render or renders(o))]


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
    live = [o for o in mesh_objs if renders(o)]
    arc = [o.name for o in mesh_objs if any(c.hide_render for c in o.users_collection)]
    if arc:
        log(f"  in render-hidden collections ({len(arc)}): " + ", ".join(sorted({c.name for o in mesh_objs for c in o.users_collection if c.hide_render})))
    flag("not rendered", [o.name for o in mesh_objs if o.hide_render])
    flag("hidden in viewport only", [o.name for o in mesh_objs if o.hide_get() and not o.hide_render])
    flag("shape keys left on", [o.name for o in live if o.data.shape_keys
                                and any(k.value for k in o.data.shape_keys.key_blocks[1:])])
    flag("mostly inward normals (rough; brims and dishes read high)",
         [f"{o.name} {inward_share(o):.0%}" for o in live if inward_share(o) >= 0.5])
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
    off = sorted(o.name for o in sc.objects if o.type == "MESH" and o.hide_render)  # archive collections not listed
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
    if "game_face_ref" in bpy.data.collections:  # same rule as tools/blend_to_glb.py (CI): reference face not exported
        ref = bpy.data.collections["game_face_ref"]
        for o in list(ref.all_objects):
            bpy.data.objects.remove(o)  # in memory only; the file is not saved
    for c in bpy.data.collections:  # hidden collections export skinned meshes in local space: show all, in memory
        c.hide_viewport = False; c.hide_render = False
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
    world_c = world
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
    box = None
    if new:
        moved, mx, nk = _apply(o, new, w)
        log(f"{a.op} {o.name}: {moved}/{len(world)} verts moved, max {mx * MM:.1f} mm"
            + (f", {nk} shape-key blocks kept in step" if nk else ""))
        pts = [world_c[i] for i in new] + list(new.values())
        if pts:
            box = (Vector(map(min, *pts)) if len(pts) > 1 else pts[0], Vector(map(max, *pts)) if len(pts) > 1 else pts[0])
    with quiet():
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.dst))
    log(f"saved {a.dst}")
    if not a.no_pics:
        before_after(a, box)


def before_after(a, box):
    """Front and side of the edited area, before and after, as one 1200x300 sheet (about 500 tokens to look at)."""
    tiles = []
    out = a.out; os.makedirs(out, exist_ok=True)
    stem = os.path.splitext(os.path.basename(a.dst))[0]
    for tag, path in (("before", a.src), ("after", a.dst)):
        open_file(path)
        o = bpy.data.objects[a.obj]
        lo, hi = box if box else world_bounds([o])
        cen = (lo + hi) / 2; span = max(max(hi - lo) * 1.6, 0.06)
        cam = stage(argparse.Namespace(keep_lights=False, keep_keys=False, hide=a.hide, res=300, engine="cycles", samples=16))
        for v in ("front", "side"):
            aim(cam, cen, VIEWS[v], span)
            pth = os.path.join(out, f"{stem}_{tag}_{v}.png")
            bpy.context.scene.render.filepath = pth
            with quiet():
                bpy.ops.render.render(write_still=True)
            tiles.append(pth)
    order = [tiles[0], tiles[2], tiles[1], tiles[3]]  # before front, after front, before side, after side
    sheet = os.path.join(out, f"{stem}_before_after.png"); contact_sheet(order, sheet)
    log(f"pics   {sheet}  (before|after front, before|after side)")



# ---------------------------------------------------------------- sweep (game dance poses -> clip count)
def _overlap_pairs(objs_a, objs_b, dg):
    def tree(objs):
        bm = bmesh.new()
        for o in objs:
            t = bmesh.new(); t.from_object(o, dg); t.transform(o.matrix_world)
            me = bpy.data.meshes.new("wb_tmp"); t.to_mesh(me); t.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
        return BVHTree.FromBMesh(bm), bm
    ta, ba = tree(objs_a); tb, bb = tree(objs_b)
    ba.faces.ensure_lookup_table()
    pairs = ta.overlap(tb)
    zs = [ba.faces[i].calc_center_median().z for i, _ in pairs] if pairs else []
    ba.free(); bb.free()
    return len(pairs), zs


def cmd_sweep(a):
    import json
    from mathutils import Matrix
    open_file(a.file)
    d = json.load(open(a.poses))
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    for pb in arm.pose.bones:  # the game ignores Blender constraints; so must the sweep
        for c in pb.constraints:
            c.mute = True
        pb.rotation_mode = "QUATERNION"
    C = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # Godot Y-up -> Blender Z-up
    Ci = C.transposed()
    idx = {n: i for i, n in enumerate(d["bones"])}
    order = sorted(arm.pose.bones, key=lambda pb: len(pb.parent_recursive))
    missing = [pb.name for pb in order if pb.name not in idx]
    if missing:
        log(f"sweep: {len(missing)} Blender bones not in the dump (left at rest): {', '.join(missing[:6])}")
    import fnmatch
    pick = lambda spec: [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render
                         and any(fnmatch.fnmatch(o.name, p) for p in spec.split(","))]
    A, B = pick(a.a), pick(a.b)
    log(f"sweep: {len(A)} moving meshes vs {len(B)}; {len(d['bones'])} bones from the game")
    gests = a.gestures.split(",") if a.gestures else list(d["gestures"])

    def pose_frame(row):
        D = {}
        for pb in order:
            if pb.name not in idx:
                continue
            m = row[idx[pb.name]]
            if any(x is None or not math.isfinite(x) or abs(x) > 100 for x in m):  # the game posed it to NaN: keep it at rest
                bad.add(pb.name); D[pb.name] = D.get(pb.parent.name, Matrix.Identity(4)) if pb.parent else Matrix.Identity(4)
                continue
            Dg = Matrix((m[0:4], m[4:8], m[8:12], (0, 0, 0, 1)))
            D[pb.name] = C @ Dg @ Ci
        for pb in order:
            if pb.name not in D:
                continue
            Rb = pb.bone.matrix_local
            Dp = D.get(pb.parent.name, Matrix.Identity(4)) if pb.parent else Matrix.Identity(4)
            pb.matrix_basis = Rb.inverted() @ Dp.inverted() @ D[pb.name] @ Rb
        bpy.context.view_layer.update()

    worst = None
    bad = set()
    for g in gests:
        frames = d["gestures"][g]
        pose_frame(frames[0])
        if g in d.get("check", {}):  # proof the pose arrived: bone heads vs the game's, in mm
            err = max([(arm.matrix_world @ arm.pose.bones[n].head - (C @ Vector(d["check"][g][idx[n]]))).length
                       for n in idx if n in arm.pose.bones and n not in bad
                       and all(x is not None and math.isfinite(x) for x in d["check"][g][idx[n]])] or [0])
        hits, top, zall = 0, (0, -1), []
        for k, row in enumerate(frames):
            pose_frame(row)
            n, zs = _overlap_pairs(A, B, bpy.context.evaluated_depsgraph_get())
            if n:
                hits += 1; zall += zs
                if n > top[0]:
                    top = (n, k)
        zt = f", at z {min(zall)*MM:.0f}..{max(zall)*MM:.0f} mm" if zall else ""
        log(f"{g:6s} {hits:3d}/{len(frames)} frames clip, worst frame {top[1]} ({top[0]} tri pairs){zt}"
            + (f"  [pose check {err*MM:.1f} mm]" if g in d.get("check", {}) else ""))
        if top[0] and (worst is None or top[0] > worst[0]):
            worst = (top[0], g, top[1])
    if bad:
        log(f"NaN bones in the game's pose (held at rest, {len(bad)}): {', '.join(sorted(bad)[:8])} ...")
    if a.show:
        g, k = a.show.split(":"); worst = (0, g, int(k))
    if worst and (a.render or a.show):
        pose_frame(d["gestures"][worst[1]][worst[2]])
        cam = stage(argparse.Namespace(keep_lights=False, keep_keys=False, hide="", res=a.res, engine="cycles",
                                       samples=16))
        aim_game(cam, "game")
        os.makedirs(a.out, exist_ok=True)
        path = os.path.join(a.out, f"sweep_{worst[1]}_{worst[2]}.png")
        bpy.context.scene.render.filepath = path
        with quiet():
            bpy.ops.render.render(write_still=True)
        log(f"worst: {worst[1]} frame {worst[2]} -> {path}")



# ---------------------------------------------------------------- compare (outline vs a reference picture)
a_thresh = [0.08]


def _mask_from_image(path, crop=None):
    import numpy as np
    im = bpy.data.images.load(os.path.abspath(path)); w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]  # row 0 = top
    bpy.data.images.remove(im)
    if crop:
        x0, y0, x1, y1 = [float(v) for v in crop.split(",")]
        px = px[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
    if px[..., 3].min() < 0.5:  # transparent background: alpha is the mask
        return px[..., 3] > 0.5
    border = np.concatenate([px[0, :, :3], px[-1, :, :3], px[:, 0, :3], px[:, -1, :3]])
    bg = np.median(border, axis=0)
    return np.linalg.norm(px[..., :3] - bg, axis=2) > a_thresh[0]


def _fill_rows(m):
    import numpy as np
    out = np.zeros_like(m)
    for r in range(m.shape[0]):
        c = np.nonzero(m[r])[0]
        if len(c):
            out[r, c[0]:c[-1] + 1] = True
    return out


def cmd_compare(a):
    import numpy as np
    open_file(a.file)
    sc = bpy.context.scene
    hide = [p for p in (a.hide or "").split(",") if p]
    for o in sc.objects:
        if hide and o.name.startswith(tuple(hide)):
            o.hide_render = True
    lo, hi = world_bounds(meshes()); size = hi - lo
    arm = next((o for o in sc.objects if o.type == "ARMATURE" and "head" in o.data.bones), None)
    if a.frame == "head" and arm:
        cen = arm.matrix_world @ arm.data.bones["head"].head_local + Vector((0, 0, 0.02)); span = 0.36
    else:
        cen = (lo + hi) / 2; span = max(size)
    cd = bpy.data.cameras.new("wb_cam"); cam = bpy.data.objects.new("wb_cam", cd); sc.collection.objects.link(cam)
    sc.camera = cam; aim(cam, cen, VIEWS[a.view], span)  # same framing as `render` (close / full views)
    r = sc.render; r.engine = "BLENDER_WORKBENCH"; r.film_transparent = True
    r.resolution_x = r.resolution_y = a.res; r.resolution_percentage = 100
    sc.display.shading.light = "FLAT"; sc.display.shading.color_type = "SINGLE"
    tmp = "/tmp/wb_cmp_model.png"; r.filepath = tmp
    with quiet():
        bpy.ops.render.render(write_still=True)
    mm_px = cam.data.ortho_scale * MM / a.res
    model = _fill_rows(_mask_from_image(tmp))
    rows = np.nonzero(model.any(1))[0]
    if a.crop_mm:  # keep model rows between two heights (mm, world z), e.g. chin to crown
        z0, z1 = [float(v) for v in a.crop_mm.split(",")]
        ztop = (cen.z * MM) + a.res / 2 * mm_px
        keep = [rr for rr in rows if z0 <= ztop - rr * mm_px <= z1]
        model[:], rows = False, np.array(keep)
        model = _fill_rows(_mask_from_image(tmp)); cut = np.zeros_like(model); cut[keep] = model[keep]; model = cut
    ref = _fill_rows(_mask_from_image(a.ref, a.ref_crop))
    if not ref.any() or not model.any():
        sys.exit("compare: empty outline (check --hide, --frame, or the reference background)")
    # scale and place the reference so its outline spans the same rows as the model's
    mr = np.nonzero(model.any(1))[0]; rr = np.nonzero(ref.any(1))[0]
    k = (mr[-1] - mr[0] + 1) / (rr[-1] - rr[0] + 1)
    rc = np.nonzero(ref.any(0))[0]; mc = np.nonzero(model.any(0))[0]
    ref_cx = (rc[0] + rc[-1]) / 2; mod_cx = (mc[0] + mc[-1]) / 2
    al = np.zeros_like(model)
    for y in range(mr[0], mr[-1] + 1):
        sy = int(rr[0] + (y - mr[0]) / k)
        if 0 <= sy < ref.shape[0]:
            c = np.nonzero(ref[sy])[0]
            if len(c):
                L = int(round(mod_cx + (c[0] - ref_cx) * k)); R = int(round(mod_cx + (c[-1] - ref_cx) * k))
                al[y, max(L, 0):min(R + 1, al.shape[1])] = True
    inter = (al & model).sum(); union = (al | model).sum()
    ztop = cen.z * MM + a.res / 2 * mm_px
    bands = []
    step = max(1, int(a.band / mm_px))
    edge = int(model.shape[0] * 0.08)  # rows cut by the frame edge (shoulders, hat) are not outline: skip them
    for y0 in range(max(mr[0], edge), min(mr[-1] + 1, model.shape[0] - edge), step):
        dl, dr = [], []
        for y in range(y0, min(y0 + step, mr[-1] + 1)):
            m = np.nonzero(model[y])[0]; f = np.nonzero(al[y])[0]
            if len(m) and len(f):
                dl.append((f[0] - m[0]) * mm_px); dr.append((m[-1] - f[-1]) * mm_px)
        if dl:
            bands.append((ztop - y0 * mm_px, float(np.mean(dl)), float(np.mean(dr))))
    log(f"compare {a.view} ({a.frame}): overlap {inter / union:.0%}; height matched, reference scaled x{k:.3f}")
    worst = sorted(bands, key=lambda b: -max(abs(b[1]), abs(b[2])))[:a.top]
    side = ("left", "right") if a.view == "front" else ("back", "front")
    for z, l_, r_ in sorted(worst, key=lambda b: -b[0]):
        log(f"  z {z:6.0f} mm: model {side[0]} edge {l_:+5.1f} mm, {side[1]} edge {r_:+5.1f} mm  (+ = model sticks out)")
    img = np.zeros(model.shape + (4,), np.float32); img[..., 3] = 1
    img[..., 0] = model * 0.9; img[..., 1] = al * 0.9; img[..., 2] = (model & al) * 0.2
    os.makedirs(a.out, exist_ok=True)
    out = os.path.join(a.out, f"compare_{a.view}_{a.frame}.png")
    h_, w_ = model.shape
    im = bpy.data.images.new("wb_cmp", w_, h_); im.pixels = img[::-1].ravel()
    im.filepath_raw = out; im.file_format = "PNG"; im.save()
    log(f"overlay {out}  (red: model only, green: reference only, yellow: both)")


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
    q.add_argument("--no-pics", action="store_true", help="skip the before/after sheet")
    q.add_argument("--hide", default="", help="pics: hide objects by name prefix (e.g. hat_ when editing the face)")
    q.add_argument("--out", default="/home/claude/out/wb")
    q = s.add_parser("sweep", help="clip count over the game's dance poses (dump them with tools/wb/posedump.gd)")
    q.add_argument("file"); q.add_argument("poses")
    q.add_argument("--a", default="suit_jacket,hand_*,fg*,fh*,thumb_*", help="moving meshes, comma-separated, * allowed")
    q.add_argument("--b", default="hat_*", help="meshes they must not cross, * allowed")
    q.add_argument("--gestures"); q.add_argument("--render", action="store_true", help="render the worst frame")
    q.add_argument("--show", help="gesture:frame to render instead (compare with posedump POSEDUMP_SHOT)")
    q.add_argument("--res", type=int, default=300); q.add_argument("--out", default="/home/claude/out/wb")
    q = s.add_parser("compare", help="outline vs a reference picture, in mm per height band")
    q.add_argument("file"); q.add_argument("ref")
    q.add_argument("--view", default="front", choices=["front", "side", "back", "right"])
    q.add_argument("--frame", default="head", choices=["head", "full"])
    q.add_argument("--hide", default="hat_", help="name prefixes to leave out of the outline (default: the hat)")
    q.add_argument("--crop-mm", dest="crop_mm", help="model rows to compare: zmin,zmax in mm (e.g. chin to crown)")
    q.add_argument("--ref-crop", dest="ref_crop", help="reference crop as fractions x0,y0,x1,y1")
    q.add_argument("--band", type=float, default=10, help="mm per reported band")
    q.add_argument("--top", type=int, default=4, help="how many worst bands to print")
    q.add_argument("--res", type=int, default=400); q.add_argument("--out", default="/home/claude/out/wb")
    a = p.parse_args(argv)
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()

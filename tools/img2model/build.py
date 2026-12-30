# Blender-side builder for the img2model pipeline.
# Run headless:
#   blender --background --python tools/img2model/build.py -- SPEC.json --out OUTDIR [options]
# Options: --res 640 --samples 16 --views front,three_quarter,side,back --no-render --no-glb --blend
#
# SPEC.json (declarative, small; see tools/img2model/README.md for the full schema):
# {
#   "name": "freshtoast2", "height": 1.0,
#   "materials": {"fur": {"color": "#4d2210", "rough": 0.8}, "eye": "#2a6bd6"},
#   "parts": [
#     {"name": "torso", "type": "sphere", "pos": [0, 0, 0.45], "size": [0.5, 0.4, 0.6], "mat": "fur"},
#     {"name": "ear", "type": "sphere", "pos": [0.12, 0, 0.9], "size": [0.1, 0.06, 0.1], "mat": "fur", "mirror_x": true}
#   ]
# }
# Coordinates: X right, Z up, front of the model is -Y. Parts are built around their own
# origin, then rot (Euler degrees) is applied, then pos. mesh size values are FULL extents
# (a sphere with size [0.5, 0.4, 0.6] is 0.5 wide, 0.4 deep, 0.6 tall), which keeps the
# spec independent of Blender primitive radius conventions.
import bpy
import bmesh
import json
import math
import sys
import time
from pathlib import Path
from mathutils import Vector
import numpy as np


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    if not argv:
        raise SystemExit("usage: blender --background --python build.py -- SPEC.json --out OUTDIR [--res 640] [--samples 16] [--views front,three_quarter,side,back] [--no-render] [--no-glb]")
    spec = Path(argv[0])
    out = None
    res, samples = 640, 16
    views = ["front", "three_quarter", "side", "back"]
    render, glb = True, True
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--out":
            out = Path(argv[i + 1]); i += 2
        elif a == "--res":
            res = int(argv[i + 1]); i += 2
        elif a == "--samples":
            samples = int(argv[i + 1]); i += 2
        elif a == "--views":
            views = [v.strip() for v in argv[i + 1].split(",") if v.strip()]; i += 2
        elif a == "--no-render":
            render = False; i += 1
        elif a == "--no-glb":
            glb = False; i += 1
        else:
            raise SystemExit(f"unknown argument: {a}")
    if out is None:
        out = spec.parent
    return spec, out, res, samples, views, render, glb


# ----------------------------------------------------------------------------- helpers
def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(h: str, alpha: float = 1.0):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), alpha)


def make_material(name: str, d):
    if isinstance(d, str):
        d = {"color": d}
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    col = d.get("color", "#cccccc")
    bsdf.inputs["Base Color"].default_value = hex_rgba(col, 1.0)
    bsdf.inputs["Roughness"].default_value = float(d.get("rough", 0.65))
    bsdf.inputs["Metallic"].default_value = float(d.get("metal", 0.0))
    if "spec" in d and "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = float(d["spec"])
    alpha = float(d.get("alpha", 1.0))
    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
    if "emit" in d:
        bsdf.inputs["Emission Color"].default_value = hex_rgba(d["emit"])
        bsdf.inputs["Emission Strength"].default_value = float(d.get("emit_strength", 1.0))
    return m


def activate(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def smooth(o, auto_angle=None):
    activate(o)
    if auto_angle is not None:
        try:
            bpy.ops.object.shade_auto_smooth(angle=math.radians(auto_angle))
            return
        except Exception:
            pass
    try:
        bpy.ops.object.shade_smooth()
    except Exception:
        pass


def apply_scale(o):
    activate(o)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)


def mesh_from_bm(name: str, bm, mat, smooth_shade=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if mat is not None:
        o.data.materials.append(mat)
    if smooth_shade:
        for p in me.polygons:
            p.use_smooth = True
    return o


def make_loft(name, rings, mat, seg=24):
    """rings: list of {z, rx, ry, x=0, y=0} bottom -> top (or any order along Z)."""
    bm = bmesh.new()
    loops = []
    for ring in rings:
        z = float(ring["z"]); rx = float(ring["rx"]); ry = float(ring.get("ry", ring["rx"]))
        x = float(ring.get("x", 0.0)); y = float(ring.get("y", 0.0))
        vs = []
        for k in range(seg):
            a = 2.0 * math.pi * k / seg
            vs.append(bm.verts.new((x + rx * math.cos(a), y + ry * math.sin(a), z)))
        loops.append(vs)
    for i in range(len(loops) - 1):
        a, b = loops[i], loops[i + 1]
        for k in range(seg):
            k2 = (k + 1) % seg
            bm.faces.new((a[k], a[k2], b[k2], b[k]))
    # end caps (triangle fans so the shading is clean)
    for loop, flip in ((loops[0], True), (loops[-1], False)):
        ring = rings[0] if flip else rings[-1]
        c = bm.verts.new((float(ring.get("x", 0.0)), float(ring.get("y", 0.0)), float(ring["z"])))
        for k in range(seg):
            k2 = (k + 1) % seg
            tri = (loop[k2], loop[k], c) if flip else (loop[k], loop[k2], c)
            bm.faces.new(tri)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_from_bm(name, bm, mat)


def make_lathe(name, profile, mat, seg=24):
    """profile: list of [r, z] rotated around Z."""
    rings = [{"z": float(p[1]), "rx": float(p[0]), "ry": float(p[0])} for p in profile]
    return make_loft(name, rings, mat, seg)


def build_part(p, mats):
    t = p.get("type", "sphere").lower()
    name = p.get("name", t)
    mat = mats.get(p.get("mat")) if isinstance(p.get("mat"), str) else None
    size = p.get("size", [0.1, 0.1, 0.1])
    if isinstance(size, (int, float)):
        size = [size, size, size]
    size = [float(s) for s in size]

    if t == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=int(p.get("segments", 28)), ring_count=int(p.get("rings", 14)), radius=0.5, location=(0, 0, 0))
        o = bpy.context.active_object; o.name = name
        o.scale = size
        apply_scale(o)
        if mat: o.data.materials.append(mat)
        smooth(o)
    elif t == "box":
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
        o = bpy.context.active_object; o.name = name
        o.scale = size
        apply_scale(o)
        if mat: o.data.materials.append(mat)
        bev = float(p.get("bevel", 0.0))
        if bev > 0.0:
            bev = min(bev, min(size) * 0.49)
            m = o.modifiers.new("bevel", "BEVEL")
            m.width = bev; m.segments = int(p.get("bevel_segments", 3)); m.limit_method = 'ANGLE'
            activate(o)
            bpy.ops.object.modifier_apply(modifier=m.name)
            smooth(o, auto_angle=40)
        elif p.get("smooth", False):
            smooth(o)
    elif t == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=int(p.get("segments", 28)), radius=0.5, depth=1.0, location=(0, 0, 0))
        o = bpy.context.active_object; o.name = name
        o.scale = size
        apply_scale(o)
        if mat: o.data.materials.append(mat)
        smooth(o, auto_angle=40)
    elif t == "cone":
        r2 = float(p.get("r2", 0.0))  # top radius as fraction of bottom radius (0 = point, 1 = cylinder)
        bpy.ops.mesh.primitive_cone_add(vertices=int(p.get("segments", 28)), radius1=0.5, radius2=0.5 * r2, depth=1.0, location=(0, 0, 0))
        o = bpy.context.active_object; o.name = name
        o.scale = size
        apply_scale(o)
        if mat: o.data.materials.append(mat)
        smooth(o, auto_angle=40)
    elif t == "torus":
        major = float(p.get("major", 0.1)); minor = float(p.get("minor", 0.02))
        bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=int(p.get("segments", 32)), minor_segments=int(p.get("minor_segments", 10)), location=(0, 0, 0))
        o = bpy.context.active_object; o.name = name
        if mat: o.data.materials.append(mat)
        smooth(o)
    elif t == "loft":
        o = make_loft(name, p.get("rings", []), mat, int(p.get("segments", 24)))
    elif t == "lathe":
        o = make_lathe(name, p.get("profile", []), mat, int(p.get("segments", 24)))
    else:
        raise SystemExit(f"build: unknown part type '{t}' on '{name}'")

    rot = p.get("rot", [0, 0, 0])
    o.rotation_mode = 'XYZ'
    o.rotation_euler = tuple(math.radians(float(a)) for a in rot)
    pos = p.get("pos", [0, 0, 0])
    o.location = Vector((float(pos[0]), float(pos[1]), float(pos[2])))
    return o


def main():
    t0 = time.time()
    spec_path, out_dir, res, samples, views, do_render, do_glb = parse_args()
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    name = spec.get("name", spec_path.stem)
    target_h = float(spec.get("height", 1.0))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'

    mats = {k: make_material(k, v) for k, v in spec.get("materials", {}).items()}
    if "default" not in mats:
        mats["default"] = make_material("default", "#b0b0b0")

    root = bpy.data.objects.new("ModelRoot", None)
    root.empty_display_size = 0.2
    scene.collection.objects.link(root)
    groups = {}
    objs = []
    glb_file = spec.get("glb_file")
    mesh_file = spec.get("mesh_file")
    if glb_file:
        gp = Path(glb_file)
        if not gp.is_absolute():
            gp = (Path(spec_path).parent / gp).resolve()
        before = set(scene.objects)
        bpy.ops.import_scene.gltf(filepath=str(gp))
        imported = [o for o in scene.objects if o not in before]
        for o in imported:
            if o.parent is None:
                o.parent = root
            if o.type == 'MESH':
                try:
                    o.data.use_auto_smooth = False
                except Exception:
                    pass
                for poly in o.data.polygons:
                    poly.use_smooth = True
                o.data.update()
                objs.append(o)
    elif mesh_file:
        # reconstruction mesh (tools/img2model/reconstruct.py): verts/faces + per-vertex photo colours
        mp = Path(mesh_file)
        if not mp.is_absolute():
            mp = (Path(spec_path).parent / mp).resolve()
        data = np.load(mp)
        verts = data["verts"].astype(np.float64)
        faces = data["faces"].astype(np.int64)
        cols = data["colors"].astype(np.float64)
        uv = data["uv"].astype(np.float32) if "uv" in data else None
        loop_uv = data["loop_uv"].astype(np.float32) if "loop_uv" in data else None
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts.tolist(), [], faces.tolist())
        me.update()
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
        for poly in me.polygons:
            poly.use_smooth = True
        o = bpy.data.objects.new(name, me)
        scene.collection.objects.link(o)
        o.parent = root
        has_uv = False
        if loop_uv is not None and len(loop_uv) == len(me.loops):
            uvl = me.uv_layers.new(name="UVMap")
            uvl.data.foreach_set("uv", loop_uv.ravel())
            has_uv = True
        elif uv is not None:
            vidx = np.empty(len(me.loops), dtype=np.int32)
            me.loops.foreach_get("vertex_index", vidx)
            uvl = me.uv_layers.new(name="UVMap")
            uvl.data.foreach_set("uv", uv[vidx].ravel())
            has_uv = True
        # colour attribute in linear space (sRGB photo colours -> linear), kept as fallback/export
        lin = np.where(cols <= 0.04045, cols / 12.92, ((cols + 0.055) / 1.055) ** 2.4)
        rgba = np.concatenate([lin, np.ones((len(lin), 1))], axis=1).astype(np.float32)
        ca = me.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
        ca.data.foreach_set("color", rgba.ravel())
        try:
            me.color_attributes.active_color = ca
        except Exception:
            pass
        m = bpy.data.materials.new("photo_skin"); m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        bsdf.inputs["Roughness"].default_value = float(spec.get("recon_rough", 0.86))
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.14
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.0
        tex_name = spec.get("texture")
        if tex_name and has_uv:
            tp = Path(tex_name)
            if not tp.is_absolute():
                tp = (mp.parent / tp).resolve()
            img = bpy.data.images.load(str(tp))
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = img
            nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])

            rough_name = spec.get("rough_texture")
            if rough_name:
                rp = Path(rough_name)
                if not rp.is_absolute():
                    rp = (mp.parent / rp).resolve()
                if rp.exists():
                    r_img = bpy.data.images.load(str(rp))
                    r_img.colorspace_settings.name = 'Non-Color'
                    rn = nt.nodes.new("ShaderNodeTexImage")
                    rn.image = r_img
                    nt.links.new(rn.outputs["Color"], bsdf.inputs["Roughness"])

            bump_name = spec.get("bump_texture")
            if bump_name:
                bp = Path(bump_name)
                if not bp.is_absolute():
                    bp = (mp.parent / bp).resolve()
                if bp.exists():
                    b_img = bpy.data.images.load(str(bp))
                    b_img.colorspace_settings.name = 'Non-Color'
                    bn = nt.nodes.new("ShaderNodeTexImage")
                    bn.image = b_img
                    bump = nt.nodes.new("ShaderNodeBump")
                    bump.inputs["Strength"].default_value = float(spec.get("bump_strength", 0.14))
                    bump.inputs["Distance"].default_value = float(spec.get("bump_distance", 0.0025))
                    nt.links.new(bn.outputs["Color"], bump.inputs["Height"])
                    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        else:
            attr = nt.nodes.new("ShaderNodeVertexColor")
            attr.layer_name = "Col"
            nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
        me.materials.append(m)
        target_tris = int(spec.get("target_tris", 0) or 0)
        if target_tris > 0 and len(faces) > target_tris:
            mod = o.modifiers.new("Decimate", 'DECIMATE')
            mod.decimate_type = 'COLLAPSE'
            mod.ratio = max(0.05, min(1.0, target_tris / float(len(faces))))
            mod.use_collapse_triangulate = True
            try:
                mod.delimit = {'UV'}
            except Exception:
                pass
            activate(o)
            bpy.ops.object.modifier_apply(modifier=mod.name)
        objs.append(o)
    else:
        for p in spec.get("parts", []):
            variants = [p]
            if p.get("mirror_x", False):
                q = json.loads(json.dumps(p))
                q["name"] = p.get("name", p.get("type", "part")) + "_mirror"
                r = q.get("rot", [0, 0, 0])
                q["rot"] = [r[0], -r[1], -r[2]]
                q["pos"] = [-q.get("pos", [0, 0, 0])[0], q.get("pos", [0, 0, 0])[1], q.get("pos", [0, 0, 0])[2]]
                q["mirror_x"] = False
                variants.append(q)
            for v in variants:
                o = build_part(v, mats)
                objs.append(o)
                g = v.get("group")
                if g:
                    if g not in groups:
                        e = bpy.data.objects.new(g, None); e.empty_display_size = 0.1
                        scene.collection.objects.link(e); e.parent = root
                        groups[g] = e
                    o.parent = groups[g]
                else:
                    o.parent = root

    if not objs:
        raise SystemExit("build: spec has no parts")

    bpy.context.view_layer.update()
    # world bbox as authored
    mn = Vector((1e9, 1e9, 1e9)); mx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mn.x = min(mn.x, w.x); mn.y = min(mn.y, w.y); mn.z = min(mn.z, w.z)
            mx.x = max(mx.x, w.x); mx.y = max(mx.y, w.y); mx.z = max(mx.z, w.z)
    auto = bool(spec.get("auto_normalize", True))
    if auto:
        cx = (mn.x + mx.x) * 0.5
        s = target_h / max(mx.z - mn.z, 1e-6)
        root.scale = (s, s, s)
        root.location = (-cx * s, 0.0, -mn.z * s)
    else:
        s = 1.0
    bpy.context.view_layer.update()

    # world bbox after normalization
    bmn = Vector((1e9, 1e9, 1e9)); bmx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            bmn.x = min(bmn.x, w.x); bmn.y = min(bmn.y, w.y); bmn.z = min(bmn.z, w.z)
            bmx.x = max(bmx.x, w.x); bmx.y = max(bmx.y, w.y); bmx.z = max(bmx.z, w.z)
    W = bmx.x - bmn.x; D = bmx.y - bmn.y; H = bmx.z - bmn.z
    center = Vector(((bmn.x + bmx.x) * 0.5, (bmn.y + bmx.y) * 0.5, (bmn.z + bmx.z) * 0.5))

    tris = 0
    for o in objs:
        if o.type == 'MESH':
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)

    # ------------------------------------------------------------------ crisp studio lighting rig
    span = max(H, W, D, 1e-3)
    world = bpy.data.worlds.new("World"); scene.world = world; world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.28, 0.30, 0.34, 1.0)
    bg.inputs[1].default_value = 0.36

    def softbox(nm, dir_vec, energy, col=(1, 1, 1), size_mult=1.35):
        dv = Vector(dir_vec).normalized()
        loc = center + dv * (span * 2.8)
        bpy.ops.object.light_add(type='AREA', location=loc)
        l = bpy.context.active_object; l.name = nm
        l.data.shape = 'RECTANGLE'
        l.data.size = span * size_mult
        l.data.size_y = span * size_mult * 0.85
        # Scale radiant power with span^2 so illumination stays identical across 0.35m cats and 1.75m humans
        l.data.energy = energy * (span * span) * 18.0
        l.data.color = col
        l.rotation_euler = (center - loc).to_track_quat('-Z', 'Y').to_euler()
        return l

    softbox("key", (-0.52, -0.82, 0.56), 2.75, (1.0, 0.98, 0.95), 1.30)
    softbox("fill", (0.76, -0.52, 0.30), 1.15, (0.90, 0.94, 1.0), 1.85)
    softbox("rim", (0.20, 0.88, 0.58), 1.55, (1.0, 0.96, 0.90), 1.25)

    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam_data.type = 'ORTHO'
    cam_data.clip_start = 0.01; cam_data.clip_end = 200.0

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    has_oidn = False
    try:
        has_oidn = bool(getattr(bpy.app.build_options, "openimagedenoise", False))
    except Exception:
        has_oidn = False
    scene.cycles.use_denoising = has_oidn
    scene.render.resolution_x = res; scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    try:
        scene.view_settings.view_transform = 'AgX'
        for look_cand in ('AgX - Punchy', 'AgX - Medium High Contrast', 'Medium High Contrast'):
            try:
                scene.view_settings.look = look_cand
                break
            except Exception:
                continue
        scene.view_settings.exposure = 0.18
    except Exception:
        scene.view_settings.view_transform = 'Standard'
        try:
            scene.view_settings.look = 'Medium High Contrast'
        except Exception:
            pass

    span = max(H, W, D, 1e-3)

    def set_cam(view):
        if view == "front":
            d = Vector((0, -1, 0))
            ortho = max(H, W) * 1.12
        elif view == "back":
            d = Vector((0, 1, 0))
            ortho = max(H, W) * 1.12
        elif view == "side":
            d = Vector((1, 0, 0))
            ortho = max(H, D) * 1.12
        elif view == "side_l":
            d = Vector((-1, 0, 0))
            ortho = max(H, D) * 1.12
        elif view in ("three_quarter", "34"):
            az = math.radians(35); el = math.radians(12)
            d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
            proj_w = abs(W * math.cos(az)) + abs(D * math.sin(az))
            ortho = max(H, proj_w) * 1.12
        else:
            raise SystemExit(f"build: unknown view '{view}'")
        cam.location = center + d * (span * 4.0)
        cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam_data.ortho_scale = ortho

    info = {
        "name": name, "height": round(H, 4), "width": round(W, 4), "depth": round(D, 4),
        "bbox_min": [round(v, 4) for v in bmn], "bbox_max": [round(v, 4) for v in bmx],
        "parts": len(objs), "tris": tris, "scale_applied": round(s, 5), "views": [],
    }

    if do_render:
        rdir = out_dir / "renders"; rdir.mkdir(parents=True, exist_ok=True)
        for v in views:
            set_cam(v)
            scene.render.filepath = str(rdir / f"{v}.png")
            bpy.ops.render.render(write_still=True)
            info["views"].append(v)

    set_cam("three_quarter")
    (out_dir / "build_info.json").write_text(json.dumps(info, indent=1), encoding="utf-8")

    blend_path = out_dir / f"{name}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    if do_glb:
        glb_path = out_dir / f"{name}.glb"
        try:
            bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format='GLB', export_apply=True, export_cameras=False, export_lights=False)
        except Exception as e:
            print("build: glb export failed:", e)

    print(f"BUILD_OK {name}: parts={len(objs)} tris={tris} size={W:.3f}x{D:.3f}x{H:.3f} ({time.time() - t0:.1f}s)")
    print(f"out: {blend_path} | renders: {out_dir / 'renders'}")


if __name__ == "__main__":
    main()

"""Sets for the title paintings: Poly Haven models and materials (CC0, fetched once into $PH_CACHE), lamps, camera, cards of real rendered fire and smoke.
prop("ArmChair_01", (x, y, z), yaw, scale) | tex("wood_floor", scale) -> material | lamp(...) | cam(...) | shoot(path)"""
import bpy, glob, json, math, os, subprocess, sys
import numpy as np
from math import pi, radians
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); C = os.environ.get("PH_CACHE", "/tmp/pw/ph"); os.makedirs(C, exist_ok=True); sc = bpy.context.scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); global sc; sc = bpy.context.scene; r = sc.render; r.engine = "CYCLES"; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.cycles.max_bounces = 8; sc.cycles.transparent_max_bounces = 24; sc.cycles.sample_clamp_indirect = 6; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .02; r.use_persistent_data = False
def link(o): bpy.context.scene.collection.objects.link(o); return o
def _get(u, f):
    if os.path.exists(f) and os.path.getsize(f): return f
    os.makedirs(os.path.dirname(f), exist_ok=True); subprocess.run(["curl", "-s", "-f", "-L", "-m", "120", "--retry", "3", "-A", "asset-fetch/1.0", "-o", f + ".part", u], check=True); os.replace(f + ".part", f); return f
def files(slug): return json.load(open(_get(f"https://api.polyhaven.com/files/{slug}", f"{C}/{slug}/files.json")))
def fetch(slug, res="2k"):
    d = files(slug); g = d["gltf"]; g = g.get(res) or g[sorted(g, key=lambda k: int(k[:-1]))[0]]; g = g["gltf"]; b = f"{C}/{slug}/{res}"; f = _get(g["url"], f"{b}/{slug}.gltf")
    for k, v in g["include"].items(): assert ".." not in k; _get(v["url"], f"{b}/{k}")
    return f
def prop(slug, loc=(0, 0, 0), yaw=0.0, s=1.0, rot=None, res="2k", pick=None, ground=False):
    """a Poly Haven model; pick = substring(s) of the parts to keep. Returns the empty that carries it (o["kids"] by .children_recursive)"""
    old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=fetch(slug, res)); new = [o for o in bpy.data.objects if o not in old]; e = link(bpy.data.objects.new(slug, None))
    if pick is not None:
        pk = (pick,) if isinstance(pick, str) else pick
        for o in [o for o in new if o.type == "MESH" and not any(k in o.name for k in pk)]: new.remove(o); bpy.data.objects.remove(o)
    ms = [o for o in new if o.type == "MESH"]; bpy.context.view_layer.update(); cs = np.array([o.matrix_world @ Vector(c) for o in ms for c in o.bound_box]); base = Vector(((cs[:, 0].min() + cs[:, 0].max()) / 2, (cs[:, 1].min() + cs[:, 1].max()) / 2, cs[:, 2].min()))
    for o in new:
        if o.parent is None: o.parent = e; o.matrix_parent_inverse = Matrix.Translation(-base)
    e["slug"] = slug; e["size"] = [float(x) for x in cs.max(0) - cs.min(0)]; e.location = loc; e.rotation_euler = rot or (0, 0, radians(yaw)); e.scale = (s,) * 3 if not isinstance(s, tuple) else s; bpy.context.view_layer.update(); return e
def meshes(e): return [o for o in e.children_recursive if o.type == "MESH"]
def copy(e, loc, yaw=0.0, s=None, rot=None):
    n = link(bpy.data.objects.new(e.name, None)); n.location = loc; n.rotation_euler = rot or (0, 0, radians(yaw)); n.scale = e.scale if s is None else (s,) * 3; m = {e: n}
    def rec(a, b):
        for ch in a.children: c = ch.copy(); link(c); c.parent = b; c.matrix_parent_inverse = ch.matrix_parent_inverse.copy(); rec(ch, c)
    rec(e, n); return n
def img(f, data=False): i = bpy.data.images.load(f, check_existing=True); i.colorspace_settings.name = "Non-Color" if data else "sRGB"; return i
def tex(slug, scale=1.0, col=None, val=1.0, sat=1.0, rough=None, bump=1.0, disp=0.0, rot=0.0, res="2k", coat=0.0, name=None, uv=False, dirt=0.0, var=None):
    """photographed material, projected on the object in metres (box projection, one repeat = 1/scale m); uv=True uses the mesh's UVs"""
    d = files(slug); g = lambda k: d[k][res]["jpg"]["url"] if k in d and res in d[k] else None; f = {k: _get(u, f"{C}/{slug}/{res}/{k}.jpg") for k in ("Diffuse", "nor_gl", "Rough", "Displacement", "arm") for u in [g(k)] if u}
    if "Diffuse" not in f: k = (var or sorted(x for x in d if x.startswith(("col", "diff")))[0]); f["Diffuse"] = _get(g(k), f"{C}/{slug}/{res}/{k}.jpg")
    m = bpy.data.materials.new(name or slug); m.use_fake_user = True; m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; co = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale,) * 3; mp.inputs["Rotation"].default_value = rot if isinstance(rot, tuple) else (0, 0, rot); nt.links.new(co.outputs["UV" if uv else "Object"], mp.inputs[0])
    def T(k, data): t = nt.nodes.new("ShaderNodeTexImage"); t.image = img(f[k], data); t.projection = "FLAT" if uv else "BOX"; t.projection_blend = .2; nt.links.new(mp.outputs[0], t.inputs[0]); return t.outputs[0]
    c = T("Diffuse", False); h = nt.nodes.new("ShaderNodeHueSaturation"); h.inputs["Saturation"].default_value = sat; h.inputs["Value"].default_value = val; nt.links.new(c, h.inputs["Color"]); c = h.outputs[0]
    if col: x = nt.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = "MULTIPLY"; x.inputs[0].default_value = 1; nt.links.new(c, x.inputs[6]); x.inputs[7].default_value = (*col, 1); c = x.outputs[2]
    if dirt:
        n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1.7; n.inputs["Detail"].default_value = 9; n.inputs["Roughness"].default_value = .7; nt.links.new(co.outputs["Object"], n.inputs[0]); r = nt.nodes.new("ShaderNodeMapRange"); r.inputs[1].default_value = .42; r.inputs[2].default_value = .68; r.inputs[3].default_value = 1; r.inputs[4].default_value = 1 - dirt; nt.links.new(n.outputs[0], r.inputs[0])
        x = nt.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = "MULTIPLY"; x.inputs[0].default_value = 1; nt.links.new(c, x.inputs[6]); nt.links.new(r.outputs[0], x.inputs[7]); c = x.outputs[2]
    nt.links.new(c, b.inputs["Base Color"])
    if rough is not None: b.inputs["Roughness"].default_value = rough
    elif "Rough" in f: nt.links.new(T("Rough", True), b.inputs["Roughness"])
    if coat: b.inputs["Coat Weight"].default_value = coat
    if "Displacement" in f: bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = min(1, .55 * bump); bp.inputs["Distance"].default_value = .012 * bump / scale; nt.links.new(T("Displacement", True), bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"])
    elif "nor_gl" in f and uv: k = nt.nodes.new("ShaderNodeNormalMap"); k.inputs["Strength"].default_value = bump; nt.links.new(T("nor_gl", True), k.inputs["Color"]); nt.links.new(k.outputs[0], b.inputs["Normal"])
    return m
def mat(name, col, rough=.5, metal=0.0, bump=0.0, bs=30.0, var=0.0, vs=3.0, sss=0.0, emit=0.0, coat=0.0, trans=0.0, ior=1.45, sheen=0.0, alpha=1.0, col2=None, sssr=(1, .4, .2)):
    m = bpy.data.materials.new(name); m.use_fake_user = True; m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; I = b.inputs; I["Base Color"].default_value = (*col, 1); I["Roughness"].default_value = rough; I["Metallic"].default_value = metal; I["Coat Weight"].default_value = coat; I["Transmission Weight"].default_value = trans; I["IOR"].default_value = ior; I["Sheen Weight"].default_value = sheen; I["Alpha"].default_value = alpha
    if sss: I["Subsurface Weight"].default_value = sss; I["Subsurface Radius"].default_value = sssr; I["Subsurface Scale"].default_value = .01
    if emit: I["Emission Color"].default_value = (*col, 1); I["Emission Strength"].default_value = emit
    if var or bump or col2:
        co = nt.nodes.new("ShaderNodeTexCoord"); n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = vs; n.inputs["Detail"].default_value = 10; n.inputs["Roughness"].default_value = .65; nt.links.new(co.outputs["Object"], n.inputs[0])
        if var or col2: r = nt.nodes.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].position = .32; r.color_ramp.elements[1].position = .68; r.color_ramp.elements[0].color = (*(col2 or [c * (1 - var) for c in col]), 1); r.color_ramp.elements[1].color = (*[min(1, c * (1 + var * .6)) for c in col], 1); nt.links.new(n.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], I["Base Color"])
        if bump: q = nt.nodes.new("ShaderNodeTexNoise"); q.inputs["Scale"].default_value = bs; q.inputs["Detail"].default_value = 8; nt.links.new(co.outputs["Object"], q.inputs[0]); bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .6; bp.inputs["Distance"].default_value = bump; nt.links.new(q.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs[0], I["Normal"])
    return m
def smooth(o, sub=0, bev=0.0, seg=3):
    if bev: b = o.modifiers.new("b", "BEVEL"); b.width = bev; b.segments = seg; b.limit_method = "ANGLE"; b.harden_normals = False
    if sub: o.modifiers.new("s", "SUBSURF").render_levels = sub; o.modifiers["s"].levels = sub
    for p in o.data.polygons: p.use_smooth = True
    return o
def _put(o, m):
    if m: o.data.materials.append(m)
    return o
def box(c, s, m, rot=(0, 0, 0), bev=.006): bpy.ops.mesh.primitive_cube_add(size=1, location=c, rotation=rot); o = bpy.context.object; o.scale = s; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); _put(o, m); return smooth(o, 0, min(bev, min(s) * .45)) if bev else o
def cyl(c, r, h, m, rot=(0, 0, 0), r2=None, seg=64, bev=.004): bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r if r2 is None else r2, depth=h, location=c, rotation=rot, vertices=seg); return smooth(_put(bpy.context.object, m), 0, bev)
def ball(c, r, m, s=(1, 1, 1), rot=(0, 0, 0), seg=48): bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=c, segments=seg, ring_count=seg // 2, rotation=rot); o = bpy.context.object; o.scale = s; return smooth(_put(o, m))
def torus(c, R, r, m, rot=(0, 0, 0)): bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=c, rotation=rot, major_segments=72, minor_segments=20); return smooth(_put(bpy.context.object, m))
def tube(pts, r, m, cyc=False, res=6):
    c = bpy.data.curves.new("t", "CURVE"); c.dimensions = "3D"; c.bevel_depth = 1.0; c.bevel_resolution = res; c.use_fill_caps = True; s = c.splines.new("NURBS"); s.points.add(len(pts) - 1); s.use_endpoint_u = not cyc; s.use_cyclic_u = cyc; s.order_u = 4; s.resolution_u = 8; r = [r] * len(pts) if np.isscalar(r) else r
    for p, q, w in zip(s.points, pts, r): p.co = (*q, 1); p.radius = w
    c.materials.append(m); return link(bpy.data.objects.new("t", c))
def mesh(name, V, F, m=None, sub=0, smoothit=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F]); me.update(); o = link(bpy.data.objects.new(name, me)); _put(o, m); return smooth(o, sub) if smoothit else o
def grid(name, nu, nv, f, m=None, sub=0, cyc=False):      # f(U, V) -> (nu, nv, 3); u, v in 0..1
    U, V = np.meshgrid(np.linspace(0, 1, nu + (1 if cyc else 0))[:nu], np.linspace(0, 1, nv), indexing="ij"); X = np.stack(np.broadcast_arrays(*f(U, V)), -1).reshape(-1, 3); q = [(i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + j + 1, i * nv + j + 1) for i in range(nu if cyc else nu - 1) for j in range(nv - 1)]
    o = mesh(name, X, q, m, sub); uv = o.data.uv_layers.new(name="UVMap"); L = np.array([v for p in q for v in p]); W = np.stack([U.ravel()[L], V.ravel()[L]], -1); uv.data.foreach_set("uv", W.astype(np.float32).ravel()); return o
def plane(c, w, h, m, rot=(0, 0, 0)):
    o = grid("plane", 2, 2, lambda u, v: ((u - .5) * w, (v - .5) * h, u * 0), m); o.location = c; o.rotation_euler = rot; return o
def text(s, c, size, m, rot=(pi / 2, 0, 0), font="alfa-slab-one", ext=.004, bev=.001, align="CENTER", space=1.0):
    f = next(iter(glob.glob(f"{HERE}/fonts/{font}.ttf"))); u = bpy.data.curves.new("x", "FONT"); u.body = s; u.font = bpy.data.fonts.load(f, check_existing=True); u.size = size; u.extrude = ext; u.bevel_depth = bev; u.align_x = align; u.align_y = "CENTER"; u.space_line = space; o = link(bpy.data.objects.new("x", u)); o.location = c; o.rotation_euler = rot; u.materials.append(m); return o
def lamp(kind, loc, e, col=(1, 1, 1), size=1.0, at=(0, 0, 0), spot=60, blend=.4, sizey=None):
    L = bpy.data.lights.new("l", kind); L.energy = e; L.color = col; o = link(bpy.data.objects.new("l", L)); o.location = loc; o.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if kind == "AREA": L.size = size; L.shape = "RECTANGLE" if sizey else "DISK"; L.size_y = sizey or size
    elif kind == "SUN": L.angle = size
    else: L.shadow_soft_size = size
    if kind == "SPOT": L.spot_size = radians(spot); L.spot_blend = blend
    return o
def world(col, s=1.0, hdri=None, rot=0.0):
    w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree; b = nt.nodes["Background"]; b.inputs[0].default_value = (*col, 1); b.inputs[1].default_value = s
    if hdri: f = _get(json.load(open(_get(f"https://api.polyhaven.com/files/{hdri}", f"{C}/{hdri}/files.json")))["hdri"]["2k"]["hdr"]["url"], f"{C}/{hdri}/2k.hdr"); e = nt.nodes.new("ShaderNodeTexEnvironment"); e.image = bpy.data.images.load(f); co = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, radians(rot)); nt.links.new(co.outputs["Generated"], mp.inputs[0]); nt.links.new(mp.outputs[0], e.inputs[0]); nt.links.new(e.outputs[0], b.inputs[0])
def cam(loc, at, lens=40, fstop=None, focus=None, roll=0.0):
    c = bpy.data.cameras.new("c"); c.lens = lens; o = link(bpy.data.objects.new("c", c)); o.location = loc; q = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y"); o.rotation_euler = (q.to_matrix() @ Matrix.Rotation(radians(roll), 3, "Z")).to_euler(); bpy.context.scene.camera = o
    if fstop: c.dof.use_dof = True; c.dof.aperture_fstop = fstop; c.dof.focus_distance = (Vector(focus or at) - Vector(loc)).length
    return o
def haze(dens=.02, col=(1, 1, 1), size=(12, 12, 6), at=(0, 0, 3), aniso=.4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at); o = bpy.context.object; o.scale = size; m = bpy.data.materials.new("haze"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); v = nt.nodes.new("ShaderNodeVolumePrincipled"); v.inputs["Density"].default_value = dens; v.inputs["Color"].default_value = (*col, 1); v.inputs["Anisotropy"].default_value = aniso; u = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(v.outputs[0], u.inputs["Volume"]); o.data.materials.append(m); return o
def splash(center, normal, r, n, seed=0, sm=(.004, .03), flat=.25, mat_=None):      # blobs and drops thrown over a surface point cloud: call with your own points for anything curved
    g = np.random.default_rng(seed); out = []
    for i in range(n): a = g.uniform(0, 6.28); d = r * g.random() ** .7; out.append(ball((center[0] + d * math.cos(a), center[1] + d * math.sin(a), center[2]), g.uniform(*sm) * (1.4 - d / r), mat_, (1, g.uniform(.7, 1.3), flat), seg=20))
    return out
def shoot(path, w=1280, h=960, samples=96, scale=1.0):
    r = bpy.context.scene.render; r.resolution_x = int(w * scale); r.resolution_y = int(h * scale); r.resolution_percentage = 100; bpy.context.scene.cycles.samples = samples; r.filepath = path; r.image_settings.file_format = "PNG"; r.threads_mode = "FIXED"; r.threads = int(os.environ.get("THREADS", 4)); bpy.ops.render.render(write_still=True); print("SHOT", path, flush=True)

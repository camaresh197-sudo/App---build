"""The textured head as the game will show it - skin, beard, brows, lashes, hair - rendered beside the views of the picture."""
import sys, os, math
import numpy as np
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trace as tr, head, face_hair, scalp_hair

FRONT, SIDE = (1085, 40, 1490, 660), (150, 40, 680, 660)


def image(path, data=False):
    i = bpy.data.images.load(path, check_existing=True)
    if data: i.colorspace_settings.name = "Non-Color"
    return i


def material(name, tex, cut=None, rough=.52, tint=1.0, orm=None, sss=0.0, spec=.3, vcol=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; p = N["Principled BSDF"]; x = N.new("ShaderNodeTexImage"); x.image = tex; out = x.outputs[0]
    if tint != 1.0 or vcol:
        mu = N.new("ShaderNodeVectorMath"); mu.operation = "MULTIPLY"; L.new(out, mu.inputs[0])
        if vcol: a = N.new("ShaderNodeVertexColor"); a.layer_name = "tone"; L.new(a.outputs[0], mu.inputs[1])
        else: mu.inputs[1].default_value = (tint, tint, tint)
        out = mu.outputs[0]
    L.new(out, p.inputs["Base Color"]); p.inputs["Roughness"].default_value = rough; p.inputs["Specular IOR Level"].default_value = spec
    if orm is not None: o = N.new("ShaderNodeTexImage"); o.image = orm; s = N.new("ShaderNodeSeparateColor"); L.new(o.outputs[0], s.inputs[0]); L.new(s.outputs[1], p.inputs["Roughness"])
    if sss: p.inputs["Subsurface Weight"].default_value = sss; p.inputs["Subsurface Radius"].default_value = (1, .35, .2); p.inputs["Subsurface Scale"].default_value = .004
    if cut is not None: k = N.new("ShaderNodeMath"); k.operation = "GREATER_THAN"; k.inputs[1].default_value = cut; L.new(x.outputs[1], k.inputs[0]); L.new(k.outputs[0], p.inputs["Alpha"])
    return m


def mesh(name, V, F, uv, mat, normals=None, tone=None):
    """uv: one pair per face corner"""
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(V).tolist(), [], [list(map(int, f)) for f in F]); me.uv_layers.new(name="uv").data.foreach_set("uv", np.asarray(uv, np.float32).ravel()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if tone is not None: at = me.color_attributes.new("tone", "FLOAT_COLOR", "POINT"); at.data.foreach_set("color", np.c_[tone, np.ones(len(tone))].astype(np.float32).ravel())
    if normals is not None: n = np.asarray(normals, float); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); me.normals_split_custom_set_from_vertices(n.tolist())
    me.materials.append(mat); return head.link(name, me)


IRIS_C = np.array([.348, .35, .33])      # his grey-green


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def iris_picture(n=512, reach=1.3):
    """the iris and pupil seen square on, RGBA; reach = half the width of the sheet in iris radii"""
    y, x = (np.mgrid[0:n, 0:n] + .5) / n * 2 * reach - reach; r = np.hypot(x, y); t = np.arctan2(y, x)
    f = .5 + .22 * np.sin(t * 23 + 2 * np.sin(t * 7)) * np.sin(t * 41) + .28 * np.sin(r * 9 + np.sin(t * 5))
    c = IRIS_C * (.76 + .44 * f)[..., None] * (1 - .55 * smooth(.68, 1.0, r))[..., None]; ring = np.exp(-((r - .47) / .13) ** 2)[..., None]; c = c * (1 - .2 * ring) + np.array([.34, .29, .19]) * .2 * ring
    pupil = np.clip((.39 - r) / .06, 0, 1)[..., None]; c = c * (1 - pupil) + .045 * pupil; a = np.clip((1.07 - r) / .15, 0, 1)
    return np.dstack([c, a]).astype(np.float32)


def eye_layers(q, sx, ball):
    """per point of one eyeball: the white's colour, the lid's shadow, where the clear front is, the window glint"""
    ir = tr.IRIS[2] * .98 * tr.PX; r = np.hypot(q[:, 0], q[:, 1])
    d = np.abs(sx * ball[0] + q[:, 0]) / tr.PX; y = (tr.EYE_Z - ball[2] - q[:, 1]) / tr.PX + tr.EYE_PX
    white = tr.eye_white(d, y); shade = white[:, 0] / np.maximum(tr.eye_white(d, y + 99)[:, 0], 1e-9)
    cap = (1 - smooth(1.12 * ir, 1.32 * ir, r)) * (q[:, 2] > 0)
    glint = np.exp(-(((q[:, 0] + .10 * ir) / (.20 * ir)) ** 4 + ((q[:, 1] - .36 * ir) / (.12 * ir)) ** 4)) * (q[:, 2] > 0)
    return white, shade, cap, glint


def eye_material(sx, ball, iris):
    """the iris lies flat behind a clear front, so it is seen into (and from the side), not painted on the ball"""
    m = bpy.data.materials.new("eye"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; p = N["Principled BSDF"]
    p.inputs["Roughness"].default_value = .14; p.inputs["Specular IOR Level"].default_value = .07      # a shinier ball greys its own pupil

    def vec(op, a, b=None, k=None):
        n = N.new("ShaderNodeVectorMath"); n.operation = op
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, tuple): n.inputs[i].default_value = v
            else: L.new(v, n.inputs[i])
        if k is not None:
            if isinstance(k, float): n.inputs[3].default_value = k
            else: L.new(k, n.inputs[3])
        return n.outputs[0]

    def num(op, a, b=None):
        n = N.new("ShaderNodeMath"); n.operation = op
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, float): n.inputs[i].default_value = v
            else: L.new(v, n.inputs[i])
        return n.outputs[0]

    def part(v, i):
        n = N.new("ShaderNodeSeparateXYZ"); L.new(v, n.inputs[0]); return n.outputs[i]

    def blend(a, b, w):
        n = N.new("ShaderNodeMix"); n.data_type = "RGBA"; L.new(w, n.inputs[0]); L.new(a, n.inputs[6]); L.new(b, n.inputs[7]) if not isinstance(b, tuple) else setattr(n.inputs[7], "default_value", b); return n.outputs[2]

    def attr(name):
        n = N.new("ShaderNodeVertexColor"); n.layer_name = name; return n.outputs[0]

    g = N.new("ShaderNodeNewGeometry"); ray = vec("REFRACT", vec("SCALE", g.outputs["Incoming"], k=-1.0), g.outputs["Normal"], k=1 / 1.376)
    plane = float(ball[1] - ball[3] + .0028); t = num("DIVIDE", num("SUBTRACT", plane, part(g.outputs["Position"], 1)), part(ray, 1))
    hit = vec("ADD", g.outputs["Position"], vec("SCALE", ray, k=t))
    size = 2 * 1.3 * tr.IRIS[2] * .98 * tr.PX * .90      # the clear front magnifies what lies behind it
    u = num("ADD", num("DIVIDE", num("SUBTRACT", part(hit, 0), float(sx * ball[0])), size), .5); v = num("ADD", num("DIVIDE", num("SUBTRACT", part(hit, 2), float(ball[2])), size), .5)
    uv = N.new("ShaderNodeCombineXYZ"); L.new(u, uv.inputs[0]); L.new(v, uv.inputs[1]); tx = N.new("ShaderNodeTexImage"); tx.image = iris; tx.extension = "CLIP"; L.new(uv.outputs[0], tx.inputs[0])
    info = attr("a"); w = num("MULTIPLY", num("MULTIPLY", tx.outputs["Alpha"], part(info, 1)), num("GREATER_THAN", t, 0.0))
    shaded = vec("SCALE", tx.outputs["Color"], k=num("POWER", part(info, 0), 2.2))
    col = blend(attr("c"), shaded, w); col = blend(col, (.5, .5, .5, 1.0), part(info, 2)); L.new(col, p.inputs["Base Color"])
    return m


def eyes(ball):
    img = bpy.data.images.new("iris", 512, 512, alpha=True); img.pixels.foreach_set(iris_picture().ravel()); img.pack()
    for sx in (1, -1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=192, radius=ball[3], location=(sx * ball[0], ball[1], ball[2]), rotation=(math.pi / 2, 0, 0)); e = bpy.context.object; bpy.ops.object.shade_smooth(); q = np.empty(len(e.data.vertices) * 3); e.data.vertices.foreach_get("co", q); q = q.reshape(-1, 3)
        r = np.hypot(q[:, 0], q[:, 1]) / (tr.IRIS[2] * 1.1 * tr.PX); bulge = np.where(q[:, 2] > 0, .0012 * np.clip(1 - r * r, 0, 1), 0); e.data.vertices.foreach_set("co", (q + np.outer(bulge, [0, 0, 1])).astype(np.float32).ravel()); e.data.update()      # the clear dome over the iris
        white, shade, cap, glint = eye_layers(q, sx, ball)
        for name, val in (("c", white ** 2.2), ("a", np.stack([shade, cap, .9 * glint], 1))):
            at = e.data.color_attributes.new(name, "FLOAT_COLOR", "POINT"); at.data.foreach_set("color", np.c_[val, np.ones(len(q))].astype(np.float32).ravel())
        e.data.materials.append(eye_material(sx, ball, img))


def render(bare, tex, out, view):
    d = np.load(bare); head.clear(); g = np.load(os.path.join(os.path.dirname(tex.rstrip("/")), "geo.npz")); f = np.load(os.path.join(tex, "fields.npz")); V, VN, T, TUV = g["V"], g["VN"], g["T"], g["TUV"]; P = lambda n: os.path.join(tex, n + ".png")
    mesh("head", V, T, TUV, material("skin", image(P("head_albedo")), orm=image(P("head_orm"), True), sss=float(os.environ.get("SKIN_SSS", .2)), spec=.35), normals=VN); eyes(d["ball"])
    face_hair.build(mesh, material, image, P, V, VN, T, TUV, f, d)
    scalp_hair.build(mesh, material, image, P, V, VN, T, f, np.load(os.path.join(tex, "tones.npy")))
    def light(loc, size, w): loc = (-(loc[1] + .06), loc[0] - .06, loc[2]) if view == "side" else loc; l = bpy.data.lights.new("l", "AREA"); l.shape = "DISK"; l.size = size; l.energy = w; x = bpy.data.objects.new("l", l); x.location = loc; x.rotation_euler = (Vector((0, -.06, 1.62)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); bpy.context.collection.objects.link(x)
    light((-.5, -1.8, 2.3), 1.6, 26); light((1.3, -1.5, 1.7), 1.6, 15); light((-1.6, -1.0, 1.6), 1.6, 13); light((0, -1.6, 1.0), 1.4, 8); light((.6, 1.4, 2.4), 1.0, 14); light((2.0, -.3, 1.8), 1.2, 7)
    s = bpy.context.scene; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.22, .22, .22, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .9
    box = FRONT if view != "side" else SIDE; cx, cz = ((box[0] + box[2]) / 2 - tr.CX) * tr.PX, tr.fz((box[1] + box[3]) / 2 - (tr.DY if view == "side" else 0)); cy = tr.py((SIDE[0] + SIDE[2]) / 2); cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; cam.ortho_scale = max(box[3] - box[1], 0) * tr.PX; x = bpy.data.objects.new("c", cam); bpy.context.collection.objects.link(x); s.camera = x; rx, ry = int(1100 * (box[2] - box[0]) / (box[3] - box[1])), 1100
    if view == "front": x.location = (cx, -2, cz); x.rotation_euler = (math.pi / 2, 0, 0)
    elif view == "side": x.location = (2, cy, cz); x.rotation_euler = (math.pi / 2, 0, math.pi / 2)
    else: a = math.radians(38); x.location = (2 * math.sin(a), -.045 - 2 * math.cos(a), cz); x.rotation_euler = (math.pi / 2, 0, a); cam.ortho_scale *= 1.04; rx = int(rx * 1.2)
    s.render.engine = "CYCLES"; s.cycles.samples = 32; s.cycles.use_denoising = True; s.cycles.transparent_max_bounces = 96; s.render.resolution_x, s.render.resolution_y = rx, ry; s.view_settings.view_transform = "Standard"; s.render.filepath = out; bpy.ops.render.render(write_still=True)


def join(photo, out, *a):
    from PIL import Image
    im = Image.open(photo).convert("RGB"); r = [Image.open(p).convert("RGB") for p in a]; h = r[0].size[1]; pics = [im.crop(FRONT).resize(r[0].size, Image.LANCZOS), r[0]] + ([im.crop(SIDE).resize(r[1].size, Image.LANCZOS), r[1]] if len(r) > 1 else []) + r[2:]; s = Image.new("RGB", (sum(p.size[0] + 8 for p in pics) - 8, h)); x = 0
    for p in pics: s.paste(p, (x, 0)); x += p.size[0] + 8
    s.save(out)

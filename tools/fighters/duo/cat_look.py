"""Pictures of the cat's head in the frames of her sheet.  blender -b --factory-startup -P cat_look.py -- SKULL.npz OUT.png front|side|three [clay]"""
import bpy, sys, os, math
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cat_trace as ct
A_ = sys.argv[sys.argv.index("--") + 1:]


def clear():
    for c in (bpy.data.objects, bpy.data.meshes, bpy.data.lights, bpy.data.cameras):
        for o in list(c): c.remove(o)


def mesh(name, V, F, mat, smooth=True, colour=None, uv=None):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(V, float).tolist(), [], [list(map(int, f)) for f in F]); me.update(); o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); me.materials.append(mat)
    if smooth: me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    return o


def plain(name, col, rough=.55, spec=.3):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (*col, 1); p.inputs["Roughness"].default_value = rough; p.inputs["Specular IOR Level"].default_value = spec; return m


def grid_faces(n, m, off=0, flip=False):
    q = np.arange(n * m).reshape(n, m) + off; f = np.stack([q[:-1, :-1], q[:-1, 1:], q[1:, 1:], q[1:, :-1]], -1).reshape(-1, 4); return f[:, ::-1] if flip else f


def ears(d, mat_in, mat_back):
    for sx in (1, -1):
        for g, mat, fl in ((d["ear_in"], mat_in, sx > 0), (d["ear_back"], mat_back, sx < 0)): n, m = g.shape[:2]; mesh("ear", g.reshape(-1, 3) * [sx, 1, 1], grid_faces(n, m, flip=fl), mat)


def stage(view, out, draft=False):
    s = bpy.context.scene; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.24, .24, .24, 1); bg.inputs[1].default_value = .9
    turn = math.radians({"three": 40, "bthree": 38, "bback34": 145}.get(view, 0)); body = view[0] == "b"; c = Vector((0, .06, .20)) if body else Vector((0, -.15, .335)); big = 2.1 if body else 1

    def light(loc, size, power):
        l = bpy.data.lights.new("l", "AREA"); l.shape = "DISK"; l.size = size; l.energy = power; o = bpy.data.objects.new("l", l); o.location = loc; o.rotation_euler = (c - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); bpy.context.collection.objects.link(o)
    v = {"front": Vector((0, -1, 0)), "side": Vector((1, 0, 0)), "back": Vector((0, 1, 0)), "right": Vector((-1, 0, 0))}.get(view[1:] if body else view, Vector((math.sin(turn), -math.cos(turn), 0))); r = Vector((-v.y, v.x, 0))      # lamps go with the camera: each picture on the sheet is lit from its own front
    for a, b, h, size, p in ((-.25, .9, .75, .42, 7.0), (.8, .7, .25, .6, 2.2), (-.9, .5, .1, .6, 1.8), (0, -.8, .8, .4, 2.0)): light(c + (r * a + v * b + Vector((0, 0, h))) * big, size * big, p * big ** 2)
    for l_ in [q for q in bpy.data.objects if q.type == "LIGHT"][1:]: l_.visible_glossy = False      # one clear glint in the eyes
    cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; o = bpy.data.objects.new("c", cam); bpy.context.collection.objects.link(o); s.camera = o; o.rotation_euler = (math.pi / 2, 0, math.atan2(v.x, -v.y))
    if body:
        b = {"bside": ct.BSIDE, "bfront": ct.BFRONT, "bback": ct.BBACK, "bright": (0, 0, 420, 320)}.get(view, (0, 0, 330, 300)); row = float(ct.sz((b[1] + b[3]) / 2)) if view in ("bside", "bfront", "bback") else .243 if view == "bright" else .193; high = (b[3] - b[1]) * ct.SPX; mx = (b[0] + b[2]) / 2
        mid = {"bside": Vector((0, float(ct.sy(mx)), row)), "bfront": Vector(((mx - ct.BFX) * ct.SPX, 0, row)), "bback": Vector(((ct.BBX - mx) * ct.SPX, 0, row))}.get(view, Vector((0, .09, row)))
    elif view == "side": b = ct.SIDE; mid = Vector((0, float(ct.sy((b[0] + b[2]) / 2)), float(ct.sz((b[1] + b[3]) / 2)))); high = (b[3] - b[1]) * ct.SPX
    else: b = ct.FRONT; mid = Vector((0, 0 if view == "front" else -.14, float(ct.fz((b[1] + b[3]) / 2)))); high = (b[3] - b[1]) * ct.PX
    asp = (b[2] - b[0]) / (b[3] - b[1]); o.location = mid + v * 2; cam.ortho_scale = high * max(asp, 1); s.render.resolution_x, s.render.resolution_y = round(1080 * asp), 1080
    s.render.engine = "CYCLES"; s.cycles.use_denoising = True; crop = next((x[5:].split(',') for x in sys.argv if x.startswith('crop=')), None); s.render.use_border = s.render.use_crop_to_border = bool(crop); (s.render.border_min_x, s.render.border_max_x, s.render.border_min_y, s.render.border_max_y) = map(float, crop or (0, 1, 0, 1)); s.cycles.transparent_max_bounces = 64; s.cycles.samples = 12 if draft else 20; s.render.resolution_percentage = 55 if draft else 100; s.view_settings.view_transform = "Standard"; s.render.filepath = out; bpy.ops.render.render(write_still=True)


def attr(me, name, C):
    a = me.color_attributes.new(name, "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[C, np.ones(len(C))].astype(np.float32).ravel())


def painted(name, rough=.6, spec=.25, tex=None):
    """colour from the points; tex = strand picture: brightness times the colour, and its alpha"""
    m = plain(name, (0, 0, 0), rough, spec); nt = m.node_tree; p = nt.nodes["Principled BSDF"]; c = nt.nodes.new("ShaderNodeVertexColor"); c.layer_name = "col"; out = c.outputs[0]
    if tex:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(tex); t.image.colorspace_settings.name = "Non-Color"; k = nt.nodes.new("ShaderNodeMix"); k.data_type = "RGBA"; k.blend_type = "MULTIPLY"; k.inputs[0].default_value = 1; nt.links.new(out, k.inputs[6]); g = nt.nodes.new("ShaderNodeMath"); g.operation = "MULTIPLY"; g.inputs[1].default_value = 1.35; nt.links.new(t.outputs[0], g.inputs[0]); nt.links.new(g.outputs[0], k.inputs[7]); out = k.outputs[2]; nt.links.new(t.outputs[1], p.inputs["Alpha"])
    nt.links.new(out, p.inputs["Base Color"]); return m


def eyes(d, tex):
    m = plain("eye", (1, 1, 1), .08, .5); nt = m.node_tree; p = nt.nodes["Principled BSDF"]; t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(tex); t.extension = "EXTEND"; nt.links.new(t.outputs[0], p.inputs["Base Color"]); R = float(d["eye_r"]); e = d["eye"]; n, k = 40, 64; th = np.linspace(.001, math.pi * .62, n); a = np.linspace(0, 2 * math.pi, k, endpoint=False)
    L = np.stack([np.sin(th)[:, None] * np.cos(a), -np.cos(th)[:, None] * np.ones(k), np.sin(th)[:, None] * np.sin(a)], -1).reshape(-1, 3); g = (ct.fx(ct.PUPIL[0]) - e[0]) / R, (ct.fz(ct.PUPIL[1]) - e[2]) / R; f = unit3([g[0], -math.sqrt(1 - g[0] ** 2 - g[1] ** 2), g[1]]); r = unit3(np.cross(f, [0, 0, 1])); r = r if r[0] > 0 else -r; u = np.cross(r, f); u = u if u[2] > 0 else -u; q = np.arange(n * k).reshape(n, k); F = np.stack([q[:-1], np.roll(q, -1, 1)[:-1], np.roll(q, -1, 1)[1:], q[1:]], -1).reshape(-1, 4)
    for sx in (1, -1):
        P = (L[:, :1] * r + -L[:, 1:2] * f + L[:, 2:] * u) * R; o = mesh("eye", (P + e) * [sx, 1, 1], F if sx > 0 else F[:, ::-1], m); uv = o.data.uv_layers.new(name="uv"); vi = np.zeros(len(o.data.loops), int); o.data.loops.foreach_get("vertex_index", vi); uv.data.foreach_set("uv", (np.stack([L[:, 0], L[:, 2]], 1) * .5 + .5)[vi].astype(np.float32).ravel())


unit3 = lambda v: np.asarray(v, float) / np.linalg.norm(v)


def coat(c, mat):
    """the strips of fur; the face's short ones throw no shadow on each other (they would look like scales)"""
    k = c["short"].astype(bool)
    for name, F, sh in (("fur_short", c["F"][k], False), ("fur_long", c["F"][~k], True)):
        u, q = np.unique(F, return_inverse=True); o = mesh(name, c["V"][u], q.reshape(F.shape), mat); o["pick"] = u.astype(np.int32).tolist(); o.visible_shadow = sh; me = o.data; attr(me, "col", c["C"][u]); uv = me.uv_layers.new(name="uv"); vi = np.zeros(len(me.loops), int); me.loops.foreach_get("vertex_index", vi); uv.data.foreach_set("uv", c["U"][u][vi].astype(np.float32).ravel()); me.normals_split_custom_set_from_vertices(c["N"][u].tolist())


def dressed(d, D):
    c = np.load(D + "/coat.npz"); skin = painted("skin", .60, .25); inner = painted("inner", .8, 0); o = mesh("head", d["V"], d["F"], skin); attr(o.data, "col", c["skin"])
    if "BV" in d: o = mesh("body", d["BV"], d["BF"], skin); attr(o.data, "col", c["bskin"])
    for sx in (1, -1):
        for g, k, fl in ((d["ear_in"], c["ear_in"], sx > 0), (d["ear_back"], c["ear_back"], sx < 0)): n, m = g.shape[:2]; o = mesh("ear_" + "rxl"[sx + 1], g.reshape(-1, 3) * [sx, 1, 1], grid_faces(n, m, flip=fl), inner); attr(o.data, "col", k.reshape(-1, 3))
    coat(c, painted("fur", .85, 0, D + "/fur.png"))
    w = plain("whisker", (.36, .33, .31), .4, .4)
    for q in c["whisk"]:
        cu = bpy.data.curves.new("w", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 1; cu.bevel_resolution = 1; sp = cu.splines.new("POLY"); sp.points.add(len(q) - 1)
        for p, x in zip(sp.points, q): p.co = (*x[:3], 1); p.radius = x[3]
        o = bpy.data.objects.new("w", cu); bpy.context.collection.objects.link(o); cu.materials.append(w)
    eyes(d, D + "/iris.png"); e = d["eye"]; R = float(d["eye_r"]); lash = plain("lidline", (.006, .004, .004), .35, .4); q = c["lid"]      # the dark wet edge of the lids
    a = np.stack([ct.fx(q[:, 0]) - e[0], 0 * q[:, 0], ct.fz(q[:, 1]) - e[2]], 1); a[:, [0, 2]] *= 1.025; r2 = (a ** 2).sum(1); a[:, 1] = -np.sqrt(np.maximum((R + .0004) ** 2 - r2, 0)); wide = np.interp(np.arange(len(q)), [0, 6, 20, 36, 41, 60, 77], [.0007, .0010, .0012, .0010, .0007, .0007, .0006])
    for sx in (1, -1):
        cu = bpy.data.curves.new("lid", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 1; cu.bevel_resolution = 3; sp = cu.splines.new("POLY"); sp.points.add(len(a) - 1); sp.use_cyclic_u = True
        for p, x, k in zip(sp.points, (a + e) * [sx, 1, 1], wide): p.co = (*x, 1); p.radius = k
        o = bpy.data.objects.new("lid", cu); bpy.context.collection.objects.link(o); cu.materials.append(lash)


POSE = dict(turn=[("cat_neck_1", "z", 16), ("cat_neck_2", "z", 18), ("cat_head", "z", 26), ("cat_head", "x", 8)],
            step=[("cat_neck_1", "z", 10), ("cat_neck_2", "z", 12), ("cat_head", "z", 18), ("cat_head", "x", 6), ("cat_upperarm_l", "x", -20), ("cat_forearm_l", "x", -10), ("cat_paw_l", "x", 24), ("cat_upperarm_r", "x", 16), ("cat_forearm_r", "x", 5), ("cat_paw_r", "x", -14), ("cat_thigh_l", "x", 16), ("cat_shin_l", "x", 5), ("cat_foot_l", "x", -12), ("cat_thigh_r", "x", -18), ("cat_shin_r", "x", 6), ("cat_foot_r", "x", 10)] + [("cat_tail_%d" % i, "x", a) for i, a in zip(range(1, 9), (22, 26, 26, 22, 14, 2, -12, -18))],
            down=[("cat_neck_1", "x", 26), ("cat_neck_2", "x", 20), ("cat_head", "x", 16)], up=[("cat_neck_1", "x", -16), ("cat_neck_2", "x", -16), ("cat_head", "x", -14)])


def pose(D, name):
    """her real bones and weights in a test pose"""
    if not name: return
    r = np.load(D + "/rig.npz"); bn = [str(b) for b in r["bn"]]; ar = bpy.data.armatures.new("cat"); arm = bpy.data.objects.new("cat", ar); bpy.context.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    for n, p, h, t in zip(bn, r["bp"], r["bh"], r["bt"]):
        b = ar.edit_bones.new(n); b.head, b.tail = h, t
        if str(p) in bn: b.parent = ar.edit_bones[str(p)]
    bpy.ops.object.mode_set(mode="OBJECT"); head = ar.bones["cat_head"]
    for o in [o for o in bpy.data.objects if o.type in ("MESH", "CURVE")]:
        k = {"head": "V", "body": "BV", "fur_short": "coat", "fur_long": "coat", "ear_l": "ear_l", "ear_r": "ear_r"}.get(o.name.split(".")[0])
        if k is None: o.parent = arm; o.parent_type = "BONE"; o.parent_bone = "cat_head"; o.matrix_parent_inverse = (head.matrix_local @ __import__("mathutils").Matrix.Translation((0, head.length, 0))).inverted(); continue
        I, W = r["i_" + k], r["w_" + k]; I, W = (I[np.array(o["pick"])], W[np.array(o["pick"])]) if "pick" in o else (I, W); G = [o.vertex_groups.new(name=n) for n in bn]; Q = np.round(W * 64) / 64
        for b in range(len(bn)):
            v, c = np.nonzero((I == b) & (Q > 0))
            for w in np.unique(Q[v, c]): G[b].add(v[Q[v, c] == w].tolist(), float(w), "REPLACE")
        o.modifiers.new("arm", "ARMATURE").object = arm
    return arm


def take(arm, name):
    """one pose on her bones: a name from POSE, or walk:T / run:T from cat_gait.py"""
    from mathutils import Quaternion
    import cat_gait
    for pb in arm.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    for n, ax, a in (cat_gait.pose(name) if ":" in name else POSE[name]):
        pb = arm.pose.bones[n]; b = arm.data.bones[n]
        if ax == "loc": pb.location = b.matrix_local.to_3x3().inverted() @ Vector(a); continue
        q = b.matrix_local.to_quaternion(); w = Quaternion({"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[ax], math.radians(a)); pb.rotation_quaternion = (q.inverted() @ w @ q) @ pb.rotation_quaternion
    bpy.context.view_layer.update()


if __name__ == "__main__":
    clear(); d = np.load(A_[0])
    if "clay" not in A_: dressed(d, os.path.dirname(A_[0])); names = next((a[5:] for a in A_ if a.startswith("pose=")), "").split(","); arm = pose(os.path.dirname(A_[0]), names[0]); arm and take(arm, names[0]); stage(A_[2], A_[1], "draft" in A_)
    for k, n in enumerate(names[1:] if "clay" not in A_ else []): take(arm, n); bpy.context.scene.render.filepath = A_[1].replace(".png", "_%d.png" % (k + 1)); bpy.ops.render.render(write_still=True)      # further poses in the same run
    if "clay" not in A_: sys.exit()
    clay = plain("clay", (.42, .42, .42)); mesh("head", d["V"], d["F"], clay); ears(d, clay, clay)
    if "BV" in d: mesh("body", d["BV"], d["BF"], clay)
    for sx in (1, -1): bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=48, radius=float(d["eye_r"]), location=(float(d["eye"][0]) * sx, float(d["eye"][1]), float(d["eye"][2]))); bpy.ops.object.shade_smooth(); bpy.context.object.data.materials.append(plain("ball", (.6, .45, .1), .2))
    stage(A_[2], A_[1], True)

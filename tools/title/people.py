"""Real people for the title paintings: MakeHuman bodies (MPFB add-on), photographed skins, CC0 clothes and hair, posed and with a face on.
Needs: BLENDER_USER_EXTENSIONS=<dir> with user_default/mpfb -> mpfb2/src/mpfb, and the CC0 asset packs unpacked under $MH_PACKS (README.md says which and where from).
p = human("chuck", sex=1, age=.6, ...); p.arm("L", (x, y, z), pole) ; p.look((x, y, z)) ; p.curl("L", .8)"""
import bpy, glob, os, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion
P = os.environ.get("MH_PACKS", "/tmp/pw/mh/packs"); _on = False
def _mp():
    global _on
    if not _on: bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb"); _on = True
    from bl_ext.user_default.mpfb.services.humanservice import HumanService as H; from bl_ext.user_default.mpfb.services.targetservice import TargetService as T; return H, T
def find(name, ext="mhclo"):
    f = [x for x in glob.glob(f"{P}/*/*/{name}/*.{ext}")]; assert f, ("no asset", name); return f[0]
def inp(mat, name): return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs[name]
def recolour(o, col=None, rough=None, sat=None, val=1.0, sheen=0.0, tint=.0):
    """col = paint the cloth (keeping its folds and weave from the texture's light and dark); sat/val = grade it."""
    for m in o.data.materials:
        nt = m.node_tree; b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if b is None: continue
        i = b.inputs["Base Color"]
        if rough is not None:
            for l in list(b.inputs["Roughness"].links): nt.links.remove(l)
            b.inputs["Roughness"].default_value = rough
        if sheen: b.inputs["Sheen Weight"].default_value = sheen; b.inputs["Sheen Roughness"].default_value = .4
        src = i.links[0].from_socket if i.links else None
        if src is None: i.default_value = (*(col or i.default_value[:3]), 1); continue
        h = nt.nodes.new("ShaderNodeHueSaturation"); h.inputs["Saturation"].default_value = 0.0 if col else (1.0 if sat is None else sat); h.inputs["Value"].default_value = val; nt.links.new(src, h.inputs["Color"]); out = h.outputs[0]
        if col: x = nt.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = "MULTIPLY"; x.inputs[0].default_value = 1.0; nt.links.new(out, x.inputs[6]); x.inputs[7].default_value = (*col, 1); out = x.outputs[2]
        nt.links.new(out, i)
class Person:
    def __init__(s, body, rig): s.b = body; s.r = rig; s.c = {}; s.s = 1.0
    def bone(s, n): return s.r.pose.bones[n]
    def upd(s): bpy.context.view_layer.update()
    def head(s, n): return s.r.matrix_world @ s.bone(n).head
    def tail(s, n): return s.r.matrix_world @ s.bone(n).tail
    def spin(s, n, axis, deg):
        """turn bone n about a WORLD axis through its own head"""
        s.upd(); pb = s.bone(n); M = s.r.matrix_world; ax = (M.to_3x3().inverted() @ Vector(axis)).normalized(); h = pb.head.copy(); pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, ax) @ Matrix.Translation(-h) @ pb.matrix; s.upd(); return s
    def aim(s, n, d, end=None):
        """swing bone n (as far as the tail of bone end) to point along the world direction d"""
        s.upd(); pb = s.bone(n); a = (s.r.pose.bones[end or n].tail - pb.head).normalized(); b = (s.r.matrix_world.to_3x3().inverted() @ Vector(d)).normalized(); q = a.rotation_difference(b); h = pb.head.copy(); pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ pb.matrix; s.upd(); return s
    def _two(s, a, a2, b, b2, tgt, pole):
        s.upd(); A = s.head(a); B = s.head(b); C = s.tail(b2); T = Vector(tgt); l1 = (B - A).length; l2 = (C - B).length; d = T - A; L = min(d.length, (l1 + l2) * .998); d.normalize(); x = (l1 * l1 - l2 * l2 + L * L) / (2 * L); h = math.sqrt(max(0, l1 * l1 - x * x))
        p = Vector(pole) - A; p = (p - d * p.dot(d)).normalized(); s.aim(a, d * x + p * h, a2); s.aim(b, (A + d * L) - s.head(b), b2); return s
    def arm(s, k, tgt, pole=None, hand=None, roll=0.0, shrug=0.0):
        """wrist of side k ('L'/'R', his own) to a world point; pole = where the elbow goes; hand = direction the fingers point; roll = palm turned about it"""
        if shrug: s.spin("clavicle." + k, s.fwd(), (-shrug if k == "L" else shrug))
        pole = pole or tuple(s.head("upperarm01." + k) + Vector((0, 0, -1)) + s.fwd() * -.6 + s.left() * (.5 if k == "L" else -.5)); s._two("upperarm01." + k, "upperarm02." + k, "lowerarm01." + k, "lowerarm02." + k, tgt, pole)
        if hand: s.aim("wrist." + k, hand, "finger3-1." + k)
        if roll:
            ax = (s.tail("finger3-1." + k) - s.head("wrist." + k)); s.spin("lowerarm02." + k, s.tail("lowerarm02." + k) - s.head("lowerarm02." + k), roll * .5); s.spin("wrist." + k, ax, roll * .5)
        return s
    def leg(s, k, tgt, pole=None, foot=None):
        pole = pole or tuple(s.head("upperleg01." + k) + s.fwd() * 2); s._two("upperleg01." + k, "upperleg02." + k, "lowerleg01." + k, "lowerleg02." + k, tgt, pole)
        if foot: s.aim("foot." + k, foot)
        return s
    def fwd(s): return -(s.r.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
    def left(s): return (s.r.matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()
    def curl(s, k, amt=.6, thumb=None, fingers=(2, 3, 4, 5), spread=0.0):
        """close the hand: 0 flat .. 1 fist. The palm normal comes from the hand itself, so it works in any pose"""
        for f in fingers:
            for j, w in ((1, 70), (2, 95), (3, 60)):
                s.upd(); u = (s.head("finger2-1." + k) - s.head("finger5-1." + k)).normalized(); s.spin(f"finger{f}-{j}.{k}", u, (w if k == "R" else -w) * amt)
            if spread: s.upd(); n = s.palm(k); s.spin(f"finger{f}-1.{k}", n, spread * (3.5 - f) * (1 if k == "L" else -1))
        t = amt * .8 if thumb is None else thumb
        for j, w in ((1, 18), (2, 38), (3, 45)): s.upd(); u = s.palm(k); s.spin(f"finger1-{j}.{k}", u, (w if k == "L" else -w) * t)
        return s
    def palm(s, k):      # out of the palm
        s.upd(); a = s.head("finger3-1." + k) - s.head("wrist." + k); u = s.head("finger2-1." + k) - s.head("finger5-1." + k); n = a.cross(u).normalized(); return n if k == "R" else -n
    def grip(s, k): s.upd(); return (s.head("finger3-1." + k) + s.head("wrist." + k)) / 2 + s.palm(k) * .03
    def look(s, tgt, head=.75, roll=0.0):
        s.upd(); d = (Vector(tgt) - s.tail("neck03")).normalized(); f = s.fwd(); q = f.rotation_difference(d); ax, an = q.to_axis_angle()
        for n, w in (("neck01", .25), ("neck03", .25), ("head", .5)): s.spin(n, ax, math.degrees(an) * w * head)
        if roll: s.spin("neck03", d, roll * .4); s.spin("head", d, roll * .6)
        return s
    def lean(s, x=0.0, y=0.0, z=0.0):      # degrees: x forward, y to his left, z twist to his left, spread over the spine
        for n, w in (("spine05", .2), ("spine04", .2), ("spine03", .2), ("spine02", .2), ("spine01", .2)):
            if x: s.spin(n, s.left(), x * w)
            if y: s.spin(n, s.fwd(), y * w)
            if z: s.spin(n, (0, 0, 1), z * w)
        return s
    def place(s, loc=(0, 0, 0), yaw=0.0, tilt=None):
        """yaw 0 = faces -Y (the camera). tilt = (axis, degrees) about the hips"""
        s.r.location = loc; s.r.rotation_mode = "QUATERNION"; q = Quaternion((0, 0, 1), math.radians(yaw))
        if tilt: q = Quaternion(tilt[0], math.radians(tilt[1])) @ q
        s.r.rotation_quaternion = q; s.upd(); return s
    def hips(s, dz, dy=0.0): pb = s.bone("root"); s.upd(); M = pb.matrix.copy(); M.translation += s.r.matrix_world.to_3x3().inverted() @ (Vector((0, 0, dz)) + s.fwd() * dy); pb.matrix = M; s.upd(); return s
    def bake(s):
        """evaluated copies without the rig: what the hair, the stains and the props are measured on"""
        dg = bpy.context.evaluated_depsgraph_get(); return {k: o.evaluated_get(dg) for k, o in dict(s.c, body=s.b).items()}
def human(name, sex=1.0, age=.6, muscle=.5, weight=.5, height=.5, prop=.5, race=(1, 0, 0), cup=.5, skin="middleage_caucasian_male", clothes=(), hair=None, brows="eyebrow001", lashes="eyelashes01", teeth="teeth_base", tongue=True, face=None, targets=None, eye=None, rig="default", subdiv=1, gloss=.42):
    H, T = _mp(); m = T.get_default_macro_info_dict(); m.update(gender=sex, age=age, muscle=muscle, weight=weight, height=height, proportions=prop, cupsize=cup); m["race"] = dict(caucasian=race[0], african=race[1], asian=race[2]); b = H.create_human(macro_detail_dict=m); b.name = name
    D = os.path.dirname(os.path.abspath(__import__(T.__module__, fromlist=["x"]).__file__)) + "/../data/targets"
    for k, v in (targets or {}).items():      # "nose/nose-hump-incr": .5
        for q in ([k] if not k.startswith("lr:") else [f"{k[3:].split('/')[0]}/{x}-{k[3:].split('/')[1]}" for x in "lr"]): f = f"{D}/{q}.target.gz"; f = f if os.path.exists(f) else f"{D}/{q}.target"; assert os.path.exists(f), ("no target", q); T.load_target(b, f, weight=v, name=q.replace("/", "_"))
    for k, v in (face or {}).items():
        for q in ([k + "Left", k + "Right"] if not os.path.exists(f"{P}/faceunits01/targets/faceunits/{k}.target") else [k]): T.load_target(b, f"{P}/faceunits01/targets/faceunits/{q}.target", weight=v, name=q)
    H.set_character_skin(find(skin, "mhmat"), b, skin_type="ENHANCED_SSS"); r = H.add_builtin_rig(b, rig); p = Person(b, r); r.name = name + "_rig"
    def add(a, ty, key=None):
        f = a if os.path.exists(a) else find(a); o = H.add_mhclo_asset(f, b, asset_type=ty, subdiv_levels=subdiv); p.c[key or a] = o; return o
    add("high-poly", "Eyes", "eyes"); add(brows, "Eyebrows", "brows") if brows else None; add(lashes, "Eyelashes", "lashes") if lashes else None; add(teeth, "Teeth", "teeth") if teeth else None; add("tongue01", "Tongue", "tongue") if tongue else None
    for c in clothes: add(c, "Clothes")
    if hair: add(hair, "Hair", "hair")
    b.modifiers.new("sub", "SUBSURF").render_levels = 1; b.modifiers["sub"].levels = 0
    for o in [b] + list(p.c.values()):
        for f in o.data.polygons: f.use_smooth = True
    return p
# ---- hair that is hair: strands grown from the skin (or any mesh), as Cycles curves
def hair_mat(name, melanin=.5, red=.3, rough=.32, tint=(1, 1, 1), rand=.15):
    m = bpy.data.materials.new(name); m.use_fake_user = True; m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); o = nt.nodes.new("ShaderNodeOutputMaterial"); h = nt.nodes.new("ShaderNodeBsdfHairPrincipled"); h.parametrization = "MELANIN"
    h.inputs["Melanin"].default_value = melanin; h.inputs["Melanin Redness"].default_value = red; h.inputs["Tint"].default_value = (*tint, 1); h.inputs["Roughness"].default_value = rough; h.inputs["Random Color"].default_value = rand; h.inputs["Random Roughness"].default_value = .2; nt.links.new(h.outputs[0], o.inputs[0]); return m
def strands(name, pts, rad, mat):
    """pts (n strands, k points, 3) in world space, rad = root radius in metres"""
    n, k, _ = pts.shape; c = bpy.data.hair_curves.new(name); c.add_curves([k] * n); c.position_data.foreach_set("vector", pts.astype(np.float32).ravel()); a = c.attributes.get("radius") or c.attributes.new("radius", "FLOAT", "POINT")
    r = np.broadcast_to(np.linspace(1, .35, k)[None], (n, k)) * np.broadcast_to(np.asarray(rad, float).reshape(-1, 1), (n, k)); a.data.foreach_set("value", r.astype(np.float32).ravel()); o = bpy.data.objects.new(name, c); bpy.context.scene.collection.objects.link(o); c.materials.append(mat); return o
def scatter(o, n, keep, seed=0):
    """n random points on the evaluated mesh o where keep(P, N) -> weight 0..1: (points, normals), world space"""
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3); M = np.array(o.matrix_world); V = V @ M[:3, :3].T + M[:3, 3]
    t = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("vertices", t); t = t.reshape(-1, 3); e.to_mesh_clear(); r = np.random.default_rng(seed); A, B, C = V[t[:, 0]], V[t[:, 1]], V[t[:, 2]]; N = np.cross(B - A, C - A); ar = np.linalg.norm(N, axis=1); N /= ar[:, None] + 1e-12
    w = ar * np.clip(keep((A + B + C) / 3, N), 0, 1); assert w.sum() > 0, "nothing to grow on"; i = r.choice(len(t), n, p=w / w.sum()); u, v = r.random((2, n)); f = u + v > 1; u[f], v[f] = 1 - u[f], 1 - v[f]; return A[i] + (B[i] - A[i]) * u[:, None] + (C[i] - A[i]) * v[:, None], N[i]
def grow(o, n, keep, length, mat, rad=.00006, k=9, comb=None, grav=.3, curl=0.0, curls=3.0, frizz=.15, clump=0, seed=0, name="hair"):
    """comb(P, N) -> direction field; curl = radius of the curls in metres; clump = strands per lock"""
    r = np.random.default_rng(seed + 1); X, N = scatter(o, n, keep, seed); L = np.broadcast_to(length(X) if callable(length) else length, (n,)) * r.uniform(.8, 1.1, n); D = comb(X, N) if comb else N; D = D / (np.linalg.norm(D, axis=1, keepdims=True) + 1e-9); t = np.linspace(0, 1, k)
    if clump: j = r.integers(0, max(1, n // clump), n); C = X[r.integers(0, n, max(1, n // clump))]; j = ((X[:, None] - C[None]) ** 2).sum(-1).argmin(1) if n * len(C) < 6e7 else j; ph = r.uniform(0, 6.28, len(C))[j]; tow = C[j] - X; ang = r.uniform(-.3, .3, n)
    else: ph = r.uniform(0, 6.28, n); tow = np.zeros_like(X); ang = np.zeros(n)
    d0 = N * .5 + D * .6; d0 /= np.linalg.norm(d0, axis=1, keepdims=True); u = np.cross(D, N + 1e-3); u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-9; v = np.cross(D, u); Pn = np.empty((n, k, 3)); wob = r.standard_normal((n, 3)) * frizz
    for i, a in enumerate(t):
        q = X + L[:, None] * (d0 * a * (1 - a * .5) + (D + wob) * a * a * .5) + np.array([0, 0, -1.0]) * (grav * L * a * a)[:, None] + tow * min(1, a * 1.6) * .75
        if curl: th = ph + ang + a * curls * 6.283; q = q + curl * min(1, a * 4) * (u * np.cos(th)[:, None] + v * np.sin(th)[:, None])
        Pn[:, i] = q
    return strands(name, Pn, rad, mat)

"""Bare-face check picture next to the user's picture:  python3 bare.py save OUT.npz | blender -b --factory-startup -P bare.py -- IN.npz OUT.png VIEW | python3 bare.py join PHOTO OUT.png a.png b.png c.png"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trace as tr
FRONT, SIDE = (1100, 150, 1475, 660), (150, 150, 525, 660)


def save(out):
    import fit, mh, nose; f, S = fit.main(); S = nose.reshape(f.base, S, f.twin); n = len(S); col = np.tile(np.array([.800, .585, .505]), (n, 1)); mix = lambda w, c: col.__setitem__(slice(None), col * (1 - w[:, None]) + np.array(c) * w[:, None]); g = lambda p, r: np.exp(-(((np.abs(S[:, 0]) - p[0]) ** 2 + (S[:, 1] - p[1]) ** 2 + (S[:, 2] - p[2]) ** 2) / r ** 2)); px = tr.PX
    mix(g((0, tr.py(175), tr.fz(447)), .020) * .45, (.83, .48, .42)); mix(g((82 * px, tr.py(262), tr.fz(445)), .026) * .35, (.82, .48, .40)); B = f.base; red = np.clip((f.lip - .12) / .35, 0, 1) * (B[:, 1] < B[f.cor, 1] + .006); up = B[:, 2] > np.interp(np.abs(B[:, 0]) / B[f.cor, 0], [0, .5, 1], [B[523, 2], B[523, 2], B[f.cor, 2]]); mix(red * up * .9, (.60, .33, .31)); zz = B[:, 2] - np.interp(np.abs(B[:, 0]) / B[f.cor, 0], [0, .5, 1], [B[523, 2], B[523, 2], B[f.cor, 2]]); mix(red * (np.abs(zz) < .0014) * (np.abs(B[:, 0]) < B[f.cor, 0]) * .45, (.30, .10, .10)); nose = f.hid & (S[:, 2] > tr.fz(480)) & (S[:, 2] < tr.fz(425)) & (np.abs(S[:, 0]) < .022) & (S[:, 1] < tr.py(262)); mix(nose * .85, (.16, .05, .04))
    for v, k in (([7109, 7110, 7111, 7112, 7113, 7114, 7115, 7126, 7145, 7146, 7149, 7150, 7151, 7105, 7108, 7144, 7141], .85), ([7090, 7091, 7092, 7093, 7094, 7095, 7096, 7125, 7083, 7086, 7087, 7082], .4)): w = np.zeros(n); w[v + [f.twin[i] for i in v]] = k; mix(w, (.20, .07, .06))
    pk = np.array([7767, 7768, 7769, 7770, 7771, 7772, 13360, 13361, 13363, 13364, 13365, 6850, 6853]); pk = np.r_[pk, [f.twin[i] for i in pk]]; w = np.zeros(n); w[pk] = .5; mix(w, (.78, .46, .42)); w = np.zeros(n); r = np.r_[f.rim, [f.twin[i] for i in f.rim]]; w[r] = .25; mix(w, (.72, .38, .34))
    fi = np.nonzero(f.G == "body")[0]; fi = fi[(S[f.F[fi]][:, :, 2] > 1.44).all(1)]; b = f.F[fi]; _, VT, _, FT, _ = mh.load_base(); c, r = fit.ballpos(); ear = np.zeros(n); ear[f.ears] = 1; nos = np.zeros(n)
    for v, k in (([7109, 7110, 7111, 7112, 7113, 7114, 7115, 7126, 7145, 7146, 7149, 7150, 7151, 7105, 7108, 7144, 7141], 1.0), ([7090, 7091, 7092, 7093, 7094, 7095, 7096, 7125, 7083, 7086, 7087, 7082], .35)): nos[v] = k; nos[[f.twin[i] for i in v]] = k
    np.savez(out, base=f.base, nos=nos, S=S, F=b, col=col, ball=np.r_[c, r], ear=ear, uv=VT[FT[fi]], rim=np.array(f.rim), rimr=np.array([f.twin[i] for i in f.rim]), rimup=np.array(f.rimup))


def render(a, out, view):
    import bpy, math, detail
    from mathutils import Vector
    d = np.load(a); S, F, col, ball = d["S"], d["F"], d["col"], d["ball"]; u, inv = np.unique(F, return_inverse=True); F = inv.reshape(F.shape)
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    me = bpy.data.meshes.new("head"); me.from_pydata(S[u].tolist(), [], F.tolist()); at = me.color_attributes.new("c", "FLOAT_COLOR", "POINT"); at.data.foreach_set("color", np.c_[col[u] ** 2.2, np.ones(len(u))].astype(np.float32).ravel()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); ea = me.attributes.new("ear", "FLOAT", "POINT"); ea.data.foreach_set("value", d["ear"][u].astype(np.float32)); detail.apply(me); o = bpy.data.objects.new("head", me); bpy.context.collection.objects.link(o); m = o.modifiers.new("s", "SUBSURF"); m.levels = m.render_levels = 2
    mt = bpy.data.materials.new("skin"); mt.use_nodes = True; N, L = mt.node_tree.nodes, mt.node_tree.links; p = N["Principled BSDF"]; v = N.new("ShaderNodeVertexColor"); v.layer_name = "c"; L.new(v.outputs[0], p.inputs["Base Color"]); p.inputs["Roughness"].default_value = .52; p.inputs["Subsurface Weight"].default_value = .25; p.inputs["Subsurface Radius"].default_value = (1, .35, .2); p.inputs["Subsurface Scale"].default_value = .004; p.inputs["Specular IOR Level"].default_value = .35; me.materials.append(mt)
    et = bpy.data.materials.new("eye"); et.use_nodes = True; N, L = et.node_tree.nodes, et.node_tree.links; p = N["Principled BSDF"]; v = N.new("ShaderNodeVertexColor"); v.layer_name = "c"; L.new(v.outputs[0], p.inputs["Base Color"]); p.inputs["Roughness"].default_value = .08
    for sx in (1, -1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=256, ring_count=192, radius=ball[3], location=(sx * ball[0], ball[1], ball[2]), rotation=(math.pi / 2, 0, 0)); e = bpy.context.object; bpy.ops.object.shade_smooth(); q = np.empty(len(e.data.vertices) * 3); e.data.vertices.foreach_get("co", q); q = q.reshape(-1, 3); r = np.hypot(q[:, 0], q[:, 1]); r[q[:, 2] < 0] = 1; ir = tr.IRIS[2] * .97 * tr.PX; t = np.arctan2(q[:, 1], q[:, 0]); f_ = .5 + .22 * np.sin(t * 23 + 2 * np.sin(t * 7)) * np.sin(t * 41) + .28 * np.sin(r / ir * 9 + np.sin(t * 5)); c = np.tile([.74, .70, .67], (len(q), 1)).astype(float); k = r < ir; iris = np.array([.40, .44, .41]) * (.80 + .30 * f_[:, None]) * (1.08 - .5 * np.clip((r / ir - .7) / .3, 0, 1) ** 2)[:, None]; w_ = np.clip((ir * 1.04 - r) / (ir * .09), 0, 1)[:, None]; c = c * (1 - .16 * np.clip(r / ir - 1, 0, 1.2)[:, None]); c = c * (1 - w_) + iris * w_; c = np.where((r < ir * .36)[:, None], .015, c); at = e.data.color_attributes.new("c", "FLOAT_COLOR", "POINT"); at.data.foreach_set("color", np.c_[c ** 2.2, np.ones(len(q))].astype(np.float32).ravel()); e.data.materials.append(et)
    def light(loc, size, w): l = bpy.data.lights.new("l", "AREA"); l.size = size; l.energy = w; x = bpy.data.objects.new("l", l); x.location = loc; x.rotation_euler = (Vector((0, -.06, 1.62)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); bpy.context.collection.objects.link(x)
    light((-.5, -1.8, 2.5), 1.6, 26); light((1.3, -1.5, 1.7), 1.6, 14); light((-1.7, -.9, 1.6), 1.6, 12); light((0, -1.6, .9), 1.4, 7)
    s = bpy.context.scene; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.22, .22, .22, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .9
    box = FRONT if view != "side" else SIDE; cx, cz = ((box[0] + box[2]) / 2 - tr.CX) * tr.PX, tr.fz((box[1] + box[3]) / 2 - (tr.DY if view == "side" else 0)); cy = tr.py((SIDE[0] + SIDE[2]) / 2); cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; cam.ortho_scale = (box[3] - box[1]) * tr.PX; x = bpy.data.objects.new("c", cam); bpy.context.collection.objects.link(x); s.camera = x
    if view == "front": x.location = (cx, -2, cz); x.rotation_euler = (math.pi / 2, 0, 0)
    elif view == "side": x.location = (2 * SGN, cy, cz); x.rotation_euler = (math.pi / 2, 0, math.pi / 2 * SGN)
    else: a_ = math.radians(38); cam.ortho_scale *= 1.12; x.location = (2 * math.sin(a_), -.045 - 2 * math.cos(a_), cz); x.rotation_euler = (math.pi / 2, 0, a_)
    s.render.engine = "CYCLES"; s.cycles.samples = 28; s.cycles.use_denoising = True; s.render.resolution_y = 1100; s.render.resolution_x = int(1100 * (box[2] - box[0]) / (box[3] - box[1]) * (1.25 if view == 'three' else 1)); s.view_settings.view_transform = "Standard"; s.render.filepath = out; bpy.ops.render.render(write_still=True)
SGN = 1


def join(photo, out, *a):
    from PIL import Image
    im = Image.open(photo).convert("RGB"); r = [Image.open(p).convert("RGB") for p in a]; h = r[0].size[1]; pics = [im.crop(FRONT).resize(r[0].size, Image.LANCZOS), r[0], im.crop(SIDE).resize(r[1].size, Image.LANCZOS), r[1]] + r[2:]; W = sum(p.size[0] + 8 for p in pics) - 8; s = Image.new("RGB", (W, h)); x = 0
    for p in pics: s.paste(p, (x, 0)); x += p.size[0] + 8
    s.save(out)


if __name__ == "__main__":
    A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if "--" in sys.argv: render(*A)
    elif A[0] == "save": save(A[1])
    else: join(*A[1:])

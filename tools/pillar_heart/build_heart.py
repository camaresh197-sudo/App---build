"""Jeff's heart (user, 2026-12-22: "His heart is real. Not mechanical") -> godot/hula/art/jeff_heart.glb
A distance field (muscle, atria, great vessels with open ends, coronary vessels, fat), meshed with surface nets.
Vertex colour = paint; UV = (ventricle weight, atrium weight) for the beat in pillar_fx.gd HEART. Faces +Z, about 2 units tall.
Usage: python3 build_heart.py [preview.png]"""
import os, sys
import numpy as np
N = 118; LO = np.array([-1.15, -1.25, -.95]); HI = np.array([1.15, 1.45, .95])
STEP = float((HI - LO).max() / N); DIM = np.ceil((HI - LO) / STEP).astype(int) + 1
V = np.array
rng = np.random.default_rng(3)

def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)
def cone(p, a, b, ra, rb):                        # round cone, good enough as a field
    ab = b - a; h = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - h[..., None] * ab, axis=-1) - (ra + (rb - ra) * h)
def ball(p, c, r):
    q = (p - c) / r; k = np.linalg.norm(q, axis=-1); return (k - 1) * min(r)
def tube(p, pts, r):
    r = np.broadcast_to(r, len(pts)); d = np.full(p.shape[:-1], 9.0)
    for i in range(len(pts) - 1): d = np.minimum(d, cone(p, pts[i], pts[i + 1], r[i], r[i + 1]))
    return d
def curve(pts, n=14):                             # Catmull-Rom
    P = np.asarray(pts, float); P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); o = []
    for i in range(1, len(P) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            a, b, c, d = P[i - 1:i + 3]; o.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(o + [P[-2]])

def muscle(p):
    lv = cone(p, V([.10, .12, -.05]), V([.40, -.93, .10]), .58, .17)
    rv = cone(p, V([-.26, .06, .16]), V([.20, -.72, .20]), .44, .20)
    lv = smin(lv, ball(p, V([.20, -.26, -.02]), V([.50, .58, .47])), .16); rv = smin(rv, ball(p, V([-.16, -.20, .20]), V([.42, .48, .42])), .14)      # full, not a cone
    return smin(lv, rv, .06)
def atria(p):
    ra = smin(ball(p, V([-.62, .34, .02]), V([.30, .36, .34])), ball(p, V([-.34, .50, .30]), V([.24, .15, .16])), .10)      # with its ear, folded over the front
    la = smin(ball(p, V([.42, .46, -.24]), V([.36, .28, .32])), ball(p, V([.56, .44, .12]), V([.16, .19, .17])), .10)
    return np.minimum(ra, la)
def on_surface(pts, lift=.012):                   # drop a path on to the muscle
    P = curve(pts, 10)
    for _ in range(14):
        e = 1e-3; f = lambda q: np.minimum(muscle(q), atria(q)); g = np.stack([(f(P + e * u) - f(P - e * u)) / (2 * e) for u in np.eye(3)], -1); g /= np.linalg.norm(g, axis=-1, keepdims=True) + 1e-9
        P = P - g * (f(P) - lift)[:, None]
    return P

AO = curve([(-.02, .35, .10), (-.12, .72, .08), (-.06, 1.02, .0), (.20, 1.14, -.14), (.44, 1.04, -.32), (.54, .86, -.50)])
PA = curve([(.16, .22, .42), (.17, .50, .36), (.24, .74, .16), (.46, .86, -.02), (.78, .88, -.10)]); PB = curve([(.24, .74, .16), (.06, .80, -.10), (-.30, .78, -.20), (-.72, .76, -.22)])
SV = curve([(-.56, .45, -.04), (-.50, .80, -.06), (-.48, 1.20, -.04)]); IV = curve([(-.62, .1, -.10), (-.66, -.20, -.14), (-.68, -.46, -.14)])
BR = [curve([(-.08, 1.05, -.02), (-.20, 1.22, .0), (-.24, 1.40, .02)]), curve([(.08, 1.14, -.08), (.07, 1.28, -.07), (.06, 1.42, -.05)]), curve([(.24, 1.12, -.16), (.32, 1.26, -.16), (.36, 1.40, -.14)])]
PV = [curve([(.62, .50, -.30), (.82, .54, -.34), (.98, .56, -.36)]), curve([(.60, .32, -.34), (.80, .30, -.40), (.96, .28, -.42)])]
VES = [(AO, .168, 0), (PA, .150, 1), (PB, .115, 1), (SV, .125, 1), (IV, .120, 1)] + [(b, .062, 0) for b in BR] + [(q, .075, 0) for q in PV]
CUT = [(AO, -1), (PA, -1), (PB, -1), (SV, -1), (IV, -1)] + [(b, -1) for b in BR] + [(q, -1) for q in PV]
ART = [on_surface([(.18, .30, .60), (.10, .02, .66), (.15, -.30, .60), (.24, -.62, .46), (.36, -.98, .32)]),       # anterior descending
       on_surface([(-.10, .36, .60), (-.42, .20, .52), (-.70, .0, .34), (-.66, -.24, .20)]),                        # right coronary
       on_surface([(.11, .0, .66), (.34, -.16, .52), (.56, -.42, .28)]), on_surface([(.13, -.24, .60), (-.06, -.40, .60), (-.16, -.56, .46)]),
       on_surface([(.17, -.40, .58), (.38, -.58, .40), (.50, -.76, .20)]), on_surface([(-.44, .18, .52), (-.40, -.06, .56), (-.28, -.34, .56)]),
       on_surface([(.30, .26, .55), (.54, .12, .36), (.66, -.12, .12)])]
VEI = [on_surface([(.27, .26, .58), (.20, .0, .64), (.24, -.30, .58), (.32, -.60, .42), (.42, -.90, .26)]), on_surface([(.21, -.06, .64), (.44, -.22, .46), (.62, -.40, .14)]),
       on_surface([(-.20, .28, .58), (-.22, .02, .60), (-.10, -.24, .62), (.02, -.50, .56)]), on_surface([(-.50, .08, .48), (-.52, -.16, .42), (-.36, -.44, .42)])]
R = lambda P, a, b: np.linspace(a, b, len(P))

def field(p):
    m = muscle(p); at = atria(p); d = smin(m, at, .045); lab = np.where(at < m, 1, 0)
    fatp = np.minimum(tube(p, on_surface([(-.72, .06, .30), (-.42, .20, .52), (-.06, .32, .60), (.30, .28, .55), (.62, .18, .26)])[::3], .050), tube(p, ART[0][::3], R(ART[0][::3], .048, .012)))
    lump = .016 * np.sin(p[..., 0] * 41) * np.sin(p[..., 1] * 37 + 1) * np.sin(p[..., 2] * 43 + 2); fat = fatp + lump
    d2 = smin(d, fat, .035); lab = np.where(fat < d + .004, 4, lab); d = d2
    for P, r, k in VES:
        q = tube(p, P[::2] if len(P) > 20 else P, r); lab = np.where(q < d, 2 + k, lab); d = smin(d, q, .05)
    for P in ART: q = tube(p, P[::2], R(P[::2], .030, .012)); lab = np.where(q < d + .003, 5, lab); d = smin(d, q, .012)
    for P in VEI: q = tube(p, P[::2], R(P[::2], .027, .011)); lab = np.where(q < d + .003, 6, lab); d = smin(d, q, .012)
    for (P, _), (_, r, k) in zip(CUT, VES):                                       # cut ends: flat, hollow
        n = P[-1] - P[-2]; n /= np.linalg.norm(n); s = (p - P[-1]) @ n
        ra = np.linalg.norm(p - P[-1] - s[..., None] * n, axis=-1); near = (ra < r * 1.35) & (np.abs(s) < r * 1.3); d = np.where(near, np.maximum(d, s), d)
        big = r > .1; core = np.maximum(ra - r * .66, np.maximum(-s - (.14 if big else .012), s - .05)); lab = np.where(near & (ra < r * .70) & (s > -.17) & (s < .02), 7, lab); d = np.maximum(d, -core)
    return d, lab

ax = [LO[i] + STEP * np.arange(DIM[i]) for i in range(3)]
G = np.stack(np.meshgrid(*ax, indexing="ij"), -1); D, _ = field(G)
# surface nets
C = np.zeros(tuple(DIM - 1) + (3,)); W = np.zeros(tuple(DIM - 1)); corner = [V([i, j, k]) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
sl = lambda c: tuple(slice(c[i], DIM[i] - 1 + c[i]) for i in range(3))
for a in corner:
    for i in range(3):
        if a[i]: continue
        b = a.copy(); b[i] = 1; da, db = D[sl(a)], D[sl(b)]; x = (da < 0) != (db < 0); t = np.where(x, da / np.where(da == db, 1, da - db), 0)
        P = a + t[..., None] * (b - a); C += np.where(x[..., None], P, 0); W += x
act = W > 0; ids = -np.ones(act.shape, int); ids[act] = np.arange(act.sum())
verts = LO + STEP * (np.argwhere(act) + C[act] / W[act][:, None])
faces = []
for i in range(3):
    j, k = (i + 1) % 3, (i + 2) % 3; e = np.eye(3, dtype=int); a = [slice(0, DIM[q] - 1) for q in range(3)]; b = list(a); b[i] = slice(1, DIM[i]); s0, s1 = D[tuple(a)] < 0, D[tuple(b)] < 0
    for flip, x in ((False, s0 & ~s1), (True, ~s0 & s1)):
        q = np.argwhere(x); q = q[(q[:, j] > 0) & (q[:, k] > 0)]; f = [ids[tuple((q - o).T)] for o in (0 * e[0], e[j], e[j] + e[k], e[k])]
        f = np.stack(f, 1); faces.append(f[:, ::-1] if flip else f)
faces = np.vstack(faces); assert (faces >= 0).all()
for _ in range(2):                                # settle on the true surface
    e = 2e-3; f0, _ = field(verts); g = np.stack([field(verts + e * u)[0] - f0 for u in np.eye(3)], -1) / e; g /= np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), .3); verts = verts - np.clip(f0, -.02, .02)[:, None] * g
nrm = g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-6)
f0, lab = field(verts); m, at = muscle(verts), atria(verts)
nz = lambda s, q=0: np.sin(verts[:, 0] * s + 1.3 + q) * np.sin(verts[:, 1] * s * 1.13 + q) * np.sin(verts[:, 2] * s * .91 + 2.1)
PAL = np.array([[.42, .030, .040], [.40, .055, .060], [.66, .20, .17], [.24, .085, .15], [.74, .46, .22], [.60, .012, .025], [.13, .035, .13], [.05, .0, .006]])      # muscle, atrium, artery, vein trunk, fat, coronary artery, coronary vein, lumen
lum = lab == 7
adj = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 3]], faces[:, [3, 0]]]); adj = np.vstack([adj, adj[:, ::-1]])
col = PAL[lab]
for _ in range(1):                                # one soft step between the paints
    s = np.zeros_like(col); c = np.zeros(len(col)); np.add.at(s, adj[:, 0], col[adj[:, 1]]); np.add.at(c, adj[:, 0], 1); col = .55 * col + .45 * s / c[:, None]
grain = 1 + .13 * nz(9) + .07 * nz(23, 1); col = np.clip(col * grain[:, None], 0, 1)
occ = np.clip(np.mean([field(verts + nrm * h)[0] / h for h in (.05, .11, .2)], 0), 0, 1); col *= (.45 + .55 * occ)[:, None]      # folds go dark
wv = np.clip(1 - np.maximum(m, 0) / .10, 0, 1) * np.clip((.42 - verts[:, 1]) / .5, 0, 1); wa = np.clip(1 - np.maximum(at, 0) / .10, 0, 1) * (1 - wv)
print("verts", len(verts), "tris", 2 * len(faces))

import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new("Heart"); me.from_pydata([(x, -z, y) for x, y, z in verts], [], faces.tolist()); me.update()
ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); ca.data.foreach_set("color", np.hstack([col, np.ones((len(col), 1))]).ravel().astype("f")); me.color_attributes.active_color = ca
uv = me.uv_layers.new(name="UV"); li = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", li); uv.data.foreach_set("uv", np.stack([wv[li], 1 - wa[li]], 1).ravel().astype("f"))
me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); ob = bpy.data.objects.new("Heart", me); bpy.context.collection.objects.link(ob); ob.select_set(True); bpy.context.view_layer.objects.active = ob
mo = ob.modifiers.new("d", "DECIMATE"); mo.ratio = .5; bpy.ops.object.modifier_apply(modifier="d"); print("tris after", sum(len(q.vertices) - 2 for q in ob.data.polygons))
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../godot/hula/art/jeff_heart.glb")
kw = dict(filepath=out, export_format="GLB", use_selection=True, export_yup=True, export_animations=False, export_materials="NONE", export_normals=True, export_texcoords=True)
if "export_vertex_color" in bpy.ops.export_scene.gltf.get_rna_type().properties: kw.update(export_vertex_color="ACTIVE", export_all_vertex_colors=True)
bpy.ops.export_scene.gltf(**kw); print("wrote", out, os.path.getsize(out) // 1024, "KB")

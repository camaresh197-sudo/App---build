"""Stage 1: geometry, weights, face shapes.  blender -b --factory-startup -P geo.py -- OUT.blend   (also writes OUT.npz for tex.py)
Rig, face (41 ARKit shapes), hands, stain and drool come from src.blend; body = body.py; the rest is built here. Rest pose = Jeff's old rest pose."""
import bpy, bmesh, sys, os, math, json
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import body
from body import ss
from atlas import TAGS, T, RECT, CARD, MATS, BONES
from parts import P, grid, torus, ball, curve, frame          # shared with the mama (path added by body.py)
OUT = os.path.abspath(sys.argv[sys.argv.index("--") + 1]); rng = np.random.default_rng(11)
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "src.blend"))
col = bpy.context.scene.collection; ao = next(o for o in bpy.data.objects if o.type == "ARMATURE")
bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode="EDIT")
for n, (p, h) in BONES.items(): e = ao.data.edit_bones.new(n); e.parent = ao.data.edit_bones[p]; e.head = e.parent.head if h is None else h; e.tail = e.head + Vector((0, 0, .04))
bpy.ops.object.mode_set(mode="OBJECT")
BN = [b.name for b in ao.data.bones]; BI = {n: i for i, n in enumerate(BN)}; NB = len(BN); HEAD = {b.name: np.array(b.head_local) for b in ao.data.bones}
SRC = lambda n: next(o for o in bpy.data.objects if o.name.startswith(n))
def B(d):
    w = np.zeros(NB)
    for n, x in d.items(): w[BI[n]] = x
    return w


def pull(o, keys=True):
    """old mesh -> welded arrays V, tris, weights, {shape: delta}"""
    me = o.data; n = len(me.vertices); V = np.zeros(n * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3); K = {}
    if keys and me.shape_keys:
        b = me.shape_keys.key_blocks
        for k in b[1:]: a = np.zeros(n * 3); k.data.foreach_get("co", a); K[k.name] = a.reshape(-1, 3) - V
    W = np.zeros((n, NB)); gi = [BI.get(g.name, 0) for g in o.vertex_groups]
    for v in me.vertices:
        for g in v.groups: W[v.index, gi[g.group]] = g.weight
    sig = np.round(np.hstack([V] + [K[k] for k in sorted(K)] + [W * .01]), 5); _, first, inv = np.unique(sig, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    F = [[int(inv[i]) for i in p.vertices] for p in me.polygons]; F = [f for f in F if len(set(f)) == len(f)]
    return V[first], F, W[first] / np.maximum(W[first].sum(1, keepdims=True), 1e-9), {k: a[first] for k, a in K.items()}


def make(name, V, F, U, tags, mats, W, K=None, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], [list(map(int, f)) for f in F]); o = bpy.data.objects.new(name, me); col.objects.link(o)
    u = me.uv_layers.new(name="UVMap"); u.data.foreach_set("uv", np.concatenate([np.asarray(x, float).reshape(-1, 2) for x in U]).ravel())
    a = me.attributes.new("tag", "INT", "FACE"); a.data.foreach_set("value", np.asarray(tags, int)); a = me.attributes.new("mat", "INT", "FACE"); a.data.foreach_set("value", np.asarray(mats, int))
    a = me.attributes.new("orig", "FLOAT_VECTOR", "POINT"); a.data.foreach_set("vector", np.asarray(V, float).ravel())
    setw(o, W)
    if K:
        o.shape_key_add(name="Basis")
        for k, d in K.items(): kb = o.shape_key_add(name=k); kb.value = 0; kb.data.foreach_set("co", (np.asarray(V) + d).ravel())
    me.polygons.foreach_set("use_smooth", np.full(len(F), smooth)); me.update(); return o
def setw(o, W):
    o.vertex_groups.clear(); g = [o.vertex_groups.new(name=n) for n in BN]
    for i in range(len(W)):
        w = np.asarray(W[i]); top = np.argsort(w)[-4:]; s = w[top].sum()
        for j in top:
            if w[j] > .004: g[j].add([i], float(w[j] / s), "REPLACE")
def bvh_of(V, F): return BVHTree.FromPolygons([tuple(map(float, v)) for v in V], [list(map(int, f)) for f in F])


# =================================================================== face
def sculpt(P):
    """stronger jaw and cheekbones, away from the lips and lids (their shapes stay exact)"""
    P = P.copy(); s = np.sign(P[:, 0]); a = np.abs(P[:, 0]); g = lambda c, r: np.exp(-(((a - c[0]) / r) ** 2 + ((P[:, 1] - c[1]) / r) ** 2 + ((P[:, 2] - c[2]) / r) ** 2))
    k = .0055 * g((.080, .005, 1.725), .030); P[:, 0] += s * k; P[:, 2] -= .3 * k
    k = .0045 * g((.066, -.078, 1.795), .018); P[:, 0] += s * k * .8; P[:, 1] -= k * .6
    k = .0040 * g((.0, -.125, 1.660), .017); P[:, 1] -= k; P[:, 2] -= .8 * k
    return P
parts_f = [("Jeff_face_0", "face"), ("Jeff_face_1", "lips"), ("Jeff_face_2", "mouth"), ("Jeff_face_3", "teeth"), ("Jeff_face_4", "gums"), ("Jeff_face_5", "tongue")]
FS = {t: pull(SRC(n)) for n, t in parts_f}; KN = sorted({k for q in FS.values() for k in q[3]})
fv, ff, fw, fk = FS["face"]; lv, lf, lw, lk = FS["lips"]
SV = np.vstack([fv, lv]); SF = ff + [[i + len(fv) for i in f] for f in lf]; ST = [T["skin"]] * len(ff) + [T["lips"]] * len(lf); SW = np.vstack([fw, lw])
SK = {k: np.vstack([fk.get(k, np.zeros_like(fv)), lk.get(k, np.zeros_like(lv))]) for k in KN}
SV2 = sculpt(SV); FB = bvh_of(SV2, SF)
def face_near(q):
    co, n, i, d = FB.find_nearest(Vector(tuple(map(float, q)))); vs = SF[i]; A, Bb, C = [SV2[j] for j in vs[:3]]; m = np.array([Bb - A, C - A]).T; uv = np.linalg.lstsq(m, np.array(co) - A, rcond=None)[0]; w = np.clip([1 - uv.sum(), uv[0], uv[1]], 0, 1); return vs[:3], w / w.sum(), np.array(co), np.array(n)
def ride(V):
    """weights + shape deltas of the face under each point"""
    W = np.zeros((len(V), NB)); K = {k: np.zeros((len(V), 3)) for k in KN}
    for i, q in enumerate(V):
        vs, w, _, _ = face_near(q); W[i] = w @ SW[vs]
        for k in KN: K[k][i] = w @ SK[k][vs]
    return W, {k: d for k, d in K.items() if np.abs(d).max() > 2e-4}
def reduce(V, F, tg, ratio, keep=None):
    """collapse decimate; keep(P) in 0..1 = protect. Returns V, F, tags"""
    me = bpy.data.meshes.new("t"); me.from_pydata([tuple(map(float, v)) for v in V], [], F); o = bpy.data.objects.new("t", me); col.objects.link(o); a = me.attributes.new("tag", "INT", "FACE"); a.data.foreach_set("value", np.asarray(tg, int))
    bpy.context.view_layer.objects.active = o; m = o.modifiers.new("d", "DECIMATE"); m.ratio = ratio
    if keep is not None:
        g = o.vertex_groups.new(name="k"); kk = keep(np.asarray(V))
        for i, x in enumerate(kk): g.add([i], float(1 - x), "REPLACE")
        m.vertex_group = "k"; m.vertex_group_factor = 6.0
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg).data; v = np.array([x.co[:] for x in e.vertices]); f = [list(p.vertices) for p in e.polygons]; t = np.zeros(len(f), int); e.attributes["tag"].data.foreach_get("value", t); bpy.data.objects.remove(o); return v, f, list(t)
def keepf(P):
    m = np.exp(-(((P[:, 0]) / .042) ** 4 + ((P[:, 2] - 1.712) / .034) ** 4)) * (P[:, 1] < -.07); e = np.exp(-(((np.abs(P[:, 0]) - .047) / .028) ** 4 + ((P[:, 2] - 1.834) / .020) ** 4)) * (P[:, 1] < -.06); n = np.exp(-((P[:, 0] / .030) ** 4 + ((P[:, 2] - 1.770) / .024) ** 4)) * (P[:, 1] < -.10); return np.clip(np.maximum(np.maximum(m, e), n), 0, 1)
cen = np.array([SV2[f].mean(0) for f in SF]); ok = cen[:, 2] > 1.578                                   # the flared neck skirt goes: the new neck and the bandana take over
V1, F1, T1 = reduce(SV2, [f for f, k in zip(SF, ok) if k], [t for t, k in zip(ST, ok) if k], .57, keepf)
W1, K1 = ride(V1)
def scalpline(p):
    """> 0 inside the hair"""
    a = np.degrees(np.abs(np.arctan2(p[..., 0], -(p[..., 1] - .02)))); return p[..., 2] - np.interp(a, [0, 25, 45, 58, 68, 78, 92, 108, 125, 150, 180], [1.947, 1.950, 1.938, 1.915, 1.875, 1.835, 1.880, 1.840, 1.760, 1.700, 1.690])
cc = np.array([V1[f].mean(0) for f in F1]); sl = scalpline(cc)
bm = bmesh.new(); bv = [bm.verts.new(tuple(v)) for v in V1]; [bm.faces.new([bv[i] for i in f]) for f in F1]; bm.normal_update(); N1 = np.array([v.normal[:] for v in bv]); bm.free()
V1 = V1 + N1 * (.0065 * ss(.0, .022, scalpline(V1)))[:, None]
T1 = [T["scalp"] if (t == T["skin"] and s > -.004) else t for t, s in zip(T1, sl)]
# main piece: cylinder around the head axis (seam at the back, under the mullet); the crown spreads outwards
tmp = make("u", V1, F1, [[(0, 0)] * len(f) for f in F1], T1, [0] * len(F1), W1)
lvx = np.array([l.vertex_index for l in tmp.data.loops]); u = np.zeros((len(lvx), 2))
par = list(range(len(V1)))
def root(i):
    while par[i] != i: par[i] = par[par[i]]; i = par[i]
    return i
for p in tmp.data.polygons:
    for a in p.vertices[1:]: par[root(a)] = root(p.vertices[0])
isl = np.array([root(i) for i in lvx]); ids, cn = np.unique(isl, return_counts=True); main = isl == ids[np.argmax(cn)]; uall = np.zeros_like(u); lall = lvx; u = u[main]; lvx = lvx[main]
th = np.arctan2(V1[lvx][:, 0], -(V1[lvx][:, 1] - .02)); r_ = np.hypot(V1[lvx][:, 0], V1[lvx][:, 1] - .02); fid = np.repeat(np.arange(len(F1)), [len(p.vertices) for p in tmp.data.polygons])[main]
for q in np.unique(fid[np.abs(th) > 2.6]):
    k = fid == q
    if np.ptp(th[k]) > math.pi: th[k] = np.where(th[k] < 0, th[k] + 2 * math.pi, th[k])
hz = V1[lvx][:, 2] + 1.1 * np.maximum(0, .085 - r_) * (V1[lvx][:, 2] > 1.95); u = np.stack([.5 + th / (2 * math.pi) * .94, (hz - 1.56) / (hz.max() - 1.56)], 1); u = np.clip(u, 0, 1)
x0, x1, y0, y1 = RECT["face"]; uall[main] = u * [x1 - x0, y1 - y0] + [x0, y0]; print("FACE UV percentiles", np.percentile(uall[main], [1, 50, 99], axis=0).round(2).tolist())
cells = [(.52, .75, .09, .16), (.52, .75, .01, .08)] + [(.77 + .055 * (k % 4), .815 + .055 * (k % 4), .09 - .08 * (k // 4), .16 - .08 * (k // 4)) for k in range(8)]
for (n_, i_), (a0, a1, b0, b1) in zip(sorted([(-c, i) for c, i in zip(cn, ids) if i != ids[np.argmax(cn)]]), cells):       # lip and inner-lip pieces: flat from the front
    m = isl == i_; q = V1[lall[m]][:, [0, 2]]; q = (q - q.min(0)) / np.maximum(np.ptp(q, axis=0), 1e-6); uall[m] = q * [a1 - a0, b1 - b0] + [a0, b0]
u = uall
U1 = []; k = 0
for p in tmp.data.polygons: U1.append(u[k:k + len(p.vertices)]); k += len(p.vertices)
F1 = [list(p.vertices) for p in tmp.data.polygons]; bpy.data.objects.remove(tmp)
VV, FF, UU, TT, WW, KK = [V1], list(F1), list(U1), list(T1), [W1], [K1]
def add(V, F, U, tag, W, K=None):
    n = sum(len(v) for v in VV); VV.append(np.asarray(V)); FF.extend([[i + n for i in f] for f in F]); UU.extend(U); TT.extend([tag] * len(F)); WW.append(np.asarray(W)); KK.append(K or {})
def cyl_uv(V, F, rect, c=(0, .02), zr=None):
    x0, x1, y0, y1 = rect; V = np.asarray(V); a = np.arctan2(V[:, 0] - c[0], -(V[:, 1] - c[1])); a = (a - a.min()) / max(np.ptp(a), 1e-6); z = (V[:, 2] - V[:, 2].min()) / max(np.ptp(V[:, 2]), 1e-6); return [[(x0 + (x1 - x0) * (.02 + .96 * a[i]), y0 + (y1 - y0) * (.02 + .96 * z[i])) for i in f] for f in F]
for t, r in (("mouth", .9), ("teeth", .28), ("gums", .5), ("tongue", .9)):
    v, f, w, k = FS[t]; v2, f2, _ = reduce(v, f, [0] * len(f), r); from mathutils.kdtree import KDTree
    kd = KDTree(len(v)); [kd.insert(Vector(tuple(map(float, q))), i) for i, q in enumerate(v)]; kd.balance(); ix = [kd.find(Vector(tuple(map(float, q))))[1] for q in v2]
    add(v2, f2, cyl_uv(v2, f2, RECT[t], (0, -.03)), T[t], w[ix], {n: q[ix] for n, q in k.items()})
EYE = {}
for s, sx in (("L", 1), ("R", -1)):                                                                     # eyes: 320-triangle balls, painted from the front
    ev = np.array([v.co[:] for v in SRC("Jeff_11").data.vertices]); ev = ev[ev[:, 0] * sx > 0]; c = (ev.min(0) + ev.max(0)) / 2; r = np.ptp(ev[:, 0]) / 2; EYE[s] = c; n, m = 24, 14; V = [c + [0, -r, 0]]; F = []
    for i in range(1, m):
        t = math.pi * i / m * .62; V += [c + r * np.array([math.sin(t) * math.cos(q), -math.cos(t), math.sin(t) * math.sin(q)]) for q in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    F += [[0, 1 + j, 1 + (j + 1) % n] for j in range(n)] + [[1 + (i - 1) * n + j, 1 + i * n + j, 1 + i * n + (j + 1) % n, 1 + (i - 1) * n + (j + 1) % n] for i in range(1, m - 1) for j in range(n)]
    x0, x1, y0, y1 = RECT["eye"]; uvv = [((x0 + x1) / 2 + (q[0] - c[0]) / r * (x1 - x0) * .48, (y0 + y1) / 2 + (q[2] - c[2]) / r * (y1 - y0) * .48) for q in V]; add(V, F, [[uvv[i] for i in f] for f in F], T["eye"], np.tile(B({"eye." + s: 1}), (len(V), 1)))
nt = sum(len(v) for v in VV); KALL = {}; o_ = 0
for v, k in zip(VV, KK):
    for n, d in k.items(): KALL.setdefault(n, np.zeros((nt, 3)))[o_:o_ + len(v)] = d
    o_ += len(v)
face = make("Jeff_face", np.vstack(VV), FF, UU, TT, [MATS.index("head")] * len(FF), np.vstack(WW), {k: KALL[k] for k in sorted(KALL)})

# =================================================================== body
bd = body.fit(); G = bd["G"]; S = bd["V"]; F = bd["F"]; WM = np.zeros((len(S), NB))
for n, w in bd["W"].items(): WM[:, BI[n]] += w
sel = (G == "body"); Fs = F[sel]; c0 = S[Fs].mean(1); ARM = WM[:, [BI[n + s] for n in ("upperarm", "forearm", "hand") for s in (".L", ".R")]].sum(1)
ax_ = body.J["wrist"] - body.J["elbow"]; La = np.linalg.norm(ax_); ax_ /= La
def along(p): q = np.stack([np.abs(p[..., 0]), p[..., 1], p[..., 2]], -1) - body.J["elbow"]; return q @ ax_
drop = (c0[:, 2] > 1.590) | ((c0[:, 2] > 1.545) & (c0[:, 1] < -.080)) | ((c0[:, 2] < .500) & (np.abs(c0[:, 0]) < .3)) | ((along(c0) > .292) & (np.abs(c0[:, 0]) > .5))
Fs = Fs[~drop]; FTs = bd["FT"][sel][~drop]; used = np.unique(Fs); inv = -np.ones(len(S), int); inv[used] = np.arange(len(used)); SB = S[used].copy()
# definition: unsharp mask over the mesh neighbourhood
nb = [set() for _ in used]
for f in inv[Fs]:
    for a, b_ in zip(f, np.roll(f, 1)): nb[a].add(b_); nb[b_].add(a)
nbi = [np.array(sorted(q)) for q in nb]; sm = SB.copy()
for _ in range(14): sm = np.array([.5 * sm[i] + .5 * sm[q].mean(0) for i, q in enumerate(nbi)])
trunk = (SB[:, 2] < 1.52) * (1 - ss(1.52, 1.58, SB[:, 2])); SB += (SB - sm) * .55 * trunk[:, None] * (1 - .8 * ss(.52, .62, np.abs(SB[:, 0])))[:, None]
uvb = bd["UV"][FTs]; x0, x1, y0, y1 = RECT["body"]
uvb = np.stack([x0 + (x1 - x0) * uvb[..., 0], y0 + (y1 - y0) * uvb[..., 1]], -1)
sk = make("Jeff", SB, inv[Fs], uvb, [T["skin"]] * len(Fs), [MATS.index("body")] * len(Fs), WM[used])
bpy.context.view_layer.objects.active = sk; sk.select_set(True); m_ = sk.modifiers.new("s", "SUBSURF"); m_.levels = 1; bpy.ops.object.modifier_apply(modifier="s")
bm = bmesh.new(); bm.from_mesh(sk.data); LT = bm.faces.layers.int["tag"]; DL = bm.verts.layers.deform.verify(); ARMV = [sk.vertex_groups[n + s].index for n in ("upperarm", "forearm", "hand") for s in (".L", ".R")]; ctr = lambda f: f.calc_center_median()
def cut(field, okf):
    val = {}
    for f in bm.faces:
        if okf(f):
            for v in f.verts: val[v] = field(v.co)
    es = {e for f in bm.faces if okf(f) for e in f.edges}
    for e in es:
        a, b_ = e.verts
        if val[a] * val[b_] < 0: t = val[a] / (val[a] - val[b_]); (val.__setitem__(a, 0.0) if t < .12 else val.__setitem__(b_, 0.0) if t > .88 else None)
    for e in list(es):
        a, b_ = e.verts
        if val[a] * val[b_] < 0: _, n = bmesh.utils.edge_split(e, a, val[a] / (val[a] - val[b_])); val[n] = 0.0
    for f in list({f for v in val for f in v.link_faces}):
        z = [v for v in f.verts if val.get(v, 1) == 0.0]
        if len(z) == 2 and not any(set(e.verts) == set(z) for e in f.edges): bmesh.utils.face_split(f, z[0], z[1])
def torso(f): return all(sum(v[DL].get(i, 0) for i in ARMV) < .60 for v in f.verts) and all(abs(v.co.x) < .285 for v in f.verts)
from atlas import top_t, top_b, sh_w, sh_h
f_top = lambda p: min(top_t(p.x, p.y) - p.z, p.z - top_b(p.x, p.y)); f_sh = lambda p: min(sh_w(p.x, p.y) - p.z, p.z - sh_h(p.x, p.y))
SHORTS = None
for fld, t, off, its in ((f_top, "top", .0060, 80), (f_sh, "shorts", .0070, 32)):
    cut(fld, torso); cut(lambda p: fld(p) - .011, torso); reg = [f for f in bm.faces if torso(f) and fld(ctr(f)) > 0]
    for f in reg: f[LT] = T[t]
    bm.normal_update(); bs = set(reg); vs = {v for f in reg for v in f.verts}; edge = {v for v in vs if any(f not in bs for f in v.link_faces)}; it = [v for v in vs if v not in edge]; fl = {v: fld(v.co) for v in vs}
    rs = bmesh.ops.split(bm, geom=reg); reg = [g for g in rs["geom"] if isinstance(g, bmesh.types.BMFace)]
    nv = {v for f in reg for v in f.verts}; fl2 = {}
    for v in nv: fl2[v] = fld(v.co)
    itn = [v for v in nv if not any(len(e.link_faces) == 1 for e in v.link_edges)]
    for _ in range(its):                                                                              # cloth bridges the hollows
        nw = {v: sum((e.other_vert(v).co for e in v.link_edges), Vector((0, 0, 0))) / len(v.link_edges) - v.co for v in itn}
        for v, d in nw.items(): n = v.normal; v.co += d * .25 + n * max(0.0, d.dot(n)) * .55
    bm.normal_update(); nn = {v: v.normal.copy() for v in nv}
    for v in nv: v.co += nn[v] * (off + (.0025 if fl2[v] < .0115 else 0))
    be = list({e for f in reg for e in f.edges if len(e.link_faces) == 1}); ex = bmesh.ops.extrude_edge_only(bm, edges=be)
    for g in ex["geom"]:
        if isinstance(g, bmesh.types.BMVert): s = min((e.other_vert(g) for e in g.link_edges), key=lambda q: (q.co - g.co).length); g.co -= nn.get(s, Vector()) * (off + .008)
        elif isinstance(g, bmesh.types.BMFace): g[LT] = T[t]
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bm.to_mesh(sk.data); bm.free(); sk.data.polygons.foreach_set("use_smooth", np.ones(len(sk.data.polygons), bool))
import relief; relief.sculpt(sk, T, body.J)
def arrays(o):
    V = np.array([v.co[:] for v in o.data.vertices]); F = [list(p.vertices) for p in o.data.polygons]; W = np.zeros((len(V), NB)); gi = [BI[g.name] for g in o.vertex_groups]
    for v in o.data.vertices:
        for g in v.groups: W[v.index, gi[g.group]] = g.weight
    return V, F, W / np.maximum(W.sum(1, keepdims=True), 1e-9)
bV, bF, bW = arrays(sk); btag = np.zeros(len(bF), int); sk.data.attributes["tag"].data.foreach_get("value", btag); bbvh = bvh_of(bV, bF)
aV = np.vstack([bV, V1]); aF = bF + [[i + len(bV) for i in f] for f in F1]; aW = np.vstack([bW, W1]); abvh = bvh_of(aV, aF)
def skinw(q, bv=None):
    co, n, i, d = abvh.find_nearest(Vector(tuple(map(float, q)))); vs = aF[i]; dd = 1 / (np.linalg.norm(aV[vs] - np.array(co), axis=1) + 1e-4); return (aW[vs] * dd[:, None]).sum(0) / dd.sum()
def hit(o, d, tree=abvh):
    r = tree.ray_cast(Vector(tuple(map(float, o))), Vector(tuple(map(float, d))).normalized()); return (np.array(r[0]), np.array(r[1])) if r[0] is not None else (None, None)
def inward(c, d, lift, tree=abvh, far=.6):
    d = np.asarray(d, float) / np.linalg.norm(d); h, n = hit(np.asarray(c) + d * far, -d, tree); return (h + d * lift) if h is not None else np.asarray(c) + d * .1

# hands: the old ones (real CC0 hands, contacts with Patrick are tuned to them)
hv, hf, hw, _ = pull(SRC("Jeff_0_skin"), False); hc = np.array([hv[f].mean(0) for f in hf]); q = (np.abs(hc[:, 0]) > .5) & (along(hc) > .270)
v, f, t = reduce(hv, [a for a, k in zip(hf, q) if k], [T["skin"]] * int(q.sum()), .44); u_ = sorted({i for a in f for i in a}); inv = {i: k for k, i in enumerate(u_)}; v = v[u_]; f = [[inv[i] for i in a] for a in f]
from mathutils.kdtree import KDTree
kd = KDTree(len(hv)); [kd.insert(Vector(tuple(map(float, p))), i) for i, p in enumerate(hv)]; kd.balance(); w = hw[[kd.find(Vector(tuple(map(float, p))))[1] for p in v]]
hands = make("Hands", v, f, [[(0, 0)] * 3] * len(f), t, [MATS.index("body")] * len(f), w); bpy.ops.object.select_all(action="DESELECT"); bpy.context.view_layer.objects.active = hands; hands.select_set(True)
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.006); bpy.ops.object.mode_set(mode="OBJECT")
u = np.zeros(len(hands.data.loops) * 2); hands.data.uv_layers[0].data.foreach_get("uv", u); u = u.reshape(-1, 2); x0, x1, y0, y1 = RECT["hands"]; u = (u - u.min(0)) / np.ptp(u, axis=0) * [x1 - x0, y1 - y0] + [x0, y0]; hands.data.uv_layers[0].data.foreach_set("uv", u.ravel()); hbvh = bvh_of(v, f)

# =================================================================== parts
import build_parts
fullb = bvh_of(S, F[sel])
ctx = dict(fullb=fullb, P=P, NB=NB, BI=BI, B=B, T=T, HEAD=HEAD, hit=hit, inward=inward, skinw=skinw, abvh=abvh, bbvh=bbvh, hbvh=hbvh, topbvh=bvh_of(bV, [f for f, t in zip(bF, btag) if t == T["top"]]), FB=FB, face_near=face_near, along=along, rng=rng, EYE=EYE, scalpline=scalpline, bV=bV, bF=bF, bW=bW, btag=btag, SRC=SRC, pull=pull, body=body)
out = build_parts.build(ctx)
def obj(name, p, mat, K=None, W=None): return make(name, p.v, p.f, p.u, p.t, [MATS.index(mat)] * len(p.f), np.array(p.w) if W is None else W, K)
o_cloth = obj("Cloth", out["cloth"], "cloth"); o_hair = obj("Hair", out["hair"], "cards"); o_lens = obj("Lens", out["lens"], "lens")
fh = out["facehair"]; W_, K_ = ride(np.array(fh.v)); o_fh = obj("Jeff_facehair", fh, "cards", K_, W_)
# old lashes, halved; they carry the blink shapes
v, f, w, k = pull(SRC("Jeff_face_9")); v2, f2, _ = reduce(v, f, [0] * len(f), .75); kd = KDTree(len(v)); [kd.insert(Vector(tuple(map(float, p))), i) for i, p in enumerate(v)]; kd.balance(); ix = [kd.find(Vector(tuple(map(float, p))))[1] for p in v2]
x0, x1, y0, y1 = CARD["dark"]; o_l = make("Lash", v2, f2, [[((x0 + x1) / 2, (y0 + y1) / 2)] * 3] * len(f2), [T["lash"]] * len(f2), [MATS.index("cards")] * len(f2), w[ix], {n: d[ix] for n, d in k.items()})
# stain (seat patch + drips) and the shorts it sags with; hidden inside him at rest
stv, stf, stt, stu, stw, stk = out["stain"]
o_st = make("Jeff_stain", stv, stf, stu, stt, [MATS.index("poo")] * len(stf), stw, {"stain": stk})
v, f, w, k = pull(SRC("Jeff_25")); o_dr = make("Jeff_drool", v, f, [[(.5, .5)] * len(a) for a in f], [0] * len(f), [MATS.index("drool")] * len(f), w, k)
v, f, w, k = pull(SRC("Jeff_face_6")); o_bl = make("Blush", sculpt(v), f, [[(.5, .5)] * len(a) for a in f], [0] * len(f), [MATS.index("blush")] * len(f), w, k)
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name.startswith("Jeff_") and o.name.split("_")[1][:1].isdigit() or o.name.startswith(("Jeff_face_", "Jeff_stain_")): bpy.data.objects.remove(o)
def join(a, *bs):
    bpy.ops.object.select_all(action="DESELECT"); [b.select_set(True) for b in (a,) + bs]; bpy.context.view_layer.objects.active = a; bpy.ops.object.join(); return a
bpy.context.view_layer.objects.active = sk; m_ = sk.modifiers.new("d", "DECIMATE"); m_.ratio = .452; bpy.ops.object.modifier_apply(modifier="d"); sk.data.polygons.foreach_set("use_smooth", np.ones(len(sk.data.polygons), bool))          # triangles go where the relief is
def loosen(V, W):
    """hand part of the old weights to the new bones, by place, so skin, clothes and jewellery stay together"""
    W = W.copy(); x, y, z = V.T; ax = np.abs(x)
    def move(src, dst, m):
        for n in src: d = W[:, BI[n]] * m; W[:, BI[n]] -= d; W[:, BI[dst]] += d
    move(["chest"], "chest_up", ss(1.30, 1.46, z))
    for sf in (".L", ".R"):
        sd = (x > 0) if sf == ".L" else (x < 0)
        for a, b, q0, q1 in (("upperarm", "forearm", .80, .10), ("forearm", "hand", .25, .95), ("thigh", "shin", .80, .10), ("shin", "foot", .30, .95)): A_, B_ = HEAD[a + sf], HEAD[b + sf]; u = B_ - A_; move([a + sf], a + "_twist" + sf, ss(q0, q1, (V - A_) @ u / (u @ u)))
        move(["hips", "spine", "thigh" + sf, "thigh_twist" + sf], "glute" + sf, .86 * np.exp(-(((ax - .082) / .072) ** 2 + ((z - .893) / .066) ** 2)) * ss(.0, .06, y) * sd)
        move(["chest", "chest_up", "spine"], "pec" + sf, .65 * np.exp(-(((ax - .072) / .055) ** 2 + ((z - 1.365) / .050) ** 2)) * ss(-.02, -.08, y) * sd)
    return W
for o in (face, sk, hands, o_cloth, o_hair, o_lens, o_fh, o_l, o_st): V_, _, W_ = arrays(o); setw(o, loosen(V_, W_))
from collections import Counter
for o in (face, sk, hands, o_cloth, o_hair, o_fh, o_l):
    q = Counter()
    for p, a in zip(o.data.polygons, o.data.attributes["tag"].data): q[a.value] += len(p.vertices) - 2
    print("PART  tags", o.name, {k: q[v] for k, v in T.items() if q[v]})
# ambient occlusion per vertex, before joining
allo = [face, sk, hands, o_cloth, o_hair]; vv, ff_ = [], []
for o in allo: n = len(vv); vv += [v.co[:] for v in o.data.vertices]; ff_ += [[n + i for i in p.vertices] for p in o.data.polygons]
bvA = BVHTree.FromPolygons(vv, ff_); dirs = rng.normal(size=(28, 3)); dirs /= np.linalg.norm(dirs, axis=1, keepdims=True); dump = {}
for o in allo:
    me = o.data; me.calc_loop_triangles(); nv = len(me.vertices); no = np.array([v.normal[:] for v in me.vertices]); co = np.array([v.co[:] for v in me.vertices]); aoo = np.ones(nv)
    if o.name not in ("Hair",):
        for i in range(nv):
            d = dirs * np.sign(dirs @ no[i])[:, None]; w = np.maximum(d @ no[i], 0) * (.75 + .25 * d[:, 2]); p = Vector(co[i] + no[i] * .0025); a = 0
            for q, ww in zip(d, w): h = bvA.ray_cast(p, Vector(q), .20); a += ww if h[0] is None else ww * min(1, h[3] / .20) ** .7
            aoo[i] = a / w.sum()
    L = np.array([t.loops[:] for t in me.loop_triangles]); VI = np.array([t.vertices[:] for t in me.loop_triangles]); PI = np.array([t.polygon_index for t in me.loop_triangles]); u = np.zeros(len(me.loops) * 2); me.uv_layers[0].data.foreach_get("uv", u); tg = np.zeros(len(me.polygons), int); me.attributes["tag"].data.foreach_get("value", tg)
    k = o.name + "_"; dump.update({k + "uv": u.reshape(-1, 2)[L], k + "o": co[VI], k + "n": no[VI], k + "ao": aoo[VI], k + "tag": tg[PI]})
np.savez(OUT.replace(".blend", ".npz"), eye=np.array([EYE["L"], EYE["R"]]), wrist=body.J["wrist"], elbow=body.J["elbow"], shoulder=body.J["shoulder"], **dump)
join(sk, hands, o_cloth, o_hair, o_lens); join(o_fh, o_l, o_bl)
tot = 0
for o in (face, sk, o_fh, o_st, o_dr):
    o.parent = ao; m = o.modifiers.new("Armature", "ARMATURE"); m.object = ao; m_ = np.zeros(len(o.data.polygons), int); o.data.attributes["mat"].data.foreach_get("value", m_); n = np.array([len(p.vertices) - 2 for p in o.data.polygons]); tot += n.sum()
    print("PART", o.name, "tris", n.sum(), "verts", len(o.data.vertices), "shapes", len(o.data.shape_keys.key_blocks) - 1 if o.data.shape_keys else 0, {MATS[i]: int(n[m_ == i].sum()) for i in np.unique(m_)})
uq = uvb.reshape(-1, 2); print("body uv in the hands rect:", int(((uq[:, 0] > RECT["hands"][0]) & (uq[:, 1] > RECT["hands"][2]) & (uq[:, 1] < RECT["hands"][3])).sum()))
print("TOTAL TRIS", tot); bpy.ops.wm.save_as_mainfile(filepath=OUT)

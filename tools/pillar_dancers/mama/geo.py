"""Stage 1 - geometry, weights, rig, face shapes.  blender -b --factory-startup -P geo.py -- OUT.blend
One continuous skin on MakeHuman's quad topology (every vert is a source vert or a cut on a source edge, so weights, UVs and
face shapes are exact). Bandeau, shorts and scalp hair are cut from the body's own surface."""
import bpy, bmesh, sys, os, math, json
import numpy as np
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh, shape, face
OUT = sys.argv[sys.argv.index("--") + 1]
SOLE = 0.085
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))

# ------------------------------------------------------------------ base + caricature
V, VT, F, FT, G = mh.load_base()
S0 = shape.shaped(V) * 1.05
S0[:, 2] += .075 - S0[np.unique(F[G == "body"])][:, 2].min()          # ORIG frame: painting + region maths use these coordinates
_t = np.unique(F[np.isin(G, ["helper-upper-teeth", "helper-lower-teeth"])]); S0[_t] += [0, -.0065, 0]; S0[np.unique(F[G == "helper-upper-teeth"])] += [0, 0, -.0050]; _l = np.unique(F[G == "helper-lower-teeth"]); S0[_l] = S0[_l] * [.88, 1, 1] + [0, .0025, .0005]; S0[np.unique(F[G == "helper-tongue"])] += [0, -.004, 0]     # behind the fuller lips
NECK = np.array([0, -.02, 1.53])
BELLY = np.array([0, -.09, 1.06])


def carica(P):
    P = P.copy()
    b = P - BELLY; r = np.linalg.norm(b * [1.0, .8, 1.0], axis=1)
    w = (1 - ss(.06, .24, r)) * ss(-.02, -.16, P[:, 1] + 0) * (np.abs(P[:, 0]) < .24)
    d = b / np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-6)
    P += d * (w * .062)[:, None] * [1.0, 1.25, .75]                                  # bigger baby belly
    hw = ss(1.50, 1.60, P[:, 2])[:, None]
    P = P + hw * (P - NECK) * .135                                                   # slightly big head: reads on a stage
    P[:, 2] += SOLE - .075
    return P


S = carica(S0)
bones, W = mh.rig()
units = face.shapes(len(V))                                                          # name -> delta in S0 frame
face_d = {k: carica(S0 + d) - S for k, d in units.items()}

bpy.ops.wm.read_factory_settings(use_empty=True)
col = bpy.context.scene.collection

# ------------------------------------------------------------------ armature
arm = bpy.data.armatures.new("MamaRig"); ao = bpy.data.objects.new("MamaRig", arm); col.objects.link(ao)
bpy.context.view_layer.objects.active = ao
bpy.ops.object.mode_set(mode="EDIT")
def jpt(d):
    if d.get("cube_name"): return Vector(S[np.unique(F[G == d["cube_name"]])].mean(0))
    if d.get("vertex_index") is not None: return Vector(S[d["vertex_index"]])
    if d.get("vertex_indices"): return Vector(S[d["vertex_indices"]].mean(0))
    raise KeyError(d)
order = []
def addb(n):
    if n in order: return
    p = bones[n]["parent"]
    if p: addb(p)
    order.append(n)
for n in bones: addb(n)
for n in order:
    if n.startswith("ball"): continue
    b = arm.edit_bones.new(n); d = bones[n]
    if n == "Root": b.head, b.tail = (0, 0, 0), (0, .2, 0)
    else:
        b.head, b.tail = jpt(d["head"]), jpt(d["tail"])
        if (b.tail - b.head).length < .01: b.tail = b.head + Vector((0, -.05, 0))
        b.roll = d.get("roll", 0)
    if d["parent"]: b.parent = arm.edit_bones[d["parent"]]
def xb(n, h, t, p):
    b = arm.edit_bones.new(n); b.head, b.tail = Vector(h), Vector(t); b.parent = arm.edit_bones[p]; return b
def cz(p): return carica(np.array([p], float))[0]
for s, sx in (("l", 1), ("r", -1)):
    e = S[np.unique(F[G == "helper-%s-eye" % s])].mean(0)
    xb("eye_" + s, e, e + [0, -.04, 0], "head")
    xb("butt_" + s, cz((sx * .09, .0, .93)), cz((sx * .10, .12, .90)), "pelvis")
    xb("earring_" + s, cz((sx * .092, -.040, 1.612)), cz((sx * .094, -.040, 1.53)), "head")
    xb("strand_" + s, cz((sx * .080, -.115, 1.715)), cz((sx * .092, -.115, 1.55)), "head")
xb("belly", BELLY + [0, .02, SOLE - .075], BELLY + [0, -.22, SOLE - .075], "spine_01")
PT = [cz(p) for p in ((0, .050, 1.752), (0, .110, 1.800), (0, .165, 1.700), (0, .180, 1.560), (0, .165, 1.400), (0, .150, 1.260))]
pp = "head"
for i in range(5):
    xb("ponytail_%d" % (i + 1), PT[i], PT[i + 1], pp); pp = "ponytail_%d" % (i + 1)
bpy.ops.object.mode_set(mode="OBJECT")
HEAD = {b.name: np.array(b.head_local) for b in arm.bones}

# ------------------------------------------------------------------ weights (dense, then sparse)
BN = [b.name for b in arm.bones]; BI = {n: i for i, n in enumerate(BN)}
WM = np.zeros((len(V), len(BN)))
for n, l in W.items():
    t = BI["foot_" + n[-1]] if n.startswith("ball") else BI[n]
    for i, w in l: WM[int(i), t] += w
hm = np.isin(np.arange(len(V)), np.unique(F[np.isin(G, ["helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue"])]))
WM[hm] = 0; WM[hm, BI["head"]] = 1
for s in "lr": i = np.unique(F[G == "helper-%s-eye" % s]); WM[i] = 0; WM[i, BI["eye_" + s]] = 1
def steal(bone, w, frm):
    """bone takes the share w of what the bones in `frm` hold"""
    idx = [BI[n] for n in frm]; t = WM[:, idx].sum(1) * w
    WM[:, idx] *= (1 - w)[:, None]; WM[:, BI[bone]] += t
q = (S0 - (BELLY + [0, -.05, 0])) / [.19, .22, .20]
steal("belly", .92 * (1 - ss(.35, 1.05, np.linalg.norm(q, axis=1))) * ss(.02, -.07, S0[:, 1]), ["spine_01", "spine_02", "spine_03", "pelvis", "thigh_l", "thigh_r"])
for s, sx in (("l", 1), ("r", -1)):
    q = (S0 - [sx * .105, .075, .90]) / [.12, .10, .13]
    steal("butt_" + s, .75 * (1 - ss(.3, 1.05, np.linalg.norm(q, axis=1))), ["pelvis", "thigh_l", "thigh_r"])
WM /= np.maximum(WM.sum(1, keepdims=True), 1e-9)

# ------------------------------------------------------------------ mesh container
def make(name, verts, faces, uvs, tags, orig, wts, shapes=None):
    """verts (n,3); faces list; uvs per loop; tags per face (int); orig (n,3) paint coordinates; wts (n,bones)"""
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], [list(map(int, f)) for f in faces])
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    u = me.uv_layers.new(name="UVMap"); u.data.foreach_set("uv", np.concatenate([np.asarray(x, float).reshape(-1, 2) for x in uvs]).ravel())
    a = me.attributes.new("tag", "INT", "FACE"); a.data.foreach_set("value", np.asarray(tags, int))
    a = me.attributes.new("orig", "FLOAT_VECTOR", "POINT"); a.data.foreach_set("vector", np.asarray(orig, float).ravel())
    g = [o.vertex_groups.new(name=n) for n in BN]
    for i in range(len(verts)):
        for j in np.nonzero(wts[i] > 1e-3)[0]: g[j].add([i], float(wts[i, j]), "REPLACE")
    if shapes:
        o.shape_key_add(name="Basis")
        for k, d in shapes.items():
            kb = o.shape_key_add(name=k); kb.value = 0.0; kb.data.foreach_set("co", (np.asarray(verts) + d).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    return o

TAGS = ["skin", "bra", "shorts", "scalp", "mouth", "socket", "eye", "teeth", "tongue", "lash", "hair", "scrunchie", "gold", "silver", "black", "nail", "boot", "sole", "bootwhite", "bootgreen", "gps", "led", "gem", "belt", "liner", "led2"]
T = {n: i for i, n in enumerate(TAGS)}

# ------------------------------------------------------------------ skin
grp = np.isin(G, ["body", "helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue"])
fi = np.nonzero(grp)[0]
c0 = S0[F[fi]].mean(1)
uvc = VT[FT[fi]].mean(1)
drop = (G[fi] == "body") & (c0[:, 2] < .235) & (np.abs(c0[:, 0]) < .3)                # inside the boots
drop |= (G[fi] == "body") & (uvc[:, 0] < .16) & (uvc[:, 1] > .54) & (uvc[:, 1] < .64) & (c0[:, 2] > 1.6) & (c0[:, 1] > -.1215)      # back of the eye sockets
fi, c0, uvc = fi[~drop], c0[~drop], uvc[~drop]
tag = np.zeros(len(fi), int); mat = np.zeros(len(fi), int)                            # mat 0 body, 1 head
body = G[fi] == "body"
def inr(x0, x1, y0, y1): return body & (uvc[:, 0] > x0) & (uvc[:, 0] < x1) & (uvc[:, 1] > y0) & (uvc[:, 1] < y1)
isl_head = inr(.63, 1, .147, .83) & (c0[:, 2] > 1.5); isl_mouth = inr(.755, .925, .0, .146) & (c0[:, 2] > 1.5)
isl_sr = inr(.0, .085, .54, .64) & (c0[:, 2] > 1.6); isl_sl = inr(.085, .16, .54, .64) & (c0[:, 2] > 1.6)
tag[isl_mouth] = T["mouth"]; tag[isl_sr | isl_sl] = T["socket"]
for g, t in (("helper-l-eye", "eye"), ("helper-r-eye", "eye"), ("helper-upper-teeth", "teeth"), ("helper-lower-teeth", "teeth"), ("helper-tongue", "tongue")): tag[G[fi] == g] = T[t]
mat[isl_head | isl_mouth | isl_sr | isl_sl | ~body] = 1
uv = VT[FT[fi]].copy()
def remap(m, src, dst):
    a = uv[m]; a[..., 0] = dst[0] + (a[..., 0] - src[0]) / (src[1] - src[0]) * (dst[1] - dst[0]); a[..., 1] = dst[2] + (a[..., 1] - src[2]) / (src[3] - src[2]) * (dst[3] - dst[2]); uv[m] = a
bb = lambda m: (uv[m][..., 0].min(), uv[m][..., 0].max(), uv[m][..., 1].min(), uv[m][..., 1].max())
remap(isl_head, bb(isl_head), (.005, .525, .005, .995))
remap(isl_mouth, bb(isl_mouth), (.54, .70, .86, .99)); remap(isl_sr, bb(isl_sr), (.71, .77, .92, .99)); remap(isl_sl, bb(isl_sl), (.78, .84, .92, .99))
for g, x in (("helper-r-eye", .54), ("helper-l-eye", .67)):                           # eyes: planar from the front, so the iris is sharp
    m = G[fi] == g; p = S0[F[fi[m]]]; c = S0[np.unique(F[G == g])].mean(0); r = .0168
    uv[m] = np.stack([x + .06 + (p[..., 0] - c[0]) / r * .055, .79 + (p[..., 2] - c[2]) / r * .055], -1)
for g, r in (("helper-upper-teeth", (.71, .77, .85, .875)), ("helper-lower-teeth", (.71, .77, .88, .91)), ("helper-tongue", (.78, .84, .85, .91))):
    m = G[fi] == g; remap(m, bb(m), r)
hands = np.abs(c0[:, 0]) > .395
used = np.unique(F[fi]); inv = -np.ones(len(V), int); inv[used] = np.arange(len(used))
sk = make("Skin", S[used], inv[F[fi]], uv, tag, S0[used], WM[used], {k: d[used] for k, d in face_d.items()})
a = sk.data.attributes.new("mat", "INT", "FACE"); a.data.foreach_set("value", mat)
def mag(n): return np.linalg.norm(mh.target(n), axis=1)
lip = np.maximum(mag("mouth/mouth-upperlip-volume-incr"), mag("mouth/mouth-lowerlip-volume-incr"))
blk = mh.target(face.U + "eye-left-closure") + mh.target(face.U + "eye-right-closure")
for n, x in (("m_lip", lip), ("m_lid", np.maximum(0, -blk[:, 2]))):
    a = sk.data.attributes.new(n, "FLOAT", "POINT"); a.data.foreach_set("value", x[used])

bm = bmesh.new(); bm.from_mesh(sk.data)
L_tag = bm.faces.layers.int["tag"]; L_mat = bm.faces.layers.int["mat"]; L_o = bm.verts.layers.float_vector["orig"]
SHL = list(bm.verts.layers.shape.values())
DL = bm.verts.layers.deform.verify(); VGI = {g.name: g.index for g in sk.vertex_groups}
ARMV = [VGI[n + "_" + s] for n in ("upperarm", "lowerarm", "hand") for s in "lr"]
def move(v, d):
    v.co += d
    for l in SHL: v[l] = v[l] + d
def hand_reduce():
    """fingers are over-dense for a dancer: one un-subdivide on each hand, outside the wrist seam"""
    ul = bm.loops.layers.uv["UVMap"]; near = [v for v in bm.verts if abs(v[L_o].x) > .43]
    us = lambda v: len({(round(l[ul].uv.x, 5), round(l[ul].uv.y, 5)) for l in v.link_loops}) > 1
    vs = [v for v in near if not us(v)]
    bmesh.ops.unsubdivide(bm, verts=vs, iterations=1)
def cut(field, faces_ok):
    """split faces along field == 0"""
    fs = {f for f in bm.faces if faces_ok(f)}
    val = {v: field(v[L_o]) for f in fs for v in f.verts}
    for v in val:
        if abs(val[v]) < 1e-5: val[v] = 0.0
    es = {e for f in fs for e in f.edges}; new = set()
    for e in list(es):
        a, b = e.verts
        if val[a] * val[b] < 0:
            t = val[a] / (val[a] - val[b])
            if t < .12: val[a] = 0.0
            elif t > .88: val[b] = 0.0
    for e in list(es):
        a, b = e.verts
        if val[a] * val[b] < 0:
            t = val[a] / (val[a] - val[b]); _, n = bmesh.utils.edge_split(e, a, t); val[n] = 0.0
    for f in list({f for v in val for f in v.link_faces}):
        z = [v for v in f.verts if val.get(v, 1) == 0.0]
        if len(z) == 2 and not any(set(e.verts) == set(z) for e in f.edges):
            bmesh.utils.face_split(f, z[0], z[1])
    return val
def torso(f):
    return f[L_mat] == 0 and all(sum(v[DL].get(i, 0) for i in ARMV) < .55 for v in f.verts) and all(abs(v[L_o].x) < .30 for v in f.verts)
def ctr(f):
    s = Vector((0, 0, 0))
    for v in f.verts: s += v[L_o]
    return s / len(f.verts)
# --- outfit lines (ORIG coordinates)
def bra_top(p): return 1.352 - .020 * math.exp(-(p.x / .028) ** 2) * (p.y < 0) + (lambda k: .012 * math.exp(-((abs(p.x) - .075) / .045) ** 2) * k - .010 * (1 - k))(float(ss(-.012, -.055, p.y)))
def bra_bot(p): return 1.168 + .057 * float(ss(-.075, .045, p.y))      # one smooth line round the body: a step here tore open when she bent
f_bra = lambda p: min(bra_top(p) - p.z, p.z - bra_bot(p))
def waist(p): return .985 + .045 * ss(-.10, .06, p.y) - .055 * ss(-.05, -.16, p.y)
def hem(p): return .762 - .022 * ss(.0, .09, p.y) + .022 * ss(.12, .24, abs(p.x))
f_sh = lambda p: min(waist(p) - p.z, p.z - hem(p))
hand_reduce()
for fld, t, off, cuff in ((f_bra, "bra", .0055, .011), (f_sh, "shorts", .0085, .016)):
    cut(fld, torso); cut(lambda p: fld(p) - cuff, torso)
    reg = [f for f in bm.faces if torso(f) and fld(ctr(f)) > 0]
    for f in reg: f[L_tag] = T[t]
    bm.normal_update(); bset = set(reg)
    inner = {v for f in reg for v in f.verts}; edge = {v for v in inner if any(f not in bset for f in v.link_faces)}
    it = [v for v in inner if v not in edge]
    for _ in range(30 if t == "bra" else 12):                                          # cloth bridges cleavage and creases
        nw = {}
        for v in it:
            s = Vector((0, 0, 0))
            for e in v.link_edges: s += e.other_vert(v).co
            nw[v] = s / len(v.link_edges) - v.co
        for v, d in nw.items():
            n = v.normal; move(v, d * .35 + n * max(0.0, d.dot(n)) * .45)
    if t == "bra":                                                                     # lined cup: a plain round front
        tips = [min((v for v in it if v[L_o].x * sx_ > .03 and v[L_o].z > 1.235), key=lambda v: v[L_o].y)[L_o].copy() for sx_ in (1, -1)]
        ap = [v for v in it if min((v[L_o] - q_).length for q_ in tips) < .085]
        for _ in range(45):
            nw = {v: sum((e.other_vert(v).co for e in v.link_edges), Vector((0, 0, 0))) / len(v.link_edges) - v.co for v in ap}
            for v, d in nw.items(): move(v, d * .6)
        bm.normal_update(); fr_ = [v for v in inner if v.normal.y < -.1]; Q_ = np.array([v.co[:] for v in fr_]); new = {}      # the cloth spans the cup: a local quadric per vertex, so no bump under 3 cm survives
        for v, c_ in zip(fr_, Q_):
            d_ = Q_[:, [0, 2]] - c_[[0, 2]]; w_ = np.exp(-(d_ ** 2).sum(1) / .046 ** 2); m_ = w_ > .01
            B_ = np.c_[np.ones(m_.sum()), d_[m_], d_[m_] ** 2, d_[m_, 0] * d_[m_, 1]] * w_[m_, None] ** .5; new[v] = np.linalg.lstsq(B_, Q_[m_, 1] * w_[m_] ** .5, rcond=None)[0][0]
        for v in fr_: move(v, Vector((0, (new[v] - v.co.y) * float(ss(.1, .45, -v.normal.y)) * (0 if v in edge else 1), 0)))
    for _ in range(4):                                                                 # iron the cut line itself
        nw = {}
        for v in edge:
            nb_ = [e.other_vert(v) for e in v.link_edges if e.other_vert(v) in edge and any(f not in bset for f in e.link_faces) and any(f in bset for f in e.link_faces)]
            if len(nb_) == 2: nw[v] = (nb_[0].co + nb_[1].co) / 2 - v.co
        for v, d in nw.items(): move(v, d * .5)
    if t == "bra":                                                                     # cup hem tucks back under the bust
        for v in inner:
            p = v[L_o]; k = float(ss(.040, .0, p.z - bra_bot(p))) * float(ss(-.05, -.09, p.y))
            if k > 0: move(v, Vector((-p.x * .05, .010, .002)) * k)
    r = bmesh.ops.split(bm, geom=list(reg))
    reg = [g for g in r["geom"] if isinstance(g, bmesh.types.BMFace)]; bm.normal_update()
    vs = {v for f in reg for v in f.verts}; be = [e for f in reg for e in f.edges if len(e.link_faces) == 1]; be = list(set(be))
    kd = {}
    nn = {v: v.normal.copy() for v in vs}
    for v in vs:
        d = fld(v[L_o]); k = off + (.0035 if d < cuff * 1.05 else 0)
        move(v, nn[v] * k)
    ex = bmesh.ops.extrude_edge_only(bm, edges=be)
    done = set()
    for g in ex["geom"]:
        if isinstance(g, bmesh.types.BMVert):
            src = min((e.other_vert(g) for e in g.link_edges), key=lambda q: (q.co - g.co).length)
            move(g, -nn.get(src, Vector((0, 0, 0))) * (off + .0065))
    for g in ex["geom"]:
        if isinstance(g, bmesh.types.BMFace): g[L_tag] = T[t]; g[L_mat] = 0
# --- scalp hair: same faces, lifted off the skull
def hairline(p):
    x, y, z = p; a = abs(math.degrees(math.atan2(x, -(y + .045))))
    zl = np.interp(a, [0, 25, 45, 60, 75, 88, 105, 125, 150, 180], [1.722, 1.719, 1.706, 1.690, 1.655, 1.640, 1.645, 1.600, 1.570, 1.562])
    return z - zl
EAR = lambda p: abs(p.x) > .0705 and -.075 < p.y < .012 and 1.595 < p.z < 1.672
bm.normal_update(); mv = []
for v in bm.verts:
    p = v[L_o]
    if p.z > 1.55 and all(f[L_mat] == 1 and f[L_tag] == 0 for f in v.link_faces) and not EAR(p):
        mv.append((v, v.normal * (.013 * float(ss(-.004, .022, hairline(p))) + .010 * float(ss(1.72, 1.77, p.z)))))
for v, d in mv: move(v, d)
for f in bm.faces:
    if f[L_mat] == 1 and f[L_tag] == 0 and hairline(ctr(f)) > 0 and not EAR(ctr(f)): f[L_tag] = T["scalp"]
# --- hidden faces: skin deep in the eye sockets and the back of the mouth stay (they are seen when she sings); nothing else hides
bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if False], dist=0)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bm.to_mesh(sk.data); bm.free()

# ------------------------------------------------------------------ parts builder (hair, jewellery, boots)
import parts
objs = [sk] + parts.build(dict(make=make, T=T, BI=BI, BN=BN, S=S, S0=S0, F=F, G=G, HEAD=HEAD, cz=cz, carica=carica, WM=WM, face_d=face_d, PT=PT, ss=ss, sk=sk, SOLE=SOLE))
tot = 0
for o in objs:
    m = o.modifiers.new("Armature", "ARMATURE"); m.object = ao; o.parent = ao
    n = sum(len(p.vertices) - 2 for p in o.data.polygons); tot += n
    print("PART", o.name, "tris", n, "quads", sum(len(p.vertices) == 4 for p in o.data.polygons), "/", len(o.data.polygons))
tg = np.zeros(len(sk.data.polygons), int); sk.data.attributes["tag"].data.foreach_get("value", tg)
print("skin tags", {TAGS[k]: int((tg == k).sum()) for k in np.unique(tg)})
print("TOTAL TRIS", tot, "bones", len(BN))
# ------------------------------------------------------------------ paint data: what tex.py needs per triangle
from mathutils.bvhtree import BVHTree
bpy.context.view_layer.update(); vv, ff = [], []
for o in objs:
    if o.name == "Lashes": continue
    n = len(vv); vv += [v.co[:] for v in o.data.vertices]; ff += [[n + i for i in p.vertices] for p in o.data.polygons]
bv = BVHTree.FromPolygons(vv, ff); rng = np.random.default_rng(1); dirs = rng.normal(size=(40, 3)); dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
dump = {}
for o in objs:
    me = o.data; me.calc_loop_triangles(); nv = len(me.vertices); no = np.array([v.normal[:] for v in me.vertices]); co = np.array([v.co[:] for v in me.vertices]); aoo = np.ones(nv)
    if o.name != "Lashes":
        for i in range(nv):
            if o.name == "Hair" and i % 1: continue
            d = dirs * np.sign(dirs @ no[i])[:, None]; w = np.maximum(d @ no[i], 0) * (.75 + .25 * d[:, 2]); p = Vector(co[i] + no[i] * .0025); a_ = 0
            for q, ww in zip(d, w):
                h = bv.ray_cast(p, Vector(q), .22)
                if h[0] is None: a_ += ww
                else: a_ += ww * min(1, h[3] / .22) ** .7
            aoo[i] = a_ / w.sum()
    lt = me.loop_triangles; L = np.array([t.loops[:] for t in lt]); VI = np.array([t.vertices[:] for t in lt]); PI = np.array([t.polygon_index for t in lt])
    uvv = np.zeros(len(me.loops) * 2); me.uv_layers["UVMap"].data.foreach_get("uv", uvv); uvv = uvv.reshape(-1, 2)
    def pa(n, k, w=1):
        x = np.zeros(k * w); me.attributes[n].data.foreach_get("vector" if w == 3 else "value", x); return x.reshape(-1, w) if w > 1 else x
    k = o.name + "_"; og = pa("orig", nv, 3)
    dump.update({k + "uv": uvv[L], k + "o": og[VI], k + "p": co[VI], k + "n": no[VI], k + "ao": aoo[VI], k + "tag": pa("tag", len(me.polygons))[PI]})
    if o.name == "Skin": dump.update({"Skin_mat": pa("mat", len(me.polygons))[PI], "Skin_lip": pa("m_lip", nv)[VI], "Skin_lid": pa("m_lid", nv)[VI]})
dump["eye"] = np.array([S0[np.unique(F[G == "helper-%s-eye" % s])].mean(0) for s in "lr"])
dump["arm"] = np.array([[S0[np.unique(F[G == "joint-%s-%s" % (s, j)])].mean(0) for j in ("shoulder", "elbow", "hand")] for s in "lr"])
dump["navel"] = np.array(S0[np.unique(F[G == "body"])][np.argmin(np.linalg.norm(S0[np.unique(F[G == "body"])] - [0, -.25, 1.05], axis=1))])
np.savez(OUT.replace(".blend", ".npz"), TAGS=np.array(TAGS), **dump)
bpy.context.scene["TAGS"] = json.dumps(TAGS)
bpy.ops.wm.save_as_mainfile(filepath=OUT)

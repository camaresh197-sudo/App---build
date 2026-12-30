"""Stage 1 - the boy: body, skeleton (boy and cat in one), clothes, gear, hair, weights, face shapes.
blender -b --factory-startup -P geo.py -- OUT.blend [CAT.npz]
Skin and clothes come from MakeHuman's own quads (weights and face shapes stay exact). The T-shirt is draped by Blender's cloth simulation."""
import bpy, bmesh, sys, os, math, json
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import man_shape, man_face, mh
ss = man_shape.ss; A_ = sys.argv[sys.argv.index("--") + 1:]; OUT = A_[0]; SOLE = .030

# ------------------------------------------------------------------ body
V, VT, F, FT, G = mh.load_base(); S0 = man_shape.shaped(V); S0[:, 2] -= S0[np.unique(F[G == "body"])][:, 2].min()
WARP = man_shape.Warp(S0, F, G); UP = np.array([0, 0, SOLE])
t_ = np.unique(F[np.isin(G, ["helper-upper-teeth", "helper-lower-teeth", "helper-tongue"])]); S0[t_] += [0, .0035, 0]
S = WARP(S0) + UP; face_d = {k: WARP(S0 + d) + UP - S for k, d in man_face.shapes(S0, ss).items()}
if os.environ.get("MAN_HEAD"):                       # the head fitted to his pictures (bare.py save): same vertices, blended in at the collar
    fit_ = np.load(os.environ["MAN_HEAD"])["S"] + UP; k_ = ss(1.405 + SOLE, 1.445 + SOLE, S[:, 2]) * (np.abs(S[:, 0]) < .15); S = S * (1 - k_[:, None]) + fit_ * k_[:, None]; print("HEAD from", os.environ["MAN_HEAD"], int((k_ > 0).sum()), "points")
J = lambda g, X=S: X[np.unique(F[G == g])].mean(0)
bones, W = mh.rig("game_engine")
bpy.ops.wm.read_factory_settings(use_empty=True); col = bpy.context.scene.collection

# ------------------------------------------------------------------ skeleton: Jake's names and tree
arm = bpy.data.armatures.new("DuoRig"); ao = bpy.data.objects.new("DuoRig", arm); col.objects.link(ao); bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode="EDIT")
def jpt(d):
    if d.get("cube_name"): return Vector(J(d["cube_name"]))
    if d.get("vertex_index") is not None: return Vector(S[d["vertex_index"]])
    return Vector(S[d["vertex_indices"]].mean(0))
order = []
def addb(n):
    if n in order: return
    if bones[n]["parent"]: addb(bones[n]["parent"])
    order.append(n)
for n in bones: addb(n)
for n in order:
    b = arm.edit_bones.new(n); d = bones[n]
    if n == "Root": b.head, b.tail = (0, 0, 0), (0, .2, 0)
    else:
        b.head, b.tail = jpt(d["head"]), jpt(d["tail"])
        if (b.tail - b.head).length < .01: b.tail = b.head + Vector((0, -.05, 0))
        b.roll = d.get("roll", 0)
    if d["parent"]: b.parent = arm.edit_bones[d["parent"]]
def xb(n, h, t, p):
    b = arm.edit_bones.new(n); b.head, b.tail = Vector([float(x) for x in h]), Vector([float(x) for x in t]); b.parent = arm.edit_bones[p]; return b
HC = J("joint-head"); HT = S[np.unique(F[G == "body"])][:, 2].max(); MO = WARP(WARP.mouth[None])[0] + UP
for s, sx in (("l", 1), ("r", -1)):
    e = J("helper-%s-eye" % s); xb("eye_" + s, e, e + [0, -.04, 0], "head")
    for a, b, n in (("upperarm", "lowerarm", "upperarm_twist"), ("lowerarm", "hand", "forearm_twist"), ("thigh", "calf", "thigh_twist"), ("calf", "foot", "calf_twist")):
        h, t = arm.edit_bones[a + "_" + s].head, arm.edit_bones[b + "_" + s].head; m = (h + t) / 2; q = xb(n + "_" + s, m, m + (t - h) * .3, a + "_" + s); q.roll = arm.edit_bones[a + "_" + s].roll
    c = J("joint-%s-upper-leg" % s); xb("glute_" + s, c + [0, .04, -.02], c + [0, .13, -.04], "pelvis"); c = J("joint-spine-2"); xb("pec_" + s, [sx * .07, -.05, 1.27 + SOLE], [sx * .08, -.13, 1.26 + SOLE], "spine_03")
    xb("hair_" + s, [sx * .070, HC[1], HC[2] + .09], [sx * .115, HC[1], HC[2] + .02], "head"); xb("sleeve_" + s, *[Vector(np.array(arm.edit_bones["upperarm_" + s].head) * (1 - k) + np.array(arm.edit_bones["lowerarm_" + s].head) * k) for k in (.45, .80)], "upperarm_" + s)
sp3 = arm.edit_bones["spine_03"]; xb("belly", [0, -.03, 1.03 + SOLE], [0, -.13, 1.03 + SOLE], "spine_01"); xb("chest_up", (np.array(sp3.head) + np.array(sp3.tail)) / 2, np.array(sp3.tail), "spine_03")
for s in "lr": arm.edit_bones["pec_" + s].parent = arm.edit_bones["chest_up"]
jw = np.array([0, HC[1] - .012, MO[2] + .022]); xb("jaw", jw, [0, MO[1] + .008, MO[2] - .030], "head"); tg = [J("joint-tongue-%d" % i) for i in (1, 2, 3, 4)]
for i in range(3): xb("tongue_%d" % (i + 1), tg[i], tg[i + 1], "tongue_%d" % i if i else "jaw")
xb("hair_front", [0, HC[1] - .07, HT + .01], [0, MO[1] + .02, HC[2] + .07], "head"); xb("hair_back", [0, HC[1] + .09, HC[2] + .07], [0, HC[1] + .11, HC[2] - .05], "head"); xb("hair_top", [0, HC[1], HT - .01], [0, HC[1] + .01, HT + .07], "head")
xb("prop_phones", [0, HC[1] + .005, HT + .01], [0, HC[1] + .005, HT + .06], "head")
xb("prop_backpack", [0, .10, 1.36 + SOLE], [0, .13, 1.18 + SOLE], "spine_03"); xb("prop_backpack_low", [0, .13, 1.18 + SOLE], [0, .14, .98 + SOLE], "prop_backpack"); xb("shirt_front", [0, -.10, 1.06 + SOLE], [0, -.115, .88 + SOLE], "spine_01"); xb("shirt_back", [0, .09, 1.06 + SOLE], [0, .11, .88 + SOLE], "spine_01")
CAT = dict(np.load(A_[1], allow_pickle=True)) if len(A_) > 1 else None
CATP = np.array([.52, .02, 0])                       # she stands at his left side
if CAT is not None:
    for n, p, h, t, r in zip(CAT["bn"], CAT["bp"], CAT["bh"], CAT["bt"], CAT["br"]): b = xb(str(n), h + CATP, t + CATP, str(p)); b.roll = float(r)
bpy.ops.object.mode_set(mode="OBJECT"); HEAD = {b.name: np.array(b.head_local) for b in arm.bones}; TAIL = {b.name: np.array(b.tail_local) for b in arm.bones}

# ------------------------------------------------------------------ weights
BN = [b.name for b in arm.bones]; BI = {n: i for i, n in enumerate(BN)}; WM = np.zeros((len(V), len(BN)))
for n, l in W.items():
    for i, w in l: WM[int(i), BI[n]] += w
hm = np.unique(F[np.isin(G, ["helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue"])]); WM[hm] = 0; WM[hm, BI["head"]] = 1
for s in "lr": i = np.unique(F[G == "helper-%s-eye" % s]); WM[i] = 0; WM[i, BI["eye_" + s]] = 1
def steal(bone, w, frm):
    idx = [BI[n] for n in frm]; t = WM[:, idx].sum(1) * w; WM[:, idx] *= (1 - w)[:, None]; WM[:, BI[bone]] += t
def along(a, b): d = HEAD[b] - HEAD[a]; return ((S - HEAD[a]) @ d) / (d @ d)
x, y, z = S.T; g3 = lambda c, r: 1 - ss(.35, 1.05, np.linalg.norm((S - c) / r, axis=1))
for s, sx in (("l", 1), ("r", -1)):
    steal("upperarm_twist_" + s, .75 * (1 - ss(.05, .75, along("upperarm_" + s, "lowerarm_" + s))), ["upperarm_" + s]); steal("forearm_twist_" + s, .85 * ss(.25, 1.0, along("lowerarm_" + s, "hand_" + s)), ["lowerarm_" + s])
    steal("thigh_twist_" + s, .7 * (1 - ss(.05, .75, along("thigh_" + s, "calf_" + s))), ["thigh_" + s]); steal("calf_twist_" + s, .7 * ss(.3, 1.0, along("calf_" + s, "foot_" + s)), ["calf_" + s])
    steal("glute_" + s, .55 * g3(HEAD["glute_" + s] + [0, .05, 0], [.11, .10, .12]), ["pelvis", "thigh_" + s, "thigh_twist_" + s]); steal("pec_" + s, .45 * g3(HEAD["pec_" + s] + [0, -.04, 0], [.09, .08, .08]), ["spine_03", "spine_02"])
steal("belly", .5 * g3(HEAD["belly"] + [0, -.06, 0], [.14, .10, .13]), ["spine_01", "spine_02", "pelvis"]); steal("chest_up", .8 * ss(1.28 + SOLE, 1.38 + SOLE, z), ["spine_03"])
jaw = ss(MO[2] + .0012, MO[2] - .0045, z) * ss(HC[1] - .005, HC[1] - .050, y) * ss(MO[2] - .072, MO[2] - .046, z); steal("jaw", jaw, ["head", "neck_01"])
i = np.unique(F[G == "helper-lower-teeth"]); WM[i] = 0; WM[i, BI["jaw"]] = 1; i = np.unique(F[G == "helper-tongue"]); WM[i] = 0; q = ((S[i] - tg[0]) @ (tg[3] - tg[0])) / ((tg[3] - tg[0]) @ (tg[3] - tg[0]))
for k in range(3): WM[i, BI["tongue_%d" % (k + 1)]] = np.maximum(0, 1 - np.abs(np.clip(q * 3 - .5, 0, 2) - k))
WM /= np.maximum(WM.sum(1, keepdims=True), 1e-9)

# ------------------------------------------------------------------ mesh container
TAGS = "skin sock mouth socket eye teeth tongue shirt collar jeans hair scalp cbeard cbrow clash upper midwhite midblue sole lining tonguef lace bag bagback piping ziptape zip metal strap pocketlow pocketup mesh web buckle phone phonepad phonetrim phoneband cat cateye catmouth catteeth cattongue catlid catnose catclaw cfur cwhisker".split(); T = {n: i for i, n in enumerate(TAGS)}
def make(name, verts, faces, uvs, tags, orig, wts, shapes=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in verts], [], [list(map(int, f)) for f in faces]); o = bpy.data.objects.new(name, me); col.objects.link(o)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.concatenate([np.asarray(q, float).reshape(-1, 2) for q in uvs]).ravel())
    me.attributes.new("tag", "INT", "FACE").data.foreach_set("value", np.asarray(tags, int)); me.attributes.new("orig", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(orig, float).ravel())
    g = [o.vertex_groups.new(name=n) for n in BN]
    for i in range(len(verts)):
        for j in np.nonzero(wts[i] > 1e-3)[0]: g[j].add([i], float(wts[i, j]), "REPLACE")
    if shapes:
        o.shape_key_add(name="Basis")
        for k, d in shapes.items(): kb = o.shape_key_add(name=k); kb.value = 0.0; kb.data.foreach_set("co", (np.asarray(verts) + d).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool)); return o

# ------------------------------------------------------------------ skin: head, neck, forearms, hands, ankles
AX = {s: (HEAD["upperarm_" + s], HEAD["lowerarm_" + s]) for s in "lr"}
def armt(p):                                         # 0 shoulder .. 1 elbow
    s = "l" if p[0] > 0 else "r"; a, b = AX[s]; d = b - a; return float((np.asarray(p) - a) @ d / (d @ d))
SLEEVE = .70; HEM = .983; NK = J("joint-neck")
def neckline(p): return NK[2] - .036 + .42 * (p[1] - NK[1]) + .55 * max(abs(p[0]) - .035, 0)
fi = np.nonzero(np.isin(G, ["body", "helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue"]))[0]; c0 = S[F[fi]].mean(1); o0 = S0[F[fi]].mean(1); uvc = VT[FT[fi]].mean(1); body = G[fi] == "body"
at = np.array([armt(p) if abs(p[0]) > .15 else -1 for p in c0]); hands = np.abs(c0[:, 0]) > .15
keep = ~body | ((np.abs(c0[:, 0]) < .13) & np.array([p[2] > neckline(p) - .045 for p in c0])) | ((at > SLEEVE - .30) & (c0[:, 2] > .7)) | ((c0[:, 2] > .128) & (c0[:, 2] < .20) & (np.abs(c0[:, 0]) < .36))
hd = c0[:, 2] > NK[2] + .01
def inr(x0, x1, y0, y1): return body & hd & (uvc[:, 0] > x0) & (uvc[:, 0] < x1) & (uvc[:, 1] > y0) & (uvc[:, 1] < y1)
sock_r, sock_l = inr(.0, .085, .54, .64), inr(.085, .16, .54, .64); keep &= ~((sock_l | sock_r) & (o0[:, 1] > WARP.eye[1] + .006))
isl_head = inr(.63, 1, .147, .83); isl_mouth = inr(.755, .925, .0, .146)
MUV = VT[FT[fi]][keep].copy(); fi, c0, uvc, body, isl_head, isl_mouth, sock_r, sock_l, at = [q[keep] for q in (fi, c0, uvc, body, isl_head, isl_mouth, sock_r, sock_l, at)]
uv = VT[FT[fi]].copy(); tag = np.zeros(len(fi), int); mat = np.zeros(len(fi), int)
def pack(m, dst):
    """shelf-pack the UV islands of these faces into dst, all at one scale"""
    idx = np.nonzero(m)[0]; own = {}; par = list(range(len(idx)))
    def root(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for k, i in enumerate(idx):
        for t in FT[fi[i]]:
            if t in own: par[root(k)] = root(own[t])
            else: own[t] = k
    R = {}
    for k, i in enumerate(idx): R.setdefault(root(k), []).append(i)
    isl = []
    for v in R.values(): a = uv[v].reshape(-1, 2); lo, hi = a.min(0), a.max(0); t = (hi - lo)[1] > (hi - lo)[0]; isl.append([v, lo, (hi - lo)[::-1] if t else hi - lo, t])
    isl.sort(key=lambda q: -q[2][1]); W_, H_ = dst[1] - dst[0], dst[3] - dst[2]; lo_, hi_ = .05, 20.
    def lay(sc):
        X = Y = h = 0; o = []
        for v, lo, sz, t in isl:
            w_, h_ = sz * sc + .006
            if X + w_ > W_ and X > 0: X, Y, h = 0, Y + h, 0
            if w_ > W_: return None
            o.append((X, Y)); X += w_; h = max(h, h_)
        return o if Y + h <= H_ else None
    for _ in range(40):
        md = (lo_ + hi_) / 2
        if lay(md): lo_ = md
        else: hi_ = md
    for (v, lo, sz, t), (X, Y) in zip(isl, lay(lo_)):
        a = (uv[v] - lo) * lo_
        if t: a = np.stack([a[..., 1], sz[1] * lo_ - a[..., 0]], -1)
        uv[v] = a + [dst[0] + X + .003, dst[2] + Y + .003]
    print("pack", len(isl), "islands scale %.2f" % lo_)
def remap(m, dst):
    if not m.any(): return
    a = uv[m]; lo, hi = a.reshape(-1, 2).min(0), a.reshape(-1, 2).max(0); a = (a - lo) / (hi - lo); a[..., 0] = dst[0] + a[..., 0] * (dst[1] - dst[0]); a[..., 1] = dst[2] + a[..., 1] * (dst[3] - dst[2]); uv[m] = a
headish = body & (np.abs(c0[:, 0]) < .13) & (c0[:, 2] > 1.2); neck = headish & ~(isl_head | isl_mouth | sock_l | sock_r); mat[headish | ~body] = 1
tag[isl_mouth] = T["mouth"]; tag[sock_l | sock_r] = T["socket"]; tag[c0[:, 2] < .3] = T["sock"]
for g, t in (("helper-l-eye", "eye"), ("helper-r-eye", "eye"), ("helper-upper-teeth", "teeth"), ("helper-lower-teeth", "teeth"), ("helper-tongue", "tongue")): tag[G[fi] == g] = T[t]
print("neck faces outside the head island", int(neck.sum()), "uv", uvc[neck].min(0).round(2) if neck.any() else "", uvc[neck].max(0).round(2) if neck.any() else "")
remap(isl_head, (.005, .60, .005, .995)); remap(isl_mouth, (.62, .78, .86, .99)); remap(sock_r, (.79, .85, .92, .99)); remap(sock_l, (.86, .92, .92, .99)); pack(neck, (.62, .995, .01, .52))
for g, x0 in (("helper-r-eye", .62), ("helper-l-eye", .80)):          # planar from the front, so the iris stays sharp
    m = G[fi] == g; p = S[F[fi[m]]]; c = J(g); r = (p[..., 0].max() - p[..., 0].min()) / 2; uv[m] = np.stack([x0 + .085 + (p[..., 0] - c[0]) / r * .083, .755 + (p[..., 2] - c[2]) / r * .083], -1); EYER = r
for g, r in (("helper-upper-teeth", (.79, .85, .86, .885)), ("helper-lower-teeth", (.79, .85, .89, .915)), ("helper-tongue", (.86, .92, .86, .915))): remap(G[fi] == g, r)
pack(body & (np.abs(c0[:, 0]) > .13) & (c0[:, 2] > .7), (.02, .995, .005, .995))      # forearms and hands fill their own atlas
remap(tag == T["sock"], (.0, .01, .0, .005))
used = np.unique(F[fi]); inv = -np.ones(len(V), int); inv[used] = np.arange(len(used))
sk = make("Skin", S[used], inv[F[fi]], uv, tag, S0[used], WM[used], {k: d[used] for k, d in face_d.items()}); sk.data.uv_layers.new(name="mh").data.foreach_set("uv", MUV.ravel()); sk.data.uv_layers.active_index = 0; sk.data.attributes.new("mat", "INT", "FACE").data.foreach_set("value", mat)
mag = lambda n: np.linalg.norm(mh.target(n), axis=1); lip = np.maximum(mag("mouth/mouth-upperlip-volume-incr"), mag("mouth/mouth-lowerlip-volume-incr")); blk = mh.target(man_face.U + "eye-left-closure") + mh.target(man_face.U + "eye-right-closure")
for n, q in (("m_lip", lip), ("m_lid", np.maximum(0, -blk[:, 2]))): sk.data.attributes.new(n, "FLOAT", "POINT").data.foreach_set("value", q[used])

# ------------------------------------------------------------------ clothes
import cloth, gear
ctx = dict(make=make, T=T, BI=BI, BN=BN, S=S, S0=S0, F=F, FT=FT, VT=VT, G=G, HEAD=HEAD, TAIL=TAIL, WM=WM, ss=ss, SOLE=SOLE, armt=armt, SLEEVE=SLEEVE, HEM=HEM, neckline=neckline, NK=NK, J=J, col=col, HC=HC, HT=HT, MO=MO, EYER=EYER, face_d=face_d, sk=sk, CAT=CAT, CATP=CATP)
shirt = cloth.shirt(ctx); jeans = cloth.jeans(ctx); ctx.update(shirt=shirt, jeans=jeans)
objs = [sk, shirt, jeans] + gear.build(ctx)
import uvs, bmesh
for o in objs:                                       # hard parts and hair: every closed piece faces outwards
    if o.name in ("Shoes", "Phones", "Backpack", "Hair"):
        b = bmesh.new(); b.from_mesh(o.data); closed = [f for f in b.faces]; bmesh.ops.recalc_face_normals(b, faces=closed); b.to_mesh(o.data); b.free()
uvs.layout({o.name: o for o in objs}, T)
tot = 0
for o in objs:
    m = o.modifiers.new("Armature", "ARMATURE"); m.object = ao; o.parent = ao; n = sum(len(p.vertices) - 2 for p in o.data.polygons); tot += n; print("PART %-10s tris %6d" % (o.name, n))
print("TOTAL TRIS", tot, "bones", len(BN))

# ------------------------------------------------------------------ paint data
from mathutils.bvhtree import BVHTree
bpy.context.view_layer.update(); vv, ff = [], []
for o in objs:
    if o.name in ("Beard", "Fur"): continue
    n = len(vv); vv += [v.co[:] for v in o.data.vertices]; ff += [[n + i for i in p.vertices] for p in o.data.polygons]
bv = BVHTree.FromPolygons(vv, ff); rng = np.random.default_rng(1); dirs = rng.normal(size=(30, 3)); dirs /= np.linalg.norm(dirs, axis=1, keepdims=True); dump = {}
for o in objs:
    me = o.data; me.calc_loop_triangles(); nv = len(me.vertices); no = np.array([v.normal[:] for v in me.vertices]); co = np.array([v.co[:] for v in me.vertices]); aoo = np.ones(nv)
    if not os.environ.get("FAST"):
        for i in range(nv):
            d = dirs * np.sign(dirs @ no[i])[:, None]; w = np.maximum(d @ no[i], 0) * (.75 + .25 * d[:, 2]); p = Vector(co[i] + no[i] * .0025); a_ = 0
            for q, ww in zip(d, w): h = bv.ray_cast(p, Vector(q), .16); a_ += ww * (1 if h[0] is None else min(1, h[3] / .16) ** .7)
            aoo[i] = a_ / w.sum()
    lt = me.loop_triangles; L = np.array([t.loops[:] for t in lt]); VI = np.array([t.vertices[:] for t in lt]); PI = np.array([t.polygon_index for t in lt]); uvv = np.zeros(len(me.loops) * 2); me.uv_layers["UVMap"].data.foreach_get("uv", uvv); uvv = uvv.reshape(-1, 2)
    def pa(n, k, w=1): q = np.zeros(k * w); me.attributes[n].data.foreach_get("vector" if w == 3 else "value", q); return q.reshape(-1, w) if w > 1 else q
    k = o.name + "_"; og = pa("orig", nv, 3); dump.update({k + "uv": uvv[L], k + "o": og[VI], k + "p": co[VI], k + "n": no[VI], k + "ao": aoo[VI], k + "tag": pa("tag", len(me.polygons))[PI]})
    if o.name in ("Hair", "Beard", "Fur"): continue
    if o.name == "Skin": dump.update({"Skin_mat": pa("mat", len(me.polygons))[PI], "Skin_lip": pa("m_lip", nv)[VI], "Skin_lid": pa("m_lid", nv)[VI]}); u2 = np.zeros(len(me.loops) * 2); me.uv_layers["mh"].data.foreach_get("uv", u2); dump["Skin_muv"] = u2.reshape(-1, 2)[L]
dump.update(ear=ctx["L"]["ear"], eye=np.array([J("helper-%s-eye" % s) for s in "lr"]), eyer=EYER, mouth=MO, nose=WARP(WARP.nose[None])[0] + UP, chin=WARP(WARP.chin[None])[0] + UP, HC=HC, HT=HT, arm=np.array([[HEAD["upperarm_" + s], HEAD["lowerarm_" + s], HEAD["hand_" + s]] for s in "lr"]), leg=np.array([[HEAD["thigh_" + s], HEAD["calf_" + s], HEAD["foot_" + s]] for s in "lr"]), neck=NK, HEM=HEM, SLEEVE=SLEEVE, CATP=CATP)
np.savez(OUT.replace(".blend", ".npz"), TAGS=np.array(TAGS), **dump); bpy.ops.wm.save_as_mainfile(filepath=OUT)

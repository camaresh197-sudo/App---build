"""The man and his cat as one fighter: his clothed body (geo.py), his finished head (bare.py, head.py, skin.py, face_hair.py, scalp_hair.py) and the cat (cat_*.py) on ONE skeleton, DuoRig.
blender -b --factory-startup -P pair.py -- MAN.blend TEXDIR BARE.npz HEADTEXDIR CATDIR OUT.blend
MAN.blend and TEXDIR come from geo.py (with MAN_HEAD=BARE.npz) and tex.py, CATDIR holds whole/coat/rig.npz, fur.png, iris.png."""
import bpy, sys, os, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import head, head_look, face_hair, scalp_hair, cat_look, mats, teeth, cat_frame as cf
MAN, TEX, BARE, HTEX, CATD, OUT = [os.path.abspath(p) for p in sys.argv[sys.argv.index("--") + 1:][:6]]
UP = np.array([0, 0, .030]); CATP = np.array([.52, .02, -cf.FLOOR + .0012]); CUT = 1.44      # his soles, her place at his left side with her pads on the floor, where the new head begins
S_ = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))
bpy.ops.wm.open_mainfile(filepath=MAN); mats.assign(TEX); arm = bpy.data.objects["DuoRig"]; BN = [b.name for b in arm.data.bones]; BI = {n: i for i, n in enumerate(BN)}
for n in ("Hair", "Beard", "Fur", "Cat"):
    if n in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[n])


def vec(o, n, k): a = np.empty(n * k); o(a); return a.reshape(n, k) if k > 1 else a


def bind(o, W, names=None):
    """dense weights (points x bones) onto the shared skeleton"""
    names = names or BN; Q = np.round(W / np.maximum(W.sum(1, keepdims=True), 1e-9) * 96) / 96
    for b in np.nonzero(Q.max(0) > 0)[0]:
        g = o.vertex_groups.new(name=names[b])
        for w in np.unique(Q[:, b]):
            if w > 0: g.add(np.nonzero(Q[:, b] == w)[0].tolist(), float(w), "REPLACE")
    m = o.modifiers.new("Armature", "ARMATURE"); m.object = arm; o.parent = arm


def shapes(o, D):
    if not D: return
    o.shape_key_add(name="Basis"); n = len(o.data.vertices); co = vec(lambda a: o.data.vertices.foreach_get("co", a), n, 3)
    for k, d in D.items(): q = o.shape_key_add(name=k); q.value = 0; q.data.foreach_set("co", (co + d).astype(np.float32).ravel())


def nearest(P, Q):
    t = KDTree(len(P)); [t.insert(p, i) for i, p in enumerate(P.tolist())]; t.balance(); r = [t.find(q) for q in Q.tolist()]; return np.array([x[1] for x in r]), np.array([x[2] for x in r])


# ------------------------------------------------------------------ what his old head skin knows: weights and face shapes
sk = bpy.data.objects["Skin"]; me = sk.data; nv = len(me.vertices); co = vec(lambda a: me.vertices.foreach_get("co", a), nv, 3); WS = np.zeros((nv, len(BN))); gi = {g.index: BI[g.name] for g in sk.vertex_groups}
for v in me.vertices:
    for g in v.groups: WS[v.index, gi[g.group]] = g.weight
KEY = {k.name: vec(lambda a: k.data.foreach_get("co", a), nv, 3) - co for k in me.shape_keys.key_blocks[1:]} if me.shape_keys else {}
PF = [list(p.vertices) for p in me.polygons]; tg = vec(lambda a: me.attributes["tag"].data.foreach_get("value", a), len(PF), 1).astype(int); mt = vec(lambda a: me.attributes["mat"].data.foreach_get("value", a), len(PF), 1).astype(int); TAGS = [str(t) for t in np.load(MAN.replace(".blend", ".npz"))["TAGS"]]
isskin = np.isin(tg, [TAGS.index(t) for t in ("skin", "mouth", "socket")]) & (mt == 1); above = np.array([co[f][:, 2].min() for f in PF]) > CUT + UP[2] - 1e-4; TR = np.array([t for f, a, k in zip(PF, above, isskin) if k and co[f][:, 2].max() > CUT + UP[2] - .02 for t in (([f[0], f[1], f[2]], [f[0], f[2], f[3]]) if len(f) == 4 else ([f[0], f[1], f[2]],))])
TC = co[TR].mean(1); TN = np.cross(co[TR[:, 1]] - co[TR[:, 0]], co[TR[:, 2]] - co[TR[:, 0]]); TN /= np.maximum(np.linalg.norm(TN, axis=1, keepdims=True), 1e-12)


def lip_side(P, tris):
    """+1 above the mouth, -1 below it, measured along the skin: lips that touch are far apart that way. 0 away from the mouth"""
    import heapq
    zone = (np.abs(P[:, 0]) < .050) & (P[:, 1] < -.095) & (P[:, 2] > 1.535 + UP[2]) & (P[:, 2] < 1.640 + UP[2]); nb = {}
    for t in tris:
        if zone[t].any():
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])): nb.setdefault(int(a), []).append(int(b)); nb.setdefault(int(b), []).append(int(a))
    front = P[:, 1] < -.150; D = []
    for seed in (zone & front & (P[:, 2] > 1.612 + UP[2]) & (np.abs(P[:, 0]) < .02), zone & front & (P[:, 2] < 1.568 + UP[2]) & (np.abs(P[:, 0]) < .02)):
        d = np.full(len(P), 9.0); d[seed] = 0; h = [(0.0, int(i)) for i in np.nonzero(seed)[0]]
        while h:
            a, i = heapq.heappop(h)
            if a > d[i]: continue
            for j in nb.get(i, ()):
                w = a + float(np.linalg.norm(P[i] - P[j]))
                if w < d[j]: d[j] = w; heapq.heappush(h, (w, j))
        D.append(d)
    near_ = (np.abs(P[:, 0]) < .036) & (P[:, 1] < -.10) & (P[:, 2] > 1.568 + UP[2]) & (P[:, 2] < 1.614 + UP[2]); ok = np.maximum(*D) < 1; return np.where(near_ & ok & (np.abs(D[0] - D[1]) > .14 * (D[0] + D[1])), np.sign(D[1] - D[0]), 0), np.where(ok, (D[0] - D[1]) / np.maximum(D[0] + D[1], 1e-6), 0), ok


LS = lip_side(co, TR)[0]; TS = np.sign(LS[TR].sum(1))


def carry(P, N, side):
    """for every point: three points of the old skin and their shares; lips and lids that touch are told apart by the way they face"""
    t = KDTree(len(TC)); [t.insert(p, i) for i, p in enumerate(TC.tolist())]; t.balance(); c = np.array([[r[1] for r in t.find_n(p, 40)] for p in P.tolist()]); a, b, d = [co[TR[c][..., i]] for i in range(3)]; q = P[:, None]
    e0, e1, e2 = b - a, d - a, q - a; dot = lambda x, y: (x * y).sum(-1); d00, d01, d11, d20, d21 = dot(e0, e0), dot(e0, e1), dot(e1, e1), dot(e2, e0), dot(e2, e1); den = np.maximum(d00 * d11 - d01 ** 2, 1e-18); v = (d11 * d20 - d01 * d21) / den; w = (d00 * d21 - d01 * d20) / den
    B = np.clip(np.stack([1 - v - w, v, w], -1), 0, 1); B /= B.sum(-1, keepdims=True); hit = (np.stack([a, b, d], 2) * B[..., None]).sum(2); far = np.linalg.norm(hit - q, axis=-1) + .004 * (1 - np.clip((TN[c] * N[:, None]).sum(-1), -1, 1)) + .05 * (TS[c] * side[:, None] < 0); k = far.argmin(1); r = np.arange(len(P)); return TR[c[r, k]], B[r, k], np.linalg.norm(hit[r, k] - P, axis=1)


# ------------------------------------------------------------------ his finished head
d = np.load(BARE); g = np.load(os.path.join(os.path.dirname(HTEX.rstrip("/")), "geo.npz")); f = np.load(os.path.join(HTEX, "fields.npz")); V, VN, T, TUV = g["V"], g["VN"], g["T"], g["TUV"]; P = lambda n: os.path.join(HTEX, n + ".png"); idx, sh, off = carry(V + UP, VN, (LIP := lip_side(V + UP, T))[0])
WH = (WS[idx] * sh[..., None]).sum(1)
q = V + UP; up_l, lo_l = [q[(LIP[0] == k) & (np.abs(q[:, 0]) < .012) & (q[:, 1] < -.170)] for k in (1, -1)]; SEAM = float((np.percentile(up_l[:, 2], 2) + np.percentile(lo_l[:, 2], 98)) / 2); b = np.where(LIP[2], S_(.030, .047, np.abs(q[:, 0])), 1); high = S_(SEAM + .012, SEAM - .018, q[:, 2]); J_ = S_(-.30, .30, LIP[1]) * (1 - b) + high * b; k = S_(-.045, -.075, q[:, 1]) * (q[:, 2] > SEAM - .045); both = WH[:, BI["jaw"]] + WH[:, BI["head"]]
WH[:, BI["jaw"]] = WH[:, BI["jaw"]] * (1 - k) + J_ * both * k; WH[:, BI["head"]] = both - WH[:, BI["jaw"]]; print("LIPS part at z %.4f" % SEAM)      # the jaw takes what lies below the lips, measured along the skin
KH = {k: (q[idx] * sh[..., None]).sum(1) for k, q in KEY.items()}; KH = {k: q for k, q in KH.items() if np.abs(q).max() > 2e-4}
e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); e = np.concatenate([e, e[:, ::-1]]); nn_ = np.maximum(np.bincount(e[:, 0], minlength=len(V)), 1)[:, None]; q = V + UP; k_ = (S_(1.668, 1.650, q[:, 2]) * S_(-.075, -.095, q[:, 1]))[:, None] * .6      # the old skin is coarse: even its movements out over the fine one (along the skin, so never from lip to lip)
def evened(a, n=14):
    for _ in range(n): m = np.stack([np.bincount(e[:, 0], a[e[:, 1], i], minlength=len(V)) for i in range(a.shape[1])], 1) / nn_; a = a + (m - a) * k_
    return a
KH = {k: evened(q) for k, q in KH.items()}
BALL = {"L": np.array([d["ball"][0], d["ball"][1], d["ball"][2]]), "R": np.array([-d["ball"][0], d["ball"][1], d["ball"][2]])}; ang_ = lambda v: np.arctan2(v[:, 2], -v[:, 1])
CREASE = .0046
for s in "LR":                                                       # blink: the upper lid turns round the eyeball until it meets the lower one (so it never cuts into the eye) and unfolds from under its crease
    R_ = float(d["ball"][3]); v = V - BALL[s]; l = np.linalg.norm(v, axis=1); ph_ = ang_(v); at_ = np.arange(-.0165, .0166, .0006); on = (l > R_ - .0005) & (l < R_ + .0035) & (np.abs(ph_) < .85) & (v[:, 1] < 0); lo_, hi_ = [], []
    for a in at_:
        p = np.sort(ph_[on & (np.abs(v[:, 0] - a) < .0009)]); g_ = np.diff(p) if len(p) > 3 else np.zeros(1); m = int(g_.argmax()); ok = len(p) > 3 and g_[m] > .10 and abs(p[m] + p[m + 1]) < 1.0; lo_.append(p[m] if ok else np.nan); hi_.append(p[m + 1] if ok else np.nan)
    lo_, hi_ = np.array(lo_), np.array(hi_); ok = ~np.isnan(lo_); a0, a1 = at_[ok].min() - .0012, at_[ok].max() + .0012; mid0, mid1 = [(lo_[ok][z_] + hi_[ok][z_]) / 2 for z_ in (0, -1)]; X_ = np.r_[a0, at_[ok], a1]; lo_, hi_ = np.r_[mid0, lo_[ok], mid1], np.r_[mid0, hi_[ok], mid1]
    for _ in range(12): lo_[1:-1], hi_[1:-1] = [.5 * q[1:-1] + .25 * (q[:-2] + q[2:]) for q in (lo_, hi_)]
    lw, up_ = np.interp(v[:, 0], X_, lo_), np.interp(v[:, 0], X_, hi_); side_ = S_(a0 - .004, a0 + .001, v[:, 0]) * S_(a1 + .004, a1 - .001, v[:, 0]); zone = (l < R_ + .014) & (v[:, 1] < .004); seed = zone & (ph_ > (lw + up_) / 2) & (ph_ < up_ + .07) & (l < R_ + .0058) & (side_ > .02); gd = np.where(seed, 0, 9.0); m_ = zone[e].all(1); ea, el = e[m_], np.linalg.norm(V[e[m_, 0]] - V[e[m_, 1]], axis=1)
    for _ in range(60): np.minimum.at(gd, ea[:, 0], gd[ea[:, 1]] + el)                # how far along the skin from the lid's edge
    w_ = np.clip(1 - gd / CREASE, 0, 1) * (ph_ > (lw + up_) / 2) * side_; w_ = w_ * w_ * (3 - 2 * w_) * .5 + w_ * .5
    for _ in range(4): m = np.bincount(e[:, 0], w_[e[:, 1]], minlength=len(V)) / nn_[:, 0]; w_ = np.where(gd > .0008, .5 * w_ + .5 * m, w_)
    t_ = -(up_ - lw + .03) * w_; cs, sn = np.cos(t_), np.sin(t_); y_, z_ = -v[:, 1], v[:, 2]
    LID = np.stack([0 * t_, -(y_ * cs - z_ * sn) - v[:, 1], y_ * sn + z_ * cs - z_], 1); print("BLINK", s, "opening %.0f degrees, %d lid points" % (np.degrees((hi_ - lo_).max()), (w_ > .5).sum()))
    for k in ("blink_" + s, "wink_" + s):
        if k in KH: KH[k] = np.where((zone * (1 if k[0] == "b" else S_(R_ + .014, R_ + .009, l)) > .5)[:, None], LID, KH[k] * S_(R_ + .012, R_ + .022, l)[:, None])
made = []


def mesh(name, Vv, F, uv, mat, normals=None, tone=None):
    o = head_look.mesh(name, np.asarray(Vv, float) + UP, F, uv, mat, normals, tone); made.append(o); return o


skinmat = head_look.material("skin", head_look.image(P("head_albedo")), orm=head_look.image(P("head_orm"), True), sss=.2, spec=.35); H = mesh("Head", V, T, TUV, skinmat, normals=VN); made.clear(); bind(H, WH); shapes(H, KH)
before = set(bpy.data.objects); head_look.eyes(d["ball"])
for o in sorted(set(bpy.data.objects) - before, key=lambda o: o.location.x):
    s = "l" if o.location.x > 0 else "r"; c = np.array(o.location); o.data.transform(o.matrix_basis.to_3x3().to_4x4()); o.name = "Eye_" + s; nt = o.data.materials[0].node_tree; geo_ = next(n for n in nt.nodes if n.type == "NEW_GEOMETRY"); tc = nt.nodes.new("ShaderNodeTexCoord"); mv = nt.nodes.new("ShaderNodeVectorMath"); mv.inputs[1].default_value = c.tolist(); nt.links.new(tc.outputs["Object"], mv.inputs[0]); new_ = {"Position": mv.outputs[0]}
    for n, ty in (("Incoming", "VECTOR"), ("Normal", "NORMAL")): vt = nt.nodes.new("ShaderNodeVectorTransform"); vt.vector_type = ty; vt.convert_from, vt.convert_to = "WORLD", "OBJECT"; nt.links.new(geo_.outputs[n], vt.inputs[0]); new_[n] = vt.outputs[0]
    for l in [l for l in nt.links if l.from_node == geo_ and l.to_node.type != "VECT_TRANSFORM"]: to, n = l.to_socket, l.from_socket.name; nt.links.remove(l); nt.links.new(new_[n], to)      # the iris is worked out from where it is looked at: now in the eye's own space, so it turns with the eye
    b = arm.data.bones["eye_" + s]; o.parent = arm; o.parent_type = "BONE"; o.parent_bone = b.name; o.matrix_parent_inverse = (b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted(); o.matrix_basis = Matrix.Translation(Vector(c + UP))
face_hair.build(mesh, head_look.material, head_look.image, P, V, VN, T, TUV, f, d); nface = len(made); scalp_hair.build(mesh, head_look.material, head_look.image, P, V, VN, T, f, np.load(os.path.join(HTEX, "tones.npy")))
HB = ["hair_front", "hair_back", "hair_top", "hair_l", "hair_r"]; HM = np.array([(np.array(arm.data.bones[n].head_local) + np.array(arm.data.bones[n].tail_local)) / 2 for n in HB])


def pieces(n, polys):
    """which strip every point belongs to"""
    p = np.arange(n); E = np.array([(q[i], q[(i + 1) % len(q)]) for q in polys for i in range(len(q))])
    while True:
        r = p.copy(); np.minimum.at(r, E[:, 0], p[E[:, 1]]); np.minimum.at(r, E[:, 1], p[E[:, 0]]); r = r[r]
        if (r == p).all(): return p
        p = r


for i, o in enumerate(made):
    kind = o.name.split(".")[0]; n = len(o.data.vertices); Q = vec(lambda a: o.data.vertices.foreach_get("co", a), n, 3) - UP; j, dist = nearest(V, Q)
    if kind not in ("lid", "corner", "cap"):                    # a strip moves as a whole, with the skin at its root
        c = pieces(n, [list(p.vertices) for p in o.data.polygons]); order = np.lexsort((dist, c)); first = order[np.r_[True, c[order][1:] != c[order][:-1]]]; root = np.zeros(n, int); root[c[first]] = j[first]; jr = root[c]
    else: jr = j
    W = WH[jr].copy()
    if i >= nface: W[:] = 0; W[:, BI["head"]] = 1
    if kind == "hair": k = .6 * S_(.008, .045, dist); q = 1 / (np.linalg.norm(Q[:, None] + UP - HM[None], axis=2) + .01) ** 3; q /= q.sum(1, keepdims=True); W[:, BI["head"]] -= k; W[:, [BI[b] for b in HB]] += q * k[:, None]
    bind(o, W)
    if i < nface:
        D = {k: q[jr] for k, q in KH.items() if np.abs(q[jr]).max() > 2e-4}
        if kind in ("lash", "lid"):                                      # they turn with the lid round the eyeball, so closed lashes point down
            B = BALL["L" if Q[:, 0].mean() > 0 else "R"]; bl = sum(KH.get(k, 0) for k in ("blink_L", "blink_R")); tree = KDTree(len(V)); [tree.insert(p, m) for m, p in enumerate(V.tolist())]; tree.balance(); own, back_ = np.unique(jr, return_inverse=True); up_ = V[own, 2] > B[2] - .001; near_ = [[h[1] for h in tree.find_range(V[m].tolist(), .0028)] for m in own]
            jm = np.array([c_[int(np.argmin(bl[c_][:, 2] if u else np.abs(bl[c_][:, 2])))] for c_, u in zip(near_, up_)]); Rt = V[own]; mix_ = np.exp(-(np.linalg.norm(Rt[:, None] - Rt[None], axis=2) / .0022) ** 2) * (up_[:, None] == up_[None]); mix_ /= mix_.sum(1, keepdims=True); D = {}      # an upper lash hangs on the lid's moving edge
            for k, q in KH.items():
                if np.abs(q[jm]).max() < 2e-4: continue
                a = V[jm] - B; t_ = (mix_ @ (ang_(a + q[jm]) - ang_(a)))[back_]; sx_ = (mix_ @ q[jm][:, 0])[back_]; v = Q - B; cs, sn = np.cos(t_), np.sin(t_); y_, z_ = -v[:, 1], v[:, 2]; D[k] = np.stack([sx_, -(y_ * cs - z_ * sn) - v[:, 1], y_ * sn + z_ * cs - z_], 1)
        shapes(o, D)
    o.name = {"tufts": "Beard", "tuft_calms": "Beard_calm", "brows": "Brows", "hair": "Hair", "cap": "HairCap", "lash": "Lashes", "lid": "LidEdge", "corner": "EyeCorner"}.get(kind, kind)
    print("PIECE", o.name, len(o.data.polygons), "faces, root to skin %.4f" % dist.max())

# ------------------------------------------------------------------ teeth: separate ones, upper on the skull, lower on the jaw
im = bpy.data.images.new("duo_mouth", 128, 128); im.pixels.foreach_set(teeth.paint(128).astype(np.float32).ravel()); im.pack(); tm = bpy.data.materials.new("teeth"); tm.use_nodes = True; nt = tm.node_tree; tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = im; b = nt.nodes["Principled BSDF"]; nt.links.new(tx.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .28; b.inputs["Specular IOR Level"].default_value = .35
tv = np.unique([v for i, f_ in enumerate(PF) if tg[i] == TAGS.index("teeth") for v in f_]); gv = np.unique([v for i, f_ in enumerate(PF) if tg[i] == TAGS.index("tongue") for v in f_]); isl = {}; link = {int(v): set() for v in tv}
for i, f_ in enumerate(PF):
    if tg[i] == TAGS.index("teeth"):
        for v in f_: link[v] |= set(f_)
seen_ = set()
for v in link:
    if v in seen_: continue
    grp, st = set(), [v]
    while st:
        a = st.pop()
        if a not in grp: grp.add(a); st += link[a] - grp
    seen_ |= grp; isl[co[list(grp)][:, 2].mean()] = sorted(grp)
lowv = np.array(isl[min(isl)])
for name, (p, F_, uv), bone in zip(("Teeth_upper", "Teeth_lower"), teeth.build(SEAM, -.1688), ("head", "jaw")):
    o = head_look.mesh(name, p, F_, uv, tm); W = np.zeros((len(p), len(BN))); W[:, BI[bone]] = 1; bind(o, W)
    if bone == "jaw":                                                # in the mouth shapes they move as the old lower row did
        X = np.c_[co[lowv], np.ones(len(lowv))]; D = {k: np.c_[p, np.ones(len(p))] @ np.linalg.lstsq(X, q[lowv], rcond=1e-4)[0] for k, q in KEY.items() if np.abs(q[lowv]).max() > 2e-4}; shapes(o, D)
for k in ([me.shape_keys.key_blocks] if me.shape_keys else [[me]]):
    for b in k:
        a = vec(lambda a: (b.data if me.shape_keys else me.vertices).foreach_get("co", a), nv, 3); a[gv] += [0, .0035, -.0060]; (b.data if me.shape_keys else me.vertices).foreach_set("co", a.astype(np.float32).ravel())
a = vec(lambda a: me.vertices.foreach_get("co", a), nv, 3); a[gv] += [0, .0035, -.0060] if me.shape_keys else 0; me.vertices.foreach_set("co", a.astype(np.float32).ravel())

# ------------------------------------------------------------------ the headphones' band lies on the new hair
ph = bpy.data.objects["Phones"]; n = len(ph.data.vertices); Q = vec(lambda a: ph.data.vertices.foreach_get("co", a), n, 3); hc = np.concatenate([vec(lambda a, o=o: o.data.vertices.foreach_get("co", a), len(o.data.vertices), 3) for o in made if o.name.split(".")[0] in ("Hair", "HairCap")]); ey = float(np.median(Q[:, 1])); ez = float(Q[:, 2].min() + .042); C = np.array([0, ez + .040]); inn = float(np.abs(Q[Q[:, 2] < ez + .03, 0]).min()); k = 1.13; Q[:, 1:] = (Q[:, 1:] - [ey, ez]) * k + [ey, ez]; Q[:, 0] = np.where(np.abs(Q[:, 0]) > inn, np.sign(Q[:, 0]) * (inn + (np.abs(Q[:, 0]) - inn) * k), Q[:, 0]); near = np.abs(hc[:, 1] - ey) < .019
ang = lambda P: np.arctan2(P[:, 0] - C[0], P[:, 2] - C[1]); rad = lambda P: np.hypot(P[:, 0] - C[0], P[:, 2] - C[1]); grid_ = np.linspace(-1.45, 1.45, 41); ha, hr = ang(hc[near]), rad(hc[near]); band = Q[:, 2] > C[1] + .004; ba, br = ang(Q), rad(Q)
need = np.array([np.percentile(hr[np.abs(ha - a) < .10], 70) if (np.abs(ha - a) < .10).sum() > 8 else 0 for a in grid_]); have = np.array([br[band & (np.abs(ba - a) < .10)].min() if (band & (np.abs(ba - a) < .10)).any() else 9 for a in grid_]); push = np.clip(np.where(need > 0, need - .0010 - have, 0), -.02, .04); push = (push + push[::-1]) / 2
for _ in range(6): push = np.convolve(np.pad(push, 1, mode="edge"), [.25, .5, .25], "valid")
k = np.interp(ba, grid_, push) * S_(C[1] + .004, C[1] + .045, Q[:, 2]) * band; Q[:, 0] += np.sin(ba) * k; Q[:, 2] += np.cos(ba) * k; ph.data.vertices.foreach_set("co", Q.astype(np.float32).ravel()); ph.data.update(); print("PHONES band moved out by up to %.4f" % k.max())

# ------------------------------------------------------------------ the old head goes; what is left of the neck under the collar takes the new head's colours
import bmesh
uvn = np.zeros((len(V), 2)); uvn[T.ravel()] = TUV.reshape(-1, 2); rim = np.nonzero(V[:, 2] < CUT + .014)[0]; bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); eye = TAGS.index("eye"); gone = [bm.faces[i] for i in range(len(PF)) if (isskin[i] and above[i]) or tg[i] in (eye, TAGS.index("teeth"))]; me.materials.append(skinmat); low = [bm.faces[i] for i in range(len(PF)) if isskin[i] and not above[i]]; uvl = bm.loops.layers.uv["UVMap"]; ln, _ = nearest(V[rim] * [1, 1, 0], np.array([v.co[:] for q in low for v in q.verts]) * [1, 1, 0]); n = 0
for q in low:
    q.material_index = 2
    for l in q.loops: l[uvl].uv = uvn[rim[ln[n]]]; n += 1
# under the collar: skin well inside the shirt would ride up through it when a shoulder lifts, so it goes; the edge that stays is tucked in
from mathutils.bvhtree import BVHTree as _B
from mathutils.kdtree import KDTree as _K
sh = bpy.data.objects["Shirt"].data; shirt = _B.FromPolygons([v.co[:] for v in sh.vertices], [list(p.vertices) for p in sh.polygons]); jb = bmesh.new(); jo = bpy.data.objects["Jeans"].data; jb.from_mesh(jo); jb.normal_update(); tuck = [(v, min(max((v.co.z - .962) / .026, 0), 1)) for v in jb.verts if v.co.z > .962]      # the waistband sits a little further in under the hem, or it shows through when he leans
mid_ = Vector((0, sum(v.co.y for v, _ in tuck) / len(tuck), 0))
for v, q in tuck: d_ = Vector((v.co.x, v.co.y, 0)) - mid_; v.co -= d_.normalized() * .0085 * q * q * (3 - 2 * q)
jb.to_mesh(jo); jb.free(); hm = bmesh.new(); hd_ = bpy.data.objects["Head"]; hm.from_mesh(hd_.data); hm.normal_update(); bm.normal_update()
inside = lambda v: shirt.ray_cast(v.co - v.normal * .004, v.normal, .06)[0] is not None
nk_ = [v for v in hm.verts if v.co.z < 1.60]; cov = {v: inside(v) for v in nk_}; seen = [v.co.copy() for v in nk_ if not cov[v]]; kd = _K(len(seen)); [kd.insert(c, n_) for n_, c in enumerate(seen)]; kd.balance(); far = lambda v: kd.find(v.co)[2]
dH = {v: far(v) if cov[v] else 0. for v in nk_}; flapH = [q for q in hm.faces if all(dH.get(v, 0) > .024 for v in q.verts)]; dL = {v: far(v) for q in low if abs(q.calc_center_median().x) < .2 and q.calc_center_median().z > 1.2 for v in q.verts}; flap = [q for q in low if all(dL.get(v, 0) > .024 for v in q.verts)]
for v in nk_: v.co -= v.normal * (.0035 * min(dH[v] / .008, 1))
print("trimmed under the collar: head faces", len(flapH), "of", sum(1 for q in hm.faces if all(v in dH for v in q.verts)), "old neck faces", len(flap), "of", len(low), "lowest visible neck %.3f" % min(c.z for c in seen))
SHAPED = hd_.data.shape_keys is not None; keep_ = [(v.index, v.co.copy()) for v in nk_]; dropH = [q.index for q in flapH]; hm.free()
if SHAPED:                                                                 # move every face shape the same way
    old = np.array([hd_.data.vertices[n_].co[:] for n_, _ in keep_]); new = np.array([c[:] for _, c in keep_]); dv = new - old; ix = [n_ for n_, _ in keep_]
    for kb in hd_.data.shape_keys.key_blocks:
        q = np.empty(len(kb.data) * 3, np.float32); kb.data.foreach_get("co", q); q = q.reshape(-1, 3); q[ix] += dv; kb.data.foreach_set("co", q.ravel())
for n_, c in keep_: hd_.data.vertices[n_].co = c
hm = bmesh.new(); hm.from_mesh(hd_.data); hm.faces.ensure_lookup_table(); bmesh.ops.delete(hm, geom=[hm.faces[n_] for n_ in dropH], context="FACES"); hm.to_mesh(hd_.data); hm.free()
bmesh.ops.delete(bm, geom=gone + flap, context="FACES"); bm.to_mesh(me); bm.free(); sk.name = "Skin"; print("old head faces taken out", len(gone), "neck faces kept", len(low), "of them trimmed under the collar", len(flap))

# ------------------------------------------------------------------ the cat: her bones join his skeleton, her coat her bones
r = np.load(CATD + "/rig.npz"); bn = [str(b) for b in r["bn"]]; bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
for n, p, h, t in zip(bn, r["bp"], r["bh"], r["bt"]): b = arm.data.edit_bones.new(n); b.head, b.tail = h + CATP, t + CATP; b.parent = arm.data.edit_bones[str(p) if str(p) in bn else "Root"]
bpy.ops.object.mode_set(mode="OBJECT"); before = set(bpy.data.objects); w = dict(np.load(CATD + "/whole.npz")); cat_look.dressed(w, CATD); new = sorted(set(bpy.data.objects) - before, key=lambda o: o.name); curves = [o for o in new if o.type == "CURVE"]
bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in curves]; bpy.context.view_layer.objects.active = curves[0]; bpy.ops.object.convert(target="MESH"); whisk = [o for o in bpy.context.selected_objects]; bpy.context.view_layer.objects.active = whisk[0]; bpy.ops.object.join(); wo = bpy.context.view_layer.objects.active; wo.name = "Cat_whiskers"
for o in [o for o in bpy.data.objects if o not in before]:
    kind = o.name.split(".")[0]; k = {"head": "V", "body": "BV", "fur_short": "coat", "fur_long": "coat", "ear_l": "ear_l", "ear_r": "ear_r"}.get(kind); n = len(o.data.vertices); side = "l" if n and o.data.vertices[0].co.x > 0 else "r"; W = np.zeros((n, len(bn)))
    if k: I, Wt = r["i_" + k], r["w_" + k]; pk = np.array(o["pick"]) if "pick" in o else np.arange(n); np.add.at(W, (np.repeat(np.arange(n), I.shape[1]), I[pk].ravel()), Wt[pk].ravel())
    else: W[:, bn.index("cat_eye_" + side if kind == "eye" and "cat_eye_" + side in bn else "cat_head")] = 1
    o.data.transform(Matrix.Translation(Vector(CATP))); bind(o, W, bn); o.name = {"head": "Cat_head", "body": "Cat_body", "fur_short": "Cat_fur_short", "fur_long": "Cat_fur", "eye": "Cat_eye_" + side}.get(kind, o.name if kind.startswith("Cat") else "Cat_" + kind)
    if "pick" in o: del o["pick"]
print("DUO", len(arm.data.bones), "bones; roots", [b.name for b in arm.data.bones if b.parent is None]); tot = 0
for o in bpy.data.objects:
    if o.type == "MESH": n = sum(len(p.vertices) - 2 for p in o.data.polygons); tot += n; free = sum(1 for v in o.data.vertices if not v.groups); print("PART %-16s %7d triangles, points without a bone %d" % (o.name, n, free))
print("ALL", tot); bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)

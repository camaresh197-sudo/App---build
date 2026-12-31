"""Cam for the game: about 100k triangles instead of 930k, eyes that blink, mouths that open, for him and for the cat.
blender -b Cam_full.blend --python lite.py -- OUT.blend [man] [cat]      (Cam_full = the dense build, see README)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lite_base import *; import lite_head as lh
ARG = sys.argv[sys.argv.index("--") + 1:]; OUT = ARG[0]; WHO = ARG[1:] or ["man", "cat"]; ARM = O["DuoRig"]; SC = bpy.context.scene; REP = {}
act = ARM.animation_data.action if ARM.animation_data else None
if ARM.animation_data: ARM.animation_data.action = None
for b in ARM.pose.bones: b.matrix_basis.identity()
bpy.context.view_layer.update()


def drop(*names):
    for n in names:
        if n in O: me = O[n].data; bpy.data.objects.remove(O[n]); me.users or bpy.data.meshes.remove(me)


def put(name, m, **k):
    if len({v for f in m.F for v in f}) < len(m.V): m = sub(m, range(len(m.F)))      # points that belong to nothing
    assert np.isfinite(m.V).all(), name
    old = O.get(name)
    if old: drop(name)
    o = write(name, m, ARM, **k); REP[name] = tris(m.F); return o


def pic(name, a, data=False, alpha=False):
    """float picture, rows from the top, into the file"""
    h, w = a.shape[:2]; im = bpy.data.images.get(name)
    if im and tuple(im.size) != (w, h): bpy.data.images.remove(im); im = None
    im = im or bpy.data.images.new(name, w, h, alpha=alpha); im.colorspace_settings.name = "Non-Color" if data else "sRGB"; q = np.ones((h, w, 4), np.float32); q[..., :a.shape[2]] = a; im.pixels.foreach_set(q[::-1].ravel()); im.update(); im.pack(); return im
def unpic(name): im = bpy.data.images[name]; w, h = im.size; q = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(q); return q.reshape(h, w, 4)[::-1].astype(float).copy()


def mat(name, im, rough=.5, spec=.3, normal=None, orm=None, sss=0, two=False, clip=False):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); o = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled"); nt.links.new(b.outputs[0], o.inputs[0]); t = nt.nodes.new("ShaderNodeTexImage"); t.image = im; nt.links.new(t.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = spec; b.inputs["Subsurface Weight"].default_value = sss; b.inputs["Subsurface Scale"].default_value = .004; m.use_backface_culling = not two
    if clip: nt.links.new(t.outputs[1], b.inputs["Alpha"])
    if normal: n = nt.nodes.new("ShaderNodeTexImage"); n.image = normal; k = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(n.outputs[0], k.inputs["Color"]); nt.links.new(k.outputs[0], b.inputs["Normal"])
    return m


def shoot_eye(o, B, name, size=512, wide=.0312):
    """the eye as seen straight from the front, without light: what the many-layered eye material shows, as one picture"""
    hid = {x: x.hide_render for x in O}; [setattr(x, "hide_render", x is not o) for x in O]; mt = o.data.materials[0]; nt = mt.node_tree; bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); em = nt.nodes.new("ShaderNodeEmission"); nt.links.new(bs.inputs["Base Color"].links[0].from_socket, em.inputs[0]); nt.links.new(em.outputs[0], out.inputs[0])
    was = (SC.view_settings.view_transform, SC.render.engine, SC.render.film_transparent, SC.render.resolution_x, SC.render.resolution_y, SC.render.filepath)
    cd = bpy.data.cameras.new("shot"); cd.type = "ORTHO"; cd.ortho_scale = wide; c = O.new("shot", cd); SC.collection.objects.link(c); c.location = B + np.array([0, -.5, 0]); c.rotation_euler = (np.pi / 2, 0, 0); SC.camera = c; r = SC.render; r.engine = "CYCLES"; SC.cycles.samples = 16; SC.cycles.use_denoising = False; r.resolution_x = r.resolution_y = size; r.resolution_percentage = 100; SC.view_settings.view_transform = "Standard"; SC.view_settings.look = "None"; r.film_transparent = True; r.image_settings.file_format = "PNG"; p = os.path.join(os.path.dirname(OUT), name + "_shot.png"); r.filepath = p; bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(p); im.colorspace_settings.name = "sRGB"; im.name = "tmp_shot"; a = unpic("tmp_shot"); bpy.data.images.remove(im); os.remove(p); bpy.data.objects.remove(c); SC.view_settings.view_transform, SC.render.engine, SC.render.film_transparent, SC.render.resolution_x, SC.render.resolution_y, SC.render.filepath = was; nt.links.new(bs.outputs[0], out.inputs[0])
    for x, h in hid.items(): x.hide_render = h
    al = a[..., 3]; yy, xx = np.mgrid[:size, :size]; ok = al > .99; rr = np.hypot(xx - size / 2, yy - size / 2)      # past the edge the white goes on
    from math import pi
    e = rr[ok].max() * .93; k = np.minimum(1, e / np.maximum(rr, 1)); X = np.clip((size / 2 + (xx - size / 2) * k).astype(int), 0, size - 1); Y = np.clip((size / 2 + (yy - size / 2) * k).astype(int), 0, size - 1); return a[Y, X, :3]


if "man" in WHO:
    BL, BR = np.array([.0352, -.0934, 1.6967]), np.array([-.0352, -.0934, 1.6967]); h = read(O["Head"]); d = lh.neck(h, edges(h.F)); h.V = h.V + d; lh.calm(h); eyes = {1: read(O["Eye_l"]), -1: read(O["Eye_r"])}; Ls = {s: lh.lids(h, eyes[s], s, B) for s, B in ((1, BL), (-1, BR))}
    cg = lh.cage(h, lambda c: False); lh.still(cg, list(Ls.values())); alb, orm = unpic("head_albedo.png")[..., :3], unpic("head_orm.png")[..., :3]
    for i, s in enumerate((1, -1)): cg = lh.put_lids(cg, h, Ls[s], alb, orm, i, (.60, .43, .39), (.33, .20, .155)) if i == 0 else lh.put_lids(M(cg.V, cg.F, cg.uv, cg.W, cg.K, None, None, cg.mat), h, Ls[s], alb, orm, i, (.60, .43, .39), (.33, .20, .155))
    lh.stubble(alb); pic("head_albedo.png", alb[..., :3]); pic("head_orm.png", orm[..., :3], True)
    shot = shoot_eye(O["Eye_l"], BL, "eye"); em = mat("cam_eye", pic("cam_eye", shot), .13, .14); a, b = lh.eye_mesh(eyes[1], BL, "eye_l"), lh.eye_mesh(eyes[-1], BR, "eye_r"); b.uv[:, 0] = 1 - b.uv[:, 0]; a.mat = b.mat = [em]; a.C = b.C = None; e = join([a, b]); e.C = None; e.N = None
    lash = []
    for n, s, top in (("Lashes", 1, 1), ("Lashes.001", 1, 0), ("Lashes.002", -1, 1), ("Lashes.003", -1, 0)):
        m = read(O[n]); V, F, K = lh.lash_strip(m, Ls[s], 1, top); q = "L" if s > 0 else "R"; KK = {"blink_" + q: K, "wink_" + q: K}; o_ = O[n].data.shape_keys.key_blocks if O[n].data.shape_keys else []
        root = V.reshape(-1, 7, 3)[:, :2].mean(1); LR = Ls[s]["V"]; sel = np.nonzero(Ls[s]["row"] == 2)[0]; j = near(tree(LR[sel]), root)[0]; off0 = len(cg.V)
        lash.append((V, F, KK, s, sel[j], m.mat, m.C[0]))
    lh.lining(cg); H = put("Head", cg)
    # lashes follow the edge of the lid in every other face shape as well
    ms = []; T = tree(cg.V)
    for V, F, KK, s, j, mt, c in lash:
        jj = near(T, Ls[s]["V"][j])[0]
        for k, D in cg.K.items():
            if not k.startswith(("blink", "wink")) and np.abs(D[jj]).max() > 1e-4: KK[k] = np.repeat(D[jj], 7, 0)
        ms.append(M(V, F, None, {"head": np.ones(len(V))}, KK, None, np.repeat(c[None], len(V), 0), mt))
    drop("Eye_l", "Eye_r", "Beard", "Beard_calm", *[o.name for o in O if o.name.startswith(("LidEdge", "Lashes"))]); lh.flat(e); put("Eyes", e); lm = join(ms); lm.N = None; put("Lashes", lm); bpy.data.materials["lash"].use_backface_culling = False
    sk = read(O["Skin"]); tl = read(O["Teeth_lower"]); lh.calm(sk); lh.calm(tl); lh.bite(tl, h); lh.tongue(sk, tl, mat("cam_tongue", pic("cam_tongue", lh.tonguepic()), .38, .3)); put("Skin", sk); put("Teeth_lower", tl)
if "cat" in WHO:
    import lite_cat as lc
    hd, bd, fl, fs = read(O["Cat_head"]), read(O["Cat_body"]), read(O["Cat_fur"]), read(O["Cat_fur_short"]); fur = join([fl, fs]); fp = unpic("fur.png")
    # what lies behind the eyeballs is never seen
    hd2, Ps = lc.openeyes(hd); V = hd2.V; q = np.stack([np.abs(V[:, 0] - lc.MOVE[0]), V[:, 1], V[:, 2]], 1); E_ = lc.EYEC[1] - [lc.MOVE[0], 0, 0]
    de = np.linalg.norm(q - E_, axis=1); mo = np.abs(V[:, 2] - lc.zmouth(V[:, 0])); face = S_(-.120, -.165, V[:, 1]); w = np.clip(.10 + .25 * face + .25 * S_(.030, .020, de) + .45 * S_(-.176, -.190, V[:, 1]) + .15 * S_(.006, .001, mo) * (V[:, 1] < -.16) * (q[:, 0] < .026), 0, 1)
    import pickle; CACHE = os.environ.get("LITE_CACHE", ""); got = pickle.load(open(CACHE, "rb")) if CACHE and os.path.exists(CACHE) else None      # LITE_CACHE=file: keeps the slow painting between runs while the rest is worked on
    if got: h, b, ph, pb = got
    else:
        h = lc.eyerings(lc.decimate(hd2, 5000, w), hd, Ps); b = lc.decimate(bd, 6000, .3 + .5 * S_(.07, .03, bd.V[:, 2])); print("CAT head", tris(h.F), "body", tris(b.F))
        dq = np.min([np.linalg.norm(h.V - lc.EYEC[s], axis=1) for s in (1, -1)], 0); mq = np.hypot(np.maximum(np.abs(h.V[:, 0] - lc.MOVE[0]) - lc.XC, 0), h.V[:, 2] - lc.zmouth(h.V[:, 0])) + 9 * (h.V[:, 1] > -.150); cm_ = S_(.006, .018, mq) * S_(.0215, .034, dq) * S_(-.186, -.165, h.V[:, 1]); lc.loft(h, fur, fp, .010, .85, cm_); lc.loft(b, fur, fp, .010, .65, S_(.02, .07, b.V[:, 2]))
        lc.unwrap(h); lc.unwrap(b); h.mat = b.mat = []; ph = lc.paint(h, 1024, 1024, hd, fur, fp); pb = lc.paint(b, 1024, 1024, bd, fur, fp); CACHE and pickle.dump((h, b, ph, pb), open(CACHE, "wb"))
    PHOTOS = os.environ.get("LITE_PHOTOS", ""); both = M(np.vstack([h.V, b.V]), h.F + [[v + len(h.V) for v in f] for f in b.F]); ph = lc.darkrim(h, lc.project(h, 1024, 1024, PHOTOS, "h", ph, both)); pb = lc.project(b, 1024, 1024, PHOTOS, "b", pb, both)
    huv, buv = h.uv.copy(), b.uv.copy(); hs, bs = M(h.V, h.F, huv), M(b.V, b.F, buv)
    # one picture for her: 2048 wide, head left, body right, a strip under them for lids, mouth and teeth
    TW, TH, ST = 2048, 1152, 128; pic_ = np.zeros((TH, TW, 3)); srgb = lambda a: np.where(a < .0031308, a * 12.92, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - .055); pic_[:1024, :1024], pic_[:1024, 1024:] = srgb(np.clip(ph, 0, 1)), srgb(np.clip(pb, 0, 1)); fit = lambda u, x0: np.stack([(x0 + u[:, 0] * 1024) / TW, (ST + u[:, 1] * 1024) / TH], 1); h.uv, b.uv = fit(h.uv, 0), fit(b.uv, 1024)
    cols = dict(lip=(.20, .12, .11), roof=(.72, .42, .41), floor=(.60, .30, .30), back=(.22, .07, .07), tooth=(.95, .92, .85), tongue=(.97, .66, .66)); uvat = {}
    for i, (n, c) in enumerate(cols.items()): x = 1100 + i * 64; pic_[1024 + 8:1024 + 72, x:x + 56] = c; uvat[n] = ((x + 28) / TW, 1 - (1024 + 40) / TH)
    cm = mat("cam_cat", pic("cam_cat", pic_), .75, .06); print("CAT picture ready")
    shut_ = M(h.V.copy(), [list(f) for f in h.F]); h, up, lo = lc.cut_mouth(h); jw = lc.jawshare(h.V); jw[up[1:-1]] = 0; e_ = lo[1:-1]; jw[e_] = 1 - .42 * S_(.006, lc.XC, np.abs(h.V[e_, 0] - lc.MOVE[0])); jw[[up[0], up[-1]]] = .45
    n0 = len(h.V); hn = h.N; upl, lol = h.V[up], h.V[lo]; full, base, bw = lc.bag(h, up, lo, uvat); nn = normals(full.V, full.F); full.N = np.vstack([hn, nn[base:]]); mp, tw = lc.mouthparts(uvat, upl, lol, shut_); DJ = lc.jaw(full.V, np.r_[jw, bw]); DT = lc.jaw(mp.V, tw)
    flat_ = lc.ct.fz(249.5) + lc.MOVE[2]; zl_ = lc.zmouth(full.V[base:, 0]); DJ[base:, 2] = lc.jaw(np.c_[full.V[base:, 0], full.V[base:, 1], np.full(len(bw), flat_ - .02)], bw)[:, 2] - np.maximum(zl_ - flat_, 0) * .85 * (bw > 0); t_ = lc.jaw(np.c_[mp.V[:, 0], mp.V[:, 1], np.full(len(tw), flat_ - .02)], tw); DT[:] = t_
    full.K = {"jawOpen": DJ}; mp.K = {"jawOpen": DT}; full.mat = mp.mat = b.mat = [cm]; full.C = b.C = None; whole = join([full, mp]); whole.C = None
    for s, q in ((1, "L"), (-1, "R")): whole.K["blink_" + q] = lc.blink(whole.V, s); whole.K["blink_" + q][base:] = 0
    F1 = lc.cards(fl, .41, 2, 1.8, 1, lambda P, L: np.clip(L / .025, .6, 1.8) * np.where(P[:, 1] < -.10, 1.4, 1), lc.crosses_lips); F2 = lc.cards(fs, .24, 1, 1.15, 2, lambda P, L: np.where(P[:, 1] < -.06, 2.2, 0) * np.clip(L / .010, .5, 1.6), lc.by_eye); F1.C[:, :3] *= .85; lc.tint(F2, hs, ph, 1024, .92); ff = join([F1, F2])
    n = len(ff.V); p = np.arange(n); e = edges(ff.F)
    for _ in range(12): q_ = p.copy(); np.minimum.at(q_, e[:, 0], p[e[:, 1]]); np.minimum.at(q_, e[:, 1], p[e[:, 0]]); p = q_[q_]
    root = ff.V[p]; ff.K = {"jawOpen": lc.jaw(root)}
    for s, q in ((1, "L"), (-1, "R")): ff.K["blink_" + q] = lc.blink(root, s)
    drop("Cat_head", "Cat_body", "Cat_fur_short"); put("Cat_fur", ff, colname="col"); put("Cat_head", whole); put("Cat_body", b)
    ey = join([lc.eyeball(read(O["Cat_eye_" + a]), s) for a, s in (("l", 1), ("r", -1))]); ey.C = None; sd = ey.V[:, 0] > lc.MOVE[0]; ey.K = {"blink_L": np.stack([0 * sd, .0018 * sd, 0 * sd], 1), "blink_R": np.stack([0 * sd, .0018 * ~sd, 0 * sd], 1)}; drop("Cat_eye_l", "Cat_eye_r"); put("Cat_eyes", ey)
    ears = [read(O[n]) for n in ("Cat_ear_l", "Cat_ear_l.001", "Cat_ear_r", "Cat_ear_r.001")]; er = join([lc.decimate(e_, 300) for e_ in ears]); drop("Cat_ear_l", "Cat_ear_l.001", "Cat_ear_r", "Cat_ear_r.001"); put("Cat_ears", er, colname="col"); bpy.data.materials["inner"].use_backface_culling = False
    wh = read(O["Cat_whiskers"]); wv = sub(wh, np.nonzero(wh.mi == 0)[0]); V = wv.V.reshape(-1, 78, 3); rr = V.reshape(len(V), 13, 6, 3) if len(V[0]) == 78 else None; pick_ = [0, 4, 8, 12]; rg = rr[:, pick_][:, :, [0, 2, 4]]; nw = len(rg); Vn = rg.reshape(-1, 3); Fn = [[i * 12 + a * 3 + j, i * 12 + a * 3 + (j + 1) % 3, i * 12 + (a + 1) * 3 + (j + 1) % 3, i * 12 + (a + 1) * 3 + j] for i in range(nw) for a in range(3) for j in range(3)]; wn = M(Vn, Fn, None, {"cat_head": np.ones(len(Vn))}, None, None, None, wv.mat, np.zeros(len(Fn), int)); root = rg[:, 0].mean(1); wn.K = {"jawOpen": np.repeat(lc.jaw(root), 12, 0), **{"blink_" + q: np.repeat(lc.blink(root, s), 12, 0) for s, q in ((1, "L"), (-1, "R"))}}; wn.C = None; wj = wn; put("Cat_whiskers", wj)
if "man" in WHO:
    import lite_cat as lc2
    # hair: whole strips, fewer steps along them, a few less and a little wider
    hr = read(O["Hair"]); put("Hair", lc2.cards(hr, .62, lambda rows: 2 if rows <= 5 else 3, 1.35, 4)); put("Brows", lc2.thin(read(O["Brows"]), .62, 1.3))
    def slim(n, t, keep=None):
        m = read(O[n]); used = np.zeros(len(m.V), bool); used[[v for f in m.F for v in f]] = True; m = m if used.all() else sub(m, range(len(m.F))); put(n, lc2.decimate(m, t, None if keep is None else keep(m.V)))
    for n, t in (("HairCap", 1300), ("Shirt", 7000), ("Jeans", 5600), ("Backpack", 5000), ("Phones", 2500), ("Shoes", 5800), ("Teeth_upper", 1200), ("Teeth_lower", 1200), ("EyeCorner", 300), ("EyeCorner.001", 300)): slim(n, t)
    for n in ("EyeCorner", "EyeCorner.001"): put(n, lh.tuck(read(O[n])))
    slim("Skin", 7500, lambda V: S_(.60, .66, np.abs(V[:, 0])) * .5 + .3)
    # under the shirt the skin stays a little below the cloth
    hd_ = read(O["Head"]); sh = read(O["Shirt"]); Ts = lc2.BVHTree.FromPolygons(sh.V.tolist(), sh.F); g = lc2.normals(hd_.V, hd_.F); lowv = np.nonzero(hd_.V[:, 2] < 1.56)[0]; d_ = np.zeros(len(hd_.V))
    for i in lowv:
        n_ = g[i]; r = Ts.ray_cast(lc2.Vector((hd_.V[i] - n_ * .012).tolist()), lc2.Vector(n_.tolist()), .04)
        if r[0] is not None: d_[i] = np.clip(.012 + .004 - r[3], 0, .014)
    d_ = np.maximum(d_, smooth(d_, edges(hd_.F), 2)); print("CAT neck pushed", int((d_ > 0).sum()), "points, up to %.1f mm" % (d_.max() * 1e3)); he = O["Head"].data; co = hd_.V - g * d_[:, None]
    for kb in (he.shape_keys.key_blocks if he.shape_keys else []): kb.data.foreach_set("co", (co + (hd_.K[kb.name] if kb.name in hd_.K else 0)).astype(np.float32).ravel())
    he.vertices.foreach_set("co", co.astype(np.float32).ravel()); he.update()
for o in O:
    if o.type == "MESH" and o.name not in REP: REP[o.name] = tris([p.vertices for p in o.data.polygons])
print("REPORT", sum(REP.values()), dict(sorted(REP.items(), key=lambda t: -t[1])))
if len(WHO) > 1: import apose, faces; apose.apply(ARM); faces.bake(); faces.play(None)
bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
for im in bpy.data.images: im.packed_file or im.source == "VIEWER" or im.pack()
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)

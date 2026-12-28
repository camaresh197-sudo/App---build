"""The cat: quad meshes from cat_sdf.py's surface, her own bones' weights, eyes with moving lids, teeth, tongue, whiskers and strand cards for the long coat."""
import bpy, os, math, hashlib, tempfile
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import cat_sdf as cs
from parts import grid, ball
R1 = (0, 1, 0, 1)
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


def seg(P, a, b):
    d = b - a; t = np.clip(((P - a) @ d) / max(d @ d, 1e-12), 0, 1); return np.linalg.norm(P - a - t[:, None] * d, axis=1), t


def quads(V, F, n, col, plane):
    """quad remesh, kept until the surface changes"""
    key = os.path.join(tempfile.gettempdir(), "duo_quad_%s.npz" % hashlib.md5(np.round(V, 5).tobytes() + repr((n, plane)).encode()).hexdigest()[:12])
    if os.path.exists(key): d = np.load(key); return d["V"], [tuple(f[f >= 0]) for f in d["F"]]
    import bmesh
    me = bpy.data.meshes.new("q"); me.from_pydata(V.tolist(), [], F.tolist()); b = bmesh.new(); b.from_mesh(me); bmesh.ops.smooth_vert(b, verts=b.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    c0, c1, side = plane; g = bmesh.ops.bisect_plane(b, geom=list(b.verts) + list(b.edges) + list(b.faces), plane_co=c0, plane_no=np.array(c1) * side, clear_inner=True); bmesh.ops.holes_fill(b, edges=[e for e in b.edges if e.is_boundary]); bmesh.ops.triangulate(b, faces=b.faces); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(me); me.transform(__import__('mathutils').Matrix.Scale(50, 4)); print("CAT part", len(b.verts), "open edges", sum(len(e.link_faces) != 2 for e in b.edges)); b.free(); o = bpy.data.objects.new("q", me); col.objects.link(o); bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    qf = lambda: bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=n, use_mesh_symmetry=False, use_preserve_sharp=False, use_preserve_boundary=False, smooth_normals=False, seed=3); r = qf()
    if "FINISHED" not in r: o.data.remesh_voxel_size = .0011 * 50; o.data.remesh_voxel_adaptivity = 0; bpy.ops.object.voxel_remesh(); r = qf()          # touching lips and the like: melt them into one clean skin first
    me = o.data; me.transform(__import__('mathutils').Matrix.Scale(1 / 50, 4))                                       # the solver rejects edges under 0.1 mm, so it works at 50x
    bv = BVHTree.FromPolygons(V.tolist(), F.tolist()); Q = np.array([bv.find_nearest(v.co)[0][:] for v in me.vertices]); f = -np.ones((len(me.polygons), 4), int)
    for i, p in enumerate(me.polygons): f[i, :len(p.vertices)] = p.vertices[:]
    print("QUADS", r, len(Q), len(f)); bpy.data.objects.remove(o); np.savez(key, V=Q, F=f); return Q, [tuple(x[x >= 0]) for x in f]


def earmask(q):
    """how far up the ear, and how much a point belongs to it (left side)"""
    a, b = [np.array(v) for v in cs.EAR]; l = np.linalg.norm(b - a); d = (b - a) / l; v = q - a; t = v @ d / l; h = np.linalg.norm(v - np.outer(v @ d, d), axis=1); r = .0265 - .0233 * np.clip(t, 0, 1) ** 1.25; return t, ss(.24, .42, t) * ss(r + .007, r + .003, h)


def fur(P, N):
    """for points on her skin: which way the coat lies, how long it is, how far it stands off, how thick the clumps are"""
    x, y, z = P.T; sx = np.sign(x); D = np.zeros_like(P); L = np.zeros(len(P)); lift = np.full(len(P), .30); dens = np.ones(len(P))
    H = np.array(cs.J["skull"]); nose = np.array(cs.J["nose"]); head = ss(-.128, -.146, y) * np.maximum(ss(.292, .306, z + .25 * (y + .16)), ss(-.172, -.184, y)); leg_f = ss(.185, .150, z) * (y < 0); leg_b = ss(.175, .140, z) * (y >= 0) * (y < .26); tl = ss(.205, .225, y) * (z > .12)
    # trunk: backwards and down the flank
    D += np.stack([.10 * sx, np.full(len(P), .85), -.25 - .75 * ss(.29, .20, z)], 1); L += .034 + .018 * ss(.26, .20, z)
    bel = ss(-.35, -.8, N[:, 2]) * ss(.13, .16, z); L += .022 * bel; D[bel > .5] = [0, .55, -1]
    ch = ss(-.075, -.115, y) * ss(.30, .27, z) * ss(.15, .175, z); D = D * (1 - ch[:, None]) + np.stack([.35 * sx * ss(.0, .03, np.abs(x)), np.full(len(P), -.10), np.full(len(P), -1.)], 1) * ch[:, None]; L = L * (1 - ch) + .056 * ch; lift += .12 * ch                 # the big ruff on her chest
    br = ss(.15, .19, y) * ss(.27, .24, z) * ss(.11, .15, z) * (1 - tl); L += .020 * br; D += br[:, None] * [0, .2, -.8]                                                                                                                         # breeches
    for g in (leg_f, leg_b):
        d = np.stack([0 * x, .28 + 0 * x, -1 + 0 * x], 1); l = .011 + .015 * ss(.2, .8, N[:, 1]) * ss(.05, .09, z) + .016 * ss(.09, .15, z); D = D * (1 - g[:, None]) + d * g[:, None]; L = L * (1 - g) + l * g; lift = lift * (1 - g) + .22 * g
    q = P - np.array([0, -.216, .314]); d = q - N * (q * N).sum(1, keepdims=True); hd = head[:, None]; cheek = ss(.024, .044, np.abs(x)) * ss(.362, .330, z) * ss(-.196, -.170, y); under = ss(.300, .288, z) * ss(-.200, -.180, y); bk = ss(-.170, -.140, y)
    l = .0092 + .034 * cheek + .018 * bk * ss(.372, .350, z) + .012 * under; D = D * (1 - hd) + (d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6) + np.stack([.15 * sx * cheek, .45 * cheek, -1.25 * cheek - .5 * under], 1)) * hd; L = L * (1 - head) + l * head; lift = lift * (1 - head) + (.20 + .10 * cheek) * head
    T_ = np.array(cs.TAIL); best = np.full(len(P), 9.); td = np.zeros_like(P); tt = np.zeros(len(P))
    for i in range(8):
        dd, t = seg(P, T_[i], T_[i + 1]); w = dd < best; best[w] = dd[w]; td[w] = (T_[i + 1] - T_[i]) / np.linalg.norm(T_[i + 1] - T_[i]); tt[w] = i + t[w]
    g = tl[:, None]; D = D * (1 - g) + (td + [0, 0, -.30]) * g; L = L * (1 - tl) + (.048 + .026 * ss(1, 5, tt)) * tl; lift = lift * (1 - tl) + .52 * tl; dens += 1.1 * tl + .3 * ch
    feet = ss(.030, .020, z); L *= 1 - .75 * feet; ear = earmask(P * np.stack([sx, 0 * x + 1, 0 * x + 1], 1))[1]; L = L * (1 - ear) + .0075 * ear; D[ear > .5] = [0, .15, 1]; dens *= (1 - .55 * ear * (N[:, 1] > -.1)) * (1 - .9995 * ear * (N[:, 1] < .05)) * (1 - .95 * feet)
    mz = head * ss(.030, .018, np.linalg.norm(P - [0, -.206, .308], axis=1)); L = L * (1 - mz) + .0040 * mz; lift *= 1 - .5 * mz; dens *= 1 + .5 * head * ss(-.17, -.19, y); dens *= 1 - .999 * ss(.0125, .0105, np.linalg.norm((P - cs.J["nose"]) * [1, .8, 1.3], axis=1)); e = np.minimum(*[np.linalg.norm(P - np.array(cs.SIDE["eye"]) * [s, 1, 1], axis=1) for s in (1, -1)]); dens *= ss(.0148, .0162, e); L = np.minimum(L, .0035 + .60 * np.maximum(e - .0143, 0) + 9 * (e > .035))
    dens *= 1 - .999 * ss(.0035, .0015, np.abs(z - .3035)) * ss(-.190, -.198, y) * (np.abs(x) < .019)               # keep the mouth line clear
    return D, L, lift, dens


def build(c, Part, cards):
    T, BI, col, C0 = c["T"], c["BI"], c["col"], c["CATP"]; d = c["CAT"]; nb = len(c["BN"]); rng = np.random.default_rng(21); V, F = d["V"], d["F"]; hinge = d["hinge"]; bn = [str(b) for b in d["bn"]]; bh, bt, br = d["bh"], d["bt"], d["brad"]
    cut = lambda P: (P[:, 1] + .131) * -.80 + (P[:, 2] - .300) * .60                         # plane through the neck; both parts overlap a little under the ruff
    no = (0, -.80, .60); parts = [quads(v, f, n, col, ((0, -.131 + sg * .0048, .300 - sg * .0036), no, sg)) for v, f, n, sg in ((d["HV"], d["HF"], 4300, 1), (V, F, 3300, -1))]
    P = np.vstack([parts[0][0], parts[1][0]]); n0 = len(parts[0][0]); faces = list(parts[0][1]) + [tuple(int(i) + n0 for i in f) for f in parts[1][1]]; ishead = np.arange(len(P)) < n0
    # ---- weights: nearness to every bone in units of the body's own thickness there, then smoothed along the surface
    W = np.zeros((len(P), nb)); acc = []
    for n, h, t, r in zip(bn, bh, bt, br):
        if r <= 0: acc.append(np.zeros(len(P))); continue
        dd, _ = seg(P, h, t); q = dd / (r * 1.0); side = 1.0
        if n.endswith("_l"): side = ss(-.004, .010, P[:, 0])
        elif n.endswith("_r"): side = ss(.004, -.010, P[:, 0])
        acc.append(np.exp(-(q / .62) ** 2 * 1.6) * side)
    acc = np.array(acc).T; E = np.array([(f[i], f[(i + 1) % len(f)]) for f in faces for i in range(len(f))]); deg = np.bincount(E.ravel(), minlength=len(P))[:, None]; acc /= np.maximum(acc.sum(1, keepdims=True), 1e-9)
    for _ in range(7): a = np.zeros_like(acc); np.add.at(a, E[:, 0], acc[E[:, 1]]); np.add.at(a, E[:, 1], acc[E[:, 0]]); acc = .4 * acc + .6 * a / np.maximum(deg, 1)
    for n, a in zip(bn, acc.T): W[:, BI[n]] = a
    hd = ishead * ss(.0, .022, cut(P)); W *= (1 - hd)[:, None]; W[:, BI["cat_head"]] += hd
    # jaw: whatever is nearer to the lower jaw's cones than to the skull's
    def group(g): m = np.full(len(P), 9.); [np.minimum(m, cs.rcone(P, a, b, ra, rb, sq), out=m) for a, b, ra, rb, sq, k, gg in cs.C if gg == g]; return m
    fr = ss(-.172, -.186, P[:, 1]) * ishead; j = ss(-.0025, .0025, group("head") - group("jaw")) * ss(-.160, -.178, P[:, 1]) * ishead * ss(.313, .306, P[:, 2]); k = [n for n in range(nb)]
    for s, sx in (("l", 1), ("r", -1)):
        q = P * [sx, 1, 1]; t_, a = earmask(q); a = a * ishead; b = ss(.45, .85, t_) * a; W *= (1 - a)[:, None]; W[:, BI["cat_ear_" + s]] += a - b; W[:, BI["cat_eartip_" + s]] += b
    W *= (1 - j)[:, None]; W[:, BI["cat_jaw"]] += j
    for n, cen, r, k, frm in (("cat_belly", (0, .030, .185), (.075, .11, .045), .45, None), ("cat_ruff", (0, -.150, .235), (.06, .05, .05), .45, None)): g = k * (1 - ss(.3, 1.1, np.linalg.norm((P - cen) / r, axis=1))) * ~ishead; W *= (1 - g)[:, None]; W[:, BI[n]] += g
    W /= W.sum(1, keepdims=True); shut = lambda q, w: q + (cs.rot(q, hinge, -float(d["open"])) - q) * np.asarray(w)[..., None]
    O = P.copy(); P = shut(P, j); p = Part(nb); tags = [T["cat"]] * len(faces); p.v = list(P); p.o = list(P); p.f = [list(f) for f in faces]; p.t = tags; p.u = [[(0, 0)] * len(f) for f in faces]; p.w = list(W)
    B = lambda **k: (lambda w: (w.__setitem__([BI[n] for n in k], list(k.values())), w)[1])(np.zeros(nb))
    # ---- eyes and lids
    q = Part(nb)
    for s, sx in (("l", 1), ("r", -1)):
        e = np.array(cs.SIDE["eye"]) * [sx, 1, 1]; w = B(**{"cat_eye_" + s: 1}); m = 22
        fwd, rt, up = cs.eyeframe(sx)
        q.om = lambda vs, e=e, sx=sx, rt=rt, up=up, fwd=fwd: [np.array([(v - e) @ rt, (v - e) @ up, (v - e) @ fwd]) for v in vs]
        ring = lambda th, r: [e + (rt * math.cos(a) + up * math.sin(a)) * r * math.sin(th) + fwd * r * math.cos(th) for a in np.linspace(0, 2 * math.pi, m, endpoint=False)]
        grid(q, [ring(th, .0118) for th in np.radians([5, 16, 28, 41, 56, 75, 100])], T["cateye"], w, R1, cap0=True, flip=True)
        for nme, e0, sg in (("cat_lidup_", 40, 1), ("cat_lidlow_", 38, -1)):                       # almond opening: both rims meet at the corners, the shells turn about the sideways axis
            rows = []; AZ = np.linspace(-100, 100, 21); lo_ = []
            def pt(az, el, r): a_, b_ = math.radians(az), math.radians(el); v = fwd * math.cos(b_) * math.cos(a_) + rt * math.cos(b_) * math.sin(a_) + up * math.sin(b_); return e + v * r
            edge = lambda az: sg * (e0 * max(0.0, math.cos(math.radians(min(abs(az) / 58, 1) * 90))) ** .70 - 2)
            for r, k_ in ((.0119, .07), (.0122, 0), (.0127, .015), (.0128, .30), (.0128, .62), (.0127, 1.0)): rows.append([pt(az, edge(az) + (sg * 88 - edge(az)) * k_, r) for az in AZ]); lo_ += [np.array([az, k_, 0]) for az in AZ]
            q.om = lambda vs, lo_=lo_: lo_
            grid(q, rows, T["catlid"], B(**{nme + s: 1}), R1, close=False, flip=sg < 0)
    q.om = None
    # ---- teeth, tongue
    def cone(a, b, r, w, tag, n=6): ax = np.array(b) - a; f = np.cross(ax, [1., 0, 0]); f /= np.linalg.norm(f); g = np.cross(ax, f); g /= np.linalg.norm(g); grid(q, [[np.array(a) + (f * math.cos(t) + g * math.sin(t)) * r for t in np.linspace(0, 2 * math.pi, n, endpoint=False)], [np.array(a) + ax * .6 + (f * math.cos(t) + g * math.sin(t)) * r * .6 for t in np.linspace(0, 2 * math.pi, n, endpoint=False)], [np.array(b) + (f * math.cos(t) + g * math.sin(t)) * r * .08 for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]], T[tag], w, R1, cap1=True)
    hw, jw = B(cat_head=1), B(cat_jaw=1)
    for sx in (1, -1): cone((sx * .0068, -.2005, .3045), (sx * .0070, -.2005, .2972), .0016, hw, "catteeth"); cone((sx * .0050, -.2000, .2965), (sx * .0052, -.2010, .3030), .0014, jw, "catteeth")
    for i in range(-2, 3): cone((i * .0018, -.2055, .3045), (i * .0018, -.2057, .3022), .0009, hw, "catteeth", 5); cone((i * .0016, -.2025, .2975), (i * .0016, -.2027, .2998), .0008, jw, "catteeth", 5)
    rows = []; wr = []
    for t, y in enumerate(np.linspace(-.170, -.1985, 7)):
        k = t / 6; r = .0062 * (1 - .45 * k ** 3); rows.append([np.array([r * math.cos(a), y, .2995 + .0022 * math.sin(a) * (1 - .3 * k) - .0010 * (abs(math.cos(a)) < .3) * (math.sin(a) > 0)]) for a in np.linspace(0, 2 * math.pi, 10, endpoint=False)]); wr.append(B(cat_tongue_1=1 - float(ss(.35, .65, k)), cat_tongue_2=float(ss(.35, .65, k))))
    grid(q, rows, T["cattongue"], np.array(wr), R1, cap0=True, cap1=True, flip=False); p.join(q)
    for o in (p,): o.v = [v + C0 for v in o.v]
    ob = [c["make"]("Cat", p.v, p.f, p.u, p.t, p.o, np.array(p.w))]; ob[0]["nh"] = len(parts[0][1])
    # ---- coat
    tri = np.array([(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)]); a = P[tri]; cr = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); ar = np.linalg.norm(cr, axis=1); vn = np.zeros_like(P)
    for i in range(3): np.add.at(vn, tri[:, i], cr)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12); N = 60000; k = rng.choice(len(tri), N, p=ar / ar.sum()); b = rng.dirichlet([1, 1, 1], N); Q = (P[tri[k]] * b[..., None]).sum(1); n = (vn[tri[k]] * b[..., None]).sum(1); n /= np.linalg.norm(n, axis=1, keepdims=True); wq = (W[tri[k]] * b[..., None]).sum(1); hdp = tri[k][:, 0] < n0
    ok = np.where(hdp, cut(Q) > 0, cut(Q) <= 0); D, L, lift, dens = fur(Q, n); ok &= rng.random(N) < dens / 1.9
    pick, cell = [], {}                                                                          # even spacing, closer where the coat is short
    for i in np.nonzero(ok)[0]:
        r = .0040 + .130 * min(L[i], .040) - .0020 * (dens[i] > 1.5); g = tuple((Q[i] // .013).astype(int)); near = [m for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for m in cell.get((g[0] + dx, g[1] + dy, g[2] + dz), ())]
        if all(np.linalg.norm(Q[i] - Q[m]) > r for m in near): pick.append(i); cell.setdefault(g, []).append(i)
    pick = np.array(pick); m = len(pick); print("FUR cards", m); f = Part(nb); jit = rng.normal(size=(m, 3)) * .22; ln = L[pick] * rng.uniform(.75, 1.25, m)
    own = cards(f, Q[pick], D[pick] / np.maximum(np.linalg.norm(D[pick], axis=1, keepdims=True), 1e-6) + jit, n[pick], ln, .0055 + ln * .40, T["cfur"], wq[pick], rng.integers(0, 6, m), lift[pick] * rng.uniform(.6, 1.5, m), seg=2, root=.0008); cn = n[pick][own]
    # ear tufts: long soft strands from the inner base; whiskers and brow hairs: fine, tapering, drooping curves
    ep, ed_, en, el = [], [], [], []
    for sx in (1, -1):
        for i in range(11): t = i / 10; ep.append([sx * (.0265 + .020 * t), -.1545 - .004 * math.sin(math.pi * t), .3755 + .006 * t]); ed_.append([sx * (.10 + .75 * t + rng.normal() * .12), -.25, 1]); en.append([sx * .15, -1, .2]); el.append(rng.uniform(.015, .026))
    en = np.array(en); en /= np.linalg.norm(en, axis=1, keepdims=True); r = cards(f, np.array(ep), np.array(ed_, float), en, np.array(el), np.full(len(el), .0085), T["cfur"], np.tile(B(cat_head=.35, cat_ear_l=0), (len(el), 1)) + np.array([B(**{"cat_ear_" + ("l" if q_[0] > 0 else "r"): .65}) for q_ in ep]), rng.integers(0, 6, len(el)), np.full(len(el), .10), seg=2); cn = np.vstack([cn, en[r]])
    wp, wd_, wn, wl, wc = [], [], [], [], []
    for sx in (1, -1):
        def on(px, pz): k_ = (np.abs(P[:n0, 0] - sx * px) < .0030) & (np.abs(P[:n0, 2] - pz) < .0030); return [sx * px, P[:n0][k_, 1].min() + .0008, pz]
        for px, pz, dx, dy, dz, ln_, cu_ in ((.0125, .3130, 1, -.10, .30, .052, -.42), (.0165, .3130, 1, .10, .24, .062, -.42), (.0205, .3115, 1, .25, .14, .066, -.38), (.0120, .3095, 1, -.12, .06, .058, -.42), (.0165, .3090, 1, .06, .00, .072, -.40), (.0205, .3075, 1, .22, -.08, .070, -.36), (.0125, .3060, 1, -.15, -.22, .056, -.38), (.0170, .3050, 1, .05, -.28, .066, -.34), (.0130, .3030, 1, -.15, -.60, .046, -.24)): wp.append(on(px, pz)); wd_.append([sx * dx, dy, dz + rng.normal() * .03]); wn.append([sx * -.10, -.30, 1]); wl.append(ln_); wc.append(cu_)
        for px, pz, dx, dz, ln_ in ((.0190, .3605, .30, 1, .034), (.0235, .3600, .55, 1, .042), (.0275, .3590, .85, 1, .036)): wp.append(on(px, pz)); wd_.append([sx * dx, -.18, dz]); wn.append([sx * -.75, -.45, .55]); wl.append(ln_); wc.append(-.26)
    wn = np.array(wn, float); wn /= np.linalg.norm(wn, axis=1, keepdims=True); r = cards(f, np.array(wp), np.array(wd_, float), wn, np.array(wl), np.full(len(wl), .00100), T["cwhisker"], np.tile(hw, (len(wl), 1)), np.zeros(len(wl)), np.array(wc), seg=6, taper=.88); cn = np.vstack([cn, wn[r]])
    f.v = [v + C0 for v in f.v]; o = c["make"]("Fur", f.v, f.f, f.u, f.t, f.o, np.array(f.w)); at = o.data.attributes.new("cardn", "FLOAT_VECTOR", "POINT"); at.data.foreach_set("vector", cn.ravel()); return ob + [o]

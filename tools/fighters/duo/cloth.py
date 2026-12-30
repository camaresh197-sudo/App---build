"""T-shirt (draped by a cloth simulation) and regular-fit jeans, both cut from the body's own quads."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def cut(bm, field):
    """split faces along field == 0"""
    val = {v: field(v.co) for v in bm.verts}
    for v in val:
        if abs(val[v]) < 1e-5: val[v] = 0.0
    es = list(bm.edges)
    for e in es:
        a, b = e.verts
        if val[a] * val[b] < 0:
            t = val[a] / (val[a] - val[b])
            if t < .25: a.co = a.co.lerp(b.co, t); val[a] = 0.0      # slide the corner onto the line instead of leaving a step
            elif t > .75: b.co = b.co.lerp(a.co, 1 - t); val[b] = 0.0
    for e in es:
        a, b = e.verts
        if val[a] * val[b] < 0: _, n = bmesh.utils.edge_split(e, a, val[a] / (val[a] - val[b])); val[n] = 0.0
    for f in list(bm.faces):
        z = [v for v in f.verts if val.get(v, 1) == 0.0]
        if len(z) == 2 and not any(set(e.verts) == set(z) for e in f.edges): bmesh.utils.face_split(f, z[0], z[1])
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if sum(val[v] for v in f.verts) < 0], context="FACES"); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")


def loops(bm):
    """ordered open border loops"""
    es = {e for e in bm.edges if len(e.link_faces) == 1}; out = []
    while es:
        e = es.pop(); a, b = e.verts; L = [a, b]
        while True:
            n = next((q for q in L[-1].link_edges if q in es), None)
            if n is None: break
            es.discard(n); v = n.other_vert(L[-1])
            if v is L[0]: break
            L.append(v)
        out.append(L)
    return out


def whole(e):
    """merging this edge keeps the cloth one clean sheet: its ends share no neighbours but the tips of its own triangles"""
    a, b = e.verts; A, B = ({x.other_vert(v) for x in v.link_edges} for v in (a, b)); return len(e.link_faces) == 2 and len(A & B) == sum(len(f.verts) == 3 for f in e.link_faces) and not any(len({a, b} & set(f.verts)) == 2 and e not in f.edges for f in a.link_faces) and all(len(x.link_edges) > 3 for x in A & B)


def slivers(bm, thin_=.0032):
    """merge away faces narrower than this: they lie flat at rest and flip over (a hard dark fleck) as soon as the cloth bends"""
    n = 0
    for _ in range(6):
        used, E = set(), []
        for f in bm.faces:
            e, l = min(f.edges, key=lambda e: e.calc_length()), max(e.calc_length() for e in f.edges)
            if l and f.calc_area() * (2 if len(f.edges) == 3 else 1) / l < thin_ and e.calc_length() < 2.2 * thin_ and not any(v.is_boundary for v in e.verts) and whole(e):
                near = {x for v in e.verts for k in v.link_edges for x in k.verts}
                if not near & used: used |= near; E.append(e)
        if not E: break
        n += len(E); bmesh.ops.collapse(bm, edges=E, uvs=True)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:]); bm.normal_update(); return n


def hem(bm, L, tag, T, depth, width=.0035, back=.024, uvl=None):
    """turn the edge under: a soft rolled lip, then cloth going back up inside"""
    bm.normal_update(); lt = bm.faces.layers.int["tag"]; Ls = set(L); n = len(L); rows = [L]; info = []; near = BVHTree.FromBMesh(bm)
    for v in L:
        inn = [e.other_vert(v).co for e in v.link_edges if e.other_vert(v) not in Ls]; d = (v.co - sum(inn, Vector()) / len(inn)).normalized() if inn else Vector((0, 0, -1)); info.append((v.co.copy(), d, v.normal.copy()))
    ed = {frozenset((L[i], L[(i + 1) % n])): L[i] for i in range(n)}; f0 = next(iter(next(e for e in L[0].link_edges if len(e.link_faces) == 1).link_faces)); flip = None
    for a, b in ((width, -.4 * width), (.4 * width, -depth), (-back * .6, -depth * 1.9)):
        rows.append([bm.verts.new(c + d * a + m * b) for c, d, m in info] if a > 0 else [bm.verts.new((lambda h: h[0] + h[1] * b)(near.find_nearest(c + d * a))) for c, d, m in info])      # the lining follows the cloth, or it pokes out through its folds
        for v, s in zip(rows[-1], L): v.copy_from(s) if False else None
    dl, ol = bm.verts.layers.deform.active, bm.verts.layers.float_vector["orig"]; new_ = {v for q in rows[1:] for v in q}; cloth_ = [v for v in bm.verts if v not in new_]; kd = KDTree(len(cloth_)); [kd.insert(v.co, i_) for i_, v in enumerate(cloth_)]; kd.balance()
    for r in rows[1:]:
        for v, s in zip(r, L):
            if r is rows[-1]: s = cloth_[kd.find(v.co)[1]]                         # moves with the cloth it lies behind
            v[ol] = s[ol]
            for k, w in s[dl].items(): v[dl][k] = w
    for i in range(n):
        j = (i + 1) % n; e = next((e for e in L[i].link_edges if e.other_vert(L[i]) is L[j]), None); lf = next(iter(e.link_faces)) if e else None
        fw = any(l.vert is L[i] and l.link_loop_next.vert is L[j] for l in lf.loops) if lf else True
        for a, b in zip(rows, rows[1:]):
            q = [a[j], a[i], b[i], b[j]] if fw else [a[i], a[j], b[j], b[i]]; f = bm.faces.new(q); f[lt] = tag; f.smooth = True
            if uvl and lf:
                uvd = {l.vert: l[uvl].uv.copy() for l in lf.loops}
                for l in f.loops: k = L[i] if l.vert in (a[i], b[i]) else L[j]; l[uvl].uv = uvd.get(k, next(iter(uvd.values())))
    return rows


def bodybvh(c, off=0.0):
    m = c["G"] == "body"; u = np.unique(c["F"][m]); inv = -np.ones(len(c["S"]), int); inv[u] = range(len(u)); return u, inv[c["F"][m]]


def push(bm, bv, gap, it=2):
    for _ in range(it):
        for v in bm.verts:
            q, n, i, d = bv.find_nearest(v.co)
            s = (v.co - q).dot(n); g = gap(v.co) if callable(gap) else gap
            if s < g and d < .06: v.co = v.co + n * (g - s)


def shirt(c):
    T, S, F, FT, VT, G, WM, ss, NK, col = [c[k] for k in ("T", "S", "F", "FT", "VT", "G", "WM", "ss", "NK", "col")]; armt, SL, HEM, neckline = c["armt"], c["SLEEVE"], c["HEM"], c["neckline"]
    m = np.nonzero(G == "body")[0]; q = S[F[m]].mean(1); m = m[(q[:, 2] > HEM - .08) & (q[:, 2] < NK[2] + .06) & (np.abs(q[:, 0]) < .42)]; used = np.unique(F[m]); inv = -np.ones(len(S), int); inv[used] = range(len(used))
    o = c["make"]("Shirt", S[used], inv[F[m]], VT[FT[m]], [T["shirt"]] * len(m), S[used], WM[used]); bm = bmesh.new(); bm.from_mesh(o.data)
    L_ = .30
    cut(bm, lambda p: (SL - armt(p)) * L_ if abs(p.x) > .17 else 1.0); cut(bm, lambda p: neckline(p) - p.z); cut(bm, lambda p: p.z - HEM)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True)
    for _ in range(3): bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update(); C = np.array([0, .005]); P = np.array([v.co[:] for v in bm.verts]); N = np.array([v.normal[:] for v in bm.verts]); at = np.array([armt(p) if abs(p[0]) > .15 else 0 for p in P])
    tor = 1 - ss(.10, .30, at); th = np.arctan2(P[:, 0], -(P[:, 1] - C[1])); r = np.linalg.norm(P[:, :2] - C, axis=1)
    ch = (np.abs(P[:, 2] - 1.27 - c["SOLE"]) < .03) & (at <= 0.02); bins = np.linspace(-math.pi, math.pi, 25); bc = (bins[1:] + bins[:-1]) / 2; Rc = np.array([r[ch & (np.abs((th - b + math.pi) % (2 * math.pi) - math.pi) < .2)].max(initial=0) for b in bc]); Rc = np.where(Rc == 0, np.median(Rc[Rc > 0]), Rc)
    rt = np.interp(th, bc, Rc, period=2 * math.pi) * (1.0 + .03 * ss(1.28, HEM, P[:, 2])); k = tor * ss(1.27 + c["SOLE"], 1.17 + c["SOLE"], P[:, 2]); rn = np.maximum(r + .012, rt * k + (r + .012) * (1 - k)); d = (P[:, :2] - C) / np.maximum(r, 1e-6)[:, None]; Q = P + N * .012 * (1 - k)[:, None]; Q[:, :2] = Q[:, :2] * (1 - k)[:, None] + (C + d * rn[:, None]) * k[:, None]
    for s in "lr":                                                            # wide sleeves
        a, b = c["HEAD"]["upperarm_" + s], c["HEAD"]["lowerarm_" + s]; u = (b - a) / np.linalg.norm(b - a); w = (np.sign(P[:, 0]) == (1 if s == "l" else -1)) * ss(.12, .75, at); ax = a + ((Q - a) @ u)[:, None] * u; R = Q - ax; l = np.linalg.norm(R, axis=1); Q = ax * w[:, None] + Q * (1 - w)[:, None] + (R / np.maximum(l, 1e-6)[:, None] * np.maximum(l + .010, .063)[:, None]) * w[:, None]
    for v, p in zip(bm.verts, Q): v.co = p
    bm.to_mesh(o.data); neck = [v.index for v in bm.verts if v.is_boundary and v.co.z > NK[2] - .12]; bm.free()
    # drape
    u, ff = bodybvh(c); me = bpy.data.meshes.new("col"); me.from_pydata(S[u].tolist(), [], ff.tolist()); me.update(); Bn = np.array([v.normal[:] for v in me.vertices]); z = S[u][:, 2]; me.vertices.foreach_set("co", (S[u] + Bn * (.003 + .008 * ss(1.03, .97, z))[:, None]).ravel()); body = bpy.data.objects.new("col", me); col.objects.link(body)
    cm = body.modifiers.new("c", "COLLISION"); body.collision.thickness_outer = .004; body.collision.cloth_friction = 12
    g = o.vertex_groups.new(name="PIN"); g.add(neck, 1.0, "REPLACE"); cl = o.modifiers.new("cl", "CLOTH"); s = cl.settings; s.vertex_group_mass = "PIN"; s.quality = 10; s.mass = .25; s.tension_stiffness = 18; s.compression_stiffness = 12; s.shear_stiffness = 6; s.bending_stiffness = .35; s.tension_damping = 12; s.air_damping = 2; cl.collision_settings.collision_quality = 4; cl.collision_settings.distance_min = .004; cl.collision_settings.use_self_collision = False
    sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 55; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = 55
    import hashlib, os, tempfile                                              # the drape is slow: keep it as long as body and cut stay the same
    key = os.path.join(tempfile.gettempdir(), "duo_drape_%s.npy" % hashlib.md5(np.round(np.concatenate([Q.ravel(), S[u].ravel()]), 5).tobytes()).hexdigest()[:12])
    if os.path.exists(key): co = np.load(key).ravel()
    else:
        for f in range(1, 56): sc.frame_set(f)
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); co = np.zeros(len(o.data.vertices) * 3); e.data.vertices.foreach_get("co", co); np.save(key, co)
    co = co.reshape(-1, 3); print("DRAPE moved mean %.4f max %.4f, hem z %.3f..%.3f" % (np.linalg.norm(co - Q, axis=1).mean(), np.linalg.norm(co - Q, axis=1).max(), co[:, 2].min(), co[P[:, 2] < HEM + .01][:, 2].max()))
    o.modifiers.remove(cl); o.vertex_groups.remove(g); sc.frame_set(1); bpy.data.objects.remove(body); o.data.vertices.foreach_set("co", co.ravel())
    bm = bmesh.new(); bm.from_mesh(o.data); ol = bm.verts.layers.float_vector["orig"]
    bv = BVHTree.FromPolygons(S[u].tolist(), ff.tolist()); bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=.35, use_axis_x=True, use_axis_y=True, use_axis_z=True); push(bm, bv, lambda p: .007 + .006 * float(ss(1.02, .95, p.z)))
    bm.to_mesh(o.data); bm.free(); thin(o, .55); bm = bmesh.new(); bm.from_mesh(o.data); ol = bm.verts.layers.float_vector["orig"]
    print('SHIRT loops', [(len(L), tuple(round(x, 2) for x in L[0].co)) for L in loops(bm)])
    for L in loops(bm):                                                       # even the borders
        for _ in range(4):
            q = [(L[i - 1].co + L[(i + 1) % len(L)].co) / 2 for i in range(len(L))]
            for v, p in zip(L, q): v.co = v.co.lerp(p, .45)
    print('SHIRT slivers merged', slivers(bm))
    low_ = [v for v in bm.verts if not v.is_boundary and v.co.z < HEM + .045]
    for _ in range(8): bmesh.ops.smooth_vert(bm, verts=low_, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=False)      # the band over the evened edge follows it: a dent there threw a hard dark fleck
    uvl = bm.loops.layers.uv.active
    for L in loops(bm):
        top = sum(v.co.z for v in L) / len(L) > NK[2] - .10 and abs(sum(v.co.x for v in L) / len(L)) < .05
        if top:                                                               # ribbed crew collar standing on the neck
            bm.normal_update(); lt = bm.faces.layers.int["tag"]; dl = bm.verts.layers.deform.active; n = len(L); Ls = set(L); info = []
            for v in L:
                inn = [e.other_vert(v).co for e in v.link_edges if e.other_vert(v) not in Ls]; d = (v.co - sum(inn, Vector()) / len(inn)).normalized() if inn else Vector((0, 0, 1)); p, nn, _, dd = bv.find_nearest(v.co); up = (Vector((0, 0, 1)) - nn * nn.z).normalized(); info.append((v.co.copy(), (d * .4 + up * .6).normalized(), nn.copy()))
            for _ in range(14): info = [((info[i][0] * 2 + info[i - 1][0] + info[(i + 1) % n][0]) / 4, (info[i][1] * 2 + info[i - 1][1] + info[(i + 1) % n][1]).normalized(), (info[i][2] * 2 + info[i - 1][2] + info[(i + 1) % n][2]).normalized()) for i in range(n)]      # one even ring: the cut leaves points a hair apart that lean differently, which showed as nicks
            for v, q in zip(L, info): v.co = q[0]
            rows = [L]
            for a, b in ((.0010, .0030), (.0060, .0040), (.0150, .0030), (.0168, .0008), (.0140, -.0010), (.0, -.0030)): rows.append([bm.verts.new(p + d * a + nn * b) for p, d, nn in info])
            for r in rows[1:]:
                for v, s_ in zip(r, L):
                    v[ol] = s_[ol]
                    for k_, w in s_[dl].items(): v[dl][k_] = w
            for i in range(n):
                j = (i + 1) % n; e = next(e for e in L[i].link_edges if e.other_vert(L[i]) is L[j]); lf = next(iter(e.link_faces)); fw = any(l.vert is L[i] and l.link_loop_next.vert is L[j] for l in lf.loops)
                for k_, (a, b) in enumerate(zip(rows, rows[1:])):
                    f = bm.faces.new([a[j], a[i], b[i], b[j]] if fw else [a[i], a[j], b[j], b[i]]); f[lt] = T["collar"]; f.smooth = True
                    for l in f.loops: l[uvl].uv = (.90 + .09 * ((i if l.vert in (a[i], b[i]) else i + 1) / n), .02 + .10 * ((k_ if l.vert in (a[i], a[j]) else k_ + 1) / 6))
        else: hem(bm, L, T["shirt"], T, .004, uvl=uvl)
    bm.normal_update(); bm.to_mesh(o.data); bm.free(); return o


def settle(o, c, pin, key_extra, frames, shrink, skin_gap, sett, hide=None):
    """run the cloth simulation once and keep the result until the inputs change"""
    import hashlib, os, tempfile
    S = c["S"]; u, ff = bodybvh(c); me = bpy.data.meshes.new("col"); me.from_pydata(S[u].tolist(), [], ff.tolist()); me.update(); Bn = np.array([v.normal[:] for v in me.vertices]); g_ = skin_gap(S[u]); cc = S[u] + Bn * g_[:, None]
    P = np.array([v.co[:] for v in o.data.vertices]); key = os.path.join(tempfile.gettempdir(), "duo_drape_%s.npy" % hashlib.md5((np.round(np.concatenate([P.ravel(), cc.ravel(), shrink]), 5).tobytes() + repr((sett, frames, key_extra)).encode())).hexdigest()[:12])
    if os.path.exists(key): return np.load(key)
    me.vertices.foreach_set("co", cc.ravel()); body = bpy.data.objects.new("col", me); c["col"].objects.link(body); body.modifiers.new("c", "COLLISION"); body.collision.thickness_outer = .004; body.collision.cloth_friction = 15
    g = o.vertex_groups.new(name="PIN"); [g.add([int(i)], float(w), "REPLACE") for i, w in enumerate(pin) if w > 0]; h = o.vertex_groups.new(name="SHR"); [h.add([int(i)], float(w), "REPLACE") for i, w in enumerate(shrink)]
    cl = o.modifiers.new("cl", "CLOTH"); s = cl.settings; s.vertex_group_mass = "PIN"; s.vertex_group_shrink = "SHR"; s.shrink_min = 0; s.shrink_max = sett.pop("grow")
    for k, v in sett.items(): setattr(s, k, v)
    cl.collision_settings.collision_quality = 4; cl.collision_settings.distance_min = .004; cl.collision_settings.use_self_collision = False; sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = frames; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = frames
    for f in range(1, frames + 1): sc.frame_set(f)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); co = np.zeros(len(P) * 3); e.data.vertices.foreach_get("co", co); co = co.reshape(-1, 3); np.save(key, co); o.modifiers.remove(cl); o.vertex_groups.remove(g); o.vertex_groups.remove(h); sc.frame_set(1); bpy.data.objects.remove(body); return co


def jeans(c):
    T, S, F, FT, VT, G, WM, ss, col, H = [c[k] for k in ("T", "S", "F", "FT", "VT", "G", "WM", "ss", "col", "HEAD")]; W0, H0, HE = .995, .20, .104
    m = np.nonzero(G == "body")[0]; q = S[F[m]].mean(1); m = m[(q[:, 2] < W0 + .08) & (q[:, 2] > H0 - .08) & (np.abs(q[:, 0]) < .36)]; used = np.unique(F[m]); inv = -np.ones(len(S), int); inv[used] = range(len(used))
    o = c["make"]("Jeans", S[used], inv[F[m]], VT[FT[m]], [T["jeans"]] * len(m), S[used], WM[used]); bm = bmesh.new(); bm.from_mesh(o.data); cut(bm, lambda p: W0 - p.z); cut(bm, lambda p: p.z - H0)
    keepc = max(islands(bm), key=len); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in keepc], context="VERTS"); iron(bm); ol, dl, tl = bm.verts.layers.float_vector["orig"], bm.verts.layers.deform.active, bm.faces.layers.int["tag"]
    for L in loops(bm):                                                       # the lower leg continues as a straight tube down to the hem
        if L[0].co.z > .5: continue
        s = "l" if L[0].co.x > 0 else "r"; k, a = H["calf_" + s], H["foot_" + s]; ax = lambda z: Vector((float(np.interp(z, [a[2], k[2]], [a[0], k[0]])), float(np.interp(z, [a[2], k[2]], [a[1], k[1]])) + .004, 0)); prev = L; nl = len(L); w_ = [dict(v[dl].items()) for v in L]
        for z in np.linspace(H0, HE, 6)[1:]:
            row = []
            for v0, w in zip(L, w_):
                d = Vector((v0.co.x, v0.co.y, 0)) - ax(H0); p = ax(z) + d; p.z = float(z); v = bm.verts.new(p); v[ol] = p
                for g, x in w.items(): v[dl][g] = x
                row.append(v)
            for i in range(nl):
                j = (i + 1) % nl; e = next(e for e in prev[i].link_edges if e.other_vert(prev[i]) is prev[j]); lf = e.link_faces[0]; fw = any(l.vert is prev[i] and l.link_loop_next.vert is prev[j] for l in lf.loops); f = bm.faces.new([prev[j], prev[i], row[i], row[j]] if fw else [prev[i], prev[j], row[j], row[i]]); f[tl] = T["jeans"]; f.smooth = True
            prev = row
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True)
    for _ in range(8): bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary and v.co.z > .60], factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update(); P = np.array([v.co[:] for v in bm.verts]); N = np.array([v.normal[:] for v in bm.verts]); z = P[:, 2]; Q = P + N * (.008 + .006 * ss(.95, .80, z))[:, None]
    for s, sx in (("l", 1), ("r", -1)):
        h, k, a = H["thigh_" + s], H["calf_" + s], H["foot_" + s]; zz = np.array([a[2], k[2], h[2]]); ax = np.stack([np.interp(z, zz, [a[i], k[i], h[i]]) for i in range(2)], 1); ax[:, 1] += .010 * ss(.45, .15, z)
        R = Q[:, :2] - ax; l = np.linalg.norm(R, axis=1); rm = np.interp(z, [.10, .20, .34, .50, .62, .74, .80], [.0640, .0640, .0670, .0715, .081, .090, .05]); w = (np.sign(P[:, 0]) == sx) * ss(.80, .66, z); x = l - rm; rs = rm + .5 * (x + np.sqrt(x * x + .008 ** 2)); Q[:, :2] = Q[:, :2] * (1 - w)[:, None] + (ax + R / np.maximum(l, 1e-6)[:, None] * rs[:, None]) * w[:, None]
    Q[:, 2] += .020 * ss(.16, .10, z) * ss(.0, -.07, Q[:, 1] - np.where(P[:, 0] > 0, H["foot_l"][1], H["foot_r"][1]))          # the hem rises over the instep
    for v, p in zip(bm.verts, Q): v.co = p
    bm.to_mesh(o.data); bm.free(); pin = np.maximum(ss(.90, .955, z), ss(HE + .012, HE + .002, z)); shr = np.interp(z, [.12, .30, .50, .62, .80, .9], [1, .9, .60, .42, .20, 0])
    co = settle(o, c, pin, 1, 50, shr, lambda p: .002 + .009 * ss(.13, .11, p[:, 2]), dict(grow=-.13, quality=8, mass=.35, tension_stiffness=25, compression_stiffness=20, shear_stiffness=12, bending_stiffness=1.2, tension_damping=15, compression_damping=15, air_damping=3))
    print("JEANS drape: mean %.4f max %.4f hem %.3f..%.3f" % (np.linalg.norm(co - Q, axis=1).mean(), np.linalg.norm(co - Q, axis=1).max(), co[:, 2].min(), co[z < HE + .002][:, 2].max())); o.data.vertices.foreach_set("co", co.ravel())
    # regular-fit folds: stacked over the shoe, creased behind the knee and at the hip
    rad = np.zeros(len(co)); dn = np.zeros((len(co), 3))
    for s, sx in (("l", 1), ("r", -1)):
        h, k, a = H["thigh_" + s], H["calf_" + s], H["foot_" + s]; z = co[:, 2]; zz = [a[2], k[2], h[2]]; ax = np.stack([np.interp(z, zz, [a[i], k[i], h[i]]) for i in range(2)], 1); R = co[:, :2] - ax; l = np.maximum(np.linalg.norm(R, axis=1), 1e-6); th = np.arctan2(R[:, 0] * sx, -R[:, 1]); w = (np.sign(P[:, 0]) == sx) * ss(.84, .76, z); f = 0
        for z0, am, wd, tl, ph, lo in ((.128, .0075, .009, .010, .3, .35), (.158, .0070, .010, .014, 2.8, .30), (.190, .0062, .011, .016, 4.6, .25), (.226, .0050, .012, .020, 1.4, .15), (.268, .0038, .014, .022, 3.4, .1), (.318, .0026, .016, .024, 5.2, 0), (.468, .0042, .012, .020, 3.0, 0), (.505, .0052, .013, -.018, 3.3, 0), (.545, .0042, .014, .022, 2.8, 0), (.585, .0028, .016, .03, 3.6, 0), (.735, .0036, .015, .045, .6, 0), (.775, .0034, .016, .05, .2, 0)):
            loc = lo + (1 - lo) * np.clip(.25 + .85 * np.cos(th - ph + (0 if s == "l" else .5)), 0, 1); c_ = z0 + tl * np.sin(th + ph) + .004 * np.sin(3 * th + ph); f = f + 1.7 * am * loc * (np.exp(-((z - c_) / wd) ** 2) - .55 * np.exp(-((z - c_ - 1.55 * wd) / (wd * .8)) ** 2))
        dn[:, :2] += (R / l[:, None]) * (f * w * ss(HE + .004, HE + .020, z))[:, None]
    co = co + dn; c_ = ss(.105, .0, np.abs(co[:, 0])) * ss(.76, .845, co[:, 2]) * ss(.955, .87, co[:, 2]); co[:, 2] -= .046 * c_          # the rise hangs lower than the body's crotch
    o.data.vertices.foreach_set("co", co.ravel())
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=.15, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    u, ff = bodybvh(c); bv = BVHTree.FromPolygons(S[u].tolist(), ff.tolist())
    for v in bm.verts:                                                        # never inside the leg; the foot is hidden by the shoe
        if v.co.z > .20: q, n, i, d = bv.find_nearest(v.co); s_ = (v.co - q).dot(n); v.co = v.co + n * max(0, .005 - s_) if d < .06 else v.co
    bm.to_mesh(o.data); bm.free(); thin(o, .62); bm = bmesh.new(); bm.from_mesh(o.data)
    print('JEANS slivers merged', slivers(bm))
    uvl = bm.loops.layers.uv.active; print('JEANS loops', [(len(L), tuple(round(x, 2) for x in L[0].co)) for L in loops(bm)])
    for L in loops(bm): hem(bm, L, T["jeans"], T, .004, back=.03, uvl=uvl)
    bm.normal_update(); bm.to_mesh(o.data); bm.free(); return o


def iron(bm, n=6):
    for L in loops(bm):
        for _ in range(n):
            q = [(L[i - 1].co + L[(i + 1) % len(L)].co) / 2 for i in range(len(L))]
            for v, p in zip(L, q): v.co = v.co.lerp(p, .5)


def thin(o, ratio):
    m = o.modifiers.new("d", "DECIMATE"); m.ratio = ratio; m.use_collapse_triangulate = False; dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); o.modifiers.remove(m); o.data = me; return o


def islands(bm):
    left = set(bm.verts); out = []
    while left:
        st = [left.pop()]; s = set(st)
        while st:
            for e in st.pop().link_edges:
                for v in e.verts:
                    if v in left: left.discard(v); s.add(v); st.append(v)
        out.append(s)
    return out

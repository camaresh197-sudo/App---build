"""The cat for the game: her dense shape brought down to a few thousand triangles with her whole coat painted on, a mouth cut open along the traced mouth line, lids that slide over the eyeballs."""
import os, tempfile, bmesh
from lite_base import *; import cat_trace as ct
MOVE = np.array([.52, .0200, .0155])                                      # from the traced drawing to where she stands
EYEC, EYER = {1: np.array([.5449, -.1524, .3585]), -1: np.array([.4951, -.1524, .3585])}, .0126
XC = 25.5 * ct.PX; HINGE = np.array([.52, -.138, .3277])
_d = np.array([0, 5, 10, 16, 22, 27, 60.]); _h = np.array([243.5, 246, 248.4, 250.2, 250.8, 249, 240.])
def zmouth(x): return ct.fz(np.interp(np.abs(x - MOVE[0]) / ct.PX, _d, _h)) + MOVE[2]


def almond(s, n=48):
    """the eye's opening, seen from the front: closed line of x, z"""
    up, lo = np.array(ct.EYE_UP, float), np.array(ct.EYE_LOW, float)
    def even(p, k): c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; t = np.linspace(0, c[-1], k); return np.stack([np.interp(t, c, p[:, i]) for i in (0, 1)], 1)
    f = lambda p: np.stack([MOVE[0] + s * p[:, 0] * ct.PX, ct.fz(p[:, 1]) + MOVE[2]], 1); return f(even(up, n)), f(even(lo, n))


def decimate(m, target, w=None, sym=False):
    """Blender's edge collapse; w = 0..1, where the detail should stay"""
    o = write("tmp_dec", M(m.V, m.F, m.uv, None, None, None, m.C, m.mat, m.mi)); md = o.modifiers.new("d", "DECIMATE"); md.ratio = min(1, target / tris(m.F)); md.use_collapse_triangulate = True
    if w is not None: g = o.vertex_groups.new(name="w"); r = np.round(1 - np.clip(w, 0, 1), 2); [g.add([int(i) for i in np.nonzero(r == v)[0]], float(v), "REPLACE") for v in np.unique(r)]; md.vertex_group = "w"; md.vertex_group_factor = 1.0
    bpy.context.view_layer.update(); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = bpy.data.meshes.new_from_object(e); o2 = O.new("tmp_dec2", me); q = read(o2); bpy.data.objects.remove(o2); bpy.data.objects.remove(o); q.mat = m.mat; return carry(m, q)


def carry(src, q, T=None):
    """weights and normals of the dense mesh at the points of the light one"""
    F = np.array([[f[0], f[i], f[i + 1]] for f in src.F for i in range(1, len(f) - 1)]); T = T or BVHTree.FromPolygons(src.V.tolist(), F.tolist()); n = len(q.V); fi = np.zeros(n, int); w = np.zeros((n, 3))
    for i, p in enumerate(q.V): r = T.find_nearest(Vector(p.tolist())); fi[i] = r[2]; a, b, c = src.V[F[r[2]]]; k = np.linalg.lstsq(np.stack([a - c, b - c], 1), np.array(r[0]) - c, rcond=None)[0]; w[i] = [k[0], k[1], 1 - k.sum()]
    w = np.clip(w, 0, 1); w /= w.sum(1, keepdims=True); at = lambda A: (A[F[fi]] * (w if A.ndim == 1 else w[..., None])).sum(1); q.W = {b: at(x) for b, x in src.W.items()}
    if src.N is not None: q.N = at(src.N); q.N /= np.maximum(np.linalg.norm(q.N, axis=1, keepdims=True), 1e-9)
    if src.C is not None: q.C = at(src.C)
    q.K = {k: at(x) for k, x in src.K.items()}; return q


def unwrap(m, angle=66, margin=.006):
    """flat pieces for painting on; gives m.uv per corner in 0..1"""
    o = write("tmp_uv", M(m.V, m.F)); o.data.uv_layers.new(name="uv"); bpy.context.view_layer.objects.active = o; bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=np.radians(angle), island_margin=margin, area_weight=.3, scale_to_bounds=False); bpy.ops.object.mode_set(mode="OBJECT")
    q = read(o); bpy.data.objects.remove(o); m.uv = q.uv; m.F = q.F; u = m.uv; lo, hi = u.min(0), u.max(0); m.uv = (u - lo) / (hi - lo).max() * .992 + .004; return (m.uv.max(0))


def texels(m, w, h):
    """for every texel: triangle, and place on it"""
    F, U = [], []; st = 0
    for f in m.F:
        for i in range(1, len(f) - 1): F.append([f[0], f[i], f[i + 1]]); U.append([m.uv[st], m.uv[st + i], m.uv[st + i + 1]])
        st += len(f)
    F, U = np.array(F), np.array(U) * [w, h]; tid = -np.ones((h, w), int); B = np.zeros((h, w, 3))
    for t in range(len(F)):
        a, b, c = U[t]; x0, y0 = np.floor(U[t].min(0) - 1).astype(int); x1, y1 = np.ceil(U[t].max(0) + 1).astype(int); x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, w), min(y1, h)
        if x1 <= x0 or y1 <= y0: continue
        X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-12: continue
        v = ((X - a[0]) * (c[1] - a[1]) - (Y - a[1]) * (c[0] - a[0])) / d; k = ((b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])) / d; u = 1 - v - k; e = np.minimum(np.minimum(u, v), k); size = np.sqrt(abs(d)); ok = e > -.8 / max(size, 1); s = tid[y0:y1, x0:x1]; ok &= (s < 0) | (e > 0); s[ok] = t; B[y0:y1, x0:x1][ok] = np.clip(np.stack([u, v, k], -1), 0, 1)[ok]
    B /= np.maximum(B.sum(-1, keepdims=True), 1e-9); return F, tid, B


def paint(m, w, h, skin, fur, furpic, reach=.011):
    """what is seen looking straight at each spot from outside the coat: the first hair that is there, else the skin. Runs on all cores"""
    F, tid, B = texels(m, w, h); ys, xs = np.nonzero(tid >= 0); t = tid[ys, xs]; b = B[ys, xs][..., None]; P = (m.V[F[t]] * b).sum(1); N = (m.N[F[t]] * b).sum(1); N /= np.linalg.norm(N, axis=1, keepdims=True)
    Ts = BVHTree.FromPolygons(skin.V.tolist(), skin.F); Sf = np.array(skin.F); Ff = np.array([[f[0], f[i], f[i + 1]] for f in fur.F for i in range(1, len(f) - 1)]); st = np.cumsum([0] + [len(f) for f in fur.F]); Uf = np.array([[fur.uv[st[j]], fur.uv[st[j] + i], fur.uv[st[j] + i + 1]] for j, f in enumerate(fur.F) for i in range(1, len(f) - 1)]); Tf = BVHTree.FromPolygons(fur.V.tolist(), Ff.tolist()); H, W_ = furpic.shape[:2]
    def bar(V, tri, p): a, b_, c = V[tri]; k = np.linalg.lstsq(np.stack([a - c, b_ - c], 1), p - c, rcond=None)[0]; k = np.clip([k[0], k[1], 1 - k.sum()], 0, 1); return k / k.sum()
    n = len(P); cpu = 4; tmp = tempfile.mkdtemp(dir="/dev/shm"); kids = []
    for c in range(cpu):
        pid = os.fork()
        if pid: kids.append(pid); continue
        try:
            ix = np.arange(c, n, cpu); out = np.zeros((len(ix), 4), np.float32)
            for o, i in enumerate(ix):
                p, nn = P[i], N[i]; q = Vector((p + nn * reach).tolist()); d = Vector((-nn).tolist()); left = reach + .006; got = None
                for _ in range(7):
                    r = Tf.ray_cast(q, d, left)
                    if r[0] is None: break
                    k = bar(fur.V, Ff[r[2]], np.array(r[0])); uv = (Uf[r[2]] * k[:, None]).sum(0); px = furpic[int(np.clip((1 - uv[1]) * H, 0, H - 1)), int(np.clip(uv[0] * W_, 0, W_ - 1))]
                    if px[3] > .4: up = left - r[3]; got = (fur.C[Ff[r[2]]][:, :3] * k[:, None]).sum(0) * px[:3] / .74 * (.85 + .15 * min(1, max(up, 0) / .006)); break
                    left -= r[3] + 2e-5; q = r[0] + d * 2e-5
                    if left <= 0: break
                if got is None: r = Ts.find_nearest(Vector(p.tolist())); k = bar(skin.V, Sf[r[2]], np.array(r[0])); got = (skin.C[Sf[r[2]]][:, :3] * k[:, None]).sum(0); out[o, 3] = 0
                else: out[o, 3] = 1
                out[o, :3] = got
            np.save(f"{tmp}/{c}.npy", out)
        finally: os._exit(0)
    [os.waitpid(p, 0) for p in kids]; res = np.zeros((n, 4), np.float32)
    for c in range(cpu): res[np.arange(c, n, cpu)] = np.load(f"{tmp}/{c}.npy"); os.remove(f"{tmp}/{c}.npy")
    os.rmdir(tmp); im = np.zeros((h, w, 3)); im[ys, xs] = res[:, :3]; done = tid >= 0
    for _ in range(10):                                                  # colour runs on past the edge of each piece
        s = np.zeros_like(im); k = np.zeros((h, w))
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)): D = np.roll(done, (dy, dx), (0, 1)); s += np.roll(im, (dy, dx), (0, 1)) * D[..., None]; k += D
        new = ~done & (k > 0); im[new] = s[new] / k[new][:, None]; done |= new
    im[~done] = im[tid >= 0].mean(0); print("CATPAINT", n, "texels, hair on", round(float(res[:, 3].mean()), 2)); return im[::-1]      # rows from the top


def loft(m, fur, furpic, cap, share, calm):
    """the light mesh comes up from the skin to about where the coat's surface was. calm = 0..1 per point, 0 = stays"""
    Ff = np.array([[f[0], f[i], f[i + 1]] for f in fur.F for i in range(1, len(f) - 1)]); st = np.cumsum([0] + [len(f) for f in fur.F]); Uf = np.array([[fur.uv[st[j]], fur.uv[st[j] + i], fur.uv[st[j] + i + 1]] for j, f in enumerate(fur.F) for i in range(1, len(f) - 1)]); T = BVHTree.FromPolygons(fur.V.tolist(), Ff.tolist()); H, W_ = furpic.shape[:2]; rng = np.random.default_rng(0); N = smooth(m.N, edges(m.F), 4); N /= np.linalg.norm(N, axis=1, keepdims=True); up = np.zeros(len(m.V))
    for i in range(len(m.V)):
        if calm[i] < .01: continue
        hs = []
        for _ in range(9):
            o = rng.normal(0, .0022, 3); o -= N[i] * (o @ N[i]); q = Vector((m.V[i] + o + N[i] * .030).tolist()); d = Vector((-N[i]).tolist()); left = .030; got = 0.
            for _ in range(9):
                r = T.ray_cast(q, d, left)
                if r[0] is None: break
                A = fur.V[Ff[r[2]]]; k = np.linalg.lstsq(np.stack([A[0] - A[2], A[1] - A[2]], 1), np.array(r[0]) - A[2], rcond=None)[0]; uv = Uf[r[2]][0] * k[0] + Uf[r[2]][1] * k[1] + Uf[r[2]][2] * (1 - k.sum()); left -= r[3]
                if furpic[int(np.clip((1 - uv[1]) * H, 0, H - 1)), int(np.clip(uv[0] * W_, 0, W_ - 1)), 3] > .4: got = left; break
                q = r[0] + d * 2e-5; left -= 2e-5
                if left <= 0: break
            hs.append(got)
        up[i] = np.median(hs)
    up = smooth(np.minimum(up, cap), edges(m.F), 6) * share * calm; m.V = m.V + N * up[:, None]; print("CATLOFT up to %.1f mm, middle %.1f" % (up.max() * 1e3, np.median(up) * 1e3)); g = normals(m.V, m.F); m.N = g * .6 + m.N * .4; m.N /= np.linalg.norm(m.N, axis=1, keepdims=True); return m


def project(m, w, h, folder, kind, old, whole):
    """paint from the photographs of the dense cat (lite_photo.py): each spot from the views that look at it most squarely and are not blocked"""
    import glob
    F, tid, B = texels(m, w, h); ys, xs = np.nonzero(tid >= 0); b = B[ys, xs][..., None]; t = F[tid[ys, xs]]; P = (m.V[t] * b).sum(1); N = (m.N[t] * b).sum(1); N /= np.linalg.norm(N, axis=1, keepdims=True); T = BVHTree.FromPolygons(whole.V.tolist(), whole.F); C = np.zeros((len(P), 3)); W = np.zeros(len(P))
    for f in sorted(glob.glob(folder + "/*.npz")):
        z = np.load(f); k = str(z["kind"]); 
        if kind == "h" and k != "h": continue
        d = z["d"].astype(float); g = np.clip(N @ d - .12, 0, 1) ** 9 * (1 if k == kind else 3); ix = np.nonzero(g > 1e-4)[0]; Mi = np.linalg.inv(z["m"].astype(float)); q = P[ix] @ Mi[:3, :3].T + Mi[:3, 3]; im = z["im"]; n = im.shape[0]; u = (q[:, 0] / float(z["size"]) + .5) * n - .5; v = (q[:, 1] / float(z["size"]) + .5) * n - .5; ok = (u > 1) & (v > 1) & (u < n - 3) & (v < n - 3); ix, u, v = ix[ok], u[ok], v[ok]
        if not len(ix): continue
        dv = Vector(d.tolist()); free = np.array([T.ray_cast(Vector(p.tolist()), dv, .5)[0] is None for p in (P[ix] + N[ix] * .003 + d * .004)]); ix, u, v = ix[free], u[free], v[free]; i, j = v.astype(int), u.astype(int); a, c = (v - i)[:, None], (u - j)[:, None]; px = im[i, j] * (1 - a) * (1 - c) + im[i + 1, j] * a * (1 - c) + im[i, j + 1] * (1 - a) * c + im[i + 1, j + 1] * a * c; al = px[:, 3].astype(float); k_ = g[ix] * (al > .97); C[ix] += px[:, :3] * k_[:, None]; W[ix] += k_
    im = old[::-1].copy(); done = W > 1e-3; gain = np.median(C[done].mean(1) / W[done]) / np.median(im[ys, xs][done].mean(1)); s_ = S_(0, .02, W)[:, None]; im[ys, xs] = C / np.maximum(W, 1e-9)[:, None] * s_ + im[ys, xs] * gain * (1 - s_); print("CATPHOTO", kind, "seen %.3f" % done.mean(), "gain %.2f" % gain); done = tid >= 0
    for _ in range(10):
        s = np.zeros_like(im); k = np.zeros((h, w))
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)): D = np.roll(done, (dy, dx), (0, 1)); s += np.roll(im, (dy, dx), (0, 1)) * D[..., None]; k += D
        new = ~done & (k > 0); im[new] = s[new] / k[new][:, None]; done |= new
    fine = old.copy()                                                    # the fine hairs, crisper than photographs from several sides can give
    for _ in range(3):
        for ax in (0, 1): fine = (np.roll(fine, 2, ax) + np.roll(fine, 1, ax) + fine + np.roll(fine, -1, ax) + np.roll(fine, -2, ax)) / 5
    q = np.clip((old + 1e-3) / (fine + 1e-3), .5, 1.8) ** .55; im = im[::-1]; look_ = np.ones((h, w, 1)); return np.clip(im * np.clip(q.mean(-1, keepdims=True), .7, 1.4) * look_, 0, 1)


def jawshare(P):
    """how much of a point goes with the lower jaw; along the lip all of it in front, half at the corners"""
    x = np.abs(P[:, 0] - MOVE[0]); f = zmouth(P[:, 0]) - P[:, 2]; soft = S_(-.006, .010, f) * .9; k = S_(.006, XC, x); front = S_(-.150, -.163, P[:, 1]); hard = (f > 0) * (1 - .42 * k); inn = S_(XC, XC - .003, x); w = hard * front * inn + soft * (1 - front * inn)
    return w * S_(-.140, -.158, P[:, 1]) * S_(.276, .296, P[:, 2]) * S_(.040, .024, x)


def with_jaw(m, w): m.W = {b: x * (1 - w) for b, x in m.W.items()}; m.W["cat_jaw"] = m.W.get("cat_jaw", 0) + w; return m


def cut_mouth(m):
    """the closed muzzle is cut along the mouth line and the two edges come apart; gives the mesh and the two edges, left to right"""
    bm = bmesh.new(); names = list(m.W); dl = bm.verts.layers.deform.verify(); nl = bm.verts.layers.float_vector.new("n"); tag = bm.verts.layers.int.new("line"); uvl = bm.loops.layers.uv.new("uv"); vs = [bm.verts.new(v) for v in m.V.tolist()]; st = 0
    for i, v in enumerate(vs):
        v[nl] = m.N[i]
        for j, b in enumerate(names):
            if m.W[b][i] > 1e-4: v[dl][j] = m.W[b][i]
    for f in m.F:
        q = bm.faces.new([vs[a] for a in f])
        for l, u in zip(q.loops, m.uv[st:st + len(f)]): l[uvl].uv = u
        st += len(f)
    lift = lambda v: float(zmouth(np.array([v.co.x]))[0])
    for v in bm.verts: v.co.z -= lift(v)                                  # the mouth line made straight: a flat cut does it
    near_ = lambda pad: [f for f in bm.faces if (lambda c: c.y < -.158 and abs(c.x - MOVE[0]) < XC + pad and abs(c.z) < .010)(f.calc_center_median())]
    for s in (1, -1): g = near_(.008); g = list({*g, *[e for f in g for e in f.edges], *[v for f in g for v in f.verts]}); r = bmesh.ops.bisect_plane(bm, geom=g, plane_co=(MOVE[0] + s * XC, 0, 0), plane_no=(1, 0, 0), dist=.0005); [setattr(v.co, "x", MOVE[0] + s * XC) for v in r["geom_cut"] if isinstance(v, bmesh.types.BMVert)]
    g = [f for f in near_(0) if all(abs(v.co.x - MOVE[0]) < XC + 1e-5 for v in f.verts)]; g = list({*g, *[e for f in g for e in f.edges], *[v for f in g for v in f.verts]}); r = bmesh.ops.bisect_plane(bm, geom=g, plane_co=(0, 0, 0), plane_no=(0, 0, 1), dist=.0005); [setattr(v.co, "z", 0) for v in r["geom_cut"] if isinstance(v, bmesh.types.BMVert)]
    on = lambda v: abs(v.co.z) < 2e-7 and abs(v.co.x - MOVE[0]) < XC + 1e-5 and v.co.y < -.158
    corner = lambda v: abs(abs(v.co.x - MOVE[0]) - XC) < 1e-5
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if on(v) and not corner(v)], dist=.0011)      # no crumbs along the edge
    for v in bm.verts:
        if abs(v.co.z) < 3e-4 and any(on(e.other_vert(v)) for e in v.link_edges) and abs(v.co.x - MOVE[0]) < XC and v.co.y < -.158: pass
    line = [e for e in bm.edges if on(e.verts[0]) and on(e.verts[1])]; pts = {v for e in line for v in e.verts}
    for v in pts: v[tag] = 2 if sum(e in line for e in v.link_edges) == 1 else 1
    for v in bm.verts: v.co.z += lift(v)
    print("CATCUT edges", len(line), "x %.1f..%.1f" % tuple((f_(v.co.x for v in pts) - MOVE[0]) * 1e3 for f_ in (min, max)), "ends", sum(v[tag] == 2 for v in pts))
    bmesh.ops.split_edges(bm, edges=line); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bm.verts.index_update(); bm.verts.ensure_lookup_table()
    V = np.array([v.co[:] for v in bm.verts]); N = np.array([v[nl][:] for v in bm.verts]); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); W = {b: np.zeros(len(V)) for b in names}
    for i, v in enumerate(bm.verts):
        for j, x in v[dl].items(): W[names[j]][i] = x
    F = [[v.index for v in f.verts] for f in bm.faces]; uv = np.array([l[uvl].uv[:] for f in bm.faces for l in f.loops]); up, lo = [], []
    ends = []
    for v in bm.verts:
        if v[tag] == 2: ends.append(v.index)
        elif v[tag] == 1: c = sum((f.calc_center_median().z - zmouth(np.array([f.calc_center_median().x]))[0]) * f.calc_area() for f in v.link_faces); (up if c > 0 else lo).append(v.index)
    key = lambda i: V[i][0]; ends = sorted(ends, key=key); up = [ends[0]] + sorted(up, key=key) + [ends[-1]]; lo = [ends[0]] + sorted(lo, key=key) + [ends[-1]]; bm.free(); print("CATLIPS", len(up), len(lo), "ends", len(ends)); return M(V, F, uv, W, None, N, None, m.mat), up, lo


def bag(m, up, lo, uvat):
    """lips rolled in, roof, floor and back of the mouth. uvat: name -> uv of a painted patch"""
    V, F, uv = [], [], []; base = len(m.V); w = []; cx = MOVE[0]
    rows = [(.0007, .0003), (.0018, .0010), (.0060, .0034), (.0140, .0050), (.0240, .0036)]
    def side(line, s):
        prev = list(line); x = V_ = m.V[line]; k = len(line)
        for r, (back, h) in enumerate(rows):
            cur = []; t = 1 - (np.abs(x[:, 0] - cx) / XC) ** 4
            for i in range(k):
                if i in (0, k - 1): cur.append(line[i]); continue
                p = x[i].copy(); p[0] = cx + (p[0] - cx) * (1 - .10 * r); p[1] += back * (.35 + .65 * t[i]); p[2] += s * h * t[i] + (0 if s > 0 else 0); cur.append(base + len(V)); V.append(p); w.append(0. if s > 0 else (1 - .42 * float(S_(.006, XC, abs(p[0] - cx)))) * (1, 1, .97, .85, .55)[r])
            for i in range(k - 1):
                q = [prev[i], prev[i + 1], cur[i + 1], cur[i]]; q = [a for j, a in enumerate(q) if a not in q[:j]]
                if len(q) > 2: q = q if s < 0 else q[::-1]; F.append(q[::-1]); nm = "lip" if r < 2 else "back" if abs((x[i, 0] + x[i + 1, 0]) / 2 - cx) > XC * .74 else "roof" if s > 0 else "floor"; uv.extend([uvat[nm]] * len(q))
            prev = cur
        return prev
    a, b = side(up, 1), side(lo, -1); A, B_ = list(a), list(b); Vall = np.vstack([m.V, np.array(V)]); i = j = 0      # back wall: join the two last rows
    while i < len(A) - 1 or j < len(B_) - 1:
        if j == len(B_) - 1 or (i < len(A) - 1 and Vall[A[i + 1]][0] <= Vall[B_[j + 1]][0]): t = [A[i], A[i + 1], B_[j]]; i += 1
        else: t = [A[i], B_[j + 1], B_[j]]; j += 1
        if len(set(t)) == 3: F.append(t); uv.extend([uvat["back"]] * 3)
    V, w = np.array(V), np.array(w); n = len(V); W = {b: np.r_[x, np.zeros(n)] for b, x in m.W.items()}; W["cat_head"][base:] = 1; F_ = [list(map(int, f)) for f in F]; lab = np.vstack([m.V, V]); return M(lab, m.F + F_, np.vstack([m.uv, np.array(uv)]), W, None, None, None, m.mat), base, w


def cone(p, tip, r, seg=6):
    p, tip = np.array(p, float), np.array(tip, float); ax = tip - p; L = np.linalg.norm(ax); ax /= L; a = np.cross(ax, [1, 0, 0]); a /= np.linalg.norm(a); b = np.cross(ax, a); V = []
    for t, k in ((0, 1.0), (.5, .72)): V += [p + ax * L * t + np.array([0, .0004, 0]) * t + r * k * (np.cos(x) * a + np.sin(x) * b) for x in np.linspace(0, 2 * np.pi, seg, endpoint=False)]
    V.append(tip); F = [[i, (i + 1) % seg, seg + (i + 1) % seg, seg + i] for i in range(seg)] + [[seg + i, seg + (i + 1) % seg, 2 * seg] for i in range(seg)]; V = np.array(V); n = normals(V, F); F = [f[::-1] for f in F] if ((V - V.mean(0)) * n).sum() < 0 else F; return V, F


def mouthparts(uvat, upl, lol, skin):
    """fangs, front teeth and tongue, set along the two lips (points). Gives mesh and how much of each point goes with the jaw"""
    ms = []; cx = MOVE[0]; at = lambda L, x: np.array([np.interp(cx + x, L[:, 0], L[:, k]) for k in range(3)]); low = lambda x: np.array([0, 0, -max(at(lol, x)[2] - (ct.fz(249.5) + MOVE[2]), 0) * .85])
    for s in (1, -1):
        a = at(upl, s * .0068); ms.append((*cone(a + [0, .0046, .0030], a + [-s * .0004, .0044, -.0068], .00165), 0, "tooth")); a = at(lol, s * .0050) + low(s * .0050); ms.append((*cone(a + [0, .0048, -.0022], a + [s * .0005, .0040, .0050], .00130), 1, "tooth"))
    for up in (1, 0):
        for i in range(6): x = (i - 2.5) * .0015; a = at(upl, x) + [0, .0036, 0] if up else at(lol, x) + low(x) + [0, .0042, 0]; ms.append((*cone(a + [0, 0, .0010 * (1 if up else -1)], a + [0, -.0002, -.0017 * (1 if up else -1)], .00072, 4), 0 if up else 1, "tooth"))
    T = BVHTree.FromPolygons(skin.V.tolist(), skin.F)                       # with the mouth shut no tooth may show through lip or chin
    for i, (V, F, lw, nm) in enumerate(ms):
        y = [T.ray_cast(Vector((v[0], -.3, v[2])), Vector((0, 1, 0)))[0] for v in V]; back = max([a[1] + .0014 - v[1] for a, v in zip(y, V) if a is not None] + [0]); ms[i] = (V + [0, min(back, .006), 0], F, lw, nm)
    front, zc = at(lol, 0)[1], ct.fz(249.5) + MOVE[2]; n, k = 9, 7; V = []
    for i in range(n):
        t = i / (n - 1); half = .0052 * np.sqrt(max(1 - (max(t - .60, 0) / .42) ** 2, .02)) * (1 + .25 * (1 - t))
        for j in range(k): u = 2 * j / (k - 1) - 1; V.append([cx + half * u, front + .0300 - .0238 * t, zc + .0012 + .0036 * np.sin(np.pi * min(t * .8 + .1, 1)) * (1 - .6 * u * u) - .0022 * u * u - .0009 * np.exp(-(u / .18) ** 2)])
    F = [[i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j] for i in range(n - 1) for j in range(k - 1)]; V = np.array(V); F = [f[::-1] for f in F] if normals(V, F)[:, 2].sum() < 0 else F; ms.append((V, F, 1, "tongue")); out, sh = [], []
    for V, F, lw, nm in ms: out.append(M(V, F, np.repeat(np.array(uvat[nm])[None], sum(map(len, F)), 0), {"cat_head": np.ones(len(V))}, None, normals(V, F))); sh.append(np.full(len(V), float(lw)) if nm != "tongue" else 1 - .35 * S_(front + .012, front + .029, V[:, 1]))
    return join(out), np.concatenate(sh)


def eyeball(o, s, seg=20):
    """same picture, fewer triangles"""
    A = np.radians([8, 17, 27, 38, 50, 64, 80, 100]); C = EYEC[s]; V = [C + [0, -EYER, 0]]; [V.append(C + EYER * np.array([np.sin(a) * np.cos(t), -np.cos(a), np.sin(a) * np.sin(t)])) for a in A for t in np.arange(seg) * 2 * np.pi / seg]; V = np.array(V); F = [[0, 1 + j, 1 + (j + 1) % seg] for j in range(seg)] + [[1 + i * seg + j, 1 + (i + 1) * seg + j, 1 + (i + 1) * seg + (j + 1) % seg, 1 + i * seg + (j + 1) % seg] for i in range(len(A) - 1) for j in range(seg)]
    F = [f[::-1] for f in F] if ((V - C) * normals(V, F)).sum() < 0 else F; T = BVHTree.FromPolygons(o.V.tolist(), o.F); st = np.cumsum([0] + [len(f) for f in o.F]); uv = np.zeros((len(V), 2))
    for i, p in enumerate(V):
        q, _, f, d = T.find_nearest(Vector(p.tolist())); Pf = o.V[o.F[f]]; w = 1 / (np.linalg.norm(Pf - np.array(q), axis=1) + 1e-6) ** 2; w /= w.sum(); uv[i] = (o.uv[st[f]:st[f + 1]] * w[:, None]).sum(0)
    return M(V, F, uv, {"cat_eye_" + ("l" if s > 0 else "r"): np.ones(len(V))}, None, (V - C) / EYER, None, o.mat)


def frame(s): up, lo = almond(s); a, b = up[0], up[-1]; d = np.array([b[0] - a[0], 0, b[1] - a[1]]) * s; ax = d / np.linalg.norm(d); fw = np.array([0, -1.0, 0]); u = np.cross(ax, fw); return ax, fw, u if u[2] > 0 else -u


def blink(P, s, shut=.50):
    """a cat has no bare lid that slides down: the furry skin itself closes, cheek up and brow down, till only a dark slanting line is left (from the user's two clips)"""
    C = EYEC[s]; ax, fw, uv_ = frame(s); d = P - C; lx, lz, fy = d @ ax, d @ uv_, d @ fw; up, lo = almond(s)
    def line(q): k = np.stack([q[:, 0] - C[0], 0 * q[:, 0], q[:, 1] - C[2]], 1); x, z = k @ ax, k @ uv_; o = np.argsort(x); return np.interp(lx, x[o], z[o])
    u, l = line(up), line(lo); lc = l + shut * (u - l); top = lz > (u + l) / 2; rim = np.where(top, u, l); h = np.maximum(np.where(top, lz - u, l - lz), 0); g = 1 - S_(0, .0165, h); z2 = lz + (lc - rim) * g + np.where(top, -.0007, .0006) * g ** 6 * S_(0, .003, u - l); R = EYER + .0015; ball = lambda z: np.sqrt(np.maximum(R * R - lx ** 2 - z ** 2, 0))
    f2 = fy + g * (ball(lc) - ball(rim)); f2 = f2 + np.where(top, .0004, 0) * g ** 4; f2 = np.where((lx ** 2 + z2 ** 2 < R * R) & (fy > 0), np.maximum(f2, ball(z2) + .0002), f2) - .0004 * np.exp(-(h / .0011) ** 2) * S_(0, .003, u - l)
    inner = (np.linalg.norm(d, axis=1) < EYER + .0008) & (fy > 0); r_ = EYER + .0009; z3 = lc + np.where(top, -.0002, .0002) + (lz - rim) * .4; f3 = np.sqrt(np.maximum(r_ ** 2 - lx ** 2 - z3 ** 2, 1e-9)); z2, f2 = np.where(inner, z3, z2), np.where(inner, f3, f2); on = (np.abs(lx) < .024) & (np.abs(lz) < .032) & (fy > -.012) & ((P[:, 0] - MOVE[0]) * s > -.002)
    k = np.sqrt(lx ** 2 + z2 ** 2 + f2 ** 2); push = np.where(~inner & (fy > -.004) & (k < EYER + .0011), (EYER + .0011) / np.maximum(k, 1e-6), 1); f2 = f2 * push; z2 = np.where(np.abs(z2 - lc) < .001, z2, z2 * push)
    return ((z2 - lz) * on)[:, None] * uv_ + ((f2 - fy) * on)[:, None] * fw + ((lx * (push - 1)) * on)[:, None] * ax


def eyering(dense, s):
    """clean rows of skin round one eye: 0 under the ball's edge, 1 the lid's inner edge, 2 its outer edge, 3-5 furry skin"""
    Td = BVHTree.FromPolygons(dense.V.tolist(), dense.F); reach = [None, None, .0006, .0020, .0042, .0072]; C = EYEC[s]; up, lo = almond(s, 17); loop = np.vstack([up, lo[::-1][1:-1]]); n = len(loop); mid = loop.mean(0); P = np.zeros((n, 6, 3)); tan = np.roll(loop, -1, 0) - np.roll(loop, 1, 0); nm = np.stack([tan[:, 1], -tan[:, 0]], 1); nm /= np.linalg.norm(nm, axis=1, keepdims=True); nm *= np.where(((loop - mid) * nm).sum(1) < 0, -1, 1)[:, None]
    for _ in range(2): nm = nm * .5 + (np.roll(nm, 1, 0) + np.roll(nm, -1, 0)) * .25; nm /= np.linalg.norm(nm, axis=1, keepdims=True)
    for c in range(n):
        for r in range(5, 1, -1):
            for more in (0, .0004, .0008, .0012):                         # through the lip's edge the ray lands at the back of the socket: a little further out then
                q = loop[c] + nm[c] * (reach[r] + more); hit_ = np.array(Td.ray_cast(Vector((q[0], -.3, q[1])), Vector((0, 1, 0)))[0])
                if r == 5 or hit_[1] < P[c, r + 1][1] + .0035: break
            P[c, r] = hit_ if r == 5 or hit_[1] < P[c, r + 1][1] + .0035 else P[c, r + 1] - np.array([nm[c][0], -.0004, nm[c][1]]) * (reach[r + 1] - reach[r])
        q = np.array([loop[c][0], 0, loop[c][1]]) - C; q[1] = 0; q[1] = -np.sqrt(max(EYER ** 2 - (q ** 2).sum(), 1e-7)); P[c, 1] = C + q / np.linalg.norm(q) * (EYER + .0004); q = P[c, 1] + np.array([nm[c][0], 0, nm[c][1]]) * .0028 - C; P[c, 0] = C + q / np.linalg.norm(q) * (EYER + .0002)
    for r in range(2, 6):
        for _ in range(2): P[:, r, 1] = P[:, r, 1] * .5 + (np.roll(P[:, r, 1], 1) + np.roll(P[:, r, 1], -1)) * .25
        v = P[:, r] - C; k = np.linalg.norm(v, axis=1, keepdims=True); P[:, r] = C + v / k * np.maximum(k, EYER + .0012)
    return P


def openeyes(dense):
    """the old eye hollows out of the dense head, along the outside of the new rows"""
    import lite_head as lh
    Ps = {s: eyering(dense, s) for s in (1, -1)}; q = dense.V[:, [0, 2]]; cut = np.zeros(len(q), bool)
    for s, P in Ps.items():
        O5 = P[:, 5][:, [0, 2]]; d = np.full(len(q), 9.)
        for a, b in zip(O5, np.roll(O5, -1, 0)): t = np.clip(((q - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1); d = np.minimum(d, np.linalg.norm(q - a - t[:, None] * (b - a), axis=1))
        cut |= ((d < .0020) | lh.in_poly(O5, q)) & (dense.V[:, 1] < EYEC[s][1] + .012) & ((dense.V[:, 0] - MOVE[0]) * s > 0)
    keep = [i for i, f in enumerate(dense.F) if not any(cut[v] for v in f)]; F = np.array([dense.F[i] for i in keep]); lab = np.arange(len(q))
    while True:
        l2 = lab.copy(); m_ = lab[F].min(1); [np.minimum.at(l2, F[:, k], m_) for k in range(3)]; l2 = l2[l2]
        if (l2 == lab).all(): break
        lab = l2
    main = np.bincount(lab[F[:, 0]]).argmax(); return sub(dense, [i for i, f in zip(keep, F) if lab[f[0]] == main]), Ps


def eyerings(h, dense, Ps):
    import lite_head as lh
    for s, P in Ps.items():
        C = EYEC[s]; n = len(P); keep = h.F; ec = {(a, b) for f in keep for a, b in zip(f, f[1:] + f[:1])}; rim = {}
        for a, b in ec:
            if (b, a) not in ec and np.linalg.norm(h.V[a] - C) < .05: rim.setdefault(a, []).append(b)
        best = []
        for a0 in list(rim):
            lp, a = [a0], rim[a0][0]
            while a != a0 and a in rim and len(lp) < 400: lp.append(a); a = rim[a][0]
            if a == a0 and len(lp) > len(best): best = lp
        o0 = len(h.V); V = np.vstack([h.V, P.reshape(-1, 3)]); F = list(keep); ix = o0 + np.arange(n * 6).reshape(n, 6)
        def add(ts): y = sum(np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])[1] for t in ts); F.extend([[int(x) for x in (t if y < 0 else t[::-1])] for t in ts])      # all one way round
        add([[ix[c, r], ix[(c + 1) % n, r], ix[(c + 1) % n, r + 1], ix[c, r + 1]] for r in range(5) for c in range(n)])
        area = lambda l: sum(V[l[i]][0] * V[l[(i + 1) % len(l)]][2] - V[l[(i + 1) % len(l)]][0] * V[l[i]][2] for i in range(len(l))); A, B = list(best), [int(x) for x in ix[:, 5]]; A = A if area(A) > 0 else A[::-1]; B = B if area(B) > 0 else B[::-1]
        add(lh.sew(V, A, B))
        print("CATEYE", s, "hole", len(best), "crossing" if len(set(best)) != len(best) else "clean", "ring", n); h = M(V, F, None, None, None, None, None, h.mat)
    h = carry(dense, h); g = normals(h.V, h.F); near_ = np.min([np.linalg.norm(h.V - EYEC[s], axis=1) for s in (1, -1)], 0) < .034; h.N[near_] = g[near_]; return h


def darkrim(m, im):
    """the bare dark edge of the lids, painted on"""
    h, w = im.shape[:2]; F, tid, B = texels(m, w, h); ys, xs = np.nonzero(tid >= 0); P = (m.V[F[tid[ys, xs]]] * B[ys, xs][..., None]).sum(1); im = im[::-1].copy()
    for s in (1, -1):
        near_ = np.nonzero(np.linalg.norm(P - EYEC[s], axis=1) < .024)[0]; q = P[near_][:, [0, 2]]; up, lo = almond(s, 40); L = np.vstack([up, lo[::-1]]); d = np.linalg.norm(q[:, None] - L[None], axis=2).min(1); import lite_head as lh; d = np.where(lh.in_poly(L, q), 0, d); k = S_(.0019, .0009, d)[:, None]; k = np.where(np.linalg.norm(P[near_] - EYEC[s], axis=1) < EYER + .0009, 1, k[:, 0])[:, None]; y, x = ys[near_], xs[near_]; im[y, x] = im[y, x] * (1 - k) + np.array([.006, .0045, .0045]) * k
    return im[::-1]


def jaw(P, w=None, deg=25):
    """her mouth open: the lower jaw swings down and back, narrow in front; the lip under the nose stays, the corners draw in"""
    w = jawshare(P) if w is None else w; a = np.radians(deg) * w; d = P - HINGE; y, z = d[:, 1], d[:, 2]; cs, sn = np.cos(a), np.sin(a); D = np.stack([0 * a, y * cs - z * sn - y, y * sn + z * cs - z], 1); x = P[:, 0] - MOVE[0]; f = zmouth(P[:, 0]) - P[:, 2]
    if P[:, 1].mean() > 9: return D
    flat = ct.fz(249.5) + MOVE[2]; bump = np.maximum(zmouth(P[:, 0]) - flat, 0); D[:, 2] -= bump * .85 * w * S_(.007, -.0005, f) * (f > -.004)      # the lower lip has no notch in the middle
    c = np.exp(-((np.abs(x) - XC) / .006) ** 2 - (f / .009) ** 2) * S_(-.150, -.163, P[:, 1]); D[:, 0] -= np.sign(x) * .0034 * c; up = np.exp(-((np.abs(x) - .009) / .005) ** 2) * S_(.0002, -.001, f) * S_(-.012, -.001, f) * S_(-.160, -.172, P[:, 1]); D[:, 2] += .0014 * up; return D


def tint(strands, m, im, size, share):
    """strands take the colour of the coat they stand on, or they show as blotches. im: linear picture, rows from the top"""
    p = np.arange(len(strands.V)); e = edges(strands.F)
    for _ in range(12): q = p.copy(); np.minimum.at(q, e[:, 0], p[e[:, 1]]); np.minimum.at(q, e[:, 1], p[e[:, 0]]); p = q[q]
    T = BVHTree.FromPolygons(m.V.tolist(), m.F); st = np.cumsum([0] + [len(f) for f in m.F]); H = im.shape[0]
    for r in np.unique(p):
        k, _, f, d = T.find_nearest(Vector(strands.V[r].tolist())); w = 1 / (np.linalg.norm(m.V[m.F[f]] - np.array(k), axis=1) + 1e-5); u = (m.uv[st[f]:st[f + 1]] * (w / w.sum())[:, None]).sum(0); y, x = int((1 - u[1]) * H), int(u[0] * H); c = im[max(y - 5, 0):y + 6, max(x - 5, 0):x + 6].reshape(-1, 3).mean(0); ix = p == r; strands.C[ix, :3] = strands.C[ix, :3] * (1 - share) + c * 1.38 * share


def thin(m, share, wide, seed=3):
    """fewer hairs, each kept whole with its face shapes, and a little wider"""
    p = np.arange(len(m.V)); e = edges(m.F)
    for _ in range(12): q = p.copy(); np.minimum.at(q, e[:, 0], p[e[:, 1]]); np.minimum.at(q, e[:, 1], p[e[:, 0]]); p = q[q]
    own = np.unique(p); mid = np.array([m.V[r] for r in own]); o = np.lexsort(np.floor(mid / .004).T); c = np.arange(len(own)) * share + np.random.default_rng(seed).uniform(); take = set(own[o[np.floor(c + share) > np.floor(c)]].tolist())
    for r in take:
        ix = np.nonzero(p == r)[0]; X = m.V[ix]; ax = np.linalg.svd(X - X.mean(0), full_matrices=False)[2][0]; d = X - X.mean(0); al = np.outer(d @ ax, ax); m.V[ix] = X.mean(0) + al + (d - al) * wide
    return sub(m, [i for i, f in enumerate(m.F) if p[f[0]] in take])


def crosses_lips(P):
    f = zmouth(P[:, 0]) - P[:, 2]; g = (P[:, 1] < -.150) & (np.abs(P[:, 0] - MOVE[0]) < XC + .003); return bool(g.any() and (f[g].min() < .0015) and (f[g].max() > -.0015))


def by_eye(P): return crosses_lips(P) or bool(P[0, 1] < -.148 and P[0, 2] > .284) or bool(min(np.linalg.norm(P[0] - EYEC[s]) for s in (1, -1)) < .021)


def cards(m, share, segs, wide, seed=1, score=None, ban=None):
    """fewer, wider hair strips: whole strips are picked, each with fewer steps along it"""
    n = len(m.V); p = np.arange(n); E = np.array([(f[i], f[(i + 1) % len(f)]) for f in m.F for i in range(len(f))])
    while True:
        r = p.copy(); np.minimum.at(r, E[:, 0], p[E[:, 1]]); np.minimum.at(r, E[:, 1], p[E[:, 0]]); r = r[r]
        if (r == p).all(): break
        p = r
    lv = np.array([v for f in m.F for v in f]); uvv = np.zeros((n, 2)); uvv[lv] = m.uv if len(m.uv) == len(lv) else m.uv[lv]; own, cnt = np.unique(p, return_counts=True); order = np.argsort(p, kind="stable"); st = np.r_[0, np.cumsum(cnt)]; rng = np.random.default_rng(seed); mid = np.array([m.V[order[st[i]:st[i + 1]]][0] for i in range(len(own))])
    L = np.array([np.linalg.norm(m.V[order[st[i + 1] - 1]] - m.V[order[st[i]]]) for i in range(len(own))]); pr = np.full(len(own), 1.0) if score is None else score(mid, L); pr = pr / pr.mean() * share
    for _ in range(12): c = np.clip(pr, 0, 1); pr = c * share * len(own) / c.sum()
    pr = np.clip(pr, 0, 1); pr = pr if ban is None else np.where([ban(m.V[order[st[i]:st[i + 1]]]) for i in range(len(own))], 0, pr); T = np.argsort(np.lexsort(np.floor(mid / .008).T.astype(int))); seq = np.argsort(T); c = np.cumsum(pr[seq]) + rng.uniform(); take = seq[np.floor(c) > np.floor(c - pr[seq])]; keep, F, off = [], [], 0; V, Cx = m.V.copy(), []
    for i in np.sort(take):
        ix = order[st[i]:st[i + 1]]; rows = len(ix) // 2; k = min(segs(rows) if callable(segs) else segs, rows - 1); rr = np.unique(np.round(np.linspace(0, rows - 1, k + 1)).astype(int)); a, b = ix[0::2], ix[1::2]; w = wide if np.isscalar(wide) else wide; c_ = (V[a] + V[b]) / 2; h = (V[b] - V[a]) / 2 * min(w, 1 / max(pr[i], .05) ** .75); V[a], V[b] = c_ - h, c_ + h
        q = np.stack([a[rr], b[rr]], 1).ravel(); keep.append(q); F += [[off + 2 * j, off + 2 * j + 1, off + 2 * j + 3, off + 2 * j + 2] for j in range(len(rr) - 1)]; off += len(q)
    k = np.concatenate(keep)
    if m.N is not None:                                                     # a strip wound against its own normals renders black
        X = V[k]; F = [f if (np.cross(X[f[1]] - X[f[0]], X[f[3]] - X[f[0]]) @ m.N[k[f[0]]]) >= 0 else f[::-1] for f in F]
    return M(V[k], F, uvv[k], {b: w[k] for b, w in m.W.items()}, None, None if m.N is None else m.N[k], None if m.C is None else m.C[k], m.mat)

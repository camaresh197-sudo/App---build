"""Shared bits for the slim (game) Cam: arrays in and out of Blender, strips, smoothing."""
import bpy, numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
S_ = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
O = bpy.data.objects


class M:
    """a mesh as arrays: V points, F faces (list), uv/colour per corner or point, W weights {bone: array}, K shapes {name: moves}, N point normals"""
    def __init__(s, V, F, uv=None, W=None, K=None, N=None, C=None, mat=None, mi=None): s.V, s.F, s.uv, s.W, s.K, s.N, s.C, s.mat, s.mi = np.asarray(V, float), F, uv, W or {}, K or {}, N, C, mat or [], mi


def get(co, n, k, t=float): a = np.empty(n * k, t); co(a); return a.reshape(n, k) if k > 1 else a


def read(o):
    me = o.data; n = len(me.vertices); mw = o.matrix_world; V = get(lambda a: me.vertices.foreach_get("co", a), n, 3) @ np.array(mw.to_3x3()).T + np.array(mw.translation)
    F = [list(p.vertices) for p in me.polygons]; mi = np.array([p.material_index for p in me.polygons]); lv = np.array([v for f in F for v in f])
    uv = [get(lambda a, u=u: u.uv.foreach_get("vector", a), len(lv), 2) for u in me.uv_layers][:1]; uv = uv[0] if uv else None
    ln = get(lambda a: me.corner_normals.foreach_get("vector", a), len(lv), 3); N = np.zeros((n, 3)); np.add.at(N, lv, ln); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    C = None
    if me.color_attributes:
        ca = me.color_attributes[0]; q = get(lambda a: ca.data.foreach_get("color", a), len(ca.data), 4)
        if ca.domain == "POINT": C = q
        else: C = np.zeros((n, 4)); C[lv] = q
    W = {}; names = [g.name for g in o.vertex_groups]
    for i, v in enumerate(me.vertices):
        for g in v.groups:
            if g.weight > 1e-4: W.setdefault(names[g.group], np.zeros(n))[i] = g.weight
    K = {}
    if me.shape_keys:
        kb = me.shape_keys.key_blocks; b0 = get(lambda a: kb[0].data.foreach_get("co", a), n, 3)
        for k in kb[1:]: K[k.name] = get(lambda a, k=k: k.data.foreach_get("co", a), n, 3) - b0
        V = b0.copy()
    return M(V, F, uv, W, K, N, C, [m for m in me.materials], mi)


def write(name, m, arm=None, uvname="uv", colname="tone"):
    me = bpy.data.meshes.new(name); me.from_pydata(m.V.tolist(), [], [list(map(int, f)) for f in m.F]); lv = np.array([v for f in m.F for v in f])
    if m.uv is not None: u = me.uv_layers.new(name=uvname); u.uv.foreach_set("vector", (m.uv if len(m.uv) == len(lv) else m.uv[lv]).astype(np.float32).ravel())
    if m.C is not None: c = me.color_attributes.new(colname, "FLOAT_COLOR", "POINT"); c.data.foreach_set("color", np.asarray(m.C, np.float32).ravel())
    for x in m.mat: me.materials.append(x)
    if m.mi is not None: me.polygons.foreach_set("material_index", np.asarray(m.mi, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(m.F), bool)); me.update()
    if m.N is not None: me.normals_split_custom_set_from_vertices(m.N.tolist())
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    if m.W:
        for b, w in m.W.items():
            ix = np.nonzero(w > 1e-4)[0]
            if not len(ix): continue
            g = o.vertex_groups.new(name=b); r = np.round(w[ix], 3)
            for v in np.unique(r): g.add([int(i) for i in ix[r == v]], float(v), "REPLACE")
    if m.K:
        o.shape_key_add(name="Basis", from_mix=False)
        for k, d in m.K.items(): kb = o.shape_key_add(name=k, from_mix=False); kb.data.foreach_set("co", (m.V + d).astype(np.float32).ravel())
        o.data.shape_keys.use_relative = True
        for k in o.data.shape_keys.key_blocks: k.value = 0
    if arm: o.parent = arm; md = o.modifiers.new("Armature", "ARMATURE"); md.object = arm
    return o


def tris(F): return sum(len(f) - 2 for f in F)
def edges(F): e = np.array([(f[i], f[(i + 1) % len(f)]) for f in F for i in range(len(f))]); return np.unique(np.sort(e, 1), axis=0)


def smooth(a, E, it, k=.5, keep=None):
    """spread a value along the edges; keep = 0..1 how far a point may change"""
    n = len(a); d = np.bincount(E.ravel(), minlength=n).astype(float); d[d == 0] = 1; a = np.array(a, float); two = a.ndim == 2
    for _ in range(it):
        s = np.zeros_like(a); np.add.at(s, E[:, 0], a[E[:, 1]]); np.add.at(s, E[:, 1], a[E[:, 0]]); q = s / (d[:, None] if two else d) - a
        a = a + k * (q if keep is None else q * (keep[:, None] if two else keep))
    return a


def tree(P): t = KDTree(len(P)); [t.insert(p, i) for i, p in enumerate(np.asarray(P).tolist())]; t.balance(); return t
def near(t, Q): r = [t.find(q) for q in np.asarray(Q).tolist()]; return np.array([a[1] for a in r]), np.array([a[2] for a in r])


def normals(V, F):
    n = np.zeros_like(V)
    for k in range(1, max(map(len, F)) - 1):
        f = np.array([(q[0], q[k], q[k + 1]) for q in F if len(q) > k + 1]); c = np.cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]])
        for j in range(3): np.add.at(n, f[:, j], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def sub(m, keepF, ):
    """only these faces, and only their points"""
    F = [m.F[i] for i in keepF]; u = np.unique([v for f in F for v in f]); new = -np.ones(len(m.V), int); new[u] = np.arange(len(u)); uv = None
    if m.uv is not None:
        if len(m.uv) == len(m.V) and len(m.V) != sum(map(len, m.F)): uv = m.uv[u]
        else: st = np.cumsum([0] + [len(f) for f in m.F]); uv = np.concatenate([m.uv[st[i]:st[i + 1]] for i in keepF])
    return M(m.V[u], [[int(new[v]) for v in f] for f in F], uv, {b: w[u] for b, w in m.W.items()}, {k: d[u] for k, d in m.K.items()}, None if m.N is None else m.N[u], None if m.C is None else m.C[u], m.mat, None if m.mi is None else m.mi[keepF])


def join(ms):
    off = 0; V, F, uv, N, C, mi, mats = [], [], [], [], [], [], []; W, K = {}, {}; tot = sum(len(m.V) for m in ms)
    for m in ms:
        n = len(m.V); V.append(m.V); F += [[v + off for v in f] for f in m.F]; lv = np.array([v for f in m.F for v in f]); uv.append(np.zeros((len(lv), 2)) if m.uv is None else (m.uv if len(m.uv) == len(lv) else m.uv[lv]))
        N.append(m.N if m.N is not None else normals(m.V, m.F)); C.append(m.C if m.C is not None else np.ones((n, 4)))
        ix = [mats.index(x) if x in mats else (mats.append(x), len(mats) - 1)[1] for x in m.mat]; mi.append(np.array(ix or [0])[m.mi if m.mi is not None else np.zeros(len(m.F), int)])
        for b, w in m.W.items(): W.setdefault(b, np.zeros(tot))[off:off + n] = w
        for k, d in m.K.items(): K.setdefault(k, np.zeros((tot, 3)))[off:off + n] = d
        off += n
    return M(np.vstack(V), F, np.vstack(uv), W, K, np.vstack(N), np.vstack(C), mats, np.concatenate(mi))

"""Mesh helpers shared by geo.py (same ideas as ../../boss_jeff/v2/geo.py, bound to one armature by init())"""
import bpy, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
BN = []; BI = {}; NB = 0; HEAD = {}
def init(ao):
    global NB
    BN[:] = [b.name for b in ao.data.bones]; BI.update({n: i for i, n in enumerate(BN)}); NB = len(BN); HEAD.update({b.name: np.array(b.head_local) for b in ao.data.bones})
def B(d):
    w = np.zeros(NB)
    for n, x in d.items(): w[BI[n]] = x
    return w
def vec(p): return Vector(tuple(map(float, p)))
def bvh(V, F): return BVHTree.FromPolygons([tuple(map(float, v)) for v in V], [list(map(int, f)) for f in F])


def pull(o):
    """old mesh -> welded V, faces, weights, {shape: delta}"""
    me = o.data; n = len(me.vertices); V = np.zeros(n * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3); K = {}
    if me.shape_keys:
        for k in me.shape_keys.key_blocks[1:]: a = np.zeros(n * 3); k.data.foreach_get("co", a); K[k.name] = a.reshape(-1, 3) - V
    W = np.zeros((n, NB)); gi = [BI.get(g.name, 0) for g in o.vertex_groups]
    for v in me.vertices:
        for g in v.groups: W[v.index, gi[g.group]] = g.weight
    _, first, inv = np.unique(V.round(5), axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); F = [[int(inv[i]) for i in p.vertices] for p in me.polygons]; F = [f for f in F if len(set(f)) == len(f)]
    return V[first], F, W[first] / np.maximum(W[first].sum(1, keepdims=True), 1e-9), {k: a[first] for k, a in K.items()}


def comps(V, F):
    """connected pieces, biggest first: list of face index lists"""
    par = list(range(len(V)))
    def r(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for f in F:
        for a in f[1:]: par[r(a)] = r(f[0])
    d = {}
    for i, f in enumerate(F): d.setdefault(r(f[0]), []).append(i)
    return sorted(d.values(), key=lambda q: -len(q))
def sub(V, F, ids, *per):
    f = [F[i] for i in ids]; u = sorted({i for a in f for i in a}); m = {i: k for k, i in enumerate(u)}; return (V[u], [[m[i] for i in a] for a in f]) + tuple(({k: d[u] for k, d in p.items()} if isinstance(p, dict) else p[u]) for p in per)


def reduce(V, F, ratio, keep=None):
    me = bpy.data.meshes.new("t"); me.from_pydata([tuple(map(float, v)) for v in V], [], F); o = bpy.data.objects.new("t", me); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new("d", "DECIMATE"); m.ratio = ratio
    if keep is not None:
        g = o.vertex_groups.new(name="k")
        for i, x in enumerate(keep): g.add([i], float(1 - x), "REPLACE")
        m.vertex_group = "k"; m.vertex_group_factor = 6.0
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; v = np.array([x.co[:] for x in e.vertices]); f = [list(p.vertices) for p in e.polygons]; bpy.data.objects.remove(o); return v, f


def ride(Q, V, F, W, K):
    """weights and shape deltas of surface (V, F) at the points Q"""
    t = bvh(V, F); wo = np.zeros((len(Q), NB)); ko = {k: np.zeros((len(Q), 3)) for k in K}
    for i, q in enumerate(Q):
        co, n, f, d = t.find_nearest(vec(q)); vs = F[f][:3]; A, C, D = V[vs[0]], V[vs[1]], V[vs[2]]; m = np.array([C - A, D - A]).T; ab = np.linalg.lstsq(m, np.array(co) - A, rcond=None)[0]; w = np.clip([1 - ab.sum(), ab[0], ab[1]], 0, 1); w /= w.sum(); wo[i] = w @ W[vs]
        for k in K: ko[k][i] = w @ K[k][vs]
    return wo, {k: d for k, d in ko.items() if np.abs(d).max() > 2e-4}


def make(name, V, F, U, tags, mats, W, K=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], [list(map(int, f)) for f in F]); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.concatenate([np.asarray(x, float).reshape(-1, 2) for x in U]).ravel())
    for n, a in (("tag", tags), ("mat", mats)): me.attributes.new(n, "INT", "FACE").data.foreach_set("value", np.asarray(a, int))
    g = [o.vertex_groups.new(name=n) for n in BN]
    for i in range(len(W)):
        w = np.asarray(W[i]); top = np.argsort(w)[-4:]; s = w[top].sum()
        for j in top:
            if w[j] > .004: g[j].add([i], float(w[j] / s), "REPLACE")
    if K:
        o.shape_key_add(name="Basis")
        for k, d in K.items(): kb = o.shape_key_add(name=k); kb.value = 0; kb.data.foreach_set("co", (np.asarray(V) + d).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); me.update(); return o
def arrays(o):
    V = np.array([v.co[:] for v in o.data.vertices]); F = [list(p.vertices) for p in o.data.polygons]; W = np.zeros((len(V), NB)); gi = [BI[g.name] for g in o.vertex_groups]
    for v in o.data.vertices:
        for g in v.groups: W[v.index, gi[g.group]] = g.weight
    return V, F, W / np.maximum(W.sum(1, keepdims=True), 1e-9)

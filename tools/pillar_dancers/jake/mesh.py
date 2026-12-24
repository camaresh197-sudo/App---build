"""Mesh building blocks: Part collects geometry with UVs, tags and bone weights; lofts, tubes, straps, cards; Catmull-Clark; weights from the body."""
import math
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

unit = lambda v: np.asarray(v, float) / max(float(np.linalg.norm(v)), 1e-9)
A3 = lambda *v: np.array(v, float)


class Part:
    """wf = default weight: a vector over the bones, or a function of a point (n,3) -> (n, bones)."""
    def __init__(s, name, nb): s.name, s.nb, s.V, s.F, s.U, s.T, s.W, s.N, s.n = name, nb, [], [], [], [], [], [], 0
    def add(s, V, F, U, tag, W, N=None):
        V = np.asarray(V, float).reshape(-1, 3); W = W(V) if callable(W) else np.asarray(W, float)
        if W.ndim == 1: W = np.tile(W, (len(V), 1))
        s.V.append(V); s.W.append(W); s.F += [[s.n + int(i) for i in f] for f in F]; s.U += [np.asarray(u, float) for u in U]; s.T += [tag] * len(F) if np.isscalar(tag) else list(tag)
        s.N.append(np.full((len(V), 3), np.nan) if N is None else np.asarray(N, float)); s.n += len(V); return s.n - len(V)
    def arrays(s): return np.concatenate(s.V), s.F, s.U, np.array(s.T), np.concatenate(s.W), np.concatenate(s.N)


def frame(d, up=(0, 0, 1)):
    d = unit(d); a = np.cross(up, d)
    if np.linalg.norm(a) < 1e-4: a = np.cross((0, 1, 0), d)
    a = unit(a); return a, np.cross(d, a), d


def grid(p, R, tag, W, rect=(0, 1, 0, 1), close=False, cap0=False, cap1=False, flip=False, us=None, vs=None, N=None, skip=None, turn=False):
    """Rows R (m, n, 3) -> quads. close: the row is a ring. rect = (u0, u1, v0, v1) in the atlas; us / vs place columns and rows in it (0..1). turn swaps u and v."""
    R = np.asarray(R, float); m, n = R.shape[:2]; k = n if close else n - 1; us = np.linspace(0, 1, k + 1) if us is None else np.asarray(us, float); vs = np.linspace(0, 1, m) if vs is None else np.asarray(vs, float)
    def uv(j, i): a, b = us[j], vs[i]; a, b = (b, a) if turn else (a, b); return (rect[0] + (rect[1] - rect[0]) * a, rect[2] + (rect[3] - rect[2]) * b)
    F, U = [], []
    for i in range(m - 1):
        for j in range(k):
            if skip is not None and skip(i, j): continue
            f = [i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j]; u = [uv(j, i), uv(j + 1, i), uv(j + 1, i + 1), uv(j, i + 1)]
            F.append(f[::-1] if flip else f); U.append(u[::-1] if flip else u)
    for c, i in ((cap0, 0), (cap1, m - 1)):
        if c:
            f = [i * n + j for j in range(n)]; u = [(rect[0] + (rect[1] - rect[0]) * (.5 + .4 * math.cos(2 * math.pi * j / n)), rect[2] + (rect[3] - rect[2]) * (.5 + .4 * math.sin(2 * math.pi * j / n))) for j in range(n)]
            r = (i == 0) != flip; F.append(f[::-1] if r else f); U.append(u[::-1] if r else u)
    return p.add(R.reshape(-1, 3), F, U, tag, W, None if N is None else np.asarray(N, float).reshape(-1, 3))


def curve(P, n):
    """n points on a Catmull-Rom spline, evenly spaced along it."""
    P = np.asarray(P, float); Q = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]]); t = np.linspace(0, len(P) - 1, 24 * len(P)); i = np.minimum(t.astype(int), len(P) - 2); u = (t - i)[:, None]; a, b, c, d = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]
    X = .5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]); s = np.linspace(0, L[-1], n); return np.stack([np.interp(s, L, X[:, k]) for k in range(3)], 1)


def tangents(C): return np.array([unit(C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]) for i in range(len(C))])


def tube(p, P, r, tag, W, rect=(0, 1, 0, 1), k=8, n=None, caps=True, up=(0, 0, 1), sq=(1, 1), close=False, taper=None):
    """A round (or squashed, sq) tube along P. r: radius, (r0, r1) or a function of t. The frame is carried along, so it does not twist."""
    C = np.asarray(P, float) if n is None else curve(P, n); m = len(C); Tn = tangents(C); a, b, _ = frame(Tn[0], up); rows = []
    for i in range(m):
        a = unit(a - Tn[i] * (a @ Tn[i])); b = np.cross(Tn[i], a); t = i / (m - 1); rr = r(t) if callable(r) else (r[0] * (1 - t) + r[1] * t if isinstance(r, (tuple, list)) else r)
        rows.append([C[i] + (a * math.cos(q) * sq[0] + b * math.sin(q) * sq[1]) * rr for q in np.linspace(0, 2 * math.pi, k, endpoint=False)])
    return grid(p, rows, tag, W, rect, close=True, cap0=caps, cap1=caps)


def strap(p, C, Nr, half_w, thick, tag, W, rect=(0, 1, 0, 1), caps=True, vs=None):
    """A flat band along points C lying on a surface with normals Nr: outside, two rounded edges and a back."""
    C = np.asarray(C, float); Tn = tangents(C); rows = []; prof = [(-1, .0), (-.94, .8), (-.6, 1), (.6, 1), (.94, .8), (1, .0), (.9, -.3), (-.9, -.3)]
    for i in range(len(C)):
        n = unit(Nr[i] - Tn[i] * (Nr[i] @ Tn[i])); a = np.cross(Tn[i], n); w = half_w(i / (len(C) - 1)) if callable(half_w) else half_w; rows.append([C[i] + a * w * x + n * thick * y for x, y in prof])
    us = np.array([0, .08, .2, .8, .92, 1, .96, .5, .0]); return grid(p, rows, tag, W, rect, close=True, cap0=caps, cap1=caps, us=us, vs=vs)


def ball(p, c, r, tag, W, rect=(0, 1, 0, 1), n=12, m=7, sc=(1, 1, 1), R=None):
    R = np.eye(3) if R is None else np.asarray(R, float); rows = [[np.asarray(c, float) + R @ (A3(math.sin(t) * math.cos(q) * sc[0], math.sin(t) * math.sin(q) * sc[1], -math.cos(t) * sc[2]) * r) for q in np.linspace(0, 2 * math.pi, n, endpoint=False)] for t in np.linspace(.12, math.pi - .12, m)]
    return grid(p, rows, tag, W, rect, close=True, cap0=True, cap1=True)


def rrect(w, h, r, k=3):
    """Outline of a rounded rectangle, counter-clockwise, 4 * (k + 1) points."""
    r = min(r, w, h); return np.array([(sx * (w - r) + r * math.cos(a), sy * (h - r) + r * math.sin(a)) for (sx, sy, a0) in ((1, 1, 0), (-1, 1, .5), (-1, -1, 1), (1, -1, 1.5)) for a in (np.linspace(0, .5, k + 1) + a0) * math.pi])


def slab(p, c, X, Y, Z, w, h, d, tag, W, rect=(0, 1, 0, 1), r=.2, bevel=.25, k=3, front=None, bulge=0.0):
    """A rounded box: half sizes w, h, d along the unit axes X, Y, Z (Z = its front). front = (tag, rect) gives the front face its own picture, laid flat on it."""
    X, Y, Z, c = unit(X), unit(Y), unit(Z), np.asarray(c, float); b = bevel * min(w, h, d); O = rrect(w, h, r * min(w, h), k); I = rrect(w - b, h - b, max(r * min(w, h) - b, 1e-4), k); lay = [(I, -d), (O, -d + b), (O, d - b), (I, d)]
    if bulge: lay.insert(2, (O * (1 + bulge), 0))
    rows = [[c + X * x + Y * y + Z * z for x, y in o] for o, z in lay]; grid(p, rows, tag, W, rect, close=True, cap0=True, cap1=front is None)
    if front:
        t, q = front; n = len(I); m = I.max(0); f = [list(range(n))]; u = [[(q[0] + (q[1] - q[0]) * (.5 + .5 * x / m[0]), q[2] + (q[3] - q[2]) * (.5 + .5 * y / m[1])) for x, y in I]]; p.add([c + X * x + Y * y + Z * d for x, y in I], f, u, t, W)


def catmull(V, F, UV, tag, extra=()):
    """One Catmull-Clark step on quads (m,4), UVs (m,4,2). extra: arrays per vertex (weights, shape deltas) that take the same step. Border edges stay curves."""
    n, m = len(V), len(F); E = np.sort(np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2), 1); ue, inv, cnt = np.unique(E, axis=0, return_inverse=True, return_counts=True); inv = inv.reshape(m, 4); ne = len(ue); fe = np.repeat(np.arange(m), 4)
    bnd = cnt == 1; bv = np.zeros(n, bool); bv[ue[bnd].ravel()] = True; val = np.bincount(ue.ravel(), minlength=n).astype(float); nf = np.bincount(F.ravel(), minlength=n).astype(float)
    def step(X):
        X = np.asarray(X, float); sh = X.shape; X = X.reshape(n, -1); fp = X[F].mean(1); mid = X[ue].mean(1); s = np.zeros((ne, X.shape[1])); np.add.at(s, inv.ravel(), fp[fe]); ep = np.where(bnd[:, None], mid, (X[ue].sum(1) + s) / 4)
        q = np.zeros_like(X); np.add.at(q, F.ravel(), np.repeat(fp, 4, 0)); r = np.zeros_like(X); np.add.at(r, ue[:, 0], mid); np.add.at(r, ue[:, 1], mid); k = np.maximum(val, 1)[:, None]; vp = (q / np.maximum(nf, 1)[:, None] + 2 * r / k + (k - 3) * X) / k
        b = np.zeros_like(X); be = ue[bnd]; np.add.at(b, be[:, 0], X[be[:, 1]]); np.add.at(b, be[:, 1], X[be[:, 0]]); vp = np.where(bv[:, None], .75 * X + b / 8, vp); return np.concatenate([vp, ep, fp]).reshape((n + ne + m,) + sh[1:])
    e = n + inv; c = (n + ne + np.arange(m))[:, None]; F2 = np.concatenate([np.concatenate([F[:, [j]], e[:, [j]], c, e[:, [(j - 1) % 4]]], 1) for j in range(4)]); um = UV.mean(1); mu = (UV + np.roll(UV, -1, 1)) / 2
    U2 = np.concatenate([np.stack([UV[:, j], mu[:, j], um, mu[:, (j - 1) % 4]], 1) for j in range(4)]); return step(V), F2, U2, np.tile(tag, 4), [step(x) for x in extra], step


class Skin:
    """Weights (and hits) from the naked body: every garment moves with the skin under it."""
    def __init__(s, V, F, W): s.V, s.W = V, W; s.T = np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]]); s.b = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(map(int, t)) for t in s.T])
    def near(s, p): h, n, i, d = s.b.find_nearest(Vector(p)); return np.array(h), np.array(n), i, d
    def ray(s, o, d): h, n, i, _ = s.b.ray_cast(Vector(o), Vector(d)); return (None, None, None) if h is None else (np.array(h), np.array(n), i)
    def w(s, P):
        O = np.zeros((len(P), s.W.shape[1]))
        for k, p in enumerate(np.asarray(P, float)): h, _, i, _ = s.near(p); O[k] = s.bary(h, i)
        return O
    def bary(s, h, i):
        a, b, c = s.V[s.T[i]]; M = np.stack([b - a, c - a], 1); q = np.linalg.lstsq(M, h - a, rcond=None)[0]; l = np.clip([1 - q.sum(), q[0], q[1]], 0, 1); return (l / l.sum()) @ s.W[s.T[i]]


def emit(p, col, bones, orig=None, shapes=None, limit=4):
    """Part -> Blender object with UVMap, tag, orig (rest position the painter works in), vertex groups (4 per vertex) and custom normals where given."""
    V, F, U, T, W, N = p.arrays(); me = bpy.data.meshes.new(p.name); me.from_pydata([tuple(v) for v in V], [], F); o = bpy.data.objects.new(p.name, me); col.objects.link(o)
    if len(me.polygons) != len(F): raise RuntimeError(p.name + ": bad faces")
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.concatenate([u.reshape(-1, 2) for u in U]).ravel()); me.attributes.new("tag", "INT", "FACE").data.foreach_set("value", T.astype(np.int32)); me.attributes.new("orig", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(V if orig is None else orig, np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); G = [o.vertex_groups.new(name=b) for b in bones]; k = np.argsort(-W, 1)[:, :limit]; q = np.take_along_axis(W, k, 1); q[q < .004] = 0; q /= np.maximum(q.sum(1, keepdims=True), 1e-9)
    for i in range(len(V)):
        for j in range(limit):
            if q[i, j] > 0: G[k[i, j]].add([i], float(q[i, j]), "REPLACE")
    if shapes:
        o.shape_key_add(name="Basis")
        for n, d in shapes.items(): b = o.shape_key_add(name=n); b.value = 0; b.data.foreach_set("co", (V + d).astype(np.float32).ravel())
    if np.isfinite(N[:, 0]).any():
        vn = np.zeros(len(V) * 3, np.float32); me.vertices.foreach_get("normal", vn); vn = vn.reshape(-1, 3); g = np.isfinite(N[:, 0]); vn[g] = N[g] / np.maximum(np.linalg.norm(N[g], axis=1, keepdims=True), 1e-9); me.normals_split_custom_set_from_vertices(vn)
    return o

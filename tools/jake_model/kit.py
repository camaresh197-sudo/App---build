"""Helpers for build_jake.py: read and write GLB files as plain arrays, and the C mesh kit (raster, nearest point, rays)."""
import ctypes as C, json, os, struct, subprocess, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
_so = os.path.join(tempfile.gettempdir(), "jake_meshlib.so")
if not os.path.exists(_so) or os.path.getmtime(_so) < os.path.getmtime(HERE + "/meshlib.c"):
    subprocess.check_call(["gcc", "-O3", "-march=native", "-fopenmp", "-shared", "-fPIC", "-o", _so, HERE + "/meshlib.c", "-lm"])
L = C.CDLL(_so); L.bvh_new.restype = C.c_void_p
fp = lambda a: a.ctypes.data_as(C.c_void_p)
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class Bvh:
    def __init__(s, v, f):
        s.v = np.ascontiguousarray(v, np.float32); s.f = np.ascontiguousarray(f, np.int32); s.h = C.c_void_p(L.bvh_new(fp(s.v), fp(s.f), len(s.f)))
    def near(s, q, n=None, cosmin=0.0):
        q = np.ascontiguousarray(q, np.float32); N = len(q); t = np.empty(N, np.int32); w = np.empty((N, 3), np.float32); d = np.empty(N, np.float32)
        n = None if n is None else np.ascontiguousarray(n, np.float32)
        L.bvh_near(s.h, fp(q), None if n is None else fp(n), C.c_float(cosmin), N, fp(t), fp(w), fp(d)); return t, w, d
    def ray(s, o, d, tmax=100.0):
        o = np.ascontiguousarray(o, np.float32); d = np.ascontiguousarray(np.broadcast_to(d, o.shape), np.float32); N = len(o); t = np.empty(N, np.int32); w = np.empty((N, 3), np.float32); x = np.empty(N, np.float32)
        L.bvh_ray(s.h, fp(o), fp(d), C.c_float(tmax), N, fp(x), fp(t), fp(w)); return x, t, w
    def at(s, a, t, w): return (a[s.f[t]] * w[..., None]).sum(1)


def raster(p, f, W, H):
    p = np.ascontiguousarray(p, np.float32); f = np.ascontiguousarray(f, np.int32); z = np.empty((H, W), np.float32); i = np.empty((H, W), np.int32); w = np.zeros((H, W, 3), np.float32)
    L.raster(fp(p), fp(f), len(f), W, H, fp(z), fp(i), fp(w)); return z, i, w


def normals(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); o = np.zeros_like(v, dtype=np.float64)
    for k in range(3): np.add.at(o, f[:, k], n)
    return (o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-20)).astype(np.float32)


class Glb:
    def __init__(s, path):
        b = open(path, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; s.j = json.loads(b[20:20 + n]); s.b = b[28 + n:]
    def acc(s, i):
        a = s.j["accessors"][i]; t = CT[a["componentType"]]; c = NC[a["type"]]
        if "bufferView" in a:
            v = s.j["bufferViews"][a["bufferView"]]; o = v.get("byteOffset", 0) + a.get("byteOffset", 0); st = v.get("byteStride", 0); w = np.dtype(t).itemsize * c
            x = np.frombuffer(s.b, t, a["count"] * c, o).reshape(-1, c) if st in (0, w) else np.stack([np.frombuffer(s.b, t, c, o + k * st) for k in range(a["count"])])
        else: x = np.zeros((a["count"], c), t)
        if "sparse" in a:
            x = x.copy(); q = a["sparse"]; vi = s.j["bufferViews"][q["indices"]["bufferView"]]; vv = s.j["bufferViews"][q["values"]["bufferView"]]
            ix = np.frombuffer(s.b, CT[q["indices"]["componentType"]], q["count"], vi.get("byteOffset", 0) + q["indices"].get("byteOffset", 0)); x[ix] = np.frombuffer(s.b, t, q["count"] * c, vv.get("byteOffset", 0) + q["values"].get("byteOffset", 0)).reshape(-1, c)
        if a.get("normalized"): x = x.astype(np.float32) / np.iinfo(t).max
        return x
    def image(s, i):
        v = s.j["bufferViews"][s.j["images"][i]["bufferView"]]; return s.b[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
    def joints(s):      # names, parents, global rest 4x4
        ns = s.j["nodes"]; par = {c: i for i, n in enumerate(ns) for c in n.get("children", [])}; js = s.j["skins"][0]["joints"]
        def loc(n):
            if "matrix" in n: return np.array(n["matrix"]).reshape(4, 4).T
            x, y, z, w = n.get("rotation", [0, 0, 0, 1]); m = np.eye(4); m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(n.get("scale", [1, 1, 1])); m[:3, 3] = n.get("translation", [0, 0, 0]); return m
        def glo(i): return (glo(par[i]) if i in par else np.eye(4)) @ loc(ns[i])
        return [ns[i]["name"] for i in js], [js.index(par[i]) if par.get(i) in js else -1 for i in js], np.array([glo(i) for i in js])
    def mesh(s, name):      # first node with that name: arrays of its primitives, joined
        n = next(x for x in s.j["nodes"] if x.get("name") == name and "mesh" in x); m = s.j["meshes"][n["mesh"]]; out = []
        for p in m["primitives"]:
            a = p["attributes"]; d = {"P": s.acc(a["POSITION"]).astype(np.float64), "N": s.acc(a["NORMAL"]), "UV": s.acc(a["TEXCOORD_0"]) if "TEXCOORD_0" in a else None, "F": s.acc(p["indices"]).reshape(-1, 3).astype(np.int32), "mat": p.get("material")}
            nj = len(s.j["skins"][0]["joints"]); W = np.zeros((len(d["P"]), nj), np.float32); J = s.acc(a["JOINTS_0"]); w = s.acc(a["WEIGHTS_0"]).astype(np.float32)
            for k in range(4): np.add.at(W, (np.arange(len(W)), J[:, k]), w[:, k])
            d["W"] = W; d["S"] = {q: s.acc(t["POSITION"]).astype(np.float64) for q, t in zip(m.get("extras", {}).get("targetNames", []), p.get("targets", []))}; out.append(d)
        return out


def weld(P, dig=5):
    k, i = np.unique(np.round(P, dig), axis=0, return_inverse=True); return i.ravel().astype(np.int32), len(k)


def decimate(m, target, imp=None, dig=5, maxcost=1e9):
    """Fewer triangles by collapsing onto vertices that stay: returns the mesh dict cut down to the vertices still used."""
    P = np.ascontiguousarray(m["P"], np.float32); w, nw = weld(P, dig); f = np.ascontiguousarray(m["F"], np.int32).copy(); imp = np.ones(len(P), np.float32) if imp is None else np.ascontiguousarray(imp, np.float32)
    n = L.decimate(fp(P), fp(w), fp(imp), len(P), nw, fp(f), len(f), int(target), C.c_double(maxcost)); return keep(m, f[:n])


def keep(m, f):
    u, i = np.unique(f, return_inverse=True); o = {}
    for k, v in m.items():
        if k == "F": o[k] = i.reshape(-1, 3).astype(np.int32)
        elif k == "S": o[k] = {q: x[u] for q, x in v.items()}
        elif isinstance(v, np.ndarray) and len(v) == len(m["P"]): o[k] = v[u]
        else: o[k] = v
    return o


def join(ms):
    o = {}; b = 0; F = []
    for m in ms: F.append(m["F"] + b); b += len(m["P"])
    ks = set().union(*[m["S"].keys() for m in ms]); o["F"] = np.concatenate(F)
    for k in ("P", "N", "UV", "W"): o[k] = np.concatenate([m[k] for m in ms])
    if all("C" in m for m in ms): o["C"] = np.concatenate([m["C"] for m in ms])
    if all("T" in m for m in ms): o["T"] = np.concatenate([m["T"] for m in ms])
    o["S"] = {q: np.concatenate([m["S"].get(q, np.zeros_like(m["P"])) for m in ms]) for q in sorted(ks)}; return o


def corners(P, F, w=None):      # smooth normals weighted by the angle at each corner; points sharing a place share one
    P = P.astype(np.float64); w, n = (w, int(w.max()) + 1) if w is not None else weld(P); o = np.zeros((n, 3)); t = P[F]; q = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-20)
    for k in range(3):
        a, b = t[:, (k + 1) % 3] - t[:, k], t[:, (k + 2) % 3] - t[:, k]; g = np.arccos(np.clip((a * b).sum(1) / np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-20), -1, 1)); np.add.at(o, w[F[:, k]], q * g[:, None])
    return (o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-20))[w].astype(np.float32)


def mend(m, keep_=.80):      # after cutting down: a point whose old normal no longer fits the faces round it takes theirs
    g = corners(m["P"], m["F"]); d = (g * m["N"]).sum(1); k = np.clip((d - keep_ + .25) / .25, 0, 1)[:, None]; n = m["N"] * k + g * (1 - k); m["N"] = (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)).astype(np.float32); print("normals mended", int((k[:, 0] < .99).sum()), "of", len(k)); return m

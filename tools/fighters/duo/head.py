"""His textured head.   python3 bare.py save BARE.npz
blender -b --factory-startup -P head.py -- geo BARE.npz GEO.npz          the refined head, laid out on its own sheet, with what each view of the picture can see
python3 skin.py PICTURE GEO.npz TEXDIR                                    textures and the fields that say where hair, beard and brows grow
blender -b --factory-startup -P head.py -- render BARE.npz TEXDIR OUT.png front|side|three
"""
import sys, os, math
import numpy as np
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trace as tr, detail


def islands(F, uv):
    par = list(range(len(F)))
    def find(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    seen = {}; key = np.round(uv, 5)
    for i in range(len(F)):
        for k in range(4):
            e = tuple(sorted([tuple(key[i, k]), tuple(key[i, (k + 1) % 4])]))
            if e in seen: par[find(i)] = find(seen[e])
            else: seen[e] = i
    return np.array([find(i) for i in range(len(F))])


def atlas(S, F, uv):
    """MakeHuman's own unwrap of the head, its pieces moved so the face gets most of a square sheet"""
    r = islands(F, uv); ids = sorted(np.unique(r), key=lambda i: -(r == i).sum()); out = uv.copy(); eyes = 0; rest = 0
    for n, i in enumerate(ids):
        m = r == i; lo, hi = uv[m].min((0, 1)), uv[m].max((0, 1)); c = S[F[m]].mean((0, 1))
        if n == 0: box = (.004, .004, .640, .996)
        elif c[2] < 1.54 and m.sum() > 100: box = (.648, .800, .996, .996)                      # neck
        elif abs(c[0]) < .01 and m.sum() > 100: box = (.648, .004, .860, .170)                  # inside the mouth
        elif abs(c[0]) > .02 and m.sum() > 100: box = (.648 + .112 * eyes, .180, .752 + .112 * eyes, .300); eyes += 1
        else: box = (.648 + .03 * rest, .310, .676 + .03 * rest, .338); rest = (rest + 1) % 10
        k = min((box[2] - box[0]) / max(hi[0] - lo[0], 1e-6), (box[3] - box[1]) / max(hi[1] - lo[1], 1e-6)); out[m] = (uv[m] - lo) * k + box[:2]
    return out


def head_mesh(d):
    S, F, col = d["S"], d["F"], d["col"]; u, inv = np.unique(F, return_inverse=True); F2 = inv.reshape(F.shape); me = bpy.data.meshes.new("head"); me.from_pydata(S[u].tolist(), [], F2.tolist())
    me.uv_layers.new(name="uv").data.foreach_set("uv", atlas(S, F, d["uv"]).astype(np.float32).ravel()); at = me.color_attributes.new("c", "FLOAT_COLOR", "POINT"); at.data.foreach_set("color", np.c_[col[u] ** 2.2, np.ones(len(u))].astype(np.float32).ravel()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.attributes.new("ear", "FLOAT", "POINT").data.foreach_set("value", d["ear"][u].astype(np.float32)); me.attributes.new("nos", "FLOAT", "POINT").data.foreach_set("value", d["nos"][u].astype(np.float32)); detail.apply(me); return me


def link(name, me):
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); return o


def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)


def eye_balls(ball, seg=64, rings=48):
    """-> triangles of both eyeballs, for what they hide"""
    t = np.linspace(0, math.pi, rings); p = np.linspace(0, 2 * math.pi, seg); T, P = np.meshgrid(t, p, indexing="ij"); V = np.stack([np.sin(T) * np.cos(P), np.sin(T) * np.sin(P), np.cos(T)], -1).reshape(-1, 3) * ball[3]; out_v, out_f = [], []
    for sx in (1, -1):
        base = len(out_v); out_v.extend((V + [sx * ball[0], ball[1], ball[2]]).tolist())
        for i in range(rings - 1):
            for j in range(seg - 1): a = base + i * seg + j; out_f.append([a, a + 1, a + seg + 1, a + seg])
    return out_v, out_f


def open_corner(V, VN, T, TUV, extra, d):
    """cut the head's own skin out of the opening at each inner eye corner, exactly along the lids' edges (it showed there as grey flaps). face_hair.inner_corners closes the opening. -> V, VN, T, TUV, extra (per point values)"""
    import face_hair
    up, lo = [np.array(sorted(q)) for q in (tr.LID_UP, tr.LID_LO)]
    def g(q): x, y = np.abs(q[..., 0]) / tr.PX, (tr.EYE_Z - q[..., 2]) / tr.PX + tr.EYE_PX; return np.minimum(np.minimum(y - np.interp(x, up[:, 0], up[:, 1]), np.interp(x, lo[:, 0], lo[:, 1]) - y), np.minimum(62 - x, x - 39.3)) - .02
    r_ = np.linalg.norm(V - np.stack([np.sign(V[:, 0]) * d["ball"][0], np.full(len(V), d["ball"][1]), np.full(len(V), d["ball"][2])], 1), axis=1); x_, y_ = np.abs(V[:, 0]) / tr.PX, (tr.EYE_Z - V[:, 2]) / tr.PX + tr.EYE_PX; in_ = np.zeros(len(V), bool)
    for side in (1, -1):      # between the lid edges as they really run at the outer corner
        rims = [face_hair.rim_line(d["S"], d["rim" if side > 0 else "rimr"], d["rimup"], w, side, 60)[0] for w in (True, False)]; rt, rb = [np.interp(x_, *(lambda o: (np.abs(p[o, 0]) / tr.PX, (tr.EYE_Z - p[o, 2]) / tr.PX + tr.EYE_PX))(np.argsort(np.abs(p[:, 0])))) for p in rims]; in_ |= (V[:, 0] * side > 0) & (x_ > 78) & (x_ < 102) & (y_ > rt + .5) & (y_ < rb - .5) & (V[:, 1] < d["ball"][1])
    gone = (in_[T].sum(1) >= 2) & (r_[T] > d["ball"][3] - .0001).any(1); T, TUV = T[~gone], TUV[~gone]; print("outer corners: taken out in front of the eyeball", int(gone.sum()))
    s = np.where(V[:, 1] < d["ball"][1], g(V), -1); n = (s[T] > 0).sum(1); cut = np.flatnonzero((n > 0) & (n < 3)); pts, new, tri, tuv = {}, [], [], []
    def cross(a, b):      # a outside, b inside: the point of the edge that lies on the lid's line
        if (a, b) not in pts:
            t0, t1 = 0.0, 1.0
            for _ in range(14): t = (t0 + t1) / 2; t0, t1 = (t, t1) if g(V[a] * (1 - t) + V[b] * t) <= 0 else (t0, t)
            pts[a, b] = (len(V) + len(new), t0); new.append((a, b, t0))
        return pts[a, b]
    for k in cut:
        poly = []
        for i in range(3):
            a, b = T[k, i], T[k, (i + 1) % 3]; ua, ub = TUV[k, i], TUV[k, (i + 1) % 3]
            if s[a] <= 0: poly.append((a, ua))
            if (s[a] <= 0) != (s[b] <= 0): p, t = cross(a, b) if s[a] <= 0 else cross(b, a); poly.append((p, ua * (1 - t) + ub * t if s[a] <= 0 else ub * (1 - t) + ua * t))
        for i in range(1, len(poly) - 1): tri.append([poly[0][0], poly[i][0], poly[i + 1][0]]); tuv.append([poly[0][1], poly[i][1], poly[i + 1][1]])
    a, b, t = np.array([q[0] for q in new]), np.array([q[1] for q in new]), np.array([q[2] for q in new])[:, None]; mixed = lambda q: np.concatenate([q, q[a] * (1 - t) + q[b] * t if q.ndim == 2 else q[a] * (1 - t[:, 0]) + q[b] * t[:, 0]])
    T, TUV = np.concatenate([T[n == 0], np.array(tri)]), np.concatenate([TUV[n == 0], np.array(tuv)]); V, VN, extra = mixed(V), mixed(VN), [mixed(q) for q in extra]; used, T = np.unique(T, return_inverse=True); T = T.reshape(-1, 3); VN = VN[used] / np.linalg.norm(VN[used], axis=1, keepdims=True)
    print("eye corners opened", len(cut), "triangles cut", int((n == 3).sum()), "taken out"); return V[used], VN, T, TUV, [q[used] for q in extra]


def export(bare, out):
    d = np.load(bare); clear(); me = head_mesh(d); o = link("head", me); m = o.modifiers.new("s", "SUBSURF"); m.levels = 1; e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); e.calc_loop_triangles()
    n = len(e.vertices); V = np.empty(n * 3); e.vertices.foreach_get("co", V); V = V.reshape(-1, 3); VN = np.array([v.normal for v in e.vertices]); T = np.empty(len(e.loop_triangles) * 3, int); e.loop_triangles.foreach_get("vertices", T); T = T.reshape(-1, 3); L = np.empty(len(T) * 3, int); e.loop_triangles.foreach_get("loops", L); uv = np.empty(len(e.loops) * 2); e.uv_layers["uv"].data.foreach_get("uv", uv); TUV = uv.reshape(-1, 2)[L.reshape(-1, 3)]; ear = np.empty(n); e.attributes["ear"].data.foreach_get("value", ear); nos = np.empty(n); e.attributes["nos"].data.foreach_get("value", nos)
    V, VN, T, TUV, (ear, nos) = open_corner(V, VN, T, TUV, (ear, nos), d); n = len(V); ev, ef = eye_balls(d["ball"]); tree = BVHTree.FromPolygons(V.tolist() + ev, T.tolist() + [[i + n for i in f] for f in ef]); vis_f = np.zeros(n); vis_s = np.zeros(n)
    for i in range(n):
        p = Vector(V[i]) + Vector(VN[i]) * .0004; vis_f[i] = tree.ray_cast(p + Vector((0, -.0004, 0)), Vector((0, -1, 0)))[0] is None; sx = 1 if V[i, 0] >= 0 else -1; vis_s[i] = tree.ray_cast(p + Vector((sx * .0004, 0, 0)), Vector((sx, 0, 0)))[0] is None
    dirs = [Vector(q).normalized() for q in ((0, -1, 0), (1, -1, 0), (-1, -1, 0), (1, 0, 0), (-1, 0, 0), (0, -1, -1), (0, 0, -1), (1, 0, -1), (-1, 0, -1), (0, -1, 1))]; outer = np.zeros(n)                          # 0 = inside the mouth or behind a lid
    for i in range(n):
        p = Vector(V[i]) + Vector(VN[i]) * .0006; outer[i] = any(tree.ray_cast(p, q)[0] is None for q in dirs)
    np.savez(out, V=V, VN=VN, T=T, TUV=TUV, ear=ear, nos=nos, vis_f=vis_f, vis_s=vis_s, outer=outer); print("head", n, "points", len(T), "triangles")


if __name__ == "__main__":
    A = sys.argv[sys.argv.index("--") + 1:]
    if A[0] == "geo": export(A[1], A[2])
    else:
        import head_look; head_look.render(*A[1:])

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


def flatten_corner(V, VN, T):
    """the skin pocket at each inner eye corner lies on the eyeball's curve instead of swelling in front of it"""
    px = tr.PX; bx, by, bf, br = tr.BALL; cy, cz = tr.py(bf) + br, tr.fz(by); up, lo = [np.array(sorted(q)) for q in (tr.LID_UP, tr.LID_LO)]
    d = np.abs(V[:, 0]) / px; y = (tr.EYE_Z - V[:, 2]) / px + tr.EYE_PX; h = br ** 2 - (np.abs(V[:, 0]) - bx * px) ** 2 - (V[:, 2] - cz) ** 2
    S = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    top, bot = np.interp(d, up[:, 0], up[:, 1]), np.interp(d, lo[:, 0], lo[:, 1]); open_ = (d > 37) & (d < 62) & (y > top) & (y < bot + .9 * ((d > 42) & (d < 53))) & (V[:, 1] < cy)
    want = cy - np.sqrt(np.maximum(h, (.42 * br) ** 2)) + np.interp(d, [38, 44, 45.5, 48], [-.0009, -.0007, .0009, .0022]); m = open_ & (V[:, 1] < want)
    V[m, 1] += ((want - V[:, 1]) * S(-.2, 2.6, y - top) * S(-1.2, .3, bot - y))[m]                      # eased in from the lids, so no step
    soft = (d > 41) & (d < 56) & (y > bot - 4.5) & (y < bot + 1.2) & (V[:, 1] < cy); E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); E = E[soft[E[:, 0]]]
    for _ in range(3):
        acc = np.zeros(len(V)); cnt = np.zeros(len(V)); np.add.at(acc, E[:, 0], V[E[:, 1], 1]); np.add.at(cnt, E[:, 0], 1); V[soft, 1] = .5 * V[soft, 1] + .5 * acc[soft] / np.maximum(cnt[soft], 1)
    m = m & (V[:, 1] >= want - .0004); nrm = V[m] - np.stack([np.sign(V[m, 0]) * bx * px, np.full(m.sum(), cy), np.full(m.sum(), cz)], 1); VN[m] = nrm / np.linalg.norm(nrm, axis=1, keepdims=True); print("eye corner flattened", int(m.sum()))


def export(bare, out):
    d = np.load(bare); clear(); me = head_mesh(d); o = link("head", me); m = o.modifiers.new("s", "SUBSURF"); m.levels = 1; e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); e.calc_loop_triangles()
    n = len(e.vertices); V = np.empty(n * 3); e.vertices.foreach_get("co", V); V = V.reshape(-1, 3); VN = np.array([v.normal for v in e.vertices]); T = np.empty(len(e.loop_triangles) * 3, int); e.loop_triangles.foreach_get("vertices", T); T = T.reshape(-1, 3); L = np.empty(len(T) * 3, int); e.loop_triangles.foreach_get("loops", L); uv = np.empty(len(e.loops) * 2); e.uv_layers["uv"].data.foreach_get("uv", uv); TUV = uv.reshape(-1, 2)[L.reshape(-1, 3)]; ear = np.empty(n); e.attributes["ear"].data.foreach_get("value", ear); nos = np.empty(n); e.attributes["nos"].data.foreach_get("value", nos)
    flatten_corner(V, VN, T); ev, ef = eye_balls(d["ball"]); tree = BVHTree.FromPolygons(V.tolist() + ev, T.tolist() + [[i + n for i in f] for f in ef]); vis_f = np.zeros(n); vis_s = np.zeros(n)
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

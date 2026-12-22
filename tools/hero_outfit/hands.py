"""blender -b --factory-startup -P hands.py -- OUT.npz : one right hand (hand-joint space: fingers -y, palm +z, thumb +x) as a single skin."""
import bpy, sys, numpy as np
from mathutils import Vector
out = sys.argv[-1]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.scene.cursor.location = (0, 0, 0); V, F = [], []
def ball(c, r, sc=(1, 1, 1), R=None):
    n, m = 20, 12; u, v = np.meshgrid(np.arange(n) * 2 * np.pi / n, np.linspace(0, np.pi, m)); p = np.stack([np.sin(v) * np.cos(u), np.cos(v), np.sin(v) * np.sin(u)], -1).reshape(-1, 3) * r * np.array(sc); p = p @ R.T if R is not None else p; b = sum(map(len, V)); V.append(p + c)
    for i in range(m - 1):
        for j in range(n): a, k = b + i * n + j, b + i * n + (j + 1) % n; F.append((a, k, k + n, a + n))
def chain(pts, rs, flat=1., k=26):
    pts = np.array(pts, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    for t in np.linspace(0, d[-1], k): ball(np.array([np.interp(t, d, pts[:, i]) for i in range(3)]), float(np.interp(t, d, rs)), (1, 1, flat))
# palm: metacarpals fanning from the wrist, then the two mounds
for f in range(4): x = -.03 + .02 * f; chain([(x * .42, .000, -.001), (x * .80, -.040, -.002), (x, -.075, -.002)], [.0145, .0140, .0118], .92)
chain([(0, .040, 0), (0, .010, 0), (0, -.012, 0)], [.0255, .0245, .0225], .80, 14)
ball((.022, -.030, .006), .019, (.85, 1.35, .72)); ball((-.024, -.036, .005), .016, (.8, 1.6, .75)); ball((0, -.045, .001), .022, (1.35, 1.3, .55))
TL = [.031, .043, .048, .044]
for f in range(4):
    a = (f - 1.5) * .17; d = np.array([np.sin(a), -np.cos(a), 0]); k = np.array([-.03 + .02 * f, -.075, 0]); q = [.86, .96, 1.0, .98][f]; p2 = k + d * .048; L = TL[f]
    chain([k - d * .012 + [0, 0, -.001], k + d * .004, k + d * .024, p2, p2 + d * L * .5, p2 + d * (L * .82)], [r * q for r in (.0108, .0104, .0093, .0096, .0084, .0076)], .94, 40)
    ball(k + [0, 0, -.0055], .0078 * q)                                                                               # knuckle
    for s_, r in ((0., .0030), (.52, .0024)): ball(p2 + d * L * s_ + [0, 0, -.0068 * q], r * 1.6, (1.5, 1.1, .8))                    # finger joints on the back
a = .7; d = np.array([np.sin(a), -np.cos(a), 0]); k = np.array([.03, -.02, .01]); p2 = k + d * .036
chain([k - d * .020 + [-.004, 0, -.002], k, k + d * .018, p2, p2 + d * .018, p2 + d * .029], [.0125, .0125, .0108, .0112, .0100, .0084], .92, 40)
chain([k + d * .012, [.034, -.050, .003], [.030, -.068, 0]], [.0060, .0050, .0060], .8, 16)                                                 # the web
me = bpy.data.meshes.new("h"); me.from_pydata(np.concatenate(V).tolist(), [], F); o = bpy.data.objects.new("h", me); bpy.context.collection.objects.link(o); bpy.context.view_layer.objects.active = o
m = o.modifiers.new("r", "REMESH"); m.mode = "VOXEL"; m.voxel_size = .00115; m = o.modifiers.new("s", "SMOOTH"); m.factor = .5; m.iterations = 9
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); hi = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); n = sum(len(p.vertices) - 2 for p in hi.polygons)
o2 = bpy.data.objects.new("l", hi); bpy.context.collection.objects.link(o2); m = o2.modifiers.new("d", "DECIMATE"); m.ratio = 7000 / n; m = o2.modifiers.new("t", "TRIANGULATE"); bpy.context.view_layer.update(); lo = bpy.data.meshes.new_from_object(o2.evaluated_get(bpy.context.evaluated_depsgraph_get()))
X = np.array([v.co for v in lo.vertices]); T = np.array([p.vertices[:] for p in lo.polygons]); hx = np.array([v.co for v in hi.vertices]); hn = np.array([v.normal for v in hi.vertices])
from mathutils.kdtree import KDTree
kd = KDTree(len(hx)); [kd.insert(Vector(p), i) for i, p in enumerate(hx)]; kd.balance(); N = np.array([hn[[j for _, j, _ in kd.find_n(Vector(p), 6)]].mean(0) for p in X]); N /= np.linalg.norm(N, axis=1, keepdims=True)
np.savez(out, V=X, F=T, N=N, TL=TL); print("hand", n, "->", len(T), X.min(0).round(3), X.max(0).round(3))

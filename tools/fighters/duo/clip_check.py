"""How deep hands and forearms go into his jeans, shirt or head, frame by frame.  blender -b Cam.blend -P clip_check.py -- walk run ...
With --fix=OUT.blend the arm eases outward round the bad frames until it is clear, and the result is saved."""
import bpy, sys, os, numpy as np; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import faces
from mathutils.bvhtree import BVHTree; from mathutils import Vector, Quaternion
O = bpy.data.objects; S = bpy.context.scene; sk = O["Skin"]; names = [g.name for g in sk.vertex_groups]; side = {}
for s in "lr":
    w = {i for i, n in enumerate(names) if n.endswith("_" + s) and n.startswith(("hand", "index", "middle", "ring", "pinky", "thumb", "lowerarm", "forearm"))}; side[s] = [v.index for v in sk.data.vertices if sum(g.weight for g in v.groups if g.group in w) > .97]
for o in O:
    if o.type == "MESH" and o.name not in ("Skin", "Jeans", "Shirt", "Head"): o.hide_viewport = True
def pts(o, dg): e = o.evaluated_get(dg); m = e.data; a = np.empty(len(m.vertices) * 3); m.vertices.foreach_get("co", a); return a.reshape(-1, 3), [list(p.vertices) for p in m.polygons]
def crossings(T, p):
    d = Vector((.13, .21, .969)).normalized(); q = p
    for _ in range(12):
        r = T.ray_cast(q, d)
        if r[0] is None: return
        yield r; q = r[0] + d * 1e-5
def look(kind):
    faces.play(kind); a = bpy.data.actions[kind]; bad = {}; last = int(a.frame_range[1])
    for f in range(last + (not a.use_cyclic)):
        S.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); V, _ = pts(sk, dg)
        for t in ("Jeans", "Shirt", "Head"):
            P, F = pts(O[t], dg); T = BVHTree.FromPolygons(P.tolist(), F)
            for s in "lr":
                deep, n = 0, 0
                for v in side[s][::2]:
                    p = Vector(V[v].tolist()); q, nn, i, d = T.find_nearest(p, .08)
                    if q is not None and (p - q) @ nn < -.002 and sum(1 for _ in crossings(T, p)) % 2: deep = max(deep, d); n += 1
                if n > 3: bad.setdefault((t, s), []).append((f, round(deep * 1e3), n))
    return bad


def clear(kind, bad):
    """upper arm outward, about the front-to-back axis; the turn swells and fades over some frames"""
    rig = O["DuoRig"]; a = bpy.data.actions[kind]; last = int(a.frame_range[1]); cb = a.layers[0].strips[0].channelbag(a.slots[0]); fr = np.arange(last + 1); loop = a.use_cyclic
    for s in "lr":
        w = np.zeros(last + 1)
        for (t, q), l in bad.items():
            if q != s: continue
            for f, d, n in l:
                x = np.abs(fr - f); x = np.minimum(x, last - x) if loop else x; w = np.maximum(w, (np.degrees((d + 5) / 520)) * np.exp(-(x / 7.) ** 2))
        if not w.any(): continue
        b = "upperarm_" + s; pb = rig.pose.bones[b]; fc = [cb.fcurves.find(f'pose.bones["{b}"].rotation_quaternion', index=i) for i in range(4)]; new = []
        for f in fr: S.frame_set(int(f)); B = pb.rotation_quaternion.copy(); R = pb.matrix.to_quaternion() @ B.inverted(); D = Quaternion((0, 1, 0), np.radians(w[f] * (-1 if s == "l" else 1))); new.append(R.inverted() @ D @ R @ B)
        for f, q in enumerate(new):
            for i in range(4): fc[i].keyframe_points[f].co[1] = q[i]
        [c.update() for c in fc]


ARGS = sys.argv[sys.argv.index("--") + 1:]; FIX = [x[6:] for x in ARGS if x.startswith("--fix=")]
for kind in [x for x in ARGS if not x.startswith("--")]:
    bad = look(kind); print("CLIPCHECK", kind, bad or "clean", flush=True)
    for i in range(6):
        if not (FIX and bad): break
        clear(kind, bad); bad = look(kind); print("CLIPCHECK", kind, "after pass", i + 1, bad or "clean", flush=True)
if FIX:
    for o in O: o.hide_viewport = False
    faces.bake(); faces.play(None); bpy.ops.wm.save_as_mainfile(filepath=FIX[0], compress=True)

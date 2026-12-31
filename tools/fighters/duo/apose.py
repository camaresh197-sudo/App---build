"""Makes a clean A-pose the pose he is built in: arms straight and down 48 degrees, palms toward the body, fingers nearly straight. Every clip still moves the same.
Run by lite.py; alone: blender -b X.blend --python apose.py -- OUT.blend"""
import bpy, sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lite_base import *; from mathutils import Matrix, Vector, Quaternion


def rot(a, b): return Vector(a).rotation_difference(Vector(b)).to_matrix()


def target(A):
    """armature-space matrix of every bone in the A-pose"""
    B = A.data.bones; R = {b.name: b.matrix_local.copy() for b in B}; P = {}; turn = {}
    for s, q in ((1, "l"), (-1, "r")):
        arm = Vector((s * .665, -.035, -.746)).normalized(); fore = Vector((s * .655, -.115, -.747)).normalized(); up = "upperarm_" + q; lo = "lowerarm_" + q; hd = "hand_" + q; d = lambda n: (B[n].tail_local - B[n].head_local).normalized()
        turn[up] = rot(d(up), arm); T1 = rot(d(lo), fore); turn[lo] = T1
        hand = Vector((s * .640, -.155, -.753)).normalized(); mid = (B["middle_01_" + q].head_local - B[hd].head_local).normalized(); T2 = rot(T1 @ mid, hand) @ T1
        # roll about the arm till the row of knuckles runs front to back, thumb in front
        kn = T2 @ (B["index_01_" + q].head_local - B["pinky_01_" + q].head_local); kn -= hand * (kn @ hand); want = Vector((-s * .30, -1, 0)); want -= hand * (want @ hand); an = kn.angle(want) * (1 if kn.cross(want) @ hand > 0 else -1); print("APOSE", q, "hand turned %.0f degrees" % np.degrees(an)); roll = lambda k: Matrix.Rotation(an * k, 3, hand)
        turn[lo] = roll(.35) @ T1; turn["forearm_twist_" + q] = roll(.7) @ T1; H = roll(1) @ T2; turn[hd] = H
        palm = hand.cross(H @ (B["index_01_" + q].head_local - B["pinky_01_" + q].head_local)).normalized(); palm = palm if palm @ Vector((-s, 0, -.8)) > 0 else -palm; front = palm.cross(hand).normalized(); front = front if front.y < 0 else -front
        for f, splay in (("index", 5), ("middle", 1), ("ring", -3), ("pinky", -9)):
            for i, curl in enumerate((5, 12, 19)):
                n = f"{f}_0{i + 1}_{q}"; a, c = np.radians(splay), np.radians(curl); t = (hand * np.cos(a) + front * np.sin(a)) * np.cos(c) + palm * np.sin(c); turn[n] = rot(H @ d(n), t) @ H
        for i, (a, c) in enumerate(((38, 14), (24, 14), (16, 16))):
            n = f"thumb_0{i + 1}_{q}"; a, c = np.radians(a), np.radians(c); t = ((hand * np.cos(a) + front * np.sin(a)) * np.cos(c) + palm * np.sin(c)).normalized(); turn[n] = rot(H @ d(n), H @ d(n) * .35 + t * .65) @ H
    def walk(b):
        if b.name in turn: M3 = turn[b.name] @ R[b.name].to_3x3()
        elif b.parent: M3 = P[b.parent.name].to_3x3() @ R[b.parent.name].to_3x3().inverted() @ R[b.name].to_3x3()
        else: M3 = R[b.name].to_3x3()
        h = R[b.name].translation if not b.parent else P[b.parent.name] @ (R[b.parent.name].inverted() @ R[b.name].translation); P[b.name] = Matrix.Translation(h) @ M3.to_4x4()
        for c in b.children: walk(c)
    for b in B:
        if not b.parent: walk(b)
    return R, P


def apply(A):
    R, P = target(A); D = {n: np.array(P[n] @ R[n].inverted()) for n in R}; names = {n for n in R if np.abs(D[n] - np.eye(4)).max() > 1e-5}
    for o in [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == A]:
        if not names & {g.name for g in o.vertex_groups}: continue
        m = read(o); W = np.zeros(len(m.V)); T = np.zeros((len(m.V), 4, 4))
        for b, w in m.W.items():
            if b in D: T += w[:, None, None] * D[b]; W += w
        ok = W > 1e-6; T[ok] /= W[ok, None, None]; T[~ok] = np.eye(4); V = np.einsum("nij,nj->ni", T[:, :3, :3], m.V) + T[:, :3, 3]
        if np.abs(V - m.V).max() < 1e-6: continue
        me = o.data; N = np.einsum("nij,nj->ni", T[:, :3, :3], m.N); N /= np.linalg.norm(N, axis=1, keepdims=True)
        if me.shape_keys:
            for k in me.shape_keys.key_blocks: k.data.foreach_set("co", (V + (np.einsum("nij,nj->ni", T[:, :3, :3], m.K[k.name]) if k.name in m.K else 0)).astype(np.float32).ravel())
        me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.update(); me.normals_split_custom_set_from_vertices(N.tolist()); print("APOSE moved", o.name, "up to %.0f mm" % (np.linalg.norm(V - m.V, axis=1).max() * 1e3))
    L0 = {b.name: (b.parent.matrix_local.inverted() @ b.matrix_local if b.parent else b.matrix_local.copy()) for b in A.data.bones}; ln = {b.name: b.length for b in A.data.bones}
    bpy.context.view_layer.objects.active = A; A.select_set(True); bpy.ops.object.mode_set(mode="EDIT"); eb = A.data.edit_bones
    for b in eb: b.use_connect = False
    for n in R: b = eb[n]; b.matrix = P[n]; b.length = ln[n]
    bpy.ops.object.mode_set(mode="OBJECT"); off = max(np.abs(np.array(A.data.bones[n].matrix_local) - np.array(P[n])).max() for n in R); print("APOSE rest bones off by %.6f" % off)
    # a clip's turn of a bone is counted from the pose it is built in: a fixed turn in front puts it back
    for b in A.data.bones:
        L = b.parent.matrix_local.inverted() @ b.matrix_local if b.parent else b.matrix_local; C = L.inverted() @ L0[b.name]
        if np.abs(np.array(C) - np.eye(4)).max() < 1e-5: continue
        q = C.to_quaternion(); M4 = np.array([[q.w, -q.x, -q.y, -q.z], [q.x, q.w, -q.z, q.y], [q.y, q.z, q.w, -q.x], [q.z, -q.y, q.x, q.w]]); t = np.array(C.translation); assert np.abs(t).max() < 1e-4, (b.name, t)
        for a in bpy.data.actions:
            for cb in [cb for l in a.layers for st in l.strips for cb in st.channelbags]:
                for kind, K, n in (("rotation_quaternion", M4, 4), ("location", np.array(C.to_3x3()), 3)):
                    fc = [cb.fcurves.find(f'pose.bones["{b.name}"].{kind}', index=i) for i in range(n)]
                    if fc[0] is None: continue
                    X = np.empty((n, len(fc[0].keyframe_points) * 2)); [f.keyframe_points.foreach_get("co", X[i]) for i, f in enumerate(fc)]; Y = X.copy(); Y[:, 1::2] = K @ X[:, 1::2]; [(f.keyframe_points.foreach_set("co", Y[i]), f.update()) for i, f in enumerate(fc)]


if __name__ == "__main__" and "apose.py" in " ".join(sys.argv) and "--" in sys.argv:
    apply(bpy.data.objects["DuoRig"]); bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index("--") + 1], compress=False)

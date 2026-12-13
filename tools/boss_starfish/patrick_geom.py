# patrick_geom.py (v46): geometry helpers for the Patrick rebuild, exec'd into build_patrick.py's globals.
# Everything is built as bmesh "parts" (one Blender object each, several materials), placed in final units except the head
# (patrick_head.py builds it in the old pre-scale head space and build_patrick moves it with HEAD_T and the drop).
# Modelled detail, not subdivision: tubes with many sides and rings, profiles that carry seams, hems, folds, treads.
import random
import numpy as np
from mathutils import noise as _noise

def _sm(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def _fall(d, r): return 0.0 if d >= r else 1.0 - _sm(d / r)
def _lerp(a, b, t): return a + (b - a) * t
def _clamp(x, a=0.0, b=1.0): return max(a, min(b, x))

class Part:
    """one object: faces added from rows of points (grids, tubes, fans) or from prototypes; per-face materials"""
    def __init__(s, name, mats=()):
        s.name = name; s.mats = list(mats); s.bm = bmesh.new()
    def mi(s, m):
        if m not in s.mats: s.mats.append(m)
        return s.mats.index(m)
    def verts(s, pts):
        return [s.bm.verts.new(p) for p in pts]
    def face(s, vs, m):
        try:
            f = s.bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index = s.mi(m); return f
    def grid(s, rows, m, closed=True, matfn=None, flip=False):
        """rows: list of lists of points (or of BMVerts). Quads between consecutive rows; closed wraps each row.
        Winding: row i -> i+1 along v, index j -> j+1 along u; normal = du x dv (flip reverses). Returns the vert rows."""
        R = [r if (r and isinstance(r[0], bmesh.types.BMVert)) else s.verts(r) for r in rows]
        for i in range(len(R) - 1):
            a, b = R[i], R[i + 1]
            n = len(a)
            for j in range(n if closed else n - 1):
                k = (j + 1) % n
                q = (a[j], a[k], b[k], b[j])
                if flip: q = q[::-1]
                mm = matfn(i, j) if matfn else m
                if q[0] is q[3] or q[1] is q[2]:        # a row shared at a pole: triangles
                    q = [v for v in q if q.count(v) == 1 or v is q[0]]
                    q = list(dict.fromkeys(q))
                    if len(q) < 3: continue
                s.face(list(q), mm)
        return R
    def fan(s, ring, centre, m, flip=False):
        """close a ring (BMVerts) with a fan to a centre point; returns the centre vert"""
        c = s.bm.verts.new(centre) if not isinstance(centre, bmesh.types.BMVert) else centre
        n = len(ring)
        for j in range(n):
            t = (ring[j], ring[(j + 1) % n], c)
            s.face(list(t[::-1]) if flip else list(t), m)
        return c
    def cap(s, ring, m, flip=False):
        """close a ring with an n-gon"""
        return s.face(list(ring[::-1]) if flip else list(ring), m)
    def proto(s, P, M, m=None, mats=None):
        """add a prototype (verts, faces, face material keys) transformed by M (4x4). mats maps keys -> material"""
        vs = [s.bm.verts.new(M @ Vector(p)) for p in P[0]]
        det = M.to_3x3().determinant()
        for f, k in zip(P[1], P[2]):
            ff = [vs[i] for i in f]
            if det < 0: ff = ff[::-1]
            s.face(ff, mats[k] if mats else m)
        return vs
    def done(s, smooth=True, recalc=False):
        if recalc: bmesh.ops.recalc_face_normals(s.bm, faces=s.bm.faces)
        me = bpy.data.meshes.new(s.name)
        s.bm.to_mesh(me); s.bm.free()
        for m in s.mats: me.materials.append(m)
        for p in me.polygons: p.use_smooth = smooth
        o = bpy.data.objects.new(s.name, me); scn.collection.objects.link(o)
        return o

# ---- prototypes: (verts, faces, keys). Built once, placed many times with Part.proto ----
def P_grid(rows, closed=True, key=0, flip=False, poles=()):
    """rows of points -> prototype; poles: ("start"/"end", point) close the first / last row with a fan"""
    vs, fs, ks = [], [], []
    idx = []
    for r in rows:
        idx.append(list(range(len(vs), len(vs) + len(r)))); vs += [tuple(p) for p in r]
    for i in range(len(idx) - 1):
        a, b = idx[i], idx[i + 1]; n = len(a)
        for j in range(n if closed else n - 1):
            k = (j + 1) % n
            q = [a[j], a[k], b[k], b[j]]
            fs.append(q[::-1] if flip else q); ks.append(key)
    for where, pt in poles:
        ring = idx[0] if where == "start" else idx[-1]
        c = len(vs); vs.append(tuple(pt)); n = len(ring)
        for j in range(n):
            t = [ring[j], ring[(j + 1) % n], c]
            if (where == "start") != flip: t = t[::-1]
            fs.append(t); ks.append(key)
    return vs, fs, ks

def P_merge(*ps):
    vs, fs, ks = [], [], []
    for P in ps:
        o = len(vs); vs += list(P[0]); fs += [[i + o for i in f] for f in P[1]]; ks += list(P[2])
    return vs, fs, ks

def P_lathe(prof, sides, key=0, top_pole=None, bot_pole=None, keyfn=None):
    """revolve a profile [(r, z)] about +Z (bottom to top). Normals outward. poles close the ends at (0,0,z)"""
    rows = [[(r * math.cos(2 * math.pi * j / sides), r * math.sin(2 * math.pi * j / sides), z) for j in range(sides)] for r, z in prof]
    poles = []
    if bot_pole is not None: poles.append(("start", (0, 0, bot_pole)))
    if top_pole is not None: poles.append(("end", (0, 0, top_pole)))
    P = P_grid(rows, True, key, False, poles)
    if keyfn:
        ks = list(P[2]); n = sides
        for fi in range((len(prof) - 1) * n): ks[fi] = keyfn(fi // n)
        P = (P[0], P[1], ks)
    return P

def P_cone(r, h, sides=10, rings=4, tip_round=0.25, key=0, base_in=0.0):
    """a tapered spike along +Z, base ring at z=0 (sunk base_in below), rounded tip"""
    prof = [(r * 1.02, -base_in)]
    for k in range(rings + 1):
        t = k / rings
        prof.append((r * (1 - t) ** 1.15 * (1 - tip_round * t * t) + r * 0.08 * (1 - t), h * t * (1 - tip_round * 0.25)))
    return P_lathe(prof, sides, key, top_pole=h, bot_pole=-base_in)

def P_dome(r, h, sides=12, rings=4, key=0, wobble=0.0, seed=0):
    """a low dome (spot / stud), base at z=0, optional irregular outline"""
    rnd = random.Random(seed); ph = [rnd.uniform(0, 6.28) for _ in range(3)]
    rows = []
    for k in range(rings + 1):
        t = k / rings
        a_ = math.pi / 2 * t
        rr = r * math.cos(a_); z = h * math.sin(a_)
        row = []
        for j in range(sides):
            a = 2 * math.pi * j / sides
            w = 1 + wobble * (0.5 * math.sin(2 * a + ph[0]) + 0.3 * math.sin(3 * a + ph[1]) + 0.2 * math.sin(5 * a + ph[2]))
            row.append((rr * w * math.cos(a), rr * w * math.sin(a), z - 0.0015 * (1 - t)))
        rows.append(row)
    rows.insert(0, [(p[0] * 1.03, p[1] * 1.03, -0.0025) for p in rows[0]])
    return P_grid(rows[:-1], True, key, False, [("end", (0, 0, h))])

def P_torus(R, r, nu=24, nv=10, key=0):
    rows = []
    for i in range(nv + 1):
        b = 2 * math.pi * i / nv
        rows.append([((R + r * math.cos(b)) * math.cos(2 * math.pi * j / nu), (R + r * math.cos(b)) * math.sin(2 * math.pi * j / nu), r * math.sin(b)) for j in range(nu)])
    rows = rows[:-1]
    P = P_grid(rows + [rows[0]], True, key, True)
    return P

def P_superbox(sx, sy, sz, n=4.0, nu=16, nv=10, key=0, shape=None):
    """superellipsoid ('rounded box'), half sizes sx sy sz, exponent n (2 = ellipsoid, larger = boxier); shape(p)->p"""
    def sgnp(c, e): return math.copysign(abs(c) ** e, c)
    e = 2.0 / n
    rows = []
    for i in range(1, nv):
        v = -math.pi / 2 + math.pi * i / nv
        row = []
        for j in range(nu):
            u = -math.pi + 2 * math.pi * j / nu
            p = (sx * sgnp(math.cos(v), e) * sgnp(math.cos(u), e), sy * sgnp(math.cos(v), e) * sgnp(math.sin(u), e), sz * sgnp(math.sin(v), e))
            row.append(shape(p) if shape else p)
        rows.append(row)
    bot = shape((0, 0, -sz)) if shape else (0, 0, -sz)
    top = shape((0, 0, sz)) if shape else (0, 0, sz)
    return P_grid(rows, True, key, False, [("start", bot), ("end", top)])

def frame_to(o, z_dir, x_hint=None):
    """4x4: origin o, +Z along z_dir, +X toward x_hint"""
    z = Vector(z_dir).normalized()
    x = Vector(x_hint) if x_hint is not None else (Vector((1, 0, 0)) if abs(z.x) < 0.9 else Vector((0, 1, 0)))
    x = (x - z * x.dot(z)).normalized(); y = z.cross(x)
    M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = Vector(o)
    return M

# ---- paths and tubes ----
def catmull(pts, n_per):
    """Catmull-Rom through pts (Vectors), n_per samples per span; returns the dense list"""
    P = [pts[0] * 2 - pts[1]] + list(pts) + [pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n_per):
            t = k / n_per; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(pts[-1].copy())
    return out

def resample(pts, n):
    """n points evenly spaced by arc length along the polyline pts"""
    L = [0.0]
    for a, b in zip(pts, pts[1:]): L.append(L[-1] + (b - a).length)
    out = []
    for k in range(n):
        s = L[-1] * k / (n - 1); j = 1
        while j < len(L) - 1 and L[j] < s: j += 1
        t = (s - L[j - 1]) / max(1e-9, L[j] - L[j - 1])
        out.append(pts[j - 1].lerp(pts[j], t))
    return out, L[-1]

def ptframes(pts, up):
    """parallel-transport frames (T, N, B) along pts; N starts as the part of `up` across the first tangent"""
    T = []
    for i in range(len(pts)):
        a = pts[max(0, i - 1)]; b = pts[min(len(pts) - 1, i + 1)]
        T.append((b - a).normalized())
    N0 = Vector(up) - T[0] * Vector(up).dot(T[0]); N0.normalize()
    F = [(T[0], N0, T[0].cross(N0))]
    for i in range(1, len(pts)):
        t0, n0, b0 = F[-1]; t1 = T[i]
        ax = t0.cross(t1)
        if ax.length > 1e-9:
            q = Quaternion(ax.normalized(), math.acos(_clamp(t0.dot(t1), -1, 1)))
            n1 = q @ n0
        else: n1 = n0.copy()
        n1 = (n1 - t1 * n1.dot(t1)).normalized()
        F.append((t1, n1, t1.cross(n1)))
    return F

def tube_rows(pts, F, sides, prof, a0=0.0):
    """rings round a path: prof(i, a) -> (radius along N/B at angle a, measured from N toward B), or a Vector offset"""
    rows = []
    for i, (p, (t, n, b)) in enumerate(zip(pts, F)):
        row = []
        for j in range(sides):
            a = a0 + 2 * math.pi * j / sides
            r = prof(i, a)
            if isinstance(r, tuple): row.append(p + n * r[0] + b * r[1] + t * (r[2] if len(r) > 2 else 0.0))
            else: row.append(p + (n * math.cos(a) + b * math.sin(a)) * r)
        rows.append(row)
    return rows

def sharpen(o, soft_pairs=(), hard=(), lim_soft=40.0, lim_hard=30.0):
    """smooth shading with sharp edges where two materials meet (except soft_pairs) or the surface bends past the limit"""
    me = o.data
    for p in me.polygons: p.use_smooth = True
    names = [m.name for m in me.materials]
    hardm = [n in hard for n in names]
    soft = {frozenset(p) for p in soft_pairs}
    bm = bmesh.new(); bm.from_mesh(me)
    n_sharp = 0
    for e in bm.edges:
        if len(e.link_faces) != 2: continue
        f0, f1 = e.link_faces
        m0, m1 = f0.material_index, f1.material_index
        lim = math.radians(lim_hard if (hardm[m0] or hardm[m1]) else lim_soft)
        diff = m0 != m1 and frozenset((names[m0], names[m1])) not in soft
        e.smooth = not (diff or e.calc_face_angle(0.0) > lim)
        n_sharp += not e.smooth
    bm.to_mesh(me); bm.free()
    return n_sharp

def orient_out(o, c, rad):
    """flip every face of an open shell if its faces further than rad from c face inward (toward c)"""
    me = o.data; acc = 0.0
    for p in me.polygons:
        d = p.center - c
        if d.length > rad: acc += p.normal.dot(d.normalized())
    if acc < 0: me.flip_normals()

def tris_of(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)

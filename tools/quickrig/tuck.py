"""Tuck buried shells back in. A generated character is often a body with a separate bust (head, neck and a thin
dome of shoulders) pushed down into it; where that dome is wider than the body its rim sticks out through the
clothes as a loose flap and ragged seams. Every vertex of such a shell below the neck that pokes out is moved just
under the body's surface, and takes the body's weights so it stays there when posed. A real clothing layer lies
mostly outside what it covers, so it is left alone."""
from mathutils.bvhtree import BVHTree

REACH = 0.06      # how far a buried rim may stick out
DEPTH = 0.004     # how far under the surface it is put
HEAD = ("head", "neck", "jaw", "eye")


def _shells(obj):
    """Connected pieces of a mesh as lists of vertex indices (seam-split vertices joined)."""
    seen_at, rep = {}, []
    for v in obj.data.vertices:
        rep.append(seen_at.setdefault(tuple(round(c, 5) for c in v.co), v.index))
    up = list(range(len(rep)))

    def find(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    for p in obj.data.polygons:
        first = find(rep[p.vertices[0]])
        for i in p.vertices[1:]:
            up[find(rep[i])] = first
    out = {}
    for i in range(len(rep)):
        out.setdefault(find(rep[i]), []).append(i)
    return [g for g in out.values() if len(g) > 500]


def _surface(obj, members):
    """(tree over the shell's faces in world space, per-face normal, per-face vertex ids, faces on an open edge)."""
    keep = set(members)
    co = [obj.matrix_world @ v.co for v in obj.data.vertices]
    polys = [list(p.vertices) for p in obj.data.polygons if p.vertices[0] in keep]
    at = {}
    rep = [at.setdefault(tuple(round(c, 5) for c in obj.data.vertices[i].co), i) if i in keep else i
           for i in range(len(co))]
    uses = {}
    for f in polys:
        for a, b in zip(f, f[1:] + f[:1]):
            uses.setdefault(frozenset((rep[a], rep[b])), []).append(f)
    rim = {rep[i] for e, fs in uses.items() if len(fs) == 1 for i in e}
    normals = []
    for f in polys:
        n = (co[f[1]] - co[f[0]]).cross(co[f[2]] - co[f[0]])
        normals.append(n.normalized() if n.length > 0 else n)
    tree = BVHTree.FromPolygons(co, polys)
    return tree, normals, polys, [any(rep[i] in rim for i in f) for f in polys], co


def tuck(arm, meshes, log=print):
    neck = arm.data.bones.get("neck") or arm.data.bones.get("Neck")
    if neck is None:
        return 0
    top = (arm.matrix_world @ neck.head_local).z
    head = arm.data.bones.get("head") or arm.data.bones.get("Head")
    if head is not None:      # the bust's collar can ride up the nape, above the neck's root
        top = 0.5 * (top + (arm.matrix_world @ head.head_local).z)
    shells = [(o, g) for o in meshes for g in _shells(o)]
    if len(shells) < 2:
        return 0
    surfaces = [_surface(o, g) for o, g in shells]

    def head_share(obj, group):
        names = {g.index: g.name for g in obj.vertex_groups}
        n = sum(1 for i in group if obj.data.vertices[i].groups and
                names[max(obj.data.vertices[i].groups, key=lambda g: g.weight).group].split(".")[0].lower() in HEAD)
        return n / len(group)

    heads = [head_share(o, g) for o, g in shells]
    moved = 0
    for a, (obj, group) in enumerate(shells):
        names = {g.index: g.name for g in obj.vertex_groups}
        for b, (host, host_group) in enumerate(shells):
            if a == b or heads[a] < 0.25 or heads[b] > 0.05:      # only a bust sunk into a headless body
                continue
            tree, normals, polys, on_rim, host_co = surfaces[b]
            inside, out = 0, []
            for i in group:
                v = obj.data.vertices[i]
                p = obj.matrix_world @ v.co
                if p.z >= top or not v.groups:
                    continue
                if names[max(v.groups, key=lambda g: g.weight).group].split(".")[0].lower() in HEAD:
                    continue
                hit, _n, face, dist = tree.find_nearest(p)
                if hit is None or on_rim[face]:      # by an opening there is no telling in from out
                    continue
                side = (p - hit).dot(normals[face])
                if side < -0.002:
                    inside += 1
                elif side > 0.001 and dist < REACH:
                    out.append((i, hit, face))
            if not out or inside < 2 * len(out):
                continue
            inv = obj.matrix_world.inverted()
            host_names = {g.index: g.name for g in host.vertex_groups}
            for i, hit, face in out:
                obj.data.vertices[i].co = inv @ (hit - normals[face] * DEPTH)
                near = min(polys[face], key=lambda j: (host_co[j] - hit).length_squared)
                weights = [(host_names[g.group], g.weight) for g in host.data.vertices[near].groups if g.weight > 0]
                for g in obj.vertex_groups:
                    g.remove([i])
                for name, w in weights:
                    (obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)).add([i], w, "REPLACE")
            obj.data.update()
            moved += len(out)
            log("tucked %d vertices of %s back under %s" % (len(out), obj.name, host.name))
    return moved

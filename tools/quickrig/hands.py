"""Real five-finger hands for quickrig fighters (user, 2026-12-30: scan hands come out as fused blobs).

The scan's hands are cut off at the wrist and the project's own sculpted hands (hands_donor.glb, from Jake) are fitted on:
sized from the forearm, turned to the arm, coloured to the character's face, weighted to the same bones; the finger bones
move to the new knuckles so fists and open hands curl cleanly. quickrig.py runs this on every --fight rig.

  blender --background --python tools/quickrig/hands.py -- in.glb out.glb [--skin r,g,b]   # an already rigged fighter
  blender --background --python tools/quickrig/hands.py -- --make-donor tools/jake_model/src/jake_i2m_apose.glb hands_donor.glb
"""
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils.kdtree import KDTree
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
DONOR = os.path.join(HERE, "hands_donor.glb")
FINGERS = ("thumb", "index", "middle", "ring", "pinky")
SKIN_FALLBACK = (0.66, 0.46, 0.36)


def _log(msg):
    print("[hands] " + msg)


def _import(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path, bone_heuristic="BLENDER")      # keeps the file's own bone frames
    return [o for o in bpy.data.objects if o not in before]


def _base_image(mat):
    if not mat or not mat.use_nodes:
        return None
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED" and n.inputs["Base Color"].is_linked:
            todo = [n.inputs["Base Color"].links[0].from_node]
            while todo:
                m = todo.pop()
                if m.type == "TEX_IMAGE" and m.image:
                    return m.image
                todo += [link.from_node for i in m.inputs for link in i.links]
    return None


def _vert_colours(obj, wanted):
    """sRGB texture colour under each wanted vertex -> {index: (r, g, b)}."""
    me = obj.data
    out, cache = {}, {}
    if not me.uv_layers:
        return out
    uv = me.uv_layers.active.data
    for poly in me.polygons:
        img = _base_image(obj.material_slots[poly.material_index].material) if obj.material_slots else None
        if img is None:
            continue
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            if vi not in wanted or vi in out:
                continue
            if img.name not in cache:
                w, h = img.size
                px = np.empty(w * h * img.channels, dtype=np.float32)
                img.pixels.foreach_get(px)
                cache[img.name] = px.reshape(h, w, img.channels)
            a = cache[img.name]
            h, w = a.shape[:2]
            u, v = uv[li].uv
            out[vi] = a[int((v % 1.0) * (h - 1)), int((u % 1.0) * (w - 1)), :3].copy()
    return out


def _lin(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _weight(v, idx):
    return sum(g.weight for g in v.groups if g.group in idx)


def _groups(obj, names):
    return {g.index for g in obj.vertex_groups if g.name in names}


def _see_through(mat):
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if mat and mat.node_tree else None
    return bsdf is not None and (bsdf.inputs["Alpha"].is_linked or bsdf.inputs["Alpha"].default_value < 0.99)


def _skin_patch(arm, meshes):
    """A smooth bit of cheek in the character's own head texture -> (material, uv centre, uv radius), or None."""
    head = arm.matrix_world @ arm.data.bones["head"].head_local
    best = None
    for obj in meshes:
        me = obj.data
        idx = _groups(obj, {"head"})
        rot = obj.matrix_world.to_3x3()
        if not me.uv_layers or not obj.material_slots:
            continue
        uv = me.uv_layers.active.data
        cache = {}
        for poly in me.polygons:
            vs = [me.vertices[i] for i in poly.vertices]
            z = sum((obj.matrix_world @ v.co).z for v in vs) / len(vs)
            if not (head.z + 0.01 < z < head.z + 0.11) or (rot @ poly.normal).normalized().y > -0.6:
                continue
            if any(_weight(v, idx) < 0.5 for v in vs):
                continue
            mat = obj.material_slots[poly.material_index].material
            img = _base_image(mat)
            if img is None or _see_through(mat):      # hair and lash cards: skin borrowed from them is cut away
                continue
            if img.name not in cache:
                w, h = img.size
                px = np.empty(w * h * img.channels, dtype=np.float32)
                img.pixels.foreach_get(px)
                cache[img.name] = px.reshape(h, w, img.channels)
            a = cache[img.name]
            h, w = a.shape[:2]
            r = max(3, w // 160)
            u, v = np.mean([uv[li].uv for li in poly.loop_indices], axis=0)
            x, y = int((u % 1.0) * (w - 1)), int((v % 1.0) * (h - 1))
            box = a[max(y - r, 0):y + r + 1, max(x - r, 0):x + r + 1, :3].reshape(-1, 3)
            c = np.median(box, axis=0)
            top, low = float(c.max()), float(c.min())
            if not (c[0] > c[1] >= c[2] and 0.35 < top < 0.98 and 0.2 < (top - low) / top < 0.7):
                continue
            score = float(box.std(axis=0).mean()) - 0.08 * top      # even, and on the lit side
            if best is None or score < best[0]:
                best = (score, mat, (float(u % 1.0), float(v % 1.0)), 0.8 * r / w, c)
    if best is None:
        return None
    _log("skin patch from '%s', tone %.2f %.2f %.2f" % ((best[1].name,) + tuple(best[4])))
    return best[1], best[2], best[3]


def _hand_material(patch, skin):
    """The head's own material (same colour and shine) or a plain tone, times the donor's grey shading."""
    if patch:
        mat = patch[0].copy()
        for n in [n for n in mat.node_tree.nodes if n.type == "NORMAL_MAP"]:
            mat.node_tree.nodes.remove(n)
    else:
        mat = bpy.data.materials.new("hand_skin")
        mat.use_nodes = True
    mat.name = "hand_skin"
    tree = mat.node_tree
    bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    if not patch:
        bsdf.inputs["Roughness"].default_value = 0.6
    shade = tree.nodes.new("ShaderNodeVertexColor")
    shade.layer_name = "Col"
    socket = bsdf.inputs["Base Color"]
    mix = tree.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    if socket.is_linked:
        tree.links.new(socket.links[0].from_socket, mix.inputs[6])
    else:
        lin = _lin(skin)
        mix.inputs[6].default_value = (lin[0], lin[1], lin[2], 1.0)
    tree.links.new(shade.outputs["Color"], mix.inputs[7])
    tree.links.new(mix.outputs[2], socket)
    return mat


def _frame(wrist, elbow, index, pinky):
    f = (wrist - elbow).normalized()
    lat = pinky - index
    lat = (lat - f * lat.dot(f)).normalized()
    n = f.cross(lat)
    return Matrix((f, lat, n)).transposed()


def _bone(arm, name):
    return arm.matrix_world @ arm.data.bones[name].head_local


def _cut_sleeve(obj, arm_names, hand_names, wrist, f, forearm_name):
    """Saw the arm off straight just above the wrist. Returns (bmesh, the rim's edges, its centre, its radius)."""
    idx = _groups(obj, arm_names)
    region = {v.index for v in obj.data.vertices if _weight(v, idx) > 0.5}
    if not region:
        return None
    inv = obj.matrix_world.inverted()
    co = inv @ wrist
    no = (inv.to_3x3() @ f).normalized()
    plane = co - no * 0.012
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    mine = {bm.verts[i] for i in region}
    faces = [fc for fc in bm.faces if all(v in mine for v in fc.verts)]
    geom = list({v for fc in faces for v in fc.verts}) + list({e for fc in faces for e in fc.edges}) + faces
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=plane, plane_no=no, clear_outer=True, dist=1e-5)
    dv = bm.verts.layers.deform.verify()
    hand_idx = _groups(obj, hand_names)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if sum(w for g, w in v[dv].items() if g in hand_idx) > 0.5
                               and (v.co - plane).dot(no) > 1e-4], context="VERTS")
    group = obj.vertex_groups.get(forearm_name) or obj.vertex_groups.new(name=forearm_name)
    near = _groups(obj, arm_names)
    for v in bm.verts:      # the cuff belongs to the forearm: it does not twist when the wrist turns
        if -0.04 < (v.co - plane).dot(no) <= 1e-4 and sum(w for g, w in v[dv].items() if g in near) > 0.5:
            v[dv].clear()
            v[dv][group.index] = 1.0
    rim = [e for e in bm.edges if e.is_boundary and all(abs((v.co - plane).dot(no)) < 1e-4 and (v.co - plane).length < 0.15 for v in e.verts)]
    if not rim:
        return bm, rim, obj.matrix_world @ plane, 0.0
    ring = list({v for e in rim for v in e.verts})
    lo = Vector([min(v.co[i] for v in ring) for i in range(3)])
    hi = Vector([max(v.co[i] for v in ring) for i in range(3)])
    c = (lo + hi) / 2
    c -= no * (c - plane).dot(no)
    radius = float(np.median([(v.co - c).length for v in ring]))
    return bm, rim, obj.matrix_world @ c, radius


def _close_cuff(bm, rim, centre, f, radius, sleeve_r, wrist):
    """Shape the sleeve's end round the wrist (flat one way, wide the other) and seal it, so the hand
    comes out of the middle of a fitted cuff: no open mouth to see into, however wide the scan's sleeve."""
    if not rim:
        return
    reach = 0.075
    around = [(p - centre) - f * (p - centre).dot(f) for p in wrist]
    for v in bm.verts:
        off = v.co - centre
        along = off.dot(f)
        radial = off - f * along
        out = radial.length
        if not (-reach < along <= 1e-3) or not (1e-6 < out <= 1.6 * sleeve_r):
            continue
        u = radial / out
        fits = 1.08 * max(max((p.dot(u) for p in around), default=out), 0.006)      # how far the wrist reaches this way
        if fits >= out:
            continue
        t = (along + reach) / reach
        v.co = centre + f * along + u * (out + (fits - out) * t * t * (3.0 - 2.0 * t))
    res = bmesh.ops.extrude_edge_only(bm, edges=rim)
    new = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
    faces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMEdge)]
    faces = list({fc for e in faces for fc in e.link_faces})
    for v in new:
        v.co = centre - f * 0.004
    bm.normal_update()
    for fc in faces:
        if fc.is_valid and fc.normal.dot(f) < 0.0:
            fc.normal_flip()
    bmesh.ops.remove_doubles(bm, verts=new, dist=1e-6)


def swap(arm, meshes, donor_path=DONOR, skin=None, log=_log):
    """Replace the hands of a rigged, dot-named (hand.L, index.1.L ...) fighter. Returns the new hand object."""
    patch = None if skin else _skin_patch(arm, meshes)
    new = _import(donor_path)
    d_arm = next(o for o in new if o.type == "ARMATURE")
    d_mesh = next(o for o in new if o.type == "MESH" and o.name.startswith("Jake_Hands"))
    old_cols = []      # the scan hands' own colour, for a character with no skin-coloured face
    d_co = [d_mesh.matrix_world @ v.co for v in d_mesh.data.vertices]
    d_names = {g.index: g.name for g in d_mesh.vertex_groups}
    col = d_mesh.data.color_attributes[0]
    if col.domain == "POINT":
        shade = [col.data[i].color[0] for i in range(len(d_co))]
    else:
        shade = [1.0] * len(d_co)
        for loop in d_mesh.data.loops:
            shade[loop.vertex_index] = col.data[loop.index].color[0]
    faces = [list(p.vertices) for p in d_mesh.data.polygons]

    verts, colours, weights, out_faces, moves = [], [], [], [], {}
    for side, d_side, sx in (("L", "l", 1.0), ("R", "r", -1.0)):
        ht, et = _bone(arm, "hand." + side), _bone(arm, "forearm." + side)
        hd, ed = _bone(d_arm, "hand_" + d_side), _bone(d_arm, "lowerarm_" + d_side)
        Bt = _frame(ht, et, _bone(arm, "index.1." + side), _bone(arm, "pinky.1." + side))
        mine = {i for i, p in enumerate(d_co) if p.x * sx > 0.0}
        # the donor's wrist opening: centre and radius
        uses = {}
        for face in faces:
            if face[0] in mine:
                for a, b in zip(face, face[1:] + face[:1]):
                    uses[frozenset((a, b))] = uses.get(frozenset((a, b)), 0) + 1
        ring = {i for e, n in uses.items() if n == 1 for i in e if (d_co[i] - hd).dot((hd - ed).normalized()) < 0.03}
        # middle of the opening by its extent: an average leans to wherever the vertices are crowded
        mid = (Vector([min(d_co[i][k] for i in ring) for k in range(3)]) + Vector([max(d_co[i][k] for i in ring) for k in range(3)])) / 2
        palm = (_bone(d_arm, "middle_01_" + d_side) - mid).normalized()      # straight palm = no bent wrist
        Bd = _frame(mid, mid - palm, _bone(d_arm, "index_01_" + d_side), _bone(d_arm, "pinky_01_" + d_side))
        R = Bt @ Bd.transposed()
        f_t, f_d = (ht - et).normalized(), (hd - ed).normalized()
        names = {"hand." + side} | {"%s.%d.%s" % (fn, k, side) for fn in FINGERS for k in (1, 2, 3)}

        # the old hand: how long it was, then sawn off with a straight cuff
        old_len, cuffs = 0.0, []
        for obj in meshes:
            idx = _groups(obj, names)
            gone = {v.index for v in obj.data.vertices if _weight(v, idx) > 0.5}
            if gone:
                old_len = max([old_len] + [(obj.matrix_world @ obj.data.vertices[i].co - ht).dot(f_t) for i in gone])
                old_cols += list(_vert_colours(obj, gone).values())
            cut = _cut_sleeve(obj, names | {"forearm." + side}, names, ht, f_t, "forearm." + side)
            if cut:
                cuffs.append((obj,) + cut)
                log("%s: cut %d scan hand verts" % (side, len(gone)))

        d_len = max((d_co[i] - hd).dot(f_d) for i in mine)
        forearm = (ht - et).length
        length = min(max(old_len or 0.85 * forearm, 0.70 * forearm), 1.0 * forearm)
        s = length / d_len
        ring_r = float(np.median([((d_co[i] - mid) - palm * (d_co[i] - mid).dot(palm)).length for i in ring])) * s


        main = max(cuffs, key=lambda c: len(c[2]), default=None)
        centre = main[3] if main and main[2] else ht - f_t * 0.012
        sleeve_r = main[4] if main and main[2] else ring_r
        taper = min(1.0, 0.92 * sleeve_r / max(ring_r, 1e-6))
        shift = (centre - f_t * 0.008) - (ht + R @ ((mid - hd) * s))
        log("%s: hand %.3f m, wrist r %.3f in sleeve r %.3f, moved %.3f m" % (side, length, ring_r, sleeve_r, shift.length))

        def place(p, ht=ht, hd=hd, R=R, s=s, shift=shift, taper=taper, start=centre - f_t * 0.008, f_t=f_t, length=length):
            q = ht + R @ ((p - hd) * s) + shift
            if taper < 1.0:      # a tight sleeve: narrow the wrist, easing out to the hand's own width
                along = (q - start).dot(f_t)
                k = taper + (1.0 - taper) * min(max(along / (0.3 * length), 0.0), 1.0)
                axis = start + f_t * along
                q = axis + (q - axis) * k
            return q

        for obj, bm, rim, _c, _r in cuffs:
            inv_o = obj.matrix_world.inverted()
            _close_cuff(bm, rim, inv_o @ centre, (inv_o.to_3x3() @ f_t).normalized(), 0.96 * ring_r * taper, _r, [inv_o @ place(d_co[i]) for i in ring])
            bm.to_mesh(obj.data)
            bm.free()
            obj.data.update()
        moves["hand." + side] = (centre, None)      # the wrist pivots at the cuff

        at = {}
        for i in sorted(mine):
            at[i] = len(verts)
            verts.append(place(d_co[i]))
            colours.append(min(shade[i], 1.0))
            w = {}
            for g in d_mesh.data.vertices[i].groups:
                parts = d_names[g.group].split("_")
                if parts[0] in FINGERS:
                    key = "%s.%d.%s" % (parts[0], int(parts[1]), side)
                elif parts[0] == "hand":
                    key = "hand." + side
                else:
                    key = "forearm." + side
                w[key] = w.get(key, 0.0) + g.weight
            weights.append(w)
        out_faces += [[at[i] for i in face] for face in faces if all(i in at for i in face)]

        for fn in FINGERS:
            for k in (1, 2, 3):
                b = d_arm.data.bones["%s_%02d_%s" % (fn, k, d_side)]
                head = place(d_arm.matrix_world @ b.head_local)
                if k < 3:
                    tail = place(_bone(d_arm, "%s_%02d_%s" % (fn, k + 1, d_side)))
                else:
                    tail = head + (head - moves["%s.2.%s" % (fn, side)][0]) * 0.8
                moves["%s.%d.%s" % (fn, k, side)] = (head, tail)

    for side in ("L", "R"):
        moves["hand." + side] = (moves["hand." + side][0], moves["middle.1." + side][0])

    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)

    # ---- the new mesh, with its wrist carried up inside the sleeve -----------
    inv = arm.matrix_world.inverted()
    me = bpy.data.meshes.new("Hands")
    me.from_pydata([inv @ p for p in verts], [], out_faces)
    obj = bpy.data.objects.new("Hands", me)
    bpy.context.scene.collection.objects.link(obj)
    for name in sorted({k for w in weights for k in w}):
        obj.vertex_groups.new(name=name)
    for i, w in enumerate(weights):
        total = sum(w.values()) or 1.0
        for name, value in w.items():
            obj.vertex_groups[name].add([i], value / total, "REPLACE")
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for i, c in enumerate(colours):
        attr.data[i].color = (c, c, c, 1.0)

    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    dv = bm.verts.layers.deform.verify()
    for side in ("L", "R"):
        ht, et = inv @ _bone(arm, "hand." + side), inv @ _bone(arm, "forearm." + side)
        f = (ht - et).normalized()
        reach = 0.3 * (ht - et).length
        rim = [e for e in bm.edges if e.is_boundary and all((v.co - ht).length < reach * 1.5 and (v.co - ht).dot(f) < 0.3 * reach for v in e.verts)]
        if not rim:
            continue
        res = bmesh.ops.extrude_edge_only(bm, edges=rim)
        fore = obj.vertex_groups["forearm." + side].index if "forearm." + side in obj.vertex_groups else obj.vertex_groups.new(name="forearm." + side).index
        for v in (g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)):
            off = v.co - ht
            along = off.dot(f)
            v.co = ht + f * (along - reach) + (off - f * along) * 0.85
            v[dv].clear()
            v[dv][fore] = 1.0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True

    if patch:      # every hand vertex lands inside the cheek patch
        (cu, cv), rad = patch[1], patch[2]
        layer = me.uv_layers.new(name="UVMap")
        span = max((Vector(v.co) - inv @ _bone(arm, "hand.L" if v.co.x > 0 else "hand.R")).length for v in me.vertices) or 1.0
        for loop in me.loops:
            co = me.vertices[loop.vertex_index].co
            off = co - inv @ _bone(arm, "hand.L" if co.x > 0 else "hand.R")
            layer.data[loop.index].uv = (cu + rad * (off.x + off.y * 0.5) / span, cv + rad * (off.z + off.y * 0.5) / span)
    if not skin:
        skin = tuple(np.median(np.array(old_cols), axis=0)) if old_cols else SKIN_FALLBACK
    me.materials.append(_hand_material(patch, tuple(skin)))
    obj.parent = arm
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm

    # ---- the finger bones go where the new knuckles are -----------------------
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (head, tail) in moves.items():
        b = arm.data.edit_bones[name]
        b.use_connect = False
        b.head, b.tail = inv @ head, inv @ tail
    bpy.ops.object.mode_set(mode="OBJECT")
    log("new hands: %d verts, %d tris" % (len(me.vertices), sum(len(p.vertices) - 2 for p in me.polygons)))
    return obj


def make_donor(src, out, tris=9000):
    """Cut the two hands out of the Jake model: lighter mesh, the texture's shading kept as grey vertex colour."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    new = _import(src)
    arm = next(o for o in new if o.type == "ARMATURE")
    obj = next(o for o in new if o.type == "MESH" and o.name.startswith("Jake_Hands"))
    for o in new:
        if o not in (arm, obj):
            bpy.data.objects.remove(o, do_unlink=True)
    inv = obj.matrix_world.inverted()

    def saw(bm, at):
        """Keep what lies beyond `at` metres past each wrist, leaving one open loop per hand."""
        for side, sx in (("l", 1.0), ("r", -1.0)):
            wrist, elbow = inv @ _bone(arm, "hand_" + side), inv @ _bone(arm, "lowerarm_" + side)
            f = (wrist - elbow).normalized()
            geom = [v for v in bm.verts if (obj.matrix_world @ v.co).x * sx > 0.0]
            keep = set(geom)
            geom += [e for e in bm.edges if e.verts[0] in keep] + [fc for fc in bm.faces if fc.verts[0] in keep]
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=wrist + f * at, plane_no=f, clear_inner=True)

    def two_biggest(bm):
        seen, islands = set(), []
        for v in bm.verts:
            if v in seen:
                continue
            island, todo = [v], [v]
            seen.add(v)
            while todo:
                for e in todo.pop().link_edges:
                    for o in e.verts:
                        if o not in seen:
                            seen.add(o)
                            island.append(o)
                            todo.append(o)
            islands.append(island)
        islands.sort(key=len, reverse=True)
        bmesh.ops.delete(bm, geom=[v for isl in islands[2:] for v in isl], context="VERTS")

    # the source hands are a cracked shell: what they weigh and how they are shaded is read off them,
    # then they are closed and rebuilt as one solid each
    cols = _vert_colours(obj, set(range(len(obj.data.vertices))))
    lum = {i: float(np.dot(c, (0.2126, 0.7152, 0.0722))) for i, c in cols.items()}
    mid = float(np.median(list(lum.values()))) if lum else 1.0
    names = {g.index: g.name for g in obj.vertex_groups}
    was = [(v.co.copy(), {names[g.group]: g.weight for g in v.groups}, lum.get(v.index, mid)) for v in obj.data.vertices]
    tree = KDTree(len(was))
    for i, (co, _w, _l) in enumerate(was):
        tree.insert(co, i)
    tree.balance()

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=8e-4)
    saw(bm, 0.008)
    two_biggest(bm)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bm.to_mesh(obj.data)
    bm.free()
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    while obj.data.shape_keys:
        obj.shape_key_remove(obj.data.shape_keys.key_blocks[0])
    obj.modifiers.clear()
    mod = obj.modifiers.new("solid", "REMESH")
    mod.mode, mod.voxel_size = "VOXEL", 0.0024
    bpy.ops.object.modifier_apply(modifier=mod.name)
    mod = obj.modifiers.new("dec", "DECIMATE")
    mod.ratio = min(1.0, tris / max(1, sum(len(p.vertices) - 2 for p in obj.data.polygons)))
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    two_biggest(bm)
    saw(bm, 0.014)
    bm.to_mesh(obj.data)
    bm.free()

    obj.vertex_groups.clear()
    groups, shade = {}, []
    for v in obj.data.vertices:
        _co, weights, light = was[tree.find(v.co)[1]]
        for name, w in weights.items():
            if name not in groups:
                groups[name] = obj.vertex_groups.new(name=name)
            groups[name].add([v.index], w, "REPLACE")
        shade.append(min(max(light / mid, 0.82), 1.12))
    for old in list(obj.data.color_attributes):
        obj.data.color_attributes.remove(old)
    attr = obj.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for i, k in enumerate(shade):
        attr.data[i].color = (k, k, k, 1.0)
    obj.modifiers.new("arm", "ARMATURE").object = arm
    for p in obj.data.polygons:
        p.use_smooth = True      # flat faces would export as loose triangles, every edge an open one
    mat = bpy.data.materials.new("donor")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    node.layer_name = "Col"
    mat.node_tree.links.new(node.outputs["Color"], mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for name in [u.name for u in obj.data.uv_layers]:
        obj.data.uv_layers.remove(obj.data.uv_layers[name])
    obj.name = obj.data.name = "Jake_Hands"
    _export(out)
    _log("donor %s: %d tris" % (out, sum(len(p.vertices) - 2 for p in obj.data.polygons)))


def _export(path):
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_skins=True,
                              export_animations=False, export_morph=True, export_apply=False,
                              export_influence_nb=4, export_leaf_bone=False, export_cameras=False, export_lights=False)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if argv[:1] == ["--make-donor"]:
        make_donor(os.path.abspath(argv[1]), os.path.abspath(argv[2]))
        return
    skin = None
    if "--skin" in argv:
        i = argv.index("--skin")
        skin = [float(x) for x in argv[i + 1].split(",")]
        del argv[i:i + 2]
    src, out = (os.path.abspath(a) for a in argv[:2])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    new = _import(src)
    arm = next(o for o in new if o.type == "ARMATURE")
    meshes = [o for o in new if o.type == "MESH" and o.vertex_groups]
    if any(o.name.startswith("Hands") for o in meshes):
        raise SystemExit("already has new hands: " + src)
    for o in new:
        if o.type == "MESH" and not o.vertex_groups:      # the importer's bone shape
            bpy.data.objects.remove(o, do_unlink=True)
    swap(arm, meshes, skin=skin)
    _export(out)
    _log("wrote " + out)


if __name__ == "__main__":
    main()

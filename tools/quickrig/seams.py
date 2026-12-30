"""Paint out the dark smears a scan's texture gets on sleeves and shoulders (make_fighter/quickrig --heal-seams).
Image-to-3D textures are photos projected from a few sides; where two sides meet they keep dark, ragged texels. On
the arms and shoulders only, a texel far darker than the cloth around it (measured in 3D, not on the texture sheet)
is repainted with that cloth's colour. Off by default: it would also paint out a real black stripe on a sleeve."""
import numpy as np

ARM = ("shoulder", "upperarm", "forearm")
CHEST = ("chest_up", "chest", "spine")      # not the neck: it painted the collar's red onto the hair at the nape
CELL = 0.022      # m; the cloth round a texel is read from the cells this far each side of its own


def _srgb_sat(c):
    top = c.max(axis=-1)
    return (top - c.min(axis=-1)) / np.maximum(top, 1e-6)


def _image(mat):
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if mat and mat.node_tree else None
    if bsdf is None or not bsdf.inputs["Base Color"].is_linked:
        return None
    todo = [bsdf.inputs["Base Color"].links[0].from_node]
    while todo:
        n = todo.pop()
        if n.type == "TEX_IMAGE" and n.image:
            return n.image
        todo += [l.from_node for i in n.inputs for l in i.links]
    return None


def _texels(obj, arm, wanted_mat):
    """(x, y) and world position of every texel under the arm and shoulder faces that use this material."""
    me = obj.data
    names = {g.index: g.name for g in obj.vertex_groups}
    bone = [names[max(v.groups, key=lambda g: g.weight).group].split(".")[0].lower() if v.groups else "" for v in me.vertices]
    sh = arm.data.bones.get("upperarm.L")
    level = (arm.matrix_world @ sh.head_local).z - 0.02 if sh else 1e9
    img = _image(obj.material_slots[wanted_mat].material)
    w, h = img.size
    uv = me.uv_layers.active.data
    co = [obj.matrix_world @ v.co for v in me.vertices]
    me.calc_loop_triangles()
    xs, ys, ps = [], [], []
    for t in me.loop_triangles:
        if t.material_index != wanted_mat:
            continue
        parts = [bone[i] for i in t.vertices]
        if not (any(p in ARM for p in parts) or (all(p in CHEST for p in parts) and min(co[i].z for i in t.vertices) > level)):
            continue
        a, b, c = (np.array(uv[l].uv) * (w - 1, h - 1) for l in t.loops)
        lo = np.floor(np.minimum(np.minimum(a, b), c) - 1).astype(int)
        hi = np.ceil(np.maximum(np.maximum(a, b), c) + 1).astype(int)
        if (hi - lo).max() > 200:
            continue
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9:
            continue
        u = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
        v = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
        s = 1.0 - u - v
        # a texel and a bit of margin, so no dark thread survives along the triangle's edges
        slack = -1.2 / max(np.sqrt(abs(d)), 1.0)
        m = (u >= slack) & (v >= slack) & (s >= slack)
        if not m.any():
            continue
        p = np.array([co[i] for i in t.vertices])
        xs.append(gx[m] % w)
        ys.append(gy[m] % h)
        ps.append(np.stack([u[m], v[m], s[m]], axis=1) @ p)
    if not xs:
        return None
    return np.concatenate(xs), np.concatenate(ys), np.concatenate(ps)


def heal(arm, meshes, log=print):
    done = 0
    for obj in meshes:
        if not obj.data.uv_layers:
            continue
        for slot in range(len(obj.material_slots)):
            img = _image(obj.material_slots[slot].material)
            if img is None or img.channels < 3:
                continue
            got = _texels(obj, arm, slot)
            if got is None:
                continue
            x, y, pos = got
            w, h = img.size
            px = np.empty(w * h * img.channels, dtype=np.float32)
            img.pixels.foreach_get(px)
            a = px.reshape(h, w, img.channels)
            col = a[y, x, :3].copy()
            val = col.max(axis=1)
            keys = np.floor(pos / CELL).astype(np.int64)
            cells, where = np.unique(keys, axis=0, return_inverse=True)
            where = where.ravel()
            order = np.argsort(where, kind="stable")
            ends = np.cumsum(np.bincount(where, minlength=len(cells)))
            # a sample of each cell's texels, so a wide neighbourhood stays cheap
            take = [order[s:e][::max(1, (e - s) // 24)] for s, e in zip(np.r_[0, ends[:-1]], ends)]
            index = {tuple(c): i for i, c in enumerate(cells)}
            ref = np.zeros((len(cells), 3), dtype=np.float32)
            have = np.zeros(len(cells), dtype=bool)
            for i, c in enumerate(cells):
                near = [index.get((c[0] + dx, c[1] + dy, c[2] + dz)) for dx in (-2, -1, 0, 1, 2)
                        for dy in (-2, -1, 0, 1, 2) for dz in (-2, -1, 0, 1, 2)]
                pool = np.concatenate([take[j] for j in near if j is not None])
                v = val[pool]
                lit = pool[v >= np.percentile(v, 50)]      # the cloth, not the smear
                lit = lit[val[lit] <= np.percentile(val[pool], 90)]      # and not the gold thread
                if len(lit) >= 8:
                    ref[i] = np.median(col[lit], axis=0)
                    have[i] = _srgb_sat(ref[i]) > 0.45 and ref[i].max() > 0.3      # coloured cloth only
            target = ref[where]
            top = np.maximum(target.max(axis=1), 1e-6)
            # how much to repaint: all of it below 62% of the cloth's brightness, none above 80%
            k = np.clip((0.80 - val / top) / 0.18, 0.0, 1.0) * have[where]
            hit = k > 0
            if not hit.any():
                continue
            a[y[hit], x[hit], :3] = col[hit] + (target[hit] - col[hit]) * k[hit, None]
            img.pixels.foreach_set(px)
            img.update()
            img.pack()
            done += int(hit.sum())
            log("healed %d dark texels of %d on %s's arms and shoulders (%s)" % (hit.sum(), len(x), obj.name, img.name))
    return done

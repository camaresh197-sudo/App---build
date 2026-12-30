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


SKIN = ("head", "jaw", "brow", "lid_up", "lid_low", "lip", "hair", "neck_up")


def _raster(tri_uv, w, h, slack):
    """Texel x, y and barycentric weights under one triangle."""
    a, b, c = (tri_uv[i] * (w - 1, h - 1) for i in range(3))
    lo = np.floor(np.minimum(np.minimum(a, b), c) - 1).astype(int)
    hi = np.ceil(np.maximum(np.maximum(a, b), c) + 1).astype(int)
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(d) < 1e-9 or (hi - lo).max() > 200:
        return None
    gx, gy = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
    u = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
    v = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
    bary = np.stack([u, v, 1.0 - u - v], axis=-1)
    m = np.all(bary >= -slack / max(np.sqrt(abs(d)), 1.0), axis=-1)
    return gx[m] % w, gy[m] % h, bary[m]


def _paint(a, x, y, pos, region, usable, low, high, grain=0.0):
    """Repaint the texels of a region that are far darker than the clean ones round them."""
    col = a[y, x, :3].copy()
    val = col.max(axis=1)
    keys = np.floor(pos / CELL).astype(np.int64)
    cells, where = np.unique(keys, axis=0, return_inverse=True)
    where = where.ravel()
    good = usable(col) & region
    index = {tuple(c): i for i, c in enumerate(cells)}
    pools = [[] for _ in cells]
    for t in np.nonzero(good)[0][::3]:
        pools[where[t]].append(t)
    pools = [p[::max(1, len(p) // 20)] for p in pools]
    ref = np.zeros((len(cells), 3), dtype=np.float32)
    have = np.zeros(len(cells), dtype=bool)
    for i in np.unique(where[region]):
        c = cells[i]
        for r in (2, 4):         # further out where the smear is bigger than the neighbourhood
            near = [index.get((c[0] + dx, c[1] + dy, c[2] + dz)) for dx in range(-r, r + 1)
                    for dy in range(-r, r + 1) for dz in range(-r, r + 1)]
            pool = [t for j in near if j is not None for t in pools[j]]
            if len(pool) >= 25:
                ref[i] = np.median(col[pool], axis=0)
                have[i] = True
                break
    target = ref[where]
    top = np.maximum(target.max(axis=1), 1e-6)
    k = np.clip((high - val / top) / (high - low), 0.0, 1.0) * have[where] * region
    hit = k > 0
    if grain:        # a weave, so a big patch does not read as a flat sticker
        import ears
        target = target * (1.0 + grain * (ears._noise(pos, (0.003,) * 3) + 0.6 * ears._noise(pos, (0.012,) * 3)))[:, None]
    a[y[hit], x[hit], :3] = np.clip(col[hit] + (target[hit] - col[hit]) * k[hit, None], 0.0, 1.0)
    return int(hit.sum())


def head_texels(arm, meshes):
    """(obj, image, x, y, world position, is hat) for every texel of the head, per texture. After the helper bones."""
    for obj in meshes:
        me = obj.data
        if not me.uv_layers:
            continue
        names = {g.index: g.name.split(".")[0] for g in obj.vertex_groups}
        kind = []
        for v in me.vertices:
            g = names[max(v.groups, key=lambda g: g.weight).group] if v.groups else ""
            kind.append("hat" if g == "hat" else "skin" if g in SKIN else "")
        uv = me.uv_layers.active.data
        co = np.array([obj.matrix_world @ v.co for v in me.vertices])
        me.calc_loop_triangles()
        for slot in range(len(obj.material_slots)):
            img = _image(obj.material_slots[slot].material)
            if img is None or img.channels < 3:
                continue
            w, h = img.size
            tris = []
            for t in me.loop_triangles:
                k = [kind[i] for i in t.vertices]
                if t.material_index == slot and all(k):
                    tris.append((k.count("hat") >= 2, np.array([uv[l].uv for l in t.loops]), co[list(t.vertices)]))
            if len(tris) < 100:
                continue
            # margins only into texels no triangle owns, or paint would creep onto the chart next door
            owned = np.zeros((h, w), dtype=bool)
            for _k, tuv, _p in tris:
                got = _raster(tuv, w, h, 0.0)
                if got:
                    owned[got[1], got[0]] = True
            xs, ys, ps, hats = [], [], [], []
            for k, tuv, p in tris:
                got = _raster(tuv, w, h, 0.9)
                if not got:
                    continue
                x, y, bary = got
                keep = np.all(bary >= 0.0, axis=1) | ~owned[y, x]
                xs.append(x[keep])
                ys.append(y[keep])
                ps.append(bary[keep] @ p)
                hats.append(np.full(keep.sum(), k))
            yield (obj, img) + tuple(np.concatenate(v) for v in (xs, ys, ps, hats))


def heal_hat(arm, meshes, log=print):
    """Hair smeared onto the hat brim by the projection: repainted with the hat round it."""
    eyes = [arm.data.bones.get("eye." + s) for s in ("L", "R")]
    if None in eyes:
        return 0
    el, er = (np.array(arm.matrix_world @ b.head_local) for b in eyes)
    e = float(np.linalg.norm(el - er))
    cx, _ey, ez = (el + er) / 2.0
    done = 0
    for obj, img, x, y, pos, hat in head_texels(arm, meshes):
        # only the brim and crown: the hair under the brim can carry the hat bone too, and stays
        line = ez + 0.65 * e - (pos[:, 1] - _ey) * 0.24      # where the brim sits, lower at the back
        brim = hat & ((np.abs(pos[:, 0] - cx) > 1.7 * e) | (pos[:, 2] > line + 0.15 * e))
        w, h = img.size
        px = np.empty(w * h * img.channels, dtype=np.float32)
        img.pixels.foreach_get(px)
        cream = lambda c: (c.max(axis=1) > 0.55) & (c.max(axis=1) < 0.86) & (_srgb_sat(c) < 0.4)
        n = _paint(px.reshape(h, w, img.channels), x, y, pos, brim, cream, 0.66, 0.90, grain=0.07)
        if n:
            img.pixels.foreach_set(px)
            img.update()
            img.pack()
            done += n
            log("healed %d dark texels on %s's hat (%s)" % (n, obj.name, img.name))
    return done

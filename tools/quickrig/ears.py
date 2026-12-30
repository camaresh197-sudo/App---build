"""A doubled ear: image-to-3D scans project photos onto the head, and on one side the picture of the ear can land
well away from the ear that is modelled, so he shows two. --fix-ear left|right names his side that has it (his own
left or right); the other side's paint is copied over it, mirrored. It is named by hand: telling the good side from
the paint and the shape was tried and could not be trusted."""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import seams

def _head(arm, meshes):
    """Every triangle weighted mostly to the head: points, uvs, image."""
    P, UV, IM = [], [], []
    for obj in meshes:
        me = obj.data
        if not me.uv_layers:
            continue
        names = {g.index: g.name for g in obj.vertex_groups}
        head = [bool(v.groups) and names[max(v.groups, key=lambda g: g.weight).group].lower().split(".")[0] in ("head", "jaw")
                for v in me.vertices]
        imgs = [seams._image(s.material) for s in obj.material_slots]
        uv = me.uv_layers.active.data
        me.calc_loop_triangles()
        for t in me.loop_triangles:
            if t.material_index >= len(imgs) or imgs[t.material_index] is None or not all(head[i] for i in t.vertices):
                continue
            P.append([list(obj.matrix_world @ me.vertices[i].co) for i in t.vertices])
            UV.append([list(uv[l].uv) for l in t.loops])
            IM.append(imgs[t.material_index])
    return np.array(P), np.array(UV), IM


def _pixels(img, cache):
    if img.name not in cache:
        w, h = img.size
        px = np.empty(w * h * img.channels, dtype=np.float32)
        img.pixels.foreach_get(px)
        cache[img.name] = px.reshape(h, w, img.channels)
    return cache[img.name]


def fix(arm, meshes, bad, log=print):
    eyes = [arm.data.bones.get("eye." + s) for s in ("L", "R")]
    if None in eyes:
        return 0
    el, er = (np.array(arm.matrix_world @ b.head_local) for b in eyes)
    e = float(np.linalg.norm(el - er))       # everything here is measured in eye spacings
    cx, ey, ez = (el + er) / 2.0
    P, UV, IM = _head(arm, meshes)
    if len(P) < 500 or e < 1e-4:
        return 0
    # the ears: what sticks out furthest beside the head, behind the eyes and about level with them (faces down -Y)
    flat = P.reshape(-1, 3)
    ear = []
    for sg in (1.0, -1.0):
        m = ((flat[:, 0] - cx) * sg > 0) & (flat[:, 2] > ez - 0.8 * e) & (flat[:, 2] < ez + 0.2 * e) \
            & (flat[:, 1] > ey + 0.8 * e) & (flat[:, 1] < ey + 2.3 * e) \
            & (np.abs(flat[:, 0] - cx) < 1.7 * e)      # an ear, not the hat brim over it
        if m.sum() < 40:
            return 0
        side = flat[m]
        far = side[np.abs(side[:, 0] - cx) >= np.percentile(np.abs(side[:, 0] - cx), 92)]
        ear.append(far.mean(axis=0))
    out = 0.5 * (abs(ear[0][0] - cx) + abs(ear[1][0] - cx))
    y, z = 0.5 * (ear[0][1] + ear[1][1]), 0.5 * (ear[0][2] + ear[1][2])
    cache = {}
    good = -1.0 if bad == "left" else 1.0      # his left is +X
    mid = P.mean(axis=1)
    src = np.nonzero((mid[:, 0] - cx) * good > 0)[0]
    tree = BVHTree.FromPolygons([Vector(v) for v in P[src].reshape(-1, 3)], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(src))])
    before = {}      # each texture as it was, so nothing is read after it has been painted on

    # the patch on the bad side: from just behind the eye to just behind the ear, eyebrow to jaw
    lo = np.array([ey + 0.55 * e, z - 1.25 * e])
    hi = np.array([y + 0.75 * e, z + 0.75 * e])
    feather = 0.3 * e
    done, dirty = 0, {}
    for k in np.nonzero((mid[:, 0] - cx) * good < 0)[0]:
        q = P[k]
        if np.any(q[:, 1:].max(axis=0) < lo - feather) or np.any(q[:, 1:].min(axis=0) > hi + feather) \
                or np.abs(q[:, 0] - cx).max() < 0.5 * out:
            continue
        img = IM[k]
        a = _pixels(img, cache)
        if img.name not in before:
            before[img.name] = a.copy()
        h, w = a.shape[:2]
        t0, t1, t2 = UV[k] * (w - 1, h - 1)
        box = np.floor(np.minimum(np.minimum(t0, t1), t2) - 1).astype(int), np.ceil(np.maximum(np.maximum(t0, t1), t2) + 1).astype(int)
        d = (t1[1] - t2[1]) * (t0[0] - t2[0]) + (t2[0] - t1[0]) * (t0[1] - t2[1])
        if abs(d) < 1e-9 or (box[1] - box[0]).max() > 200:
            continue
        gx, gy = np.meshgrid(np.arange(box[0][0], box[1][0] + 1), np.arange(box[0][1], box[1][1] + 1))
        u = ((t1[1] - t2[1]) * (gx - t2[0]) + (t2[0] - t1[0]) * (gy - t2[1])) / d
        v = ((t2[1] - t0[1]) * (gx - t2[0]) + (t0[0] - t2[0]) * (gy - t2[1])) / d
        bary = np.stack([u, v, 1.0 - u - v], axis=-1)
        inside = np.all(bary >= -1.2 / max(np.sqrt(abs(d)), 1.0), axis=-1)
        for ix_, iy, b in zip(gx[inside], gy[inside], bary[inside]):
            p = b @ q
            edge = np.minimum(p[1:] - lo, hi - p[1:]).min()
            mix = np.clip(edge / feather + 1.0, 0.0, 1.0) * np.clip((abs(p[0] - cx) - 0.5 * out) / (0.2 * out), 0.0, 1.0)
            if mix <= 0 or abs(p[0] - cx) > 1.8 * e:
                continue
            hit, _n, face, _d = tree.find_nearest(Vector((2 * cx - p[0], p[1], p[2])))
            if face is None:
                continue
            f = src[face]
            a0, a1, a2 = P[f]
            v0, v1, v2 = a1 - a0, a2 - a0, np.array(hit) - a0
            d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
            den = d00 * d11 - d01 * d01
            if den <= 0:
                continue
            s = (d11 * d20 - d01 * d21) / den
            t = (d00 * d21 - d01 * d20) / den
            suv = (1 - s - t) * UV[f, 0] + s * UV[f, 1] + t * UV[f, 2]
            si = IM[f]
            _pixels(si, cache)
            if si.name not in before:
                before[si.name] = cache[si.name].copy()
            sa = before[si.name]
            sx, sy = (suv % 1.0 * (sa.shape[1] - 1, sa.shape[0] - 1) + 0.5).astype(int)
            tx, ty = ix_ % w, iy % h
            a[ty, tx, :3] = before[img.name][ty, tx, :3] * (1 - mix) + sa[sy, sx, :3] * mix
            done += 1
        dirty[img.name] = img
    for name, img in dirty.items():
        img.pixels.foreach_set(cache[name].ravel())
        img.update()
        img.pack()
    if done:
        log("ears: copied the other side's paint over his %s ear (%d texels)" % (bad, done))
    return done

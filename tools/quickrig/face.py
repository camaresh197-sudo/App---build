"""Facial pass for quick-rigged (photo-scan / single organic mesh) humanoids.

Adds, on the same mesh object, in the rig's normalised space:
  * jaw weights: lower lip / chin / jawline move with the Jaw bone, the rest of
    the face stays on Head.  The mouth seam is cut and ripped so opening the jaw
    actually opens the lips instead of stretching a skin membrane.
  * a mouth cavity that matches the painted mouth: inner mouth bag (dark), an
    upper teeth strip and a tongue, weighted Head / Jaw so they follow the jaw.
  * ARKit-style expression blend shapes used by the fight rigs (rig_glb.gd
    FACES): blink / squint / wide eyes, brows, cheek squint, nose sneer and the
    mouth shapes (smile, frown, grin, jawOpen, v_AA, v_OH, v_OO, v_EE, v_MBP,
    wide, pout, angry, sass_brow).

Needs face landmarks in J (from --landmarks <json> "joints"):
  eye_l, eye_r, jaw_hinge, jaw_tip, mouth_l, mouth_r
(the standard eye / jaw landmarks alone are enough for jaw weights + eyes; the
mouth corners are required for the mouth cut, cavity and mouth shapes).

All edits are deterministic functions of rest position, so UV-split shells that
share a position move together (no cracks at seams).
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector


def has_face_landmarks(J):
    need = ("eye_l", "eye_r", "jaw_hinge", "jaw_tip", "mouth_l", "mouth_r")
    return all(k in J for k in need)


def _vec(v):
    return np.array((float(v[0]), float(v[1]), float(v[2])), dtype=np.float64)


def _ss(a, b, x):
    """smoothstep from a (0) to b (1); works with a > b too."""
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _band(d, lo, hi):
    """1 for d <= lo, 0 for d >= hi, smooth between."""
    return 1.0 - _ss(lo, hi, d)


def _gauss(x, s):
    return np.exp(-(x / s) ** 2)


def _make_material(name, rgb, rough=0.75):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bs = mat.node_tree.nodes.get("Principled BSDF")
        if bs is not None:
            bs.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
            bs.inputs["Roughness"].default_value = rough
            for k in ("Specular IOR Level", "Specular"):
                if k in bs.inputs:
                    bs.inputs[k].default_value = 0.25
                    break
        mat.diffuse_color = (rgb[0], rgb[1], rgb[2], 1.0)
    return mat


def _add_weights(dv, gi, w):
    if w > 0.0:
        dv[gi] = float(w)


def apply(arm, parts, J, log=None):
    """Run the face pass. Returns a report dict (applied False if skipped)."""
    rep = {"applied": False}
    if not has_face_landmarks(J):
        if log:
            log("face: skipped (no eye/jaw/mouth landmarks)")
        return rep

    eyeL = _vec(J["eye_l"]); eyeR = _vec(J["eye_r"])
    hinge = _vec(J["jaw_hinge"]); tip = _vec(J["jaw_tip"])
    mL = _vec(J["mouth_l"]); mR = _vec(J["mouth_r"])
    H = float(J.get("height", 1.8))
    sc = H / 1.8
    sz = float(J.get("body_height", J.get("height", 1.8))) / 1.8

    eye_x = 0.5 * (abs(eyeL[0]) + abs(eyeR[0]))
    eye_z = 0.5 * (eyeL[2] + eyeR[2])
    eye_y = 0.5 * (eyeL[1] + eyeR[1])
    z_m = 0.5 * (mL[2] + mR[2])
    xw = 0.5 * (abs(mL[0]) + abs(mR[0]))
    if eye_x <= 1e-4 or xw <= 1e-4:
        return rep
    # face scales derived from one reference: eye separation (0.0576 m at 1.8 m)
    s = max(1e-4, eye_x / 0.0576) * sc
    xw = xw if xw > 0.01 * sc else 0.045 * s

    # ---- target mesh: the part that owns the eyes -----------------------------
    target = None
    best = 0
    for p in parts:
        P = p.verts
        if len(P) == 0:
            continue
        d = (P[:, 0] - eye_x) ** 2 + (P[:, 1] - eye_y) ** 2 + (P[:, 2] - eye_z) ** 2
        near = int(np.count_nonzero(d < (0.06 * s) ** 2))
        if near > best:
            best = near
            target = p
    if target is None or best < 8:
        if log:
            log("face: skipped (no mesh around the eyes)")
        return rep
    obj = target.obj
    me = obj.data

    # ---- head material = material of the polygons nearest the eyes ------------
    eye_p = np.array([eye_x, eye_y, eye_z])
    mat_near = {}
    for pg in me.polygons:
        c = np.array(me.vertices[pg.vertices[0]].co)
        if np.linalg.norm(c - eye_p) < 0.07 * s:
            mat_near[pg.material_index] = mat_near.get(pg.material_index, 0) + 1
    if not mat_near:
        return rep
    head_mi = max(mat_near, key=mat_near.get)

    # front-surface y at the mouth centre (mesh sample)
    base = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", base)
    P0 = base.reshape(-1, 3)
    win = (np.abs(P0[:, 0]) < xw) & (np.abs(P0[:, 2] - z_m) < 0.016 * s)
    if np.count_nonzero(win) < 6:
        win = (np.abs(P0[:, 0]) < 0.05 * s) & (np.abs(P0[:, 2] - z_m) < 0.03 * s)
    y_m = float(np.percentile(P0[win, 1], 2.0)) if np.any(win) else (eye_y - 0.016 * s)
    rep["y_mouth_front"] = round(y_m, 4)

    # ---- materials ------------------------------------------------------------
    mi_inner = len(me.materials)
    me.materials.append(_make_material("mouth_inner", (0.10, 0.022, 0.022), 0.9))
    mi_tongue = len(me.materials)
    me.materials.append(_make_material("mouth_tongue", (0.40, 0.14, 0.13), 0.6))
    mi_teeth = len(me.materials)
    me.materials.append(_make_material("mouth_teeth", (0.82, 0.78, 0.68), 0.45))

    # ---- vertex groups --------------------------------------------------------
    def vg(name):
        g = obj.vertex_groups.get(name)
        return g if g is not None else obj.vertex_groups.new(name=name)

    gi_head = vg("Head").index
    gi_jaw = vg("Jaw").index

    # ======================================================================
    # 1. MOUTH CUT: bisect the front skin along z = z_m inside the mouth
    #    aperture, then rip the cut so upper and lower lip separate cleanly.
    # ======================================================================
    x_cut = xw * 0.98
    y_front_limit = y_m + 0.055 * s
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    lay = bm.verts.layers.deform.verify()

    def face_in_mouth(f):
        c = f.calc_center_median()
        if abs(c.x) > x_cut or abs(c.z - z_m) > 0.022 * s or c.y > y_front_limit:
            return False
        for v in f.verts:
            if v.co.y > y_front_limit + 0.02 * s or abs(v.co.z - z_m) > 0.032 * s:
                return False
        return True

    sel = [f for f in bm.faces if f.material_index == head_mi and face_in_mouth(f)]
    rep["cut_faces"] = len(sel)
    cut_edges = []
    if sel:
        geom = set(sel)
        for f in sel:
            geom.update(f.edges)
            geom.update(f.verts)
        res = bmesh.ops.bisect_plane(bm, geom=list(geom), dist=1e-7, plane_co=(0.0, 0.0, z_m),
                                     plane_no=(0.0, 0.0, 1.0), clear_inner=False, clear_outer=False)
        bm.verts.index_update(); bm.edges.index_update(); bm.faces.index_update()
        plane_verts = set()
        for g in res.get("geom_cut", []):
            if isinstance(g, bmesh.types.BMVert):
                plane_verts.add(g)
        # clip the cut chain to the mouth width
        chain_edges = []
        for e in bm.edges:
            a, b = e.verts
            if a in plane_verts and b in plane_verts and abs(a.co.x) <= x_cut + 1e-5 \
                    and abs(b.co.x) <= x_cut + 1e-5 and a.co.y < y_front_limit:
                chain_edges.append(e)
        if chain_edges:
            bmesh.ops.split_edges(bm, edges=chain_edges)
        cut_edges = chain_edges
        bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
        bm.verts.index_update(); bm.faces.index_update()
    rep["cut_edges"] = len(cut_edges)

    # ======================================================================
    # 2. JAW WEIGHTS on the skin (deterministic function of rest position)
    # ======================================================================
    def jaw_weight(co, seam_state):
        x, y, z = float(co.x), float(co.y), float(co.z)
        ax = abs(x)
        if z > z_m + 0.075 * s or z < tip[2] - 0.032 * s:
            return 0.0
        if ax > 0.115 * s:
            return 0.0
        if y > 0.035 * s:
            return 0.0
        yg = _ss(0.035 * s, 0.012 * s, y)           # front / underside only
        lat = _band(ax, 0.088 * s, 0.115 * s)       # fade toward the ears
        low = _ss(tip[2] - 0.028 * s, tip[2] - 0.002 * s, z)  # stay off the neck
        if seam_state == 1:      # lower lip seam vertex
            w = 1.0
        elif seam_state == -1:   # upper lip seam vertex
            w = 0.0
        elif seam_state == 2:    # mixed corner seam vertex
            w = 0.5
        elif ax <= x_cut:
            w = 1.0 if z < z_m else 0.0
        else:
            t = float(_ss(xw, 0.092 * s, ax))
            zb = z_m + 0.052 * s * t
            w = 1.0 - _ss(zb - 0.010 * s, zb + 0.006 * s, z)
        # mouth-corner anchor: the lip corners stay with the upper lip / cheek so
        # the opening tapers to the corners instead of a rectangular slot
        corner = math.exp(-0.5 * (((ax - xw) / (0.007 * s)) ** 2
                                  + ((z - z_m) / (0.018 * s)) ** 2))
        w *= 1.0 - corner
        return float(np.clip(w * yg * lat * low, 0.0, 1.0))

    n_skin = len(bm.verts)
    jaw_set = 0
    for v in bm.verts:
        co = v.co
        seam = 0
        if abs(co.z - z_m) < 2e-5 and abs(co.x) <= x_cut + 0.004 * s and co.y < y_front_limit:
            zs = [f.calc_center_median().z for f in v.link_faces]
            if zs:
                up = sum(1 for q in zs if q > z_m + 1e-5)
                dn = sum(1 for q in zs if q < z_m - 1e-5)
                if up and dn:
                    seam = 2
                elif dn:
                    seam = 1
                elif up:
                    seam = -1
        w = jaw_weight(co, seam)
        if w <= 1e-5:
            continue
        dv = v[lay]
        # only skin that currently rides Head / Neck (not clothing, hair, props)
        hn = 0.0
        tot = 0.0
        for g, val in list(dv.items()):
            tot += val
            if g == gi_head:
                hn += val
            elif g < len(obj.vertex_groups) and obj.vertex_groups[g].name == "Neck":
                hn += val
        if tot <= 0.0 or hn < 0.25:
            continue
        # move w of every influence to Jaw
        for g in list(dv.keys()):
            val = dv[g] * (1.0 - w)
            if val <= 1e-6:
                del dv[g]
            else:
                dv[g] = val
        dv[gi_jaw] = dv.get(gi_jaw, 0.0) + w * tot
        jaw_set += 1
    rep["jaw_weighted_verts"] = jaw_set

    # ======================================================================
    # 3. MOUTH CAVITY (inner bag + upper teeth + tongue), skinned Head/Jaw
    # ======================================================================
    # rim y curve from the cut seam verts
    rim_samples = [(v.co.x, v.co.y) for v in bm.verts
                   if abs(v.co.z - z_m) < 3e-4 and abs(v.co.x) <= x_cut + 0.004 * s
                   and v.co.y < y_front_limit and v.link_faces]
    if rim_samples:
        rx = np.array([r[0] for r in rim_samples]); ry = np.array([r[1] for r in rim_samples])
        order = np.argsort(rx); rx = rx[order]; ry = ry[order]
        # smooth duplicate x by averaging
        ux, inv = np.unique(np.round(rx, 5), return_inverse=True)
        uy = np.zeros(len(ux))
        cnt = np.zeros(len(ux))
        np.add.at(uy, inv, ry); np.add.at(cnt, inv, 1.0)
        uy /= np.maximum(cnt, 1.0)
        y_rim_at = lambda xx: float(np.interp(xx, ux, uy))
    else:
        y_rim_at = lambda xx: y_m + 0.001

    def _loc_to_bm():
        # group-name lookup for new verts: uses indices only
        return None

    new_skin_verts = []      # (vert, head_w, jaw_w, mat_index)

    def add_grid(cols, rows, fn, mat_index, wjaw_fn, smooth=True):
        """cols x rows verts via fn(i, j) -> (x,y,z); returns verts 2D."""
        vs = [[None] * rows for _ in range(cols)]
        for i in range(cols):
            for j in range(rows):
                p = fn(i, j)
                v = bm.verts.new(p)
                dv = v[lay]
                wj = float(np.clip(wjaw_fn(i, j, p), 0.0, 1.0))
                dv[gi_jaw] = wj
                dv[gi_head] = 1.0 - wj
                vs[i][j] = v
        faces = []
        for i in range(cols - 1):
            for j in range(rows - 1):
                f = bm.faces.new((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]))
                f.material_index = mat_index
                f.smooth = smooth
                faces.append(f)
        return vs, faces

    nu, nv = 25, 11
    D_cav = 0.060 * s     # depth into the head
    H_cav = 0.050 * s     # total roof-to-floor spread (before open)

    def cav_fn(i, j):
        u = -1.0 + 2.0 * i / (nu - 1)
        v = j / (nv - 1)
        phi = math.pi * v
        tau = max(0.0, 1.0 - u * u) ** 0.55
        x0 = u * x_cut
        yr = y_rim_at(x0)
        x = x0 * (1.0 - 0.16 * math.sin(phi))
        y = yr + 0.0006 * s + D_cav * math.sin(phi) * tau
        z = z_m + (0.5 * H_cav) * math.sin(2.0 * phi) * tau
        return (x, y, z)

    def cav_w(i, j, p):
        v = j / (nv - 1)
        return 0.5 * (1.0 - math.cos(math.pi * v))

    vs_cav, f_cav = add_grid(nu, nv, cav_fn, mi_inner, cav_w)
    # normals must face the viewer (front = -Y)
    if f_cav:
        f0 = f_cav[len(f_cav) // 2]
        n0 = f0.normal
        if n0.y > 0.0:
            for f in f_cav:
                f.normal_flip()

    # upper teeth: curved strip hanging just inside the upper lip (Head)
    tu, tv = 15, 4
    t_half = 0.80 * xw
    z_top = z_m + 0.004 * s
    z_bot = z_m - 0.012 * s

    def teeth_fn(i, j):
        u = -1.0 + 2.0 * i / (tu - 1)
        v = j / (tv - 1)
        x = u * t_half
        arch = (x / max(t_half, 1e-6)) ** 2
        y = y_rim_at(x) + 0.0075 * s + 0.011 * s * arch + 0.004 * s * v
        z = z_top + (z_bot - z_top) * v - 0.002 * s * arch
        return (x, y, z)

    vs_teeth, f_teeth = add_grid(tu, tv, teeth_fn, mi_teeth, lambda i, j, p: 0.0)
    if f_teeth:
        f0 = f_teeth[len(f_teeth) // 2]
        if f0.normal.y > 0.0:
            for f in f_teeth:
                f.normal_flip()

    # tongue: flattened dome on the lower jaw inside the floor
    gu, gv = 13, 9
    tx_r = 0.34 * xw
    ty_c = y_rim_at(0.0) + 0.042 * s
    ty_r = 0.026 * s
    tz_c = z_m - 0.019 * s
    tz_h = 0.0055 * s

    def tongue_fn(i, j):
        u = -1.0 + 2.0 * i / (gu - 1)
        v = -1.0 + 2.0 * j / (gv - 1)
        # map square to disc
        r = max(abs(u), abs(v))
        if r > 1e-6:
            ang = math.atan2(v, u)
            uu = u / r * r; vv = v / r * r
        else:
            uu = vv = 0.0
        # pinch corners into ellipse
        mx = abs(u); my = abs(v); d = math.sqrt(u * u + v * v)
        if d > 1.0:
            uu = u / d; vv = v / d
        x = uu * tx_r
        y = ty_c + vv * ty_r
        h = 1.0 - uu * uu - vv * vv
        z = tz_c + tz_h * math.sqrt(max(0.0, h))
        return (x, y, z)

    vs_tongue, f_tongue = add_grid(gu, gv, tongue_fn, mi_tongue, lambda i, j, p: 0.80)
    if f_tongue:
        f0 = f_tongue[len(f_tongue) // 2]
        if f0.normal.z < 0.0:
            for f in f_tongue:
                f.normal_flip()

    rep["cavity_verts"] = nu * nv + tu * tv + gu * gv
    rep["cavity_faces"] = len(f_cav) + len(f_teeth) + len(f_tongue)

    # write back geometry + weights (keep UV layer; new faces get a default UV)
    bm.to_mesh(me)
    bm.free()
    me.update()
    for uv in me.uv_layers:
        uv.name = uv.name  # keep
    # default UVs for the appended faces so the glTF exporter is happy
    try:
        uv0 = me.uv_layers.active.data
        nnew = me.uv_layers.active.data
        changed = False
        for pg in me.polygons:
            if pg.material_index >= mi_inner:
                for li in pg.loop_indices:
                    nnew[li].uv = (0.5, 0.5)
                    changed = True
        if changed:
            me.update()
    except Exception:
        pass

    # ======================================================================
    # 4. EXPRESSION BLEND SHAPES (rest-position displacement fields)
    # ======================================================================
    nV = len(me.vertices)
    co = np.empty(nV * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    P = co.reshape(-1, 3)
    x = P[:, 0].copy(); y = P[:, 1].copy(); z = P[:, 2].copy()

    # which vertices are head skin (head material polygons)
    is_skin = np.zeros(nV, dtype=bool)
    for pg in me.polygons:
        if pg.material_index == head_mi:
            for vi in pg.vertices:
                is_skin[vi] = True

    yg_face = np.clip(((-0.052 * s) - y) / (0.032 * s), 0.0, 1.0)
    yg_face = yg_face * yg_face * (3.0 - 2.0 * yg_face)
    head_zone = is_skin & (z > z_m - 0.085 * s) & (z < eye_z + 0.075 * s) & (np.abs(x) < 0.13 * s)

    def zero():
        return np.zeros((nV, 3), dtype=np.float64)

    # ---- feature sizes: painted eyes measured on El Charro (opening x 0.027..0.043,
    #      z 0.8505..0.8615 at eye_x 0.035): 0.41 / 0.31 eye_x half extents in source
    #      units -> 0.23 / 0.17 eye_x in the fight frame; keep a small margin
    a_eye = 0.28 * eye_x         # painted eye patch half-width
    b_eye = 0.18 * eye_x         # painted eye patch half-height

    def eye_disp(sgn, k):
        """Squash/stretch the painted eye patch uniformly about its lower lid line.
        A uniform region avoids the jagged partial collapses per-vertex gaussian
        gates produce on a sparse scan mesh (painted eyes have no lid geometry)."""
        dx = np.abs(x - sgn * eye_x)
        dz = z - eye_z
        top = b_eye; bot = -b_eye; H = top - bot
        val = np.zeros(nV, dtype=np.float64)
        inside = (dz >= bot) & (dz <= top)
        val[inside] = (k - 1.0) * (dz[inside] - bot)
        above = dz > top
        val[above] = (k - 1.0) * H * (1.0 - _ss(0.0, 0.016 * s, dz[above] - top))
        gx = 1.0 - _ss(a_eye, a_eye + 0.018 * s, dx)
        out = np.zeros((nV, 3), dtype=np.float64)
        out[:, 2] += val * gx * yg_face * head_zone
        return out

    def brow_fields():
        bz = eye_z + 0.026 * s
        gz = _gauss(z - bz, 0.0095 * s) * yg_face * head_zone
        return bz, gz

    bz, brow_zf = brow_fields()

    def side_gate(sgn):
        return _ss(-0.002 * s * sgn, 0.004 * s * sgn, x * sgn)

    def brow_full(sgn):
        gx = _gauss(x - sgn * eye_x, 0.022 * s) * side_gate(sgn)
        return gx * brow_zf

    def brow_outer(sgn):
        gx = _gauss(np.abs(x) - (eye_x + 0.015 * s), 0.014 * s) * side_gate(sgn)
        return gx * brow_zf

    def brow_inner(sgn):
        gx = _gauss(np.abs(x) - (eye_x - 0.019 * s), 0.012 * s) * side_gate(sgn)
        return gx * brow_zf

    # ---- mouth helpers --------------------------------------------------------
    dzm = z - z_m
    gx_c = {sgn: _gauss(x - sgn * xw, 0.019 * s) for sgn in (1, -1)}
    gz_c = _gauss(dzm, 0.016 * s)
    g_mouth = _gauss(x, 0.050 * s) * _gauss(dzm, 0.026 * s) * yg_face * head_zone
    g_lip = _gauss(x, 0.042 * s) * _gauss(dzm, 0.020 * s) * yg_face * head_zone
    g_low = np.where(dzm <= 0.0, _gauss(np.minimum(dzm, 0.0), 0.018 * s), 0.0) \
        * _gauss(x, 0.038 * s) * yg_face * head_zone
    g_up = _gauss(dzm - 0.005 * s, 0.009 * s) * _gauss(x, 0.038 * s) * yg_face * head_zone

    def corner(sgn):
        return gx_c[sgn] * gz_c * yg_face * head_zone

    def smile_side(sgn, amp=1.0):
        g = corner(sgn)
        d = zero()
        d[:, 2] += 0.0125 * s * amp * g
        d[:, 0] += sgn * 0.0080 * s * amp * g
        # cheek lifts a little with the corner
        gc = _gauss(x - sgn * (xw + 0.014 * s), 0.020 * s) * _gauss(dzm + 0.010 * s, 0.018 * s) * yg_face * head_zone
        d[:, 2] += 0.0040 * s * amp * gc
        return d

    def frown_side(sgn, amp=1.0):
        g = corner(sgn)
        d = zero()
        d[:, 2] -= 0.0105 * s * amp * g
        d[:, 0] -= sgn * 0.0036 * s * amp * g
        return d

    def brow_down(sgn, amp=1.0):
        g = brow_full(sgn)
        d = zero()
        d[:, 2] -= 0.0090 * s * amp * g
        d[:, 0] -= sgn * 0.0028 * s * amp * g
        return d

    def brow_up(sgn, amp=1.0):
        g = brow_full(sgn)
        d = zero()
        d[:, 2] += 0.0085 * s * amp * g
        return d

    def brow_outer_up(sgn, amp=1.0):
        g = brow_outer(sgn)
        d = zero(); d[:, 2] += 0.0080 * s * amp * g
        return d

    def brow_inner_up(sgn, amp=1.0):
        g = brow_inner(sgn)
        d = zero(); d[:, 2] += 0.0075 * s * amp * g
        return d

    def add(*arrs):
        out = zero()
        for a in arrs:
            out += a
        return out

    F = {}
    # blinks / eyes (pain = eyeSquint 1.0 + blink 1.0 -> tight shut, no fold-over)
    F["blink_L"] = eye_disp(+1, 0.10)
    F["blink_R"] = eye_disp(-1, 0.10)
    F["eyeSquintLeft"] = eye_disp(+1, 0.62)
    F["eyeSquintRight"] = eye_disp(-1, 0.62)
    F["eyeWideLeft"] = eye_disp(+1, 1.30)
    F["eyeWideRight"] = eye_disp(-1, 1.30)
    # brows
    F["browDownLeft"] = brow_down(+1)
    F["browDownRight"] = brow_down(-1)
    F["browUpLeft"] = brow_up(+1)
    F["browUpRight"] = brow_up(-1)
    F["browOuterUpLeft"] = brow_outer_up(+1)
    F["browOuterUpRight"] = brow_outer_up(-1)
    F["browInnerUp"] = add(brow_inner_up(+1), brow_inner_up(-1))
    # angry = both brows down + inward
    d = add(brow_down(+1, 0.85), brow_down(-1, 0.85))
    d[:, 0] += (-0.0020 * s) * (brow_full(+1) - brow_full(-1)) * 0.8
    F["angry"] = d
    # sass_brow: one brow up, other slightly down
    F["sass_brow"] = add(brow_up(+1, 0.95), brow_down(-1, 0.35))
    # cheeks
    for sgn, nm in ((+1, "cheekSquintLeft"), (-1, "cheekSquintRight")):
        gc = _gauss(x - sgn * eye_x, 0.019 * s) * _gauss(z - (eye_z - 0.026 * s), 0.014 * s) * yg_face * head_zone
        dd = zero()
        dd[:, 2] += 0.0065 * s * gc
        dd[:, 0] += sgn * 0.0024 * s * gc
        F[nm] = dd
    # nose sneer
    for sgn, nm in ((+1, "noseSneerLeft"), (-1, "noseSneerRight")):
        gn = _gauss(x - sgn * 0.012 * s, 0.012 * s) * _gauss(z - (z_m + 0.040 * s), 0.013 * s) * yg_face * head_zone
        dd = zero()
        dd[:, 2] += 0.0048 * s * gn
        dd[:, 0] += sgn * 0.0016 * s * gn
        F[nm] = dd
    # mouth
    F["smile"] = add(smile_side(+1, 0.75), smile_side(-1, 0.75))
    F["mouthSmileLeft"] = smile_side(+1, 1.0)
    F["mouthSmileRight"] = smile_side(-1, 1.0)
    F["mouthFrownLeft"] = frown_side(+1, 1.0)
    F["mouthFrownRight"] = frown_side(-1, 1.0)
    d = F["smile"].copy()
    d[:, 2] += 0.0030 * s * g_up - 0.0034 * s * g_low
    F["grin"] = d
    d = zero()
    d[:, 2] -= 0.0095 * s * g_low
    d[:, 2] += 0.0024 * s * g_up
    d[:, 0] += (corner(+1) - corner(-1)) * 0.0026 * s
    F["jawOpen"] = d
    d = zero()
    d[:, 2] -= 0.0085 * s * g_low
    d[:, 2] += 0.0016 * s * g_up
    d[:, 0] += (corner(+1) - corner(-1)) * 0.0018 * s
    F["v_AA"] = d
    d = zero()
    d[:, 0] -= x * 0.36 * g_mouth
    d[:, 1] -= 0.0052 * s * g_mouth
    d[:, 2] -= 0.0070 * s * g_low + 0.0026 * s * g_up
    F["v_OH"] = d
    d = zero()
    d[:, 0] -= x * 0.38 * g_mouth
    d[:, 1] -= 0.0058 * s * g_mouth
    d[:, 2] -= 0.0018 * s * g_low + 0.0010 * s * g_up
    F["v_OO"] = d
    d = zero()
    d[:, 0] += (corner(+1) - corner(-1)) * 0.0068 * s
    d[:, 1] += 0.0016 * s * g_lip
    d[:, 2] += 0.0016 * s * g_up + 0.0016 * s * g_low
    F["v_EE"] = d
    d = zero()
    d[:, 1] += 0.0022 * s * g_lip
    d[:, 2] += 0.0010 * s * g_low
    F["v_MBP"] = d
    d = zero()
    d[:, 0] += (corner(+1) - corner(-1)) * 0.0105 * s
    d[:, 2] += dzm * (-0.12) * g_lip
    F["wide"] = d
    d = zero()
    d[:, 1] -= 0.0080 * s * g_mouth
    d[:, 0] -= (corner(+1) - corner(-1)) * 0.0060 * s
    d[:, 2] -= 0.0028 * s * g_low
    F["pout"] = d

    # only the names rig_glb.gd FACES / dress() / blink use (keeps the GLB small)
    KEEP = ("mouthSmileLeft", "mouthSmileRight", "smile", "cheekSquintLeft", "cheekSquintRight",
            "grin", "browDownLeft", "browDownRight", "noseSneerLeft", "noseSneerRight", "angry",
            "sass_brow", "jawOpen", "v_AA", "wide", "eyeSquintLeft", "eyeSquintRight", "pout",
            "v_OH", "eyeWideLeft", "eyeWideRight", "browOuterUpLeft", "browOuterUpRight",
            "mouthFrownLeft", "mouthFrownRight", "browInnerUp", "blink_L", "blink_R")
    # write shape keys
    me.vertices.foreach_get("co", co)
    shape_names = []
    if me.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
    basis = me.shape_keys.key_blocks[0]
    for nm in sorted(F):
        if nm not in KEEP:
            continue
        d = F[nm]
        if float(np.abs(d).max()) < 1e-7:
            continue
        co2 = co.copy() + d.reshape(-1)
        kb = obj.shape_key_add(name=nm, from_mix=False)
        kb.data.foreach_set("co", co2)
        kb.value = 0.0
        shape_names.append(nm)
    me.update()
    rep.update({"applied": True, "head_material": head_mi, "shapes": shape_names,
                "shape_count": len(shape_names), "verts": len(me.vertices),
                "materials": [m.name for m in me.materials]})
    if log:
        log("face: jaw verts=%d cut faces=%d cut edges=%d cavity verts=%d faces=%d shapes=%d (%s)" % (
            jaw_set, rep.get("cut_faces", 0), rep.get("cut_edges", 0), rep["cavity_verts"],
            rep["cavity_faces"], len(shape_names), ", ".join(shape_names[:6]) + (" ..." if len(shape_names) > 6 else "")))
    return rep

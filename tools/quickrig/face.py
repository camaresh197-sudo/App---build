"""Facial pass for quick-rigged (photo-scan / single organic mesh) humanoids.

Adds, on the same mesh object, in the rig's normalised space:
  * a lips-only seam cut along the mouth line, so opening the mouth separates
    upper and lower lip instead of stretching a skin membrane;
  * a dark mouth bag (inner mouth, upper + lower teeth strips, tongue) behind
    the lips that follows the lips with the expression shapes;
  * ARKit-style expression blend shapes used by the fight rigs (rig_glb.gd
    FACES): blink / squint / wide eyes, brows, cheek squint, nose sneer and the
    mouth shapes (smile, frown, grin, jawOpen, v_AA, v_OH, v_OO, v_EE, v_MBP,
    wide, pout, angry, sass_brow).

The head skin is NOT weighted to the Jaw bone.  All face motion (including the
jaw drop) is carried by smooth displacement fields evaluated per vertex:
  - the drop field is 1 at the lower lip edge, tapers to 0 at the mouth corners
    and below the chin (over a tall under-chin band, so nothing folds), and is
    widened below the lip line so the chin/jaw drops as a block;
  - split seam vertices on the upper and lower side of the cut evaluate the
    field by seam side (upper lip stays, lower lip moves), so the mouth opens
    along the lip line into a rounded D-shaped aperture;
  - all other fields (smile / frown corners, brows, blink) are wide, shallow
    gaussians, so the photo texture slides smoothly instead of creasing.

Needs face landmarks in J (from --landmarks <json> "joints"):
  eye_l, eye_r, jaw_hinge, jaw_tip, mouth_l, mouth_r
(the eye / jaw landmarks alone give the auto estimate; mouth corners come from
detect.py defaults or the landmark file).

All edits are deterministic functions of rest position, so UV-split shells that
share a position move together (no cracks at seams).
"""
import math

import bmesh
import bpy
import numpy as np


def has_face_landmarks(J):
    need = ("eye_l", "eye_r", "jaw_hinge", "jaw_tip", "mouth_l", "mouth_r")
    return all(k in J for k in need)


def _vec(v):
    return np.array((float(v[0]), float(v[1]), float(v[2])), dtype=np.float64)


def _ss(a, b, x):
    """smoothstep from a (0) to b (1); works with a > b too."""
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _gauss(x, s):
    return np.exp(-(x / s) ** 2)


def _make_material(name, rgb, rough=0.75, spec=0.25):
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
                    bs.inputs[k].default_value = spec
                    break
        mat.diffuse_color = (rgb[0], rgb[1], rgb[2], 1.0)
    return mat


def apply(arm, parts, J, log=None):
    """Run the face pass. Returns a report dict (applied False if skipped)."""
    rep = {"applied": False}
    if not has_face_landmarks(J):
        if log:
            log("face: skipped (no eye/jaw/mouth landmarks)")
        return rep

    eyeL = _vec(J["eye_l"]); eyeR = _vec(J["eye_r"])
    tip = _vec(J["jaw_tip"])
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
    tip_z = float(tip[2])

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

    # front-skin depth at (x, z) on the original mesh: lets the mouth pocket and
    # teeth sit a fixed offset BEHIND the skin so they never poke through at rest
    _pf = P0[(np.abs(P0[:, 0]) < 0.09 * s) & (np.abs(P0[:, 2] - z_m) < 0.10 * s)
             & (P0[:, 1] < y_m + 0.035 * s)]
    _pf_dy = np.abs(_pf[:, 2] - z_m)

    def skin_front_y(xx, zz):
        if len(_pf) == 0:
            return y_m
        # local window keeps the search cheap on dense scan meshes
        w = np.abs(_pf[:, 0] - xx) < 0.030 * s
        if np.count_nonzero(w) < 12:
            w = _pf_dy < 0.030 * s
        q = _pf[w]
        d2 = (q[:, 0] - xx) ** 2 + (q[:, 2] - zz) ** 2
        for r in (0.004 * s, 0.009 * s, 0.020 * s):
            near = q[d2 < r * r, 1]
            if len(near) >= 3:
                return float(np.percentile(near, 4.0))
        return float(np.percentile(q[:, 1], 4.0)) if len(q) else y_m

    # ---- materials ------------------------------------------------------------
    mi_inner = len(me.materials)
    me.materials.append(_make_material("mouth_inner", (0.026, 0.006, 0.007), 1.0, 0.0))
    mi_tongue = len(me.materials)
    me.materials.append(_make_material("mouth_tongue", (0.27, 0.085, 0.085), 0.75, 0.10))
    mi_teeth = len(me.materials)
    me.materials.append(_make_material("mouth_teeth", (0.68, 0.62, 0.52), 0.55, 0.20))

    # ---- vertex groups --------------------------------------------------------
    def vg(name):
        g = obj.vertex_groups.get(name)
        return g if g is not None else obj.vertex_groups.new(name=name)

    gi_head = vg("Head").index
    vg("Jaw")                      # keep the bone group present (rig_glb expects the joint)

    # ======================================================================
    # 1. LIPS-ONLY SEAM: bisect the front skin along z = z_m inside the mouth
    #    aperture, then split the cut so the upper and lower lip can separate.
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
        if abs(c.x) > x_cut or abs(c.z - z_m) > 0.020 * s or c.y > y_front_limit:
            return False
        for v in f.verts:
            if v.co.y > y_front_limit + 0.02 * s or abs(v.co.z - z_m) > 0.030 * s:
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

    # seam side of every split vertex: 1 lower lip, 2 upper lip, 3 mixed (corner)
    seam = {}
    for v in bm.verts:
        if abs(v.co.z - z_m) > 2e-5 or abs(v.co.x) > x_cut + 1e-4 or v.co.y >= y_front_limit:
            continue
        zs = [f.calc_center_median().z for f in v.link_faces]
        if not zs:
            continue
        up = any(q > z_m + 1e-5 for q in zs)
        dn = any(q < z_m - 1e-5 for q in zs)
        if up and dn:
            seam[v] = 3
        elif dn:
            seam[v] = 1
        elif up:
            seam[v] = 2

    # ======================================================================
    # 2. MOUTH POCKET + TEETH + TONGUE (all skinned to Head; the shapes move them)
    #    The pocket is a half-ellipsoid bowl behind the lips (hidden at rest);
    #    its lower half drops with the lower lip and opens like a real mouth.
    #    Every added vertex is tagged with its drop weight (0 upper lip, 1 lower).
    # ======================================================================
    interior = []            # (BMVert, drop weight 0..1)

    def add_grid(cols, rows, fn, mat_index, wdrop_fn, smooth=True):
        vs = [[None] * rows for _ in range(cols)]
        for i in range(cols):
            for j in range(rows):
                p = fn(i, j)
                v = bm.verts.new(p)
                dv = v[lay]
                wd = float(np.clip(wdrop_fn(i, j, p), 0.0, 1.0))
                dv[gi_head] = 1.0
                interior.append((v, wd))
                vs[i][j] = v
        faces = []
        for i in range(cols - 1):
            for j in range(rows - 1):
                f = bm.faces.new((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]))
                f.material_index = mat_index
                f.smooth = smooth
                faces.append(f)
        return vs, faces

    def face_front(faces):
        if faces:
            f0 = faces[len(faces) // 2]
            if f0.normal.y > 0.0:
                for f in faces:
                    f.normal_flip()

    nu, nw = 25, 17
    xw_b = 0.90 * x_cut
    hz_b = 0.024 * s
    D_cav = 0.042 * s

    def cav_fn(i, j):
        # square-to-disk grid: rim on the unit circle, no degenerate rows
        u = -1.0 + 2.0 * i / (nu - 1)
        w = -1.0 + 2.0 * j / (nw - 1)
        xx = u * math.sqrt(max(0.0, 1.0 - 0.5 * w * w)) * xw_b
        zz = z_m + w * math.sqrt(max(0.0, 1.0 - 0.5 * u * u)) * hz_b
        yy = skin_front_y(xx, zz) + 0.006 * s + D_cav * math.sqrt(max(0.0, (1.0 - u * u) * (1.0 - w * w)))
        return (xx, yy, zz)

    def cav_w(i, j, p):
        w = -1.0 + 2.0 * j / (nw - 1)
        return 0.5 * (1.0 - w)

    vs_cav, f_cav = add_grid(nu, nw, cav_fn, mi_inner, cav_w)
    face_front(f_cav)

    # upper teeth: strip tucked under the upper lip (rides the Head)
    tu, tv = 17, 3
    t_half = 0.62 * xw
    uz_top = z_m + 0.009 * s
    uz_bot = z_m - 0.0055 * s

    def teeth_fn(i, j):
        u = -1.0 + 2.0 * i / (tu - 1)
        v = j / (tv - 1)
        xx = u * t_half
        zz = uz_top + (uz_bot - uz_top) * v
        yy = skin_front_y(xx, min(zz, z_m)) + (0.0042 + 0.0012 * v) * s
        return (xx, yy, zz)

    vs_teeth, f_teeth = add_grid(tu, tv, teeth_fn, mi_teeth, lambda i, j, p: 0.0)
    face_front(f_teeth)

    # lower teeth: strip on the inner side of the lower lip (drops with it)
    lu, lv = 15, 3
    l_half = 0.54 * xw
    lz_top = z_m + 0.0065 * s
    lz_bot = z_m - 0.0080 * s

    def lower_teeth_fn(i, j):
        u = -1.0 + 2.0 * i / (lu - 1)
        v = j / (lv - 1)
        xx = u * l_half
        zz = lz_top + (lz_bot - lz_top) * v
        yy = skin_front_y(xx, max(zz, z_m)) + (0.0042 + 0.0012 * v) * s
        return (xx, yy, zz)

    vs_lteeth, f_lteeth = add_grid(lu, lv, lower_teeth_fn, mi_teeth, lambda i, j, p: 1.0)
    face_front(f_lteeth)

    # tongue: low wide pad on the floor of the mouth, just behind the lower lip
    gu, gv = 15, 9
    tx_r = 0.30 * xw
    ty_c = y_m + 0.011 * s
    ty_r = 0.014 * s
    tz_c = z_m - 0.0035 * s
    tz_h = 0.0035 * s

    def tongue_fn(i, j):
        u = -1.0 + 2.0 * i / (gu - 1)
        v = -1.0 + 2.0 * j / (gv - 1)
        uu = u * math.sqrt(max(0.0, 1.0 - 0.5 * v * v))
        vv = v * math.sqrt(max(0.0, 1.0 - 0.5 * u * u))
        h = max(0.0, 1.0 - uu * uu - vv * vv)
        return (uu * tx_r, ty_c + vv * ty_r, tz_c + tz_h * (h ** 0.6))

    vs_tongue, f_tongue = add_grid(gu, gv, tongue_fn, mi_tongue, lambda i, j, p: 1.0)
    if f_tongue:
        f0 = f_tongue[len(f_tongue) // 2]
        if f0.normal.z < 0.0:
            for f in f_tongue:
                f.normal_flip()

    rep["cavity_verts"] = nu * nw + tu * tv + lu * lv + gu * gv
    rep["cavity_faces"] = len(f_cav) + len(f_teeth) + len(f_lteeth) + len(f_tongue)

    # write back geometry + weights (keep UV layer; new faces get a default UV)
    bm.verts.index_update()
    n_bm = len(bm.verts)
    seam_code = np.zeros(n_bm, dtype=np.int8)
    for v, code in seam.items():
        if v.is_valid:
            seam_code[v.index] = code
    is_int = np.zeros(n_bm, dtype=bool)
    int_wj = np.zeros(n_bm, dtype=np.float64)
    for v, wj in interior:
        is_int[v.index] = True
        int_wj[v.index] = wj
    bm.to_mesh(me)
    bm.free()
    me.update()
    try:
        uvdata = me.uv_layers.active.data
        for pg in me.polygons:
            if pg.material_index >= mi_inner:
                for li in pg.loop_indices:
                    uvdata[li].uv = (0.5, 0.5)
    except Exception:
        pass

    # ======================================================================
    # 3. EXPRESSION BLEND SHAPES (rest-position displacement fields)
    # ======================================================================
    nV = len(me.vertices)
    co = np.empty(nV * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    P = co.reshape(-1, 3)
    x = P[:, 0].copy(); y = P[:, 1].copy(); z = P[:, 2].copy()
    ax = np.abs(x)
    dzm = z - z_m

    # skin vertices = head material polygons
    is_skin = np.zeros(nV, dtype=bool)
    for pg in me.polygons:
        if pg.material_index == head_mi:
            is_skin[list(pg.vertices)] = True
    m_skin = is_skin & (~is_int)
    m_int = is_int

    # front-of-face gate (same reference as the first pass: active in front of the cheeks)
    yg_face = np.clip(((-0.052 * s) - y) / (0.032 * s), 0.0, 1.0)
    yg_face = yg_face * yg_face * (3.0 - 2.0 * yg_face)

    # zones
    zone_s = m_skin & (z > z_m - 0.085 * s) & (z < eye_z + 0.075 * s) & (ax < 0.13 * s)
    front_s = yg_face * zone_s
    front_a = np.where(m_int, 1.0, yg_face) * (m_skin | m_int)

    # ---- jaw drop field ----------------------------------------------------
    # grow: 0 at the lip line, 1 further below -> the drop region widens below
    # the mouth (the whole chin/jaw drops, not just a strip under the lips).
    grow = _ss(0.0, -0.055 * s, dzm)
    Lw = xw * (1.0 + 1.9 * grow)
    lat = 1.0 - _ss(0.45 * Lw, Lw, ax)
    lat0 = 1.0 - _ss(0.45 * xw, xw, ax)                 # lateral taper at the lip line
    # under-chin fade: a tall band below the chin so the throat stretches smoothly
    vlow = _ss(tip_z - 0.085 * s, tip_z - 0.004 * s, z)
    # hard side: every skin vertex belongs to the upper or lower lip; only the
    # split seam duplicates are exactly on z_m and get their side from seam_code.
    # (a smooth falloff here would tear the sub-millimetre sliver faces along the cut)
    side = (z < z_m).astype(np.float64)
    side = np.where(seam_code == 1, 1.0, side)
    side = np.where(seam_code == 2, 0.0, side)
    side = np.where(seam_code == 3, 0.5, side)
    dropv_skin = side * lat * vlow * yg_face
    dropv_int = int_wj                       # pocket/teeth/tongue drop rigidly with the lip
    dropv = np.where(m_int, dropv_int, np.where(m_skin, dropv_skin, 0.0))

    # upper-lip lift field (small, keeps the top edge of the opening round)
    upgate = _ss(z_m + 0.022 * s, z_m + 0.002 * s, z)
    upv_skin = (1.0 - side) * upgate * lat0 * yg_face
    upgate_i = _ss(z_m + 0.026 * s, z_m + 0.004 * s, z)
    upv_int = (1.0 - np.clip(int_wj, 0.0, 1.0)) * upgate_i
    upv = np.where(m_int, upv_int, np.where(m_skin, upv_skin, 0.0))

    def zero():
        return np.zeros((nV, 3), dtype=np.float64)

    def dropper(a_drop, a_up=0.0):
        d = zero()
        d[:, 2] = -a_drop * dropv + a_up * upv
        return d

    # ---- shared gentle fields ---------------------------------------------
    g_lip = _gauss(x, 0.045 * s) * _gauss(dzm, 0.022 * s) * front_a
    g_mouth = _gauss(x, 0.055 * s) * _gauss(dzm, 0.030 * s) * front_a

    def corner(sgn):
        return _gauss(x - sgn * xw, 0.026 * s) * _gauss(dzm, 0.024 * s) * front_a

    # amplitudes (units of s; s = 1 at a 1.8 m face with 57.6 mm half eye spacing)
    # rig_glb.gd FACES blend several open shapes together (pain = jawOpen + v_AA + v_OH),
    # so each one stays modest: yell ~ 26 mm, pain ~ 25 mm, shock ~ 16 mm
    A_JW = 0.022 * s
    A_JW_UP = 0.0030 * s
    A_AA = 0.009 * s
    A_AA_UP = 0.0020 * s
    A_OH = 0.013 * s
    A_OH_UP = 0.0030 * s
    A_OO = 0.007 * s

    def smile_side(sgn, amp=1.0):
        g = corner(sgn)
        d = zero()
        d[:, 2] += 0.0055 * s * amp * g
        d[:, 0] += sgn * 0.0032 * s * amp * g
        gc = _gauss(x - sgn * (xw + 0.016 * s), 0.022 * s) \
            * _gauss(dzm + 0.012 * s, 0.020 * s) * front_a
        d[:, 2] += 0.0022 * s * amp * gc
        return d

    def frown_side(sgn, amp=1.0):
        g = corner(sgn)
        d = zero()
        d[:, 2] -= 0.0048 * s * amp * g
        d[:, 0] -= sgn * 0.0020 * s * amp * g
        return d

    # ---- brows (wide, shallow) -------------------------------------------
    bz = eye_z + 0.026 * s

    def brow_g(cx, sig_x, sig_z=0.014 * s):
        return _gauss(x - cx, sig_x) * _gauss(z - bz, sig_z) * front_s

    def brow_down(sgn, amp=1.0):
        g = brow_g(sgn * eye_x, 0.023 * s, 0.012 * s)
        d = zero()
        d[:, 2] -= 0.0032 * s * amp * g
        d[:, 0] -= sgn * 0.0008 * s * amp * g
        return d

    def brow_up(sgn, amp=1.0):
        g = brow_g(sgn * eye_x, 0.023 * s, 0.012 * s)
        d = zero()
        d[:, 2] += 0.0040 * s * amp * g
        return d

    def brow_outer_up(sgn, amp=1.0):
        g = brow_g(sgn * (eye_x + 0.015 * s), 0.016 * s, 0.012 * s)
        d = zero()
        d[:, 2] += 0.0036 * s * amp * g
        return d

    def brow_inner_up(sgn, amp=1.0):
        g = brow_g(sgn * (eye_x - 0.016 * s), 0.013 * s, 0.012 * s)
        d = zero()
        d[:, 2] += 0.0032 * s * amp * g
        return d

    def add(*arrs):
        out = zero()
        for a in arrs:
            out += a
        return out

    # ---- painted-eye squash (shallow lid fade) -----------------------------
    a_eye = 0.28 * eye_x
    b_eye = 0.18 * eye_x

    def eye_disp(sgn, k, fade=0.014 * s):
        dx = np.abs(x - sgn * eye_x)
        dz = z - eye_z
        top = b_eye; bot = -b_eye; Hh = top - bot
        val = np.zeros(nV, dtype=np.float64)
        inside = (dz >= bot) & (dz <= top)
        val[inside] = (k - 1.0) * (dz[inside] - bot)
        above = dz > top
        val[above] = (k - 1.0) * Hh * (1.0 - _ss(0.0, fade, dz[above] - top))
        gx = 1.0 - _ss(a_eye * 0.96, a_eye * 0.96 + 0.012 * s, dx)
        out = zero()
        out[:, 2] += val * gx * front_s
        return out

    F = {}
    # FACES adds these shapes together (pain = eyeSquint 1.0 + blink 1.0), so the
    # two compressions must ADD to ~0.06, not overshoot through zero (inverted eye)
    F["blink_L"] = eye_disp(+1, 0.16)
    F["blink_R"] = eye_disp(-1, 0.16)
    F["eyeSquintLeft"] = eye_disp(+1, 0.90)
    F["eyeSquintRight"] = eye_disp(-1, 0.90)
    F["eyeWideLeft"] = eye_disp(+1, 1.18)
    F["eyeWideRight"] = eye_disp(-1, 1.18)
    # brows
    F["browDownLeft"] = brow_down(+1)
    F["browDownRight"] = brow_down(-1)
    F["browUpLeft"] = brow_up(+1)
    F["browUpRight"] = brow_up(-1)
    F["browOuterUpLeft"] = brow_outer_up(+1)
    F["browOuterUpRight"] = brow_outer_up(-1)
    F["browInnerUp"] = add(brow_inner_up(+1), brow_inner_up(-1))
    # angry: inner-brow pinch (not a second browDown, which would crush brow into eye)
    d = zero()
    for sgn in (+1, -1):
        gi = brow_g(sgn * (eye_x - 0.010 * s), 0.014 * s, 0.012 * s)
        d[:, 2] -= 0.0024 * s * gi
        d[:, 0] -= sgn * 0.0012 * s * gi
    F["angry"] = d
    F["sass_brow"] = add(brow_up(+1, 0.9), brow_down(-1, 0.25))
    # cheeks
    for sgn, nm in ((+1, "cheekSquintLeft"), (-1, "cheekSquintRight")):
        gc = _gauss(x - sgn * (eye_x + 0.004 * s), 0.026 * s) \
            * _gauss(z - (eye_z - 0.050 * s), 0.020 * s) * front_s
        dd = zero()
        dd[:, 2] += 0.0032 * s * gc
        dd[:, 0] += sgn * 0.0010 * s * gc
        F[nm] = dd
    # nose sneer
    for sgn, nm in ((+1, "noseSneerLeft"), (-1, "noseSneerRight")):
        gn = _gauss(x - sgn * 0.010 * s, 0.011 * s) \
            * _gauss(z - (z_m + 0.052 * s), 0.013 * s) * front_s
        dd = zero()
        dd[:, 2] += 0.0026 * s * gn
        dd[:, 0] += sgn * 0.0008 * s * gn
        F[nm] = dd
    # mouth
    F["smile"] = add(smile_side(+1, 0.75), smile_side(-1, 0.75))
    F["mouthSmileLeft"] = smile_side(+1, 1.0)
    F["mouthSmileRight"] = smile_side(-1, 1.0)
    F["mouthFrownLeft"] = frown_side(+1, 1.0)
    F["mouthFrownRight"] = frown_side(-1, 1.0)
    d = F["smile"].copy()
    d[:, 0] += (corner(+1) - corner(-1)) * 0.0018 * s
    F["grin"] = d
    F["jawOpen"] = dropper(A_JW, A_JW_UP)
    F["v_AA"] = dropper(A_AA, A_AA_UP)
    d = dropper(A_OH, A_OH_UP)
    d[:, 0] -= x * 0.30 * g_mouth
    d[:, 1] -= 0.0045 * s * g_mouth
    F["v_OH"] = d
    d = dropper(A_OO, 0.0025 * s)
    d[:, 0] -= x * 0.34 * g_mouth
    d[:, 1] -= 0.0050 * s * g_mouth
    F["v_OO"] = d
    d = zero()
    d[:, 0] += (corner(+1) - corner(-1)) * 0.0028 * s
    d[:, 1] += 0.0012 * s * g_lip
    F["v_EE"] = d
    d = zero()
    d[:, 1] += 0.0020 * s * g_lip
    F["v_MBP"] = d
    d = zero()
    d[:, 0] += (corner(+1) - corner(-1)) * 0.0050 * s
    F["wide"] = d
    d = zero()
    d[:, 1] -= 0.0038 * s * g_lip
    d[:, 0] -= (corner(+1) - corner(-1)) * 0.0022 * s
    F["pout"] = d

    # only the names rig_glb.gd FACES / dress() / blink use (keeps the GLB small)
    KEEP = ("mouthSmileLeft", "mouthSmileRight", "smile", "cheekSquintLeft", "cheekSquintRight",
            "grin", "browDownLeft", "browDownRight", "noseSneerLeft", "noseSneerRight", "angry",
            "sass_brow", "jawOpen", "v_AA", "wide", "eyeSquintLeft", "eyeSquintRight", "pout",
            "v_OH", "eyeWideLeft", "eyeWideRight", "browOuterUpLeft", "browOuterUpRight",
            "mouthFrownLeft", "mouthFrownRight", "browInnerUp", "blink_L", "blink_R")

    # ---- shape QA: edge stretch + folded triangles -------------------------
    edge_idx = np.empty(len(me.edges) * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", edge_idx)
    E = edge_idx.reshape(-1, 2)
    e0, e1 = E[:, 0], E[:, 1]
    L0 = np.linalg.norm(P[e0] - P[e1], axis=1)
    keep_e = L0 > 1e-9
    e0, e1, L0 = e0[keep_e], e1[keep_e], L0[keep_e]
    me.calc_loop_triangles()
    nf = len(me.loop_triangles)
    f_idx = np.empty(nf * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("vertices", f_idx)
    Fv = f_idx.reshape(-1, 3)
    rest_n = np.cross(P[Fv[:, 1]] - P[Fv[:, 0]], P[Fv[:, 2]] - P[Fv[:, 0]])
    rest_area = np.linalg.norm(rest_n, axis=1)
    use_f = rest_area > 1e-14
    Fv_u = Fv[use_f]
    rn_u = rest_n[use_f]

    def shape_qa(d):
        Pn = P + d
        ratio = np.linalg.norm(Pn[e0] - Pn[e1], axis=1) / L0
        nn = np.cross(Pn[Fv_u[:, 1]] - Pn[Fv_u[:, 0]], Pn[Fv_u[:, 2]] - Pn[Fv_u[:, 0]])
        dot = np.einsum("ij,ij->i", nn, rn_u)
        nlen = np.linalg.norm(nn, axis=1)
        folded = int(np.count_nonzero((dot < 0.0) & (nlen > 1e-14)))
        return {"max_stretch": round(float(ratio.max()), 3),
                "p99_stretch": round(float(np.percentile(ratio, 99.0)), 3),
                "over2x": int(np.count_nonzero(ratio > 2.0)),
                "under05x": int(np.count_nonzero(ratio < 0.5)),
                "folded": folded}

    # write shape keys
    me.vertices.foreach_get("co", co)
    shape_names = []
    qa = {}
    if me.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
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
        qa[nm] = shape_qa(d)
    me.update()

    worst = None
    for nm in shape_names:
        q = qa[nm]
        score = (q["folded"], q["over2x"], q["max_stretch"])
        if worst is None or score > worst[0]:
            worst = (score, nm, q)
    rep.update({"applied": True, "head_material": head_mi, "shapes": shape_names,
                "shape_count": len(shape_names), "verts": len(me.vertices),
                "shape_qa": qa, "materials": [m.name for m in me.materials]})
    if log:
        log("face: seam faces=%d edges=%d cavity verts=%d faces=%d shapes=%d" % (
            rep.get("cut_faces", 0), rep.get("cut_edges", 0), rep["cavity_verts"],
            rep["cavity_faces"], len(shape_names)))
        if worst:
            _, wn, wq = worst
            log("face QA: worst shape %s stretch max=%.2f p99=%.2f over2x=%d under0.5x=%d folded=%d; folds_total=%d" % (
                wn, wq["max_stretch"], wq["p99_stretch"], wq["over2x"], wq["under05x"], wq["folded"],
                sum(qa[n]["folded"] for n in shape_names)))
    return rep

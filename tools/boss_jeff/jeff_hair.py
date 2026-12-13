# jeff_hair.py (v46): Jeff's hair, goatee, brows, lashes, butt shades, hoop earrings and cowboy hat, exec'd into
# build_jeff.py's globals right after jeff_head.py (user: "So that hair should be redone if I'm giving you such a big
# budget"; "Quality, and not smoothing, is the most important. Use as many meshes as you need to to show more detail").
# Everything is fitted to the CC0-based head (HEAD): roots are sampled on its surface, locks follow it, the hat's crown
# is fitted round the finished hair, the earrings hang from the real earlobes and the shades' arms run along the skull.
# Hair is clumped locks, not single strands (a strand thinner than a pixel at the game camera only shimmers): each lock is
# a tapered flat tube that lies on the head and on the locks under it, over a thin cap that hides the scalp. The old
# fault of "seven thin locks read as a row of pegs" is avoided by sheer count and overlap: hundreds of locks in layers.
# Names the rest of the build relies on: hat_* (the hat bone's parts), shade_* (the "shades" tag/bone), brow_L/R,
# lash_* , goatee, hoop_*; exports hat_pivot, HAT_TIP, HAT_BRIM_PT (the right hand's grip for hat_tip), HQ["ear_L"].
import random as _rnd
_R = _rnd.Random(46)
_hb = _bm.new(); _hb.from_mesh(HEAD.data); _hb.normal_update()
_HB = _BVH.FromBMesh(_hb)
BLOND2 = mat("hair_blond2", "e9dcb0", 0.5)        # a warmer platinum: every other lock, so the mass reads as locks
TIPS_LT = mat("hair_tips_lt", "ff9fcf", 0.42)     # the pink fades in: blond -> light pink -> hot pink at the ends
ROOT = mat("hair_root", "d8c89a", 0.6)            # the cap under the locks, a shade darker (depth between locks)
BROW = mat("brow", "2a1a14", 0.7)

def _smf(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def _lerp(a, b, t): return a + (b - a) * t
def _theta(p):
    """degrees round the head from the front (0) to the back (180), either side"""
    return math.degrees(math.atan2(abs(p.x), -(p.y - 0.02)))
# the hairline, by angle round the head: forehead, temple corner, sideburn in front of the ear, over the ear, nape
_HL = [(0, 1.948), (25, 1.942), (45, 1.915), (58, 1.885), (68, 1.868), (74, 1.83), (78, 1.795), (88, 1.79), (90, 1.85),
       (93, 1.868), (110, 1.866), (118, 1.82), (128, 1.775), (145, 1.735), (180, 1.718)]
def hairline(th):
    for (a0, z0), (a1, z1) in zip(_HL, _HL[1:]):
        if th <= a1: return _lerp(z0, z1, (th - a0) / (a1 - a0))
    return _HL[-1][1]
def _above(p): return p.z - hairline(_theta(p))

# ---- the cap: the scalp faces of the head, lifted (3 mm, thinning to nothing at the hairline) ----
CAP_OFF = 0.003
def cap_off(p): return CAP_OFF * _smf(_above(p) / 0.012)
_cb = _bm.new()
_vm = {}
for f in _hb.faces:
    if all(_above(v.co) > -0.001 for v in f.verts) and f.calc_center_median().y > -0.2:
        vs = []
        for v in f.verts:
            if v.index not in _vm: _vm[v.index] = _cb.verts.new(v.co + v.normal * cap_off(v.co))
            vs.append(_vm[v.index])
        _cb.faces.new(vs)
_cap = obj_from_bm("hair_cap", _cb, ROOT)
for pg in _cap.data.polygons: pg.use_smooth = True
print("hair cap: %d faces" % len(_cap.data.polygons))

def _surf(p):
    q, n, _, _ = _HB.find_nearest(p)
    return q, n

# ---- one lock: a flat tapered tube along points, its flat side facing the given normals ----
def lock(bm, pts, nrms, w0, h0, mats, sides=6, root_w=0.75, twist=0.0):
    """pts/nrms per ring; mats(s) -> material index per segment start s in 0..1; ends in a point"""
    n = len(pts)
    rings = []
    for i in range(n - 1):
        s = i / (n - 1)
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        nr = nrms[i] - t * nrms[i].dot(t)
        if nr.length < 1e-6: nr = Vector((0, 0, 1)) - t * t.z
        nr.normalize(); b = t.cross(nr).normalized()
        a = twist * s
        nr, b = nr * math.cos(a) + b * math.sin(a), b * math.cos(a) - nr * math.sin(a)
        taper = _lerp(root_w, 1.0, _smf(s / 0.15)) * min(1.0, ((1 - s) / 0.45)) ** 0.75
        w, h = w0 * taper, h0 * max(0.35, taper)
        ring = [bm.verts.new(pts[i] + b * (w * math.cos(2 * math.pi * k / sides)) + nr * (h * math.sin(2 * math.pi * k / sides)))
                for k in range(sides)]
        rings.append((ring, mats(s)))
    tip = bm.verts.new(pts[-1])
    for i in range(len(rings) - 1):
        r0, m = rings[i]; r1 = rings[i + 1][0]
        for k in range(sides):
            f = bm.faces.new((r0[k], r0[(k + 1) % sides], r1[(k + 1) % sides], r1[k])); f.material_index = m
    r0, m = rings[-1]
    for k in range(sides):
        f = bm.faces.new((r0[k], r0[(k + 1) % sides], tip)); f.material_index = m
    bm.faces.new(list(reversed(rings[0][0]))).material_index = rings[0][1]

def _catmull(ctrl, n):
    """n points along a Catmull-Rom spline through ctrl"""
    c = [ctrl[0] * 2 - ctrl[1]] + list(ctrl) + [ctrl[-1] * 2 - ctrl[-2]]
    out = []
    segs = len(ctrl) - 1
    for j in range(n):
        u = j / (n - 1) * segs
        i = min(int(u), segs - 1); t = u - i
        p0, p1, p2, p3 = c[i], c[i + 1], c[i + 2], c[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return out

def _proj(v, n): return (v - n * v.dot(n))

def _sample(n, keep, mind, tries=40000):
    """n random points on the head where keep(p) holds, at least mind apart (area-weighted, dart throwing)"""
    faces = [f for f in _hb.faces if keep(f.calc_center_median())]
    areas = [f.calc_area() for f in faces]
    tot = sum(areas); acc = []; a = 0.0
    for x in areas: a += x; acc.append(a)
    import bisect
    pts = []
    grid = {}
    def near(p):
        k = (int(p.x / mind), int(p.y / mind), int(p.z / mind))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for q in grid.get((k[0] + dx, k[1] + dy, k[2] + dz), ()):
                        if (q - p).length < mind: return True
        return False
    for _ in range(tries):
        if len(pts) >= n: break
        if not acc: break
        f = faces[min(bisect.bisect(acc, _R.random() * tot), len(faces) - 1)]
        vs = [v.co for v in f.verts]
        u, v = _R.random(), _R.random()
        if u + v > 1: u, v = 1 - u, 1 - v
        k = _R.randrange(len(vs) - 2) + 1
        p = vs[0] + (vs[k] - vs[0]) * u + (vs[k + 1] - vs[0]) * v
        if not keep(p) or near(p): continue
        pts.append((p, f.normal.copy()))
        grid.setdefault((int(p.x / mind), int(p.y / mind), int(p.z / mind)), []).append(p)
    return pts

# ---- the back and sides: locks combed back and down over the head, flicking out at the nape in pink ----
def _flow(p, n):
    th = _theta(p)
    back = _proj(Vector((0, 1, 0)), n)
    down = _proj(Vector((0, 0, -1)), n)
    wd = _lerp(0.12, 1.0, _smf((th - 112) / 25)) if th > 60 else 0.05   # sides run back level, past the ears
    wb = _lerp(1.0, 0.15, _smf((th - 120) / 30))                         # behind them straight down (else they meet in a V)
    d = back * wb + down * wd
    if d.length < 1e-4: d = down
    return d.normalized()

def grow(root, n0, L, step, layer, flick=True):
    pts, nrms = [root + n0 * (cap_off(root) + 0.001 + layer)], [n0]
    p, n = pts[0], n0
    free, vel, freelen = False, None, 0.0
    for k in range(int(L / step)):
        s = k * step / L
        if not free:
            d = _flow(p, n)
            q, nn = _surf(p + d * step)
            p2 = q + nn * (cap_off(q) + 0.001 + layer + 0.004 * s)
            if _above(q) < -0.004 and k > 1:
                if _theta(q) < 126: break
                free, vel = True, (p2 - p).normalized()
            else:
                n = nn
        if free:
            out = Vector((p.x, p.y - 0.02, 0)).normalized()
            push = 0.16 if flick else 0.06
            vel = (vel + out * push + Vector((0, 0, 0.05 if flick else -0.2))).normalized()
            p2 = p + vel * step; freelen += step
        pts.append(p2); nrms.append(n); p = p2
    return pts, nrms, freelen

_hair_bm = _bm.new()
# material slots on the hair object: 0 BLOND, 1 BLOND2, 2 TIPS_LT, 3 TIPS
_n_back = 0
BACK_PTS = []
for layer, n, w, h, L, mind in ((0.0, 300, 0.02, 0.0025, 0.11, 0.011), (0.0032, 380, 0.015, 0.002, 0.095, 0.009),
                                 (0.0062, 260, 0.011, 0.0018, 0.085, 0.011)):
    for p, nrm in _sample(n, lambda p: _above(p) > 0.002 and _theta(p) > 55 and not (88 < _theta(p) < 116 and p.z < 1.875)
                          and (p.z < 2.0 or p.y > 0.02), mind):
        pts, nrms, fl = grow(p, nrm, L * _R.uniform(0.85, 1.15), 0.0085, layer, flick=_theta(p) > 125)
        if len(pts) < 4: continue
        tot = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
        ff = 1 - fl / tot if fl > 0 else 2.0
        _mat_pick = _R.choice((0, 1))
        def mats(s, ff=ff, mp=_mat_pick):
            if s < ff + (1 - ff) * 0.4: return mp
            return 2 if s < ff + (1 - ff) * 0.7 else 3
        lock(_hair_bm, pts, nrms, w * _R.uniform(0.8, 1.2), h, mats, sides=5, twist=_R.uniform(-0.3, 0.3))
        _n_back += 1
        BACK_PTS.extend(pts)

# ---- the sideburns: short locks down in front of the ears ----
for p, nrm in _sample(70, lambda p: 74 < _theta(p) < 90 and 1.79 < p.z < 1.875, 0.004):
    d = _proj(Vector((0, 0.25, -1)), nrm).normalized()
    pts = [p + nrm * 0.0012 + d * (0.006 * i) + nrm * (0.0008 * i) for i in range(5)]
    _mp = _R.choice((0, 1))
    lock(_hair_bm, pts, [nrm] * 5, 0.004, 0.0015, lambda s, mp=_mp: mp, sides=5)

# ---- the pompadour: locks from the front hairline rise, roll forward and comb back over the top under the hat;
# the outer locks are short and their pink tips curl down over the front of the roll ----
def _front_root(u):
    th = u * 62.0
    a = math.radians(th)
    z = hairline(abs(th)) + 0.004
    o = Vector((math.sin(a) * 0.4, 0.02 - math.cos(a) * 0.4, z))
    ok, loc, nrm, _ = HEAD.ray_cast(o, (Vector((0, 0.02, z)) - o).normalized())
    return (loc, nrm) if ok else (None, None)
_n_pomp = 0
POMP = []                                      # the combed-back part of every pompadour lock, for the hat fit
def _pomp_path(u, k, lift=0.0):
    """the sagittal path of the quiff at lateral u: up off the hairline, forward ~5 cm, rolling back over the top"""
    r, nrm = _front_root(u)
    if r is None: return None, None
    up = Vector((0, 0, 1)); fwd = Vector((u * 0.35, -1, 0)).normalized(); back = Vector((-u * 0.25, 1, 0)).normalized()
    q, qn = _surf(r + back * 0.07 + up * 0.04)
    far, fn = _surf(r + back * 0.13 + up * 0.02)
    cpt = r + fwd * 0.024 * k + up * 0.018 * k             # the middle of the roll: layers stand out from it
    ctrl = [r + nrm * 0.0008, r + nrm * 0.004 + up * 0.012 * k + fwd * 0.018 * k, r + fwd * 0.052 * k + up * 0.03 * k,
            r + fwd * 0.036 * k + up * 0.043 * k, r + up * 0.044 * k + back * 0.008,
            q + qn * (0.014 * k + 0.004), far + fn * 0.006]
    ctrl = [ctrl[0]] + [p + (p - cpt).normalized() * lift for p in ctrl[1:5]] + [ctrl[5] + qn * lift, ctrl[6] + fn * lift * 0.5]
    return ctrl, (r, nrm, fwd, up)
def _pk(u): return (1 - u * u) ** 0.5 * 0.8 + 0.2           # the roll is full over the middle, small at the temples
# the core: one solid swept mass under the locks (the locks alone left gaps that read as spikes)
_core = _bm.new(); _crings = []
NCU = 25
for c in range(NCU):
    u = _lerp(-0.97, 0.97, c / (NCU - 1))
    ctrl, _ = _pomp_path(u, _pk(u) * 0.97, -0.002)
    outer = _catmull(ctrl, 26)
    inner = [(_surf(outer[-1].lerp(outer[0], t))[0] + _surf(outer[-1].lerp(outer[0], t))[1] * 0.002) for t in (0.2, 0.4, 0.6, 0.8)]
    _crings.append([_core.verts.new(p) for p in outer + inner])
NR = len(_crings[0])
for c in range(NCU - 1):
    for e in range(NR):
        _core.faces.new((_crings[c][e], _crings[c][(e + 1) % NR], _crings[c + 1][(e + 1) % NR], _crings[c + 1][e]))
_core.faces.new(list(reversed(_crings[0]))); _core.faces.new(_crings[-1])
_bm.ops.recalc_face_normals(_core, faces=_core.faces)
_co = obj_from_bm("hair_quiff", _core, BLOND2)
for pg in _co.data.polygons: pg.use_smooth = True
# the locks over it, three layers, and a few loose curls falling forward off the front with pink tips
for layer, n, w, h in ((0, 90, 0.016, 0.003), (1, 120, 0.012, 0.0025), (2, 110, 0.009, 0.002)):
    for i in range(n):
        u = _lerp(-1, 1, (i + _R.random()) / n)
        ctrl, _ = _pomp_path(u, _pk(u) * _R.uniform(0.94, 1.04), 0.0015 + 0.0028 * layer)
        if ctrl is None: continue
        pts = _catmull(ctrl, 24)
        _mp = _R.choice((0, 1))
        nr = [((p - Vector((0, 0.0, 1.93))).normalized()) for p in pts]
        lock(_hair_bm, pts, nr, w * _R.uniform(0.85, 1.15), h, lambda s, mp=_mp: mp, sides=5, twist=_R.uniform(-0.3, 0.3))
        POMP.extend(pts[int(len(pts) * 0.68):])
        _n_pomp += 1
for i in range(5):
    u = _lerp(-0.5, 0.5, (i + _R.random()) / 5)
    k = _pk(u)
    ctrl, (r, nrm, fwd, up) = _pomp_path(u, k, 0.008)
    tip = ctrl[2] + fwd * 0.004 - up * 0.022 * _R.uniform(0.8, 1.2) + Vector((u * 0.01, 0, 0))
    pts = _catmull([ctrl[0], ctrl[1], ctrl[2] + up * 0.004, ctrl[2] + fwd * 0.01 - up * 0.008, tip], 14)
    _mp = _R.choice((0, 1))
    lock(_hair_bm, pts, [Vector((0, -1, 0.3)).normalized()] * len(pts), 0.009, 0.0025,
         lambda s, mp=_mp: mp, sides=5, twist=_R.uniform(-0.8, 0.8))
    _n_pomp += 1
_bm.ops.recalc_face_normals(_hair_bm, faces=_hair_bm.faces)
HAIR_OBJ = obj_from_bm("hair", _hair_bm, BLOND)
for m in (BLOND2, TIPS_LT, TIPS): HAIR_OBJ.data.materials.append(m)
for pg in HAIR_OBJ.data.polygons: pg.use_smooth = True
print("hair: %d back/side locks, %d pompadour locks, %d faces" % (_n_back, _n_pomp, len(HAIR_OBJ.data.polygons)))

# ---- goatee: a brown patch on the chin (so no skin shows between hairs) with short hairs combed down over it ----
def _goat(p):
    return 1.634 < p.z < 1.694 and p.y < -0.075 and abs(p.x) < 0.010 + 0.017 * _smf((1.690 - p.z) / 0.024) and not lip_mask(p)
_gb = _bm.new(); _vm = {}
for f in _hb.faces:
    if _goat(f.calc_center_median()) and f.normal.y < 0.3:
        vs = []
        for v in f.verts:
            if v.index not in _vm: _vm[v.index] = _gb.verts.new(v.co + v.normal * 0.0006)
            vs.append(_vm[v.index])
        _gb.faces.new(vs)
_gh = _bm.new()                     # the hairs: on the shape-keyed face too (they follow the chin), kept light: 4 rings
for p, nrm in _sample(420, _goat, 0.0017):
    d = _proj(Vector((0, -0.35, -1)), nrm)
    if d.length < 0.5: d = _proj(Vector((0, -1, -0.6)), nrm)
    d.normalize()
    if abs(d.x) > 0.4: continue
    L = _R.uniform(0.007, 0.012)
    pts = [p + nrm * (0.0006 + 0.0014 * i) + d * (L * i / 3) + Vector((0, 0, -0.0015 * (i / 3) ** 2)) for i in range(4)]
    lock(_gh, pts, [nrm] * 4, 0.0014, 0.0006, lambda s: 0, sides=4)
for _b, _n in ((_gb, "goatee"), (_gh, "goatee_hair")):
    _bm.ops.recalc_face_normals(_b, faces=_b.faces)
    _g = obj_from_bm(_n, _b, HAIR)
    for pg in _g.data.polygons: pg.use_smooth = True

# ---- brows: dark, high and arched over the shades (drag), a thin fill with short hairs on top, combed out to the tail ----
_BC = [(0.016, 1.882, 0.0058), (0.045, 1.8935, 0.005), (0.072, 1.8975, 0.0038), (0.099, 1.8865, 0.0014)]
def _brow_at(x):
    x = abs(x)
    for (x0, z0, h0), (x1, z1, h1) in zip(_BC, _BC[1:]):
        if x <= x1:
            t = (x - x0) / (x1 - x0); return _lerp(z0, z1, t), _lerp(h0, h1, t), t
    return None
def _brow(p, k=1.0, sx=1):
    if p.x * sx < _BC[0][0] or p.x * sx > _BC[-1][0] or p.y > -0.05: return False
    zc, hw, _ = _brow_at(p.x)
    return abs(p.z - zc) < hw * k
for s_, sx in (("L", 1), ("R", -1)):
    b = _bm.new(); _vm = {}
    for f in _hb.faces:
        if _brow(f.calc_center_median(), 0.8, sx):
            vs = []
            for v in f.verts:
                if v.index not in _vm: _vm[v.index] = b.verts.new(v.co + v.normal * 0.0004)
                vs.append(_vm[v.index])
            b.faces.new(vs)
    for p, nrm in _sample(150, lambda p, sx=sx: _brow(p, 1.0, sx), 0.0014):
        u = (abs(p.x) - _BC[0][0]) / (_BC[-1][0] - _BC[0][0])
        ang = math.radians(_lerp(65, -18, _smf(u * 1.3)))          # inner hairs stand up, the tail lies down and out
        d = _proj(Vector((math.cos(ang) * sx, 0, math.sin(ang))), nrm).normalized()
        L = _R.uniform(0.005, 0.0085)
        pts = [p + nrm * (0.0004 + 0.0005 * i) + d * (L * i / 4) for i in range(5)]
        lock(b, pts, [nrm] * 5, 0.0009, 0.00045, lambda s: 0, sides=4)
    _bm.ops.recalc_face_normals(b, faces=b.faces)
    o = obj_from_bm("brow_" + s_, b, BROW)
    for pg in o.data.polygons: pg.use_smooth = True

# ---- butt shades (user: "Can you make his glasses pink butt cheeks?"): each lens is a pink bottom, two round cheeks
# with a crack down the middle, in a gold rim; a bridge, and arms along the skull to over the ears ----
SH_C, SH_Y, SH_R = 0.055, -0.131, 0.0275          # lens centre x, its back face y, one cheek's radius
SH_SIZE = SH_R * 1.6                               # (kept for the arms and the lashes' reach)
def _butt_in(x, z, r=SH_R):
    top = 0.62 * r - 0.12 * r * (x / (1.5 * r)) ** 2 - 0.08 * r * math.exp(-(x / (0.3 * r)) ** 2)   # the waist, dipping where the crack starts
    hips = 1.62 * r - 0.55 * r * max(0.0, (z + 0.15 * r) / r) ** 1.4        # widest low down, narrowing to the waist
    lobe = (x - 0.6 * r) ** 2 + (z + 0.15 * r) ** 2 < r * r or (x + 0.6 * r) ** 2 + (z + 0.15 * r) ** 2 < r * r
    return z < top and abs(x) < hips and lobe
def butt_outline(n=96, r=SH_R):
    """the lens outline, (x, z) about its centre, counter-clockwise, by bisection along rays from inside the shape"""
    pts = []
    for k in range(n):
        t = 2 * math.pi * k / n
        dx, dz = math.sin(t), math.cos(t)
        lo, hi = 0.0, 2.5 * r
        for _ in range(28):
            mid = (lo + hi) / 2
            if _butt_in(dx * mid, -0.2 * r + dz * mid, r): lo = mid
            else: hi = mid
        pts.append((dx * lo, -0.2 * r + dz * lo))
    return pts
LENS_DK = mat("lens_crack", "b8145a", 0.2)
for s_, sx in (("L", 1), ("R", -1)):
    c = Vector((SH_C * sx, SH_Y, 1.83))
    ol = butt_outline()
    b = _bm.new()
    back = [b.verts.new(c + Vector((x, 0, z))) for x, z in ol]
    f = b.faces.new(back)
    r_ = _bm.ops.extrude_face_region(b, geom=[f])
    _bm.ops.translate(b, vec=(0, -0.006, 0), verts=[v for v in r_["geom"] if isinstance(v, _bm.types.BMVert)])
    _bm.ops.recalc_face_normals(b, faces=b.faces)
    o = obj_from_bm("shade_" + s_, b, LENS)
    # the crack: a darker groove down the middle of the front, from the waist to between the cheeks
    b = _bm.new()
    cr = _catmull([c + Vector((0, -0.0064, 0.6 * SH_R)), c + Vector((0.0008, -0.0065, 0.1 * SH_R)),
                   c + Vector((-0.0004, -0.0065, -0.45 * SH_R)), c + Vector((0, -0.0064, -0.95 * SH_R))], 14)
    lock(b, cr, [Vector((0, -1, 0))] * len(cr), 0.0011, 0.0006, lambda s: 0, sides=6, root_w=1.0)
    _bm.ops.recalc_face_normals(b, faces=b.faces)
    o = obj_from_bm("shade_crack_" + s_, b, LENS_DK)
    for pg in o.data.polygons: pg.use_smooth = True
    # the gold rim round the outline
    b = _bm.new(); rings = []
    n = len(ol)
    for k in range(n):
        x, z = ol[k]
        (xa, za), (xb, zb) = ol[k - 1], ol[(k + 1) % n]
        out = Vector((zb - za, 0, -(xb - xa))).normalized()          # outward for a counter-clockwise outline
        if out.dot(Vector((x, 0, z + 0.2 * SH_R))) < 0: out = -out
        p0 = c + Vector((x, -0.003, z))
        rings.append([b.verts.new(p0 + out * (0.0034 * math.cos(2 * math.pi * j / 8)) + Vector((0, 0.0042 * math.sin(2 * math.pi * j / 8), 0)))
                      for j in range(8)])
    for k in range(n):
        for j in range(8):
            b.faces.new((rings[k][j], rings[k][(j + 1) % 8], rings[(k + 1) % n][(j + 1) % 8], rings[(k + 1) % n][j]))
    _bm.ops.recalc_face_normals(b, faces=b.faces)
    o = obj_from_bm("shade_rim_" + s_, b, GOLD)
    for pg in o.data.polygons: pg.use_smooth = True
    # the arm: from the lens's outer edge back along the side of the head, 3 mm off the skin, over the ear's top
    p_edge = c + Vector((sx * SH_R * 1.48, 0.002, 0.45 * SH_R))
    apts = [p_edge]
    for y in [-0.115 + 0.012 * i for i in range(13)] + [0.04, 0.05]:
        z = _lerp(1.842, 1.848, (y + 0.115) / 0.155) if y < 0.045 else 1.84
        if y > 0.045: z = 1.825
        ok, loc, nrm, _ = HEAD.ray_cast(Vector((0.4 * sx, y, z)), Vector((-sx, 0, 0)))
        if ok: apts.append(Vector((loc.x + sx * 0.0035, y, z)))
    path = _catmull(apts, 30)
    b = _bm.new()
    lock(b, path, [Vector((sx, 0, 0))] * len(path), 0.0026, 0.0018, lambda s: 0, sides=8, root_w=1.0)
    _bm.ops.recalc_face_normals(b, faces=b.faces)
    o = obj_from_bm("shade_arm_" + s_, b, GOLD)
    for pg in o.data.polygons: pg.use_smooth = True
b = _bm.new()
_br = _catmull([Vector((0.016, SH_Y - 0.003, 1.849)), Vector((0.0, SH_Y - 0.005, 1.853)), Vector((-0.016, SH_Y - 0.003, 1.849))], 12)
_br = [Vector((0.027, SH_Y - 0.002, 1.847))] + _br + [Vector((-0.027, SH_Y - 0.002, 1.847))]
lock(b, _br, [Vector((0, -1, 0))] * len(_br), 0.003, 0.0025, lambda s: 0, sides=8, root_w=1.0)
o = obj_from_bm("shade_bridge", b, GOLD)
for pg in o.data.polygons: pg.use_smooth = True

# ---- lashes: long drag lashes on the upper lid margins, behind the lenses (user, when they hung on the shades' top edge:
# "you have his eyebrows connected to his glasses"); they show when the shades slide down and blink with the lids ----
LASH_ROOTS = {}
_ER = HQ["eye_r"]
for s_, sx in (("L", 1), ("R", -1)):
    c = HQ["eye_" + s_]
    cand = [v.co.copy() for v in _hb.verts if (v.co - c).y < -_ER * 0.35 and v.co.z > c.z - _ER * 0.2
            and _ER * 0.97 < (v.co - c).length < _ER * 1.3 and abs(v.co.x - c.x) < _ER * 1.25]
    roots = []
    NB = 14
    for k in range(NB):                                   # the lowest upper-lid vertex in each slice across the eye: the margin
        x0 = c.x + _ER * _lerp(-1.05, 1.05, k / (NB - 1))
        sl = [p for p in cand if abs(p.x - x0) < _ER * 0.08]
        if sl: roots.append(min(sl, key=lambda p: p.z))
    LASH_ROOTS[s_] = roots
    b = _bm.new()
    for j in range(len(roots) - 1):
        for f in (0.0, 0.33, 0.66):
            base = roots[j].lerp(roots[j + 1], f) + Vector((0, -0.0006, 0.0004))
            u = (base.x - c.x) * sx / _ER                     # -1 at the inner corner, +1 at the outer
            L = _lerp(0.006, 0.012, _smf((u + 0.6) / 1.5)) * _R.uniform(0.9, 1.1)
            out = Vector(((base.x - c.x) * 0.5, -1.0, 0.35)).normalized()
            ctrl = [base, base + out * L * 0.5, base + out * L * 0.85 + Vector((0, 0, L * 0.25)), base + out * L * 0.9 + Vector((0, 0.001, L * 0.55))]
            pts = _catmull(ctrl, 6)
            lock(b, pts, [Vector((0, -1, 0))] * 6, 0.0008, 0.0003, lambda s: 0, sides=4, root_w=1.0)
    _bm.ops.recalc_face_normals(b, faces=b.faces)
    o = obj_from_bm("lash_" + s_, b, LASH)
    for pg in o.data.polygons: pg.use_smooth = True
    print("lashes %s: %d margin points" % (s_, len(roots)))

# ---- gold hoops hanging from the earlobes ----
_lobe = Vector((0.126, 0.048, 1.778))
HQ["ear_L"] = Vector((0.13, 0.045, 1.81))
for s_, sx in (("L", 1), ("R", -1)):
    lo = Vector((_lobe.x * sx + 0.003 * sx, _lobe.y, _lobe.z + 0.004))
    R0, r0 = 0.021, 0.0021
    cc = lo + Vector((0, 0, -R0))
    b = _bm.new(); rings = []
    for k in range(48):
        a = 2 * math.pi * k / 48
        ce = cc + Vector((0, math.sin(a) * R0, math.cos(a) * R0))
        out = (ce - cc).normalized()
        rings.append([b.verts.new(ce + out * (r0 * math.cos(2 * math.pi * j / 10)) + Vector((sx * r0 * math.sin(2 * math.pi * j / 10), 0, 0)))
                      for j in range(10)])
    for k in range(48):
        for j in range(10):
            b.faces.new((rings[k][j], rings[k][(j + 1) % 10], rings[(k + 1) % 48][(j + 1) % 10], rings[(k + 1) % 48][j]))
    _bm.ops.recalc_face_normals(b, faces=b.faces)
    o = obj_from_bm("hoop_" + s_, b, GOLD)
    for pg in o.data.polygons: pg.use_smooth = True

# ---- pink cattleman hat with a rainbow band, fitted round the hair, tipped back to show the pompadour ----
HAT_TIP = -0.30                                     # radians about X: front up
HAT_O = Vector((0, 0.03, 1.955))
_HR = Matrix.Rotation(HAT_TIP, 4, "X")
_HRi = _HR.inverted()
def hw(pl): return HAT_O + _HR @ Vector(pl)         # hat local -> world
NPH = 72
_pts = [v.co for v in _hb.verts] + [v.co for v in _cap.data.vertices] + BACK_PTS + POMP
_need = {}
for p in _pts:
    pl = _HRi @ (p - HAT_O)
    if pl.z < -0.006: continue
    k = int(((math.atan2(pl.x, -pl.y) / (2 * math.pi)) % 1.0) * NPH) % NPH
    hb = min(8, int(max(0.0, pl.z) / 0.02))
    r = math.hypot(pl.x, pl.y)
    if r > _need.get((k, hb), 0): _need[(k, hb)] = r
def _need_at(k, hb):
    """the clearance radius at bin k, height band hb and above (the wall above must clear what's under it too)"""
    return max([_need.get(((k + d) % NPH, h), 0.0) for d in (-2, -1, 0, 1, 2) for h in range(hb, 9)] + [0.0])
_rb = [_need_at(k, 0) + 0.003 for k in range(NPH)]
_rb = [sum(_rb[(k + d) % NPH] for d in (-2, -1, 0, 1, 2)) / 5 for k in range(NPH)]      # smooth the ring a little
_rb = [max(_rb[k], _need_at(k, 0) + 0.002) for k in range(NPH)]
HAT_H = 0.112
def _hat_h(ph):                                     # crown height: lower at the front pinch, taller behind
    return HAT_H - 0.012 * math.cos(ph) ** 2 * (1 if math.cos(ph) > 0 else -0.4)
def _crease(x, y):
    return 0.024 * math.exp(-(x / 0.03) ** 2) * (1 - 0.55 * min(1.0, (y / 0.15) ** 2))
def _pinch(ph, t):
    return 1 - 0.10 * t ** 1.4 * sum(math.exp(-((ph - a) / 0.32) ** 2) for a in (math.radians(38), math.radians(-38)))
def _wall_r(k, h):
    ph = 2 * math.pi * k / NPH
    t = max(0.0, h / _hat_h(ph))
    r = _rb[k] * (1 - 0.06 * t) * _pinch(ph if ph < math.pi else ph - 2 * math.pi, t)
    return max(r, _need_at(k, min(8, int(max(0.0, h) / 0.02))) + 0.002)
b = _bm.new()
rows = []
NW = 16
for j in range(NW + 1):
    tj = j / NW
    row = []
    for k in range(NPH):
        ph = 2 * math.pi * k / NPH
        h = -0.004 + (_hat_h(ph) + 0.004) * tj
        r = _wall_r(k, h)
        x, y = r * math.sin(ph), -r * math.cos(ph)
        h -= _crease(x, y) * _smf((tj - 0.85) / 0.15)
        row.append(b.verts.new(hw((x, y, h))))
    rows.append(row)
NCAP = 12
for j in range(1, NCAP):
    rho = math.cos(math.pi / 2 * j / NCAP)
    row = []
    for k in range(NPH):
        ph = 2 * math.pi * k / NPH
        r = _wall_r(k, _hat_h(ph)) * rho
        x, y = r * math.sin(ph), -r * math.cos(ph)
        h = _hat_h(ph) + 0.014 * (1 - rho * rho) ** 0.5 - _crease(x, y)
        row.append(b.verts.new(hw((x, y, h))))
    rows.append(row)
for j in range(len(rows) - 1):
    for k in range(NPH):
        b.faces.new((rows[j][k], rows[j][(k + 1) % NPH], rows[j + 1][(k + 1) % NPH], rows[j + 1][k]))
_ctop = b.verts.new(hw((0, 0, HAT_H + 0.014 - _crease(0, 0))))
for k in range(NPH): b.faces.new((rows[-1][k], rows[-1][(k + 1) % NPH], _ctop))
_bm.ops.recalc_face_normals(b, faces=b.faces)
o = obj_from_bm("hat_crown", b, HAT)
o.modifiers.new("thick", "SOLIDIFY").thickness = 0.003
for pg in o.data.polygons: pg.use_smooth = True
# the brim: an oval round the crown, sides rolled up, front and back dipping a touch, a rolled edge
_rx = max(abs(_rb[k] * math.sin(2 * math.pi * k / NPH)) for k in range(NPH))
_ryf = _rb[0]; _ryb = _rb[NPH // 2]
def _brim_out(ph):
    ry = (_ryf if math.cos(ph) > 0 else _ryb) + 0.1
    rx = _rx + 0.092
    return 1.0 / math.sqrt((math.sin(ph) / rx) ** 2 + (math.cos(ph) / ry) ** 2)
def _brim_z(ph, t):
    return 0.058 * t ** 2.2 * math.sin(ph) ** 2 - 0.012 * t ** 2 * math.cos(ph) ** 2
b = _bm.new(); rows = []
NB = 14
for j in range(NB + 1):
    t = j / NB
    row = []
    for k in range(NPH):
        ph = 2 * math.pi * k / NPH
        r = _lerp(_rb[k] - 0.004, _brim_out(ph), t)
        row.append(b.verts.new(hw((r * math.sin(ph), -r * math.cos(ph), _brim_z(ph, t)))))
    rows.append(row)
for j in range(NB):
    for k in range(NPH):
        b.faces.new((rows[j][k], rows[j][(k + 1) % NPH], rows[j + 1][(k + 1) % NPH], rows[j + 1][k]))
_bm.ops.recalc_face_normals(b, faces=b.faces)
o = obj_from_bm("hat_brim", b, HAT)
_sol = o.modifiers.new("thick", "SOLIDIFY"); _sol.thickness = 0.006; _sol.offset = 0.0
for pg in o.data.polygons: pg.use_smooth = True
# the brim's rolled edge: a tube round the rim
b = _bm.new(); rings = []
for k in range(NPH * 2):
    ph = math.pi * k / NPH
    r = _brim_out(ph) + 0.001
    c = Vector((r * math.sin(ph), -r * math.cos(ph), _brim_z(ph, 1.0)))
    out = Vector((math.sin(ph), -math.cos(ph), 0))
    rings.append([b.verts.new(hw(c + out * (0.0038 * math.cos(2 * math.pi * j / 8)) + Vector((0, 0, 0.0038 * math.sin(2 * math.pi * j / 8)))))
                  for j in range(8)])
for k in range(NPH * 2):
    for j in range(8):
        b.faces.new((rings[k][j], rings[k][(j + 1) % 8], rings[(k + 1) % (NPH * 2)][(j + 1) % 8], rings[(k + 1) % (NPH * 2)][j]))
_bm.ops.recalc_face_normals(b, faces=b.faces)
o = obj_from_bm("hat_brim_edge", b, HAT)
for pg in o.data.polygons: pg.use_smooth = True
# the band: six stripes up the foot of the crown, each a slightly raised strip
for i, pm in enumerate(PRIDE):
    b = _bm.new(); rows = []
    for e, (dh, dr) in enumerate(((0.0, 0.0008), (0.0025, 0.0022), (0.005, 0.0008))):
        h = 0.003 + i * 0.005 + dh
        rows.append([b.verts.new(hw(((_wall_r(k, h) + dr) * math.sin(2 * math.pi * k / NPH),
                                     -(_wall_r(k, h) + dr) * math.cos(2 * math.pi * k / NPH), h))) for k in range(NPH)])
    for j in range(2):
        for k in range(NPH):
            b.faces.new((rows[j][k], rows[j][(k + 1) % NPH], rows[j + 1][(k + 1) % NPH], rows[j + 1][k]))
    _bm.ops.recalc_face_normals(b, faces=b.faces)
    o = obj_from_bm("hat_band_%d" % i, b, pm)
    for pg in o.data.polygons: pg.use_smooth = True
# rhinestones round the front of the band
for k in range(7):
    ph = -0.9 + k * 0.3
    kk = int((ph / (2 * math.pi)) % 1.0 * NPH) % NPH
    r = _wall_r(kk, 0.018) + 0.004
    ico("hat_gem_%d" % k, TEETH, hw((r * math.sin(ph), -r * math.cos(ph), 0.018)), (0.0055, 0.0035, 0.0055), 2)
# the big pink feather, its quill tucked in the band on his left, sweeping up the crown and curling back over it
_pk = int(NPH * 0.27)
_pr = _wall_r(_pk, 0.02)
_pph = 2 * math.pi * _pk / NPH
def _pl(dr, dy, h):
    r = _pr + dr
    return tuple(hw((r * math.sin(_pph), -r * math.cos(_pph) + dy, h)))
# a curved quill with ~90 soft barbs each side, pink fading lighter to the tips, drooping as they go
_rach = _catmull([Vector(_pl(0.004, 0, 0.022)), Vector(_pl(0.014, 0.006, 0.08)), Vector(_pl(0.024, 0.02, 0.15)),
                  Vector(_pl(0.026, 0.055, 0.215)), Vector(_pl(0.012, 0.105, 0.26))], 40)
b = _bm.new()
_side = Vector((math.sin(_pph), -math.cos(_pph), 0)).normalized()          # out from the crown: the vane's face
lock(b, _rach, [_side] * len(_rach), 0.0022, 0.0022, lambda s: 1, sides=6, root_w=1.0)
for i in range(6, len(_rach) - 1):
    u = i / (len(_rach) - 1)
    t = (_rach[i + 1] - _rach[i - 1]).normalized()
    across = t.cross(_side).normalized()
    blen = 0.034 * math.sin(math.pi * min(1.0, (u - 0.12) / 0.9)) ** 0.7 + 0.006
    for sd in (1, -1):
        for j in range(2):
            p0 = _rach[i] + t * (0.0035 * j)
            d = (across * sd * 0.85 + t * 0.5).normalized()
            droop = _side * (0.004 + 0.003 * j) + Vector((0, 0, -0.006 - 0.004 * u))
            ctrl = [p0, p0 + d * blen * 0.45 + droop * 0.3, p0 + d * blen * 0.85 + droop * 0.8, p0 + d * blen + droop * 1.3]
            pts = _catmull(ctrl, 6)
            lock(b, pts, [_side] * 6, 0.0018, 0.0005, lambda s: 0 if s < 0.55 else 2, sides=4, root_w=1.0)
_bm.ops.recalc_face_normals(b, faces=b.faces)
plume = obj_from_bm("hat_plume", b, HAT)
plume.data.materials.append(LENS); plume.data.materials.append(TIPS_LT)
for pg in plume.data.polygons: pg.use_smooth = True
hat_pivot = hw((0, _ryb * 0.6, 0.0))                 # the hat bone's head: the back of the band (it hinges forward from here)
_hk = int(NPH * (1 - 0.11)) % NPH
HAT_BRIM_PT = hw((math.sin(2 * math.pi * _hk / NPH) * _brim_out(2 * math.pi * _hk / NPH) * 0.8,
                  -math.cos(2 * math.pi * _hk / NPH) * _brim_out(2 * math.pi * _hk / NPH) * 0.8, _brim_z(2 * math.pi * _hk / NPH, 0.8) - 0.01))
print("hat: crown ring rx %.3f ry front %.3f back %.3f, pivot %s" % (_rx, _ryf, _ryb, tuple(round(c, 3) for c in hat_pivot)))
_hb.free()

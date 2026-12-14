# jeff_head.py (v46): Jeff's high-quality head, exec'd into build_jeff.py's globals in place of the old icosphere
# head, nose, ears, eyes and lips (user: "Massively increase their quality ... Quality, and not smoothing, is the most
# important", "Hybrid Rig ... bones for jaw/tongue/eye arcs and 52 ARKit blend shapes").
# The skin starts from Blender Studio's CC0 "Head (Animation) - Realistic" (base/human_base_parts.blend, see
# base/extract_base.py): animation topology with loops round the eyes and mouth, separate upper and lower lips over a
# mouth bag (so the jaw bone really opens the mouth), ears and a neck. It is fitted to Jeff's landmarks (eyes z 1.832,
# lips z 1.716, lips' front y -0.125), then sculpted toward Jeff (a broader jaw and chin, a heavier brow, fuller lips),
# and its neck is drawn in onto the torso's neck rings below the jaw so its edge tucks under the traps.
# Also made here: eyeballs (CC0 sclera + iris, a dark pupil), real teeth and gums (CC0 "Jaw - Realistic", split into the
# upper set on the head and the lower set on the jaw bone) and a tongue for the tongue bones.
# Names the rest of the build relies on are kept: HEAD ("head"), face_y(), FACE_Y0, BLUSH_N, "teeth", "teeth_low",
# "tongue", eye_*/pupil_* (the iris is "pupil_"). Landmarks other code reads are exported as HQ (dict).
import bmesh as _bm
from mathutils import Vector as _V, Matrix as _M
from mathutils.bvhtree import BVHTree as _BVH
_BASE = os.path.join(JEFF_DIR, "base", "human_base_parts.blend")
with bpy.data.libraries.load(_BASE, link=False) as (_src, _dst):
    _dst.meshes = [n for n in _src.meshes]
_MESH = {m.name: m for m in _dst.meshes}

# ---- landmarks of the CC0 head (asset space, measured: see the probes in the v46 log) ----
_A = _MESH["head"]
_xs = [v.co.x for v in _A.vertices]
A_CX = (min(_xs) + max(_xs)) / 2
_sc = _MESH["eye_sclera"]
A_EYE = sum((v.co for v in _sc.vertices), _V()) / len(_sc.vertices)          # left eyeball centre
A_EYE_R = max((v.co - A_EYE).length for v in _sc.vertices)
A_MOUTH_Z, A_MOUTH_Y = 0.6943, -0.1515                                        # where the lips meet, on the midline
A_MOUTH_HW = 0.0215                                                           # corner to centre
# ---- the fit: Jeff's eyes at z 1.832 and lips at 1.716 (shades, lip sync anchors, MOUTH_C); his face is a touch longer
# than the realistic one (a heroic, stylised drag face), wide enough for his 0.26 m skull
J_EYE_Z, J_MOUTH_Z, J_MOUTH_Y = 1.832, 1.716, -0.126
SZ = (J_EYE_Z - J_MOUTH_Z) / (A_EYE.z - A_MOUTH_Z)
SX = SY = 1.47
def a2j(p):
    """asset -> Jeff (before the sculpt)"""
    return _V((SX * (p.x - A_CX), J_MOUTH_Y + SY * (p.y - A_MOUTH_Y), J_MOUTH_Z + SZ * (p.z - A_MOUTH_Z)))
HQ = {"eye_L": a2j(A_EYE), "eye_r": A_EYE_R * SX, "mouth": _V((0, J_MOUTH_Y, J_MOUTH_Z)), "mouth_hw": A_MOUTH_HW * SX}
HQ["eye_R"] = _V((-HQ["eye_L"].x, HQ["eye_L"].y, HQ["eye_L"].z))
print("HQ head fit: SZ %.3f SX %.3f eye %s r %.4f" % (SZ, SX, tuple(round(c, 4) for c in HQ["eye_L"]), HQ["eye_r"]))

def _sm(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def _bump(p, c, r):
    """1 at c, 0 beyond radius r (r a vector of radii): smooth"""
    d = _V(((p.x - c[0]) / r[0], (p.y - c[1]) / r[1], (p.z - c[2]) / r[2])).length
    return _sm(1 - d) if d < 1 else 0.0

def _sculpt(p):
    """Jeff's features over the realistic base (all offsets in metres, Jeff space)"""
    x, y, z = p
    ax = abs(x)
    d = _V()
    # a broader, squarer jaw and a stronger chin (the realistic base is narrow-jawed)
    jaw = _sm((J_MOUTH_Z - 0.005 - z) / 0.05) * _sm((z - 1.60) / 0.03)
    d.x += x * 0.10 * jaw * _sm((y + 0.02) / 0.08 + 0.5)
    d += _V((0, -0.006, -0.004)) * _bump(p, (0, -0.12, 1.66), (0.04, 0.05, 0.03))            # chin forward and down
    # brow ridge a little heavier, over the shades' top
    d.y -= 0.004 * _bump(p, (0, -0.11, 1.875), (0.09, 0.05, 0.022))
    # fuller lips (drag): the vermilion pushed forward and a touch taller
    lip = _bump(p, (0, J_MOUTH_Y, J_MOUTH_Z), (HQ["mouth_hw"] * 1.15, 0.03, 0.03))
    d.y -= 0.0045 * lip * (1 if y < J_MOUTH_Y + 0.012 else 0)
    d.z += (z - J_MOUTH_Z) * 0.18 * lip
    # cheekbones a touch higher and fuller
    for sx in (1, -1):
        d += _V((0.004 * sx, -0.003, 0.002)) * _bump(p, (0.07 * sx, -0.085, 1.79), (0.035, 0.04, 0.03))
    return p + d

# ---- the skin ----
_bmh = _bm.new(); _bmh.from_mesh(_A)
for v in _bmh.verts: v.co = _sculpt(a2j(v.co))
# the neck: below the jaw it is drawn in onto the torso's neck rings (+2 mm, so it covers them), fully by z 1.60;
# the bottom (1.555) tucks 2 mm under the traps and everything below is cut away
def _neck_target(p, out):
    a = math.atan2(p.y, p.x)
    rx = ring_at(TORSO, p.z, 1); rf, rb = ring_at(TORSO, p.z, 3), ring_at(TORSO, p.z, 4)
    ry = rb if math.sin(a) > 0 else rf
    k = math.cos(math.pi / TORSO_N)
    return _V((math.cos(a) * (rx * k + out), math.sin(a) * (ry * k + out), p.z))
for v in _bmh.verts:
    p = v.co
    top = 1.675 - 0.03 * _sm((-p.y - 0.0) / 0.08)           # the jaw's underside is lower at the front than the nape
    w = _sm((top - p.z) / (top - 1.60))
    if w > 0:
        out = 0.002 - 0.004 * _sm((1.575 - p.z) / 0.02)
        v.co = p.lerp(_neck_target(p, out), w)
_bm.ops.delete(_bmh, geom=[v for v in _bmh.verts if v.co.z < 1.555], context="VERTS")
_me = bpy.data.meshes.new("head"); _bmh.to_mesh(_me); _bmh.free()
HEAD = bpy.data.objects.new("head", _me); scn.collection.objects.link(HEAD)
_me.materials.append(SKIN)
for pg in _me.polygons: pg.use_smooth = True
# materials by region: lips (the vermilion, mask in Jeff space) and the inside of the mouth bag
_me.materials.append(LIPS); _me.materials.append(MOUTH)
def lip_mask(p):
    """1 on the vermilion: an upper lip with a cupid's bow over the parting, a fuller lower lip below it"""
    u = p.x / (HQ["mouth_hw"] * 1.02)
    if abs(u) >= 1: return 0.0
    dz = p.z - J_MOUTH_Z
    k = (1 - u * u) ** 0.6
    top = (0.0125 + 0.0018 * math.exp(-((abs(u) - 0.22) / 0.16) ** 2)) * k     # v46: no dip at the middle (it left two skin ticks)
    bot = 0.0175 * (1 - u * u) ** 0.5
    return 1.0 if -bot < dz < top else 0.0
_n_lip = _n_bag = 0
for pg in _me.polygons:
    c = pg.center
    inside = c.y > J_MOUTH_Y + 0.006 + 0.012 * (abs(c.x) / HQ["mouth_hw"]) ** 2 and abs(c.x) < HQ["mouth_hw"] * 1.3 \
        and abs(c.z - J_MOUTH_Z) < 0.04 and c.y < 0.0 and pg.normal.y > -0.25   # not the skin in the fold under the lip
    if inside: pg.material_index = 2; _n_bag += 1
    elif lip_mask(c) and pg.normal.y < 0.2: pg.material_index = 1; _n_lip += 1
# v49 (user: "Recheck all lip sync"): with the jaw open the back of the bag showed skin colour (its faces lie past y 0
# or more than 4 cm off the parting, outside the test above). Grow the bag over every face joined to it behind the lips,
# up to 8 cm off the parting: the bag meets the outside only through the lips, so the growth stops there
_ek = {}
for pg in _me.polygons:
    for ek in pg.edge_keys: _ek.setdefault(ek, []).append(pg.index)
_todo = [pg.index for pg in _me.polygons if pg.material_index == 2]
_grown = 0
from mathutils.bvhtree import BVHTree as _BVH
_bvh = _BVH.FromPolygons([v.co for v in _me.vertices], [tuple(pg.vertices) for pg in _me.polygons])
def _covered(q):                                       # something of the head in front of it: it is inside, not the face
    hit = _bvh.ray_cast(q.center + _V((0, -0.002, 0)), _V((0, -1, 0)), 0.25)
    return hit[0] is not None and hit[2] != q.index
while _todo:
    _pg = _me.polygons[_todo.pop()]
    for ek in _pg.edge_keys:
        for qi in _ek[ek]:
            q = _me.polygons[qi]
            if q.material_index != 0: continue
            c = q.center
            if c.y > J_MOUTH_Y + 0.004 and abs(c.z - J_MOUTH_Z) < 0.08 and abs(c.x) < HQ["mouth_hw"] * 2.2 and _covered(q):
                q.material_index = 2; _n_bag += 1; _grown += 1; _todo.append(qi)
print("HQ mouth bag grown by %d faces" % _grown)
print("HQ head: %d faces (%d lips, %d mouth bag), %d verts" % (len(_me.polygons), _n_lip, _n_bag, len(_me.vertices)))

def face_y(x, z):
    """y of the head's front surface at (x, z): parts sit on this"""
    ok, loc, _, _ = HEAD.ray_cast(_V((x, -0.5, z)), _V((0, 1, 0)))
    assert ok, "face ray missed at %.3f %.3f" % (x, z)
    return loc.y
FACE_Y0 = face_y(0.0, J_MOUTH_Z + 0.004)

# ---- eyes: the CC0 sclera and iris, uniform scale (round eyeballs), left and mirrored right; the iris is "pupil_"
EYE_W = mat("eye_white", "f4efe9", 0.25)
IRIS = mat("iris", "3d7fd6", 0.3)                    # bright blue under the heart shades
for s, sx in (("L", 1), ("R", -1)):
    for part, nm, m in (("eye_sclera", "eye_" + s, EYE_W), ("eye_iris", "pupil_" + s, IRIS)):
        me = _MESH[part].copy(); me.name = nm
        me.transform(_M.Translation(-A_EYE))
        me.transform(_M.Diagonal((SX * sx, SX, SX, 1.0)))
        me.transform(_M.Translation(HQ["eye_" + s]))
        if sx < 0: me.flip_normals()
        o = bpy.data.objects.new(nm, me); scn.collection.objects.link(o)
        me.materials.clear(); me.materials.append(m)
        for pg in me.polygons: pg.use_smooth = True
# a dark pupil disc on the iris's front (the CC0 iris is one flat-coloured cap)
for s in ("L", "R"):
    ir = bpy.data.objects["pupil_" + s].data
    fz = min(ir.vertices, key=lambda v: v.co.y)
    c = HQ["eye_" + s]; f = (fz.co - c).normalized()
    ico("pupildot_" + s, LASH, c + f * (HQ["eye_r"] * 1.0), (0.0042, 0.0042, 0.0042), 2)

# ---- teeth and gums: the CC0 dentition, set behind the lips; upper set "teeth" (head), lower "teeth_low" (jaw) ----
_jaw_parts = [m for n, m in _MESH.items() if n.startswith("jawpart_")]
_gum_src = _MESH["jawpart_00"]
_teeth_src = [m for m in _jaw_parts if m is not _gum_src]
_tz = [v.co.z for m in _teeth_src for v in m.vertices]
_tmid = sorted(sum(v.co.z for v in m.vertices) / len(m.vertices) for m in _teeth_src)
J_OCC = (_tmid[len(_tmid) // 2 - 1] + _tmid[len(_tmid) // 2]) / 2               # the bite plane between the two rows
_front = min(v.co.y for m in _teeth_src for v in m.vertices)
# the front incisors 3 mm behind the lips' parting, the bite plane 1.5 mm under it (the upper teeth show in a smile)
T_SHIFT = _V((0, (A_MOUTH_Y + 0.0045) - _front, (A_MOUTH_Z - 0.0012) - J_OCC))
TEETH_K = 0.97                                                                  # a hair smaller so the bag hides the gums
def _t2j(p):
    q = p + T_SHIFT
    c = _V((A_CX, A_MOUTH_Y, A_MOUTH_Z))
    return a2j(c + (q - c) * TEETH_K)
GUMS = mat("gums", "c9556b", 0.4)
_up, _lo = _bm.new(), _bm.new()
_tooth_pts = []
for m in _teeth_src:
    zc = sum(v.co.z for v in m.vertices) / len(m.vertices)
    tgt = _up if zc > J_OCC else _lo
    vm = {}
    for v in m.vertices:
        q = _t2j(v.co); vm[v.index] = tgt.verts.new(q); _tooth_pts.append((v.co.copy(), zc > J_OCC))
    for pg in m.polygons:
        f = tgt.faces.new([vm[i] for i in pg.vertices]); f.material_index = 0
# gums: the faces of the CC0 shell within 5 mm of a tooth (the palate and the outer shell go: the head's bag is the mouth)
from mathutils.kdtree import KDTree as _KD
_kd = _KD(len(_tooth_pts))
for i, (p, _) in enumerate(_tooth_pts): _kd.insert(p, i)
_kd.balance()
for tgt_up in (True, False):
    tgt = _up if tgt_up else _lo
    vm = {}
    for pg in _gum_src.polygons:
        c = pg.center
        hits = _kd.find_n(c, 3)
        if not hits or hits[0][2] > 0.005: continue
        if (sum(1 for h in hits if _tooth_pts[h[1]][1]) >= 2) != tgt_up: continue
        vs = []
        for i in pg.vertices:
            if i not in vm: vm[i] = tgt.verts.new(_t2j(_gum_src.vertices[i].co))
            vs.append(vm[i])
        try:
            f = tgt.faces.new(vs); f.material_index = 1
        except ValueError: pass
for nm, b in (("teeth", _up), ("teeth_low", _lo)):
    me = bpy.data.meshes.new(nm); b.to_mesh(me); b.free()
    o = bpy.data.objects.new(nm, me); scn.collection.objects.link(o)
    me.materials.append(TEETH); me.materials.append(GUMS)
    for pg in me.polygons: pg.use_smooth = True
    print("HQ %s: %d faces" % (nm, len(me.polygons)))

# ---- tongue: a rounded slab on the floor of the mouth, tip just behind the lower incisors; 4 rings per bone ----
_lo_teeth = bpy.data.objects["teeth_low"].data
_ty_front = min(v.co.y for v in _lo_teeth.vertices) + 0.010
_tz = J_MOUTH_Z - 0.010
HQ["tongue"] = [_V((0, _ty_front + 0.052, _tz - 0.004)), _V((0, _ty_front + 0.034, _tz - 0.001)),
                _V((0, _ty_front + 0.017, _tz)), _V((0, _ty_front, _tz - 0.001))]
def _tongue():
    b = _bm.new(); rings = []
    L = 0.056; N = 16; S = 14
    for i in range(N + 1):
        t = i / N
        y = _ty_front + L * (1 - t)
        w = 0.021 * (1 - 0.55 * t ** 3) * (0.85 + 0.15 * math.sin(math.pi * min(1, t * 1.6)))   # wide body, rounded tip
        h = 0.0085 * (1 - 0.6 * t ** 2)
        zc = _tz - 0.004 * (1 - t) ** 2
        ring = []
        for k in range(S):
            a = 2 * math.pi * k / S
            ca, sa = math.cos(a), math.sin(a)
            top = sa > 0
            groove = -0.0012 * math.exp(-(ca / 0.25) ** 2) if top else 0.0           # the median groove on top
            ring.append(b.verts.new((w * ca, y, zc + (h if top else h * 0.5) * sa + groove)))
        rings.append(ring)
    for i in range(N):
        for k in range(S):
            b.faces.new((rings[i][k], rings[i][(k + 1) % S], rings[i + 1][(k + 1) % S], rings[i + 1][k]))
    b.faces.new(list(reversed(rings[0])))
    tip = b.verts.new((0, _ty_front - 0.003, _tz - 0.0005))
    for k in range(S): b.faces.new((rings[-1][k], rings[-1][(k + 1) % S], tip))
    _bm.ops.recalc_face_normals(b, faces=b.faces)
    me = bpy.data.meshes.new("tongue"); b.to_mesh(me); b.free()
    o = bpy.data.objects.new("tongue", me); scn.collection.objects.link(o)
    me.materials.append(TONGUE)
    for pg in me.polygons: pg.use_smooth = True
_tongue()

# ---- blush discs, just under the cheek skin (the "blush" shape pushes them out) ----
BLUSH_N = {}
bpy.context.view_layer.update()
for s_, sx in (("L", 1), ("R", -1)):
    hit, loc, nrm, _ = HEAD.ray_cast(_V((0.058 * sx, -0.5, 1.772)), _V((0, 1, 0)))
    assert hit, "blush ray missed the head"
    o = ico("cheek_" + s_, BLUSH, loc + nrm * 0.0012, (0.019, 0.003, 0.012), 2)
    o.rotation_euler = (0, 0, math.atan2(nrm.x, -nrm.y))
    BLUSH_N["cheek_" + s_] = nrm.copy()

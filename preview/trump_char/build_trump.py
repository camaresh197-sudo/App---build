"""build_trump.py: high-poly (about 200k faces) Donald Trump character, headless Blender 5.3.

Concepts reused from the game's existing characters (tools/boss_jeff, tools/boss_starfish):
  * CC0 Blender Studio human base head/eyes/hand from tools/boss_jeff/base/human_base_parts.blend
  * analytic sculpt offsets over the base head (jeff_head.py pattern)
  * material palette + lofted suit/body helpers (build_jeff.py / build_patrick.py pattern)
  * ARKit-style expression blend shapes written through key_blocks after shape_key_add (docs/CHARACTER.md)
  * armature + skinned GLB export flags from blend_to_glb.py
Outputs: <out>/trump_character.blend, trump_character.glb, preview PNGs.

Run:
  blender --background --factory-startup --python build_trump.py -- <out_dir> [--render] [--no-keys]
"""
import bpy, bmesh, math, os, sys, time, json, struct
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(args[0]) if args and not args[0].startswith("--") else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d
HAS = lambda k: k in args
RENDER = HAS("--render")
NO_KEYS = HAS("--no-keys")
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
def log(*a): print("[%6.1fs]" % (time.time() - T0), *a, flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) if os.path.basename(os.path.dirname(os.path.abspath(__file__))) == "trump_char" else None
BASE_BLEND = r"C:\Users\Camden\Documents\Default Project\godot-build\tools\boss_jeff\base\human_base_parts.blend"

# ------------------------------------------------------------------ materials
MATS = {}
def mat(name, hexcol, rough=0.6, metal=0.0, spec=0.5):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    c = tuple((int(hexcol[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)) + (1.0,)
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    MATS[name] = m; return m

SKIN = mat("skin", "D6986A", 0.56)
SKIN_RUDDY = mat("skin_ruddy", "CC8959", 0.55)
SKIN_CREASE = mat("skin_crease", "C88C62", 0.64)
SKIN_SHADOW = mat("skin_shadow", "BF8766", 0.60)
SKIN_AGE = mat("skin_age_spot", "C98E66", 0.58)
LIPS = mat("lips", "BD8372", 0.50)
MOUTH_IN = mat("mouth_inner", "150A0B", 1.0)
TEETH = mat("teeth", "D8CDB6", 0.44)
TONGUE = mat("tongue", "8E4444", 0.6)
EYE_WHITE = mat("eye_sclera", "DAD4C8", 0.42)
EYE_IRIS = mat("eye_iris", "467097", 0.45)
EYE_IRIS_OUT = mat("eye_iris_outer", "28455C", 0.45)
PUPIL = mat("eye_pupil", "000000", 1.0)
EYE_LIGHT = mat("eye_catchlight", "FFFFFF", 0.1)
LASH = mat("lash", "2A1D14", 0.60)
NAIL = mat("nail", "E0BBA8", 0.38)

# crisp, non-cloudy eyes: matte pure-black pupils, satin irises/sclera, emissive white catchlight
for _m, _r, _s in [(PUPIL, 1.0, 0.0), (EYE_IRIS, 0.42, 0.25), (EYE_IRIS_OUT, 0.45, 0.22), (EYE_WHITE, 0.42, 0.22), (LASH, 0.85, 0.04)]:
    _b = _m.node_tree.nodes["Principled BSDF"]
    _b.inputs["Roughness"].default_value = _r
    for _key in ("Specular IOR Level", "Specular"):
        if _key in _b.inputs:
            try: _b.inputs[_key].default_value = _s
            except Exception: pass
_b = EYE_LIGHT.node_tree.nodes["Principled BSDF"]
for _key, _val in (("Emission Color", (1, 1, 1, 1)), ("Emission Strength", 1.4)):
    if _key in _b.inputs:
        try: _b.inputs[_key].default_value = _val
        except Exception: pass
HAIR_A = mat("hair", "C8AD82", 0.76)
HAIR_HI = mat("hair_highlight", "DDD0AC", 0.72)
HAIR_SH = mat("hair_shadow", "A98F6A", 0.80)
BROW = mat("eyebrow", "8E7A5C", 0.72)
BROW_HI = mat("eyebrow_light", "9C8763", 0.72)
SUIT = mat("suit_navy", "14263F", 0.72)
SUIT_HI = mat("suit_lapel", "213A5D", 0.68)
SHIRT = mat("shirt_white", "F3F1EA", 0.62)
TIE = mat("tie_red", "B20E2B", 0.50)
TIE_SH = mat("tie_shadow", "8C0B22", 0.55)
SHOE = mat("shoe_black", "121212", 0.25)
SOLE = mat("shoe_sole", "0A0A0A", 0.7)
PIN_GOLD = mat("pin_gold", "C9A227", 0.3, 0.85)
PIN_RED = mat("pin_red", "B22234", 0.4)
PIN_WHITE = mat("pin_white", "F5F5F5", 0.4)
PIN_BLUE = mat("pin_blue", "3C3B6E", 0.4)

# ------------------------------------------------------------------ small mesh helpers
def link(ob):
    scn.collection.objects.link(ob); return ob

def smooth(ob):
    for p in ob.data.polygons: p.use_smooth = True
    return ob

def apply_mod(ob, mod):
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects: o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)

def subsurf(ob, levels=1, apply=True):
    m = ob.modifiers.new("subsurf", "SUBSURF"); m.levels = levels; m.render_levels = levels
    m.subdivision_type = "CATMULL_CLARK"
    if apply: apply_mod(ob, m)
    return ob

def bm_object(name, bm, mat_=None, smooth_=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); link(ob)
    if mat_: me.materials.append(mat_)
    if smooth_:
        for p in me.polygons: p.use_smooth = True
    return ob

def sm(a):
    a = np.clip(a, 0.0, 1.0); return a * a * (3 - 2 * a)

def bump(P, c, r):
    d = np.sqrt(((P - np.array(c)) / np.array(r)) ** 2).sum(-1)
    return sm(1.0 - d)

def ellip_loft(name, rings, seg=64, mat_=None, cap=True, subdiv=0):
    """rings: list of (z, rx, ry, cx, cy) or (z, rx, ry) centered x=0,y=0"""
    bm = bmesh.new(); rows = []
    for r in rings:
        if len(r) == 3: z, rx, ry = r; cx = cy = 0.0
        else: z, rx, ry, cx, cy = r
        row = [bm.verts.new((cx + math.cos(a) * rx, cy + math.sin(a) * ry, z)) for a in [2 * math.pi * k / seg for k in range(seg)]]
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    if cap:
        bm.faces.new(list(reversed(rows[0]))); bm.faces.new(rows[-1])
    ob = bm_object(name, bm, mat_)
    if subdiv: subsurf(ob, subdiv)
    return ob

def tube_loft(name, pts, radii, seg=36, mat_=None, subdiv=0, cap=True, rscale=(1.0, 1.0)):
    P = [Vector(p) for p in pts]; n = len(P); bm = bmesh.new(); rows = []
    for i, p in enumerate(P):
        if i == 0: T = P[1] - P[0]
        elif i == n - 1: T = P[-1] - P[-2]
        else: T = P[i + 1] - P[i - 1]
        T.normalize()
        ref = Vector((0, 1, 0))
        if abs(T.dot(ref)) > 0.93: ref = Vector((1, 0, 0))
        S = T.cross(ref).normalized(); B = T.cross(S).normalized()
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        row = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            off = S * (math.cos(a) * r * rscale[0]) + B * (math.sin(a) * r * rscale[1])
            row.append(bm.verts.new(p + off))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    if cap:
        bm.faces.new(list(reversed(rows[0]))); bm.faces.new(rows[-1])
    ob = bm_object(name, bm, mat_)
    if subdiv: subsurf(ob, subdiv)
    return ob

def grid_surface(name, fn, nu, nv, mat_=None, subdiv=0, close_u=False, uvfn=None):
    """fn(u,v) -> (x,y,z) over u,v in [0,1]; quads."""
    bm = bmesh.new(); rws = []
    for j in range(nv + 1):
        v = j / nv; row = []
        for i in range(nu if close_u else nu + 1):
            u = i / nu
            row.append(bm.verts.new(fn(u, v)))
        rws.append(row)
    cols = len(rws[0])
    for j in range(nv):
        for i in range(nu if close_u else nu):
            a = rws[j][i]; b = rws[j][(i + 1) % cols]; c = rws[j + 1][(i + 1) % cols]; d = rws[j + 1][i]
            try: bm.faces.new((a, b, c, d))
            except ValueError: pass
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.co.length > 0 and False], dist=1e-6)  # no-op placeholder
    ob = bm_object(name, bm, mat_)
    if subdiv: subsurf(ob, subdiv)
    return ob

def join_objects(objs, name):
    for o in bpy.context.selected_objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = name; ob.data.name = name
    return ob

# ------------------------------------------------------------------ head base import + transform
with bpy.data.libraries.load(BASE_BLEND, link=False) as (src, dst):
    dst.meshes = [n for n in src.meshes if n in ("head", "eye_sclera", "eye_iris", "hand") or n.startswith("jawpart_")]
BASE = {m.name: m for m in dst.meshes if m is not None}
log("base meshes", {k: len(v.vertices) for k, v in BASE.items() if not k.startswith("jawpart")})
head_me = BASE["head"]
N0 = len(head_me.vertices)
co = np.empty(N0 * 3); head_me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
CX = (co[:, 0].min() + co[:, 0].max()) / 2
A_MOUTH_Y, A_MOUTH_Z = -0.1515, 0.6943
S = 1.11
M_Y, M_Z = -0.125, 1.705
W_M = 0.0320
def a2t(co_):
    q = np.empty_like(co_)
    q[:, 0] = (co_[:, 0] - CX) * S
    q[:, 1] = (co_[:, 1] - A_MOUTH_Y) * S + M_Y
    q[:, 2] = (co_[:, 2] - A_MOUTH_Z) * S + M_Z
    return q
P0 = a2t(co)

# landmarks from base eye
esc = np.array([tuple(v.co) for v in BASE["eye_sclera"].vertices]); E0 = a2t(esc.mean(0)[None, :])[0]
E_L = np.array([E0[0], E0[1], E0[2]]); E_R = np.array([-E0[0], E0[1], E0[2]])
M = np.array([0.0, M_Y, M_Z])
log("landmarks eyeL", E_L.round(3), "mouth", M)
ex, ey, ez = float(E_L[0]), float(E_L[1]), float(E_L[2])

# ------------------------------------------------------------------ head: dense sculpt pipeline
# base CC0 head imported above (P0/base mesh). Catmull-Clark once on the clean base -> 51,776 quads; then every
# sculpt pass is sampled ON this dense mesh (so the analytic features actually exist in the geometry), with the
# front face locally refined once more before the fine pass (wrinkles, folds, bags, lips, pores).
head = link(bpy.data.objects.new("TrumpHead", head_me))
head_me.vertices.foreach_set("co", P0.astype(np.float32).ravel()); head_me.update()
subsurf(head, 1)

def _getv(ob):
    n = len(ob.data.vertices); a = np.empty(n * 3); ob.data.vertices.foreach_get("co", a); return a.reshape(-1, 3)

def _setv(ob, P):
    ob.data.vertices.foreach_set("co", np.ascontiguousarray(P, dtype=np.float64).ravel()); ob.data.update()

def g2(X, Z, cx, cz, sx, sz):
    return np.exp(-((X - cx) / sx) ** 2 - ((Z - cz) / sz) ** 2)

def g3(X, Y, Z, c, s):
    return np.exp(-(((X - c[0]) / s[0]) ** 2 + ((Y - c[1]) / s[1]) ** 2 + ((Z - c[2]) / s[2]) ** 2))

def mline(X, Z, pts, sig):
    """symmetric polyline distance weight in the X-Z plane (pts given in +x half-plane)."""
    ax = np.abs(X); d = np.full(len(X), 1e9)
    for (p, q_) in zip(pts[:-1], pts[1:]):
        dx_, dz_ = q_[0] - p[0], q_[1] - p[1]
        t = np.clip(((ax - p[0]) * dx_ + (Z - p[1]) * dz_) / (dx_ * dx_ + dz_ * dz_ + 1e-12), 0, 1)
        d = np.minimum(d, np.hypot(ax - (p[0] + t * dx_), Z - (p[1] + t * dz_)))
    return np.exp(-(d / sig) ** 2)

def mdist(X, Z, pts):
    ax = np.abs(X); d = np.full(len(X), 1e9)
    for (p, q_) in zip(pts[:-1], pts[1:]):
        dx_, dz_ = q_[0] - p[0], q_[1] - p[1]
        t = np.clip(((ax - p[0]) * dx_ + (Z - p[1]) * dz_) / (dx_ * dx_ + dz_ * dz_ + 1e-12), 0, 1)
        d = np.minimum(d, np.hypot(ax - (p[0] + t * dx_), Z - (p[1] + t * dz_)))
    return d

# real-Trump front midline profile targets (z -> y of the frontmost skin), tuned against 2025/2026 reference photos
PROFILE_Z = np.array([1.548, 1.560, 1.575, 1.590, 1.604, 1.616, 1.626, 1.634, 1.642, 1.650, 1.658, 1.667, 1.676, 1.684, 1.690, 1.696, 1.700, 1.705, 1.710, 1.714, 1.719, 1.724, 1.729, 1.734, 1.739, 1.745, 1.752, 1.760, 1.768, 1.776, 1.785, 1.794, 1.802, 1.810, 1.820, 1.834, 1.850, 1.866, 1.882, 1.897, 1.908])
PROFILE_Y = np.array([-0.030, -0.044, -0.056, -0.062, -0.064, -0.067, -0.074, -0.092, -0.114, -0.130, -0.138, -0.138, -0.136, -0.136, -0.139, -0.144, -0.146, -0.142, -0.146, -0.143, -0.138, -0.134, -0.138, -0.148, -0.157, -0.158, -0.152, -0.144, -0.136, -0.130, -0.126, -0.123, -0.127, -0.130, -0.128, -0.122, -0.115, -0.106, -0.091, -0.070, -0.045])

NL_FOLD = [(0.0235, 1.7295), (0.0275, 1.7200), (0.0320, 1.7100), (0.0368, 1.7000), (0.0406, 1.6890), (0.0436, 1.6780), (0.0458, 1.6670)]
ML_FOLD = [(0.0312, 1.7005), (0.0345, 1.6920), (0.0385, 1.6800), (0.0420, 1.6660), (0.0452, 1.6520), (0.0470, 1.6400)]
ALAR_CREASE = [(0.0262, 1.7340), (0.0276, 1.7260), (0.0264, 1.7185), (0.0225, 1.7148)]
TEAR_ARC = [(0.0200, 1.7725), (0.0238, 1.7645), (0.0300, 1.7580), (0.0370, 1.7560), (0.0445, 1.7600), (0.0505, 1.7685)]
LID_LOW = [(0.0258, 1.7788), (0.0300, 1.7752), (0.0360, 1.7738), (0.0420, 1.7754), (0.0472, 1.7798)]
LID_UP = [(0.0258, 1.7872), (0.0300, 1.7918), (0.0360, 1.7936), (0.0420, 1.7928), (0.0474, 1.7886)]
CROW = [(40.0, 0.0115, 0.00095), (20.0, 0.0150, 0.00105), (0.0, 0.0140, 0.00095), (-21.0, 0.0110, 0.00080)]

def _forehead_lines(X, Z):
    """returns list of (zline, depth, width) for the wavy frontalis furrows (shared by sculpt + material)."""
    out = []
    for zc, amp, dep, wid, ph in ((1.8262, 0.0013, 0.00055, 0.00135, 0.3), (1.8392, 0.0015, 0.00068, 0.00145, 1.7),
                                  (1.8520, 0.0015, 0.00060, 0.00140, 2.9), (1.8642, 0.0012, 0.00036, 0.00128, 0.9)):
        arc = 0.0030 * np.exp(-(X / 0.034) ** 2)
        wav = amp * np.sin(X * 52.0 + ph) * (0.6 + 0.4 * np.cos(X * 21.0 + ph * 1.3))
        out.append((zc + arc + wav, dep, wid))
    return out

def _mouth_zc(x):
    """mouth-line center height across the mouth (corners droop slightly)."""
    t = np.clip(np.abs(x) / 0.0300, 0.0, 1.0)
    return M_Z + 0.0007 - 0.0007 * t ** 2.2

def sculpt_macro(P):
    X, Y, Z = P[:, 0].copy(), P[:, 1].copy(), P[:, 2].copy()
    ax = np.abs(X); sx = np.sign(X)
    # ---- 1) profile targeting on the front midline
    mid = ax < 0.007
    zs = np.arange(1.555, 1.900, 0.004); yb = []
    for z in zs:
        sel = Y[mid & (np.abs(Z - z) < 0.006)]
        yb.append(sel.min() if len(sel) else np.nan)
    yb = np.array(yb); ok = ~np.isnan(yb); yb = np.interp(zs, zs[ok], yb[ok])
    dy_mid = np.interp(Z, PROFILE_Z, PROFILE_Y) - np.interp(Z, zs, yb)
    wz = np.interp(Z, [1.60, 1.66, 1.712, 1.726, 1.748, 1.800, 1.812, 1.85, 1.91],
                   [0.048, 0.046, 0.040, 0.028, 0.0205, 0.021, 0.050, 0.056, 0.050])
    wprof = np.exp(-(X / wz) ** 2) * sm((0.005 - Y) / 0.05) * sm((Z - 1.540) / 0.02) * sm((1.912 - Z) / 0.01)
    dY = dy_mid * wprof
    # ---- 2) lateral macro: heavy lower face / jowls / broad cranium / thick neck
    wj = sm((1.765 - Z) / 0.045) * sm((Z - 1.585) / 0.050) * sm((0.060 - Y) / 0.070) * sm((ax - 0.024) / 0.036)
    fx = 1.0 + 0.215 * wj
    wc = sm((Z - 1.790) / 0.045) * (0.35 + 0.65 * sm((0.060 - Y) / 0.080)) * sm((ax - 0.024) / 0.036)
    fx += 0.068 * wc
    wn = sm((1.652 - Z) / 0.035) * sm((Z - 1.545) / 0.035)
    fx += 0.10 * wn * (0.40 + 0.60 * sm((ax - 0.012) / 0.030))
    Xn = X * fx
    dX = np.zeros_like(X); dZ = np.zeros_like(X)
    wf = sm((-0.010 - Y) / 0.045)          # front-face weight
    # ---- 3) brow ridge / orbit / eyelids / bags   (ax + Z symmetric, front face)
    b = g2(ax, Z, 0.030, 1.8080, 0.024, 0.0105) * wf
    dY -= 0.0052 * b; dZ -= 0.0012 * b
    b = g2(ax, Z, 0.019, 1.8025, 0.011, 0.0095) * wf
    dY -= 0.0024 * b; dZ -= 0.0008 * b
    b = g2(ax, Z, 0.064, 1.800, 0.012, 0.016) * wf
    dY -= 0.0018 * b
    b = g2(ax, Z, 0.036, 1.8002, 0.019, 0.0052) * wf            # soft upper lid sulcus
    dY += 0.0010 * b
    b = g2(ax, Z, ex + 0.0005, 1.7900, 0.0125, 0.0030) * wf     # open, bright readable eye: lift the upper lid margin
    dZ += 0.0034 * b; dY -= 0.0006 * b
    b = g2(ax, Z, ex, 1.7992, 0.019, 0.0040) * wf               # gentle fold above the lid
    dY -= 0.0013 * b
    b = g2(ax, Z, ex, 1.7752, 0.015, 0.0028) * wf               # lower lid roll
    dY -= 0.0014 * b
    b = g2(ax, Z, ex + 0.002, 1.7595, 0.0210, 0.0062) * wf      # soft under-eye bag
    dY -= 0.0036 * b; dZ -= 0.0006 * b
    # ---- 4) nose: wings, alar crease, nostrils, tip
    b = g2(ax, Z, 0.0198, 1.7212, 0.0088, 0.0080) * wf
    dY -= 0.0048 * b; dX += sx * 0.0036 * b
    dY += 0.0017 * mline(X, Z, ALAR_CREASE, 0.0024) * wf
    b = g2(ax, Z, 0.0108, 1.7180, 0.0033, 0.0019) * wf          # nostril recess
    dY += 0.0017 * b; dZ += 0.0004 * b
    b = g2(ax, Z, 0.0, 1.7385, 0.0125, 0.0075) * wf             # bulbous tip
    dY -= 0.0013 * b
    b = g2(ax, Z, 0.0118, 1.7355, 0.0032, 0.0045) * wf          # tip lobe creases
    dY += 0.0011 * b
    b = g2(ax, Z, 0.0, 1.764, 0.0085, 0.020) * wf               # dorsum
    dY -= 0.0007 * b
    # ---- 5) cheeks, nasolabial fold, marionette line
    b = g2(ax, Z, 0.052, 1.746, 0.022, 0.018) * wf
    dY -= 0.0032 * b; dX += sx * 0.0026 * b
    b = g2(ax, Z, 0.056, 1.703, 0.026, 0.027) * wf              # full buccal / lower-cheek mass
    dY -= 0.0030 * b; dX += sx * 0.0046 * b
    b = g2(ax, Z, 0.068, 1.752, 0.018, 0.024) * wf              # full outer cheek / temple
    dY -= 0.0013 * b; dX += sx * 0.0028 * b
    dY += 0.0010 * mline(X, Z, NL_FOLD, 0.0034) * wf
    NL_OUT = [(p[0] + 0.0105, p[1] + 0.0045) for p in NL_FOLD]
    dY -= 0.0005 * mline(X, Z, NL_OUT, 0.0105) * wf
    dY += 0.00065 * mline(X, Z, ML_FOLD, 0.0030) * wf * (1.0 - sm((1.664 - Z) / 0.020))
    # ---- 6) mouth region: corners droop, muzzle, philtrum, lower lip
    b = g2(ax, Z, 0.0320, 1.7002, 0.0054, 0.0052) * wf
    dY += 0.0013 * b; dZ += 0.0002 * b
    b = g2(X, Z, 0.0, 1.7138, 0.026, 0.0090) * wf               # fuller, smoother upper lip mound
    dY -= 0.0017 * b
    b = g2(X, Z, 0.0, 1.7212, 0.0030, 0.0056) * wf
    dY += 0.0016 * b
    b = g2(ax, Z, 0.0058, 1.7202, 0.0020, 0.0062) * wf
    dY -= 0.0007 * b
    b = g2(ax, Z, 0.0, 1.6975, 0.019, 0.0058) * wf
    dY -= 0.0012 * b
    # ---- 7) chin pad, cleft, pre-jowl groove
    b = g2(ax, Z, 0.0, 1.6640, 0.030, 0.0125) * wf
    dY -= 0.0024 * b; dZ -= 0.0010 * b
    b = g2(X, Z, 0.0, 1.6670, 0.0045, 0.0075) * wf
    dY += 0.0018 * b
    dY += 0.0012 * mline(X, Z, [(0.0240, 1.6420), (0.0285, 1.6520), (0.0320, 1.6630), (0.0335, 1.6740)], 0.0035) * wf
    # ---- 8) jowls, jaw corners, double chin / wattle (3D on base coords)
    b = g3(X, Y, Z, (0.070, -0.078, 1.652), (0.030, 0.038, 0.032))
    dX += sx * 0.0100 * b; dZ -= 0.0095 * b; dY -= 0.0036 * b
    b = g3(X, Y, Z, (0.082, -0.045, 1.640), (0.024, 0.032, 0.028))
    dX += sx * 0.0058 * b; dZ -= 0.0050 * b; dY -= 0.0018 * b
    b = g3(X, Y, Z, (0.082, -0.012, 1.670), (0.028, 0.034, 0.028))
    dX += sx * 0.0056 * b
    b = g3(X, Y, Z, (0.074, -0.024, 1.654), (0.026, 0.038, 0.028))
    dX += sx * 0.0080 * b; dZ -= 0.0035 * b
    b = g3(X, Y, Z, (0.0, -0.056, 1.618), (0.058, 0.046, 0.028))
    dZ -= 0.0110 * b; dY -= 0.0018 * b
    b = g3(X, Y, Z, (0.0, -0.060, 1.594), (0.054, 0.044, 0.028))
    dZ -= 0.0090 * b; dY -= 0.0012 * b
    b = g3(X, Y, Z, (0.0, -0.060, 1.568), (0.050, 0.040, 0.026))
    dZ -= 0.0040 * b; dY -= 0.0006 * b
    b = g3(X, Y, Z, (0.0, -0.045, 1.618), (0.078, 0.048, 0.034))
    dX += sx * 0.004 * b * sm((ax - 0.015) / 0.03)
    # ---- 9) ears: longer lobes, slightly more protrusion, thicker helix
    b = g3(X, Y, Z, (0.086, -0.014, 1.734), (0.010, 0.012, 0.013))
    dX += sx * 0.0026 * b; dZ -= 0.0030 * b
    b = g3(X, Y, Z, (0.089, -0.006, 1.812), (0.011, 0.020, 0.009))
    dX += sx * 0.0022 * b
    b = g3(X, Y, Z, (0.088, 0.000, 1.775), (0.014, 0.024, 0.036)) * sm((ax - 0.078) / 0.008)
    dX += sx * 0.0030 * b
    return np.stack([Xn + dX, Y + dY, Z + dZ], axis=1)

P = _getv(head)
P = sculpt_macro(P)
_setv(head, P)
log("macro sculpt done; bounds", P.min(0).round(3), P.max(0).round(3))

# adaptive local refinement: split the coarse (>=1.8 mm) quads of the face zone once, leaving the already-dense
# eye / mouth / lid topology alone. Forehead/cheeks/chin/nose get ~1.0-1.3 mm sampling for the fine sculpt pass.
_bm = bmesh.new(); _bm.from_mesh(head.data); _bm.faces.ensure_lookup_table()
_sel = []
for f in _bm.faces:
    c_ = f.calc_center_median()
    if abs(c_.x) < 0.080 and 1.628 < c_.z < 1.892 and c_.y < -0.042 and f.normal.y < 0.60 and f.calc_area() > 3.2e-6:
        _sel.append(f)
_edges = set()
for f in _sel:
    for e in f.edges: _edges.add(e)
bmesh.ops.subdivide_edges(_bm, edges=list(_edges), cuts=1, use_grid_fill=True)
_bm.to_mesh(head.data); _bm.free(); head.data.update()
log("adaptive face subdiv faces", len(_sel), "-> head faces", len(head.data.polygons), "verts", len(head.data.vertices))

def sculpt_fine(P):
    X, Y, Z = P[:, 0].copy(), P[:, 1].copy(), P[:, 2].copy()
    ax = np.abs(X); sx = np.sign(X)
    dY = np.zeros_like(X); dZ = np.zeros_like(X); dX = np.zeros_like(X)
    wf = sm((-0.020 - Y) / 0.035)          # front skin only
    fw = sm((0.060 - ax) / 0.022) * wf
    # forehead furrows + ridges between them
    for zline, dep, wid in _forehead_lines(X, Z):
        g = np.exp(-((Z - zline) / wid) ** 2) * fw * sm((Z - 1.800) / 0.010)
        dY += dep * g
    for zc in (1.8326, 1.8456, 1.8582):
        arc = 0.0030 * np.exp(-(X / 0.034) ** 2)
        g = np.exp(-((Z - zc - arc) / 0.0024) ** 2) * fw
        dY -= 0.00010 * g
    for zc, xa, xb, dpp in ((1.8328, -0.042, 0.006, 0.00028), (1.8462, -0.006, 0.040, 0.00027), (1.8588, -0.034, 0.018, 0.00024), (1.8712, -0.026, 0.030, 0.00022)):
        arc_ = 0.0030 * np.exp(-(X / 0.034) ** 2)
        zl_ = zc + arc_ + 0.0009 * np.sin(X * 70.0 + zc * 40.0)
        g = np.exp(-((Z - zl_) / 0.0010) ** 2) * sm((xb - X) / 0.012) * sm((X - xa) / 0.012) * wf * sm((Z - 1.802) / 0.008)
        dY += dpp * g
    # glabella "11" furrows + nasal root crease
    for x0, tilt in ((0.0062, 0.0055), (-0.0062, -0.0055)):
        xl = x0 + tilt * (Z - 1.800) + 0.0005 * np.sin(Z * 380.0 + x0 * 900.0)
        g = np.exp(-((X - xl) / 0.00125) ** 2) * sm((Z - 1.7905) / 0.006) * sm((1.8170 - Z) / 0.006) * wf
        dY += 0.00078 * g
    g = np.exp(-((Z - (1.7932 + 0.0008 * np.cos(X * 190.0))) / 0.00135) ** 2) * sm((0.0170 - ax) / 0.006) * wf
    dY += 0.0006 * g
    # crow's feet
    for ang_deg, ln, dep in CROW:
        a_ = math.radians(ang_deg)
        p0x, p0z = ex + 0.0125, ez - 0.0005
        p1x, p1z = p0x + ln * math.cos(a_), p0z + ln * math.sin(a_)
        g, _d = mline_d(ax, Z, [(p0x, p0z), (p1x, p1z)], 0.00105)
        g *= sm((ax - (ex + 0.0120)) / 0.0035) * wf
        dY += 0.45 * dep * g
    # under-eye: tear trough, outer bag crease, lower lid crease, upper lid crease
    dY += 0.0007 * mline(X, Z, TEAR_ARC, 0.0013) * wf
    dY += 0.00045 * mline(X, Z, [(0.0295, 1.7518), (0.0390, 1.7492), (0.0490, 1.7545)], 0.0012) * wf
    dY += 0.00040 * mline(X, Z, LID_LOW, 0.0010) * wf
    # nasolabial + marionette sharp grooves
    dY += 0.00058 * mline(X, Z, NL_FOLD, 0.0017) * wf
    dY += 0.00048 * mline(X, Z, ML_FOLD, 0.0016) * wf * (1.0 - sm((1.664 - Z) / 0.018))
    dY += 0.00048 * mline(X, Z, [(0.0335, 1.7025), (0.0360, 1.6995), (0.0378, 1.6958)], 0.0014) * wf
    # chin crease / mentalis
    dY += 0.0005 * mline(X, Z, [(0.0, 1.6835), (0.010, 1.6848), (0.021, 1.6872)], 0.0016) * wf
    # lips: cupid's bow peaks + central dip + corner folds
    b = g2(ax, Z, 0.0058, 1.7124, 0.0038, 0.0028) * wf
    dY -= 0.0009 * b
    b = g2(X, Z, 0.0, 1.7126, 0.0030, 0.0022) * wf
    dY += 0.0007 * b
    b = g2(ax, Z, 0.0318, 1.7035, 0.0022, 0.0055) * wf
    dY += 0.0006 * b
    # neck creases + platysma bands
    g = np.exp(-((Z - (1.5900 + 0.0020 * np.sin(X * 120.0) + 0.020 * ax)) / 0.0024) ** 2) * sm((0.052 - ax) / 0.022) * sm((0.000 - Y) / 0.03) * sm((Z - 1.560) / 0.010)
    dY += 0.0016 * g
    g = np.exp(-((Z - (1.5720 + 0.0016 * np.sin(X * 140.0 + 1.0))) / 0.0022) ** 2) * sm((0.045 - ax) / 0.022) * sm((0.000 - Y) / 0.03) * sm((Z - 1.548) / 0.010)
    dY += 0.0009 * g
    b = np.exp(-((ax - 0.017) / 0.0045) ** 2) * sm((Z - 1.545) / 0.015) * sm((1.596 - Z) / 0.015) * sm((0.005 - Y) / 0.04)
    dY -= 0.0012 * b
    # aged leathery micro-relief
    tn = (np.sin(X * 1900.0 + 1.3 * np.sin(Z * 1400.0)) + np.sin(Z * 2300.0 + 0.9 * np.sin(X * 1700.0 + 2.0)) +
          0.6 * np.sin((X * 0.7 + Z) * 3100.0 + 0.5)) / 2.6
    amp = 0.00009 * wf * sm((0.078 - ax) / 0.02) * sm((Z - 1.600) / 0.03) * sm((1.885 - Z) / 0.02)
    dY += amp * tn
    # a few small skin bumps
    for (bx, bz, br, bh) in [(0.047, 1.836, 0.0022, 0.0009), (-0.031, 1.845, 0.0018, 0.0007), (0.062, 1.742, 0.0022, 0.0008),
                             (-0.041, 1.866, 0.0020, 0.0008), (0.012, 1.780, 0.0016, 0.0006)]:
        dY -= bh * g2(X, Z, bx, bz, br, br) * wf
    # submental soft tissue sag on the refined mesh (smooth out any saddle under the chin)
    return np.stack([X + dX, Y + dY, Z + dZ], axis=1)

def mline_d(ax, Z, pts, sig):
    """one-sided (positive x) polyline groove weight, returns (weight, dist) with axis coords ax."""
    d = np.full(len(ax), 1e9)
    for (p, q_) in zip(pts[:-1], pts[1:]):
        dx_, dz_ = q_[0] - p[0], q_[1] - p[1]
        t = np.clip(((ax - p[0]) * dx_ + (Z - p[1]) * dz_) / (dx_ * dx_ + dz_ * dz_ + 1e-12), 0, 1)
        d = np.minimum(d, np.hypot(ax - (p[0] + t * dx_), Z - (p[1] + t * dz_)))
    return np.exp(-(d / sig) ** 2), d

P = _getv(head)
P = sculpt_fine(P)
_setv(head, P)
log("fine sculpt done; head faces", len(head.data.polygons), "verts", len(head.data.vertices))

# real mouth opening: remove the front lip faces inside a lens-shaped parting slit
def _slit_h(cx):
    u_ = cx / 0.0288
    return 0.00110 * (1.0 - u_ * u_) ** 0.62 if abs(u_) < 1.0 else 0.0

def _in_slit(c):
    if c.y > -0.09 or abs(c.x) > 0.0288: return False
    zc_ = _mouth_zc(c.x)
    return abs(c.z - zc_) < _slit_h(c.x) + 0.00105

_bm = bmesh.new(); _bm.from_mesh(head.data)
_del = [f for f in _bm.faces if _in_slit(f.calc_center_median())]
bmesh.ops.delete(_bm, geom=_del, context="FACES")
_bm.edges.ensure_lookup_table()
_bnd = set()
for e_ in _bm.edges:
    if e_.is_boundary:
        for v_ in e_.verts: _bnd.add(v_)
for v_ in _bnd:
    c_ = v_.co
    if c_.y < -0.095 and abs(c_.x) < 0.0292 and abs(c_.z - M_Z) < 0.012:
        zc_ = _mouth_zc(c_.x)
        h_ = _slit_h(c_.x); side_ = 1.0 if c_.z >= zc_ else -1.0
        c_.z = zc_ + side_ * h_
_bm.to_mesh(head.data); _bm.free(); head.data.update()
RIM_MASK = np.zeros(len(head.data.polygons), dtype=bool)
log("mouth slit faces removed", len(_del))

# ------------------------------------------------------------------ head materials + regions
for m in [SKIN, LIPS, MOUTH_IN, SKIN_RUDDY, SKIN_CREASE, SKIN_SHADOW, SKIN_AGE]:
    head.data.materials.append(m)
N = len(head.data.vertices)
P = _getv(head); P2 = P[:, :2].copy()
pc = np.empty(len(head.data.polygons) * 3); head.data.polygons.foreach_get("center", pc); C = pc.reshape(-1, 3)
pn = np.empty(len(head.data.polygons) * 3); head.data.polygons.foreach_get("normal", pn); NF = pn.reshape(-1, 3)
cx_ = C[:, 0]; cy_ = C[:, 1]; cz_ = C[:, 2]; axc = np.abs(cx_)
wM = 0.0320
u = np.clip(cx_ / (wM * 1.10), -1, 1); k = np.sqrt(np.clip(1 - u * u, 0, 1)); dz = cz_ - _mouth_zc(cx_)
# anatomical vermilion: thin upper lip with cupid's bow, fuller lower lip, tapered drooping corners
top_l = (0.0069 - 0.0009 * np.exp(-(u / 0.15) ** 2) + 0.0016 * np.exp(-((np.abs(u) - 0.28) / 0.26) ** 2)) * k ** 0.56
bot_l = 0.0098 * k ** 0.78
front_f = (cy_ < -0.070) & (NF[:, 1] < 0.55) & (axc < 0.0325) & (cy_ > -0.200)
lipmask = (dz > -bot_l) & (dz < top_l) & front_f & (k > 0.06)
lipmask[RIM_MASK] = False
# mouth bag interior: faces hidden behind the frontmost surface as seen from straight ahead, inside the mouth box
cand = (((cx_ / (wM * 0.88)) ** 2 + ((cz_ - M_Z) / 0.0225) ** 2 < 1.0) &
        (cy_ > -0.137) & (cy_ < -0.030))
inside = np.zeros(len(head.data.polygons), dtype=bool)
bvh2 = BVHTree.FromPolygons([tuple(v) for v in P], [tuple(p_.vertices) for p_ in head.data.polygons])
for fi in np.nonzero(cand)[0]:
    c0, c1, c2 = C[fi]
    hit = bvh2.ray_cast(Vector((c0, -0.35, c2)), Vector((0, 1, 0)), 1.5)
    if hit[0] is not None and hit[2] != fi and (c1 - hit[0][1]) > 0.0020:
        inside[fi] = True
idx = np.zeros(len(head.data.polygons), dtype=np.int32)
idx[lipmask & ~inside] = 1
idx[inside] = 2
idx[RIM_MASK] = 2
inside[RIM_MASK] = True
# age creases (thin darker lines sitting in the sculpted grooves)
crease = np.zeros(len(C), dtype=bool)
_frontc = (cy_ < -0.060) & (NF[:, 1] < 0.50)
for zline, dep, wid in _forehead_lines(cx_, cz_):
    crease |= (np.abs(cz_ - zline) < 0.00080) & (axc < 0.050) & _frontc & (cz_ > 1.806)
for x0, tilt in ((0.0062, 0.0055), (-0.0062, -0.0055)):
    xl = x0 + tilt * (cz_ - 1.800)
    crease |= (np.abs(cx_ - xl) < 0.00085) & (cz_ > 1.792) & (cz_ < 1.815) & _frontc
crease |= (np.abs(cz_ - 1.7932) < 0.00085) & (axc < 0.016) & _frontc
for ang_deg, ln, dep in CROW:
    a_ = math.radians(ang_deg)
    p0x, p0z = ex + 0.0125, ez - 0.0005
    p1x, p1z = p0x + ln * math.cos(a_), p0z + ln * math.sin(a_)
    g_, d_ = mline_d(axc, cz_, [(p0x, p0z), (p1x, p1z)], 0.0010)
    crease |= (g_ > 0.66) & (axc > ex + 0.0145) & _frontc
crease |= (mdist(cx_, cz_, NL_FOLD) < 0.00095) & _frontc & (cy_ < -0.075)
crease |= (mdist(cx_, cz_, ML_FOLD) < 0.00090) & _frontc & (cy_ < -0.075) & (cz_ > 1.6630 + 0.012 * np.clip((axc - 0.040) / 0.010, 0, 1))
crease |= (mdist(cx_, cz_, ALAR_CREASE) < 0.0009) & _frontc
g_neck = np.abs(cz_ - (1.5900 + 0.0020 * np.sin(cx_ * 120.0) + 0.020 * axc)) < 0.0010
crease |= g_neck & (axc < 0.048) & (cy_ < -0.02)
idx[crease & (idx == 0)] = 4
# ruddy sun-flushed zones: cheeks, nose, ears, neck
rud = (g2(axc, cz_, 0.050, 1.730, 0.026, 0.021) + 0.90 * g2(axc, cz_, 0.0, 1.738, 0.017, 0.014) +
       0.60 * g2(axc, cz_, 0.060, 1.700, 0.020, 0.024))
rud += 1.2 * ((axc > 0.081) & (cz_ > 1.728) & (cz_ < 1.822) & (cy_ > -0.052) & (cy_ < 0.040)).astype(float)
rud_n = 0.06 * np.sin(cx_ * 230.0 + cz_ * 150.0) * np.sin(cz_ * 280.0 - cx_ * 110.0 + 0.6)
idx[((rud + rud_n) > 0.60) & (idx == 0)] = 3
# dark under-eye circles / sockets + nostrils + mouth-corner shadow
sh_nos = g2(axc, cz_, 0.0108, 1.7188, 0.0027, 0.0012) * (cz_ < 1.7230)
shadow = (sh_nos > 0.50)
idx[shadow & (idx == 0)] = 5

# mottled sun-damaged skin: irregular slightly darker tan blotches on forehead / temples / cheeks
mott = (np.sin(cx_ * 380.0 + 1.9 * np.sin(cz_ * 260.0)) + np.sin(cz_ * 430.0 + 1.6 * np.sin(cx_ * 310.0 + 0.7)) +
        0.8 * np.sin((cx_ * 0.6 + cz_) * 360.0 + 0.5 * np.sin(cz_ * 240.0)))
mzone = ((cz_ > 1.812) & (cz_ < 1.862) & (axc < 0.052)) | ((axc > 0.036) & (axc < 0.072) & (cz_ > 1.698) & (cz_ < 1.768)) | \
        ((cz_ > 1.745) & (cz_ < 1.800) & (axc < 0.018))
spot = (mott > 1.35) & mzone & _frontc
idx[spot & (idx == 0)] = 6
head.data.polygons.foreach_set("material_index", idx)
log("head material regions lips", int((lipmask & ~inside).sum()), "mouth", int(inside.sum()), "ruddy", int((idx == 3).sum()),
    "crease", int((idx == 4).sum()), "shadow", int((idx == 5).sum()), "spots", int((idx == 6).sum()))

# ------------------------------------------------------------------ eyes, teeth, tongue
def _eye_cap(name, ec, rr, th0, th1, mat_, out=0.00028, rings=3, segs=40):
    # clean spherical-cap band hugging the front of the eyeball (th=0 at the pupil center, th in radians)
    bm = bmesh.new()
    def pt(th, ph):
        return (ec[0] + (rr[0] + out) * math.sin(th) * math.cos(ph),
                ec[1] - (rr[1] + out) * math.cos(th),
                ec[2] + (rr[2] + out) * math.sin(th) * math.sin(ph))
    rows = []
    if th0 <= 1e-6:
        cv = bm.verts.new(pt(0.0, 0.0))
        rows.append([cv])
        ths = [th1 * k / rings for k in range(1, rings + 1)]
        for th in ths:
            rows.append([bm.verts.new(pt(th, 2 * math.pi * i / segs)) for i in range(segs)])
        for i in range(segs):
            bm.faces.new((rows[0][0], rows[1][i], rows[1][(i + 1) % segs]))
        for a, b in zip(rows[1:], rows[2:]):
            for i in range(segs):
                bm.faces.new((a[i], b[i], b[(i + 1) % segs], a[(i + 1) % segs]))
    else:
        for k in range(rings + 1):
            th = th0 + (th1 - th0) * k / rings
            rows.append([bm.verts.new(pt(th, 2 * math.pi * i / segs)) for i in range(segs)])
        for a, b in zip(rows, rows[1:]):
            for i in range(segs):
                bm.faces.new((a[i], b[i], b[(i + 1) % segs], a[(i + 1) % segs]))
    bm.normal_update()
    for f in bm.faces:
        if f.normal.y > 0.0: f.normal_flip()
    ob = bm_object(name, bm, mat_)
    for p in ob.data.polygons: p.use_smooth = True
    return ob

def eye_objects(tag, side, excl):
    eye_center = a2t(np.array([tuple(v.co) for v in BASE["eye_sclera"].vertices]).mean(0)[None, :])[0]
    eye_center[0] *= side; excl.append(eye_center)
    out = []
    me = BASE["eye_sclera"].copy(); me.name = f"eye_white_{tag}"
    vv = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", vv); vv = vv.reshape(-1, 3)
    if side < 0: vv[:, 0] = 2 * CX - vv[:, 0]
    q = a2t(vv)
    me.vertices.foreach_set("co", q.ravel()); me.update()
    for p in me.polygons: p.use_smooth = True
    ob = link(bpy.data.objects.new(f"eye_white_{tag}", me)); me.materials.append(EYE_WHITE)
    out.append(ob)
    mn, mx = q.min(0), q.max(0); ec = (mn + mx) * 0.5; rr = (mx - mn) * 0.5
    r_avg = float((rr[0] + rr[2]) * 0.5)
    iris_r = min(0.0064, r_avg * 0.48, float(rr[0]) * 0.48, float(rr[2]) * 0.48)
    pupil_r = iris_r * 0.40
    th_iris = math.asin(iris_r / r_avg); th_pup = math.asin(pupil_r / r_avg)
    out.append(_eye_cap(f"eye_iris_outer_{tag}", ec, rr, th_iris * 0.80, th_iris, EYE_IRIS_OUT, out=0.00016, rings=2))
    out.append(_eye_cap(f"eye_iris_{tag}", ec, rr, th_pup, th_iris * 0.82, EYE_IRIS, out=0.00020, rings=3))
    out.append(_eye_cap(f"eye_pupil_{tag}", ec, rr, 0.0, th_pup, PUPIL, out=0.00026, rings=2))
    # catchlight glint upper-left of pupil
    gx = ec[0] - 0.0020; gz = ec[2] + 0.0024
    nx = (gx - ec[0]) / rr[0]; nz = (gz - ec[2]) / rr[2]
    ny = -math.sqrt(max(0.0, 1.0 - nx * nx - nz * nz))
    gc = np.array([gx + 0.0005 * nx, ec[1] + rr[1] * ny - 0.00048, gz + 0.0005 * nz])
    bm = bmesh.new(); rc = 0.00115
    vs = [bm.verts.new((gc[0] + math.cos(a) * rc, gc[1] - 0.0002, gc[2] + math.sin(a) * rc)) for a in [2 * math.pi * k / 14 for k in range(14)]]
    bm.faces.new(vs); ob = bm_object(f"eye_glint_{tag}", bm, EYE_LIGHT); out.append(ob)
    for o in out: o.name = o.name
    return out

eyes = []; ex_list = []
eyes += eye_objects("L", 1, ex_list); eyes += eye_objects("R", -1, ex_list)

# teeth rows: individual rounded teeth along the dental arch (bigger, slightly stronger arch so they read when singing)
def teeth_row(name, upper):
    bm = bmesh.new()
    widths = [0.0052, 0.0059, 0.0062, 0.0066, 0.0066, 0.0066, 0.0066, 0.0062, 0.0059, 0.0052]
    scl = 0.058 / sum(widths); widths = [w * scl for w in widths]
    x = -sum(widths) / 2
    for i, w in enumerate(widths):
        cx = x + w / 2; x += w
        u = cx / 0.029
        yy = M_Y + 0.0075 + 0.0092 * u * u + (0.0 if upper else 0.0012)
        zc = M_Z + (0.0080 if upper else -0.0090) - 0.0006 * min(1.0, abs(u))
        hz = 0.0068 if abs(cx) < 0.020 else 0.0060
        bm2 = bmesh.new(); bmesh.ops.create_cube(bm2, size=1.0)
        for v in bm2.verts:
            v.co = (v.co.x * w * 0.93, v.co.y * 0.0036, v.co.z * hz * 2.0)
        try:
            bmesh.ops.bevel(bm2, geom=list(bm2.edges), offset=0.0013, segments=2, affect="EDGES", profile=0.55)
        except Exception:
            pass
        for v in bm2.verts:
            v.co.x += cx; v.co.y += yy; v.co.z += zc
        me2 = bpy.data.meshes.new("tt"); bm2.to_mesh(me2); bm2.free(); bm.from_mesh(me2); bpy.data.meshes.remove(me2)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p_ in me.polygons: p_.use_smooth = True
    me.materials.append(TEETH)
    return link(bpy.data.objects.new(name, me))

up_teeth = teeth_row("teeth_upper", True)
lo_teeth = teeth_row("teeth_lower", False)
# tongue: low-poly ellipsoid
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=1.0)
for v in bm.verts:
    v.co = (v.co.x * 0.0175, v.co.y * 0.014 + (M_Y + 0.0235), v.co.z * 0.0055 + (M_Z - 0.0185))
tongue = bm_object("tongue", bm, TONGUE)
# dark mouth bag behind the opening (kept simple/cheap: it is only seen through the lip gap)
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=22, v_segments=12, radius=1.0)
for v in bm.verts:
    v.co = (v.co.x * 0.036, v.co.y * 0.030 + (M_Y + 0.056), v.co.z * 0.027 + (M_Z - 0.003))
bag = bm_object("MouthBag", bm, MOUTH_IN)


# ------------------------------------------------------------------ hair: full swept-back Trump wave (shell + embedded strand locks + flyaways)
import random
_rng = random.Random(20261218)
HAIR_C = Vector((0.0, 0.010, 1.792))
_hp = [tuple(v.co) for v in head.data.vertices]
_hf_skull = []
for _p in head.data.polygons:
    _c = _p.center
    if abs(_c.x) > 0.0785 and 1.712 < _c.z < 1.838 and -0.060 < _c.y < 0.048:
        continue                                  # ears: the hair mass drapes over them instead of following them
    if _c.z < 1.60:
        continue
    _hf_skull.append(tuple(_p.vertices))
skull_bvh = BVHTree.FromPolygons(_hp, _hf_skull)
face_bvh = BVHTree.FromPolygons(_hp, [tuple(p.vertices) for p in head.data.polygons])

def scalp_dir(lon, lat):
    lo = math.radians(lon); la = math.radians(lat)
    return Vector((math.sin(lo) * math.cos(la), -math.cos(lo) * math.cos(la), math.sin(la)))

def scalp_pt(lon, lat, lift=0.0, out=0.0):
    d = scalp_dir(lon, lat)
    loc, _n, _i, _dist = skull_bvh.ray_cast(HAIR_C, d, 0.42)
    if loc is None:
        loc = HAIR_C + d * 0.11
    p = loc + d * lift
    if out:
        h = Vector((p.x, (p.y - HAIR_C.y) * 0.92, 0.0))
        if h.length > 1e-6: p = p + h.normalized() * out
    return p, d

def skin_y(x, z, default=-0.12):
    hit = face_bvh.ray_cast(Vector((x, -0.32, z)), Vector((0, 1, 0)), 0.7)
    if hit[0] is None or hit[0].y > -0.05: return default
    return hit[0].y

# hairline elevation (deg) vs azimuth (deg): FULL Trump hairline — low on the forehead, filled temples (no recession),
# sideburn in front of the ear, sides draped over the ears' tops, tapered nape.
HL_LON = [0, 14, 26, 36, 44, 50, 55, 58, 64, 72, 80, 90, 98, 106, 116, 130, 146, 163, 180]
HL_LAT = [29.0, 28.6, 28.2, 27.6, 26.5, 24.0, 19.0, 12.0, 4.0, 0.0, 1.0, 1.0, -3.0, -12.0, -24.0, -36.0, -46.5, -55.0, -60.0]

def hairline_lat(lon):
    return float(np.interp(abs(lon), HL_LON, HL_LAT))

def _sm1(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

def cr(ctrl, t):
    n = len(ctrl) - 1
    x = max(0.0, min(1.0, t)) * n
    i = min(int(x), n - 1); f = x - i
    p0 = ctrl[max(i - 1, 0)]; p1 = ctrl[i]; p2 = ctrl[i + 1]; p3 = ctrl[min(i + 2, n)]
    def c(a, b, c_, d): return 0.5 * ((2 * b) + (-a + c_) * f + (2 * a - 5 * b + 4 * c_ - d) * f * f + (-a + 3 * b - 3 * c_ + d) * f ** 3)
    return c(p0[0], p1[0], p2[0], p3[0]), c(p0[1], p1[1], p2[1], p3[1])

def _G(lon, lat, lo0, la0, slo, sla):
    return math.exp(-((lon - lo0) / slo) ** 2 - ((lat - la0) / sla) ** 2)

def hair_zone(t, lo, la):
    """colour zone shared by the shell, locks and wisps: 1 highlight (top/front fan), 2 shadow (low rim/back), 0 base."""
    alo = abs(lo)
    if la < 1.5: return 2
    if alo > 106.0 and la < 14.0: return 2
    if (-76.0 < lo < 104.0 and la > 40.0) or (-24.0 < lo < 46.0 and la > 26.0):
        return 1
    return 0

# ---------------- hair shell: full swept-back wave volume (front quiff, side wings over the ears, back fullness, nape flip)
def shell_lift(lon, lat):
    latm = hairline_lat(lon)
    base = 0.0070 + 0.0100 * _sm1((lat - latm) / 12.0)
    base += 0.025 * _G(lon, lat, 16, 54, 46, 21)        # front quiff / pompadour mass
    base += 0.020 * _G(lon, lat, -28, 52, 27, 18)       # his right front swell (where the wave starts)
    base += 0.020 * _G(lon, lat, 62, 38, 24, 16)        # his left roll / wing above the ear
    base += 0.016 * _G(lon, lat, -64, 32, 22, 18)       # his right side puff
    base += 0.007 * _G(lon, lat, 0, 78, 70, 14)         # top centre
    base += 0.014 * _G(abs(lon), lat, 170, 26, 38, 34)  # back fullness
    base += 0.016 * _G(abs(lon), lat, 177, -24, 24, 13) # nape flip / ducktail
    edge = 0.22 + 0.78 * _sm1((lat - latm) / 7.0)
    sw = 1.0 if lon >= 0 else -1.0
    ridge = 0.00040 * math.sin(math.radians(24.0 * lon - 7.0 * lat * (0.55 + 0.45 * sw)) + 1.0 * math.sin(math.radians(3.0 * lon)))
    return max(0.0008, (base + ridge) * edge)

def shell_out(lon, lat):
    return (0.012 * _G(lon, lat, 62, 38, 24, 16) + 0.010 * _G(lon, lat, -64, 32, 22, 18) + 0.013 * _G(abs(lon), lat, 178, -26, 22, 13))

SLON, SLAT = 156, 36
hair_bm = bmesh.new()
rows = []
for j in range(SLAT + 1):
    v = j / SLAT; row = []
    for i in range(SLON):
        lon = -180.0 + 360.0 * i / SLON
        latm = hairline_lat(lon)
        lat = latm + (88.6 - latm) * (v ** 0.90)
        p, _d = scalp_pt(lon, lat, shell_lift(lon, lat) - 0.0012, shell_out(lon, lat))
        row.append(hair_bm.verts.new(p))
    rows.append(row)

def _zone_of_point(p):
    dx = p.x - HAIR_C.x; dy = p.y - HAIR_C.y; dz = p.z - HAIR_C.z
    lo = math.degrees(math.atan2(dx, -dy)); la = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return hair_zone(0.0, lo, la)

for j in range(SLAT):
    for i in range(SLON):
        a = rows[j][i]; b = rows[j][(i + 1) % SLON]; c = rows[j + 1][(i + 1) % SLON]; d = rows[j + 1][i]
        try:
            f = hair_bm.faces.new((a, b, c, d)); f.smooth = True
            f.material_index = _zone_of_point((a.co + b.co + c.co + d.co) * 0.25)
        except ValueError:
            pass
_pole = hair_bm.verts.new(scalp_pt(0.0, 89.99, shell_lift(0.0, 89.99) - 0.0012, 0.0)[0])
for i in range(SLON):
    try:
        f = hair_bm.faces.new((rows[SLAT][i], rows[SLAT][(i + 1) % SLON], _pole)); f.smooth = True; f.material_index = 1
    except ValueError:
        pass

# ---------------- lock ribbons (flat overlapping strand locks embedded in the shell)
HP_SINGLE = [0.0, 0.60, 0.88, 1.0, 0.88, 0.60, 0.0]
HP_TWIN = [0.0, 0.68, 0.94, 0.86, 0.94, 0.68, 0.0]
A_PROF = [-1.0, -0.68, -0.34, 0.0, 0.34, 0.68, 1.0]

def _zone_range(ctrl, nseg, wave, phase):
    zr = []
    for k in range(nseg):
        lo, la = cr(ctrl, (k + 0.5) / nseg)
        if wave:
            lo += wave * math.sin(2.1 * math.pi * (k + 0.5) / nseg + phase)
            la += wave * 0.45 * math.cos(1.6 * math.pi * (k + 0.5) / nseg + phase * 1.3)
        zr.append(hair_zone(0.0, lo, la))
    return zr

def add_lock(ctrl, width, thick, top_fn, out_fn, mat_idx, nseg=16, twin=True, root_w=0.62, tip_w=0.24, wave=0.0, phase=0.0):
    """top_fn(t, lon, lat) -> height of the lock's ridge top above the hair shell. Edges/roots/tips tuck below the shell."""
    hp = HP_TWIN if twin else HP_SINGLE
    P = []; Nn = []
    for k in range(nseg + 1):
        t = k / nseg
        lo, la = cr(ctrl, t)
        if wave:
            lo += wave * math.sin(2.1 * math.pi * t + phase)
            la += wave * 0.45 * math.cos(1.6 * math.pi * t + phase * 1.3)
        th = thick * (0.55 + 0.45 * _sm1(t / 0.22)) * (1.0 - 0.80 * _sm1((t - 0.55) / 0.45) ** 1.2)
        lift = shell_lift(lo, la) + top_fn(t, lo, la) - th
        p, d = scalp_pt(lo, la, lift, out_fn(t))
        P.append(p); Nn.append(d)
    T = []
    for k in range(nseg + 1):
        if k == 0: tg = P[1] - P[0]
        elif k == nseg: tg = P[-1] - P[-2]
        else: tg = P[k + 1] - P[k - 1]
        if tg.length < 1e-9: tg = Vector((0, 0, 1))
        T.append(tg.normalized())
    zr = _zone_range(ctrl, nseg, wave, phase) if callable(mat_idx) else None
    rows = []
    for k in range(nseg + 1):
        t = k / nseg
        n0 = Nn[k]; tg = T[k]
        n_eff = (n0 - tg * n0.dot(tg))
        if n_eff.length < 1e-6: n_eff = n0
        n_eff.normalize()
        b_ = n_eff.cross(tg).normalized()
        w = width * (root_w + (1.0 - root_w) * _sm1(t / 0.22)) * (1.0 - (1.0 - tip_w) * _sm1((t - 0.62) / 0.38) ** 1.3)
        th = thick * (0.55 + 0.45 * _sm1(t / 0.22)) * (1.0 - 0.80 * _sm1((t - 0.55) / 0.45) ** 1.2)
        row = []
        for ai, a in enumerate(A_PROF):
            off = b_ * (a * w) + n_eff * (hp[ai] * th)
            row.append(hair_bm.verts.new(P[k] + off))
        rows.append(row)
    for k in range(nseg):
        mi = zr[k] if zr is not None else mat_idx
        for ai in range(6):
            a = rows[k][ai]; b = rows[k + 1][ai]; c = rows[k + 1][ai + 1]; d = rows[k][ai + 1]
            try:
                f = hair_bm.faces.new((a, d, c, b)); f.smooth = True; f.material_index = mi
            except ValueError:
                pass

def top_arch(t, peak, root=-0.0032, tip=-0.0042, tp=0.5, pw=0.85):
    if t < tp:
        u = _sm1(t / tp)
        return root + (peak - root) * (u ** pw)
    u = _sm1((t - tp) / (1.0 - tp))
    return peak + (tip - peak) * (u ** 1.15)

def add_wisp(p0, d_out, length, rad0, rad1, nseg=6, mat_idx=1, curl=0.35, segs=3, side_dir=None):
    pts = []
    for k in range(nseg + 1):
        t = k / nseg
        pts.append(p0 + d_out * (length * t) + Vector((0, 0, -1)) * (curl * length * t * t) + (side_dir * (0.25 * length * math.sin(2.2 * t * math.pi)) if side_dir else Vector((0, 0, 0))))
    rows = []; prev_n = None
    for k in range(nseg + 1):
        if k == 0: tg = pts[1] - pts[0]
        elif k == nseg: tg = pts[-1] - pts[-2]
        else: tg = pts[k + 1] - pts[k - 1]
        tg.normalize()
        ref = Vector((1, 0, 0)) if abs(tg.z) > 0.85 else Vector((0, 0, 1))
        s1 = tg.cross(ref).normalized(); s2 = tg.cross(s1).normalized()
        if prev_n is not None and s1.dot(prev_n) < 0: s1 = -s1
        prev_n = s1
        r = rad0 + (rad1 - rad0) * t ** 0.8
        rows.append([hair_bm.verts.new(pts[k] + (s1 * math.cos(2 * math.pi * j / segs) + s2 * math.sin(2 * math.pi * j / segs)) * r) for j in range(segs)])
    for k in range(nseg):
        for j in range(segs):
            a = rows[k][j]; b = rows[k + 1][j]; c = rows[k + 1][(j + 1) % segs]; d = rows[k][(j + 1) % segs]
            try:
                f = hair_bm.faces.new((a, d, c, b)); f.smooth = True; f.material_index = mat_idx
            except ValueError:
                pass

rnd = _rng.uniform

# --- F1: hairline locks lying along the low hairline (soft visible hairline + swept-back roots on the forehead)
for i in range(34):
    lon0 = -64.0 + i * 3.8 + rnd(-0.9, 0.9)
    lat0 = hairline_lat(lon0) + 0.3
    ln = rnd(16.0, 24.0) * (0.85 if lon0 < -34 else 1.0)
    ctrl = [(lon0, lat0), (lon0 + 2.4 + rnd(-0.8, 0.8), lat0 + ln * 0.36), (lon0 + 7.5 + rnd(-1.5, 1.5), lat0 + ln * 0.72), (lon0 + 14.0 + rnd(-2, 2), lat0 + ln)]
    pk = rnd(0.0013, 0.0024)
    top = lambda t, lo, la, P=pk: top_arch(t, P, root=-0.0006, tip=-0.0042, tp=0.42, pw=0.8)
    add_lock(ctrl, rnd(0.0115, 0.0160), rnd(0.0026, 0.0036), top, lambda t: 0.0, hair_zone, nseg=11, twin=bool(rnd(0, 1) < 0.45), wave=0.55, phase=rnd(0, 6))

# --- F2: main top sweep (from the front hairline, up over the crown, spiralling left and down the back-left)
for i in range(40):
    lon0 = -38.0 + i * 2.05 + rnd(-0.8, 0.8)
    lat0 = hairline_lat(lon0) + rnd(2.5, 5.5)
    ctrl = [(lon0, lat0), (lon0 + 10.0, lat0 + 0.42 * (79.0 - lat0)), (lon0 + 34.0 + rnd(-3, 4), 78.0 + rnd(-2.5, 3.0)),
            (lon0 + 68.0 + rnd(-5, 5), 74.0 + rnd(-3, 3)), (lon0 + 104.0 + rnd(-5, 5), 58.0 + rnd(-5, 4)),
            (min(179.0, lon0 + 138.0), 33.0 + rnd(-6, 6)), (min(179.5, lon0 + 152.0), 14.0 + rnd(-5, 5))]
    pk = rnd(0.0018, 0.0036) + 0.0018 * math.exp(-(lon0 / 40.0) ** 2)
    top = lambda t, lo, la, P=pk: top_arch(t, P, root=-0.0042, tip=-0.0048, tp=0.36 + 0.06 * math.sin(lo * 0.13 + la * 0.07) * 0.05, pw=0.9)
    add_lock(ctrl, rnd(0.0115, 0.0165), rnd(0.0030, 0.0044), top, lambda t: 0.0, hair_zone, nseg=18, twin=bool(rnd(0, 1) < 0.72), wave=0.8, phase=rnd(0, 6))

# --- F2b: his right front/top locks sweeping up over the right crown and down the right-back
for i in range(14):
    lon0 = -68.0 + i * 2.2 + rnd(-0.8, 0.8)
    lat0 = hairline_lat(lon0) + rnd(2.0, 4.5)
    ctrl = [(lon0, lat0), (lon0 - 4.0, lat0 + 0.45 * (79.0 - lat0)), (lon0 - 7.0 + rnd(-2, 2), 77.5 + rnd(-2.5, 2.5)),
            (lon0 - 16.0 + rnd(-3, 3), 71.0 + rnd(-3, 3)), (lon0 - 50.0 + rnd(-4, 4), 57.0 + rnd(-4, 4)),
            (lon0 - 92.0 + rnd(-4, 4), 36.0 + rnd(-5, 5)), (max(-179.5, lon0 - 110.0), 15.0 + rnd(-5, 5))]
    pk = rnd(0.0017, 0.0034)
    top = lambda t, lo, la, P=pk: top_arch(t, P, root=-0.0042, tip=-0.0048, tp=0.36 + 0.06 * math.sin(lo * 0.13 + la * 0.07) * 0.05, pw=0.9)
    add_lock(ctrl, rnd(0.0115, 0.0160), rnd(0.0030, 0.0044), top, lambda t: 0.0, hair_zone, nseg=18, twin=bool(rnd(0, 1) < 0.7), wave=0.8, phase=rnd(0, 6))

# --- F3: the front swoop crest (rises at the front, rolls over to his left, flares slightly above the left ear)
for i in range(26):
    lon0 = -44.0 + i * 2.9 + rnd(-0.9, 0.9)
    lat0 = hairline_lat(lon0) + rnd(0.8, 2.2)
    q = _G(lon0, 60, 4, 60, 26, 20)
    ctrl = [(lon0, lat0), (lon0 + 7.5, lat0 + 0.46 * (76.0 - lat0)), (lon0 + 19.0 + rnd(-2, 2), 71.5 + rnd(-3, 3)),
            (lon0 + 39.0 + rnd(-4, 4), 72.5 + rnd(-3, 3)), (lon0 + 56.0 + rnd(-4, 4), 60.0 + rnd(-4, 4)),
            (lon0 + 70.0 + rnd(-4, 4), 48.0 + rnd(-4, 4)), (lon0 + 78.0 + rnd(-3, 3), 38.0 + rnd(-4, 3))]
    pk = rnd(0.0060, 0.0105) * (0.85 + 0.22 * q)
    top = lambda t, lo, la, P=pk: top_arch(t, P, root=-0.0038, tip=-0.0058, tp=0.42, pw=0.8)
    out = lambda t: 0.0030 * _sm1(t / 0.35) + 0.0090 * _sm1((t - 0.70) / 0.30)
    add_lock(ctrl, rnd(0.0110, 0.0160), rnd(0.0036, 0.0052), top, out, hair_zone, nseg=20, twin=bool(rnd(0, 1) < 0.7), wave=1.1, phase=rnd(0, 6))

# --- F4: side locks sweeping back over the ears (both sides) + sideburns in front of the ear
for s in (1, -1):
    for i in range(26):
        a0 = 42.0 + i * 2.15 + rnd(-0.7, 0.7)
        lon0 = s * a0; lat0 = hairline_lat(a0) + rnd(2.6, 5.6)
        drop = 10.0 + rnd(-4, 6) + (lat0 - 22.0) * 0.16
        ctrl = [(lon0, lat0), (s * (a0 + 9.0), lat0 + 1.5 + rnd(-1.5, 1.5)), (s * (a0 + 22.0), lat0 - drop * 0.25),
                (s * (a0 + 38.0), lat0 - drop * 0.62), (s * min(178.0, a0 + 56.0), lat0 - drop)]
        pk = rnd(0.0020, 0.0034)
        top = lambda t, lo, la, P=pk: top_arch(t, P, root=-0.0042, tip=-0.0048, tp=0.28, pw=0.9)
        outw = 0.0024 if s > 0 else 0.0018
        add_lock(ctrl, rnd(0.0105, 0.0155), rnd(0.0028, 0.0040), top, lambda t, o=outw: o * math.sin(math.pi * t) ** 0.8, hair_zone, nseg=16, twin=bool(rnd(0, 1) < 0.55), wave=0.55, phase=rnd(0, 6))
    for i in range(6):
        a0 = 52.0 + i * 6.0 + rnd(-1, 1)
        lon0 = s * a0; lat0 = hairline_lat(a0) + rnd(1.0, 2.6)
        le = max(hairline_lat(a0 + 20.0) - 1.5, lat0 - 22.0)
        ctrl = [(lon0, lat0), (s * (a0 + 5.0), lat0 - 4.0), (s * (a0 + 12.0), lat0 - 11.0), (s * (a0 + 20.0), le)]
        pk = rnd(0.0032, 0.0044)
        top = lambda t, lo, la, P=pk: top_arch(t, P, root=-0.0026, tip=-0.0042, tp=0.36)
        add_lock(ctrl, rnd(0.0080, 0.0110), rnd(0.0028, 0.0038), top, lambda t: 0.0015 * math.sin(math.pi * t), 0 if rnd(0, 1) < 0.7 else 2, nseg=9, twin=False, wave=0.5, phase=rnd(0, 6))

# --- F5: back / nape locks (swept diagonally down to the nape hairline, staggered roots hidden in the mass)
for s in (1, -1):
    for i in range(25):
        a0 = 93.0 + i * 3.45 + rnd(-1.6, 1.6)
        lon0 = s * a0
        le = hairline_lat(a0) - rnd(0.2, 3.0)
        lat_hi = 82.0 - rnd(0.0, 22.0) - (i % 3) * 4.0
        lat_lo = max(le + 8.0, lat_hi - 24.0)
        ctrl = [(lon0, lat_hi), (s * min(179.0, a0 + 5.0), lat_hi + (lat_lo - lat_hi) * 0.36),
                (s * min(179.0, a0 + 7.0), lat_hi + (lat_lo - lat_hi) * 0.72), (s * min(179.5, a0 + 5.0), lat_lo), (s * a0, le)]
        pk = rnd(0.0016, 0.0028)
        top = lambda t, lo, la, P=pk: top_arch(t, P, root=-0.0044, tip=-0.0040, tp=0.42, pw=0.9)
        add_lock(ctrl, rnd(0.0105, 0.0145), rnd(0.0025, 0.0037), top, lambda t: 0.0, hair_zone, nseg=16, twin=bool(rnd(0, 1) < 0.6), wave=0.6, phase=rnd(0, 6), tip_w=0.30)

# --- F6: flyaway wisps (top crest, left wing, right side puff, back, nape, forehead hairline)
def wisp_at(lon, lat, lift_extra, dir_lon, dir_lat, length, r0, r1, mat_idx=None, curl=0.35, out_extra=0.0):
    p0, d0 = scalp_pt(lon, lat, shell_lift(lon, lat) + lift_extra, shell_out(lon, lat) + out_extra)
    q1, _ = scalp_pt(lon + dir_lon, lat + dir_lat, shell_lift(lon + dir_lon, lat + dir_lat) + lift_extra + 0.004, shell_out(lon + dir_lon, lat + dir_lat))
    dvec = (q1 - p0)
    if dvec.length < 1e-6: dvec = d0.copy()
    dvec.normalize()
    dvec = (dvec * 0.72 + d0 * 0.28).normalized()
    if mat_idx is None: mat_idx = hair_zone(0.0, lon, lat)
    add_wisp(p0, dvec, length, r0, r1, nseg=6, mat_idx=mat_idx, curl=curl)

for k in range(26):        # top / crest
    lon = rnd(-26, 56); lat = rnd(58, 82)
    wisp_at(lon, lat, rnd(0.007, 0.014), rnd(10, 22), rnd(-4, 8), rnd(0.028, 0.048), rnd(0.0010, 0.0016), 0.0004, curl=rnd(0.15, 0.5))
for k in range(10):        # his left wing
    lon = rnd(56, 92); lat = rnd(24, 52)
    wisp_at(lon, lat, rnd(0.005, 0.011), rnd(8, 18), rnd(-8, 2), rnd(0.026, 0.044), rnd(0.0010, 0.0015), 0.0004, curl=rnd(0.1, 0.4), out_extra=rnd(0.0, 0.005))
for k in range(8):         # his right side puff
    lon = rnd(-94, -58); lat = rnd(18, 46)
    wisp_at(lon, lat, rnd(0.004, 0.009), rnd(-16, -6), rnd(-8, 2), rnd(0.024, 0.040), rnd(0.0009, 0.0014), 0.0004, curl=rnd(0.15, 0.45), out_extra=rnd(0.0, 0.004))
for k in range(8):         # back / crown
    lon = rnd(112, 176) * (1 if rnd(0, 1) < 0.5 else -1); lat = rnd(-8, 46)
    wisp_at(lon, lat, rnd(0.004, 0.009), (6 if lon > 0 else -6) + rnd(-4, 4), rnd(-10, 4), rnd(0.024, 0.040), rnd(0.0009, 0.0014), 0.0004, curl=rnd(0.2, 0.5))
for k in range(12):        # nape ends
    lon = rnd(122, 178) * (1 if rnd(0, 1) < 0.5 else -1); lat = hairline_lat(lon) + rnd(1, 8)
    wisp_at(lon, lat, rnd(0.001, 0.003), 1.6 if lon > 0 else -1.6, rnd(-9, -3), rnd(0.016, 0.028), rnd(0.0008, 0.0012), 0.0003, curl=rnd(0.3, 0.6))
for k in range(14):        # soft hairline wisps lying on the forehead / temples
    lon = rnd(-50, 46); lat = hairline_lat(lon) + rnd(0.8, 3.2)
    wisp_at(lon, lat, rnd(-0.0012, 0.0004), rnd(-14, 14), rnd(4, 13), rnd(0.012, 0.022), rnd(0.0008, 0.0012), 0.0003, curl=rnd(0.1, 0.3))

hair_me = bpy.data.meshes.new("TrumpHair"); hair_bm.to_mesh(hair_me); hair_bm.free()
for p_ in hair_me.polygons: p_.use_smooth = True
hair_me.materials.append(HAIR_A); hair_me.materials.append(HAIR_HI); hair_me.materials.append(HAIR_SH)
hair = link(bpy.data.objects.new("TrumpHair", hair_me))
log("hair faces", len(hair.data.polygons), "tris", sum(len(p.vertices) - 2 for p in hair.data.polygons), "verts", len(hair.data.vertices))


# ------------------------------------------------------------------ eyebrows: base pad + individual hair tufts (placed on the sculpted brow ridge)
def add_tube(bm, pts, radii, segs=4, mat_idx=0):
    n = len(pts); rows = []; prev_s = None
    for i, p in enumerate(pts):
        if i == 0: tg = pts[1] - pts[0]
        elif i == n - 1: tg = pts[-1] - pts[-2]
        else: tg = pts[i + 1] - pts[i - 1]
        if tg.length < 1e-9: tg = Vector((0, 0, 1))
        tg.normalize()
        ref = Vector((0, 1, 0)) if abs(tg.y) < 0.9 else Vector((1, 0, 0))
        s1 = tg.cross(ref).normalized(); s2 = tg.cross(s1).normalized()
        if prev_s is not None and s1.dot(prev_s) < 0: s1 = -s1
        prev_s = s1
        r = radii[i]
        rows.append([bm.verts.new(p + (s1 * math.cos(2 * math.pi * j / segs) + s2 * math.sin(2 * math.pi * j / segs)) * r) for j in range(segs)])
    for k in range(n - 1):
        for j in range(segs):
            a = rows[k][j]; b = rows[k][(j + 1) % segs]; c = rows[k + 1][(j + 1) % segs]; d = rows[k + 1][j]
            try:
                f = bm.faces.new((a, b, c, d)); f.smooth = True; f.material_index = mat_idx
            except ValueError:
                pass
    # tip cap
    try:
        f = bm.faces.new(rows[-1]); f.material_index = mat_idx; f.smooth = True
    except ValueError:
        pass

BROW_PATH = [(0.0082, 1.7976), (0.0182, 1.8018), (0.0304, 1.8048), (0.0426, 1.8046), (0.0542, 1.8018), (0.0652, 1.7966)]

def brow_mesh(side):
    brng = random.Random(771 + (1 if side > 0 else 2))
    bm = bmesh.new()
    n_c = len(BROW_PATH)
    def bpos(t):
        x, z = cr(BROW_PATH, t)
        return x * side, z
    def bh(t):
        return 0.0048 + 0.0032 * math.sin(math.pi * min(1.0, t / 0.86)) ** 0.8
    # base pad: soft raised brow cushion
    rows = []; nseg = 14; across = 5; A_ = [-1.0, -0.55, 0.0, 0.55, 1.0]; H_ = [0.0, 0.75, 1.0, 0.75, 0.0]
    for k in range(nseg + 1):
        t = k / nseg; x, z = bpos(t); h = bh(t) * (0.55 + 0.45 * math.sin(math.pi * min(1.0, t * 1.3 + 0.05)))
        row = []
        for ai, a in enumerate(A_):
            px = x * (1.0 + 0.0); pz = z + a * h
            # pad curves back into the brow ridge at its edges
            py = skin_y(px, pz) - 0.00045 - 0.0017 * H_[ai] * (0.6 + 0.4 * math.sin(math.pi * min(1.0, t + 0.1)))
            if abs(side * px) < 0.0001: pass
            row.append(bm.verts.new((px, py, pz)))
        rows.append(row)
    for k in range(nseg):
        for ai in range(across - 1):
            v0 = rows[k][ai]; v1 = rows[k][ai + 1]; v2 = rows[k + 1][ai + 1]; v3 = rows[k + 1][ai]
            try:
                f = bm.faces.new((v0, v1, v2, v3)); f.smooth = True; f.material_index = 0
            except ValueError:
                pass
    # hair tufts
    for i in range(156):
        t = brng.betavariate(1.55, 1.35)
        t = 0.02 + 0.96 * t
        bx, bz = bpos(t)
        h = bh(t) * (1.0 - 0.35 * max(0.0, t - 0.6) / 0.4)
        dz0 = brng.uniform(-0.88, 0.88) * h
        x0 = bx; z0 = bz + dz0
        # hair direction in the face plane: inner hairs point up/out, outer hairs sweep out along the brow
        if t < 0.30:
            ang = brng.uniform(58.0, 82.0)
        elif t < 0.62:
            ang = brng.uniform(28.0, 54.0)
        else:
            ang = brng.uniform(-6.0, 22.0)
        ang = math.radians(ang) * side
        ln = brng.uniform(0.0074, 0.0116) * (1.0 if t < 0.72 else 0.86)
        npts = 4; pts = []; rad = []
        # tip tends toward the brow centerline tangent (hairs comb along the brow)
        tx, tz = bpos(min(1.0, t + 0.08)); tx0, tz0 = bpos(max(0.0, t - 0.02))
        tvx = max(1e-4, tx - tx0) * side; tvz = tz - tz0
        tvl = math.hypot(tvx, tvz); tvx /= tvl; tvz /= tvl
        dx0 = math.cos(ang); dz_hair = math.sin(ang)
        for k in range(npts):
            s = k / (npts - 1)
            dx = dx0 * (1.0 - 0.45 * s) + tvx * 0.45 * s
            dzz = dz_hair * (1.0 - 0.55 * s) + tvz * 0.55 * s
            px = x0 + dx * ln * s; pz = z0 + dzz * ln * s + 0.0006 * math.sin(math.pi * s) * (1.0 if t < 0.5 else 0.4)
            lift_ = 0.00045 + 0.00155 * math.sin(math.pi * min(1.0, s * 1.15)) * (0.4 + 0.6 * math.sin(math.pi * min(1.0, t + 0.08)))
            py = skin_y(side * px, pz) - lift_
            pts.append(Vector((px, py, pz)))
            rad.append((0.00086 - 0.00050 * s) * (0.85 + 0.3 * math.sin(math.pi * min(1.0, t + 0.1))))
        add_tube(bm, pts, rad, segs=4, mat_idx=1 if brng.random() < 0.28 else 0)
    me = bpy.data.meshes.new("brow_" + ("L" if side > 0 else "R")); bm.to_mesh(me); bm.free()
    for p_ in me.polygons: p_.use_smooth = True
    me.materials.append(BROW); me.materials.append(BROW_HI)
    return link(bpy.data.objects.new(me.name, me))

brows = [brow_mesh(1), brow_mesh(-1)]
log("brows faces", sum(len(o.data.polygons) for o in brows), "tris", sum(len(p.vertices) - 2 for o in brows for p in o.data.polygons))

# ------------------------------------------------------------------ lashes: thin lash line hugging the real eyelid margins
def _eye_margins(side):
    """scan the sculpted eye opening: returns lists of (x, z) along the upper and lower lid margins."""
    cx_e = side * ex; xs = np.linspace(cx_e - 0.0112, cx_e + 0.0118, 21)
    up = []; lo = []
    for x in xs:
        # upper margin: lowest z (scanning down from above) where the hole starts
        zt = None
        for z in np.arange(ez + 0.0075, ez - 0.001, -0.0004):
            hit = face_bvh.ray_cast(Vector((x, -0.32, z)), Vector((0, 1, 0)), 0.7)
            if hit[0] is None or hit[0].y > -0.092:
                zt = z; break
        if zt is not None and abs(zt - (ez + 0.0025)) < 0.0045: up.append((x, zt + 0.0003))
        zb = None
        for z in np.arange(ez - 0.0085, ez + 0.001, 0.0004):
            hit = face_bvh.ray_cast(Vector((x, -0.32, z)), Vector((0, 1, 0)), 0.7)
            if hit[0] is None or hit[0].y > -0.092:
                zb = z; break
        if zb is not None: lo.append((x, zb - 0.0003))
    return up, lo

def lash_mesh(side):
    up, lo = _eye_margins(side)
    pts = []; rr = []
    n = len(up)
    for i, (x, z) in enumerate(up):
        t = i / max(1, n - 1)
        py = skin_y(x, z, default=-0.108) - 0.0009
        pts.append(Vector((x, py, z + 0.0002)))
        rr.append((0.00072 + 0.00042 * math.sin(math.pi * t) - 0.00020 * t) * (0.85 + 0.15 * t))
    bm = bmesh.new()
    add_tube(bm, pts, rr, segs=6, mat_idx=0)
    # outer-corner lash flicks
    if n:
        x_e, z_e = up[-1]
        for k in range(4):
            a_ = math.radians(12 + k * 16 + (8 if side > 0 else 0))
            ln = 0.0032 - k * 0.00035
            p0 = Vector((x_e - side * 0.0012 * k, skin_y(x_e, z_e, default=-0.108) - 0.0010, z_e - 0.0002 * k))
            d_ = Vector((side * math.cos(a_), -0.35, math.sin(a_))).normalized()
            pts2 = [p0 + d_ * (ln * s) + Vector((0, 0, 0.0008 * s * s)) for s in (0.0, 0.5, 1.0)]
            add_tube(bm, pts2, [0.00042, 0.00030, 0.00012], segs=4, mat_idx=0)
    me = bpy.data.meshes.new("lash_" + ("L" if side > 0 else "R")); bm.to_mesh(me); bm.free()
    for p_ in me.polygons: p_.use_smooth = True
    me.materials.append(LASH)
    return link(bpy.data.objects.new(me.name, me))

def lower_lash_mesh(side):
    up, lo = _eye_margins(side)
    pts = []; rr = []
    n = len(lo)
    for i, (x, z) in enumerate(lo):
        t = i / max(1, n - 1)
        py = skin_y(x, z, default=-0.106) - 0.0006
        pts.append(Vector((x, py, z - 0.0001)))
        rr.append(0.00034 + 0.00022 * math.sin(math.pi * t))
    bm = bmesh.new()
    if n >= 3: add_tube(bm, pts, rr, segs=5, mat_idx=0)
    me = bpy.data.meshes.new("llash_" + ("L" if side > 0 else "R")); bm.to_mesh(me); bm.free()
    for p_ in me.polygons: p_.use_smooth = True
    me.materials.append(LASH)
    return link(bpy.data.objects.new(me.name, me))

lower_lashes = [lower_lash_mesh(1), lower_lash_mesh(-1)]
lashes = [lash_mesh(1), lash_mesh(-1)] + lower_lashes
log("lash faces", sum(len(o.data.polygons) for o in lashes))
# ------------------------------------------------------------------ body: suit, shirt, tie, arms, legs, shoes, hands
# v2 sculpted body/clothing (body sculptor): tailored open-front navy 2-button suit on a 6'3" heavy frame --
# broad padded shoulders, barrel chest, big gut drape, sculpted folds, long red silk tie to the belt, spread shirt
# collar, notch lapels, flag pin, pocket flaps/welt, horn buttons + buttonholes, belt/buckle, creased trousers
# breaking on cap-toe oxfords.  Same world frame / scale (H=1.90) and same exported object names as the baseline.

# --- inline materials (unique names; the shared palette block above is left to the face/hair sculptor)
# tie deep crimson silk + polished shoe leather (dossier palette: tie #B62B1F rough 0.40, fold #7A1010; shoes rough ~0.19)
def _tune(mat_, hexcol=None, rough=None):
    b_ = mat_.node_tree.nodes["Principled BSDF"]
    if hexcol is not None:
        b_.inputs["Base Color"].default_value = tuple((int(hexcol[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)) + (1.0,)
    if rough is not None:
        b_.inputs["Roughness"].default_value = rough
_tune(TIE, "B62B1F", 0.40); _tune(TIE_SH, "7A1010", 0.48); _tune(SHOE, None, 0.19); _tune(SHIRT, None, 0.65)

BTN_M = mat("button_horn", "221812", 0.30)
BTN_HOLE = mat("buttonhole", "0C1526", 0.62)
SUIT_LINING = mat("suit_lining", "0A1322", 0.72)
BELT_M = mat("belt_leather", "17100D", 0.42)
BUCKLE_M = mat("belt_buckle", "BFA870", 0.30, 0.88)
CUFFLINK_M = mat("cufflink_metal", "C9B37C", 0.24, 0.90)
LACE_M = mat("shoe_lace", "0B0B0C", 0.58)
EYELET_M = mat("shoe_eyelet", "15161A", 0.32, 0.85)
SHOE_EDGE = mat("shoe_sole_edge", "141210", 0.45)

def _cr(xs, ys, x):
    """Catmull-Rom / cubic Hermite interpolation through (xs, ys), clamped."""
    xs = np.asarray(xs, dtype=float); ys = np.asarray(ys, dtype=float)
    sc = np.isscalar(x); x = np.clip(np.asarray(x, dtype=float), xs[0], xs[-1])
    h = np.diff(xs); d = np.diff(ys) / h
    m = np.zeros(len(xs)); m[1:-1] = (d[:-1] * h[1:] + d[1:] * h[:-1]) / (h[:-1] + h[1:])
    m[0] = d[0]; m[-1] = d[-1]
    i = np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2)
    t = (x - xs[i]) / h[i]; t2 = t * t; t3 = t2 * t
    out = (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * m[i] + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * m[i + 1]
    return float(out) if sc else out

def _unit(v):
    v = np.asarray(v, dtype=float); n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)

def _grid_obj(name, P, mat_, wrap_u=False, wrap_v=False, flip=False, outward=None):
    """Quad mesh from P[nv, nu, 3].  Columns 0..nu-1 are used as a strip (open) or, for closed loops, the caller
    supplies a duplicated closing column (P[:,-1]==P[:,0]) -- faces always span nu-1 quads across.
    If outward[nv,nu,3] is given the winding is auto-flipped so normals follow it."""
    P = np.asarray(P, dtype=float)
    nv, nu = P.shape[:2]
    V = P.reshape(-1, 3)
    jmax = nu - 1
    I, J = np.meshgrid(np.arange(nv - 1), np.arange(jmax), indexing="ij")
    I = I.ravel(); J = J.ravel()
    a = I * nu + J; b = I * nu + J + 1; c = (I + 1) * nu + J + 1; d = (I + 1) * nu + J
    quads = np.stack([a, b, c, d], axis=1)
    if outward is not None:
        O = outward.reshape(-1, 3)
        Q = V[quads]
        nq = np.cross(Q[:, 1] - Q[:, 0], Q[:, 3] - Q[:, 0]).sum(0)
        oq = (O[quads[:, 0]] + O[quads[:, 1]] + O[quads[:, 2]] + O[quads[:, 3]]).sum(0)
        if float(nq @ oq) < 0: flip = not flip
    if flip: quads = quads[:, ::-1]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], quads.tolist())
    me.update()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat_ is not None: me.materials.append(mat_)
    return link(bpy.data.objects.new(name, me))

def mirror_pts(pts): return [(-x, y, z) for x, y, z in pts]

def _fill(arr, val):
    """fill arbitrary-shaped array"""
    arr = np.asarray(arr); arr[:] = val; return arr

# ================================================================== JACKET BODY
# analytic body profile (z, half-width rx, front depth df, back depth db, superellipse exponent n)
_JZ = np.array([0.775, 0.800, 0.850, 0.900, 0.950, 1.000, 1.050, 1.100, 1.150, 1.200, 1.250, 1.300, 1.350, 1.400,
                1.450, 1.490, 1.520, 1.540, 1.560, 1.580, 1.600, 1.620, 1.632, 1.646, 1.658, 1.668, 1.673])
_JRX = np.array([0.224, 0.228, 0.235, 0.241, 0.244, 0.244, 0.240, 0.235, 0.230, 0.226, 0.225, 0.226, 0.229, 0.234,
                 0.240, 0.248, 0.258, 0.265, 0.262, 0.248, 0.232, 0.186, 0.152, 0.112, 0.094, 0.088, 0.084])
_JDF = np.array([0.219, 0.228, 0.241, 0.250, 0.255, 0.257, 0.252, 0.243, 0.232, 0.219, 0.208, 0.201, 0.197, 0.194,
                 0.191, 0.185, 0.177, 0.164, 0.152, 0.144, 0.133, 0.113, 0.103, 0.097, 0.093, 0.091, 0.086])
_JDB = np.array([0.146, 0.148, 0.151, 0.154, 0.157, 0.158, 0.158, 0.156, 0.154, 0.152, 0.150, 0.149, 0.149, 0.148,
                 0.147, 0.145, 0.141, 0.142, 0.147, 0.149, 0.148, 0.135, 0.118, 0.106, 0.090, 0.086, 0.082])
_JNE = np.array([2.45, 2.45, 2.45, 2.45, 2.45, 2.45, 2.45, 2.45, 2.45, 2.45, 2.45, 2.45, 2.45, 2.42, 2.38, 2.34,
                 2.30, 2.35, 2.40, 2.40, 2.50, 2.50, 2.40, 2.35, 2.30, 2.20, 2.20])

# front opening half-width of the unbuttoned jacket (x at each z)
_XOZ = np.array([0.775, 0.820, 0.880, 0.940, 0.985, 1.030, 1.070, 1.105, 1.135, 1.165, 1.200, 1.260, 1.320,
                 1.380, 1.440, 1.500, 1.550, 1.590, 1.625, 1.655, 1.675])
_XOV = np.array([0.068, 0.074, 0.078, 0.080, 0.079, 0.070, 0.056, 0.042, 0.034, 0.030, 0.032, 0.036, 0.042,
                 0.051, 0.059, 0.066, 0.068, 0.065, 0.058, 0.053, 0.051])

def _xopen(z):
    return _cr(_XOZ, _XOV, z)

def _jparams(z):
    return (_cr(_JZ, _JRX, z), _cr(_JZ, _JDF, z), _cr(_JZ, _JDB, z), _cr(_JZ, _JNE, z))

def jacket_pt(a, z):
    """base jacket surface point at angle a (0 = front centre, +a towards +X) and height z."""
    rx, df, db, ne = _jparams(z)
    e = 2.0 / ne
    s = np.sin(a); c = np.cos(a)
    x = rx * np.sign(s) * np.abs(s) ** e
    y = np.where(c >= 0, -df * np.abs(c) ** e, db * np.abs(c) ** e)
    return x, y, z

def jacket_front_y(x, z):
    """analytic front (y<0) surface height of the jacket (superellipse)."""
    rx, df, db, ne = _jparams(z)
    e = 2.0 / ne
    u = np.clip(np.abs(x) / rx, 0.0, 0.9995)
    s = u ** (1.0 / e)
    c = np.sqrt(np.maximum(0.0, 1.0 - s * s))
    return -df * c ** e

def _edge_angle(z):
    rx, df, db, ne = _jparams(z); e = 2.0 / ne
    s = np.clip((_xopen(z) / rx) ** (1.0 / e), 0.0, 0.999)
    return float(np.arcsin(s))

def _jsurf(x, z):
    """point + outward normal on the front jacket surface at (x, z)."""
    y = float(jacket_front_y(x, z))
    h = 1e-3
    dydx = (float(jacket_front_y(x + h, z)) - float(jacket_front_y(x - h, z))) / (2 * h)
    dydz = (float(jacket_front_y(x, z + h)) - float(jacket_front_y(x, z - h))) / (2 * h)
    n = _unit(np.array([dydx, -1.0, dydz]))
    return np.array([x, y, z]), n

def _jacket_disp(x, y, z, sa):
    """sculpted cloth offset along the outward normal (a_rel in (-pi, pi])."""
    a = np.abs(sa); sgn = np.where(sa >= 0, 1.0, -1.0)
    d = np.zeros_like(x)
    # A) front waist tension arcs fanning from the flank/waist pull point across the belly
    R = np.sqrt((np.abs(x) - 0.222) ** 2 + ((z - 1.15) * 0.95) ** 2)
    wA = sm((R - 0.035) / 0.055) * sm((0.40 - R) / 0.14) * sm((1.40 - a) / 0.45) * sm((1.36 - z) / 0.16)
    d += 0.0036 * np.cos(R * 2 * np.pi / 0.092 + sgn * 0.9 + 0.5) * wA
    # B) lower front sag folds above the hem
    wB = sm((z - 0.778) / 0.025) * sm((0.985 - z) / 0.10) * sm((1.40 - a) / 0.45)
    d += 0.0030 * np.cos(2 * np.pi * (z + 0.14 * np.abs(x)) / 0.088 + sgn * 1.4 + 0.6) * wB
    # C) back: heavy vertical drape folds from the shoulder blades down to the hem
    wC = sm((a - 1.30) / 0.45) * sm((1.50 - z) / 0.20) * (1.0 - 0.45 * sm((0.825 - z) / 0.03))
    wC = wC * (1.0 - sm((0.075 - np.abs(x)) / 0.05) * sm((0.96 - z) / 0.06))
    d += 0.0040 * np.cos(2 * np.pi * x / 0.096 + 0.8 * np.sin(z * 7.0 + 0.6) + 0.45 * sgn) * wC
    # D) back shoulder-blade drag creases
    R2 = np.sqrt((np.abs(x) - 0.150) ** 2 + (z - 1.47) ** 2)
    wD = sm((a - 1.55) / 0.35) * sm((R2 - 0.04) / 0.05) * sm((0.34 - R2) / 0.12) * sm((1.53 - z) / 0.06)
    d += 0.0024 * np.cos(R2 * 2 * np.pi / 0.075 + sgn * 0.6) * wD
    # E) side seams
    d -= 0.0020 * np.exp(-((a - np.pi / 2) / 0.022) ** 2) * sm((z - 0.785) / 0.03) * sm((1.46 - z) / 0.06)
    # F) centre back seam
    d -= 0.0018 * np.exp(-((np.pi - a) / 0.018) ** 2) * sm((z - 0.80) / 0.03) * sm((1.56 - z) / 0.05)
    # G) back vent: his-left panel overlaps the right, from the hem up to ~0.94
    da = np.abs(np.pi - a)
    vs_all = sm((0.935 - z) / 0.016) * sm((0.085 - da) / 0.045)
    d += 0.0044 * vs_all * (sa > 0)
    d -= 0.0040 * vs_all * (sa <= 0) * np.exp(-((np.abs(x) - 0.004) / 0.006) ** 2)
    # H) hem roll-under
    d -= 0.0030 * sm((0.793 - z) / 0.016)
    # I) collar seam groove
    d -= 0.0012 * np.exp(-((z - 1.602) / 0.010) ** 2) * sm((a - 0.55) / 0.4) * sm((1.625 - z) / 0.02)
    # J) scye (armpit) creases fanning onto the chest / blade
    wJ = np.exp(-((a - 1.24) / 0.20) ** 2) * sm((z - 1.31) / 0.04) * sm((1.47 - z) / 0.04)
    d += 0.0020 * np.cos((z - 1.40) * 2 * np.pi / 0.058 + (a - 1.2) * 2.2 + 0.3) * wJ
    # K) his-left lower belly a touch fuller (organic asymmetry)
    d += 0.0032 * np.exp(-((z - 1.0) / 0.13) ** 2) * sm((sa - 0.15) / 0.35) * sm((1.15 - sa) / 0.45)
    return d

def _jacket_rows():
    parts = [np.linspace(0.775, 0.90, 18, endpoint=False), np.linspace(0.90, 1.30, 40, endpoint=False),
             np.linspace(1.30, 1.48, 24, endpoint=False), np.linspace(1.48, 1.60, 28, endpoint=False),
             np.linspace(1.60, 1.673, 16)]
    return np.unique(np.round(np.concatenate(parts), 5))

_JNU = 176
_JZS = _jacket_rows()
_nv = len(_JZS); _nu = _JNU
_AE = np.array([_edge_angle(z) for z in _JZS])[:, None]
_U = np.linspace(0.0, 1.0, _nu)[None, :]
_AA = _AE + (2 * np.pi - 2 * _AE) * _U
_ZZ = np.repeat(_JZS[:, None], _nu, axis=1)
_XJ, _YJ, _ZJ = jacket_pt(_AA, _ZZ)
_SA = np.where(_AA <= np.pi, _AA, _AA - 2 * np.pi)
# base normals from the undeformed grid, oriented outward
_du = np.gradient(np.stack([_XJ, _YJ, _ZJ], -1), axis=1)
_dv = np.gradient(np.stack([_XJ, _YJ, _ZJ], -1), axis=0)
_NJ = _unit(np.cross(_du, _dv))
_NJ *= np.sign((_NJ[..., :2] * np.stack([_XJ, _YJ], -1)).sum(-1, keepdims=True) + 1e-9)
# smooth the normal field a touch (grid ends have one-sided differences) and renormalise
for _k in range(2):
    _NJ[1:-1, 1:-1] = (_NJ[:-2, 1:-1] + _NJ[2:, 1:-1] + _NJ[1:-1, :-2] + _NJ[1:-1, 2:] + 2 * _NJ[1:-1, 1:-1]) / 6.0
    _NJ = _unit(_NJ)
_JD = _jacket_disp(_XJ, _YJ, _ZJ, _SA)
# hem + top edges a bit tamer, front edge starts clean
_JD *= (0.55 + 0.45 * sm((_ZZ - 0.778) / 0.03))
_PJ = np.stack([_XJ + _NJ[..., 0] * _JD, _YJ + _NJ[..., 1] * _JD, _ZJ + _NJ[..., 2] * _JD], axis=-1)
torso = _grid_obj("SuitTorso", _PJ, SUIT, outward=_NJ)

# rolled front-edge beading on the lower fronts (hem -> break point) gives the open fronts real cloth thickness
def _edge_bead(side):
    zs = np.linspace(0.777, 1.172, 64)
    pts = []
    for z in zs:
        xo = float(_xopen(z)); y = float(jacket_front_y(xo, z))
        # follow the displaced surface a hair: sample the jacket grid nearest the edge
        i = int(np.argmin(np.abs(_JZS - z))); 
        pts.append((side * (xo - 0.0012), y - 0.0016, z))
    return tube_loft("FrontEdge_" + ("L" if side > 0 else "R"), pts, [0.0030] * len(pts), seg=8, mat_=SUIT, subdiv=0)
_edge_beads = [_edge_bead(1), _edge_bead(-1)]
for _o in _edge_beads:
    _vg = _o.vertex_groups.new(name="chest"); _vg.add(list(range(len(_o.data.vertices))), 1.0, "REPLACE")

# --- jacket details: pocket flaps, breast welt, horn buttons + buttonholes
def _patch_on_front(name, xc, zc, w, h, mat_, lift, rot=0.0, round_r=0.010, nx=26, nz=12,
                    sag=0.0, top_flush=False, bevel=0.0018, edge_roll=0.6):
    """rounded-rect raised patch mapped onto the jacket front surface (x, z) -> (x, z) plane."""
    us = np.linspace(-1, 1, nx); vs = np.linspace(-1, 1, nz)
    U, V = np.meshgrid(us, vs)
    # rounded-rectangle patch is built by pulling the square corners onto rounded corners
    qx = U * (w / 2); qz = V * (h / 2)
    rx = w / 2 - round_r; rz = h / 2 - round_r
    ax = np.abs(qx) - rx; az = np.abs(qz) - rz
    cx = np.clip(ax, 0, None); cz = np.clip(az, 0, None)
    cl = np.sqrt(cx * cx + cz * cz) + 1e-9
    m = cl > round_r
    qx = np.where(m, np.sign(qx) * (rx + cx / cl * round_r), qx)
    qz = np.where(m, np.sign(qz) * (rz + cz / cl * round_r), qz)
    ca, sa_ = math.cos(rot), math.sin(rot)
    wx = xc + qx * ca - qz * sa_; wz = zc + qx * sa_ + qz * ca
    P = np.empty(wx.shape + (3,)); N = np.empty(wx.shape + (3,))
    for idx in np.ndindex(wx.shape):
        p, n = _jsurf(float(wx[idx]), float(wz[idx])); P[idx] = p; N[idx] = n
    # edge distance (0 in the interior, 1 at the rounded border)
    rr = np.clip(np.maximum(np.abs(qx) / (w / 2), np.abs(qz) / (h / 2)), 0, 1)
    edge = sm((rr - 0.86) / 0.14)
    if top_flush:  # pocket flap sewn at top, free at bottom
        lf = lift * (0.22 + 0.78 * sm((V + 1.0) / 1.2)) * (1.0 - 0.60 * edge)
        lf = lf + sag * np.sin(np.pi * (U * 0.5 + 0.5)) * sm((V + 1.0) / 1.5) * (1 - edge)
    else:
        lf = lift * (1.0 - 0.55 * edge)
        lf = lf + sag * np.sin(np.pi * (U * 0.5 + 0.5)) * (1 - edge)
    out = P + N * lf[..., None]
    return _grid_obj(name, out, mat_, outward=N)

_flap_L = _patch_on_front("PocketFlap_L", 0.150, 1.046, 0.132, 0.050, SUIT, 0.0078, rot=-0.035, top_flush=True, sag=0.0012)
_flap_R = _patch_on_front("PocketFlap_R", -0.150, 1.046, 0.132, 0.050, SUIT, 0.0078, rot=0.035, top_flush=True, sag=0.0012)
_welt_L = _patch_on_front("BreastWelt_L", 0.172, 1.380, 0.094, 0.012, SUIT, 0.0034, rot=0.050, round_r=0.0035, nx=22, nz=8, sag=0.0004)
_jacket_extras = [_flap_L, _flap_R, _welt_L]
for _o in _jacket_extras:
    _vg = _o.vertex_groups.new(name="chest"); _vg.add(list(range(len(_o.data.vertices))), 1.0, "REPLACE")

def _button(name, centre, normal, r, h, mat_=BTN_M, seg=26):
    """domed horn button (dished centre, raised rim) sitting on the surface along normal."""
    centre = np.asarray(centre, float); n = _unit(np.array(normal, float))
    up = np.array([0.0, 0.0, 1.0]); ux = _unit(np.cross(up, n)); uz = _unit(np.cross(n, ux))
    rho = np.array([0.0, 0.22, 0.46, 0.66, 0.82, 0.92, 0.975, 1.0])
    prof = np.array([0.58, 0.62, 0.66, 0.72, 0.86, 0.90, 0.55, 0.06]) * h
    ang = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    P = np.empty((len(rho), seg, 3))
    for i, (rr, hh) in enumerate(zip(rho, prof)):
        for j, aa in enumerate(ang):
            P[i, j] = centre + ux * (math.cos(aa) * r * rr) + uz * (math.sin(aa) * r * rr) + n * (hh + 0.0006)
    # close the centre with a small fan ring (tiny radius) so there is no hole
    O = np.broadcast_to(n, P.shape).copy()
    return _grid_obj(name, P, mat_, wrap_u=True, outward=O)

def _buttonhole(name, x, z, length=0.025, width=0.0052, mat_=BTN_HOLE, tilt=0.0):
    """raised stitched buttonhole slit on the jacket front (sits on the +X front edge)."""
    n_u, n_v = 12, 5
    us = np.linspace(-1, 1, n_u); vs = np.linspace(-1, 1, n_v)
    U, V = np.meshgrid(us, vs)
    qx = U * length / 2; qz = V * width / 2 * np.sqrt(np.clip(1 - (U * 0.92) ** 6, 0.05, 1))
    ca, sa_ = math.cos(tilt), math.sin(tilt)
    wx = x + qx * ca - qz * sa_; wz = z + qx * sa_ + qz * ca
    P = np.empty(wx.shape + (3,)); N = np.empty(wx.shape + (3,))
    for idx in np.ndindex(wx.shape):
        p, n = _jsurf(float(wx[idx]), float(wz[idx])); P[idx] = p; N[idx] = n
    h = 0.0013 * (1 - 0.75 * sm((np.abs(V) - 0.35) / 0.65)) + 0.0008 * (1 - sm((np.abs(U) - 0.75) / 0.25))
    return _grid_obj(name, P + N * h[..., None], mat_, outward=N)

_btn_specs = [(1.146, -0.054, 0.0116, 0.0042), (1.040, -0.093, 0.0116, 0.0042)]
_front_btns = []
for i, (z, x, r, h) in enumerate(_btn_specs):
    p, n = _jsurf(x, z)
    _front_btns.append(_button(f"FrontButton_{i}", p, n, r, h))
_bh = [_buttonhole("Buttonhole_0", _xopen(1.146) + 0.026, 1.146, length=0.021, width=0.0042, tilt=0.05),
       _buttonhole("Buttonhole_1", _xopen(1.040) + 0.027, 1.040, length=0.021, width=0.0042, tilt=0.10)]
for _o in _front_btns + _bh:
    _vg = _o.vertex_groups.new(name="chest"); _vg.add(list(range(len(_o.data.vertices))), 1.0, "REPLACE")

# ================================================================== SHIRT FRONT
# analytic shirt front surface: below the upper chest it follows the jacket surface 9 mm inside; above z=1.50 it
# curves back from the barrel chest to the collar band at the neck (otherwise it would follow the jacket's neck funnel)
_SYZ = np.array([1.500, 1.520, 1.540, 1.560, 1.580, 1.600, 1.616, 1.630, 1.660])
_SY0 = np.array([-0.1740, -0.1600, -0.1460, -0.1280, -0.1070, -0.0860, -0.0710, -0.0600, -0.0500])
_SRX = np.array([0.232, 0.220, 0.205, 0.188, 0.165, 0.138, 0.115, 0.100, 0.085])
def _shirt_y(x, z):
    x = float(x); z = float(z)
    if z <= 1.500:
        return float(jacket_front_y(x, z)) + 0.009
    t = float(sm((z - 1.500) / 0.075))
    y_low = float(jacket_front_y(x, z)) + 0.009
    y0 = float(_cr(_SYZ, _SY0, z)); rxc = float(_cr(_SYZ, _SRX, z))
    y_up = y0 * (1.0 - 0.30 * (x / rxc) ** 2)
    return y_low * (1 - t) + y_up * t

_ZS = np.linspace(0.988, 1.622, 60)
_US = np.linspace(-1.0, 1.0, 37)
_SH = np.empty((len(_ZS), len(_US), 3)); _SHN = np.empty_like(_SH)
for i, z in enumerate(_ZS):
    half = float(_xopen(z)) + 0.034
    for j, u in enumerate(_US):
        x = u * half
        y = _shirt_y(x, z)
        # shirt details: placket, belly-side billow, tuck gathers above the belt, chest creases, bottom tuck
        plk = 0.0022 * sm((0.020 - abs(x)) / 0.004) * float(sm((1.61 - z) / 0.02))
        bil = 0.0020 * np.exp(-((abs(x) - 0.062) / 0.03) ** 2) * sm((1.16 - z) / 0.10) * sm((z - 0.99) / 0.03)
        wr = 0.0019 * np.cos(2 * np.pi * x / 0.040 + np.sign(x) * 0.7 + z * 26.0) * sm((1.075 - z) / 0.045) * sm((z - 0.995) / 0.02)
        ch = 0.0016 * np.cos((z - 1.34) * 2 * np.pi / 0.050 + abs(x) * 14.0) * sm((abs(x) - 0.020) / 0.020) * sm((1.49 - z) / 0.05) * sm((z - 1.24) / 0.05)
        tuck = 0.011 * sm((1.002 - z) / 0.012) + 0.010 * sm((z - 1.604) / 0.014)
        y += -plk - bil - wr - ch + tuck
        _SH[i, j] = (x, y, z)
        _SHN[i, j] = (x * 0.4, -1.0, 0.0)
shirt = _grid_obj("ShirtV", _SH, SHIRT, outward=_SHN)

# shirt placket buttons (peek out above the tie knot region when the tie sits slightly off-centre; cheap detail)
def _shirt_button_objs():
    out = []
    for z in (1.632, 1.085, 1.030):
        x = 0.0; y = _shirt_y(x, z) - 0.0024 - 0.0016 if z < 1.6 else float(jacket_front_y(x, z)) + 0.009 - 0.0024
        b = _button(f"ShirtBtn_{z:.3f}", (x, y, z), (0, -1, 0), 0.0048, 0.0016, SHIRT, seg=14)
        out.append(b)
    return out
_shirt_btns = []

# ================================================================== TIE + KNOT
_TIE_TIP = 0.9165
def _tie_hw(z):
    z = np.asarray(z, dtype=float)
    w = 0.0178 + (0.0442 - 0.0178) * sm((1.588 - z) / 0.50) ** 0.85
    taper = np.clip((z - _TIE_TIP) / (1.008 - _TIE_TIP), 0.0, 1.0) ** 0.80
    return np.where(z < 1.008, w * taper, w)

def _tie_fn(u, z):
    w = float(_tie_hw(z))
    xc = 0.0022 * np.sin((z - 0.92) * 5.2) * sm((1.30 - z) / 0.22)
    x = xc + u * w
    ys = _shirt_y(x, z)
    stand = 0.0064 + 0.0042 * float(sm((1.06 - z) / 0.12)) + 0.0062 * (1.0 - u * u) ** 0.75
    y = ys - stand
    dm = np.exp(-(u / 0.24) ** 2) * sm((z - 1.500) / 0.035) * sm((1.600 - z) / 0.02)
    y += 0.0054 * dm
    y -= 0.0022 * np.exp(-((abs(u) - 0.48) / 0.22) ** 2) * sm((z - 1.500) / 0.040) * sm((1.593 - z) / 0.03)
    y -= 0.0008 * np.sin(z * 52.0 + u * 3.0 + 0.4) * sm((1.20 - z) / 0.25) * (1.0 - u * u)
    y += 0.0058 * sm((abs(u) - 0.90) / 0.10)
    return (x, y, z)

_ZTI = np.concatenate([np.linspace(_TIE_TIP, 1.02, 34, endpoint=False), np.linspace(1.02, 1.594, 42)])
_ZTI = np.round(_ZTI, 5)
_UTI = np.linspace(-1.0, 1.0, 19)
_PTI = np.empty((len(_ZTI), len(_UTI), 3)); _NTI = np.empty_like(_PTI)
for i, z in enumerate(_ZTI):
    for j, u in enumerate(_UTI):
        _PTI[i, j] = _tie_fn(u, float(z)); _NTI[i, j] = (u * 0.3, -1.0, 0.0)
tie = _grid_obj("Tie", _PTI, TIE, outward=_NTI)

# tie knot: boxy loft perched on the shirt between the collar wings, with a front pinch
_KT = [(1.6390, 0.0158, 0.0070), (1.6350, 0.0204, 0.0104), (1.6285, 0.0236, 0.0124), (1.6195, 0.0248, 0.0136),
       (1.6100, 0.0242, 0.0140), (1.6015, 0.0222, 0.0136), (1.5935, 0.0192, 0.0122), (1.5870, 0.0156, 0.0096),
       (1.5825, 0.0108, 0.0060)]
def _knot_mesh():
    seg = 40; rings = []
    for z, rx, ry in _KT:
        yc = _shirt_y(0.0, z) - 0.0122 - 0.0010 * (1.64 - z) / 0.06
        rings.append((z, rx, ry, 0.0, yc))
    ob = ellip_loft("TieKnot", rings, seg=seg, mat_=TIE, subdiv=0)
    for v in ob.data.vertices:
        x, y, z = v.co
        # pinched crease down the front centre of the lower knot
        if y < _shirt_y(0.0, z) - 0.0162:
            v.co.y += 0.0015 * math.exp(-(x / 0.005) ** 2) * float(sm((1.625 - z) / 0.02))
    ob.data.update(); smooth(ob)
    return ob
knot = _knot_mesh()

# ================================================================== SHIRT COLLAR (band + spread wings)
def _collar_band_mesh():
    C = (0.0, 0.010)
    rings = [(1.606, 0.0820, 0.0790), (1.618, 0.0810, 0.0780), (1.632, 0.0792, 0.0760), (1.645, 0.0770, 0.0734),
             (1.655, 0.0754, 0.0712), (1.662, 0.0742, 0.0698), (1.665, 0.0728, 0.0682)]
    seg = 52; ang = np.linspace(0, 2 * np.pi, seg + 1)
    P = np.empty((len(rings), seg + 1, 3))
    for i, (z, rx, ry) in enumerate(rings):
        for j, a in enumerate(ang):
            s, c = math.sin(a), math.cos(a)
            P[i, j] = (C[0] + rx * s, C[1] - ry * c, z)
    O = P - np.array([C[0], C[1], 0.0]); O[..., 2] = 0.0
    return _grid_obj("ShirtCollar", P, SHIRT, wrap_u=True, outward=O)
collar = _collar_band_mesh()

def _wing_mesh(side):
    """spread collar leaf: from the knot-side opening edge, over the shirt front to the pointed tip (a=0),
    sweeping around the neck under the jacket collar to the back centre (a=1)."""
    na, nb = 30, 9
    A = np.linspace(0.0, 1.0, na + 1)
    az = np.array([0.00, 0.12, 0.28, 0.46, 0.66, 0.85, 1.00])
    bx = np.array([0.0685, 0.0755, 0.0680, 0.0520, 0.0320, 0.0125, 0.0])
    bz = np.array([1.5710, 1.5950, 1.6215, 1.6380, 1.6455, 1.6510, 1.6545])
    xb = _cr(az, bx, A); zb = _cr(az, bz, A)
    yb = np.empty_like(A)
    for i, (aa, xx, zz) in enumerate(zip(A, xb, zb)):
        if aa <= 0.30:
            yb[i] = _shirt_y(xx, zz) - 0.0042          # 4.2 mm proud of the shirt
        elif aa <= 0.46:
            t = (aa - 0.30) / 0.16
            y_f = _shirt_y(xx, zz) - 0.0042
            y_side = 0.010 - 0.065 * math.cos(t * 1.15)
            yb[i] = y_f * (1 - sm(t)) + y_side * sm(t)
        else:
            t = (aa - 0.46) / 0.54
            yb[i] = 0.004 + (0.010 + 0.0775 - 0.004) * float(sm(t)) ** 0.85
    th0 = 0.27
    P = np.empty((nb + 1, na + 1, 3)); O = np.empty_like(P)
    for j, aa in enumerate(A):
        th = th0 + (np.pi - th0) * aa
        T = np.array([side * 0.0744 * math.sin(th), 0.010 - 0.0698 * math.cos(th), 1.6675 - 0.004 * aa])
        B = np.array([side * xb[j], yb[j], zb[j]])
        bow = 0.011 * float(sm((0.30 - aa) / 0.30))
        for i in range(nb + 1):
            b = i / nb
            p = T * (1 - b) + B * b
            rad = np.array([p[0], p[1] - 0.010, 0.0]); rad = rad / max(np.linalg.norm(rad), 1e-9)
            bl = 0.0052 * math.sin(math.pi * b) * float(sm((0.82 - aa) / 0.45)) + 0.0015 * float(sm((b - 0.88) / 0.12))
            p = p + rad * bl
            p[0] -= side * bow * math.sin(math.pi * b)       # bow the opening edge in toward the tie knot
            if aa <= 0.46 and p[1] < 0:      # never sink behind the shirt surface on the front part
                lim = _shirt_y(p[0], p[2]) - 0.0028
                if p[1] > lim: p[1] = lim
            P[i, j] = p; O[i, j] = rad + np.array([0.0, -0.5, 0.0])
    return _grid_obj(f"CollarWing_{'L' if side > 0 else 'R'}", P, SHIRT, outward=O)
wings = [_wing_mesh(1), _wing_mesh(-1)]

# ================================================================== LAPELS (notch lapels folded over the open fronts)
_LWZ = np.array([1.165, 1.175, 1.195, 1.230, 1.280, 1.340, 1.400, 1.450, 1.485, 1.500, 1.508, 1.514, 1.519,
                 1.524, 1.530, 1.538, 1.548, 1.558, 1.568, 1.585, 1.605, 1.625, 1.646])
_LWW = np.array([0.003, 0.011, 0.025, 0.046, 0.064, 0.076, 0.083, 0.086, 0.0875, 0.0860, 0.0770, 0.0620, 0.0550,
                 0.0560, 0.0610, 0.0665, 0.0705, 0.0715, 0.0680, 0.0580, 0.0460, 0.0360, 0.0220])

def _lapel_pt(side, f, z):
    xo = float(_xopen(z)); w = float(_cr(_LWZ, _LWW, z))
    x = xo + f * w
    yj = float(jacket_front_y(x, z))
    hf = 0.55 + 0.45 * float(sm((z - 1.17) / 0.12))
    lift = 0.0028 + 0.0054 * math.exp(-(f / 0.30) ** 2) * hf
    nf = float(sm((z - 1.5055) / 0.005)) * float(sm((1.5335 - z) / 0.005))
    lift *= 1.0 - 0.55 * nf
    lift *= 1.0 - 0.62 * float(sm((f - 0.925) / 0.075))      # edge rolls back down onto the chest
    lift *= 1.0 - 0.45 * float(sm((1.174 - z) / 0.006))      # lower point merges into the front edge
    return np.array([side * x, yj - lift, z])

def _lapel_mesh(side):
    zs = np.unique(np.round(np.concatenate([np.linspace(1.168, 1.480, 38, endpoint=False),
                                            np.linspace(1.480, 1.562, 30, endpoint=False),
                                            np.linspace(1.562, 1.646, 13)]), 5))
    fs = np.linspace(0.0, 1.0, 13)
    P = np.empty((len(zs), len(fs), 3)); O = np.empty_like(P)
    for i, z in enumerate(zs):
        for j, f in enumerate(fs):
            P[i, j] = _lapel_pt(side, f, float(z)); O[i, j] = (0.0, -1.0, 0.0)
    return _grid_obj(f"Lapel_{'L' if side > 0 else 'R'}", P, SUIT, outward=O)
lapels = [_lapel_mesh(1), _lapel_mesh(-1)]

# --- flag lapel pin on his left lapel (+X): bevelled gold frame, waving enamel stripes, blue canton, stars
def _flag_pin():
    out = []
    zc, fc = 1.482, 0.54
    p0 = _lapel_pt(1, fc, zc)
    e = 2e-3
    tx = _unit(_lapel_pt(1, fc + 0.04, zc) - _lapel_pt(1, fc - 0.02, zc))    # outward along lapel width
    tz = _unit(_lapel_pt(1, fc, zc + 0.006) - _lapel_pt(1, fc, zc - 0.006)) # up the chest
    nrm = _unit(np.cross(tx, tz))
    if nrm[1] > 0: nrm = -nrm
    tx = _unit(tx - nrm * float(tx @ nrm))
    tz = _unit(np.cross(nrm, tx))
    if tz[2] < 0: tz = -tz
    # slight diagonal cant like a real lapel pin (waving-flag pin canted on the lapel)
    ca, sa_ = math.cos(math.radians(30.0)), math.sin(math.radians(30.0))
    tx2 = tx * ca + tz * sa_; tz2 = -tx * sa_ + tz * ca
    tx, tz = _unit(tx2), _unit(tz2)
    ctr = p0 + nrm * 0.0022
    def loc(u, v, h):
        # waving flag: gentle ripple along u
        wave = 0.0011 * math.sin(u * 11.5 + 0.6) * (0.35 + 0.65 * (u + 1) * 0.5)
        return ctr + tx * u + tz * v + nrm * (h + wave)
    # gold base plate (rounded rect) with bevel
    HW, HH = 0.0110, 0.0071
    us = np.linspace(-1, 1, 17); vs = np.linspace(-1, 1, 13)
    U, V = np.meshgrid(us, vs)
    sx = np.sign(U) * np.abs(U) ** 0.42; sz = np.sign(V) * np.abs(V) ** 0.42
    bx = sx * (HW - 0.0008) + np.sign(sx) * 0.0008; bz = sz * (HH - 0.0006) + np.sign(sz) * 0.0006
    rr = np.maximum(np.abs(U), np.abs(V))
    hh = 0.0002 + 0.0015 * (1.0 - sm((rr - 0.80) / 0.20))
    P = np.empty(U.shape + (3,))
    for idx in np.ndindex(U.shape): P[idx] = loc(float(bx[idx]), float(bz[idx]), float(hh[idx]))
    P2 = P + nrm * 0.0000
    out.append(_grid_obj("pin_border", P2, PIN_GOLD, outward=np.broadcast_to(nrm, P.shape).copy()))
    # white enamel field (base for stripes)
    FW, FH = 0.0094, 0.0056
    us = np.linspace(-1, 1, 21); vs = np.linspace(-1, 1, 27)
    U, V = np.meshgrid(us, vs)
    P = np.empty(U.shape + (3,))
    h0 = 0.0015
    for idx in np.ndindex(U.shape): P[idx] = loc(float(U[idx]) * FW, float(V[idx]) * FH, h0)
    out.append(_grid_obj("pin_white", P, PIN_WHITE, outward=np.broadcast_to(nrm, P.shape).copy()))
    # 7 red stripes (13-stripe flag: 7 red / 6 white; top & bottom stripes red)
    stripe_h = 2 * FH / 13.0
    for k in range(0, 13, 2):  # red rows 0,2,..12 from top
        v_top = FH - k * stripe_h; v_bot = v_top - stripe_h
        u_left = -FW
        n_us = 15 if k >= 7 else 9
        left = u_left if k >= 7 else (-FW + 0.40 * 2 * FW)
        uu = np.linspace(left + 0.0004, FW - 0.0003, n_us)
        vv = np.linspace(v_bot + 0.00022, v_top - 0.00022, 3)
        UU, VV = np.meshgrid(uu, vv)
        P = np.empty(UU.shape + (3,))
        for idx in np.ndindex(UU.shape): P[idx] = loc(float(UU[idx]), float(VV[idx]), h0 + 0.00036)
        out.append(_grid_obj(f"pin_red{k // 2 + 1}", P, PIN_RED, outward=np.broadcast_to(nrm, P.shape).copy()))
    # blue canton
    cu1 = -FW + 0.0003; cu2 = -FW + 0.40 * 2 * FW - 0.0002
    cv1 = FH - 7 * stripe_h + 0.0002; cv2 = FH - 0.0003
    UU, VV = np.meshgrid(np.linspace(cu1, cu2, 9), np.linspace(cv1, cv2, 8))
    P = np.empty(UU.shape + (3,))
    for idx in np.ndindex(UU.shape): P[idx] = loc(float(UU[idx]), float(VV[idx]), h0 + 0.00058)
    out.append(_grid_obj("pin_blue", P, PIN_BLUE, outward=np.broadcast_to(nrm, P.shape).copy()))
    # suggestion of stars: 3 rows of tiny raised white dots in the canton (alternating 3 / 2)
    star_pts = []
    for r_, n_ in ((0, 3), (1, 2), (2, 3)):
        for q in range(n_):
            uu = cu1 + (q + (0.5 if n_ == 2 else 0.0) + 0.5) / 3.0 * (cu2 - cu1)
            vv = cv2 - (r_ + 0.5) / 3.0 * (cv2 - cv1)
            star_pts.append((uu, vv))
    bm = bmesh.new()
    for uu, vv in star_pts:
        c = loc(uu, vv, h0 + 0.0010); bmesh.ops.create_uvsphere(bm, u_segments=6, v_segments=3, radius=0.00052, matrix=Matrix.Translation(Vector(c)))
    out.append(bm_object("pin_stars", bm, PIN_WHITE))
    return out
pin_objs = _flag_pin()

# ================================================================== ARMS: ball-joint suit sleeves
# Rigid overlapping pieces: shoulder cap + upper sleeve rigid to upper_arm, elbow pivot ball rigid to upper_arm,
# forearm sleeve rigid to forearm.  Sculpted elbow/armpit/wrist compression folds instead of plain tubes.
def _frames(pts, side):
    P = np.array(pts, dtype=float); n = len(P)
    T = np.gradient(P, axis=0); T = _unit(T)
    fy = np.array([0.0, -1.0, 0.0])
    F = _unit(fy[None, :] - T * (T @ fy)[:, None])
    E = np.cross(F, T)
    if side < 0: E = -E     # make E point outward (+X on his left arm, -X on his right arm)
    E = _unit(E)
    F = _unit(np.cross(T, E)) * -1.0
    # verify F points to the front (-Y)
    if F[n // 2, 1] > 0: F = -F
    return P, T, E, F

def _resample(ctrl, rads, nrows, side=1, extra_rads=None):
    C = np.array(ctrl, dtype=float); R = np.array(rads, dtype=float)
    if side < 0: C = C * np.array([-1.0, 1.0, 1.0])
    d = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); d = d / d[-1]
    ts = np.linspace(0.0, 1.0, nrows)
    out = np.stack([_cr(d, C[:, k], ts) for k in range(3)], axis=1)
    rr = _cr(d, R, ts)
    er = None
    if extra_rads is not None:
        er = _cr(d, np.array(extra_rads, dtype=float), ts)
    return out, rr, er

def _limb_rows(ctrl, rads, nrows, seg, side, disp_fn=None, extra_rads=None):
    """returns P[nrows, seg+1, 3] (closed ring: last column == first), centre points and frames.
    rads are outward(E)-axis radii; front-axis radius = rads*extra_rads."""
    out, rr, er = _resample(ctrl, rads, nrows, side, extra_rads)
    Pc, T, E, F = _frames(out, side)
    A = np.linspace(0.0, 2 * np.pi, seg + 1)
    rows = []
    for i in range(nrows):
        rf = rr[i] * (er[i] if er is not None else 1.0)
        ring = Pc[i][None, :] + E[i][None, :] * (np.cos(A) * rr[i])[:, None] + F[i][None, :] * (np.sin(A) * rf)[:, None]
        if disp_fn is not None:
            dv = disp_fn(A, i / (nrows - 1), i, nrows)
            ring = ring + (E[i][None, :] * np.cos(A)[:, None] + F[i][None, :] * np.sin(A)[:, None]) * dv[:, None]
        rows.append(ring)
    P = np.stack(rows, axis=0)
    return P, Pc, E, F, T

# ---- upper sleeve (shoulder cap + upper arm to just past the elbow pivot)
ARM_UP_CTRL = [(0.198, 0.000, 1.566), (0.210, -0.001, 1.559), (0.222, -0.002, 1.548), (0.234, -0.003, 1.531),
               (0.245, -0.004, 1.508), (0.255, -0.007, 1.478), (0.264, -0.010, 1.448), (0.274, -0.012, 1.415),
               (0.284, -0.014, 1.386), (0.294, -0.015, 1.355), (0.303, -0.016, 1.325), (0.312, -0.017, 1.298),
               (0.323, -0.018, 1.266)]
ARM_UP_RAD = [0.016, 0.036, 0.053, 0.064, 0.0690, 0.0705, 0.0695, 0.0675, 0.0658, 0.0645, 0.0630, 0.0610, 0.0590]
ARM_UP_FR = [0.95, 0.95, 0.95, 0.95, 0.95, 0.96, 0.96, 0.96, 0.96, 0.96, 0.96, 0.96, 0.96]

def _disp_upper(A, t, i, n):
    # A: angle array (0 outer, +pi/2 front, pi inner, -pi/2 back); t: 0 shoulder top -> 1 elbow
    z = 1.566 - 0.300 * t
    d = np.zeros_like(A)
    # compression folds above/behind the elbow
    m1 = float(sm((1.370 - z) / 0.035)) * float(sm((z - 1.262) / 0.018))
    d += 0.0019 * m1 * np.cos((z - 1.320) * 2 * np.pi / 0.040 + 0.85 * np.sin(A + 0.6)) * (0.60 + 0.40 * np.cos(A + 2.35))
    # armpit / inner-bicep diagonal drag creases
    m2 = float(sm((z - 1.345) / 0.03)) * float(sm((1.480 - z) / 0.05))
    d += 0.0015 * m2 * np.exp(-((A - np.pi) / 0.95) ** 2) * np.cos((z - 1.41) * 2 * np.pi / 0.055 - (A - np.pi) * 1.3)
    # soft sleeve-head fullness + gentle asymmetry
    d += 0.0006 * float(sm((0.14 - t) / 0.10)) * np.cos(A * 2.0)
    d += 0.0006 * np.cos(z * 2 * np.pi / 0.08 + A * 1.0 + 0.8) * float(sm((1.44 - z) / 0.08)) * float(sm((z - 1.29) / 0.03))
    return d

# ---- forearm sleeve (elbow pivot -> wrist with a turned-in rim)
ARM_FO_CTRL = [(0.330, -0.012, 1.288), (0.329, -0.017, 1.274), (0.3272, -0.023, 1.256), (0.3252, -0.030, 1.236),
               (0.3225, -0.040, 1.205), (0.3195, -0.049, 1.178), (0.3175, -0.054, 1.160), (0.314, -0.062, 1.138),
               (0.3105, -0.072, 1.110), (0.3075, -0.081, 1.084), (0.305, -0.089, 1.064), (0.304, -0.094, 1.052),
               (0.3036, -0.0965, 1.045), (0.3035, -0.0970, 1.0425)]
ARM_FO_RAD = [0.0450, 0.0510, 0.0575, 0.0612, 0.0610, 0.0592, 0.0575, 0.0550, 0.0528, 0.0502, 0.0486, 0.0476, 0.0452, 0.0432]
ARM_FO_FR = [0.96] * 14

def _disp_fore(A, t, i, n):
    z = 1.288 - 0.2455 * t
    d = np.zeros_like(A)
    # back-of-elbow bunching folds
    m1 = float(sm((1.272 - z) / 0.020)) * float(sm((z - 1.125) / 0.06))
    d += 0.0018 * m1 * (0.60 - 0.40 * np.sin(A)) * np.cos((z - 1.225) * 2 * np.pi / 0.038 + 0.5 * np.sin(A + 0.4)) * float(sm((z - 1.14) / 0.05))
    # wrist compression folds
    m2 = float(sm((1.150 - z) / 0.02)) * float(sm((z - 1.050) / 0.012))
    d += 0.0013 * m2 * np.cos((z - 1.098) * 2 * np.pi / 0.036 + 0.45 * A + 0.3)
    # a long soft drape crease down the inner sleeve
    d += 0.0010 * np.exp(-((A - 2.6) / 0.45) ** 2) * np.cos((z - 1.15) * 2 * np.pi / 0.09) * float(sm((1.27 - z) / 0.03))
    return d

def _arm_ball(name, c, r, seg=36, rings=22):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    for v in bm.verts:
        v.co = Vector((c[0] + v.co.x * r[0], c[1] + v.co.y * r[1], c[2] + v.co.z * r[2]))
    return bm_object(name, bm, SUIT)

ELBOW_C = (0.328, -0.018, 1.275)
_SEG = 46
def sleeve_set(side, sx):
    tag = "L" if sx > 0 else "R"
    # --- shoulder cap + upper sleeve (single continuous loft; its top ring starts ~2cm above the shoulder pivot
    #     so the dome tucks into the jacket shoulder and takes the place of the old separate shoulder ball)
    P, Pc, E, F, T = _limb_rows(ARM_UP_CTRL, ARM_UP_RAD, 40, _SEG, sx, disp_fn=_disp_upper, extra_rads=ARM_UP_FR)
    Pi = P.copy(); Pi[0] = Pc[0] + (P[0] - Pc[0]) * 0.35 - T[0] * 0.004     # rounded dome tip
    out_ref = Pi - Pc[:, None, :]
    sh_up = _grid_obj("SleeveUp_" + tag, Pi, SUIT, outward=out_ref)
    # --- elbow pivot ball (rigid to upper_arm, centred on the elbow joint)
    el = _arm_ball("ElBall_" + tag, (ELBOW_C[0] * sx, ELBOW_C[1], ELBOW_C[2]), (0.0550, 0.0570, 0.0585))
    # --- forearm sleeve (starts inside the elbow ball, ends at the wrist with a turned-in opening rim)
    nf = 44
    Pf, Pcf, Ef, Ff, Tf = _limb_rows(ARM_FO_CTRL, ARM_FO_RAD, nf, _SEG, sx, disp_fn=_disp_fore, extra_rads=ARM_FO_FR)
    c_end = Pcf[-1]; radial = Pf[-1] - c_end[None, :]
    rim1 = c_end[None, :] + radial * 0.90 - Tf[-1][None, :] * (-0.0045)      # fold inward, 4.5mm up into the sleeve
    rim2 = c_end[None, :] + radial * 0.76 - Tf[-1][None, :] * (-0.0105)
    Pf = np.concatenate([Pf, rim1[None], rim2[None]], axis=0)
    Pc_ref = np.concatenate([Pcf, Pcf[-1][None], Pcf[-1][None]], axis=0)
    fo = _grid_obj("SleeveFore_" + tag, Pf, SUIT, outward=(Pf - Pc_ref[:, None, :]))
    # --- 4 horn cuff buttons up the outer-back of the forearm sleeve
    btns = []
    for bi, zb in enumerate((1.129, 1.112, 1.095, 1.078)):
        trow = (1.288 - zb) / 0.2455 * (nf - 1.0)
        r0 = int(np.clip(math.floor(trow), 0, nf - 2)); fr = trow - r0
        row = Pf[r0] * (1 - fr) + Pf[r0 + 1] * fr
        Ec = Ef[r0] * (1 - fr) + Ef[r0 + 1] * fr
        Fc = Ff[r0] * (1 - fr) + Ff[r0 + 1] * fr
        aa = -0.52          # outer-back of the sleeve
        jj = (aa / (2 * np.pi) * _SEG) % _SEG
        j0 = int(math.floor(jj)); fj = jj - j0
        sp = row[j0] * (1 - fj) + row[(j0 + 1) % _SEG] * fj
        nrm = _unit(Ec * math.cos(aa) + Fc * math.sin(aa))
        btns.append(_button(f"SleeveBtn_{tag}{bi}", sp + nrm * 0.0002, nrm, 0.0064, 0.0026, BTN_M, seg=16))
    return {"up": [sh_up, el], "fore": [fo] + btns}
SLV_L = sleeve_set("L", 1); SLV_R = sleeve_set("R", -1)

# ================================================================== SHIRT CUFFS + CUFFLINKS
CUFF_PTS_L = [(0.3058, -0.0910, 1.066), (0.3048, -0.0962, 1.049), (0.3040, -0.0998, 1.034),
              (0.3034, -0.1023, 1.022), (0.3032, -0.1030, 1.018)]
CUFF_RAD = [0.0106, 0.0112, 0.0119, 0.0124, 0.0116]
def _cuff_mesh(side):
    tag = "L" if side > 0 else "R"
    pts = CUFF_PTS_L if side > 0 else mirror_pts(CUFF_PTS_L)
    tube = tube_loft("CuffTmp_" + tag, pts, CUFF_RAD, seg=24, mat_=SHIRT, subdiv=0)
    zc = 1.0415
    xc = (0.3042 if side > 0 else -0.3042)
    yc = -0.0985
    # cufflink: little gold disc on the outer face of the cuff
    lnk = _button("CuffLinkTmp_" + tag, (xc + side * 0.0108, yc, zc), (side, 0.0, 0.0), 0.0042, 0.0024, CUFFLINK_M, seg=14)
    ob = join_objects([tube, lnk], "Cuff_" + tag)
    return ob
cuff_L = _cuff_mesh(1); cuff_R = _cuff_mesh(-1)

# ================================================================== HANDS (tiny CC0 hands, 15 finger bones per hand) + nails
HAND_V = np.array([tuple(v.co) for v in BASE["hand"].vertices])
HAND_HC = np.array([(HAND_V[:, 0].min() + HAND_V[:, 0].max()) / 2,
                    (HAND_V[:, 1].min() + HAND_V[:, 1].max()) / 2, HAND_V[:, 2].max()])
HAND_SCALE = (0.224, 0.224, 0.224)   # tiny Trump hands: ~6.3 cm wrist-to-fingertip, uniform / proportional fingers
def _hq(p):
    return (np.atleast_2d(np.asarray(p, dtype=float)) - HAND_HC) * np.array(HAND_SCALE)
def _hw(q, side):
    q = np.atleast_2d(np.asarray(q, dtype=float)); out = np.empty_like(q)
    if side > 0:      # left hand (+X): palm faces -X, thumb forward -Y
        out[:, 0] = -q[:, 1] + 0.303; out[:, 1] = -q[:, 0] - 0.103
    else:             # right hand (-X): palm faces +X, thumb forward -Y
        out[:, 0] = q[:, 1] - 0.303; out[:, 1] = -q[:, 0] - 0.103
    out[:, 2] = q[:, 2] + 1.030
    return out
# digit centerlines in the CC0 hand asset space: knuckle, proximal, middle, tip
DIGIT_DEF = {
    "thumb":  [(1.440, 0.030, 0.305), (1.462, 0.033, 0.292), (1.482, 0.034, 0.266), (1.498, 0.034, 0.232)],
    "index":  [(1.463, 0.017, 0.318), (1.462, 0.023, 0.290), (1.458, 0.025, 0.240), (1.455, 0.024, 0.163)],
    "middle": [(1.433, 0.016, 0.322), (1.429, 0.022, 0.288), (1.425, 0.024, 0.235), (1.421, 0.024, 0.148)],
    "ring":   [(1.401, 0.017, 0.318), (1.397, 0.023, 0.285), (1.393, 0.026, 0.235), (1.391, 0.030, 0.158)],
    "pinky":  [(1.370, 0.019, 0.315), (1.365, 0.026, 0.280), (1.360, 0.030, 0.240), (1.353, 0.033, 0.187)],
}
FINGER_BONES = {}; FINGER_PATHS = {}
for side_ in (1, -1):
    s_ = "L" if side_ > 0 else "R"
    for digit_, pts_ in DIGIT_DEF.items():
        wp_ = _hw(_hq(np.array(pts_)), side_)
        FINGER_PATHS[(side_, digit_)] = wp_
        for j_ in range(3):
            nm_ = f"{digit_}.{j_ + 1:02d}.{s_}"
            par_ = f"hand.{s_}" if j_ == 0 else f"{digit_}.{j_ - 0:02d}.{s_}"
            FINGER_BONES[nm_] = (tuple(wp_[j_]), tuple(wp_[j_ + 1]), par_)

def hand_mesh(side):
    me = BASE["hand"].copy(); me.name = f"Hand_{'L' if side > 0 else 'R'}"
    vv = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", vv); vv = vv.reshape(-1, 3)
    world = _hw(_hq(vv), side)
    me.vertices.foreach_set("co", world.ravel()); me.update()
    for p_ in me.polygons: p_.use_smooth = True
    ob = link(bpy.data.objects.new(me.name, me)); me.materials.append(SKIN)
    return ob
hand_L = hand_mesh(1); hand_R = hand_mesh(-1)

def assign_hand_weights(ob, side):
    s = "L" if side > 0 else "R"
    bones = [(f"hand.{s}", np.array([0.303 * side, -0.103, 1.032]), np.array([0.303 * side, -0.106, 0.935]))]
    for digit in ("thumb", "index", "middle", "ring", "pinky"):
        wp = FINGER_PATHS[(side, digit)]
        for j in range(3):
            bones.append((f"{digit}.{j + 1:02d}.{s}", wp[j], wp[j + 1]))
    Pn = np.array([tuple(v.co) for v in ob.data.vertices])
    D = np.empty((len(Pn), len(bones)))
    for bi, (_, a, b) in enumerate(bones):
        ab = b - a; tt = np.clip(((Pn - a) @ ab) / (np.dot(ab, ab) + 1e-12), 0.0, 1.0)
        D[:, bi] = np.linalg.norm(Pn - (a + ab[None, :] * tt[:, None]), axis=1)
    W = 1.0 / np.power(D + 0.00055, 8.0)
    idx = np.argsort(-W, axis=1)[:, :2]
    topW = np.take_along_axis(W, idx, axis=1); topW /= topW.sum(1, keepdims=True)
    buckets = {}
    for k in range(2):
        bi = idx[:, k]; wq = np.round(topW[:, k] * 50) / 50.0
        groups = {}
        for vi, w in enumerate(wq):
            if w <= 0.001: continue
            key = (int(bi[vi]), float(w))
            groups.setdefault(key, []).append(vi)
        for (bi_, w_), verts in groups.items():
            buckets.setdefault(bones[bi_][0], []).append((w_, verts))
    for bn, items in buckets.items():
        vg = ob.vertex_groups.new(name=bn)
        for w_, verts in items:
            vg.add(verts, w_, "REPLACE")
assign_hand_weights(hand_L, 1); assign_hand_weights(hand_R, -1)

def nail_objs(side):
    s = "L" if side > 0 else "R"; out = []
    for digit, pts in DIGIT_DEF.items():
        tip = np.array(pts[-1]); prev = np.array(pts[-2]); d = tip - prev; d = d / (np.linalg.norm(d) + 1e-9)
        center = tip - d * 0.011 + np.array([0.0, -0.0080, 0.0])
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=1.0)
        for v in bm.verts:
            loc = np.array([v.co.x * 0.0056, v.co.y * 0.0020, v.co.z * 0.0090]) + center
            w = _hw(_hq(loc), side)[0]; v.co = tuple(w)
        me = bpy.data.meshes.new(f"nail_{digit}_{s}"); bm.to_mesh(me); bm.free()
        for p_ in me.polygons: p_.use_smooth = True
        me.materials.append(NAIL); ob = link(bpy.data.objects.new(me.name, me)); out.append((ob, f"{digit}.03.{s}"))
    return out
nails = nail_objs(1) + nail_objs(-1)

deltoids = []

# ================================================================== TROUSERS (seat + creased full-cut legs)
_PZ  = np.array([0.756, 0.762, 0.770, 0.778, 0.790, 0.805, 0.825, 0.855, 0.890, 0.930, 0.965, 0.990, 1.010])
_PRX = np.array([0.040, 0.100, 0.148, 0.172, 0.196, 0.213, 0.224, 0.232, 0.237, 0.2385, 0.2388, 0.2390, 0.2385])
_PDF = np.array([0.060, 0.120, 0.170, 0.196, 0.213, 0.217, 0.2235, 0.228, 0.235, 0.241, 0.2465, 0.2485, 0.2495])
_PDB = np.array([0.020, 0.050, 0.085, 0.110, 0.128, 0.139, 0.146, 0.149, 0.150, 0.1508, 0.1515, 0.1515, 0.1515])
_PNE = 2.42
def _seat_y_front(x, z):
    scalar = np.isscalar(x) and np.isscalar(z)
    x = np.asarray(x, dtype=float); z = np.asarray(z, dtype=float)
    rx = _cr(_PZ, _PRX, z); df = _cr(_PZ, _PDF, z)
    e = 2.0 / _PNE
    u = np.clip(np.abs(x) / rx, 0.0, 0.999)
    s = u ** (1.0 / e); c = np.sqrt(np.maximum(0.0, 1.0 - s * s))
    out = -df * c ** e
    return float(out) if scalar else out

def _seat_mesh():
    zs = np.unique(np.round(np.concatenate([np.linspace(0.756, 0.80, 12, endpoint=False),
                                            np.linspace(0.80, 0.96, 24, endpoint=False),
                                            np.linspace(0.96, 1.010, 8)]), 5))
    nu = 96
    a = np.linspace(0, 2 * np.pi, nu + 1)
    e = 2.0 / _PNE
    rows = []
    for z in zs:
        rx = float(_cr(_PZ, _PRX, z)); df = float(_cr(_PZ, _PDF, z)); db = float(_cr(_PZ, _PDB, z))
        s = np.sin(a); c = np.cos(a)
        x = rx * np.sign(s) * np.abs(s) ** e
        y = np.where(c >= 0, -df * np.abs(c) ** e, db * np.abs(c) ** e)
        sa = np.where(a <= np.pi, a, a - 2 * np.pi)
        fly = 0.0014 * np.exp(-(sa / 0.07) ** 2) * float(sm((z - 0.84) / 0.04)) * float(sm((1.005 - z) / 0.01))
        fold = 0.0014 * np.sin((z - 0.80) * 2 * np.pi / 0.07 + sa * 2.0) * float(sm((0.93 - z) / 0.04)) * np.exp(-((np.abs(sa) - 0.85) / 0.55) ** 2)
        y = y + (fly + fold) * np.abs(c)
        rows.append(np.stack([x, y, np.full_like(x, z)], axis=1))
    # tuck the rounded bottom inside the legs: close with a centre-fan row
    rows.insert(0, np.tile(np.array([[0.0, -0.020, 0.752]]), (nu + 1, 1)))
    P = np.stack(rows, axis=0)
    O = np.concatenate([P[:, :, :2], np.zeros_like(P[:, :, 2:])], axis=2)
    O[:, :, 2] = (P[:, :, 2] - 0.90) * 0.5
    return _grid_obj("TrouserSeat", P, SUIT, outward=O)
pelvis = _seat_mesh()

LEG_CTRL = [(0.106, 0.000, 0.950), (0.111, -0.003, 0.860), (0.115, -0.007, 0.740), (0.117, -0.011, 0.620),
            (0.1175, -0.012, 0.560), (0.118, -0.009, 0.500), (0.119, -0.004, 0.430), (0.120, 0.000, 0.360),
            (0.120, 0.001, 0.280), (0.120, -0.001, 0.200), (0.119, -0.004, 0.140), (0.119, -0.005, 0.100),
            (0.119, -0.005, 0.074)]
LEG_RAD = [0.121, 0.123, 0.116, 0.107, 0.102, 0.099, 0.097, 0.096, 0.094, 0.092, 0.091, 0.092, 0.094]
LEG_FR  = [1.04, 1.04, 1.03, 1.02, 1.01, 1.00, 1.00, 1.00, 0.99, 0.98, 0.97, 0.96, 0.95]

def _disp_leg(A, t, side):
    z = 0.950 - 0.876 * t
    d = np.zeros_like(A)
    # pressed front + back creases
    cr_w = float(sm((z - 0.075) / 0.03)) * (0.65 + 0.35 * float(sm((0.80 - z) / 0.25)))
    d += 0.0040 * cr_w * np.exp(-((A - np.pi / 2) / 0.062) ** 2)
    d += 0.0034 * cr_w * np.exp(-((A + np.pi / 2) / 0.066) ** 2)
    # knee: back-of-knee compression folds, front knee easing
    mk = float(sm((0.60 - z) / 0.03)) * float(sm((z - 0.44) / 0.05))
    d -= 0.0019 * mk * np.exp(-((A + np.pi / 2) / 0.75) ** 2) * np.cos((z - 0.53) * 2 * np.pi / 0.036 + 0.4 * A)
    d += 0.0010 * mk * np.exp(-((A - np.pi / 2) / 0.6) ** 2) * np.cos((z - 0.54) * 2 * np.pi / 0.05)
    # break folds / stacking above the shoe
    mb = float(sm((0.185 - z) / 0.035)) * float(sm((z - 0.070) / 0.008))
    wob = 0.55 + 0.45 * np.cos(A - np.pi / 2)
    d += 0.0031 * mb * wob * np.cos((z - 0.075) * 2 * np.pi / 0.043 + 0.9 * np.sin(A + 0.5))
    d += 0.0016 * mb * wob * np.cos((z - 0.090) * 2 * np.pi / 0.075 - 0.5 * A + 0.2)
    # inner thigh drape
    d += 0.0014 * np.exp(-((A - np.pi) / 0.6) ** 2) * np.sin((z - 0.60) * 2 * np.pi / 0.11 + 0.7) * float(sm((z - 0.56) / 0.08)) * float(sm((0.90 - z) / 0.08))
    # side seam groove
    d -= 0.0012 * (np.exp(-(A / 0.05) ** 2) + np.exp(-((A - np.pi) / 0.05) ** 2)) * float(sm((0.90 - z) / 0.06))
    return d

def _trouser_leg(side):
    nrows = 74; seg = 46
    P, Pc, E, F, T = _limb_rows(LEG_CTRL, LEG_RAD, nrows, seg, side, disp_fn=lambda A, t, i, n: _disp_leg(A, t, side), extra_rads=LEG_FR)
    A = np.linspace(0, 2 * np.pi, seg + 1)
    # tilt the hem: higher over the instep (front), lower at the heel; then roll the opening inward
    for i in range(nrows):
        t = i / (nrows - 1.0)
        w = float(sm((t - 0.86) / 0.14))
        P[i, :, 2] += 0.011 * w * np.cos(A - np.pi / 2)
    c_end = Pc[-1]; radial = P[-1] - c_end[None, :]
    rim1 = c_end[None, :] + radial * 0.905 + 0.010 * (np.cos(A - np.pi / 2))[:, None] * np.array([0.0, 0.0, 1.0]) + np.array([0.0, 0.0, 0.008])
    rim2 = c_end[None, :] + radial * 0.80 + 0.010 * (np.cos(A - np.pi / 2))[:, None] * np.array([0.0, 0.0, 1.0]) + np.array([0.0, 0.0, 0.016])
    P = np.concatenate([P, rim1[None], rim2[None]], axis=0)
    Pc_ref = np.concatenate([Pc, Pc[-1][None], Pc[-1][None]], axis=0)
    tag = "L" if side > 0 else "R"
    return _grid_obj("Trouser_" + tag, P, SUIT, outward=(P - Pc_ref[:, None, :]))
leg_L = _trouser_leg(1); leg_R = _trouser_leg(-1)

# ================================================================== BELT + BUCKLE + BELT LOOPS (visible in the open front)
_BELT_OFF = 0.0038; _BELT_LIFT = 0.0032
def _belt_y(x, z, extra=0.0):
    return _seat_y_front(x, z) - _BELT_OFF - _BELT_LIFT - extra

def _belt_mesh():
    xs = np.linspace(-0.150, 0.150, 31)
    zs = np.array([0.9575, 0.9595, 0.9620, 0.9655, 0.975, 0.985, 0.995, 1.001, 1.0040, 1.0060, 1.0080])
    P = np.empty((len(zs), len(xs), 3))
    for i, z in enumerate(zs):
        if i == 0 or i == len(zs) - 1: e = 0.30
        elif i == 1 or i == len(zs) - 2: e = 0.74
        else: e = 1.0
        for j, x in enumerate(xs):
            xt = float(np.clip((abs(x) - 0.105) / 0.045, 0, 1))
            P[i, j] = (x, _seat_y_front(x, z) - _BELT_OFF - _BELT_LIFT * e + 0.0045 * xt * xt, z)
    return _grid_obj("Belt", P, BELT_M, outward=np.tile(np.array([0.0, -1.0, 0.0]), P.shape[:2] + (1,)))
belt = _belt_mesh()

def _buckle_mesh():
    cz = 0.9840
    na = 40
    ang = np.linspace(0, 2 * np.pi, na + 1)
    e = 0.50
    ax_i, az_i = 0.0168, 0.0112
    ax_o, az_o = 0.0252, 0.0186
    ss = np.array([0.0, 0.25, 0.55, 0.84, 1.0])
    hh = np.array([0.0010, 0.0040, 0.0046, 0.0038, 0.0012])
    rows = []
    for s, h in zip(ss, hh):
        ax = ax_i + (ax_o - ax_i) * s; az = az_i + (az_o - az_i) * s
        sx = np.sign(np.cos(ang)) * np.abs(np.cos(ang)) ** e * ax
        sz = np.sign(np.sin(ang)) * np.abs(np.sin(ang)) ** e * az
        sx2 = np.cos(ang) * ax; sz2 = np.sin(ang) * az
        m = 0.60
        bx = (1 - m) * sx + m * sx2; bz2 = (1 - m) * sz + m * sz2
        x = bx; z = cz + bz2
        y = _belt_y(x, z) - 0.0002 - h
        rows.append(np.stack([x, y, z], axis=1))
    P = np.stack(rows, axis=0)
    frame = _grid_obj("BeltBuckle", P, BUCKLE_M, outward=np.tile(np.array([0.0, -1.0, 0.0]), P.shape[:2] + (1,)))
    # prong: slim bar across the buckle centre, lying on the frame
    px = np.linspace(-0.0205, 0.0065, 6)
    pts = [(float(x), _belt_y(float(x), cz) - 0.0046, cz) for x in px]
    prong = tube_loft("BeltProng", pts, [0.0017] * 6, seg=8, mat_=BUCKLE_M, subdiv=0)
    return join_objects([frame, prong], "BeltBuckle")
buckle = _buckle_mesh()

def _belt_loops():
    out = []
    for sx in (1, -1):
        x0 = sx * 0.060
        xs = np.linspace(x0 - 0.0058, x0 + 0.0058, 5)
        zs = np.array([0.9540, 0.9575, 0.962, 0.985, 1.005, 1.0095, 1.0125])
        P = np.empty((len(zs), len(xs), 3))
        for i, z in enumerate(zs):
            ee = 0.28 if i in (0, len(zs) - 1) else (0.72 if i in (1, len(zs) - 2) else 1.0)
            for j, x in enumerate(xs):
                ex = 1.0 - 0.55 * float(sm((abs(x - x0) - 0.0034) / 0.0024))
                P[i, j] = (x, _belt_y(x, z) - 0.0002 - 0.0019 * ee * ex, z)
        out.append(_grid_obj(f"BeltLoop_{'L' if sx > 0 else 'R'}", P, SUIT, outward=np.tile(np.array([0.0, -1.0, 0.0]), P.shape[:2] + (1,))))
    return out
_loops = _belt_loops()

# ================================================================== SHOES (cap-toe oxfords with welt, heel, laces, eyelets)
_FW_T = np.array([0.0, 0.06, 0.14, 0.24, 0.36, 0.48, 0.60, 0.72, 0.82, 0.90, 0.955, 0.985, 1.0])
_FW_W = np.array([0.0290, 0.0365, 0.0405, 0.0420, 0.0430, 0.0472, 0.0530, 0.0550, 0.0535, 0.0490, 0.0425, 0.0335, 0.0240])
_FZ_T = np.array([0.0, 0.10, 0.20, 0.32, 0.45, 0.60, 0.80, 0.92, 1.0])
_FZB  = np.array([0.032, 0.029, 0.024, 0.016, 0.011, 0.010, 0.010, 0.012, 0.017])
_FT_T = np.array([0.0, 0.08, 0.16, 0.24, 0.32, 0.40, 0.48, 0.56, 0.68, 0.80, 0.90, 0.96, 1.0])
_FTT  = np.array([0.060, 0.066, 0.071, 0.074, 0.074, 0.070, 0.065, 0.061, 0.057, 0.054, 0.050, 0.045, 0.036])
_FY0, _FYL = 0.088, 0.328

def _shoe_params(t):
    w = float(_cr(_FW_T, _FW_W, t)); zb = float(_cr(_FZ_T, _FZB, t)); zt = float(_cr(_FT_T, _FTT, t))
    eu = 0.72 + 0.16 * float(sm((t - 0.35) / 0.45))
    return w, zb, zt, eu

def _shoe_upper_pt(t, x, lift=0.0):
    """top half-surface point of the shoe upper at longitudinal t, lateral x (for tongue/laces/eyelets)."""
    w, zb, zt, eu = _shoe_params(t)
    wu = w * 0.98
    c = min(abs(x) / max(wu, 1e-6), 0.9995) ** (1.0 / eu)
    aa = math.acos(c) if x >= 0 else math.pi - math.acos(c)
    zc = (zb + zt) / 2.0; hh = (zt - zb) / 2.0
    z = zc + hh * (math.sin(aa) ** eu)
    return np.array([x, _FY0 - _FYL * t, z + lift])

def _shoe_upper(side, cx, tag):
    nt = 52; seg = 38
    ts = np.linspace(0.0, 1.0, nt)
    A = np.linspace(0, 2 * np.pi, seg + 1)
    rows = []
    for i, t in enumerate(ts):
        w, zb, zt, eu = _shoe_params(t)
        zc = (zb + zt) / 2.0; hh = (zt - zb) / 2.0
        wu = w * 0.98
        cs = np.cos(A); sn = np.sin(A)
        dx = wu * np.sign(cs) * np.abs(cs) ** eu
        dz = hh * np.sign(sn) * np.abs(sn) ** eu
        topw = 0.40 + 0.60 * sm((sn + 0.55) / 0.6)
        seam = 0.0026 * math.exp(-((t - 0.715) / 0.011) ** 2) + 0.0013 * math.exp(-((t - 0.530) / 0.013) ** 2) + 0.0018 * math.exp(-((t - 0.115) / 0.020) ** 2)
        seam += 0.0008 * math.exp(-((t - 0.665) / 0.022) ** 2)   # toe-cap panel swell
        rr = 1.0 + seam * topw / max(wu, 1e-6)
        ridge = 1.0 + seam * topw / max(hh, 1e-6)
        x = dx * rr
        z = zc + dz * ridge
        z = np.maximum(z, zb - 0.0005)
        rows.append(np.stack([cx + x, np.full(seg + 1, _FY0 - _FYL * t), z], axis=1))
    w, zb, zt, eu = _shoe_params(1.0)
    zc_t = (zb + zt) * 0.5
    rl = rows[-1].copy()
    ys_tip = _FY0 - _FYL * 1.0
    def _shrink(sc, dy):
        return np.stack([cx + (rl[:, 0] - cx) * sc, np.full(seg + 1, ys_tip + dy), zc_t + (rl[:, 2] - zc_t) * sc], axis=1)
    tip = np.tile(np.array([[cx, ys_tip - 0.0150, zc_t - 0.0012]]), (seg + 1, 1))
    P = np.stack(rows + [_shrink(0.91, -0.0020), _shrink(0.78, -0.0056), _shrink(0.60, -0.0092), _shrink(0.38, -0.0122), _shrink(0.15, -0.0142), tip], axis=0)
    O = np.tile(np.array([0.0, 0.0, 0.2]), P.shape[:2] + (1,))
    O[..., 0] = P[..., 0] - cx
    O[..., 2] = P[..., 2] - 0.035
    return _grid_obj("ShoeUpper_" + tag, P, SHOE, outward=O)

def _shoe_sole(cx, tag):
    nt2 = 46
    ts2 = np.linspace(0.0, 1.0, nt2)
    srows = []
    for t in ts2:
        w, zb, zt, eu = _shoe_params(t)
        ws = max(w + 0.0038 * (1.0 - 0.35 * float(sm((t - 0.90) / 0.10))), 0.006 if t < 0.995 else 0.0035)
        zt_ = zb - 0.0005; zbm = zb - 0.0098
        ring = [(cx + ws, zt_ - 0.0012), (cx + ws, zbm + 0.0014), (cx + ws - 0.0016, zbm), (cx, zbm - 0.0006),
                (cx - ws + 0.0016, zbm), (cx - ws, zbm + 0.0014), (cx - ws, zt_ - 0.0012), (cx, zt_ - 0.0004),
                (cx + ws, zt_ - 0.0012)]
        srows.append(np.array([(p[0], _FY0 - _FYL * t, max(p[1], 0.0)) for p in ring]))
    PS0 = np.stack(srows, axis=0)
    # collapsed closing rows at heel and toe so the sole ribbon is closed
    w0, zb0, zt0, _ = _shoe_params(0.0)
    heel_cap = np.tile(np.array([[cx, _FY0 + 0.0015, (zb0 - 0.004)]]), (9, 1))
    toe_cap = np.tile(np.array([[cx, _FY0 - _FYL - 0.0160, (0.016)]]), (9, 1))
    PS = np.concatenate([heel_cap[None], PS0, toe_cap[None]], axis=0)
    OS = np.tile(np.array([0.0, 0.0, -0.5]), PS.shape[:2] + (1,)); OS[..., 0] = PS[..., 0] - cx
    return _grid_obj("ShoeSole_" + tag, PS, SOLE, outward=OS)

def _shoe_heel(cx, tag):
    ts2 = np.linspace(0.0, 0.252, 20)
    rows = []
    for t in ts2:
        w, zb, zt, eu = _shoe_params(t)
        wh = w * 0.985 + 0.0010
        ztop = zb - 0.0098 + 0.0004
        ring = [(cx + wh, ztop), (cx + wh - 0.0018, 0.0030), (cx + wh - 0.0035, 0.0), (cx - wh + 0.0035, 0.0),
                (cx - wh + 0.0018, 0.0030), (cx - wh, ztop), (cx, ztop + 0.001)]
        rows.append(np.array([(p[0], _FY0 - _FYL * t, p[1]) for p in ring]))
    rows.insert(0, np.tile(np.array([[cx, _FY0 + 0.0015, 0.012]]), (7, 1)))
    rows.append(np.tile(np.array([[cx, _FY0 - _FYL * 0.253, 0.014]]), (7, 1)))
    PH = np.stack(rows, axis=0)
    OH = np.tile(np.array([0.0, 0.0, -0.4]), PH.shape[:2] + (1,)); OH[..., 0] = PH[..., 0] - cx
    return _grid_obj("ShoeHeel_" + tag, PH, SOLE, outward=OH)

def _shoe_parts(side):
    cx = side * 0.119; tag = "L" if side > 0 else "R"
    upper = _shoe_upper(side, cx, tag)
    sole = _shoe_sole(cx, tag)
    heel = _shoe_heel(cx, tag)
    # --- tongue (padded strip under the laces)
    tts = np.linspace(0.285, 0.560, 12); xxs = np.linspace(-0.0235, 0.0235, 9)
    PT = np.empty((len(tts), len(xxs), 3))
    for i, t in enumerate(tts):
        for j, x in enumerate(xxs):
            ed = 1.0 - 0.75 * float(sm((abs(x) - 0.0150) / 0.0085))
            ee = 1.0 - 0.7 * float(sm((0.30 - min(t - 0.285, 0.560 - t)) / 0.02))
            PT[i, j] = _shoe_upper_pt(t, cx + x, 0.0016 * ed * ee + 0.0004)
    tongue = _grid_obj("ShoeTongue_" + tag, PT, SHOE, outward=np.tile(np.array([0.0, 0.0, 1.0]), PT.shape[:2] + (1,)))
    # --- laces: 4 cross bars + 8 eyelets
    lace_objs = []
    for li, tl in enumerate((0.330, 0.382, 0.434, 0.486)):
        tss = np.linspace(tl - 0.0075, tl + 0.0075, 3); xxl = np.linspace(-0.0285, 0.0285, 9)
        PL = np.empty((len(tss), len(xxl), 3))
        for i, t in enumerate(tss):
            for j, x in enumerate(xxl):
                arch = 0.0011 * (1.0 - (x / 0.0285) ** 2)
                PL[i, j] = _shoe_upper_pt(t, cx + x, 0.0042 + arch)
        lace_objs.append(_grid_obj(f"ShoeLace_{tag}{li}", PL, LACE_M, outward=np.tile(np.array([0.0, 0.0, 1.0]), PL.shape[:2] + (1,))))
    eye_objs = []
    for ei, te in enumerate((0.330, 0.382, 0.434, 0.486)):
        for sx in (1, -1):
            p = _shoe_upper_pt(te, cx + sx * 0.0285, 0.0014)
            n = _unit(np.array([sx * 0.32, 0.0, 1.0]))
            eye_objs.append(_button(f"ShoeEyelet_{tag}{ei}{'a' if sx > 0 else 'b'}", p, n, 0.0034, 0.0014, EYELET_M, seg=10))
    return join_objects([upper, sole, heel, tongue] + lace_objs + eye_objs, f"Shoe_{tag}")
shoe_L = _shoe_parts(1); shoe_R = _shoe_parts(-1)

# ================================================================== extras join list + logging
def _setg(ob, gname, w=1.0):
    vg = ob.vertex_groups.get(gname) or ob.vertex_groups.new(name=gname)
    vg.add(list(range(len(ob.data.vertices))), w, "REPLACE")
for _o in _shirt_btns: _setg(_o, "chest")
for _o in [pelvis] + [belt, buckle] + _loops: _setg(_o, "hips")
_body_extras = list(_edge_beads) + list(_jacket_extras) + list(_front_btns) + list(_bh) + list(_shirt_btns) + [pelvis, belt, buckle] + _loops

log("parts faces: head", len(head.data.polygons), "hair", len(hair.data.polygons), "torso", len(torso.data.polygons),
    "hands", len(hand_L.data.polygons) + len(hand_R.data.polygons),
    "arms", sum(len(o.data.polygons) for o in SLV_L["up"] + SLV_L["fore"] + SLV_R["up"] + SLV_R["fore"]),
    "legs", len(leg_L.data.polygons) + len(leg_R.data.polygons), "shoes", len(shoe_L.data.polygons) + len(shoe_R.data.polygons))
log("body detail faces: shirt", len(shirt.data.polygons), "tie+knot", len(tie.data.polygons) + len(knot.data.polygons),
    "lapels", sum(len(o.data.polygons) for o in lapels), "collar+wings", len(collar.data.polygons) + sum(len(o.data.polygons) for o in wings),
    "pin", sum(len(o.data.polygons) for o in pin_objs), "cuffs", len(cuff_L.data.polygons) + len(cuff_R.data.polygons),
    "jacket extras", sum(len(o.data.polygons) for o in _edge_beads + _jacket_extras + _front_btns + _bh),
    "trouser seat/belt", len(pelvis.data.polygons) + len(belt.data.polygons) + len(buckle.data.polygons) + sum(len(o.data.polygons) for o in _loops),
    "nails", len(nails))

# ------------------------------------------------------------------ assemble body, eyes, teeth into skinned objects
# Rich-rig weights (spatial rules, coordinate-based so they survive geometry edits): every vertex gets a normalised,
# quantised blend of at most 4 deform bones. Written per part BEFORE the parts are joined into TrumpBody.
WEIGHT_LOG = []

def set_group(ob, name, weight=1.0):
    vg = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
    vg.add(list(range(len(ob.data.vertices))), weight, "REPLACE")

def _ob_pos(ob):
    me = ob.data; P = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", P); return P.reshape(-1, 3)

def nsm(a):   # numpy smoothstep 0..1
    c = np.clip(a, 0.0, 1.0); return c * c * (3.0 - 2.0 * c)

def sbump(P, c, r):
    """smooth ellipsoid falloff (1 at centre, 0 at the ellipsoid surface), same shape as build-time bump()."""
    d = np.sqrt((((P - np.asarray(c, dtype=np.float64)) / np.asarray(r, dtype=np.float64)) ** 2).sum(-1))
    return nsm(1.0 - d)

def apply_weight_matrix(ob, names, W, max_inf=4, levels=64):
    """Top-4 influences, normalised, quantised to 1/levels, per-bone vertex groups written in batches."""
    W = np.array(W, dtype=np.float64, copy=True)
    W[~np.isfinite(W)] = 0.0; np.clip(W, 0.0, None, out=W)
    nv, nb = W.shape
    if nb > max_inf:
        idx = np.argpartition(-W, max_inf - 1, axis=1)[:, :max_inf]
        keep = np.zeros(W.shape, dtype=bool); np.put_along_axis(keep, idx, True, axis=1)
        W = np.where(keep, W, 0.0)
    s = W.sum(1)
    bad = np.nonzero(s < 1e-12)[0]
    if len(bad):
        W[bad, 0] = 1.0; s[bad] = W[bad].sum(1)
    W /= s[:, None]
    Wi = np.rint(W * levels).astype(np.int32); np.clip(Wi, 0, levels, out=Wi)
    rs = Wi.sum(1)
    zero = np.nonzero(rs == 0)[0]
    if len(zero):
        Wi[zero, np.argmax(W[zero], axis=1)] = levels; rs = Wi.sum(1)
    am = np.argmax(Wi, axis=1)
    Wi[np.arange(nv), am] += (levels - rs)
    assert int(Wi.min()) >= 0 and bool(np.all(Wi.sum(1) == levels))
    n_inf = (Wi > 0).sum(1)
    hist = {int(k): int(v) for k, v in zip(*np.unique(n_inf, return_counts=True))}
    stat = {"verts": int(nv), "max_inf": int(n_inf.max()), "inf_hist": hist, "bones": {}}
    for bi, nm in enumerate(names):
        col = Wi[:, bi]
        if not col.any(): continue
        vg = ob.vertex_groups.get(nm) or ob.vertex_groups.new(name=nm)
        stat["bones"][nm] = [int((col > 0).sum()), int(col.max()), round(float(col.sum()) / levels, 2)]
        for v in np.unique(col):
            if v <= 0: continue
            vg.add(np.nonzero(col == v)[0].tolist(), float(v) / levels, "REPLACE")
    WEIGHT_LOG.append((ob.name, stat))
    return stat

# ---- head mesh: face bones (lips, lids, corners, cheeks, jowls, nose, ears, jaw) + neck chain + hidden base skirt
def head_weight_field(ob):
    P = _ob_pos(ob); x, y, z = P[:, 0], P[:, 1], P[:, 2]; ax = np.abs(x); nv = len(P)
    names = ["head", "neck.01", "neck", "chest", "clavicle.L", "clavicle.R", "jaw",
             "eyelid.upper.L", "eyelid.upper.R", "eyelid.lower.L", "eyelid.lower.R",
             "lip.upper.L", "lip.upper.R", "lip.lower.L", "lip.lower.R",
             "mouth.corner.L", "mouth.corner.R", "cheek.L", "cheek.R", "jowl.L", "jowl.R",
             "nose.tip", "nostril.L", "nostril.R", "ear.L", "ear.R"]
    ix = {nm: i for i, nm in enumerate(names)}
    F = np.zeros((nv, len(names)), dtype=np.float64)
    sideL = nsm((x + 0.0045) / 0.009); sideR = 1.0 - sideL
    # --- macro split: face/skull field vs neck chain vs hidden trapezius/shoulder skirt (base head mesh reaches z=1.50)
    front = nsm((-y - 0.045) / 0.050) * nsm((z - 1.585) / 0.050)     # chin / jowls / lower face in front of the neck
    sideface = nsm((ax - 0.052) / 0.022) * nsm((z - 1.640) / 0.030)  # jaw / cheek / ear side outside the neck column
    skirt = nsm((ax - 0.070) / 0.045) * nsm((y + 0.075) / 0.040) * nsm((1.655 - z) / 0.030)   # hidden shoulder skirt
    hf = np.maximum(np.maximum(front, nsm((z - 1.705) / 0.045)), sideface) * (1.0 - skirt)
    neck_f = np.clip(1.0 - hf - skirt, 0.0, 1.0)
    A = nsm((z - 1.675) / 0.040); B = nsm((z - 1.598) / 0.050); C = nsm((z - 1.540) / 0.055)
    F[:, ix["head"]] += neck_f * A
    F[:, ix["neck.01"]] += neck_f * (1.0 - A) * B
    F[:, ix["neck"]] += neck_f * (1.0 - A) * (1.0 - B) * C
    F[:, ix["chest"]] += neck_f * (1.0 - A) * (1.0 - B) * (1.0 - C)
    cw = 0.65 * nsm((z - 1.495) / 0.060)
    F[:, ix["chest"]] += skirt * (1.0 - cw)
    F[:, ix["clavicle.L"]] += skirt * cw * sideL; F[:, ix["clavicle.R"]] += skirt * cw * sideR
    # --- facial feature fields (fractions of the face mass hf, capped so the head bone always keeps some weight)
    f = {}
    jaw_m = nsm((1.732 - z) / 0.048) * nsm((z - 1.572) / 0.030) * nsm((-y - 0.020) / 0.045)
    f["jaw"] = 0.50 * jaw_m
    dzm = z - M_Z
    lip_m = nsm((1.0 - (x / 0.037) ** 2 - (dzm / 0.017) ** 2) * 2.2) * nsm((-y - 0.100) / 0.016)
    up = nsm((dzm + 0.0015) / 0.004); lo = 1.0 - up
    mc = np.exp(-((np.abs(x) - 0.033) / 0.010) ** 2 - (dzm / 0.010) ** 2) * nsm((-y - 0.095) / 0.018)
    f["mouth.corner.L"] = 0.62 * mc * sideL; f["mouth.corner.R"] = 0.62 * mc * sideR
    lip_amt = 0.70 * lip_m
    f["lip.upper.L"] = lip_amt * up * sideL; f["lip.upper.R"] = lip_amt * up * sideR
    f["lip.lower.L"] = lip_amt * lo * sideL; f["lip.lower.R"] = lip_amt * lo * sideR
    for sd, sx_ in (("L", 1.0), ("R", -1.0)):
        em = nsm((1.0 - ((x - sx_ * ex) / 0.0240) ** 2 - ((z - ez) / 0.0210) ** 2) * 2.4) * nsm((ey + 0.024 - y) / 0.018)
        eu = nsm((z - (ez - 0.0005)) / 0.0075)
        f["eyelid.upper." + sd] = 0.62 * em * eu
        f["eyelid.lower." + sd] = 0.55 * em * (1.0 - eu)
    f["cheek.L"] = 0.48 * sbump(P, (0.058, -0.108, 1.722), (0.034, 0.040, 0.030))
    f["cheek.R"] = 0.48 * sbump(P, (-0.058, -0.108, 1.722), (0.034, 0.040, 0.030))
    jowl_m = nsm((1.720 - z) / 0.032) * nsm((z - 1.598) / 0.030) * nsm((ax - 0.032) / 0.020) * nsm((0.038 - y) / 0.030)
    f["jowl.L"] = 0.55 * jowl_m * sideL; f["jowl.R"] = 0.55 * jowl_m * sideR
    f["nose.tip"] = 0.72 * sbump(P, (0.0, -0.148, 1.736), (0.028, 0.030, 0.025))
    f["nostril.L"] = 0.70 * sbump(P, (0.013, -0.134, 1.719), (0.014, 0.022, 0.014))
    f["nostril.R"] = 0.70 * sbump(P, (-0.013, -0.134, 1.719), (0.014, 0.022, 0.014))
    ear_yz = nsm((z - 1.722) / 0.016) * nsm((1.848 - z) / 0.020) * nsm((y + 0.052) / 0.016) * nsm((0.050 - y) / 0.014)
    f["ear.L"] = 0.78 * nsm((x - 0.086) / 0.007) * ear_yz
    f["ear.R"] = 0.78 * nsm((-x - 0.086) / 0.007) * ear_yz
    fnames = [k for k in names if k in f]
    ftot = np.zeros(nv)
    for nm in fnames: ftot += f[nm]
    ftot *= hf
    sc = np.where(ftot > 0.92, 0.92 / np.maximum(ftot, 1e-9), 1.0)
    fsum = np.zeros(nv)
    for nm in fnames:
        w_ = f[nm] * hf * sc
        F[:, ix[nm]] += w_; fsum += w_
    F[:, ix["head"]] += np.maximum(0.0, hf - fsum)
    return names, F

# ---- hair: quiff / left + right sides / back sway bones over the skull (rest -> head)
def hair_weight_field(ob):
    P = _ob_pos(ob); x, y, z = P[:, 0], P[:, 1], P[:, 2]
    names = ["head", "hair.quiff", "hair.side.L", "hair.side.R", "hair.back"]
    W = np.zeros((len(P), len(names)), dtype=np.float64)
    W[:, 1] = 0.72 * nsm((1.0 - ((x - 0.015) / 0.090) ** 2 - ((y + 0.040) / 0.075) ** 2 - ((z - 1.918) / 0.062) ** 2) * 2.0)
    W[:, 2] = 0.55 * nsm((1.0 - ((x - 0.086) / 0.062) ** 2 - ((y - 0.000) / 0.090) ** 2 - ((z - 1.832) / 0.066) ** 2) * 2.0)
    W[:, 3] = 0.48 * nsm((1.0 - ((x + 0.086) / 0.062) ** 2 - ((y - 0.000) / 0.090) ** 2 - ((z - 1.832) / 0.066) ** 2) * 2.0)
    W[:, 4] = np.maximum(0.60 * nsm((1.0 - (x / 0.095) ** 2 - ((y - 0.090) / 0.062) ** 2 - ((z - 1.822) / 0.095) ** 2) * 2.0),
                     0.55 * nsm((1.0 - (x / 0.075) ** 2 - ((y - 0.088) / 0.062) ** 2 - ((z - 1.725) / 0.058) ** 2) * 2.0))
    s = W[:, 1:].sum(1)
    sc = np.where(s > 0.90, 0.90 / np.maximum(s, 1e-9), 1.0)
    W[:, 1:] *= sc[:, None]
    W[:, 0] = 1.0 - W[:, 1:].sum(1)
    return names, W

# ---- tongue (two-segment chain, root anchored to the jaw) and inner mouth bag (lower half follows the jaw)
def tongue_weight_field(ob):
    P = _ob_pos(ob); y = P[:, 1]
    w2 = nsm((-0.096 - y) / 0.013); wj = 0.55 * nsm((y + 0.094) / 0.008)
    w1 = np.clip(1.0 - w2 - wj, 0.0, 1.0)
    return ["jaw", "tongue.01", "tongue.02"], np.stack([wj, w1, w2], 1)

def bag_weight_field(ob):
    P = _ob_pos(ob); z = P[:, 2]
    wj = 0.85 * nsm((M_Z + 0.004 - z) / 0.020)
    return ["head", "jaw"], np.stack([1.0 - wj, wj], 1)

# ---- torso / shirt / jacket cloth field: hips -> spine -> spine.01 -> chest gradient, gut (belly), clavicles, shoulder
# caps (outer caps keep the original 0.72 shoulder rule so raised arms still carry the jacket), 4 hem panels
CLOTH_NAMES = ["hips", "spine", "spine.01", "chest", "belly", "shoulder.L", "shoulder.R",
               "clavicle.L", "clavicle.R", "hem.F.L", "hem.F.R", "hem.B.L", "hem.B.R"]
def cloth_weight_field(P):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]; ax = np.abs(x); nv = len(P)
    W = np.zeros((nv, len(CLOTH_NAMES)), dtype=np.float64)
    ix = {nm: i for i, nm in enumerate(CLOTH_NAMES)}
    h = nsm((1.02 - z) / 0.22)
    a = nsm((z - 1.08) / 0.14)
    b = nsm((z - 1.24) / 0.20)
    w = {"hips": h, "spine": (1.0 - h) * (1.0 - a), "spine.01": (1.0 - h) * a * (1.0 - b), "chest": (1.0 - h) * a * b}
    total = np.ones(nv)
    def take(f_, parts):
        nonlocal total
        mass = total * f_
        for bn, q in parts.items(): w[bn] = w.get(bn, 0.0) + mass * q
        total = total - mass
    # gut bulge (front only) on the belly bone, child of spine; fades out above the hem so the hem stays hips-driven
    front = nsm((-y - 0.02) / 0.09)
    f_belly = 0.52 * sbump(P, (0.0, -0.245, 0.985), (0.205, 0.170, 0.185)) * front * nsm((z - 0.845) / 0.075)
    take(f_belly, {"belly": 1.0})
    # outer shoulder caps (original rule -> raised arms carry the jacket): take from the remaining mass
    sL = nsm((x + 0.02) / 0.04); sR = 1.0 - sL
    f_sh = 0.72 * nsm((ax - 0.085) / 0.13) * nsm((z - 1.32) / 0.15)
    take(f_sh * sL, {"shoulder.L": 1.0}); take(f_sh * sR, {"shoulder.R": 1.0})
    # clavicles (inner shoulder / trapezius cloth): share of what is left after the shoulder caps
    f_cl = 0.62 * nsm((ax - 0.050) / 0.095) * nsm((z - 1.475) / 0.065) * nsm((1.670 - z) / 0.05)
    take(f_cl * sL, {"clavicle.L": 1.0}); take(f_cl * sR, {"clavicle.R": 1.0})
    # jacket hem: 4 quadrant panels, front/back x left/right, fading in below z=0.95
    aL = nsm((x + 0.075) / 0.15); aF = nsm((-y - 0.005) / 0.11)
    f_hem = 0.80 * nsm((0.950 - z) / 0.175)
    take(f_hem, {"hem.F.L": aL * aF, "hem.F.R": (1.0 - aL) * aF, "hem.B.L": aL * (1.0 - aF), "hem.B.R": (1.0 - aL) * (1.0 - aF)})
    for bn, ww in w.items(): W[:, ix[bn]] = ww
    # ---- BLOOD-STREAM LOCK: anthem.gd glues the ear->hem blood stream to the suit with the rigid bone "chest"
    # (rest heights 0.752..1.655 -> chest). Keep the narrow front strip the stream runs down (x 0.094..0.122 at full
    # strength, fading out 0.084..0.136) purely chest driven so the beads never drift off the cloth.
    lock = blood_lock_mask(x, y, z)
    W *= (1.0 - lock)[:, None]
    W[:, ix["chest"]] += lock
    return W

def blood_lock_mask(x, y, z):
    """1 on the chest-locked blood-stream strip (his left-front, rest heights 0.752..1.655), 0 elsewhere."""
    return nsm((x - 0.084) / 0.008) * nsm((0.136 - x) / 0.012) * nsm((-y - 0.020) / 0.030) * nsm((z - 0.725) / 0.022) * nsm((1.668 - z) / 0.024)

def assign_torso_weights(ob):
    apply_weight_matrix(ob, CLOTH_NAMES, cloth_weight_field(_ob_pos(ob)))

# ---- tie chain (3 segments) and knot
TIE_NAMES = ["tie.01", "tie.02", "tie.03"]
def tie_weight_field(ob):
    z = _ob_pos(ob)[:, 2]
    s12 = nsm((1.44 - z) / 0.11); s23 = nsm((1.255 - z) / 0.11)
    return TIE_NAMES, np.stack([1.0 - s12, s12 * (1.0 - s23), s12 * s23], 1)

def assign_tie_weights(ob):
    names, W = tie_weight_field(ob); apply_weight_matrix(ob, names, W)

def assign_knot_weights(ob):
    apply_weight_matrix(ob, ["tie.knot", "chest"], np.tile([0.90, 0.10], (len(ob.data.vertices), 1)))

def assign_lapel_weights(ob, side):
    P = _ob_pos(ob); x, y, z = P[:, 0], P[:, 1], P[:, 2]
    w_lap = 0.85 * nsm((1.615 - z) / 0.42) * (1.0 - blood_lock_mask(x, y, z))
    apply_weight_matrix(ob, ["chest", "lapel." + side], np.stack([1.0 - w_lap, w_lap], 1))

def assign_collar_weights(ob):
    # stiff shirt collar stays on the chest (keeps the blood-stream beads glued at collar height 1.62..1.67)
    set_group(ob, "chest")

# ---- arms: balls rigid to upper arm; upper sleeve tube blends into upper_arm.twist toward the elbow; cuff -> forearm
def assign_twist_weights(ob, side):
    z = _ob_pos(ob)[:, 2]
    w_tw = 0.85 * nsm((1.415 - z) / 0.135)
    apply_weight_matrix(ob, ["upper_arm." + side, "upper_arm.twist." + side], np.stack([1.0 - w_tw, w_tw], 1))

def assign_arm_weights(ob, side, cuff=False):
    if ob.name.startswith("SleeveUp_"):
        assign_twist_weights(ob, side)
    elif cuff or ("Cuff" in ob.name) or ob.name.startswith("SleeveFore_"):
        set_group(ob, "forearm." + side)
    else:
        set_group(ob, "upper_arm." + side)

def assign_leg_weights(ob, side):
    th, sh = f"thigh.{side}", f"shin.{side}"
    g1 = ob.vertex_groups.new(name=th); g2 = ob.vertex_groups.new(name=sh)
    for v in ob.data.vertices:
        w = float(sm((0.57 - v.co.z) / 0.09))
        if w < 0.999: g1.add([v.index], 1 - w, "REPLACE")
        if w > 0.001: g2.add([v.index], w, "REPLACE")

def assign_shoe_weights(ob, side):
    y = _ob_pos(ob)[:, 1]
    w_toe = 0.90 * nsm((-0.100 - y) / 0.070)
    apply_weight_matrix(ob, ["foot." + side, "toe." + side], np.stack([1.0 - w_toe, w_toe], 1))

# ---- dispatcher over every body part (prefix based so newly added cloth pieces fall through to the cloth field)
def assign_body_part_weights(ob):
    # v2 body section parts: clear any inline placeholder groups first so every vertex gets one clean blend
    nm = ob.name
    side = "L" if (nm.endswith("_L") or nm.endswith(".L") or ("_L" in nm)) else "R"
    ob.vertex_groups.clear()
    if nm.startswith("TrouserSeat") or nm.startswith("Belt"):
        set_group(ob, "hips")                      # trouser seat / belt / buckle / prong / belt loops follow the pelvis
    elif nm.startswith("SleeveBtn"):
        set_group(ob, "forearm." + side)           # 4 horn buttons per cuff sit on the forearm sleeve
    elif "SleeveUp" in nm: assign_twist_weights(ob, side)
    elif ("Sleeve" in nm) or ("Cuff" in nm) or ("ShBall" in nm) or ("ElBall" in nm): assign_arm_weights(ob, side)
    elif nm.startswith("Trouser"): assign_leg_weights(ob, side)
    elif nm.startswith("Shoe"): assign_shoe_weights(ob, side)
    elif nm.startswith("TieKnot"): assign_torso_weights(ob)   # 2026-12-18 tie clip fix: tie + knot follow the SAME cloth
    elif nm.startswith("Tie"): assign_torso_weights(ob)       # field as the shirt/belly/jacket so the lower tie can never sink
                                                              # into the shirt when spine/chest/belly bend (was tie.01-03 chain
                                                              # spring-lagging behind chest -> lower tie vanished inside the shirt)
    elif nm.startswith("Lapel"): assign_lapel_weights(ob, side)
    elif nm.startswith("pin_"): assign_lapel_weights(ob, "L")
    elif nm.startswith("ShirtCollar"): assign_collar_weights(ob)
    elif nm.startswith("CollarWing"): set_group(ob, "chest")
    else: assign_torso_weights(ob)                 # SuitTorso, ShirtV + any new jacket/shirt/pocket/button part

# ---- body parts (every separate cloth/sleeve/leg/shoe part is weighted before the join into TrumpBody)
body_parts = [torso, shirt, tie, knot] + lapels + [collar] + wings + pin_objs + SLV_L["up"] + SLV_L["fore"] + SLV_R["up"] + SLV_R["fore"] + [cuff_L, cuff_R, leg_L, leg_R, shoe_L, shoe_R] + _body_extras
for o in body_parts:
    assign_body_part_weights(o)
for ob, g in nails: set_group(ob, g)

# ---- head group
_nm, _W = head_weight_field(head); apply_weight_matrix(head, _nm, _W)
_nm, _W = hair_weight_field(hair); apply_weight_matrix(hair, _nm, _W)
for o in brows: set_group(o, "brow." + ("L" if o.name.endswith("L") else "R"))
for o in lashes: set_group(o, "eyelid." + ("lower." if o.name.startswith("llash") else "upper.") + ("L" if o.name.endswith("L") else "R"))
for o in eyes: set_group(o, "eye." + ("L" if o.name.endswith("L") else "R"))
set_group(up_teeth, "head"); set_group(lo_teeth, "jaw")
_nm, _W = tongue_weight_field(tongue); apply_weight_matrix(tongue, _nm, _W)
_nm, _W = bag_weight_field(bag); apply_weight_matrix(bag, _nm, _W)

body = join_objects(body_parts, "TrumpBody")
log("body faces", len(body.data.polygons), "materials", len(body.data.materials))

# body v2 tie surface centre line (for the tie bone chain rest positions)
def tie_center_y(z): return float(_tie_fn(0.0, float(z))[1])

# ------------------------------------------------------------------ armature (99 bones: body, fingers, face, hair, cloth)
BONES = {
    "root": ((0, 0, 0.0), (0, 0, 0.12), None),
    "hips": ((0, 0, 0.93), (0, 0, 1.03), "root"),
    "spine": ((0, 0, 1.03), (0, 0, 1.16), "hips"),
    "spine.01": ((0, 0, 1.16), (0, 0, 1.28), "spine"),
    "chest": ((0, 0, 1.28), (0, 0, 1.56), "spine.01"),
    "belly": ((0, -0.095, 1.120), (0, -0.185, 0.940), "spine"),
    "neck": ((0, 0, 1.56), (0, 0.005, 1.67), "chest"),
    "neck.01": ((0, 0.002, 1.615), (0, 0.005, 1.670), "neck"),
    "head": ((0, 0.005, 1.67), (0, 0.005, 1.93), "neck.01"),
    "jaw": ((0, 0.015, 1.742), (0, -0.085, 1.655), "head"),
    "tongue.01": ((0, -0.086, 1.6875), (0, -0.099, 1.6875), "jaw"),
    "tongue.02": ((0, -0.099, 1.6875), (0, -0.113, 1.6885), "tongue.01"),
    "nose.tip": ((0, -0.130, 1.735), (0, -0.159, 1.744), "head"),
    "brow.L": ((0.038, -0.128, 1.802), (0.038, -0.150, 1.804), "head"),
    "brow.R": ((-0.038, -0.128, 1.802), (-0.038, -0.150, 1.804), "head"),
    "eye.L": ((0.036, -0.097, 1.785), (0.036, -0.120, 1.785), "head"),
    "eye.R": ((-0.036, -0.097, 1.785), (-0.036, -0.120, 1.785), "head"),
    # hair sway
    "hair.quiff": ((0.012, -0.045, 1.885), (0.020, -0.085, 1.975), "head"),
    "hair.side.L": ((0.078, 0.012, 1.885), (0.108, 0.018, 1.790), "head"),
    "hair.side.R": ((-0.078, 0.012, 1.885), (-0.108, 0.018, 1.790), "head"),
    "hair.back": ((0.0, 0.060, 1.870), (0.0, 0.120, 1.760), "head"),
    # cloth: tie chain + knot, lapels, jacket hem quadrants
    "tie.knot": ((0, -0.112, 1.636), (0, tie_center_y(1.556) - 0.004, 1.556), "chest"),
    "tie.01": ((0, tie_center_y(1.556) - 0.004, 1.556), (0, tie_center_y(1.385) - 0.004, 1.385), "tie.knot"),
    "tie.02": ((0, tie_center_y(1.385) - 0.004, 1.385), (0, tie_center_y(1.200) - 0.004, 1.200), "tie.01"),
    "tie.03": ((0, tie_center_y(1.200) - 0.004, 1.200), (0, tie_center_y(0.905) - 0.004, 0.905), "tie.02"),
    "lapel.L": ((0.145, -0.108, 1.600), (0.044, -0.246, 1.120), "chest"),
    "lapel.R": ((-0.145, -0.108, 1.600), (-0.044, -0.246, 1.120), "chest"),
    "hem.F.L": ((0.110, -0.215, 0.930), (0.125, -0.245, 0.735), "hips"),
    "hem.F.R": ((-0.110, -0.215, 0.930), (-0.125, -0.245, 0.735), "hips"),
    "hem.B.L": ((0.110, 0.140, 0.930), (0.125, 0.160, 0.735), "hips"),
    "hem.B.R": ((-0.110, 0.140, 0.930), (-0.125, 0.160, 0.735), "hips"),
}
for side, sx in (("L", 1), ("R", -1)):
    def mx(p): return (p[0] * sx, p[1], p[2])
    BONES[f"clavicle.{side}"] = (mx((0.022, 0.0, 1.545)), mx((0.095, 0.0, 1.535)), "chest")
    BONES[f"shoulder.{side}"] = (mx((0.04, 0, 1.53)), mx((0.225, 0, 1.535)), f"clavicle.{side}")
    BONES[f"upper_arm.{side}"] = (mx((0.245, 0, 1.535)), mx((0.328, -0.018, 1.275)), f"shoulder.{side}")
    BONES[f"upper_arm.twist.{side}"] = (mx((0.286, -0.009, 1.405)), mx((0.328, -0.018, 1.275)), f"upper_arm.{side}")
    BONES[f"forearm.{side}"] = (mx((0.328, -0.018, 1.275)), mx((0.303, -0.103, 1.034)), f"upper_arm.{side}")
    BONES[f"hand.{side}"] = (mx((0.303, -0.103, 1.034)), mx((0.303, -0.103, 0.86)), f"forearm.{side}")
    BONES[f"thigh.{side}"] = (mx((0.105, 0, 0.96)), mx((0.116, -0.010, 0.54)), "hips")
    BONES[f"shin.{side}"] = (mx((0.116, -0.010, 0.54)), mx((0.119, -0.004, 0.09)), f"thigh.{side}")
    BONES[f"foot.{side}"] = (mx((0.119, -0.004, 0.09)), mx((0.119, -0.21, 0.03)), f"shin.{side}")
    BONES[f"toe.{side}"] = (mx((0.119, -0.105, 0.030)), mx((0.119, -0.225, 0.028)), f"foot.{side}")
    # face (per side): lids pivot on the eyeball centre, lips pivot at the lip line, corners at the mouth corners
    BONES[f"eyelid.upper.{side}"] = ((ex * sx, ey, ez), (ex * sx, ey - 0.013, ez + 0.012), "head")
    BONES[f"eyelid.lower.{side}"] = ((ex * sx, ey, ez), (ex * sx, ey - 0.012, ez - 0.010), "head")
    BONES[f"lip.upper.{side}"] = ((0.004 * sx, M_Y - 0.006, M_Z + 0.002), (0.028 * sx, M_Y - 0.008, M_Z + 0.007), "head")
    BONES[f"lip.lower.{side}"] = ((0.004 * sx, M_Y - 0.006, M_Z - 0.002), (0.028 * sx, M_Y - 0.008, M_Z - 0.007), "head")
    BONES[f"mouth.corner.{side}"] = (mx((0.031, M_Y - 0.005, M_Z)), mx((0.046, M_Y - 0.004, M_Z + 0.002)), "head")
    BONES[f"cheek.{side}"] = (mx((0.052, -0.100, 1.723)), mx((0.066, -0.118, 1.713)), "head")
    BONES[f"jowl.{side}"] = (mx((0.068, -0.080, 1.670)), mx((0.076, -0.078, 1.622)), "jaw")
    BONES[f"nostril.{side}"] = (mx((0.011, -0.126, 1.719)), mx((0.022, -0.136, 1.719)), "head")
    BONES[f"ear.{side}"] = (mx((0.080, 0.004, 1.765)), mx((0.104, 0.012, 1.805)), "head")
BONES.update(FINGER_BONES)

ad = bpy.data.armatures.new("TrumpRigData"); rig = link(bpy.data.objects.new("TrumpRig", ad))
bpy.context.view_layer.objects.active = rig; rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
for bn, (h, t, par) in BONES.items():
    eb = ad.edit_bones.new(bn); eb.head = h; eb.tail = t; eb.use_deform = True
for bn, (h, t, par) in BONES.items():
    if par:
        eb = ad.edit_bones[bn]; eb.parent = ad.edit_bones[par]; eb.use_connect = False
bpy.ops.object.mode_set(mode="OBJECT")
log("armature bones", len(ad.bones))

SKINNED = [head, hair, body, up_teeth, lo_teeth, tongue, bag, hand_L, hand_R] + eyes + brows + lashes + [o for o, _ in nails]
for ob in SKINNED:
    ob.parent = rig
    m = ob.modifiers.new("Armature", "ARMATURE"); m.object = rig

# ---- weight audit: every skinned vertex weighted, sums to 1, <= 4 influences, every deform bone used
def _audit_weights():
    bone_names = set(b.name for b in rig.data.bones)
    use = {bn: [0, 0.0] for bn in bone_names}
    rep = {"bones": len(ad.bones), "meshes": {}, "unweighted": 0, "bad_sum": 0, "max_inf": 0, "max_inf_bone": ""}
    for ob in SKINNED:
        gnames = {g.index: g.name for g in ob.vertex_groups}
        mx = 0; unw = 0; bad = 0; nvinf = {}
        for v in ob.data.vertices:
            gs = [(gnames[g.group], g.weight) for g in v.groups if g.weight > 0.0 and gnames[g.group] in bone_names]
            k = len(gs); nvinf[k] = nvinf.get(k, 0) + 1
            if k == 0: unw += 1; continue
            s = sum(w for _, w in gs)
            if abs(s - 1.0) > 0.004: bad += 1
            for gn, gw in gs:
                use[gn][0] += 1
                if gw > use[gn][1]: use[gn][1] = gw
            if k > mx: mx = k
        rep["meshes"][ob.name] = {"verts": len(ob.data.vertices), "max_inf": mx, "unweighted": unw, "bad_sum": bad, "inf_hist": {str(k): v for k, v in sorted(nvinf.items())}}
        rep["unweighted"] += unw; rep["bad_sum"] += bad
        if mx > rep["max_inf"]: rep["max_inf"] = mx; rep["max_inf_bone"] = ob.name
    rep["bone_use"] = {bn: [u[0], round(u[1], 3)] for bn, u in sorted(use.items())}
    rep["unused_bones"] = sorted([bn for bn, u in use.items() if u[0] == 0])
    rep["parts"] = {nm: st for nm, st in WEIGHT_LOG}
    return rep
WRIG = _audit_weights()
open(os.path.join(OUT, "rig_weights_report.json"), "w").write(json.dumps(WRIG, indent=1))
log("weights: meshes", len(WRIG["meshes"]), "unweighted", WRIG["unweighted"], "bad_sum", WRIG["bad_sum"], "max_inf", WRIG["max_inf"], "unused_bones", WRIG["unused_bones"])

# ------------------------------------------------------------------ shape keys on head (ARKit-style + visemes)
if not NO_KEYS:
    # shape keys start empty on the freshly imported head; add Basis first, then write key_blocks
    head.shape_key_add(name="Basis", from_mix=False)
    Nv = len(head.data.vertices)
    basis = np.empty(Nv * 3); head.data.vertices.foreach_get("co", basis); basis = basis.reshape(-1, 3)
    P = basis.copy()
    X, Y, Z = P[:, 0], P[:, 1], P[:, 2]
    ey, ez = float(E_L[1]), float(E_L[2]); ex = float(E_L[0])
    d = lambda *a: np.array(a, dtype=float)
    W_M = 0.0295

    def g_front(rad=0.045): return sm((M_Y + rad - Y) / 0.03)

    def mouth_mask(hw=1.25, hz=0.030, rad=0.05):
        v = 1.0 - (X / (W_M * hw)) ** 2 - ((Z - M_Z) / hz) ** 2
        return sm(v) * g_front(rad)

    def lips_w():
        U_ = np.clip(X / (W_M * 1.06), -1, 1); K_ = np.sqrt(np.clip(1 - U_ * U_, 0, 1))
        up = (Z >= M_Z) & (Z < M_Z + (0.0066 - 0.0012 * np.exp(-(U_ / 0.16) ** 2) + 0.0019 * np.exp(-((np.abs(U_) - 0.32) / 0.24) ** 2)) * K_ ** 0.72 + 0.0015)
        lo = (Z < M_Z) & (Z > M_Z - 0.0088 * K_ ** 0.80 - 0.0015)
        return (up | lo).astype(float) * sm((M_Y + 0.040 - Y) / 0.025)

    def corner(side, r=(0.020, 0.020, 0.016)):
        return bump(P, (side * W_M * 0.95, M_Y + 0.002, M_Z), r)

    def eye_mask(side, rx=0.022, rz=0.020):
        cx = side * ex
        w = sm(1.0 - ((X - cx) / rx) ** 2 - ((Z - ez) / rz) ** 2)
        w *= sm((ey + 0.020 - Y) / 0.016)  # front skin only around the eye
        return w

    def upper_lid(side):
        cx = side * ex
        return eye_mask(side) * sm((Z - (ez + 0.001)) / 0.008)
    def lower_lid(side):
        cx = side * ex
        return eye_mask(side) * sm(((ez - 0.001) - Z) / 0.008)

    def brow_mask(side, rx=0.040, rz=0.015):
        cx = side * 0.038
        w = sm(1.0 - ((X - cx) / rx) ** 2 - ((Z - 1.806) / rz) ** 2)
        return w * sm((M_Y + 0.055 - Y) / 0.04)

    def cheek_mask(side, c=(0.060, -0.108, 1.718), r=(0.040, 0.040, 0.040)):
        return bump(P, (side * c[0], c[1], c[2]), r)

    # split upper/lower lips at the real parting using vertex normals (separate lip lobes over the mouth bag)
    _nn = np.empty(Nv * 3); head.data.vertices.foreach_get("normal", _nn); _NN = _nn.reshape(-1, 3)
    _zpart = M_Z + 0.0025
    _near_mouth = (np.abs(X) < W_M * 1.20) & (np.abs(Z - M_Z) < 0.026) & (Y < -0.095)
    _is_lower = (Z < _zpart - 0.002) | ((Z < _zpart + 0.004) & (_NN[:, 2] > 0.15))
    _lower_side = np.where(_near_mouth, _is_lower.astype(float), sm((_zpart - Z) / 0.020))

    def jaw_w():
        w = sm((M_Z + 0.010 - Z) / 0.015) * sm((Z - 1.585) / 0.045)
        w *= sm((0.035 - Y) / 0.035)
        return w * _lower_side

    def rot_jaw(P, deg, w):
        th = math.radians(deg) * w; hy, hz = 0.012, 1.742
        y = P[:, 1] - hy; z = P[:, 2] - hz
        ny = hy + y * np.cos(th) - z * np.sin(th)
        nz = hz + y * np.sin(th) + z * np.cos(th)
        out = P.copy(); out[:, 1] = ny; out[:, 2] = nz
        return out - P

    D = {}
    jw = jaw_w()
    # soft lip weights for viseme shaping
    U_ = np.clip(X / (W_M * 1.04), -1, 1); K_ = np.sqrt(np.clip(1 - U_ * U_, 0, 1)); DZ_ = Z - M_Z
    lipw_ = sm(np.clip(1.0 - (X / (W_M * 1.04)) ** 2 - (DZ_ / 0.026) ** 2, 0, 1) * 1.25) * sm((M_Y + 0.040 - Y) / 0.025)
    upw_ = lipw_ * sm((DZ_ + 0.002) / 0.004); loww_ = lipw_ * sm((-DZ_ + 0.002) / 0.004)
    cw_ = lipw_ * sm((np.abs(X) / (W_M * 1.00) - 0.34) / 0.60); sgn_ = np.sign(X)
    Z0 = np.zeros(Nv)
    def lip_widen(W): return np.stack([sgn_ * W * cw_, Z0, Z0], 1)
    def lip_raise(W): return np.stack([Z0, Z0, W * cw_], 1)
    def lip_dz(W): return np.stack([Z0, Z0, W * (upw_ - loww_)], 1)
    def lip_press(W): return np.stack([Z0, Z0, W * (loww_ - upw_)], 1)
    def lip_back(W): return np.stack([Z0, W * lipw_, Z0], 1)   # +Y = tucks into the face, never forward
    lipw2_ = sm(np.clip((1.0 - (X / (W_M * 1.35)) ** 2 - (DZ_ / 0.032) ** 2) * 2.5, 0, 1)) * sm((M_Y + 0.040 - Y) / 0.025)
    def lip_purse(W): return np.stack([-W * X * lipw2_, 0.006 * W * lipw2_, -0.24 * W * DZ_ * lipw2_], 1)
    def lower_tuck(W): return np.stack([Z0, W * loww_, Z0], 1)
    D["jawOpen"] = rot_jaw(P, 7.5, jw)
    # jaw forward / left / right
    D["jawForward"] = np.stack([np.zeros(Nv), -0.009 * jw, 0.001 * jw], 1)
    D["jawLeft"] = np.stack([-0.008 * jw, np.zeros(Nv), np.zeros(Nv)], 1)
    D["jawRight"] = np.stack([0.008 * jw, np.zeros(Nv), np.zeros(Nv)], 1)
    # lips and mouth
    lw = lips_w() * mouth_mask(1.3, 0.040, 0.06)
    for side, nm in ((1, "Left"), (-1, "Right")):
        cm = corner(side)
        D[f"mouthSmile{nm}"] = np.stack([side * 0.019 * cm, 0.005 * cm, 0.015 * cm], 1) + cheek_mask(side)[:, None] * np.array([side * 0.005, -0.004, 0.010])[None, :]
        D[f"mouthFrown{nm}"] = np.stack([-side * 0.006 * cm, 0.002 * cm, -0.017 * cm], 1)
        D[f"mouthStretch{nm}"] = np.stack([side * 0.017 * cm, 0.003 * cm, np.zeros(Nv)], 1)
        D[f"mouthDimple{nm}"] = np.stack([side * 0.004 * cm, 0.007 * cm, 0.003 * cm], 1)
        D[f"mouthUpperUp{nm}"] = np.stack([np.zeros(Nv), -0.003 * cm, (0.017 * cm) * (Z > M_Z)], 1)
        D[f"mouthLowerDown{nm}"] = np.stack([np.zeros(Nv), -0.002 * cm, (-0.015 * cm) * (Z < M_Z)], 1)
        D[f"mouthPress{nm}"] = np.stack([-side * 0.003 * lw * 0.5, 0.004 * lw, -np.sign(Z - M_Z) * 0.004 * lw], 1)
        D[f"cheekSquint{nm}"] = np.stack([side * 0.004 * cheek_mask(side), -0.004 * cheek_mask(side), 0.008 * cheek_mask(side)], 1) + lower_lid(side)[:, None] * d(0, -0.001, 0.004)
    pucker = mouth_mask(1.15, 0.032, 0.055)
    D["mouthPucker"] = np.stack([-X * 0.55 * pucker, -0.014 * pucker, (M_Z - Z) * 0.30 * pucker], 1)
    D["mouthFunnel"] = np.stack([-X * 0.30 * mouth_mask(1.2, 0.034, 0.055), -0.010 * mouth_mask(1.2, 0.034, 0.055), (M_Z - Z) * 0.18 * mouth_mask(1.2, 0.034, 0.055) - 0.006 * mouth_mask(1.2, 0.034, 0.055)], 1)
    D["mouthClose"] = np.stack([np.zeros(Nv), -0.001 * lw, -np.sign(Z - M_Z) * 0.006 * lw], 1)
    D["mouthShrugUpper"] = np.stack([np.zeros(Nv), -0.001 * lw, 0.005 * lw * (Z > M_Z)], 1)
    D["mouthShrugLower"] = np.stack([np.zeros(Nv), -0.001 * lw, -0.005 * lw * (Z < M_Z)], 1)
    D["mouthRollUpper"] = np.stack([np.zeros(Nv), 0.003 * lw * (Z > M_Z), -0.006 * lw * (Z > M_Z)], 1)
    D["mouthRollLower"] = np.stack([np.zeros(Nv), 0.003 * lw * (Z < M_Z), 0.006 * lw * (Z < M_Z)], 1)
    D["mouthLeft"] = np.stack([-0.007 * mouth_mask(1.35, 0.034, 0.06), 0.001 * mouth_mask(1.35, 0.034, 0.06), np.zeros(Nv)], 1)
    D["mouthRight"] = np.stack([0.007 * mouth_mask(1.35, 0.034, 0.06), 0.001 * mouth_mask(1.35, 0.034, 0.06), np.zeros(Nv)], 1)
    bothcheek = cheek_mask(1) + cheek_mask(-1)
    D["cheekPuff"] = np.stack([np.sign(X) * 0.007 * bothcheek, -0.006 * bothcheek, np.zeros(Nv)], 1)
    # nose
    for side, nm in ((1, "Left"), (-1, "Right")):
        nb = bump(P, (side * 0.019, -0.134, 1.712), (0.014, 0.020, 0.014))
        D[f"noseSneer{nm}"] = np.stack([side * 0.003 * nb, -0.002 * nb, 0.004 * nb], 1)
    # brows
    for side, nm in ((1, "Left"), (-1, "Right")):
        bm_ = brow_mask(side)
        D[f"browDown{nm}"] = np.stack([-side * 0.008 * bm_, -0.003 * bm_, -0.015 * bm_], 1)
        D[f"browOuterUp{nm}"] = np.stack([np.zeros(Nv), np.zeros(Nv), 0.014 * brow_mask(side, 0.035, 0.02) * sm((np.abs(X) - 0.025) / 0.03)], 1)
    inner = np.exp(-((np.abs(X) - 0.014) / 0.022) ** 2) * np.exp(-((Z - 1.812) / 0.012) ** 2) * sm((M_Y + 0.05 - Y) / 0.04)
    D["browInnerUp"] = np.stack([np.zeros(Nv), np.zeros(Nv), 0.016 * inner], 1)
    # eyes (lids)
    for side, nm in ((1, "Left"), (-1, "Right")):
        ul = upper_lid(side); ll = lower_lid(side)
        D[f"eyeBlink{nm}"] = np.stack([np.zeros(Nv), 0.002 * ul, -0.022 * ul + 0.006 * ll], 1)
        D[f"eyeWide{nm}"] = np.stack([np.zeros(Nv), 0.001 * (ul + ll), 0.013 * ul - 0.007 * ll], 1) + np.stack([np.zeros(Nv), np.zeros(Nv), 0.006 * brow_mask(side)], 1)
        D[f"eyeSquint{nm}"] = np.stack([np.zeros(Nv), np.zeros(Nv), -0.006 * ul + 0.006 * ll], 1)
    # visemes for explicit lip-sync (game-friendly): open vowels mostly drop the jaw, rounded ones purse the lips
    D["viseme_AA"] = rot_jaw(P, 6.0, jw * 0.95) + lip_dz(0.0006) + lip_widen(0.0014) + lip_back(0.0008)
    D["viseme_E"] = rot_jaw(P, 3.5, jw * 0.86) + lip_widen(0.0022) + lip_raise(0.0008) + lip_dz(0.0004) + lip_back(0.0005)
    D["viseme_I"] = rot_jaw(P, 1.6, jw * 0.70) + lip_widen(0.0026) + lip_raise(0.0010) + lip_dz(0.0002) + lip_back(0.0004)
    D["viseme_O"] = rot_jaw(P, 4.0, jw * 0.92) + lip_purse(0.34) + lip_dz(0.0006)
    D["viseme_U"] = rot_jaw(P, 2.4, jw * 0.60) + lip_purse(0.46) + lip_dz(0.0004)
    D["viseme_MBP"] = lip_press(0.0032) + lip_widen(0.0006) + lip_back(0.0005)
    D["viseme_FV"] = rot_jaw(P, 1.2, jw * 0.45) + lip_press(0.0020) + lower_tuck(0.0024) + lip_widen(0.0010) + lip_dz(0.0005) + lip_back(0.0004)
    D["viseme_L"] = rot_jaw(P, 3.2, jw * 0.86) + lip_widen(0.0010) + lip_dz(0.0004) + lip_raise(0.0005) + lip_back(0.0004)
    # left ear blown off (first gunner): collapse the ear shell into the side of the head
    ew = (sm((X - 0.080) / 0.010) * sm((Z - 1.715) / 0.018) * sm((1.818 - Z) / 0.016) *
          sm((Y + 0.045) / 0.015) * sm((0.055 - Y) / 0.015))
    ear_c = np.array([0.066, 0.004, 1.772])
    D["earBlownL"] = (ear_c[None, :] - P) * ew[:, None] * 0.96

    for name, delta in D.items():
        sk = head.shape_key_add(name=name, from_mix=False)
        co2 = (basis + delta).reshape(-1).astype(np.float32)
        sk.data.foreach_set("co", co2)
        sk.value = 0.0; sk.slider_min = 0.0; sk.slider_max = 1.0
        if not name.startswith("viseme_"):
            pass
    log("shape keys added", len(D))
    head.data.update()
    head.data.shape_keys.key_blocks["Basis"].value = 0.0

# ------------------------------------------------------------------ save blend + export GLB
blend_path = os.path.join(OUT, "trump_character.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
log("saved blend", blend_path)

glb_path = os.path.join(OUT, "trump_character.glb")
bpy.ops.object.select_all(action="DESELECT")
bpy.ops.export_scene.gltf(
    filepath=glb_path, export_format="GLB", use_selection=False, export_apply=False,
    export_skins=True, export_yup=True, export_animations=False, export_texcoords=True,
    export_morph=True, export_morph_normal=False, export_morph_animation=False, export_def_bones=True,
)
raw = open(glb_path, "rb").read(); jl = struct.unpack_from("<I", raw, 12)[0]; gj = json.loads(raw[20:20 + jl])
tgt = sum(len(pr.get("targets", [])) for m_ in gj["meshes"] for pr in m_["primitives"])
tot_faces = sum(len(o.data.polygons) for o in scn.objects if o.type == "MESH")
tot_tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in scn.objects if o.type == "MESH")
log("GLB %.2f MB; meshes=%d total_faces=%d total_tris=%d morph_targets=%d" % (len(raw) / 1e6, len(gj["meshes"]), tot_faces, tot_tris, tgt))
open(os.path.join(OUT, "stats.json"), "w").write(json.dumps({"faces": tot_faces, "tris": tot_tris, "glb_bytes": len(raw), "morph_targets": tgt}, indent=1))

# ------------------------------------------------------------------ renders
if RENDER:
    log("rendering previews ...")
    scn.render.engine = "BLENDER_EEVEE"
    try:
        scn.eevee.taa_render_samples = 32
        scn.eevee.use_raytracing = True
        scn.view_settings.view_transform = "Standard"
    except Exception as e:
        log("eevee settings", e)
    scn.world = bpy.data.worlds.new("World"); scn.world.use_nodes = True
    bg = scn.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.09, 0.10, 0.12, 1); bg.inputs[1].default_value = 0.6
    # studio lights
    for nm, loc, energy, size in [("key", (2.2, -3.0, 3.2), 95, 1.5), ("fill", (-2.8, -2.0, 2.2), 32, 1.8), ("rim", (0.8, 3.0, 2.8), 65, 1.2), ("front", (0.0, -2.2, 1.7), 16, 1.2)]:
        ld = bpy.data.lights.new(nm, "AREA"); lo = bpy.data.objects.new(nm, ld); link(lo); lo.location = loc; ld.energy = energy; ld.size = size
        lo.rotation_euler = (Vector((0, 0, 1.5)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    # floor
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=6.0)
    floor = bm_object("PreviewFloor", bm, mat("floor", "2C3038", 0.85), False); floor.location = (0, 0, 0)
    camd = bpy.data.cameras.new("PreviewCam"); cam = link(bpy.data.objects.new("PreviewCam", camd)); scn.camera = cam; camd.lens = 72
    scn.render.resolution_x = 520; scn.render.resolution_y = 720; scn.render.image_settings.file_format = "PNG"
    scn.render.film_transparent = False
    import numpy as _np

    def render_view(name, loc, target, rx=520, ry=720, lens=72):
        cam.location = loc; camd.lens = lens
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scn.render.resolution_x = rx; scn.render.resolution_y = ry
        p = os.path.join(OUT, name + ".png"); scn.render.filepath = p
        bpy.ops.render.render(write_still=True); return p

    def load_rgb(path):
        im = bpy.data.images.load(path, check_existing=False)
        w, h = im.size; px = _np.empty(w * h * 4, dtype=_np.float32); im.pixels.foreach_get(px)
        bpy.data.images.remove(im)
        return px.reshape(h, w, 4)[::-1, :, :3]

    def stitch(paths, cols, out_path, pad=6, bgc=(0.11, 0.115, 0.125)):
        tiles = [load_rgb(p) for p in paths]
        h, w = tiles[0].shape[:2]; rows = (len(tiles) + cols - 1) // cols
        out = _np.ones((rows * (h + pad) + pad, cols * (w + pad) + pad, 3), dtype=_np.float32) * _np.array(bgc)
        for i, t in enumerate(tiles):
            r, c = divmod(i, cols); y0 = pad + r * (h + pad); x0 = pad + c * (w + pad)
            out[y0:y0 + h, x0:x0 + w] = t[:h, :w]
        H, W = out.shape[:2]
        img = bpy.data.images.new("stitched", W, H, alpha=False)
        rgba = _np.ones((H, W, 4), dtype=_np.float32); rgba[:, :, :3] = out; rgba = rgba[::-1]
        img.pixels.foreach_set(rgba.ravel().astype(_np.float32)); img.filepath_raw = out_path; img.file_format = "PNG"; img.save()
        return out_path

    if not NO_KEYS and head.data.shape_keys:
        kb = head.data.shape_keys.key_blocks
        def clear_keys():
            for k in kb: k.value = 0.0
        def setk(name, val):
            if name in kb: kb[name].value = val
        # turnaround neutral
        clear_keys()
        views = [("pv_front", (0.0, -5.2, 1.25), (0, 0, 1.02), 520, 760),
                 ("pv_threeq", (2.9, -4.3, 1.35), (0, 0, 1.02), 520, 760),
                 ("pv_side", (5.2, 0.0, 1.22), (0, 0, 1.02), 520, 760),
                 ("pv_back", (-1.8, 4.8, 1.35), (0, 0, 1.02), 520, 760)]
        paths = [render_view(n, loc, tg, rx, ry) for n, loc, tg, rx, ry in views]
        stitch(paths, 4, os.path.join(OUT, "trump_turnaround.png"))
        # closeups: front head expressions
        close_loc = (0.0, -1.35, 1.78); close_tg = (0, 0, 1.775)
        exprs = [("neutral", []), ("smile", [("mouthSmileLeft", 0.9), ("mouthSmileRight", 0.9), ("cheekSquintLeft", 0.6), ("cheekSquintRight", 0.6), ("eyeSquintLeft", 0.3), ("eyeSquintRight", 0.3)]),
                 ("angry", [("browDownLeft", 1.0), ("browDownRight", 1.0), ("eyeSquintLeft", 0.5), ("eyeSquintRight", 0.5), ("mouthFrownLeft", 0.6), ("mouthFrownRight", 0.6), ("noseSneerLeft", 0.4), ("noseSneerRight", 0.4)]),
                 ("surprised", [("browInnerUp", 1.0), ("browOuterUpLeft", 0.8), ("browOuterUpRight", 0.8), ("eyeWideLeft", 0.8), ("eyeWideRight", 0.8), ("jawOpen", 0.55)]),
                 ("speaking", [("viseme_AA", 0.95), ("browInnerUp", 0.25)]),
                 ("pursed", [("mouthPucker", 0.85), ("mouthPressLeft", 0.5), ("mouthPressRight", 0.5), ("browDownLeft", 0.4), ("browDownRight", 0.4)])]
        tiles = []
        for nm, keys in exprs:
            clear_keys()
            for kn, kv in keys: setk(kn, kv)
            tiles.append(render_view("pv_expr_" + nm, close_loc, close_tg, 520, 620, lens=80))
        stitch(tiles, 3, os.path.join(OUT, "trump_expressions.png"))
        clear_keys()
        # viseme shapes sheet (MBP, FV, L, AA / E, I, O, U)
        vt = []
        for vn in ["viseme_MBP", "viseme_FV", "viseme_L", "viseme_AA", "viseme_E", "viseme_I", "viseme_O", "viseme_U"]:
            clear_keys(); setk(vn, 1.0)
            vt.append(render_view("pv_" + vn, close_loc, close_tg, 420, 480, lens=80))
        stitch(vt, 4, os.path.join(OUT, "trump_visemes.png"))
        clear_keys()
        log("rendered turnaround + expressions + visemes")


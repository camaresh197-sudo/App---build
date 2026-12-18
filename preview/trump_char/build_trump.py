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

SKIN = mat("skin", "D49B7A", 0.54)
SKIN_RUDDY = mat("skin_ruddy", "CF957C", 0.54)
SKIN_CREASE = mat("skin_crease", "C08D70", 0.68)
LIPS = mat("lips", "B87C70", 0.46)
MOUTH_IN = mat("mouth_inner", "150A0B", 1.0)
TEETH = mat("teeth", "D8CDB6", 0.44)
TONGUE = mat("tongue", "7A3434", 0.6)
EYE_WHITE = mat("eye_sclera", "CFC7B6", 0.42)
EYE_IRIS = mat("eye_iris", "1F3F5E", 0.45)
PUPIL = mat("eye_pupil", "000000", 1.0)
EYE_LIGHT = mat("eye_catchlight", "FFFFFF", 0.1)
LASH = mat("lash", "1A120C", 0.55)
NAIL = mat("nail", "E0BBA8", 0.38)

# crisp, non-cloudy eyes: matte pure-black pupils, satin irises/sclera, emissive white catchlight
for _m, _r, _s in [(PUPIL, 1.0, 0.0), (EYE_IRIS, 0.45, 0.22), (EYE_WHITE, 0.42, 0.22), (LASH, 0.8, 0.05)]:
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
HAIR_A = mat("hair", "C8B28A", 0.82)
HAIR_HI = mat("hair_highlight", "DDD0AC", 0.80)
HAIR_SH = mat("hair_shadow", "9A876A", 0.86)
BROW = mat("eyebrow", "8E7D65", 0.75)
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

# ------------------------------------------------------------------ Trump sculpt over the generic base
def sculpt(P):
    X, Y, Z = P[:, 0].copy(), P[:, 1].copy(), P[:, 2].copy()
    ax = np.abs(X)
    front = sm((0.03 - Y) / 0.05)
    # widen the sides of the head (temples, cheeks, ears) while keeping the eye line narrow
    X *= 1.0 + 0.090 * sm((ax - 0.018) / 0.045)
    # broader lower face / heavy jaw
    wj = sm((1.735 - Z) / 0.055) * sm((Z - 1.60) / 0.035) * front
    X *= 1.0 + 0.145 * wj
    for s in (1, -1):
        # sagging jowl pads hanging low off the jaw (older, heavier face)
        b = bump(P, (0.066 * s, -0.076, 1.647), (0.056, 0.056, 0.050))
        X += s * 0.0210 * b; Z -= 0.0135 * b; Y -= 0.0060 * b
        b = bump(P, (0.070 * s, -0.058, 1.618), (0.046, 0.050, 0.040))
        X += s * 0.0130 * b; Z -= 0.0080 * b; Y -= 0.0035 * b
        # mild hollow under the cheekbone (gaunt 80-year-old cheek)
        b = bump(P, (0.058 * s, -0.104, 1.690), (0.028, 0.036, 0.030))
        X -= s * 0.0020 * b; Y += 0.0026 * b
        # lower cheek fullness
        b = bump(P, (0.064 * s, -0.098, 1.712), (0.042, 0.046, 0.045))
        X += s * 0.0090 * b; Y -= 0.0040 * b
        # square jaw corners
        b = bump(P, (0.078 * s, -0.015, 1.650), (0.042, 0.050, 0.045))
        X += s * 0.012 * b; Y -= 0.002 * b
        # deep nasolabial fold from nose wing down past the mouth corner
        for tt in np.linspace(0, 1, 11):
            c = (np.array([0.023, -0.137, 1.706]) * (1 - tt) + np.array([0.041, -0.116, 1.670]) * tt)
            b = bump(P, (c[0] * s, c[1], c[2]), (0.011, 0.015, 0.011))
            X += s * 0.0022 * b; Y += 0.0032 * b
        # marionette fold below the mouth corner down the chin to the jaw
        for tt in np.linspace(0, 1, 9):
            c = (np.array([0.036, -0.119, 1.692]) * (1 - tt) + np.array([0.045, -0.088, 1.622]) * tt)
            b = bump(P, (c[0] * s, c[1], c[2]), (0.009, 0.012, 0.010))
            X += s * 0.0012 * b; Y += 0.0026 * b
        # hooded upper eyelid (lower it) + squinted lower lid (raise it) + eye bags
        wu = sm(1.0 - ((X - ex * s) / 0.021) ** 2 - ((Z - (ez + 0.006)) / 0.0095) ** 2) * sm((0.018 - (Y - ey - 0.036)) / 0.020)
        wl = sm(1.0 - ((X - ex * s) / 0.019) ** 2 - ((Z - (ez - 0.007)) / 0.0075) ** 2) * sm((0.018 - (Y - ey - 0.036)) / 0.020)
        Z -= 0.0016 * wu; Y -= 0.0010 * wu
        Z += 0.0010 * wl
        # sunken orbit above the eye, heavy under-eye bag, crease below it
        b = bump(P, (0.036 * s, -0.116, 1.783), (0.026, 0.020, 0.011))
        Y += 0.0026 * b
        b = bump(P, (0.036 * s, -0.114, 1.771), (0.024, 0.020, 0.009))
        Z -= 0.0030 * b; Y -= 0.0018 * b
        b = bump(P, (0.036 * s, -0.112, 1.761), (0.022, 0.018, 0.004))
        Y += 0.0016 * b; Z += 0.0008 * b
        # crow's feet: three grooves radiating from the outer eye corner
        for ang_ in (0.28, 0.0, -0.28):
            for tt in np.linspace(0.25, 1.0, 5):
                cx_ = (0.055 + 0.016 * tt * math.cos(ang_)) * s
                cz_ = (ez - 0.001) + 0.016 * tt * math.sin(ang_)
                b = bump(P, (cx_, -0.108, cz_), (0.006, 0.010, 0.0022))
                Y += 0.0012 * b
    # chin: broad, forward, cleft dimple
    b = bump(P, (0.0, -0.105, 1.634), (0.048, 0.045, 0.036))
    Y -= 0.0105 * b; X *= 1.0 + 0.060 * b; Z += 0.002 * b
    b = bump(P, (0.0, -0.125, 1.640), (0.011, 0.020, 0.014))
    Y += 0.0032 * b
    # submental fullness / sagging double chin / neck wattle (older, heavier neck)
    b = bump(P, (0.0, -0.050, 1.612), (0.080, 0.060, 0.042))
    Z -= 0.021 * b; Y -= 0.0080 * b; X *= 1.0 + 0.065 * b
    b = bump(P, (0.0, -0.066, 1.590), (0.068, 0.054, 0.038))
    Z -= 0.015 * b; Y -= 0.0050 * b; X *= 1.0 + 0.045 * b
    b = bump(P, (0.0, -0.074, 1.566), (0.056, 0.046, 0.030))
    Z -= 0.009 * b; Y -= 0.0030 * b; X *= 1.0 + 0.030 * b
    # neck crease line under the wattle
    g_ = np.exp(-((Z - (1.583 + 0.002 * np.sin(X * 120.0))) / 0.0028) ** 2) * sm((0.055 - np.abs(X)) / 0.025) * sm((0.02 - Y) / 0.04)
    Y += 0.0014 * g_
    # thick neck
    wn = sm((1.645 - Z) / 0.035) * sm((Z - 1.545) / 0.035)
    X *= 1.0 + 0.10 * wn
    Y += (Y - 0.0) * 0.05 * wn
    # nose: straight bridge, rounded/a bit bulbous tip, wider wings
    b = bump(P, (0.0, -0.132, 1.740), (0.018, 0.030, 0.038))
    Y -= 0.0090 * b
    b = bump(P, (0.0, -0.150, 1.724), (0.022, 0.026, 0.018))
    Y -= 0.0105 * b
    for s in (1, -1):
        b = bump(P, (0.020 * s, -0.134, 1.712), (0.014, 0.020, 0.014))
        X += s * 0.0070 * b; Y -= 0.0035 * b
    # brow ridge heavier/lower
    for s in (1, -1):
        b = bump(P, (0.036 * s, -0.129, 1.801), (0.040, 0.030, 0.018))
        Y -= 0.0060 * b; Z -= 0.0030 * b
    # lips: flat, wide vermilion sitting flush on the face (no pout / no forward projection)
    b = bump(P, (0.0, -0.130, 1.706), (0.047, 0.026, 0.015))
    Y -= 0.0018 * b; X *= 1.0 + 0.055 * b
    b = bump(P, (0.0, -0.132, 1.710), (0.034, 0.020, 0.0080))
    Y -= 0.0010 * b
    b = bump(P, (0.0, -0.131, 1.699), (0.033, 0.020, 0.0090))
    Y -= 0.0012 * b
    # mouth-line crease: pull the seam inward slightly
    b = bump(P, (0.0, -0.138, 1.7055), (0.034, 0.012, 0.0024))
    Y += 0.0018 * b
    for s in (1, -1):
        b = bump(P, (0.042 * s, -0.120, 1.703), (0.013, 0.016, 0.010))
        Z -= 0.0012 * b; Y -= 0.0003 * b; X += s * 0.0022 * b
    # philtrum groove
    b = bump(P, (0.0, -0.134, 1.720), (0.006, 0.014, 0.010))
    Y += 0.0015 * b
    # lower-face flesh pushes forward (heavy jaw/mouth)
    wl0 = sm((1.715 - Z) / 0.03) * sm((Z - 1.60) / 0.04) * sm((0.03 - Y) / 0.05)
    Y -= 0.0035 * wl0
    # forehead wrinkles (4 wavy grooves) + glabella furrows between the brows
    fw_z = sm((-(Y + 0.02)) / 0.05) * sm((0.070 - np.abs(X)) / 0.03)
    for cz_w, amp_w in ((1.821, 0.0011), (1.834, 0.0015), (1.847, 0.0016), (1.860, 0.0012)):
        zc_w = cz_w + 0.0024 * np.sin(X * 62.0 + cz_w * 35.0)
        g = np.exp(-((Z - zc_w) / 0.0024) ** 2) * sm((0.058 - np.abs(X)) / 0.03) * fw_z * sm((Z - 1.800) / 0.012)
        Y += amp_w * g
    for s in (1, -1):
        g = np.exp(-((X - s * 0.0085) / 0.0020) ** 2) * sm((Z - 1.788) / 0.008) * sm((1.815 - Z) / 0.008) * sm((0.02 - Y) / 0.05)
        Y += 0.0016 * g
    # forehead/cranium a bit broader and taller
    wf = sm((Z - 1.80) / 0.05) * sm((0.07 - Y) / 0.08 + 0.4)
    X *= 1.0 + 0.030 * wf
    return np.stack([X, Y, Z], axis=1)

P0 = sculpt(P0)
head_me.vertices.foreach_set("co", P0.ravel()); head_me.update()
head = link(bpy.data.objects.new("TrumpHead", head_me))
# apply Catmull-Clark once -> ~51.8k quads; do this BEFORE shape keys
subsurf(head, 1)
# local refinement around the mouth only (deformation + material edge resolution)
_bm = bmesh.new(); _bm.from_mesh(head.data); _bm.faces.ensure_lookup_table()
_sel = []
for f in _bm.faces:
    c_ = f.calc_center_median()
    if abs(c_.x) < 0.048 and abs(c_.z - M_Z) < 0.034 and c_.y < -0.070 and f.normal.y < -0.15:
        _sel.append(f)
_edges = set()
for f in _sel:
    for e in f.edges: _edges.add(e)
bmesh.ops.subdivide_edges(_bm, edges=list(_edges), cuts=1, use_grid_fill=True)
_bm.to_mesh(head.data); _bm.free(); head.data.update()
log("mouth local subdiv faces", len(_sel))
log("head faces after subsurf", len(head.data.polygons), "verts", len(head.data.vertices))
# real mouth opening: remove the front lip faces inside a lens-shaped parting slit
def _slit_h(cx):
    u_ = cx / 0.0285
    return 0.00112 * (1.0 - u_ * u_) ** 0.62 if abs(u_) < 1.0 else 0.0
def _in_slit(c):
    if c.y > -0.09 or abs(c.x) > 0.0285: return False
    zc_ = M_Z + 0.0008 - 0.0016 * (c.x / 0.0285) ** 2
    return abs(c.z - zc_) < _slit_h(c.x) + 0.00105
_bm = bmesh.new(); _bm.from_mesh(head.data)
_del = [f for f in _bm.faces if _in_slit(f.calc_center_median())]
bmesh.ops.delete(_bm, geom=_del, context="FACES")
# snap the ragged boundary loop onto the smooth lens curve so the lip seam is clean
_bm.edges.ensure_lookup_table()
_bnd = set()
for e_ in _bm.edges:
    if e_.is_boundary:
        for v_ in e_.verts: _bnd.add(v_)
for v_ in _bnd:
    c_ = v_.co
    if c_.y < -0.095 and abs(c_.x) < 0.029 and abs(c_.z - M_Z) < 0.012:
        zc_ = M_Z + 0.0008 - 0.0016 * (min(1.0, abs(c_.x) / 0.0285)) ** 2
        h_ = _slit_h(c_.x); side_ = 1.0 if c_.z >= zc_ else -1.0
        c_.z = zc_ + side_ * h_
_bm.to_mesh(head.data); _bm.free(); head.data.update()
RIM_MASK = np.zeros(len(head.data.polygons), dtype=bool)
log("mouth slit faces removed", len(_del))

# ------------------------------------------------------------------ head materials + regions
for m in [SKIN, LIPS, MOUTH_IN, SKIN_RUDDY, SKIN_CREASE]:
    head.data.materials.append(m)
# straighten face centers/normals
N = len(head.data.vertices)
co = np.empty(N * 3); head.data.vertices.foreach_get("co", co); P = co.reshape(-1, 3)
pc = np.empty(len(head.data.polygons) * 3); head.data.polygons.foreach_get("center", pc); C = pc.reshape(-1, 3)
pn = np.empty(len(head.data.polygons) * 3); head.data.polygons.foreach_get("normal", pn); NF = pn.reshape(-1, 3)
wM = 0.0320
u = np.clip(C[:, 0] / (wM * 1.10), -1, 1); k = np.sqrt(np.clip(1 - u * u, 0, 1)); dz = C[:, 2] - M_Z
# anatomical vermilion: cupid's bow on top, fuller lower lip, tapered corners
top_l = (0.0066 - 0.0012 * np.exp(-(u / 0.16) ** 2) + 0.0019 * np.exp(-((np.abs(u) - 0.32) / 0.24) ** 2)) * k ** 0.72
bot_l = 0.0088 * k ** 0.80
front_f = (C[:, 1] < M_Y + 0.030) & (NF[:, 1] < 0.25)
lipmask = (dz > -bot_l) & (dz < top_l) & front_f & (k > 0.08)
lipmask[RIM_MASK] = False
# mouth bag interior: faces hidden behind the frontmost surface as seen from straight ahead, inside the mouth box
cand = (((C[:, 0] / (wM * 0.88)) ** 2 + ((C[:, 2] - M_Z) / 0.0225) ** 2 < 1.0) &
        (C[:, 1] > M_Y - 0.002) & (C[:, 1] < -0.030))
inside = np.zeros(len(head.data.polygons), dtype=bool)
bvh2 = BVHTree.FromPolygons([tuple(v) for v in P], [tuple(p_.vertices) for p_ in head.data.polygons])
for fi in np.nonzero(cand)[0]:
    cx_, cy_, cz_ = C[fi]
    hit = bvh2.ray_cast(Vector((cx_, -0.35, cz_)), Vector((0, 1, 0)), 1.5)
    if hit[0] is not None and hit[2] != fi and (cy_ - hit[0][1]) > 0.0020:
        inside[fi] = True
idx = np.zeros(len(head.data.polygons), dtype=np.int32)
idx[lipmask & ~inside] = 1
idx[inside] = 2
idx[RIM_MASK] = 2
inside[RIM_MASK] = True
# ruddy/cheek flush (very subtle material variation on cheeks/nose)
flush = ((bump(C, (0.060, -0.108, 1.718), (0.036, 0.040, 0.030)) + bump(C, (-0.060, -0.108, 1.718), (0.036, 0.040, 0.030))) +
         bump(C, (0.0, -0.150, 1.711), (0.022, 0.030, 0.018))) > 0.55
idx[flush & (idx == 0)] = 3
# age creases: thin darker skin lines (forehead, glabella, crow's feet, under-eye, nasolabial, marionette)
def _seg_d(px, pz, a, b):
    ax_, az_ = a; bx_, bz_ = b
    dx_, dz_ = bx_ - ax_, bz_ - az_
    t_ = np.clip(((px - ax_) * dx_ + (pz - az_) * dz_) / (dx_ * dx_ + dz_ * dz_), 0, 1)
    return np.hypot(px - (ax_ + t_ * dx_), pz - (az_ + t_ * dz_))
_cx = C[:, 0]; _cz = C[:, 2]; _cy = C[:, 1]
_frontc = (C[:, 1] < M_Y + 0.035) & (NF[:, 1] < 0.35)
crease = np.zeros(len(C), dtype=bool)
for cz_w in (1.821, 1.834, 1.847, 1.860):
    zline = cz_w + 0.0024 * np.sin(_cx * 62.0 + cz_w * 35.0)
    crease |= (np.abs(_cz - zline) < 0.0010) & (np.abs(_cx) < 0.046) & _frontc & (_cz > 1.802)
crease |= (np.abs(np.abs(_cx) - 0.0085) < 0.00095) & (_cz > 1.790) & (_cz < 1.812) & _frontc
for s_ in (1, -1):
    for ang_ in (0.28, 0.0, -0.28):
        ax_, az_ = s_ * 0.0565, ez - 0.001
        bx_, bz_ = ax_ + s_ * 0.0165 * math.cos(ang_), az_ + 0.0165 * math.sin(ang_)
        crease |= (_seg_d(_cx, _cz, (ax_, az_), (bx_, bz_)) < 0.00085) & _frontc & ((_cx * s_) > 0.0565)
uxe = ez - 0.0155 - 0.0030 * np.clip((np.abs(_cx) - ex) / 0.014, -1, 1) ** 2
crease |= (np.abs(_cz - uxe) < 0.00095) & (np.abs(np.abs(_cx) - ex) < 0.0105) & _frontc
for s_ in (1, -1):
    crease |= (_seg_d(_cx * s_, _cz, (0.025, 1.704), (0.041, 1.671)) < 0.00105) & _frontc & (_cy < -0.085)
    crease |= (_seg_d(_cx * s_, _cz, (0.036, 1.694), (0.045, 1.624)) < 0.00095) & _frontc & (_cy < -0.085)
idx[crease & (idx == 0)] = 4
head.data.polygons.foreach_set("material_index", idx)
log("head material regions lips", int((lipmask & ~inside).sum()), "mouth", int(inside.sum()), "flush", int((flush & (idx == 3)).sum()), "creases", int((idx == 4).sum()))

# ------------------------------------------------------------------ eyes, teeth, tongue
def _eye_cap(name, ec, rr, max_ang, mat_, out=0.00028, rings=10, segs=36):
    # clean spherical-cap mesh that hugs the front of the eyeball (no intersecting flat iris/pupil discs)
    bm = bmesh.new()
    def pt(th, ph):
        return (ec[0] + (rr[0] + out) * math.sin(th) * math.cos(ph),
                ec[1] - (rr[1] + out) * math.cos(th),
                ec[2] + (rr[2] + out) * math.sin(th) * math.sin(ph))
    cv = bm.verts.new(pt(0.0, 0.0)); rows = []
    for k in range(1, rings + 1):
        th = max_ang * k / rings
        rows.append([bm.verts.new(pt(th, 2 * math.pi * i / segs)) for i in range(segs)])
    for i in range(segs):
        bm.faces.new((cv, rows[0][i], rows[0][(i + 1) % segs]))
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
    # sclera (base eyeball mesh)
    me = BASE["eye_sclera"].copy(); me.name = f"eye_white_{tag}"
    vv = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", vv); vv = vv.reshape(-1, 3)
    if side < 0: vv[:, 0] = 2 * CX - vv[:, 0]
    q = a2t(vv)
    me.vertices.foreach_set("co", q.ravel()); me.update()
    for p in me.polygons: p.use_smooth = True
    ob = link(bpy.data.objects.new(f"eye_white_{tag}", me)); me.materials.append(EYE_WHITE)
    out.append(ob)
    # eyeball ellipsoid from the fitted sclera mesh (clean concentric caps for iris / pupil / catchlight)
    mn, mx = q.min(0), q.max(0); ec = (mn + mx) * 0.5; rr = (mx - mn) * 0.5
    iris_r = min(0.0070, float(rr[0]) * 0.53, float(rr[2]) * 0.53)
    pupil_r = min(0.0030, iris_r * 0.43)
    out.append(_eye_cap(f"eye_iris_{tag}", ec, rr, math.asin(iris_r / max(float(rr[0]), 1e-5)), EYE_IRIS, out=0.00018))
    out.append(_eye_cap(f"eye_pupil_{tag}", ec, rr, math.asin(pupil_r / max(float(rr[0]), 1e-5)), PUPIL, out=0.00032))
    # catchlight glint upper-left of pupil
    gx = ec[0] - 0.0022; gz = ec[2] + 0.0026
    # place on the ellipsoid front surface
    nx = (gx - ec[0]) / rr[0]; nz = (gz - ec[2]) / rr[2]
    ny = -math.sqrt(max(0.0, 1.0 - nx * nx - nz * nz))
    gc = np.array([gx + 0.0005 * nx, ec[1] + rr[1] * ny - 0.00048, gz + 0.0005 * nz])
    bm = bmesh.new(); rc = 0.00105
    vs = [bm.verts.new((gc[0] + math.cos(a) * rc, gc[1] - 0.00015 * (1 - (math.cos(a) ** 2 + math.sin(a) ** 2)) - 0.0002, gc[2] + math.sin(a) * rc)) for a in [2 * math.pi * k / 14 for k in range(14)]]
    bm.faces.new(vs); ob = bm_object(f"eye_glint_{tag}", bm, EYE_LIGHT); out.append(ob)
    return out

def curved_patch(name, x0, x1, z0, z1, yfn, nx=16, nz=6, mat_=None, subdiv=1):
    def fn(u, v):
        x = x0 + (x1 - x0) * u; z = z0 + (z1 - z0) * v
        return (x, yfn(x, z), z)
    # make sure face normal faces -Y (front)
    bm = bmesh.new(); rws = []
    for j in range(nz + 1):
        v = j / nz; row = []
        for i in range(nx + 1):
            row.append(bm.verts.new(fn(i / nx, v)))
        rws.append(row)
    for j in range(nz):
        for i in range(nx):
            bm.faces.new((rws[j][i], rws[j + 1][i], rws[j + 1][i + 1], rws[j][i + 1]))
    ob = bm_object(name, bm, mat_)
    if subdiv: subsurf(ob, subdiv)
    return ob

eyes = []; ex_list = []
eyes += eye_objects("L", 1, ex_list); eyes += eye_objects("R", -1, ex_list)
# teeth rows: individual rounded teeth along the dental arch, slightly forward so they show in open vowels
def teeth_row(name, upper):
    bm = bmesh.new()
    widths = [0.0050, 0.0056, 0.0061, 0.0065, 0.0065, 0.0065, 0.0065, 0.0061, 0.0056, 0.0050]
    scl = 0.056 / sum(widths); widths = [w * scl for w in widths]
    x = -sum(widths) / 2
    for i, w in enumerate(widths):
        cx = x + w / 2; x += w
        u = cx / 0.029
        yy = M_Y + 0.0125 + 0.0068 * u * u + (0.0 if upper else 0.0015)
        zc = M_Z + (0.0086 if upper else -0.0096) - 0.0008 * min(1.0, abs(u))
        hz = 0.0062 if abs(cx) < 0.020 else 0.0056
        bm2 = bmesh.new(); bmesh.ops.create_cube(bm2, size=1.0)
        for v in bm2.verts:
            v.co = (v.co.x * w * 0.91, v.co.y * 0.0034, v.co.z * hz * 2.0)
        try:
            bmesh.ops.bevel(bm2, geom=list(bm2.edges), offset=0.0011, segments=2, affect="EDGES", profile=0.55)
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
# tongue: small ellipsoid
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=1.0)
for v in bm.verts:
    v.co = (v.co.x * 0.0175, v.co.y * 0.014 + (M_Y + 0.0265), v.co.z * 0.0055 + (M_Z - 0.0185))
tongue = bm_object("tongue", bm, TONGUE); subsurf(tongue, 1)
# dark mouth bag behind the opening
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=14, radius=1.0)
for v in bm.verts:
    v.co = (v.co.x * 0.036, v.co.y * 0.030 + (M_Y + 0.058), v.co.z * 0.027 + (M_Z - 0.003))
bag = bm_object("MouthBag", bm, MOUTH_IN); subsurf(bag, 1)

# ------------------------------------------------------------------ hair
HAIR_C = np.array([0.0, 0.008, 1.790]); RX, RY, RZ = 0.1015, 0.119, 0.128

def hairline_z(th):
    a = np.abs(th)
    zh = 1.862 - 0.074 * np.sin(th) ** 2 - 0.100 * sm((a - math.pi / 2) / (math.pi / 2))
    return zh

def hair_fn(u, v, return_h=False):
    th = (u * 2 - 1) * math.pi
    zh = hairline_z(th)
    phi0 = math.asin(max(-0.995, min(0.995, (zh - HAIR_C[2]) / RZ)))
    phi = phi0 + (math.pi / 2 - phi0) * v
    cx_, sy = math.cos(phi), math.sin(phi)
    dirx, diry, dirz = math.sin(th) * cx_, -math.cos(th) * cx_, sy
    base = np.array([HAIR_C[0] + dirx * RX, HAIR_C[1] + diry * RY, HAIR_C[2] + dirz * RZ])
    nrm = np.array([dirx / RX, diry / RY, dirz / RZ]); nrm = nrm / (np.linalg.norm(nrm) + 1e-9)
    # signature swept-back comb-over: high front quiff, combed toward his left (+X) and back
    quiff = math.exp(-((th - 0.32) / 0.78) ** 2) * math.exp(-((phi - 1.03) / 0.48) ** 2)
    crest = math.exp(-((th + 0.42) / 0.55) ** 2) * math.exp(-((phi - 1.06) / 0.42) ** 2)
    left_roll = math.exp(-((th - 1.12) / 0.50) ** 2) * math.exp(-((phi - 0.18) / 0.48) ** 2)
    back_round = math.exp(-((th - 2.55) / 0.75) ** 2) * math.exp(-((phi - 0.20) / 0.55) ** 2)
    nape = math.exp(-((abs(th) - 2.92) / 0.32) ** 2) * math.exp(-((v - 0.035) / 0.10) ** 2)
    # broad oblique wave ridges following the sweep (front right -> top -> left/back)
    w1 = math.sin(10.5 * th - 6.5 * phi + 2.2 * math.sin(2 * th + 0.4))
    w2 = math.sin(21 * th - 12 * phi + 3.1 * math.sin(1.5 * th))
    h = 0.0044 + sm(v / 0.10) * (0.018 * quiff + 0.010 * crest + 0.0075 * left_roll + 0.009 * back_round + 0.004 * nape)
    h += (0.0013 * w1 + 0.0004 * w2) * (0.35 + 0.65 * math.exp(-((th - 0.25) / 1.25) ** 2)) * sm(v / 0.08)
    # lift the front hairline edge slightly so it reads as swept-up hair, not a cap
    h += 0.004 * sm((0.15 - v) / 0.15) * math.exp(-((th - 0.15) / 0.9) ** 2) * sm(phi / 0.2)
    p = base + nrm * h
    if return_h:
        return p, h, w1, th, phi
    return tuple(p)

def fx_weight(th, phi):
    return math.exp(-((th - 0.2) / 1.2) ** 2) * math.exp(-((phi - 0.8) / 0.8) ** 2)

HU, HV = 168, 82
bm = bmesh.new(); rows = []; hvals = []
for j in range(HV + 1):
    v = j / HV; row = []
    for i in range(HU):
        u = i / HU
        p, h, groove, th, phi = hair_fn(u, v, return_h=True)
        row.append(bm.verts.new(p)); hvals.append((groove, th, phi, v))
    rows.append(row)
for j in range(HV):
    for i in range(HU):
        a = rows[j][i]; b = rows[j][(i + 1) % HU]; c = rows[j + 1][(i + 1) % HU]; d = rows[j + 1][i]
        try:
            f = bm.faces.new((a, b, c, d)); f.smooth = True
        except ValueError:
            pass
bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.co.z > 1.90], dist=1e-5)
hair_me = bpy.data.meshes.new("TrumpHair"); bm.to_mesh(hair_me); bm.free()
for p_ in hair_me.polygons: p_.use_smooth = True
hair_me.materials.append(HAIR_A); hair_me.materials.append(HAIR_HI); hair_me.materials.append(HAIR_SH)
pc = np.empty(len(hair_me.polygons) * 3); hair_me.polygons.foreach_get("center", pc); hc = pc.reshape(-1, 3)
mi = np.zeros(len(hair_me.polygons), dtype=np.int32)
edge = (hc[:, 2] < 1.775) & (hc[:, 1] > 0.035)
mi[edge] = 2
topfront = (hc[:, 2] > 1.845) & (hc[:, 1] < 0.015) & (hc[:, 0] > -0.035)
mi[topfront] = 1
hair = link(bpy.data.objects.new("TrumpHair", hair_me))
hair.data.polygons.foreach_set("material_index", mi)
subsurf(hair, 1)
log("hair faces", len(hair.data.polygons))


def brow_mesh(side):
    pts = []; rr = []
    for i in range(13):
        t = i / 12.0; x = side * (0.011 + 0.058 * t)
        z = 1.7975 + 0.0025 * math.sin(math.pi * min(1.0, t / 0.82)) * (1 - 0.15 * max(0.0, t - 0.65) / 0.35) - 0.0045 * t
        y = -0.128 + 0.020 * (abs(x) / 0.07) ** 2 + 0.003
        pts.append((x, y, z)); rr.append((0.0020 + 0.0028 * math.sin(math.pi * (0.12 + 0.78 * t)) - 0.0010 * t) * 0.82)
    return tube_loft(f"brow_{'L' if side > 0 else 'R'}", pts, rr, seg=14, mat_=BROW, subdiv=2)
brows = [brow_mesh(1), brow_mesh(-1)]
log("brows faces", sum(len(o.data.polygons) for o in brows))

def lash_mesh(side):
    cx_e = side * ex; cy_e = ey; cz_e = ez; r_eye = 0.0134
    pts = []; rr = []
    for i in range(15):
        t = i / 14.0; a = (t * 2 - 1) * 1.05
        dx = math.sin(a) * 0.0150
        dz = 0.0102 * math.cos(a)
        rem = max(0.00002, r_eye * r_eye - dx * dx - dz * dz)
        y = cy_e - math.sqrt(rem) - 0.0018 - 0.0012 * math.cos(a)
        pts.append((cx_e + dx, y, cz_e + dz + 0.0006))
        rr.append(0.0014 + 0.0014 * math.sin(math.pi * t))
    return tube_loft("lash_" + ("L" if side > 0 else "R"), pts, rr, seg=8, mat_=LASH, subdiv=1)
def lower_lash_mesh(side):
    cx_e = side * ex; cy_e = ey; cz_e = ez; r_eye = 0.0134
    pts = []; rr = []
    for i in range(11):
        t = i / 10.0; a = (t * 2 - 1) * 0.92
        dx = math.sin(a) * 0.0112
        dz = -0.0082 - 0.0022 * math.cos(a)
        rem = max(0.00002, r_eye * r_eye - dx * dx - dz * dz)
        y = cy_e - math.sqrt(rem) - 0.0016
        pts.append((cx_e + dx, y, cz_e + dz))
        rr.append(0.0006 + 0.0007 * math.sin(math.pi * t))
    return tube_loft("llash_" + ("L" if side > 0 else "R"), pts, rr, seg=7, mat_=LASH, subdiv=1)
lower_lashes = [lower_lash_mesh(1), lower_lash_mesh(-1)]
lashes = [lash_mesh(1), lash_mesh(-1)] + lower_lashes
log("lash faces", sum(len(o.data.polygons) for o in lashes))

# ------------------------------------------------------------------ body: suit, shirt, tie, arms, legs, shoes, hands
# jacket torso (heavy-set, belly, broad chest/shoulders)
TORSO_RINGS = [
    (0.76, 0.246, 0.194, 0, -0.036), (0.80, 0.250, 0.208, 0, -0.052), (0.84, 0.262, 0.224, 0, -0.055),
    (0.88, 0.270, 0.235, 0, -0.054), (0.93, 0.276, 0.240, 0, -0.050), (0.99, 0.274, 0.235, 0, -0.043),
    (1.05, 0.268, 0.225, 0, -0.034), (1.12, 0.262, 0.214, 0, -0.026), (1.19, 0.258, 0.204, 0, -0.020),
    (1.26, 0.254, 0.195, 0, -0.012), (1.33, 0.253, 0.180, 0, -0.004), (1.40, 0.262, 0.170, 0, 0.000),
    (1.46, 0.276, 0.168, 0, 0.002), (1.50, 0.292, 0.162, 0, 0.004), (1.535, 0.298, 0.156, 0, 0.006),
    (1.565, 0.283, 0.150, 0, 0.008), (1.60, 0.228, 0.138, 0, 0.008), (1.625, 0.160, 0.112, 0, 0.008),
    (1.645, 0.100, 0.088, 0, 0.008),
]
torso = ellip_loft("SuitTorso", TORSO_RINGS, seg=120, mat_=SUIT, subdiv=2)

def torso_front_y(z, x=0.0):
    """approximate front surface y of the torso ellipse at height z, position x (negative y)."""
    zs = np.array([r[0] for r in TORSO_RINGS]); rx = np.array([r[1] for r in TORSO_RINGS]); ry = np.array([r[2] for r in TORSO_RINGS]); cy = np.array([r[4] for r in TORSO_RINGS])
    i = np.argsort(zs); rx_i = np.interp(z, zs[i], rx[i]); ry_i = np.interp(z, zs[i], ry[i]); cy_i = np.interp(z, zs[i], cy[i])
    q = max(0.0, 1.0 - (x / max(rx_i, 1e-6)) ** 2)
    return cy_i - ry_i * math.sqrt(q)

def torso_rx_ry(z):
    zs = np.array([r[0] for r in TORSO_RINGS]); rx_ = np.array([r[1] for r in TORSO_RINGS])
    ry_ = np.array([r[2] for r in TORSO_RINGS]); cy_ = np.array([r[4] for r in TORSO_RINGS])
    i = np.argsort(zs)
    return float(np.interp(z, zs[i], rx_[i])), float(np.interp(z, zs[i], ry_[i])), float(np.interp(z, zs[i], cy_[i]))

def torso_front_y(z, x=0.0):
    """approximate front surface y of the torso ellipse at height z, position x (negative y)."""
    rx_i, ry_i, cy_i = torso_rx_ry(z)
    q = max(0.0, 1.0 - (x / max(rx_i, 1e-6)) ** 2)
    return cy_i - ry_i * math.sqrt(q)

SHIRT_TOP = 1.634
def shirt_hw(z):
    v = max(0.0, min(1.0, (z - 1.105) / (SHIRT_TOP - 1.105)))
    return 0.024 + 0.096 * v ** 1.38

# white shirt V panel (reaches right up under the collar, no gap)
def shirt_fn(u, v):
    z = 1.105 + (SHIRT_TOP - 1.105) * v
    x = (u * 2 - 1) * shirt_hw(z)
    return (x, torso_front_y(z, x) - 0.0045, z)
shirt = grid_surface("ShirtV", shirt_fn, 30, 30, SHIRT, subdiv=1)

# tie: long red silk tie, narrower at the knot then widening down the belly
def tie_center_y(z): return torso_front_y(z, 0.0) - 0.012
def tie_fn(u, v):
    z = 1.566 - (1.566 - 0.905) * v
    hw = 0.017 + 0.020 * sm(v / 0.34) - 0.022 * sm((v - 0.84) / 0.16) ** 1.15
    x = (u * 2 - 1) * hw
    y = tie_center_y(z) - 0.0028 * (1 - (u * 2 - 1) ** 2)
    return (x, y, z)
tie = grid_surface("Tie", tie_fn, 16, 44, TIE, subdiv=1)

# tie knot: rounded trapezoid (wide at the collar, tapering down) with a soft dimple
def knot_front(z): return torso_front_y(z, 0.0) - 0.0225
KNOT_RINGS = [(1.638, 0.0225, 0.0070), (1.628, 0.0270, 0.0105), (1.614, 0.0290, 0.0130), (1.596, 0.0268, 0.0138),
              (1.578, 0.0228, 0.0128), (1.562, 0.0180, 0.0105), (1.552, 0.0145, 0.0075)]
knot = ellip_loft("TieKnot", [(z, rxx, ryy, 0.0, knot_front(z) + ryy) for z, rxx, ryy in KNOT_RINGS],
                  seg=40, mat_=TIE, subdiv=1)

# lapels: raised navy strips framing the shirt V, from collar to button
def lapel_mesh(side):
    rows = []
    bm = bmesh.new()
    zs = np.linspace(1.105, SHIRT_TOP - 0.002, 28)
    for z in zs:
        inner = shirt_hw(z) + 0.002
        rx_z, _, _ = torso_rx_ry(z)
        outer = min(inner + 0.034 + 0.030 * ((z - 1.105) / (SHIRT_TOP - 1.105)) ** 1.1, rx_z * 0.90)
        xin = side * inner; xout = side * outer; xm = (xin + xout) / 2
        yin = torso_front_y(z, xin) - 0.010; ym = torso_front_y(z, xm) - 0.0085; yout = torso_front_y(z, xout) - 0.003
        rows.append([bm.verts.new((xin, yin, z)), bm.verts.new((xm, ym, z)), bm.verts.new((xout, yout, z))])
    for a, b in zip(rows, rows[1:]):
        for k in range(2):
            if side > 0: bm.faces.new((a[k], b[k], b[k + 1], a[k + 1]))
            else: bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
    ob = bm_object(f"Lapel_{'L' if side > 0 else 'R'}", bm, SUIT_HI)
    subsurf(ob, 1); return ob
lapels = [lapel_mesh(1), lapel_mesh(-1)]

# shirt collar: tapered stand around the neck sitting outside the jacket's top edge (no dark gap)
def collar_band_fn(u, v):
    th = (u * 2 - 1) * math.pi
    z = 1.620 + 0.050 * v
    sv = sm(v * 1.1)
    rx_c = 0.104 - 0.031 * sv
    ry_c = 0.097 - 0.031 * sv
    return (math.sin(th) * rx_c, 0.010 - math.cos(th) * ry_c, z)
collar = grid_surface("ShirtCollar", collar_band_fn, 52, 8, SHIRT, subdiv=1)

# pointed collar wings folded over the shirt front
def wing(side):
    bm = bmesh.new(); rows = []
    NU, NV = 8, 8
    for j in range(NV + 1):
        v = j / NV  # 0 = top edge, 1 = tip
        x_in = side * (0.025 + 0.017 * v)
        x_out = side * (0.080 + (0.048 - 0.080) * v ** 1.25)
        z_in = 1.654 + (1.595 - 1.654) * v
        z_out = 1.638 + (1.595 - 1.638) * v
        row = []
        for i in range(NU + 1):
            u = i / NU
            x = x_in + (x_out - x_in) * u
            z = z_in + (z_out - z_in) * u
            off = 0.0125 - 0.0048 * v + 0.0015 * math.sin(math.pi * u) * math.sin(math.pi * min(1.0, v * 1.1))
            row.append(bm.verts.new((x, torso_front_y(z, x) - off, z)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(NU):
            if side > 0: bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
            else: bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0004)
    ob = bm_object(f"CollarWing_{'L' if side > 0 else 'R'}", bm, SHIRT)
    subsurf(ob, 1)
    return ob
wings = [wing(1), wing(-1)]

# flag lapel pin on his left lapel (+X, viewer right)
pin_x = 0.093; pin_z = 1.492; pin_y = torso_front_y(pin_z, pin_x) - 0.016
def pin_quad(name, x0, x1, z0, z1, mat_=None):
    bm = bmesh.new(); vs = [bm.verts.new((x, pin_y - 0.001, z)) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
    bm.faces.new(vs); return bm_object(name, bm, mat_, False)
pin_objs = [pin_quad("pin_border", pin_x - 0.011, pin_x + 0.011, pin_z - 0.013, pin_z + 0.013, PIN_GOLD),
            pin_quad("pin_blue", pin_x - 0.0085, pin_x + 0.0005, pin_z - 0.0105, pin_z + 0.0105, PIN_BLUE),
            pin_quad("pin_red1", pin_x + 0.0012, pin_x + 0.0085, pin_z + 0.0025, pin_z + 0.0045, PIN_RED),
            pin_quad("pin_white1", pin_x + 0.0012, pin_x + 0.0085, pin_z + 0.0005, pin_z + 0.0025, PIN_WHITE),
            pin_quad("pin_red2", pin_x + 0.0012, pin_x + 0.0085, pin_z - 0.0025, pin_z + 0.0005, PIN_RED),
            pin_quad("pin_white2", pin_x + 0.0012, pin_x + 0.0085, pin_z - 0.0045, pin_z - 0.0025, PIN_WHITE),
            pin_quad("pin_red3", pin_x + 0.0012, pin_x + 0.0085, pin_z - 0.0085, pin_z - 0.0045, PIN_RED)]

# arms: ball-joint suit sleeves (shoulder ball + upper sleeve rigid to upper_arm, elbow ball + forearm sleeve rigid
# to forearm). Rigid overlapping pieces keep their volume through any IK pose -- a single skinned tube collapsed into
# a lumpy noodle at the shoulder/elbow once the arms raised for the salute/high gestures.
ARM_UP_PTS_L = [(0.245, 0.002, 1.500), (0.262, 0.000, 1.482), (0.278, -0.002, 1.456), (0.290, -0.004, 1.434),
                (0.300, -0.006, 1.410), (0.307, -0.009, 1.378), (0.313, -0.013, 1.345), (0.318, -0.016, 1.310),
                (0.323, -0.018, 1.292), (0.326, -0.018, 1.280)]
ARM_UP_RAD = [0.070, 0.071, 0.071, 0.0705, 0.070, 0.0685, 0.067, 0.0655, 0.064, 0.063]
ARM_FORE_PTS_L = [(0.328, -0.018, 1.275), (0.3245, -0.031, 1.245), (0.321, -0.038, 1.214), (0.3185, -0.047, 1.182),
                  (0.316, -0.056, 1.150), (0.3125, -0.066, 1.122), (0.309, -0.076, 1.094), (0.3065, -0.085, 1.070),
                  (0.305, -0.092, 1.052), (0.304, -0.098, 1.042), (0.303, -0.103, 1.034)]
ARM_FORE_RAD = [0.063, 0.0625, 0.062, 0.060, 0.058, 0.055, 0.052, 0.049, 0.047, 0.045, 0.043]
SHOULDER_BALL_C = (0.245, 0.0, 1.522); SHOULDER_BALL_R = 0.079
ELBOW_BALL_C = (0.328, -0.018, 1.275); ELBOW_BALL_R = 0.0675
def mirror_pts(pts): return [(-x, y, z) for x, y, z in pts]
def ball_mesh(name, c, r, seg=40, rings=20, mat_=SUIT):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    for v in bm.verts: v.co = v.co + Vector(c)
    return bm_object(name, bm, mat_)
def sleeve_set(side, sx):
    def mx(p): return (p[0] * sx, p[1], p[2])
    tag = "L" if sx > 0 else "R"
    sh = ball_mesh("ShBall_" + tag, mx(SHOULDER_BALL_C), SHOULDER_BALL_R)
    up = tube_loft("SleeveUp_" + tag, [mx(p) for p in ARM_UP_PTS_L], ARM_UP_RAD, seg=48, mat_=SUIT, subdiv=2)
    el = ball_mesh("ElBall_" + tag, mx(ELBOW_BALL_C), ELBOW_BALL_R)
    fo = tube_loft("SleeveFore_" + tag, [mx(p) for p in ARM_FORE_PTS_L], ARM_FORE_RAD, seg=48, mat_=SUIT, subdiv=2)
    return {"up": [sh, up, el], "fore": [fo]}
SLV_L = sleeve_set("L", 1); SLV_R = sleeve_set("R", -1)
# snug shirt cuffs at the wrists (centred on the hand's wrist cross-section)
CUFF_PTS_L = [(0.304, -0.087, 1.082), (0.305, -0.090, 1.054), (0.305, -0.092, 1.026)]
CUFF_RAD = [0.0064, 0.0076, 0.0090]
cuff_L = tube_loft("Cuff_L", CUFF_PTS_L, CUFF_RAD, seg=28, mat_=SHIRT, subdiv=1)
cuff_R = tube_loft("Cuff_R", mirror_pts(CUFF_PTS_L), CUFF_RAD, seg=28, mat_=SHIRT, subdiv=1)

# hands: CC0 open hand, separately rigged with 3 bones per digit (15 finger bones/hand) + nails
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
            par_ = f"hand.{s_}" if j_ == 0 else f"{digit_}.{j_:02d}.{s_}"
            FINGER_BONES[nm_] = (tuple(wp_[j_]), tuple(wp_[j_ + 1]), par_)

def hand_mesh(side):
    me = BASE["hand"].copy(); me.name = f"Hand_{'L' if side > 0 else 'R'}"
    vv = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", vv); vv = vv.reshape(-1, 3)
    world = _hw(_hq(vv), side)
    me.vertices.foreach_set("co", world.ravel()); me.update()
    for p_ in me.polygons: p_.use_smooth = True
    ob = link(bpy.data.objects.new(me.name, me)); me.materials.append(SKIN)
    subsurf(ob, 1)
    return ob
hand_L = hand_mesh(1); hand_R = hand_mesh(-1)

def _seg_dist(P_, a_, b_):
    ab = b_ - a_; t_ = np.clip(((P_ - a_) @ ab) / (ab @ ab + 1e-12), 0.0, 1.0)
    return np.linalg.norm(P_ - (a_ + ab[:, None].T * t_[:, None]), axis=1)

def _seg_dist2(p, a, b):
    ab = b - a; t = np.clip(np.dot(p - a, ab) / (np.dot(ab, ab) + 1e-12), 0.0, 1.0)
    return float(np.linalg.norm(p - (a + ab * t)))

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
    # quantise weights to 0.02 and add in batches per (bone, level)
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
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
        for v in bm.verts:
            loc = np.array([v.co.x * 0.0056, v.co.y * 0.0020, v.co.z * 0.0090]) + center
            w = _hw(_hq(loc), side)[0]; v.co = tuple(w)
        me = bpy.data.meshes.new(f"nail_{digit}_{s}"); bm.to_mesh(me); bm.free()
        for p_ in me.polygons: p_.use_smooth = True
        me.materials.append(NAIL); ob = link(bpy.data.objects.new(me.name, me)); out.append((ob, f"{digit}.03.{s}"))
    return out
nails = nail_objs(1) + nail_objs(-1)

deltoids = []

# legs (trousers) and shoes
LEG_PTS_L = [(0.108, 0.000, 0.970), (0.112, -0.002, 0.860), (0.116, -0.008, 0.720), (0.118, -0.012, 0.560),
             (0.120, -0.006, 0.520), (0.121, 0.000, 0.420), (0.121, -0.002, 0.280), (0.120, -0.004, 0.130), (0.119, -0.005, 0.070)]
LEG_RAD = [0.128, 0.132, 0.126, 0.110, 0.106, 0.101, 0.091, 0.082, 0.077]
leg_L = tube_loft("Trouser_L", LEG_PTS_L, LEG_RAD, seg=34, mat_=SUIT, subdiv=2)
leg_R = tube_loft("Trouser_R", mirror_pts(LEG_PTS_L), LEG_RAD, seg=34, mat_=SUIT, subdiv=2)

def shoe_mesh(side):
    ys = np.linspace(0.085, -0.235, 28)
    rows = []
    bm = bmesh.new(); seg = 26
    for i, y in enumerate(ys):
        t = i / (len(ys) - 1)
        w = 0.048 * (1 - 0.35 * sm((t - 0.55) / 0.45)) * (0.75 + 0.25 * sm(min(1.0, t / 0.12)))
        if t > 0.72: w *= math.sqrt(max(0.15, 1 - ((t - 0.72) / 0.30) ** 2))
        h = 0.075 * (1 - 0.55 * sm((t - 0.25) / 0.75))
        top = 0.085 - 0.040 * sm((t - 0.2) / 0.6)
        cx = side * 0.120
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            dx = math.cos(a) * w
            dz = math.sin(a) * h * (0.55 if math.sin(a) < 0 else 1.0)
            z = top * 0.62 + dz
            z = max(z, 0.012)
            ring.append(bm.verts.new((cx + dx, y, z)))
        rows.append(ring)
    for a, b in zip(rows, rows[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    bm.faces.new(list(reversed(rows[0]))); bm.faces.new(rows[-1])
    ob = bm_object(f"Shoe_{'L' if side > 0 else 'R'}", bm, SHOE); subsurf(ob, 1)
    return ob
shoe_L = shoe_mesh(1); shoe_R = shoe_mesh(-1)

log("parts faces: head", len(head.data.polygons), "hair", len(hair.data.polygons), "torso", len(torso.data.polygons),
    "hands", len(hand_L.data.polygons) + len(hand_R.data.polygons),
    "arms", sum(len(o.data.polygons) for o in SLV_L["up"] + SLV_L["fore"] + SLV_R["up"] + SLV_R["fore"]),
    "legs", len(leg_L.data.polygons) + len(leg_R.data.polygons), "shoes", len(shoe_L.data.polygons) + len(shoe_R.data.polygons))

# ------------------------------------------------------------------ assemble body, eyes, teeth into skinned objects
def set_group(ob, name, weight=1.0):
    vg = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
    vg.add(list(range(len(ob.data.vertices))), weight, "REPLACE")

def assign_arm_weights(ob, side, cuff=False):
    sh, ua, fa = f"shoulder.{side}", f"upper_arm.{side}", f"forearm.{side}"
    gs = ob.vertex_groups.new(name=sh); gu = ob.vertex_groups.new(name=ua); gf = ob.vertex_groups.new(name=fa)
    for v in ob.data.vertices:
        z = v.co.z
        if cuff:
            gf.add([v.index], 1.0, "REPLACE"); continue
        wu = float(sm((1.480 - z) / 0.085))        # shoulder anchor -> upper arm across the armhole
        wf = float(sm((1.345 - z) / 0.140))        # upper arm -> forearm centered on the elbow (z 1.275)
        w_sh = 1.0 - wu; w_up = wu * (1.0 - wf); w_fore = wu * wf
        if w_sh > 0.001: gs.add([v.index], w_sh, "REPLACE")
        if w_up > 0.001: gu.add([v.index], w_up, "REPLACE")
        if w_fore > 0.001: gf.add([v.index], w_fore, "REPLACE")

def assign_torso_weights(ob):
    """chest base, with the outer shoulder caps following the shoulder bones so raised arms carry the jacket."""
    gc = ob.vertex_groups.new(name="chest")
    gc.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    gl = ob.vertex_groups.new(name="shoulder.L"); gr = ob.vertex_groups.new(name="shoulder.R")
    for v in ob.data.vertices:
        x, z = v.co.x, v.co.z
        w = 0.72 * float(sm((abs(x) - 0.085) / 0.13)) * float(sm((z - 1.32) / 0.15))
        if w > 0.001:
            (gl if x > 0 else gr).add([v.index], w, "REPLACE")
            gc.add([v.index], 1.0 - w, "REPLACE")
def assign_leg_weights(ob, side):
    th, sh = f"thigh.{side}", f"shin.{side}"
    g1 = ob.vertex_groups.new(name=th); g2 = ob.vertex_groups.new(name=sh)
    for v in ob.data.vertices:
        w = float(sm((0.57 - v.co.z) / 0.09))
        if w < 0.999: g1.add([v.index], 1 - w, "REPLACE")
        if w > 0.001: g2.add([v.index], w, "REPLACE")

for o in SLV_L["up"]: set_group(o, "upper_arm.L")
for o in SLV_L["fore"]: set_group(o, "forearm.L")
for o in SLV_R["up"]: set_group(o, "upper_arm.R")
for o in SLV_R["fore"]: set_group(o, "forearm.R")
assign_arm_weights(cuff_L, "L", True); assign_arm_weights(cuff_R, "R", True)
assign_torso_weights(torso)
assign_leg_weights(leg_L, "L"); assign_leg_weights(leg_R, "R")
for ob, g in nails: set_group(ob, g)
set_group(shoe_L, "foot.L"); set_group(shoe_R, "foot.R")
set_group(shirt, "chest"); set_group(tie, "spine"); set_group(knot, "chest")
for o in lapels + [collar] + wings + pin_objs: set_group(o, "chest")
set_group(head, "head")
set_group(hair, "head")
for o in brows: set_group(o, "brow." + ("L" if o.name.endswith("L") else "R"))
for o in lashes: set_group(o, "head")
for o in eyes: set_group(o, "eye." + ("L" if o.name.endswith("L") else "R"))
set_group(up_teeth, "head"); set_group(tongue, "head"); set_group(lo_teeth, "jaw"); set_group(bag, "head")

body_parts = [torso, shirt, tie, knot] + lapels + [collar] + wings + pin_objs + SLV_L["up"] + SLV_L["fore"] + SLV_R["up"] + SLV_R["fore"] + [cuff_L, cuff_R, leg_L, leg_R, shoe_L, shoe_R]
body = join_objects(body_parts, "TrumpBody")
log("body faces", len(body.data.polygons), "materials", len(body.data.materials))

# ------------------------------------------------------------------ armature
BONES = {
    "root": ((0, 0, 0.0), (0, 0, 0.12), None),
    "hips": ((0, 0, 0.93), (0, 0, 1.03), "root"),
    "spine": ((0, 0, 1.03), (0, 0, 1.28), "hips"),
    "chest": ((0, 0, 1.28), (0, 0, 1.56), "spine"),
    "neck": ((0, 0, 1.56), (0, 0.005, 1.67), "chest"),
    "head": ((0, 0.005, 1.67), (0, 0.005, 1.93), "neck"),
    "jaw": ((0, 0.015, 1.742), (0, -0.085, 1.655), "head"),
    "brow.L": ((0.038, -0.128, 1.802), (0.038, -0.150, 1.804), "head"),
    "brow.R": ((-0.038, -0.128, 1.802), (-0.038, -0.150, 1.804), "head"),
    "eye.L": ((0.036, -0.097, 1.785), (0.036, -0.120, 1.785), "head"),
    "eye.R": ((-0.036, -0.097, 1.785), (-0.036, -0.120, 1.785), "head"),
}
for side, sx in (("L", 1), ("R", -1)):
    BONES[f"shoulder.{side}"] = ((0.04 * sx, 0, 1.53), (0.225 * sx, 0, 1.535), "chest")
    BONES[f"upper_arm.{side}"] = ((0.245 * sx, 0, 1.535), (0.328 * sx, -0.018, 1.275), f"shoulder.{side}")
    BONES[f"forearm.{side}"] = ((0.328 * sx, -0.018, 1.275), (0.303 * sx, -0.103, 1.034), f"upper_arm.{side}")
    BONES[f"hand.{side}"] = ((0.303 * sx, -0.103, 1.034), (0.303 * sx, -0.103, 0.86), f"forearm.{side}")
    BONES[f"thigh.{side}"] = ((0.105 * sx, 0, 0.96), (0.116 * sx, -0.010, 0.54), "hips")
    BONES[f"shin.{side}"] = ((0.116 * sx, -0.010, 0.54), (0.119 * sx, -0.004, 0.09), f"thigh.{side}")
    BONES[f"foot.{side}"] = ((0.119 * sx, -0.004, 0.09), (0.119 * sx, -0.21, 0.03), f"shin.{side}")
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

SKINNED = [head, hair, body, up_teeth, lo_teeth, tongue, bag, hand_L, hand_R] + eyes + brows + lashes + [o for o, _ in nails]
for ob in SKINNED:
    ob.parent = rig
    m = ob.modifiers.new("Armature", "ARMATURE"); m.object = rig
# body is one mesh: fine. ensure each vertex has weights; joined groups retained.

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


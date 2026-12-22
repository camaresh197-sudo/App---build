"""Stage 1 - geometry, weights, rig, face shapes for Mama's 1-Year-Old Breakdance Prodigy.
Usage: python3 geo.py OUT.blend
Authentic ~0.95m 1yo toddler proportions on MakeHuman HM08 baby morphs, with surface-cut
cropped white baby tee, puffy white diaper waistband, sagging hot-pink velour b-boy shorts,
fingerless grip gloves, backwards lime/pink snapback, open cropped zip track jacket, clipped pink
pacifier, gold Cuban link crown chain, padded lime/black knee pads, and oversized high-top sneakers."""
import os
import sys
import math
import json
import bpy
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh
import shape
import face

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
OUT = argv[0]
SOLE = 0.032
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))

# ------------------------------------------------------------------ base + 1yo toddler proportions
V, VT, F, FT, G = mh.load_base()
S0 = shape.shaped(V)
body_ids = np.unique(F[G == "body"])
bmin_z = float(S0[body_ids, 2].min())
bmax_z = float(S0[body_ids, 2].max())
# Cute 1-year-old toddler height (~0.92 m barefoot + 0.032 m chunky sneakers = ~0.95 m!)
SCALE = 0.92 / max(bmax_z - bmin_z, 1e-4)
S0 = S0 * SCALE
S0[:, 2] -= float(S0[body_ids, 2].min())


def gmean(name):
    return S0[np.unique(F[G == name])].mean(0)


bones_raw, W = mh.rig("game_engine")


def j0(name):
    d = bones_raw[name]["head"]
    if d.get("cube_name"):
        return S0[np.unique(F[G == d["cube_name"]])].mean(0)
    if d.get("vertex_index") is not None:
        return S0[d["vertex_index"]]
    return S0[d["vertex_indices"]].mean(0)


EYE_L = gmean("helper-l-eye")
EYE_R = gmean("helper-r-eye")
EYE_Z = float(0.5 * (EYE_L[2] + EYE_R[2]))
EYE_Y = float(0.5 * (EYE_L[1] + EYE_R[1]))
HEAD_TOP = float(S0[body_ids, 2].max())
NECK_Z = float(j0("neck_01")[2])
MOUTH_Z = float(0.5 * (gmean("helper-upper-teeth")[2] + gmean("helper-lower-teeth")[2]))
CHIN_Z = float(MOUTH_Z - 0.42 * (EYE_Z - MOUTH_Z))
HEAD_CY0 = float(j0("head")[1])
HEAD_R = float(max(HEAD_TOP - EYE_Z, 0.06))

# Big sparkling expressive Pixar baby eyeballs (slightly enlarged so they shine!)
for g_eye in ("helper-l-eye", "helper-r-eye"):
    eids = np.unique(F[G == g_eye])
    ec = S0[eids].mean(0)
    S0[eids] = ec + (S0[eids] - ec) * 1.18 + np.array([0.0, -0.0018, 0.0])

NECK_PT = np.array([0.0, HEAD_CY0, NECK_Z])
PELV_0 = j0("pelvis")
SH_L_0 = j0("upperarm_l")


def carica(P):
    P = P.copy()
    # 1. Cute chubby round toddler head (+16% Pixar stylization around neck pivot!)
    hw = ss(NECK_Z - 0.020, NECK_Z + 0.025, P[:, 2])[:, None]
    P = P + hw * (P - NECK_PT) * 0.16
    # 2. Cute gentle chubby toddler tummy bump (between pelvis and chest!)
    t_z = float(0.62 * PELV_0[2] + 0.38 * SH_L_0[2])
    belly_w = np.exp(-((P[:, 2] - t_z) / 0.055) ** 2 - (P[:, 0] / 0.080) ** 2) * ss(0.01, -0.04, P[:, 1])
    P[:, 1] -= 0.009 * belly_w
    P[:, 2] += SOLE
    return P


S = carica(S0)
bones, W = mh.rig("game_engine")
units = face.shapes(len(V))
face_d = {k: carica(S0 + d * SCALE) - S for k, d in units.items()}

bpy.ops.wm.read_factory_settings(use_empty=True)
col = bpy.context.scene.collection

# ------------------------------------------------------------------ armature
arm = bpy.data.armatures.new("BabyRig")
ao = bpy.data.objects.new("BabyRig", arm)
col.objects.link(ao)
bpy.context.view_layer.objects.active = ao
bpy.ops.object.mode_set(mode="EDIT")


def jpt(d):
    if d.get("cube_name"):
        return Vector(S[np.unique(F[G == d["cube_name"]])].mean(0))
    if d.get("vertex_index") is not None:
        return Vector(S[d["vertex_index"]])
    if d.get("vertex_indices"):
        return Vector(S[d["vertex_indices"]].mean(0))
    raise KeyError(d)


order = []


def addb(n):
    if n in order:
        return
    p = bones[n]["parent"]
    if p:
        addb(p)
    order.append(n)


for n in bones:
    addb(n)

for n in order:
    if n.startswith("ball"):
        continue
    b = arm.edit_bones.new(n)
    d = bones[n]
    if n == "Root":
        b.head, b.tail = (0, 0, 0), (0, 0.15, 0)
    else:
        b.head, b.tail = jpt(d["head"]), jpt(d["tail"])
        if (b.tail - b.head).length < 0.008:
            b.tail = b.head + Vector((0, -0.035, 0))
        b.roll = d.get("roll", 0)
    if d["parent"]:
        b.parent = arm.edit_bones[d["parent"]]


def xb(n, h, t, p):
    b = arm.edit_bones.new(n)
    b.head, b.tail = Vector(h), Vector(t)
    b.parent = arm.edit_bones[p]
    return b


def cz(p):
    return carica(np.array([p], float))[0]


for s in ("l", "r"):
    e = S[np.unique(F[G == "helper-%s-eye" % s])].mean(0)
    xb("eye_" + s, e, e + [0, -0.03, 0], "head")

# Dynamic bounce bones for chunky gold crown pendant & clipped pink pacifier!
SP3 = np.array(arm.edit_bones["spine_03"].head)
SH_L_S = np.array(arm.edit_bones["upperarm_l"].head)
CHAIN_PT = np.array([0.0, float(SH_L_S[1]) - 0.095, float(SH_L_S[2]) - 0.025])
PACI_PT = np.array([-0.055, float(SH_L_S[1]) - 0.088, float(SH_L_S[2]) + 0.005])
xb("chain_pendant", CHAIN_PT, CHAIN_PT + [0.0, -0.005, -0.055], "spine_03")
xb("paci_swing", PACI_PT, PACI_PT + [0.0, -0.005, -0.045], "spine_03")

bpy.ops.object.mode_set(mode="OBJECT")
HEAD = {b.name: np.array(b.head_local) for b in arm.bones}

# ------------------------------------------------------------------ weights
BN = [b.name for b in arm.bones]
BI = {n: i for i, n in enumerate(BN)}
WM = np.zeros((len(V), len(BN)))
for n, l in W.items():
    t = BI["foot_" + n[-1]] if n.startswith("ball") else BI[n]
    for i, w in l:
        WM[int(i), t] += w

hm = np.isin(
    np.arange(len(V)),
    np.unique(F[np.isin(G, ["helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue"])]),
)
WM[hm] = 0
WM[hm, BI["head"]] = 1
for s in "lr":
    i = np.unique(F[G == "helper-%s-eye" % s])
    WM[i] = 0
    WM[i, BI["eye_" + s]] = 1
WM /= np.maximum(WM.sum(1, keepdims=True), 1e-9)


def make(name, verts, faces, uvs, tags, orig, wts, shapes=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [list(map(int, f)) for f in faces])
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    u = me.uv_layers.new(name="UVMap")
    u.data.foreach_set("uv", np.concatenate([np.asarray(x, float).reshape(-1, 2) for x in uvs]).ravel())
    a = me.attributes.new("tag", "INT", "FACE")
    a.data.foreach_set("value", np.asarray(tags, int))
    a = me.attributes.new("orig", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", np.asarray(orig, float).ravel())
    g = [o.vertex_groups.new(name=n) for n in BN]
    for i in range(len(verts)):
        for j in np.nonzero(wts[i] > 1e-3)[0]:
            g[j].add([i], float(wts[i, j]), "REPLACE")
    if shapes:
        o.shape_key_add(name="Basis")
        for k, d in shapes.items():
            kb = o.shape_key_add(name=k)
            kb.value = 0.0
            kb.data.foreach_set("co", (np.asarray(verts) + d).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    return o


TAGS = [
    "skin", "shorts", "diaper", "tee", "glove", "scalp", "mouth", "socket", "eye", "teeth", "tongue", "lash",
    "hair", "cap_green", "cap_pink", "jacket_green", "jacket_pink", "jacket_sleeve", "rib_pink",
    "gold", "silver", "paci_pink", "paci_nip", "diaper_tab", "white_trim",
    "knee_black", "knee_green", "wrist_pink", "shoe_pink", "shoe_white", "shoe_sole", "lace",
]
T = {n: i for i, n in enumerate(TAGS)}

# ------------------------------------------------------------------ skin (HM08 body + head split)
grp = np.isin(G, ["body", "helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue"])
fi = np.nonzero(grp)[0]
c0 = S0[F[fi]].mean(1)
uvc = VT[FT[fi]].mean(1)

ANKLE_Z0 = float(HEAD["foot_l"][2] - SOLE)
# Drop feet hidden inside chunky high-top sneakers & back of eye sockets
drop = (G[fi] == "body") & (c0[:, 2] < ANKLE_Z0 + 0.018) & (np.abs(c0[:, 0]) < 0.20)
drop |= (G[fi] == "body") & (uvc[:, 0] < 0.16) & (uvc[:, 1] > 0.54) & (uvc[:, 1] < 0.64) & (c0[:, 2] > NECK_Z) & (c0[:, 1] > EYE_Y + 0.006)
fi, c0, uvc = fi[~drop], c0[~drop], uvc[~drop]

tag = np.zeros(len(fi), int)
mat = np.zeros(len(fi), int)
body = G[fi] == "body"


def inr(x0, x1, y0, y1):
    return body & (uvc[:, 0] > x0) & (uvc[:, 0] < x1) & (uvc[:, 1] > y0) & (uvc[:, 1] < y1)


isl_head = inr(0.63, 1.0, 0.147, 0.83) & (c0[:, 2] > NECK_Z - 0.018)
isl_mouth = inr(0.755, 0.925, 0.0, 0.146) & (c0[:, 2] > NECK_Z - 0.018)
isl_sr = inr(0.0, 0.085, 0.54, 0.64) & (c0[:, 2] > NECK_Z)
isl_sl = inr(0.085, 0.16, 0.54, 0.64) & (c0[:, 2] > NECK_Z)
tag[isl_mouth] = T["mouth"]
tag[isl_sr | isl_sl] = T["socket"]
for g, t in (
    ("helper-l-eye", "eye"),
    ("helper-r-eye", "eye"),
    ("helper-upper-teeth", "teeth"),
    ("helper-lower-teeth", "teeth"),
    ("helper-tongue", "tongue"),
):
    tag[G[fi] == g] = T[t]
mat[isl_head | isl_mouth | isl_sr | isl_sl | ~body] = 1

uv = VT[FT[fi]].copy()


def remap(m, src, dst):
    a = uv[m]
    a[..., 0] = dst[0] + (a[..., 0] - src[0]) / max(src[1] - src[0], 1e-6) * (dst[1] - dst[0])
    a[..., 1] = dst[2] + (a[..., 1] - src[2]) / max(src[3] - src[2], 1e-6) * (dst[3] - dst[2])
    uv[m] = a


bb = lambda m: (uv[m][..., 0].min(), uv[m][..., 0].max(), uv[m][..., 1].min(), uv[m][..., 1].max())
remap(isl_head, bb(isl_head), (0.005, 0.525, 0.005, 0.995))
remap(isl_mouth, bb(isl_mouth), (0.54, 0.70, 0.86, 0.99))
remap(isl_sr, bb(isl_sr), (0.71, 0.77, 0.92, 0.99))
remap(isl_sl, bb(isl_sl), (0.78, 0.84, 0.92, 0.99))
for g, x in (("helper-r-eye", 0.54), ("helper-l-eye", 0.67)):
    m = G[fi] == g
    p = S0[F[fi[m]]]
    c = S0[np.unique(F[G == g])].mean(0)
    r = float(np.linalg.norm(p.reshape(-1, 3) - c, axis=1).max()) * 1.05
    uv[m] = np.stack([x + 0.06 + (p[..., 0] - c[0]) / r * 0.055, 0.79 + (p[..., 2] - c[2]) / r * 0.055], -1)
for g, r in (
    ("helper-upper-teeth", (0.71, 0.77, 0.85, 0.875)),
    ("helper-lower-teeth", (0.71, 0.77, 0.88, 0.91)),
    ("helper-tongue", (0.78, 0.84, 0.85, 0.91)),
):
    m = G[fi] == g
    remap(m, bb(m), r)

used = np.unique(F[fi])
inv = -np.ones(len(V), int)
inv[used] = np.arange(len(used))
sk = make("Skin", S[used], inv[F[fi]], uv, tag, S0[used], WM[used], {k: d[used] for k, d in face_d.items()})
a = sk.data.attributes.new("mat", "INT", "FACE")
a.data.foreach_set("value", mat)


def mag(n):
    return np.linalg.norm(mh.target(n), axis=1)


lip = np.maximum(mag("mouth/mouth-upperlip-volume-incr"), mag("mouth/mouth-lowerlip-volume-incr"))
blk = mh.target(face.U + "eye-left-closure") + mh.target(face.U + "eye-right-closure")
for n, x in (("m_lip", lip), ("m_lid", np.maximum(0, -blk[:, 2]))):
    a = sk.data.attributes.new(n, "FLOAT", "POINT")
    a.data.foreach_set("value", x[used])

bm = bmesh.new()
bm.from_mesh(sk.data)
L_tag = bm.faces.layers.int["tag"]
L_mat = bm.faces.layers.int["mat"]
L_o = bm.verts.layers.float_vector["orig"]
SHL = list(bm.verts.layers.shape.values())
DL = bm.verts.layers.deform.verify()
VGI = {g.name: g.index for g in sk.vertex_groups}
ARMV = [VGI[n + "_" + s] for n in ("upperarm", "lowerarm", "hand") for s in "lr"]


def move(v, d):
    v.co += d
    for l in SHL:
        v[l] = v[l] + d


def cut(field, faces_ok):
    fs = {f for f in bm.faces if faces_ok(f)}
    val = {v: field(v[L_o]) for f in fs for v in f.verts}
    for v in val:
        if abs(val[v]) < 1e-5:
            val[v] = 0.0
    es = {e for f in fs for e in f.edges}
    for e in list(es):
        a, b = e.verts
        if val[a] * val[b] < 0:
            t = val[a] / (val[a] - val[b])
            if t < 0.12:
                val[a] = 0.0
            elif t > 0.88:
                val[b] = 0.0
    for e in list(es):
        a, b = e.verts
        if val[a] * val[b] < 0:
            t = val[a] / (val[a] - val[b])
            _, n = bmesh.utils.edge_split(e, a, t)
            val[n] = 0.0
    for f in list({f for v in val for f in v.link_faces}):
        z = [v for v in f.verts if val.get(v, 1) == 0.0]
        if len(z) == 2 and not any(set(e.verts) == set(z) for e in f.edges):
            bmesh.utils.face_split(f, z[0], z[1])
    return val


def torso(f):
    return (
        f[L_mat] == 0
        and all(sum(v[DL].get(i, 0) for i in ARMV) < 0.55 for v in f.verts)
        and all(abs(v[L_o].x) < 0.22 for v in f.verts)
    )


def ctr(f):
    s = Vector((0, 0, 0))
    for v in f.verts:
        s += v[L_o]
    return s / len(f.verts)


# --- Dynamic garment vertical landmarks in S0 space!
PELV_Z0 = float(HEAD["pelvis"][2] - SOLE)
THIGH_Z0 = float(HEAD["thigh_l"][2] - SOLE)
KNEE_Z0 = float(HEAD["calf_l"][2] - SOLE)
SH_Z0 = float(HEAD["upperarm_l"][2] - SOLE)

# Low-slung hot-pink velour b-boy shorts + puffy white diaper waistband above them + cropped white baby tee above belly!
DIAPER_TOP_Z0 = PELV_Z0 + 0.042
WAIST_Z0 = PELV_Z0 + 0.008       # shorts waistband sits cleanly below puffy diaper top!
HEM_Z0 = 0.45 * THIGH_Z0 + 0.55 * KNEE_Z0 + 0.015  # mid-thigh rounded dolphin-hem b-boy shorts!
TEE_HEM_Z0 = DIAPER_TOP_Z0 + 0.056  # leaves cute chubby toddler belly & navel visible!
TEE_TOP_Z0 = NECK_Z - 0.008


def lift_region(faces_list, tag_id, off_fn, rim=0.007):
    for f in faces_list:
        f[L_tag] = tag_id
    r = bmesh.ops.split(bm, geom=list(faces_list))
    reg = [g for g in r["geom"] if isinstance(g, bmesh.types.BMFace)]
    bm.normal_update()
    vs = {v for f in reg for v in f.verts}
    be = list({e for f in reg for e in f.edges if len(e.link_faces) == 1})
    nn = {v: v.normal.copy() for v in vs}
    for v in vs:
        move(v, nn[v] * off_fn(v[L_o]))
    ex = bmesh.ops.extrude_edge_only(bm, edges=be)
    for g in ex["geom"]:
        if isinstance(g, bmesh.types.BMVert):
            src = min((e.other_vert(g) for e in g.link_edges), key=lambda q: (q.co - g.co).length)
            move(g, -nn.get(src, Vector((0, 0, 0))) * rim)
    for g in ex["geom"]:
        if isinstance(g, bmesh.types.BMFace):
            g[L_tag] = tag_id
            g[L_mat] = 0


# 1. Surface-cut SAGGING HOT-PINK VELOUR B-BOY SHORTS (with curved dolphin-hem notches on outer thighs!)
def shorts_hem(p):
    # Subtle upward curved athletic dolphin-hem notch on outer sides!
    outer = float(ss(0.055, 0.11, abs(p.x)))
    return HEM_Z0 + 0.014 * outer


f_sh = lambda p: min(WAIST_Z0 - p.z, p.z - shorts_hem(p))
cut(f_sh, torso)
reg_sh = [f for f in bm.faces if torso(f) and f_sh(ctr(f)) > 0]
lift_region(reg_sh, T["shorts"], lambda p: 0.014 + 0.009 * float(ss(WAIST_Z0, HEM_Z0, p.z)), rim=0.011)

# 2. Surface-cut PUFFY WHITE TODDLER DIAPER WAISTBAND peeking above the pink shorts!
f_dp = lambda p: min(DIAPER_TOP_Z0 - p.z, p.z - (WAIST_Z0 - 0.006))
cut(f_dp, lambda f: torso(f) and f[L_tag] == 0)
reg_dp = [f for f in bm.faces if torso(f) and f[L_tag] == 0 and f_dp(ctr(f)) > 0]
lift_region(reg_dp, T["diaper"], lambda p: 0.011 + 0.004 * math.sin(float(p.x) * 80.0) * 0.15, rim=0.008)

# 3. Surface-cut CRISP WHITE CROPPED BABY TEE on chest (shows cute baby tummy underneath!)
f_tee = lambda p: min(TEE_TOP_Z0 - p.z, p.z - TEE_HEM_Z0)
cut(f_tee, lambda f: torso(f) and f[L_tag] == 0)
reg_tee = [f for f in bm.faces if torso(f) and f[L_tag] == 0 and f_tee(ctr(f)) > 0]
lift_region(reg_tee, T["tee"], lambda p: 0.0065, rim=0.005)

# 4. Surface-cut FINGERLESS BREAKDANCE GRIP GLOVES on both hands (palm + knuckles ONLY, chubby fingers stay bare!)
WR_L = HEAD["hand_l"] - np.array([0, 0, SOLE])
MF_L = HEAD["middle_01_l"] - np.array([0, 0, SOLE])
HAND_X0 = abs(float(WR_L[0]))
KNUCKLE_X0 = abs(float(MF_L[0])) + 0.008
for f in bm.faces:
    if f[L_mat] == 0 and f[L_tag] == 0:
        p = ctr(f)
        if abs(p.x) > HAND_X0 - 0.010 and abs(p.x) < KNUCKLE_X0 and p.z > WAIST_Z0:
            f[L_tag] = T["glove"]
# Slightly puff glove faces so they read as real padded leather/neoprene grip gloves!
bm.normal_update()
gl_vs = {v for f in bm.faces if f[L_tag] == T["glove"] for v in f.verts}
for v in gl_vs:
    move(v, v.normal * 0.0028)

# --- Full toddler scalp hair base (under backwards snapback cap + around ears/nape!)
EAR = lambda p: abs(p.x) > 0.055 and (EYE_Y + 0.010) < p.y < (EYE_Y + 0.095) and (EYE_Z - 0.035) < p.z < (EYE_Z + 0.025)


def baby_scalp(p):
    x, y, z = p
    a = abs(math.degrees(math.atan2(x, -(y - HEAD_CY0))))
    z_lim = EYE_Z + 0.026 - 0.052 * float(ss(45.0, 145.0, a))
    return z > z_lim and not EAR(p)


for f in bm.faces:
    if f[L_mat] == 1 and f[L_tag] == 0 and baby_scalp(ctr(f)):
        f[L_tag] = T["scalp"]

bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bm.to_mesh(sk.data)
bm.free()

# ------------------------------------------------------------------ build 3D parts
import parts

ctx = dict(
    make=make, T=T, BI=BI, BN=BN, S=S, S0=S0, F=F, G=G, HEAD=HEAD,
    cz=cz, carica=carica, WM=WM, face_d=face_d, ss=ss, sk=sk, SOLE=SOLE,
    EYE_L=EYE_L, EYE_R=EYE_R, EYE_Z=EYE_Z, EYE_Y=EYE_Y, HEAD_TOP=HEAD_TOP, HEAD_R=HEAD_R,
    NECK_Z=NECK_Z, CHIN_Z=CHIN_Z, MOUTH_Z=MOUTH_Z, WAIST_Z0=WAIST_Z0, HEM_Z0=HEM_Z0,
    DIAPER_TOP_Z0=DIAPER_TOP_Z0, TEE_HEM_Z0=TEE_HEM_Z0, ANKLE_Z0=ANKLE_Z0, HEAD_CY0=HEAD_CY0,
    CHAIN_PT=CHAIN_PT, PACI_PT=PACI_PT,
)
objs = [sk] + parts.build(ctx)

tot = 0
for o in objs:
    m = o.modifiers.new("Armature", "ARMATURE")
    m.object = ao
    o.parent = ao
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    tot += n
    print("PART", o.name, "tris", n, "polys", len(o.data.polygons))
print("TOTAL TRIS", tot, "bones", len(BN))

# ------------------------------------------------------------------ bake paint data + vertex AO
from mathutils.bvhtree import BVHTree

bpy.context.view_layer.update()
vv, ff = [], []
for o in objs:
    if o.name == "Lashes":
        continue
    n = len(vv)
    vv += [v.co[:] for v in o.data.vertices]
    ff += [[n + i for i in p.vertices] for p in o.data.polygons]

bv = BVHTree.FromPolygons(vv, ff)
rng = np.random.default_rng(19)
dirs = rng.normal(size=(36, 3))
dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)

dump = {}
for o in objs:
    me = o.data
    me.calc_loop_triangles()
    nv = len(me.vertices)
    no = np.array([v.normal[:] for v in me.vertices])
    co = np.array([v.co[:] for v in me.vertices])
    aoo = np.ones(nv)
    if o.name != "Lashes":
        for i in range(nv):
            d = dirs * np.sign(dirs @ no[i])[:, None]
            w = np.maximum(d @ no[i], 0) * (0.75 + 0.25 * d[:, 2])
            p = Vector(co[i] + no[i] * 0.002)
            a_ = 0.0
            for q, ww in zip(d, w):
                h = bv.ray_cast(p, Vector(q), 0.16)
                if h[0] is None:
                    a_ += ww
                else:
                    a_ += ww * min(1.0, h[3] / 0.16) ** 0.7
            aoo[i] = a_ / max(w.sum(), 1e-6)
    lt = me.loop_triangles
    L = np.array([t.loops[:] for t in lt])
    VI = np.array([t.vertices[:] for t in lt])
    PI = np.array([t.polygon_index for t in lt])
    uvv = np.zeros(len(me.loops) * 2)
    me.uv_layers["UVMap"].data.foreach_get("uv", uvv)
    uvv = uvv.reshape(-1, 2)

    def pa(n, k, w=1):
        x = np.zeros(k * w)
        me.attributes[n].data.foreach_get("vector" if w == 3 else "value", x)
        return x.reshape(-1, w) if w > 1 else x

    k = o.name + "_"
    og = pa("orig", nv, 3)
    dump.update({
        k + "uv": uvv[L],
        k + "o": og[VI],
        k + "p": co[VI],
        k + "n": no[VI],
        k + "ao": aoo[VI],
        k + "tag": pa("tag", len(me.polygons))[PI],
    })
    if o.name == "Skin":
        dump.update({
            "Skin_mat": pa("mat", len(me.polygons))[PI],
            "Skin_lip": pa("m_lip", nv)[VI],
            "Skin_lid": pa("m_lid", nv)[VI],
        })

dump["eye"] = np.array([EYE_L, EYE_R])
dump["arm"] = np.array([
    [HEAD[f"upperarm_{s}"] - [0, 0, SOLE], HEAD[f"lowerarm_{s}"] - [0, 0, SOLE], HEAD[f"hand_{s}"] - [0, 0, SOLE]]
    for s in "lr"
])
dump["leg"] = np.array([
    [HEAD[f"thigh_{s}"] - [0, 0, SOLE], HEAD[f"calf_{s}"] - [0, 0, SOLE], HEAD[f"foot_{s}"] - [0, 0, SOLE]]
    for s in "lr"
])
dump["landmarks"] = np.array([
    HEAD_TOP, EYE_Z, EYE_Y, NECK_Z, CHIN_Z, MOUTH_Z, WAIST_Z0, HEM_Z0, HEAD_CY0, ANKLE_Z0, DIAPER_TOP_Z0, TEE_HEM_Z0,
])
dump["navel"] = np.array(
    S0[body_ids][np.argmin(np.linalg.norm(S0[body_ids] - [0.0, -0.14, 0.5 * (DIAPER_TOP_Z0 + TEE_HEM_Z0)], axis=1))]
)

os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
np.savez(OUT.replace(".blend", ".npz"), TAGS=np.array(TAGS), **dump)
bpy.context.scene["TAGS"] = json.dumps(TAGS)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT)

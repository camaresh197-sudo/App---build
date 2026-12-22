"""Stage 1 - geometry, weights, rig, face shapes for Jeff x Living Patrick Hybrid.
Usage: python3 geo.py OUT.blend
One continuous skin on MakeHuman HM08 quad topology, surface-cut metallic booty shorts with circular
back tail cutout, pointed finned ears, plus Hair, Acc, Sheer (bolero), and Lashes."""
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
SOLE = 0.088
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))

# ------------------------------------------------------------------ base + slim twink proportions
V, VT, F, FT, G = mh.load_base()
S0 = shape.shaped(V)
body_ids = np.unique(F[G == "body"])
bmin_z = float(S0[body_ids, 2].min())
bmax_z = float(S0[body_ids, 2].max())
SCALE = 1.70 / max(bmax_z - bmin_z, 1e-4)
S0 = S0 * SCALE
S0[:, 2] -= float(S0[body_ids, 2].min())  # barefoot soles at z = 0.0 in ORIG frame

# Dynamic landmarks in ORIG frame
def gmean(name):
    return S0[np.unique(F[G == name])].mean(0)

EYE_L = gmean("helper-l-eye")
EYE_R = gmean("helper-r-eye")
EYE_Z = float(0.5 * (EYE_L[2] + EYE_R[2]))
EYE_Y = float(0.5 * (EYE_L[1] + EYE_R[1]))
EYE_X = float(0.5 * (abs(EYE_L[0]) + abs(EYE_R[0])))
HEAD_TOP = float(S0[body_ids, 2].max())
NECK_Z = EYE_Z - 0.125
CHIN_Z = EYE_Z - 0.100
MOUTH_Z = EYE_Z - 0.058

# Slightly advance upper front teeth for a playful living-Patrick buck-tooth hint in the smirk
ut_ids = np.unique(F[G == "helper-upper-teeth"])
lt_ids = np.unique(F[G == "helper-lower-teeth"])
tg_ids = np.unique(F[G == "helper-tongue"])
S0[ut_ids] += [0.0, -0.0045, -0.0025]
# Subtly lengthen the two center upper incisors
ut_pts = S0[ut_ids]
buck_w = np.exp(-((ut_pts[:, 0]) / 0.0085) ** 2) * ss(float(ut_pts[:, 1].mean()) + 0.002, float(ut_pts[:, 1].min()), ut_pts[:, 1])
S0[ut_ids, 2] -= 0.0022 * buck_w
S0[ut_ids, 1] -= 0.0018 * buck_w
S0[lt_ids] += [0.0, 0.0015, 0.0005]
S0[tg_ids] += [0.0, -0.0025, 0.0]

NECK_PT = np.array([0.0, EYE_Y + 0.075, NECK_Z])

# Compute ear center for stylized sea-creature fin flare
ear_mask = (np.abs(S0[:, 0]) > 0.068) & (S0[:, 2] > EYE_Z - 0.048) & (S0[:, 2] < EYE_Z + 0.028) & (S0[:, 1] > EYE_Y + 0.025) & (S0[:, 1] < EYE_Y + 0.115)
EAR_X_MAX = float(np.abs(S0[ear_mask, 0]).max()) if ear_mask.any() else 0.088


def carica(P):
    P = P.copy()
    # Sculpt pointed flared starfish-fin tips on the outer upper ears (matching v5 silhouette)
    ax = np.abs(P[:, 0])
    sx = np.sign(P[:, 0])
    ew = ss(0.068, 0.085, ax) * ss(EYE_Z - 0.045, EYE_Z - 0.015, P[:, 2]) * ss(EYE_Z + 0.032, EYE_Z + 0.008, P[:, 2]) * ss(EYE_Y + 0.025, EYE_Y + 0.055, P[:, 1]) * ss(EYE_Y + 0.125, EYE_Y + 0.090, P[:, 1])
    # Extra upward sweep on upper ear tip
    tip = ss(EYE_Z - 0.015, EYE_Z + 0.018, P[:, 2]) * ew
    P[:, 0] += sx * (0.026 * ew + 0.022 * tip)
    P[:, 2] += 0.018 * tip - 0.003 * (ew - tip)
    P[:, 1] += 0.014 * ew + 0.010 * tip

    # Slight stylized head boost (+8%) so face reads cleanly on stage
    hw = ss(NECK_Z - 0.03, NECK_Z + 0.06, P[:, 2])[:, None]
    P = P + hw * (P - NECK_PT) * 0.085
    P[:, 2] += SOLE
    return P


S = carica(S0)
bones, W = mh.rig("game_engine")
units = face.shapes(len(V))
# Face shape keys scale by SCALE too
face_d = {k: carica(S0 + d * SCALE) - S for k, d in units.items()}

bpy.ops.wm.read_factory_settings(use_empty=True)
col = bpy.context.scene.collection

# ------------------------------------------------------------------ armature
arm = bpy.data.armatures.new("HybridRig")
ao = bpy.data.objects.new("HybridRig", arm)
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
        b.head, b.tail = (0, 0, 0), (0, 0.2, 0)
    else:
        b.head, b.tail = jpt(d["head"]), jpt(d["tail"])
        if (b.tail - b.head).length < 0.01:
            b.tail = b.head + Vector((0, -0.05, 0))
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


# Compute pelvis & tail anchor in S coordinates
PELV_S = np.array(arm.edit_bones["pelvis"].head)
THIGH_L_S = np.array(arm.edit_bones["thigh_l"].head)
# Find exact back surface of pelvis for tail root
pelv_back_mask = (G_body := np.isin(np.arange(len(S)), body_ids)) & (np.abs(S[:, 0]) < 0.03) & (S[:, 1] > 0.02) & (np.abs(S[:, 2] - (PELV_S[2] - 0.02)) < 0.05)
TAIL_ROOT_Y = float(S[pelv_back_mask, 1].max()) if pelv_back_mask.any() else 0.095
TAIL_ROOT_Z = float(PELV_S[2] - 0.025)

for s, sx in (("l", 1), ("r", -1)):
    e = S[np.unique(F[G == "helper-%s-eye" % s])].mean(0)
    xb("eye_" + s, e, e + [0, -0.04, 0], "head")
    # Ear lobe earring anchor (placed accurately after ear flare)
    em = G_body & (S[:, 0] * sx > 0.068) & (S[:, 2] > cz((0, 0, EYE_Z - 0.052))[2]) & (S[:, 2] < cz((0, 0, EYE_Z - 0.015))[2])
    if em.any():
        ep = S[em]
        lobe = ep[np.argmin(ep[:, 2])]
    else:
        lobe = cz((sx * 0.085, EYE_Y + 0.065, EYE_Z - 0.035))
    xb("earring_" + s, lobe, lobe + [0, 0, -0.055], "head")

# Starfish tail bone chain (5 segments, graceful S-curve out the back cutout)
TAIL_PTS = [
    np.array([0.0, TAIL_ROOT_Y - 0.015, TAIL_ROOT_Z]),
    np.array([0.0, TAIL_ROOT_Y + 0.075, TAIL_ROOT_Z - 0.045]),
    np.array([0.0, TAIL_ROOT_Y + 0.140, TAIL_ROOT_Z - 0.125]),
    np.array([0.0, TAIL_ROOT_Y + 0.195, TAIL_ROOT_Z - 0.205]),
    np.array([0.0, TAIL_ROOT_Y + 0.270, TAIL_ROOT_Z - 0.240]),
    np.array([0.0, TAIL_ROOT_Y + 0.340, TAIL_ROOT_Z - 0.220]),
]
tp = "pelvis"
for i in range(5):
    xb(f"tail_{i+1}", TAIL_PTS[i], TAIL_PTS[i + 1], tp)
    tp = f"tail_{i+1}"

# Left-hip flowing coral-peach ribbon sash bones
SASH_PTS = [
    np.array([0.165, -0.01, PELV_S[2] + 0.03]),
    np.array([0.195, -0.01, PELV_S[2] - 0.10]),
    np.array([0.215, 0.00, PELV_S[2] - 0.24]),
    np.array([0.225, 0.01, PELV_S[2] - 0.37]),
]
sp = "pelvis"
for i in range(3):
    xb(f"sash_{i+1}", SASH_PTS[i], SASH_PTS[i + 1], sp)
    sp = f"sash_{i+1}"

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


# ------------------------------------------------------------------ mesh helper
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
    "skin", "shorts", "scalp", "mouth", "socket", "eye", "teeth", "tongue", "lash",
    "hair", "starfish", "spot", "sucker", "pearl", "silver", "coral", "sash",
    "nail", "boot_white", "boot_pink", "boot_lace", "sheer",
]
T = {n: i for i, n in enumerate(TAGS)}

# ------------------------------------------------------------------ skin (HM08 body + head split)
grp = np.isin(G, ["body", "helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue"])
fi = np.nonzero(grp)[0]
c0 = S0[F[fi]].mean(1)
uvc = VT[FT[fi]].mean(1)

# Drop feet hidden inside boots (z < 0.19 in ORIG frame) and back of eye sockets
ANKLE_Z0 = float(HEAD["foot_l"][2] - SOLE)
BOOT_TOP_Z0 = ANKLE_Z0 + 0.135
drop = (G[fi] == "body") & (c0[:, 2] < ANKLE_Z0 + 0.095) & (np.abs(c0[:, 0]) < 0.30)
drop |= (G[fi] == "body") & (uvc[:, 0] < 0.16) & (uvc[:, 1] > 0.54) & (uvc[:, 1] < 0.64) & (c0[:, 2] > NECK_Z) & (c0[:, 1] > EYE_Y + 0.008)
fi, c0, uvc = fi[~drop], c0[~drop], uvc[~drop]

tag = np.zeros(len(fi), int)
mat = np.zeros(len(fi), int)  # 0 = body, 1 = head
body = G[fi] == "body"


def inr(x0, x1, y0, y1):
    return body & (uvc[:, 0] > x0) & (uvc[:, 0] < x1) & (uvc[:, 1] > y0) & (uvc[:, 1] < y1)


isl_head = inr(0.63, 1.0, 0.147, 0.83) & (c0[:, 2] > NECK_Z - 0.03)
isl_mouth = inr(0.755, 0.925, 0.0, 0.146) & (c0[:, 2] > NECK_Z - 0.03)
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
    r = 0.0165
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


def hand_reduce():
    ul = bm.loops.layers.uv["UVMap"]
    near = [v for v in bm.verts if abs(v[L_o].x) > 0.43]
    us = lambda v: len({(round(l[ul].uv.x, 5), round(l[ul].uv.y, 5)) for l in v.link_loops}) > 1
    vs = [v for v in near if not us(v)]
    bmesh.ops.unsubdivide(bm, verts=vs, iterations=1)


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
        and all(abs(v[L_o].x) < 0.28 for v in f.verts)
    )


def ctr(f):
    s = Vector((0, 0, 0))
    for v in f.verts:
        s += v[L_o]
    return s / len(f.verts)


# --- Surface-cut metallic booty shorts with circular back tail cutout (ORIG frame)
PELV_Z0 = float(PELV_S[2] - SOLE)
THIGH_Z0 = float(THIGH_L_S[2] - SOLE)
WAIST_Z0 = PELV_Z0 + 0.052
HEM_Z0 = THIGH_Z0 - 0.125
TAIL_Z0 = float(TAIL_ROOT_Z - SOLE)


def waist(p):
    return WAIST_Z0 + 0.018 * float(ss(-0.08, 0.06, p.y)) - 0.015 * float(ss(-0.02, -0.10, p.y))


def hem(p):
    return HEM_Z0 + 0.020 * float(ss(0.06, 0.18, abs(p.x))) + 0.010 * float(ss(0.0, 0.09, p.y))


def tail_cut(p):
    # Negative inside the back tail cutout circle, positive everywhere else
    if p.y < 0.015:
        return 1.0
    d = math.hypot(p.x / 0.92, (p.z - TAIL_Z0) / 1.08)
    return d - 0.044


f_sh = lambda p: min(waist(p) - p.z, p.z - hem(p), tail_cut(p))
hand_reduce()

cut(f_sh, torso)
cut(lambda p: f_sh(p) - 0.014, torso)
reg = [f for f in bm.faces if torso(f) and f_sh(ctr(f)) > 0]
for f in reg:
    f[L_tag] = T["shorts"]
bset = set(reg)
inner = {v for f in reg for v in f.verts}
edge = {v for v in inner if any(f not in bset for f in v.link_faces)}
for _ in range(3):
    nw = {}
    for v in edge:
        nb_ = [
            e.other_vert(v)
            for e in v.link_edges
            if e.other_vert(v) in edge and any(f not in bset for f in e.link_faces) and any(f in bset for f in e.link_faces)
        ]
        if len(nb_) == 2:
            nw[v] = (nb_[0].co + nb_[1].co) / 2 - v.co
    for v, d in nw.items():
        move(v, d * 0.5)

r = bmesh.ops.split(bm, geom=list(reg))
reg = [g for g in r["geom"] if isinstance(g, bmesh.types.BMFace)]
bm.normal_update()
vs = {v for f in reg for v in f.verts}
be = list({e for f in reg for e in f.edges if len(e.link_faces) == 1})
nn = {v: v.normal.copy() for v in vs}
for v in vs:
    d = f_sh(v[L_o])
    k = 0.0065 + (0.0028 if d < 0.0145 else 0.0)
    move(v, nn[v] * k)
ex = bmesh.ops.extrude_edge_only(bm, edges=be)
for g in ex["geom"]:
    if isinstance(g, bmesh.types.BMVert):
        src = min((e.other_vert(g) for e in g.link_edges), key=lambda q: (q.co - g.co).length)
        move(g, -nn.get(src, Vector((0, 0, 0))) * 0.0115)
for g in ex["geom"]:
    if isinstance(g, bmesh.types.BMFace):
        g[L_tag] = T["shorts"]
        g[L_mat] = 0

# --- Scalp hair base (lifted slightly so no bald spots peek under 3D hair locks)
HEAD_CY0 = EYE_Y + 0.068


def hairline(p):
    x, y, z = p
    a = abs(math.degrees(math.atan2(x, -(y - HEAD_CY0))))
    zl = np.interp(
        a,
        [0, 25, 45, 65, 85, 105, 130, 155, 180],
        [
            EYE_Z + 0.068,
            EYE_Z + 0.064,
            EYE_Z + 0.052,
            EYE_Z + 0.036,
            EYE_Z + 0.015,
            EYE_Z + 0.005,
            EYE_Z - 0.025,
            EYE_Z - 0.052,
            EYE_Z - 0.060,
        ],
    )
    return z - zl


EAR = lambda p: abs(p.x) > 0.068 and (EYE_Y + 0.015) < p.y < (EYE_Y + 0.115) and (EYE_Z - 0.050) < p.z < (EYE_Z + 0.030)
bm.normal_update()
mv = []
for v in bm.verts:
    p = v[L_o]
    if p.z > NECK_Z + 0.02 and all(f[L_mat] == 1 and f[L_tag] == 0 for f in v.link_faces) and not EAR(p):
        hl = hairline(p)
        if hl > -0.005:
            mv.append((v, v.normal * (0.010 * float(ss(-0.004, 0.025, hl)) + 0.008 * float(ss(EYE_Z + 0.06, HEAD_TOP, p.z)))))
for v, d in mv:
    move(v, d)
for f in bm.faces:
    if f[L_mat] == 1 and f[L_tag] == 0 and hairline(ctr(f)) > 0 and not EAR(ctr(f)):
        f[L_tag] = T["scalp"]

bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bm.to_mesh(sk.data)
bm.free()

# ------------------------------------------------------------------ build 3D parts
import parts

ctx = dict(
    make=make, T=T, BI=BI, BN=BN, S=S, S0=S0, F=F, G=G, HEAD=HEAD,
    cz=cz, carica=carica, WM=WM, face_d=face_d, ss=ss, sk=sk, SOLE=SOLE,
    EYE_L=EYE_L, EYE_R=EYE_R, EYE_Z=EYE_Z, EYE_Y=EYE_Y, HEAD_TOP=HEAD_TOP,
    NECK_Z=NECK_Z, MOUTH_Z=MOUTH_Z, WAIST_Z0=WAIST_Z0, HEM_Z0=HEM_Z0,
    TAIL_Z0=TAIL_Z0, TAIL_PTS=TAIL_PTS, SASH_PTS=SASH_PTS, ANKLE_Z0=ANKLE_Z0,
    HEAD_CY0=HEAD_CY0,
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
tg = np.zeros(len(sk.data.polygons), int)
sk.data.attributes["tag"].data.foreach_get("value", tg)
print("skin tags", {TAGS[k]: int((tg == k).sum()) for k in np.unique(tg)})
print("TOTAL TRIS", tot, "bones", len(BN))

# ------------------------------------------------------------------ bake paint data + vertex AO
from mathutils.bvhtree import BVHTree

bpy.context.view_layer.update()
vv, ff = [], []
for o in objs:
    if o.name in ("Lashes", "Sheer"):
        continue
    n = len(vv)
    vv += [v.co[:] for v in o.data.vertices]
    ff += [[n + i for i in p.vertices] for p in o.data.polygons]

bv = BVHTree.FromPolygons(vv, ff)
rng = np.random.default_rng(7)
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
    if o.name not in ("Lashes", "Sheer"):
        for i in range(nv):
            d = dirs * np.sign(dirs @ no[i])[:, None]
            w = np.maximum(d @ no[i], 0) * (0.75 + 0.25 * d[:, 2])
            p = Vector(co[i] + no[i] * 0.0025)
            a_ = 0.0
            for q, ww in zip(d, w):
                h = bv.ray_cast(p, Vector(q), 0.22)
                if h[0] is None:
                    a_ += ww
                else:
                    a_ += ww * min(1.0, h[3] / 0.22) ** 0.7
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

# Export exact ORIG landmarks for tex.py (from real rig bones -> guaranteed non-NaN)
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
    HEAD_TOP, EYE_Z, EYE_Y, NECK_Z, CHIN_Z, MOUTH_Z, WAIST_Z0, HEM_Z0, TAIL_Z0, HEAD_CY0, ANKLE_Z0,
])
dump["navel"] = np.array(
    S0[body_ids][np.argmin(np.linalg.norm(S0[body_ids] - [0.0, -0.22, WAIST_Z0 + 0.04], axis=1))]
)

os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
np.savez(OUT.replace(".blend", ".npz"), TAGS=np.array(TAGS), **dump)
bpy.context.scene["TAGS"] = json.dumps(TAGS)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT)

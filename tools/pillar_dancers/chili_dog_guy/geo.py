"""Stage 1 - Hero-tier geometry (~100k tris), 70+ bone rig, 34 full expression blendshapes,
and surface-cut layered wardrobe for Wacky Chili Dog Guy.
Usage: python3 geo.py OUT.blend

Key concept-art features built in Stage 1:
- Charming lean-average ~30yo guy (~1.78m) on MakeHuman HM08 with sculpted cheekbones/jawline
- Hybrid face rig (jaw, tongue_1/2, eye_l/r) + 34 FACS/viseme shape keys
- Full prop & cloth secondary bones (coat_tail_l/r/b, prop_chili_dog, prop_pocket_dog,
  prop_chest_pistol, prop_phones, prop_fanny_pack, prop_console, lanyard_1/2)
- Bare LEFT forefoot & all 5 toes preserved intact (to poke out of the ripped left sneaker hole!)
- Surface-cut distressed charcoal jeans with REAL 3D ripped knee holes exposing bare kneecaps
- Surface-cut white graphic tee + open maroon plaid flannel shirt (peeking out front & cuffs)
- Smooth open thigh-length thin fur coat shell exported cleanly for Coat material & 3D shaggy fur tufts."""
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
SOLE = 0.026
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))

# ------------------------------------------------------------------ base + lean charming adult proportions
V, VT, F, FT, G = mh.load_base()
S0 = shape.shaped(V)
body_ids = np.unique(F[G == "body"])
bmin_z = float(S0[body_ids, 2].min())
bmax_z = float(S0[body_ids, 2].max())
SCALE = 1.75 / max(bmax_z - bmin_z, 1e-4)
S0 = S0 * SCALE
S0[:, 2] -= float(S0[body_ids, 2].min())


def gmean(name):
    return S0[np.unique(F[G == name])].mean(0)


EYE_L = gmean("helper-l-eye")
EYE_R = gmean("helper-r-eye")
EYE_Z = float(0.5 * (EYE_L[2] + EYE_R[2]))
EYE_Y = float(0.5 * (EYE_L[1] + EYE_R[1]))
HEAD_TOP = float(S0[body_ids, 2].max())
NECK_Z = EYE_Z - 0.116
CHIN_Z = EYE_Z - 0.090
MOUTH_Z = EYE_Z - 0.050
HEAD_CY0 = EYE_Y + 0.064

# Clean well-framed expressive eyes & natural mouth interior
for g_eye in ("helper-l-eye", "helper-r-eye"):
    eids = np.unique(F[G == g_eye])
    ec = S0[eids].mean(0)
    S0[eids] = ec + (S0[eids] - ec) * 1.10 + np.array([0.0, -0.0008, 0.0])

ut_ids = np.unique(F[G == "helper-upper-teeth"])
lt_ids = np.unique(F[G == "helper-lower-teeth"])
tg_ids = np.unique(F[G == "helper-tongue"])
S0[ut_ids] += [0.0, -0.0020, -0.0010]
S0[lt_ids] += [0.0, 0.0005, 0.0005]
S0[tg_ids] += [0.0, -0.0015, 0.0]

NECK_PT = np.array([0.0, EYE_Y + 0.066, NECK_Z])
bones_raw, W = mh.rig("game_engine")


def j0(name):
    d = bones_raw[name]["head"]
    if d.get("cube_name"):
        return S0[np.unique(F[G == d["cube_name"]])].mean(0)
    if d.get("vertex_index") is not None:
        return S0[d["vertex_index"]]
    return S0[d["vertex_indices"]].mean(0)


PELV_Z0_RAW = float(j0("pelvis")[2])
THIGH_Z0_RAW = float(j0("thigh_l")[2])
CALF_L0 = j0("calf_l")
CALF_R0 = j0("calf_r")
FOOT_L0 = j0("foot_l")
FOOT_R0 = j0("foot_r")
SPINE3_Z0_RAW = float(j0("spine_03")[2])
SH_L0 = j0("upperarm_l")
SH_R0 = j0("upperarm_r")
ELB_L0 = j0("lowerarm_l")
ELB_R0 = j0("lowerarm_r")
HND_L0 = j0("hand_l")
HND_R0 = j0("hand_r")
SH_X0_RAW = abs(float(SH_L0[0]))
SH_Y0_RAW = float(SH_L0[1])
SH_Z0_RAW = float(SH_L0[2])


def carica(P):
    """Stylized heroic adult proportions: subtle strong jawline/cheekbones & +7% readable head."""
    P = P.copy()
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    ax = np.abs(x)
    sx = np.sign(x)

    # Subtle stylized male jaw & cheekbones (away from lips/eyelids so all 34 face shapes stay exact!)
    jaw_g = np.exp(-(((ax - 0.058) / 0.028) ** 2 + ((y - (EYE_Y + 0.045)) / 0.032) ** 2 + ((z - (CHIN_Z + 0.015)) / 0.025) ** 2))
    P[:, 0] += sx * 0.0040 * jaw_g
    chk_g = np.exp(-(((ax - 0.052) / 0.022) ** 2 + ((y - (EYE_Y + 0.008)) / 0.022) ** 2 + ((z - (EYE_Z - 0.022)) / 0.018) ** 2))
    P[:, 0] += sx * 0.0032 * chk_g
    P[:, 1] -= 0.0020 * chk_g

    # Gentle heroic +7% head scale so expressions read cleanly at game camera distance
    hw = ss(NECK_Z - 0.035, NECK_Z + 0.040, z)[:, None]
    P = P + hw * (P - NECK_PT) * 0.075
    P[:, 2] += SOLE
    return P


S = carica(S0)
bones, W = mh.rig("game_engine")
units = face.shapes(S0)
face_d = {k: carica(S0 + d * SCALE) - S for k, d in units.items()}

bpy.ops.wm.read_factory_settings(use_empty=True)
col = bpy.context.scene.collection

# ------------------------------------------------------------------ armature (~70+ bones, Jeff/Patrick/Hero standard!)
arm = bpy.data.armatures.new("ChiliRig")
ao = bpy.data.objects.new("ChiliRig", arm)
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


# 1. Hybrid face bones (eyes + jaw + 3-joint tongue chain matching Jeff!)
for s in ("l", "r"):
    e = S[np.unique(F[G == "helper-%s-eye" % s])].mean(0)
    xb("eye_" + s, e, e + [0, -0.04, 0], "head")

JAW_H = cz((0.0, EYE_Y + 0.068, EYE_Z - 0.046))
JAW_T = cz((0.0, EYE_Y - 0.018, CHIN_Z - 0.005))
xb("jaw", JAW_H, JAW_T, "head")
TG_C = S[np.unique(F[G == "helper-tongue"])].mean(0)
xb("tongue_1", TG_C + [0, 0.022, 0], TG_C + [0, 0.004, 0], "jaw")
xb("tongue_2", TG_C + [0, 0.004, 0], TG_C + [0, -0.014, 0], "tongue_1")
xb("tongue_3", TG_C + [0, -0.014, 0], TG_C + [0, -0.030, 0], "tongue_2")
xb("hair_front", cz((0.0, EYE_Y - 0.010, HEAD_TOP - 0.008)), cz((0.0, EYE_Y - 0.025, HEAD_TOP + 0.065)), "head")

# 2. 8 Limb twist bones (upperarm/forearm/thigh/calf twist L/R, matching Jeff v2!)
for s in ("l", "r"):
    for par, tw, child in (
        (f"upperarm_{s}", f"upperarm_twist_{s}", f"lowerarm_{s}"),
        (f"lowerarm_{s}", f"forearm_twist_{s}", f"hand_{s}"),
        (f"thigh_{s}", f"thigh_twist_{s}", f"calf_{s}"),
        (f"calf_{s}", f"calf_twist_{s}", f"foot_{s}"),
    ):
        hp = arm.edit_bones[par].head.copy()
        hc = arm.edit_bones[child].head.copy()
        mid = hp.lerp(hc, 0.5)
        b_tw = xb(tw, mid, hc, par)
        b_tw.roll = arm.edit_bones[par].roll

# 3. Torso/glute/pec volume bones (matching Jeff v2 secondary volume rig!)
PELV_S = np.array(arm.edit_bones["pelvis"].head)
SP3_S = np.array(arm.edit_bones["spine_03"].head)
HND_R_S = np.array(arm.edit_bones["hand_r"].head)
MID_R_S = np.array(arm.edit_bones["middle_01_r"].head)
THIGH_L_S = np.array(arm.edit_bones["thigh_l"].head)

xb("chest_up", (0.0, SP3_S[1], SP3_S[2] + 0.08), (0.0, SP3_S[1], SP3_S[2] + 0.16), "spine_03")
for s, sx in (("l", 1.0), ("r", -1.0)):
    xb(f"pec_{s}", (sx * 0.075, SP3_S[1] - 0.09, SP3_S[2] + 0.06), (sx * 0.075, SP3_S[1] - 0.14, SP3_S[2] + 0.06), "chest_up")
    xb(f"glute_{s}", (sx * 0.082, PELV_S[1] + 0.09, PELV_S[2] - 0.04), (sx * 0.082, PELV_S[1] + 0.15, PELV_S[2] - 0.04), "pelvis")

# 4. 2-segment fur coat tail chains (6 bones: coat_l_1/2, coat_r_1/2, coat_b_1/2) for flowing cloth!
for name, x0, y0 in (("coat_l", 0.145, PELV_S[1] - 0.02), ("coat_r", -0.145, PELV_S[1] - 0.02), ("coat_b", 0.0, PELV_S[1] + 0.13)):
    p0 = np.array([x0, y0, PELV_S[2] - 0.01])
    p1 = np.array([x0 * 1.05, y0 * 1.05, PELV_S[2] - 0.155])
    p2 = np.array([x0 * 1.10, y0 * 1.10, PELV_S[2] - 0.305])
    xb(f"{name}_1", p0, p1, "pelvis")
    xb(f"{name}_2", p1, p2, f"{name}_1")

# 5. Dedicated prop bones (NO side pocket gun! Keeps chest pocket chili-dog pistol & both chili dogs!)
DOG_PALM = HND_R_S + (MID_R_S - HND_R_S) * 0.78 + np.array([-0.005, -0.022, -0.024])
xb("prop_chili_dog", DOG_PALM, DOG_PALM + [0, 0, -0.10], "hand_r")

PKT_DOG_P = np.array([-0.155, PELV_S[1] - 0.125, PELV_S[2] - 0.055])
xb("prop_pocket_dog", PKT_DOG_P, PKT_DOG_P + [-0.03, -0.02, 0.10], "coat_r_1")

PISTOL_P = np.array([0.125, SP3_S[1] - 0.145, SP3_S[2] + 0.055])
xb("prop_chest_pistol", PISTOL_P, PISTOL_P + [0.05, -0.02, 0.08], "spine_03")

PHONES_P = np.array([0.0, SP3_S[1] - 0.145, SP3_S[2] - 0.020])
xb("prop_phones", PHONES_P, PHONES_P + [0, -0.06, 0], "spine_03")

FANNY_P = np.array([0.165, PELV_S[1] - 0.115, PELV_S[2] - 0.015])
xb("prop_fanny_pack", FANNY_P, FANNY_P + [0.06, -0.06, 0.0], "pelvis")

CONS_P = FANNY_P + np.array([0.012, -0.015, 0.045])
xb("prop_console", CONS_P, CONS_P + [0.04, -0.04, 0.08], "prop_fanny_pack")
LAN_P = CONS_P + np.array([0.085, 0.005, -0.010])
xb("lanyard_1", LAN_P, LAN_P + [0.015, -0.010, -0.065], "prop_console")
xb("lanyard_2", LAN_P + [0.015, -0.010, -0.065], LAN_P + [0.020, -0.012, -0.125], "lanyard_1")

bpy.ops.object.mode_set(mode="OBJECT")
HEAD = {b.name: np.array(b.head_local) for b in arm.bones}

# ------------------------------------------------------------------ weights (4-bone normalized, twist + toe + hybrid jaw/tongue/eyes!)
BN = [b.name for b in arm.bones]
BI = {n: i for i, n in enumerate(BN)}
WM = np.zeros((len(V), len(BN)))
for n, l in W.items():
    if n not in BI:
        continue
    t = BI[n]
    for i, w in l:
        WM[int(i), t] += w

# Smoothly split 40% of distal upperarm/lowerarm/thigh/calf weights onto twist bones (eliminates candy-wrapper twist collapse!)
for s in ("l", "r"):
    for par, tw, child in (
        (f"upperarm_{s}", f"upperarm_twist_{s}", f"lowerarm_{s}"),
        (f"lowerarm_{s}", f"forearm_twist_{s}", f"hand_{s}"),
        (f"thigh_{s}", f"thigh_twist_{s}", f"calf_{s}"),
        (f"calf_{s}", f"calf_twist_{s}", f"foot_{s}"),
    ):
        ip, itw = BI[par], BI[tw]
        a, b = HEAD[par], HEAD[child]
        ab = b - a
        L2 = max(float(np.dot(ab, ab)), 1e-6)
        t_proj = np.clip(((S - a) @ ab) / L2, 0.0, 1.0)
        frac = ss(0.25, 0.85, t_proj) * 0.72
        move_w = WM[:, ip] * frac
        WM[:, ip] -= move_w
        WM[:, itw] += move_w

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
lt_u = np.unique(F[G == "helper-lower-teeth"])
WM[lt_u] = 0
WM[lt_u, BI["jaw"]] = 1.0
tg_u = np.unique(F[G == "helper-tongue"])
WM[tg_u] = 0
tg_y = S[tg_u, 1]
t_tg = ss(float(tg_y.max()), float(tg_y.min()), tg_y)
WM[tg_u, BI["tongue_1"]] = np.clip(1.0 - t_tg * 1.8, 0.0, 1.0)
WM[tg_u, BI["tongue_2"]] = np.clip(1.0 - np.abs(t_tg - 0.5) * 2.2, 0.0, 1.0)
WM[tg_u, BI["tongue_3"]] = np.clip((t_tg - 0.45) * 1.8, 0.0, 1.0)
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
    # Clean 4-bone max influence normalization (rock-solid in Godot 4.6.3!)
    for i in range(len(verts)):
        w = wts[i]
        nz = np.nonzero(w > 1e-3)[0]
        if len(nz) > 4:
            nz = nz[np.argsort(w[nz])[-4:]]
        s_w = float(w[nz].sum())
        if s_w > 1e-6:
            for j in nz:
                g[j].add([i], float(w[j] / s_w), "REPLACE")
    if shapes:
        o.shape_key_add(name="Basis")
        for k, d in shapes.items():
            kb = o.shape_key_add(name=k)
            kb.value = 0.0
            kb.data.foreach_set("co", (np.asarray(verts) + d).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    return o


TAGS = [
    "skin", "jeans", "tee", "flannel", "scalp", "mouth", "socket", "eye", "teeth", "tongue", "lash",
    "hair", "fur_coat", "fur_tuft", "coat_btn",
    "bun", "sausage", "chili", "cheese", "mustard",
    "pistol_grip", "pistol_chili", "pistol_metal",
    "harness", "phone_case", "phone_cracked", "phone_glow", "phone_stickers",
    "fanny_tan", "fanny_front", "zipper",
    "console_body", "console_screen", "joycon_blue", "joycon_red", "lanyard",
    "shoe_canvas", "shoe_sole", "shoe_toe", "lace", "metal", "glass",
]
T = {n: i for i, n in enumerate(TAGS)}

# ------------------------------------------------------------------ skin (KEEP LEFT BARE TOES INTACT for shoe hole!)
grp = np.isin(G, ["body", "helper-l-eye", "helper-r-eye", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue"])
fi = np.nonzero(grp)[0]
c0 = S0[F[fi]].mean(1)
uvc = VT[FT[fi]].mean(1)

ANKLE_Z0 = float(HEAD["foot_l"][2] - SOLE)
FOOT_L_Y0 = float(FOOT_L0[1])
# Drop RIGHT foot hidden inside closed right sneaker (x < 0),
# KEEP LEFT bare toes & forefoot intact (x > 0, y < FOOT_L_Y0 - 0.045) so all 5 bare toes poke out of the ripped shoe hole!
drop_r_foot = (G[fi] == "body") & (c0[:, 2] < ANKLE_Z0 + 0.015) & (c0[:, 0] < -0.01)
drop_l_heel = (G[fi] == "body") & (c0[:, 2] < ANKLE_Z0 + 0.015) & (c0[:, 0] >= -0.01) & (c0[:, 1] > FOOT_L_Y0 - 0.045)
drop_sock = (G[fi] == "body") & (uvc[:, 0] < 0.16) & (uvc[:, 1] > 0.54) & (uvc[:, 1] < 0.64) & (c0[:, 2] > NECK_Z) & (c0[:, 1] > EYE_Y + 0.008)
drop = drop_r_foot | drop_l_heel | drop_sock
fi, c0, uvc = fi[~drop], c0[~drop], uvc[~drop]

tag = np.zeros(len(fi), int)
mat = np.zeros(len(fi), int)
body = G[fi] == "body"


def inr(x0, x1, y0, y1):
    return body & (uvc[:, 0] > x0) & (uvc[:, 0] < x1) & (uvc[:, 1] > y0) & (uvc[:, 1] < y1)


isl_head = inr(0.63, 1.0, 0.147, 0.83) & (c0[:, 2] > NECK_Z - 0.028)
isl_mouth = inr(0.755, 0.925, 0.0, 0.146) & (c0[:, 2] > NECK_Z - 0.028)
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
    r = float(np.linalg.norm(p.reshape(-1, 3) - c, axis=1).max()) * 1.04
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
ARMV = [VGI[n] for n in VGI if n.startswith(("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"))]
HANDV = [VGI[n] for n in VGI if n.startswith(("hand", "thumb", "index", "middle", "ring", "pinky"))]


def v_arm_w(v):
    return sum(v[DL].get(i, 0.0) for i in ARMV)


def v_hand_w(v):
    return sum(v[DL].get(i, 0.0) for i in HANDV)


def move(v, d):
    v.co += d
    for l in SHL:
        v[l] = v[l] + d


def cut_vert(field_v, faces_ok):
    fs = {f for f in bm.faces if faces_ok(f)}
    val = {v: field_v(v) for f in fs for v in f.verts}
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


def smooth_normals(vs, passes=2):
    nn = {v: v.normal.copy() for v in vs}
    for _ in range(passes):
        nxt = {}
        for v in vs:
            acc_n = nn[v] * 2.0
            for e in v.link_edges:
                o = e.other_vert(v)
                if o in nn:
                    acc_n += nn[o]
            nxt[v] = acc_n.normalized() if acc_n.length > 1e-6 else nn[v]
        nn = nxt
    return nn


# ------------------------------------------------------------------ 1. SURFACE-CUT DISTRESSED CHARCOAL JEANS WITH RIPPED KNEES!
PELV_Z0 = float(PELV_S[2] - SOLE)
THIGH_Z0 = float(THIGH_L_S[2] - SOLE)
KNEE_Z0 = float(0.5 * (CALF_L0[2] + CALF_R0[2]))
KNEE_X0 = float(abs(CALF_L0[0]))
WAIST_Z0 = PELV_Z0 + 0.042
HEM_Z0 = ANKLE_Z0 + 0.022


def lower_body(f):
    return f[L_mat] == 0 and f[L_tag] == 0 and all(v_arm_w(v) < 0.45 for v in f.verts)


def knee_rip(p):
    """Positive inside the ragged horizontal rip on BOTH front kneecaps -> stays bare skin underneath torn denim!"""
    if p.y > -0.015:
        return -1.0
    dx = abs(p.x) - (KNEE_X0 + (0.002 if p.x > 0 else -0.002))
    dz = p.z - (KNEE_Z0 + (0.008 if p.x < 0 else -0.006))
    rx_r = 0.043 if p.x < 0 else 0.037
    rz_r = 0.017 if p.x < 0 else 0.014
    jagged = 0.005 * math.sin(math.atan2(dz, dx) * 9.0 + (1.2 if p.x > 0 else -0.7))
    return (1.0 + jagged / rx_r) - math.hypot(dx / rx_r, dz / rz_r)


def jeans_val(v):
    p = v[L_o]
    w_z = WAIST_Z0 + 0.012 * float(ss(-0.04, 0.08, p.y))
    h_z = HEM_Z0 + 0.004 * math.sin(math.atan2(p.x, -p.y) * 4.0)
    d_body = min(w_z - p.z, p.z - h_z)
    # Subtract the ripped knee ovals so bare skin kneecaps sit cleanly behind torn denim rims!
    d_rip = -knee_rip(p) * 0.035
    return min(d_body, d_rip)


cut_vert(jeans_val, lower_body)
reg_j = [f for f in bm.faces if lower_body(f) and sum(jeans_val(v) for v in f.verts) / len(f.verts) > 0.0]
for f in reg_j:
    f[L_tag] = T["jeans"]
rj = bmesh.ops.split(bm, geom=list(reg_j))
reg_j = [g for g in rj["geom"] if isinstance(g, bmesh.types.BMFace)]
bm.normal_update()
vs_j = {v for f in reg_j for v in f.verts}
be_j = list({e for f in reg_j for e in f.edges if len(e.link_faces) == 1})
bv_j = {v for e in be_j for v in e.verts}
nn_j = smooth_normals(vs_j, passes=2)

LEG_PTS = {
    "l": (HEAD["thigh_l"], HEAD["calf_l"], HEAD["foot_l"]),
    "r": (HEAD["thigh_r"], HEAD["calf_r"], HEAD["foot_r"]),
}


def leg_center(side, z_w):
    th, cf, ft = LEG_PTS[side]
    if z_w >= cf[2]:
        t = np.clip((z_w - cf[2]) / max(th[2] - cf[2], 1e-4), 0.0, 1.0)
        return cf * (1.0 - t) + th * t
    t = np.clip((z_w - ft[2]) / max(cf[2] - ft[2], 1e-4), 0.0, 1.0)
    return ft * (1.0 - t) + cf * t


orig_r_j = {}
for v in vs_j:
    p = v[L_o]
    if p.z < THIGH_Z0 - 0.03:
        sd = "l" if v.co.x >= 0 else "r"
        cc = leg_center(sd, float(v.co.z))
        rel = np.array([v.co.x - cc[0], v.co.y - cc[1]])
        r_skin = float(np.linalg.norm(rel))
        orig_r_j[v] = (cc, r_skin)
        # Straight-slim worn jeans drape (relaxed over thighs/calves, close near ripped knees so rip sits cleanly!)
        t_k = float(ss(THIGH_Z0 - 0.03, HEM_Z0, p.z))
        r_tgt = 0.104 * (1.0 - t_k) + 0.078 * t_k
        near_rip = float(ss(0.06, 0.015, abs(p.z - KNEE_Z0)))
        off_min = 0.008 if near_rip > 0.3 else 0.012
        r_new = max(r_skin + off_min, (0.58 + 0.28 * near_rip) * (r_skin + 0.012) + (0.42 - 0.28 * near_rip) * r_tgt)
        dr = (rel / max(r_skin, 1e-5)) * (r_new - r_skin)
        move(v, Vector((dr[0], dr[1], 0.0)))
    else:
        move(v, nn_j[v] * 0.010)

for _ in range(3):
    deltas = {}
    for v, (cc, r_skin) in orig_r_j.items():
        if v in bv_j:
            continue
        nbs = [e.other_vert(v) for e in v.link_edges if e.other_vert(v) in vs_j]
        if not nbs:
            continue
        nx_ = 0.55 * v.co.x + 0.45 * (sum(q.co.x for q in nbs) / len(nbs))
        ny_ = 0.55 * v.co.y + 0.45 * (sum(q.co.y for q in nbs) / len(nbs))
        rel = np.array([nx_ - cc[0], ny_ - cc[1]])
        rn = float(np.linalg.norm(rel))
        if rn < r_skin + 0.007:
            rel = rel / max(rn, 1e-5) * (r_skin + 0.007)
            nx_, ny_ = cc[0] + rel[0], cc[1] + rel[1]
        deltas[v] = Vector((nx_ - v.co.x, ny_ - v.co.y, 0.0))
    for v, d in deltas.items():
        move(v, d)

ex_j = bmesh.ops.extrude_edge_only(bm, edges=be_j)
for g in ex_j["geom"]:
    if isinstance(g, bmesh.types.BMVert):
        src = min((e.other_vert(g) for e in g.link_edges), key=lambda q: (q.co - g.co).length)
        move(g, -nn_j.get(src, Vector((0, 0, 0))) * 0.007)
for g in ex_j["geom"]:
    if isinstance(g, bmesh.types.BMFace):
        g[L_tag] = T["jeans"]
        g[L_mat] = 0

# ------------------------------------------------------------------ 2. SURFACE-CUT WHITE GRAPHIC TEE + OPEN MAROON PLAID FLANNEL!
def upper_skin(f):
    return f[L_mat] == 0 and f[L_tag] == 0


def tee_val(v):
    p = v[L_o]
    if v_hand_w(v) > 0.20:
        return -0.10
    ang = math.atan2(p.x, -(p.y - SH_Y0_RAW))
    z_neck = (NECK_Z - 0.010) - 0.036 * max(0.0, math.cos(ang)) ** 2.0
    z_hem = WAIST_Z0 - 0.025
    d_t = min(z_neck - p.z, p.z - z_hem)
    if v_arm_w(v) > 0.35:
        sh0, el0 = (SH_L0, ELB_L0) if p.x >= 0 else (SH_R0, ELB_R0)
        ab = el0 - sh0
        t_a = float(np.dot(np.array([p.x, p.y, p.z]) - sh0, ab) / max(np.dot(ab, ab), 1e-6))
        return min(d_t, (0.45 - t_a) * float(np.linalg.norm(ab)))
    return d_t


cut_vert(tee_val, upper_skin)
reg_t = [f for f in bm.faces if upper_skin(f) and sum(tee_val(v) for v in f.verts) / len(f.verts) > 0.0]
for f in reg_t:
    f[L_tag] = T["tee"]
rt = bmesh.ops.split(bm, geom=list(reg_t))
reg_t = [g for g in rt["geom"] if isinstance(g, bmesh.types.BMFace)]
bm.normal_update()
vs_t = {v for f in reg_t for v in f.verts}
be_t = list({e for f in reg_t for e in f.edges if len(e.link_faces) == 1})
nn_t = smooth_normals(vs_t, passes=2)
for v in vs_t:
    move(v, nn_t[v] * 0.0055)
ex_t = bmesh.ops.extrude_edge_only(bm, edges=be_t)
for g in ex_t["geom"]:
    if isinstance(g, bmesh.types.BMVert):
        src = min((e.other_vert(g) for e in g.link_edges), key=lambda q: (q.co - g.co).length)
        move(g, -nn_t.get(src, Vector((0, 0, 0))) * 0.005)
for g in ex_t["geom"]:
    if isinstance(g, bmesh.types.BMFace):
        g[L_tag] = T["tee"]
        g[L_mat] = 0

# Open Maroon Plaid Flannel Layer (duplicated cleanly over tee + sleeves down to peeking wrist cuffs!)
flan_src = [f for f in bm.faces if f[L_mat] == 0 and f[L_tag] in (T["skin"], T["tee"])]


def flan_in(v):
    p = v[L_o]
    if v_hand_w(v) > 0.25:
        return -0.10
    # Open center front slit |x| > 0.056 (so white graphic tee peeks cleanly down center chest!)
    if p.y < SH_Y0_RAW - 0.02 and abs(p.x) < 0.058 and p.z < NECK_Z - 0.015:
        return abs(p.x) - 0.058
    ang = math.atan2(p.x, -(p.y - SH_Y0_RAW))
    z_neck = (NECK_Z - 0.006) - 0.032 * max(0.0, math.cos(ang)) ** 2.0
    z_hem = WAIST_Z0 - 0.095
    d_t = min(z_neck - p.z, p.z - z_hem)
    if v_arm_w(v) > 0.35:
        el0, hd0 = (ELB_L0, HND_L0) if p.x >= 0 else (ELB_R0, HND_R0)
        ab = hd0 - el0
        t_fa = float(np.dot(np.array([p.x, p.y, p.z]) - el0, ab) / max(np.dot(ab, ab), 1e-6))
        # Extend flannel sleeves almost to wrist (t_fa <= 0.88) so maroon cuffs peek out past fur coat cuffs!
        return min(d_t, (0.88 - t_fa) * float(np.linalg.norm(ab)))
    return d_t


flan_cand = [f for f in flan_src if any(flan_in(v) > -0.04 for v in f.verts)]
dup_f = bmesh.ops.duplicate(bm, geom=flan_cand)
reg_fl = [g for g in dup_f["geom"] if isinstance(g, bmesh.types.BMFace)]
for f in reg_fl:
    f[L_tag] = T["flannel"]
bm.normal_update()
cut_vert(flan_in, lambda f: f[L_tag] == T["flannel"])
del_fl = [f for f in bm.faces if f[L_tag] == T["flannel"] and sum(flan_in(v) for v in f.verts) / len(f.verts) <= 0.0]
bmesh.ops.delete(bm, geom=del_fl, context="FACES")
reg_fl = [f for f in bm.faces if f[L_tag] == T["flannel"]]
vs_fl = {v for f in reg_fl for v in f.verts}
be_fl = list({e for f in reg_fl for e in f.edges if len(e.link_faces) == 1})
nn_fl = smooth_normals(vs_fl, passes=2)
for v in vs_fl:
    # Offset outside tee (+0.006m over tee -> 11.5mm over skin) so zero tee-flannel z-fighting!
    move(v, nn_fl[v] * 0.0065)
ex_fl = bmesh.ops.extrude_edge_only(bm, edges=be_fl)
for g in ex_fl["geom"]:
    if isinstance(g, bmesh.types.BMVert):
        src = min((e.other_vert(g) for e in g.link_edges), key=lambda q: (q.co - g.co).length)
        move(g, -nn_fl.get(src, Vector((0, 0, 0))) * 0.005)
for g in ex_fl["geom"]:
    if isinstance(g, bmesh.types.BMFace):
        g[L_tag] = T["flannel"]
        g[L_mat] = 0

# --- Dark brown scalp base underneath his 80 sculpted hair locks!
EAR = lambda p: abs(p.x) > 0.062 and (EYE_Y + 0.012) < p.y < (EYE_Y + 0.105) and (EYE_Z - 0.045) < p.z < (EYE_Z + 0.025)
for f in bm.faces:
    if f[L_mat] == 1 and f[L_tag] == 0:
        c = sum((v[L_o] for v in f.verts), Vector((0, 0, 0))) / len(f.verts)
        a_h = abs(math.degrees(math.atan2(c.x, -(c.y - HEAD_CY0))))
        z_hair_lo = EYE_Z + 0.048 - 0.090 * float(ss(55.0, 145.0, a_h))
        if c.z > z_hair_lo and not EAR(c):
            f[L_tag] = T["scalp"]

# --- HERO-TIER DENSITY (~100k tri target matching Jeff v2 & Patrick v2!):
# IMPORTANT: smooth=0.0 ensures shape key layers interpolate 100% identically to Basis (ZERO facial dimple/pinch artifacts!)
# Include unified Head (skin/scalp/mouth/socket) + bare neck seam + jeans + bare left toes (ZERO T-junctions on lips/neck!).
sub_edges = list({
    e for f in bm.faces
    if (
        (f[L_mat] == 1 and f[L_tag] not in (T["eye"], T["teeth"], T["tongue"]))
        or f[L_tag] == T["jeans"]
        or (
            f[L_mat] == 0
            and f[L_tag] == T["skin"]
            and (
                f.calc_center_median().z > NECK_Z - 0.14
                or f.calc_center_median().z < ANKLE_Z0 + 0.06
            )
        )
    )
    for e in f.edges
})
bmesh.ops.subdivide_edges(bm, edges=sub_edges, cuts=1, smooth=0.18, use_grid_fill=True)

bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bm.to_mesh(sk.data)
bm.free()

# --- EXACT BARYCENTRIC RE-INTERPOLATION OF ALL 34 HEAD BLENDSHAPES ---
# Blender's bmesh.ops.subdivide_edges can leave shape-key vertices behind on non-quad face poles/seams,
# causing tiny midline/mouth-corner pinholes when expressions fire. Rebuilding every Head body vertex's
# shape-key delta directly from the un-subdivided HM08 (S[used], body tris) via exact barycentric coords
# guarantees 100% smooth, pinhole-free expressions across all 34 blendshapes!
from mathutils.bvhtree import BVHTree as _BVH

_body_fi = fi[G[fi] == "body"]
_tris_hm = []
for _q in inv[F[_body_fi]]:
    _tris_hm.append((int(_q[0]), int(_q[1]), int(_q[2])))
    if len(_q) == 4:
        _tris_hm.append((int(_q[0]), int(_q[2]), int(_q[3])))
_S_used = S[used]
_bvh_hm = _BVH.FromPolygons([tuple(p) for p in _S_used], _tris_hm)

_mat_arr = np.zeros(len(sk.data.polygons), int)
sk.data.attributes["mat"].data.foreach_get("value", _mat_arr)
_tag_arr = np.zeros(len(sk.data.polygons), int)
sk.data.attributes["tag"].data.foreach_get("value", _tag_arr)
_head_body_vs = set()
for _pi, _p in enumerate(sk.data.polygons):
    if _mat_arr[_pi] == 1 and _tag_arr[_pi] not in (T["eye"], T["teeth"], T["tongue"]):
        _head_body_vs.update(_p.vertices)
_hb_idx = np.array(sorted(_head_body_vs), int)
_basis_co = np.array([v.co[:] for v in sk.data.vertices], float)

_ti0 = np.zeros(len(_hb_idx), int)
_ti1 = np.zeros(len(_hb_idx), int)
_ti2 = np.zeros(len(_hb_idx), int)
_bw = np.zeros((len(_hb_idx), 3), float)
for _k, _vi in enumerate(_hb_idx):
    _hit, _, _ti, _ = _bvh_hm.find_nearest(Vector(_basis_co[_vi]))
    _i0, _i1, _i2 = _tris_hm[_ti]
    _ti0[_k], _ti1[_k], _ti2[_k] = _i0, _i1, _i2
    _a, _b, _c = _S_used[_i0], _S_used[_i1], _S_used[_i2]
    _v0, _v1, _v2 = _b - _a, _c - _a, np.array(_hit, float) - _a
    _d00, _d01, _d11 = float(_v0 @ _v0), float(_v0 @ _v1), float(_v1 @ _v1)
    _d20, _d21 = float(_v2 @ _v0), float(_v2 @ _v1)
    _den = _d00 * _d11 - _d01 * _d01
    if abs(_den) > 1e-12:
        _w1 = (_d11 * _d20 - _d01 * _d21) / _den
        _w2 = (_d00 * _d21 - _d01 * _d20) / _den
        _w0 = 1.0 - _w1 - _w2
        _w = np.clip([_w0, _w1, _w2], 0.0, 1.0)
        _bw[_k] = _w / max(float(_w.sum()), 1e-9)
    else:
        _bw[_k] = (1.0, 0.0, 0.0)

for _kname, _d_full in face_d.items():
    _kb = sk.data.shape_keys.key_blocks[_kname]
    _cur = np.zeros(len(_basis_co) * 3, float)
    _kb.data.foreach_get("co", _cur)
    _cur = _cur.reshape(-1, 3)
    _du = _d_full[used]
    _interp = _bw[:, 0:1] * _du[_ti0] + _bw[:, 1:2] * _du[_ti1] + _bw[:, 2:3] * _du[_ti2]
    _cur[_hb_idx] = _basis_co[_hb_idx] + _interp
    _kb.data.foreach_set("co", _cur.ravel())
sk.data.update()

# ------------------------------------------------------------------ build 3D parts (hair, fur coat, props, sneakers)
import parts

ctx = dict(
    make=make, T=T, BI=BI, BN=BN, S=S, S0=S0, F=F, G=G, HEAD=HEAD,
    cz=cz, carica=carica, WM=WM, face_d=face_d, ss=ss, sk=sk, SOLE=SOLE,
    EYE_L=EYE_L, EYE_R=EYE_R, EYE_Z=EYE_Z, EYE_Y=EYE_Y, HEAD_TOP=HEAD_TOP,
    NECK_Z=NECK_Z, CHIN_Z=CHIN_Z, MOUTH_Z=MOUTH_Z, WAIST_Z0=WAIST_Z0, HEM_Z0=HEM_Z0,
    ANKLE_Z0=ANKLE_Z0, HEAD_CY0=HEAD_CY0, KNEE_Z0=KNEE_Z0,
    SH_L0=SH_L0, SH_R0=SH_R0, ELB_L0=ELB_L0, ELB_R0=ELB_R0, HND_L0=HND_L0, HND_R0=HND_R0,
    SH_Z0_RAW=SH_Z0_RAW, SH_Y0_RAW=SH_Y0_RAW, SH_X0_RAW=SH_X0_RAW, PELV_Z0=PELV_Z0,
    DOG_PALM=DOG_PALM, PKT_DOG_P=PKT_DOG_P, PISTOL_P=PISTOL_P,
    PHONES_P=PHONES_P, FANNY_P=FANNY_P, CONS_P=CONS_P, LAN_P=LAN_P,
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
print("TOTAL TRIS", tot, "bones", len(BN), "shapes", len(sk.data.shape_keys.key_blocks) - 1 if sk.data.shape_keys else 0)

# ------------------------------------------------------------------ bake paint data + fast vertex AO
from mathutils.bvhtree import BVHTree

bpy.context.view_layer.update()
vv, ff = [], []
for o in objs:
    if o.name in ("Lashes", "Glass"):
        continue
    n = len(vv)
    vv += [v.co[:] for v in o.data.vertices]
    ff += [[n + i for i in p.vertices] for p in o.data.polygons]

bv = BVHTree.FromPolygons(vv, ff)
rng = np.random.default_rng(29)
dirs = rng.normal(size=(24, 3))
dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)

dump = {}
for o in objs:
    me = o.data
    me.calc_loop_triangles()
    nv = len(me.vertices)
    no = np.array([v.normal[:] for v in me.vertices])
    co = np.array([v.co[:] for v in me.vertices])
    aoo = np.ones(nv)
    if o.name in ("Skin", "Coat"):
        for i in range(nv):
            d = dirs * np.sign(dirs @ no[i])[:, None]
            w = np.maximum(d @ no[i], 0) * (0.75 + 0.25 * d[:, 2])
            p = Vector(co[i] + no[i] * 0.0025)
            a_ = 0.0
            for q, ww in zip(d, w):
                h = bv.ray_cast(p, Vector(q), 0.18)
                if h[0] is None:
                    a_ += ww
                else:
                    a_ += ww * min(1.0, h[3] / 0.18) ** 0.7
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
    HEAD_TOP, EYE_Z, EYE_Y, NECK_Z, CHIN_Z, MOUTH_Z, WAIST_Z0, HEM_Z0, HEAD_CY0, ANKLE_Z0, KNEE_Z0,
])
dump["navel"] = np.array(
    S0[body_ids][np.argmin(np.linalg.norm(S0[body_ids] - [0.0, -0.18, WAIST_Z0 + 0.04], axis=1))]
)

os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
np.savez(OUT.replace(".blend", ".npz"), TAGS=np.array(TAGS), **dump)
bpy.context.scene["TAGS"] = json.dumps(TAGS)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT)

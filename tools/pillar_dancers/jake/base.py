"""The body: MakeHuman HM08 (CC0) shaped to the user's sheet (shape.py), the 87-bone ChiliRig and its weights. Imported by geo.py.
Blender axes: +X = his left, -Y = the way he faces, +Z up, metres. S0 = shaped body standing on z 0, S = the same after carica() (big head, shoe sole)."""
import numpy as np
import bpy
from mathutils import Vector
import mh, shape, face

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
S0[ut_ids] += [0.0, 0.0005, -0.0010]
S0[lt_ids] += [0.0, 0.0055, -0.0020]
S0[tg_ids] += [0.0, 0.0005, -0.0005]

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
    """What MakeHuman has no slider for: the sheet's face (shape.sculpt) and a head 22% bigger than life, so he reads at game distance."""
    P = shape.sculpt(P.copy(), EYE_L, EYE_R, CHIN_Z, MOUTH_Z, HEAD_TOP)
    hw = ss(NECK_Z - 0.045, NECK_Z + 0.045, P[:, 2])[:, None]
    P = P + hw * (P - NECK_PT) * 0.22
    nk = np.exp(-((P[:, 2] - NECK_Z + 0.01) / 0.05) ** 2) * (np.abs(P[:, 0]) < 0.09)      # the neck keeps up with the head
    P[:, 0] *= 1 + 0.07 * nk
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

# 3. Torso/glute/pec/belly volume bones (matching Jeff v2 secondary volume rig + Jake fatness bone!)
PELV_S = np.array(arm.edit_bones["pelvis"].head)
SP1_S = np.array(arm.edit_bones["spine_01"].head)
SP3_S = np.array(arm.edit_bones["spine_03"].head)
HND_R_S = np.array(arm.edit_bones["hand_r"].head)
MID_R_S = np.array(arm.edit_bones["middle_01_r"].head)
THIGH_L_S = np.array(arm.edit_bones["thigh_l"].head)

xb("chest_up", (0.0, SP3_S[1], SP3_S[2] + 0.08), (0.0, SP3_S[1], SP3_S[2] + 0.16), "spine_03")
BELLY_Z = 0.55 * PELV_S[2] + 0.45 * SP3_S[2] - 0.02
BELLY_Y = SP1_S[1] - 0.045
xb("belly", (0.0, BELLY_Y, BELLY_Z), (0.0, BELLY_Y - 0.11, BELLY_Z), "spine_01")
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

# 5. Dedicated prop bones (the steel pistol on the right front pocket has none: it hangs on the coat)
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
# Transfer smooth front/side belly weights from trunk bones onto the dedicated belly leaf bone
# (only steals from pelvis/spine_01..03 so arms/legs/head never deform when Jake fattens up)
trunk_idx = [BI[n] for n in ("pelvis", "spine_01", "spine_02", "spine_03") if n in BI]
trunk_sum = WM[:, trunk_idx].sum(1)
# Belly center in Blender coords (+X left, -Y front, +Z up)
b_z = float(HEAD["belly"][2])
b_y = float(HEAD["belly"][1])
dz_b = (S[:, 2] - (b_z + 0.02)) / 0.19
dx_b = S[:, 0] / 0.22
# Front-weighted: strongest on belly front (-Y), wraps softly around love handles, fades out on spine back (+Y)
front_b = ss(b_y + 0.14, b_y - 0.08, S[:, 1])
belly_m = np.exp(-(dz_b ** 2 + dx_b ** 2)) * front_b * ss(0.45, 0.85, trunk_sum) * 0.82
belly_m[hm] = 0.0
take = trunk_sum * belly_m
scale_trunk = np.where(trunk_sum > 1e-6, (trunk_sum - take) / np.maximum(trunk_sum, 1e-6), 1.0)
for ti in trunk_idx:
    WM[:, ti] *= scale_trunk
WM[:, BI["belly"]] += take

WM /= np.maximum(WM.sum(1, keepdims=True), 1e-9)



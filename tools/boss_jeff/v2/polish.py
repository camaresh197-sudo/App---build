"""Stage 5: python3 polish.py IN.glb OUT.glb   (numpy, scipy, PIL; after splice.py, or on the installed model before this stage existed)
Repairs from the 2026-12-25 audit (docs/STATE_jeff_audit.md), made on the finished GLB so rig and clips stay as they are:
  teeth   each tooth rigid on one jaw (stray weights dragged the back teeth into fangs)
  mouth   gum strips bridging the jaws removed; the back of the throat dark instead of lip and skin texels
  neck    the skin behind the jaw follows the neck, not the jaw and head (ledge under the ear when the head tips)
  collar  its front put back around the neck, the skin tucked inside it, the hole under it between body and head closed
  corset  the painted corset on his body no longer follows the upper arms; its ruffle and boning ride on it; sequins on the arm are skin
  cape    the upper cape moves with the back under it and sits just clear of it
  wrist   the hand's leftover stub removed or tucked inside the forearm; the skin tone of the hands evened out
  drool   a thin clear strand instead of a solid white rod
  hat     the knocked-forward tip in the hit clips stops short of the glasses
Run it once on a given model: it expects the unrepaired one."""
import io, json, os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as R
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from atlas import RECT, top_t, top_b

raw = open(sys.argv[1], "rb").read(); n_ = struct.unpack("<I", raw[12:16])[0]; G = json.loads(raw[20:20 + n_]); BIN = bytearray(raw[28 + n_:])
assert not G["asset"].get("extras", {}).get("polished"), "this model has already been through polish.py"
DT = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}; NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
def view(i):
    """writable array on the accessor's own bytes"""
    a = G["accessors"][i]; v = G["bufferViews"][a["bufferView"]]; k = NC[a["type"]]; t = DT[a["componentType"]]
    assert v.get("byteStride", k * t().itemsize) == k * t().itemsize and "sparse" not in a
    return np.frombuffer(BIN, t, a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)
def bounds(i):
    a = G["accessors"][i]
    if "min" in a: x = view(i); a["min"], a["max"] = x.min(0).astype(float).tolist(), x.max(0).astype(float).tolist()
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))

N = G["nodes"]; J = G["skins"][0]["joints"]; names = [N[j]["name"] for j in J]; JI = {n: i for i, n in enumerate(names)}; NJ = len(J)
IX = {n["name"]: i for i, n in enumerate(N)}; PAR = {c: i for i, m in enumerate(N) for c in m.get("children", [])}
IBM = view(G["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)

class Prim:
    def __init__(s, mesh, mat):
        m = next(m for m in G["meshes"] if m["name"] == mesh)
        p = next(p for p in m["primitives"] if G["materials"][p["material"]]["name"] == mat); at = p["attributes"]
        s.p, s.ip, s.iw, s.ij = p, at["POSITION"], at["WEIGHTS_0"], at["JOINTS_0"]
        s.P = view(s.ip); s.I = view(p["indices"]).reshape(-1, 3).astype(int); s.U = view(at["TEXCOORD_0"]).astype(float)
        Wv, Jv = view(s.iw), view(s.ij); s.full = {5126: 1.0, 5123: 65535.0, 5121: 255.0}[G["accessors"][s.iw]["componentType"]]
        s.W = np.zeros((len(s.P), NJ))
        for k in range(4): np.add.at(s.W, (np.arange(len(s.P)), Jv[:, k].astype(int)), Wv[:, k] / s.full)
        s.W /= np.maximum(s.W.sum(1, keepdims=True), 1e-9); s.changed = np.zeros(len(s.P), bool)
        _, s.first, s.weld = np.unique(np.round(s.P.astype(float), 4), axis=0, return_index=True, return_inverse=True); s.weld = s.weld.ravel()
    def rect(s, name):
        x0, x1, y0, y1 = RECT[name]; u, v = s.U[:, 0], 1 - s.U[:, 1]; return (u >= x0) & (u <= x1) & (v >= y0) & (v <= y1)
    def pieces(s):
        F = s.weld[s.I]; E = np.vstack([F[:, :2], F[:, 1:]]); n = s.weld.max() + 1
        return connected_components(coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), (n, n)), directed=False)[1][s.weld]
    def col(s, *bones): return sum(s.W[:, JI[b]] for b in bones if b in JI)
    def save(s):
        k = s.changed
        if not k.any(): return
        top = np.argsort(-s.W[k], 1)[:, :4]; w = np.take_along_axis(s.W[k], top, 1); w /= w.sum(1, keepdims=True); top[w == 0] = 0
        if s.full > 1: w = np.round(w * s.full); w[:, 0] += s.full - w.sum(1)
        view(s.iw)[k] = w; view(s.ij)[k] = top

body, cloth, head = Prim("Jeff", "jeff_body"), Prim("Jeff", "jeff_cloth"), Prim("Jeff_face", "jeff_head")
def cols(prefixes): return [i for i, n in enumerate(names) if n.startswith(prefixes)]
def move_weights(q, sel, src, dst, amount):
    """move the share `amount` (per vertex of sel) of bones src onto bone dst"""
    idx = np.where(sel)[0]; take = q.W[np.ix_(idx, src)] * amount[:, None]; q.W[np.ix_(idx, src)] -= take; q.W[idx, JI[dst]] += take.sum(1); q.changed[idx[take.sum(1) > 0]] = True

# ------------------------------------------------------------------ teeth
lab = head.pieces(); teeth = head.rect("teeth"); jaw = JI["jaw"]; n_fix = 0
for c in np.unique(lab[teeth]):
    m = np.where(teeth & (lab == c))[0]; b = jaw if (head.W[m, jaw] > 0.5).sum() > len(m) / 2 else JI["head"]
    n_fix += int((head.W[m, b] < 0.99).sum()); head.W[m] = 0; head.W[m, b] = 1; head.changed[m] = True
print("teeth: stray vertices made rigid", n_fix)
# gum strips that join the upper and lower jaw go; the back of the throat (textured as lips and skin) turns dark, on copies of its vertices
gm = head.rect("gums")[head.I].all(1) & (np.ptp(head.W[:, jaw][head.I], axis=1) > 0.5); head.I = head.I[~gm]
mid = head.P.astype(float)[head.I].mean(1); mouthy = np.logical_or.reduce([head.rect(n) for n in ("teeth", "gums", "tongue", "mouth")])
throat = ~mouthy[head.I].any(1) & (np.abs(mid[:, 0]) < np.where(mid[:, 2] < 0.04, 0.056, 0.045)) & (mid[:, 1] > 1.665) & (mid[:, 1] < 1.755) & (mid[:, 2] > -0.06) & (mid[:, 2] < 0.085)
print("mouth: bridging gum triangles removed", int(gm.sum()), "; throat triangles darkened", int(throat.sum()))

# ------------------------------------------------------------------ neck behind the jaw
inner = head.rect("teeth") | head.rect("gums") | head.rect("tongue") | head.rect("mouth") | head.rect("eye")
x, y, z = head.P.astype(float).T
jw, hw = JI["jaw"], JI["head"]; nk = JI["neck"]
# back and sides of the neck: one long bend from the neck to the skull (the jaw's share there goes with it)
side = ~inner & (z < 0.07) & (y > 1.60) & (y < 1.81); k = (1 - ss(0.0, 0.065, z[side]))[:, None]
idx = np.where(side)[0]; W = head.W[idx]; pool = W[:, jw] + W[:, hw] + W[:, nk]; up = ss(1.645, 1.795, y[idx])
new = W.copy(); new[:, jw] = 0; new[:, hw] = pool * up; new[:, nk] = pool * (1 - up); head.W[idx] = W * (1 - k) + new * k; head.changed[idx] = True
print("neck: vertices reweighted", len(idx))

# ------------------------------------------------------------------ neckerchief: its front columns were built inside the neck
# (build_parts' raycast fell through the gap between head and body there). Put them back on the ring, from the columns that are right.
ban = cloth.rect("bandana"); lab_c = cloth.pieces(); ids, cnt = np.unique(lab_c[ban], return_counts=True); ring = np.where(ban & (lab_c == ids[cnt.argmax()]))[0]
u_, v_ = cloth.U[ring, 0], 1 - cloth.U[ring, 1]; cj = np.round((u_ - u_.min()) / np.ptp(u_) * 36).astype(int) % 36; ck = np.round((v_ - v_.min()) / np.ptp(v_) * 8).astype(int) % 8
a_, t_ = 2 * np.pi * cj / 36, 2 * np.pi * ck / 8
wob = lambda a, t: 0.0025 * np.sin(a * 7 + 3 * np.cos(t)) + 0.002 * np.sin(a * 17 + t)
AX = -0.012                                                                       # the ring's axis (glTF z)
Q = cloth.P[ring].astype(float); r_now = np.hypot(Q[:, 0], Q[:, 2] - AX)
base = r_now - (0.0135 + wob(a_, t_)) * (1 + np.cos(t_)) * 0.8 + 0.004
col = np.array([np.median(base[cj == j]) for j in range(36)])
good = np.array([(np.abs(base[cj == j] - col[j]) < 0.006).all() and col[j] > 0.055 for j in range(36)])
gj = np.where(good)[0]; full_base = np.interp(np.arange(36), gj, col[gj], period=36)
bad = ~good[cj]
R_ = full_base[cj] + (0.0135 + wob(a_, t_)) * (1 + np.cos(t_)) * 0.8 - 0.004
Q[bad] = np.c_[np.sin(a_) * R_, 1.578 - 0.020 * np.cos(a_) + 0.0235 * np.sin(t_), AX + np.cos(a_) * R_][bad]
cloth.P[ring[bad]] = Q[bad]
gi = np.where(~bad)[0]; kd = cKDTree(np.c_[np.sin(a_), np.cos(a_), ck * 10.0][gi]); _, nn = kd.query(np.c_[np.sin(a_), np.cos(a_), ck * 10.0][bad])
cloth.W[ring[bad]] = cloth.W[ring[gi[nn]]]; cloth.changed[ring[bad]] = True; bounds(cloth.ip)
print("neckerchief: columns rebuilt", int((~good).sum()), "of 36")

# ------------------------------------------------------------------ neck skin inside the neckerchief
Z0 = AX; NB = 36
def polar(P): return np.hypot(P[:, 0], P[:, 2] - Z0), ((np.arctan2(P[:, 0], P[:, 2] - Z0) / (2 * np.pi)) % 1) * NB
rr, ra = polar(cloth.P[ring].astype(float)); ry = cloth.P[ring, 1].astype(float)
tab = []
for i in range(NB):
    m = (np.abs((ra - i - 0.5 + NB / 2) % NB - NB / 2) < 1.2)
    tab.append(((rr[m].min() + rr[m].max()) / 2 - 0.002, ry[m].min(), ry[m].max()) if m.any() else None)
assert all(t is not None for t in tab)
tab = np.array(tab)
def at_angle(a, k):
    i = np.floor(a - 0.5).astype(int); f = (a - 0.5) - i; return tab[i % NB, k] * (1 - f) + tab[(i + 1) % NB, k] * f
for q in (body, head):
    P = q.P.astype(float); r, a = polar(P); lim, y0, y1 = at_angle(a, 0), at_angle(a, 1), at_angle(a, 2); yy = P[:, 1]
    over = np.maximum(r - lim, 0); w = ss(-0.012, -0.002, yy - y0) * (1 - ss(0.0, 0.018, yy - y1)) * (1 - ss(0.016, 0.03, over))
    d = over * w; k = d > 1e-5; s = (r[k] - d[k]) / r[k]
    P[k, 0] *= s; P[k, 2] = Z0 + (P[k, 2] - Z0) * s; q.P[k] = P[k]; bounds(q.ip)
    print("collar:", "body" if q is body else "head", "vertices tucked in", int(k.sum()), "most", round(float(d.max()) * 100, 2), "cm")

# the gap between body and head at the front: the body's open edge is raised to the head's, inside the neckerchief
def rim(q):
    F = q.weld[q.I]; E = np.sort(np.vstack([F[:, :2], F[:, 1:], F[:, [2, 0]]]), 1); u, c = np.unique(E, axis=0, return_counts=True)
    return np.isin(q.weld, u[c == 1])
br = rim(body); P = body.P.astype(float); r = np.hypot(P[:, 0], P[:, 2] - AX); ang = np.degrees(np.arctan2(P[:, 0], P[:, 2] - AX))
front = br & (np.abs(ang) < 35) & (P[:, 1] > 1.53) & (P[:, 1] < 1.60) & (r < 0.12)
o = np.argsort(ang[front]); idx = np.where((np.abs(ang) < 35) & (P[:, 1] > 1.51) & (P[:, 1] < 1.60) & (r < 0.12))[0]
top = np.interp(ang[idx], ang[front][o], P[front, 1][o]); lift = np.maximum(1.586 - top, 0) * (1 - ss(0.0, 0.03, top - P[idx, 1])) * (1 - ss(22, 35, np.abs(ang[idx])))
up = lift > 1e-4; idx, lift = idx[up], lift[up]; P[idx, 1] += lift
inner = np.interp(ang[idx] % 360, np.arange(36) * 10, full_base, period=360) - 0.006                  # the tube's inside face
pull = np.minimum(r[idx], inner + (r[idx] - inner) * (1 - ss(0.0, 0.012, lift))) / np.maximum(r[idx], 1e-6); P[idx, 0] *= pull; P[idx, 2] = AX + (P[idx, 2] - AX) * pull
body.P[idx] = P[idx]; bounds(body.ip)
hd, hj = cKDTree(head.P.astype(float)).query(P[idx]); body.W[idx[hd < 0.02]] = head.W[hj[hd < 0.02]]; body.changed[idx[hd < 0.02]] = True
print("neck: front of the body raised to the head,", len(idx), "vertices, most", round(float(lift.max(initial=0)) * 100, 1), "cm")

# ------------------------------------------------------------------ the painted corset stays on the torso
def albedo(mat):
    tex = G["materials"][mat]["pbrMetallicRoughness"]["baseColorTexture"]["index"]; img = G["textures"][tex]["source"]
    v = G["bufferViews"][G["images"][img]["bufferView"]]; o = v.get("byteOffset", 0)
    return img, np.asarray(Image.open(io.BytesIO(bytes(BIN[o:o + v["byteLength"]]))).convert("RGB"), float)
_, alb = albedo(body.p["material"]); H_, W_ = alb.shape[:2]
px = alb[np.clip((body.U[:, 1] * H_).astype(int), 0, H_ - 1), np.clip((body.U[:, 0] * W_).astype(int), 0, W_ - 1)]
x, y, z = body.P.astype(float).T
tt = np.array([top_t(a_, -c) for a_, c in zip(x, z)]); tb = np.array([top_b(a_, -c) for a_, c in zip(x, z)])
pink = (px[:, 0] > 90) & (px[:, 1] < px[:, 0] * 0.55) & (px[:, 2] > px[:, 1] * 1.15)
ARM = cols(("upperarm", "forearm"))
arm0 = body.W[:, ARM].sum(1)                                                     # how much each vertex followed the arm, before any change
band = (y > tb - 0.01) & (y < tt + 0.008) & (np.abs(x) < 0.27) & pink & ~body.rect("hands")
on_arm = band & (arm0 >= 0.45) & (np.abs(x) > 0.17)                              # sequins painted onto the upper arm: they become skin
corset = band & ~on_arm
def to_torso(q, sel, amount):
    idx = np.where(sel)[0]
    for s_ in "LR":
        a_ = [i for i in ARM if names[i].endswith("." + s_)]; take = q.W[np.ix_(idx, a_)] * amount[:, None]; got = take.sum(1)
        q.W[np.ix_(idx, a_)] -= take; q.W[idx, JI["chest_up"]] += got * 0.75; q.W[idx, JI["shoulder." + s_]] += got * 0.25; q.changed[idx[got > 0]] = True
ctree = cKDTree(body.P[corset].astype(float))
near = ~corset & (y > 1.15) & (y < 1.52) & (np.abs(x) < 0.26) & ~body.rect("hands")
dist, _ = ctree.query(body.P[near].astype(float)); idx_near = np.where(near)[0][dist < 0.06]; dist = dist[dist < 0.06]
m = np.zeros(len(x), bool); m[idx_near] = True
to_torso(body, m, 1 - ss(0.0, 0.06, dist))
to_torso(body, corset, np.ones(int(corset.sum())))
print("corset: body vertices", int(corset.sum()), "+ softened beside it", len(idx_near))
# cloth lying on the corset (ruffle, boning, lacing) stays on the torso too, and rides on the skin under it
is_cape = (cloth.col(*[n for n in names if n.startswith(("cape.", "wing."))]) > 0.05) | cloth.rect("cape")
cx, cy, cz = cloth.P.astype(float).T
deco = ~is_cape & (cy > 1.17) & (cy < 1.47) & (np.abs(cx) < 0.27) & (cloth.W[:, ARM].sum(1) < 0.9) & (cloth.col("pendant", "fringe.F", "fringe.B", "fringe.L", "fringe.R") < 0.05)
to_torso(cloth, deco, np.ones(int(deco.sum())))
d, j = ctree.query(cloth.P[deco].astype(float)); hit = np.where(deco)[0][d < 0.022]
cloth.W[hit] = body.W[np.where(corset)[0][j[d < 0.022]]]; cloth.changed[hit] = True
print("corset: cloth vertices on the torso", int(deco.sum()), "of them riding on the skin", len(hit))

# ------------------------------------------------------------------ cape
sheet = cloth.rect("cape") & is_cape
skinny = lambda q: (q.P[:, 1] > 0.95) & (q.P[:, 1] < 1.52) & (q.P[:, 2] < 0.02) & (np.abs(q.P[:, 0]) < 0.3) & (q.W[:, ARM].sum(1) < 0.5)
tb_, tc_ = skinny(body), skinny(cloth) & ~is_cape
torso_P = np.vstack([body.P[tb_], cloth.P[tc_]]).astype(float); torso_W = np.vstack([body.W[tb_], cloth.W[tc_]])
for s in "LR":
    for i in ARM:
        if names[i].endswith("." + s): torso_W[:, JI["chest_up"]] += torso_W[:, i]; torso_W[:, i] = 0
P = cloth.P.astype(float)
# 1. push clear of the back
flat = cKDTree(torso_P[:, :2]); SP = P[sheet]; need = np.zeros(len(SP))
for i, (vx, vy, vz) in enumerate(SP):
    nb = flat.query_ball_point((vx, vy), 0.035)
    if nb and vy > 1.0: need[i] = max(0.0, vz - (torso_P[nb, 2].min() - 0.016))
st = cKDTree(SP[:, :2]); spread = np.array([need[st.query_ball_point((vx, vy), 0.05)].max() for vx, vy, _ in SP])
spread = np.array([spread[st.query_ball_point((vx, vy), 0.05)].mean() for vx, vy, _ in SP])
ci = np.where(is_cape)[0]; dd, jj = st.query(P[ci, :2], 6); wt = 1 / (dd + 0.004); push = (spread[jj] * wt).sum(1) / wt.sum(1)
cloth.P[ci, 2] -= push.astype(np.float32); bounds(cloth.ip)
# 2. the upper cape moves with the back under it
tt_ = cKDTree(torso_P); d, j = tt_.query(P[ci], 8); wt = 1 / (d + 0.02); under = (torso_W[j] * wt[..., None]).sum(1) / wt.sum(1)[:, None]
# the hand-over to the back is one long ramp up the cape, the same across its width, so no shelf or edge fold appears
h = ss(1.02, 1.20, P[ci, 1]); a = ss(1.00, 1.38, P[ci, 1]); new_W = cloth.W[ci] * (1 - a)[:, None] + under * a[:, None]
for s_ in "LR":                                                                   # the upper cape never follows an arm: no folds at its edge
    for i in ARM:
        if names[i].endswith("." + s_): got = new_W[:, i] * h; new_W[:, i] -= got; new_W[:, JI["chest_up"]] += got
base_W = np.zeros((len(SP), NJ)); base_W[np.searchsorted(np.where(sheet)[0], ci[sheet[ci]])] = new_W[sheet[ci]]
base_W = np.array([base_W[st.query_ball_point(q_, 0.06)].mean(0) for q_ in SP[:, :2]])
dd, jj = st.query(P[ci, :2], 6); wt = 1 / (dd + 0.004); smooth = (base_W[jj] * wt[..., None]).sum(1) / wt.sum(1)[:, None]
cloth.W[ci] = new_W * (1 - h)[:, None] + smooth * h[:, None]; cloth.changed[ci] = True
print("cape: pushed up to", round(float(push.max()) * 100, 1), "cm; vertices following the back", int((a > 0.5).sum()))

# ------------------------------------------------------------------ wrist stub inside the forearm
def bone_pos(b): k = JI[b]; return np.linalg.inv(IBM[k])[:3, 3]
hand = body.rect("hands"); P = body.P.astype(float)
for s, sx in (("L", 1), ("R", -1)):
    el, wr = bone_pos("forearm." + s), bone_pos("hand." + s); ax = wr - el; L = np.linalg.norm(ax); ax /= L
    u = np.cross(ax, [0, 0, 1.0]); u /= np.linalg.norm(u); v = np.cross(ax, u)
    def cyl(Q):
        t = (Q - el) @ ax; o = Q - el - np.outer(t, ax); return t - L, np.linalg.norm(o, axis=1), np.arctan2(o @ v, o @ u), o
    t, r, th, o = cyl(P); side = (P[:, 0] * sx > 0.3) & (r < 0.08)
    arm = side & ~hand & (t > -0.09) & (t < 0.012); feat = lambda t_, th_: np.c_[t_, 0.028 * np.cos(th_), 0.028 * np.sin(th_)]
    at = cKDTree(feat(t[arm], th[arm])); k = np.where(side & hand & (t < 0.022))[0]
    _, jj = at.query(feat(t[k], th[k]), 3); target = r[arm][jj].mean(1) - 0.0012
    w = 1 - ss(-0.004, 0.022, t[k]); nr = r[k] - np.maximum(r[k] - target, 0) * w
    P[k] -= o[k] * (1 - nr / np.maximum(r[k], 1e-6))[:, None]; body.P[k] = P[k]
    I = body.I; gone = (hand & side)[I].all(1) & (t[I].mean(1) < -0.022); body.I = I[~gone]
    print("wrist", s, "stub triangles removed", int(gone.sum()))
    print("wrist", s, "hand vertices tucked in", int((r[k] - nr > 1e-4).sum()), "most", round(float((r[k] - nr).max()) * 100, 2), "cm")
bounds(body.ip)
ia = body.p["indices"]; view(ia)[:len(body.I) * 3] = body.I.reshape(-1, 1); G["accessors"][ia]["count"] = len(body.I) * 3

# the gold bangle slides down to cover the join of hand and forearm
pc = cloth.pieces()
for s_, sx in (("L", 1), ("R", -1)):
    el, wr = bone_pos("forearm." + s_), bone_pos("hand." + s_); ax = wr - el; L = np.linalg.norm(ax); ax /= L
    Q = cloth.P.astype(float); t = (Q - el) @ ax - L; r = np.linalg.norm(Q - el - np.outer(t + L, ax), axis=1); n_moved = 0
    for c in np.unique(pc[(Q[:, 0] * sx > 0.45) & (np.abs(t) < 0.05) & (r < 0.06)]):
        k = pc == c
        if t[k].min() > -0.05 and t[k].max() < 0.01 and r[k].max() < 0.06: o_ = Q[k] - el - np.outer(t[k] + L, ax); cloth.P[k] += (ax * 0.021 + o_ * 0.05).astype(np.float32); n_moved += int(k.sum())
    print("wrist", s_, "bangle vertices slid", n_moved)
bounds(cloth.ip)

# ------------------------------------------------------------------ one skin tone from forearm to fingers
def along(s_):
    el, wr = bone_pos("forearm." + s_), bone_pos("hand." + s_); ax = (wr - el) / np.linalg.norm(wr - el); return (P - el) @ ax - np.linalg.norm(wr - el), np.linalg.norm(P - wr, axis=1)
img_i, alb = albedo(body.p["material"]); H_, W_ = alb.shape[:2]; mid = np.zeros(len(P), bool); zone = np.zeros(len(P))
for s_ in "LR":
    t, far = along(s_); side = ~hand & (np.abs(P[:, 0]) > 0.3) & (P[:, 0] * (1 if s_ == "L" else -1) > 0)
    mid |= side & (t > -0.20) & (t < -0.11); zone = np.maximum(zone, side * ss(-0.11, -0.075, t) * (far < 0.15))
tone = np.median(alb[(body.U[mid, 1] * H_).astype(int) % H_, (body.U[mid, 0] * W_).astype(int) % W_], axis=0)
# the end of the forearm was darkened by shadow baked from the hand's stub inside it: lift it back to the arm's tone
def paint(shape):
    im = Image.new("L", (shape[1], shape[0]), 0); d = ImageDraw.Draw(im)
    for tri in body.I:
        w = zone[tri].mean()
        if w > 0.02: d.polygon([(body.U[i, 0] * shape[1], body.U[i, 1] * shape[0]) for i in tri], fill=int(w * 255), outline=int(w * 255))
    return gaussian_filter(np.asarray(im.filter(ImageFilter.MaxFilter(5)), float) / 255, 2)[..., None]
# sequins on the upper arm become skin, cut texel by texel where the arm takes over, so the edge stays clean
sk_ = ~hand & (arm0 > 0.6) & (P[:, 1] > 1.25) & (P[:, 1] < 1.45) & ~pink
tone_up = np.median(alb[(body.U[sk_, 1] * H_).astype(int) % H_, (body.U[sk_, 0] * W_).astype(int) % W_], axis=0)
over = np.zeros((H_, W_)); uv = body.U * (W_, H_)
for tri in body.I:
    q_ = P[tri]
    w_ = arm0[tri]
    if not (w_.max() > 0.43 and np.abs(q_[:, 0]).max() > 0.17 and np.abs(q_[:, 0]).min() < 0.30 and q_[:, 1].max() > 1.20 and q_[:, 1].min() < 1.47) or hand[tri].any(): continue
    a0, a1, a2 = uv[tri]; m_ = np.array([a1 - a0, a2 - a0]).T
    if abs(np.linalg.det(m_)) < 1e-9: continue
    x0, y0 = np.floor(uv[tri].min(0)).astype(int) - 2; x1, y1 = np.ceil(uv[tri].max(0)).astype(int) + 2
    gx, gy = np.meshgrid(np.arange(max(x0, 0), min(x1, W_)), np.arange(max(y0, 0), min(y1, H_)))
    l1, l2 = np.linalg.solve(m_, np.stack([gx.ravel() + 0.5 - a0[0], gy.ravel() + 0.5 - a0[1]])); l0 = 1 - l1 - l2
    ins = (l0 > -0.12) & (l1 > -0.12) & (l2 > -0.12); wa = l0 * w_[0] + l1 * w_[1] + l2 * w_[2]
    over[gy.ravel()[ins], gx.ravel()[ins]] = np.maximum(over[gy.ravel()[ins], gx.ravel()[ins]], ss(0.43, 0.47, wa[ins]))
over *= (alb[..., 0] > 90) & (alb[..., 1] < alb[..., 0] * 0.62)                                   # only where sequins are
a_ = gaussian_filter(np.asarray(Image.fromarray((over * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)), float) / 255, 1)[..., None]
alb = alb * (1 - a_) + tone_up * a_
m_ = paint(alb.shape); gain = np.clip(tone / np.maximum(gaussian_filter(alb, (6, 6, 0)), 1), 0.9, 1.8); alb = alb * (1 + (gain - 1) * m_)
x0, x1, y0, y1 = RECT["hands"]; bx = (int(x0 * W_) - 4, int(np.ceil(x1 * W_)) + 4, int((1 - y1) * H_) - 4, int(np.ceil((1 - y0) * H_)) + 4)
wrist_t = np.zeros(len(P), bool)
for s in "LR":
    el, wr = bone_pos("forearm." + s), bone_pos("hand." + s); ax = (wr - el) / np.linalg.norm(wr - el); t = (P - el) @ ax - np.linalg.norm(wr - el)
    wrist_t |= ~hand & (t > -0.09) & (t < 0.0) & (np.linalg.norm(P - wr, axis=1) < 0.11)
tone = np.median(alb[(body.U[wrist_t, 1] * H_).astype(int) % H_, (body.U[wrist_t, 0] * W_).astype(int) % W_], axis=0)
tile = alb[bx[2]:bx[3], bx[0]:bx[1]]; lum = tile @ [0.3, 0.55, 0.15]
fine = (lum - gaussian_filter(lum, 3.0)) / max(float(tone @ [0.3, 0.55, 0.15]), 1.0)
broad = gaussian_filter(tile, (14, 14, 0)); broad /= np.maximum(np.median(broad, axis=(0, 1)), 1)
alb[bx[2]:bx[3], bx[0]:bx[1]] = np.clip(tone * (0.85 + 0.15 * np.clip(broad, 0.9, 1.1)) * (1 + 0.5 * np.clip(fine, -0.06, 0.06))[..., None], 0, 255)
new_images = {}
def png(a):
    f = io.BytesIO(); Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(f, "PNG", optimize=True); return f.getvalue()
new_images[img_i] = png(alb); print("hands: tone", tone.round().astype(int).tolist())
mat = G["materials"][body.p["material"]]
for key, calm in (("normalTexture", (128, 128, 255)), ("metallicRoughnessTexture", None)):
    t = mat.get(key) or mat.get("pbrMetallicRoughness", {}).get(key)
    if t is None: continue
    i = G["textures"][t["index"]]["source"]; v = G["bufferViews"][G["images"][i]["bufferView"]]; o = v.get("byteOffset", 0)
    a = np.asarray(Image.open(io.BytesIO(bytes(BIN[o:o + v["byteLength"]]))).convert("RGB"), float).copy(); h, w = a.shape[:2]
    sl = (slice(int((1 - y1) * h) - 2, int(np.ceil((1 - y0) * h)) + 2), slice(int(x0 * w) - 2, int(np.ceil(x1 * w)) + 2))
    part = a[sl]; flatv = np.array(calm, float) if calm else np.median(part, axis=(0, 1))
    a[sl] = flatv + (gaussian_filter(part, (1.0, 1.0, 0)) - flatv) * 0.35
    if not calm: m_ = paint(a.shape); a[..., 0] = a[..., 0] + (255 - a[..., 0]) * m_[..., 0] * 0.8          # red = baked shadow
    am = np.asarray(Image.fromarray((a_[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).resize((w, h), Image.BILINEAR), float)[..., None] / 255
    skin_v = np.array(calm, float) if calm else np.median(a[(body.U[sk_, 1] * h).astype(int) % h, (body.U[sk_, 0] * w).astype(int) % w], axis=0)
    a = a * (1 - am) + skin_v * am                                                               # no sequin bumps or gloss on the arm
    new_images[i] = png(a)

# ------------------------------------------------------------------ drool
dr = Prim("Jeff_drool", "jeff_drool"); ti = dr.p["targets"][0]["POSITION"]
base = dr.P.astype(float); full = base + view(ti); lab_d = dr.pieces()
for c in np.unique(lab_d):
    k = lab_d == c; Q = full[k]; m = Q.mean(0); U_, S_, Vt = np.linalg.svd(Q - m, full_matrices=False)
    if S_[0] > 2.0 * S_[1]:                                                            # a strand: thin it about its own line
        along = np.outer((Q - m) @ Vt[0], Vt[0]); full[k] = m + along + (Q - m - along) * 0.45
    else: full[k] = m + (Q - m) * 0.75                                                 # the drop
view(ti)[:] = (full - base).astype(np.float32); bounds(ti)
dm = G["materials"][dr.p["material"]]; pbr = dm.setdefault("pbrMetallicRoughness", {})
pbr["baseColorFactor"] = [0.72, 0.88, 1.0, 0.72]; pbr["roughnessFactor"] = 0.05; pbr["metallicFactor"] = 0.0; dm["alphaMode"] = "BLEND"
print("drool: strand thinned and made clear")

# ------------------------------------------------------------------ hat stops short of the glasses
def quat(i): return N[i].get("rotation", [0, 0, 0, 1])
def acc_f(i): return view(i).astype(float)
def fk(pose):
    M = {}
    def walk(i, P_):
        nd = N[i]; p = pose.get(i, {}); m = np.eye(4)
        m[:3, :3] = R.from_quat(p.get("rotation", quat(i))).as_matrix(); m[:3, 3] = p.get("translation", nd.get("translation", [0, 0, 0]))
        M[i] = P_ @ m
        for c in nd.get("children", []): walk(c, M[i])
    for i in range(len(N)):
        if i not in PAR: walk(i, np.eye(4))
    return M
def skinned(M, q, sel):
    S = np.stack([M[j] for j in J]) @ IBM; Ph = np.c_[q.P[sel].astype(float), np.ones(sel.sum())]
    return sum(q.W[sel][:, k, None] * (Ph @ S[k][:3].T) for k in np.where(q.W[sel].sum(0) > 0)[0])
lens = Prim("Jeff", "jeff_lens")
hat = cloth.col("hat") > 0.5; sh_l = lens.col("shades") > 0.5; sh_c = cloth.col("shades") > 0.5
hi = IX["hat"]; rest = R.from_quat(quat(hi)); done = {}
for an in G["animations"]:
    ch = next((c for c in an["channels"] if c["target"]["node"] == hi and c["target"]["path"] == "rotation"), None)
    if ch is None: continue
    out = an["samplers"][ch["sampler"]]["output"]
    tracks = [(c["target"]["node"], c["target"]["path"], acc_f(an["samplers"][c["sampler"]]["input"]).ravel(), acc_f(an["samplers"][c["sampler"]]["output"])) for c in an["channels"] if c["target"]["path"] != "weights"]
    dur = max(t[-1] for _, _, t, _ in tracks); ts = np.arange(0, dur + 1e-6, 1 / 15)
    def pose_at(t_):
        p = {}
        for node, path, t, v in tracks: p.setdefault(node, {})[path] = v[min(np.searchsorted(t, t_ + 1e-6, "right") - 1, len(t) - 1)]
        return p
    def gap(t_, s):
        p = pose_at(t_); q_ = R.from_quat(p[hi]["rotation"]); p[hi]["rotation"] = (rest * R.from_rotvec((rest.inv() * q_).as_rotvec() * s)).as_quat()
        M = fk(p); return cKDTree(skinned(M, cloth, hat)).query(np.vstack([skinned(M, lens, sh_l), skinned(M, cloth, sh_c)]))[0].min()
    tipped = [t_ for t_ in ts if (rest.inv() * R.from_quat(pose_at(t_)[hi]["rotation"])).magnitude() > 0.25]
    bad = [t_ for t_ in tipped if gap(t_, 1.0) < 0.012]
    if not bad or out in done: continue
    s = 1.0
    while s > 0.2 and min(gap(t_, s) for t_ in bad) < 0.012: s -= 0.05
    closest = min(gap(t_, s) for t_ in tipped)
    Q = R.from_quat(view(out).astype(float)); view(out)[:] = (rest * R.from_rotvec((rest.inv() * Q).as_rotvec() * s)).as_quat().astype(np.float32); done[out] = s
    print(f"hat: {an['name']} tip scaled to {s:.2f}, closest gap now {closest * 100:.1f} cm")

for q in (body, cloth, head): q.save()

# ------------------------------------------------------------------ write
out_bin = bytearray(); img_views = {G["images"][i]["bufferView"]: d for i, d in new_images.items()}
# the throat gets its own copies of its vertices, pointed at the dark of the mouth (every attribute and shape grows by the same rows)
src = np.unique(head.I[throat]); n0 = len(head.P); I_ = head.I.copy(); I_[throat] = n0 + np.searchsorted(src, head.I[throat])
def put(data):
    img_views[len(G["bufferViews"])] = data; G["bufferViews"].append(dict(buffer=0, byteLength=0)); return len(G["bufferViews"]) - 1
def grow(i, key):
    A = G["accessors"][i]
    if "sparse" in A:                                                                   # a face shape: copy the rows the copied vertices have
        sp = A["sparse"]; c = sp["count"]; k = NC[A["type"]]
        def read(ref, t, m): v = G["bufferViews"][ref["bufferView"]]; return np.frombuffer(bytes(BIN), t, m, v.get("byteOffset", 0) + ref.get("byteOffset", 0))
        ix = read(sp["indices"], DT[sp["indices"]["componentType"]], c); val = read(sp["values"], DT[A["componentType"]], c * k).reshape(-1, k)
        _, new_at, old_at = np.intersect1d(src, ix, return_indices=True); nix = np.concatenate([ix.astype(np.uint32), (n0 + new_at).astype(np.uint32)])
        A["sparse"] = dict(count=len(nix), indices=dict(bufferView=put(nix.tobytes()), componentType=5125), values=dict(bufferView=put(np.concatenate([val, val[old_at]]).tobytes())))
        A["count"] = n0 + len(src); return
    a = view(i); more = a[src].copy()
    if key == "TEXCOORD_0": more[:] = (0.25, 0.875)
    A["count"] = len(a) + len(more); A.pop("byteOffset", None); A["bufferView"] = put(np.concatenate([a, more]).tobytes())
for attrs in [head.p["attributes"]] + head.p.get("targets", []):
    for key, i in attrs.items(): grow(i, key)
ia = head.p["indices"]; assert I_.max() < np.iinfo(view(ia).dtype).max; view(ia)[:I_.size] = I_.reshape(-1, 1); G["accessors"][ia]["count"] = I_.size
used = {im.get("bufferView") for im in G["images"]} | {a.get("bufferView") for a in G["accessors"]} | {a["sparse"][part]["bufferView"] for a in G["accessors"] if "sparse" in a for part in ("indices", "values")}
img_views.update({k: b"\0\0\0\0" for k in range(len(G["bufferViews"])) if k not in used})                 # views replaced above are left empty
for k, v in enumerate(G["bufferViews"]):
    o = v.get("byteOffset", 0); d = img_views.get(k, bytes(BIN[o:o + v["byteLength"]]))
    while len(out_bin) % 4: out_bin.append(0)
    v["byteOffset"], v["byteLength"] = len(out_bin), len(d); out_bin.extend(d)
out_bin.extend(b"\0" * (-len(out_bin) % 4)); G["buffers"] = [dict(byteLength=len(out_bin))]; G["asset"].setdefault("extras", {})["polished"] = True
j = json.dumps(G, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4)
open(sys.argv[2], "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(out_bin)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(out_bin), b"BIN\0") + bytes(out_bin))
print("GLB", round((28 + len(j) + len(out_bin)) / 1e6, 2), "MB")

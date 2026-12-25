"""Read-only audit of a skinned GLB: inventory, mesh health, UVs, weights, morphs, every clip skinned. usage: audit.py MODEL.glb OUTDIR"""
import io, json, struct, sys
from collections import defaultdict
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as R
from PIL import Image

path, out = sys.argv[1], sys.argv[2]
d = open(path, "rb").read(); n = struct.unpack("<I", d[12:16])[0]; G = json.loads(d[20:20 + n]); B = d[28 + n:]
DT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
def read(bvi, off, ct, count, nc):
    v = G["bufferViews"][bvi]; dt = DT[ct]; size = dt().itemsize * nc; stride = v.get("byteStride", size); o = v.get("byteOffset", 0) + off
    if count == 0: return np.zeros((0, nc), dt)
    raw = np.frombuffer(B, np.uint8, stride * (count - 1) + size, o)
    idx = (np.arange(count)[:, None] * stride + np.arange(size)[None]).ravel()
    return raw[idx].view(dt).reshape(count, nc)
def acc(i):
    a = G["accessors"][i]; nc = NC[a["type"]]; c = a["count"]
    x = read(a["bufferView"], a.get("byteOffset", 0), a["componentType"], c, nc).copy() if "bufferView" in a else np.zeros((c, nc), DT[a["componentType"]])
    if "sparse" in a:
        s = a["sparse"]; ii = read(s["indices"]["bufferView"], s["indices"].get("byteOffset", 0), s["indices"]["componentType"], s["count"], 1).ravel()
        x[ii] = read(s["values"]["bufferView"], s["values"].get("byteOffset", 0), a["componentType"], s["count"], nc)
    if a.get("normalized"): x = x.astype(np.float64) / np.iinfo(DT[a["componentType"]]).max
    return x

N = G["nodes"]; PAR = {c: i for i, m in enumerate(N) for c in m.get("children", [])}
SK = G["skins"][0]; J = SK["joints"]; names = [N[j]["name"] for j in J]
IBM = acc(SK["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
ORD = []
def walk(i):
    ORD.append(i)
    for c in N[i].get("children", []): walk(c)
for i in range(len(N)):
    if i not in PAR: walk(i)

print("=== INVENTORY")
print(f"file {len(d)/1e6:.1f} MB, nodes {len(N)}, joints {len(J)}, clips {len(G['animations'])}")
prims = []
for mi, m in enumerate(G["meshes"]):
    tn = (m.get("extras") or {}).get("targetNames", [])
    for p in m["primitives"]:
        at = p["attributes"]
        P = acc(at["POSITION"]).astype(float); I = acc(p["indices"]).ravel().astype(np.int64).reshape(-1, 3)
        q = dict(mesh=m.get("name"), mat=G["materials"][p["material"]], P=P, I=I,
                 N=acc(at["NORMAL"]).astype(float), UV=acc(at["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in at else None,
                 Jn=acc(at["JOINTS_0"]).astype(int), W=acc(at["WEIGHTS_0"]).astype(float), attrs=sorted(at),
                 T=[(tn[k] if k < len(tn) else str(k), acc(t["POSITION"]).astype(float)) for k, t in enumerate(p.get("targets", []))])
        prims.append(q)
tot = sum(len(q["I"]) for q in prims)
for q in prims:
    q["id"] = f"{q['mesh']}/{q['mat']['name']}"
    mm = q["mat"]; print(f"{q['id']:34s} tris {len(q['I']):6d} verts {len(q['P']):6d} alpha {mm.get('alphaMode','OPAQUE')} 2sided {mm.get('doubleSided',False)} shapes {len(q['T'])} attrs {q['attrs']}")
print("TOTAL tris", tot, "verts", sum(len(q["P"]) for q in prims))
texbytes = 0
for i, im in enumerate(G["images"]):
    v = G["bufferViews"][im["bufferView"]]; raw = B[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
    pic = Image.open(io.BytesIO(raw)); pic.save(f"{out}/tex_{im.get('name', i)}.png")
    texbytes += pic.width * pic.height
    print(f"image {im.get('name')}: {pic.width}x{pic.height} {pic.mode} {len(raw)/1e3:.0f} kB")
print(f"texture pixels {texbytes/1e6:.1f} M")
allP = np.vstack([q["P"] for q in prims]); print("bounds min", allP.min(0).round(3), "max", allP.max(0).round(3))

print("\n=== MESH HEALTH (welded at 0.1 mm)")
for q in prims:
    P, I = q["P"], q["I"]
    key = np.round(P / 1e-4).astype(np.int64); _, w = np.unique(key, axis=0, return_inverse=True); w = w.ravel()
    F = w[I]; nv = w.max() + 1
    fn = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]); area = np.linalg.norm(fn, axis=1) / 2
    degen = int(((F[:, 0] == F[:, 1]) | (F[:, 1] == F[:, 2]) | (F[:, 0] == F[:, 2]) | (area < 1e-10)).sum())
    good = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2]); Fg = F[good]
    dup = len(Fg) - len(np.unique(np.sort(Fg, 1), axis=0))
    E = np.vstack([Fg[:, [0, 1]], Fg[:, [1, 2]], Fg[:, [2, 0]]]); Es = np.sort(E, 1)
    u, inv, cnt = np.unique(Es, axis=0, return_inverse=True, return_counts=True)
    bound = int((cnt == 1).sum()); nonman = int((cnt > 2).sum())
    # same-direction shared edge = neighbouring faces wound against each other
    fwd = np.zeros(len(u)); np.add.at(fwd, inv.ravel(), np.where(E[:, 0] < E[:, 1], 1, -1)); flipped = int(((cnt == 2) & (np.abs(fwd) == 2)).sum())
    g = coo_matrix((np.ones(len(u)), (u[:, 0], u[:, 1])), (nv, nv)); _, lab = connected_components(g, directed=False)
    used = np.unique(Fg); comps = np.unique(lab[used])
    flab = lab[Fg[:, 0]]; sizes = np.bincount(flab, minlength=lab.max() + 1)[comps]
    Pw = np.zeros((nv, 3)); Pw[w] = P
    vol = np.bincount(flab, weights=np.einsum("ij,ij->i", Pw[Fg[:, 0]], np.cross(Pw[Fg[:, 1]], Pw[Fg[:, 2]])) / 6, minlength=lab.max() + 1)
    opn = np.zeros(lab.max() + 1, bool); opn[lab[u[cnt != 2][:, 0]]] = True
    inside_out = [int(c) for c in comps if not opn[c] and vol[c] < -1e-9]
    fnn = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-20)
    vn = q["N"][I].mean(1); vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    bad_n = int(((np.einsum("ij,ij->i", fnn, vn) < -0.2) & (area > 1e-8)).sum())
    zero_n = int((np.linalg.norm(q["N"], axis=1) < 0.5).sum())
    print(f"{q['id']:34s} degenerate {degen} dup_faces {dup} open_edges {bound} nonmanifold {nonman} wind_conflicts {flipped} pieces {len(comps)} (under 12 tris: {int((sizes<12).sum())}) inside_out_pieces {len(inside_out)} faces_vs_normals {bad_n} zero_normals {zero_n}")
    q["weld"] = w; q["lab"] = lab

print("\n=== UV")
for q in prims:
    if q["UV"] is None: print(q["id"], "no UV"); continue
    U, I, P = q["UV"], q["I"], q["P"]
    a3 = np.linalg.norm(np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]), axis=1) / 2
    e1, e2 = U[I[:, 1]] - U[I[:, 0]], U[I[:, 2]] - U[I[:, 0]]; a2 = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2
    ti = q["mat"].get("pbrMetallicRoughness", {}).get("baseColorTexture", {}).get("index")
    px = None
    if ti is not None:
        v = G["bufferViews"][G["images"][G["textures"][ti]["source"]]["bufferView"]]; px = Image.open(io.BytesIO(B[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])).width
    dens = np.sqrt(a2 / np.maximum(a3, 1e-12)) * (px or 0)     # texels per metre
    big = a3 > 2e-6
    pc = np.percentile(dens[big], [5, 50, 95]).round(0) if big.any() else None
    outside = int(((U < -0.001) | (U > 1.001)).any(1).sum())
    print(f"{q['id']:34s} tex {px} outside01 {outside} zero_uv_tris(>2mm2) {int((big & (a2 < 1e-9)).sum())} texels/m p5/50/95 {pc} uv_area_used {a2.sum():.2f}")

print("\n=== WEIGHTS / MORPHS")
used_bones = defaultdict(int)
for q in prims:
    s = q["W"].sum(1)
    for k in range(4):
        for j in np.unique(q["Jn"][:, k]):
            used_bones[j] += int(((q["Jn"][:, k] == j) & (q["W"][:, k] > 0.01)).sum())
    print(f"{q['id']:34s} unweighted {int((s < 0.01).sum())} sum!=1 {int((np.abs(s - 1) > 0.02).sum())} 4-influence {int(((q['W'] > 0.001).sum(1) == 4).sum())}")
    for nm, D in q["T"]:
        m = np.linalg.norm(D, axis=1); print(f"    shape {nm:18s} moves {int((m > 2e-4).sum()):6d} verts, max {m.max()*100:5.2f} cm")
print("bones with no vertex weighted:", [names[j] for j in range(len(J)) if used_bones[j] == 0])

# ---------------------------------------------------------------- animation
P0 = allP
W0 = np.vstack([q["W"] for q in prims]); J0 = np.vstack([q["Jn"] for q in prims]); W0 = W0 / np.maximum(W0.sum(1, keepdims=True), 1e-9)
offs = np.cumsum([0] + [len(q["P"]) for q in prims])
I0 = np.vstack([q["I"] + offs[k] for k, q in enumerate(prims)])
E0 = np.unique(np.sort(np.vstack([I0[:, [0, 1]], I0[:, [1, 2]], I0[:, [2, 0]]]), 1), axis=0)
L0 = np.linalg.norm(P0[E0[:, 0]] - P0[E0[:, 1]], axis=1)
Ph = np.c_[P0, np.ones(len(P0))]
dom = J0[np.arange(len(J0)), W0.argmax(1)]
def fk(pose):
    M = [None] * len(N)
    for i in ORD:
        nd = N[i]; t, r, s = pose.get(i, {}).get("translation", nd.get("translation", [0, 0, 0])), pose.get(i, {}).get("rotation", nd.get("rotation", [0, 0, 0, 1])), pose.get(i, {}).get("scale", nd.get("scale", [1, 1, 1]))
        m = np.eye(4); m[:3, :3] = R.from_quat(r).as_matrix() * np.asarray(s); m[:3, 3] = t
        M[i] = M[PAR[i]] @ m if i in PAR else m
    return M
def skin(M):
    S = np.stack([M[j] for j in J]) @ IBM
    V = np.zeros((len(Ph), 3))
    for k in range(4): V += W0[:, k, None] * np.einsum("nij,nj->ni", S[J0[:, k], :3], Ph)
    return V
rest = skin(fk({}))
print("\nrest pose vs bind: max offset", round(float(np.abs(rest - P0).max()), 4))

def sample(an, fps=30.0):
    tr = []
    dur = 0.0
    for c in an["channels"]:
        s = an["samplers"][c["sampler"]]; t = acc(s["input"]).ravel().astype(float); v = acc(s["output"]).astype(float); dur = max(dur, t[-1])
        tr.append((c["target"]["node"], c["target"]["path"], t, v, s.get("interpolation", "LINEAR")))
    frames = int(round(dur * fps)) + 1
    ts = np.arange(frames) / fps
    vals = []
    for node, pth, t, v, ip in tr:
        if pth == "weights": continue
        if ip == "CUBICSPLINE": v = v[1::3]
        k = np.clip(np.searchsorted(t, ts, "right") - 1, 0, len(t) - 1); k2 = np.minimum(k + 1, len(t) - 1)
        u = np.clip((ts - t[k]) / np.maximum(t[k2] - t[k], 1e-9), 0, 1)[:, None]
        if ip == "STEP": u = u * 0
        a, b = v[k], v[k2]
        if pth == "rotation": b = b * np.where((a * b).sum(1) < 0, -1, 1)[:, None]
        x = a * (1 - u) + b * u
        if pth == "rotation": x /= np.linalg.norm(x, axis=1, keepdims=True)
        vals.append((node, pth, x))
    return frames, dur, vals

idx = {m["name"]: i for i, m in enumerate(N)}
track = [idx[b] for b in names]
def has(s): return [k for k, nm in enumerate(names) if s(nm)]
hand_b = set(has(lambda s: s.startswith(("hand", "f_", "thumb", "finger", "index", "middle", "ring", "pinky"))))
torso_b = set(has(lambda s: s in ("hips", "spine", "spine.001", "spine.002", "chest", "chest_up", "head", "Hips", "Spine", "Chest", "Head")))
body = np.concatenate([np.arange(offs[k], offs[k + 1]) for k, q in enumerate(prims)])
hand_v = np.where(np.isin(dom, list(hand_b)))[0]
torso_v = np.where(np.isin(dom, list(torso_b)))[0]
Nrm = np.vstack([q["N"] for q in prims])
Nh = Nrm
rows = []
ends = [idx[b] for b in ("hand.L", "hand.R", "foot.L", "foot.R", "head", "hips") if b in idx]
for an in G["animations"]:
    frames, dur, vals = sample(an)
    worst_st = (1.0, 0, "", 0); low = (9, 0); high_low = (-9, 0); inside = (0, 0); jump = (0.0, "", 0); prev = None; first = None; over = 0
    for f in range(frames):
        pose = defaultdict(dict)
        for node, pth, x in vals: pose[node][pth] = x[f]
        M = fk(pose)
        pos = np.array([M[j][:3, 3] for j in J])
        if first is None: first = (pos.copy(), None)
        if prev is not None:
            sp = np.linalg.norm(np.array([M[j][:3, 3] - prev[i][:3, 3] for i, j in enumerate(ends)]), axis=1)
            k = int(sp.argmax())
            if sp[k] > jump[0]: jump = (float(sp[k]), N[ends[k]]["name"], f)
        prev = [M[j] for j in ends]
        if f % 2 and f != frames - 1: continue
        V = skin(M)
        L = np.linalg.norm(V[E0[:, 0]] - V[E0[:, 1]], axis=1)
        st = np.where(L - L0 > 0.03, L / np.maximum(L0, 0.004), 1.0)
        k = int(st.argmax())
        over = max(over, int((st > 2.5).sum()))
        if st[k] > worst_st[0]: worst_st = (float(st[k]), f, names[dom[E0[k, 0]]], float(L[k]))
        mn = float(V[:, 1].min())
        if mn < low[0]: low = (mn, f)
        if mn > high_low[0]: high_low = (mn, f)
        if f % 4 == 0 and len(hand_v) and len(torso_v):
            S = np.stack([M[j] for j in J]) @ IBM
            tn_ = np.einsum("nij,nj->ni", S[dom[torso_v], :3, :3], Nh[torso_v])
            tree = cKDTree(V[torso_v]); dist, nn = tree.query(V[hand_v], 1)
            depth = -np.einsum("ij,ij->i", V[hand_v] - V[torso_v][nn], tn_[nn])
            c = int(((depth > 0.025) & (dist < 0.12)).sum())
            if c > inside[0]: inside = (c, f)
    end = np.array([prev_j for prev_j in pos])
    close = float(np.linalg.norm(end - first[0], axis=1).max())
    rows.append(dict(name=an["name"], dur=round(float(dur), 2), stretch=round(worst_st[0], 1), st_frame=worst_st[1], st_bone=worst_st[2], st_len_cm=round(worst_st[3] * 100, 1), edges_over=over,
                     floor_cm=round(low[0] * 100, 1), floor_f=low[1], float_cm=round(high_low[0] * 100, 1), float_f=high_low[1], hand_inside=inside[0], inside_f=inside[1],
                     jump_cm=round(jump[0] * 100, 1), jump_bone=jump[1], jump_f=jump[2], loop_gap_cm=round(close * 100, 1)))
json.dump(rows, open(f"{out}/clips.json", "w"), indent=0)
print("\n=== CLIPS (hand verts:", len(hand_v), "torso verts:", len(torso_v), ")")
print(f"{'clip':24s} {'s':>5s} stretch@f(bone,cm,n>2.5x)        lowest_cm@f  most_airborne_cm@f hand_in@f   fastest_cm/f          first-last_cm")
for r in rows:
    print(f"{r['name']:24s} {r['dur']:5.2f} {r['stretch']:5.1f}@{r['st_frame']:<4d}({r['st_bone']},{r['st_len_cm']},{r['edges_over']})  {r['floor_cm']:6.1f}@{r['floor_f']:<4d} {r['float_cm']:6.1f}@{r['float_f']:<4d} {r['hand_inside']:4d}@{r['inside_f']:<4d} {r['jump_cm']:5.1f} {r['jump_bone']}@{r['jump_f']:<4d} {r['loop_gap_cm']:6.1f}")

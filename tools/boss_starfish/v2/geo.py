"""Stage 1: geometry, weights, face shapes.  blender -b --factory-startup -P geo.py -- RIG.glb OUT.blend   (+ OUT.npz for paint.py)
RIG = any earlier patrick.glb of the v41+ model line up to c0abe124: star head, 47 face shapes, eyes, lids, teeth and tail come from it. Rest pose unchanged."""
import bpy, bmesh, sys, os, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import body, kit, build_parts
from kit import B, BI, HEAD, bvh, vec, pull, comps, sub, reduce, ride, make, arrays
from body import ss
from atlas_p import MATS, T, RECT, CARD, VEST_Z
from parts import P, grid, torus, ball, curve, frame
AR = sys.argv[sys.argv.index("--") + 1:]; OUT = os.path.abspath(AR[1]); rng = np.random.default_rng(5); A = np.array
unit = lambda v: np.asarray(v, float) / max(np.linalg.norm(v), 1e-9)
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=AR[0]); ao = next(o for o in bpy.data.objects if o.type == "ARMATURE"); kit.init(ao); NB = kit.NB
OLD = {int(o.name.split("_")[1]): o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("Patrick_") and o.name.split("_")[1].isdigit()}

# =================================================================== head
hv, hf, hw, hk = pull(OLD[0]); CC = comps(hv, hf); SV, SF, SW, SK = sub(hv, hf, CC[0], hw, hk); SK = {k: d for k, d in SK.items() if np.abs(d).max() > 2e-4}
TIPS = A([[.0, 1.735], [.247, 1.600], [-.240, 1.602], [.150, 1.272], [-.150, 1.272]]); CX = A([.003, 1.495])
def star_sculpt(V):
    """round the five sawn-off tips"""
    V = V.copy()
    for t in TIPS:
        d = t - CX; L = np.linalg.norm(d); d = d / L; n = A([-d[1], d[0]]); r = V[:, [0, 2]] - CX; a = r @ d; b = r @ n; m = (a > L * .74) & (np.abs(b) < .075); k = np.clip((a[m] / L - .74) / .28, 0, 1); q = np.sqrt(np.maximum(1 - .80 * k ** 3, .05))
        V[m, 0] = CX[0] + a[m] * d[0] + b[m] * q * n[0]; V[m, 2] = CX[1] + a[m] * d[1] + b[m] * q * n[1]; yc = .02; V[m, 1] = yc + (V[m, 1] - yc) * q
    return V
def smooth(V, F, w, it):
    nb = [set() for _ in V]
    for f in F:
        for a, b in zip(f, f[1:] + f[:1]): nb[a].add(b); nb[b].add(a)
    V = V.copy(); ix = np.nonzero(w > .02)[0]; nbi = {i: list(nb[i]) for i in ix}
    for _ in range(it): V[ix] = V[ix] + w[ix, None] * .5 * (A([V[nbi[i]].mean(0) for i in ix]) - V[ix])
    return V
EYE = {"L": (A([.064, -.074, 1.523]), .058), "R": (A([-.062, -.0755, 1.526]), .050)}
mo = np.exp(-(((SV[:, 0] - .015) / .090) ** 4 + ((SV[:, 2] - 1.413) / .040) ** 4)) * (SV[:, 1] < -.03)
ec = np.zeros(len(SV))
for c, r in EYE.values(): ec = np.maximum(ec, ss(r + .032, r + .012, np.linalg.norm(SV - c, axis=1)))
SV = smooth(star_sculpt(SV), SF, np.clip(ec * 1.0, 0, 1) * (1 - mo), 12)
for c, r in EYE.values():                                                                              # the skin dives under the eyeball, clear of the lids
    d = SV - c; n_ = np.linalg.norm(d, axis=1); m = (n_ < r + .0075) & (SV[:, 1] < c[1] + .03) & (mo < .3); SV[m] = c + d[m] / n_[m, None] * (r - .004)
V1, F1 = reduce(SV, SF, .31, np.clip(mo + .25 * ec, 0, 1)); W1, K1 = ride(V1, SV, SF, SW, SK)
VV, FF, UU, TT, WW, KK = [], [], [], [], [], []
def add(V, F, U, tag, W, K=None):
    n = sum(len(v) for v in VV); VV.append(np.asarray(V)); FF.extend([[i + n for i in f] for f in F]); UU.extend(U); TT.extend([T[tag]] * len(F)); WW.append(np.asarray(W)); KK.append(K or {})
def lin(V, F, rect, ax=(0, 2), pad=.02):
    q = np.asarray(V)[:, list(ax)]; q = (q - q.min(0)) / np.maximum(np.ptp(q, axis=0), 1e-6) * (1 - 2 * pad) + pad; x0, x1, y0, y1 = rect; return [[(x0 + (x1 - x0) * q[i, 0], y0 + (y1 - y0) * q[i, 1]) for i in f] for f in F]
# star: front and back discs that widen with depth, cut along the rim
r2 = V1[:, [0, 2]] - CX; rr = np.linalg.norm(r2, axis=1); dr = r2 / np.maximum(rr, 1e-6)[:, None]; cen = A([V1[f].mean(0) for f in F1]); nr = A([np.cross(V1[f[1]] - V1[f[0]], V1[f[2]] - V1[f[0]]) for f in F1]); nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-12)
YM = .035; fr_ = cen[:, 1] < YM; uf = dr * (rr + .75 * np.clip(V1[:, 1] + .10, 0, .3))[:, None]; ub = dr * (rr + .75 * np.clip(.13 - V1[:, 1], 0, .3))[:, None]
mxf = np.abs(uf[np.unique([i for f, k in zip(F1, fr_) if k for i in f])]).max(); mxb = np.abs(ub[np.unique([i for f, k in zip(F1, fr_) if not k for i in f])]).max(); U1 = []
for f, k in zip(F1, fr_):
    x0, x1, y0, y1 = RECT["front" if k else "back"]; q = (uf / mxf if k else ub / mxb * [-1, 1])[f] * .495 + .5; U1.append([(x0 + (x1 - x0) * a, y0 + (y1 - y0) * b) for a, b in q])
def floppy(V, W):
    """star tips bend on their own bones"""
    W = W.copy()
    for t, n, q0, q1 in ((TIPS[1], "arm_tip.L", .50, .95), (TIPS[2], "arm_tip.R", .50, .95), (TIPS[3], "low_tip.L", .50, 1.0), (TIPS[4], "low_tip.R", .50, 1.0)):
        d = t - CX; L_ = np.linalg.norm(d); d = d / L_; r = V[:, [0, 2]] - CX; a = r @ d / L_; b = np.abs(r @ [-d[1], d[0]]); m = ss(q0, q1, a) * (b < .09) * W[:, BI["head"]]; W[:, BI["head"]] -= m; W[:, BI[n]] += m
    return W
W1 = floppy(V1, W1); add(V1, F1, U1, "skin", W1, K1); HB = bvh(V1, F1)
def dome(p, c, n, r, h, w, tag="bump"):
    a, b, n = frame(n); g_ = lambda k, z: [c + (a * math.cos(q) + b * math.sin(q)) * r * k + n * z for q in np.linspace(0, 2 * math.pi, 6, endpoint=False)]; grid(p, [g_(1.15, -r * .3), g_(.86, h * .60), g_(.40, h * .97)], T[tag], w, RECT[tag], cap1=True)
dm = P(NB); dw = []                                                                                    # tubercles: rows down the arms, front and back
for ti, t in enumerate(TIPS):
    d = t - CX; L_ = np.linalg.norm(d); d = d / L_; e = A([-d[1], d[0]])
    for side in (-1, 1):
        for row, (o0, sz) in enumerate(((0, .0070), (.019, .0052), (-.019, .0052), (.036, .0038), (-.036, .0038))):
            for k in range(12):
                a = (.112 if side < 0 else .060) + .0150 * (k + (.5 if row % 2 else 0))
                if a > L_ * .97 or (ti == 0 and (side < 0 or abs(o0) < .03)) or (side > 0 and row > 2): continue
                x, z = CX + d * a + e * o0 * (1 - .55 * a / L_); h = HB.ray_cast((float(x), side * .6, float(z)), (0, -side, 0))
                if h[0] is None or any(np.linalg.norm(A(h[0]) - c) < r_ + .024 for c, r_ in EYE.values()): continue
                n_ = A(h[1]); n_ = n_ if n_[1] * side > 0 else -n_
                if abs(n_[1]) < .30 or (side < 0 and math.hypot((x - .01) / 1.5, z - 1.413) < .052): continue
                s_ = sz * (1.05 - .45 * a / L_) * rng.uniform(.85, 1.12); dome(dm, A(h[0]), n_, s_, s_ * .85, B({"head": 1}))
dw, dk = ride(A(dm.v), V1, F1, W1, K1); add(dm.v, dm.f, dm.u, "bump", dw, dk)
def part(i, tag, ratio, pick=None, ax=(0, 2), rect=None, push=0):
    v, f, w, k = pull(OLD[i])
    if pick is not None:
        L = comps(v, f); ids = [q for j in pick for q in L[j]]; v, f, w, k = sub(v, f, ids, w, k)
    v2, f2 = reduce(v, f, ratio); w2, k2 = ride(v2, v, f, w, k); add(v2, f2, lin(v2, f2, RECT[rect or tag], ax), tag, w2, k2)
part(1, "lips", .42, [0]); part(2, "mouth", .24); part(7, "teeth", .17); part(8, "gums", .22); part(9, "tongue", .30, ax=(0, 1))
for s, (c, r) in EYE.items():                                                                          # eyeballs with a cornea, painted from the front
    n, m = 24, 13; V = [c + [0, -r - .0022, 0]]
    for i in range(1, m):
        t = math.pi * i / m * .66; q_ = r + .0022 * ss(.62, .40, math.sin(t) if t < math.pi / 2 else 1); V += [c + q_ * A([math.sin(t) * math.cos(q), -math.cos(t), math.sin(t) * math.sin(q)]) for q in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    F = [[0, 1 + j, 1 + (j + 1) % n] for j in range(n)] + [[1 + (i - 1) * n + j, 1 + i * n + j, 1 + i * n + (j + 1) % n, 1 + (i - 1) * n + (j + 1) % n] for i in range(1, m - 1) for j in range(n)]
    x0, x1, y0, y1 = RECT["eye"]; uv = []
    for q in V: d = (q - c) / np.linalg.norm(q - c); th = math.acos(np.clip(-d[1], -1, 1)); e = unit([d[0], d[2]]) if th > 1e-4 else A([0, 0]); uv.append(((x0 + x1) / 2 + e[0] * th / 2.1 * (x1 - x0) * .49, (y0 + y1) / 2 + e[1] * th / 2.1 * (y1 - y0) * .49))
    add(V, F, [[uv[i] for i in f] for f in F], "eye", np.tile(B({"eye." + s: 1}), (len(V), 1)))
lv, lf, lw, lk = pull(OLD[6]); LC = comps(lv, lf)
for q in LC:                                                                                          # lids: the outer shells only
    v, f, w = sub(lv, lf, q, lw); nm = kit.BN[int(np.argmax(w.sum(0)))]
    if len(q) in (1760, 1520): continue
    c, r = EYE[nm[-1]]; v2, f2 = reduce(v, f, .36); d = v2 - c; dn = np.linalg.norm(d, axis=1, keepdims=True); v2 = c + d / dn * (dn * 1.03 + .0015); x0, x1, y0, y1 = RECT["lid"]; ym = (y0 + y1) / 2; up = nm.startswith("lidU")
    an = np.arctan2(d[:, 0], -d[:, 1]) / math.pi * .9 + .5; h = np.clip((d[:, 2] if up else -d[:, 2]) / r * .42 + .45, .02, .98); U = [[(x0 + (x1 - x0) * np.clip(an[i], 0, 1), (ym + (y1 - ym) * h[i]) if up else (ym - (ym - y0) * h[i])) for i in a] for a in f2]; add(v2, f2, U, "lid", np.tile(B({nm: 1}), (len(v2), 1)))
    if up:                                                                                            # lashes along the edge
        lp = P(NB); a0 = np.degrees(np.arctan2(v2[:, 0] - c[0], -(v2[:, 1] - c[1])))
        for az in np.linspace(-66, 66, 17): m = np.nonzero(np.abs(a0 - az) < 9)[0]; i = m[np.argmin(v2[m, 2])]; o_ = unit(v2[i] - c); build_parts.cone(lp, v2[i] - o_ * .002, unit(o_ + A([.5 * math.sin(math.radians(az)), 0, .55])), .0030, .024, "lid", B({nm: 1}), 4)
        add(lp.v, lp.f, lp.u, "lid", lp.w)
nk = P(NB); rows = []; ws = []                                                                         # neck: into the head, so nothing floats
for t in np.linspace(0, 1, 9): z = 1.13 + .34 * t; c = A([0, .004 + .038 * ss(.3, 1, t), z]); r = .074 - .016 * ss(0, .5, t) + .004 * ss(.7, 1, t); rows.append([c + A([math.sin(a) * r * 1.02, -math.cos(a) * r * (1 + .04 * math.cos(a)), 0]) for a in np.linspace(0, 2 * math.pi, 22, endpoint=False)]); k = ss(1.30, 1.42, z); j = ss(1.15, 1.20, z); ws.append(B({"chest_up": 1 - j, "neck": j * (1 - k), "head": j * k}))
grid(nk, rows, T["skin"], A(ws), RECT["neck"], flip=False); add(nk.v, nk.f, nk.u, "skin", nk.w)
tl = P(NB); C = curve([HEAD["tail"] + [0, -.05, 0], HEAD["tail"], HEAD["tail_2"], HEAD["tail_tip"], HEAD["tail_end"], HEAD["tail_end"] + [-.012, -.030, .055]], 33); rows, ws = [], []; tb = ["hips", "tail", "tail_2", "tail_tip", "tail_end", "tail_end"]
for i, c in enumerate(C):
    t = i / 32; d = C[min(i + 1, 32)] - C[max(i - 1, 0)]; a, b, _ = frame(d, (1, 0, 0)); r = .060 * (1 - t) ** .75 * (1 + .05 * math.cos(i * math.pi / 2)) + .004; rows.append([c + (a * math.cos(q) + b * math.sin(q)) * r for q in np.linspace(0, 2 * math.pi, 18, endpoint=False)]); x = t * 5; k = min(int(x), 4); w = np.zeros(NB); w[BI[tb[k]]] += 1 - (x - k); w[BI[tb[k + 1]]] += x - k; ws.append(w)
grid(tl, rows, T["skin"], A(ws), RECT["tail"]); add(tl.v, tl.f, tl.u, "skin", tl.w)
td = P(NB); tb_ = bvh(tl.v, tl.f)
for i in range(3, 32):
    d = unit(C[min(i + 1, 32)] - C[i - 1]); r = .060 * (1 - i / 32) ** .75 + .004; bk_ = unit(A([0, 1., .2]) - d * (A([0, 1., .2]) @ d)); sd = np.cross(d, bk_)
    for j, a in enumerate((0, .55, -.55)):
        if j and i % 2: continue
        n_ = bk_ * math.cos(a) + sd * math.sin(a); dome(td, C[i] + n_ * r * .97, n_, r * (.20 if j == 0 else .13) + .0012, r * (.22 if j == 0 else .10) + .001, ws[i])
add(td.v, td.f, td.u, "bump", td.w)

# =================================================================== body and clothes cut from it
bd = body.fit(HEAD); S, F, G, J = bd["V"], bd["F"], bd["G"], bd["J"]; WM = np.zeros((len(S), NB))
for n, w in bd["W"].items(): WM[:, BI[n]] += w
def share(a, b, q0, q1, src, dst, k=1.):
    """part of src's weight goes to its twist bone, by distance along the limb"""
    for s_, sf in ((1, ".L"), (-1, ".R")): A_, B_ = [HEAD[x + sf] for x in (a, b)]; u = B_ - A_; t = (S - A_) @ u / (u @ u); m = WM[:, BI[src + sf]] * ss(q0, q1, t) * k; WM[:, BI[src + sf]] -= m; WM[:, BI[dst + sf]] += m
share("upperarm", "forearm", .80, .10, "upperarm", "upperarm_twist"); share("forearm", "hand", .25, .95, "forearm", "forearm_twist"); share("thigh", "shin", .80, .10, "thigh", "thigh_twist"); share("shin", "foot", .3, .95, "shin", "shin_twist")
for s_, sf in ((1, ".L"), (-1, ".R")):                                                                # cheeks get their own bones
    m = .62 * np.exp(-(((S[:, 0] - s_ * .085) / .070) ** 2 + ((S[:, 2] - .775) / .060) ** 2)) * ss(.0, .06, S[:, 1])
    for n in ("hips", "thigh.L", "thigh.R", "thigh_twist.L", "thigh_twist.R"): x_ = WM[:, BI[n]] * m; WM[:, BI[n]] -= x_; WM[:, BI["butt" + sf]] += x_
sel = G == "body"; Fs = F[sel]; c0 = S[Fs].mean(1); ARMI = [BI[n + s] for n in ("upperarm", "forearm", "hand") for s in (".L", ".R")]
hw_ = WM[:, [BI[n] for n in ("head", "neck")]].sum(1); arm0 = WM[:, ARMI].sum(1)
drop = ((c0[:, 2] > 1.250) & (arm0[Fs].mean(1) < .3)) | ((c0[:, 2] < .285) & (np.abs(c0[:, 0]) < .30))
Fs = Fs[~drop]; FTs = bd["FT"][sel][~drop]; used = np.unique(Fs); inv = -np.ones(len(S), int); inv[used] = np.arange(len(used)); uvb = bd["UV"][FTs]
SB = S[used].copy(); be = np.exp(-((SB[:, 0] / .13) ** 2 + ((SB[:, 2] - .92) / .085) ** 2)) * ss(.0, -.05, SB[:, 1]); SB[:, 1] -= .020 * be; k_ = ss(1.175, 1.235, SB[:, 2]) * (hw_[used] > .02) * (np.hypot(SB[:, 0], SB[:, 1]) < .13); r_ = np.hypot(SB[:, 0], SB[:, 1] - .006); q_ = 1 - k_ + k_ * .0665 / np.maximum(r_, .01); SB[:, 0] *= q_; SB[:, 1] = .006 + (SB[:, 1] - .006) * q_                                # beer belly
sk = make("Patrick", SB, inv[Fs], uvb, [T["skin"]] * len(Fs), [1] * len(Fs), WM[used]); bbox = lambda z: (SB[np.abs(SB[:, 2] - z) < .02][:, 1].min().round(3), SB[np.abs(SB[:, 2] - z) < .02][:, 1].max().round(3), np.abs(SB[(np.abs(SB[:, 2] - z) < .02) & (np.abs(SB[:, 0]) < .27)][:, 0]).max().round(3)); print("BODY y0 y1 x", {z: bbox(z) for z in (.45, .7, .8, .9, 1.0, 1.1, 1.17)})
bpy.context.view_layer.objects.active = sk; sk.select_set(True); m_ = sk.modifiers.new("s", "SUBSURF"); m_.levels = 1; bpy.ops.object.modifier_apply(modifier="s")
bm = bmesh.new(); bm.from_mesh(sk.data); LT = bm.faces.layers.int["tag"]; DL = bm.verts.layers.deform.verify(); ctr = lambda f: f.calc_center_median(); AV = set(ARMI)
def cut(bm, field, okf):
    val = {}
    for f in bm.faces:
        if okf(f):
            for v in f.verts: val[v] = field(v.co)
    es = {e for f in bm.faces if okf(f) for e in f.edges}
    for e in es:
        a, b = e.verts
        if val[a] * val[b] < 0: t = val[a] / (val[a] - val[b]); (val.__setitem__(a, 0.0) if t < .12 else val.__setitem__(b, 0.0) if t > .88 else None)
    for e in list(es):
        a, b = e.verts
        if val[a] * val[b] < 0: _, n = bmesh.utils.edge_split(e, a, val[a] / (val[a] - val[b])); val[n] = 0.0
    for f in list({f for v in val for f in v.link_faces}):
        z = [v for v in f.verts if val.get(v, 1) == 0.0]
        if len(z) == 2 and not any(set(e.verts) == set(z) for e in f.edges): bmesh.utils.face_split(f, z[0], z[1])
uD = unit(J["elbow"] - J["shoulder"])
def sarm(p): return (A([abs(p[0]), p[1], p[2]]) - J["shoulder"]) @ uD
armw = lambda v: sum(v[DL].get(i, 0) for i in AV)
def neckline(p, r, zb): return max(math.hypot(p[0], p[1]) - r, 1.10 + (zb - 1.10) * float(ss(-.03, .05, p[1])) - p[2])
def f_tee(p):
    hem = .945 + .010 * math.sin(p[0] * 47) + .006 * math.sin(p[0] * 113 + p[1] * 60); return min(max(p[2] - hem, (p[2] - .90) if abs(p[0]) > .235 else -1), neckline(p, .088, 1.175), 1.212 - p[2] if abs(p[0]) < .12 else 1, .135 + .006 * math.sin(p[1] * 130) - sarm(p) if abs(p[0]) > .20 else 1)
def f_jean(p): return min(.862 + .010 * ss(-.05, .1, p[1]) - p[2], p[2] - .292)
def shell(bm, field, okf, tag, off, its, rim):
    cut(bm, field, okf); cut(bm, lambda p: field(p) - .010, okf); reg = [f for f in bm.faces if okf(f) and field(ctr(f)) > 0]
    for f in reg: f[LT] = T[tag]
    reg = [g for g in bmesh.ops.split(bm, geom=reg)["geom"] if isinstance(g, bmesh.types.BMFace)]; nv = {v for f in reg for v in f.verts}; fl = {v: field(v.co) for v in nv}; bm.normal_update(); itn = [v for v in nv if not any(len(e.link_faces) == 1 for e in v.link_edges)]
    for _ in range(its):
        nw = {v: sum((e.other_vert(v).co for e in v.link_edges), vec((0, 0, 0))) / len(v.link_edges) - v.co for v in itn}
        for v, d in nw.items(): v.co += d * .25 + v.normal * max(0.0, d.dot(v.normal)) * .55
    bm.normal_update(); nn = {v: v.normal.copy() for v in nv}
    for v in nv: v.co += nn[v] * (off + (rim if fl[v] < .0105 else 0))
    ex = bmesh.ops.extrude_edge_only(bm, edges=list({e for f in reg for e in f.edges if len(e.link_faces) == 1}))
    for g in ex["geom"]:
        if isinstance(g, bmesh.types.BMVert): s = min((e.other_vert(g) for e in g.link_edges), key=lambda q: (q.co - g.co).length); g.co -= nn.get(s, vec((0, 0, 0))) * (off + rim + .005)
        elif isinstance(g, bmesh.types.BMFace): g[LT] = T[tag]
    return reg
nohand = lambda f: all(v.co.z > .84 and (abs(v.co.x) < .24 or sarm(v.co) < .26) for v in f.verts)
legs = lambda f: all(armw(v) < .5 and abs(v.co.x) < .30 for v in f.verts)
shell(bm, f_jean, legs, "jeans", .0085, 20, .0016); shell(bm, f_tee, nohand, "tee", .0075, 60, .0016)
wl = np.linalg.norm(J["wrist"] - J["elbow"]); uF = (J["wrist"] - J["elbow"]) / wl
def f_glove(p): t = (A(p) - J["wrist"]) @ uF; return min(t + .022, .108 - t)
shell(bm, f_glove, lambda f: all(v.co.x > .30 and v.co.z < .95 for v in f.verts), "glove", .0026, 1, .0009)
# folds sculpted into the cloth
bm.normal_update(); jv = {v for f in bm.faces if f[LT] == T["jeans"] for v in f.verts}; tv = {v for f in bm.faces if f[LT] == T["tee"] for v in f.verts}; mv = {}
for v in jv:
    x, y, z = v.co; lx = abs(x) - .108; an = math.atan2(lx, -y); s_ = 1 if x > 0 else -1; g_ = lambda c, w: math.exp(-((z - c) / w) ** 2); fold = lambda f_, sk_, ph: (max(0, math.sin(z * f_ + sk_ * math.sin(an + ph) + ph)) ** 1.5 - .35)
    h = .0060 * fold(235, 1.6 * s_, 1.1) * g_(.352, .050) + .0046 * fold(170, 2.2, 2.0 + s_) * g_(.468, .050) * (.45 + .55 * float(ss(-.03, .03, y))) + .0040 * fold(120, 3.0 * s_, .4) * g_(.700, .055) + .0030 * fold(140, 2.0, 0) * g_(.785, .030) * float(ss(.06, .10, abs(x)))
    px, pz = abs(x) - .085, z - .765; bx = max(abs(px) - .040, max(pz - .042, -pz - .040 - .010 * (1 - abs(px) / .040)))
    if y > .02: h = h * float(ss(-.01, .01, bx)) + .0034 * float(ss(.003, -.003, bx))
    mv[v] = h
for v in tv:
    x, y, z = v.co; ax_ = abs(x); arm_ = float(ss(.17, .24, ax_)); ph = 1.3 * (x > 0); d_ = ax_ * .75 + z * .66
    mv[v] = arm_ * .0042 * math.sin(d_ * 150 + 14 * y + ph) + (1 - arm_) * (.0034 * math.sin(z * 105 + 16 * ax_ + 9 * y + ph) * math.exp(-((z - 1.0) / .05) ** 2) + .0030 * math.sin((ax_ * 1.0 + z * .8) * 130 + ph) * math.exp(-((ax_ - .15) / .035) ** 2 - ((z - 1.12) / .05) ** 2) * (y < .02))
for v, h in mv.items(): v.co += v.normal * h
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); bm.to_mesh(sk.data); bm.free()
sk.data.polygons.foreach_set("use_smooth", np.ones(len(sk.data.polygons), bool)); me = sk.data
for v in me.vertices:                                                                                 # the bulge (paired clips aim at it) under the denim
    x, y, z = v.co; g = math.exp(-((x / .042) ** 2 + ((z - .735) / .050) ** 2)) * float(ss(-.02, -.06, y)); v.co.y -= .045 * g
bV, bF, bW = arrays(sk); btag = np.zeros(len(bF), int); me.attributes["tag"].data.foreach_get("value", btag); bb = bvh(bV, bF)
# vest: a second shell over the tee
bm = bmesh.new(); bm.from_mesh(sk.data); LT = bm.faces.layers.int["tag"]; DL = bm.verts.layers.deform.verify(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[LT] != T["tee"]], context="FACES")
def f_vest(p):
    fr0 = abs(p[0]) - (.074 + .035 * float(ss(1.04, 1.18, p[2]))) if p[1] < .0 else 1; return min(p[2] - .962, neckline(p, .104, 1.160), fr0, .212 + .25 * min(max(1.12 - p[2], 0), .16) - abs(p[0]))
okv = lambda f: True; cut(bm, f_vest, okv); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f_vest(ctr(f)) <= 0], context="FACES"); cut(bm, lambda p: f_vest(p) - .010, okv); bm.normal_update(); nn = {v: v.normal.copy() for v in bm.verts}; fl = {v: f_vest(v.co) for v in bm.verts}
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-9], context="FACES")
for v in list(bm.verts): v.co += nn.get(v, v.normal) * (.0085 + (.0026 if fl.get(v, 1) < .0105 else 0) + .014 * float(ss(.13, .08, abs(v.co.x)) * ss(1.12, 1.0, v.co.z) * (v.co.y < 0)))
ex = bmesh.ops.extrude_edge_only(bm, edges=[e for e in bm.edges if len(e.link_faces) == 1])
for g in ex["geom"]:
    if isinstance(g, bmesh.types.BMVert): s = min((e.other_vert(g) for e in g.link_edges), key=lambda q: (q.co - g.co).length); g.co -= nn.get(s, vec((0, 0, 0))) * .0095
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); vme = bpy.data.meshes.new("Vest"); bm.to_mesh(vme); bm.free(); vo = bpy.data.objects.new("Vest", vme); bpy.context.scene.collection.objects.link(vo); [vo.vertex_groups.new(name=g.name) for g in sk.vertex_groups]
x0, x1, y0, y1 = RECT["vest"]; uvl = vme.uv_layers[0].data
for p in vme.polygons:
    for li in p.loop_indices: q = vme.vertices[vme.loops[li].vertex_index].co; a = math.atan2(q.x, q.y); v_ = q.z + .6 * (.24 - math.hypot(q.x, q.y)); uvl[li].uv = (x0 + (x1 - x0) * (.5 + a / (2 * math.pi)), y0 + (y1 - y0) * min(max((v_ - VEST_Z[0]) / (VEST_Z[1] - VEST_Z[0]), .005), .995))
n = len(vme.polygons); vme.attributes["tag"].data.foreach_set("value", np.full(n, T["vest"])); vme.attributes["mat"].data.foreach_set("value", np.full(n, 2)); vme.polygons.foreach_set("use_smooth", np.ones(n, bool)); vV, vF, vW = arrays(vo)
for s_, sf in ((1, ".L"), (-1, ".R")):
    m = .85 * ss(.165, .085, np.abs(vV[:, 0])) * ss(1.12, 1.03, vV[:, 2]) * (vV[:, 1] < 0) * (vV[:, 0] * s_ > 0); vW *= (1 - m)[:, None]; vW[:, BI["vest_flap" + sf]] += m
for v, w in zip(vme.vertices, vW):
    for g_ in list(v.groups): vo.vertex_groups[g_.group].remove([v.index])
    top = np.argsort(w)[-4:]; [vo.vertex_groups[int(j)].add([v.index], float(w[j] / w[top].sum()), "REPLACE") for j in top if w[j] > .004]
aV, aF, aW = np.vstack([bV, vV]), bF + [[i + len(bV) for i in f] for f in vF], np.vstack([bW, vW]); ab = bvh(aV, aF)
def skinw(q): co, n, i, d = ab.find_nearest(vec(q)); vs = aF[i]; dd = 1 / (np.linalg.norm(aV[vs] - A(co), axis=1) + 1e-4); return (aW[vs] * dd[:, None]).sum(0) / dd.sum()
def hit(o, d, tree=None): r = (tree or ab).ray_cast(vec(o), vec(d).normalized()); return (A(r[0]), A(r[1])) if r[0] is not None else (None, None)
cl, hr, ab_ = build_parts.build(dict(B=B, BI=BI, HEAD=HEAD, NB=NB, hit=hit, skinw=skinw, HB=HB, bb=bb, J=J, rng=rng, EYE=EYE, TIPS=TIPS, CX=CX, floppy=floppy, vest=bvh(vV, vF), dome=dome))
am = P(NB); [dome(am, h, n, r, r * .8, w) for h, n, r, w in ab_]; add(am.v, am.f, am.u, "bump", am.w)
nt = sum(len(v) for v in VV); KALL = {}; o_ = 0
for v, k in zip(VV, KK):
    for n, d in k.items(): KALL.setdefault(n, np.zeros((nt, 3)))[o_:o_ + len(v)] = d
    o_ += len(v)
face = make("Patrick_face", np.vstack(VV), FF, UU, TT, [0] * len(FF), np.vstack(WW), KALL)
o_cl = make("Cloth", cl.v, cl.f, cl.u, cl.t, [2] * len(cl.f), cl.w); o_hr = make("Hair", hr.v, hr.f, hr.u, hr.t, [2] * len(hr.f), hr.w)
for o in list(bpy.data.objects):
    if o not in (face, sk, vo, o_cl, o_hr, ao): bpy.data.objects.remove(o)
for a in list(bpy.data.actions): bpy.data.actions.remove(a)
for o, k_ in ((sk, .425), (vo, .46)):                                                                    # triangles go where the folds are
    bpy.context.view_layer.objects.active = o; m_ = o.modifiers.new("d", "DECIMATE"); m_.ratio = k_; bpy.ops.object.modifier_apply(modifier="d"); o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
from collections import Counter
for o in (face, sk, vo, o_cl, o_hr):
    q = Counter()
    for p, a in zip(o.data.polygons, o.data.attributes["tag"].data): q[a.value] += len(p.vertices) - 2
    print("PART  tags", o.name, {k: q[v] for k, v in T.items() if q[v]})
# ambient occlusion per vertex + dump for the painter
allo = [face, sk, vo, o_cl, o_hr]; vv, ff_ = [], []
for o in allo: n = len(vv); vv += [v.co[:] for v in o.data.vertices]; ff_ += [[n + i for i in p.vertices] for p in o.data.polygons]
bA = bvh(vv, ff_); dirs = rng.normal(size=(26, 3)); dirs /= np.linalg.norm(dirs, axis=1, keepdims=True); dump = {}
for o in allo:
    me = o.data; me.calc_loop_triangles(); nv = len(me.vertices); no = A([v.normal[:] for v in me.vertices]); co = A([v.co[:] for v in me.vertices]); aoo = np.ones(nv)
    if o not in (o_hr, o_cl):
        for i in range(nv):
            d = dirs * np.sign(dirs @ no[i])[:, None]; w = np.maximum(d @ no[i], 0) * (.75 + .25 * d[:, 2]); p = vec(co[i] + no[i] * .0025); a = 0
            for q, ww in zip(d, w): h = bA.ray_cast(p, vec(q), .18); a += ww if h[0] is None else ww * min(1, h[3] / .18) ** .7
            aoo[i] = a / w.sum()
    L = A([t.loops[:] for t in me.loop_triangles]); VI = A([t.vertices[:] for t in me.loop_triangles]); PI = A([t.polygon_index for t in me.loop_triangles]); u = np.zeros(len(me.loops) * 2); me.uv_layers[0].data.foreach_get("uv", u); tg = np.zeros(len(me.polygons), int); me.attributes["tag"].data.foreach_get("value", tg); k = o.name + "_"; dump.update({k + "uv": u.reshape(-1, 2)[L], k + "o": co[VI], k + "n": no[VI], k + "ao": aoo[VI], k + "tag": tg[PI]})
np.savez(OUT.replace(".blend", ".npz"), shoulder=J["shoulder"], elbow=J["elbow"], wrist=J["wrist"], tipf=A([HEAD[f + "_3.L"] + (HEAD[f + "_3.L"] - HEAD[f + "_2.L"]) * .95 for f in ("thumb", "index", "middle", "ring", "pinky")]), **dump)
bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in (sk, vo, o_cl, o_hr)]; bpy.context.view_layer.objects.active = sk; bpy.ops.object.join(); tot = 0
for o in (face, sk):
    o.parent = ao
    if not any(m.type == "ARMATURE" for m in o.modifiers): m = o.modifiers.new("Armature", "ARMATURE"); m.object = ao
    m_ = np.zeros(len(o.data.polygons), int); o.data.attributes["mat"].data.foreach_get("value", m_); n = A([len(p.vertices) - 2 for p in o.data.polygons]); tot += n.sum(); print("PART", o.name, "tris", n.sum(), "verts", len(o.data.vertices), "shapes", len(o.data.shape_keys.key_blocks) - 1 if o.data.shape_keys else 0, {MATS[i]: int(n[m_ == i].sum()) for i in np.unique(m_)})
print("TOTAL TRIS", tot); bpy.ops.wm.save_as_mainfile(filepath=OUT)

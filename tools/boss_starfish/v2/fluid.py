"""Stage 0: python3 fluid.py RIG.glb OUT.glb   (numpy + scipy)
Same 39 moves, same length and beat, on a looser rig. Adds swinging bones (star tips, vest flaps, braces, pendant, rag) and rewrites the clips:
  spine wave (chest, neck follow the hips a little late), weight shift onto the standing leg with the feet pinned by IK, shoulders that rise with the arms,
  forearm overlap, springy wrists and fingers, twist bones that share the roll, jiggle on belly and butt.
Clips that touch Jeff or a prop (TOUCH) keep hips and wrists exactly where they were."""
import json, struct, sys
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import gaussian_filter1d
from scipy.signal import bilinear, lfilter
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../boss_duet")); import moves
A = np.array; d = open(sys.argv[1], "rb").read(); n_ = struct.unpack("<I", d[12:16])[0]; G = json.loads(d[20:20 + n_]); BIN = bytearray(d[28 + n_:])
TOUCH = {"duo_blow", "duo_console", "duo_dream", "duo_grope_jp", "duo_grope_pj", "duo_hipbump", "duo_makeout", "duo_pat_pj", "duo_punch", "duo_shit", "duo_spank_jp", "duo_spank_pj", "throw", "self_punch", "blow_kiss"}
SOFT = {"hit", "slapped", "knockout", "idle", "point", "wave", "punch", "slap", "dead_drop", "walk"}          # half strength
def acc(i):
    a = G["accessors"][i]; v = G["bufferViews"][a["bufferView"]]; c = {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]; o = v.get("byteOffset", 0) + a.get("byteOffset", 0); return np.frombuffer(bytes(BIN[o:o + a["count"] * c * 4]), np.float32).reshape(-1, c).astype(float)
def put(x, t):
    while len(BIN) % 4: BIN.append(0)
    x = np.asarray(x, np.float32); G["bufferViews"].append(dict(buffer=0, byteOffset=len(BIN), byteLength=x.nbytes)); BIN.extend(x.tobytes()); a = dict(bufferView=len(G["bufferViews"]) - 1, componentType=5126, count=len(x), type=t)
    if t == "SCALAR": a.update(min=[float(x.min())], max=[float(x.max())])
    G["accessors"].append(a); return len(G["accessors"]) - 1
N = G["nodes"]; IX = {n["name"]: i for i, n in enumerate(N)}; PAR = {c: i for i, n in enumerate(N) for c in n.get("children", [])}; SK = G["skins"][0]
def rest(i): n = N[i]; return R.from_quat(n.get("rotation", [0, 0, 0, 1])), A(n.get("translation", [0, 0, 0.]))
def grest(i):
    r, t = rest(i)
    if i not in PAR: return r, t
    a, b = grest(PAR[i]); return a * r, a.apply(t) + b
# ------------------------------------------------------------------ new bones; head in Blender metres, rest axes = world
g = lambda x, y, z: A([x, z, -y], float)
NEW = {"arm_tip.L": ("head", g(.140, .02, 1.548)), "arm_tip.R": ("head", g(-.134, .02, 1.549)), "low_tip.L": ("head", g(.084, .02, 1.372)), "low_tip.R": ("head", g(-.084, .02, 1.372)), "vest_flap.L": ("chest", g(.175, -.05, 1.10)), "vest_flap.R": ("chest", g(-.175, -.05, 1.10)),
       "brace.L": ("hips", g(.165, 0, .868)), "brace.R": ("hips", g(-.165, 0, .868)), "pendant": ("neck", g(0, -.066, 1.246)), "rag": ("hips", g(.095, .105, .815))}
ibm = acc(SK["inverseBindMatrices"])
for n, (p, h) in NEW.items():
    if n in IX: continue
    a, b = grest(IX[p]); N.append(dict(name=n, translation=list(map(float, a.inv().apply(h - b))), rotation=list(map(float, a.inv().as_quat())))); i = len(N) - 1; IX[n] = i; PAR[i] = IX[p]; N[IX[p]].setdefault("children", []).append(i); SK["joints"].append(i); m = np.eye(4); m[3, :3] = -h; ibm = np.vstack([ibm, m.ravel()])
SK["inverseBindMatrices"] = put(ibm, "MAT4")
ORD = []
def walk(i): ORD.append(i); [walk(c) for c in N[i].get("children", []) if "mesh" not in N[c]]
[walk(i) for i in range(len(N)) if i not in PAR and "mesh" not in N[i]]
RQ = {i: rest(i)[0] for i in ORD}; RT = {i: rest(i)[1] for i in ORD}; UP = A([0, 1., 0])
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def arc(a, b):                                                                                      # shortest rotation a -> b, rows
    a, b = unit(a), unit(b); q = np.concatenate([np.cross(a, b), 1 + (a * b).sum(-1, keepdims=True)], -1); return R.from_quat(q)
def fk(L, P, only=None):
    gr, gp = {}, {}
    for i in ORD:
        if i in PAR: j = PAR[i]; gr[i] = gr[j] * L[i]; gp[i] = gp[j] + gr[j].apply(P[i])
        else: gr[i], gp[i] = L[i], P[i]
    return gr, gp
def lag(r, f, cyc):
    """rotation track f frames late"""
    q = r.as_quat().copy(); s = np.sign((q[1:] * q[:-1]).sum(1)); s[s == 0] = 1; q[1:] *= np.cumprod(s)[:, None]; T = len(q); t = np.arange(T) - f
    if cyc:
        t = t % (T - 1)
    else: k = np.minimum(1, (T - 1 - np.arange(T)) / 5.); t = np.clip(np.arange(T) - f * k, 0, T - 1)
    i = np.minimum(t.astype(int), T - 2); u = (t - i)[:, None]; return R.from_quat(q[i] * (1 - u) + q[i + 1] * u)
def twist(r):
    q = r.as_quat(); a = 2 * np.arctan2(q[:, 1], q[:, 3]); a = np.unwrap(a); return a - 2 * np.pi * np.round(a.mean() / (2 * np.pi))
yrot = lambda a: R.from_rotvec(np.outer(a, UP))
def mean(r): return r.mean()
def amp(r, k): m = mean(r); return m * R.from_rotvec((m.inv() * r).as_rotvec() * k)
def lim(v, m): l = np.linalg.norm(v, axis=-1, keepdims=True); return v * (m * np.tanh(l / m) / np.maximum(l, 1e-9))
def ik(gr, gp, og, op, L, a, b, c, tgt, fwd):
    """a-b-c reaches tgt with the old bend; end keeps its old world rotation"""
    l1, l2 = np.linalg.norm(RT[b]), np.linalg.norm(RT[c]); pa = gp[a]; D = tgt - pa; dl = np.clip(np.linalg.norm(D, axis=1), abs(l1 - l2) + .002, (l1 + l2) * .9995); u = unit(D); ob = op[b] - op[a]; od = unit(op[c] - op[a]); pole = ob - (ob * od).sum(1, keepdims=True) * od + og[a].apply(fwd) * .004; pole -= (pole * u).sum(1, keepdims=True) * u
    ca = (l1 ** 2 + dl ** 2 - l2 ** 2) / (2 * l1 * dl); mid = pa + u * (l1 * ca)[:, None] + unit(pole) * (l1 * np.sqrt(np.maximum(1 - ca ** 2, 0)))[:, None]; e = pa + u * dl[:, None]
    ga = arc(op[b] - op[a], mid - pa) * og[a]; gb = arc(op[c] - op[b], e - mid) * og[b]; L[a] = gr[PAR[a]].inv() * ga; L[b] = ga.inv() * gb; L[c] = gb.inv() * og[c]
def lti(u, w, z, cyc, dt):
    """x'' + 2zw x' + w2 x = u, per column; three laps first on a loop"""
    T = len(u); K = 6; h = dt / K; q = np.concatenate([np.tile(u[:-1], (3, 1)), u[:1]]) if cyc else u; t = np.arange((len(q) - 1) * K + 1) / K; k = np.minimum(t.astype(int), len(q) - 2); f = (t - k)[:, None]; q = q[k] * (1 - f) + q[k + 1] * f
    b, a = bilinear([1.], [1., 2 * z * w, w * w], 1 / h); x = lfilter(b, a, q, axis=0)[::K]; x = x[-T:].copy()
    if cyc: x[0] = x[-1]
    return x
def rate(tg, cyc, dt):
    dv = (tg[1:] * tg[:-1].inv()).as_rotvec() / dt; return (np.vstack([dv, dv[:1]]) + np.vstack([dv[-1:], dv])) / 2 if cyc else (np.vstack([dv, dv[-1:]]) + np.vstack([dv[:1], dv])) / 2
def grad(x, cyc, dt): return (np.gradient(np.concatenate([x[-4:-1], x, x[1:4]]), dt, axis=0)[3:-3]) if cyc else np.gradient(x, dt, axis=0)
def spring(tg, w, z, mx, cyc, dt, tq=None, sub=6):
    """tg chased on a spring (small-angle); tq = extra angular push (rad/s2)"""
    om = rate(tg, cyc, dt); u = -2 * z * w * om * (1. if z > .3 else .5) - grad(om, cyc, dt)
    return R.from_rotvec(lim(lti(u + (tq if tq is not None else 0), w, z, cyc, dt), mx)) * tg
def accel(p, cyc, dt):
    if cyc: q = np.concatenate([p[-4:-1], p, p[1:4]]); a = np.gradient(np.gradient(q, dt, axis=0), dt, axis=0)[3:-3]
    else: a = np.gradient(np.gradient(p, dt, axis=0), dt, axis=0)
    return lim(gaussian_filter1d(a, .8, axis=0, mode="nearest"), 30.)
def smooth(x, s, cyc): return np.append(gaussian_filter1d(x[:-1], s, mode="wrap"), 0) if cyc else gaussian_filter1d(x, s, mode="nearest")
FI = [f + "_%d" % k for f in ("thumb", "index", "middle", "ring", "pinky") for k in (1, 2, 3)]; I = IX; rep = []
for an in G["animations"]:
    nm = an["name"]; S = an["samplers"]; T = max(G["accessors"][s["input"]]["count"] for s in S); tin = next(s["input"] for s in S if G["accessors"][s["input"]]["count"] == T); tm = acc(tin)[:, 0]; dt = (tm[-1] - tm[0]) / (T - 1)
    L = {i: R.from_quat(np.tile(RQ[i].as_quat(), (T, 1))) for i in ORD}; P = {i: np.tile(RT[i], (T, 1)) for i in ORD}
    for c in an["channels"]:
        s = S[c["sampler"]]; i = c["target"]["node"]; v = acc(s["output"]); t = acc(s["input"])[:, 0]; k = c["target"]["path"]
        if k == "scale": assert np.abs(v - 1).max() < 1e-3, (nm, N[i]["name"]); continue
        if len(v) != T: j = np.clip(np.searchsorted(t, tm + 1e-5) - 1, 0, len(v) - 1); assert len(v) <= 2, (nm, len(v)); v = v[j]
        if k == "rotation": L[i] = R.from_quat(v)
        else: P[i] = v
    au = nm in moves.NAMES["P"]
    if au: tm, L, P = moves.pose(nm, "P", I, RQ, RT, ORD, PAR, grest, fk); T = len(tm); dt = tm[1]; tin = put(tm[:, None], "SCALAR"); an["channels"] = []          # authored, see ../../boss_duet/moves.py
    og, op = fk(L, P); cyc = max((L[i][0].inv() * L[i][-1]).magnitude() for i in ORD) < .03; to = nm in TOUCH or au; k = 0. if to else .5 if nm in SOFT else 1.; O = dict(L); hp = I["hips"]
    if k:
        # weight over the standing leg, hip up on that side
        s = np.tanh((op[I["foot.R"]][:, 1] - op[I["foot.L"]][:, 1]) / .03); s = smooth(s, 2.2, cyc)
        if cyc: s[-1] = s[0]
        yaw = R.from_quat(np.stack([0 * s, *(og[hp].as_quat()[:, [1, 3]].T[[0]]), 0 * s, og[hp].as_quat()[:, 3]], 1)); sh = yaw.apply(np.stack([s, 0 * s, 0 * s], 1)); roll = R.from_rotvec(yaw.apply(np.stack([0 * s, 0 * s, s], 1)) * np.radians(5.5) * k); pr = og[PAR[hp]]; P[hp] = P[hp] + pr.inv().apply(sh) * .022 * k
        L[hp] = pr.inv() * roll * pr * amp(O[hp], 1 + .25 * k); back = lambda f: R.from_rotvec(np.stack([0 * s, 0 * s, -s], 1) * np.radians(5.5) * k * f)
        L[I["spine"]] = back(.75) * lag(amp(O[I["spine"]], 1 + .25 * k), .8 * k, cyc); L[I["chest"]] = back(.55) * lag(amp(O[I["chest"]], 1 + .25 * k), 1.6 * k, cyc); m = mean(O[I["chest"]]); L[I["chest_up"]] = lag(O[I["chest_up"]] * R.from_rotvec((m.inv() * O[I["chest"]]).as_rotvec() * .45 * k), 2.6 * k, cyc)
        L[I["neck"]] = lag(O[I["neck"]], 2.2 * k, cyc); L[I["head"]] = lag(amp(O[I["head"]], 1 + .15 * k), 3.0 * k, cyc)
        gr, gp = fk(L, P); ex = np.zeros(T)
        for q in "LR": l = np.linalg.norm(RT[I["shin." + q]]) + np.linalg.norm(RT[I["foot." + q]]); ex = np.maximum(ex, np.linalg.norm(op[I["foot." + q]] - gp[I["thigh." + q]], axis=1) - np.maximum(l * .999, np.linalg.norm(op[I["foot." + q]] - op[I["thigh." + q]], axis=1)))
        P[hp] = P[hp] - pr.inv().apply(np.outer(np.maximum(ex, 0) * 1.15, UP)); gr, gp = fk(L, P)
        for q in "LR": ik(gr, gp, og, op, L, I["thigh." + q], I["shin." + q], I["foot." + q], op[I["foot." + q]], A([0, 0, 1.]))
    # shoulders rise and reach with the arm
    gr, gp = fk(L, P); ch = I["chest_up"]
    for q, sx in (("L", 1), ("R", -1)):
        u, sd, fo, ha = (I[b + q] for b in ("upperarm.", "shoulder.", "forearm.", "hand.")); dr = og[ch].inv().apply(og[u].apply(UP)); r0 = (grest(ch)[0].inv() * grest(u)[0]).apply(UP); el = np.arcsin(np.clip(dr[:, 1], -1, 1)) - np.arcsin(r0[1]); fw = np.arcsin(np.clip(dr[:, 2], -1, 1)) - np.arcsin(r0[2]); el = np.clip(el * .27, -.10, .50); fw = np.clip(fw * .20, -.22, .28)
        a = R.from_rotvec(np.stack([0 * el, -sx * fw, sx * el], 1)); L[sd] = a * O[sd]; gs = gr[ch] * L[sd]
        if to: gr, gp = fk(L, P); ik(gr, gp, og, op, L, u, fo, ha, op[ha], A([0, 0, 1.]))
        else: L[u] = gs.inv() * gr[ch] * og[ch].inv() * og[u]; L[fo] = lag(O[fo], 1.4 * k, cyc)                          # the arm keeps its aim from the chest
    gr, gp = fk(L, P)
    # wrists and fingers trail and overshoot
    kk = .35 if to else 1.
    for q, sx in (("L", 1), ("R", -1)):
        ha = I["hand." + q]; s = spring(gr[PAR[ha]] * L[ha], 34., .50, .60, cyc, dt); L[ha] = L[ha] * R.from_rotvec((((gr[PAR[ha]] * L[ha]).inv()) * s).as_rotvec() * kk); gr[ha] = gr[PAR[ha]] * L[ha]
        for n, f in enumerate(FI):
            i = I[f + "." + q]; p = PAR[i]; b = L[i]; t = gr[p] * b; s = spring(t, 40. - 1.6 * (n // 3), .42, (.30, .24, .20)[n % 3], cyc, dt, sub=4); L[i] = b * R.from_rotvec((t.inv() * s).as_rotvec() * kk); gr[i] = gr[p] * L[i]
    # roll shared along the limb
    for q in "LR":
        for p, t in (("upperarm.", "upperarm_twist."), ("thigh.", "thigh_twist.")): a = twist(RQ[I[p + q]].inv() * L[I[p + q]]); L[I[t + q]] = RQ[I[t + q]] * yrot(-.75 * np.clip(a, -2.2, 2.2))
        for p, t, m in (("hand.", "forearm_twist.", .55), ("foot.", "shin_twist.", .45)): a = twist(RQ[I[p + q]].inv() * L[I[p + q]]); L[I[t + q]] = RQ[I[t + q]] * yrot(m * np.clip(a, -2.2, 2.2))
    gr, gp = fk(L, P)
    # hanging and springy parts: dir = where the mass sits from the pivot (world at rest), w = rad/s, hang = how much gravity beats the parent
    for n, dr, w, z, mx, hang, push in (("arm_tip.L", (1, .4, 0), 26, .16, .24, 0, .8), ("arm_tip.R", (-1, .4, 0), 24, .16, .24, 0, .8), ("low_tip.L", (.55, -.8, 0), 23, .18, .16, 0, .7), ("low_tip.R", (-.55, -.8, 0), 25, .18, .16, 0, .7), ("vest_flap.L", (-.8, -.6, .4), 17, .22, .26, .2, 1.1), ("vest_flap.R", (.8, -.6, .4), 16, .22, .26, .2, 1.1),
                                       ("brace.L", (.15, -1, 0), 9.5, .13, .75, .8, 1.3), ("brace.R", (-.15, -1, 0), 8.8, .13, .75, .8, 1.3), ("pendant", (0, -1, .2), 14, .12, .6, .8, .9), ("rag", (0, -1, .1), 11, .15, .8, .7, 1.2)):
        i = I[n]; p = PAR[i]; base = gr[p] * L[i]; qq = base.as_quat(); up = R.from_quat(np.stack([0 * tm, qq[:, 1], 0 * tm, qq[:, 3] + 1e-9], 1)); tg = base * R.from_rotvec((base.inv() * up).as_rotvec() * hang); ac = accel(gp[i], cyc, dt); arm = tg.apply(unit(A(dr, float))); s = spring(tg, w, z, mx, cyc, dt, -np.cross(arm, ac) * push * 7.); L[i] = gr[p].inv() * s
    for n, w, z, mx, ga in (("belly", 27, .16, .013, .55), ("butt.L", 25, .16, .011, .5), ("butt.R", 24, .16, .011, .5)):                                       # slides, not turns: the game springs the belly's rotation itself
        i = I[n]; o = lti(-accel(gp[i], cyc, dt) * ga, w, z, cyc, dt)
        P[i] = P[i] + gr[PAR[i]].inv().apply(lim(o, mx))
    ng, np_ = fk(L, P); rep.append((nm, cyc, max(np.linalg.norm(np_[I["foot." + q]] - op[I["foot." + q]], axis=1).max() for q in "LR"), max(np.linalg.norm(np_[I["hand." + q]] - op[I["hand." + q]], axis=1).max() for q in "LR")))
    # write back
    ch = {(c["target"]["node"], c["target"]["path"]): c for c in an["channels"]}
    for i in ([j for j in ORD if j in SK["joints"]] if au else ORD):
        for path, new, old in (("rotation", L[i].as_quat(), O[i].as_quat()), ("translation", P[i], None)):
            if path == "rotation":
                if not au and L[i] is O.get(i) and N[i]["name"] not in NEW: continue
                s = np.sign((new[1:] * new[:-1]).sum(1)); s[s == 0] = 1; new = new.copy(); new[1:] *= np.cumprod(s)[:, None]
            elif N[i]["name"] not in ("hips", "belly", "butt.L", "butt.R") + (("Root",) if au else ()): continue
            S.append(dict(input=tin, output=put(new, "VEC4" if path == "rotation" else "VEC3"), interpolation="LINEAR"))
            if (i, path) in ch: ch[(i, path)]["sampler"] = len(S) - 1
            else: an["channels"].append(dict(sampler=len(S) - 1, target=dict(node=i, path=path)))
    use = sorted({c["sampler"] for c in an["channels"]}); m = {o: j for j, o in enumerate(use)}; an["samplers"] = [S[o] for o in use]
    for c in an["channels"]: c["sampler"] = m[c["sampler"]]
for r in rep: print("%-14s loop %d  foot moved %.1f mm  wrist moved %.1f mm" % (r[0], r[1], r[2] * 1000, r[3] * 1000))
G["buffers"] = [dict(byteLength=len(BIN))]; j = json.dumps(G, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4); BIN += b"\0" * (-len(BIN) % 4)
open(sys.argv[2], "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(BIN)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(BIN), b"BIN\0") + bytes(BIN))

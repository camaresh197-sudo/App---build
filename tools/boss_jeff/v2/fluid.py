"""Stage 0: python3 fluid.py RIG.glb OUT.glb   (numpy + scipy)
Same 57 moves, same length and beat, on a looser rig. RIG = the 63-bone jeff_boss.glb (git show 070793ca:godot/hula/art/jeff_boss.glb).
  1. de-snap: his arms used to jump between poses in 4-5 frames and then freeze; every arm, foot and body track is eased (as little as needed to pass a
     jerk limit, with a small overshoot) so one pose runs into the next.
  2. as Patrick (tools/boss_starfish/v2/fluid.py): spine wave, weight shift with the feet pinned by IK, shoulders that rise with the arms, forearm overlap,
     springy wrists and fingers, twist bones, jiggle, swinging hair, fringe, earrings, chains, plumes, cape edges.
Clips that touch Patrick or a prop (TOUCH) keep hips exactly and the hands where they meet something."""
import json, struct, sys
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import gaussian_filter1d
from scipy.signal import bilinear, lfilter
A = np.array; d = open(sys.argv[1], "rb").read(); n_ = struct.unpack("<I", d[12:16])[0]; G = json.loads(d[20:20 + n_]); BIN = bytearray(d[28 + n_:])
TOUCH = {"duo_blow", "duo_console", "duo_cuddle", "duo_dream", "duo_grope_jp", "duo_grope_pj", "duo_hipbump", "duo_makeout", "duo_pat_pj", "duo_punch", "duo_shit", "duo_spank_jp", "duo_spank_pj", "hat_tip", "groin_hit", "blow_kiss", "pillar_shit"}
SOFT = {"hit", "slapped", "knockout", "idle", "point", "wave", "slap", "walk", "wilt", "woe", "daydream", "double_take", "pillar_defeat", "pillar_stagger"}          # half strength
SNAP = {"slap", "slapped", "hit", "knockout", "pillar_cast", "pillar_throw", "pillar_stagger"}          # hits stay quick
LOOP = {"pillar_point", "pillar_beckon", "pillar_clap_sing", "pillar_dance_groove", "pillar_dance_disco", "pillar_dance_vogue", "pillar_dance_hype", "pillar_dance_spin"}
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
CU = "chest_up"; sys.path.insert(0, __file__.rsplit("/", 1)[0] if "/" in __file__ else "."); from atlas import BONES; import twerk, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../boss_duet")); import moves
NEW = {n: (p, None if h is None else g(*h)) for n, (p, h) in BONES.items()}
ibm = acc(SK["inverseBindMatrices"])
for n, (p, h) in NEW.items():
    if n in IX: continue
    a, b = grest(IX[p])
    if h is None:                                                                                    # twist bones sit on their limb bone, same axes
        i = len(N); N.append(dict(name=n, translation=[0., 0, 0], rotation=[0., 0, 0, 1])); IX[n] = i; PAR[i] = IX[p]; N[IX[p]].setdefault("children", []).append(i); ibm = np.vstack([ibm, ibm[SK["joints"].index(IX[p])]]); SK["joints"].append(i); continue
    N.append(dict(name=n, translation=list(map(float, a.inv().apply(h - b))), rotation=list(map(float, a.inv().as_quat())))); i = len(N) - 1; IX[n] = i; PAR[i] = IX[p]; N[IX[p]].setdefault("children", []).append(i); SK["joints"].append(i); m = np.eye(4); m[3, :3] = -h; ibm = np.vstack([ibm, m.ravel()])
MOVED = {IX[n] for n in ("neck", "shoulder.L", "shoulder.R", "cape.0")}; OFF = A(N[IX[CU]]["translation"])            # chest -> chest_up -> neck, shoulders, cape
for i in MOVED: N[IX["chest"]]["children"].remove(i); N[IX[CU]].setdefault("children", []).append(i); PAR[i] = IX[CU]; N[i]["translation"] = list(map(float, A(N[i]["translation"]) - OFF))
import hands                                                                                         # finger joints where the fingers bend, see hands.py
for n, h in sorted(hands.joints().items(), key=lambda x: x[0].split(".")[1]):
    i = IX[n]; r0, p0 = grest(i); a, b = grest(PAR[i]); N[i]["translation"] = list(map(float, a.inv().apply(h - b))); k = SK["joints"].index(i); m = ibm[k].reshape(4, 4).T.copy(); D = np.eye(4); D[:3, :3] = r0.as_matrix(); D[:3, 3] = p0; D2 = D.copy(); D2[:3, 3] = h; ibm = ibm.copy(); ibm[k] = (np.linalg.inv(D2) @ D @ m).T.ravel()
FJI = {IX[n] for n in hands.joints()}
for an in G["animations"]: an["channels"] = [c for c in an["channels"] if not (c["target"]["path"] == "translation" and c["target"].get("node") in FJI)]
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
def amp(r, k, cyc=False):
    """swing k times wider around its own slow drift (so full turns stay turns), at most 9 degrees extra"""
    b = R.from_quat(gauss(hemi(r), 9., cyc and (hemi(r)[0] @ hemi(r)[-1]) > 0)); return r * R.from_rotvec(lim((b.inv() * r).as_rotvec() * (k - 1), .16))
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
def hemi(r): q = r.as_quat().copy(); s = np.sign((q[1:] * q[:-1]).sum(1)); s[s == 0] = 1; q[1:] *= np.cumprod(s)[:, None]; return q
def gauss(x, s, cyc):
    if cyc: y = gaussian_filter1d(x[:-1], s, axis=0, mode="wrap"); return np.concatenate([y, y[:1]])
    return gaussian_filter1d(x, s, axis=0, mode="nearest")
def ease(r, s, cyc, k=.6):
    """gaussian ease of a rotation track; k puts part of the lost swing back as overshoot"""
    q = hemi(r); c = cyc and (q[0] @ q[-1]) > 0; y = R.from_quat(gauss(q, s, c)); d = gauss((y.inv() * r).as_rotvec(), s, c); return y * R.from_rotvec(d * k)
def jerk(p, cyc, dt): q = np.concatenate([p[-4:-1], p, p[1:4]]) if cyc else p; return np.sqrt(((np.diff(q, 3, axis=0) / dt ** 3) ** 2).sum(1).mean()) if len(q) > 4 else 0
SIG = (.6, .8, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.8)
def desnap(L, P, og, op, cyc, dt, nm, to):
    """step 1; returns new local tracks"""
    L, P = dict(L), dict(P); cap = 1.5 if nm in SNAP else 2.8; ch = I["chest"]; hp = I["hips"]; rt = I["Root"]
    mv = lambda x: np.ptp(x, axis=0).max() > 1e-5
    if not to:
        for s in SIG:
            if s > min(cap, 1.75) or jerk(op[ch], cyc, dt) < 350: break
            b = {i: ease(OL[i], s, cyc) if mv(OL[i].as_quat()) else OL[i] for i in (rt, hp, I["spine"], ch, I["neck"], I["head"])}; bp = {i: (gauss(OP[i], s, cyc and np.linalg.norm(OP[i][0] - OP[i][-1]) < .01) if mv(OP[i]) else OP[i]) for i in (rt, hp)}; L.update(b); P.update(bp); x = fk(L, P)[1][ch]
            if jerk(x, cyc, dt) < 700: break
        ft = {}; fr = dict(og)
        for q in "LR":                                                                              # feet: eased in the air, untouched on the ground
            f = I["foot." + q]; v = np.linalg.norm(np.gradient(op[f], axis=0), axis=1); w = ss(.004, .02, gauss(v[:, None], 1.0, cyc)[:, 0]); s = next((s for s in SIG[:7] if jerk(gauss(op[f], s, cyc), cyc, dt) < 700), 2.0); c2 = cyc and np.linalg.norm(op[f][0] - op[f][-1]) < .01
            ft[q] = op[f] + (gauss(op[f], s, c2) - op[f]) * w[:, None]; e = ease(og[f], s, cyc, .3); fr[f] = og[f] * R.from_rotvec((og[f].inv() * e).as_rotvec() * w[:, None])
        gr, gp = fk(L, P)
        for q in "LR": ik(gr, gp, fr, op, L, I["thigh." + q], I["shin." + q], I["foot." + q], ft[q], FW["thigh." + q])
        for n in ("hat", "cape.0", "cape.1", "cape.2", "toe.L", "toe.R"):
            if mv(OL[I[n]].as_quat()): L[I[n]] = ease(OL[I[n]], 1.0, cyc, .3)
        for q in "LR":
            u, fo, ha = I["upperarm." + q], I["forearm." + q], I["hand." + q]; sh = I["shoulder." + q]; cr = og[ch].inv() * og[u]; best = 0
            for s in SIG:
                if s > cap: break
                a, b = ease(cr, s, cyc), ease(OL[fo], s, cyc); x = a.apply(RT[fo]) + (a * b).apply(RT[ha]); best = s
                if jerk(x, cyc, dt) < 1500: break
            L[sh] = ease(OL[sh], best, cyc) if mv(OL[sh].as_quat()) else OL[sh]; gr, gp = fk(L, P); L[u] = gr[sh].inv() * gr[ch] * a; L[fo] = b; L[ha] = ease(OL[ha], best, cyc); SG.append(best)
            for f in FI:
                if mv(OL[I[f + "." + q]].as_quat()): L[I[f + "." + q]] = ease(OL[I[f + "." + q]], min(best, 1.2), cyc)
    else:                                                                                              # hands: eased in flight, exact where they slow, turn or rest
        gr, gp = fk(L, P)
        for q in "LR":
            u, fo, ha = I["upperarm." + q], I["forearm." + q], I["hand." + q]; loc = og[ch].inv().apply(op[ha] - op[ch])
            if not mv(loc): continue
            v = np.linalg.norm(loc[2:] - loc[:-2], axis=1) / 2; v = np.concatenate([v[:1], v, v[-1:]]); vm = np.minimum(v, np.minimum(np.append(v[1:], v[-1]), np.append(v[:1], v[:-1]))); mx = .012 + .16 * ss(.06, .22, vm); s = next((s for s in SIG if jerk(gauss(loc, s, cyc), cyc, dt) < 1500), 2.0); d = gauss(loc, s, cyc) - loc; mx = gauss(mx[:, None], .8, cyc)
            t_ = np.arange(len(v)); step = np.linalg.norm(np.diff(loc, axis=0), axis=1); pops = [t for t in range(len(step)) if step[t] > .40 and (min(step[max(t - 3, 0):t + 1]) < .15 or step[t] > .75) and min(step[t:t + 4]) < .15]          # one-frame teleports: spread over 7 frames
            for t in pops: mx = np.maximum(mx, 1.2 * np.exp(-((t_ - t - .5) / 2.6) ** 4)[:, None])
            if pops: s = max(s, 1.6); d = gauss(loc, s, cyc) - loc
            l = np.linalg.norm(d, axis=1, keepdims=True); d = d * (mx * np.tanh(l / mx) / np.maximum(l, 1e-9)); hr = dict(og); e = ease(og[ha], min(s, 1.2), cyc, .3); k = np.clip(mx / .17, 0, 1); hr[ha] = og[ha] * R.from_rotvec((og[ha].inv() * e).as_rotvec() * k); po = {**op}; ik(gr, gp, hr, po, L, u, fo, ha, og[ch].apply(loc + d) + op[ch], FW["upperarm." + q]); SG.append(s)
    return L, P
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
FI = [f + ".%d" % k for f in ("thumb", "index", "middle", "ring", "pinky") for k in (1, 2, 3)]; I = IX; rep = []; SG = []
FW = {b + q: grest(I[b + q])[0].inv().apply([0, 0, z]) for b, z in (("thigh.", 1.), ("upperarm.", -1.)) for q in "LR"}
for an in G["animations"]:
    nm = an["name"]; S = an["samplers"]; T = max(G["accessors"][s["input"]]["count"] for s in S); tin = next(s["input"] for s in S if G["accessors"][s["input"]]["count"] == T); tm = acc(tin)[:, 0]; dt = (tm[-1] - tm[0]) / (T - 1)
    L = {i: R.from_quat(np.tile(RQ[i].as_quat(), (T, 1))) for i in ORD}; P = {i: np.tile(RT[i], (T, 1)) for i in ORD}
    for c in an["channels"]:
        s = S[c["sampler"]]; i = c["target"]["node"]; v = acc(s["output"]); t = acc(s["input"])[:, 0]; k = c["target"]["path"]
        if k == "scale": assert np.abs(v - 1).max() < 1e-3, (nm, N[i]["name"]); continue
        if len(v) != T: j = np.clip(np.searchsorted(t, tm + 1e-5) - 1, 0, len(v) - 1); assert len(v) <= 2, (nm, len(v)); v = v[j]
        if k == "rotation": L[i] = R.from_quat(v)
        else: P[i] = v - OFF if i in MOVED else v
    au = nm == "twerk" or nm in moves.NAMES["J"]
    if au: tm, L, P = twerk.pose(I, RQ, RT, ORD, PAR, grest, fk) if nm == "twerk" else moves.pose(nm, "J", I, RQ, RT, ORD, PAR, grest, fk); T = len(tm); dt = tm[1]; tin = put(tm[:, None], "SCALAR"); an["channels"] = []          # authored, see twerk.py and ../../boss_duet/moves.py
    OL, OP = L, P; gap = max((L[i][0].inv() * L[i][-1]).magnitude() for i in ORD); cyc = gap < .03
    if nm in LOOP and not cyc:                                                                       # loops that did not meet: the last 8 frames bend onto frame 0
        w = ss(T - 9, T - 1, np.arange(T)); cyc = True
        for i in ORD: L[i] = L[i] * R.from_rotvec((L[i][-1].inv() * L[i][0]).as_rotvec()[None] * w[:, None]); P[i] = P[i] + (P[i][0] - P[i][-1]) * w[:, None]
    o0r, o0 = fk(L, P); to = nm in TOUCH or au; k = 0. if to else .5 if nm in SOFT else 1.; hp = I["hips"]; SG.clear(); L, P = (L, P) if au else desnap(L, P, o0r, o0, cyc, dt, nm, to); og, op = fk(L, P); O = dict(L)
    if k:
        # weight over the standing leg, hip up on that side
        s = np.tanh((op[I["foot.R"]][:, 1] - op[I["foot.L"]][:, 1]) / .03); s = smooth(s, 2.2, cyc)
        if cyc: s[-1] = s[0]
        yaw = R.from_quat(np.stack([0 * s, *(og[hp].as_quat()[:, [1, 3]].T[[0]]), 0 * s, og[hp].as_quat()[:, 3]], 1)); sh = yaw.apply(np.stack([s, 0 * s, 0 * s], 1)); roll = R.from_rotvec(yaw.apply(np.stack([0 * s, 0 * s, s], 1)) * np.radians(6.5) * k); pr = og[PAR[hp]]; P[hp] = P[hp] + pr.inv().apply(sh) * .026 * k
        L[hp] = pr.inv() * roll * pr * amp(O[hp], 1 + .30 * k, cyc); back = lambda f: R.from_rotvec(np.stack([0 * s, 0 * s, -s], 1) * np.radians(6.5) * k * f)
        L[I["spine"]] = back(.75) * lag(amp(O[I["spine"]], 1 + .35 * k, cyc), .8 * k, cyc); L[I["chest"]] = back(.55) * lag(amp(O[I["chest"]], 1 + .30 * k, cyc), 1.6 * k, cyc); c_ = O[I["chest"]]; b_ = R.from_quat(gauss(hemi(c_), 9., cyc and (hemi(c_)[0] @ hemi(c_)[-1]) > 0)); L[I["chest_up"]] = lag(O[I["chest_up"]] * R.from_rotvec(lim((b_.inv() * c_).as_rotvec() * .45 * k, .2)), 2.6 * k, cyc)
        L[I["neck"]] = lag(O[I["neck"]], 2.2 * k, cyc); L[I["head"]] = lag(amp(O[I["head"]], 1 + .20 * k, cyc), 3.0 * k, cyc)
        gr, gp = fk(L, P); ex = np.zeros(T)
        for q in "LR": l = np.linalg.norm(RT[I["shin." + q]]) + np.linalg.norm(RT[I["foot." + q]]); ex = np.maximum(ex, np.linalg.norm(op[I["foot." + q]] - gp[I["thigh." + q]], axis=1) - np.maximum(l * .999, np.linalg.norm(op[I["foot." + q]] - op[I["thigh." + q]], axis=1)))
        P[hp] = P[hp] - pr.inv().apply(np.outer(np.maximum(ex, 0) * 1.15, UP)); gr, gp = fk(L, P)
        for q in "LR": ik(gr, gp, og, op, L, I["thigh." + q], I["shin." + q], I["foot." + q], op[I["foot." + q]], FW["thigh." + q])
    # shoulders rise and reach with the arm
    gr, gp = fk(L, P); ch = I["chest_up"]
    for q, sx in (("L", 1), ("R", -1)):
        u, sd, fo, ha = (I[b + q] for b in ("upperarm.", "shoulder.", "forearm.", "hand.")); dr = og[ch].inv().apply(og[u].apply(UP)); r0 = (grest(ch)[0].inv() * grest(u)[0]).apply(UP); el = np.arcsin(np.clip(dr[:, 1], -1, 1)) - np.arcsin(r0[1]); fw = np.arcsin(np.clip(dr[:, 2], -1, 1)) - np.arcsin(r0[2]); el = np.clip(el * .27, -.10, .50); fw = np.clip(fw * .20, -.22, .28)
        a = R.from_rotvec(np.stack([0 * el, -sx * fw, sx * el], 1)); L[sd] = a * O[sd]; gs = gr[ch] * L[sd]
        if to: gr, gp = fk(L, P); ik(gr, gp, og, op, L, u, fo, ha, op[ha], FW["upperarm." + q])
        else: L[u] = gs.inv() * gr[ch] * og[ch].inv() * og[u]; L[fo] = lag(O[fo], 1.7 * k, cyc)                          # the arm keeps its aim from the chest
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
    for n, dr, w, z, mx, hang, push in (("mullet.1", (0, -1, -.3), 14, .22, .30, .35, .9), ("mullet.2", (0, -1, -.3), 11.5, .20, .42, .35, 1.0), ("earring.L", (0, -1, 0), 13, .10, .80, .9, 1.2), ("earring.R", (0, -1, 0), 12.4, .10, .80, .9, 1.2), ("pendant", (0, -1, .3), 13, .13, .45, .6, .8),
                                       ("fringe.F", (0, -1, .1), 12, .16, .60, .65, 1.1), ("fringe.B", (0, -1, -.1), 11.4, .16, .60, .65, 1.1), ("fringe.L", (.1, -1, 0), 11.7, .16, .60, .65, 1.1), ("fringe.R", (-.1, -1, 0), 12.3, .16, .60, .65, 1.1), ("plume", (.35, 1, -.4), 17, .15, .28, 0, .9),
                                       ("chain.L", (.3, -1, 0), 10.5, .13, .70, .7, 1.2), ("chain.R", (-.3, -1, 0), 11.2, .13, .70, .7, 1.2), ("tassel.L", (0, -1, .3), 12, .12, .80, .7, 1.1), ("tassel.R", (0, -1, .3), 12.6, .12, .80, .7, 1.1), ("wing.L", (.4, -1, 0), 8.5, .20, .34, .15, 1.0), ("wing.R", (-.4, -1, 0), 8.0, .20, .34, .15, 1.0)):
        i = I[n]; p = PAR[i]; base = gr[p] * L[i]; qq = base.as_quat(); up = R.from_quat(np.stack([0 * tm, qq[:, 1], 0 * tm, qq[:, 3] + 1e-9], 1)); tg = base * R.from_rotvec((base.inv() * up).as_rotvec() * hang); ac = accel(gp[i], cyc, dt); arm = tg.apply(unit(A(dr, float))); s = spring(tg, w, z, mx, cyc, dt, -np.cross(arm, ac) * push * 7.); L[i] = gr[p].inv() * s
    for n, w, z, mx, ga in (("glute.L", 27, .16, .010, .5), ("glute.R", 26, .16, .010, .5), ("pec.L", 31, .18, .006, .4), ("pec.R", 30, .18, .006, .4)):
        i = I[n]; o = lti(-accel(gp[i], cyc, dt) * ga, w, z, cyc, dt)
        P[i] = P[i] + gr[PAR[i]].inv().apply(lim(o, mx))
    ng, np_ = fk(L, P); rep.append((nm, cyc, max(np.linalg.norm(np_[I["foot." + q]] - o0[I["foot." + q]], axis=1).max() for q in "LR"), max(np.linalg.norm(np_[I["hand." + q]] - o0[I["hand." + q]], axis=1).max() for q in "LR"), max(SG, default=0), *[jerk(x[I["hand." + q]], cyc, dt) for q in "LR" for x in (o0, np_)]))
    # write back
    ch = {(c["target"]["node"], c["target"]["path"]): c for c in an["channels"]}
    for i in ([j for j in ORD if j in SK["joints"]] if au else ORD):
        for path, new, old in (("rotation", L[i].as_quat(), O[i].as_quat()), ("translation", P[i], None)):
            if path == "rotation":
                if not au and L[i] is OL[i] and N[i]["name"] not in NEW and i not in MOVED: continue
                s = np.sign((new[1:] * new[:-1]).sum(1)); s[s == 0] = 1; new = new.copy(); new[1:] *= np.cumprod(s)[:, None]
            elif i not in MOVED and N[i]["name"] not in ("Root", "hips", "glute.L", "glute.R", "pec.L", "pec.R"): continue
            S.append(dict(input=tin, output=put(new, "VEC4" if path == "rotation" else "VEC3"), interpolation="LINEAR"))
            if (i, path) in ch: ch[(i, path)]["sampler"] = len(S) - 1
            else: an["channels"].append(dict(sampler=len(S) - 1, target=dict(node=i, path=path)))
    use = sorted({c["sampler"] for c in an["channels"]}); m = {o: j for j, o in enumerate(use)}; an["samplers"] = [S[o] for o in use]
    for c in an["channels"]: c["sampler"] = m[c["sampler"]]
for r in rep: print("%-20s loop %d  foot moved %.1f cm  wrist moved %.1f cm  ease %.2f  hand jerk L %5.0f -> %5.0f  R %5.0f -> %5.0f" % (r[0], r[1], r[2] * 100, r[3] * 100, *r[4:]))
G["buffers"] = [dict(byteLength=len(BIN))]; j = json.dumps(G, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4); BIN += b"\0" * (-len(BIN) % 4)
open(sys.argv[2], "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(BIN)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(BIN), b"BIN\0") + bytes(BIN))

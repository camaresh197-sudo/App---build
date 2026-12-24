"""Stage 1: builds every part of the Wacky Chili Dog Guy and saves OUT.blend (rigged, unpainted) and OUT.npz (what the painter needs).
Usage: MPFB_DATA=.../mpfb2/src/mpfb/data blender -b --factory-startup -P geo.py -- OUT.blend"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import base as B, mesh as M, head as H, clothes as C, shoes, props
from atlas import TAGS, T, BODY, COAT, ACC, HAIR, BROW

OUT = (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])[0]; t0 = time.time(); say = lambda *a: print("%5.1fs" % (time.time() - t0), *a, flush=True); NB = len(B.BN)
headp, body, info = H.skin(T, B.col, B.HEAD["neck_01"][2] - B.SOLE - .15); info["eyes"] = H.eyes(headp, T); n1 = headp.n; bd = H.brows(headp, T, BROW, info); hairp = M.Part("Hair", NB); H.hair(hairp, T, HAIR, info); say("head", len(headp.F), "hair", len(hairp.F))
nskin = len(info["lip"]); shapes = {k: np.concatenate([d, np.zeros((n1 - nskin, 3)), bd[k]]) for k, d in info["D"].items()}
acc, fx, coat, fur = [M.Part(n, NB) for n in ("Acc", "FX", "Coat", "Fur")]
# shoes first: the jeans fall on them
up = [shoes.shoe(acc, s, T, ACC) for s in "lr"]; cv, cf, n = [], [], 0
for q in up:
    q = q + (q - q.mean(1, keepdims=True)) * .04; m, k = q.shape[:2]; cv.append(q.reshape(-1, 3)); cf += [[n + i * k + j, n + i * k + (j + 1) % k, n + (i + 1) * k + (j + 1) % k, n + (i + 1) * k + j] for i in range(m - 1) for j in range(k)]; n += m * k
f = C.bodyF; zmin = B.S[f][:, :, 2].min(1); f = f[(zmin < 1.1) & (zmin > .09)]; u = np.unique(f); iv = np.zeros(len(B.S), int); iv[u] = np.arange(len(u)) + n
V, F, U, W, il, ir = C.jeans(body, T, BODY, (np.concatenate(cv + [B.S[u]]), cf + [list(x) for x in iv[f]])); lips = []
for ids, ks, dz in ((il, range(29, 38), -.004), (ir, range(30, 38), .010)): i0 = int(np.argmin(abs(V[ids[:, 33], 2] - B.HEAD["calf_l"][2] - dz))); V, W, a, b = C.rip(V, F, U, W, ids, i0, list(ks)); lips.append((a, b, W[ids[i0, 33]]))
body.add(V, F, U, T["jeans"], W); [C.threads(body, T, BODY, a, b, w, 3 + i) for i, (a, b, w) in enumerate(lips)]; say("jeans", len(F))
tee = C.tee(body, T, BODY); I = C.coat(coat, T, COAT); flan = C.flannel(body, T, BODY, I["on"]); C.coat_api(I, [tee] + [q[0] for q in flan] + I["cols"]); C.sewn(coat, T, COAT, I); say("clothes", len(body.F), "coat", len(coat.F))
hr, mr, ix, pk = [B.HEAD[k + "_r"] for k in ("hand", "middle_01", "index_01", "pinky_01")]; bk = np.cross(ix - hr, pk - hr); bk = M.unit(bk if bk[2] > 0 else -bk)
P = props.build(acc, None, fx, T, ACC, I, None, dict(palm=hr * .25 + (ix + mr + pk) / 3 * .75 - bk * .012, palm_n=-bk)); say("props", len(acc.F))
Va, Fa = np.concatenate(acc.V), acc.F; Vc = np.concatenate(coat.V); av = BVHTree.FromPolygons([tuple(v) for v in Va] + [tuple(v) for v in Vc], [tuple(f) for f in Fa] + [tuple(i + len(Va) for i in q) for q, t in zip(coat.F, coat.T) if t == T["button"]]); lay = BVHTree.FromPolygons([tuple(v) for v in Vc], [tuple(q) for q, t in zip(coat.F, coat.T) if t in (T["collar"], T["pocket"])]); C.fur(fur, T, I["fur"], 11500, av, lay); say("fur", len(fur.F))
objs = dict(Head=headp, Body=body, Hair=hairp, Coat=coat, Fur=fur, Acc=acc, FX=fx)
# ambient occlusion per vertex, against everything but the fur
bvs = BVHTree.FromPolygons([tuple(v) for v in np.concatenate([np.concatenate(objs[k].V) for k in ("Head", "Body", "Hair", "Coat", "Acc")])], [tuple(int(i) + o for i in f) for k, o in zip(("Head", "Body", "Hair", "Coat", "Acc"), np.cumsum([0] + [objs[k].n for k in ("Head", "Body", "Hair", "Coat")])) for f in objs[k].F]); g = (1 + 5 ** .5) / 2; DR = []
for i in range(26): z = 1 - (i + .5) / 26; r = (1 - z * z) ** .5; DR.append((r * np.cos(6.28318 * i / g), r * np.sin(6.28318 * i / g), z))
DR = np.array(DR)
def ao(V, N):
    O = np.ones(len(V))
    for i, (v, nn) in enumerate(zip(V, N)):
        a = np.cross(nn, (0, 0, 1.) if abs(nn[2]) < .9 else (1., 0, 0)); a /= np.linalg.norm(a) + 1e-9; b = np.cross(nn, a); d = DR[:, :1] * a + DR[:, 1:2] * b + DR[:, 2:] * nn; o = Vector(v + nn * .0022); s = 0.
        for q in d: h = bvs.ray_cast(o, Vector(q), .16)[3]; s += 1 if h is None else min(1, (h / .16)) ** .6
        O[i] = s / len(DR)
    return O
npz = dict(TAGS=np.array(TAGS), landmarks=np.array([B.EYE_Z + B.SOLE, B.NECK_Z + B.SOLE, H.cz(0, 0, B.CHIN_Z)[2], H.cz(0, 0, B.MOUTH_Z)[2]]), eye=np.array([info["eyes"]["l"][0], info["eyes"]["r"][0]]), eye_r=info["eyes"]["l"][1], CC=H.CC); tris = 0; npz.update({k: np.array(v) for k, v in dict(hem=C.HEM, sh=B.HEAD["upperarm_l"], elb=B.HEAD["lowerarm_l"], hand=B.HEAD["hand_l"], knee=B.HEAD["calf_l"], ank=B.HEAD["foot_l"]).items()})
for k, p in objs.items():
    V, F, U, tg, W, N = p.arrays(); o = M.emit(p, B.col, B.BN, shapes=shapes if k == "Head" else None); md = o.modifiers.new("Armature", "ARMATURE"); md.object = B.ao; o.parent = B.ao; vn = np.zeros(len(V) * 3, np.float32); o.data.vertices.foreach_get("normal", vn); vn = vn.reshape(-1, 3); a = np.ones(len(V)) if k in ("FX", "Fur") else ao(V, vn)
    ti = np.array([(q[0], q[i], q[i + 1]) for q in F for i in range(1, len(q) - 1)]); tu = np.array([(q[0], q[i], q[i + 1]) for q in U for i in range(1, len(q) - 1)]); tt = np.array([t for q, t in zip(F, tg) for _ in range(len(q) - 2)]); tris += len(ti); npz.update({k + "_uv": tu.astype(np.float32), k + "_p": V[ti].astype(np.float32), k + "_n": vn[ti].astype(np.float32), k + "_ao": a[ti].astype(np.float32), k + "_tag": tt})
    if k == "Head": q = np.zeros((len(V), 3)); q[:nskin, 0], q[:nskin, 1] = info["lip"], info["lid"]; q[:nskin, 2] = H.scalp(V[:nskin]); npz["Head_ex"] = q[ti].astype(np.float32)
    say(k, len(V), "verts", len(ti), "tris")
B.ao["grips"] = json.dumps({**{k: [list(map(float, P[n](q))) for q in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))] for k, n in (('dog', 'dog'), ('con', 'console'), ('tap', 'phone_glow'), ('pistol', 'pistol'))}, 'mouth': [0., float(info['eyes']['l'][0][1]) - .012, float(npz['landmarks'][3])]})      # where hands take hold of things, for moves.py
np.savez(OUT.replace(".blend", ".npz"), **npz); bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True); say("total tris", tris)

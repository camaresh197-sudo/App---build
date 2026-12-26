"""Stage 3b, the small model: python3 lod.py g.npz TEXDIR OUTDIR TRIS TEXSIZE ao_0.npy ...  -> OUTDIR/{g,ao}.np? + textures
Each part is simplified with meshoptimizer (pip install meshoptimizer): vertices are a subset of the full model's, so weights, uv, normals, shading and face shapes carry over unchanged.
One error limit for all parts (metres, times EASE) is searched until the total fits TRIS. The filling under the hat is left out: do not hide this model's hat."""
import sys, os, ctypes, numpy as np, meshoptimizer as mo
from meshoptimizer._loader import lib
from PIL import Image
from rig import *
P_, Z_, FL_ = ctypes.c_void_p, ctypes.c_size_t, ctypes.c_float; SIMP = lib.meshopt_simplifyWithAttributes; SIMP.restype = Z_; SIMP.argtypes = [P_, P_, Z_, P_, Z_, Z_, P_, Z_, P_, Z_, P_, Z_, FL_, ctypes.c_uint, P_]      # the package forgets these
src, tex, out, want, size = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]); g = np.load(src); n = int(g["n"]); os.makedirs(out, exist_ok=True); full = None
for p in sys.argv[6:]: a = np.load(p); full = a if full is None else np.minimum(full, a)
off = np.r_[0, np.cumsum([len(g[f"{i}_V"]) for i in range(n)])]
#        how much rougher than the face a part may get
EASE = dict(BODY=1.6, mouth=.5, teeth=1.1, tongue=1.3, eye=.7, stache=1.15, glove=.95, boot=1.2, hat=1.1, vest=.55, lining=.8, gold=1.3, bow=1.1, limb=.8, wrap=1.5, bed=2.5, meat=1.8, cheese=1.8, lettuce=1.8, sole=1.6, leather=1.4, white=1.3)
UVW = dict(hat=.12, vest=.05)                                                   # stripes and embroidery stay where they are painted
def prep(i):
    q = lambda k: g[f"{i}_{k}"]; mesh, rect = map(str, q("m")); V, W, J = q("V"), q("W"), q("J"); b = BN[int(J[0, 0])]
    if b == "filling": return None
    ks = [k for k in g.files if k.startswith(f"{i}_K_")]; lid = b.startswith("lid"); w = np.zeros((len(V), NB)); np.put_along_axis(w, J.astype(int), W, 1)
    def pc(X, m): X = X - X.mean(0); u, s, vt = np.linalg.svd(X, full_matrices=False); m = min(m, int((s > s[0] * .02).sum())) if len(s) and s[0] > 1e-9 else 0; return X @ vt[:m].T
    AT = [(q("N"), .012), (full[off[i]:off[i + 1], None], .04 if rect in ("BODY", "hat") else .02), (q("UV"), UVW.get(rect, .012)), (pc(w, 8), .03)] + ([(pc(np.hstack([g[k] for k in ks]), 14), 1.0)] if ks else [])
    A = np.hstack([a * s for a, s in AT if a.shape[1]]).astype(np.float32); F = q("F").astype(np.uint32); lock = np.zeros(len(V), np.uint8)
    if rect == "BODY" and not lid:                                              # the face and the roll meet along open edges: those vertices stay
        _, r = np.unique(np.round(V / 2e-5).astype(np.int64), axis=0, return_inverse=True); r = r.ravel(); f = r[F.astype(int)]; e = np.sort(np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1); e = e[e[:, 0] != e[:, 1]]; u, c = np.unique(e, axis=0, return_counts=True); lock[np.isin(r, u[c == 1])] = 1
    ease = EASE[rect] * (.62 if mesh == "Taquito_face" and rect == "BODY" and not lid else 1.0)
    if rect == "lining": V = V + q("N") * .0035                                # coarser cloth needs more room between its two sides
    return dict(V=np.ascontiguousarray(V, np.float32), A=np.ascontiguousarray(A), F=np.ascontiguousarray(F), lock=lock, ease=ease)
PR = [prep(i) for i in range(n)]
def run(e):
    R = []
    for p in PR:
        if p is None: R.append(None); continue
        d = np.zeros(p["F"].size, np.uint32); at = p["A"]; ones = np.ones(at.shape[1], np.float32); q = lambda x: x.ctypes.data
        m = SIMP(q(d), q(p["F"]), d.size, q(p["V"]), len(p["V"]), 12, q(at), at.strides[0], q(ones), at.shape[1], q(p["lock"]), 0, e * p["ease"], mo.SIMPLIFY_ERROR_ABSOLUTE, None); F = d[:m].reshape(-1, 3).astype(int); V = p["V"]; R.append(F[np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) > 1e-10])
    return R, sum(len(r) for r in R if r is not None)
lo, hi = 1e-5, .05
for _ in range(16):
    e = (lo * hi) ** .5; R, t = run(e); lo, hi = (lo, e) if t <= want else (e, hi)
R, t = run(hi); Z, ao, j, tally = {}, [], 0, {}
for i, F in enumerate(R):
    if F is None or not len(F): continue
    u, r = np.unique(F, return_inverse=True); m = tuple(map(str, g[f"{i}_m"])); tally[m] = tally.get(m, 0) + len(F); Z[f"{j}_F"] = r.reshape(-1, 3); Z[f"{j}_m"] = g[f"{i}_m"]; Z[f"{j}_V"] = PR[i]["V"][u].astype(float)
    for k in g.files:
        if k.startswith(f"{i}_") and k.split("_", 1)[1] not in ("F", "m", "V"): Z[f"{j}_" + k.split("_", 1)[1]] = g[k][u]
    ao.append(full[off[i]:off[i + 1]][u]); j += 1
np.savez(f"{out}/g.npz", n=j, **Z); np.save(f"{out}/ao.npy", np.concatenate(ao)); print("limit %.2f mm" % (hi * 1e3), "tris", t, "parts", j); print({" ".join(k): v for k, v in sorted(tally.items(), key=lambda x: -x[1])})
for nm in ("body_albedo", "body_normal", "body_orm", "cloth_albedo", "cloth_normal", "cloth_orm"):
    im = np.asarray(Image.open(f"{tex}/{nm}.png").convert("RGB")); f = im.shape[0] // size; Image.fromarray(np.round(im.reshape(size, f, size, f, 3).mean((1, 3))).astype(np.uint8)).save(f"{out}/{nm}.png")

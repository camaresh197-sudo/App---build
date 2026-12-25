"""Parts as functions P(u, v) -> metres; the same function makes the mesh, its normals and the texel positions the painters use, so nothing needs a bake.
Author space = the control rig of hero3d.gd at rest with the shoulders at 0.70 rad (rest.json, written by dump_rest.gd): x+ = side "r", y up, z = front."""
import json, struct, io, os
import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator as PC
from scipy.spatial import cKDTree
from PIL import Image
A = np.asarray; HERE = os.path.dirname(os.path.abspath(__file__)); REST = json.load(open(HERE + "/rest.json"))
JN = lambda n: A(REST[n][9:12], float)
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
g2 = lambda x, s: np.exp(-(np.asarray(x) / s) ** 2)
def srgb(h): return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
def mix(a, b, w): w = np.clip(np.asarray(w), 0, 1)[..., None]; return a * (1 - w) + b * w
_r = np.random.default_rng(5); VOL = _r.normal(size=(24, 24, 24))
def noise(P, f, o=0): Q = P.reshape(-1, 3); return nd.map_coordinates(VOL, [(Q[:, i] * f + 7.3 * i + o) % 24 for i in range(3)], order=1, mode="grid-wrap").reshape(P.shape[:-1]) * .8
def fbm(P, f): return noise(P, f) * .55 + noise(P, f * 2.1, 3) * .3 + noise(P, f * 4.3, 9) * .15
def st(X, Y): return np.stack([X, Y, 0 * X], -1)
def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
def curve(*k): k = A(k, float); f = PC(k[:, 0], k[:, 1:], axis=0); return lambda x: (lambda y: y[..., 0] if y.shape[-1] == 1 else y)(f(np.clip(x, k[0, 0], k[-1, 0])))
_HL = curve((0, .124), (14, .125), (28, .132), (42, .134), (52, .120), (60, .097), (66, .073), (70.5, .040), (73.5, -.012), (76, -.022), (87, -.024), (90, .012), (94, .056), (99, .068), (113, .068), (121, .036), (128, -.010), (137, -.050), (152, -.080), (180, -.090))
def hairline(P):
    """head frame -> metres above the hairline (negative = bare skin), angle round the head in degrees (0 = front). A short charro cut: open temples, sideburns to the middle of the ear, clear of the ear, tapered nape"""
    ph = np.degrees(np.arctan2(np.abs(P[..., 0]), P[..., 2] + .03)); return P[..., 1] - _HL(ph), ph
def sup(th, n): c, s = np.cos(th), np.sin(th); return np.sign(s) * np.abs(s) ** (2 / n), np.sign(c) * np.abs(c) ** (2 / n)          # (side, front) of a superellipse, angle 0 = front


class Atlas:
    def __init__(s, N): s.N = N; s.al = np.zeros((N, N, 4), np.float32); s.no = np.zeros((N, N, 3), np.float32); s.no[..., 2] = 1; s.orm = np.zeros((N, N, 3), np.float32); s.al[..., :3] = .3; s.orm[..., 0] = 1; s.orm[..., 1] = .7; s.rect = {}; s.todo = []
    def want(s, key, w, h, paint, P): s.todo.append((key, int(w), int(h), paint, P))
    def pack(s):
        g = 6; sk = [(0, 0, s.N)]                                                                    # skyline: (x, y, width)
        for key, w, h, paint, P in sorted(s.todo, key=lambda t: (-t[2], -t[1])):
            W, H = w + g, h + g; best = None
            for i, (x, y, ww) in enumerate(sk):
                if x + W > s.N: break
                yy, k, left = 0, i, W
                while left > 0: yy = max(yy, sk[k][1]); left -= sk[k][2]; k += 1
                if yy + H <= s.N and (best is None or (yy, x) < best[:2]): best = (yy, x)
            assert best, ("atlas full at", key, w, h)
            y, x = best; s.rect[key] = (x + g // 2, y + g // 2, w, h); new = []
            for a, b, c in sk:
                if a + c <= x or a >= x + W: new.append((a, b, c)); continue
                if a < x: new.append((a, b, x - a))
                if a + c > x + W: new.append((x + W, b, a + c - x - W))
            new.append((x, y + H, W)); sk = sorted(new)
        s.used = max(y for _, y, _ in sk) / s.N
    def paint(s):
        for key, w, h, paint, P in s.todo:
            x, y, _, _ = s.rect[key]; pad = 3
            U, V = np.meshgrid((np.arange(-pad, w + pad) + .5) / w, (np.arange(-pad, h + pad) + .5) / h); uc, vc = np.clip(U, 0, 1), np.clip(V, 0, 1); Q = P(uc, vc)
            r = paint(uc, vc, Q); al, he, ro = r[0], r[1], r[2]; me = r[3] if len(r) > 3 else 0 * he; ao = r[4] if len(r) > 4 else 1 + 0 * he; a = r[5] if len(r) > 5 else 1 + 0 * he
            dx = np.maximum(np.linalg.norm(np.gradient(Q, axis=1), axis=2), 2e-5); dy = np.maximum(np.linalg.norm(np.gradient(Q, axis=0), axis=2), 2e-5); mx, my = np.median(dx), np.median(dy); dx = np.clip(dx, mx * .35, None); dy = np.clip(dy, my * .35, None)
            gx = np.clip(np.gradient(he, axis=1) / dx, -1.4, 1.4); gy = np.clip(np.gradient(he, axis=0) / dy, -1.4, 1.4); n = unit(np.stack([-gx, gy, np.ones_like(he)], -1))
            sl = (slice(y - pad, y + h + pad), slice(x - pad, x + w + pad)); s.al[sl] = np.concatenate([np.clip(al, 0, 1), np.broadcast_to(a, he.shape)[..., None]], -1); s.no[sl] = n; s.orm[sl] = np.stack([np.broadcast_to(np.clip(k, 0, 1), he.shape) for k in (ao, ro, me)], -1)
    def uv(s, key, u, v): x, y, w, h = s.rect[key]; return np.stack([(x + u * w) / s.N, (y + v * h) / s.N], -1)


class Mesh:
    """one glTF primitive: grids are appended, mirrored copies share the texture"""
    def __init__(s): s.V, s.N, s.T, s.UV, s.J, s.W, s.F, s.n, s.log, s.q = [], [], [], [], [], [], [], 0, {}, []
    def grid(s, *a, **k): s.q.append((a, k))                                                             # built after the atlas is packed
    def _grid(s, name, key, atlas, P, nu, nv, weights, mirror=False, face="row", inn=False, sub=None, us=None, vs=None):
        """which way is out: face = "row" away from the middle of each ring, a vector, or a function X -> inside point; inn = the inner face of a shell. sub = (u0, u1, v0, v1) texture window"""
        us = np.linspace(0, 1, nu + 1) if us is None else us; vs = np.linspace(0, 1, nv + 1) if vs is None else vs; nu, nv = len(us) - 1, len(vs) - 1
        U, V = np.meshgrid(us, vs); e = 2e-3
        X = P(U, V); lo = lambda a: np.clip(a - e, 0, 1); hi = lambda a: np.clip(a + e, 0, 1); du = P(hi(U), V) - P(lo(U), V); dv = P(U, hi(V)) - P(U, lo(V)); N = np.cross(dv, du)
        L = np.linalg.norm(N, axis=2); bad = L < 1e-10
        if bad.any():                                                                                    # poles & collapsed verts: borrow neighbor normal/tangent
            for r, c in zip(*np.nonzero(bad)):
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1)):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr <= nv and 0 <= cc <= nu and not bad[rr, cc]:
                        N[r, c] = N[rr, cc]
                        if np.linalg.norm(du[r, c]) < 1e-9: du[r, c] = du[rr, cc]
                        break
                if np.linalg.norm(N[r, c]) < 1e-10:
                    N[r, c] = np.array([0.0, 1.0, 0.0])
        N = unit(N); D_ = X - X.mean(1, keepdims=True) if isinstance(face, str) else X - face(X) if callable(face) else A(face, float); flip = bool(((N * D_).sum(-1)).sum() < 0) != inn; N = N * (-1 if flip else 1); T = unit(du - (du * N).sum(-1, keepdims=True) * N); w = np.sign((np.cross(N, T) * -dv).sum(-1)); w[w == 0] = 1
        x0, x1, y0, y1 = sub or (0, 1, 0, 1); uv = atlas.uv(key, x0 + U * (x1 - x0), y0 + V * (y1 - y0)); i = np.arange((nu + 1) * (nv + 1)).reshape(nv + 1, nu + 1); a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel()
        F = np.concatenate([np.stack([a, c, b], 1), np.stack([b, c, d], 1)]);  F = F[:, ::-1] if flip else F
        f = lambda q: q.reshape(-1, q.shape[-1]); s.raw(name, f(X), f(N), np.concatenate([f(T), w.reshape(-1, 1)], 1), f(uv), F, weights, mirror)
    def raw(s, name, X, N, T, uv, F, weights, mirror=False):
        for m in ((1, -1) if mirror else (1,)):
            k = A([m, 1, 1]); X_, N_, T_ = X * k, N * k, np.concatenate([T[:, :3] * k, T[:, 3:] * m], 1); F_ = F if m > 0 else F[:, ::-1]
            q = X_[F_]; ar = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1); F_ = F_[ar > 1e-8]
            j, w = weights(X, "r" if m > 0 else "l"); s.V.append(X_); s.N.append(N_); s.T.append(T_); s.UV.append(uv); s.J.append(j); s.W.append(w); s.F.append(F_ + s.n); s.n += len(X_); s.log[name] = s.log.get(name, 0) + len(F_)
    def done(s):
        for a, k in s.q: s._grid(*a, **k)
        s.q = []; return [np.concatenate(x) for x in (s.V, s.N, s.T, s.UV, s.J, s.W, s.F)]


BONES = [b for b in REST if b != "_"]; BI = {b: i for i, b in enumerate(BONES)}
def pack_w(n, d):
    """{bone: weight array} -> 4 strongest"""
    k = list(d); M = np.stack([np.broadcast_to(d[b], (n,)) for b in k], 1).astype(float); ids = A([BI[b] for b in k]); o = np.argsort(-M, axis=1)[:, :4]; w = np.take_along_axis(M, o, 1); j = ids[o]
    if w.shape[1] < 4: z = 4 - w.shape[1]; w = np.pad(w, ((0, 0), (0, z))); j = np.pad(j, ((0, 0), (0, z)))
    j = np.where(w > 1e-4, j, 0); w = np.where(w > 1e-4, w, 0); return j, w / w.sum(1, keepdims=True)
def rigid(b): return lambda X, s: pack_w(len(X), {b.replace("$", s): 1.})
def chain(x, stops):
    """[(bone, x where it hands over to the next, half width)] -> {bone: w}, x ascending"""
    d = {}; left = np.ones_like(x)
    for b, at, h in stops[:-1]: g = ss(at - h, at + h, x); d[b] = d.get(b, 0) + left * (1 - g); left = left * g
    b = stops[-1][0]; d[b] = d.get(b, 0) + left; return d


def png(a): b = io.BytesIO(); Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(b, "PNG", optimize=True); return b.getvalue()
def write_glb(path, meshes, mats, images):
    """meshes = [(name, [(Mesh.done(), material index)])]"""
    B = bytearray(); bv, ac = [], []
    def view(b, tgt=None): 
        while len(B) % 4: B.append(0)
        bv.append(dict(buffer=0, byteOffset=len(B), byteLength=len(b), **({"target": tgt} if tgt else {}))); B.extend(b); return len(bv) - 1
    def acc(a, ct, ty, tgt=None, mm=False): i = view(a.tobytes(), tgt); ac.append(dict(bufferView=i, componentType=ct, count=len(a), type=ty, **(dict(min=a.min(0).tolist(), max=a.max(0).tolist()) if mm else {}))); return len(ac) - 1
    nodes, G = [], []
    for b in BONES:
        r = A(REST[b], float); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = r[:3], r[3:6], r[6:9], r[9:12]; nodes.append(dict(name=b, matrix=M.T.ravel().tolist())); G.append(np.linalg.inv(M).T.ravel())
    ibm = acc(A(G, np.float32), 5126, "MAT4"); nb = len(BONES); nodes.append(dict(name="HeroOutfit", children=list(range(nb)))); top = [nb]; ms = []
    for name, prims in meshes:
        pr = []
        for (V, N, T, UV, J, W, F), mi in prims:
            f = np.float32; at = dict(POSITION=acc(V.astype(f), 5126, "VEC3", 34962, True), NORMAL=acc(N.astype(f), 5126, "VEC3", 34962), TANGENT=acc(T.astype(f), 5126, "VEC4", 34962), TEXCOORD_0=acc(UV.astype(f), 5126, "VEC2", 34962), JOINTS_0=acc(J.astype(np.uint16), 5123, "VEC4", 34962), WEIGHTS_0=acc(W.astype(f), 5126, "VEC4", 34962))
            pr.append(dict(attributes=at, indices=acc(F.astype(np.uint32).ravel(), 5125, "SCALAR", 34963), material=mi))
        ms.append(dict(name=name, primitives=pr)); nodes.append(dict(name=name, mesh=len(ms) - 1, skin=0)); top.append(len(nodes) - 1)
    im = [dict(name=n, mimeType="image/png", bufferView=view(b)) for n, b in images]
    G_ = dict(asset=dict(version="2.0", generator="hero_outfit"), scene=0, scenes=[dict(nodes=top)], nodes=nodes, meshes=ms, skins=[dict(joints=list(range(nb)), inverseBindMatrices=ibm, skeleton=nb)], accessors=ac, bufferViews=bv, materials=mats, images=im, textures=[dict(source=i, sampler=0) for i in range(len(im))], samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)], buffers=[dict(byteLength=0)])
    while len(B) % 4: B.append(0)
    G_["buffers"][0]["byteLength"] = len(B); js = json.dumps(G_, separators=(",", ":")).encode(); js += b" " * (-len(js) % 4)
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(B)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(B), 0x004E4942) + bytes(B))


# ---- embroidery: strokes = (n, 3) points (x, y, half width) in metres
def stroke(p, w0, w1=None, n=40, bulge=False):
    p = A(p, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; t = np.linspace(0, d[-1], n); q = np.stack([np.interp(t, d, p[:, i]) for i in (0, 1)], 1); k = t / d[-1]; w = w0 * np.sin(np.pi * np.clip(k * .96 + .02, 0, 1)) ** .8 if bulge else w0 + ((w0 if w1 is None else w1) - w0) * k; return dens(np.c_[q, w])
def dens(p, e=.0007): d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))]; t = np.linspace(0, d[-1], max(len(p), int(d[-1] / e))); return np.stack([np.interp(t, d, p[:, i]) for i in range(3)], 1)
def spiral(c, r, a0, turns, w, hand=1, n=46): k = np.linspace(0, 1, n); a = a0 + hand * turns * 2 * np.pi * k; rr = r * (1 - .86 * k ** .8); return np.r_[dens(np.c_[c[0] + rr * np.cos(a), c[1] + rr * np.sin(a), w * (1 - .45 * k)]), [[c[0], c[1], w * 1.5]]]
def leaf(p, ang, L, w, bend=.25): k = np.linspace(0, 1, 18); x = k * L; y = bend * L * np.sin(np.pi * k) * .6; c, s = np.cos(ang), np.sin(ang); return dens(np.c_[p[0] + c * x - s * y, p[1] + s * x + c * y, w * np.sin(np.pi * np.clip(k * .93 + .05, 0, 1)) ** .75])
def flower(c, r, n=6, a0=0.): return np.concatenate([leaf((c[0] + .25 * r * np.cos(a), c[1] + .25 * r * np.sin(a)), a, r * .8, r * .27, 0) for a in a0 + np.arange(n) * 2 * np.pi / n] + [np.array([[c[0], c[1], r * .24]])])
def vine(L, half, period, w=.0011):
    """a scrolling vine along x, 0..L, within +-half"""
    x = np.linspace(0, L, max(60, int(L / period * 60))); o = [np.c_[x, half * .42 * np.sin(2 * np.pi * x / period), 0 * x + w]]; n = int(round(L / period * 2))
    for i in range(n):
        s = 1 if i % 2 == 0 else -1; c = (period * (i / 2 + .25), -s * half * .30); r = min(half * .52, period * .21)
        o += [spiral(c, r, s * np.pi * .5, 1.35, w, -s), leaf((c[0] + period * .20, s * half * .10), s * 1.15, half * .75, half * .17, -.25 * s), leaf((c[0] - period * .16, s * half * .50), s * 2.3, half * .5, half * .13, .25 * s), A([[c[0] + period * .06, s * half * .80, half * .09]])]
    return np.concatenate(o)
def mirror(s): return np.concatenate([s, s * [-1, 1, 1]])
def sew(X, Y, S, soft=.0004, h=.0011):
    """-> coverage 0..1, height (m), thread shade"""
    S = A(S); t = cKDTree(S[:, :2]); R = S[:, 2].max() + soft * 2; q = np.stack([X.ravel(), Y.ravel()], 1); d, i = t.query(q, k=min(6, len(S)), distance_upper_bound=R * 1.6); w = np.r_[S[:, 2], 0][i]; e = np.where(np.isfinite(d), w - d, -1.); b = e.argmax(1); r = np.arange(len(q)); e_, w_ = e[r, b], np.maximum(w[r, b], 1e-5)
    c = ss(-soft, soft, e_).reshape(X.shape); hh = h * np.sqrt(np.clip(1 - (1 - np.clip(e_ / w_, 0, 1)) ** 2, 0, 1)).reshape(X.shape); a = (i[r, b] * 1.7).reshape(X.shape); return c, hh, a
GOLD, GOLD_D = srgb("efbd55"), srgb("8f5a1c")
def gild(al, he, ro, me, ao, X, Y, S, h=.0011, col=GOLD, soft=.0004):
    """gold thread over cloth: raised satin stitch, a dark line round it"""
    c, hh, a = sew(X, Y, S, soft, h); sh = .5 + .5 * np.sin((X * .8 + Y) * 2 * np.pi / .0021 + a); g = mix(GOLD_D * (col / GOLD), col, .45 + .40 * sh + .35 * hh / h); ed = nd.gaussian_filter(c, 2.2) * (1 - c); al = al * (1 - .75 * np.clip(ed * 2, 0, 1))[..., None]; return mix(al, g, c), he + hh + .00012 * c * sh, ro * (1 - c) + .40 * c, me * (1 - c) + .30 * c, ao * (1 - .35 * np.clip(ed * 2, 0, 1))

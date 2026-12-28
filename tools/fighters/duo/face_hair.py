"""Beard and lashes, each its own mesh over the skin: hide, recolour or swap them. (Brows are painted into the skin.)"""
import numpy as np
import trace as tr

LAYERS = ((.08, .05, .86), (.24, .36, .98))      # two close layers of root stubble: how far out, how long a hair must be to reach it, shade


def shell(mesh, name, V, VN, T, TUV, keep, off, mat):
    faces = np.nonzero(keep)[0]; u, inv = np.unique(T[faces], return_inverse=True); return mesh(name, V[u] + off[u], inv.reshape(-1, 3), TUV[faces].reshape(-1, 2), mat, normals=VN[u])


def build(mesh, material, image, P, V, VN, T, TUV, f, d):
    den, thick = f["beard"], f["thick"]; corner = np.hypot(np.abs(V[:, 0]) - 62 * tr.PX, V[:, 2] - tr.fz(517)); thick = thick * np.clip((corner - .0025) / .006, 0, 1) * (V[:, 1] < -.1) + thick * (V[:, 1] >= -.1); keep = (den[T].max(1) > .04); tex = image(P("beard")); down = np.array([0, 0, -1.0]); lo, hi = np.load(P("x").replace("x.png", "beard_uv.npy")); BUV = (TUV - lo) / (hi - lo)
    for i, (k, cut, shade) in enumerate(LAYERS):
        off = VN * (thick * k + .0003)[:, None] + down * (thick * .30 * k * k)[:, None]; shell(mesh, "beard%d" % i, V, VN, T, BUV, keep & (thick[T].max(1) * k > .0002), off, material("beard%d" % i, tex, cut=cut, rough=.66, tint=shade, spec=.2))
    tufts(mesh, material, image, P, V, VN, T, BUV, den, f["thick"]); lashes(mesh, material, image, P, d); lid_edges(mesh, material, image, P, d)


def tufts(mesh, material, image, P, V, VN, T, TUV, den, thick):
    """the beard itself: thousands of little tapered tufts of hairs, each the colour of the painted beard where it grows"""
    rng = np.random.default_rng(11); A = V[T]; area = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1) * np.clip(den[T].mean(1) - .48, 0, 1)
    k = rng.choice(len(T), 90000, p=area / area.sum()); b = rng.dirichlet([1, 1, 1], len(k)); R = (V[T[k]] * b[:, :, None]).sum(1)
    N = (VN[T[k]] * b[:, :, None]).sum(1); N /= np.linalg.norm(N, axis=1, keepdims=True); U = (TUV.reshape(len(T), 3, 2)[k] * b[:, :, None]).sum(1); D = (den[T[k]] * b).sum(1); H = (thick[T[k]] * b).sum(1)
    cell, pick, r = {}, [], .00152
    for i, p in enumerate(R):                                                   # even spacing
        g = tuple((p // r).astype(int)); near = [m for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for m in cell.get((g[0] + dx, g[1] + dy, g[2] + dz), ())]
        if all(np.linalg.norm(p - R[m]) > r for m in near): pick.append(i); cell.setdefault(g, []).append(i)
    R, N, U, D, H = R[pick], N[pick], U[pick], D[pick], H[pick]; n = len(R)
    img = image(P("beard")); w_, h_ = img.size; px = np.array(img.pixels[:], np.float32).reshape(h_, w_, 4)[..., :3]
    col = px[np.clip((U[:, 1] * h_).astype(int), 0, h_ - 1), np.clip((U[:, 0] * w_).astype(int), 0, w_ - 1)] ** 2.2 / .62
    x, z = R[:, 0], R[:, 2]; mous = (np.abs(x) < .032) & (z > tr.fz(502)) & (z < tr.fz(470)) & (R[:, 1] < -.12); sx = np.where(x > 0, 1.0, -1.0)
    d = np.stack([sx * np.clip(np.abs(x) / .06, 0, 1) * .25, np.zeros(n), -np.ones(n)], 1); d[mous] = np.stack([sx[mous] * (.35 + np.abs(x[mous]) / .025), np.zeros(mous.sum()), -np.full(mous.sum(), .75)], 1)
    under = N[:, 2] < -.45; d[under] = np.stack([sx[under] * .25, np.ones(under.sum()), np.zeros(under.sum())], 1)
    d -= N * (d * N).sum(1)[:, None]; d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9); side = np.cross(N, d)
    turn = rng.normal(0, .38, n); d = d * np.cos(turn)[:, None] + side * np.sin(turn)[:, None]; side = np.cross(N, d)
    L = np.clip(H * .85 + .0026, .0024, .0085) * rng.uniform(.75, 1.3, n) * np.clip(.45 + D, 0, 1); L[mous] = np.clip(L[mous] * 1.35, .004, .0085)
    burn = (np.abs(x) > .058) & (z > tr.fz(478)); L[burn] = rng.uniform(.0050, .0085, burn.sum()); D = np.where(burn, np.maximum(D, .6), D)
    chin = np.clip((tr.fz(535) - z) / .012, 0, 1); L *= 1 + .35 * chin; L = np.minimum(L, .0105)
    top_ = mous & (z > tr.fz(480)); L[top_] *= .62
    corner = np.hypot(np.abs(x) - 62 * tr.PX, z - tr.fz(517)); L *= np.clip((corner - .001) / .006, .25, 1); wide = .0036 * np.clip(.15 + D, 0, 1) * rng.uniform(.8, 1.2, n)
    lift = rng.uniform(.22, .62, n); lift[mous] = rng.uniform(.5, 1.05, mous.sum()); lift[top_] = rng.uniform(.10, .28, top_.sum()); lift[under] = rng.uniform(.18, .42, under.sum()); lift = lift[:, None]; root = R + N * .00015; mid = root + d * (L * .52)[:, None] + N * (L[:, None] * .52 * np.sin(lift) * 1.2); tip = root + d * (L[:, None] * np.cos(lift)) + N * (L[:, None] * np.sin(lift))
    rows = [(root, 1.0), (mid, .9), (tip, .55)]; Vv = np.stack([p + side * (wide * f * s_)[:, None] for p, f in rows for s_ in (-.5, .5)], 1).reshape(-1, 3)
    shade = 1 + rng.normal(0, .10, n); gold = (rng.random(n) < .07) & ((np.abs(x) < .035)); col = col * shade[:, None]; col[gold] *= [1.22, 1.14, 1.02]
    lum = col @ [.3, .6, .1]; col *= np.minimum(1, np.percentile(lum, 93) / np.maximum(lum, 1e-6))[:, None]      # no near-white flecks
    col *= (1 - .38 * np.clip((-N[:, 2] - .15) / .5, 0, 1))[:, None]      # darker under the chin, as in the picture
    tone = np.repeat(col, 6, 0) * np.tile([.80, .80, 1.0, 1.0, 1.12, 1.12], n)[:, None]
    c = rng.integers(0, 8, n); F, uv = [], []
    for i in range(n):
        u0, u1 = c[i] / 8 + .004, (c[i] + 1) / 8 - .004
        for row, (v0, v1) in enumerate(((1.0, .5), (.5, .004))):
            a_ = i * 6 + row * 2; F.append([a_, a_ + 2, a_ + 3, a_ + 1]); uv += [[u0, v0], [u0, v1], [u1, v1], [u1, v0]]
    mesh("tufts", Vv, F, uv, material("tufts", image(P("tuft")), cut=.30, rough=.6, spec=.14, vcol=True), normals=np.repeat(N, 6, 0), tone=tone); print("BEARD tufts", n, "triangles", n * 4)


def rim_line(S, ids, up, upper, side, n):
    k = ids[up == upper]; k = k[np.argsort(S[k, 0] * side)]; p = S[k].copy(); t = np.linspace(0, 1, len(p)); q = np.linspace(0, 1, n); p = np.stack([np.interp(q, t, p[:, i]) for i in range(3)], 1)
    for _ in range(9): p[1:-1] = .5 * p[1:-1] + .25 * (p[:-2] + p[2:])
    return p, q


def lid_edges(mesh, material, image, P, d):
    """the lids are not paper: a soft round edge runs along both, so from the side they wrap the eye"""
    S, up = d["S"], d["rimup"]; c = d["ball"][:3]; mat = material("lid", image(P("white")), rough=.9, spec=.0, vcol=True); m = 8
    for side, ids in ((1, d["rim"]), (-1, d["rimr"])):
        for upper in (True, False):
            p, q = rim_line(S, ids, up, upper, side, 40); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); out = p - c * [side, 1, 1]; out -= t * (out * t).sum(1)[:, None]; out /= np.linalg.norm(out, axis=1, keepdims=True); b = np.cross(t, out)
            rad = (.00034 if upper else .00018) * (.08 + .92 * np.clip(np.sin(np.pi * q), 0, 1) ** .7); mid = p + out * (rad * (.75 if upper else .35))[:, None] + [0, .00018, 0]; a = np.linspace(0, 2 * np.pi, m, endpoint=False)
            Vv = (mid[:, None] + rad[:, None, None] * (out[:, None] * np.cos(a)[None, :, None] + b[:, None] * np.sin(a)[None, :, None])).reshape(-1, 3); N = Vv - np.repeat(mid, m, 0)
            tone = np.array([96, 64, 56] if upper else [186, 140, 128], float) / 255; tone = np.tile(tone ** 2.2, (len(Vv), 1)); F, uv = [], []
            for j in range(len(p) - 1):
                for i_ in range(m):
                    a0, a1 = j * m + i_, j * m + (i_ + 1) % m; F.append([a0, a1, a1 + m, a0 + m]); uv += [[.5, .5]] * 4
            mesh("lid", Vv, F, uv, mat, normals=N, tone=tone)


def lashes(mesh, material, image, P, d):
    """single tapered hairs on the upper lid (his lower ones hardly show)"""
    S, up = d["S"], d["rimup"]; c = d["ball"][:3]; mat = material("lash", image(P("white")), rough=.7, spec=.1, vcol=True); rng = np.random.default_rng(3)
    for side, ids in ((1, d["rim"]), (-1, d["rimr"])):
        p, q = rim_line(S, ids, up, True, side, 56); out = p - c * [side, 1, 1]; out /= np.linalg.norm(out, axis=1, keepdims=True); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True)
        root = p + out * .0005; long_ = .0032 * (.45 + .55 * np.sin(np.pi * np.clip(q * .9 + .08, 0, 1))) * (.75 + .3 * q) * np.clip((np.abs(p[:, 0]) / tr.PX - 46) / 12, 0, 1) * rng.uniform(.7, 1.15, len(q))
        lean = side * rng.uniform(0, .22, len(q))[:, None] * np.array([1.0, 0, 0]); mid = root + (out * .40 + [0, -.60, -.12] + lean) * long_[:, None]; tip = mid + (out * .20 + [0, -.45, .42] + lean * 1.5) * long_[:, None]
        w = .0002 * np.clip(long_ / .0024, 0, 1); Vv = np.stack([root - t * w[:, None], root + t * w[:, None], mid - t * (.6 * w)[:, None], mid + t * (.6 * w)[:, None], tip], 1).reshape(-1, 3); F, uv = [], []
        for k in range(len(q)):
            if long_[k] < .0004: continue
            a = 5 * k; F += [[a, a + 1, a + 3, a + 2], [a + 2, a + 3, a + 4]]; uv += [[.5, .5]] * 7
        mesh("lash", Vv, F, uv, mat, tone=np.tile(np.array([52, 32, 24], float) / 255, (len(Vv), 1)) ** 2.2)

"""Skin (head with 34 face shapes, neck, hands, bare knees, bare left forefoot), eyes, brows and hair."""
import math
import numpy as np
import base as B, mh, mesh as M
from base import S, S0, F, FT, VT, G, WM, BI, BN, HEAD, SOLE, ss
from mesh import A3, unit

cz = lambda x, y, z: B.carica(np.array([[x, y, z]], float))[0]
CC = cz(0, B.EYE_Y + .094, B.EYE_Z + .012)
HB = np.zeros(len(BN)); HB[BI["head"]] = 1


def skin(T, col, coat_neck):
    """Returns (Head object, Body part to add clothes to, info). Everything the clothes hide is left out."""
    grp = np.isin(G, ["body", "helper-upper-teeth", "helper-lower-teeth", "helper-tongue"]); fi = np.nonzero(grp)[0]; c0 = S0[F[fi]].mean(1); uvc = VT[FT[fi]].mean(1); body = G[fi] == "body"
    hand = WM[:, [BI[n] for n in BN if n.startswith(("hand", "thumb", "index", "middle", "ring", "pinky"))]].sum(1); arm = WM[:, [BI[n] for n in BN if n.startswith(("upperarm", "lowerarm", "forearm", "clavicle"))]].sum(1); fc = lambda a: a[F[fi]].mean(1)
    wrist = np.zeros(len(fi), bool); armless = arm
    for s, sx in (("l", 1), ("r", -1)): h = HEAD["hand_" + s] - [0, 0, SOLE]; e = HEAD["lowerarm_" + s] - [0, 0, SOLE]; wrist |= (np.linalg.norm(c0 - h, axis=1) < .26) & (((c0 - h) @ unit(e - h)) < .055) & (c0[:, 0] * sx > .2)
    kz = .5 * (HEAD["calf_l"][2] + HEAD["calf_r"][2]) - SOLE; knee = (np.abs(c0[:, 2] - kz) < .075) & (c0[:, 1] < HEAD["calf_l"][1] + .005) & (np.abs(c0[:, 0]) < .4); az = HEAD["foot_l"][2] - SOLE; fy = HEAD["foot_l"][1]
    toes = (c0[:, 2] < az + .01) & (c0[:, 0] > .01) & (c0[:, 1] < fy - .060); neck = (c0[:, 2] > coat_neck) & (np.abs(c0[:, 0]) < .122) & ((c0[:, 2] > coat_neck + .075) | (c0[:, 1] < -.006)) & ((armless[F[fi]].max(1) < .3) | (np.abs(c0[:, 0]) < .085))
    sock = body & (uvc[:, 0] < .16) & (uvc[:, 1] > .54) & (uvc[:, 1] < .64) & (c0[:, 2] > B.NECK_Z) & (c0[:, 1] > B.EYE_Y + .012); keep = (~body | wrist | knee | toes | neck) & ~sock; fi, c0, uvc, body, neck = fi[keep], c0[keep], uvc[keep], body[keep], neck[keep]
    inr = lambda x0, x1, y0, y1: body & (uvc[:, 0] > x0) & (uvc[:, 0] < x1) & (uvc[:, 1] > y0) & (uvc[:, 1] < y1); up = c0[:, 2] > B.NECK_Z - .028
    hd, mo, sr, sl = inr(.63, 1, .147, .83) & up, inr(.755, .925, 0, .146) & up, inr(0, .085, .54, .64) & up, inr(.085, .16, .54, .64) & up
    tag = np.full(len(fi), T["skin"]); tag[mo] = T["mouth"]; tag[sr | sl] = T["socket"]
    for g, t in (("helper-upper-teeth", "teeth"), ("helper-lower-teeth", "teeth"), ("helper-tongue", "tongue")): tag[G[fi] == g] = T[t]
    mat = (hd | mo | sr | sl | ~body).astype(int); uv = VT[FT[fi]].copy()
    def remap(m, d):
        a = uv[m]; lo, hi = a.reshape(-1, 2).min(0), a.reshape(-1, 2).max(0); q = (a - lo) / np.maximum(hi - lo, 1e-6); uv[m] = np.stack([d[0] + q[..., 0] * (d[1] - d[0]), d[2] + q[..., 1] * (d[3] - d[2])], -1)
    remap(hd, (.005, .62, .005, .995)); remap(mo, (.64, .80, .86, .99)); remap(sr, (.82, .89, .92, .99)); remap(sl, (.90, .97, .92, .99)); remap(G[fi] == "helper-upper-teeth", (.82, .89, .845, .875)); remap(G[fi] == "helper-lower-teeth", (.82, .89, .88, .91)); remap(G[fi] == "helper-tongue", (.90, .97, .85, .91))
    bd = mat == 0      # body skin islands into the lower left of the body atlas
    for m, d in ((bd & (c0[:, 2] > B.NECK_Z - .2) & (np.abs(c0[:, 0]) < .2), (.005, .30, .005, .20)), (bd & (c0[:, 2] > .55) & (c0[:, 0] > .2), (.31, .48, .005, .20)), (bd & (c0[:, 2] > .55) & (c0[:, 0] < -.2), (.49, .66, .005, .20)), (bd & (c0[:, 2] < .6) & (c0[:, 2] > .3) & (c0[:, 0] > 0), (.67, .74, .005, .10)), (bd & (c0[:, 2] < .6) & (c0[:, 2] > .3) & (c0[:, 0] < 0), (.67, .74, .11, .20)), (bd & (c0[:, 2] < .2), (.75, .92, .005, .20))):
        if m.any(): remap(m, d)
    used = np.unique(F[fi]); inv = -np.ones(len(S), int); inv[used] = np.arange(len(used)); names = list(B.face_d); quad = inv[F[fi]]
    mag = lambda n: np.linalg.norm(mh.target(n), axis=1); lip = np.maximum(mag("mouth/mouth-upperlip-volume-incr"), mag("mouth/mouth-lowerlip-volume-incr")); bl = mh.target(B.face.U + "eye-left-closure") + mh.target(B.face.U + "eye-right-closure"); lid = np.maximum(0, -bl[:, 2])
    # the inside of the mouth is narrowed ring by ring behind the lips; at full width it comes through the cheeks when he opens wide
    ring = np.full(len(S), 99); ring[np.unique(F[fi][~mo & body])] = 0; mq = F[fi][mo]
    for _ in range(6): ring[mq] = np.minimum(ring[mq], ring[mq].min(1, keepdims=True) + 1)
    sq = np.ones((len(S), 3)); im = np.unique(mq); sq[im, 0] = 1 - .42 * np.minimum(ring[im], 3) / 3; S_ = S * sq
    V2, F2, U2, tm, ex, _ = M.catmull(S_[used], quad, uv, tag + 1000 * mat, [WM[used], np.stack([lip, lid], 1)[used]] + [(B.face_d[k] * sq)[used] for k in names]); ex = [np.array(e) for e in ex]; nq = len(quad); nv = len(used)
    # only the face and the front of the neck keep the extra step; elsewhere the old quads come back, on the same smooth surface
    cc = S[F[fi]].mean(1); azf = np.degrees(np.arctan2(cc[:, 0] - CC[0], -(cc[:, 1] - CC[1]))); fine = (mat == 1) & np.isin(tag, [T["skin"]]) & (np.abs(azf) < 72) & (cc[:, 2] < CC[2] + .095); E_ = np.sort(np.stack([quad, np.roll(quad, -1, 1)], 2).reshape(-1, 2), 1); ue, ei = np.unique(E_, axis=0, return_inverse=True); ei = ei.reshape(nq, 4); bf, bc = np.zeros(len(ue), bool), np.zeros(len(ue), bool); bf[ei[fine].ravel()] = True; bc[ei[~fine].ravel()] = True; b = np.nonzero(bf & bc)[0]
    for A in [V2] + ex: A[nv + b] = (A[ue[b, 0]] + A[ue[b, 1]]) / 2
    kf = np.tile(fine, 4); F2 = np.concatenate([F2[kf], quad[~fine]]); U2 = np.concatenate([U2[kf], uv[~fine]]); tm = np.concatenate([tm[kf], (tag + 1000 * mat)[~fine]]); W2, pl = ex[0], ex[1]; D2 = dict(zip(names, ex[2:])); mat2, tag2 = tm // 1000, tm % 1000
    f0, f1, f2, f3 = [V2[F2[:, j]] for j in range(4)]; fn = np.cross(f2 - f0, f3 - f1); vn = np.zeros_like(V2); [np.add.at(vn, F2[:, j], fn) for j in range(4)]; vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    head, body_p = M.Part("Head", len(BN)), M.Part("Body", len(BN)); info = {}
    for k, p in ((1, head), (0, body_p)):
        s = mat2 == k; u = np.unique(F2[s]); iv = -np.ones(len(V2), int); iv[u] = np.arange(len(u)); p.add(V2[u], iv[F2[s]], U2[s], tag2[s], W2[u], vn[u]); info[k] = u
    info.update(D={k: d[info[1]] for k, d in D2.items()}, V=V2, F=F2, tag=tag2, mat=mat2, n=vn, W=W2, lip=pl[info[1], 0], lid=pl[info[1], 1], DV=D2)
    return head, body_p, info


def eyes(p, T):
    """Two real spheres (they turn on the eye bones), set so their fronts sit where MakeHuman's do."""
    out = {}
    for s, x0 in (("l", .82), ("r", .655)):
        v = S[np.unique(F[G == "helper-%s-eye" % s])]; c = v.mean(0); r = .5 * (v[:, 2].max() - v[:, 2].min()) * 1.02; c = A3(c[0], v[:, 1].min() + r, c[2]); w = np.zeros(len(BN)); w[BI["eye_" + s]] = 1; rows = []
        for t in np.concatenate([[.04], np.linspace(.14, 1.9, 11)]): b = .06 * max(0, 1 - (t / .52) ** 2); rows.append([c + r * (1 + b) * A3(math.sin(t) * math.cos(q), -math.cos(t), math.sin(t) * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 22, endpoint=False)])
        R = np.array(rows); m, n = R.shape[:2]; uv = lambda q: (x0 + .075 + (q[0] - c[0]) / r * .07, .765 + (q[2] - c[2]) / r * .07); Vv = R.reshape(-1, 3); Fv = [[i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j] for i in range(m - 1) for j in range(n)] + [list(range(n))[::-1]]
        Fv = [f[::-1] for f in Fv]; p.add(Vv, Fv, [[uv(Vv[i]) for i in f] for f in Fv], T["eye"], w, (Vv - c) / r); out[s] = (c, r)
    return out


def lock(p, P, width, thick, tag, W, rect, n=8, k=7, out=None, wprof=None):
    """A sculpted strand: flat underneath, ridged on top, broad in the middle and drawn out to a point. out(c) = which way is up."""
    C = M.curve(P, n); Tn = M.tangents(C); rows = []; N = []; q = np.linspace(0, 2 * math.pi, k, endpoint=False); prof = wprof or (lambda t: (.72 + .28 * math.sin(math.pi * min(t / .40, 1) / 2)) * (1 - max(0, (t - .42) / .58) ** 1.9) + .012)
    for i, c in enumerate(C):
        t = i / (n - 1); o = unit(out(c)); o = unit(o - Tn[i] * (o @ Tn[i])); a = np.cross(Tn[i], o); f = prof(t); rows.append([c + a * math.cos(x) * width * f + o * (math.sin(x) if math.sin(x) > 0 else .45 * math.sin(x)) * thick * (f ** .8) for x in q]); N.append([unit(unit(a * math.cos(x) / width + o * math.sin(x) / thick) * .55 + unit(out(c)) * .60) for x in q])      # the light sees one head of hair, not a pile of leaves
    F, U = [], []; u0 = (rect[0] + rect[1]) / 2; uw = (rect[1] - rect[0]) / 2; uv = lambda i, j: (u0 + uw * math.cos(q[j % k]) * (.12 + .88 * prof(i / (n - 1))), rect[2] + (rect[3] - rect[2]) * i / (n - 1))      # strands run off the edge of a clump, they do not meet at its tip
    for i in range(n - 1):
        for j in range(k): j2 = (j + 1) % k; F.append([(i + 1) * k + j, (i + 1) * k + j2, i * k + j2, i * k + j]); U.append([uv(i + 1, j), uv(i + 1, j2), uv(i, j2), uv(i, j)])
    F.append([(n - 1) * k + j for j in range(k)]); U.append([uv(n - 1, j) for j in range(k)]); p.add(np.array(rows).reshape(-1, 3), F, U, tag, W, np.array(N).reshape(-1, 3))


# --------------------------------------------------------------- hair: short at the sides, long and messy on top, swept forward to his right, fringe falling on the brow
wrap = lambda a: (a + 180) % 360 - 180
def hairline(az):
    """Lowest elevation (degrees, seen from the middle of the head) where hair grows, for azimuth az: 0 front, + his left."""
    return np.interp(np.abs(az), [0, 18, 32, 41, 48, 54, 59, 64, 67, 71, 82, 100, 110, 118, 128, 144, 180], [37, 38, 42, 38, 26, 6, -10, -19, -18, 10, 15, 14, 6, -14, -28, -34, -35])
def sph(P): d = P - CC; r = np.linalg.norm(d, axis=-1); return np.degrees(np.arctan2(d[..., 0], -d[..., 1])), np.degrees(np.arcsin(np.clip(d[..., 2] / r, -1, 1))), r
def scalp(P): az, el, _ = sph(P); return ss(-3.5, 2.5, el - hairline(az) + 1.5 * np.sin(az * .9) + 1.2 * np.sin(az * 2.3 + 1))


def hair(p, T, rect, info):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    F_, V = info["F"], info["V"]; ok = info["mat"] == 1; ok &= np.isin(info["tag"], [T["skin"]]); T_ = [t for f in F_[ok] for t in ((int(f[0]), int(f[1]), int(f[2])), (int(f[0]), int(f[2]), int(f[3])))]; bv = BVHTree.FromPolygons([tuple(v) for v in V], T_); rg = np.random.default_rng(21)
    dirv = lambda az, el: A3(math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el)))
    def on(az, el): d = dirv(az, el); h, n, _, _ = bv.ray_cast(Vector(CC + d * .4), Vector(-d)); return np.array(h), d
    def rad(q): d = unit(q - CC); h = bv.ray_cast(Vector(CC + d * .4), Vector(-d))[0]; return (np.linalg.norm(np.array(h) - CC) if h is not None else .1), d
    hw = HB.copy(); fw = HB * 0; fw[BI["hair_front"]] = 1; x0, x1, y0, y1 = rect; cw = (x1 - x0) / 4
    def grow(az, el, d0, L, wd, th, lift, end, curl, n=8, col=None, lie=.004, front=0., k=6):
        """One lock: root at (az, el), leaves along d0 raised by lift, turns towards end with weight curl along its length, never sinks into the head."""
        q, nn = on(az, el); t0 = unit(d0 - nn * (d0 @ nn)); d = unit(t0 * (1 - lift) + nn * lift); P = [q - nn * .004]; st = L / 11; x = q + nn * lie * .5; P.append(x)
        for i in range(11):
            t = (i + 1) / 11; d = unit(d * (1 - curl * .32) + unit(end) * curl * .32); x = x + d * st; r, nr = rad(x); ho = np.linalg.norm(x - CC) - r; lo = lie * min(1, .5 + t)
            if ho < lo: x = CC + nr * (r + lo); d = unit(x - P[-1])
            P.append(x)
        c = rg.integers(0, 4) if col is None else col; w = lambda X, P0=P[0]: (hw[None] * (1 - front * ss(.01, .06, np.linalg.norm(X - P0, axis=1)))[:, None] + fw[None] * (front * ss(.01, .06, np.linalg.norm(X - P0, axis=1)))[:, None]); lock(p, P, wd, th, T["hair"], w, (x0 + cw * c + .004, x0 + cw * (c + 1) - .004, y0, y1), n=n, k=k, out=lambda c_: c_ - CC)
    down = A3(0, 0, -1.); R_ = A3(-1, 0, 0); Fw = A3(0, -1, 0); Up = A3(0, 0, 1); J = lambda s: rg.normal(0, s)
    # sides and back: long overlapping rows that lie down and flick at the ends; they pass in front of the ear and over its top
    for el0, L0, n, lie in ((-25, .042, 19, .0040), (-10, .058, 19, .0058), (7, .072, 20, .0078), (24, .084, 20, .0098), (40, .092, 20, .0122)):
        for a in np.linspace(56, 304, n) + (el0 % 5) * 3:
            az = wrap(a + J(2)); e = max(el0 + J(2), hairline(az) + 2.5)
            if e > el0 + 14: continue
            s = 1 if az > 0 else -1; side = math.exp(-((abs(az) - 90) / 38) ** 2); sb = abs(az) < 68 and el0 < 20; ear = 66 < abs(az) < 108; d0 = down + Fw * (.05 if sb else -.42) * side + A3(s * .1, 0, 0) + A3(J(.12), J(.12), 0); en = down + A3(s, 0, 0) * (.02 + J(.09)) + A3(0, .40 * (1 - side) + .30 * side * (not sb), 0); L = L0 * rg.uniform(.85, 1.20) * (.62 if sb else 1) * ((.62 if el0 < 20 else .80) if ear else 1); grow(az, e, d0, L, rg.uniform(.0125, .0175) * (.70 if sb else 1), .0048, .15 + .06 * rg.random(), en, .42, lie=lie, n=8, k=6)
    for s in (1, -1):      # sideburns & full temple cover (closes any exposed scalp gap at the forehead corners)
        for az, e, L in ((66, 14, .046), (58, 12, .046), (51, 18, .046), (65, 4, .038), (59, 1, .036), (65, -6, .030), (61, -9, .027)): grow(s * az, e, down + A3(0, J(.08), 0), L, .0115, .0036, .12, down + A3(0, -.08, 0), .4, lie=.0045, n=6, k=5)
        for az, e, L in ((43, 36, .076), (48, 29, .072), (52, 34, .085), (54, 24, .064), (58, 38, .082), (62, 30, .088), (72, 32, .080)): grow(s * az, e, down + Fw * .14 + A3(s * .08, 0, 0), L, .0160, .0054, .16, down + A3(s * .02, .12, 0), .45, lie=.0090, n=8)      # over the temples
    # the top: everything runs from the crown (back, his left) forward and to his right, in broad clumps; the ends stand off
    for el, n, L0, lift, lie in ((49, 19, .074, .18, .011), (60, 16, .082, .24, .014), (72, 12, .086, .30, .016), (85, 6, .088, .32, .018)):
        for a in np.arange(n) * 360 / n + el:
            az = wrap(a + J(4)); back = ss(105, 165, abs(az)); sw = unit(Fw * 1.0 + R_ * .80) * (1 - back) + unit(A3(.12 * np.sign(az), 1, -.35)) * back; sdw = ss(35, 80, abs(az)) * (1 - back); sw = unit(sw + A3(np.sign(az), 0, -.45) * .8 * sdw); en = unit(sw + Up * (.16 + J(.14)) * (1 - back) + down * .95 * back + A3(J(.15), J(.12), 0)); grow(az, el + J(2), sw + A3(J(.12), J(.12), 0), L0 * rg.uniform(.88, 1.15), rg.uniform(.0125, .0170), .0062, lift + .05 * rg.random(), en, .32, lie=lie, front=.5 * (1 - back) * (abs(az) < 60), n=8)
    for az, el, L in ((120, 66, .085), (140, 60, .085), (160, 64, .088), (180, 58, .088), (-160, 64, .088), (-140, 60, .085), (-120, 66, .085), (108, 52, .078), (130, 47, .080), (152, 46, .080), (172, 45, .080), (-168, 46, .080), (-148, 46, .080), (-128, 48, .080), (-108, 52, .078)): grow(az + J(3), el + J(2), A3(math.sin(math.radians(az)) * .6, 1, -.1), L, .0195, .0075, .28, down + A3(math.sin(math.radians(az)) * .35 + J(.12), .30, 0), .65, lie=.0135, n=8)      # the round of the back of the head
    # the quiff: lush messy clumps from the front hairline, swept up and over to his right
    for az, e, L, up_, wd in ((-50, 4, .080, .35, .018), (-38, 5, .096, .65, .022), (-27, 6, .114, 1.20, .025), (-12, 6, .124, 1.70, .026), (4, 6, .108, .95, .024), (19, 6, .100, .70, .022), (33, 6, .086, .45, .020), (45, 5, .078, .35, .018), (-32, 16, .104, .75, .022), (-15, 17, .118, 1.45, .024), (5, 17, .112, 1.55, .023), (25, 16, .090, .60, .021), (14, 28, .100, 1.7, .021), (-8, 28, .100, 1.1, .023)):
      for k_ in (-1, 0, 1):
        en = unit(R_ * (.85 + J(.20)) + Up * up_ * (.52 + J(.14)) + Fw * (.28 + J(.12))); grow(az + 4.0 * k_ + J(1.5), float(hairline(az)) + e + J(2), Fw * .60 + Up * .8 + R_ * .30 + A3(J(.14), 0, 0), L * rg.uniform(.76, 1.02), wd * .74, .0076, .42 + .08 * rg.random(), en, .46, lie=.012, front=.9, n=9, k=7)
    # the fringe: natural wispy bangs falling across the brow and covering both temple corners
    for az, e, L, sx, wd in ((-50, 5, .076, -.05, .0165), (-42, 6, .084, -.18, .0170), (-32, 8, .100, -.45, .0190), (-20, 9, .104, -.58, .0200), (-8, 8, .086, -.75, .0175), (5, 8, .090, -.70, .0180), (17, 9, .106, -.48, .0200), (29, 8, .100, -.14, .0185), (41, 6, .086, .12, .0165), (49, 5, .076, .18, .0160)):
      for k_ in (-1, 0, 1):
        en = down * (.80 + J(.14)) + A3(sx - .22 + J(.20), 0, 0) + Fw * .20; grow(az + 3.0 * k_ + J(1), float(hairline(az)) + e, Fw * .9 + Up * .20 + A3(sx * .4, 0, 0), L * rg.uniform(.58, 1.02), wd * .60, .0054, .30, en, .58, lie=.0095, front=.6, n=8, k=6)
    # crown spikes that never lie flat (swept cleanly up-back)
    for az, el, L, dx, dy in ((150, 74, .058, .40, .38), (112, 66, .056, .80, .12), (-160, 64, .050, -.18, .55), (92, 58, .050, .85, -.08)): grow(az, el, A3(dx, dy, .45), L, .0135, .0060, .42, A3(dx, dy, .65), .30, lie=.013, n=7)


def brows(p, T, rect, info):
    """Thick, dark, expressive arched brows (left brow cocked higher): raised ribbons on the skin that ride on its 34 shapes."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    F_, V = info["F"], info["V"]; ok = np.nonzero((info["mat"] == 1) & (info["tag"] == T["skin"]))[0]; tri = np.array([t for i in ok for t in ((F_[i][0], F_[i][1], F_[i][2]), (F_[i][0], F_[i][2], F_[i][3]))]); bv = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(map(int, t)) for t in tri]); n0 = p.n; B_, eye = [], {s: info["eyes"][s][0] for s in "lr"}
    for s, sx in (("l", 1), ("r", -1)):
        c = eye[s]; hi = .0036 if s == "l" else 0; ks = [(-.0235, .0215, .0058), (-.014, .0232 + hi * .45, .0068), (-.002, .0248 + hi * .85, .0068), (.011, .0254 + hi, .0058), (.0225, .0228 + hi * .85, .0042), (.033, .0168 + hi * .6, .0016)]; NQ = 44; C = M.curve([(a, b, w) for a, b, w in ks], NQ + 1); jt = np.random.default_rng(5).uniform(.93, 1.05, (NQ + 1, 2)); rows = []
        for i, (a, b, w) in enumerate(C):
            g = C[min(i + 1, NQ)] - C[max(i - 1, 0)]; g = unit(A3(g[0], g[1], 0)); nr = A3(-g[1], g[0], 0); row = []
            for u, h in ((-1.1, -.0012), (-.92, .0014), (-.4, .0030), (.25, .0034), (.8, .0020), (1.08, -.0012)): w_ = w * (jt[i, int(u > 0)] if abs(u) > .7 else 1); lean = .0022 * u; x, z = a + nr[0] * w_ * u + g[0] * lean, b + nr[1] * w_ * u + g[1] * lean; hp, nn, fi, _ = bv.ray_cast(Vector((c[0] + x * sx, c[1] - .12, c[2] + z)), Vector((0, 1, 0))); hp, nn = np.array(hp), np.array(nn); e = min(1, i / 5 + .15, (NQ - i) / 8 + .05); row.append(hp + nn * h * (e if h > 0 else 1)); q = V[tri[fi]]; l = np.linalg.lstsq(np.concatenate([q.T, np.ones((1, 3)) * .1]), np.append(hp, .1), rcond=None)[0]; B_.append((tri[fi], l))
            rows.append(row)
        M.grid(p, rows, T["brow"], HB, rect, turn=True, flip=s == "l", us=np.linspace(0, 1, 6))
    d = {}
    for k, D in info["DV"].items(): d[k] = np.array([l @ D[t] for t, l in B_])
    return d

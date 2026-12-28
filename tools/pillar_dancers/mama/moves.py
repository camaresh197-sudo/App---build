"""Mama's choreography + solver (pure numpy).  solve(rest) -> {clip: (quat[f,b,4], loc[f,b,3])} as Blender pose basis.
Characters axes: +X her left, +Y up, +Z front. rx(+) lean forward, ry(+) turn to her left, rz(+) lean to her right.
Clips are 8 beats at 134.4 BPM (107 frames, 30 fps), last frame == first, so the game can lock them to the song.
Hands either swing free (elevation th / azimuth ph / bend) or are planted on a body contact (hip, belly, under, back, butt, knee, chest)."""
import numpy as np
NB, FPS = 8, 30; FR = 107; BEAT = FR / FPS / NB
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]])            # character -> blender
unit = lambda v: np.asarray(v, float) / max(np.linalg.norm(v), 1e-9)
def _r(a, i, j):
    m = np.eye(3); c, s = np.cos(np.radians(a)), np.sin(np.radians(a)); m[i, i] = m[j, j] = c; m[i, j] = -s; m[j, i] = s; return m
rx = lambda a: _r(a, 1, 2); ry = lambda a: _r(a, 2, 0); rz = lambda a: _r(a, 0, 1)
R3 = lambda x=0, y=0, z=0: ry(y) @ rx(x) @ rz(z)
def axang(ax, a):
    x, y, z = unit(ax); c, s = np.cos(a), np.sin(a); K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]]); return np.eye(3) + s * K + (1 - c) * K @ K
def rlog(m):
    q = quat(m); a = 2 * np.arctan2(np.linalg.norm(q[1:]), q[0]); a = a - 2 * np.pi if a > np.pi else a; return unit(q[1:]) * a if abs(a) > 1e-8 else np.zeros(3)
def rexp(v): a = np.linalg.norm(v); return axang(v, a) if a > 1e-8 else np.eye(3)
def fr(a, b): a = unit(a); b = unit(b - a * (a @ b)); return np.stack([a, b, np.cross(a, b)], 1)
def between(a, b):
    a, b = unit(a), unit(b); c = np.cross(a, b); n = np.linalg.norm(c); return np.eye(3) if n < 1e-7 else axang(c, np.arctan2(n, a @ b))
S = lambda x: float(np.sin(2 * np.pi * x)); Cs = lambda x: float(np.cos(2 * np.pi * x)); P_ = lambda x: max(0.0, x)
bump = lambda u, c, w, n=NB: float(np.exp(-((((u - c) + n / 2) % n - n / 2) / w) ** 2))
_sm = lambda f: f * f * (3 - 2 * f)
def _back(f): return 1.07 * _sm(f / .78) if f < .78 else 1 + .07 * (1 - _sm((f - .78) / .22))      # starts and lands softly; the old one did 70% of a move in its first frame
EASE = dict(lin=lambda f: f, smooth=lambda f: f * f * (3 - 2 * f), out=lambda f: _sm(min(1, f / .88)), **{"in": lambda f: _sm(max(0, f - .06) / .94)}, back=_back, snap=lambda f: 1 - (1 - min(1, f * 1.8)) ** 4)
ARM = dict(th=14, ph=10, bd=18, bx=0, by=0, bz=1, fist=.22, wx=0, wz=0, tw=0, shr=0, point=0)
LIFT = dict(belly=.043, under=.043, back=.037, butt=.040, mouth=.055)      # wrist height over the skin; a flat hand on a round belly needs more
CURL = dict(belly=-.03, under=-.03, back=.02)                    # how far the fingers close on each contact
CON = ("hip", "belly", "under", "back", "butt", "knee", "chest", "mouth")
BASE = dict(yaw=0, rx=0, ry=0, rz=0, hx=0, hy=-.035, hz=0, **{a + b: 0 for a in ("hr_", "sp_", "ch_", "nk_", "hd_") for b in "xyz"})
for s in "LR":
    BASE.update({"a%s_%s" % (s, k): v for k, v in ARM.items()}); BASE.update({"a%s_%s" % (s, k): 0 for k in CON}); BASE.update({"f%s_%s" % (s, k): v for k, v in dict(dx=.03, dz=0, lift=0, yaw=14, pitch=0, roll=0, kx=.3, ky=0, kz=1).items()})
ODD = {"yaw", "rx", "hx", *(a + b for a in ("hr_", "sp_", "ch_", "nk_", "hd_") for b in "yz")}
def mirror(P):
    o = {}
    for k, v in P.items():
        if k[0] in "af" and k[1] in "LR" and k[2] == "_": k2 = k[0] + ("R" if k[1] == "L" else "L") + k[2:]
        else: k2 = k; v = -v if k in ODD else v
        o[k2] = v
    return o
class Keys:
    def __init__(s, keys, base=None):
        cur = {**BASE, **(base or {})}; s.k = []
        for b, ch, e in keys: cur = {**cur, **ch}; s.k.append((float(b), cur, e))
        s.k.append((float(NB), s.k[0][1], "smooth"))
    def __call__(s, u):
        for (b0, p0, _), (b1, p1, e) in zip(s.k, s.k[1:]):
            if b0 <= u <= b1: f = EASE[e]((u - b0) / max(b1 - b0, 1e-9)); return {k: p0[k] * (1 - f) + p1[k] * f for k in p0}
        return dict(s.k[-1][1])


class Rig:
    def __init__(s, names, parents, heads, tails, rot, surf):
        """heads/tails (n,3) and rot (n,3,3) in Blender axes; surf(point_char, dir_char) -> surface point, normal (char axes)"""
        s.n = names; s.i = {n: k for k, n in enumerate(names)}; s.p = parents; s.H = heads @ C; s.Tl = tails @ C; s.R = rot
        s.order = []
        def add(k):
            if k in s.order: return
            if s.p[k] >= 0: add(s.p[k])
            s.order.append(k)
        for k in range(len(names)): add(k)
        h = lambda n: s.H[s.i[n]]
        s.con = {}; s.last = {}
        for sd, sx in (("l", 1), ("r", -1)):
            c = {}
            for k, o, d, fd in (("hip", (sx * .5, 1.075, .035), (-sx, 0, 0), (0, -.45, 1)), ("belly", (sx * .085, 1.125, .8), (0, 0, -1), (-sx, -.35, .3)), ("under", (sx * .125, 1.050, .8), (0, 0, -1), (-sx, -.10, .2)),
                                 ("back", (sx * .10, 1.085, -.6), (0, 0, 1), (-sx * .5, -1, 0)), ("butt", (sx * .13, .935, -.6), (0, 0, 1), (-sx * .2, -1, 0)), ("chest", (sx * .085, 1.40, .8), (0, 0, -1), (-sx, .55, 0)), ("mouth", (sx * .085, 1.655, .8), (0, 0, -1), (-sx * .35, 1, 0))):
                q, n = surf(np.array(o), np.array(d, float)); c[k] = (q, n, unit(fd))
            s.con[sd] = c
            up = np.cross(h("index_01_" + sd) - h("hand_" + sd), h("pinky_01_" + sd) - h("hand_" + sd)); up = unit(up); up = up if up[1] > 0 else -up; setattr(s, "bk_" + sd, up)

    def blend(s, key, A, B, w):
        """A -> B by w along one consistent arc (never flips to the other way round between frames)"""
        if w < 1e-3: s.last.pop(key, None); return A, np.zeros(3)
        v = rlog(A.T @ B); l = s.last.get(key)
        if l is not None and np.linalg.norm(v) > 1e-6: alt = v - unit(v) * 2 * np.pi; v = alt if np.linalg.norm(alt - l) < np.linalg.norm(v - l) else v
        s.last[key] = v; return A @ rexp(v * w), v * w

    def pose(s, P):
        """-> global delta rotations Q (n,3,3) and heads X (n,3), character axes"""
        n = len(s.n); E = np.tile(np.eye(3), (n, 1, 1)); I = s.i; T = np.zeros((n, 3)); Q = np.zeros((n, 3, 3)); X = np.zeros((n, 3)); Rq = {}
        E[I["Root"]] = ry(P["yaw"]); E[I["pelvis"]] = R3(P["hr_x"], P["hr_y"], P["hr_z"]); sp = R3(P["sp_x"] / 2, P["sp_y"] / 2, P["sp_z"] / 2); E[I["spine_01"]] = sp; E[I["spine_02"]] = sp; E[I["spine_03"]] = R3(P["ch_x"], P["ch_y"], P["ch_z"]); E[I["neck_01"]] = R3(P["nk_x"], P["nk_y"], P["nk_z"]); E[I["head"]] = R3(P["hd_x"], P["hd_y"], P["hd_z"])
        T[I["Root"]] = (P["rx"], P["ry"], P["rz"]); T[I["pelvis"]] = (P["hx"], P["hy"], P["hz"])
        for sd, sx in (("l", 1), ("r", -1)):
            a = lambda k: P["a%s_%s" % (sd.upper(), k)]
            E[I["clavicle_" + sd]] = rz(sx * (P_(a("th") - 70) * .16 + a("shr")))
        def fk(k):
            p = s.p[k]
            if p < 0: Q[k] = Rq.get(k, E[k]); X[k] = s.H[k] + T[k]
            else: Q[k] = Rq[k] if k in Rq else Q[p] @ E[k]; X[k] = X[p] + Q[p] @ (s.H[k] - s.H[p] + T[k])
        for k in s.order: fk(k)
        Ry = ry(P["yaw"]); knee = {}
        for sd, sx in (("l", 1), ("r", -1)):                                   # legs: feet planted in root space
            f = lambda k: P["f%s_%s" % (sd.upper(), k)]; th, cf, ft = I["thigh_" + sd], I["calf_" + sd], I["foot_" + sd]; A0 = s.H[ft]
            tgt = Ry @ np.array([A0[0] + sx * f("dx"), A0[1] + f("lift"), A0[2] + f("dz")]) + T[I["Root"]]; h = X[th]; L1, L2 = np.linalg.norm(s.H[cf] - s.H[th]), np.linalg.norm(A0 - s.H[cf]); d = tgt - h; D = np.linalg.norm(d); D2 = min(D, (L1 + L2) * .9985); u = d / D; tgt = h + u * D2
            kn = Ry @ np.array([sx * f("kx"), f("ky"), f("kz")]); pl = unit(kn - u * (kn @ u)); ca = np.clip((L1 ** 2 + D2 ** 2 - L2 ** 2) / (2 * L1 * D2), -1, 1); K = h + u * L1 * ca + pl * L1 * np.sqrt(1 - ca * ca)
            r0, r1 = s.H[cf] - s.H[th], A0 - s.H[cf]; b0 = np.array([sx * .10, 0, 1.]); Rq[th] = fr(K - h, pl) @ fr(r0, b0).T; Rq[cf] = fr(tgt - K, pl) @ fr(r1, b0).T; Rq[ft] = Ry @ ry(sx * f("yaw")) @ rx(f("pitch")) @ rz(f("roll")); knee[sd] = (K, pl)
        for k in s.order: fk(k)
        ch = Q[I["spine_03"]]; pv = I["spine_01"]
        for sd, sx in (("l", 1), ("r", -1)):
            a = lambda k: P["a%s_%s" % (sd.upper(), k)]; ua, la, ha = I["upperarm_" + sd], I["lowerarm_" + sd], I["hand_" + sd]; h = X[ua]; d0, d1, d2 = s.H[la] - s.H[ua], s.H[ha] - s.H[la], s.H[I["middle_01_" + sd]] - s.H[ha]; L1, L2 = np.linalg.norm(d0), np.linalg.norm(d1); bk = getattr(s, "bk_" + sd)
            t, f = np.radians(a("th")), np.radians(a("ph")); du = np.array([sx * np.cos(f) * np.sin(t), -np.cos(t), np.sin(f) * np.sin(t)]); bh = np.array([sx * a("bx"), a("by"), a("bz")], float); pp = bh - du * (bh @ du); pp = unit(pp if np.linalg.norm(pp) > 1e-3 else np.cross(du, [0, 0, 1.])); b = np.radians(a("bd")); df = unit(du * np.cos(b) + pp * np.sin(b)); du, df = ch @ du, ch @ df; hin = ch @ np.cross(unit([sx * np.cos(f) * np.sin(t), -np.cos(t), np.sin(f) * np.sin(t)]), pp)
            W = X[ha] * 0; ws = 0; cu = 0; Hq = np.zeros((3, 3))
            for k in CON:
                w = a(k)
                if w <= 1e-3: continue
                if k == "knee": K, pl = knee[sd]; up_ = unit(X[I["thigh_" + sd]] - K); q, nn, fd = K + pl * .085 + up_ * .100, pl, unit(-up_ + sx * .3 * np.cross(pl, up_)); hf = None
                else:
                    c0, n0, fd0 = s.con[sd][k]; j = I["head"] if k == "mouth" else I["spine_03"] if k == "chest" else I["pelvis"] if k in ("butt", "under") else pv; q = X[j] + Q[j] @ (c0 - s.H[j]); nn = Q[j] @ n0; fd = Q[j] @ fd0
                fd = unit(fd - nn * (fd @ nn)); W = W + w * (q + nn * LIFT.get(k, .030) - fd * .085); ws += w; cu += w * CURL.get(k, .10); Hq = Hq + w * fr(fd, nn) @ fr(d2, bk).T
            m1 = min(1, ws); g0 = unit(np.cross(d0, [0, 0, 1.0])); g1 = unit(g0 - unit(d1) * (g0 @ unit(d1)))
            def limb(du, df, hin): h2 = unit(hin - du * (hin @ du)); h3 = unit(hin - df * (hin @ df)); return fr(du, h2) @ fr(d0, g0).T, fr(df, h3) @ fr(d1, g1).T
            Ru, Qf = limb(du, df, hin); Qh = Qf @ axang(d1, np.radians(sx * a("tw"))) @ axang(np.cross(d2, bk), np.radians(a("wx"))) @ axang(bk, np.radians(sx * a("wz"))); lf = np.radians(sx * a("tw")) * .5
            if ws > 0:
                W /= ws; d = W - h; D = min(np.linalg.norm(d), (L1 + L2) * .995); D = max(D, .12); u = unit(d); pol = ch @ np.array([sx * 1.0, -.25, -.75]); pl = unit(pol - u * (pol @ u)); ca = np.clip((L1 ** 2 + D * D - L2 ** 2) / (2 * L1 * D), -1, 1); K = h + u * L1 * ca + pl * L1 * np.sqrt(1 - ca * ca); du2, df2 = unit(K - h), unit(h + u * D - K)
                Ru2, Qf2 = limb(du2, df2, unit(np.cross(du2, df2))); U, _, Vt = np.linalg.svd(Hq); Hq = U @ np.diag([1, 1, np.linalg.det(U @ Vt)]) @ Vt; Hl, v = s.blend(sd + "h", Qf2, Hq, 1.0); tw2 = v @ unit(d1) * .5      # wrist relative to its own forearm
                Ru, _ = s.blend(sd + "u", Ru, Ru2, m1); rel = Qf.T @ Qh; Qf, _ = s.blend(sd + "f", Qf, Qf2, m1); rl, _ = s.blend(sd + "r", rel, Qf2.T @ Hq, m1); Qh = Qf @ rl; lf = lf * (1 - m1) + tw2 * m1
            else:
                for k_ in "hufr": s.last.pop(sd + k_, None)
            Rq[ua] = Ru; Rq[la] = Qf @ axang(d1, lf); Rq[ha] = Qh                                          # forearm carries half of the wrist twist
            for fi, fn in enumerate(("thumb", "index", "middle", "ring", "pinky")):
                cv = a("fist"); cv = cv * (1 - m1) + cu / max(ws, 1e-6) * m1; pt = a("point") * (1 - m1)
                if fn == "index": cv = cv * (1 - pt)
                elif pt > 0: cv = cv * (1 - pt) + pt * (1.0 if fn != "thumb" else .8)
                for j in range(3):
                    k = I["%s_0%d_%s" % (fn, j + 1, sd)]; dd = s.Tl[k] - s.H[k]; axs = np.cross(dd, -bk) if fn != "thumb" else np.cross(dd, unit(s.H[I["pinky_01_" + sd]] - s.H[I["thumb_01_" + sd]]) - bk * .8); E[k] = axang(axs, np.radians((80, 92, 60)[j] * cv if fn != "thumb" else (18, 38, 50)[j] * cv))
        for k in s.order: fk(k)
        return Q, X

    body = None                                                    # (vertices, sparse weights, faces) of torso and legs, set by build.py
    def collide(s, Q, X, jig={}):
        """-> {side: offset} that brings a hand that is in the body out through the nearest skin"""
        from mathutils.bvhtree import BVHTree
        V0, W, Fc = s.body; I = s.i; V = np.zeros_like(V0)
        for k, (ix, w) in W.items(): V[ix] += w[:, None] * ((V0[ix] - s.H[k]) @ Q[k].T + X[k] + (Q[s.p[k]] @ jig[s.n[k]] if s.n[k] in jig else 0))
        bv = BVHTree.FromPolygons(V.tolist(), Fc); out = {}
        for sd in "lr":
            ua, la, ha = I["upperarm_" + sd], I["lowerarm_" + sd], I["hand_" + sd]; kids = [k for k, n in enumerate(s.n) if n.endswith("_" + sd) and n.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky")]
            pts = [(X[ha], .030), ((X[ha] + X[I["middle_01_" + sd]]) / 2, .020)] + [(X[k], .017) for k in kids] + [(X[k] + Q[k] @ (s.Tl[k] - s.H[k]), .015) for k in kids if "_03_" in s.n[k]]
            mv = np.zeros(3); far = (np.linalg.norm(X[la] - X[ua]) + np.linalg.norm(X[ha] - X[la])) * .996
            def reach(o): d = X[ha] + o - X[ua]; m = np.linalg.norm(d); return X[ua] + d * min(1, far / m) - X[ha]      # never ask for more than the arm has
            for _ in range(40):
                best = (1e-4, None)
                for p, r in pts:
                    co, no, _i, d = bv.find_nearest((p + mv).tolist(), .25)
                    if co is None: continue
                    no = np.array(no); side = (p + mv - np.array(co)) @ no; dp = r + d if side < 0 else r - d
                    if dp > best[0]: best = (dp, no)
                if best[1] is None: break
                mv = reach(mv + best[1] * best[0])
            else:                                                  # pushed to and fro between two sides: take the shortest straight way out instead
                def deep(o):
                    w_ = 0
                    for p, r in pts:
                        co, no, _i, d = bv.find_nearest((p + o).tolist(), .25)
                        if co is not None: w_ = max(w_, r + d if (p + o - np.array(co)) @ np.array(no) < 0 else r - d)
                    return w_
                sx = 1 if sd == "l" else -1; dirs = [unit(np.array([sx * x, y, z], float)) for x in (0, .5, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z]
                for q in np.arange(.01, .20, .01):
                    e, k_ = min((deep(reach(v * q)), i) for i, v in enumerate(dirs))
                    if e < .003: break
                mv = reach(dirs[k_] * q)
            out[sd] = mv
        return out
    def shift(s, Q, X, sd, mv):
        """move the hand by mv; the elbow follows, the hand keeps its angle"""
        if np.linalg.norm(mv) < 1e-4: return
        I = s.i; ua, la, ha = I["upperarm_" + sd], I["lowerarm_" + sd], I["hand_" + sd]; kids = [k for k, n in enumerate(s.n) if n.endswith("_" + sd) and n.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky")]
        h, K, w = X[ua].copy(), X[la].copy(), X[ha] + mv; L1, L2 = np.linalg.norm(K - h), np.linalg.norm(X[ha] - K); d = w - h; D = np.clip(np.linalg.norm(d), .12, (L1 + L2) * .998); u = unit(d); w = h + u * D
        pl = K - h; pl = unit(pl - u * (pl @ u)); ca = np.clip((L1 ** 2 + D * D - L2 ** 2) / (2 * L1 * D), -1, 1); K2 = h + u * L1 * ca + pl * L1 * np.sqrt(1 - ca * ca)
        Q[ua] = between(K - h, K2 - h) @ Q[ua]; Q[la] = between(X[ha] - K, w - K2) @ Q[la]; sh = w - X[ha]; X[la] = K2; X[ha] = w
        for k in kids: X[k] = X[k] + sh


# ------------------------------------------------------------------------------------------- choreography
def step(u, a=.06, per=2.0):                                       # weight-shift two-step
    l, r = P_(S(u / per)), P_(-S(u / per)); return dict(fL_lift=a * l ** 2, fR_lift=a * r ** 2, fL_pitch=22 * l ** 2, fR_pitch=22 * r ** 2)
def groove(u):                                                     # belly roll: hands frame the bump, wave runs pelvis -> head
    w = u / 2; b = .5 - .5 * Cs(u)
    return dict(hx=.085 * S(u / 4), hy=-.06 - .06 * b - .06 * bump(u, 6, .9), hz=.05 * S(w + .25), hr_x=13 * S(w + .20), hr_y=16 * S(u / 4 + .2), hr_z=10 * S(u / 4), sp_x=-17 * S(w + .05), sp_z=-7 * S(u / 4), ch_x=13 * S(w - .12) - 5, ch_y=-13 * S(u / 4 + .2), ch_z=-6 * S(u / 4), nk_x=-7 * S(w - .22), hd_x=-10 * S(w - .3) - 3, hd_z=9 * S(u / 4 - .1), hd_y=14 * S(u / 4 + .4),
                aL_belly=1 - bump(u, 6, .95), aR_under=1 - bump(u, 6, .95), aL_th=150, aL_ph=25, aL_bd=45, aL_by=1, aR_th=150, aR_ph=25, aR_bd=45, aR_by=1, fL_dx=.06, fR_dx=.06, fL_yaw=22, fR_yaw=22, **step(u, .045))
def twerk(u):                                                      # turned side-on, hands on knees, hips snapping on the half beats
    k = S(u) ; k2 = S(u * 2); fast = bump(u, 3, .9) + bump(u, 7, .9); q = k * (1 - min(1, fast)) + k2 * min(1, fast)
    return dict(yaw=118 + 10 * S(u / 8), hy=-.215 - .040 * q, hz=-.07, hx=.03 * S(u / 4), hr_x=24 + 21 * q, hr_z=7 * S(u / 4), hr_y=6 * S(u / 2), sp_x=16 - 13 * q, ch_x=2 - 7 * q, nk_x=-15, nk_y=22, hd_x=-16 + 4 * q, hd_y=42 + 6 * S(u / 4), hd_z=-6, aL_knee=1, aR_knee=1, aL_th=50, aR_th=50, fL_dx=.13, fR_dx=.13, fL_yaw=34, fR_yaw=34, fL_kx=.75, fR_kx=.75, fL_dz=.03, fR_dz=.03)
def shimmy(u):                                                     # shoulder shimmy, travelling lean, one hand fluffs the ponytail
    a = 1 if (u % 4) < 2 else .6; s4 = S(u * 2); l = S(u / 4)
    return dict(hx=.11 * l, hy=-.09 - .035 * (.5 - .5 * Cs(u)), hr_z=13 * l, hr_y=-10 * l, sp_z=-9 * l, ch_y=15 * a * s4, ch_x=-9 + 6 * S(u / 4 + .25), ch_z=-7 * l, nk_y=-7 * a * s4, hd_y=-6 * a * s4 + 12 * l, hd_x=-7, hd_z=10 * S(u / 4 - .1), aL_th=88 + 9 * s4, aL_ph=26 - 14 * s4, aL_bd=74, aL_bz=.4, aL_by=.8, aR_th=88 - 9 * s4, aR_ph=26 + 14 * s4, aR_bd=74, aR_bz=.4, aR_by=.8, aL_wx=-28, aR_wx=-28, aL_shr=7 * s4, aR_shr=-7 * s4, fL_dx=.07 + .03 * l, fR_dx=.07 - .03 * l, fL_yaw=24, fR_yaw=24, **step(u + 1, .035, 4))
HIPL = dict(aL_hip=1); HIPR = dict(aR_hip=1); OFF = {"a%s_%s" % (s, k): 0 for s in "LR" for k in CON}
def pop():                                                         # belly pops: bump thrown left / right / front, back-hand on the spine
    co = dict(OFF, hy=-.10, hz=-.05, hr_x=11, sp_x=6, ch_x=4, hd_x=-2, aL_back=1, aR_back=1, fL_dx=.09, fR_dx=.09, fL_yaw=26, fR_yaw=26, hr_y=0, ch_y=0, hd_y=0, hx=0, hr_z=0, hd_z=0, sp_z=0)
    fw = dict(co, hy=-.05, hz=.08, hr_x=-14, sp_x=-9, ch_x=-5, hd_x=5); L = dict(fw, hr_y=34, ch_y=-24, hx=.10, hr_z=-8, hd_y=16, hd_z=-9); R = mirror(L); R = {**fw, **R}
    up = dict(fw, aL_back=0, aR_back=0, aL_belly=1, aR_belly=1, hy=-.17, hz=.05, hr_x=-10, ch_x=4, hd_x=16)
    fr_ = {"a%s_%s" % (x, k): v for x in "LR" for k, v in dict(back=0, belly=0, th=48, ph=8, bd=55, bz=1, bx=0, by=0).items()}; out = dict(co, hy=-.08, hr_x=0, sp_x=0, ch_x=0, **fr_); co.update({k: v for k, v in fr_.items() if k[3:] not in CON})
    side = dict(co, hy=-.09, hr_x=5, sp_x=3, ch_x=2, **{"a%s_%s" % (x, k): v for x in "LR" for k, v in dict(back=0, th=56, ph=-42, bd=48, bx=.2, by=-1, bz=-.2).items()})      # out and round the hips, never through them
    co.update({k: side[k] for k in fr_ if k[3:] not in CON})
    return Keys([(0, co, "smooth"), (.5, fw, "back"), (1, co, "smooth"), (1.5, L, "back"), (2, co, "smooth"), (2.5, R, "back"), (3, co, "smooth"), (3.35, fw, "back"), (3.62, dict(side, hr_x=-6, sp_x=-4), "smooth"), (3.88, out, "smooth"), (4.2, up, "smooth"), (4.6, dict(up, hr_z=9, hx=-.06, hy=-.10, hd_z=9), "smooth"), (5, dict(up, hr_z=-9, hx=.06, hd_z=-9), "smooth"), (5.3, out, "smooth"), (5.68, side, "smooth"), (6.08, co, "smooth"), (6.5, L, "back"), (7, R, "back"), (7.5, fw, "back")])
def hype(u):                                                       # both arms up, bouncing, big pumps, stomping knees
    b = .5 - .5 * Cs(u); pu = .5 + .5 * S(u - .1); l = S(u / 4); kl, kr = P_(S(u / 2)) ** 1.5, P_(-S(u / 2)) ** 1.5
    return dict(hx=.07 * S(u / 2), hy=-.055 - .075 * b, hr_z=9 * S(u / 2), hr_y=12 * l, hr_x=-3, sp_z=-6 * S(u / 2), ch_x=-12 + 9 * b, ch_y=-10 * l, nk_x=-4, hd_x=-12 + 14 * b, hd_z=8 * S(u / 2), hd_y=12 * l, aL_th=158 + 12 * pu, aL_ph=22, aL_bd=62 - 50 * pu, aL_by=1, aL_bz=.25, aL_bx=-.25, aR_th=158 + 12 * pu, aR_ph=22, aR_bd=62 - 50 * pu, aR_by=1, aR_bz=.25, aR_bx=-.25, aL_fist=.05, aR_fist=.05, aL_wx=-30 + 40 * pu, aR_wx=-30 + 40 * pu, fL_dx=.05, fR_dx=.05, fL_lift=.17 * kl, fR_lift=.17 * kr, fL_dz=.07 * kl, fR_dz=.07 * kr, fL_pitch=16 * kl, fR_pitch=16 * kr)
def sass():                                                        # hand on hip, finger wag, talk-to-the-hand, nail check
    b = dict(OFF, hx=.10, hy=-.05, hr_z=-13, hr_y=10, sp_z=9, ch_z=7, ch_y=-8, ch_x=-6, nk_z=-4, hd_z=-9, hd_y=-10, hd_x=-6, aL_hip=1, fR_dx=.10, fL_dx=.02, fR_yaw=34, fL_yaw=12, aR_th=62, aR_ph=66, aR_bd=100, aR_bx=.25, aR_by=1, aR_bz=.1, aR_point=1, aR_fist=.1, aR_wz=0, fR_dz=.07)
    wl, wr = dict(b, aR_wz=26, aR_bx=.65, hd_z=8, nk_y=10), dict(b, aR_wz=-26, aR_bx=-.35, hd_z=-10, nk_y=-10); hand = dict(b, aR_th=84, aR_ph=68, aR_bd=28, aR_by=.8, aR_point=0, aR_fist=0, aR_wx=-68, hd_y=34, hd_x=-14, hd_z=6, nk_y=14, ch_y=-20)
    nail = dict(OFF, hx=-.10, hy=-.07, hr_z=13, hr_y=-10, sp_z=-9, ch_z=-7, ch_y=8, ch_x=-3, nk_y=0, hd_z=8, hd_y=22, hd_x=14, aR_hip=1, aL_th=56, aL_ph=58, aL_bd=112, aL_bx=.1, aL_by=1, aL_bz=.35, aL_fist=.38, aL_wx=22, aL_tw=150, fL_dx=.10, fR_dx=.02, fL_yaw=34, fR_yaw=12, fL_dz=.07, fR_dz=0); blow = dict(nail, aL_bd=122, aL_th=66, hd_x=6, hd_y=16, aL_fist=.15, hy=-.10)
    return Keys([(0, wl, "smooth"), (.5, wr, "smooth"), (1, wl, "smooth"), (1.5, wr, "smooth"), (2, wl, "smooth"), (2.6, dict(b, hy=-.10), "smooth"), (3, hand, "back"), (3.8, dict(hand, hy=-.10, nk_y=20), "smooth"), (4.6, nail, "smooth"), (5.2, dict(nail, hy=-.10, aL_fist=.25), "smooth"), (5.8, blow, "smooth"), (6.3, nail, "smooth"), (6.7, dict(nail, hy=-.10, hr_z=16), "smooth"), (7.5, dict(b, hy=-.09), "smooth")])
def whip(u):                                                       # hair whip: head circles, wide squat, hands on knees then up
    k = u / 2; e = 1 - bump(u, 0, .8)
    return dict(hy=-.17 - .05 * (.5 - .5 * Cs(u)), hz=-.03, hx=.05 * S(k), hr_x=12 + 6 * Cs(k), hr_z=6 * S(k), sp_x=12 + 10 * e * Cs(k), sp_z=11 * e * S(k), ch_x=6 + 14 * e * Cs(k), ch_z=15 * e * S(k), nk_x=20 * e * Cs(k), nk_z=16 * e * S(k), hd_x=24 * e * Cs(k) - 6, hd_z=22 * e * S(k), hd_y=-14 * e * S(k), aL_knee=1, aR_knee=1, aL_th=45, aR_th=45, fL_dx=.12, fR_dx=.12, fL_yaw=32, fR_yaw=32, fL_kx=.7, fR_kx=.7)
def stomp():                                                       # stomp, stomp, clap overhead, hip slap
    r = dict(OFF, hy=-.09, hx=0, hr_z=0, hr_y=0, ch_x=0, ch_y=0, hd_x=-4, hd_y=0, hd_z=0, fL_dx=.07, fR_dx=.07, fL_yaw=22, fR_yaw=22, fL_lift=0, fR_lift=0, fL_dz=0, fR_dz=0, fL_pitch=0, fR_pitch=0, aL_th=48, aL_ph=40, aL_bd=80, aL_bx=0, aL_by=.5, aL_bz=1, aL_fist=.9, aR_th=48, aR_ph=40, aR_bd=80, aR_bx=0, aR_by=.5, aR_bz=1, aR_fist=.9)
    kn = dict(r, hx=-.07, hr_z=10, ch_y=16, hd_y=-8, hy=-.04, fL_lift=.24, fL_dz=.15, fL_pitch=14, fL_kx=.5, aR_th=70, aR_ph=70, aL_th=42, aL_ph=-30); kr = {**r, **mirror(kn)}; dn = dict(r, hy=-.15, ch_x=8, hd_x=4)
    wide = dict(r, aL_th=128, aL_ph=20, aL_bd=26, aL_by=1, aL_fist=0, aR_th=128, aR_ph=20, aR_bd=26, aR_by=1, aR_fist=0, ch_x=-8, hd_x=-14, hy=-.04); clap = dict(wide, aL_th=150, aL_ph=48, aL_bd=52, aL_bx=-1, aL_by=.5, aL_bz=.2, aR_th=150, aR_ph=48, aR_bd=52, aR_bx=-1, aR_by=.5, aR_bz=.2, hy=-.12)
    slap = dict(r, yaw=42, hr_x=12, hr_z=-14, hx=.09, ch_x=8, ch_y=16, hd_y=-44, nk_y=-14, hd_x=-6, aL_butt=1, aR_knee=0, aR_hip=1, hy=-.13)
    return Keys([(0, dn, "smooth"), (.5, kn, "out"), (1, dn, "in"), (1.5, kr, "out"), (2, dn, "in"), (2.5, wide, "out"), (2.95, clap, "in"), (3.35, wide, "out"), (3.75, clap, "in"), (4.5, dict(slap, aL_butt=0, aL_th=70, aL_ph=-40, aL_bd=40, aL_fist=0), "smooth"), (5, slap, "in"), (5.5, dict(slap, aL_butt=0, aL_th=70, aL_ph=-40, aL_bd=40, aL_fist=0, hr_z=-6), "out"), (6, slap, "in"), (6.35, dict(slap, aL_butt=0, aL_th=66, aL_ph=-25, aL_bd=40, aL_fist=.2, yaw=26, hr_z=-6), "smooth"), (6.75, dict(r, hy=-.07), "smooth"), (7, dn, "in"), (7.5, dict(r, hy=-.05), "out")])
def drop():                                                        # slow wind down low, hands up the body, pop back up
    a = dict(OFF, hy=-.06, hr_z=10, hx=-.07, ch_x=-6, hd_x=-8, aL_th=165, aL_ph=20, aL_bd=60, aL_bx=-1, aL_by=.6, aL_bz=-.3, aR_th=165, aR_ph=20, aR_bd=60, aR_bx=-1, aR_by=.6, aR_bz=-.3, fL_dx=.12, fR_dx=.12, fL_yaw=36, fR_yaw=36, fL_kx=.8, fR_kx=.8)
    m = lambda hy, s, **k: dict(a, hy=hy, hx=.07 * s, hr_z=-11 * s, sp_z=8 * s, hd_z=8 * s, hd_y=10 * s, **k); low = dict(m(-.36, 0), aL_knee=1, aR_knee=1, hr_x=8, sp_x=6, hd_x=-12, ch_x=-4)
    return Keys([(0, a, "smooth"), (1, m(-.13, 1), "smooth"), (2, m(-.21, -1), "smooth"), (3, m(-.29, 1), "smooth"), (4, low, "smooth"), (4.5, dict(low, hy=-.31), "smooth"), (5, low, "smooth"), (5.5, dict(low, hy=-.31, hr_x=20), "smooth"), (5.9, dict(low, hr_x=24, hy=-.30), "smooth"), (6.5, dict(a, hy=-.17, hr_x=18, sp_x=11, ch_x=6, aL_knee=.6, aR_knee=.6), "smooth"), (7.5, dict(a, hy=-.03, ch_x=-14, hd_x=-16, hr_x=-7), "back")])
def idle(u):                                                       # tired feet: sways, rubs the bump, hand on the aching back
    l = S(u / 8); b = .5 - .5 * Cs(u / 2)
    return dict(hx=.045 * l, hy=-.030 - .012 * b, hr_z=7 * l, hr_y=4 * S(u / 8 + .2), hr_x=-5, sp_z=-5 * l, sp_x=-4, ch_x=-3 + 2.5 * S(u / 4), ch_z=-3 * l, nk_z=-3 * l, hd_z=7 * S(u / 8 - .1), hd_y=12 * S(u / 8 + .3), hd_x=-2 + 3 * S(u / 4 + .2), aL_belly=.5 + .5 * S(u / 4), aL_under=.5 - .5 * S(u / 4), aR_back=1, fL_dx=.03, fR_dx=.05, fL_yaw=16, fR_yaw=24)
def cheer(u):                                                      # finale: jumping, waving both arms side to side
    b = abs(S(u / 2)); j = b ** 1.4; l = S(u / 4)
    return dict(ry=.085 * j, hy=-.12 * (1 - j) - .02, hr_z=7 * l, ch_z=-10 * l, ch_x=-10, hd_x=-14, hd_z=-8 * l, hd_y=10 * l, sp_z=-7 * l, aL_th=160 - 24 * l, aL_ph=14, aL_bd=24, aL_by=1, aL_bz=.2, aL_fist=0, aR_th=160 + 24 * l, aR_ph=14, aR_bd=24, aR_by=1, aR_bz=.2, aR_fist=0, aL_wx=-20 * S(u), aR_wx=20 * S(u), fL_dx=.05, fR_dx=.05, fL_lift=.085 * j, fR_lift=.085 * j, fL_pitch=24 * j, fR_pitch=24 * j)
CLIPS = dict(mama_idle=idle, mama_groove=groove, mama_twerk=twerk, mama_shimmy=shimmy, mama_pop=pop(), mama_hype=hype, mama_sass=sass(), mama_whip=whip, mama_stomp=stomp(), mama_drop=drop(), mama_cheer=cheer)

# ------------------------------------------------------------------------------------------- secondary motion
JIG = dict(belly=((9.0, 7.0), .020, 1.0), breast_l=((11.5, 5.0), .026, 1.0), breast_r=((11.0, 5.0), .026, 1.0), butt_l=((13.0, 5.5), .026, 1.0), butt_r=((12.5, 5.5), .026, 1.0))   # (omega, damping), clamp, gain
CH = [["ponytail_%d" % (i + 1) for i in range(5)], ["earring_l"], ["earring_r"], ["strand_l"], ["strand_r"]]
def secondary(rig, QX):
    """spring offsets (jiggle bones) and verlet chains, run over three loops so frame 107 matches frame 0"""
    sub = 6; dt = 1 / FPS / sub; F = len(QX) - 1; I = rig.i; loc = [dict() for _ in QX]; rot = [dict() for _ in QX]
    def at(f): f = f % F; i = int(f); a = f - i; return i, a
    J = {k: (np.zeros(3), np.zeros(3)) for k in JIG}; anchors = {k: np.array([x[1][I[k]] for x in QX[:-1]]) for k in JIG}; acc = {}
    for k, A in anchors.items(): a = (np.roll(A, -1, 0) - 2 * A + np.roll(A, 1, 0)) * FPS ** 2; acc[k] = .25 * np.roll(a, 1, 0) + .5 * a + .25 * np.roll(a, -1, 0)
    pts = {}; tips = []
    for c, ch in enumerate(CH):
        Q, X = QX[0]; pts[c] = [X[I[ch[0]]].copy()]
        for n in ch: k = I[n]; pts[c].append(pts[c][-1] + Q[rig.p[k]] @ (rig.Tl[k] - rig.H[k]))
        pts[c] = [np.array(pts[c]), np.array(pts[c])]
    for st in range(F * sub * 3 + 1):
        f = st / sub; i, a = at(f); i2 = (i + 1) % F; Q = QX[i][0] * (1 - a) + QX[i2][0] * a; X = QX[i][1] * (1 - a) + QX[i2][1] * a
        for k, ((om, dm), cl, g) in JIG.items():
            o, v = J[k]; ac = acc[k][i] * (1 - a) + acc[k][i2] * a; v = v + dt * (-(om * 2) ** 2 * o - dm * 2 * v - g * ac); o = o + dt * v; m = np.linalg.norm(o)
            if m > cl: o = o * cl / m; v *= .9
            J[k] = (o, v)
        for c, ch in enumerate(CH):
            p, q = pts[c]; new = p.copy(); par = I[rig.n[rig.p[I[ch[0]]]]]; new[0] = X[I[ch[0]]]; pq = Q[par]; hair = c == 0; dr = .955 if hair else .965
            for j, n in enumerate(ch):
                k = I[n]; L = np.linalg.norm(rig.Tl[k] - rig.H[k]); rd = pq @ (rig.Tl[k] - rig.H[k]) / L; vel = np.clip((p[j + 1] - q[j + 1]) * dr, -.02, .02); x = p[j + 1] + vel + np.array([0, -9.8, 0]) * dt * dt * (1.7 if hair else 1.0)
                sk = (.30, .050, .020, .012, .010)[j] if hair else (.02 if "ear" in ch[0] else .06); x = x + (new[j] + rd * L - x) * sk
                if hair:                                                      # keep the tail off the back and shoulders
                    b = I["spine_03"]; bq = Q[b]; lo = bq.T @ (x - X[b]); hh = rig.H[b] + lo; lim = -.135 - .02 * (j > 1)
                    if abs(hh[0]) < .19 and .95 < hh[1] < 1.52 and lim < hh[2] < .25: lo[2] += (lim - hh[2]); x = X[b] + bq @ lo
                    if hh[1] >= 1.52 and np.linalg.norm(hh - [0, 1.70, .02]) < .15: d_ = hh - [0, 1.70, .02]; x = X[b] + bq @ (rig.H[b] * 0 + (np.array([0, 1.70, .02]) + unit(d_) * .15) - rig.H[b])
                dv = unit(x - new[j]); rr = pq @ (rig.Tl[k] - rig.H[k]) / L if hair else rd; an = np.arccos(np.clip(dv @ rr, -1, 1)); mx = ((.75, .62, .55, .55, .55)[j] if hair else 1.0)
                if an > mx: dv = axang(np.cross(rr, dv), mx) @ rr
                x = new[j] + dv * L; new[j + 1] = x
                if hair: pq = between(pq @ (rig.Tl[k] - rig.H[k]), x - new[j]) @ pq
            pts[c] = [new, p]
        if st >= F * sub * 2 and st % sub == 0:
            fi = (st - F * sub * 2) // sub; Q0, X0 = QX[fi % F]
            for k in JIG: loc[fi][k] = Q0[rig.p[I[k]]].T @ J[k][0]
            tips.append([pts[c][0].copy() - pts[c][0][0] for c in range(len(CH))])
    for c in range(len(CH)):                                                   # a touch of smoothing, periodic (the ponytail is heavy: more)
        a = np.array([t[c] for t in tips[:F]])
        for _ in range(6 if c == 0 else 1): a = .25 * np.roll(a, 1, 0) + .5 * a + .25 * np.roll(a, -1, 0)
        for f in range(F + 1): tips[f][c] = a[f % F]
    for fi in range(F + 1):
            Q0, X0 = QX[fi % F]
            for c, ch in enumerate(CH):
                gq = Q0[I[rig.n[rig.p[I[ch[0]]]]]]
                for j, n in enumerate(ch): k = I[n]; d = rig.Tl[k] - rig.H[k]; nq = between(gq @ d, tips[fi][c][j + 1] - tips[fi][c][j]) @ gq; rot[fi][n] = gq.T @ nq; gq = nq
    for d in (loc, rot):                                                       # exact loop closure
        for k in d[F]:
            for f in range(F - 8, F + 1): w = (f - F + 8) / 8; d[f][k] = d[f][k] * (1 - w) + d[0][k] * w if f < F else d[0][k]
    return loc, rot


def quat(m):
    w = np.sqrt(max(0, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    if w > .05: q = np.array([w, (m[2, 1] - m[1, 2]) / (4 * w), (m[0, 2] - m[2, 0]) / (4 * w), (m[1, 0] - m[0, 1]) / (4 * w)])
    else:
        i = int(np.argmax(np.diag(m))); j, k = (i + 1) % 3, (i + 2) % 3; r = np.sqrt(max(1e-12, 1 + m[i, i] - m[j, j] - m[k, k])); q = np.zeros(4); q[1 + i] = r / 2; q[0] = (m[k, j] - m[j, k]) / (2 * r); q[1 + j] = (m[j, i] + m[i, j]) / (2 * r); q[1 + k] = (m[k, i] + m[i, k]) / (2 * r)
    return q / np.linalg.norm(q)
def arms_last(rig, QX, loc):
    """soften arm pops (periodic), then clear the hands off the body as it really is, jiggle included. Nothing may move the arms after this"""
    I, F = rig.i, len(QX) - 1; ar = [k for k in rig.order if rig.n[k].split("_")[0] in ("clavicle", "upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")]; E = {k: np.array([Q[rig.p[k]].T @ Q[k] for Q, X in QX[:F]]) for k in ar}
    for k in ar:
        if rig.n[k].split("_")[0] in ("clavicle", "upperarm", "lowerarm", "hand"): U, _, Vt = np.linalg.svd(.22 * np.roll(E[k], 1, 0) + .56 * E[k] + .22 * np.roll(E[k], -1, 0)); E[k] = U @ Vt
    base = []; T = np.zeros((F, 2, 3)); N = 6
    for f in range(F):
        Q, X = QX[f]
        for k in ar: p = rig.p[k]; Q[k] = Q[p] @ E[k][f]; X[k] = X[p] + Q[p] @ (rig.H[k] - rig.H[p])
        base.append((Q.copy(), X.copy()))
    for it in range(N if rig.body is not None else 0):                        # push out, spread the push over the neighbouring frames, push out the rest
        for f in range(F):
            Q, X = base[f][0].copy(), base[f][1].copy()
            for a, sd in enumerate("lr"): rig.shift(Q, X, sd, T[f, a])
            mv = rig.collide(Q, X, loc[f])
            for a, sd in enumerate("lr"):
                T[f, a] += mv[sd]
                if it == N - 1: rig.shift(Q, X, sd, mv[sd])
            QX[f] = (Q, X)
        if it < N - 1: T = .25 * np.roll(T, 1, 0) + .5 * T + .25 * np.roll(T, -1, 0)
    QX[F] = (QX[0][0].copy(), QX[0][1].copy())
def bake(rig, fn):
    n = len(rig.n); rig.last = {}; QX = [rig.pose({**BASE, **fn(f / FR * NB)}) for f in range(FR + 1)]; loc, rot = secondary(rig, QX); arms_last(rig, QX, loc); q = np.zeros((FR + 1, n, 4)); l = np.zeros((FR + 1, n, 3))
    for f, (Q, X) in enumerate(QX):
        for k in range(n):
            p = rig.p[k]; E = Q[k] if p < 0 else Q[p].T @ Q[k]; E = rot[f].get(rig.n[k], E); B = rig.R[k].T @ (C @ E @ C.T) @ rig.R[k]; q[f, k] = quat(B)
            if f and q[f, k] @ q[f - 1, k] < 0: q[f, k] *= -1
            t = X[k] - rig.H[k] if p < 0 else Q[p].T @ (X[k] - X[p]) - (rig.H[k] - rig.H[p])
            if rig.n[k] in loc[f]: t = t + loc[f][rig.n[k]]
            l[f, k] = rig.R[k].T @ (C @ t)
    q[FR] = q[0] * np.sign((q[0] * q[FR]).sum(-1, keepdims=True) + 1e-12); l[FR] = l[0]; return q, l, QX

"""10 unique beat-synced goofy dance clips + analytical IK & drool/belt Verlet physics for Goofy Adult Dancer.
Character axes: +X left, +Y up, +Z front. 8 beats @ 134.4 BPM (107 frames @ 30 fps, exact loop closure)."""
import numpy as np

NB, FPS = 8, 30
FR = 107
BEAT = FR / FPS / NB
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]])  # character -> blender

unit = lambda v: np.asarray(v, float) / max(np.linalg.norm(v), 1e-9)


def _r(a, i, j):
    m = np.eye(3)
    c, s = np.cos(np.radians(a)), np.sin(np.radians(a))
    m[i, i] = m[j, j] = c
    m[i, j] = -s
    m[j, i] = s
    return m


rx = lambda a: _r(a, 1, 2)
ry = lambda a: _r(a, 2, 0)
rz = lambda a: _r(a, 0, 1)
R3 = lambda x=0, y=0, z=0: ry(y) @ rx(x) @ rz(z)


def axang(ax, a):
    x, y, z = unit(ax)
    c, s = np.cos(a), np.sin(a)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K


def quat(m):
    w = np.sqrt(max(0.0, 1.0 + m[0, 0] + m[1, 1] + m[2, 2])) / 2.0
    if w > 0.05:
        q = np.array([w, (m[2, 1] - m[1, 2]) / (4 * w), (m[0, 2] - m[2, 0]) / (4 * w), (m[1, 0] - m[0, 1]) / (4 * w)])
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        r = np.sqrt(max(1e-12, 1.0 + m[i, i] - m[j, j] - m[k, k]))
        q = np.zeros(4)
        q[1 + i] = r / 2.0
        q[0] = (m[k, j] - m[j, k]) / (2 * r)
        q[1 + j] = (m[j, i] + m[i, j]) / (2 * r)
        q[1 + k] = (m[k, i] + m[i, k]) / (2 * r)
    return q / np.linalg.norm(q)


def rlog(m):
    q = quat(m)
    a = 2 * np.arctan2(np.linalg.norm(q[1:]), q[0])
    a = a - 2 * np.pi if a > np.pi else a
    return unit(q[1:]) * a if abs(a) > 1e-8 else np.zeros(3)


def rexp(v):
    a = np.linalg.norm(v)
    return axang(v, a) if a > 1e-8 else np.eye(3)


def fr(a, b):
    a = unit(a)
    b = unit(b - a * (a @ b))
    return np.stack([a, b, np.cross(a, b)], 1)


def between(a, b):
    a, b = unit(a), unit(b)
    c = np.cross(a, b)
    n = np.linalg.norm(c)
    return np.eye(3) if n < 1e-7 else axang(c, np.arctan2(n, np.clip(a @ b, -1, 1)))


S = lambda x: float(np.sin(2 * np.pi * x))
Cs = lambda x: float(np.cos(2 * np.pi * x))
P_ = lambda x: max(0.0, x)


def _back(f):
    s = 1.70158
    f -= 1.0
    return f * f * ((s + 1) * f + s) + 1.0


EASE = dict(
    lin=lambda f: f,
    smooth=lambda f: f * f * (3 - 2 * f),
    out=lambda f: 1 - (1 - f) ** 3,
    **{"in": lambda f: f ** 3},
    back=_back,
    snap=lambda f: 1 - (1 - min(1.0, f * 2.0)) ** 4,
)

ARM = dict(th=18, ph=12, bd=28, bx=0, by=0, bz=1, fist=0.28, wx=0, wz=0, tw=0, shr=0, point=0)
CON = ("hip", "knee", "chest")
BASE = dict(
    yaw=0, rx=0, ry=0, rz=0, hx=0, hy=-0.035, hz=0,
    **{a + b: 0 for a in ("hr_", "sp_", "ch_", "nk_", "hd_") for b in "xyz"},
)
for _s in "LR":
    BASE.update({f"a{_s}_{k}": v for k, v in ARM.items()})
    BASE.update({f"a{_s}_{k}": 0 for k in CON})
    BASE.update({
        f"f{_s}_{k}": v
        for k, v in dict(dx=0.025, dz=0, lift=0, yaw=18, pitch=0, roll=0, kx=0.15, ky=0, kz=1).items()
    })

OFF = {f"a{s}_{k}": 0 for s in "LR" for k in CON}
ODD = {"yaw", "rx", "hx", *(a + b for a in ("hr_", "sp_", "ch_", "nk_", "hd_") for b in "yz")}


def mirror(P):
    o = {}
    for k, v in P.items():
        if len(k) > 2 and k[0] in "af" and k[1] in "LR" and k[2] == "_":
            k2 = k[0] + ("R" if k[1] == "L" else "L") + k[2:]
        else:
            k2 = k
            v = -v if k in ODD else v
        o[k2] = v
    return o


class Keys:
    def __init__(self, keys, base=None):
        cur = {**BASE, **(base or {})}
        self.k = []
        for b, ch, e in keys:
            cur = {**cur, **ch}
            self.k.append((float(b), cur, e))
        self.k.append((float(NB), self.k[0][1], "smooth"))

    def __call__(self, u):
        for (b0, p0, _), (b1, p1, e) in zip(self.k, self.k[1:]):
            if b0 <= u <= b1:
                f = EASE[e]((u - b0) / max(b1 - b0, 1e-9))
                return {k: p0[k] * (1 - f) + p1[k] * f for k in p0}
        return dict(self.k[-1][1])


class Rig:
    def __init__(self, names, parents, heads, tails, rot, surf):
        self.n = names
        self.i = {n: k for k, n in enumerate(names)}
        self.p = parents
        self.H = heads @ C
        self.Tl = tails @ C
        self.R = rot
        self.order = []

        def add(k):
            if k in self.order:
                return
            if self.p[k] >= 0:
                add(self.p[k])
            self.order.append(k)

        for k in range(len(names)):
            add(k)

        h = lambda n: self.H[self.i[n]]
        py = float(h("pelvis")[1])
        cy = float(h("spine_03")[1])

        self.con = {}
        self.last = {}
        for sd, sx in (("l", 1), ("r", -1)):
            c = {}
            for k, o, d, fd in (
                ("hip", (sx * 0.42, py + 0.03, 0.02), (-sx, 0, 0), (0, -0.45, 1)),
                ("chest", (sx * 0.065, cy + 0.02, 0.65), (0, 0, -1), (-sx, 0.45, 0)),
            ):
                q, n = surf(np.array(o, float), np.array(d, float))
                c[k] = (q, n, unit(fd))
            self.con[sd] = c
            up = np.cross(h("index_01_" + sd) - h("hand_" + sd), h("pinky_01_" + sd) - h("hand_" + sd))
            up = unit(up)
            up = up if up[1] > 0 else -up
            setattr(self, "bk_" + sd, up)

    def blend(self, key, A, B, w):
        if w < 1e-3:
            self.last.pop(key, None)
            return A, np.zeros(3)
        v = rlog(A.T @ B)
        l = self.last.get(key)
        if l is not None and np.linalg.norm(v) > 1e-6:
            alt = v - unit(v) * 2 * np.pi
            v = alt if np.linalg.norm(alt - l) < np.linalg.norm(v - l) else v
        self.last[key] = v
        return A @ rexp(v * w), v * w

    def pose(self, P):
        n = len(self.n)
        E = np.tile(np.eye(3), (n, 1, 1))
        I = self.i
        T = np.zeros((n, 3))
        Q = np.zeros((n, 3, 3))
        X = np.zeros((n, 3))
        Rq = {}

        E[I["Root"]] = ry(P["yaw"])
        E[I["pelvis"]] = R3(P["hr_x"], P["hr_y"], P["hr_z"])
        sp = R3(P["sp_x"] / 2, P["sp_y"] / 2, P["sp_z"] / 2)
        E[I["spine_01"]] = sp
        E[I["spine_02"]] = sp
        E[I["spine_03"]] = R3(P["ch_x"], P["ch_y"], P["ch_z"])
        E[I["neck_01"]] = R3(P["nk_x"], P["nk_y"], P["nk_z"])
        E[I["head"]] = R3(P["hd_x"], P["hd_y"], P["hd_z"])
        T[I["Root"]] = (P["rx"], P["ry"], P["rz"])
        T[I["pelvis"]] = (P["hx"], P["hy"], P["hz"])

        for sd, sx in (("l", 1), ("r", -1)):
            a = lambda k: P[f"a{sd.upper()}_{k}"]
            E[I["clavicle_" + sd]] = rz(sx * (P_(a("th") - 68) * 0.16 + a("shr")))

        def fk(k):
            p = self.p[k]
            if p < 0:
                Q[k] = Rq.get(k, E[k])
                X[k] = self.H[k] + T[k]
            else:
                Q[k] = Rq[k] if k in Rq else Q[p] @ E[k]
                X[k] = X[p] + Q[p] @ (self.H[k] - self.H[p] + T[k])

        for k in self.order:
            fk(k)

        Ry = ry(P["yaw"])
        knee = {}
        for sd, sx in (("l", 1), ("r", -1)):
            f = lambda k: P[f"f{sd.upper()}_{k}"]
            th, cf, ft = I["thigh_" + sd], I["calf_" + sd], I["foot_" + sd]
            A0 = self.H[ft]
            tgt = Ry @ np.array([A0[0] + sx * f("dx"), A0[1] + f("lift"), A0[2] + f("dz")]) + T[I["Root"]]
            h = X[th]
            L1, L2 = np.linalg.norm(self.H[cf] - self.H[th]), np.linalg.norm(A0 - self.H[cf])
            d = tgt - h
            D = np.linalg.norm(d)
            D2 = min(D, (L1 + L2) * 0.9985)
            u = d / max(D, 1e-8)
            tgt = h + u * D2
            kn = Ry @ np.array([sx * f("kx"), f("ky"), f("kz")])
            pl = unit(kn - u * (kn @ u))
            ca = np.clip((L1 ** 2 + D2 ** 2 - L2 ** 2) / (2 * L1 * D2), -1, 1)
            K = h + u * L1 * ca + pl * L1 * np.sqrt(1 - ca * ca)
            r0, r1 = self.H[cf] - self.H[th], A0 - self.H[cf]
            b0 = np.array([sx * 0.10, 0, 1.0])
            Rq[th] = fr(K - h, pl) @ fr(r0, b0).T
            Rq[cf] = fr(tgt - K, pl) @ fr(r1, b0).T
            Rq[ft] = Ry @ ry(sx * f("yaw")) @ rx(f("pitch")) @ rz(f("roll"))
            knee[sd] = (K, pl)

        for k in self.order:
            fk(k)

        ch = Q[I["spine_03"]]
        pv = I["spine_01"]
        for sd, sx in (("l", 1), ("r", -1)):
            a = lambda k: P[f"a{sd.upper()}_{k}"]
            ua, la, ha = I["upperarm_" + sd], I["lowerarm_" + sd], I["hand_" + sd]
            h = X[ua]
            d0 = self.H[la] - self.H[ua]
            d1 = self.H[ha] - self.H[la]
            d2 = self.H[I["middle_01_" + sd]] - self.H[ha]
            L1, L2 = np.linalg.norm(d0), np.linalg.norm(d1)
            bk = getattr(self, "bk_" + sd)
            t, f_ = np.radians(a("th")), np.radians(a("ph"))
            du = np.array([sx * np.cos(f_) * np.sin(t), -np.cos(t), np.sin(f_) * np.sin(t)])
            bh = np.array([sx * a("bx"), a("by"), a("bz")], float)
            pp = bh - du * (bh @ du)
            pp = unit(pp if np.linalg.norm(pp) > 1e-3 else np.cross(du, [0, 0, 1.0]))
            b = np.radians(a("bd"))
            df = unit(du * np.cos(b) + pp * np.sin(b))
            du, df = ch @ du, ch @ df
            hin = ch @ np.cross(unit([sx * np.cos(f_) * np.sin(t), -np.cos(t), np.sin(f_) * np.sin(t)]), pp)

            W = X[ha] * 0
            ws = 0.0
            Hq = np.zeros((3, 3))
            for k in CON:
                w = a(k)
                if w <= 1e-3:
                    continue
                if k == "knee":
                    K, pl = knee[sd]
                    up_ = unit(X[I["thigh_" + sd]] - K)
                    q, nn, fd = K + pl * 0.045 + up_ * 0.045, pl, unit(-up_ + sx * 0.3 * np.cross(pl, up_))
                else:
                    c0, n0, fd0 = self.con[sd][k]
                    j = I["spine_03"] if k == "chest" else I["pelvis"]
                    q = X[j] + Q[j] @ (c0 - self.H[j])
                    nn = Q[j] @ n0
                    fd = Q[j] @ fd0
                fd = unit(fd - nn * (fd @ nn))
                W = W + w * (q + nn * 0.025 - fd * 0.068)
                ws += w
                Hq = Hq + w * fr(fd, nn) @ fr(d2, bk).T

            m1 = min(1.0, ws)
            g0 = unit(np.cross(d0, [0, 0, 1.0]))
            g1 = unit(g0 - unit(d1) * (g0 @ unit(d1)))

            def limb(du_, df_, hin_):
                h2 = unit(hin_ - du_ * (hin_ @ du_))
                h3 = unit(hin_ - df_ * (hin_ @ df_))
                return fr(du_, h2) @ fr(d0, g0).T, fr(df_, h3) @ fr(d1, g1).T

            Ru, Qf = limb(du, df, hin)
            Qh = Qf @ axang(d1, np.radians(sx * a("tw"))) @ axang(np.cross(d2, bk), np.radians(a("wx"))) @ axang(bk, np.radians(sx * a("wz")))
            lf = np.radians(sx * a("tw")) * 0.5
            if ws > 0:
                W /= ws
                d = W - h
                D = max(0.10, min(np.linalg.norm(d), (L1 + L2) * 0.995))
                u = unit(d)
                pol = ch @ np.array([sx * 1.0, -0.22, -0.75])
                pl = unit(pol - u * (pol @ u))
                ca = np.clip((L1 ** 2 + D * D - L2 ** 2) / (2 * L1 * D), -1, 1)
                K = h + u * L1 * ca + pl * L1 * np.sqrt(1 - ca * ca)
                du2, df2 = unit(K - h), unit(h + u * D - K)
                Ru2, Qf2 = limb(du2, df2, unit(np.cross(du2, df2)))
                U, _, Vt = np.linalg.svd(Hq)
                Hq = U @ np.diag([1, 1, np.linalg.det(U @ Vt)]) @ Vt
                _, v = self.blend(sd + "h", Qf2, Hq, 1.0)
                tw2 = v @ unit(d1) * 0.5
                Ru, _ = self.blend(sd + "u", Ru, Ru2, m1)
                rel = Qf.T @ Qh
                Qf, _ = self.blend(sd + "f", Qf, Qf2, m1)
                rl, _ = self.blend(sd + "r", rel, Qf2.T @ Hq, m1)
                Qh = Qf @ rl
                lf = lf * (1 - m1) + tw2 * m1
            else:
                for k_ in "hufr":
                    self.last.pop(sd + k_, None)
            Rq[ua] = Ru
            Rq[la] = Qf @ axang(d1, lf)
            Rq[ha] = Qh

            for fn in ("thumb", "index", "middle", "ring", "pinky"):
                cv = a("fist") * (1 - m1) + 0.12 * m1
                pt = a("point") * (1 - m1)
                if fn == "index":
                    cv = cv * (1 - pt)
                elif pt > 0:
                    cv = cv * (1 - pt) + pt * (1.0 if fn != "thumb" else 0.75)
                for j in range(3):
                    k = I[f"{fn}_0{j+1}_{sd}"]
                    dd = self.Tl[k] - self.H[k]
                    axs = np.cross(dd, -bk) if fn != "thumb" else np.cross(dd, unit(self.H[I["pinky_01_" + sd]] - self.H[I["thumb_01_" + sd]]) - bk * 0.8)
                    E[k] = axang(axs, np.radians((76, 88, 56)[j] * cv if fn != "thumb" else (16, 34, 46)[j] * cv))

        for k in self.order:
            fk(k)
        return Q, X


# ------------------------------------------------------------------------------------------- 10 UNIQUE GOOFY BEAT-SYNCED DANCE CLIPS
def step(u, a=0.075, per=2.0):
    l, r = P_(S(u / per)), P_(-S(u / per))
    return dict(fL_lift=a * l ** 2, fR_lift=a * r ** 2, fL_pitch=24 * l ** 2, fR_pitch=24 * r ** 2)


def idle(u):
    """1. Awkward Slouched Bob: hunched knees, uneven shoulders, drool-bobbing on the beat."""
    b = 0.5 - 0.5 * Cs(u)
    sw = S(u / 4.0)
    return dict(
        hx=0.03 * sw, hy=-0.055 - 0.022 * b,
        hr_x=8, hr_z=6 * sw, sp_x=10, ch_x=8 + 6 * b, ch_z=-8 * sw,
        nk_x=10, hd_x=-10 + 12 * b, hd_z=14 * sw + 6, hd_y=12 * S(u / 8.0),
        aL_shr=10, aR_shr=-4,
        aL_th=34 + 14 * b, aL_ph=32, aL_bd=72 + 12 * sw, aL_wx=34, aL_fist=0.35,
        aR_th=24 + 10 * b, aR_ph=22, aR_bd=58 - 12 * sw, aR_wx=28, aR_fist=0.30,
        fL_dx=0.04, fR_dx=0.05, fL_kx=-0.20, fR_kx=-0.10, fL_yaw=-10, fR_yaw=28,
    )


def flail(u):
    """2. Noodle-Arm Wacky Flail: spindly arms flailing wildly overhead out of phase while knees knock!"""
    s1 = S(u / 2.0)
    s2 = S(u)
    b = abs(S(u / 2.0))
    return dict(
        hx=0.06 * s1, hy=-0.09 + 0.04 * b,
        hr_z=14 * s1, sp_z=-12 * s1, ch_z=16 * s1, ch_x=-8 + 10 * b,
        hd_z=-22 * s1, hd_y=18 * s2, hd_x=-10 + 12 * b,
        aL_th=132 + 34 * s2, aL_ph=18 + 32 * s1, aL_bd=46 + 44 * Cs(u), aL_by=0.8, aL_bz=0.4, aL_wx=45 * s2, aL_fist=0.05,
        aR_th=132 - 34 * s2, aR_ph=18 - 32 * s1, aR_bd=46 - 44 * Cs(u), aR_by=0.8, aR_bz=0.4, aR_wx=-45 * s2, aR_fist=0.05,
        fL_dx=0.07, fR_dx=0.07, fL_kx=-0.55 * (1 - b), fR_kx=-0.55 * (1 - b), fL_yaw=-14, fR_yaw=-14,
    )


def chicken(u):
    """3. Goofy Funky Chicken: flapping chicken-wing elbows & neck bobbing forward-back on every half-beat!"""
    fl = 0.5 - 0.5 * Cs(u * 2.0)  # rapid beat-locked wing flaps!
    sw = S(u / 4.0)
    return dict(
        **step(u, a=0.065, per=2.0),
        hx=0.05 * sw, hy=-0.08 - 0.03 * fl,
        hr_x=12, sp_x=10, ch_x=8, ch_z=10 * sw,
        nk_x=18 * fl, hd_x=-14 * fl + 8, hd_z=14 * sw,
        aL_th=46 + 52 * fl, aL_ph=-10, aL_bd=128, aL_bx=-1.0, aL_by=-0.2, aL_bz=0.4, aL_wx=30, aL_fist=0.55,
        aR_th=46 + 52 * fl, aR_ph=-10, aR_bd=128, aR_bx=-1.0, aR_by=-0.2, aR_bz=0.4, aR_wx=30, aR_fist=0.55,
        fL_dx=0.06, fR_dx=0.06, fL_yaw=28, fR_yaw=28,
    )


def stumble():
    """4. Asymmetric Stumble-Groove: comical limpy high-step on the left ankle-brace foot & sideways catch!"""
    a = dict(OFF, hy=-0.06, hx=-0.06, hr_z=-14, ch_z=12, hd_z=-18, hd_y=16, fL_dx=0.05, fR_dx=0.06,
             aL_th=92, aL_ph=15, aL_bd=42, aL_wx=-28, aL_fist=0.1,
             aR_th=45, aR_ph=40, aR_bd=75, aR_wx=35, aR_fist=0.2)
    hop_l = dict(a, hy=-0.02, hx=0.08, hr_z=16, ch_z=-16, hd_z=22, fL_lift=0.19, fL_dz=0.14, fL_pitch=-16,
                 aL_th=136, aL_bd=24, aR_th=88, aR_ph=-25, aR_bd=52)
    catch = dict(a, hy=-0.16, hx=0.09, hr_x=18, sp_x=14, ch_x=10, hd_x=-18, hd_z=-14,
                 aL_th=78, aL_ph=65, aL_bd=36, aR_th=115, aR_ph=-20, aR_bd=35)
    hop_r = {**a, **mirror(hop_l), "fR_lift": 0.14}
    return Keys([
        (0, a, "smooth"), (1, hop_l, "out"), (2, catch, "in"), (3, a, "smooth"),
        (4, hop_r, "out"), (5, catch, "in"), (6, hop_l, "out"), (7, a, "smooth"),
    ])


def robot():
    """5. Broken Glitchy Robot: snapped 90-deg robot clicks beats 1-4 -> sudden floppy noodle glitch beats 5-8!"""
    r1 = dict(OFF, hy=-0.05, hr_z=0, ch_y=18, hd_y=-24, hd_z=18,
              aL_th=90, aL_ph=85, aL_bd=90, aL_by=1, aL_bz=0, aL_fist=0.05,
              aR_th=90, aR_ph=0, aR_bd=90, aR_by=-1, aR_bz=0, aR_fist=0.05)
    r2 = {**OFF, **mirror(r1), "hd_z": -22}
    r3 = dict(r1, hy=-0.11, ch_y=0, hd_y=0, hd_x=-20, hd_z=0,
              aL_th=90, aL_ph=45, aL_bd=92, aL_bx=-1, aL_by=0, aL_bz=0,
              aR_th=90, aR_ph=45, aR_bd=92, aR_bx=-1, aR_by=0, aR_bz=0)
    gl1 = dict(OFF, hy=-0.14, hx=0.08, hr_z=18, sp_z=-18, ch_z=22, hd_z=-28, hd_x=18,
               aL_th=145, aL_ph=10, aL_bd=25, aL_wx=45, aR_th=35, aR_ph=55, aR_bd=95, aR_wx=-40)
    gl2 = {**OFF, **mirror(gl1)}
    return Keys([
        (0, r1, "snap"), (1, r2, "snap"), (2, r3, "snap"), (3, r1, "snap"),
        (4.5, gl1, "snap"), (5.5, gl2, "snap"), (6.5, gl1, "snap"), (7.2, r3, "snap"),
    ])


def wiggle(u):
    """6. Spindly Jelly Wiggle: rubbery S-wiggle from knees to bald dome with floppy jazz hands!"""
    w = u / 2.0
    sw = S(w)
    return dict(
        hx=0.08 * sw, hy=-0.075 - 0.025 * abs(S(u)),
        hr_z=18 * sw, hr_y=16 * Cs(w),
        sp_z=-20 * S(w - 0.18), ch_z=22 * S(w - 0.36), ch_y=-16 * Cs(w),
        hd_z=-24 * S(w - 0.55), hd_y=18 * sw,
        aL_th=78 + 38 * S(w - 0.1), aL_ph=22 + 24 * Cs(w), aL_bd=52 + 34 * S(w - 0.3), aL_wx=38 * S(u), aL_fist=0.06,
        aR_th=78 - 38 * S(w - 0.1), aR_ph=22 - 24 * Cs(w), aR_bd=52 - 34 * S(w - 0.3), aR_wx=-38 * S(u), aR_fist=0.06,
        fL_dx=0.08, fR_dx=0.08, fL_kx=0.35 * sw, fR_kx=-0.35 * sw,
    )


def airguitar(u):
    """7. Unhinged Air-Guitar Jam: wide skinny stance, frantic beat strumming & wild headbanging!"""
    st = S(u * 2.0)  # fast beat strumming!
    hb = 0.5 - 0.5 * Cs(u)
    return dict(
        yaw=-26, hx=0.04 * S(u / 4.0), hy=-0.12 - 0.03 * hb,
        hr_x=10, sp_x=12, ch_x=10 + 10 * hb, ch_y=18,
        nk_x=16 * hb, hd_x=-14 + 34 * hb, hd_z=16 * S(u / 4.0),
        # Left hand gripping imaginary fretboard, right hand strumming wildly!
        aL_th=72, aL_ph=58, aL_bd=64, aL_bx=-0.4, aL_by=0.6, aL_bz=0.6, aL_tw=55, aL_fist=0.75,
        aR_th=46 + 22 * st, aR_ph=52, aR_bd=92 + 24 * st, aR_bx=-0.8, aR_by=0.4, aR_bz=0.4, aR_wx=28 * st, aR_fist=0.65,
        fL_dx=0.14, fR_dx=0.14, fL_dz=0.08, fR_dz=-0.06, fL_yaw=32, fR_yaw=32,
    )


def charleston(u):
    """8. Knock-Kneed Charleston: goofy inward/outward knee knock & alternating heel kicks on every beat!"""
    s = S(u / 2.0)
    k = Cs(u)
    return dict(
        **step(u, a=0.09, per=2.0),
        hx=0.05 * s, hy=-0.11 + 0.04 * abs(s),
        hr_x=12, hr_z=10 * s, ch_x=10, ch_y=-14 * s, hd_x=-12, hd_z=16 * s,
        aL_th=62 + 32 * s, aL_ph=42 - 36 * s, aL_bd=86, aL_wx=-35 * k, aL_fist=0.05,
        aR_th=62 - 32 * s, aR_ph=42 + 36 * s, aR_bd=86, aR_wx=35 * k, aR_fist=0.05,
        fL_dx=0.08, fR_dx=0.08, fL_kx=-0.65 * P_(k) + 0.45 * P_(-k), fR_kx=-0.65 * P_(k) + 0.45 * P_(-k),
        fL_yaw=-26 * P_(k) + 36 * P_(-k), fR_yaw=-26 * P_(k) + 36 * P_(-k),
    )


def hype(u):
    """9. GO! GO! GO! Deranged Cheer: chaotic uneven bounces, wild overhead pumps & head thrown back!"""
    b = abs(S(u / 2.0))
    s = S(u / 2.0)
    return dict(
        **step(u, a=0.13, per=2.0),
        hx=0.06 * s, hy=-0.10 + 0.06 * b,
        hr_z=12 * s, ch_x=-14 + 10 * b, ch_z=-12 * s,
        hd_x=-22 + 14 * b, hd_z=18 * s, hd_y=-14 * s,
        aL_th=145 + 22 * P_(s), aL_ph=16, aL_bd=34 - 22 * P_(s), aL_by=0.9, aL_bz=0.4, aL_fist=0.80,
        aR_th=145 + 22 * P_(-s), aR_ph=16, aR_bd=34 - 22 * P_(-s), aR_by=0.9, aR_bz=0.4, aR_fist=0.80,
        fL_dx=0.08, fR_dx=0.08, fL_yaw=28, fR_yaw=28,
    )


def finale(u):
    """10. Manic Spin-Hop Finale: bouncy goofy hops kicking mismatched sneakers & windmilling arms!"""
    b = abs(S(u / 2.0))
    j = b ** 1.3
    l = S(u / 4.0)
    return dict(
        ry=0.085 * j, hy=-0.10 * (1 - j) - 0.02,
        hr_z=14 * l, ch_z=-16 * l, ch_x=-12,
        hd_x=-18, hd_z=-18 * l, hd_y=18 * l,
        aL_th=156 - 32 * l, aL_ph=12, aL_bd=26, aL_by=1.0, aL_bz=0.25, aL_wx=34 * S(u), aL_fist=0.05,
        aR_th=156 + 32 * l, aR_ph=12, aR_bd=26, aR_by=1.0, aR_bz=0.25, aR_wx=-34 * S(u), aR_fist=0.05,
        fL_dx=0.09, fR_dx=0.09, fL_lift=0.085 * j, fR_lift=0.085 * j, fL_pitch=28 * j, fR_pitch=28 * j,
        fL_yaw=-16 + 44 * j, fR_yaw=32 - 36 * j,
    )


CLIPS = dict(
    goofy_idle=idle,
    goofy_flail=flail,
    goofy_chicken=chicken,
    goofy_stumble=stumble(),
    goofy_robot=robot(),
    goofy_wiggle=wiggle,
    goofy_airguitar=airguitar,
    goofy_charleston=charleston,
    goofy_hype=hype,
    goofy_finale=finale,
)

# ------------------------------------------------------------------------------------------- secondary Verlet physics (swinging drool + flopping belt tail!)
CH = [["drool_1", "drool_2"], ["belt_tail"]]


def secondary(rig, QX):
    sub = 6
    dt = 1.0 / FPS / sub
    F = len(QX) - 1
    I = rig.i
    rot = [dict() for _ in QX]
    chains = [ch for ch in CH if all(n in I for n in ch)]

    def at(f):
        f = f % F
        i = int(f)
        return i, f - i

    pts = {}
    tips = []
    for c, ch in enumerate(chains):
        Q, X = QX[0]
        p0 = [X[I[ch[0]]].copy()]
        for n in ch:
            k = I[n]
            p0.append(p0[-1] + Q[k] @ (rig.Tl[k] - rig.H[k]))
        pts[c] = [np.array(p0), np.array(p0)]

    for st in range(F * sub * 3 + 1):
        f = st / sub
        i, a = at(f)
        i2 = (i + 1) % F
        Q = QX[i][0] * (1 - a) + QX[i2][0] * a
        X = QX[i][1] * (1 - a) + QX[i2][1] * a

        for c, ch in enumerate(chains):
            p, q = pts[c]
            new = p.copy()
            par = rig.p[I[ch[0]]]
            new[0] = X[I[ch[0]]]
            pq = Q[par]
            for j, n in enumerate(ch):
                k = I[n]
                L = max(np.linalg.norm(rig.Tl[k] - rig.H[k]), 1e-4)
                rd = unit(pq @ (rig.Tl[k] - rig.H[k]))
                vel = np.clip((p[j + 1] - q[j + 1]) * 0.945, -0.02, 0.02)
                x = p[j + 1] + vel + np.array([0.0, -9.8, 0.0]) * (dt * dt)
                x = x + (new[j] + rd * L - x) * (0.04 if "drool" in ch[0] else 0.12)
                dv = unit(x - new[j])
                an = np.arccos(np.clip(dv @ rd, -1, 1))
                if an > 0.78:
                    dv = axang(np.cross(rd, dv), 0.78) @ rd
                x = new[j] + dv * L
                new[j + 1] = x
                pq = between(pq @ (rig.Tl[k] - rig.H[k]), x - new[j]) @ pq
            pts[c] = [new, p]

        if st >= F * sub * 2 and st % sub == 0:
            tips.append([pts[c][0].copy() - pts[c][0][0] for c in range(len(chains))])

    for c in range(len(chains)):
        a = np.array([t[c] for t in tips[:F]])
        a = 0.25 * np.roll(a, 1, 0) + 0.5 * a + 0.25 * np.roll(a, -1, 0)
        for f in range(F + 1):
            tips[f][c] = a[f % F]

    for fi in range(F + 1):
        Q0, _ = QX[fi % F]
        for c, ch in enumerate(chains):
            gq = Q0[rig.p[I[ch[0]]]]
            for j, n in enumerate(ch):
                k = I[n]
                d = rig.Tl[k] - rig.H[k]
                nq = between(gq @ d, tips[fi][c][j + 1] - tips[fi][c][j]) @ gq
                rot[fi][n] = gq.T @ nq
                gq = nq

    for k in rot[F]:
        for f in range(F - 8, F + 1):
            w = (f - F + 8) / 8.0
            rot[f][k] = rot[f][k] * (1 - w) + rot[0][k] * w if f < F else rot[0][k]
    return rot


def bake(rig, fn):
    n = len(rig.n)
    rig.last = {}
    QX = [rig.pose({**BASE, **fn(f / FR * NB)}) for f in range(FR + 1)]
    rot = secondary(rig, QX)
    q = np.zeros((FR + 1, n, 4))
    l = np.zeros((FR + 1, n, 3))
    for f, (Q, X) in enumerate(QX):
        for k in range(n):
            p = rig.p[k]
            E = Q[k] if p < 0 else Q[p].T @ Q[k]
            E = rot[f].get(rig.n[k], E)
            B = rig.R[k].T @ (C @ E @ C.T) @ rig.R[k]
            q[f, k] = quat(B)
            if f and q[f, k] @ q[f - 1, k] < 0:
                q[f, k] *= -1
            t = X[k] - rig.H[k] if p < 0 else Q[p].T @ (X[k] - X[p]) - (rig.H[k] - rig.H[p])
            l[f, k] = rig.R[k].T @ (C @ t)

    bi = [k for k, x in enumerate(rig.n) if x.split("_")[0] in ("clavicle", "upperarm", "lowerarm", "hand")]
    a = q[:FR, bi]
    pv, nx = np.roll(a, 1, 0), np.roll(a, -1, 0)
    sg = lambda b: b * np.where((a * b).sum(-1, keepdims=True) < 0, -1, 1)
    a = 0.22 * sg(pv) + 0.56 * a + 0.22 * sg(nx)
    q[:FR, bi] = a / np.linalg.norm(a, axis=-1, keepdims=True)
    q[FR] = q[0] * np.sign((q[0] * q[FR]).sum(-1, keepdims=True) + 1e-12)
    l[FR] = l[0]
    return q, l, QX

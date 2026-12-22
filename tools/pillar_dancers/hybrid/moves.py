"""Unique beat-synced choreography + analytical IK & secondary physics for Jeff x Living Patrick Hybrid.
Character axes: +X character's left, +Y up, +Z front. rx(+) lean forward, ry(+) turn left, rz(+) tilt right.
All clips are 8 beats at 134.4 BPM (107 frames @ 30 fps, frame 107 == frame 0) matching pillar_intro.ogg."""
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
    snap=lambda f: 1 - (1 - min(1.0, f * 1.85)) ** 4,
)

ARM = dict(th=16, ph=8, bd=18, bx=0, by=0, bz=1, fist=0.14, wx=0, wz=0, tw=0, shr=0, point=0)
CON = ("hip", "waist", "back", "butt", "knee", "chest", "mouth")
BASE = dict(
    yaw=0, rx=0, ry=0, rz=0, hx=0, hy=-0.025, hz=0,
    tail_wag=0.0, tail_curl=0.0,
    **{a + b: 0 for a in ("hr_", "sp_", "ch_", "nk_", "hd_") for b in "xyz"},
)
for _s in "LR":
    BASE.update({f"a{_s}_{k}": v for k, v in ARM.items()})
    BASE.update({f"a{_s}_{k}": 0 for k in CON})
    BASE.update({
        f"f{_s}_{k}": v
        for k, v in dict(dx=0.02, dz=0, lift=0, yaw=16, pitch=0, roll=0, kx=0.25, ky=0, kz=1).items()
    })

OFF = {f"a{s}_{k}": 0 for s in "LR" for k in CON}
ODD = {"yaw", "rx", "hx", "tail_wag", *(a + b for a in ("hr_", "sp_", "ch_", "nk_", "hd_") for b in "yz")}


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
        hy = float(h("head")[1])

        self.con = {}
        self.last = {}
        for sd, sx in (("l", 1), ("r", -1)):
            c = {}
            for k, o, d, fd in (
                ("hip", (sx * 0.48, py + 0.04, 0.02), (-sx, 0, 0), (0, -0.45, 1)),
                ("waist", (sx * 0.45, py + 0.14, 0.05), (-sx, 0, -0.3), (-sx * 0.3, -0.2, 1)),
                ("back", (sx * 0.09, py + 0.10, -0.55), (0, 0, 1), (-sx * 0.5, -1, 0)),
                ("butt", (sx * 0.11, py - 0.04, -0.55), (0, 0, 1), (-sx * 0.2, -1, 0)),
                ("chest", (sx * 0.075, cy + 0.04, 0.70), (0, 0, -1), (-sx, 0.45, 0)),
                ("mouth", (sx * 0.055, hy - 0.01, 0.70), (0, 0, -1), (-sx * 0.35, 1, 0)),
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

        # Active rhythmic starfish tail sway/curl (layered under Verlet whip!)
        tw = P.get("tail_wag", 0.0)
        tc = P.get("tail_curl", 0.0)
        for ti in range(1, 6):
            tn = f"tail_{ti}"
            if tn in I:
                E[I[tn]] = R3(tc * (0.14 + 0.08 * ti), tw * (0.16 + 0.07 * ti), 0.0)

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
                    q, nn, fd = K + pl * 0.055 + up_ * 0.050, pl, unit(-up_ + sx * 0.3 * np.cross(pl, up_))
                else:
                    c0, n0, fd0 = self.con[sd][k]
                    j = I["head"] if k == "mouth" else I["spine_03"] if k == "chest" else I["pelvis"] if k in ("butt", "hip") else pv
                    q = X[j] + Q[j] @ (c0 - self.H[j])
                    nn = Q[j] @ n0
                    fd = Q[j] @ fd0
                fd = unit(fd - nn * (fd @ nn))
                W = W + w * (q + nn * (0.026 if k != "mouth" else 0.052) - fd * 0.082)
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
                D = max(0.12, min(np.linalg.norm(d), (L1 + L2) * 0.995))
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
                cv = a("fist") * (1 - m1) + 0.08 * m1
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


# ------------------------------------------------------------------------------------------- 10 UNIQUE BEAT-LOCKED GLAM TWINK CLIPS
def step(u, a=0.075, per=2.0):
    l, r = P_(S(u / per)), P_(-S(u / per))
    return dict(fL_lift=a * l ** 2, fR_lift=a * r ** 2, fL_pitch=26 * l ** 2, fR_pitch=26 * r ** 2)


def idle(u):
    """1. Sassy Runway Sway: hip cocked, right hand on hip, left wrist flicking nails, hypnotic tail figure-8."""
    sw = S(u / 8)
    b = 0.5 - 0.5 * Cs(u / 2)
    return dict(
        hx=0.065 * sw + 0.020, hy=-0.030 - 0.015 * b,
        hr_z=12 * sw + 4, hr_y=10 * S(u / 4), hr_x=-4,
        sp_z=-8 * sw, ch_z=-6 * sw, ch_y=-8 * S(u / 4), ch_x=-5 + 3 * S(u / 2),
        nk_z=-4 * sw, hd_z=10 * S(u / 8 - 0.15), hd_y=14 * S(u / 8 + 0.2), hd_x=-4 + 3 * S(u / 2),
        aR_hip=1.0,
        aL_th=62 + 12 * S(u / 2), aL_ph=38 + 14 * Cs(u / 4), aL_bd=78 + 14 * S(u / 2),
        aL_bx=-0.5, aL_by=0.7, aL_bz=0.5, aL_wx=-32 + 24 * S(u), aL_wz=18 * Cs(u), aL_tw=25, aL_fist=0.06,
        fL_dx=0.05, fR_dx=0.01, fL_dz=0.06, fL_yaw=28, fR_yaw=12,
        tail_wag=22 * S(u / 4), tail_curl=14 * Cs(u / 2),
    )


def vogue():
    """2. Ballroom Vogue Frame: razor-sharp beat-locked vogue hand frames around face & starfish crown."""
    b0 = dict(OFF, hy=-0.05, hx=0.06, hr_z=12, sp_z=-8, ch_y=14, ch_x=-6, hd_y=-14, hd_z=8, fL_dx=0.08, fR_dx=0.04, fL_yaw=28, fR_yaw=14, tail_wag=28, tail_curl=12)
    # Pose 1: Left arm framed high across crown, right arm crisp horizontal across chin
    p1 = dict(b0, aL_th=142, aL_ph=30, aL_bd=108, aL_bx=-1, aL_by=0.4, aL_bz=0.5, aL_wx=-28, aL_fist=0.04,
              aR_th=88, aR_ph=65, aR_bd=112, aR_bx=-1, aR_by=0.2, aR_bz=0.5, aR_wx=-22, aR_fist=0.04)
    # Pose 2: Mirrored vogue frame!
    p2 = {**b0, **mirror(p1)}
    # Pose 3: Twin high-fashion diamond frame framing both pointed ears
    p3 = dict(b0, hx=0.0, hy=-0.09, hr_z=0, ch_y=0, ch_x=-12, hd_y=0, hd_z=0, hd_x=-10, tail_wag=0, tail_curl=26,
              aL_th=115, aL_ph=22, aL_bd=115, aL_bx=-0.8, aL_by=0.7, aL_bz=0.3, aL_wx=-35, aL_fist=0.04,
              aR_th=115, aR_ph=22, aR_bd=115, aR_bx=-0.8, aR_by=0.7, aR_bz=0.3, aR_wx=-35, aR_fist=0.04)
    # Pose 4: Dramatic diagonal vogue slash (left up skyward, right slashed down-hip)
    p4 = dict(b0, hx=-0.07, hy=-0.04, hr_z=-14, ch_y=-18, hd_y=22, hd_z=-12, tail_wag=-32, tail_curl=8,
              aL_th=156, aL_ph=12, aL_bd=18, aL_by=0.8, aL_bz=0.4, aL_wx=-26, aL_fist=0.04,
              aR_hip=1.0)
    p5 = {**b0, **mirror(p4)}
    return Keys([
        (0, p1, "snap"), (1, p2, "snap"), (2, p3, "snap"), (3, p4, "snap"),
        (4, p5, "snap"), (5, p1, "snap"), (6, p3, "snap"), (7, p2, "snap"),
    ])


def catwalk(u):
    """3. Fierce Runway Strut-in-Place: alternating high-heel platform steps, hip swing & diva wrist flicks."""
    s = S(u / 2)
    c = Cs(u / 2)
    b = 0.5 - 0.5 * Cs(u)
    return dict(
        **step(u, a=0.11, per=2.0),
        hx=0.085 * s, hy=-0.035 - 0.025 * b,
        hr_z=15 * s, hr_y=-20 * s, hr_x=-4 + 4 * b,
        sp_y=12 * s, sp_z=-10 * s, ch_y=16 * s, ch_z=-8 * s, ch_x=-6,
        hd_y=-12 * s, hd_z=8 * c, hd_x=-6 + 4 * b,
        aL_th=36 + 24 * P_(-s), aL_ph=20 - 38 * s, aL_bd=34 + 28 * P_(-s), aL_wx=-28 + 20 * c, aL_fist=0.08,
        aR_th=36 + 24 * P_(s), aR_ph=20 + 38 * s, aR_bd=34 + 28 * P_(s), aR_wx=-28 - 20 * c, aR_fist=0.08,
        fL_dx=0.01, fR_dx=0.01, fL_dz=0.08 * P_(s), fR_dz=0.08 * P_(-s), fL_yaw=14, fR_yaw=14,
        tail_wag=-34 * s, tail_curl=14 * b,
    )


def starfish():
    """4. Signature Starfish Burst & Coil: explodes into a 5-point glam X-starfish silhouette on beats 1 & 5!"""
    burst = dict(
        OFF, ry=0.075, hy=-0.02, hx=0, hr_x=-12, hr_z=0, ch_x=-16, hd_x=-18, tail_wag=0, tail_curl=34,
        aL_th=146, aL_ph=4, aL_bd=10, aL_by=0.5, aL_bz=0.5, aL_wx=-24, aL_fist=0.02,
        aR_th=146, aR_ph=4, aR_bd=10, aR_by=0.5, aR_bz=0.5, aR_wx=-24, aR_fist=0.02,
        fL_dx=0.16, fR_dx=0.16, fL_lift=0.075, fR_lift=0.075, fL_pitch=24, fR_pitch=24, fL_yaw=34, fR_yaw=34,
    )
    land = dict(burst, ry=0.0, hy=-0.12, fL_lift=0.0, fR_lift=0.0, fL_pitch=0, fR_pitch=0, aL_th=136, aR_th=136, tail_curl=-12)
    coil_l = dict(
        OFF, hy=-0.07, hx=0.075, hr_z=14, hr_y=18, ch_y=-16, ch_x=8, hd_y=16, hd_z=12,
        aR_hip=1.0, aL_mouth=0.85,
        fL_dx=0.04, fR_dx=0.08, fL_dz=0.07, fL_yaw=28, fR_yaw=14, tail_wag=36, tail_curl=18,
    )
    coil_r = {**OFF, **mirror(coil_l)}
    return Keys([
        (0, land, "out"), (0.5, burst, "out"), (1.1, land, "in"), (2.0, coil_l, "snap"),
        (3.2, coil_l, "smooth"), (4.0, land, "out"), (4.5, burst, "out"), (5.1, land, "in"),
        (6.0, coil_r, "snap"), (7.2, coil_r, "smooth"),
    ])


def bodywave(u):
    """5. Liquid Sea-Wave Roll: silky underwater S-wave rippling head -> chest -> ribs -> hips -> tail."""
    w = u / 2.0
    sw = S(u / 4.0)
    return dict(
        hx=0.055 * sw, hy=-0.055 - 0.032 * S(w), hz=0.048 * Cs(w),
        hr_x=16 * S(w), hr_z=10 * sw, hr_y=10 * Cs(u / 4.0),
        sp_x=18 * S(w - 0.20), sp_z=-8 * sw,
        ch_x=18 * S(w - 0.40), ch_z=-6 * sw,
        nk_x=10 * S(w - 0.58), hd_x=-14 * S(w - 0.65), hd_z=10 * sw, hd_y=-12 * sw,
        aL_th=82 + 34 * S(w - 0.15), aL_ph=26 + 24 * Cs(w), aL_bd=44 + 28 * S(w - 0.35),
        aL_by=0.6, aL_bz=0.7, aL_wx=-26 * S(w - 0.55), aL_wz=18 * Cs(w), aL_fist=0.05,
        aR_th=82 - 34 * S(w - 0.15), aR_ph=26 - 24 * Cs(w), aR_bd=44 - 28 * S(w - 0.35),
        aR_by=0.6, aR_bz=0.7, aR_wx=26 * S(w - 0.55), aR_wz=-18 * Cs(w), aR_fist=0.05,
        fL_dx=0.07, fR_dx=0.07, fL_yaw=24, fR_yaw=24,
        tail_wag=24 * sw, tail_curl=34 * S(w + 0.18),
    )


def tailwhip(u):
    """6. Over-the-Shoulder Tail Flaunt: pivots 3/4 side-on, glances fiercely back, whips his starfish tail on every beat!"""
    b = S(u)
    b2 = S(u / 2.0)
    return dict(
        yaw=56, hx=0.03 + 0.05 * b2, hy=-0.075 - 0.035 * abs(b), hz=-0.025 + 0.04 * b,
        hr_x=14 + 14 * b, hr_z=-12 + 12 * b2, hr_y=-12 * b2,
        sp_y=-16, ch_y=-24, ch_x=-8, ch_z=8 * b2,
        nk_y=-18, hd_y=-42, hd_z=10 * b2, hd_x=-6,
        aR_hip=1.0,
        aL_th=78 + 18 * b2, aL_ph=45, aL_bd=68, aL_bx=-0.5, aL_by=0.6, aL_bz=0.6,
        aL_wx=-28 + 22 * b, aL_point=0.85,
        fL_dx=0.08, fR_dx=0.06, fL_yaw=24, fR_yaw=14,
        tail_wag=48 * b, tail_curl=28 * Cs(u),
    )


def shimmy(u):
    """7. Pearl-Harness Chest Shimmy: rapid half-beat shoulder/ribcage shimmy with high diva wrists."""
    sh = S(u * 2.0)  # rapid double-time beat shimmy!
    sw = S(u / 4.0)
    return dict(
        **step(u, a=0.055, per=2.0),
        hx=0.055 * sw, hy=-0.045 - 0.015 * abs(S(u)),
        hr_z=10 * sw, hr_y=6 * sh,
        sp_y=-12 * sh, ch_y=18 * sh, ch_z=-8 * sw, ch_x=-8,
        hd_y=-12 * sw, hd_z=10 * sw, hd_x=-8,
        aL_shr=12 * sh, aR_shr=-12 * sh,
        aL_th=118 + 18 * sw, aL_ph=28, aL_bd=72 - 14 * sw, aL_by=0.8, aL_bz=0.5, aL_wx=-30, aL_tw=24 * sh, aL_fist=0.04,
        aR_th=118 - 18 * sw, aR_ph=28, aR_bd=72 + 14 * sw, aR_by=0.8, aR_bz=0.5, aR_wx=-30, aR_tw=-24 * sh, aR_fist=0.04,
        fL_dx=0.06, fR_dx=0.06, fL_yaw=24, fR_yaw=24,
        tail_wag=22 * sh, tail_curl=12 * sw,
    )


def dip():
    """8. Vogue Duckwalk & Glam Dip: sinks deep with arched back & knees wide, explodes up into a fabulous starburst!"""
    hi = dict(
        OFF, hy=-0.04, hx=0, hr_x=-8, ch_x=-14, hd_x=-16, tail_wag=0, tail_curl=24,
        aL_th=155, aL_ph=18, aL_bd=22, aL_by=0.7, aL_bz=0.4, aL_wx=-26, aL_fist=0.04,
        aR_th=155, aR_ph=18, aR_bd=22, aR_by=0.7, aR_bz=0.4, aR_wx=-26, aR_fist=0.04,
        fL_dx=0.12, fR_dx=0.12, fL_yaw=34, fR_yaw=34, fL_kx=0.75, fR_kx=0.75,
    )
    mid_l = dict(hi, hy=-0.16, hx=0.06, hr_z=12, ch_y=14, hd_y=-12, aL_th=105, aL_bd=85, aR_hip=1.0, tail_wag=28)
    mid_r = {**hi, **mirror(mid_l)}
    low = dict(
        hi, hy=-0.30, hx=0, hr_x=-14, sp_x=-10, ch_x=-14, hd_x=-8, hd_z=14, tail_curl=36,
        aL_knee=1.0, aR_th=148, aR_ph=24, aR_bd=68, aR_bx=-0.7, aR_by=0.6, aR_bz=0.4, aR_wx=-34,
    )
    return Keys([
        (0, hi, "smooth"), (1, mid_l, "smooth"), (2, mid_r, "smooth"), (3.2, low, "out"),
        (4.5, dict(low, hy=-0.26, hr_z=-10), "smooth"), (5.3, hi, "back"),
        (6.2, mid_l, "snap"), (7.0, mid_r, "snap"),
    ])


def hype(u):
    """9. GO! GO! GO! Crowd Pump: high-energy beat bounces, alternating diva fist-pumps & knee lifts."""
    b = abs(S(u / 2.0))
    s = S(u / 2.0)
    return dict(
        **step(u, a=0.14, per=2.0),
        hx=0.06 * s, hy=-0.09 + 0.055 * b,
        hr_z=10 * s, ch_x=-10 + 8 * b, ch_y=12 * s, ch_z=-8 * s,
        hd_x=-14 + 10 * b, hd_y=-10 * s, hd_z=8 * s,
        aL_th=136 + 24 * P_(s), aL_ph=20, aL_bd=38 - 22 * P_(s), aL_by=0.9, aL_bz=0.4, aL_fist=0.75,
        aR_th=136 + 24 * P_(-s), aR_ph=20, aR_bd=38 - 22 * P_(-s), aR_by=0.9, aR_bz=0.4, aR_fist=0.75,
        fL_dx=0.07, fR_dx=0.07, fL_yaw=24, fR_yaw=24,
        tail_wag=38 * s, tail_curl=20 * b,
    )


def finale(u):
    """10. Diva Curtain-Call Jump: rhythmic platform-boot jumps waving both arms in synced rainbow arcs!"""
    b = abs(S(u / 2.0))
    j = b ** 1.35
    l = S(u / 4.0)
    return dict(
        ry=0.095 * j, hy=-0.10 * (1 - j) - 0.015,
        hr_z=10 * l, ch_z=-12 * l, ch_x=-12, sp_z=-8 * l,
        hd_x=-16, hd_z=-10 * l, hd_y=12 * l,
        aL_th=158 - 26 * l, aL_ph=14, aL_bd=22, aL_by=1.0, aL_bz=0.25, aL_wx=-24 * S(u), aL_fist=0.02,
        aR_th=158 + 26 * l, aR_ph=14, aR_bd=22, aR_by=1.0, aR_bz=0.25, aR_wx=24 * S(u), aR_fist=0.02,
        fL_dx=0.06, fR_dx=0.06, fL_lift=0.095 * j, fR_lift=0.095 * j, fL_pitch=28 * j, fR_pitch=28 * j,
        tail_wag=32 * l, tail_curl=26 * j,
    )


CLIPS = dict(
    hybrid_idle=idle,
    hybrid_vogue=vogue(),
    hybrid_catwalk=catwalk,
    hybrid_starfish=starfish(),
    hybrid_bodywave=bodywave,
    hybrid_tailwhip=tailwhip,
    hybrid_shimmy=shimmy,
    hybrid_dip=dip(),
    hybrid_hype=hype,
    hybrid_finale=finale,
)

# ------------------------------------------------------------------------------------------- secondary physics (tail, sash, earrings)
CH = [
    [f"tail_{i}" for i in range(1, 6)],
    [f"sash_{i}" for i in range(1, 4)],
    ["earring_l"],
    ["earring_r"],
]


def secondary(rig, QX):
    """Periodic Verlet physics over 3 loops so frame 107 == frame 0 cleanly for tail, flowing sash, and star earrings."""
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
            is_tail = ch[0].startswith("tail")
            is_sash = ch[0].startswith("sash")
            dr = 0.945 if is_tail else (0.955 if is_sash else 0.940)
            grav = -3.8 if is_tail else (-9.2 if is_sash else -9.8)

            for j, n in enumerate(ch):
                k = I[n]
                L = max(np.linalg.norm(rig.Tl[k] - rig.H[k]), 1e-4)
                # Tail follows its active posed bone target Q[k] as a muscular spring!
                target_dir = unit(Q[k] @ (rig.Tl[k] - rig.H[k])) if is_tail else unit(pq @ (rig.Tl[k] - rig.H[k]))
                vel = np.clip((p[j + 1] - q[j + 1]) * dr, -0.022, 0.022)
                x = p[j + 1] + vel + np.array([0.0, grav, 0.0]) * (dt * dt)
                stiff = (0.36, 0.24, 0.16, 0.12, 0.09)[j] if is_tail else (0.14 if is_sash else 0.04)
                x = x + (new[j] + target_dir * L - x) * stiff

                # Keep left-hip sash cleanly outside the left thigh
                if is_sash and "thigh_l" in I:
                    th = X[I["thigh_l"]]
                    d_th = np.array([x[0] - th[0], 0.0, x[2] - th[2]])
                    r_th = np.linalg.norm(d_th)
                    if r_th < 0.115:
                        x[0] += (0.115 - r_th) * 0.9

                dv = unit(x - new[j])
                an = np.arccos(np.clip(dv @ target_dir, -1, 1))
                mx = (0.45, 0.50, 0.55, 0.60, 0.65)[j] if is_tail else (0.75 if is_sash else 0.85)
                if an > mx:
                    dv = axang(np.cross(target_dir, dv), mx) @ target_dir
                x = new[j] + dv * L
                new[j + 1] = x
                if not is_tail:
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

    # Periodic arm smoothing to prevent wrist/elbow pops
    bi = [k for k, x in enumerate(rig.n) if x.split("_")[0] in ("clavicle", "upperarm", "lowerarm", "hand")]
    a = q[:FR, bi]
    pv, nx = np.roll(a, 1, 0), np.roll(a, -1, 0)
    sg = lambda b: b * np.where((a * b).sum(-1, keepdims=True) < 0, -1, 1)
    a = 0.22 * sg(pv) + 0.56 * a + 0.22 * sg(nx)
    q[:FR, bi] = a / np.linalg.norm(a, axis=-1, keepdims=True)
    q[FR] = q[0] * np.sign((q[0] * q[FR]).sum(-1, keepdims=True) + 1e-12)
    l[FR] = l[0]
    return q, l, QX

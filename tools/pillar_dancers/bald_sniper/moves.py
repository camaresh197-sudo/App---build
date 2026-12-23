"""10 unique beat-synced backup-dancer clips + analytical IK & rifle bounce for Unhinged Bald Sniper Dad.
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

# Wider arm clearance around the broad Peter-Griffin belly & hips!
ARM = dict(th=34, ph=14, bd=38, bx=0, by=0, bz=1, fist=0.30, wx=0, wz=0, tw=0, shr=0, point=0)
CON = ("hip", "knee", "chest")
BASE = dict(
    yaw=0, rx=0, ry=0, rz=0, hx=0, hy=-0.045, hz=0,
    **{a + b: 0 for a in ("hr_", "sp_", "ch_", "nk_", "hd_") for b in "xyz"},
)
for _s in "LR":
    BASE.update({f"a{_s}_{k}": v for k, v in ARM.items()})
    BASE.update({f"a{_s}_{k}": 0 for k in CON})
    BASE.update({
        f"f{_s}_{k}": v
        for k, v in dict(dx=0.045, dz=0, lift=0, yaw=18, pitch=0, roll=0, kx=0.18, ky=0, kz=1).items()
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
                ("hip", (sx * 0.48, py + 0.03, 0.02), (-sx, 0, 0), (0, -0.45, 1)),
                ("chest", (sx * 0.085, cy + 0.02, 0.65), (0, 0, -1), (-sx, 0.45, 0)),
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


# ------------------------------------------------------------------------------------------- 10 BACKUP DANCER CLIPS
def step(u, a=0.075, per=2.0):
    l, r = P_(S(u / per)), P_(-S(u / per))
    return dict(fL_lift=a * l ** 2, fR_lift=a * r ** 2, fL_pitch=22 * l ** 2, fR_pitch=22 * r ** 2)


def idle(u):
    """1. Jittery Tense Stance: hunched shoulders, twitchy head pops & nervous finger wiggle on the beat."""
    b = 0.5 - 0.5 * Cs(u)
    sw = S(u / 4.0)
    tw = S(u * 2.0) * P_(S(u / 4.0 - 0.1))
    return dict(
        hx=0.03 * sw, hy=-0.065 - 0.024 * b,
        hr_x=8, hr_z=6 * sw, sp_x=10, ch_x=8 + 6 * b, ch_z=-6 * sw,
        nk_x=10, hd_x=-10 + 12 * b, hd_z=12 * sw + 10 * tw, hd_y=14 * S(u / 8.0),
        aL_shr=12, aR_shr=4,
        aL_th=42 + 12 * b, aL_ph=34, aL_bd=78 + 10 * sw, aL_wx=24, aL_fist=0.22,
        aR_th=36 + 10 * b, aR_ph=28, aR_bd=68 - 10 * sw, aR_wx=20, aR_fist=0.20,
        fL_dx=0.06, fR_dx=0.06, fL_yaw=14, fR_yaw=24,
    )


def groovestep(u):
    """2. Smooth Backup Step-Touch: surprisingly slick side-to-side step, shoulder pops & finger snaps!"""
    s = S(u / 2.0)
    b = abs(S(u / 2.0))
    return dict(
        **step(u, a=0.085, per=2.0),
        hx=0.10 * s, hy=-0.10 + 0.045 * b,
        hr_z=14 * s, hr_y=18 * s, sp_z=-10 * s, ch_z=14 * s, ch_y=-16 * s,
        hd_z=-16 * s, hd_y=12 * s, hd_x=-8 + 10 * b,
        aL_th=62 + 32 * P_(s), aL_ph=42, aL_bd=82 - 24 * P_(s), aL_point=0.9 * P_(s), aL_fist=0.25,
        aR_th=62 + 32 * P_(-s), aR_ph=42, aR_bd=82 - 24 * P_(-s), aR_point=0.9 * P_(-s), aR_fist=0.25,
        fL_dx=0.08, fR_dx=0.08, fL_yaw=22, fR_yaw=22,
    )


def bellybump(u):
    """3. Peter-Griffin Belly Bump & Roll: proud rhythmic belly thrusts with double-gun finger points!"""
    th = 0.5 - 0.5 * Cs(u)
    sw = S(u / 4.0)
    return dict(
        hx=0.05 * sw, hy=-0.08 - 0.03 * th, hz=0.05 * th,
        hr_x=-14 * th + 4, sp_x=-10 * th, ch_x=14 * th - 6, ch_z=12 * sw,
        hd_x=-12 + 16 * th, hd_z=-14 * sw,
        aL_th=68 + 18 * th, aL_ph=58, aL_bd=66 - 26 * th, aL_point=1.0, aL_wx=-20,
        aR_th=68 + 18 * th, aR_ph=58, aR_bd=66 - 26 * th, aR_point=1.0, aR_wx=-20,
        fL_dx=0.09, fR_dx=0.09, fL_yaw=26, fR_yaw=26,
    )


def jitter(u):
    """4. Unhinged Caffeine Jitter-Shimmy: frantic shoulder shakes, crazy head twitches & jazz hands!"""
    sh = S(u * 2.0)
    sw = S(u / 2.0)
    b = abs(S(u / 2.0))
    return dict(
        **step(u, a=0.06, per=2.0),
        hx=0.06 * sw, hy=-0.09 + 0.035 * b,
        hr_y=14 * sh, ch_y=-18 * sh, ch_z=14 * sw,
        hd_z=24 * sh, hd_y=-16 * sh, hd_x=-10 + 12 * b,
        aL_shr=16 * P_(sh), aR_shr=16 * P_(-sh),
        aL_th=92 + 26 * sh, aL_ph=34, aL_bd=76 + 20 * sh, aL_wx=42 * sh, aL_fist=0.05,
        aR_th=92 - 26 * sh, aR_ph=34, aR_bd=76 - 20 * sh, aR_wx=-42 * sh, aR_fist=0.05,
        fL_dx=0.08, fR_dx=0.08, fL_yaw=22, fR_yaw=22,
    )


def disco(u):
    """5. Saturday Night Sniper Disco: big diagonal sky-point & hip-drop backup routine!"""
    s = S(u / 2.0)
    b = 0.5 - 0.5 * Cs(u)
    return dict(
        hx=0.08 * s, hy=-0.10 + 0.04 * b,
        hr_z=16 * s, hr_y=16 * s, ch_z=-14 * s, ch_y=-14 * s, ch_x=-8,
        hd_z=-14 * s, hd_y=16 * s, hd_x=-10,
        aL_th=148 * P_(s) + 36 * P_(-s) + 34, aL_ph=22 + 24 * P_(s), aL_bd=18 + 68 * P_(-s), aL_by=0.8, aL_bz=0.4, aL_point=1.0,
        aR_th=148 * P_(-s) + 36 * P_(s) + 34, aR_ph=22 + 24 * P_(-s), aR_bd=18 + 68 * P_(s), aR_by=0.8, aR_bz=0.4, aR_point=1.0,
        fL_dx=0.09, fR_dx=0.09, fL_yaw=24, fR_yaw=24,
    )


def robot():
    """6. Tactical Lock-and-Pop Robot: crisp 90-degree robotic snaps on beats 1-8."""
    r1 = dict(OFF, hy=-0.06, ch_y=18, hd_y=-24, hd_z=16,
              aL_th=92, aL_ph=75, aL_bd=90, aL_by=1, aL_bz=0, aL_fist=0.08,
              aR_th=92, aR_ph=10, aR_bd=90, aR_by=-1, aR_bz=0, aR_fist=0.08)
    r2 = {**OFF, **mirror(r1), "hd_z": -20}
    r3 = dict(r1, hy=-0.12, ch_y=0, hd_y=0, hd_x=-18, hd_z=0,
              aL_th=92, aL_ph=48, aL_bd=88, aL_bx=-0.8, aL_by=0.2, aL_bz=0.2,
              aR_th=92, aR_ph=48, aR_bd=88, aR_bx=-0.8, aR_by=0.2, aR_bz=0.2)
    r4 = dict(OFF, hy=-0.10, hx=0.07, hr_z=14, ch_z=-14, hd_z=22,
              aL_th=136, aL_ph=20, aL_bd=34, aL_point=1.0,
              aR_th=46, aR_ph=54, aR_bd=92, aR_fist=0.65)
    return Keys([
        (0, r1, "snap"), (1, r2, "snap"), (2, r3, "snap"), (3, r4, "snap"),
        (4, mirror(r4), "snap"), (5, r2, "snap"), (6, r1, "snap"), (7, r3, "snap"),
    ])


def shuffle(u):
    """7. Running-Man Loafer Shuffle: heavy-set guy shockingly nailing the running-man slide!"""
    s = S(u / 2.0)
    k = Cs(u / 2.0)
    return dict(
        **step(u, a=0.11, per=2.0),
        hx=0.04 * s, hy=-0.12 + 0.05 * abs(s),
        hr_x=10, sp_x=8, ch_y=-20 * s, ch_z=8 * s, hd_y=16 * s, hd_x=-8,
        aL_th=74 + 34 * s, aL_ph=52 - 36 * s, aL_bd=88, aL_fist=0.75,
        aR_th=74 - 34 * s, aR_ph=52 + 36 * s, aR_bd=88, aR_fist=0.75,
        fL_dx=0.07, fR_dx=0.07, fL_dz=0.13 * s, fR_dz=-0.13 * s, fL_yaw=16 * k, fR_yaw=-16 * k,
    )


def hype(u):
    """8. Manic Backup Hype-Man: overhead fist pumps, wide bounce & crazed head bob!"""
    b = abs(S(u / 2.0))
    s = S(u / 2.0)
    return dict(
        **step(u, a=0.10, per=2.0),
        hx=0.07 * s, hy=-0.11 + 0.055 * b,
        hr_z=12 * s, ch_x=-12 + 10 * b, ch_z=-12 * s,
        hd_x=-18 + 14 * b, hd_z=18 * s, hd_y=-14 * s,
        aL_th=142 + 22 * P_(s), aL_ph=20, aL_bd=36 - 20 * P_(s), aL_by=0.9, aL_bz=0.4, aL_fist=0.85,
        aR_th=142 + 22 * P_(-s), aR_ph=20, aR_bd=36 - 20 * P_(-s), aR_by=0.9, aR_bz=0.4, aR_fist=0.85,
        fL_dx=0.09, fR_dx=0.09, fL_yaw=26, fR_yaw=26,
    )


def airrifle(u):
    """9. Unhinged Air-Sniper Groove: wide squat, miming quick-scope snaps on the beat!"""
    st = S(u * 2.0)
    hb = 0.5 - 0.5 * Cs(u)
    return dict(
        yaw=-22, hx=0.04 * S(u / 4.0), hy=-0.13 - 0.03 * hb,
        hr_x=10, sp_x=10, ch_x=8 + 8 * hb, ch_y=18,
        nk_x=12 * hb, hd_x=-12 + 24 * hb, hd_z=16 * S(u / 4.0),
        aL_th=82, aL_ph=62, aL_bd=52, aL_bx=-0.3, aL_by=0.6, aL_bz=0.6, aL_fist=0.70,
        aR_th=56 + 16 * st, aR_ph=56, aR_bd=96 + 18 * st, aR_bx=-0.7, aR_by=0.4, aR_bz=0.4, aR_point=0.8,
        fL_dx=0.14, fR_dx=0.14, fL_dz=0.08, fR_dz=-0.06, fL_yaw=28, fR_yaw=28,
    )


def finale(u):
    """10. Big Boy Star-Jump Finale: joyful bouncy hops with huge jazz-hand spread!"""
    b = abs(S(u / 2.0))
    j = b ** 1.35
    l = S(u / 4.0)
    return dict(
        ry=0.075 * j, hy=-0.10 * (1 - j) - 0.025,
        hr_z=14 * l, ch_z=-14 * l, ch_x=-10,
        hd_x=-16, hd_z=-16 * l, hd_y=16 * l,
        aL_th=152 - 28 * l, aL_ph=16, aL_bd=26, aL_by=1.0, aL_bz=0.30, aL_wx=32 * S(u), aL_fist=0.05,
        aR_th=152 + 28 * l, aR_ph=16, aR_bd=26, aR_by=1.0, aR_bz=0.30, aR_wx=-32 * S(u), aR_fist=0.05,
        fL_dx=0.10, fR_dx=0.10, fL_lift=0.075 * j, fR_lift=0.075 * j, fL_pitch=24 * j, fR_pitch=24 * j,
        fL_yaw=-10 + 36 * j, fR_yaw=28 - 28 * j,
    )


CLIPS = dict(
    sniper_idle=idle,
    sniper_groovestep=groovestep,
    sniper_bellybump=bellybump,
    sniper_jitter=jitter,
    sniper_disco=disco,
    sniper_robot=robot(),
    sniper_shuffle=shuffle,
    sniper_hype=hype,
    sniper_airrifle=airrifle,
    sniper_finale=finale,
)


def secondary(rig, QX):
    """Subtle stiff secondary bounce for the strapped sniper rifle on his back (tightly clamped so it never clips!)."""
    F = len(QX) - 1
    I = rig.i
    rot = [dict() for _ in QX]
    if "rifle" not in I:
        return rot
    k = I["rifle"]
    par = rig.p[k]
    ys = np.array([QX[f % F][1][par][1] for f in range(F)])
    xs = np.array([QX[f % F][1][par][0] for f in range(F)])
    ay = np.roll(ys, -1) - 2 * ys + np.roll(ys, 1)
    ax = np.roll(xs, -1) - 2 * xs + np.roll(xs, 1)
    for f in range(F + 1):
        i = f % F
        pitch = float(np.clip(ay[i] * 360.0, -5.0, 5.0))
        roll = float(np.clip(ax[i] * 280.0, -4.5, 4.5))
        rot[f]["rifle"] = R3(pitch, 0.0, roll)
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

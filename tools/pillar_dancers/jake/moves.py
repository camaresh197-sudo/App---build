"""10 rich animation clips + analytical IK, limb twist-bone distribution, toe-roll, and Verlet coat/lanyard physics
for Wacky Chili Dog Guy (~91-bone Jeff/Hero-tier rig).
Character axes: +X left, +Y up, +Z front. 8 beats @ 134.4 BPM (107 frames @ 30 fps, exact loop closure)."""
import json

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


ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(min(1.0, max(0.0, (x - a) / (b - a))))
blink = lambda u, *at: max(max(0.0, 1 - abs(u - t) / 0.22) for t in at)      # one blink takes about 0.2 s


EASE = dict(
    lin=lambda f: f,
    smooth=lambda f: f * f * (3 - 2 * f),
    out=lambda f: 1 - (1 - f) ** 3,
    **{"in": lambda f: f ** 3},
    back=_back,
    snap=lambda f: 1 - (1 - min(1.0, f * 2.0)) ** 4,
)

ARM = dict(th=20, ph=12, bd=28, bx=0, by=0, bz=1, fist=0.25, wx=0, wz=0, tw=0, shr=0, point=0)
CON = ("hip", "knee", "chest", "pkt", "dog", "con", "tap", "pis")      # what a hand can do: rest on the hip, knee, chest; sit in the front coat pocket; hold the chili dog level; grip the console; tap the lit phone; aim the chili-dog pistol
BASE = dict(
    yaw=0, rx=0, ry=0, rz=0, hx=0, hy=-0.032, hz=0,
    jaw=0, console_hold=0, pistol_aim=0, pistol_recoil=0,
    **{a + b: 0 for a in ("hr_", "sp_", "ch_", "nk_", "hd_") for b in "xyz"},
)
for _s in "LR":
    BASE.update({f"a{_s}_{k}": v for k, v in ARM.items()})
    BASE.update({f"a{_s}_{k}": 0 for k in CON})
    BASE.update({f"a{_s}_{k}": v for k, v in dict(px=0.24, py=0.05, pz=0.24, yaw=8, slope=-7, tilt=16, bite=0, off=0).items()})      # the dog: place from the shoulder (out, up, front), turn, slope, lean of the toppings; off = finger's distance from the phone
    BASE.update({
        f"f{_s}_{k}": v
        for k, v in dict(dx=0.030, dz=0, lift=0, yaw=12, pitch=0, roll=0, toe=0, kx=0.14, ky=0, kz=1).items()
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
    def __init__(self, names, parents, heads, tails, rot, surf, grips=None):
        self.g = {}
        for k, v in (grips or {}).items():
            v = np.array(v, float) @ C
            self.g[k] = (v[0], *[unit(q - v[0]) for q in v[1:]]) if v.ndim == 2 else v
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
                ("pkt", (sx * 0.188, 0.905, 0.65), (0, 0, -1), (-sx * 0.10, -1, 0.0)),
            ):
                q, n = surf(np.array(o, float), np.array(d, float))
                c[k] = (q - n * 0.040 if k == "pkt" else q, n, unit(fd))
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
        if "jaw" in I and abs(P.get("jaw", 0)) > 1e-4:
            E[I["jaw"]] = rx(P["jaw"])
        ch_w = float(P.get("console_hold", 0.0))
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
        if ch_w > 1e-4 and "con" in self.g:      # the console leaves the pack and comes up in front of the chest, screen up and out
            c, x, y, z = self.g["con"]
            j, k = I["spine_03"], I["prop_console"]
            e = ch_w * ch_w * (3 - 2 * ch_w)
            to = X[j] + Q[j] @ (np.array([0.070, 1.135 + 0.05 * np.sin(np.pi * ch_w), 0.365]) - self.H[j])
            at = X[k] + Q[k] @ (c - self.H[k])
            q = Q[k] @ rexp(rlog(Q[k].T @ (Q[j] @ rx(P.get("con_tilt", 0)) @ fr(unit([1, 0.10, -0.12]), unit([0, 0.62, 0.78])) @ fr(x, z).T)) * e)
            Rq[k] = q
            T[k] = Q[self.p[k]].T @ (at * (1 - e) + to * e - q @ (c - self.H[k]) - X[self.p[k]]) - (self.H[k] - self.H[self.p[k]])
        pis_w = float(P.get("pistol_aim", 0.0))
        if pis_w > 1e-4 and "pistol" in self.g:      # tiny chili-dog revolver leaves chest pocket and aims backward over Jake's left shoulder at the hero
            c, x, y, z = self.g["pistol"]
            j, k = I["spine_03"], I["prop_chest_pistol"]
            e = pis_w * pis_w * (3 - 2 * pis_w)
            rec = float(P.get("pistol_recoil", 0.0))
            to = X[j] + Q[j] @ (np.array([0.34, 1.28 + 0.04 * rec, -0.20 + 0.05 * rec]) - self.H[j])
            at = X[k] + Q[k] @ (c - self.H[k])
            aim_dir = Ry @ unit([0.06, -0.05 + 0.42 * rec, -1.0])
            up_dir = Ry @ unit([0.0, 1.0, 0.0])
            q_tgt = fr(aim_dir, up_dir) @ fr(x, y).T
            q = Q[k] @ rexp(rlog(Q[k].T @ q_tgt) * e)
            Rq[k] = q
            T[k] = Q[self.p[k]].T @ (at * (1 - e) + to * e - q @ (c - self.H[k]) - X[self.p[k]]) - (self.H[k] - self.H[self.p[k]])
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
            if ("ball_" + sd) in I:
                E[I["ball_" + sd]] = rx(f("toe"))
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
                if k in ("dog", "con", "tap", "pis"):
                    if k == "dog":
                        c, x, z, _ = self.g["dog"]
                        s1, c1, s2, c2 = [f_(np.radians(a(n_))) for n_ in ("yaw", "slope") for f_ in (np.sin, np.cos)]
                        xt = Ry @ np.array([sx * c1 * c2, s2, s1 * c2])
                        up_ = Ry @ np.array([0, np.cos(np.radians(a("tilt"))), np.sin(np.radians(a("tilt")))])
                        o = h + ch @ np.array([sx * a("px"), a("py"), a("pz")])
                        if a("bite") > 1e-3:      # its near end goes to his mouth
                            hd, bt = I["head"], a("bite")
                            xb = Q[hd] @ unit([sx * 0.80, -0.16, 0.55])
                            o = o * (1 - bt) + (X[hd] + Q[hd] @ (self.g["mouth"] - self.H[hd]) + xb * 0.150 - up_ * 0.060) * bt
                            xt = unit(xt * (1 - bt) + xb * bt)
                        R_ = fr(xt, up_) @ fr(x, z).T
                        W = W + w * (o - R_ @ (c - self.H[ha]))
                    elif k == "pis":
                        c, x, y, z = self.g["pistol"]
                        j = I["prop_chest_pistol"]
                        g = lambda v: Q[j] @ v
                        o = X[j] + g(c - self.H[j]) + g(-x * 0.036 - y * 0.015)
                        R_ = fr(g(x * 0.88 - y * 0.42), g(z * sx)) @ fr(d2, bk).T
                        pt_ = self.H[ha] + d2 * 0.58
                        W = W + w * (o - R_ @ (pt_ - self.H[ha]))
                    else:
                        c, x, y, z = self.g[k]
                        j = I["prop_console" if k == "con" else "prop_phones"]
                        g = lambda v: Q[j] @ v
                        o = X[j] + g(c - self.H[j])
                        if k == "con":      # fingers behind it, thumb on the front
                            R_ = fr(g(-x * sx * 0.88 + y * 0.38 - z * 0.20), g(-z)) @ fr(d2, bk).T
                            pt_ = self.H[ha] + d2 * 0.80 - bk * 0.014
                            o = o + g(x * sx * 0.080 - y * 0.012 - z * 0.034)
                        else:
                            tip = self.Tl[I["index_03_" + sd]]
                            R_ = fr(g(-z * 0.72 - x * sx * 0.62 + y * 0.10), g(y * 0.8 + z * 0.5)) @ fr(tip - self.H[I["index_01_" + sd]], bk).T
                            pt_ = tip
                            o = o + g(z) * (0.010 + a("off")) - g(y) * 0.02
                        W = W + w * (o - R_ @ (pt_ - self.H[ha]))
                    ws += w
                    Hq = Hq + w * R_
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
                hold = min(1.0, a("dog") + a("con") + a("tap") + a("pis"))
                pol = ch @ (np.array([sx * 1.0, -0.22, -0.75]) * (1 - hold) + np.array([sx * 0.55, -1.0, -0.30]) * hold)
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
            Rq[la] = Qf
            # Drive forearm_twist_l/r cleanly instead of twisting the entire elbow!
            if ("forearm_twist_" + sd) in I:
                E[I["forearm_twist_" + sd]] = axang(d1, lf)
            else:
                Rq[la] = Qf @ axang(d1, lf)
            Rq[ha] = Qh

            for fn in ("thumb", "index", "middle", "ring", "pinky"):
                hold = min(1.0, a("dog") + a("con") + a("tap") + a("pis"))
                cv = a("fist") * (1 - m1 + hold) + 0.12 * (m1 - hold)
                if a("con") > 0 and fn != "thumb":
                    cv = cv * (1 - a("con")) + 0.04 * a("con")      # flat behind the console
                pt = a("point") * (1 - m1 + a("tap"))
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


def make_rig(ao, meshes):
    """The Rig for a Blender armature; hands rest on the outside of meshes."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    V, F_ = [], []
    for o in meshes:
        n = len(V)
        V += [tuple(v.co) for v in o.data.vertices]
        F_ += [tuple(n + i for i in p.vertices) for p in o.data.polygons]
    bv = BVHTree.FromPolygons(V, F_)

    def surf(o, d):
        h = bv.ray_cast(Vector(C @ o), Vector(C @ d))
        if h[0] is None:
            h = bv.find_nearest(Vector(C @ o))
        q, n = np.array(h[0]) @ C, np.array(h[1]) @ C
        s = -np.sign(n @ d)
        return q, n * (s if s != 0 else 1.0)

    B = list(ao.data.bones)
    nm = [b.name for b in B]
    return Rig(nm, [nm.index(b.parent.name) if b.parent else -1 for b in B], np.array([b.head_local for b in B]), np.array([b.tail_local for b in B]), np.array([np.array(b.matrix_local.to_3x3()) for b in B]), surf, json.loads(ao.get("grips", "{}")))


def local(rig, Q, X, rot=None):
    """One pose as bone-local quaternions and offsets, the way Blender and glTF want them."""
    n = len(rig.n)
    q, l = np.zeros((n, 4)), np.zeros((n, 3))
    for k in range(n):
        p = rig.p[k]
        E = Q[k] if p < 0 else Q[p].T @ Q[k]
        E = (rot or {}).get(rig.n[k], E)
        q[k] = quat(rig.R[k].T @ (C @ E @ C.T) @ rig.R[k])
        t = X[k] - rig.H[k] if p < 0 else Q[p].T @ (X[k] - X[p]) - (rig.H[k] - rig.H[p])
        l[k] = rig.R[k].T @ (C @ t)
    return q, l


# ------------------------------------------------------------------------------------------- 10 EXPRESSIVE CHARACTER ANIMATIONS
def step(u, a=0.075, per=2.0):
    l, r = P_(S(u / per)), P_(-S(u / per))
    return dict(fL_lift=a * l ** 2, fR_lift=a * r ** 2, fL_pitch=20 * l ** 2, fR_pitch=20 * r ** 2, fL_toe=-14 * l ** 2, fR_toe=-14 * r ** 2)


def idle(u):
    """1. Hero Concept-Art Signature Pose: proudly holding giant loaded chili dog up in right hand, relaxed swagger!"""
    br = 0.5 - 0.5 * Cs(u / 2.0)
    sw = S(u / 4.0)
    return dict(
        hx=0.022 * sw, hy=-0.036 - 0.010 * br,
        hr_z=4 * sw, sp_z=-3 * sw, ch_x=-3 + 4 * br, ch_y=-8,
        hd_y=10 + 6 * sw, hd_z=-5 * sw, hd_x=-4 + 5 * br,
        # Right hand raised proudly presenting the giant messy chili dog!
        aR_dog=1, aR_px=0.23, aR_py=0.03 + 0.012 * br, aR_pz=0.22, aR_yaw=8 + 4 * sw, aR_slope=13 + 2 * sw, aR_tilt=27, aR_fist=0.52,
        # left hand in his coat pocket, behind the fanny pack
        aL_pkt=1.0,
        x_eyes=blink(u, 2.6, 6.1), x_smirk=0.32 + 0.10 * sw, x_browUpLeft=0.12 + 0.2 * br,
        fL_dx=-0.045, fR_dx=-0.035, fL_dz=0.03, fL_yaw=20, fR_yaw=22,
    )


def eat(u):
    """2. A bite and a happy chew: the dog comes up, he opens wide, chomps, closes his eyes and chews."""
    p = u % 4.0
    bite = ss(0.0, 0.85, p) * (1 - ss(1.30, 2.15, p))
    op = ss(0.25, 0.80, p) * (1 - ss(0.98, 1.16, p))
    chew = ss(1.35, 1.7, p) * (1 - ss(3.4, 3.8, p))
    ch = (0.5 - 0.5 * Cs(p * 2.0)) * chew
    joy = ss(1.2, 1.5, p) * (1 - ss(2.7, 3.1, p))
    return dict(
        hy=-0.048 - 0.014 * ch, ch_x=8 * bite, ch_y=-14 * bite,
        hd_x=2 + 6 * bite - 7 * joy + 5 * ch, hd_y=12 * bite, hd_z=5 * S(u) * chew,
        jaw=20 * op + 5 * ch, x_jawOpen=op, x_chew=0.9 * ch, x_eyes=0.95 * joy, x_smile=0.55 * joy, x_browUpLeft=0.8 * op + 0.7 * joy, x_browUpRight=0.8 * op + 0.7 * joy,
        aR_dog=1, aR_px=0.12, aR_py=0.00, aR_pz=0.30, aR_bite=bite, aR_tilt=18, aR_fist=0.52,
        aL_pkt=1.0,
        fL_dx=-0.04, fR_dx=-0.04, fL_yaw=18, fR_yaw=20,
    )


def gaming(u):
    """3. Pretendo Bitch 2 Gaming Mode (matches concept-art doodle!): chili dog raised high in right hand, playing lifted Pretendo Bitch 2 at chest!"""
    m = S(u * 2.0)
    sw = S(u / 4.0)
    return dict(
        hy=-0.052 - 0.012 * abs(S(u / 2.0)), hr_x=4, sp_x=6, ch_x=6, ch_z=6 * sw,
        hd_x=14 + 4 * S(u), hd_y=8, hd_z=-8 * sw,
        console_hold=1.0, x_browDownLeft=0.35, x_browDownRight=0.55, x_jawOpen=0.10 + 0.06 * m, x_smile=0.35 + 0.35 * sw, x_eyes=0.22 + 0.78 * blink(u, 3.4),
        # Left arm reaches cleanly in to hold & play the raised Pretendo Bitch 2 handheld console!
        aL_con=1, aL_fist=0.42 + 0.05 * m,
        # Right arm proudly holds the giant loaded chili dog high & out to his right (zero chest clipping!)
        aR_dog=1, aR_px=0.25, aR_py=0.07, aR_pz=0.22, aR_yaw=8 + 4 * sw, aR_fist=0.52,
        fL_dx=-0.03, fR_dx=-0.03, fL_yaw=18, fR_yaw=18,
    )


def phonecheck(u):
    """4. Side-View Sketch Phone Check: tapping left phone while balancing giant chili dog high in right hand!"""
    sw = S(u / 4.0)
    tap = 0.5 - 0.5 * Cs(u)
    return dict(
        x_browUpRight=0.7, x_browUpLeft=0.3 * tap, x_eyes=0.12 + 0.88 * blink(u, 1.5, 5.5), x_smirk=0.35,
        hy=-0.042, ch_y=12, hd_x=18 + 6 * tap, hd_y=-14, hd_z=6 * sw,
        aL_tap=1, aL_off=0.045 * tap, aL_point=1.0, aL_fist=0.62,
        aR_dog=1, aR_px=0.25, aR_py=0.03, aR_pz=0.22, aR_fist=0.52,
        fL_dx=-0.045, fR_dx=-0.045, fL_dz=0.04, fR_dz=-0.04,
    )


def walk(u):
    """5. Confident Swaggering Walk Cycle: full stride, heel-to-toe roll, swinging fur coat & steady chili dog!"""
    s = S(u / 2.0)
    c = Cs(u / 2.0)
    l_up, r_up = P_(s), P_(-s)
    return dict(
        x_smirk=0.45, x_browUpLeft=0.3, x_eyes=blink(u, 3.1, 7.2),
        hx=0.032 * c, hy=-0.068 + 0.032 * abs(s),
        hr_y=12 * c, hr_z=-6 * c, sp_y=-8 * c, ch_y=-14 * c, ch_x=6, hd_y=8 * c, hd_x=-4,
        # Left arm swings freely; right arm carries chili dog naturally!
        aL_th=24 + 28 * abs(c), aL_ph=-38 * c + 12, aL_bd=34 + 22 * P_(-c), aL_fist=0.30,
        aR_dog=1, aR_px=0.21, aR_py=-0.02, aR_pz=0.26 + 0.03 * c, aR_fist=0.52,
        fL_dx=-0.075, fR_dx=-0.075,
        fL_dz=0.22 * c, fR_dz=-0.22 * c,
        fL_lift=0.09 * l_up ** 1.6, fR_lift=0.09 * r_up ** 1.6,
        fL_pitch=24 * l_up - 12 * P_(-c), fR_pitch=24 * r_up - 12 * P_(c),
        fL_toe=-18 * l_up, fR_toe=-18 * r_up,
    )


def run(u):
    """6. Wacky Chili-Dog Sprint: leaning forward running fast while keeping his chili dog safe!"""
    s = S(u)
    c = Cs(u)
    l_up, r_up = P_(s), P_(-s)
    return dict(
        jaw=6 + 3 * s, x_shocked=0.55, x_jawOpen=0.12 * abs(s),
        hx=0.03 * c, hy=-0.11 + 0.055 * abs(s), ry=0.045 * abs(s),
        hr_x=14, hr_y=18 * c, sp_x=10, ch_x=10, ch_y=-22 * c, hd_x=-14,
        aL_th=46 + 34 * abs(c), aL_ph=-52 * c + 15, aL_bd=88, aL_fist=0.75,
        aR_dog=1, aR_px=0.22, aR_py=0.05 + 0.02 * s, aR_pz=0.27, aR_yaw=25, aR_fist=0.62,
        fL_dx=-0.085, fR_dx=-0.085,
        fL_dz=0.30 * c, fR_dz=-0.30 * c,
        fL_lift=0.16 * l_up ** 1.5, fR_lift=0.16 * r_up ** 1.5,
        fL_pitch=34 * l_up, fR_pitch=34 * r_up, fL_toe=-22 * l_up, fR_toe=-22 * r_up,
    )


def groove(u):
    """7. Funky Chili-Dog Backup Groove: smooth rhythmic two-step & shoulder pop!"""
    s = S(u / 2.0)
    b = abs(S(u / 2.0))
    return dict(
        x_smile=0.8, x_eyes=ss(3.8, 4.2, u) * (1 - ss(5.8, 6.2, u)), x_browUpLeft=0.6 * b, x_browUpRight=0.6 * b,
        **step(u, a=0.085, per=2.0),
        hx=0.09 * s, hy=-0.09 + 0.045 * b,
        hr_z=12 * s, hr_y=16 * s, sp_z=-8 * s, ch_z=12 * s, ch_y=-14 * s,
        hd_z=-14 * s, hd_y=10 * s, hd_x=-6 + 10 * b,
        aL_th=56 + 34 * P_(s), aL_ph=36, aL_bd=74 - 24 * P_(s), aL_point=0.9 * P_(s), aL_fist=0.25,
        aR_dog=1, aR_px=0.25 + 0.05 * P_(-s), aR_py=0.05 + 0.14 * P_(-s), aR_pz=0.22, aR_slope=-7 + 10 * s, aR_fist=0.52,
        fL_dx=0.0, fR_dx=0.0, fL_yaw=20, fR_yaw=20,
    )


def showoff(u):
    """8. Chili-Dog Salesman Showoff: lifts chili dog sky-high then points smoothly at chest phones & fanny pack!"""
    s = S(u / 4.0)
    b = 0.5 - 0.5 * Cs(u / 2.0)
    return dict(
        jaw=5, x_big_grin=0.75, x_browUpLeft=0.5 + 0.4 * b, x_eyes=blink(u, 4.2),
        hx=0.05 * s, hy=-0.06 + 0.025 * b,
        hr_y=14 * s, ch_y=-18 * s, ch_x=-8 * b, hd_y=12 * s, hd_x=-10 * b,
        aR_dog=1, aR_px=0.22, aR_py=0.30 + 0.10 * P_(s), aR_pz=0.16, aR_yaw=8 + 10 * s, aR_fist=0.52,
        aL_tap=1, aL_off=0.085 + 0.02 * s, aL_point=1.0, aL_fist=0.62,
        fL_dx=-0.02, fR_dx=-0.02, fL_yaw=18, fR_yaw=18,
    )


def shock(u):
    """9. Comedic Wacky Double-Take Recoil: wide startled lean-back clutching chili dog!"""
    r = P_(S(u / 4.0))
    sh = S(u * 2.0) * r
    return dict(
        hy=-0.095 * r - 0.035, hz=-0.06 * r,
        hr_x=-10 * r, sp_x=-12 * r, ch_x=-12 * r, ch_y=16 * sh,
        hd_x=-14 * r, hd_z=14 * sh, jaw=18 * r, x_shocked=r,
        aL_th=82 * r + 24, aL_ph=34, aL_bd=86 * r + 32, aL_wx=30 * r, aL_fist=0.05,
        aR_dog=1, aR_px=0.23 + 0.05 * r, aR_py=0.03 + 0.13 * r, aR_pz=0.24 - 0.04 * r, aR_slope=-7 + 8 * sh, aR_fist=0.62,
        fL_dx=0.03, fR_dx=0.03, fL_dz=0.06 * r, fR_dz=-0.06 * r,
    )


def celebrate(u):
    """10. Victory Chili-Dog Hop: joyful jump kicking ripped left sneaker & fist-pumping left arm sky-high!"""
    b = abs(S(u / 2.0))
    j = b ** 1.35
    l = S(u / 4.0)
    return dict(
        ry=0.085 * j, hy=-0.10 * (1 - j) - 0.025,
        hr_z=12 * l, ch_z=-12 * l, ch_x=-10, hd_x=-14, hd_z=-14 * l, jaw=4 + 9 * j, x_wacky_excited=0.45 + 0.55 * j, x_eyes=0.0,
        aL_th=154 - 22 * l, aL_ph=18, aL_bd=28, aL_by=0.95, aL_bz=0.25, aL_fist=0.85,
        aR_dog=1, aR_px=0.24, aR_py=0.26 + 0.14 * j, aR_pz=0.16, aR_fist=0.62,
        fL_dx=0.08, fR_dx=0.08, fL_lift=0.085 * j, fR_lift=0.085 * j, fL_pitch=24 * j, fR_pitch=24 * j,
        fL_toe=-18 * j, fR_toe=-18 * j,
    )


def jake_run_eat(u):
    """11. Side-view sprint while non-stop stuffing chili dogs into his mouth and happily chewing!"""
    s = S(u)
    c = Cs(u)
    l_up, r_up = P_(s), P_(-s)
    p = u % 4.0
    bite = ss(0.0, 0.75, p) * (1 - ss(1.25, 2.05, p))
    op = ss(0.20, 0.72, p) * (1 - ss(0.95, 1.15, p))
    chew = ss(1.30, 1.65, p) * (1 - ss(3.45, 3.85, p))
    ch_w = (0.5 - 0.5 * Cs(p * 2.0)) * chew
    joy = ss(1.15, 1.45, p) * (1 - ss(2.75, 3.15, p))
    return dict(
        jaw=22 * op + 7 * ch_w,
        x_jawOpen=op, x_chew=0.95 * ch_w, x_smile=0.65 * joy + 0.25,
        x_eyes=0.85 * joy + 0.15 * blink(u, 3.3, 7.1),
        x_browUpLeft=0.7 * op + 0.5 * joy, x_browUpRight=0.7 * op + 0.5 * joy,
        hx=0.032 * c, hy=-0.115 + 0.055 * abs(s), ry=0.045 * abs(s),
        hr_x=12, hr_y=16 * c, sp_x=8, ch_x=8 + 5 * bite, ch_y=-16 * c - 10 * bite,
        hd_x=-9 + 7 * bite - 5 * joy + 4 * ch_w, hd_y=12 * bite, hd_z=5 * S(u) * chew,
        # Keep left arm swinging slightly wide so it clears even a massive swollen belly!
        aL_th=56 + 26 * abs(c), aL_ph=-44 * c + 2, aL_bd=84, aL_fist=0.72,
        aR_dog=1, aR_px=0.20, aR_py=0.06 + 0.02 * s, aR_pz=0.28, aR_yaw=14, aR_bite=bite, aR_tilt=18, aR_fist=0.58,
        fL_dx=-0.080, fR_dx=-0.080,
        fL_dz=0.31 * c, fR_dz=-0.31 * c,
        fL_lift=0.165 * l_up ** 1.5, fR_lift=0.165 * r_up ** 1.5,
        fL_pitch=34 * l_up, fR_pitch=34 * r_up, fL_toe=-22 * l_up, fR_toe=-22 * r_up,
    )


def jake_shoot(u):
    """12. Running while glancing back over his left shoulder and firing his tiny chili-dog pistol at the hero!"""
    s = S(u)
    c = Cs(u)
    l_up, r_up = P_(s), P_(-s)
    aim = ss(0.0, 1.6, u) * (1 - ss(6.2, 7.9, u))
    rec = ss(3.85, 4.15, u) * (1 - ss(4.30, 5.20, u))
    return dict(
        pistol_aim=aim, pistol_recoil=rec,
        jaw=5 + 10 * rec,
        x_smirk=0.85 * aim, x_big_grin=0.55 * rec,
        x_browDownLeft=0.55 * aim, x_browUpRight=0.65 * aim,
        x_eyes=0.20 * aim + 0.65 * rec,
        hx=0.028 * c, hy=-0.105 + 0.050 * abs(s), ry=0.040 * abs(s),
        hr_x=11, hr_y=16 * c, sp_x=8, sp_y=12 * aim,
        ch_x=8 - 5 * rec, ch_y=-14 * c + 38 * aim,
        hd_x=-8 - 6 * rec, hd_y=38 * aim, hd_z=-8 * aim,
        aL_pis=aim, aL_th=46 + 24 * abs(c), aL_ph=-38 * c, aL_bd=78, aL_fist=0.86, aL_point=0.28 * aim,
        aR_dog=1, aR_px=0.24, aR_py=0.07 + 0.02 * s, aR_pz=0.26, aR_yaw=22, aR_fist=0.62,
        fL_dx=-0.080, fR_dx=-0.080,
        fL_dz=0.29 * c, fR_dz=-0.29 * c,
        fL_lift=0.155 * l_up ** 1.5, fR_lift=0.155 * r_up ** 1.5,
        fL_pitch=32 * l_up, fR_pitch=32 * r_up, fL_toe=-20 * l_up, fR_toe=-20 * r_up,
    )


def jake_swell(u):
    """13. Finale pre-explosion frantic waddle: huge round gut lean-back, terrified eyes, gulping one last chili dog before POP!"""
    s = S(u)
    c = Cs(u)
    l_up, r_up = P_(s), P_(-s)
    sh = S(u * 3.0)
    bite = 0.5 - 0.5 * Cs(u / 2.0)
    return dict(
        jaw=16 + 7 * bite,
        x_shocked=0.90, x_jawOpen=0.65 + 0.30 * bite, x_browUpLeft=0.95, x_browUpRight=0.95,
        hx=0.065 * c, hy=-0.11 + 0.040 * abs(s), ry=0.025 * abs(s),
        hr_x=-4, hr_z=10 * c, hr_y=12 * c, sp_x=-6, ch_x=-5, ch_y=-12 * c, ch_z=-8 * c,
        hd_x=-4 + 5 * sh, hd_z=9 * sh,
        # Left arm out wide clutching/bracing around the massive belly (zero face/dog clipping)
        aL_th=68 + 12 * abs(sh), aL_ph=4, aL_bd=52, aL_fist=0.25,
        aR_dog=1, aR_px=0.22, aR_py=0.08, aR_pz=0.28, aR_bite=0.75 * bite, aR_fist=0.60,
        fL_dx=-0.145, fR_dx=-0.145,
        fL_dz=0.20 * c, fR_dz=-0.20 * c,
        fL_lift=0.11 * l_up ** 1.5, fR_lift=0.11 * r_up ** 1.5,
        fL_pitch=24 * l_up, fR_pitch=24 * r_up, fL_toe=-16 * l_up, fR_toe=-16 * r_up,
    )


CLIPS = dict(
    chili_idle=idle,
    chili_eat=eat,
    chili_gaming=gaming,
    chili_phonecheck=phonecheck,
    chili_walk=walk,
    chili_run=run,
    chili_groove=groove,
    chili_showoff=showoff,
    chili_shock=shock,
    chili_celebrate=celebrate,
    jake_run_eat=jake_run_eat,
    jake_shoot=jake_shoot,
    jake_swell=jake_swell,
)

# Secondary Verlet cloth & accessory chains (flowing fur coat tails + dangling blue console lanyard + spiky front hair!)
CH = [["coat_l_1", "coat_l_2"], ["coat_r_1", "coat_r_2"], ["coat_b_1", "coat_b_2"], ["lanyard_1", "lanyard_2"]]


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
            leg = {"coat_l_1": "thigh_l", "coat_r_1": "thigh_r"}.get(ch[0])
            if leg:      # a front tail goes where its thigh pushes it: forwards and outwards, never in or back
                d0 = rig.Tl[I[ch[0]]] - rig.H[I[ch[0]]]
                a0, a1 = d0, pq.T @ (Q[I[leg]] @ d0)
                sx = 1.0 if ch[0] == "coat_l_1" else -1.0
                a1 = np.array([sx * max(sx * a0[0], sx * a1[0]), a1[1], max(a0[2], a1[2])])
                pq = pq @ between(unit(a0), unit(a1))
            stiff = 0.22 if "coat" in ch[0] else 0.08
            max_ang = 0.34 if "coat" in ch[0] else 0.72
            for j, n in enumerate(ch):
                k = I[n]
                L = max(np.linalg.norm(rig.Tl[k] - rig.H[k]), 1e-4)
                rd = unit(pq @ (rig.Tl[k] - rig.H[k]))
                vel = np.clip((p[j + 1] - q[j + 1]) * 0.92, -0.015, 0.015)
                x = p[j + 1] + vel + np.array([0.0, -9.8, 0.0]) * (dt * dt)
                x = x + (new[j] + rd * L - x) * stiff
                dv = unit(x - new[j])
                an = np.arccos(np.clip(dv @ rd, -1, 1))
                if an > max_ang:
                    dv = axang(np.cross(rd, dv), max_ang) @ rd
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


FACE = ("jawOpen", "chew", "smile", "big_grin", "wacky_excited", "shocked", "smirk", "blink_L", "blink_R", "browUpLeft", "browUpRight", "browDownLeft", "browDownRight")


def face(fn, u):
    """The face shapes a clip acts with (x_<shape>; x_eyes shuts both). Every clip keys all of FACE, so nothing is left over from the clip before."""
    P = fn(u)
    e = P.get("x_eyes", 0)
    return np.array([min(1.0, max(0.0, P.get("x_" + k, e if k.startswith("blink") else 0))) for k in FACE])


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

    bi = [k for k, x in enumerate(rig.n) if x.split("_")[0] in ("clavicle", "upperarm", "lowerarm", "forearm", "hand")]
    a = q[:FR, bi]
    pv, nx = np.roll(a, 1, 0), np.roll(a, -1, 0)
    sg = lambda b: b * np.where((a * b).sum(-1, keepdims=True) < 0, -1, 1)
    a = 0.22 * sg(pv) + 0.56 * a + 0.22 * sg(nx)
    q[:FR, bi] = a / np.linalg.norm(a, axis=-1, keepdims=True)
    q[FR] = q[0] * np.sign((q[0] * q[FR]).sum(-1, keepdims=True) + 1e-12)
    l[FR] = l[0]
    return q, l, QX

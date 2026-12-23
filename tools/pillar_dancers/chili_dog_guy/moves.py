"""10 rich animation clips + analytical IK, limb twist-bone distribution, toe-roll, and Verlet coat/lanyard physics
for Wacky Chili Dog Guy (~91-bone Jeff/Hero-tier rig).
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

ARM = dict(th=20, ph=12, bd=28, bx=0, by=0, bz=1, fist=0.25, wx=0, wz=0, tw=0, shr=0, point=0)
CON = ("hip", "knee", "chest")
BASE = dict(
    yaw=0, rx=0, ry=0, rz=0, hx=0, hy=-0.032, hz=0,
    jaw=0, console_hold=0,
    **{a + b: 0 for a in ("hr_", "sp_", "ch_", "nk_", "hd_") for b in "xyz"},
)
for _s in "LR":
    BASE.update({f"a{_s}_{k}": v for k, v in ARM.items()})
    BASE.update({f"a{_s}_{k}": 0 for k in CON})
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
        if "jaw" in I and abs(P.get("jaw", 0)) > 1e-4:
            E[I["jaw"]] = rx(P["jaw"])
        ch_w = float(P.get("console_hold", 0.0))
        if "prop_console" in I and ch_w > 1e-4:
            # Lift Pretendo Bitch 2 out of the left fanny pack up to center-front chest gaming position!
            T[I["prop_console"]] = np.array([-0.125 * ch_w, 0.240 * ch_w, 0.185 * ch_w])
            E[I["prop_console"]] = ry(-22.0 * ch_w) @ rx(-20.0 * ch_w)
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
            Rq[la] = Qf
            # Drive forearm_twist_l/r cleanly instead of twisting the entire elbow!
            if ("forearm_twist_" + sd) in I:
                E[I["forearm_twist_" + sd]] = axang(d1, lf)
            else:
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
        aR_th=54 + 6 * br, aR_ph=26, aR_bd=96 - 6 * br, aR_bx=-0.25, aR_by=0.90, aR_bz=0.35, aR_tw=-68, aR_wx=-22, aR_fist=0.42,
        # Left hand relaxed near Pretendo Bitch 2 fanny pack!
        aL_th=18 + 3 * br, aL_ph=14, aL_bd=34 + 6 * sw, aL_fist=0.22,
        fL_dx=0.035, fR_dx=0.035, fL_yaw=14, fR_yaw=18,
    )


def eat(u):
    """2. Enthusiastic Chili Dog Bite & Happy Chew: brings giant chili dog to mouth, bites & nods happily!"""
    bite = P_(S(u / 4.0))
    ch = 0.5 - 0.5 * Cs(u * 2.0)
    return dict(
        hy=-0.048 - 0.014 * ch, ch_x=8 * bite, ch_y=-14 * bite,
        hd_x=10 * bite + 6 * ch * (1 - bite), hd_y=12 * bite,
        jaw=16 * bite + 9 * ch * (1 - bite),
        aR_th=62 + 24 * bite, aR_ph=42 + 22 * bite, aR_bd=102 + 24 * bite, aR_bx=-0.4, aR_by=0.85, aR_bz=0.4, aR_tw=-72, aR_fist=0.45,
        aL_th=24 + 8 * ch, aL_ph=18, aL_bd=42, aL_fist=0.25,
        fL_dx=0.04, fR_dx=0.04, fL_yaw=14, fR_yaw=16,
    )


def gaming(u):
    """3. Pretendo Bitch 2 Gaming Mode (matches concept-art doodle!): chili dog raised high in right hand, playing lifted Pretendo Bitch 2 at chest!"""
    m = S(u * 2.0)
    sw = S(u / 4.0)
    return dict(
        hy=-0.052 - 0.012 * abs(S(u / 2.0)), hr_x=4, sp_x=6, ch_x=6, ch_z=6 * sw,
        hd_x=14 + 4 * S(u), hd_y=8, hd_z=-8 * sw,
        console_hold=1.0,
        # Left arm reaches cleanly in to hold & play the raised Pretendo Bitch 2 handheld console!
        aL_th=48, aL_ph=58, aL_bd=96 + 6 * m, aL_bx=-0.35, aL_by=0.45, aL_bz=0.85, aL_tw=56, aL_fist=0.55,
        # Right arm proudly holds the giant loaded chili dog high & out to his right (zero chest clipping!)
        aR_th=62 + 6 * sw, aR_ph=24, aR_bd=92, aR_bx=-0.25, aR_by=0.90, aR_bz=0.35, aR_tw=-68, aR_wx=-20, aR_fist=0.42,
        fL_dx=0.05, fR_dx=0.05, fL_yaw=16, fR_yaw=16,
    )


def phonecheck(u):
    """4. Side-View Sketch Phone Check: tapping left phone while balancing giant chili dog high in right hand!"""
    sw = S(u / 4.0)
    tap = 0.5 - 0.5 * Cs(u)
    return dict(
        hy=-0.042, ch_y=12, hd_x=18 + 6 * tap, hd_y=-14, hd_z=6 * sw,
        aL_th=46, aL_ph=54, aL_bd=92 + 6 * tap, aL_bx=-0.2, aL_by=0.5, aL_bz=0.85, aL_tw=52, aL_fist=0.45,
        aR_th=56, aR_ph=22, aR_bd=94, aR_bx=-0.25, aR_by=0.9, aR_bz=0.35, aR_tw=-68, aR_wx=-20, aR_fist=0.42,
        fL_dx=0.04, fR_dx=0.04, fL_dz=0.04, fR_dz=-0.04,
    )


def walk(u):
    """5. Confident Swaggering Walk Cycle: full stride, heel-to-toe roll, swinging fur coat & steady chili dog!"""
    s = S(u / 2.0)
    c = Cs(u / 2.0)
    l_up, r_up = P_(s), P_(-s)
    return dict(
        hx=0.032 * c, hy=-0.068 + 0.032 * abs(s),
        hr_y=12 * c, hr_z=-6 * c, sp_y=-8 * c, ch_y=-14 * c, ch_x=6, hd_y=8 * c, hd_x=-4,
        # Left arm swings freely; right arm carries chili dog naturally!
        aL_th=24 + 28 * abs(c), aL_ph=-38 * c + 12, aL_bd=34 + 22 * P_(-c), aL_fist=0.30,
        aR_th=48 + 8 * s, aR_ph=28 + 10 * c, aR_bd=92, aR_bx=-0.25, aR_by=0.85, aR_bz=0.40, aR_tw=-65, aR_fist=0.42,
        fL_dx=0.025, fR_dx=0.025,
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
        hx=0.03 * c, hy=-0.11 + 0.055 * abs(s), ry=0.045 * abs(s),
        hr_x=14, hr_y=18 * c, sp_x=10, ch_x=10, ch_y=-22 * c, hd_x=-14,
        aL_th=46 + 34 * abs(c), aL_ph=-52 * c + 15, aL_bd=88, aL_fist=0.75,
        aR_th=62 + 12 * s, aR_ph=34, aR_bd=102, aR_bx=-0.2, aR_by=0.9, aR_bz=0.4, aR_tw=-68, aR_fist=0.45,
        fL_dx=0.03, fR_dx=0.03,
        fL_dz=0.30 * c, fR_dz=-0.30 * c,
        fL_lift=0.16 * l_up ** 1.5, fR_lift=0.16 * r_up ** 1.5,
        fL_pitch=34 * l_up, fR_pitch=34 * r_up, fL_toe=-22 * l_up, fR_toe=-22 * r_up,
    )


def groove(u):
    """7. Funky Chili-Dog Backup Groove: smooth rhythmic two-step & shoulder pop!"""
    s = S(u / 2.0)
    b = abs(S(u / 2.0))
    return dict(
        **step(u, a=0.085, per=2.0),
        hx=0.09 * s, hy=-0.09 + 0.045 * b,
        hr_z=12 * s, hr_y=16 * s, sp_z=-8 * s, ch_z=12 * s, ch_y=-14 * s,
        hd_z=-14 * s, hd_y=10 * s, hd_x=-6 + 10 * b,
        aL_th=56 + 34 * P_(s), aL_ph=36, aL_bd=74 - 24 * P_(s), aL_point=0.9 * P_(s), aL_fist=0.25,
        aR_th=64 + 18 * P_(-s), aR_ph=28, aR_bd=96 - 14 * P_(-s), aR_bx=-0.25, aR_by=0.9, aR_bz=0.35, aR_tw=-65, aR_fist=0.42,
        fL_dx=0.07, fR_dx=0.07, fL_yaw=20, fR_yaw=20,
    )


def showoff(u):
    """8. Chili-Dog Salesman Showoff: lifts chili dog sky-high then points smoothly at chest phones & fanny pack!"""
    s = S(u / 4.0)
    b = 0.5 - 0.5 * Cs(u / 2.0)
    return dict(
        hx=0.05 * s, hy=-0.06 + 0.025 * b,
        hr_y=14 * s, ch_y=-18 * s, ch_x=-8 * b, hd_y=12 * s, hd_x=-10 * b,
        aR_th=115 + 24 * P_(s), aR_ph=24, aR_bd=44 - 16 * P_(s), aR_bx=-0.2, aR_by=0.95, aR_bz=0.3, aR_tw=-58, aR_fist=0.42,
        aL_th=58 + 26 * P_(-s), aL_ph=48, aL_bd=78, aL_point=1.0,
        fL_dx=0.06, fR_dx=0.06, fL_yaw=18, fR_yaw=18,
    )


def shock(u):
    """9. Comedic Wacky Double-Take Recoil: wide startled lean-back clutching chili dog!"""
    r = P_(S(u / 4.0))
    sh = S(u * 2.0) * r
    return dict(
        hy=-0.095 * r - 0.035, hz=-0.06 * r,
        hr_x=-10 * r, sp_x=-12 * r, ch_x=-12 * r, ch_y=16 * sh,
        hd_x=-14 * r, hd_z=14 * sh, jaw=18 * r,
        aL_th=82 * r + 24, aL_ph=34, aL_bd=86 * r + 32, aL_wx=30 * r, aL_fist=0.05,
        aR_th=72 * r + 48, aR_ph=28, aR_bd=96, aR_bx=-0.2, aR_by=0.9, aR_bz=0.35, aR_tw=-65, aR_fist=0.45,
        fL_dx=0.09, fR_dx=0.09, fL_dz=0.06 * r, fR_dz=-0.06 * r,
    )


def celebrate(u):
    """10. Victory Chili-Dog Hop: joyful jump kicking ripped left sneaker & fist-pumping left arm sky-high!"""
    b = abs(S(u / 2.0))
    j = b ** 1.35
    l = S(u / 4.0)
    return dict(
        ry=0.085 * j, hy=-0.10 * (1 - j) - 0.025,
        hr_z=12 * l, ch_z=-12 * l, ch_x=-10, hd_x=-14, hd_z=-14 * l, jaw=12 * j,
        aL_th=154 - 22 * l, aL_ph=18, aL_bd=28, aL_by=0.95, aL_bz=0.25, aL_fist=0.85,
        aR_th=118 + 20 * j, aR_ph=24, aR_bd=46, aR_bx=-0.2, aR_by=0.95, aR_bz=0.3, aR_tw=-62, aR_fist=0.42,
        fL_dx=0.08, fR_dx=0.08, fL_lift=0.085 * j, fR_lift=0.085 * j, fL_pitch=24 * j, fR_pitch=24 * j,
        fL_toe=-18 * j, fR_toe=-18 * j,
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

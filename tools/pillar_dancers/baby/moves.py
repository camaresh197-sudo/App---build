"""10 elite 1-year-old breakdance prodigy clips + analytical IK, full 3D acrobatic floor-clearance
(headspins, windmills, one-hand freezes, tucked backflips!) & Verlet physics for gold crown chain + pacifier.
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
sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(float(np.clip((x - a) / max(b - a, 1e-9), 0.0, 1.0)))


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
    snap=lambda f: 1 - (1 - min(1.0, f * 2.2)) ** 4,
)

ARM = dict(th=22, ph=14, bd=28, bx=0, by=0, bz=1, fist=0.25, wx=0, wz=0, tw=0, shr=0, point=0)
CON = ("hip", "knee", "chest")
BASE = dict(
    yaw=0, root_x=0, root_z=0, auto_floor=0, air_h=0,
    rx=0, ry=0, rz=0, hx=0, hy=-0.018, hz=0,
    **{a + b: 0 for a in ("hr_", "sp_", "ch_", "nk_", "hd_") for b in "xyz"},
)
for _s in "LR":
    BASE.update({f"a{_s}_{k}": v for k, v in ARM.items()})
    BASE.update({f"a{_s}_{k}": 0 for k in CON})
    BASE.update({
        f"f{_s}_{k}": v
        for k, v in dict(dx=0.018, dz=0, lift=0, yaw=14, pitch=0, roll=0, kx=0.14, ky=0, kz=1).items()
    })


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
        self.foot_y = float(h("foot_l")[1])
        self.head_crown_off = float(max(0.16, (h("head")[1] - h("neck_01")[1]) * 3.0))

        self.con = {}
        self.last = {}
        for sd, sx in (("l", 1), ("r", -1)):
            c = {}
            for k, o, d, fd in (
                ("hip", (sx * 0.30, py + 0.02, 0.02), (-sx, 0, 0), (0, -0.45, 1)),
                ("chest", (sx * 0.045, cy + 0.01, 0.45), (0, 0, -1), (-sx, 0.45, 0)),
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

        # Full 3D acrobatic root rotation (yaw * pitch * roll) centered around pelvis!
        Q_root = ry(P["yaw"]) @ rx(P["root_x"]) @ rz(P["root_z"])
        E[I["Root"]] = Q_root
        E[I["pelvis"]] = R3(P["hr_x"], P["hr_y"], P["hr_z"])
        sp = R3(P["sp_x"] / 2, P["sp_y"] / 2, P["sp_z"] / 2)
        E[I["spine_01"]] = sp
        E[I["spine_02"]] = sp
        E[I["spine_03"]] = R3(P["ch_x"], P["ch_y"], P["ch_z"])
        E[I["neck_01"]] = R3(P["nk_x"], P["nk_y"], P["nk_z"])
        E[I["head"]] = R3(P["hd_x"], P["hd_y"], P["hd_z"])

        # Pivot root rotation around pelvis rest height so flips & headspins rotate cleanly around center of mass!
        piv = self.H[I["pelvis"]].copy()
        T[I["Root"]] = np.array([P["rx"], P["ry"], P["rz"]], float) + piv - (Q_root @ piv)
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

        knee = {}
        for sd, sx in (("l", 1), ("r", -1)):
            f = lambda k: P[f"f{sd.upper()}_{k}"]
            th, cf, ft = I["thigh_" + sd], I["calf_" + sd], I["foot_" + sd]
            A0 = self.H[ft]
            # Leg IK target works in Q_root frame so upside-down V-splits, windmills & tucked backflips solve cleanly!
            tgt = Q_root @ np.array([A0[0] + sx * f("dx"), A0[1] + f("lift"), A0[2] + f("dz")]) + T[I["Root"]]
            h = X[th]
            L1, L2 = np.linalg.norm(self.H[cf] - self.H[th]), np.linalg.norm(A0 - self.H[cf])
            d = tgt - h
            D = np.linalg.norm(d)
            D2 = min(D, (L1 + L2) * 0.9985)
            u = d / max(D, 1e-8)
            tgt = h + u * D2
            kn = Q_root @ np.array([sx * f("kx"), f("ky"), f("kz")])
            pl = unit(kn - u * (kn @ u))
            ca = np.clip((L1 ** 2 + D2 ** 2 - L2 ** 2) / (2 * L1 * D2), -1, 1)
            K = h + u * L1 * ca + pl * L1 * np.sqrt(1 - ca * ca)
            r0, r1 = self.H[cf] - self.H[th], A0 - self.H[cf]
            b0 = np.array([sx * 0.10, 0, 1.0])
            Rq[th] = fr(K - h, pl) @ fr(r0, b0).T
            Rq[cf] = fr(tgt - K, pl) @ fr(r1, b0).T
            Rq[ft] = Q_root @ ry(sx * f("yaw")) @ rx(f("pitch")) @ rz(f("roll"))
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
                    q, nn, fd = K + pl * 0.032 + up_ * 0.032, pl, unit(-up_ + sx * 0.3 * np.cross(pl, up_))
                else:
                    c0, n0, fd0 = self.con[sd][k]
                    j = I["spine_03"] if k == "chest" else I["pelvis"]
                    q = X[j] + Q[j] @ (c0 - self.H[j])
                    nn = Q[j] @ n0
                    fd = Q[j] @ fd0
                fd = unit(fd - nn * (fd @ nn))
                W = W + w * (q + nn * 0.018 - fd * 0.045)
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
                D = max(0.06, min(np.linalg.norm(d), (L1 + L2) * 0.995))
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
                cv = a("fist") * (1 - m1) + 0.10 * m1
                pt = a("point") * (1 - m1)
                if fn == "index":
                    cv = cv * (1 - pt)
                elif pt > 0:
                    cv = cv * (1 - pt) + pt * (1.0 if fn != "thumb" else 0.75)
                for j in range(3):
                    k = I[f"{fn}_0{j+1}_{sd}"]
                    dd = self.Tl[k] - self.H[k]
                    axs = np.cross(dd, -bk) if fn != "thumb" else np.cross(dd, unit(self.H[I["pinky_01_" + sd]] - self.H[I["thumb_01_" + sd]]) - bk * 0.8)
                    E[k] = axang(axs, np.radians((74, 86, 54)[j] * cv if fn != "thumb" else (16, 32, 44)[j] * cv))

        for k in self.order:
            fk(k)

        # Automatic ZERO-PENETRATION floor clearance for inverted/acrobatic breakdance clips!
        if P["auto_floor"] > 0.01:
            hd_crown = X[I["head"]] + Q[I["head"]] @ np.array([0.0, self.head_crown_off, 0.0])
            pts_y = [
                X[I["foot_l"]][1] - self.foot_y,
                X[I["foot_r"]][1] - self.foot_y,
                X[I["calf_l"]][1] - 0.048,
                X[I["calf_r"]][1] - 0.048,
                X[I["hand_l"]][1] - 0.036,
                X[I["hand_r"]][1] - 0.036,
                X[I["upperarm_l"]][1] - 0.055,
                X[I["upperarm_r"]][1] - 0.055,
                X[I["spine_03"]][1] - 0.085,
                hd_crown[1] - 0.025,
            ]
            min_y = min(pts_y)
            dy = (-min_y + P["air_h"]) * P["auto_floor"]
            T[I["Root"]][1] += dy
            for k in self.order:
                fk(k)

        return Q, X


# ------------------------------------------------------------------------------------------- 10 ELITE 1YO PRODIGY BREAKDANCE CLIPS
def toprock(u):
    """1. Swaggy B-Boy Toprock: crisp Indian cross-steps, shoulder pops & confident prodigy point-outs."""
    b = 0.5 - 0.5 * Cs(u)
    sw = S(u / 2.0)
    st_l, st_r = P_(S(u / 2.0)), P_(-S(u / 2.0))
    return dict(
        hx=0.042 * sw, hy=-0.022 - 0.032 * b,
        yaw=18 * S(u / 4.0),
        hr_y=16 * sw, hr_z=-6 * sw,
        sp_x=8 + 7 * b, sp_y=-14 * sw,
        ch_y=20 * sw, ch_x=6 * b,
        hd_y=-18 * sw, hd_x=-6 + 10 * b, hd_z=6 * sw,
        fL_dx=0.04 + 0.06 * st_l, fL_dz=0.09 * st_l - 0.04 * st_r, fL_lift=0.065 * st_l ** 2, fL_pitch=22 * st_l,
        fR_dx=0.04 + 0.06 * st_r, fR_dz=0.09 * st_r - 0.04 * st_l, fR_lift=0.065 * st_r ** 2, fR_pitch=22 * st_r,
        aL_th=62 + 28 * st_l, aL_ph=32 + 25 * sw, aL_bd=48 + 25 * b, aL_point=0.75 * st_l, aL_fist=0.5,
        aR_th=62 + 28 * st_r, aR_ph=32 - 25 * sw, aR_bd=48 + 25 * b, aR_point=0.75 * st_r, aR_fist=0.5,
    )


def headspin(u):
    """2. ELITE 720-DEGREE PRODIGY HEADSPIN: drops onto snapback cap crown, spins 720° w/ V-straddle legs, pops back up!"""
    # u in [0, 8]: 0..1 drop onto head, 1..7 continuous 720° headspin w/ V-straddle + tucked leg switches, 7..8 pop back up!
    inv = sm(0.2, 1.2, u) * (1.0 - sm(6.8, 7.8, u))
    spin_t = np.clip((u - 0.8) / 6.4, 0.0, 1.0)
    spin_yaw = 720.0 * (spin_t * spin_t * (3 - 2 * spin_t) * 0.25 + spin_t * 0.75) * (1.0 if inv > 0.05 else 0.0)
    # Alternate wide V-straddle & sick stag-leg tuck while spinning upside down!
    stag = 0.5 - 0.5 * Cs(u / 2.0)
    return dict(
        auto_floor=1.0,
        root_x=180.0 * inv,
        yaw=spin_yaw,
        hy=-0.025 * (1.0 - inv),
        sp_x=10 * inv, ch_x=8 * inv,
        hd_x=-10 * inv,
        # Mid-air straddle & bent-knee b-boy legs while inverted!
        fL_dx=0.03 + 0.16 * inv, fL_lift=(0.04 + 0.10 * stag) * inv, fL_dz=0.08 * stag * inv, fL_kx=0.75 * inv,
        fR_dx=0.03 + 0.16 * inv, fR_lift=(0.12 - 0.08 * stag) * inv, fR_dz=-0.08 * stag * inv, fR_kx=0.75 * inv,
        # Arms whip out to stabilize & power the headspin!
        aL_th=35 + 65 * inv, aL_ph=-10 + 35 * S(u / 2.0), aL_bd=35 + 25 * inv, aL_wx=-45 * inv, aL_fist=0.1,
        aR_th=35 + 65 * inv, aR_ph=-10 - 35 * S(u / 2.0), aR_bd=35 + 25 * inv, aR_wx=-45 * inv, aR_fist=0.1,
    )


def windmill(u):
    """3. CONTINUOUS B-BOY WINDMILLS: tilted upper-back roll spinning 720° w/ wide circular sweeping legs!"""
    wm = sm(0.2, 1.0, u) * (1.0 - sm(7.0, 7.8, u))
    sp_t = np.clip((u - 0.6) / 6.8, 0.0, 1.0)
    kick = S(u / 2.0)
    return dict(
        auto_floor=1.0,
        root_x=132.0 * wm,
        root_z=24.0 * wm * Cs(u / 2.0),
        yaw=720.0 * sp_t,
        sp_x=22 * wm, ch_x=18 * wm,
        hd_x=-16 * wm,
        fL_dx=0.04 + 0.18 * wm, fL_lift=(0.06 + 0.11 * P_(kick)) * wm, fL_dz=0.12 * kick * wm, fL_kx=0.85 * wm,
        fR_dx=0.04 + 0.18 * wm, fR_lift=(0.06 + 0.11 * P_(-kick)) * wm, fR_dz=-0.12 * kick * wm, fR_kx=0.85 * wm,
        # Arms tucked tight to chest/ribcage like real Olympic b-boy windmills!
        aL_th=48 + 30 * wm, aL_ph=55 * wm, aL_bd=98 * wm, aL_bx=-0.6, aL_by=0.4, aL_fist=0.85,
        aR_th=48 + 30 * wm, aR_ph=55 * wm, aR_bd=98 * wm, aR_bx=-0.6, aR_by=0.4, aR_fist=0.85,
    )


def freeze(u):
    """4. ONE-HAND AIRBABY / NIKE FREEZE: drops into slick one-hand handstand freeze w/ cocky head-turn on beats 4 & 8!"""
    # Two dramatic freezes per 8-beat loop: left-hand freeze (beats 1..3.5) -> pop switch -> right-hand freeze (beats 4.5..7)!
    f1 = sm(0.4, 1.2, u) * (1.0 - sm(3.2, 3.8, u))
    f2 = sm(4.2, 5.0, u) * (1.0 - sm(7.0, 7.7, u))
    frz = f1 + f2
    sgn = 1.0 if f1 >= f2 else -1.0
    return dict(
        auto_floor=1.0,
        root_x=152.0 * frz,
        root_z=32.0 * sgn * frz,
        yaw=26.0 * sgn * frz,
        sp_x=-14 * frz, ch_z=-18 * sgn * frz,
        # Cocky prodigy head turn looking straight at the crowd while frozen on ONE hand!
        hd_y=-24 * sgn * frz, hd_x=-18 * frz,
        # Stylized Nike-freeze bent-knee pike legs!
        fL_dx=0.04 + (0.17 if sgn > 0 else 0.06) * frz,
        fL_lift=(0.06 if sgn > 0 else 0.18) * frz,
        fL_dz=(0.08 if sgn > 0 else -0.10) * frz,
        fL_kx=0.70 * frz,
        fR_dx=0.04 + (0.06 if sgn > 0 else 0.17) * frz,
        fR_lift=(0.18 if sgn > 0 else 0.06) * frz,
        fR_dz=(-0.10 if sgn > 0 else 0.08) * frz,
        fR_kx=0.70 * frz,
        # Planted support hand straight down overhead (th=168), free arm styled out pointing at crowd!
        aL_th=168 * f1 + 92 * f2 + 25 * (1 - frz), aL_ph=8 * f1 + 45 * f2, aL_bd=12 * f1 + 45 * f2, aL_wx=-78 * f1, aL_point=f2, aL_fist=0.1,
        aR_th=168 * f2 + 92 * f1 + 25 * (1 - frz), aR_ph=8 * f2 + 45 * f1, aR_bd=12 * f2 + 45 * f1, aR_wx=-78 * f2, aR_point=f1, aR_fist=0.1,
    )


def flare(u):
    """5. LOW-CROUCH 6-STEP FOOTWORK & SWEEPS: fast rhythmic b-boy floor footwork circling around planted hands!"""
    dn = sm(0.2, 0.8, u) * (1.0 - sm(7.2, 7.8, u))
    sp_t = np.clip((u - 0.5) / 7.0, 0.0, 1.0)
    sw = S(u)
    return dict(
        auto_floor=1.0,
        yaw=360.0 * sp_t,
        hy=-0.02 - 0.14 * dn,
        sp_x=38 * dn, ch_x=20 * dn,
        hd_x=-30 * dn, hd_y=18 * sw,
        fL_dx=0.05 + 0.11 * P_(sw) * dn, fL_dz=0.11 * Cs(u) * dn, fL_lift=0.07 * P_(sw) * dn, fL_kx=0.55,
        fR_dx=0.05 + 0.11 * P_(-sw) * dn, fR_dz=-0.11 * Cs(u) * dn, fR_lift=0.07 * P_(-sw) * dn, fR_kx=0.55,
        # Hands reach down to floor alternating left/right support!
        aL_th=28 + 38 * dn + 22 * P_(-sw) * dn, aL_ph=55 * dn, aL_bd=18 + 20 * P_(sw), aL_wx=-65 * dn, aL_fist=0.05,
        aR_th=28 + 38 * dn + 22 * P_(sw) * dn, aR_ph=55 * dn, aR_bd=18 + 20 * P_(-sw), aR_wx=-65 * dn, aR_fist=0.05,
    )


def moonwalk(u):
    """6. ELITE PRODIGY MOONWALK & GLIDE: crisp heel-toe backslide glides w/ sharp chest pops & swag arm waves!"""
    ph = u / 2.0
    gl_l = S(ph)
    gl_r = -gl_l
    pop = P_(Cs(u)) ** 3
    return dict(
        hx=0.05 * S(u / 4.0), hy=-0.028 - 0.014 * pop,
        yaw=-24 + 48 * (0.5 - 0.5 * Cs(u / 8.0)),
        sp_x=6 + 10 * pop, ch_x=-8 * pop,
        hd_y=22 * S(u / 4.0), hd_x=8 * pop,
        # Crisp alternating flat-slide vs popped-tiptoe moonwalk feet!
        fL_dx=0.02, fL_dz=0.085 * gl_l, fL_lift=0.012 * P_(gl_l), fL_pitch=34 * P_(-gl_l),
        fR_dx=0.02, fR_dz=0.085 * gl_r, fR_lift=0.012 * P_(gl_r), fR_pitch=34 * P_(-gl_r),
        aL_th=46 + 24 * gl_r, aL_ph=28 + 30 * gl_r, aL_bd=58 + 22 * pop, aL_wx=24 * gl_l, aL_fist=0.2,
        aR_th=46 + 24 * gl_l, aR_ph=28 + 30 * gl_l, aR_bd=58 + 22 * pop, aR_wx=24 * gl_r, aR_fist=0.2,
    )


def backflip(u):
    """7. STANDING TUCK BACKFLIP + SUPERHERO LANDING: deep coil -> explosive 360° mid-air backflip on beat 4 -> swag bounce!"""
    # Beats 0..2.2: hype bounce & coil crouch; 2.2..4.8: explosive 360° mid-air tucked backflip; 4.8..8.0: crisp landing + victory swag!
    coil = sm(1.2, 2.2, u) * (1.0 - sm(2.2, 2.6, u))
    fl_t = float(np.clip((u - 2.3) / 2.3, 0.0, 1.0))
    in_air = sm(2.2, 2.5, u) * (1.0 - sm(4.4, 4.7, u))
    air_arc = np.sin(fl_t * np.pi) if 0.0 < fl_t < 1.0 else 0.0
    land = sm(4.5, 4.9, u) * (1.0 - sm(5.2, 6.0, u))
    b = 0.5 - 0.5 * Cs(u)
    return dict(
        auto_floor=1.0,
        air_h=0.42 * (air_arc ** 0.85),
        root_x=-360.0 * fl_t,
        hy=-0.022 - 0.11 * coil - 0.10 * land - 0.022 * b * (1.0 - in_air),
        sp_x=28 * coil + 35 * in_air + 22 * land,
        ch_x=16 * coil + 20 * in_air,
        hd_x=-18 * coil - 15 * land,
        # Tight gymnastic knee-tuck at peak of backflip!
        fL_dx=0.04, fL_lift=0.18 * air_arc, fL_dz=0.10 * air_arc, fL_kx=0.25,
        fR_dx=0.04, fR_lift=0.18 * air_arc, fR_dz=0.10 * air_arc, fR_kx=0.25,
        # Arms swing up to launch, hug knees mid-flip, slam out wide on superhero landing!
        aL_th=135 * air_arc + 110 * land + (42 + 25 * b) * (1 - air_arc - land),
        aL_ph=45 * air_arc - 25 * land + 20, aL_bd=95 * air_arc + 22 * land + 45 * (1 - air_arc - land), aL_fist=0.75,
        aR_th=135 * air_arc + 110 * land + (42 + 25 * b) * (1 - air_arc - land),
        aR_ph=45 * air_arc - 25 * land + 20, aR_bd=95 * air_arc + 22 * land + 45 * (1 - air_arc - land), aR_fist=0.75,
    )


def tutting(u):
    """8. SHARP KING TUT / ROBOT ISOLATIONS: ultra-crisp 90° geometric hand/elbow angles snapped dead-on every beat!"""
    # Quantized snappy beat holds for surgical prodigy precision!
    step_i = int(np.floor(u)) % 8
    frac = u - np.floor(u)
    sn = EASE["snap"](frac)
    poses = [
        (90, 0, 90, 90, 90, 90, 18, -14, 15),
        (90, 90, 90, 90, 0, 90, -18, 14, -15),
        (135, 30, 90, 45, 70, 90, 12, 16, 18),
        (45, 70, 90, 135, 30, 90, -12, -16, -18),
        (90, 45, 90, 90, 45, 90, 0, 22, 0),
        (120, -10, 90, 120, -10, 90, 22, 0, 20),
        (75, 85, 90, 110, 10, 90, -22, 0, -20),
        (90, 15, 90, 90, 15, 90, 0, -18, 0),
    ]
    p0 = poses[step_i]
    p1 = poses[(step_i + 1) % 8]
    v = [a * (1 - sn) + b * sn for a, b in zip(p0, p1)]
    return dict(
        hy=-0.024 - 0.015 * (1 - sn),
        yaw=v[8], ch_y=v[6], hd_y=-v[6] * 0.9, hd_z=v[7] * 0.6,
        fL_dx=0.045, fR_dx=0.045,
        aL_th=v[0], aL_ph=v[1], aL_bd=v[2], aL_by=1.0, aL_bz=0.1, aL_wx=80 * (step_i % 2 - 0.5), aL_fist=0.05,
        aR_th=v[3], aR_ph=v[4], aR_bd=v[5], aR_by=1.0, aR_bz=0.1, aR_wx=-80 * (step_i % 2 - 0.5), aR_fist=0.05,
    )


def hype(u):
    """9. DOUBLE-TIME FOOTWORK + MID-AIR STAR JUMP: blazing rapid criss-cross hops & explosive straddle jump on beat 4!"""
    b = 0.5 - 0.5 * Cs(u * 2.0)
    jp = sm(3.4, 4.0, u) * (1.0 - sm(4.0, 4.6, u))
    sw = S(u)
    return dict(
        auto_floor=1.0,
        air_h=0.28 * jp,
        hx=0.04 * sw, hy=-0.022 - 0.036 * b * (1 - jp),
        yaw=16 * S(u / 4.0),
        sp_x=10 * b - 12 * jp, ch_y=18 * sw,
        hd_x=-10 * jp + 8 * b, hd_y=-14 * sw,
        fL_dx=0.03 + 0.14 * jp + 0.05 * P_(sw), fL_lift=0.06 * P_(sw) + 0.11 * jp, fL_dz=0.07 * sw,
        fR_dx=0.03 + 0.14 * jp + 0.05 * P_(-sw), fR_lift=0.06 * P_(-sw) + 0.11 * jp, fR_dz=-0.07 * sw,
        aL_th=95 + 62 * jp + 28 * b, aL_ph=22 - 20 * jp, aL_bd=52 * (1 - jp) + 12 * jp, aL_fist=0.75,
        aR_th=95 + 62 * jp + 28 * b, aR_ph=22 - 20 * jp, aR_bd=52 * (1 - jp) + 12 * jp, aR_fist=0.75,
    )


def finale(u):
    """10. GRAND FINALE HANDSTAND SPIN -> KNEE-PAD SLIDE -> DOUBLE CROWD POSE!"""
    # Beats 0..3.5: crisp inverted 360° handstand spin -> beats 3.8..6.2: slick knee-pad slide -> 6.2..8.0: stand & flex!
    hs = sm(0.2, 0.9, u) * (1.0 - sm(3.2, 3.8, u))
    sp_t = float(np.clip((u - 0.6) / 3.0, 0.0, 1.0))
    kn = sm(3.8, 4.4, u) * (1.0 - sm(6.2, 7.0, u))
    flx = sm(6.4, 7.2, u) * (1.0 - sm(7.6, 8.0, u))
    return dict(
        auto_floor=1.0,
        root_x=172.0 * hs,
        yaw=360.0 * sp_t,
        hy=-0.020 - 0.17 * kn,
        sp_x=-12 * kn + 8 * flx, ch_x=-10 * kn,
        hd_x=10 * kn - 8 * flx,
        fL_dx=0.04 + 0.15 * hs, fL_lift=0.08 * hs, fL_dz=-0.12 * kn, fL_pitch=65 * kn,
        fR_dx=0.04 + 0.15 * hs, fR_lift=0.08 * hs, fR_dz=-0.12 * kn, fR_pitch=65 * kn,
        aL_th=166 * hs + 115 * kn + 128 * flx + 35 * (1 - hs - kn - flx), aL_ph=12, aL_bd=12 * hs + 40 * kn + 85 * flx, aL_wx=-75 * hs, aL_fist=0.6 * flx + 0.15,
        aR_th=166 * hs + 115 * kn + 128 * flx + 35 * (1 - hs - kn - flx), aR_ph=12, aR_bd=12 * hs + 40 * kn + 85 * flx, aR_wx=-75 * hs, aR_fist=0.6 * flx + 0.15,
    )


CLIPS = dict(
    baby_toprock=toprock,
    baby_headspin=headspin,
    baby_windmill=windmill,
    baby_freeze=freeze,
    baby_flare=flare,
    baby_moonwalk=moonwalk,
    baby_backflip=backflip,
    baby_tutting=tutting,
    baby_hype=hype,
    baby_finale=finale,
)


def secondary(rig, QX):
    """Verlet secondary bounce & swing physics for gold royal crown pendant & clipped pink pacifier!"""
    I = rig.i
    F = FR
    chains = [c for c in (["chain_pendant"], ["paci_swing"]) if all(n in I for n in c)]
    rot = [{} for _ in range(F + 1)]
    if not chains:
        return rot

    sub = 4
    dt = BEAT * NB / (F * sub)
    Q0, X0 = QX[0]
    pts = []
    for ch in chains:
        p = [X0[I[ch[0]]].copy()]
        for n in ch:
            k = I[n]
            p.append(p[-1] + Q0[k] @ (rig.Tl[k] - rig.H[k]))
        pts.append([np.array(p), np.array(p)])

    tips = []

    def at(f):
        i = int(np.floor(f)) % F
        return i, f - np.floor(f)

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
                vel = np.clip((p[j + 1] - q[j + 1]) * 0.92, -0.015, 0.015)
                x = p[j + 1] + vel + np.array([0.0, -9.8, 0.0]) * (dt * dt)
                x = x + (new[j] + rd * L - x) * 0.18
                dv = unit(x - new[j])
                an = np.arccos(np.clip(dv @ rd, -1, 1))
                if an > 0.55:
                    dv = axang(np.cross(rd, dv), 0.55) @ rd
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
    a = 0.20 * sg(pv) + 0.60 * a + 0.20 * sg(nx)
    q[:FR, bi] = a / np.linalg.norm(a, axis=-1, keepdims=True)
    q[FR] = q[0] * np.sign((q[0] * q[FR]).sum(-1, keepdims=True) + 1e-12)
    l[FR] = l[0]
    return q, l, QX

"""Authoring helpers for the Pillar of Jeff clips.

Poses live in E-space:  pose = {'root': vec3, 'hips_t': vec3, 'E': {joint: 3x3}}
  * `root`  is the Root node's translation offset (moves the whole character, world axes)
  * `hips_t` is the hips node's translation offset in Root space (moves the pelvis, world axes)
  * `E[j]`  is an extra rotation of joint j relative to its parent's *posed* frame, expressed about
    character-space axes (+X = Jeff's left, +Y = up, +Z = Jeff's front).  Rest pose = empty E.
Studio adds arm IK/aim and leg IK in those same axes.  bake.py turns an evaluated pose function into
glTF channels using Rig.pose_to_local.
"""
import numpy as np
from glb_io import *

I3 = np.eye(3)


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


# ----------------------------------------------------------------------------- easing
def _back(u, s=1.70158):
    u -= 1
    return u * u * ((s + 1) * u + s) + 1


EASE = {
    'lin': lambda u: u,
    'smooth': lambda u: u * u * (3 - 2 * u),
    'smoother': lambda u: u * u * u * (u * (6 * u - 15) + 10),
    'in': lambda u: u * u,
    'out': lambda u: 1 - (1 - u) ** 2,
    'in3': lambda u: u ** 3,
    'out3': lambda u: 1 - (1 - u) ** 3,
    'back': _back,
    'back2': lambda u: _back(u, 3.2),
    'snap': lambda u: 1 - (1 - u) ** 4,
    'hold': lambda u: 0.0 if u < 1 else 1.0,
}


# ----------------------------------------------------------------------------- pose algebra
def blank():
    return {'root': np.zeros(3), 'hips_t': np.zeros(3), 'E': {}}


def clone(p):
    return {'root': np.array(p.get('root', np.zeros(3)), float),
            'hips_t': np.array(p.get('hips_t', np.zeros(3)), float),
            'E': {k: np.array(v, float) for k, v in p.get('E', {}).items()}}


def erot(p, bone, M):
    """left-multiply joint's E by M (extra rotation in character axes, after what is already there)"""
    q = clone(p); q['E'][bone] = m3(M) @ q['E'].get(bone, I3); return q


def epre(p, bone, M):
    """right-multiply joint's E by M (rotation applied before what is already there)"""
    q = clone(p); q['E'][bone] = q['E'].get(bone, I3) @ m3(M); return q


def erot_many(p, **kw):
    q = clone(p)
    for bone, M in kw.items():
        q['E'][bone] = m3(M) @ q['E'].get(bone, I3)
    return q


def shift(p, root=None, hips=None, world=None):
    q = clone(p)
    if root is not None:
        q['root'] = q['root'] + np.asarray(root, float)
    if hips is not None:
        q['hips_t'] = q['hips_t'] + np.asarray(hips, float)
    if world is not None:
        w = np.asarray(world, float); q['root'] = q['root'] + w; q['hips_t'] = q['hips_t'] + w
    return q


def pose_lerp(A, B, t):
    out = {'root': A['root'] * (1 - t) + B['root'] * t, 'hips_t': A['hips_t'] * (1 - t) + B['hips_t'] * t, 'E': {}}
    EA, EB = A.get('E', {}), B.get('E', {})
    for k in set(EA) | set(EB):
        a = EA.get(k, I3); b = EB.get(k, I3)
        if np.abs(a - b).max() < 1e-12:
            M = a
        else:
            M = mat_slerp(a, b, t)
        if np.abs(M - I3).max() > 1e-9:
            out['E'][k] = M
    return out


def blend(A, B, w):
    """alias of pose_lerp (weight of B)"""
    return pose_lerp(A, B, w)


class Track:
    """keyed pose track: keys = [(time, pose, ease_into_this_key)]"""

    def __init__(self, keys):
        self.keys = sorted(keys, key=lambda k: k[0])

    def at(self, t):
        ks = self.keys
        if t <= ks[0][0]:
            return clone(ks[0][1])
        if t >= ks[-1][0]:
            return clone(ks[-1][1])
        for i in range(len(ks) - 1):
            t0, p0, _ = ks[i]; t1, p1, e1 = ks[i + 1]
            if t0 <= t <= t1:
                u = (t - t0) / (t1 - t0) if t1 > t0 else 1.0
                return pose_lerp(p0, p1, EASE[e1](u))
        return clone(ks[-1][1])


# ----------------------------------------------------------------------------- studio (rig-aware posing)
class Studio:
    def __init__(self, rig):
        self.rig = rig
        R = rig
        self.ad = {}; self.ld = {}
        for s in ('L', 'R'):
            S = R.P0[R.ki('upperarm.' + s)]; El = R.P0[R.ki('forearm.' + s)]
            W = R.P0[R.ki('hand.' + s)]; Fm = R.P0[R.ki('middle.1.' + s)]
            self.ad[s] = dict(S=S, d0u=unit(El - S), d0f=unit(W - El), d0h=unit(Fm - W),
                              L1=float(np.linalg.norm(El - S)), L2=float(np.linalg.norm(W - El)))
            H = R.P0[R.ki('thigh.' + s)]; K = R.P0[R.ki('shin.' + s)]; A = R.P0[R.ki('foot.' + s)]
            self.ld[s] = dict(H0=H, L1=float(np.linalg.norm(K - H)), L2=float(np.linalg.norm(A - K)), A0=A)
        self.HIPS0 = R.P0[R.ki('hips')]
        self.DOWN = np.array([0., -1., 0.])

    # ---- arms ---------------------------------------------------------------
    def arm(self, p, side, target=None, pole=None, dir_u=None, dir_f=None, hand=None, twist_u=0.0, twist_f=0.0):
        """pose one arm (E of upperarm/forearm/hand relative to the chest).
        target : wrist position in rest-chest coordinates (e.g. hand on hip), solved with 2-bone IK
        dir_u, dir_f : explicit upper-arm / forearm directions (rest-chest frame) instead of IK
        pole   : elbow hint direction for IK (e.g. (0.8,-0.3,-0.5) = elbow out/down/back)
        hand   : None = in line with forearm, or a direction vector for the hand, or a 3x3 world(chest-frame) delta
        twist_u / twist_f : degrees of twist about the bone axis (after aiming)
        """
        ad = self.ad[side]; q = clone(p); E = q['E']
        if target is not None:
            S, L1, L2 = ad['S'], ad['L1'], ad['L2']
            T = np.asarray(target, float); v = T - S; d = float(np.linalg.norm(v))
            d2 = float(np.clip(d, abs(L1 - L2) + 2e-3, L1 + L2 - 2e-3))
            a = v / d
            pl = np.array(pole if pole is not None else ((0.9, -0.5, -0.2) if side == 'L' else (-0.9, -0.5, -0.2)), float)
            perp = pl - float(pl @ a) * a
            if np.linalg.norm(perp) < 1e-5:
                perp = np.cross(a, [0, 0, 1.0])
            perp = unit(perp)
            x = (L1 * L1 - L2 * L2 + d2 * d2) / (2 * d2); h = float(np.sqrt(max(L1 * L1 - x * x, 0.0)))
            El = S + x * a + h * perp; W = S + d2 * a
            du = unit(El - S); df = unit(W - El)
        else:
            du = unit(dir_u if dir_u is not None else ad['d0u'])
            df = unit(dir_f if dir_f is not None else du)
        Du = short_arc(ad['d0u'], du)
        if twist_u:
            Du = rot_axis(du, twist_u) @ Du
        Df = short_arc(ad['d0f'], df)
        if twist_f:
            Df = rot_axis(df, twist_f) @ Df
        E['upperarm.' + side] = Du
        E['forearm.' + side] = Du.T @ Df
        if hand is None:
            Dh = Df
        else:
            hnd = np.asarray(hand, float)
            if hnd.shape == (3, 3):
                Dh = hnd
            else:
                Dh = short_arc(ad['d0h'], unit(hnd))
        E['hand.' + side] = Df.T @ Dh
        return q

    def arm_dir(self, p, side, du, df=None, hand=None, twist_u=0.0, twist_f=0.0):
        return self.arm(p, side, dir_u=du, dir_f=df, hand=hand, twist_u=twist_u, twist_f=twist_f)

    def chest_delta(self, p):
        """world rotation delta of the chest from a pose's E dict (Root->hips->spine->chest)"""
        E = p.get('E', {})
        D = m3(E.get('Root', I3))
        for b in ('hips', 'spine', 'chest'):
            D = D @ m3(E.get(b, I3))
        return D

    def arm_w(self, p, side, du, df=None, hand=None):
        """aim one arm with directions given in WORLD (character rest) axes instead of chest frame"""
        ad = self.ad[side]; q = clone(p); E = q['E']
        Dc = self.chest_delta(q)
        du = unit(du); df = unit(df if df is not None else du)
        Du = short_arc(ad['d0u'], du); Df = short_arc(ad['d0f'], df)
        if hand is None:
            Dh = Df
        else:
            hnd = np.asarray(hand, float)
            Dh = hnd if hnd.shape == (3, 3) else short_arc(ad['d0h'], unit(hnd))
        E['upperarm.' + side] = Dc.T @ Du
        E['forearm.' + side] = Du.T @ Df
        E['hand.' + side] = Df.T @ Dh
        return q

    def arm_tgt(self, p, side, target, pole=None, hand=None):
        return self.arm(p, side, target=target, pole=pole, hand=hand)

    # ---- legs ---------------------------------------------------------------
    def legs(self, p, L=None, R=None):
        """solve both legs so the ankles reach the targets.  specs: None = planted at rest ankle, or dict
        pos=(x,y,z) ankle target (world), rot=D_foot (3x3 world delta, default I), knee=pole direction
        (default slightly outward-forward)."""
        R_ = self.rig; q = clone(p); E = q['E']
        Droot = m3(E.get('Root', I3))
        Dh = Droot @ m3(E.get('hips', I3))
        hips_pos = np.asarray(q['root'], float) + Droot @ (self.HIPS0 + np.asarray(q['hips_t'], float))
        for side, spec in (('L', L), ('R', R)):
            ld = self.ld[side]; spec = spec or {}
            H = hips_pos + Dh @ (ld['H0'] - self.HIPS0)
            T = np.asarray(spec.get('pos', ld['A0']), float)
            L1, L2 = ld['L1'], ld['L2']
            v = T - H; d = float(np.linalg.norm(v))
            d2 = float(np.clip(d, abs(L1 - L2) + 5e-3, L1 + L2 - 5e-3))
            a = v / d
            pl = np.array(spec.get('knee', (0.35 if side == 'L' else -0.35, 0.0, 1.0)), float)
            perp = pl - float(pl @ a) * a
            if np.linalg.norm(perp) < 1e-5:
                perp = np.cross(a, [0, 0, 1.0])
            perp = unit(perp)
            x = (L1 * L1 - L2 * L2 + d2 * d2) / (2 * d2); h = float(np.sqrt(max(L1 * L1 - x * x, 0.0)))
            K = H + x * a + h * perp; A = H + d2 * a
            Dt = short_arc(self.DOWN, unit(K - H))
            Ds = short_arc(self.DOWN, unit(A - K))
            Df = m3(spec.get('rot', I3))
            E['thigh.' + side] = Dh.T @ Dt
            E['shin.' + side] = Dt.T @ Ds
            E['foot.' + side] = Ds.T @ Df
        return q

    def foot(self, p, side, dx=0.0, dy=0.0, dz=0.0, pitch=0.0, yaw=0.0, roll=0.0, lift=0.0, knee=None, ground=0.14):
        """convenience leg spec: planted at rest ankle + offsets, pitch deg about X (+ = toes down), yaw about Y, roll about Z"""
        R_ = self.rig; A0 = self.ld[side]['A0']
        pos = A0 + np.array([dx, lift + dy, dz])
        rot = ry(yaw) @ rx(pitch) @ rz(roll)
        spec = {'pos': pos, 'rot': rot}
        if knee is not None:
            spec['knee'] = knee
        return spec

    def stand(self, p, L=None, R=None):
        return self.legs(p, L, R)


# ----------------------------------------------------------------------------- misc helpers
def sway(t, period, phase=0.0):
    """sin wave: t seconds, period seconds"""
    return np.sin(2 * np.pi * (t / period) + phase)


def pulse(t, t0, attack, hold, release):
    """0 -> 1 over attack from t0, hold, then 1 -> 0 over release"""
    if t <= t0:
        return 0.0
    if t < t0 + attack:
        return EASE['smooth']((t - t0) / attack)
    if t < t0 + attack + hold:
        return 1.0
    if t < t0 + attack + hold + release:
        return 1.0 - EASE['smooth']((t - t0 - attack - hold) / release)
    return 0.0

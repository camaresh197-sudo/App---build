"""Pillar of Jeff dance clips (rev 2): big-range, beat-locked, limber.

Each clip is a parameter track (hips / spine wave / head / arms by elevation+azimuth / feet) sampled at 30 fps and turned
into a pose with `build()`.  Time is in BEATS (134.4 BPM, 8 beats per loop, exactly periodic: last key == first key).
Axes: +X = Jeff's left, +Y up, +Z front.  rx(+) = lean forward, rz(+) = lean toward Jeff's right, ry(+) = turn toward his left.
Arms: theta = elevation from hanging (0 down, 90 out, 180 up), phi = azimuth (0 = out to the side, +90 = forward, -90 = back).
"""
import numpy as np
from glb_io import *
from anims import *
import clips as C

BEAT = 60.0 / 134.4
NB = 8
FR = int(round(NB * BEAT * 30))          # 107 frames
DUR = FR / 30.0                          # 3.5667 s (game plays it at 0.9987x to land on the beat)


def S(x): return float(np.sin(2 * np.pi * x))
def Cs(x): return float(np.cos(2 * np.pi * x))


# ----------------------------------------------------------------------------- parameters
ARM = ('th', 'ph', 'bd', 'bx', 'by', 'bz', 'fist')
BASE = dict(
    yaw=0, rx=0, ry=0, rz=0, hx=0, hy=0, hz=0,
    hr_x=0, hr_y=0, hr_z=0, sp_x=0, sp_y=0, sp_z=0, ch_x=0, ch_y=0, ch_z=0,
    nk_x=0, nk_y=0, nk_z=0, hd_x=0, hd_y=0, hd_z=0, hat=0,
)
for s in 'LR':
    for a in ARM:
        BASE['a%s_%s' % (s, a)] = 0.0
    BASE['a%s_th' % s] = 12.0; BASE['a%s_ph' % s] = 0.0; BASE['a%s_bd' % s] = 12.0; BASE['a%s_bz' % s] = 1.0
    for f, d in (('dx', 0.04), ('dz', 0.0), ('lift', 0.0), ('yaw', 14.0), ('pitch', 0.0), ('roll', 0.0),
                 ('kx', 0.35), ('ky', 0.0), ('kz', 1.0)):
        BASE['f%s_%s' % (s, f)] = d

SWAP = {}
for k in BASE:
    if k[:2] in ('aL', 'aR', 'fL', 'fR'):
        SWAP[k] = ('aR' if k[:2] == 'aL' else 'aL' if k[:2] == 'aR' else 'fR' if k[:2] == 'fL' else 'fL') + k[2:]
FLIP = ('yaw', 'rx', 'hx', 'hr_y', 'hr_z', 'sp_y', 'sp_z', 'ch_y', 'ch_z', 'nk_y', 'nk_z', 'hd_y', 'hd_z',
        'aL_ph', 'aR_ph')    # ph is NOT flipped (the arm builder already mirrors x); removed below


def mirror(P):
    """left/right mirror of a (partial) parameter dict"""
    out = {}
    for k, v in P.items():
        k2 = SWAP.get(k, k)
        if k in ('yaw', 'rx', 'hx', 'hr_y', 'hr_z', 'sp_y', 'sp_z', 'ch_y', 'ch_z', 'nk_y', 'nk_z', 'hd_y', 'hd_z', 'fL_kx_', 'cape_x'):
            v = -v
        out[k2] = v
    return out


class PTrack:
    """keys [(beat, {changes}, ease)] each key inherits the previous key's values (delta authoring)"""

    def __init__(self, keys, base=None):
        cur = dict(BASE); cur.update(base or {})
        self.ks = []
        for b, ch, ez in keys:
            cur = dict(cur); cur.update(ch)
            self.ks.append((float(b), cur, ez))

    def at(self, u):
        ks = self.ks
        if u <= ks[0][0]:
            return dict(ks[0][1])
        if u >= ks[-1][0]:
            return dict(ks[-1][1])
        for i in range(len(ks) - 1):
            b0, p0, _ = ks[i]; b1, p1, e1 = ks[i + 1]
            if b0 <= u <= b1:
                f = EASE[e1]((u - b0) / (b1 - b0))
                return {k: p0[k] * (1 - f) + p1[k] * f for k in p0}
        return dict(ks[-1][1])


def loop_track(keys, base=None, nb=NB):
    """close the loop: append the first key's values at beat 8"""
    first = {}
    t = PTrack(keys, base)
    keys = list(keys)
    keys.append((float(nb), dict(t.ks[0][1]), 'smooth'))
    return PTrack(keys, base)


# ----------------------------------------------------------------------------- pose builder
def R3(x=0, y=0, z=0):
    return ry(y) @ rx(x) @ rz(z)


def arm(p, side, th, ph, bd, bx, by, bz, fist):
    sx = 1.0 if side == 'L' else -1.0
    t = np.radians(th); f = np.radians(ph)
    du = unit((sx * np.cos(f) * np.sin(t), -np.cos(t), np.sin(f) * np.sin(t)))
    bh = np.array([sx * bx, by, bz], float)
    perp = bh - float(bh @ du) * du
    if np.linalg.norm(perp) < 1e-4:
        perp = np.cross(du, [0, 0, 1.0])
    perp = unit(perp)
    b = np.radians(bd)
    df = unit(du * np.cos(b) + perp * np.sin(b))
    p = C.ST.arm(p, side, dir_u=du, dir_f=df, hand=None)
    if fist >= 2.0:
        p = C.curl_fingers(C.ST, p, side, 1.0)
        p = C.index_point(C.ST, p, side, df)
    elif fist > 0.01:
        p = C.curl_fingers(C.ST, p, side, fist)
    return p


def foot(P, s, yaw):
    side = 'L' if s > 0 else 'R'
    g = lambda k: P['f%s_%s' % (side, k)]
    Rm = ry(yaw)
    A0 = C.ST.ld[side]['A0']
    pos = np.array([s * (0.12 + g('dx')), 0.14 + g('lift'), g('dz')])
    pos = Rm @ pos + np.array([P['rx'], 0.0, P['rz']]) * 0.0
    pos[1] = 0.14 + g('lift')
    rot = Rm @ ry(s * g('yaw')) @ rx(g('pitch')) @ rz(g('roll'))
    knee = Rm @ np.array([s * g('kx'), g('ky'), g('kz')])
    return {'pos': pos, 'rot': rot, 'knee': knee}


def build(P, sec=None):
    p = blank()
    if P['yaw']:
        p = erot(p, 'Root', ry(P['yaw']))
    p = shift(p, root=(P['rx'], P['ry'], P['rz']), hips=(P['hx'], P['hy'], P['hz']))
    p = erot(p, 'hips', R3(P['hr_x'], P['hr_y'], P['hr_z']))
    p = erot(p, 'spine', R3(P['sp_x'], P['sp_y'], P['sp_z']))
    p = erot(p, 'chest', R3(P['ch_x'], P['ch_y'], P['ch_z']))
    p = erot(p, 'neck', R3(P['nk_x'], P['nk_y'], P['nk_z']))
    p = erot(p, 'head', R3(P['hd_x'], P['hd_y'], P['hd_z']))
    hat, cape = P['hat'], (8.0, 6.0, 6.0)
    if sec:
        hat += sec[0]; cape = sec[1]
    p = C.hat_cape(p, hat=rx(hat), cape=cape)
    for s in 'LR':
        p = arm(p, s, *[P['a%s_%s' % (s, a)] for a in ARM])
    p = C.ST.legs(p, foot(P, 1, P['yaw']), foot(P, -1, P['yaw']))
    return p


def clip_fn(track, dur=DUR, nb=NB, lag=True):
    """t seconds -> pose; track is in units where the clip spans `nb` units; adds clamped hat/cape follow-through"""
    ub = dur / nb

    def fn(t):
        u = t / ub
        P = track.at(u)
        sec = None
        if lag:
            eps = 0.05                                   # seconds
            Pm = track.at(u - eps / ub)
            vy = (P['hy'] + P['ry'] - Pm['hy'] - Pm['ry']) / eps
            vx = (P['hx'] + P['rx'] - Pm['hx'] - Pm['rx']) / eps
            turn = (P['yaw'] - Pm['yaw']) / eps
            cl = lambda x, a, b: max(a, min(b, x))
            c0 = cl(8 - 6.0 * vy + 2.0 * abs(vx) + 0.04 * abs(turn), 0, 38)
            sec = (cl(-3.0 * vy - 0.02 * abs(turn), -16, 10),
                   (c0, cl(6 - 8.0 * vy + 0.05 * abs(turn), 0, 40), cl(6 - 10.0 * vy + 0.06 * abs(turn), -4, 44)))
        return build(P, sec)
    return fn


# ============================================================================ clips
def groove():
    """pillar_dance_groove: hip circles, a spine wave from the pelvis to the hat, arms drawing big figure-8s"""
    ks = []
    def ph_(u): return u

    def keyset(u):
        return {}
    # continuous layer: handled through dense keys (8 per beat) so the wave is smooth
    ks = []
    n = NB * 8
    for i in range(n + 1):
        u = NB * i / n
        b = 0.5 - 0.5 * Cs(u)                          # beat bounce (0 on the beat)
        dip = max(0.0, S((u - 4.0) / 4.0 * 0.5)) ** 1.0 * 0.0
        deep = 0.5 - 0.5 * Cs((u - 4.0) / 4.0) if u >= 4.0 else 0.0
        w = u / 2.0                                    # one wave per 2 beats
        L = dict(
            hx=0.13 * S(u / 4.0), hy=-0.07 - 0.075 * b - 0.10 * (deep if u <= 6.0 else 0.0),
            hz=0.05 * S(u / 2.0 + 0.25),
            hr_z=14 * S(w), hr_y=26 * S(u / 4.0 + 0.25), hr_x=7 * S(w + 0.25),
            sp_x=11 * S(w - 0.08), sp_z=-8 * S(w), sp_y=-12 * S(u / 4.0 + 0.25),
            ch_x=15 * S(w - 0.2) - 4, ch_z=-9 * S(w), ch_y=-22 * S(u / 4.0 + 0.25),
            nk_x=9 * S(w - 0.34), nk_z=-6 * S(w - 0.15), nk_y=10 * S(u / 4.0 + 0.4),
            hd_x=10 * S(w - 0.46) - 3, hd_z=9 * S(w - 0.3), hd_y=16 * S(u / 4.0 + 0.45), hat=4 * S(w - 0.6),
            aL_th=105 + 48 * S(w + 0.0), aL_ph=15 + 55 * S(w + 0.25), aL_bd=35 + 28 * S(w + 0.5),
            aL_bx=0.3, aL_by=0.4, aL_bz=1.0, aL_fist=0.0,
            aR_th=105 + 48 * S(w + 0.5), aR_ph=15 + 55 * S(w + 0.75), aR_bd=35 + 28 * S(w + 0.0),
            aR_bx=0.3, aR_by=0.4, aR_bz=1.0, aR_fist=0.0,
            fL_dx=0.10 + 0.07 * S(u / 4.0), fR_dx=0.10 - 0.07 * S(u / 4.0),
            fL_lift=0.07 * max(0.0, S(u / 2.0)) ** 2, fR_lift=0.07 * max(0.0, -S(u / 2.0)) ** 2,
            fL_pitch=-18 * max(0.0, S(u / 2.0)) ** 2, fR_pitch=-18 * max(0.0, -S(u / 2.0)) ** 2,
            fL_yaw=22, fR_yaw=22,
        )
        ks.append((u, L, 'lin'))
    # the deep dip must close smoothly on the loop seam: ease it in/out instead (recompute hy)
    for i, (u, L, e) in enumerate(ks):
        b = 0.5 - 0.5 * Cs(u)
        d = np.exp(-((u - 5.0) / 0.9) ** 2)
        L['hy'] = -0.07 - 0.075 * b - 0.17 * d
        L['hx'] = 0.13 * S(u / 4.0)
    return loop_track(ks[:-1])


def disco():
    """pillar_dance_disco: travolta diagonals, hip hits, heel kicks, a spin on the last two beats"""
    pa = dict(  # beat 0: R arm points up-left, L hand on hip, hips pushed out
        hx=0.12, hy=-0.14, hr_z=-12, hr_y=18, sp_z=8, sp_y=-14, ch_z=10, ch_y=-22, ch_x=-6, nk_y=10, hd_z=10, hd_x=-10, hd_y=-14, hat=-10,
        aR_th=165, aR_ph=-20, aR_bd=6, aR_bz=0.0, aR_by=1.0, aR_bx=-0.2, aR_fist=0.8,
        aL_th=70, aL_ph=60, aL_bd=100, aL_bx=-1.0, aL_by=-0.2, aL_bz=0.3, aL_fist=0.7,
        fL_dx=0.12, fR_dx=0.05, fL_lift=0.0, fR_lift=0.0, fL_yaw=26, fR_yaw=10, fR_dz=0.04)
    pb = dict(  # R arm swings down across the body pointing to the floor, torso folds toward it
        hx=-0.10, hy=-0.20, hr_z=14, hr_y=-22, sp_z=-12, sp_y=18, ch_z=-14, ch_y=26, ch_x=12, nk_y=-10, hd_x=8, hd_y=18, hd_z=-12, hat=6,
        aR_th=118, aR_ph=75, aR_bd=4, aR_bx=0.0, aR_by=0.0, aR_bz=1.0, aR_fist=0.8,
        aL_th=70, aL_ph=60, aL_bd=100, aL_bx=-1.0, aL_by=-0.2, aL_bz=0.3, aL_fist=0.7,
        fL_dx=0.04, fR_dx=0.14, fL_lift=0.0, fR_lift=0.0, fL_yaw=14, fR_yaw=30, fR_dz=0.0)
    pc = dict(  # heel kick: free leg flicks out, both arms down-diagonal
        pa, hy=-0.10, hx=0.0, hr_z=0, hr_y=0, sp_y=0, ch_y=0, ch_z=0, hd_y=0, hd_z=0, hd_x=-4, hat=0,
        aR_th=60, aR_ph=30, aR_bd=45, aR_bx=0.0, aR_by=0.0, aR_bz=1.0, aR_fist=0.0,
        aL_th=60, aL_ph=30, aL_bd=45, aL_bx=0.0, aL_by=0.0, aL_bz=1.0, aL_fist=0.0,
        fR_lift=0.22, fR_dz=-0.30, fR_pitch=40, fR_kx=0.05, fR_ky=-1.0, fR_kz=0.2, fL_dx=0.09)
    A = [(0.0, pa, 'smooth'), (1.0, pa, 'smooth'), (1.5, pb, 'back'), (2.0, pb, 'smooth'), (3.0, pa, 'back'), (3.5, pc, 'smooth'), (4.0, pa, 'smooth')]
    ks = []
    for b, P, e in A:
        ks.append((b, P, e))
    for b, P, e in A[1:]:
        ks.append((b + 4.0, mirror(P), e))
    return loop_track(ks)


def vogue():
    """pillar_dance_vogue: hits on the beats - hand frames, duck walk, dip, hand-performance"""
    base = dict(hy=-0.05, hr_y=0, ch_x=-6, hd_x=-6, fL_yaw=24, fR_yaw=24, fL_dx=0.10, fR_dx=0.10)
    frame = dict(  # hands framing the face
        base, aL_th=120, aL_ph=75, aL_bd=125, aL_bx=-0.8, aL_by=0.8, aL_bz=0.5,
        aR_th=140, aR_ph=55, aR_bd=135, aR_bx=-0.8, aR_by=0.9, aR_bz=0.4, hd_y=-14, hd_z=8, hr_z=-10, hx=0.08, hat=-6)
    dip = dict(  # deep dip with one arm sweeping the floor, head thrown back
        hy=-0.36, hx=-0.1, hz=0.12, hr_x=18, hr_z=14, sp_x=20, sp_z=-16, ch_x=22, ch_z=-12, ch_y=22, nk_x=-26, hd_x=-30, hd_y=-10, hat=-26,
        aL_th=155, aL_ph=-40, aL_bd=10, aL_bx=0.0, aL_by=1.0, aL_bz=0.0, aR_th=45, aR_ph=55, aR_bd=15,
        fL_dx=0.20, fR_dx=0.34, fR_dz=-0.18, fR_yaw=48, fL_yaw=34, fR_roll=0)
    rect = dict(  # square the shoulders: R forearm up, L forearm across (robot-vogue box)
        base, ch_y=-30, hr_y=-12, hd_y=24, aR_th=90, aR_ph=10, aR_bd=95, aR_bx=0.0, aR_by=1.0, aR_bz=0.0,
        aL_th=70, aL_ph=60, aL_bd=100, aL_bx=-1.0, aL_by=0.0, aL_bz=0.2)
    walk = dict(  # duck walk: wide bent knees, one hip popped, hands tucked
        hy=-0.20, hr_z=16, hx=0.1, ch_z=-12, sp_x=8, hd_z=10, fL_dx=0.22, fR_dx=0.22, fL_yaw=44, fR_yaw=44, fL_lift=0.0, fR_lift=0.05,
        aL_th=80, aL_ph=35, aL_bd=100, aL_bx=-1.0, aL_by=0.0, aL_bz=0.3, aR_th=80, aR_ph=35, aR_bd=100, aR_bx=-1.0, aR_by=0.0, aR_bz=0.3)
    far = dict(  # one arm shoots up, other down - hard line
        base, hr_z=12, hx=-0.09, ch_z=-16, hd_z=-14, hd_x=-10, hat=-12,
        aL_th=175, aL_ph=0, aL_bd=2, aL_bx=0, aL_by=1.0, aL_bz=0, aR_th=40, aR_ph=-25, aR_bd=2, aR_bx=0, aR_by=-1.0, aR_bz=0)
    A = [(0.0, base, 'smooth'), (1.0, frame, 'snap'), (2.0, rect, 'snap'), (3.0, far, 'snap'),
         (4.0, mirror(frame), 'snap'), (5.0, walk, 'smooth'), (6.0, mirror(walk), 'smooth'), (7.0, dip, 'back')]
    return loop_track(A)


def hype():
    """pillar_dance_hype: jumps, fist pumps, a straight-leg high kick"""
    air = lambda a: dict(ry=a, fL_lift=a + 0.08, fR_lift=a + 0.10, fL_pitch=30, fR_pitch=30, fL_kx=0.4, fR_kx=0.4)
    down = dict(hy=-0.30, hr_x=6, sp_x=6, ch_x=6, nk_x=2, hd_x=-8, fL_dx=0.14, fR_dx=0.14, fL_yaw=30, fR_yaw=30,
                aL_th=30, aL_ph=-30, aL_bd=35, aL_bx=0, aL_by=0, aL_bz=1, aL_fist=1, aR_th=30, aR_ph=-30, aR_bd=35, aR_bx=0, aR_by=0, aR_bz=1, aR_fist=1)
    up = dict(down, hy=0.0, ry=0.20, hr_x=-6, sp_x=-10, ch_x=-18, nk_x=-10, hd_x=-16, hat=-18,
              aL_th=172, aL_ph=20, aL_bd=6, aL_bx=0, aL_by=1, aL_bz=0, aR_th=172, aR_ph=20, aR_bd=6, aR_bx=0, aR_by=1, aR_bz=0,
              fL_lift=0.28, fR_lift=0.32, fL_pitch=35, fR_pitch=35, fL_kx=0.45, fR_kx=0.45, fL_dx=0.10, fR_dx=0.10)
    punchL = dict(hy=-0.14, hr_y=-18, ch_y=-26, sp_y=-10, hd_y=-20, hr_z=8, hx=0.06,
                  aL_th=172, aL_ph=10, aL_bd=3, aL_bx=0, aL_by=1, aL_bz=0, aL_fist=1,
                  aR_th=100, aR_ph=82, aR_bd=120, aR_bx=-0.6, aR_by=0.0, aR_bz=0.2, aR_fist=1, fL_dx=0.16, fR_dx=0.16)
    kick = dict(hy=-0.04, hx=0.10, hr_z=-12, hr_x=-6, sp_x=-6, ch_z=14, ch_x=-8, sp_z=10, hd_z=12, hd_x=-8, hat=-12,
                aL_th=95, aL_ph=-10, aL_bd=3, aL_bx=0, aL_by=1, aL_bz=0, aR_th=150, aR_ph=5, aR_bd=3, aR_bx=0, aR_by=1, aR_bz=0,
                fR_dx=-0.02, fR_dz=0.0, fL_dx=0.04, fL_lift=0.70, fL_dz=0.56, fL_pitch=-35, fL_kx=0.0, fL_ky=0.0, fL_kz=1.0, fL_yaw=0)
    A = [(0.0, down, 'smooth'), (0.5, down, 'smooth'), (1.0, up, 'out'), (1.5, down, 'in'), (2.0, up, 'out'), (2.5, down, 'in'),
         (3.0, punchL, 'back'), (3.5, mirror(punchL), 'back'), (4.0, punchL, 'back'), (4.5, mirror(punchL), 'back'),
         (5.0, down, 'smooth'), (5.5, down, 'smooth'), (6.0, mirror(kick), 'out'), (6.5, mirror(kick), 'smooth'),
         (7.0, down, 'in'), (7.5, down, 'smooth')]
    return loop_track(A)


def spin():
    """pillar_dance_spin: pirouette on one foot (free leg in arabesque), snap into side splits, bounce back up"""
    stand = dict(hy=-0.04, hr_z=0, ch_x=-4, hd_x=-6, fL_dx=0.08, fR_dx=0.08, fL_yaw=18, fR_yaw=18,
                 aL_th=95, aL_ph=-10, aL_bd=18, aL_bx=0, aL_by=1.0, aL_bz=0.3, aR_th=95, aR_ph=-10, aR_bd=18, aR_bx=0, aR_by=1.0, aR_bz=0.3)
    prep = dict(stand, hy=-0.22, ch_x=14, sp_x=12, hd_x=0, yaw=-20, hr_y=-14, ch_y=-10, fL_dx=0.12, fR_dx=0.12, hat=6,
                aL_th=60, aL_ph=60, aL_bd=70, aL_bx=-1.0, aL_by=0.0, aL_bz=0.6, aR_th=105, aR_ph=-25, aR_bd=10, aR_bx=0, aR_by=1, aR_bz=0)
    # on the left foot, right leg extended behind in arabesque, arms in a wide T
    pirou = dict(stand, hy=-0.02, hr_x=10, sp_x=10, ch_x=14, nk_x=-10, hd_x=-16, hat=-14,
                 aL_th=100, aL_ph=-5, aL_bd=4, aL_bx=0, aL_by=1, aL_bz=0, aR_th=100, aR_ph=-5, aR_bd=4, aR_bx=0, aR_by=1, aR_bz=0,
                 fL_dx=-0.12, fL_yaw=0, fR_dx=-0.30, fR_dz=-0.62, fR_lift=0.55, fR_pitch=60, fR_kx=0, fR_ky=0, fR_kz=0.4, fR_yaw=0, fL_lift=0.0)
    pirou2 = dict(pirou, yaw=-360, ch_x=6, sp_x=2, hat=-6)
    gather = dict(stand, yaw=-360, hy=-0.30, ch_x=18, sp_x=14, hd_x=-4, fL_dx=0.20, fR_dx=0.20, fL_yaw=40, fR_yaw=40,
                  aL_th=40, aL_ph=40, aL_bd=60, aL_bx=-1.0, aL_by=0.0, aL_bz=0.6, aR_th=40, aR_ph=40, aR_bd=60, aR_bx=-1.0, aR_by=0, aR_bz=0.6)
    split = dict(gather, yaw=-360, hy=-0.80, hr_x=0, sp_x=-6, ch_x=-10, nk_x=-8, hd_x=-14, hat=-18,
                 aL_th=170, aL_ph=25, aL_bd=3, aL_bx=0, aL_by=1, aL_bz=0, aR_th=170, aR_ph=25, aR_bd=3, aR_bx=0, aR_by=1, aR_bz=0,
                 fL_dx=0.82, fR_dx=0.82, fL_yaw=88, fR_yaw=88, fL_pitch=-10, fR_pitch=-10, fL_kx=0.0, fR_kx=0.0, fL_ky=1.0, fR_ky=1.0, fL_kz=0.0, fR_kz=0.0)
    pop = dict(stand, yaw=-360, hy=-0.08, ry=0.22, ch_x=-12, hd_x=-16, hat=-20, fL_lift=0.30, fR_lift=0.30, fL_pitch=30, fR_pitch=30,
               aL_th=172, aL_ph=20, aL_bd=3, aL_bx=0, aL_by=1, aL_bz=0, aR_th=172, aR_ph=20, aR_bd=3, aR_bx=0, aR_by=1, aR_bz=0)
    end = dict(stand, yaw=-360, hy=-0.18, ch_x=10, hd_x=-6, fL_dx=0.18, fR_dx=0.18, fL_yaw=34, fR_yaw=34)
    A = [(0.0, stand, 'smooth'), (0.8, prep, 'smooth'), (1.0, pirou, 'back'), (3.0, pirou2, 'smooth'), (3.6, gather, 'smooth'),
         (4.4, split, 'in'), (5.4, split, 'smooth'), (6.2, pop, 'out'), (6.7, end, 'in'), (7.4, end, 'smooth'), (8.0, stand, 'smooth')]
    # yaw winds -360 -> must be seamless: the seam pose has yaw = -360 == 0 (equal poses), so wrap the final keys
    t = PTrack(A)
    t.ks[-1][1]['yaw'] = -360.0
    return t


# ============================================================================ reworked gesture clips (same names/roles as before)
HIP = dict(aL_th=58, aL_ph=-35, aL_bd=105, aL_bx=-1.0, aL_by=-0.1, aL_bz=0.45)        # L hand on hip
HIPR = mirror(HIP)


def point():
    """pillar_point (loop, 4 beats): showman 'YOU!' - hips swivel, arm winds up overhead and snaps down at the camera"""
    wind = dict(HIP, hx=0.13, hy=-0.12, hr_z=-15, hr_y=20, sp_z=9, sp_y=-12, ch_z=10, ch_y=-26, ch_x=-8, nk_y=10, hd_z=9, hd_x=-8, hd_y=-14, hat=-12,
                aR_th=172, aR_ph=-35, aR_bd=8, aR_bx=0, aR_by=1, aR_bz=0, aR_fist=2.0, fL_dx=0.12, fR_dx=0.06, fL_yaw=26, fR_yaw=10)
    hit = dict(wind, hy=-0.24, hr_y=-6, sp_y=0, ch_y=-4, ch_x=16, nk_y=0, hd_x=10, hd_y=0, hd_z=0, hat=8,
               aR_th=98, aR_ph=84, aR_bd=3, aR_bx=0, aR_by=0, aR_bz=1)
    hold = dict(hit, hy=-0.15, ch_x=8, hd_x=2, aR_th=92, aR_ph=80)
    low = dict(hit, hy=-0.30, ch_x=22, hd_x=14, aR_th=64, aR_ph=70, hr_z=-6, hx=0.04)
    sw = dict(HIP, hx=-0.13, hy=-0.12, hr_z=15, hr_y=-20, sp_z=-9, sp_y=12, ch_z=-10, ch_y=26, ch_x=-6, nk_y=-10, hd_z=-9, hd_x=-8, hd_y=14, hat=-12,
              aR_th=150, aR_ph=15, aR_bd=60, aR_bx=0, aR_by=1, aR_bz=0.3, aR_fist=0.0, fL_dx=0.06, fR_dx=0.12, fL_yaw=10, fR_yaw=26)
    hit2 = dict(sw, hy=-0.22, hr_y=8, ch_y=6, ch_x=14, nk_y=0, hd_x=10, hd_y=-4, hd_z=0, hat=8, aR_th=100, aR_ph=70, aR_bd=3, aR_fist=2.0, hx=-0.06)
    return loop_track([(0.0, wind, 'smooth'), (0.5, hit, 'snap'), (1.0, hold, 'smooth'), (1.5, low, 'out'), (2.0, sw, 'smooth'),
                       (2.5, hit2, 'snap'), (3.2, hold, 'smooth'), (3.6, wind, 'smooth')], nb=4)


def beckon():
    """pillar_beckon (loop, 4 beats): arms sweep wide ('look at me') then both hands pull 'come here' with a chest roll and a dip"""
    wide = dict(hy=-0.05, hx=0.08, hr_z=8, hr_y=10, sp_x=-6, ch_x=-14, ch_z=-6, nk_x=-6, hd_x=-14, hd_z=6, hd_y=8, hat=-16,
                aL_th=108, aL_ph=-8, aL_bd=8, aL_bx=0, aL_by=1, aL_bz=0.3, aR_th=108, aR_ph=-8, aR_bd=8, aR_bx=0, aR_by=1, aR_bz=0.3,
                fL_dx=0.12, fR_dx=0.12, fL_yaw=22, fR_yaw=22)
    pull = dict(hy=-0.24, hx=-0.05, hr_z=-6, hr_x=8, sp_x=12, ch_x=18, nk_x=8, hd_x=8, hat=6,
                aL_th=88, aL_ph=82, aL_bd=118, aL_bx=-0.3, aL_by=0.6, aL_bz=0.2, aL_fist=1.0,
                aR_th=88, aR_ph=82, aR_bd=118, aR_bx=-0.3, aR_by=0.6, aR_bz=0.2, aR_fist=1.0, fL_dx=0.15, fR_dx=0.15, fL_yaw=26, fR_yaw=26)
    reach = dict(pull, aL_bd=22, aL_fist=0.0, aR_bd=22, aR_fist=0.0, hy=-0.10, ch_x=4, hd_x=0)
    one_a = dict(HIP, hx=-0.10, hy=-0.12, hr_z=10, hr_y=-14, ch_y=16, ch_z=-8, ch_x=2, hd_z=-9, hd_y=14, hd_x=2, hat=-4,
                 aR_th=100, aR_ph=78, aR_bd=20, aR_bx=0, aR_by=0.8, aR_bz=0.3, aR_fist=1.0, fL_dx=0.04, fR_dx=0.14)
    one_b = dict(one_a, aR_bd=120, hy=-0.20, ch_x=12)
    roll = dict(hy=-0.30, hz=0.05, hr_x=14, sp_x=-10, ch_x=-18, nk_x=-6, hd_x=-20, hat=-24,
                aL_th=150, aL_ph=40, aL_bd=40, aL_bx=0, aL_by=1, aL_bz=0.2, aR_th=150, aR_ph=40, aR_bd=40, aR_bx=0, aR_by=1, aR_bz=0.2,
                fL_dx=0.20, fR_dx=0.20, fL_yaw=34, fR_yaw=34)
    return loop_track([(0.0, wide, 'smooth'), (0.4, pull, 'back'), (0.7, reach, 'out'), (1.0, pull, 'snap'), (1.5, wide, 'back'),
                       (2.0, one_a, 'smooth'), (2.3, one_b, 'snap'), (2.6, one_a, 'out'), (2.9, one_b, 'snap'),
                       (3.4, roll, 'smooth'), (3.7, wide, 'back')], nb=4)


def clap_sing():
    """pillar_clap_sing (loop, 4 beats): diva number - one hand to the mouth, the other sweeping big arcs, head thrown back, hips grooving"""
    A = dict(hx=0.10, hy=-0.10, hr_z=-12, hr_y=14, sp_z=8, ch_z=8, ch_x=-12, ch_y=-14, nk_x=-10, hd_x=-20, hd_z=10, hd_y=-10, hat=-18,
             aL_th=138, aL_ph=72, aL_bd=128, aL_bx=0.0, aL_by=0.9, aL_bz=0.4, aL_fist=0.6,
             aR_th=128, aR_ph=-10, aR_bd=12, aR_bx=0, aR_by=1, aR_bz=0.2, fL_dx=0.12, fR_dx=0.08, fL_yaw=24, fR_yaw=14)
    B = dict(A, hx=-0.02, hy=-0.20, hr_z=-2, hr_y=0, ch_x=-4, ch_y=0, ch_z=0, hd_x=-8, hd_z=0, hd_y=0, hat=-6,
             aR_th=172, aR_ph=30, aR_bd=5)
    Cc = dict(A, hx=-0.12, hy=-0.10, hr_z=12, hr_y=-14, sp_z=-8, ch_z=-8, ch_y=14, hd_z=-10, hd_y=10,
              aR_th=96, aR_ph=70, aR_bd=18, aR_fist=0.0, fL_dx=0.08, fR_dx=0.12, fL_yaw=14, fR_yaw=24)
    D = dict(Cc, hx=0.0, hy=-0.22, hr_z=0, hr_y=0, ch_x=-18, ch_z=0, ch_y=0, hd_x=-28, hd_z=0, hd_y=0, hat=-26,
             aL_th=168, aL_ph=10, aL_bd=6, aL_bx=0, aL_by=1, aL_bz=0, aL_fist=0, aR_th=168, aR_ph=10, aR_bd=6)
    return loop_track([(0.0, A, 'smooth'), (1.0, B, 'out'), (2.0, Cc, 'smooth'), (3.0, D, 'back'), (3.6, A, 'smooth')], nb=4)


def cast():
    """pillar_cast (1.0 s one-shot, thrust lands at 0.42 s): coil back with arms swept wide, lunge forward with both hands"""
    ready = dict(hy=-0.04, ch_x=-3, fL_dx=0.05, fR_dx=0.05, fL_dz=0.04, fR_dz=-0.04, fL_yaw=10, fR_yaw=14)
    coil1 = dict(ready, hy=-0.18, hz=-0.05, hr_y=26, sp_y=12, ch_y=34, ch_x=-12, ch_z=-6, hd_y=-30, hd_x=-6, hat=-14,
                 aL_th=60, aL_ph=-30, aL_bd=40, aL_bx=0, aL_by=0, aL_bz=1, aR_th=125, aR_ph=-55, aR_bd=14, aR_bx=0, aR_by=1, aR_bz=0,
                 fL_dx=0.12, fR_dx=0.12, fL_dz=0.04, fR_dz=-0.16)
    coil2 = dict(coil1, hy=-0.28, hz=-0.10, hr_y=34, ch_y=42, ch_x=-16, aR_th=95, aR_ph=-80, aL_th=82, aL_ph=-75, aL_bd=14, hat=-20,
                 fL_dx=0.16, fR_dx=0.16, fR_dz=-0.26)
    thrust = dict(hy=-0.20, hz=0.18, hr_y=-6, sp_y=-4, sp_x=8, ch_y=-4, ch_x=18, ch_z=0, nk_x=-14, hd_y=0, hd_x=-16, hat=-24,
                  aL_th=94, aL_ph=88, aL_bd=3, aL_bx=0, aL_by=0, aL_bz=1, aR_th=94, aR_ph=88, aR_bd=3, aR_bx=0, aR_by=0, aR_bz=1,
                  fL_dx=0.10, fR_dx=0.14, fL_dz=0.32, fR_dz=-0.30, fL_yaw=8, fR_yaw=24)
    hold = dict(thrust, hy=-0.18, ch_x=15, aL_th=100, aR_th=100)
    easy = dict(ready, hy=-0.10, ch_x=10, hd_x=-4, aL_th=40, aL_ph=40, aL_bd=40, aL_bx=0, aL_by=0, aL_bz=1, aR_th=40, aR_ph=40, aR_bd=40, aR_bx=0, aR_by=0, aR_bz=1,
                fL_dz=0.10, fR_dz=-0.10)
    return PTrack([(0.0, ready, 'smooth'), (0.16, coil1, 'out'), (0.30, coil2, 'smooth'), (0.42, thrust, 'back'), (0.50, hold, 'out'),
                   (0.70, hold, 'smooth'), (0.86, easy, 'smooth'), (1.0, ready, 'out')])


def throw():
    """pillar_throw (1.3 s one-shot, release at 0.60 s): pitcher's high knee, stride, overhead heave, full follow-through"""
    ready = dict(hy=-0.05, ch_x=4, fL_dx=0.05, fR_dx=0.06, fL_dz=0.10, fR_dz=-0.16, fL_yaw=8, fR_yaw=14,
                 aL_th=55, aL_ph=60, aL_bd=60, aL_bx=0, aL_by=0, aL_bz=1, aR_th=55, aR_ph=60, aR_bd=60, aR_bx=0, aR_by=0, aR_bz=1)
    knee = dict(ready, hy=-0.10, hr_y=22, sp_y=14, ch_y=30, ch_x=-8, ch_z=-8, hd_y=-24, hd_x=-6, hat=-14,
                aL_th=95, aL_ph=60, aL_bd=14, aL_bx=0, aL_by=1, aL_bz=0, aR_th=62, aR_ph=-70, aR_bd=45, aR_bx=0, aR_by=0, aR_bz=1,
                fL_lift=0.34, fL_dz=0.34, fL_kx=0.0, fL_ky=0.0, fL_kz=1.0, fL_pitch=25, fR_dx=0.02, fR_dz=-0.10)
    cock = dict(knee, hy=-0.14, hr_y=30, ch_y=40, ch_x=-14, aR_th=150, aR_ph=-82, aR_bd=75, aR_bx=0, aR_by=0.3, aR_bz=0.9, aL_th=100, aL_ph=70, hat=-20)
    stride = dict(cock, hy=-0.30, hz=0.20, hr_y=14, ch_y=16, ch_x=0, aR_th=160, aR_ph=-80, fL_lift=0.0, fL_dz=0.56, fL_pitch=0, fR_dz=-0.24, fL_dx=0.12, fR_dx=0.12, fL_kx=0.2, fL_kz=1)
    rel = dict(stride, hy=-0.28, hz=0.28, hr_y=-24, sp_y=-8, ch_y=-30, ch_x=36, nk_x=-18, hd_x=-20, hd_y=14, hat=-22,
               aR_th=168, aR_ph=82, aR_bd=4, aR_bx=0, aR_by=1, aR_bz=0, aL_th=50, aL_ph=40, aL_bd=40, aL_bx=0, aL_by=0, aL_bz=1)
    foll = dict(rel, hy=-0.34, ch_x=40, hr_y=-30, ch_y=-40, aR_th=46, aR_ph=30, aR_bd=30, aR_bx=0, aR_by=0, aR_bz=1, hat=10, fR_lift=0.10, fR_pitch=40)
    rec = dict(ready, hy=-0.14, ch_x=12, hd_x=0)
    return PTrack([(0.0, ready, 'smooth'), (0.20, knee, 'out'), (0.36, cock, 'smooth'), (0.47, stride, 'back'), (0.60, rel, 'in'),
                   (0.76, foll, 'out'), (0.96, rec, 'smooth'), (1.14, rec, 'smooth'), (1.30, ready, 'smooth')])


def stagger():
    """pillar_stagger (1.0 s one-shot): cartoon recoil - arms windmill, back arches, knees buckle, then an angry hunch"""
    ready = dict(hy=-0.04, ch_x=-3, fL_dx=0.05, fR_dx=0.05, fL_yaw=10, fR_yaw=14)
    imp = dict(ready, hy=-0.08, hz=-0.16, hr_x=-12, sp_x=-14, ch_x=-30, nk_x=-14, hd_x=-26, hat=-26,
               aL_th=150, aL_ph=-20, aL_bd=14, aL_bx=0, aL_by=1, aL_bz=0, aR_th=125, aR_ph=-50, aR_bd=20, aR_bx=0, aR_by=1, aR_bz=0,
               fL_dz=-0.10, fR_dz=-0.20, fL_lift=0.10, fL_pitch=20, fL_dx=0.10, fR_dx=0.12)
    rec = dict(imp, hy=-0.26, hz=-0.08, hr_y=24, sp_y=10, ch_y=34, ch_x=-18, hd_y=-20, hat=-10,
               aL_th=170, aL_ph=30, aL_bd=20, aR_th=52, aR_ph=20, aR_bd=40, aR_bx=0, aR_by=0, aR_bz=1, fL_lift=0.0, fL_dx=0.16, fR_dx=0.16, fL_dz=0.0, fR_dz=-0.10)
    twist = dict(rec, hr_y=-26, sp_y=-10, ch_y=-34, hd_y=20, hz=0.0, hy=-0.28, ch_x=8, hat=6,
                 aR_th=165, aR_ph=30, aL_th=50, aL_ph=20, aL_bd=40, aL_bx=0, aL_by=0, aL_bz=1)
    dip = dict(twist, hr_y=-6, sp_y=0, ch_y=-6, hd_y=0, hy=-0.34, ch_x=30, sp_x=14, hd_x=6, hat=10,
               aL_th=60, aL_ph=50, aL_bd=50, aR_th=60, aR_ph=50, aR_bd=50, aR_bx=0, aR_by=0, aR_bz=1)
    hunch = dict(dip, hy=-0.22, ch_x=26, hd_x=14, hat=-4, aL_th=40, aR_th=40)
    settle = dict(ready, hy=-0.14, ch_x=14, hd_x=8, aL_th=30, aL_ph=30, aL_bd=40, aL_bx=0, aL_by=0, aL_bz=1, aR_th=30, aR_ph=30, aR_bd=40, aR_bx=0, aR_by=0, aR_bz=1)
    return PTrack([(0.0, ready, 'smooth'), (0.07, imp, 'snap'), (0.20, rec, 'out'), (0.38, twist, 'smooth'), (0.54, dip, 'smooth'),
                   (0.68, hunch, 'back'), (0.82, hunch, 'smooth'), (1.0, settle, 'smooth')])


# ============================================================================ registration
LOOP4 = int(round(4 * BEAT * 30)) / 30.0          # 1.8 s = 4 beats
def register_dance(CL):
    """append the new dance clips, replacing same-named gesture clips of the older clips.py"""
    new = [("pillar_dance_groove", DUR, clip_fn(groove())), ("pillar_dance_disco", DUR, clip_fn(disco())),
           ("pillar_dance_vogue", DUR, clip_fn(vogue())), ("pillar_dance_hype", DUR, clip_fn(hype())),
           ("pillar_dance_spin", DUR, clip_fn(spin())),
           ("pillar_point", LOOP4, clip_fn(point(), LOOP4, 4)), ("pillar_beckon", LOOP4, clip_fn(beckon(), LOOP4, 4)),
           ("pillar_clap_sing", LOOP4, clip_fn(clap_sing(), LOOP4, 4)),
           ("pillar_cast", 1.0, clip_fn(cast(), 1.0, 1.0)), ("pillar_throw", 1.3, clip_fn(throw(), 1.3, 1.3)),
           ("pillar_stagger", 1.0, clip_fn(stagger(), 1.0, 1.0))]
    names = {n for n, _, _ in new}
    CL[:] = [c for c in CL if c[0] not in names] + new

"""The eight Pillar of Jeff clips, authored as pose functions over time (t in seconds).

Character axes: +X = Jeff's left, +Y = up, +Z = Jeff's front (toward the viewer below the pillar).
Each clip is a function t -> pose (see anims.py); CLIPS lists (name, duration, fn).
Legs are always solved AFTER pose interpolation (Studio.legs) so boots stay planted on the floor.
"""
import numpy as np
from glb_io import *
from anims import *

CLIPS = []
ST = None      # Studio
RIG = None
SRC = None     # existing clips by name


def register(rig, clips):
    global ST, RIG, SRC
    RIG = rig; SRC = clips; ST = Studio(rig)
    CLIPS.clear()
    CLIPS.extend([
        ("pillar_point", 2.4, pillar_point),
        ("pillar_beckon", 2.0, pillar_beckon),
        ("pillar_clap_sing", 2.0, pillar_clap_sing),
        ("pillar_cast", 1.0, pillar_cast),
        ("pillar_throw", 1.3, pillar_throw),
        ("pillar_stagger", 1.0, pillar_stagger),
        ("pillar_defeat", 3.5, pillar_defeat),
        ("pillar_shit", 2.8, pillar_shit),
    ])
    # rev 2 (2026-12-21): the big-range dance set + reworked gesture clips replace the same-named stiff ones above
    import dance
    dance.register_dance(CLIPS)


# ============================================================================ shared helpers
def torso(p, spine=None, chest=None, neck=None, head=None):
    for bone, M in (('spine', spine), ('chest', chest), ('neck', neck), ('head', head)):
        if M is not None:
            p = erot(p, bone, M)
    return p


def hat_cape(p, hat=None, cape=(0, 0, 0)):
    if hat is not None:
        p = erot(p, 'hat', hat)
    for i, a in enumerate(cape):
        if a:
            p = erot(p, 'cape.%d' % i, rx(a))
    return p


def index_point(st, p, side, hand_delta, strength=1.0):
    """straighten the index finger along the hand (hand_delta = 3x3 world/chest-frame delta or a direction vector)"""
    R = st.rig; ad = st.ad[side]
    hand_delta = np.asarray(hand_delta, float)
    if hand_delta.shape == (3,):
        hand_delta = short_arc(ad['d0h'], unit(hand_delta))
    ks = ['index.1.' + side, 'index.2.' + side, 'index.3.' + side]
    dirs = [unit(R.P0[R.ki(b)] - R.P0[R.ki(a)]) for a, b in (('index.1.' + side, 'index.2.' + side),
                                                             ('index.2.' + side, 'index.3.' + side),
                                                             ('index.3.' + side, 'index.2.' + side))]
    tgt = hand_delta @ ad['d0h']
    q = clone(p); parentD = hand_delta
    for k, dr in zip(ks, dirs):
        D = short_arc(dr, tgt)
        E = mat_slerp(I3, parentD.T @ D, strength)
        q['E'][k] = E
        parentD = D
    return q


def curl_fingers(st, p, side, curl=1.0):
    """curl the four fingers toward the palm (curl 0..1)"""
    q = clone(p)
    ax = unit((0.0, -1.0, 0.9 * curl))
    for fn in ('index', 'middle', 'ring', 'pinky'):
        for seg in ('1', '2', '3'):
            q['E']['%s.%s.%s' % (fn, seg, side)] = short_arc(st.DOWN, ax)
    return q


def foot_path(t, pts, side, dx0=0.12, kout=0.35):
    """piecewise smooth ankle path.  pts = [(time, dx, dz, y, pitch, yaw, knee_y, knee_z), ...]
    ankle world pos = (side*dx0 + dx, y, dz); foot rot = ry(yaw) @ rx(pitch); knee pole = (side*kout, knee_y, knee_z)"""
    if t <= pts[0][0]:
        a = b = pts[0]; u = 0.0
    elif t >= pts[-1][0]:
        a = b = pts[-1]; u = 0.0
    else:
        for i in range(len(pts) - 1):
            if pts[i][0] <= t <= pts[i + 1][0]:
                a, b = pts[i], pts[i + 1]
                u = (t - a[0]) / (b[0] - a[0])
                u = u * u * (3 - 2 * u)
                break
    v = [a[k] * (1 - u) + b[k] * u for k in range(1, len(a))]
    dx, dz, y, pitch, yaw, ky, kz = v
    s = 1.0 if side == 'L' else -1.0
    return {'pos': np.array([s * dx0 + dx, y, dz]), 'rot': ry(yaw) @ rx(pitch), 'knee': (s * kout, ky, kz)}


def turn_foot(st, side, body_yaw=0.0, dx=0.0, dz=0.0, yaw=0.0, pitch=0.0, roll=0.0, lift=0.0, kout=0.35, ky=0.0, kz=1.0):
    """foot spec for a body whose Root is yawed by body_yaw degrees (targets rotate with the body)"""
    R = ry(body_yaw)
    A0 = st.ld[side]['A0']
    pos = R @ (A0 + np.array([dx, 0.0, dz]))
    pos[1] = 0.14 + lift
    rot = R @ ry(yaw) @ rx(pitch) @ rz(roll)
    knee = R @ np.array([(kout if side == 'L' else -kout), ky, kz])
    return {'pos': pos, 'rot': rot, 'knee': knee}


def ground_lift(p, target=0.0):
    """raise the whole character (root offset) if any skinned part is below the floor"""
    lo, hi = RIG.skin_bounds(p)
    if lo[1] < target:
        return shift(p, root=(0.0, target - lo[1], 0.0))
    return p


def ready_pose(chest_rx=-3.0):
    p = blank()
    p = torso(p, chest=rx(chest_rx))
    return p


STANCE_L = lambda p, dx=0.05, dz=0.02, yaw=10: ST.foot(p, 'L', dx=dx, dz=dz, yaw=yaw)
STANCE_R = lambda p, dx=-0.05, dz=-0.01, yaw=-10: ST.foot(p, 'R', dx=dx, dz=dz, yaw=yaw)


# ============================================================================ 1. pillar_point (2.4 s loop)
def _point_pose(hip_x=0.065, hip_y=-0.025, hip_roll=9.0, spine=(3, -5, 0), chest=(4, -4, -4), neck=(2, 2, 0),
                head=(4, 3, 3), hat=-8.0, cape=(10, 7, 8)):
    """upright base: weight on one hip, torso loose.  tuples = (rx, rz, ry) degrees -> rx @ rz @ ry"""
    p = blank()
    p = erot(p, 'hips', rz(hip_roll))
    p = shift(p, hips=(hip_x, hip_y, 0.0))
    p = torso(p, spine=rx(spine[0]) @ rz(spine[1]) @ ry(spine[2]),
              chest=rx(chest[0]) @ rz(chest[1]) @ ry(chest[2]),
              neck=rx(neck[0]) @ ry(neck[1]) @ rz(neck[2]),
              head=rx(head[0]) @ ry(head[1]) @ rz(head[2]))
    p = hat_cape(p, hat=rx(hat), cape=cape)
    return p


def _lhand_hip(p, dy=0.0, dx=0.0, dz=0.0):
    """left hand on hip (elbow out to the left)"""
    tgt = (0.30 + dx, 1.045 + dy, 0.045 + dz)
    dhand = short_arc(ST.ad['L']['d0h'], unit((-0.45, -0.72, 0.42)))
    p = ST.arm(p, 'L', target=tgt, pole=(0.95, -0.15, -0.55), hand=dhand)
    return p


def _rarm_up(p, out=1.0):
    """right arm cocked up beside the head, index finger up"""
    du = unit((-0.78, 0.30 + 0.10 * out, 0.22))
    df = unit((0.28, 0.93, 0.24))
    dh = unit((0.12, 0.97, 0.20))
    p = ST.arm(p, 'R', dir_u=du, dir_f=df, hand=dh)
    p = index_point(ST, p, 'R', dh, 1.0)
    return p


def _rarm_point(p, low=1.0, lean=1.0, side=0.0, curl=0.0):
    """right arm thrust forward-down-out at the viewer (chest frame)"""
    du = unit((-0.50 - 0.06 * side, -0.24 - 0.14 * low, 0.84 - 0.02 * low))
    df = unit((-0.36 - 0.04 * side, -0.42 - 0.16 * low, 0.84 - 0.02 * low))
    dh = unit((-0.24, -0.54 - 0.14 * low, 0.80))
    p = ST.arm(p, 'R', dir_u=du, dir_f=df, hand=dh)
    p = index_point(ST, p, 'R', dh, 1.0 - curl)
    return p


def _rarm_mid(p, k=0.5):
    """half-retracted: elbow bent, hand in front of chest"""
    du = unit((-0.55, -0.25, 0.45))
    df = unit((0.30, 0.35, 0.65 + 0.2 * k))
    dh = unit((0.10, 0.20, 0.95))
    p = ST.arm(p, 'R', dir_u=du, dir_f=df, hand=dh)
    p = index_point(ST, p, 'R', dh, 1.0)
    return p


def pillar_point(t):
    T = 2.4
    # UP: cocked, weight on left hip, left hand on hip, finger raised
    up = _lhand_hip(_rarm_up(_point_pose()))
    # UP2: anticipation - rises, pulls arm back/up more, chin lifts
    up2 = _lhand_hip(_rarm_up(_point_pose(hip_x=0.07, hip_y=-0.012, hip_roll=8, spine=(-2, -5, 0), chest=(-2, -4, -3),
                                         neck=(-3, 2, 0), head=(-4, 2, 2), hat=-14, cape=(6, 5, 5)), out=1.2))

    def hit(low, lean, hip_y=-0.05, hip_x=0.06, arm_curl=0.0):
        p = _point_pose(hip_x=hip_x, hip_y=hip_y, hip_roll=8, spine=(3 + 5 * lean, -4, 2), chest=(4 + 6 * lean, -2, 8 + 10 * low),
                        neck=(1 + 1 * lean, -4, 0), head=(3 + 3 * lean, -6, -3), hat=-4 + 4 * lean,
                        cape=(10 + 6 * lean, 8 + 5 * lean, 8 + 5 * lean))
        p = _lhand_hip(p, dy=-0.01 * lean, dz=0.02)
        p = _rarm_point(p, low, lean, curl=arm_curl)
        return p
    hit1_over = hit(0.95, 1.05, hip_y=-0.065)
    hit1 = hit(0.80, 0.85, hip_y=-0.050)
    hit1b = hit(0.88, 0.92, hip_y=-0.072)
    ret1 = _lhand_hip(_rarm_mid(_point_pose(hip_x=0.055, hip_y=-0.020, hip_roll=7, spine=(0, -4, 0), chest=(-1, -3, 2),
                                            neck=(-3, 2, 0), head=(-5, 2, -1), hat=-12, cape=(6, 5, 6))))
    # second point: lower, bigger lean, torso yawed so the right shoulder drives forward
    hit2_over = hit(1.25, 1.30, hip_y=-0.085)
    hit2 = hit(1.10, 1.10, hip_y=-0.070)
    hit2b = hit(1.22, 1.22, hip_y=-0.095)
    # release after 2nd: arm sweeps back up, hips swing to the right hip (bounce and reset)
    up_r = _lhand_hip(_rarm_up(_point_pose(hip_x=-0.035, hip_y=-0.022, hip_roll=-8, spine=(0, 5, 0), chest=(-2, 4, -7),
                                          neck=(-2, -2, 0), head=(-3, -3, -2), hat=-13, cape=(7, 5, 5)), out=1.1),
                      dx=-0.09, dy=-0.02)
    up_r2 = _lhand_hip(_rarm_up(_point_pose(hip_x=-0.02, hip_y=-0.020, hip_roll=-4, spine=(1, 2, 0), chest=(0, 1, -6),
                                           neck=(0, 0, 0), head=(0, -1, -1), hat=-10, cape=(8, 6, 6))), dx=-0.055, dy=-0.015)

    tr = Track([
        (0.00, up, 'smooth'),
        (0.20, up2, 'smooth'),
        (0.36, hit1_over, 'back'),
        (0.45, hit1, 'out'),
        (0.66, hit1b, 'smooth'),
        (0.88, ret1, 'smooth'),
        (1.06, up, 'out'),
        (1.22, up2, 'smooth'),
        (1.40, hit2_over, 'back'),
        (1.50, hit2, 'out'),
        (1.74, hit2b, 'smooth'),
        (1.98, up_r, 'out'),
        (2.14, up_r2, 'smooth'),
        (2.28, pose_lerp(up_r2, up, 0.75), 'smooth'),
        (2.40, up, 'smooth'),
    ])
    p = tr.at(t)
    # legs re-solved after interpolation so the boots stay planted on the floor
    p = ST.legs(p, ST.foot(p, 'L', dx=0.07, dz=0.03, yaw=15), ST.foot(p, 'R', dx=-0.05, dz=-0.02, yaw=-16))
    # secondary: cape tip lags / flutters, hat wobbles a touch
    ph = 2 * np.pi * t / T
    p = erot(p, 'cape.1', rx(2.2 * np.sin(2 * ph + 0.7)))
    p = erot(p, 'cape.2', rx(3.2 * np.sin(2 * ph + 1.3)))
    p = erot(p, 'hat', rx(1.4 * np.sin(3 * ph + 0.4)))
    return p


# ============================================================================ 2. pillar_beckon (2.0 s loop)
def pillar_beckon(t):
    def base(hip_x=0.0, hip_y=-0.03, roll=0.0, spine_rx=-2, chest_rx=-4, chest_ry=0.0, head_rx=-2, head_ry=0.0,
             head_rz=0.0, hat=-6, cape=(8, 6, 6)):
        p = blank()
        p = erot(p, 'hips', rz(roll))
        p = shift(p, hips=(hip_x, hip_y, 0.0))
        p = torso(p, spine=rz(-roll * 0.5) @ rx(spine_rx),
                  chest=rz(-roll * 0.4) @ rx(chest_rx) @ ry(chest_ry),
                  neck=ry(head_ry * 0.4) @ rx(head_rx * 0.45) @ rz(head_rz * 0.4),
                  head=ry(head_ry * 0.6) @ rx(head_rx * 0.55) @ rz(head_rz * 0.6))
        p = hat_cape(p, hat=rx(hat), cape=cape)
        return p

    def folded(p):
        p = ST.arm(p, 'L', target=(-0.10, 1.27, 0.22), pole=(0.35, -0.85, 0.25), hand=unit((-0.85, -0.10, 0.45)))
        p = ST.arm(p, 'R', target=(0.08, 1.22, 0.27), pole=(-0.35, -0.85, 0.25), hand=unit((0.85, -0.15, 0.40)))
        return p

    def wide(p, l_up=0.30, r_up=0.12):
        duL = unit((0.86, l_up, 0.30)); dfL = unit((0.92, l_up + 0.02, 0.12)); dhL = unit((0.90, l_up + 0.08, 0.08))
        duR = unit((-0.88, r_up, 0.32)); dfR = unit((-0.94, r_up - 0.02, 0.14)); dhR = unit((-0.92, r_up + 0.06, 0.10))
        p = ST.arm(p, 'L', dir_u=duL, dir_f=dfL, hand=dhL)
        p = ST.arm(p, 'R', dir_u=duR, dir_f=dfR, hand=dhR)
        return p

    def hands_in(p, x=0.27, y=1.27, z=0.34, hy=0.30, curl=0.0):
        dh = unit((0.05, hy, 0.95))
        p = ST.arm(p, 'L', target=(x, y, z), pole=(0.85, -0.55, 0.0), hand=dh)
        p = ST.arm(p, 'R', target=(-x, y, z), pole=(-0.85, -0.55, 0.0), hand=unit((-0.05, hy, 0.95)))
        if curl > 0:
            p = curl_fingers(ST, p, 'L', curl); p = curl_fingers(ST, p, 'R', curl)
        return p

    p0 = folded(base(hip_x=0.0, hip_y=-0.045, roll=0, spine_rx=2, chest_rx=4, head_rx=5, hat=2, cape=(6, 5, 5)))
    p_dip = folded(base(hip_x=0.0, hip_y=-0.085, roll=0, spine_rx=5, chest_rx=8, head_rx=9, hat=5, cape=(6, 5, 5)))
    p_open = wide(base(hip_x=0.07, hip_y=-0.012, roll=8, spine_rx=-5, chest_rx=-10, chest_ry=-4, head_rx=-10, head_ry=4,
                       head_rz=4, hat=-16, cape=(12, 9, 8)), l_up=0.34, r_up=0.16)
    p_open2 = wide(base(hip_x=0.075, hip_y=-0.02, roll=8, spine_rx=-4, chest_rx=-8, chest_ry=-3, head_rx=-8, head_ry=3,
                        head_rz=3, hat=-13, cape=(10, 8, 8)), l_up=0.26, r_up=0.08)
    p_in1 = hands_in(base(hip_x=-0.02, hip_y=-0.055, roll=-2, spine_rx=0, chest_rx=-4, head_rx=-4, hat=-10, cape=(8, 6, 6)))
    p_beck1 = hands_in(base(hip_x=-0.075, hip_y=-0.08, roll=-8, spine_rx=4, chest_rx=6, chest_ry=4, head_rx=6, head_ry=-4,
                            head_rz=-4, hat=2, cape=(8, 6, 6)), x=0.21, y=1.14, z=0.20, hy=-0.35, curl=1.0)
    p_in2 = hands_in(base(hip_x=0.06, hip_y=-0.045, roll=7, spine_rx=-2, chest_rx=-6, chest_ry=-5, head_rx=-6, head_ry=5,
                          head_rz=3, hat=-12, cape=(10, 8, 7)), x=0.31, y=1.32, z=0.33, hy=0.36)
    p_beck2 = hands_in(base(hip_x=0.02, hip_y=-0.10, roll=0, spine_rx=8, chest_rx=10, head_rx=8, hat=4, cape=(14, 10, 9)),
                       x=0.17, y=1.10, z=0.16, hy=-0.45, curl=1.0)
    p_open3 = wide(base(hip_x=-0.06, hip_y=-0.02, roll=-7, spine_rx=-5, chest_rx=-9, chest_ry=6, head_rx=-13, head_ry=-5,
                        head_rz=-4, hat=-18, cape=(12, 9, 9)), l_up=0.12, r_up=0.36)
    p_open3b = wide(base(hip_x=-0.065, hip_y=-0.03, roll=-7, spine_rx=-4, chest_rx=-7, chest_ry=5, head_rx=-10, head_ry=-4,
                         head_rz=-3, hat=-14, cape=(10, 8, 8)), l_up=0.06, r_up=0.28)
    p_fold2 = folded(base(hip_x=0.035, hip_y=-0.05, roll=3, spine_rx=1, chest_rx=2, head_rx=3, hat=-2, cape=(7, 5, 5)))

    tr = Track([
        (0.00, p0, 'smooth'),
        (0.12, p_dip, 'smooth'),
        (0.34, p_open, 'back'),
        (0.48, p_open2, 'out'),
        (0.66, p_in1, 'smooth'),
        (0.82, p_beck1, 'back'),
        (0.98, p_in2, 'out'),
        (1.16, p_beck2, 'back'),
        (1.40, p_open3, 'out'),
        (1.62, p_open3b, 'smooth'),
        (1.84, p_fold2, 'smooth'),
        (2.00, p0, 'smooth'),
    ])
    p = tr.at(t)
    p = ST.legs(p, ST.foot(p, 'L', dx=0.11, dz=0.02, yaw=16), ST.foot(p, 'R', dx=-0.11, dz=-0.01, yaw=-16))
    p = erot(p, 'cape.1', rx(2.0 * np.sin(2 * np.pi * t / 0.667 + 0.5)))
    p = erot(p, 'cape.2', rx(3.0 * np.sin(2 * np.pi * t / 0.667 + 1.1)))
    p = erot(p, 'hat', rx(1.5 * np.sin(2 * np.pi * t / 0.5 + 0.3)))
    return p


# ============================================================================ 3. pillar_clap_sing (2.0 s loop)
def pillar_clap_sing(t):
    T = 2.0
    ph = 2 * np.pi * t / 1.0                 # two sway cycles per loop
    b = 0.5 - 0.5 * np.cos(2 * np.pi * t / 0.5)   # knee bounce: 4 per loop, 0 at seam
    s = np.sin(ph); c = np.cos(ph)
    p = blank()
    p = shift(p, hips=(0.065 * s, -0.02 - 0.05 * b, 0.0))
    p = erot(p, 'hips', rz(7 * s) @ ry(9 * s) @ rx(2 * b))
    p = erot(p, 'spine', rz(-4 * s) @ rx(-3 + 2 * b) @ ry(-4 * s))
    p = erot(p, 'chest', rz(-5 * s) @ rx(-9 + 4 * b) @ ry(-5 * s))
    # head: tilted back, swaying side to side, bobbing with the beat
    p = erot(p, 'neck', rx(-7 + 3 * np.cos(2 * np.pi * t / 0.5 + 0.6)) @ ry(5 * np.sin(ph + 0.5)))
    p = erot(p, 'head', rx(-13 + 5 * np.sin(ph + 0.9) + 3 * b) @ ry(9 * np.sin(ph + 0.55)) @ rz(8 * np.sin(ph + 0.25)))
    p = hat_cape(p, hat=rx(3 * np.sin(ph + 1.2) + 2.5 * np.sin(4 * np.pi * t / 0.5)) @ rz(2 * np.sin(ph)),
                 cape=(9 + 5 * np.sin(ph - 0.4), 7 + 4 * np.sin(ph - 0.9), 7 + 5 * np.sin(2 * ph - 1.2)))
    # left hand on chest
    dhl = short_arc(ST.ad['L']['d0h'], unit((-0.55, 0.78, 0.20)))
    p = ST.arm(p, 'L', target=(0.10, 1.395, 0.20), pole=(0.92, -0.30, 0.05), hand=dhl)
    # right arm raised, conducting / waving on the beat
    du = unit((-0.64, 0.44 + 0.08 * np.sin(2 * ph), 0.42))
    df = unit((0.20 + 0.42 * np.sin(ph + 0.2), 0.86, 0.28 + 0.10 * np.cos(ph)))
    dh = unit((0.20 + 0.55 * np.sin(ph + 0.75), 0.80, 0.25 + 0.08 * np.cos(ph + 0.5)))
    p = ST.arm(p, 'R', dir_u=du, dir_f=df, hand=dh)
    p = ST.legs(p, ST.foot(p, 'L', dx=0.09, dz=0.02, yaw=15), ST.foot(p, 'R', dx=-0.09, dz=-0.01, yaw=-15))
    return p


# ============================================================================ 4. pillar_cast (1.0 s one-shot)
def pillar_cast(t):
    def feet(p, lz=0.10, rz=-0.12):
        return ST.legs(p, ST.foot(p, 'L', dx=0.05, dz=lz, yaw=10), ST.foot(p, 'R', dx=-0.05, dz=rz, yaw=-14))

    ready = feet(torso(blank(), chest=rx(-3)), 0.04, -0.04)

    def wipe(extra=0.0):
        p = blank()
        p = erot(p, 'hips', ry(-10 - 3 * extra))
        p = shift(p, hips=(-0.05, -0.07 - 0.03 * extra, -0.04))
        p = torso(p, spine=rx(4) @ ry(-12 - 2 * extra) @ rz(3), chest=rx(6) @ ry(-18 - 3 * extra) @ rz(4),
                  neck=ry(14), head=rx(-2) @ ry(20 + 3 * extra) @ rz(-4))
        p = hat_cape(p, hat=rx(-8 - 4 * extra), cape=(8 + 4 * extra, 6, 6))
        p = ST.arm(p, 'R', target=(-0.34, 1.10, 0.06), pole=(-0.95, -0.25, -0.45), hand=unit((0.55, -0.25, 0.80)))
        p = ST.arm(p, 'L', target=(-0.27, 1.17, 0.10), pole=(0.25, -0.75, -0.45), hand=unit((0.65, -0.20, 0.73)))
        return feet(p)

    def push(arm_out=0.0):
        p = blank()
        p = erot(p, 'hips', ry(-3))
        p = shift(p, hips=(0.0, -0.08, 0.10))
        p = torso(p, spine=rx(9 + 2 * arm_out) @ rz(-2), chest=rx(11 + 3 * arm_out) @ ry(3) @ rz(-2),
                  neck=rx(-3), head=rx(-6))
        p = hat_cape(p, hat=rx(-14 - 4 * arm_out), cape=(20 + 8 * arm_out, 14 + 5 * arm_out, 13 + 6 * arm_out))
        duL = unit((0.16 + 0.04 * arm_out, 0.30, 0.94)); dfL = unit((0.08, 0.32, 0.94)); dhL = unit((0.10, 0.62 + 0.1 * arm_out, 0.78))
        duR = unit((-0.16 - 0.04 * arm_out, 0.30, 0.94)); dfR = unit((-0.08, 0.32, 0.94)); dhR = unit((-0.10, 0.62 + 0.1 * arm_out, 0.78))
        p = ST.arm(p, 'L', dir_u=duL, dir_f=dfL, hand=dhL)
        p = ST.arm(p, 'R', dir_u=duR, dir_f=dfR, hand=dhR)
        return feet(p)

    def relax():
        p = blank()
        p = erot(p, 'hips', ry(-2))
        p = shift(p, hips=(0.0, -0.05, 0.03))
        p = torso(p, spine=rx(5), chest=rx(5) @ ry(2), neck=rx(-1), head=rx(-3))
        p = hat_cape(p, hat=rx(-4), cape=(12, 8, 8))
        p = ST.arm(p, 'L', target=(0.30, 1.22, 0.26), pole=(0.85, -0.45, 0.0), hand=unit((-0.1, 0.35, 0.93)))
        p = ST.arm(p, 'R', target=(-0.30, 1.22, 0.26), pole=(-0.85, -0.45, 0.0), hand=unit((0.1, 0.35, 0.93)))
        return feet(p)

    tr = Track([
        (0.00, ready, 'smooth'),
        (0.16, wipe(0.0), 'out'),
        (0.30, wipe(1.0), 'smooth'),
        (0.42, push(1.0), 'back'),
        (0.50, push(0.35), 'out'),
        (0.64, push(0.0), 'smooth'),
        (0.80, push(0.3), 'smooth'),
        (0.86, push(0.22), 'smooth'),
        (1.00, relax(), 'out'),
    ])
    return tr.at(t)


# ============================================================================ 5. pillar_throw (1.3 s one-shot)
def pillar_throw(t):
    def feet(p, rheel=0.0):
        return ST.legs(p, ST.foot(p, 'L', dx=0.05, dz=0.10, yaw=8),
                       ST.foot(p, 'R', dx=-0.06, dz=-0.16, yaw=-14, lift=rheel, pitch=min(32.0, rheel * 170)))

    def hold():
        p = blank(); p = shift(p, hips=(0, -0.05, 0.0))
        p = torso(p, spine=rx(3), chest=rx(4), neck=rx(-2), head=rx(-4))
        p = hat_cape(p, hat=rx(-6), cape=(10, 7, 7))
        p = ST.arm(p, 'L', target=(0.10, 1.26, 0.30), pole=(0.85, -0.5, -0.1), hand=unit((-0.25, 0.20, 0.94)))
        p = ST.arm(p, 'R', target=(-0.10, 1.26, 0.30), pole=(-0.85, -0.5, -0.1), hand=unit((0.25, 0.20, 0.94)))
        return feet(p)

    def windup(k=1.0):
        p = blank()
        p = erot(p, 'hips', rx(8 * k) @ ry(-4 * k))
        p = shift(p, hips=(0.0, -0.10 - 0.15 * k, -0.03 - 0.03 * k))
        p = torso(p, spine=rx(8 + 12 * k) @ ry(-4 * k), chest=rx(8 + 12 * k) @ ry(-6 * k) @ rz(2 * k),
                  neck=rx(-8 - 6 * k), head=rx(-10 - 8 * k) @ ry(5 * k))
        p = hat_cape(p, hat=rx(-10 - 6 * k), cape=(10 + 12 * k, 7 + 7 * k, 7 + 7 * k))
        p = ST.arm_w(p, 'L', du=(0.30, -0.74 - 0.08 * k, -0.52 + 0.08 * k), df=(0.16, -0.50 - 0.10 * k, -0.72 + 0.16 * k),
                     hand=(0.10, -0.55, -0.82))
        p = ST.arm_w(p, 'R', du=(-0.30, -0.74 - 0.08 * k, -0.52 + 0.08 * k), df=(-0.16, -0.50 - 0.10 * k, -0.72 + 0.16 * k),
                     hand=(-0.10, -0.55, -0.82))
        return feet(p, 0.0)

    def heave():
        p = blank()
        p = erot(p, 'hips', rx(-4))
        p = shift(p, hips=(0.0, -0.04, 0.04))
        p = torso(p, spine=rx(-6), chest=rx(-9) @ ry(2), neck=rx(2), head=rx(0))
        p = hat_cape(p, hat=rx(-18), cape=(14, 10, 9))
        p = ST.arm_w(p, 'L', du=(0.25, 0.86, 0.40), df=(0.08, 0.90, 0.42), hand=(0.05, 0.92, 0.38))
        p = ST.arm_w(p, 'R', du=(-0.25, 0.86, 0.40), df=(-0.08, 0.90, 0.42), hand=(-0.05, 0.92, 0.38))
        return feet(p, 0.05)

    def release():
        p = blank()
        p = erot(p, 'hips', rx(6))
        p = shift(p, hips=(0.0, -0.07, 0.10))
        p = torso(p, spine=rx(10) @ ry(2), chest=rx(12) @ ry(4), neck=rx(-4), head=rx(-6))
        p = hat_cape(p, hat=rx(-16), cape=(22, 15, 14))
        p = ST.arm_w(p, 'L', du=(0.15, 0.30, 0.94), df=(0.04, -0.10, 0.99), hand=(0.0, -0.45, 0.89))
        p = ST.arm_w(p, 'R', du=(-0.15, 0.30, 0.94), df=(-0.04, -0.10, 0.99), hand=(0.0, -0.45, 0.89))
        return feet(p, 0.08)

    def follow():
        p = blank()
        p = erot(p, 'hips', rx(10) @ ry(3))
        p = shift(p, hips=(0.0, -0.12, 0.12))
        p = torso(p, spine=rx(20) @ ry(2), chest=rx(22) @ ry(4), neck=rx(-10), head=rx(-14))
        p = hat_cape(p, hat=rx(-6), cape=(18, 12, 14))
        p = ST.arm_w(p, 'L', du=(0.30, -0.45, 0.84), df=(-0.05, -0.75, 0.66), hand=(-0.10, -0.80, 0.60))
        p = ST.arm_w(p, 'R', du=(-0.25, -0.55, 0.80), df=(0.05, -0.80, 0.60), hand=(0.10, -0.82, 0.56))
        return feet(p, 0.10)

    def recover():
        p = blank()
        p = erot(p, 'hips', rx(4))
        p = shift(p, hips=(0.0, -0.06, 0.03))
        p = torso(p, spine=rx(6), chest=rx(6), neck=rx(-3), head=rx(-5))
        p = hat_cape(p, hat=rx(-8), cape=(11, 8, 8))
        p = ST.arm_w(p, 'L', du=(0.50, -0.72, 0.48), df=(0.36, -0.80, 0.48), hand=(0.15, -0.50, 0.85))
        p = ST.arm_w(p, 'R', du=(-0.50, -0.72, 0.48), df=(-0.36, -0.80, 0.48), hand=(-0.15, -0.50, 0.85))
        return feet(p, 0.02)

    h0 = hold(); heal = heave(); rel = release(); fol = follow(); rec = recover()
    tr = Track([
        (0.00, h0, 'smooth'),
        (0.20, windup(1.0), 'smooth'),
        (0.36, windup(1.15), 'smooth'),
        (0.47, heal, 'back'),
        (0.60, rel, 'in'),
        (0.76, fol, 'out'),
        (0.96, pose_lerp(fol, rec, 0.55), 'smooth'),
        (1.12, rec, 'smooth'),
        (1.30, h0, 'smooth'),
    ])
    p = tr.at(t)
    # back heel: rises with the throw, lands with the follow-through
    rh = float(np.interp(t, [0.0, 0.40, 0.50, 0.64, 0.80, 0.98, 1.2, 1.3], [0.0, 0.0, 0.05, 0.08, 0.10, 0.05, 0.0, 0.0]))
    L = ST.foot(p, 'L', dx=0.05, dz=0.10, yaw=8)
    R = ST.foot(p, 'R', dx=-0.06, dz=-0.16, yaw=-14, lift=rh, pitch=min(32.0, rh * 170))
    return ST.legs(p, L, R)


# ============================================================================ 6. pillar_stagger (1.0 s one-shot)
def pillar_stagger(t):
    def P(kind):
        p = blank()
        if kind == 'ready':
            p = torso(p, chest=rx(-3))
            return p
        if kind == 'impact':
            p = erot(p, 'hips', rx(-8) @ ry(10))
            p = shift(p, hips=(0.0, -0.02, -0.09))
            p = torso(p, spine=rx(-12) @ ry(8) @ rz(-3), chest=rx(-14) @ ry(12) @ rz(-4), neck=rx(-10) @ ry(-6),
                      head=rx(-14) @ ry(-10) @ rz(6))
            p = hat_cape(p, hat=rx(-24) @ rz(6), cape=(16, 12, 12))
            p = ST.arm_w(p, 'L', du=(0.78, 0.50, 0.35), df=(0.86, 0.42, 0.28), hand=(0.88, 0.45, 0.15))
            p = ST.arm_w(p, 'R', du=(-0.85, 0.15, 0.48), df=(-0.92, 0.25, 0.30), hand=(-0.92, 0.35, 0.18))
            return p
        if kind == 'recoil':
            p = erot(p, 'hips', rx(-12) @ ry(6))
            p = shift(p, hips=(0.01, -0.05, -0.14))
            p = torso(p, spine=rx(-15) @ ry(2) @ rz(2), chest=rx(-16) @ ry(-4) @ rz(4), neck=rx(-10) @ ry(4),
                      head=rx(-18) @ ry(6) @ rz(-8))
            p = hat_cape(p, hat=rx(-30) @ rz(-8), cape=(24, 16, 14))
            p = ST.arm_w(p, 'L', du=(0.70, 0.62, 0.30), df=(0.80, 0.55, 0.15), hand=(0.82, 0.55, 0.10))
            p = ST.arm_w(p, 'R', du=(-0.80, -0.15, 0.55), df=(-0.70, 0.55, 0.42), hand=(-0.60, 0.65, 0.40))
            return p
        if kind == 'twist':
            p = erot(p, 'hips', rx(4) @ ry(-12))
            p = shift(p, hips=(-0.03, -0.09, -0.02))
            p = torso(p, spine=rx(4) @ ry(-12) @ rz(4), chest=rx(8) @ ry(-14) @ rz(5), neck=rx(4) @ ry(8),
                      head=rx(2) @ ry(10) @ rz(6))
            p = hat_cape(p, hat=rx(4) @ rz(6), cape=(12, 9, 9))
            p = ST.arm_w(p, 'L', du=(0.45, -0.70, 0.55), df=(0.0, -0.85, 0.50), hand=(-0.10, -0.60, 0.79))
            p = ST.arm_w(p, 'R', du=(-0.75, 0.50, 0.35), df=(-0.85, 0.40, 0.30), hand=(-0.86, 0.42, 0.25))
            return p
        if kind == 'dip':
            p = erot(p, 'hips', rx(8) @ ry(-4))
            p = shift(p, hips=(0.0, -0.15, 0.02))
            p = torso(p, spine=rx(12) @ ry(-4), chest=rx(14) @ ry(-4), neck=rx(2), head=rx(-6))
            p = hat_cape(p, hat=rx(6), cape=(12, 9, 9))
            p = ST.arm_w(p, 'L', du=(0.50, -0.60, 0.45), df=(0.25, -0.80, 0.50), hand=(0.10, -0.60, 0.79))
            p = ST.arm_w(p, 'R', du=(-0.55, -0.55, 0.50), df=(-0.25, -0.82, 0.48), hand=(-0.10, -0.62, 0.78))
            p = curl_fingers(ST, p, 'L', 0.8); p = curl_fingers(ST, p, 'R', 0.8)
            return p
        if kind in ('hunch', 'hunch2'):
            k = 1.0 if kind == 'hunch' else 1.18
            p = erot(p, 'hips', rx(12 + 2 * (k - 1) * 5))
            p = shift(p, hips=(0.0, -0.20 - 0.02 * (k - 1) * 5, 0.04 + 0.02 * (k - 1) * 5))
            p = torso(p, spine=rx(14 * k), chest=rx(17 * k), neck=rx(4), head=rx(-12) @ ry(0))
            p = hat_cape(p, hat=rx(8), cape=(18, 12, 12))
            p = ST.arm_w(p, 'L', du=(0.62, -0.52, 0.42), df=(0.10, -0.72, 0.62), hand=(0.0, -0.55, 0.82))
            p = ST.arm_w(p, 'R', du=(-0.62, -0.52, 0.42), df=(-0.10, -0.72, 0.62), hand=(0.0, -0.55, 0.82))
            p = curl_fingers(ST, p, 'L', 0.9); p = curl_fingers(ST, p, 'R', 0.9)
            return p
        if kind == 'settle':
            p = erot(p, 'hips', rx(2))
            p = shift(p, hips=(0.0, -0.04, 0.0))
            p = torso(p, spine=rx(3), chest=rx(1), neck=rx(-2), head=rx(-2))
            p = hat_cape(p, hat=rx(-3), cape=(9, 6, 6))
            p = ST.arm_w(p, 'L', du=(0.60, -0.76, 0.12), df=(0.58, -0.80, 0.14), hand=(0.54, -0.84, 0.12))
            p = ST.arm_w(p, 'R', du=(-0.60, -0.76, 0.12), df=(-0.58, -0.80, 0.14), hand=(-0.54, -0.84, 0.12))
            p = curl_fingers(ST, p, 'L', 0.25); p = curl_fingers(ST, p, 'R', 0.25)
            return p
        raise KeyError(kind)

    tr = Track([
        (0.00, P('ready'), 'smooth'),
        (0.07, P('impact'), 'snap'),
        (0.20, P('recoil'), 'out'),
        (0.38, P('twist'), 'smooth'),
        (0.54, P('dip'), 'smooth'),
        (0.68, P('hunch'), 'back'),
        (0.82, P('hunch2'), 'smooth'),
        (1.00, P('settle'), 'smooth'),
    ])
    p = tr.at(t)
    # feet: right foot steps back on impact, left foot slides wide for the hunch, both come home at the end
    Lp = [(0.00, 0.04, 0.01, 0.14, 0, 8, 0, 1), (0.16, 0.09, 0.04, 0.15, 0, 14, 0, 1), (0.52, 0.10, 0.04, 0.14, 0, 15, 0, 1),
          (0.70, 0.21, 0.06, 0.14, 0, 18, 0, 1), (0.82, 0.21, 0.06, 0.14, 0, 18, 0, 1), (1.00, 0.04, 0.02, 0.14, 0, 10, 0, 1)]
    Rp = [(0.00, -0.04, -0.02, 0.14, 0, -8, 0, 1), (0.05, -0.05, -0.05, 0.14, 0, -10, 0, 1),
          (0.12, -0.09, -0.20, 0.22, 10, -18, 0, 1), (0.18, -0.10, -0.30, 0.14, 0, -22, 0, 1),
          (0.58, -0.11, -0.29, 0.14, 0, -22, 0, 1),
          (0.74, -0.14, -0.16, 0.20, 8, -18, 0, 1), (0.88, -0.18, -0.06, 0.14, 0, -14, 0, 1),
          (1.00, -0.04, -0.02, 0.14, 0, -8, 0, 1)]
    return ST.legs(p, foot_path(t, Lp, 'L'), foot_path(t, Rp, 'R'))


# ============================================================================ 7. pillar_defeat (3.5 s one-shot)
def pillar_defeat(t):
    def P(kind):
        p = blank()
        if kind == 'ready':
            return torso(p, chest=rx(-3))
        if kind.startswith('real'):
            k, shake = {'real1': (0.85, 0.0), 'real2': (1.0, 4.0), 'real3': (0.95, -6.0), 'real4': (0.85, 5.0)}[kind]
            p = erot(p, 'hips', rz(shake * 0.8))
            p = shift(p, hips=(shake * 0.004, -0.03 - 0.03 * (1 - k), -0.03 - 0.02 * k))
            p = torso(p, spine=rx(-5 * k) @ rz(-shake * 0.4), chest=rx(-7 * k) @ ry(shake * 0.5) @ rz(-shake * 0.3),
                      neck=rx(-3 * k) @ ry(shake * 0.5), head=rx(-8 * k) @ ry(shake * 0.8) @ rz(shake * 0.7))
            p = hat_cape(p, hat=rx(-16 - 6 * k) @ rz(-shake * 0.6), cape=(12 + 3 * k, 9, 8))
            # hands fly to the cheeks (chest frame)
            z = 0.13 + 0.03 * k + (0.02 if kind == 'real1' else 0.0)
            y = 1.60 + 0.05 * k
            dhL = unit((-0.40, 0.88, 0.25)); dhR = unit((0.40, 0.88, 0.25))
            p = ST.arm(p, 'L', target=(0.20 + 0.014 * shake, y, z), pole=(0.95, -0.35, -0.10), hand=dhL)
            p = ST.arm(p, 'R', target=(-0.20 + 0.014 * shake, y, z), pole=(-0.95, -0.35, -0.10), hand=dhR)
            return p
        if kind == 'wob1':
            p = erot(p, 'hips', rx(4) @ rz(10) @ ry(10))
            p = shift(p, hips=(0.10, -0.08, 0.0))
            p = torso(p, spine=rx(2) @ rz(-8) @ ry(6), chest=rx(4) @ rz(-9) @ ry(8), neck=rz(4), head=rx(-6) @ rz(10) @ ry(-10))
            p = hat_cape(p, hat=rx(-10) @ rz(10), cape=(14, 10, 10))
            p = ST.arm_w(p, 'L', du=(0.80, 0.30, 0.35), df=(0.88, 0.25, 0.25), hand=(0.88, 0.30, 0.20))
            p = ST.arm_w(p, 'R', du=(-0.86, 0.05, 0.30), df=(-0.90, -0.10, 0.35), hand=(-0.88, -0.15, 0.42))
            return p
        if kind == 'wob2':
            p = erot(p, 'Root', ry(38))
            p = erot(p, 'hips', rx(6) @ rz(-10) @ ry(6))
            p = shift(p, hips=(-0.05, -0.10, 0.0))
            p = torso(p, spine=rx(4) @ rz(8) @ ry(10), chest=rx(6) @ rz(9) @ ry(12), neck=rz(-5), head=rx(6) @ rz(-10) @ ry(-18))
            p = hat_cape(p, hat=rx(4) @ rz(-10), cape=(14, 10, 10))
            p = ST.arm_w(p, 'L', du=(0.60, -0.35, 0.55), df=(0.40, -0.65, 0.55), hand=(0.30, -0.70, 0.62))
            p = ST.arm_w(p, 'R', du=(-0.70, 0.55, 0.30), df=(-0.82, 0.45, 0.20), hand=(-0.82, 0.48, 0.15))
            return p
        if kind == 'wob3':
            p = erot(p, 'Root', ry(-22))
            p = erot(p, 'hips', rx(5) @ rz(9) @ ry(-6))
            p = shift(p, hips=(0.06, -0.14, 0.01))
            p = torso(p, spine=rx(6) @ rz(-7) @ ry(-8), chest=rx(8) @ rz(-8) @ ry(-10), neck=rz(5), head=rx(8) @ rz(8) @ ry(12))
            p = hat_cape(p, hat=rx(8) @ rz(9), cape=(14, 10, 10))
            p = ST.arm_w(p, 'L', du=(0.72, 0.50, 0.30), df=(0.84, 0.42, 0.20), hand=(0.84, 0.45, 0.16))
            p = ST.arm_w(p, 'R', du=(-0.55, -0.45, 0.60), df=(-0.30, -0.70, 0.55), hand=(-0.20, -0.72, 0.62))
            return p
        if kind == 'wob4':
            p = erot(p, 'hips', rx(6) @ rz(3) @ ry(2))
            p = shift(p, hips=(0.0, -0.28, 0.02))
            p = torso(p, spine=rx(10) @ rz(-3), chest=rx(10) @ rz(-3), neck=rx(-2), head=rx(-2) @ rz(4))
            p = hat_cape(p, hat=rx(4) @ rz(5), cape=(12, 9, 9))
            p = ST.arm_w(p, 'L', du=(0.72, -0.30, 0.55), df=(0.62, -0.50, 0.55), hand=(0.52, -0.55, 0.62))
            p = ST.arm_w(p, 'R', du=(-0.74, -0.25, 0.55), df=(-0.64, -0.48, 0.55), hand=(-0.55, -0.52, 0.62))
            return p
        if kind == 'buckle':
            p = erot(p, 'hips', rx(10))
            p = shift(p, hips=(0.0, -0.42, 0.0))
            p = torso(p, spine=rx(14), chest=rx(12), neck=rx(-8), head=rx(-10))
            p = hat_cape(p, hat=rx(-6), cape=(14, 10, 9))
            p = ST.arm_w(p, 'L', du=(0.55, -0.45, 0.55), df=(0.45, -0.55, 0.55), hand=(0.35, -0.60, 0.62))
            p = ST.arm_w(p, 'R', du=(-0.55, -0.45, 0.55), df=(-0.45, -0.55, 0.55), hand=(-0.35, -0.60, 0.62))
            return p
        if kind == 'tip':
            p = erot(p, 'hips', rx(-25))
            p = shift(p, hips=(0.0, -0.50, -0.12))
            p = torso(p, spine=rx(2), chest=rx(4), neck=rx(8), head=rx(10))
            p = hat_cape(p, hat=rx(-12), cape=(16, 11, 10))
            p = ST.arm_w(p, 'L', du=(0.50, 0.10, 0.82), df=(0.45, 0.20, 0.85), hand=(0.40, 0.25, 0.86))
            p = ST.arm_w(p, 'R', du=(-0.50, 0.10, 0.82), df=(-0.45, 0.20, 0.85), hand=(-0.40, 0.25, 0.86))
            return p
        if kind == 'fall':
            p = shift(p, root=(0.0, -0.70, -0.30))
            p = erot(p, 'hips', rx(-48) @ rz(3))
            p = torso(p, spine=rx(-4), chest=rx(8), neck=rx(16), head=rx(22) @ rz(8))
            p = erot(p, 'cape.0', ry(-40) @ rx(88)); p = erot(p, 'cape.1', ry(-10) @ rx(18)); p = erot(p, 'cape.2', rx(12))
            p = ST.arm_w(p, 'L', du=(0.55, -0.45, -0.45), df=(0.45, -0.45, -0.65), hand=(0.40, -0.35, -0.80))
            p = ST.arm_w(p, 'R', du=(-0.55, -0.45, -0.45), df=(-0.45, -0.45, -0.65), hand=(-0.40, -0.35, -0.80))
            return p
        if kind == 'bounce':
            p = shift(p, root=(0.0, -0.705, -0.29))
            p = erot(p, 'hips', rx(-54) @ rz(5))
            p = torso(p, spine=rx(-6) @ rz(2), chest=rx(10) @ ry(-3) @ rz(-3), neck=rx(22) @ ry(-8), head=rx(30) @ ry(-10) @ rz(10))
            p = erot(p, 'cape.0', ry(-52) @ rx(62)); p = erot(p, 'cape.1', ry(-42) @ rx(30)); p = erot(p, 'cape.2', rx(28))
            p = ST.arm_w(p, 'L', du=(0.68, -0.42, -0.10), df=(0.60, -0.42, -0.55), hand=(0.50, -0.40, -0.75))
            p = ST.arm_w(p, 'R', du=(-0.68, -0.40, -0.12), df=(-0.58, -0.42, -0.56), hand=(-0.48, -0.42, -0.75))
            return p
        if kind == 'ko':
            p = shift(p, root=(0.0, -0.69, -0.30))
            p = erot(p, 'hips', rx(-42) @ rz(5))
            p = torso(p, spine=rx(-6) @ rz(2), chest=rx(7) @ ry(-4) @ rz(-3), neck=rx(18) @ ry(-10), head=rx(24) @ ry(-12) @ rz(14))
            p = erot(p, 'cape.0', ry(-55) @ rx(40)); p = erot(p, 'cape.1', ry(-45) @ rx(22)); p = erot(p, 'cape.2', rx(25))
            p = ST.arm_w(p, 'L', du=(0.55, -0.72, 0.30), df=(0.38, -0.80, 0.46), hand=(0.30, -0.55, 0.78))
            p = ST.arm_w(p, 'R', du=(-0.62, -0.68, 0.28), df=(-0.48, -0.72, 0.50), hand=(-0.40, -0.45, 0.80))
            return p
        raise KeyError(kind)

    ko = P('ko')
    tr = Track([
        (0.00, P('ready'), 'smooth'),
        (0.16, P('real1'), 'snap'),
        (0.30, P('real2'), 'smooth'),
        (0.45, P('real3'), 'smooth'),
        (0.62, P('real4'), 'smooth'),
        (0.80, P('wob1'), 'out'),
        (1.02, P('wob2'), 'smooth'),
        (1.26, P('wob3'), 'smooth'),
        (1.46, P('wob4'), 'smooth'),
        (1.62, P('buckle'), 'smooth'),
        (1.82, P('tip'), 'in'),
        (2.06, P('fall'), 'in'),
        (2.24, P('bounce'), 'out'),
        (2.42, ko, 'smooth'),
        (2.56, ko, 'smooth'),
        (3.50, ko, 'lin'),
    ])
    p = tr.at(t)
    # ---- feet: planted until the wobble, stagger with the body yaw, then slide out in front for the sit
    # anchor points: (t, dx, dz, y, pitch, yaw, knee_y, knee_z)
    Lp = [(0.00, 0.04, 0.02, 0.14, 0, 8, 0, 1),
          (0.58, 0.04, 0.02, 0.14, 0, 8, 0, 1),
          (0.82, 0.17, 0.06, 0.14, 0, 22, 0, 1),
          (1.02, 0.14, 0.22, 0.14, 0, 60, 0, 1),
          (1.26, 0.15, 0.10, 0.14, 0, 4, 0, 1),
          (1.46, 0.18, 0.04, 0.14, 0, 16, 0, 1),
          (1.62, 0.18, 0.04, 0.14, 0, 18, 0.1, 0.9),
          (1.88, 0.19, 0.08, 0.16, -15, 18, 0.7, 0.55),
          (2.06, 0.20, 0.26, 0.20, -30, 18, 0.95, 0.35),
          (2.24, 0.21, 0.38, 0.175, -32, 18, 0.95, 0.35),
          (2.42, 0.21, 0.40, 0.155, -32, 18, 0.95, 0.35),
          (3.50, 0.21, 0.40, 0.155, -32, 18, 0.95, 0.35)]
    Rp = [(0.00, -0.04, -0.01, 0.14, 0, -8, 0, 1),
          (0.58, -0.04, -0.01, 0.14, 0, -8, 0, 1),
          (0.82, -0.14, -0.02, 0.14, 0, -12, 0, 1),
          (1.02, -0.12, -0.18, 0.14, 0, -50, 0, 1),
          (1.26, -0.13, 0.14, 0.14, 0, 18, 0, 1),
          (1.46, -0.16, 0.02, 0.14, 0, -10, 0, 1),
          (1.62, -0.18, 0.03, 0.14, 0, -20, 0.1, 0.9),
          (1.88, -0.19, 0.06, 0.16, -12, -18, 0.7, 0.55),
          (2.06, -0.19, 0.22, 0.20, -24, -14, 0.95, 0.35),
          (2.24, -0.19, 0.33, 0.17, -26, -14, 0.95, 0.35),
          (2.42, -0.19, 0.35, 0.15, -26, -14, 0.95, 0.35),
          (3.50, -0.19, 0.35, 0.15, -26, -14, 0.95, 0.35)]
    p = ST.legs(p, foot_path(t, Lp, 'L'), foot_path(t, Rp, 'R'))
    # never let anything sink through the stage floor
    p = ground_lift(p, 0.0)
    return p


# ============================================================================ 8. pillar_shit (2.8 s one-shot)
def pillar_shit(t):
    def yaw_at(t):
        ks = [(0.00, 0.0), (0.14, 40.0), (0.30, 100.0), (0.44, 165.0), (0.50, 180.0), (2.08, 180.0), (2.18, 222.0),
              (2.30, 290.0), (2.40, 350.0), (2.46, 360.0), (2.80, 360.0)]
        ks2 = np.array(ks)
        return float(np.interp(t, ks2[:, 0], ks2[:, 1]))

    def P(kind, yaw):
        p = blank()
        d = ST.ad
        hipF = lambda p_, dy=0.0, dx=0.0, dz=0.0: _lhand_hip(p_, dy=dy, dx=dx, dz=dz)
        if kind == 'ready':
            p = torso(p, chest=rx(-3))
            return p
        if kind == 'spinA':
            p = shift(p, hips=(0.0, -0.06, 0.0))
            p = torso(p, spine=rx(4) @ ry(14), chest=rx(4) @ ry(22), neck=ry(8), head=rx(-4) @ ry(10))
            p = hat_cape(p, hat=rx(-8), cape=(16, 10, 10))
            p = ST.arm_w(p, 'L', du=(0.75, 0.10, 0.40), df=(0.85, 0.15, 0.30), hand=(0.88, 0.18, 0.20))
            p = ST.arm_w(p, 'R', du=(-0.80, -0.05, 0.35), df=(-0.88, 0.0, 0.30), hand=(-0.90, 0.05, 0.22))
            return p
        if kind == 'spinB':
            p = shift(p, hips=(0.0, -0.10, -0.02))
            p = erot(p, 'hips', rx(6))
            p = torso(p, spine=rx(10) @ ry(8), chest=rx(10) @ ry(10), neck=ry(4), head=rx(-6))
            p = hat_cape(p, hat=rx(-4), cape=(4, 2, 2))
            p = ST.arm(p, 'L', dir_u=(0.60, -0.35, 0.60), dir_f=(0.30, -0.55, 0.72), hand=(0.15, -0.55, 0.82))
            p = ST.arm(p, 'R', dir_u=(-0.55, -0.40, 0.62), dir_f=(-0.25, -0.58, 0.72), hand=(-0.12, -0.58, 0.80))
            return p
        if kind == 'squat':
            p = erot(p, 'hips', rx(16))
            p = shift(p, hips=(0.0, -0.34, -0.10))
            p = torso(p, spine=rx(20), chest=rx(16) @ ry(-6), neck=rx(-12) @ ry(-14), head=rx(-12) @ ry(-22))
            p = hat_cape(p, hat=rx(8), cape=(-130, -22, -14))
            p = ST.arm(p, 'L', dir_u=(0.34, -0.72, 0.50), dir_f=(-0.08, -0.74, 0.62), hand=(-0.05, -0.75, 0.65))
            p = ST.arm(p, 'R', dir_u=(-0.34, -0.72, 0.50), dir_f=(0.08, -0.74, 0.62), hand=(0.05, -0.75, 0.65))
            p = curl_fingers(ST, p, 'L', 0.5); p = curl_fingers(ST, p, 'R', 0.5)
            return p
        if kind in ('w1', 'straining1', 'hold1', 'rel1', 'w2', 'straining2', 'hold2', 'spring'):
            # (hips_y, hips_z, hip_rx, spine_rx, chest_rx, head_rx, hat_rx, cape0, elbow flex, neck_rx)
            tab = {
                'w1':         (-0.30, -0.08, 13, 17, 14, -15, 2, -118, 0.0, -11),
                'straining1': (-0.40, -0.14, 22, 26, 18, -18, 12, -140, 0.10, -12),
                'hold1':      (-0.415, -0.15, 23, 27, 18, -14, 14, -142, 0.13, -11),
                'rel1':       (-0.28, -0.06, 11, 14, 10, -10, -4, -116, 0.0, -9),
                'w2':         (-0.31, -0.09, 14, 20, 16, -16, 4, -124, 0.0, -11),
                'straining2': (-0.43, -0.17, 24, 28, 20, -20, 14, -145, 0.12, -13),
                'hold2':      (-0.445, -0.18, 25, 29, 20, -16, 16, -146, 0.15, -12),
                'spring':     (-0.34, -0.11, 18, 22, 16, -16, 4, -118, 0.0, -10),
            }
            hy, hz, hrx, srx, crx, hdx, htx, c0, flex, nrx = tab[kind]
            p = erot(p, 'hips', rx(hrx))
            p = shift(p, hips=(0.0, hy, hz))
            p = torso(p, spine=rx(srx), chest=rx(crx) @ ry(-5), neck=rx(nrx) @ ry(-10), head=rx(hdx) @ ry(-18))
            p = hat_cape(p, hat=rx(htx), cape=(c0, -18, -12))
            # arms braced, hands on knees (elbows flex as he strains)
            p = ST.arm(p, 'L', dir_u=(0.36 + 0.10 * flex * 4, -0.68 - 0.3 * flex, 0.50), dir_f=(-0.08 + 0.2 * flex, -0.74 + 0.2 * flex, 0.62),
                       hand=(-0.05, -0.75, 0.65))
            p = ST.arm(p, 'R', dir_u=(-0.36 - 0.10 * flex * 4, -0.68 - 0.3 * flex, 0.50), dir_f=(0.08 - 0.2 * flex, -0.74 + 0.2 * flex, 0.62),
                       hand=(0.05, -0.75, 0.65))
            p = curl_fingers(ST, p, 'L', 0.6); p = curl_fingers(ST, p, 'R', 0.6)
            return p
        if kind == 'release':
            p = erot(p, 'hips', rx(-8))
            p = shift(p, hips=(0.0, -0.06, 0.02))
            p = torso(p, spine=rx(-10), chest=rx(-14), neck=rx(-8), head=rx(-16))
            p = hat_cape(p, hat=rx(-20), cape=(-60, -10, -6))
            p = ST.arm_w(p, 'L', du=(0.55, 0.72, 0.35), df=(0.30, 0.88, 0.30), hand=(0.25, 0.92, 0.25))
            p = ST.arm_w(p, 'R', du=(-0.55, 0.72, 0.35), df=(-0.30, 0.88, 0.30), hand=(-0.25, 0.92, 0.25))
            return p
        if kind == 'jerk':
            p = erot(p, 'hips', rx(4))
            p = shift(p, hips=(0.0, -0.18, -0.10))
            p = torso(p, spine=rx(4), chest=rx(-4), neck=rx(-8), head=rx(-10) @ rz(6))
            p = hat_cape(p, hat=rx(-8), cape=(-100, -15, -10))
            p = ST.arm_w(p, 'L', du=(0.78, 0.45, 0.30), df=(0.85, 0.35, 0.20), hand=(0.85, 0.38, 0.15))
            p = ST.arm_w(p, 'R', du=(-0.78, 0.45, 0.30), df=(-0.85, 0.35, 0.20), hand=(-0.85, 0.38, 0.15))
            return p
        if kind == 'rebound':
            p = erot(p, 'hips', rx(-3))
            p = shift(p, hips=(0.0, -0.04, 0.03))
            p = torso(p, spine=rx(-6), chest=rx(-10) @ rz(3), neck=rx(-6), head=rx(-14) @ rz(-5))
            p = hat_cape(p, hat=rx(-14), cape=(-45, -8, -6))
            p = ST.arm_w(p, 'L', du=(0.60, 0.68, 0.35), df=(0.75, 0.55, 0.22), hand=(0.78, 0.52, 0.18))
            p = ST.arm_w(p, 'R', du=(-0.65, 0.62, 0.35), df=(-0.80, 0.50, 0.22), hand=(-0.82, 0.48, 0.18))
            return p
        if kind == 'ta_da':
            p = erot(p, 'hips', rz(5))
            p = shift(p, hips=(0.03, -0.03, 0.0))
            p = torso(p, spine=rx(-4) @ rz(-2), chest=rx(-8) @ rz(-3) @ ry(4), neck=rx(-5), head=rx(-12) @ rz(6) @ ry(-4))
            p = hat_cape(p, hat=rx(-12) @ rz(4), cape=(-20, -4, -4))
            p = ST.arm(p, 'L', dir_u=(0.58, 0.70, 0.32), dir_f=(0.75, 0.55, 0.22), hand=(0.78, 0.52, 0.18))
            p = ST.arm(p, 'R', dir_u=(-0.62, 0.66, 0.32), dir_f=(-0.80, 0.50, 0.22), hand=(-0.82, 0.48, 0.18))
            return p
        if kind == 'turn_pre':
            p = shift(p, hips=(0.0, -0.10, 0.0))
            p = torso(p, spine=rx(6) @ ry(12), chest=rx(6) @ ry(18), neck=ry(6), head=rx(-4) @ ry(8))
            p = hat_cape(p, hat=rx(-6), cape=(-6, -2, -2))
            p = ST.arm(p, 'L', dir_u=(0.62, -0.25, 0.60), dir_f=(0.30, -0.45, 0.80), hand=(0.2, -0.5, 0.82))
            p = ST.arm(p, 'R', dir_u=(-0.62, -0.25, 0.60), dir_f=(-0.30, -0.45, 0.80), hand=(-0.2, -0.5, 0.82))
            return p
        if kind.startswith('smug'):
            # smug laugh: weight on one hip, left hand on hip, right hand points down at the player, chin up laughing
            k = {'smug': (0.0, 0.0, 0.0, 0.0), 'smug_b': (-0.035, 3.0, 5.0, 1.0), 'smug_c': (0.0, -2.5, -1.0, 0.0),
                 'smug_d': (-0.032, 2.0, 4.0, 0.8), 'smug_e': (0.0, -1.0, -0.5, 0.0)}[kind]
            hy, hdx, hcx, dip = k
            p = erot(p, 'hips', rz(9))
            p = shift(p, hips=(0.065, -0.025 + hy, 0.0))
            p = torso(p, spine=rz(-5) @ rx(1 + hcx * 0.4), chest=rz(-4) @ rx(-2 + hcx) @ ry(6),
                      neck=rz(2) @ rx(-3 + hdx * 0.5), head=rz(3) @ rx(-8 + hdx) @ ry(-4))
            p = hat_cape(p, hat=rx(-10 - hdx) @ rz(3), cape=(12, 8, 8))
            p = _lhand_hip(p)
            du = unit((-0.40, -0.24 - 0.06 * dip, 0.88)); df = unit((-0.26, -0.44 - 0.08 * dip, 0.86)); dh = unit((-0.16, -0.60, 0.78))
            p = ST.arm(p, 'R', dir_u=du, dir_f=df, hand=dh)
            p = index_point(ST, p, 'R', dh, 1.0)
            return p
        raise KeyError(kind)

    yaw = yaw_at(t)
    keys = [(0.00, 'ready'), (0.12, 'spinA'), (0.30, 'spinB'), (0.46, 'squat'), (0.56, 'squat'),
            (0.64, 'w1'), (0.76, 'straining1'), (0.86, 'hold1'), (0.96, 'rel1'),
            (1.06, 'w2'), (1.20, 'straining2'), (1.36, 'hold2'), (1.52, 'spring'),
            (1.64, 'release'), (1.76, 'jerk'), (1.88, 'rebound'), (2.02, 'ta_da'), (2.12, 'ta_da'),
            (2.18, 'turn_pre'), (2.46, 'smug'), (2.54, 'smug_b'), (2.62, 'smug_c'), (2.70, 'smug_d'), (2.80, 'smug_e')]
    ease = {'ready': 'smooth', 'spinA': 'out', 'spinB': 'lin', 'squat': 'out', 'w1': 'smooth', 'straining1': 'back',
            'hold1': 'smooth', 'rel1': 'out', 'w2': 'smooth', 'straining2': 'back', 'hold2': 'smooth', 'spring': 'smooth',
            'release': 'back', 'jerk': 'in', 'rebound': 'out', 'ta_da': 'back', 'turn_pre': 'smooth', 'smug': 'out',
            'smug_b': 'smooth', 'smug_c': 'smooth', 'smug_d': 'smooth', 'smug_e': 'smooth'}
    kp = []
    for tk, kind in keys:
        q = P(kind, yaw_at(tk))
        q = erot(q, 'Root', ry(yaw_at(tk)))       # body yaw lives on the Root joint; ends at 360 deg == facing front again
        kp.append((tk, q, ease[kind]))
    tr = Track(kp)
    p = tr.at(t)
    # feet: rotate with the body; small shuffle hops while turning, wide squat stance while facing away
    if t < 0.10 or t > 2.44:
        dx, dz, fyaw, lift = 0.06, 0.01, 14, 0.0
    elif t < 2.12:
        u = min(1.0, max(0.0, (t - 0.14) / 0.30))
        u = u * u * (3 - 2 * u)
        dx, dz, fyaw = 0.06 + 0.15 * u, 0.01 - 0.01 * u, 14 + 8 * u
    else:
        u = min(1.0, max(0.0, (t - 2.12) / 0.30))
        u = u * u * (3 - 2 * u)
        dx, dz, fyaw = 0.21 - 0.15 * u, 0.0, 22 - 8 * u
    hop = 0.0
    if 0.04 < t < 0.46:
        hop = 0.045 * abs(np.sin(2 * np.pi * (t - 0.04) / 0.21))
    elif 2.12 < t < 2.46:
        hop = 0.04 * abs(np.sin(2 * np.pi * (t - 2.12) / 0.17))
    # tiny tremble during the strains
    tr_ = 0.0
    for (a, b) in ((0.72, 0.90), (1.14, 1.44)):
        if a < t < b:
            tr_ = 1.0
    p = ST.legs(p, turn_foot(ST, 'L', yaw, dx=dx, dz=dz, yaw=fyaw, lift=hop + 0.02 * tr_ * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * t))),
                turn_foot(ST, 'R', yaw, dx=-dx, dz=dz, yaw=-fyaw, lift=hop + 0.02 * tr_ * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * t + 1.6))))
    if tr_ > 0:
        p = erot(p, 'hips', rz(0.8 * np.sin(2 * np.pi * 7 * t)))
        p = erot(p, 'chest', rx(1.0 * np.sin(2 * np.pi * 11 * t)))
    return p

"""duo_blow: the intro blowjob (11.8 s = 1.8 s hidden lead-in + the 10 s action) for Jeff (kneeling, mouth working
Patrick's exposed cock: it comes out through an open fly in his jeans, matched by the runtime mesh in boss.gd
_cock_build) and Patrick (standing, cums ~8.7 s into the action, spurts from that tip). The lead-in holds the standing
start pose while the stage is still dark; the stage's rise begins exactly as the action does, so the whole 10 s of
action stays visible (user, 2026-12-20).
Authored directly on the two GLB rigs with tools/pillar_anims glb_io/anims (no Blender needed to bake).
All coordinates below are stage coordinates relative to JEFF's node (Jeff base at x=0, Patrick base at +GAP=0.75 m)."""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'pillar_anims'))
from glb_io import GLB, Rig, rx, ry, rz, qmat, m3, short_arc, mat_slerp, rot_axis
from anims import blank, clone, erot, shift, pose_lerp, blend, Track, Studio, unit, EASE

I3 = np.eye(3)
# the shipped glbs (duo_blow is stripped and re-appended on bake; pass two paths after --bake to write a build's post files)
J_GLB = os.path.join(ROOT, 'godot', 'hula', 'art', 'jeff_boss.glb')
P_GLB = os.path.join(ROOT, 'godot', 'hula', 'art', 'patrick.glb')
J0_GLB = J_GLB
P0_GLB = P_GLB

J_BASE_X = -0.375
P_BASE_X = 0.375
GAP = 0.75

def rest_M(rig, k):
    M = np.eye(4); M[:3, :3] = rig.W0[k]; M[:3, 3] = rig.P0[k]; return M

def pt_on(rig, pose, bone, p_rest):
    k = rig.ki(bone)
    M = rig.pose_world(pose)[k]
    D = M @ np.linalg.inv(rest_M(rig, k))
    return (D @ np.append(np.asarray(p_rest, float), 1.0))[:3]

def joint_pos(rig, pose, bone):
    k = rig.ki(bone)
    return rig.pose_world(pose)[k][:3, 3]

def bone_delta(rig, pose, bone):
    k = rig.ki(bone)
    M = rig.pose_world(pose)[k]
    return M[:3, :3] @ rig.W0[k].T

# rest markers (glTF coords: X left, Y up, Z front)
J_MOUTH = np.array([0.0, 1.696, 0.112])      # open-mouth centre (jaw down ~20 deg: upper lip stays ~1.713, lower lip drops to ~1.679, front z ~0.10-0.135)
P_CROTCH = np.array([0.0, 0.706, 0.145])    # jeans bulge front
P_HIP_L = np.array([0.168, 0.648, 0.070])    # P left thigh front, below the fly (palms grip his thighs, clear of the cock)
P_HIP_R = np.array([-0.168, 0.648, 0.070])   # P right thigh front
J_HEAD_L = np.array([0.144, 1.795, -0.025]) # J left side of skull (palm target, far from camera in J yaw 82)
J_HEAD_R = np.array([-0.144, 1.795, -0.025])# J right side of skull (near camera)

def arm_ik_world(rig, st, p, side, target, pole=None, hand_dir=None):
    ad = st.ad[side]
    S = joint_pos(rig, p, 'upperarm.' + side)
    L1, L2 = ad['L1'], ad['L2']
    T = np.asarray(target, float)
    v = T - S; d = float(np.linalg.norm(v))
    d2 = float(np.clip(d, abs(L1 - L2) + 1e-3, L1 + L2 - 2e-3))
    a = v / max(d, 1e-9)
    pl = np.asarray(pole if pole is not None else ((0.6, -0.6, -0.2) if side == 'L' else (-0.6, -0.6, -0.2)), float)
    perp = pl - float(pl @ a) * a
    if np.linalg.norm(perp) < 1e-5:
        perp = np.cross(a, [0, 0, 1.0])
    perp = unit(perp)
    x = (L1 * L1 - L2 * L2 + d2 * d2) / (2 * d2)
    h = float(np.sqrt(max(L1 * L1 - x * x, 0.0)))
    El = S + x * a + h * perp
    W = S + d2 * a
    du = unit(El - S); df = unit(W - El)
    q = st.arm_w(p, side, du, df, hand=hand_dir)
    return q, (S, El, W), float(np.linalg.norm(T - W))

def make_studio(R):
    st = Studio.__new__(Studio)
    st.rig = R; st.ad = {}; st.ld = {}
    for s in ('L', 'R'):
        S = R.P0[R.ki('upperarm.' + s)]; El = R.P0[R.ki('forearm.' + s)]
        W = R.P0[R.ki('hand.' + s)]
        fm_name = 'middle.1.' + s if ('middle.1.' + s) in R.jidx else 'middle_1.' + s
        Fm = R.P0[R.ki(fm_name)]
        st.ad[s] = dict(S=S, d0u=unit(El - S), d0f=unit(W - El), d0h=unit(Fm - W),
                        L1=float(np.linalg.norm(El - S)), L2=float(np.linalg.norm(W - El)))
        H = R.P0[R.ki('thigh.' + s)]; K = R.P0[R.ki('shin.' + s)]; A = R.P0[R.ki('foot.' + s)]
        st.ld[s] = dict(H0=H, L1=float(np.linalg.norm(K - H)), L2=float(np.linalg.norm(A - K)), A0=A)
    st.HIPS0 = R.P0[R.ki('hips')]
    st.DOWN = np.array([0., -1., 0.])
    return st

Jr = Rig(GLB(P0_GLB if False else J0_GLB)) if False else Rig(GLB(J_GLB))
Pr = Rig(GLB(P_GLB))
sJ = make_studio(Jr)
sP = make_studio(Pr)

# ------------------------------------------------------------------ easing
def sstep(a, b, x):
    if b == a: return 1.0 if x >= b else 0.0
    u = min(max((x - a) / (b - a), 0.0), 1.0)
    return u * u * (3.0 - 2.0 * u)

def pulse(t, t0, attack, hold, release):
    if t <= t0: return 0.0
    if t < t0 + attack: return EASE['smooth']((t - t0) / attack)
    if t < t0 + attack + hold: return 1.0
    if t < t0 + attack + hold + release:
        return 1.0 - EASE['smooth']((t - t0 - attack - hold) / release)
    return 0.0

# ================================================================== CHOREOGRAPHY CONSTANTS
LEAD = 1.8                                      # hidden lead-in: the clip starts this long before the stage lifts, so
                                                # the kneel-down is in the dark and the visible action keeps its 10 s
DUR = 10.0 + LEAD
# ---- Patrick
P_YAW = -98.0                                    # facing Jeff along Jeff's own yaw: the shaft comes straight at Jeff in the
                                                 # profile the big-screen camera sees (was -55: the shaft crossed Jeff's jaw)
P_ROOT = np.array([-0.04, -0.030, 0.015])      # world root offset from his node during the act
P_TURN_T = 0.55                                 # turn from front to face Jeff
P_FEET = 0.175                                  # half distance of the ankles
P_FOOT_YAW = 12.0
# ---- Jeff
J_YAW = 82.0
KNEEL_T = 0.70                                  # kneel transition ends / bobbing starts
J_ROOT_Y0 = -0.46
J_FOOT_PITCH = 148.0
# bobbing cycles: periods (s) and depth amplitudes
BOB_PERIODS = [0.68, 0.64, 0.60, 0.57, 0.54, 0.52, 0.50, 0.48, 0.46, 0.44, 0.42, 0.40, 0.40]
BOB_AMPS = [0.70, 0.84, 0.96, 0.94, 1.02, 1.00, 1.06, 1.12, 1.16, 1.24, 1.32, 1.42, 1.52]   # ramps up aggressive toward the end
BOB_START = KNEEL_T
BOB_END = BOB_START + sum(BOB_PERIODS)         # 7.35 (last cycle ends OUT)
SWALLOW_T1 = 7.68                               # final out -> in stroke (goes deep and stays)
PULL_T0 = 8.58                                  # Jeff pulls off; Patrick's spurts start ~8.68
PULL_T1 = 8.96
BUCK_T = [7.72, 8.02, 8.32, 8.58]              # Patrick's thrusts during the climax
BUCK_AMP = [0.80, 0.92, 1.05, 1.25]
# mouth stroke along Patrick's exposed cock (the runtime mesh in boss.gd _cock_build, same root/axis/length; rest coords
# relative to Patrick: the shaft comes out of the open fly in front of the jeans bulge, angled slightly up)
COCK_ROOT = np.array([0.0, 0.700, 0.120])
COCK_AXIS = np.array([0.0, 0.34, 1.0]) / np.sqrt(1.0 + 0.34 * 0.34)
COCK_LEN = 0.186
COCK_IN = 0.116                                  # lips-front marker along the shaft at depth 1 (glans base is 0.120: the whole glans sits in the mouth, shaft at the lips)
COCK_OUT = 0.172                                 # pulled back to the glans tip: the front 1.4 cm of the glans stays between the lips (never leaves the mouth)
J_LEAN_OUT = np.array([17.0, 19.0, 12.0])        # a shallower bend so the lifted head can face the shaft (was 24/27/18)
J_LEAN_IN = np.array([22.0, 24.0, 16.0])
J_HEAD_OUT = np.array([-10.0, -4.0, 0.0, 0.0])  # neck_rx, head_rx, head_ry, head_rz
J_HEAD_IN = np.array([-18.0, -8.0, 0.0, 0.0])

def bob_peak_times():
    acc = BOB_START; out = []
    for T in BOB_PERIODS:
        out.append(round(acc + T * 0.5, 3)); acc += T
    return out
BOB_PEAKS = bob_peak_times()

def bob_state(t):
    """returns (depth, cycle index, phase sin)"""
    acc = BOB_START
    for i, T in enumerate(BOB_PERIODS):
        if t < acc + T or i == len(BOB_PERIODS) - 1:
            f = min(max((t - acc) / T, 0.0), 1.0)
            d = 0.5 - 0.5 * np.cos(2 * np.pi * f)
            return d * BOB_AMPS[i], i, np.sin(2 * np.pi * f)
        acc += T
    return 0.0, 0, 0.0

def buck_value(t):
    return sum(a * pulse(t, tk - 0.11, 0.11, 0.05, 0.13) for tk, a in zip(BUCK_T, BUCK_AMP))

def shudder(t):
    if t < 8.58 or t > 9.30: return 0.0
    dt = t - 8.58
    return float(np.exp(-dt * 5.5) * np.sin(2 * np.pi * 9.5 * dt) * sstep(0.0, 0.08, dt))

def j_depth(t):
    if t <= BOB_START: return 0.0
    if t < BOB_END:
        return bob_state(t)[0]
    if t < SWALLOW_T1:
        return 1.10 * sstep(BOB_END, SWALLOW_T1, t)
    if t < PULL_T0:
        return 1.10 + 0.02 * np.sin(2 * np.pi * 1.6 * (t - SWALLOW_T1))
    if t < PULL_T1:
        return 1.10 + (0.10 - 1.10) * sstep(PULL_T0, PULL_T1, t)
    return 0.10 - 0.03 * sstep(9.2, 9.8, t)

# ================================================================== STANCES
def rot_y_vec(v, yaw):
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    v = np.asarray(v, float)
    return np.array([v[0] * c + v[2] * s, v[1], -v[0] * s + v[2] * c])

def p_stance(yaw, rx_, rz_, feet, foot_yaw, lead_l=0.03, lead_r=-0.02):
    """planted foot specs for a stance facing yaw with the body root at (rx_, *, rz_); ankles stay on the ground (y=A0)"""
    A0L = sP.ld['L']['A0']; A0R = sP.ld['R']['A0']
    pl = rot_y_vec([feet, 0, lead_l], yaw) + np.array([rx_, 0, rz_]);  pl[1] = A0L[1]
    pr = rot_y_vec([-feet, 0, lead_r], yaw) + np.array([rx_, 0, rz_]); pr[1] = A0R[1]
    return {
        'L': {'pos': pl, 'rot': ry(yaw + foot_yaw), 'knee': rot_y_vec([0.30, 0.0, 1.0], yaw)},
        'R': {'pos': pr, 'rot': ry(yaw - foot_yaw), 'knee': rot_y_vec([-0.30, 0.0, 1.0], yaw)},
    }

def p_stance_blend(t):
    e = sstep(0.0, P_TURN_T, t)
    yaw0, yaw1 = 0.0, P_YAW
    s0 = p_stance(yaw0, 0.0, 0.0, 0.13, 8.0, 0.0, 0.0)
    s1 = p_stance(yaw1, P_ROOT[0], P_ROOT[2], P_FEET, P_FOOT_YAW)
    out = {}
    for side in ('L', 'R'):
        out[side] = {
            'pos': s0[side]['pos'] * (1 - e) + s1[side]['pos'] * e,
            'rot': mat_slerp(s0[side]['rot'], s1[side]['rot'], e),
            'knee': s0[side]['knee'] * (1 - e) + s1[side]['knee'] * e,
        }
    return out

# ================================================================== BODY BUILDERS
def p_body(t):
    e = sstep(0.0, P_TURN_T, t)
    yaw = P_YAW * e
    stance = p_stance_blend(t)
    # -- phase weights
    up = sstep(0.55, 1.08, t) * (1.0 - sstep(8.78, 9.35, t))          # head tilted back (enjoying / climax)
    cl = sstep(7.42, 7.92, t) * (1.0 - sstep(8.62, 8.98, t))          # climax arch / tension
    rec = sstep(8.80, 9.45, t)                                         # exhausted slump
    sym = 0.0; bobs = 0.0
    if BOB_START <= t <= BOB_END:
        sym, ci, bobs = bob_state(t)
    buck = buck_value(t)
    sh = shudder(t)
    # -- root
    root = np.array([P_ROOT[0] * e,
                     P_ROOT[1] * e - 0.010 * sym * (1 - cl) - 0.020 * cl - 0.030 * buck
                     - 0.022 * sstep(8.6, 9.25, t) * (1.0 - sstep(9.3, 9.98, t)) + 0.004 * sh,
                     P_ROOT[2] * e])
    # -- pelvis thrust (in P's facing frame: +z front toward Jeff)
    hips_t = np.array([0.006 * sh, -0.004 * cl, 0.016 * sym * (1 - cl) + 0.052 * buck + 0.018 * cl * (1 - buck) + 0.012 * rec * 0])
    # -- torso lean (hips, spine, chest) rx: + forward
    lean = np.array([2.0, 4.5, 4.5]) * e \
        + np.array([0.8, 1.2, 1.6]) * (sym * (1 - cl)) \
        + cl * np.array([-5.5, -11.0, -9.5]) \
        + buck * np.array([-1.5, -2.5, -2.0]) \
        + rec * np.array([2.0, 5.0, 2.5])
    lean[0] = lerp(lean[0], 3.0 * e, rec * 0.5)
    roll = np.array([0.0, 1.1 * sh + 0.5 * cl * np.sin(2 * np.pi * 2.2 * t), 0.9 * sh])
    # -- head: down at Jeff -> tilted back -> down at Jeff
    neck = lerp(9.0, -10.0, up) + cl * (-5.0) + 2.5 * rec + 0.8 * sym * (1 - cl) + 2.0 * buck
    head_rx = lerp(13.0, -20.0, up) + cl * (-9.0) + 4.0 * rec + 2.5 * buck + 1.5 * sh
    head_ry = 0.0
    head_rz = 1.8 * sh + 0.6 * cl * np.sin(2 * np.pi * 1.9 * t)
    p = blank()
    p['root'] = root
    p = erot(p, 'Root', ry(yaw))
    p = shift(p, hips=hips_t)
    p = erot(p, 'hips', rx(lean[0]) @ rz(roll[0]))
    p = erot(p, 'spine', rx(lean[1]) @ rz(roll[1]))
    p = erot(p, 'chest', rx(lean[2]) @ rz(roll[2]))
    p = erot(p, 'neck', rx(neck))
    p = erot(p, 'head', rx(head_rx) @ ry(head_ry) @ rz(head_rz))
    # tail: little happy sway during the action (curl up when close)
    tw = sstep(0.5, 1.2, t) * (1.0 - 0.5 * rec)
    p = erot(p, 'tail', rz(8.0 * tw * np.sin(2 * np.pi * 0.9 * t) + 6.0 * cl) @ rx(-6.0 * tw))
    p = erot(p, 'tail_2', rz(6.0 * tw * np.sin(2 * np.pi * 0.9 * t - 0.7) + 8.0 * cl))
    p = erot(p, 'tail_tip', rz(5.0 * tw * np.sin(2 * np.pi * 0.9 * t - 1.4) + 7.0 * cl))
    p = erot(p, 'tail_end', rz(4.0 * tw * np.sin(2 * np.pi * 0.9 * t - 2.1) + 5.0 * cl))
    # mohawk springy sway
    mw = sstep(0.5, 1.2, t)
    p = erot(p, 'mohawk_1', rx(-2.0 * tw * np.sin(2 * np.pi * 0.9 * t) - 2.0 * cl))
    p = erot(p, 'mohawk_2', rx(-2.0 * tw * np.sin(2 * np.pi * 0.9 * t - 0.6) - 2.0 * cl))
    p = sP.legs(p, L=stance['L'], R=stance['R'])
    return p

def lerp(a, b, w):
    return a + (b - a) * w

# ---- Jeff kneel stance (fixed footprint), computed from the reference root at mid-stroke
def _p_ref():
    return p_body(1.5)

def _crotch_and_normal(pp):
    C = pt_on(Pr, pp, 'hips', P_CROTCH)
    D = bone_delta(Pr, pp, 'hips')
    d = D @ np.array([0.0, 0.0, 1.0]); d = d / np.linalg.norm(d)
    return C, d

def _cock_frame(pp_body):
    """cock root (in Jeff's stage frame) and shaft axis for Patrick's posed body"""
    base = pt_on(Pr, pp_body, 'hips', COCK_ROOT) + np.array([GAP, 0.0, 0.0])
    ax = bone_delta(Pr, pp_body, 'hips') @ COCK_AXIS
    return base, ax / np.linalg.norm(ax)

def _head_fwd(lean, head):
    body = j_block(J_YAW, np.zeros(3), lean, head)
    f = bone_delta(Jr, body, 'head') @ np.array([0.0, 0.0, 1.0])
    return f / np.linalg.norm(f)

def _aim_head(lean, head, ax):
    """turn/tilt Jeff's head (rx, ry) so his mouth faces straight down the shaft: the lips go round the shaft axis and the
    glans goes into the open mouth, instead of the shaft crossing his jaw and poking out under the chin"""
    h = np.array(head, float)
    tgt = -np.asarray(ax, float); tgt = tgt / np.linalg.norm(tgt)
    for _ in range(24):
        f = _head_fwd(lean, h)
        err = tgt - f
        if float(err @ err) < 1e-10: break
        J = np.zeros((3, 2))
        for k, col in ((0, 1), (1, 2)):
            dh = np.zeros(4); dh[col] += 0.25
            J[:, k] = (_head_fwd(lean, h + dh) - _head_fwd(lean, h - dh)) / 0.5
        d, *_ = np.linalg.lstsq(J, err, rcond=None)
        h[1] += float(np.clip(d[0], -12.0, 12.0)); h[2] += float(np.clip(d[1], -12.0, 12.0))
    return h

def _j_kneel_ref():
    """reference: mouth at mid-stroke (d=0.5), mid lean/head -> the pelvis root the fixed knees sit under"""
    pp = _p_ref()
    base, ax = _cock_frame(pp)
    target = base + ax * 0.5 * (COCK_OUT + COCK_IN)
    lean = 0.5 * (J_LEAN_OUT + J_LEAN_IN); head = _aim_head(lean, 0.5 * (J_HEAD_OUT + J_HEAD_IN), ax)
    body = j_block(J_YAW, np.zeros(3), lean, head)
    m0 = pt_on(Jr, body, 'head', J_MOUTH)
    return target - m0

def j_block(yaw, root, lean, head, hips_t=(0, 0, 0), cape=None):
    p = blank()
    p['root'] = np.asarray(root, float)
    p = erot(p, 'Root', ry(yaw))
    p = shift(p, hips=hips_t)
    p = erot(p, 'hips', rx(lean[0]))
    p = erot(p, 'spine', rx(lean[1]))
    p = erot(p, 'chest', rx(lean[2]))
    p = erot(p, 'neck', rx(head[0]))
    p = erot(p, 'head', rx(head[1]) @ ry(head[2]) @ rz(head[3]))
    if cape is not None:
        p = erot(p, 'cape.0', rx(cape[0]))
        p = erot(p, 'cape.1', rx(cape[1]))
        p = erot(p, 'cape.2', rx(cape[2]))
    return p

def j_legs(p, ankL, ankR, froL, froR, kneeL, kneeR):
    return sJ.legs(p, L={'pos': ankL, 'rot': froL, 'knee': kneeL}, R={'pos': ankR, 'rot': froR, 'knee': kneeR})

J_REF_ROOT = _j_kneel_ref()

def _j_kneel_stance():
    c, s = np.cos(np.radians(J_YAW)), np.sin(np.radians(J_YAW))
    rx0, rz0 = J_REF_ROOT[0], J_REF_ROOT[2]
    def loc(lx, ly, lz):
        return np.array([rx0 + lx * c + lz * s, ly, rz0 - lx * s + lz * c])
    ankL = loc(0.140, 0.055, -0.245)
    ankR = loc(-0.140, 0.055, -0.245)
    froL = ry(J_YAW + 8.0) @ rx(J_FOOT_PITCH)
    froR = ry(J_YAW - 8.0) @ rx(J_FOOT_PITCH)
    fwd = np.array([s, 0.0, c]); side = np.array([c, 0.0, -s])
    kneeL = fwd + side * 0.14 + np.array([0.0, -0.45, 0.0])
    kneeR = fwd - side * 0.14 + np.array([0.0, -0.45, 0.0])
    return ankL, ankR, froL, froR, kneeL, kneeR

J_ANK_L, J_ANK_R, J_FRO_L, J_FRO_R, J_KNEE_L, J_KNEE_R = _j_kneel_stance()


def j_stand_pose0():
    A0L = sJ.ld['L']['A0']; A0R = sJ.ld['R']['A0']
    p = j_block(0.0, (0, 0, 0), (0, 0, 0), (0, 0, 0, 0))
    p = j_legs(p, A0L, A0R, I3, I3, [0.35, 0, 1.0], [-0.35, 0, 1.0])
    p = sJ.arm_w(p, 'L', du=unit([0.26, -0.95, 0.06]), df=unit([0.16, -0.97, 0.14]), hand=unit([0.10, -0.97, 0.20]))
    p = sJ.arm_w(p, 'R', du=unit([-0.26, -0.95, 0.06]), df=unit([-0.16, -0.97, 0.14]), hand=unit([-0.10, -0.97, 0.20]))
    return p

# ---- arms
J_PALM = 0.050
P_PALM = 0.048

def _arm_mix(pa, pb, side, w):
    if w <= 0.0: return pa
    if w >= 1.0:
        out = clone(pa)
        for b in ('upperarm.' + side, 'forearm.' + side, 'hand.' + side):
            if b in pb['E']: out['E'][b] = np.array(pb['E'][b], float)
        return out
    out = clone(pa)
    for b in ('upperarm.' + side, 'forearm.' + side, 'hand.' + side):
        A = pa['E'].get(b, I3); B = pb['E'].get(b, I3)
        out['E'][b] = mat_slerp(A, B, w)
    return out

def _blend_targets(t0, t1, w):
    return np.asarray(t0) * (1 - w) + np.asarray(t1) * w

def j_arms(p, pp_body, t, info):
    """Jeff's hands grip Patrick's hips; after pulling off they relax onto his own thighs"""
    free = sstep(9.12, 9.68, t)
    dep = j_depth(t)
    squeeze = 0.004 * min(max(dep, 0.0), 1.1)
    # palm targets on P hips (stage coords = J model coords) -> P-local
    hipL = pt_on(Pr, pp_body, 'hips', P_HIP_L)        # P-local; +GAP -> stage
    hipR = pt_on(Pr, pp_body, 'hips', P_HIP_R)
    Dp = bone_delta(Pr, pp_body, 'hips')
    dirR_J = Dp @ unit([-0.55, -0.16, 0.82])           # J right hand round P's left thigh, clear below the crotch
    dirL_J = Dp @ unit([0.55, -0.16, 0.82])            # J left hand round P's right thigh
    palmR = np.array([hipL[0] + GAP, hipL[1], hipL[2]])
    palmL = np.array([hipR[0] + GAP, hipR[1], hipR[2]])
    # own thighs (relaxed) in J model coords
    thL = pt_on(Jr, p, 'thigh.L', [0.135, 0.730, 0.080])
    thR = pt_on(Jr, p, 'thigh.R', [-0.135, 0.730, 0.080])
    dL = bone_delta(Jr, p, 'thigh.L'); dR = bone_delta(Jr, p, 'thigh.R')
    relL_dir = unit(dL @ [0.05, 0.0, 0.75] - np.array([0, 0.55, 0.0]))   # fingers pointing toward the knees, down
    relR_dir = unit(dR @ [-0.05, 0.0, 0.75] - np.array([0, 0.55, 0.0]))
    tgtR = _blend_targets(palmR - dirR_J * J_PALM, thR - relR_dir * J_PALM, free)
    tgtL = _blend_targets(palmL - dirL_J * J_PALM, thL - relL_dir * J_PALM, free)
    dirR = unit(dirR_J * (1 - free) + relR_dir * free)
    dirL = unit(dirL_J * (1 - free) + relL_dir * free)
    # squeeze: pull the grip inward toward P's centre slightly on deep strokes
    tgtR[0] -= squeeze * 0.5; tgtR[2] -= squeeze * 0.5
    tgtL[0] -= squeeze * 0.5; tgtL[2] += squeeze * 0.5 * 0.0
    q, wR, missR = arm_ik_world(Jr, sJ, p, 'R', tgtR, pole=unit([0.05, -0.55, 0.82]), hand_dir=dirR)
    q, wL, missL = arm_ik_world(Jr, sJ, q, 'L', tgtL, pole=unit([0.05, -0.60, -0.78]), hand_dir=dirL)
    info['J_miss'] = max(info.get('J_miss', 0.0), missR, missL)
    return q

def p_arms_down(pp_body):
    q = sP.arm_w(pp_body, 'L', du=unit([0.28, -0.94, 0.10]), df=unit([0.16, -0.95, 0.18]), hand=unit([0.10, -0.96, 0.22]))
    q = sP.arm_w(q, 'R', du=unit([-0.28, -0.94, 0.10]), df=unit([-0.16, -0.95, 0.18]), hand=unit([-0.10, -0.96, 0.22]))
    return q

def p_stand_pose0():
    return p_arms_down(p_body(0.0))

def _hand_delta(side, fdir, pnorm):
    """world rotation delta for a hand whose fingers point fdir and whose palm faces pnorm (rest = arms at side,
    palms toward the thighs), so the grip reads as the palm pressed on the head, not the back of the hand"""
    d0 = unit(sP.ad[side]['d0h'])
    n0 = np.array([-1.0 if side == 'L' else 1.0, 0.0, 0.0])
    n0 = unit(n0 - float(n0 @ d0) * d0)
    c0 = np.cross(d0, n0)
    f = unit(fdir)
    pn = unit(pnorm - float(pnorm @ f) * f)
    c = np.cross(f, pn)
    M0 = np.stack([d0, n0, c0], axis=1)
    M1 = np.stack([f, pn, c], axis=1)
    return M1 @ M0.T

def p_arms(pp_body, jp, t, info):
    """Patrick's hands grip the sides of Jeff's head and push/pull it in rhythm with the bob; after the climax his
    right arm drops to his side"""
    rel = sstep(8.98, 9.52, t)
    # palms on J's far (+X) and near (-X) skull sides, stage coords -> P-local (subtract GAP in x)
    pL = pt_on(Jr, jp, 'head', J_HEAD_L) + np.array([-GAP, 0, 0])
    pR = pt_on(Jr, jp, 'head', J_HEAD_R) + np.array([-GAP, 0, 0])
    Dh = bone_delta(Jr, jp, 'head')
    # P right hand (far shoulder) -> J's left side (far); P left hand (near shoulder) -> J's right side (near), no cross-reach
    # fingers wrap round the back of the skull (down-back) so the wrist only bends ~25-40 deg (was 90-110 forward)
    dirR_J = Dh @ unit([-0.12, -0.42, -0.90]); dirL_J = Dh @ unit([0.12, -0.42, -0.90])
    inR = Dh @ np.array([-1.0, 0.0, 0.0]); inL = Dh @ np.array([1.0, 0.0, 0.0])
    hR = _hand_delta('R', dirR_J, inR); hL = _hand_delta('L', dirL_J, inL)
    # grip: squeeze the palms in on in-strokes, harder as the bob gets more aggressive toward the end
    aggr = sstep(3.0, BOB_END, t)
    dep = min(max(j_depth(t), 0.0), 1.6)
    press = 0.004 * min(dep, 1.0) * (0.6 + 0.9 * aggr)
    pL = pL + inR * press
    pR = pR + inL * press
    tR = pL - dirR_J * P_PALM; tL = pR - dirL_J * P_PALM
    q = clone(pp_body)
    q, wR, missR = arm_ik_world(Pr, sP, q, 'R', tR, pole=unit([0.50, -0.35, -0.75]), hand_dir=hR)
    q, wL, missL = arm_ik_world(Pr, sP, q, 'L', tL, pole=unit([0.50, -0.35, 0.75]), hand_dir=hL)
    info['P_miss'] = max(info.get('P_miss', 0.0), missR, missL)
    base = p_arms_down(pp_body)
    w = sstep(0.34, 0.80, t)
    out = clone(base)
    for side in ('L', 'R'):
        for b in ('upperarm.' + side, 'forearm.' + side, 'hand.' + side):
            out['E'][b] = mat_slerp(base['E'].get(b, I3), q['E'].get(b, I3), w)
    q = out
    if rel > 0.0:
        hang = p_arms_down(pp_body)
        q = _arm_mix(q, hang, 'R', rel)
    return q

# ---- Jeff full kneel pose at time t >= BOB_START (given Patrick's body pose)
def j_kneel_full(t, pp_body, info):
    dep = j_depth(t)
    lean = J_LEAN_OUT + (J_LEAN_IN - J_LEAN_OUT) * dep
    head = J_HEAD_OUT + (J_HEAD_IN - J_HEAD_OUT) * dep
    # small lively head roll with the cycles
    if t < BOB_END:
        cyc = (t - BOB_START) / 0.55
        head[3] += 1.2 * np.sin(np.pi * cyc)
    base, ax = _cock_frame(pp_body)
    head = _aim_head(lean, head, ax)
    target = base + ax * (COCK_OUT - (COCK_OUT - COCK_IN) * dep)
    # settle a little lower / back on his heels after pulling off
    if t > PULL_T1:
        s = sstep(PULL_T1, PULL_T1 + 0.5, t)
        target = target + np.array([-0.02 * s, 0.012 * s, 0.03 * s])
    body = j_block(J_YAW, np.zeros(3), lean, head,
                   cape=(-0.72 * lean.sum(), -0.22 * lean.sum(), -0.10 * lean.sum() - 4.0))
    m0 = pt_on(Jr, body, 'head', J_MOUTH)
    root = target - m0
    p = j_block(J_YAW, root, lean, head, cape=(-0.72 * lean.sum(), -0.22 * lean.sum(), -0.10 * lean.sum() - 4.0))
    p = j_legs(p, J_ANK_L, J_ANK_R, J_FRO_L, J_FRO_R, J_KNEE_L, J_KNEE_R)
    # verify alignment
    mp = pt_on(Jr, p, 'head', J_MOUTH)
    info['J_align'] = max(info.get('J_align', 0.0), float(np.linalg.norm(mp - target)))
    p = j_arms(p, pp_body, t, info)
    return p

# ---- full duo pose at time t (cached)
_CACHE = {}
_KNEEL0 = None

def duo_pose(t):
    global _KNEEL0
    key = round(float(t), 5)
    if key in _CACHE: return _CACHE[key]
    u = t - LEAD if t > LEAD else 0.0            # the first LEAD s are the hidden lead-in (the stage is still dark)
    info = {}
    pp_body = p_body(u)
    if u >= BOB_START - 1e-9:
        jp = j_kneel_full(u, pp_body, info)
    else:
        if _KNEEL0 is None:
            _KNEEL0 = j_kneel_full(BOB_START, p_body(BOB_START), {})
        A = j_stand_pose0()
        w = sstep(0.0, BOB_START, u)
        # turn/drop: ease in a little slower at the start
        jp = pose_lerp(A, _KNEEL0, w)
    pp = p_arms(pp_body, jp, u, info)
    if u > 9.05:                      # both straighten up to their standing marks before the clip hands back to duo_groove
        w = sstep(9.05, 9.92, u)
        jp = pose_lerp(jp, j_stand_pose0(), w)
        pp = pose_lerp(pp, p_stand_pose0(), w)
    _CACHE[key] = (jp, pp, info)
    return _CACHE[key]

def fn_J(t):
    return duo_pose(t)[0]

def fn_P(t):
    return duo_pose(t)[1]

def bake(jpath=None, ppath=None):
    from bake import add_clip
    for out, fn in ((jpath or J_GLB, fn_J), (ppath or P_GLB, fn_P)):
        g = GLB(out)
        g.js['animations'] = [a for a in g.js.get('animations', []) if a.get('name') != 'duo_blow']
        r = Rig(g)
        add_clip(g, r, 'duo_blow', fn, DUR, fps=30)
        print('wrote', out, g.save(out), 'bytes')

if __name__ == '__main__':
    args = sys.argv[1:]
    if '--bake' in args:
        i = args.index('--bake')
        outs = [a for a in args[i + 1:] if not a.startswith('--')]
        bake(*(outs[:2] if len(outs) >= 2 else (None, None)))
    else:
        # quick sanity probe
        for t in (0.0, 0.35, 0.7, 1.04, 2.32, 4.5, 7.35, 7.68, 8.02, 8.58, 8.8, 9.3, 9.99):
            jp, pp, info = duo_pose(t + LEAD)
            base, ax = _cock_frame(pp)
            m = pt_on(Jr, jp, 'head', J_MOUTH)
            print('t %5.2f J mouth %s  cock base %s tip %s  ax %s  mouth-along %.3f  info %s' % (
                t, np.round(m, 3), np.round(base, 3), np.round(base + ax * COCK_LEN, 3), np.round(ax, 3),
                float((m - base) @ ax),
                {k: round(v, 4) for k, v in info.items()}))
        print('J_REF_ROOT', np.round(J_REF_ROOT, 3))
        print('bob peaks', BOB_PEAKS)
